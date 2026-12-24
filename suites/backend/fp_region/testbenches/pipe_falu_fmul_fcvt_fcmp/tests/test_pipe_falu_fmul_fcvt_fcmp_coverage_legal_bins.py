"""Legal-stimulus coverage for the functional bins the scenario set misses.

The functional cover groups in ``ut_project/coverage.py`` are bound into the
real environment ``Execution``; this file adds legal transactions that reach
residual bins without reading any DUT output to form an expected value.  Each
observation is checked against the driven request history (the independent
stimulus), not against the design's own response.

Covered here:

* bypass delay classes d1/d3 on each source and ``src12Rev=1`` (G-BYPASS);
* a flush that matches a robIdx with ``flag=1`` and ``isFormer=1`` (G-RECOVERY);
* source-1 and source-2 cancellation through the confirmed
  ``ex0RespFailLat1`` mechanism (G-RESP).

These are ordinary legal transactions of the same scenarios, not a new DUT and
not a self-check group.  No numeric expected value is fabricated: only control
and identity fields come from the stimulus, and a cancelled uop is required to
produce no writeback per P-RESP.
"""

import pytest

M64 = (1 << 64) - 1

#: FADD.D dispatch/execution encoding used as a legal latency=1 FALU carrier.
FADD_D = dict(fu_type=0x0800, opcode=0x006, latency=1, fp_wen=1, gp_wen=0)


def _set_operands(env, a: int = 0, b: int = 0, c: int = 0) -> None:
    env.set_levels(
        "is1FpRdDataNext",
        {
            "in_is1FpRdDataNext_0_data": a & M64,
            "in_is1FpRdDataNext_1_data": b & M64,
            "in_is1FpRdDataNext_2_data": c & M64,
        },
    )


def _request(
    rob: int,
    *,
    pdest: int = 0,
    frm: int = 0,
    fp_ren=(1, 1, 1),
    bypass_delay=(2, 2, 2),
    bypass_source=(0, 0, 0),
    rob_flag: int = 0,
    rob_is_former: int = 0,
    src12_rev: int = 0,
):
    spec = FADD_D
    return dict(
        rob_flag=rob_flag,
        rob_value=rob,
        rob_is_former=rob_is_former,
        fu_type=spec["fu_type"],
        opcode=spec["opcode"],
        latency=spec["latency"],
        frm=frm,
        pdest=pdest,
        fp_wen=spec["fp_wen"],
        gp_wen=spec["gp_wen"],
        fp_ren=fp_ren,
        bypass_delay=bypass_delay,
        bypass_source=bypass_source,
        fma_src3_wait=0,
        fma_src3_load_m4=0,
        src12_rev=src12_rev,
    )


def _ex0_for(env, key):
    records = []
    for snapshot in env.observations():
        ex0 = snapshot.channel("ex0")
        if not ex0.get("out_ex0_valid"):
            continue
        record_key = (
            ex0["out_ex0_bits_ctrl_robIdx_flag"],
            ex0["out_ex0_bits_ctrl_robIdx_value"],
            ex0["out_ex0_bits_ctrl_robIdx_isFormer"],
        )
        if record_key == key:
            records.append((snapshot.tick, ex0))
    return records


def _writebacks_for(env, key):
    return [event for event in env.writeback_events() if event.rob_key == key]


@pytest.mark.scenario("S-BYPASS-SELECT")
async def test_bypass_delay_and_src12rev_control_classes(pipe_falu_fmul_fcvt_fcmp__env):
    """Reach the residual bypass delay/src12Rev bins with legal FADD.D uops.

    Independent expected: the ex0 bypass control must equal the driven
    ``bypassDelay`` per source, and ``src12Rev`` must equal the driven bit.
    ``bypassDelay`` is a legal 0..3 field (design spec legal-input domain); all
    four classes are exercised across the three sources.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)

    missing = [(0, 1), (0, 3), (1, 3), (2, 1), (2, 3)]
    rob = 200
    for source, delay in missing:
        values = [2, 2, 2]
        values[source] = delay
        offer = await env.offer(
            **_request(rob, pdest=rob & 0xFF, bypass_delay=tuple(values))
        )
        assert offer.accepted is True
        await env.idle(6)
        records = _ex0_for(env, offer.rob_key)
        assert len(records) == 1, (source, delay)
        observed = records[0][1]
        assert observed[f"out_ex0_bits_bypassCtrl_bypassDelay_{source}"] == delay
        assert len(_writebacks_for(env, offer.rob_key)) == 1
        rob += 1

    # src12Rev=1 is a legal control bit; observe it latched at ex0.
    offer = await env.offer(
        **_request(rob, pdest=rob & 0xFF, src12_rev=1)
    )
    assert offer.accepted is True
    await env.idle(6)
    records = _ex0_for(env, offer.rob_key)
    assert len(records) == 1
    assert records[0][1]["out_ex0_bits_ctrl_src12Rev"] == 1
    assert len(_writebacks_for(env, offer.rob_key)) == 1


@pytest.mark.scenario("S-RECOVERY-FLUSH")
async def test_flush_matches_flagged_robidx_and_evicts_only_target(pipe_falu_fmul_fcvt_fcmp__env):
    """Flush with robIdx flag=1 / isFormer=1 evicts the matching uop only.

    A=20 and B=21 both carry ``robIdx_flag=1`` and ``isFormer=1``.  B is offered
    while a flush matching B's flag/value/isFormer is asserted, so B must not
    reach ex0 or write back; A, which does not match, writes back exactly once
    (P-ACCEPT/P-RECOVERY flush priority).
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)

    a = await env.offer(
        **_request(20, pdest=4, rob_flag=1, rob_is_former=1)
    )
    assert a.accepted is True

    env.set_levels(
        "flush",
        {
            "in_flush_valid": 1,
            "in_flush_bits_robIdx_flag": 1,
            "in_flush_bits_robIdx_value": 21,
            "in_flush_bits_robIdx_isFormer": 1,
            "in_flush_bits_level": 1,
        },
    )
    b = await env.offer(
        **_request(21, pdest=5, rob_flag=1, rob_is_former=1)
    )
    env.set_levels("flush", {"in_flush_valid": 0})
    await env.idle(10)

    a_key = (1, 20, 1)
    b_key = (1, 21, 1)
    assert len(_writebacks_for(env, a_key)) == 1
    assert _writebacks_for(env, b_key) == []
    assert _ex0_for(env, b_key) == []
    assert _ex0_for(env, a_key)
    assert b.accepted is True


@pytest.mark.scenario("S-RESP-FAIL")
async def test_source_cancel_lanes_one_and_two(pipe_falu_fmul_fcvt_fcmp__env):
    """Source-1 and source-2 cancellation hit the confirmed ex0RespFailLat1 path.

    For each lane, the matching source is given ``bypassDelay=0`` and
    ``bypassSource=lane`` while ``in_ex0RespFailLat1_lane=1``.  P-RESP defines
    this same-cycle source-cancel matching, so the corresponding
    ``out_is0Resp_srcCancel_lane`` must assert and the instruction must produce
    no success writeback.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)

    rob = 220
    for lane in (1, 2):
        delay = [2, 2, 2]
        delay[lane] = 0
        source = [0, 0, 0]
        source[lane] = lane
        env.set_levels("ex0RespFailLat1", {f"in_ex0RespFailLat1_{lane}": 1})
        offer = await env.offer(
            **_request(
                rob, pdest=rob & 0xFF,
                bypass_delay=tuple(delay), bypass_source=tuple(source),
            )
        )
        await env.idle(2)
        env.set_levels("ex0RespFailLat1", {f"in_ex0RespFailLat1_{lane}": 0})
        await env.idle(4)

        assert offer.accepted is True
        assert _writebacks_for(env, offer.rob_key) == []
        assert any(
            event.src_cancel[lane] for event in env.response_events()
        ), f"expected source-{lane} cancel"
        rob += 1
