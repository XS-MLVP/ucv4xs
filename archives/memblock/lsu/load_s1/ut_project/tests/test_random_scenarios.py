"""Constrained-random real-DUT scenarios for LoadUnitS1 (stage 17).

Each test draws legal transactions from a deterministic RNG seeded by the
requested native seed (--toffee-ut-seed), drives them through the shared
LoadUnitS1Env transaction environment, compares against the independent
candidate oracle in model.py, and settles per-uid obligations with a bounded
drain.  Random draws are used only where they genuinely add input, history or
combination space; scenarios that are finite/small or lack an independent
oracle are recorded as not-applicable in the stage evidence review.
"""

from __future__ import annotations

import random
from dataclasses import replace

import pytest

from model import (
    TAIL_PASS_FIELDS,
    advance_redirect,
    clear_redirect_valid,
    expected_active_cycle,
    expected_control_cycle,
    expected_idle_cycle,
    expected_perf,
    initial_redirect_state,
)
from transactions import (
    CsrTriggerConfig,
    CsrTriggerSlot,
    CycleRequest,
    PipeInRequest,
    RedirectRequest,
    TlbResponse,
    UnalignTailReady,
    UncacheBypassResponse,
)


def _seed(request) -> int:
    seed = int(request.config.getoption("--toffee-ut-seed"))
    props = dict(request.node.user_properties)
    assert props.get("toffee_ut_seed") == seed, (
        "native fixture declared seed does not match requested seed"
    )
    return seed


def _rng(seed: int, label: str) -> random.Random:
    return random.Random(f"{seed}:{label}")


def _rand_bits(rng: random.Random, width: int) -> int:
    return rng.getrandbits(width)


def _pipe_fields(**overrides) -> PipeInRequest:
    fields = PipeInRequest.idle().as_dict()
    fields.update({"valid": 1, "noQuery": 1})
    fields.update(overrides)
    return PipeInRequest(fields)


def _tlb_fields(**overrides) -> TlbResponse:
    fields = TlbResponse.idle().as_dict()
    fields.update(overrides)
    return TlbResponse(fields)


def _redirect_fields(**overrides) -> RedirectRequest:
    fields = RedirectRequest.idle().as_dict()
    fields.update(overrides)
    return RedirectRequest(fields)


def _bypass_fields(**overrides) -> UncacheBypassResponse:
    fields = UncacheBypassResponse.idle().as_dict()
    fields.update(overrides)
    return UncacheBypassResponse(fields)


def _request(**channels) -> CycleRequest:
    return replace(CycleRequest.idle(), **channels)


def _matching_redirect(pipe_in: PipeInRequest) -> RedirectRequest:
    return _redirect_fields(
        valid=1,
        level=1,
        robIdx_flag=pipe_in.uop_robIdx_flag,
        robIdx_value=pipe_in.uop_robIdx_value,
        robIdx_isFormer=pipe_in.uop_robIdx_isFormer,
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
    enables,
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


async def _run_cycle(env, state, request: CycleRequest, *, expected=None):
    post_state = advance_redirect(state, request.redirect)
    if expected is None:
        if request.pipe_in.valid:
            expected = expected_active_cycle(request, state, post_state)
        else:
            expected = expected_idle_cycle()
    outcome = await env.cycle(request, expected=expected)
    return outcome, post_state


async def _drain_and_finish(env, state, *, cycles: int = 2):
    for _ in range(cycles):
        request = CycleRequest.idle()
        outcome, state = await _run_cycle(env, state, request)
        assert outcome.response.valid == 0
    status = await env.finish(timeout_cycles=10)
    assert status.outstanding == ()
    assert status.offered == status.cancelled + status.accepted
    assert status.accepted == status.completed
    return status, state


@pytest.mark.random
@pytest.mark.scenario("SC-KILL-BOUNDARY")
async def test_random_kill_boundary_sequence(env, request):
    """Random ROB-index/redirect histories exercise the S1-KILL boundary predicate."""

    seed = _seed(request)
    rng = _rng(seed, "SC-KILL-BOUNDARY")
    await env.reset()
    state = initial_redirect_state()
    kill_values = set()
    offered = 0
    for index in range(24):
        rob_width = PipeInRequest.FIELD_WIDTHS["uop_robIdx_value"]
        max_rob = (1 << rob_width) - 1
        edge_values = (0, 1, max_rob >> 1, max_rob - 1, max_rob)
        r_valid = rng.randint(0, 1)
        r_flag = rng.randint(0, 1)
        r_value = rng.choice(edge_values + (rng.randint(0, max_rob),))
        r_former = rng.randint(0, 1)
        level = rng.randint(0, 1)
        if r_valid and rng.random() < 0.5:
            pi_flag, pi_value = r_flag, r_value
        else:
            pi_flag = rng.randint(0, 1)
            pi_value = rng.choice(edge_values + (rng.randint(0, max_rob),))
        pi_former = rng.randint(0, 1)
        entrance = rng.choice((0, 1, 0x20, 0x21, 0x40, 0x41, 0x60, 0x61))
        pipe = _pipe_fields(
            uop_robIdx_flag=pi_flag,
            uop_robIdx_value=pi_value,
            uop_robIdx_isFormer=pi_former,
            entrance=entrance,
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
        )
        redirect = _redirect_fields(
            valid=r_valid,
            level=level,
            robIdx_flag=r_flag,
            robIdx_value=r_value,
            robIdx_isFormer=r_former,
        )
        if index % 7 == 3:
            req = _request(pipe_in=PipeInRequest.idle(), redirect=redirect)
        else:
            req = _request(pipe_in=pipe, redirect=redirect)
        outcome, state = await _run_cycle(env, state, req)
        kill_values.add(outcome.snapshot["io_uncacheForwardKill"])
        offered += int(outcome.offered)
    assert kill_values == {0, 1}
    assert offered >= 1
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 26
    assert state.next_valid == 0 and state.next_next_valid == 0


@pytest.mark.random
@pytest.mark.scenario("SC-REDIR-PIPE")
async def test_random_redirect_pipeline_sequence(env, request):
    """Random redirect valid/bits sequences plus midstream reset clear stale kills."""

    seed = _seed(request)
    rng = _rng(seed, "SC-REDIR-PIPE")
    await env.reset()
    state = initial_redirect_state()
    old_bits = _redirect_fields(
        valid=1, level=1, robIdx_flag=1, robIdx_value=0x5A, robIdx_isFormer=1
    )
    old_pipe = _pipe_fields(
        uop_robIdx_flag=1,
        uop_robIdx_value=0x5A,
        uop_robIdx_isFormer=0,
        entrance=1,
    )
    for index in range(10):
        redirect = _redirect_fields(
            valid=rng.randint(0, 1),
            level=rng.randint(0, 1),
            robIdx_flag=rng.randint(0, 1),
            robIdx_value=_rand_bits(rng, RedirectRequest.FIELD_WIDTHS["robIdx_value"]),
            robIdx_isFormer=rng.randint(0, 1),
        )
        pipe = _pipe_fields(
            uop_robIdx_flag=rng.randint(0, 1),
            uop_robIdx_value=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["uop_robIdx_value"]),
            uop_robIdx_isFormer=rng.randint(0, 1),
            entrance=rng.randint(0, 1),
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
        )
        if index == 4:
            redirect = old_bits
            pipe = old_pipe
        outcome, state = await _run_cycle(
            env, state, _request(pipe_in=pipe, redirect=redirect)
        )
    record = await env.reset(hold_cycles=1)
    expected_idle = expected_idle_cycle()
    for snapshot in (record["asserted"], record["edges"][0], record["released"]):
        for port, value in expected_idle.items():
            assert snapshot[port] == value, (
                f"reset snapshot mismatch on {port}: expected={value} "
                f"actual={snapshot[port]}"
            )
    state = clear_redirect_valid(state)
    assert state.next_valid == 0 and state.next_next_valid == 0
    probe_outcome, state = await _run_cycle(
        env, state, _request(pipe_in=old_pipe)
    )
    assert probe_outcome.snapshot["io_pipeOut_valid"] == 1
    assert probe_outcome.snapshot["io_uncacheForwardKill"] == 0
    for _ in range(8):
        redirect = _redirect_fields(
            valid=rng.randint(0, 1),
            level=rng.randint(0, 1),
            robIdx_flag=rng.randint(0, 1),
            robIdx_value=_rand_bits(rng, RedirectRequest.FIELD_WIDTHS["robIdx_value"]),
            robIdx_isFormer=rng.randint(0, 1),
        )
        pipe = _pipe_fields(
            uop_robIdx_flag=rng.randint(0, 1),
            uop_robIdx_value=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["uop_robIdx_value"]),
            uop_robIdx_isFormer=rng.randint(0, 1),
            entrance=rng.randint(0, 1),
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
        )
        outcome, state = await _run_cycle(
            env, state, _request(pipe_in=pipe, redirect=redirect)
        )
    status, state = await _drain_and_finish(env, state)
    assert status.offered >= 1
    assert state.next_valid == 0 and state.next_next_valid == 0


@pytest.mark.random
@pytest.mark.scenario("SC-TLB-MERGE")
async def test_random_tlb_merge_fields(env, request):
    """Random TLB fields and noQuery/miss combinations exercise S1-TLB merge."""

    seed = _seed(request)
    rng = _rng(seed, "SC-TLB-MERGE")
    await env.reset()
    state = initial_redirect_state()
    access_results = set()
    pbmt_values = set()
    for index in range(20):
        if index % 4 == 0:
            no_query, tlb_valid, miss = 1, rng.randint(0, 1), rng.randint(0, 1)
        elif index % 4 == 1:
            no_query, tlb_valid, miss = 0, 1, 0
        elif index % 4 == 2:
            no_query, tlb_valid, miss = 0, 1, 1
        else:
            no_query = rng.randint(0, 1)
            tlb_valid = 1 if not no_query else rng.randint(0, 1)
            miss = rng.randint(0, 1)
        pipe = _pipe_fields(
            valid=1,
            noQuery=no_query,
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            fullva=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["fullva"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
        )
        tlb = _tlb_fields(
            valid=tlb_valid,
            miss=miss,
            fullva=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["fullva"]),
            gpaddr_0=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["gpaddr_0"]),
            paddr_0=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_0"]),
            paddr_1=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_1"]),
            pbmt_0=rng.randint(0, 3),
            excp_0_vaNeedExt=rng.randint(0, 1),
            excp_0_isHyper=rng.randint(0, 1),
            excp_0_gpf_ld=rng.randint(0, 1),
            excp_0_pf_ld=rng.randint(0, 1),
            excp_0_af_ld=rng.randint(0, 1),
            isForVSnonLeafPTE=rng.randint(0, 1),
        )
        outcome, state = await _run_cycle(
            env, state, _request(pipe_in=pipe, tlb_resp=tlb)
        )
        access_results.add(outcome.response.tlbAccessResult)
        pbmt_values.add(outcome.response.pbmt)
    assert access_results == {1, 2, 4}
    assert pbmt_values <= {0, 1, 2, 3}
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 22


@pytest.mark.random
@pytest.mark.scenario("SC-EXC-FLAGS")
async def test_random_exception_flags_and_tail_subset(env, request):
    """Random TLB exception bits, pass-through exception bits and kill beats."""

    seed = _seed(request)
    rng = _rng(seed, "SC-EXC-FLAGS")
    await env.reset()
    state = initial_redirect_state()
    exception_triples = set()
    for index in range(20):
        if index % 5 == 0:
            no_query, tlb_valid, miss = 0, 1, 0
            pf, af, gpf = 1, rng.randint(0, 1), rng.randint(0, 1)
        elif index % 5 == 1:
            no_query, tlb_valid, miss = 1, rng.randint(0, 1), rng.randint(0, 1)
            pf, af, gpf = rng.randint(0, 1), rng.randint(0, 1), rng.randint(0, 1)
        else:
            no_query = rng.randint(0, 1)
            tlb_valid = 1 if not no_query else rng.randint(0, 1)
            miss = rng.randint(0, 1)
            pf, af, gpf = (rng.randint(0, 1) for _ in range(3))
        bits = {bit: rng.randint(0, 1) for bit in (23, 19, 15, 7, 6)}
        pipe = _pipe_fields(
            valid=1,
            noQuery=no_query,
            unalignHead=rng.randint(0, 1),
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
            **{f"uop_exceptionVec_{bit}": value for bit, value in bits.items()},
        )
        tlb = _tlb_fields(
            valid=tlb_valid,
            miss=miss,
            excp_0_pf_ld=pf,
            excp_0_af_ld=af,
            excp_0_gpf_ld=gpf,
            excp_0_vaNeedExt=rng.randint(0, 1),
            excp_0_isHyper=rng.randint(0, 1),
            isForVSnonLeafPTE=rng.randint(0, 1),
        )
        redirect = (
            _matching_redirect(pipe) if rng.random() < 0.25 else RedirectRequest.idle()
        )
        outcome, state = await _run_cycle(
            env,
            state,
            _request(pipe_in=pipe, tlb_resp=tlb, redirect=redirect),
        )
        for bit, value in bits.items():
            assert (
                outcome.snapshot[f"io_unalignTail_bits_uop_exceptionVec_{bit}"]
                == value
            )
        exception_triples.add(
            (
                outcome.response.uop_exceptionVec_13,
                outcome.response.uop_exceptionVec_5,
                outcome.response.uop_exceptionVec_21,
            )
        )
    assert (0, 0, 0) in exception_triples
    assert any(any(item) for item in exception_triples)
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 22


@pytest.mark.random
@pytest.mark.scenario("SC-TRIG-SCALAR")
async def test_random_trigger_scalar_matches(env, request):
    """Random scalar trigger configs, addresses, match types and action upgrades."""

    seed = _seed(request)
    rng = _rng(seed, "SC-TRIG-SCALAR")
    await env.reset()
    state = initial_redirect_state()
    trigger_values = set()
    for index in range(24):
        mode = index % 4
        no_query = 0 if mode in (0, 1) else rng.randint(0, 1)
        tlb_valid = 1 if not no_query else rng.randint(0, 1)
        vaddr50 = rng.getrandbits(50)
        fullva = (rng.getrandbits(14) << 50) | vaddr50
        pipe = _pipe_fields(
            valid=1,
            noQuery=no_query,
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
            accessType_instrType=0 if mode in (0, 1, 2) else rng.choice((0, 4)),
            accessType_pftType=0,
            uop_fuOpType=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["uop_fuOpType"]),
        )
        tlb = _tlb_fields(
            valid=tlb_valid,
            miss=0 if mode in (0, 1) else rng.randint(0, 1),
            fullva=fullva,
            paddr_0=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_0"]),
            paddr_1=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_1"]),
        )
        if mode == 0:
            slots = [
                _slot(match_type=0, action=1, tdata2=vaddr50),
                _slot(select=1),
                _slot(select=1),
                _slot(select=1),
            ]
            enables = [1, 0, 0, 0]
            csr = _csr(slots, enables)
        elif mode == 1:
            slots = [
                _slot(match_type=0, action=0, tdata2=vaddr50),
                _slot(select=1),
                _slot(select=1),
                _slot(select=1),
            ]
            enables = [1, 0, 0, 0]
            csr = _csr(slots, enables, raise_bp_exp=1)
        elif mode == 2:
            slots = [_slot(select=1) for _ in range(4)]
            enables = [0, 0, 0, 0]
            csr = _csr(slots, enables)
        else:
            slots = []
            enables = []
            for _ in range(4):
                match_type = rng.choice((0, 2, 3))
                if rng.random() < 0.6:
                    target = (
                        vaddr50 + rng.choice((0, 1, -1, rng.randint(1, 1 << 20)))
                    ) & ((1 << 50) - 1)
                else:
                    target = rng.getrandbits(50)
                tdata2 = (rng.getrandbits(14) << 50) | target
                slots.append(
                    _slot(
                        match_type=match_type,
                        select=rng.randint(0, 1),
                        action=rng.randint(0, 1),
                        load=rng.randint(0, 1),
                        tdata2=tdata2,
                    )
                )
                enables.append(rng.randint(0, 1))
            csr = _csr(
                slots,
                enables,
                debug_mode=rng.randint(0, 1),
                raise_bp_exp=rng.randint(0, 1),
            )
        outcome, state = await _run_cycle(
            env,
            state,
            _request(pipe_in=pipe, tlb_resp=tlb, csr_trigger=csr),
        )
        trigger_values.add(outcome.response.uop_trigger)
    assert trigger_values <= {0xF, 0x1, 0xA}
    assert {0xF, 0x1, 0xA} <= trigger_values
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 26


@pytest.mark.random
@pytest.mark.scenario("SC-TRIG-VECTOR")
async def test_random_trigger_vector_matches(env, request):
    """Random vector unit-stride trigger high-address/mask/isPrf/action draws."""

    seed = _seed(request)
    rng = _rng(seed, "SC-TRIG-VECTOR")
    await env.reset()
    state = initial_redirect_state()
    trigger_values = set()
    for index in range(24):
        mode = index % 4
        no_query = 0 if mode in (0, 1) else rng.randint(0, 1)
        tlb_valid = 1 if not no_query else rng.randint(0, 1)
        vaddr50 = rng.getrandbits(50)
        fullva = (rng.getrandbits(14) << 50) | vaddr50
        low_nibble = rng.randint(0, 15)
        mask = _rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"])
        if mode in (0, 1):
            mask |= 1 << low_nibble
        fu_width = PipeInRequest.FIELD_WIDTHS["uop_fuOpType"]
        fu_op = _rand_bits(rng, fu_width) & ~(0b11 << 5)
        instr_type = 0b0010 | (rng.randint(0, 1) << 2)
        pipe = _pipe_fields(
            valid=1,
            noQuery=no_query,
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            mask=mask,
            accessType_instrType=instr_type,
            accessType_pftType=0,
            uop_fuOpType=fu_op,
        )
        tlb = _tlb_fields(
            valid=tlb_valid,
            miss=0 if mode in (0, 1) else rng.randint(0, 1),
            fullva=fullva,
            paddr_0=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_0"]),
            paddr_1=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_1"]),
        )
        hit_target = (vaddr50 & ~0xF) | low_nibble
        miss_target = ((vaddr50 ^ (1 << 12)) & ~0xF) | low_nibble
        if mode == 0:
            slots = [
                _slot(match_type=0, action=1, tdata2=hit_target),
                _slot(select=1),
                _slot(select=1),
                _slot(select=1),
            ]
            enables = [1, 0, 0, 0]
            csr = _csr(slots, enables)
        elif mode == 1:
            slots = [
                _slot(match_type=0, action=0, tdata2=hit_target),
                _slot(select=1),
                _slot(select=1),
                _slot(select=1),
            ]
            enables = [1, 0, 0, 0]
            csr = _csr(slots, enables, raise_bp_exp=1)
        elif mode == 2:
            slots = [_slot(select=1) for _ in range(4)]
            enables = [0, 0, 0, 0]
            csr = _csr(slots, enables)
        else:
            slots = []
            enables = []
            for _ in range(4):
                target = hit_target if rng.random() < 0.5 else miss_target
                slots.append(
                    _slot(
                        match_type=rng.choice((0, 2, 3)),
                        select=rng.randint(0, 1),
                        action=rng.randint(0, 1),
                        load=rng.randint(0, 1),
                        tdata2=target,
                    )
                )
                enables.append(rng.randint(0, 1))
            csr = _csr(
                slots,
                enables,
                debug_mode=rng.randint(0, 1),
                raise_bp_exp=rng.randint(0, 1),
            )
        outcome, state = await _run_cycle(
            env,
            state,
            _request(pipe_in=pipe, tlb_resp=tlb, csr_trigger=csr),
        )
        trigger_values.add(outcome.response.uop_trigger)
    assert trigger_values <= {0xF, 0x1, 0xA}
    assert {0xF, 0x1, 0xA} <= trigger_values
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 26


@pytest.mark.random
@pytest.mark.scenario("SC-TRIG-CHAIN")
async def test_random_trigger_chain_combinations(env, request):
    """Random legal chain0/timing/slot-hit combinations for S1-TRIG chain rules."""

    seed = _seed(request)
    rng = _rng(seed, "SC-TRIG-CHAIN")
    await env.reset()
    state = initial_redirect_state()
    trigger_values = set()
    for index in range(24):
        mode = index % 4
        no_query = 0 if mode in (0, 1, 2) else rng.randint(0, 1)
        tlb_valid = 1 if not no_query else rng.randint(0, 1)
        vaddr50 = rng.getrandbits(50)
        fullva = (rng.getrandbits(14) << 50) | vaddr50
        pipe = _pipe_fields(
            valid=1,
            noQuery=no_query,
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
            accessType_instrType=0,
            accessType_pftType=0,
            uop_fuOpType=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["uop_fuOpType"]),
        )
        tlb = _tlb_fields(
            valid=tlb_valid,
            miss=0 if mode in (0, 1, 2) else rng.randint(0, 1),
            fullva=fullva,
            paddr_0=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_0"]),
            paddr_1=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_1"]),
        )
        hit = vaddr50
        miss = (vaddr50 ^ (1 << 20)) & ((1 << 50) - 1)
        timing = rng.randint(0, 1)
        if mode == 0:
            slots = [
                _slot(match_type=0, chain=1, timing=timing, action=0, tdata2=hit),
                _slot(match_type=0, chain=0, timing=timing, action=1, tdata2=hit),
                _slot(select=1),
                _slot(select=1),
            ]
            enables = [1, 1, 0, 0]
            csr = _csr(slots, enables)
        elif mode == 1:
            slots = [
                _slot(match_type=0, chain=1, timing=timing, action=0, tdata2=hit),
                _slot(match_type=0, chain=0, timing=timing ^ 1, action=1, tdata2=hit),
                _slot(select=1),
                _slot(select=1),
            ]
            enables = [1, 1, 0, 0]
            csr = _csr(slots, enables)
        elif mode == 2:
            slots = [
                _slot(match_type=0, chain=1, timing=timing, action=0, tdata2=hit),
                _slot(match_type=0, chain=0, timing=timing, action=1, tdata2=miss),
                _slot(select=1),
                _slot(select=1),
            ]
            enables = [1, 1, 0, 0]
            csr = _csr(slots, enables)
        else:
            slots = []
            enables = []
            chain0 = rng.randint(0, 1)
            for slot_index in range(4):
                target = hit if rng.random() < 0.5 else miss
                slots.append(
                    _slot(
                        match_type=rng.choice((0, 2, 3)),
                        select=rng.randint(0, 1),
                        timing=rng.randint(0, 1),
                        action=rng.randint(0, 1),
                        chain=chain0 if slot_index == 0 else 0,
                        load=rng.randint(0, 1),
                        tdata2=target,
                    )
                )
                enables.append(rng.randint(0, 1))
            csr = _csr(
                slots,
                enables,
                debug_mode=rng.randint(0, 1),
                raise_bp_exp=rng.randint(0, 1),
            )
        outcome, state = await _run_cycle(
            env,
            state,
            _request(pipe_in=pipe, tlb_resp=tlb, csr_trigger=csr),
        )
        trigger_values.add(outcome.response.uop_trigger)
    assert trigger_values <= {0xF, 0x1, 0xA}
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 26


@pytest.mark.random
@pytest.mark.scenario("SC-TAIL-ADDR-MASK")
async def test_random_tail_address_mask(env, request):
    """Random next-line address/mask wrap draws for S1-TAIL."""

    seed = _seed(request)
    rng = _rng(seed, "SC-TAIL-ADDR-MASK")
    await env.reset()
    state = initial_redirect_state()
    mask_low_nonzero = False
    wrap_seen = False
    for index in range(24):
        unalign = rng.randint(0, 1)
        low = rng.choice((0, 1, 2, 7, 8, 12, 13, 14, 15))
        if index % 6 == 0:
            vaddr_upper = (1 << 46) - 1
            fullva_upper = (1 << 60) - 1
            low = 15
        elif index % 6 == 1:
            vaddr_upper = 0
            fullva_upper = 0
            low = 0
        else:
            vaddr_upper = rng.choice(
                (0, 1, (1 << 46) - 2, (1 << 46) - 1, rng.getrandbits(46))
            )
            fullva_upper = rng.choice(
                (0, 1, (1 << 60) - 2, (1 << 60) - 1, rng.getrandbits(60))
            )
        vaddr = ((vaddr_upper & ((1 << 46) - 1)) << 4) | low
        fullva = ((fullva_upper & ((1 << 60) - 1)) << 4) | low
        fu_op = _rand_bits(rng, PipeInRequest.FIELD_WIDTHS["uop_fuOpType"])
        if index % 6 == 0:
            fu_op |= 0x8
        pipe = _pipe_fields(
            valid=1,
            noQuery=1,
            unalignHead=unalign,
            vaddr=vaddr,
            fullva=fullva,
            uop_fuOpType=fu_op,
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
        )
        redirect = (
            _matching_redirect(pipe) if rng.random() < 0.25 else RedirectRequest.idle()
        )
        outcome, state = await _run_cycle(
            env, state, _request(pipe_in=pipe, redirect=redirect)
        )
        assert outcome.snapshot["io_unalignTail_valid"] == int(bool(unalign))
        if (outcome.snapshot["io_unalignTail_bits_mask"] & 0xF) != 0:
            mask_low_nonzero = True
        if vaddr_upper == (1 << 46) - 1 and low == 15:
            wrap_seen = True
    assert mask_low_nonzero is True
    assert wrap_seen is True
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 26


@pytest.mark.random
@pytest.mark.scenario("SC-TAIL-PASS")
async def test_random_tail_passthrough_fields(env, request):
    """Random values for every exported tail pass-through field."""

    seed = _seed(request)
    rng = _rng(seed, "SC-TAIL-PASS")
    await env.reset()
    state = initial_redirect_state()
    for index in range(16):
        fields = PipeInRequest.idle().as_dict()
        fields.update({"valid": 1, "noQuery": 1, "unalignHead": 1})
        for name in TAIL_PASS_FIELDS:
            width = PipeInRequest.FIELD_WIDTHS[name]
            if index % 4 == 0:
                value = 0
            elif index % 4 == 1:
                value = (1 << width) - 1
            else:
                value = _rand_bits(rng, width)
            fields[name] = value
        if (fields["accessType_instrType"] & 4) and (
            fields["accessType_pftType"] & 2
        ):
            fields["accessType_pftType"] &= ~2
        pipe = PipeInRequest(fields)
        bypass = (
            _bypass_fields(
                valid=1, paddr=_rand_bits(rng, UncacheBypassResponse.FIELD_WIDTHS["paddr"])
            )
            if pipe.uncacheReplay
            else UncacheBypassResponse.idle()
        )
        redirect = (
            _matching_redirect(pipe) if rng.random() < 0.25 else RedirectRequest.idle()
        )
        outcome, state = await _run_cycle(
            env,
            state,
            _request(pipe_in=pipe, redirect=redirect, uncache_bypass=bypass),
        )
        for name in TAIL_PASS_FIELDS:
            assert outcome.snapshot[f"io_unalignTail_bits_{name}"] == pipe[name]
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 18


@pytest.mark.random
@pytest.mark.scenario("SC-META")
async def test_random_meta_mapping(env, request):
    """Random paddr/replay/flags/kill combinations for S1-META and paddr paths."""

    seed = _seed(request)
    rng = _rng(seed, "SC-META")
    await env.reset()
    state = initial_redirect_state()
    for index in range(20):
        uncache = rng.randint(0, 1)
        nc = rng.randint(0, 1)
        no_query = rng.randint(0, 1)
        tlb_valid = 1 if not no_query else rng.randint(0, 1)
        pipe = _pipe_fields(
            valid=1,
            noQuery=no_query,
            uncacheReplay=uncache,
            ncReplay=nc,
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
            uop_fuOpType=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["uop_fuOpType"]),
            uop_fpWen=rng.randint(0, 1),
            unalignHead=rng.randint(0, 1),
        )
        if uncache or rng.random() < 0.3:
            bypass = _bypass_fields(
                valid=1, paddr=_rand_bits(rng, UncacheBypassResponse.FIELD_WIDTHS["paddr"])
            )
        else:
            bypass = UncacheBypassResponse.idle()
        tlb = _tlb_fields(
            valid=tlb_valid,
            miss=rng.randint(0, 1),
            paddr_0=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_0"]),
            paddr_1=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["paddr_1"]),
            fullva=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["fullva"]),
            gpaddr_0=_rand_bits(rng, TlbResponse.FIELD_WIDTHS["gpaddr_0"]),
            pbmt_0=rng.randint(0, 3),
        )
        redirect = (
            _matching_redirect(pipe) if rng.random() < 0.25 else RedirectRequest.idle()
        )
        outcome, state = await _run_cycle(
            env,
            state,
            _request(
                pipe_in=pipe,
                tlb_resp=tlb,
                uncache_bypass=bypass,
                redirect=redirect,
            ),
        )
        assert outcome.snapshot["io_dataPathMeta_bits_isNCReplay"] == int(
            bool(uncache and nc)
        )
        assert outcome.snapshot["io_dataPathMeta_bits_isMMIOReplay"] == int(
            bool(uncache and not nc)
        )
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 22


@pytest.mark.random
@pytest.mark.scenario("SC-PREF")
async def test_random_prefetch_encoding_combinations(env, request):
    """Random entrance/accessType encodings in the non-extension active domain."""

    seed = _seed(request)
    rng = _rng(seed, "SC-PREF")
    await env.reset()
    state = initial_redirect_state()
    hint_values = set()
    sw_valid_values = set()
    for index in range(20):
        valid = 0 if index % 5 == 4 else 1
        entrance = (rng.randint(0, 3) << 5) | rng.choice((0, 1))
        instr_type = rng.choice((0, 4))
        pft_type = rng.randint(0, 3)
        if (instr_type & 4) and (pft_type & 2):
            pft_type &= ~2
        pipe = _pipe_fields(
            valid=valid,
            noQuery=1,
            entrance=entrance,
            accessType_instrType=instr_type,
            accessType_pftType=pft_type,
            vaddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["vaddr"]),
            paddr=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["paddr"]),
            mask=_rand_bits(rng, PipeInRequest.FIELD_WIDTHS["mask"]),
        )
        redirect = (
            _matching_redirect(pipe) if rng.random() < 0.25 else RedirectRequest.idle()
        )
        outcome, state = await _run_cycle(
            env, state, _request(pipe_in=pipe, redirect=redirect)
        )
        hint_values.add(outcome.snapshot["io_prefetchTrainHint"])
        sw_valid_values.add(outcome.snapshot["io_swInstrPrefetch_valid"])
    assert hint_values <= {0, 1}
    assert sw_valid_values <= {0, 1}
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 22


@pytest.mark.random
@pytest.mark.scenario("SC-PIPEOUT-PASS")
async def test_random_pipeout_passthrough_fields(env, request):
    """Random full-field pipeIn draws with legal constraints and idle payload hold."""

    seed = _seed(request)
    rng = _rng(seed, "SC-PIPEOUT-PASS")
    await env.reset()
    state = initial_redirect_state()
    last_payload = None
    for index in range(20):
        if index % 7 == 6:
            outcome, state = await _run_cycle(
                env, state, _request(pipe_in=PipeInRequest.idle())
            )
            if last_payload:
                for port, value in last_payload.items():
                    assert outcome.snapshot[port] == value, (
                        f"idle payload hold violated on {port}: "
                        f"expected=0x{value:x} actual=0x{outcome.snapshot[port]:x}"
                    )
            continue
        fields = PipeInRequest.idle().as_dict()
        for name, width in PipeInRequest.FIELD_WIDTHS.items():
            fields[name] = _rand_bits(rng, width)
        fields["valid"] = 1
        no_query = rng.randint(0, 1)
        fields["noQuery"] = no_query
        if (fields["accessType_instrType"] & 4) and (
            fields["accessType_pftType"] & 2
        ):
            fields["accessType_pftType"] &= ~2
        pipe = PipeInRequest(fields)
        tlb_fields = TlbResponse.idle().as_dict()
        for name, width in TlbResponse.FIELD_WIDTHS.items():
            tlb_fields[name] = _rand_bits(rng, width)
        tlb_fields["valid"] = 1 if not no_query else rng.randint(0, 1)
        tlb = TlbResponse(tlb_fields)
        bypass_fields = UncacheBypassResponse.idle().as_dict()
        bypass_fields["paddr"] = _rand_bits(
            rng, UncacheBypassResponse.FIELD_WIDTHS["paddr"]
        )
        bypass_fields["valid"] = 1 if pipe.uncacheReplay else rng.randint(0, 1)
        bypass = UncacheBypassResponse(bypass_fields)
        ready = UnalignTailReady({"ready": rng.randint(0, 1)})
        if rng.random() < 0.3:
            redirect = _matching_redirect(pipe)
        else:
            redirect = _redirect_fields(
                valid=rng.randint(0, 1),
                level=rng.randint(0, 1),
                robIdx_flag=rng.randint(0, 1),
                robIdx_value=_rand_bits(
                    rng, RedirectRequest.FIELD_WIDTHS["robIdx_value"]
                ),
                robIdx_isFormer=rng.randint(0, 1),
            )
        outcome, state = await _run_cycle(
            env,
            state,
            _request(
                pipe_in=pipe,
                tlb_resp=tlb,
                uncache_bypass=bypass,
                unalign_tail_ready=ready,
                redirect=redirect,
            ),
        )
        last_payload = {
            key: value
            for key, value in outcome.expectation.ports.items()
            if key.startswith("io_pipeOut_bits_")
        }
    status, state = await _drain_and_finish(env, state)
    assert status.offered >= 1


@pytest.mark.random
@pytest.mark.scenario("SC-REG")
async def test_random_valid_idle_kill_register_timing(env, request):
    """Random valid/idle/kill sequences check pipeOutValid and payload write/hold."""

    seed = _seed(request)
    rng = _rng(seed, "SC-REG")
    await env.reset()
    state = initial_redirect_state()
    last_payload = None
    for index in range(24):
        mode = index % 4
        if mode == 1:
            outcome, state = await _run_cycle(
                env, state, _request(pipe_in=PipeInRequest.idle())
            )
            assert outcome.response.valid == 0
            if last_payload:
                for port, value in last_payload.items():
                    assert outcome.snapshot[port] == value
            continue
        fields = PipeInRequest.idle().as_dict()
        fields.update({"valid": 1, "noQuery": 1})
        for name in (
            "paddr",
            "vaddr",
            "mask",
            "fullva",
            "size",
            "align",
            "uop_fuOpType",
            "uop_pdest",
        ):
            fields[name] = _rand_bits(rng, PipeInRequest.FIELD_WIDTHS[name])
        pipe = PipeInRequest(fields)
        redirect = (
            _matching_redirect(pipe) if mode == 2 else RedirectRequest.idle()
        )
        outcome, state = await _run_cycle(
            env, state, _request(pipe_in=pipe, redirect=redirect)
        )
        last_payload = {
            key: value
            for key, value in outcome.expectation.ports.items()
            if key.startswith("io_pipeOut_bits_")
        }
        if mode == 2:
            assert outcome.cancelled is True
            assert outcome.response.valid == 0
        else:
            assert outcome.completed == (outcome.response.valid == 1)
            if outcome.completed:
                assert outcome.response.valid == 1
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 26


@pytest.mark.random
@pytest.mark.scenario("SC-PERF")
async def test_random_perf_shift_sequence(env, request):
    """Random valid/miss/tlb-valid sequences check the two-stage perf shift."""

    seed = _seed(request)
    rng = _rng(seed, "SC-PERF")
    await env.reset()
    state = initial_redirect_state()
    history = []
    for index in range(24):
        valid = rng.randint(0, 1)
        miss = rng.randint(0, 1)
        tlb_valid = rng.randint(0, 1)
        pipe = _pipe_fields(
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
        tlb = _tlb_fields(valid=tlb_valid, miss=miss)
        req = _request(pipe_in=pipe, tlb_resp=tlb)
        post_state = advance_redirect(state, req.redirect)
        expected = expected_control_cycle(req, state, post_state)
        if index >= 2:
            prev_valid, prev_miss = history[index - 1]
            expected.update(expected_perf(prev_valid, prev_miss))
        outcome = await env.cycle(req, expected=expected)
        history.append((valid, miss))
        state = post_state
        if index >= 2:
            assert (outcome.snapshot["io_perf_0_value"] >> 1) == 0
            assert (outcome.snapshot["io_perf_1_value"] >> 1) == 0
    status, state = await _drain_and_finish(env, state)
    assert status.cycles_checked == 26
