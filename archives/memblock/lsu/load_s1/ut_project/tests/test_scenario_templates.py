"""Real-DUT active-scenario tests for LoadUnitS1 (stage 14.1).

This module replaces the stage-13 placeholder templates with real DUT
functional tests for the nine remaining active scenarios:

  SC-KILL-BOUNDARY, SC-REDIR-PIPE, SC-TRIG-SCALAR, SC-TRIG-VECTOR,
  SC-TRIG-CHAIN, SC-TAIL-ADDR-MASK, SC-TAIL-PASS, SC-REPLAY, SC-PERF

Every test drives legal cycle transactions through LoadUnitS1Env.cycle (no
direct pin writes or extra Step), compares the first post-edge public-port
snapshot against the independent candidate oracle in model.py (inferred
specification formulas only; never reads DUT internals or outputs), and
settles the per-uid obligation ledger with a bounded drain.

The other ten active scenarios live in test_basic_api_functional.py and are
not duplicated here.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from model import (
    TAIL_PASS_FIELDS,
    advance_redirect,
    clear_redirect_valid,
    expected_control_cycle,
    expected_idle_cycle,
    expected_perf,
    expected_should_fast_replay,
    expected_tail,
    expected_trigger_action,
    initial_redirect_state,
)
from transactions import (
    CsrTriggerConfig,
    CsrTriggerSlot,
    CycleRequest,
    PipeInRequest,
    RedirectRequest,
    TlbResponse,
    UncacheBypassResponse,
)


def _pipe_in(**overrides) -> PipeInRequest:
    fields = PipeInRequest.idle().as_dict()
    fields.update({"valid": 1, "noQuery": 1})
    fields.update(overrides)
    return PipeInRequest(fields)


def _tlb_resp(**overrides) -> TlbResponse:
    fields = TlbResponse.idle().as_dict()
    fields.update(overrides)
    return TlbResponse(fields)


def _redirect(**overrides) -> RedirectRequest:
    fields = RedirectRequest.idle().as_dict()
    fields.update(overrides)
    return RedirectRequest(fields)


def _request(
    *,
    pipe_in: PipeInRequest | None = None,
    redirect: RedirectRequest | None = None,
    tlb: TlbResponse | None = None,
    csr: CsrTriggerConfig | None = None,
    bypass: UncacheBypassResponse | None = None,
) -> CycleRequest:
    base = CycleRequest.idle()
    return replace(
        base,
        pipe_in=base.pipe_in if pipe_in is None else pipe_in,
        redirect=base.redirect if redirect is None else redirect,
        tlb_resp=base.tlb_resp if tlb is None else tlb,
        csr_trigger=base.csr_trigger if csr is None else csr,
        uncache_bypass=base.uncache_bypass if bypass is None else bypass,
    )


def _slot(
    *,
    match_type: int = 0,
    select: int = 0,
    timing: int = 0,
    action: int = 0,
    chain: int = 0,
    load: int = 1,
    tdata2: int = 0,
) -> CsrTriggerSlot:
    return CsrTriggerSlot(
        {
            "matchType": match_type,
            "select": select,
            "timing": timing,
            "action": action,
            "chain": chain,
            "load": load,
            "tdata2": tdata2,
        }
    )


def _csr(
    slots,
    enables=(1, 0, 0, 0),
    *,
    debug_mode: int = 0,
    raise_bp_exp: int = 0,
) -> CsrTriggerConfig:
    padded = tuple(slots) + tuple(
        CsrTriggerSlot.idle() for _ in range(4 - len(slots))
    )
    return CsrTriggerConfig.from_slots(
        slots=padded,
        t_enable_vec=tuple(enables),
        debug_mode=debug_mode,
        trigger_can_raise_bp_exp=raise_bp_exp,
    )


def _assert_snapshot(snapshot, expected: dict[str, int]) -> None:
    for port, value in expected.items():
        actual = snapshot[port]
        assert actual == value, (
            f"{port}: expected=0x{value:x} actual=0x{actual:x} "
            f"(tick={snapshot.tick}, phase={snapshot.phase})"
        )


def _reset_input_map(env, request: CycleRequest) -> dict[str, int]:
    values = env.idle_inputs()
    values.update(request.to_port_map())
    return values


async def _run_control_cycle(env, state, request: CycleRequest, extra=None):
    post_state = advance_redirect(state, request.redirect)
    expected = expected_control_cycle(request, state, post_state)
    if extra:
        expected.update(extra)
    outcome = await env.cycle(request, expected=expected)
    return outcome, post_state


async def _run_custom_cycle(env, state, request: CycleRequest, expected):
    outcome = await env.cycle(request, expected=expected)
    return outcome, advance_redirect(state, request.redirect)


async def _drain_and_finish(env, state, *, cycles: int = 2, hold=None):
    outcomes = []
    for _ in range(cycles):
        request = CycleRequest.idle()
        expected = expected_idle_cycle()
        if hold:
            expected.update(hold)
        outcome, state = await _run_custom_cycle(env, state, request, expected)
        outcomes.append(outcome)
    status = await env.finish(timeout_cycles=10)
    assert status.outstanding == ()
    return status, outcomes, state


@pytest.mark.api
@pytest.mark.scenario("SC-KILL-BOUNDARY")
async def test_sc_kill_boundary(env):
    """S1-KILL match boundaries: level/isFormer/ring-age/entrance and empty beat."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []

    async def run(request, extra=None):
        nonlocal state
        outcome, state = await _run_control_cycle(env, state, request, extra)
        outcomes.append(outcome)
        return outcome

    async def flush_redirect() -> None:
        nonlocal state
        while state.next_valid or state.next_next_valid:
            await run(_request())

    # 1) same entry: level=0/1 x redirect.isFormer x pipeIn.isFormer
    for level in (0, 1):
        for r_former in (0, 1):
            for pi_former in (0, 1):
                pi = _pipe_in(
                    uop_robIdx_flag=1,
                    uop_robIdx_value=0x40,
                    uop_robIdx_isFormer=pi_former,
                )
                redirect = _redirect(
                    valid=1,
                    level=level,
                    robIdx_flag=1,
                    robIdx_value=0x40,
                    robIdx_isFormer=r_former,
                )
                await run(_request(pipe_in=pi, redirect=redirect))
                await flush_redirect()

    # 2) same flag: strict value-greater, adjacent and ring boundary values
    for pi_value, r_value in (
        (0x11, 0x10),
        (0x0F, 0x10),
        (0xFF, 0x00),
        (0x00, 0xFF),
    ):
        await run(
            _request(
                pipe_in=_pipe_in(
                    uop_robIdx_flag=0,
                    uop_robIdx_value=pi_value,
                    uop_robIdx_isFormer=0,
                ),
                redirect=_redirect(
                    valid=1,
                    level=0,
                    robIdx_flag=0,
                    robIdx_value=r_value,
                    robIdx_isFormer=0,
                ),
            )
        )
        await flush_redirect()

    # 3) flag ring differs: age term depends on (flag XOR) and > relation
    for pi_flag, r_flag in ((0, 1), (1, 0)):
        for pi_value, r_value in ((0x0F, 0x10), (0x11, 0x10)):
            await run(
                _request(
                    pipe_in=_pipe_in(
                        uop_robIdx_flag=pi_flag,
                        uop_robIdx_value=pi_value,
                        uop_robIdx_isFormer=0,
                    ),
                    redirect=_redirect(
                        valid=1,
                        level=0,
                        robIdx_flag=r_flag,
                        robIdx_value=r_value,
                        robIdx_isFormer=0,
                    ),
                )
            )
            await flush_redirect()

    # 4) empty beat with a matching current redirect: kill must be 1
    await run(
        _request(
            pipe_in=PipeInRequest.idle(),
            redirect=_redirect(
                valid=1,
                level=1,
                robIdx_flag=0,
                robIdx_value=0x00,
                robIdx_isFormer=0,
            ),
        )
    )
    await flush_redirect()

    # 5) delayed redirect with entrance[0]=1: delayed1 and delayed2 hit then expire
    r_d = _redirect(
        valid=1, level=1, robIdx_flag=0, robIdx_value=0x33, robIdx_isFormer=0
    )
    await run(_request(redirect=r_d))  # seed with pipeIn.valid=0
    matching_d = _pipe_in(
        uop_robIdx_flag=0, uop_robIdx_value=0x33, uop_robIdx_isFormer=0, entrance=1
    )
    await run(_request(pipe_in=matching_d))  # +1 cycle: pre next kill, post nextNext kill
    await run(_request(pipe_in=matching_d))  # +2 cycles: pre nextNext kill, post 0
    await run(_request(pipe_in=matching_d))  # expired: accepted
    await flush_redirect()

    # 6) delayed redirect with entrance[0]=0: pre/post phase divergence and expire
    r_e = _redirect(
        valid=1, level=0, robIdx_flag=1, robIdx_value=0x21, robIdx_isFormer=1
    )
    await run(_request(redirect=r_e))
    matching_e = _pipe_in(
        uop_robIdx_flag=1,
        uop_robIdx_value=0x21,
        uop_robIdx_isFormer=0,
        entrance=0,
    )
    await run(_request(pipe_in=matching_e))  # pre kill via next, post kill 0
    await run(_request(pipe_in=matching_e))  # pre 0 (entrance[0]=0), post 0
    await run(_request(pipe_in=matching_e))
    await flush_redirect()

    # Discrimination sanity: both kill outcomes and a phase-split snapshot occurred.
    kill_values = {out.snapshot["io_uncacheForwardKill"] for out in outcomes}
    assert kill_values == {0, 1}
    assert any(
        out.snapshot["io_pipeOut_valid"] == 0
        and out.snapshot["io_dataPathMeta_valid"] == 1
        for out in outcomes
    )

    status, _, _ = await _drain_and_finish(env, state)
    assert status.cycles_checked == len(outcomes) + 2
    assert status.offered >= 1
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-REDIR-PIPE")
async def test_sc_redir_pipe(env):
    """S1-REDIR-PIPE two-stage valid/bits pipeline and async reset clear."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []

    async def run(request, extra=None):
        nonlocal state
        outcome, state = await _run_control_cycle(env, state, request, extra)
        outcomes.append(outcome)
        return outcome

    # Consecutive redirect sequence with distinct bits and a valid=0 hold beat
    # that drives different bits; the delayed match must still use r0 bits.
    r0 = _redirect(
        valid=1, level=1, robIdx_flag=0, robIdx_value=0x11, robIdx_isFormer=0
    )
    r_alt = _redirect(
        valid=0, level=1, robIdx_flag=0, robIdx_value=0x22, robIdx_isFormer=0
    )
    await run(_request(redirect=r0))  # seed with pipeIn.valid=0
    match_r0 = _pipe_in(
        uop_robIdx_flag=0, uop_robIdx_value=0x11, uop_robIdx_isFormer=0, entrance=1
    )
    out1 = await run(_request(pipe_in=match_r0, redirect=r_alt))
    assert out1.snapshot["io_pipeOut_valid"] == 0
    assert out1.snapshot["io_uncacheForwardKill"] == 1
    # delayed-2: pre-edge kill still asserts (nextNext), post-edge kill clears
    out2 = await run(_request(pipe_in=match_r0))
    assert out2.snapshot["io_pipeOut_valid"] == 0
    assert out2.snapshot["io_uncacheForwardKill"] == 0
    assert out2.snapshot["io_dataPathMeta_valid"] == 1
    # expired
    out3 = await run(_request(pipe_in=match_r0))
    assert out3.snapshot["io_pipeOut_valid"] == 1

    # Consecutive redirects r1 (valid=1) then r2 (valid=1): in the cycle r2
    # is asserted the pre-edge redirectNext (r1) kills pipeOut, while the
    # post-edge nextNext(r1, entrance=0) and current r2 do not match.
    assert state.next_valid == 0 and state.next_next_valid == 0
    r1 = _redirect(
        valid=1, level=0, robIdx_flag=0, robIdx_value=0x40, robIdx_isFormer=1
    )
    r2 = _redirect(
        valid=1, level=0, robIdx_flag=0, robIdx_value=0x50, robIdx_isFormer=1
    )
    await run(_request(redirect=r1))
    probe_r1 = _pipe_in(
        uop_robIdx_flag=0, uop_robIdx_value=0x40, uop_robIdx_isFormer=0, entrance=0
    )
    out4 = await run(_request(pipe_in=probe_r1, redirect=r2))
    assert out4.snapshot["io_pipeOut_valid"] == 0
    assert out4.snapshot["io_uncacheForwardKill"] == 0
    # next cycle: next=r2 (no match), nextNext=r1 & entrance=0 -> accepted
    out5 = await run(_request(pipe_in=probe_r1))
    assert out5.snapshot["io_pipeOut_valid"] == 1
    # next cycle: nextNext=r2 & entrance=1 -> pre kill, post kill 0
    probe_r2_e1 = _pipe_in(
        uop_robIdx_flag=0, uop_robIdx_value=0x50, uop_robIdx_isFormer=0, entrance=1
    )
    out6 = await run(_request(pipe_in=probe_r2_e1))
    assert out6.snapshot["io_pipeOut_valid"] == 0
    assert out6.snapshot["io_uncacheForwardKill"] == 0
    out7 = await run(_request(pipe_in=probe_r2_e1))
    assert out7.snapshot["io_pipeOut_valid"] == 1
    assert state.next_valid == 0 and state.next_next_valid == 0

    # Fresh redirect r5 with entrance[0]=0: delayed-1 kills pipeOut but post
    # kill is 0; delayed-2 (entrance 0) is accepted; then expires.
    r5 = _redirect(
        valid=1, level=0, robIdx_flag=0, robIdx_value=0x60, robIdx_isFormer=1
    )
    await run(_request(redirect=r5))
    probe_r5_e0 = _pipe_in(
        uop_robIdx_flag=0, uop_robIdx_value=0x60, uop_robIdx_isFormer=0, entrance=0
    )
    out5b = await run(_request(pipe_in=probe_r5_e0))
    assert out5b.snapshot["io_pipeOut_valid"] == 0
    assert out5b.snapshot["io_uncacheForwardKill"] == 0
    assert out5b.snapshot["io_dataPathMeta_valid"] == 1
    out5c = await run(_request(pipe_in=probe_r5_e0))
    assert out5c.snapshot["io_pipeOut_valid"] == 1
    out5d = await run(_request(pipe_in=probe_r5_e0))
    assert out5d.snapshot["io_pipeOut_valid"] == 1
    assert state.next_valid == 0 and state.next_next_valid == 0

    # Asynchronous reset pulse while r3 is pending and a matching pipeIn is
    # driven: reset must clear both valid stages immediately (combinational
    # kill with cleared registers is 0 for the matching probe), while
    # pipeOutValid stays cleared until the next normal edge.
    r3 = _redirect(
        valid=1, level=0, robIdx_flag=1, robIdx_value=0x66, robIdx_isFormer=1
    )
    await run(_request(redirect=r3))
    assert state.next_valid == 1
    req_reset = _request(
        pipe_in=_pipe_in(
            uop_robIdx_flag=1,
            uop_robIdx_value=0x66,
            uop_robIdx_isFormer=0,
            entrance=1,
        )
    )
    cleared = clear_redirect_valid(state)
    expected_reset = expected_control_cycle(req_reset, cleared, cleared)
    expected_reset["io_pipeOut_valid"] = 0
    record = await env.reset(
        hold_cycles=1,
        inputs=_reset_input_map(env, req_reset),
    )
    assert record["asserted"]["reset"] == 1
    assert record["released"]["reset"] == 0
    for snapshot in (
        record["asserted"],
        record["edges"][0],
        record["released"],
    ):
        _assert_snapshot(snapshot, expected_reset)
    state = cleared

    # Post-release beats: no stale redirect kill for old r3, then a fresh
    # redirect r4 exercises delayed-1/delayed-2 with entrance[0]=0/1.
    out9 = await run(_request(pipe_in=req_reset.pipe_in))
    assert out9.snapshot["io_pipeOut_valid"] == 1
    assert out9.snapshot["io_uncacheForwardKill"] == 0

    r4 = _redirect(
        valid=1, level=1, robIdx_flag=1, robIdx_value=0x70, robIdx_isFormer=0
    )
    await run(_request(redirect=r4))
    probe_r4_e0 = _pipe_in(
        uop_robIdx_flag=1, uop_robIdx_value=0x70, uop_robIdx_isFormer=0, entrance=0
    )
    probe_r4_e1 = _pipe_in(
        uop_robIdx_flag=1, uop_robIdx_value=0x70, uop_robIdx_isFormer=0, entrance=1
    )
    out10 = await run(_request(pipe_in=probe_r4_e0))  # delayed-1, entrance 0
    assert out10.snapshot["io_pipeOut_valid"] == 0
    assert out10.snapshot["io_uncacheForwardKill"] == 0
    out11 = await run(_request(pipe_in=probe_r4_e1))  # delayed-2, entrance 1
    assert out11.snapshot["io_pipeOut_valid"] == 0
    assert out11.snapshot["io_uncacheForwardKill"] == 0
    out12 = await run(_request(pipe_in=probe_r4_e0))  # expired
    assert out12.snapshot["io_pipeOut_valid"] == 1

    status, drain_outcomes, final_state = await _drain_and_finish(env, state)
    all_outcomes = outcomes + drain_outcomes
    assert status.cycles_checked == len(all_outcomes)
    assert status.offered >= 1
    assert status.cancelled >= 1
    assert status.outstanding == ()
    assert final_state.next_valid == 0 and final_state.next_next_valid == 0


@pytest.mark.api
@pytest.mark.scenario("SC-TRIG-SCALAR")
async def test_sc_trig_scalar(env):
    """S1-TRIG scalar matchType/action/upgrade/debug/noQuery and four slots."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []

    async def run(request):
        nonlocal state
        extra = {"io_pipeOut_bits_uop_trigger": expected_trigger_action(request)}
        outcome, state = await _run_control_cycle(env, state, request, extra)
        outcomes.append(outcome)
        return outcome

    target = 0x2_0000_1234

    def scalar_req(vaddr_trigger, csr, *, pipe_overrides=None, tlb_valid=1):
        pipe_fields = {
            "noQuery": 0,
            "accessType_instrType": 0,
            "accessType_pftType": 0,
            "mask": 0xFFFF,
            "vaddr": 0x00AB_C000,
        }
        if pipe_overrides:
            pipe_fields.update(pipe_overrides)
        return _request(
            pipe_in=_pipe_in(**pipe_fields),
            tlb=_tlb_resp(valid=tlb_valid, miss=0, fullva=vaddr_trigger),
            csr=csr,
        )

    # matchType 0/2/3 around equality boundary
    for match_type, vaddr_trigger in (
        (0, target),
        (0, target - 1),
        (0, target + 1),
        (2, target),
        (2, target - 1),
        (2, target + 1),
        (3, target),
        (3, target - 1),
        (3, target + 1),
    ):
        csr = _csr([_slot(match_type=match_type, action=1, tdata2=target)])
        await run(scalar_req(vaddr_trigger, csr))

    # action/upgrade combinations
    for action, raise_bp in ((1, 0), (1, 1), (0, 1), (0, 0)):
        csr = _csr(
            [_slot(match_type=0, action=action, tdata2=target)],
            raise_bp_exp=raise_bp,
        )
        await run(scalar_req(target, csr))

    # debugMode suppresses hit
    await run(
        scalar_req(
            target,
            _csr(
                [_slot(match_type=0, action=1, tdata2=target)],
                debug_mode=1,
            ),
        )
    )

    # select=1, load=0, tEnableVec=0 are non-hit configurations
    await run(
        scalar_req(
            target,
            _csr([_slot(match_type=0, action=1, select=1, tdata2=target)]),
        )
    )
    await run(
        scalar_req(
            target,
            _csr([_slot(match_type=0, action=1, load=0, tdata2=target)]),
        )
    )
    await run(
        scalar_req(
            target,
            _csr([_slot(match_type=0, action=1, tdata2=target)], enables=(0, 0, 0, 0)),
        )
    )

    # noQuery=1 forces F even though trigger inputs would hit
    hit_csr = _csr([_slot(match_type=0, action=1, tdata2=target)])
    await run(
        _request(
            pipe_in=_pipe_in(
                noQuery=1,
                accessType_instrType=0,
                accessType_pftType=0,
                mask=0xFFFF,
                vaddr=0x00AB_C000,
            ),
            tlb=_tlb_resp(valid=1, miss=0, fullva=target),
            csr=hit_csr,
        )
    )

    # per-slot hit/miss for slots 0..3
    for index in range(4):
        slots = [CsrTriggerSlot.idle() for _ in range(4)]
        slots[index] = _slot(match_type=0, action=1, tdata2=target)
        enables = [0, 0, 0, 0]
        enables[index] = 1
        csr = _csr(slots, tuple(enables))
        await run(scalar_req(target, csr))
        await run(scalar_req(target + 0x100, csr))

    # scalar isPrf=1 suppresses hit (~isPrf term)
    await run(
        scalar_req(
            target,
            hit_csr,
            pipe_overrides={"accessType_instrType": 0b100},
        )
    )

    # instrType[1]=1 but fuOpType[6:5]!=0 is not vector unit-stride, so the
    # scalar branch applies and matches
    await run(
        scalar_req(
            target,
            hit_csr,
            pipe_overrides={
                "accessType_instrType": 0b010,
                "uop_fuOpType": 0b01 << 5,
            },
        )
    )

    # priority: action=1 slot beats action=0 upgrade slot
    priority_csr = _csr(
        [
            _slot(match_type=0, action=0, tdata2=target),
            _slot(match_type=0, action=1, tdata2=target),
        ],
        (1, 1, 0, 0),
        raise_bp_exp=1,
    )
    await run(scalar_req(target, priority_csr))

    # action=0 + raise on slot 3
    slot3_csr = _csr(
        [
            CsrTriggerSlot.idle(),
            CsrTriggerSlot.idle(),
            CsrTriggerSlot.idle(),
            _slot(match_type=0, action=0, tdata2=target),
        ],
        (0, 0, 0, 1),
        raise_bp_exp=1,
    )
    await run(scalar_req(target, slot3_csr))

    trigger_values = {out.snapshot["io_pipeOut_bits_uop_trigger"] for out in outcomes}
    assert {0xF, 0x1, 0xA} <= trigger_values
    last_trigger = outcomes[-1].snapshot["io_pipeOut_bits_uop_trigger"]
    status, _, _ = await _drain_and_finish(
        env, state, hold={"io_pipeOut_bits_uop_trigger": last_trigger}
    )
    assert status.cycles_checked == len(outcomes) + 2
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-TRIG-VECTOR")
async def test_sc_trig_vector(env):
    """S1-TRIG vector unit-stride match: high address, mask index, isPrf, action."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []

    async def run(request):
        nonlocal state
        extra = {"io_pipeOut_bits_uop_trigger": expected_trigger_action(request)}
        outcome, state = await _run_control_cycle(env, state, request, extra)
        outcomes.append(outcome)
        return outcome

    upper = 0x0FED_CBA9_8765 & ((1 << 46) - 1)
    base_low50 = upper << 4
    mask_idx = 5
    tdata2 = (upper << 4) | mask_idx
    high_bits = (0x2AAA & 0x3FFF) << 50
    fullva_hit = high_bits | base_low50

    def vec_req(
        fullva,
        mask,
        csr,
        *,
        instr_type=0b010,
        no_query=0,
    ):
        return _request(
            pipe_in=_pipe_in(
                noQuery=no_query,
                accessType_instrType=instr_type,
                accessType_pftType=0,
                uop_fuOpType=0,
                mask=mask,
                vaddr=0x1234,
            ),
            tlb=_tlb_resp(valid=1, miss=0, fullva=fullva),
            csr=csr,
        )

    csr_action1 = _csr([_slot(match_type=0, action=1, tdata2=tdata2)])

    # address-high equal, mask indexed bit 1, isPrf=0/1 (isPrf must not block)
    await run(vec_req(fullva_hit, 1 << mask_idx, csr_action1, instr_type=0b010))
    await run(vec_req(fullva_hit, 1 << mask_idx, csr_action1, instr_type=0b110))

    # mask indexed bit 0 -> miss
    await run(vec_req(fullva_hit, 0, csr_action1))

    # address-high mismatch -> miss
    upper_diff = upper ^ 0x1
    fullva_addr_diff = high_bits | ((upper_diff << 4) & ((1 << 50) - 1))
    await run(vec_req(fullva_addr_diff, 1 << mask_idx, csr_action1))

    # fullva[63:50] is ignored by the 46-bit address-high comparison
    fullva_top_diff = (((0x1555 & 0x3FFF) << 50) | base_low50)
    await run(vec_req(fullva_top_diff, 1 << mask_idx, csr_action1))

    # action/upgrade combinations on vector hit
    for action, raise_bp in ((1, 0), (1, 1), (0, 1), (0, 0)):
        csr = _csr(
            [_slot(match_type=0, action=action, tdata2=tdata2)],
            raise_bp_exp=raise_bp,
        )
        await run(vec_req(fullva_hit, 1 << mask_idx, csr))

    # noQuery=1 forces F even on a vector hit
    await run(vec_req(fullva_hit, 1 << mask_idx, csr_action1, no_query=1))

    # per-slot vector hit for slots 0..3
    for index in range(4):
        slots = [CsrTriggerSlot.idle() for _ in range(4)]
        slots[index] = _slot(match_type=0, action=1, tdata2=tdata2)
        enables = [0, 0, 0, 0]
        enables[index] = 1
        csr = _csr(slots, tuple(enables))
        await run(vec_req(fullva_hit, 1 << mask_idx, csr))

    # slot 3 action=0 + raise -> A
    slot3_csr = _csr(
        [
            CsrTriggerSlot.idle(),
            CsrTriggerSlot.idle(),
            CsrTriggerSlot.idle(),
            _slot(match_type=0, action=0, tdata2=tdata2),
        ],
        (0, 0, 0, 1),
        raise_bp_exp=1,
    )
    await run(vec_req(fullva_hit, 1 << mask_idx, slot3_csr))

    # debugMode suppresses vector hit
    await run(
        vec_req(
            fullva_hit,
            1 << mask_idx,
            _csr([_slot(match_type=0, action=1, tdata2=tdata2)], debug_mode=1),
        )
    )

    trigger_values = {out.snapshot["io_pipeOut_bits_uop_trigger"] for out in outcomes}
    assert {0xF, 0x1, 0xA} <= trigger_values
    last_trigger = outcomes[-1].snapshot["io_pipeOut_bits_uop_trigger"]
    status, _, _ = await _drain_and_finish(
        env, state, hold={"io_pipeOut_bits_uop_trigger": last_trigger}
    )
    assert status.cycles_checked == len(outcomes) + 2
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-TRIG-CHAIN")
async def test_sc_trig_chain(env):
    """S1-TRIG legal chain/timing combinations with chain1=0 and independent slots."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []

    async def run(request):
        nonlocal state
        extra = {"io_pipeOut_bits_uop_trigger": expected_trigger_action(request)}
        outcome, state = await _run_control_cycle(env, state, request, extra)
        outcomes.append(outcome)
        return outcome

    target = 0x1_2345_6789
    miss_target = target + 0x1000

    def chain_req(vaddr_trigger, csr):
        return _request(
            pipe_in=_pipe_in(
                noQuery=0,
                accessType_instrType=0,
                accessType_pftType=0,
                uop_fuOpType=0,
                mask=0xFFFF,
                vaddr=0x00AB_C000,
            ),
            tlb=_tlb_resp(valid=1, miss=0, fullva=vaddr_trigger),
            csr=csr,
        )

    def s_hit(*, action=0, chain=0, timing=0):
        return _slot(
            match_type=0,
            action=action,
            chain=chain,
            timing=timing,
            tdata2=target,
        )

    def s_miss(*, action=0, chain=0, timing=0):
        return _slot(
            match_type=0,
            action=action,
            chain=chain,
            timing=timing,
            tdata2=miss_target,
        )

    # chain0=0: slots independent
    csr_s1_hit = _csr(
        [s_miss(action=1), s_hit(action=1), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
        (1, 1, 0, 0),
    )
    await run(chain_req(target, csr_s1_hit))       # slot1 hits => 1
    await run(chain_req(miss_target, csr_s1_hit))  # both miss => F

    csr_s0_hit = _csr(
        [s_hit(action=1), s_miss(action=1), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
        (1, 1, 0, 0),
    )
    await run(chain_req(target, csr_s0_hit))  # slot0 hits => 1

    # priority conflicts when both hit independently
    for a0, a1, raise_bp in ((0, 1, 1), (1, 0, 1), (0, 0, 1), (0, 0, 0)):
        csr = _csr(
            [s_hit(action=a0), s_hit(action=a1), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
            (1, 1, 0, 0),
            raise_bp_exp=raise_bp,
        )
        await run(chain_req(target, csr))

    # chain0=1, chain1=0: slot0 must not fire; slot1 requires hit0 and timing eq
    csr_chain_eq = _csr(
        [s_hit(action=1, chain=1, timing=0), s_hit(action=0, chain=0, timing=0), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
        (1, 1, 0, 0),
    )
    out = await run(chain_req(target, csr_chain_eq))
    assert out.snapshot["io_pipeOut_bits_uop_trigger"] == 0xF
    csr_chain_eq_raise = _csr(
        [s_hit(action=1, chain=1, timing=0), s_hit(action=0, chain=0, timing=0), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
        (1, 1, 0, 0),
        raise_bp_exp=1,
    )
    await run(chain_req(target, csr_chain_eq_raise))  # slot1 upgraded => A

    csr_chain_eq_a1 = _csr(
        [s_hit(action=1, chain=1, timing=1), s_hit(action=1, chain=0, timing=1), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
        (1, 1, 0, 0),
    )
    await run(chain_req(target, csr_chain_eq_a1))  # slot1 action1 => 1

    # chain0=1, slot0 misses -> slot1 chained cannot fire
    csr_chain_prev_miss = _csr(
        [s_miss(action=1, chain=1, timing=0), s_hit(action=1, chain=0, timing=0), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
        (1, 1, 0, 0),
    )
    await run(chain_req(target, csr_chain_prev_miss))  # F

    # chain0=1, timing differs -> slot1 cannot fire
    csr_chain_t_diff = _csr(
        [s_hit(action=1, chain=1, timing=0), s_hit(action=1, chain=0, timing=1), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
        (1, 1, 0, 0),
    )
    await run(chain_req(target, csr_chain_t_diff))  # F

    # chain0=1, slot1 misses -> no fire
    csr_chain_s1_miss = _csr(
        [s_hit(action=1, chain=1, timing=0), s_miss(action=1, chain=0, timing=0), CsrTriggerSlot.idle(), CsrTriggerSlot.idle()],
        (1, 1, 0, 0),
    )
    await run(chain_req(target, csr_chain_s1_miss))  # F

    # slots 2 and 3 independent when chain1=0
    csr_slot2_ind = _csr(
        [
            s_hit(action=0, chain=0),
            s_hit(action=0, chain=0),
            s_hit(action=1, chain=0),
            CsrTriggerSlot.idle(),
        ],
        (1, 1, 1, 0),
    )
    await run(chain_req(target, csr_slot2_ind))  # slot2 action1 => 1

    csr_slot3_ind = _csr(
        [
            s_hit(action=0, chain=0),
            s_hit(action=0, chain=0),
            s_hit(action=0, chain=0),
            s_hit(action=0, chain=0),
        ],
        (1, 1, 1, 1),
        raise_bp_exp=1,
    )
    await run(chain_req(target, csr_slot3_ind))  # all action0 raise => A

    csr_slot2_with_chain0 = _csr(
        [
            s_hit(action=1, chain=1, timing=0),
            s_hit(action=0, chain=0, timing=0),
            s_hit(action=1, chain=0),
            CsrTriggerSlot.idle(),
        ],
        (1, 1, 1, 0),
    )
    await run(chain_req(target, csr_slot2_with_chain0))  # slot2 fires => 1

    trigger_values = {out.snapshot["io_pipeOut_bits_uop_trigger"] for out in outcomes}
    assert {0xF, 0x1, 0xA} <= trigger_values
    last_trigger = outcomes[-1].snapshot["io_pipeOut_bits_uop_trigger"]
    status, _, _ = await _drain_and_finish(
        env, state, hold={"io_pipeOut_bits_uop_trigger": last_trigger}
    )
    assert status.cycles_checked == len(outcomes) + 2
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-TAIL-ADDR-MASK")
async def test_sc_tail_addr_mask(env):
    """S1-TAIL next-line vaddr/fullva wrap and overflow mask, not kill-gated."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []

    addr_mask_keys = (
        "io_unalignTail_valid",
        "io_unalignTail_bits_vaddr",
        "io_unalignTail_bits_fullva",
        "io_unalignTail_bits_mask",
    )

    async def run(request):
        nonlocal state
        tail = expected_tail(request.pipe_in)
        extra = {key: tail[key] for key in addr_mask_keys}
        outcome, state = await _run_control_cycle(env, state, request, extra)
        outcomes.append(outcome)
        return outcome

    base_vaddr = 0x1_0000_1234_0000
    for size_code in range(8):
        fu_op = (size_code << 1) | (size_code & 1)
        for low in (0, 1, 12, 15):
            pipe = _pipe_in(
                noQuery=1,
                unalignHead=1,
                vaddr=base_vaddr | low,
                fullva=0x0000_1234_5678_9000 | low,
                uop_fuOpType=fu_op,
            )
            await run(_request(pipe_in=pipe))

    # vaddr/fullva upper-all-ones wrap with boundary low nibbles
    max_upper = (1 << 46) - 1
    for low in (0, 1, 12, 15):
        pipe = _pipe_in(
            noQuery=1,
            unalignHead=1,
            vaddr=(max_upper << 4) | low,
            fullva=((1 << 64) - 16) | low,
            uop_fuOpType=0x8,
        )
        await run(_request(pipe_in=pipe))

    # unalignHead=0 and valid=0 cases: tail valid must be 0, formulas still apply
    await run(
        _request(
            pipe_in=_pipe_in(
                noQuery=1,
                unalignHead=0,
                vaddr=base_vaddr | 12,
                fullva=0x0000_1234_5678_900C,
                uop_fuOpType=0x2,
            )
        )
    )
    await run(
        _request(
            pipe_in=PipeInRequest(
                {
                    **_pipe_in(
                        valid=0,
                        noQuery=1,
                        unalignHead=1,
                        vaddr=base_vaddr | 15,
                        fullva=0x0000_1234_5678_900F,
                        uop_fuOpType=0x6,
                    ).as_dict()
                }
            )
        )
    )

    # killed head beat: tail valid/fields must not be kill-gated
    killed_pipe = _pipe_in(
        noQuery=1,
        unalignHead=1,
        vaddr=0x0000_0000_0000_1230 | 12,
        fullva=0x0000_0000_0000_123C,
        uop_fuOpType=0x2,
        uop_robIdx_flag=0,
        uop_robIdx_value=0x2A,
        uop_robIdx_isFormer=0,
        entrance=1,
    )
    killed_req = _request(
        pipe_in=killed_pipe,
        redirect=_redirect(
            valid=1,
            level=1,
            robIdx_flag=0,
            robIdx_value=0x2A,
            robIdx_isFormer=0,
        ),
    )
    killed_outcome = await run(killed_req)
    assert killed_outcome.snapshot["io_pipeOut_valid"] == 0
    assert killed_outcome.snapshot["io_unalignTail_valid"] == 1
    assert killed_outcome.snapshot["io_unalignTail_bits_mask"] == (
        (0xF << 12) >> 16 & 0x7FFF
    )

    # two idle beats let the redirect pipeline shift out, then a matching
    # probe confirms no residual kill
    for _ in range(2):
        await run(_request(pipe_in=PipeInRequest.idle()))
    probe_pipe = _pipe_in(
        noQuery=1,
        unalignHead=0,
        vaddr=0x0000_0000_0000_2000,
        fullva=0x0000_0000_0000_2000,
        uop_fuOpType=0x0,
        uop_robIdx_flag=0,
        uop_robIdx_value=0x2A,
        uop_robIdx_isFormer=0,
        entrance=1,
    )
    probe_outcome = await run(_request(pipe_in=probe_pipe))
    assert probe_outcome.snapshot["io_pipeOut_valid"] == 1
    assert probe_outcome.snapshot["io_uncacheForwardKill"] == 0
    assert state.next_valid == 0 and state.next_next_valid == 0

    # mask bit15 is always 0; low-4 non-zero case observed
    masks = [out.snapshot["io_unalignTail_bits_mask"] for out in outcomes]
    assert all(((mask >> 15) & 1) == 0 for mask in masks)
    assert any((mask & 0xF) != 0 for mask in masks)
    tail_vaddrs = {out.snapshot["io_unalignTail_bits_vaddr"] for out in outcomes}
    tail_fullvas = {out.snapshot["io_unalignTail_bits_fullva"] for out in outcomes}
    assert 0 in tail_vaddrs and 0 in tail_fullvas

    status, _, _ = await _drain_and_finish(env, state)
    assert status.cycles_checked == len(outcomes) + 2
    assert status.offered >= 1
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-TAIL-PASS")
async def test_sc_tail_pass(env):
    """S1-TAIL-PASS every exported tail field equals pipeIn, not kill-gated."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []

    def pattern_fields(pattern: str) -> dict[str, int]:
        fields = PipeInRequest.idle().as_dict()
        fields.update({"valid": 1, "noQuery": 1, "unalignHead": 1})
        for index, name in enumerate(TAIL_PASS_FIELDS):
            width = PipeInRequest.FIELD_WIDTHS[name]
            if pattern == "zero":
                value = 0
            elif pattern == "ones":
                value = (1 << width) - 1
            else:
                value = 0
                for bit in range(width):
                    if ((bit + index) & 1) == 0:
                        value |= 1 << bit
            fields[name] = value
        return fields

    def tail_pass_req(fields, redirect=None):
        pipe_in = PipeInRequest(fields)
        bypass = UncacheBypassResponse.idle()
        if pipe_in.uncacheReplay:
            bypass_fields = UncacheBypassResponse.idle().as_dict()
            bypass_fields.update(
                {"valid": 1, "paddr": 0x0000_7777_8888_9999}
            )
            bypass = UncacheBypassResponse(bypass_fields)
        return _request(pipe_in=pipe_in, redirect=redirect, bypass=bypass)

    def tail_pass_expected(pipe_in):
        tail = expected_tail(pipe_in)
        keys = ["io_unalignTail_valid"] + [
            f"io_unalignTail_bits_{name}" for name in TAIL_PASS_FIELDS
        ]
        return {key: tail[key] for key in keys}

    for pattern in ("zero", "ones", "alternating"):
        request = tail_pass_req(pattern_fields(pattern))
        expected = tail_pass_expected(request.pipe_in)
        outcome, state = await _run_custom_cycle(env, state, request, expected)
        outcomes.append(outcome)
        assert outcome.snapshot["io_pipeOut_valid"] == 1

    # killed head beat with all-zero pass fields and matching redirect
    killed_fields = pattern_fields("zero")
    killed_req = tail_pass_req(
        killed_fields,
        redirect=_redirect(
            valid=1,
            level=1,
            robIdx_flag=0,
            robIdx_value=0x00,
            robIdx_isFormer=0,
        ),
    )
    post_state = advance_redirect(state, killed_req.redirect)
    expected = expected_control_cycle(killed_req, state, post_state)
    expected.update(tail_pass_expected(killed_req.pipe_in))
    killed_outcome = await env.cycle(killed_req, expected=expected)
    state = post_state
    outcomes.append(killed_outcome)
    assert killed_outcome.snapshot["io_pipeOut_valid"] == 0
    assert killed_outcome.snapshot["io_uncacheForwardKill"] == 1
    assert killed_outcome.snapshot["io_unalignTail_valid"] == 1

    # flush redirect pipeline with two idle beats, then bounded drain/finish
    for _ in range(2):
        idle_req = CycleRequest.idle()
        outcome, state = await _run_custom_cycle(
            env, state, idle_req, expected_idle_cycle()
        )
        outcomes.append(outcome)
    status, _, _ = await _drain_and_finish(env, state)
    assert status.cycles_checked == len(outcomes) + 2
    assert status.offered >= 1
    assert status.cancelled >= 1
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-REPLAY")
async def test_sc_replay(env):
    """S1-REPLAY shouldFastReplay condition combinations with bp fixed to 0."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []
    last_written = None

    def replay_req(
        *,
        valid=1,
        unalign_head=1,
        no_query=0,
        ready=0,
        tlb_valid=1,
        miss=0,
        pf=0,
        af=0,
        gpf=0,
        redirect=None,
    ):
        pipe = _pipe_in(
            valid=valid,
            noQuery=no_query,
            unalignHead=unalign_head,
            uncacheReplay=0,
            accessType_instrType=0,
            accessType_pftType=0,
            uop_robIdx_flag=0,
            uop_robIdx_value=0x44,
            uop_robIdx_isFormer=0,
            entrance=1,
        )
        tlb = _tlb_resp(
            valid=tlb_valid,
            miss=miss,
            excp_0_pf_ld=pf,
            excp_0_af_ld=af,
            excp_0_gpf_ld=gpf,
        )
        base = _request(pipe_in=pipe, tlb=tlb, redirect=redirect)
        ready_fields = base.unalign_tail_ready.as_dict()
        ready_fields["ready"] = ready
        return replace(base, unalign_tail_ready=type(base.unalign_tail_ready)(ready_fields))

    async def run(request):
        nonlocal state, last_written
        if request.pipe_in.valid:
            expected_value = expected_should_fast_replay(request)
            last_written = expected_value
        else:
            assert last_written is not None
            expected_value = last_written
        extra = {"io_pipeOut_bits_shouldFastReplay": expected_value}
        outcome, state = await _run_control_cycle(env, state, request, extra)
        outcomes.append(outcome)
        return outcome

    # base true + valid=0 hold (formula would be 0, register must hold 1)
    out_true = await run(replay_req())
    assert out_true.snapshot["io_pipeOut_bits_shouldFastReplay"] == 1
    out_hold = await run(replay_req(valid=0, no_query=1, tlb_valid=0))
    assert out_hold.snapshot["io_pipeOut_bits_shouldFastReplay"] == 1

    # ready / unalignHead false
    await run(replay_req(ready=1))
    await run(replay_req(unalign_head=0))

    # tlbMiss: noQuery=0 and noQuery=1 (not gated by noQuery)
    await run(replay_req(miss=1, no_query=0, tlb_valid=1))
    await run(replay_req(miss=1, no_query=1, tlb_valid=1))

    # tlbResp.valid=0 with miss=1 and noQuery=1: tlbMiss=0, accepted
    out_miss_novalid = await run(
        replay_req(miss=1, no_query=1, tlb_valid=0)
    )
    assert out_miss_novalid.snapshot["io_pipeOut_bits_shouldFastReplay"] == 1

    # tlbException individual pf/af/gpf with tlbHit
    await run(replay_req(pf=1))
    await run(replay_req(af=1))
    await run(replay_req(gpf=1))

    # noQuery=1 disables tlbHit -> exception bits do not block fast replay
    await run(replay_req(no_query=1, tlb_valid=1, pf=1))
    await run(replay_req(no_query=1, tlb_valid=0, miss=0, af=1))
    await run(replay_req(no_query=1, tlb_valid=0, miss=0, gpf=1))

    # kill-independent payload write: current redirect kills pipeOutValid but
    # shouldFastReplay is still written with the combinational value 1
    kill_redirect = _redirect(
        valid=1,
        level=1,
        robIdx_flag=0,
        robIdx_value=0x44,
        robIdx_isFormer=0,
    )
    out_killed = await run(replay_req(redirect=kill_redirect))
    assert out_killed.snapshot["io_pipeOut_valid"] == 0
    assert out_killed.snapshot["io_uncacheForwardKill"] == 1
    assert out_killed.snapshot["io_pipeOut_bits_shouldFastReplay"] == 1

    # flush redirect state with two valid=0 beats (payload holds 1)
    for _ in range(2):
        out_flush = await run(replay_req(valid=0, no_query=1, tlb_valid=0))
        assert out_flush.snapshot["io_pipeOut_bits_shouldFastReplay"] == 1
    assert state.next_valid == 0 and state.next_next_valid == 0

    replay_values = {
        out.snapshot["io_pipeOut_bits_shouldFastReplay"] for out in outcomes
    }
    assert replay_values == {0, 1}
    status, _, _ = await _drain_and_finish(
        env,
        state,
        hold={"io_pipeOut_bits_shouldFastReplay": last_written},
    )
    assert status.cycles_checked == len(outcomes) + 2
    assert status.offered >= 1
    assert status.cancelled >= 1
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-PERF")
async def test_sc_perf(env):
    """S1-PERF two-stage shift pulses for perf_0/perf_1 with 6-bit zero upper."""

    await env.reset()
    state = initial_redirect_state()
    outcomes = []
    history: list[tuple[int, int]] = []

    def perf_req(valid: int, miss: int, tlb_valid: int):
        pipe = _pipe_in(
            valid=valid,
            noQuery=1,
            unalignHead=0,
            accessType_instrType=0,
            accessType_pftType=0,
            uop_robIdx_flag=0,
            uop_robIdx_value=0,
            uop_robIdx_isFormer=0,
            entrance=0,
        )
        tlb = _tlb_resp(valid=tlb_valid, miss=miss)
        return _request(pipe_in=pipe, tlb=tlb)

    patterns = [
        (1, 0, 1),  # valid=1 miss=0 tlbResp.valid=1
        (1, 1, 1),  # valid=1 miss=1 tlbResp.valid=1
        (0, 1, 1),  # valid=0 miss=1 (shifts in 0)
        (1, 1, 0),  # valid=1 miss=1 tlbResp.valid=0 (distinguishing: miss bit direct)
        (1, 0, 0),  # valid=1 miss=0 tlbResp.valid=0
        (0, 0, 0),  # empty beat: shift-in 0 not hold
        (1, 1, 0),  # valid=1 miss=1 tlbResp.valid=0 again
        (1, 0, 1),  # valid=1 miss=0
        (0, 1, 0),  # valid=0 miss=1 tlbResp.valid=0
        (0, 0, 0),  # trailing idle
        (0, 0, 0),  # trailing idle
    ]

    for index, (valid, miss, tlb_valid) in enumerate(patterns):
        request = perf_req(valid, miss, tlb_valid)
        post_state = advance_redirect(state, request.redirect)
        expected = expected_control_cycle(request, state, post_state)
        if index >= 2:
            prev_valid, prev_miss = history[index - 1]
            expected.update(expected_perf(prev_valid, prev_miss))
        outcome = await env.cycle(request, expected=expected)
        outcomes.append(outcome)
        history.append((valid, miss))
        state = post_state

    # Upper bits of the 6-bit perf outputs are always zero.
    for outcome in outcomes[2:]:
        assert (outcome.snapshot["io_perf_0_value"] >> 1) == 0
        assert (outcome.snapshot["io_perf_1_value"] >> 1) == 0
    perf0_values = {out.snapshot["io_perf_0_value"] for out in outcomes[2:]}
    perf1_values = {out.snapshot["io_perf_1_value"] for out in outcomes[2:]}
    assert perf0_values == {0, 1}
    assert perf1_values == {0, 1}
    assert state.next_valid == 0 and state.next_next_valid == 0

    status, _, _ = await _drain_and_finish(env, state)
    assert status.cycles_checked == len(outcomes) + 2
    assert status.offered >= 1
    assert status.outstanding == ()
