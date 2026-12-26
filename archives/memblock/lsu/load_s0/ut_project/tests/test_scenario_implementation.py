"""Real DUT scenario implementations for LoadUnitS0 (active verification scenarios).

Every test drives legal candidate payloads through the transaction API, samples
the real DUT snapshots, and compares fields against the independent oracle in
reference_oracle.py (basis: inferred; no owner-confirmed contract).  Each test
ends with env.finish() completion accounting.  OBS open items are not claimed
closed by these tests.
"""

from __future__ import annotations

import pytest

from env.monitor import snapshot_value
from reference_oracle import check_snapshots, compute_cycle, ring_greater
from scenario_support import (
    accepted_events,
    accepted_lane,
    active_lanes,
    assert_all_offered_accepted,
    concurrent_offers,
    finish_clean,
    offer_payload,
    payload,
    reset_env,
    snapshots_from,
)

LOW50_MAX = (1 << 50) - 1


def _unique_ldin(uid: int, **overrides: int) -> dict[str, int]:
    base = {"fuOpType": 0x2, "src_0": 0x1000 + uid * 0x10, "imm": 0}
    base.update(overrides)
    return payload("ldin", **base)


@pytest.mark.scenario("S-LANE-ENTR")
async def test_scenario_s_lane_entr(env):
    """S-LANE-ENTR: five source entrance encodings, idle and backpressure cycles."""
    start = await reset_env(env)
    offers = []
    # unalign_tail -> 0x01
    offers.append(("unalign_tail", payload("unalign_tail", uop_robIdx_value=0x11, vaddr=0x140, fullva=0x140, mask=0x0F, paddr=0x30)))
    # replay hi -> 0x02
    offers.append(("replay", payload("replay", entrance=0x02, uop_robIdx_value=0x12, vaddr=0x280, fullva=0x280, size=0, mask=0x01)))
    # replay lo -> 0x08
    offers.append(("replay", payload("replay", entrance=0x00, uop_robIdx_value=0x13, vaddr=0x3C0, fullva=0x3C0, size=0, mask=0x01)))
    # fast_replay raw entrance 0x13 -> 0x17
    offers.append(("fast_replay", payload("fast_replay", entrance=0x13, uop_robIdx_value=0x14, vaddr=0x500, fullva=0x500, size=0, mask=0x01, paddr=0x50)))
    # ldin -> 0x40
    offers.append(("ldin", _unique_ldin(5, robIdx_value=0x15)))
    for lane, data in offers:
        handle = await offer_payload(env, lane, data)
        response = await env.receive(handle)
        assert response.valid == 1

    # Idle cycle: no lane valid -> no pipeOut valid.
    await env.advance_cycles(1)

    # Backpressure cycle: valid held while dcache_req_ready=0, no update until ready.
    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", _unique_ldin(6, robIdx_value=0x16))
    await env.advance_cycles(2)
    assert not task.done(), "ldin must not be accepted while dcacheReq_ready=0"
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.ready.ldin") == 0
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    handle = await task
    assert handle.accepted is True
    assert (await env.receive(handle)).entrance == 0x40

    snaps = assert_all_offered_accepted(env, start, len(offers) + 1)
    models = check_snapshots(snaps, ("pipe_out",))
    assert any(model.pipe_in_valid == 0 for model in models), "idle/backpressure cycles must be observed"
    assert any(m.state.dcache_req_ready == 0 and m.state.lanes["ldin"].valid == 1 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-LANE-LDIN-ADDR")
async def test_scenario_s_lane_ldin_addr(env):
    """S-LANE-LDIN-ADDR: independent 50/64-bit address arithmetic boundary classes."""
    start = await reset_env(env)
    cases = [
        {"src_0": (3 << 50) | 0x1234, "imm": 0},
        {"src_0": LOW50_MAX, "imm": 1},
        {"src_0": LOW50_MAX, "imm": 0x7FF},
        {"src_0": 0x1000, "imm": 0xFFF},
        {"src_0": 0x2000, "imm": 0x800},
        {"src_0": 0x1000, "imm": 0xFFFF_FFFF_FFFF_0FF0},
        {"src_0": 0x4000, "imm": 0},
        {"src_0": (1 << 63) | 0x1000, "imm": 0xFFF},
        {"src_0": (3 << 50) | LOW50_MAX, "imm": 1},
    ]
    for uid, overrides in enumerate(cases):
        data = _unique_ldin(uid, robIdx_value=0x20 + uid, **overrides)
        handle = await offer_payload(env, "ldin", data)
        assert handle.accepted

    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", _unique_ldin(len(cases), robIdx_value=0x30, src_0=0x3000, imm=0x10))
    await env.advance_cycles(1)
    assert not task.done()
    blocked_tick = env.processed_tick
    await env.set_dcache_req_ready(1)
    handle = await task
    assert handle.tick > blocked_tick

    snaps = assert_all_offered_accepted(env, start, len(cases) + 1)
    models = check_snapshots(
        snaps,
        ("pipe_out.valid", "pipe_out.bits.vaddr", "pipe_out.bits.fullva"),
    )
    accepted_models = [m for m in models if m.pipe_in_valid and m.arb_source == "ldin"]
    assert len(accepted_models) == len(cases) + 1
    for overrides, model in zip(cases + [{"src_0": 0x3000, "imm": 0x10}], accepted_models):
        assert model.state.lanes["ldin"].bits["src_0"] == overrides["src_0"]
        assert model.state.lanes["ldin"].bits["imm"] == overrides["imm"]
    assert any(m.state.dcache_req_ready == 0 and m.pipe_in_valid == 0 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-LANE-LDIN-OP")
async def test_scenario_s_lane_ldin_op(env):
    """S-LANE-LDIN-OP: ldin size/mask/opcode table and 16-byte mask truncation."""
    start = await reset_env(env)
    count = 0
    for fu in range(16):
        await env.set_lrq_alloc_index((fu * 7) % 64)
        data = _unique_ldin(
            count,
            fuOpType=fu,
            src_0=0x1000 + (fu & 0xF),
            imm=0,
            robIdx_value=0x40 + fu,
            pdest=0x10 + fu,
            rfWen=1,
            fpWen=fu & 1,
        )
        handle = await offer_payload(env, "ldin", data)
        assert handle.accepted
        count += 1
    for off in range(16):
        await env.set_lrq_alloc_index((off * 3 + 1) % 64)
        data = _unique_ldin(
            count,
            fuOpType=0x2,
            src_0=0x2000 + off,
            imm=0,
            robIdx_value=0x60 + off,
            pdest=0x30 + off,
        )
        handle = await offer_payload(env, "ldin", data)
        assert handle.accepted
        count += 1

    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", _unique_ldin(count, fuOpType=0x5, src_0=0x3003, imm=0, robIdx_value=0x7F))
    await env.advance_cycles(1)
    assert not task.done()
    await env.set_dcache_req_ready(1)
    await task
    count += 1

    snaps = assert_all_offered_accepted(env, start, count)
    models = check_snapshots(
        snaps,
        (
            "pipe_out.valid",
            "pipe_out.bits.vaddr",
            "pipe_out.bits.size",
            "pipe_out.bits.mask",
            "pipe_out.bits.accessType_instrType",
            "pipe_out.bits.accessType_pftType",
            "pipe_out.bits.accessType_pftCoh",
            "pipe_out.bits.noQuery",
            "pipe_out.bits.replayQueueIdx",
        ),
    )
    accepted = [m for m in models if m.pipe_in_valid and m.arb_source == "ldin"]
    assert {m.state.lanes["ldin"].bits["fuOpType"] for m in accepted} == set(range(16))
    assert {(m.state.lanes["ldin"].bits["src_0"] & 0xF) for m in accepted if m.state.lanes["ldin"].bits["fuOpType"] == 2} == set(range(16))
    assert any(m.state.lrq_alloc_index != 0 for m in accepted)
    assert any(m.state.lrq_alloc_index == 0 for m in accepted)
    await finish_clean(env)


def _rich_uop() -> dict[str, int]:
    return {
        "uop_exceptionVec_23": 1, "uop_exceptionVec_19": 0, "uop_exceptionVec_15": 1,
        "uop_exceptionVec_7": 0, "uop_exceptionVec_6": 1, "uop_isRVC": 1,
        "uop_ftqPtr_flag": 1, "uop_ftqPtr_value": 0x25, "uop_ftqOffset": 0x1B,
        "uop_fuOpType": 0x123, "uop_rfWen": 1, "uop_fpWen": 0, "uop_vecWen": 1,
        "uop_v0Wen": 0, "uop_pdest": 0x66, "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x77, "uop_robIdx_isFormer": 1, "uop_storeSetHit": 1,
        "uop_waitSqIdx_first_flag": 1, "uop_waitSqIdx_second_flag": 0,
        "uop_waitSqIdx_value": 0x2D, "uop_loadWaitBit": 1, "uop_loadWaitStrict": 1,
        "uop_lqIdx_flag": 1, "uop_lqIdx_value": 0x55, "uop_sqIdx_first_flag": 0,
        "uop_sqIdx_second_flag": 1, "uop_sqIdx_value": 0x33,
    }


def _rich_payloads() -> dict[str, dict[str, int]]:
    uop = _rich_uop()
    unalign = payload(
        "unalign_tail",
        accessType_instrType=1, accessType_pftType=2, accessType_pftCoh=1,
        vaddr=0x123456789A, fullva=0x1111222233334444, mask=0xA55A,
        paddr=0x123456789ABC, mshrId=0x9, replayQueueIdx=0x2A,
        uncacheReplay=1, ncReplay=1, **uop,
    )
    replay_hi = payload(
        "replay", entrance=0x02, accessType_instrType=1, vaddr=0x2222222222,
        fullva=0x2222333344445555, size=3, mask=0x0FF0, mshrId=0x7,
        replayQueueIdx=0x11, forwardDChannel=1, uncacheReplay=1, ncReplay=0,
        **uop,
    )
    replay_lo = payload(
        "replay", entrance=0x00, accessType_instrType=1, vaddr=0x3333333333,
        fullva=0x3333444455556666, size=2, mask=0x00F0, mshrId=0x5,
        replayQueueIdx=0x12, forwardDChannel=0, uncacheReplay=0, ncReplay=1,
        **uop,
    )
    fast = payload(
        "fast_replay", entrance=0x13, accessType_instrType=1,
        accessType_pftType=2, accessType_pftCoh=1, vaddr=0x4444444444,
        fullva=0x4444555566667777, size=1, mask=0x0015, paddr=0xAA55AA55AA,
        mshrId=0x6, replayQueueIdx=0x22, uncacheReplay=0, ncReplay=1, **uop,
    )
    ldin = payload(
        "ldin", fuOpType=0x2, src_0=0x4000, imm=0x8, robIdx_flag=1,
        robIdx_value=0x5A, robIdx_isFormer=1, pdest=0x44, rfWen=1, fpWen=1,
        vecWen=0, v0Wen=1, isRVC=1, ftqIdx_flag=1, ftqIdx_value=0x2B,
        ftqOffset=0x15, loadWaitBit=1, waitSqIdx_first_flag=1,
        waitSqIdx_second_flag=0, waitSqIdx_value=0x1C, storeSetHit=1,
        loadWaitStrict=0, lqIdx_flag=1, lqIdx_value=0x3E,
        sqIdx_first_flag=1, sqIdx_second_flag=0, sqIdx_value=0x2E,
    )
    return {
        "unalign_tail": unalign, "replay": replay_hi, "fast_replay": fast, "ldin": ldin,
        "replay_lo": replay_lo,
    }


@pytest.mark.scenario("S-LANE-FIELDS")
async def test_scenario_s_lane_fields(env):
    """S-LANE-FIELDS: per-lane forced constants/passthrough, no cross-lane leakage."""
    start = await reset_env(env)
    rich = _rich_payloads()
    total = 0
    for lane in ("unalign_tail", "replay", "fast_replay", "ldin"):
        await offer_payload(env, lane, rich[lane])
        total += 1
    await offer_payload(env, "replay", rich["replay_lo"])
    total += 1

    # Same-cycle competition with all four physical lanes valid (replay hi and lo).
    for tag, replay_data in (("hi", rich["replay"]), ("lo", dict(rich["replay_lo"]))):
        items = [
            ("unalign_tail", payload("unalign_tail", uop_robIdx_value=0x81, vaddr=0x5100, fullva=0x5100, mask=0x0003, paddr=0x1111, **{k: v for k, v in _rich_uop().items() if k != "uop_robIdx_value"})),
            ("replay", payload("replay", entrance=(0x02 if tag == "hi" else 0x00), uop_robIdx_value=0x82, uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x5200, fullva=0x5200, size=1, mask=0x0003, mshrId=0x2, replayQueueIdx=0x12, uncacheReplay=0, ncReplay=1)),
            ("fast_replay", payload("fast_replay", entrance=0x11, uop_robIdx_value=0x83, vaddr=0x5300, fullva=0x5300, size=2, mask=0x000F, paddr=0x2222, mshrId=0x3, replayQueueIdx=0x13)),
            ("ldin", payload("ldin", fuOpType=0x4, src_0=0x5400, imm=0, robIdx_value=0x84, pdest=0x85, lqIdx_flag=0, lqIdx_value=0)),
        ]
        tick_before = env.processed_tick
        handles = await concurrent_offers(env, items)
        assert all(h.accepted for h in handles)
        total += len(items)
        round_snaps = snapshots_from(env, tick_before + 1)
        assert any(len(active_lanes(s)) >= 2 for s in round_snaps), (
            f"multi-lane round {tag} did not produce a same-cycle multi-valid snapshot"
        )

    # Explicitly verify that ldin maps ftqIdx -> ftqPtr and forces paddr/mshrId/uncache/nc/exception to 0.
    await offer_payload(env, "ldin", rich["ldin"])
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    check_snapshots(snaps, ("pipe_out",))
    await finish_clean(env)


@pytest.mark.scenario("S-ORDER-SPLIT")
async def test_scenario_s_order_split(env):
    """S-ORDER-SPLIT: replay hi/lo split, ready expression and ring-age gating."""
    start = await reset_env(env)
    total = 0
    hi = payload("replay", entrance=0x02, uop_robIdx_value=0x21, uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x2100, fullva=0x2100, size=0, mask=0x01)
    lo = payload("replay", entrance=0x00, uop_robIdx_value=0x22, uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x2200, fullva=0x2200, size=0, mask=0x01)

    h = await offer_payload(env, "replay", hi)
    assert h.source == "replay_hi"
    assert (await env.receive(h)).entrance == 0x02
    total += 1
    h = await offer_payload(env, "replay", lo)
    assert h.source == "replay_lo"
    assert (await env.receive(h)).entrance == 0x08
    total += 1

    # replay hi + ldin same cycle: hi has priority and ldin is accepted next cycle.
    handles = await concurrent_offers(env, [
        ("replay", payload("replay", entrance=0x02, uop_robIdx_value=0x23, uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x2300, fullva=0x2300, size=0, mask=0x01)),
        ("ldin", _unique_ldin(24, robIdx_value=0x24, fuOpType=0x2)),
    ])
    assert all(h.accepted for h in handles)
    assert min(handles, key=lambda x: x.tick).source == "replay_hi"
    total += 2

    rows = [
        (0, 5, 0, 4), (1, 2, 0, 6), (0, 126, 1, 127), (1, 0, 0, 127),
        (0, 0, 1, 127), (0, 3, 0, 5), (0, 5, 0, 5), (0, 7, 1, 3),
        (0, 0, 0, 1), (0, 1, 0, 0), (0, 127, 1, 0),
    ]
    for idx, (af, av, bf, bv) in enumerate(rows):
        handles = await concurrent_offers(env, [
            ("replay", payload("replay", entrance=0x00, uop_robIdx_value=0x30 + idx,
                               uop_lqIdx_flag=af, uop_lqIdx_value=av,
                               vaddr=0x3000 + idx * 0x10, fullva=0x3000 + idx * 0x10,
                               size=0, mask=0x01)),
            ("ldin", _unique_ldin(100 + idx, robIdx_value=0x40 + idx,
                                  lqIdx_flag=bf, lqIdx_value=bv, fuOpType=0x2)),
        ])
        assert all(h.accepted for h in handles)
        total += 2

    # replay_valid=0 ready don't-care idle cycle.
    await env.advance_cycles(1)

    # Backpressure: replay hi held while ready=0.
    await env.set_dcache_req_ready(0)
    task = env.submit("replay", payload("replay", entrance=0x02, uop_robIdx_value=0x7E,
                                        uop_lqIdx_flag=0, uop_lqIdx_value=0,
                                        vaddr=0x7E00, fullva=0x7E00, size=0, mask=0x01))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.ready.replay") == 0
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    h = await task
    assert h.accepted and h.source == "replay_hi"
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("pipe_out", "ready.replay"))
    saw_younger = False
    saw_not_younger = False
    for model in models:
        if model.state.lanes["replay"].valid and model.state.lanes["ldin"].valid:
            expected_ring = ring_greater(
                model.state.lanes["replay"].bits["uop_lqIdx_flag"],
                model.state.lanes["replay"].bits["uop_lqIdx_value"],
                model.state.lanes["ldin"].bits["lqIdx_flag"],
                model.state.lanes["ldin"].bits["lqIdx_value"],
            )
            assert model.ring_is_younger == expected_ring
            expect_ready = (model.state.lanes["replay"].bits["entrance"] >> 1) & 1
            if expected_ring:
                saw_younger = True
                if not expect_ready:
                    assert model.expected["ready.replay"] == 0
                    assert model.arb_source == "ldin"
            elif not expect_ready:
                saw_not_younger = True
                assert model.replay_lo_valid == 1
                assert model.arb_source == "replay_lo"
    assert saw_younger and saw_not_younger
    assert any(m.state.lanes["replay"].valid == 0 for m in models)
    assert any(m.state.dcache_req_ready == 0 and m.state.lanes["replay"].valid == 1 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-ORDER-YOUNG")
async def test_scenario_s_order_young(env):
    """S-ORDER-YOUNG: younger low-priority replay is dropped, with no spurious wakeup/forward."""
    start = await reset_env(env)
    total = 0
    rows = [
        (0, 5, 0, 4), (1, 2, 0, 6), (0, 126, 1, 127), (1, 0, 0, 127),
        (0, 0, 1, 127), (0, 3, 0, 5), (0, 5, 0, 5), (0, 7, 1, 3),
        (0, 127, 1, 0),
    ]
    for idx, (af, av, bf, bv) in enumerate(rows):
        handles = await concurrent_offers(env, [
            ("replay", payload("replay", entrance=0x00,
                               accessType_instrType=1,  # need3 candidate if accepted
                               uop_robIdx_value=0x50 + idx,
                               uop_lqIdx_flag=af, uop_lqIdx_value=av,
                               vaddr=0x5000 + idx * 0x10, fullva=0x5000 + idx * 0x10,
                               size=0, mask=0x01, uncacheReplay=1, ncReplay=1,
                               forwardDChannel=1)),
            ("ldin", _unique_ldin(200 + idx, robIdx_value=0x60 + idx,
                                  fuOpType=0x1, lqIdx_flag=bf, lqIdx_value=bv)),
        ])
        assert all(h.accepted for h in handles)
        total += 2

    # Backpressure + next-cycle retry with a younger relation.
    await env.set_dcache_req_ready(0)
    tasks = [
        env.submit("replay", payload("replay", entrance=0x00, accessType_instrType=1,
                                     uop_robIdx_value=0x70, uop_lqIdx_flag=0,
                                     uop_lqIdx_value=9, vaddr=0x7000, fullva=0x7000,
                                     size=0, mask=0x01, uncacheReplay=1, ncReplay=0,
                                     forwardDChannel=1)),
        env.submit("ldin", _unique_ldin(300, robIdx_value=0x71, fuOpType=0x1,
                                        lqIdx_flag=0, lqIdx_value=4)),
    ]
    await env.advance_cycles(2)
    assert all(not task.done() for task in tasks)
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.ready.replay") == 0
    assert snapshot_value(blocked, "outputs.wakeup.valid") == 0
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    handles = await __import__("asyncio").gather(*tasks)
    assert all(h.accepted for h in handles)
    assert min(handles, key=lambda x: x.tick).source == "ldin"
    total += 2

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(
        snaps,
        (
            "ready.replay", "pipe_out", "wakeup",
            "uncache_forward_req.valid", "mshr_forward_req.valid",
            "tld_forward_req.valid", "lrq_alloc.valid",
        ),
    )
    saw_younger = False
    saw_not_younger = False
    for model in models:
        if model.state.lanes["replay"].valid and model.state.lanes["ldin"].valid:
            expected_ring = ring_greater(
                model.state.lanes["replay"].bits["uop_lqIdx_flag"],
                model.state.lanes["replay"].bits["uop_lqIdx_value"],
                model.state.lanes["ldin"].bits["lqIdx_flag"],
                model.state.lanes["ldin"].bits["lqIdx_value"],
            )
            assert model.ring_is_younger == expected_ring
            if expected_ring:
                saw_younger = True
                assert model.expected["ready.replay"] == 0
                assert model.arb_source == "ldin"
                assert model.expected["wakeup.valid"] == 0
                assert model.expected["uncache_forward_req.valid"] == 0
            else:
                saw_not_younger = True
                assert model.replay_lo_valid == 1
                assert model.arb_source == "replay_lo"
    assert saw_younger and saw_not_younger
    await finish_clean(env)



@pytest.mark.scenario("S-ARB-PRIO")
async def test_scenario_s_arb_prio(env):
    """S-ARB-PRIO: enumerates all legally generatable lane subsets and replay hi/lo modes."""
    import itertools
    start = await reset_env(env)
    name_map = {"unalign_tail": "unalign_tail", "replay": "replay",
                "fast_replay": "fast_replay", "ldin": "ldin"}
    physical = ("unalign_tail", "replay", "fast_replay", "ldin")
    total = 0
    expected_counts = {k: 0 for k in ("unalign_tail", "replay_hi", "replay_lo", "fast_replay", "ldin")}
    combo_index = 0
    for size in range(1, len(physical) + 1):
        for subset in itertools.combinations(physical, size):
            replay_modes = (True, False) if "replay" in subset else (None,)
            for hi_mode in replay_modes:
                combo_index += 1
                items = []
                for lane in subset:
                    if lane == "unalign_tail":
                        data = payload("unalign_tail", uop_robIdx_value=0x10 + combo_index,
                                       vaddr=0x100 + combo_index * 0x10,
                                       fullva=0x100 + combo_index * 0x10,
                                       mask=0x0F, paddr=0x10 + combo_index)
                    elif lane == "replay":
                        data = payload("replay", entrance=(0x02 if hi_mode else 0x00),
                                       uop_robIdx_value=0x20 + combo_index,
                                       uop_lqIdx_flag=0, uop_lqIdx_value=0,
                                       vaddr=0x200 + combo_index * 0x10,
                                       fullva=0x200 + combo_index * 0x10,
                                       size=0, mask=0x01)
                    elif lane == "fast_replay":
                        data = payload("fast_replay", entrance=0x10 + (combo_index & 7),
                                       uop_robIdx_value=0x30 + combo_index,
                                       vaddr=0x300 + combo_index * 0x10,
                                       fullva=0x300 + combo_index * 0x10,
                                       size=0, mask=0x01, paddr=0x30 + combo_index)
                    else:
                        data = _unique_ldin(400 + combo_index, robIdx_value=0x40 + combo_index,
                                            lqIdx_flag=0, lqIdx_value=0)
                    items.append((lane, data))
                    src = "replay_hi" if (lane == "replay" and hi_mode) else (
                        "replay_lo" if lane == "replay" else lane)
                    expected_counts[src] += 1
                before_tick = env.processed_tick
                handles = await concurrent_offers(env, items)
                assert all(h.accepted for h in handles)
                total += len(items)
                first_tick = min(h.tick for h in handles)
                snap = env.snapshot_at(first_tick)
                assert set(active_lanes(snap)) == set(subset), (subset, active_lanes(snap))
                model = compute_cycle(snap)
                priority = []
                if "unalign_tail" in subset:
                    priority.append("unalign_tail")
                if "replay" in subset and hi_mode:
                    priority.append("replay_hi")
                if "fast_replay" in subset:
                    priority.append("fast_replay")
                if "replay" in subset and not hi_mode:
                    priority.append("replay_lo")
                if "ldin" in subset:
                    priority.append("ldin")
                assert model.arb_source == priority[0], (subset, hi_mode, model.arb_source, priority)
                assert snapshot_value(snap, "outputs.pipe_out.valid") == 1
                assert snapshot_value(snap, f"outputs.ready.{priority[0] if priority[0] not in ('replay_hi', 'replay_lo') else 'replay'}") == 1
    assert total > 0
    snaps = assert_all_offered_accepted(env, start, total)
    check_snapshots(snaps, ("ready.", "pipe_out"))
    summary = await finish_clean(env)
    assert summary["accepted"] == expected_counts, (summary["accepted"], expected_counts)


@pytest.mark.scenario("S-ARB-READY")
async def test_scenario_s_arb_ready(env):
    """S-ARB-READY: ready bitmap, backpressure all-blocked and recovery."""
    start = await reset_env(env)
    total = 0
    # Idle ready=1 cycle.
    await env.advance_cycles(1)
    # Idle ready=0 cycles.
    await env.set_dcache_req_ready(0)
    await env.advance_cycles(2)
    await env.set_dcache_req_ready(1)

    # Single-source ready=0 hold then release.
    bp_cases = [
        ("unalign_tail", payload("unalign_tail", uop_robIdx_value=0x11, vaddr=0x110, fullva=0x110, mask=0x0F, paddr=0x20)),
        ("replay", payload("replay", entrance=0x02, uop_robIdx_value=0x12, vaddr=0x120, fullva=0x120, size=0, mask=0x01)),
        ("replay", payload("replay", entrance=0x00, uop_robIdx_value=0x13, vaddr=0x130, fullva=0x130, size=0, mask=0x01)),
        ("fast_replay", payload("fast_replay", entrance=0x11, uop_robIdx_value=0x14, vaddr=0x140, fullva=0x140, size=0, mask=0x01, paddr=0x40)),
        ("ldin", _unique_ldin(15, robIdx_value=0x15)),
    ]
    for lane, data in bp_cases:
        await env.set_dcache_req_ready(0)
        task = env.submit(lane, data)
        await env.advance_cycles(2)
        assert not task.done(), f"{lane} accepted while ready=0"
        snap = env.last_snapshot
        assert snap is not None
        for rl in ("unalign_tail", "fast_replay", "ldin"):
            assert snapshot_value(snap, f"outputs.ready.{rl}") == 0
        if lane == "replay":
            assert snapshot_value(snap, "outputs.ready.replay") == 0
        assert snapshot_value(snap, "outputs.pipe_out.valid") == 0
        await env.set_dcache_req_ready(1)
        handle = await task
        assert handle.accepted
        total += 1

    # Single source with ready=1 (all five sources).
    single_cases = [
        ("unalign_tail", payload("unalign_tail", uop_robIdx_value=0x21, vaddr=0x210, fullva=0x210, mask=0x0F, paddr=0x30)),
        ("replay", payload("replay", entrance=0x02, uop_robIdx_value=0x22, uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x220, fullva=0x220, size=0, mask=0x01)),
        ("replay", payload("replay", entrance=0x00, uop_robIdx_value=0x23, uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x230, fullva=0x230, size=0, mask=0x01)),
        ("fast_replay", payload("fast_replay", entrance=0x12, uop_robIdx_value=0x24, vaddr=0x240, fullva=0x240, size=0, mask=0x01, paddr=0x50)),
        ("ldin", _unique_ldin(25, robIdx_value=0x25)),
    ]
    for lane, data in single_cases:
        handle = await offer_payload(env, lane, data)
        assert handle.accepted
        total += 1

    # Multi-valid combinations with ready=1 (hi and lo replay modes).
    for tag, replay_entrance in (("hi", 0x02), ("lo", 0x00)):
        items = [
            ("unalign_tail", payload("unalign_tail", uop_robIdx_value=0x31, vaddr=0x310, fullva=0x310, mask=0x0F, paddr=0x60)),
            ("replay", payload("replay", entrance=replay_entrance, uop_robIdx_value=0x32,
                               uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x320, fullva=0x320, size=0, mask=0x01)),
            ("fast_replay", payload("fast_replay", entrance=0x13, uop_robIdx_value=0x33, vaddr=0x330, fullva=0x330, size=0, mask=0x01, paddr=0x70)),
            ("ldin", _unique_ldin(34, robIdx_value=0x34, lqIdx_flag=0, lqIdx_value=0)),
        ]
        handles = await concurrent_offers(env, items)
        assert all(h.accepted for h in handles)
        total += len(items)

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("ready.", "pipe_out"))
    # Explicit ready/phase assertions:
    idle_ready1 = [m for m in models if m.arb_valid == 0 and m.state.dcache_req_ready == 1]
    assert idle_ready1, "missing idle ready=1 snapshot"
    assert idle_ready1[0].expected["ready.unalign_tail"] == 1
    assert idle_ready1[0].expected["ready.fast_replay"] == 1
    assert idle_ready1[0].expected["ready.ldin"] == 1
    assert all(m.expected["ready.replay"] is None for m in models if m.state.lanes["replay"].valid == 0)
    bp_models = [m for m in models if m.state.dcache_req_ready == 0]
    assert bp_models and all(m.pipe_in_valid == 0 for m in bp_models)
    unalign_accept = [m for m in models if m.pipe_in_valid and m.arb_source == "unalign_tail"]
    assert unalign_accept and unalign_accept[0].expected["ready.fast_replay"] == 0
    await finish_clean(env)


@pytest.mark.scenario("S-ALIGN-MATRIX")
async def test_scenario_s_align_matrix(env):
    """S-ALIGN-MATRIX: size x alignment boundary classes across lanes and noAlignCheck."""
    start = await reset_env(env)
    total = 0
    offsets = {0: (0, 3), 1: (0, 1), 2: (0, 1), 3: (0, 1), 4: (0, 8), 5: (0, 4), 6: (0, 2), 7: (0, 1)}

    def replay_payload(size: int, off: int, uid: int, instr_type: int = 1) -> dict[str, int]:
        return payload("replay", entrance=0x02, accessType_instrType=instr_type,
                       uop_robIdx_value=0x10 + uid, uop_lqIdx_flag=0, uop_lqIdx_value=0,
                       vaddr=0x800 + off, fullva=0x800 + off, size=size, mask=0x01)

    def fast_payload(size: int, off: int, uid: int, instr_type: int = 1) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=instr_type,
                       accessType_pftType=0, accessType_pftCoh=0,
                       uop_robIdx_value=0x40 + uid, vaddr=0x800 + off,
                       fullva=0x800 + off, size=size, mask=0x01, paddr=0x10 + uid)

    def ldin_payload(size: int, off: int, uid: int, fu_extra: int = 0) -> dict[str, int]:
        return payload("ldin", fuOpType=(size << 1) | fu_extra, src_0=0x1800 + off, imm=0,
                       robIdx_value=(0x70 + uid) & 0xFF, lqIdx_flag=0, lqIdx_value=0)

    uid = 0
    for size in range(8):
        for off in offsets[size]:
            await offer_payload(env, "replay", replay_payload(size, off, uid))
            total += 1
            await offer_payload(env, "fast_replay", fast_payload(size, off, uid + 1))
            total += 1
            await offer_payload(env, "ldin", ldin_payload(size, off, uid + 2))
            total += 1
            uid += 3

    # unalignTail alwaysUnalign -> align forced 0; accessType_instrType[2]=1 noAlignCheck cases.
    for instr_type in (1, 4):
        await offer_payload(env, "unalign_tail",
                            payload("unalign_tail", accessType_instrType=instr_type,
                                    uop_robIdx_value=0x90 + instr_type, vaddr=0x810,
                                    fullva=0x810, mask=0x0F, paddr=0x20))
        total += 1
    await offer_payload(env, "replay", replay_payload(1, 1, 0xA0, instr_type=4))
    total += 1
    await offer_payload(env, "fast_replay", fast_payload(3, 7, 0xA1, instr_type=4))
    total += 1
    await offer_payload(env, "ldin", ldin_payload(1, 1, 0xA2, fu_extra=1))
    total += 1

    # Backpressure does not update pipeOut.
    await env.set_dcache_req_ready(0)
    task = env.submit("replay", replay_payload(2, 1, 0xB0))
    await env.advance_cycles(1)
    assert not task.done()
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(
        snaps,
        ("pipe_out.valid", "pipe_out.bits.align", "pipe_out.bits.size",
         "pipe_out.bits.vaddr", "pipe_out.bits.entrance"),
    )
    accepted = [m for m in models if m.pipe_in_valid]
    assert {m.expected["pipe_out.bits.size"] for m in accepted} == set(range(8))
    align_values = {m.expected["pipe_out.bits.align"] for m in accepted}
    assert align_values == {0, 1}
    assert any(m.expected["pipe_out.bits.align"] == 1 and m.expected["pipe_out.bits.align"] == 1
               and m.arb_source in ("replay_hi", "fast_replay", "ldin")
               and m.no_align_check == 1 for m in accepted)
    assert any(m.arb_source == "unalign_tail" and m.expected["pipe_out.bits.align"] == 0 for m in accepted)
    assert any(m.state.dcache_req_ready == 0 and m.pipe_in_valid == 0 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-ALIGN-CROSS")
async def test_scenario_s_align_cross(env):
    """S-ALIGN-CROSS: upBound boundary 15/16, crossBank lane selection and wakeup suppression."""
    start = await reset_env(env)
    total = 0

    def replay_bits(entrance: int, size: int, low: int, uid: int, instr_type: int = 1) -> dict[str, int]:
        return payload("replay", entrance=entrance, accessType_instrType=instr_type,
                       uop_robIdx_value=0x10 + uid, uop_lqIdx_flag=0, uop_lqIdx_value=0,
                       vaddr=0x800 + low, fullva=0x800 + low, size=size, mask=0x01,
                       uop_rfWen=1, uop_fpWen=0, uop_pdest=0x20 + uid,
                       uncacheReplay=0, ncReplay=0, forwardDChannel=0)

    def fast_bits(size: int, low: int, uid: int, instr_type: int = 1) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=instr_type,
                       accessType_pftType=0, accessType_pftCoh=0,
                       uop_robIdx_value=0x40 + uid, vaddr=0x800 + low,
                       fullva=0x800 + low, size=size, mask=0x01, paddr=0x10 + uid,
                       uop_rfWen=1, uop_fpWen=1, uop_pdest=0x40 + uid)

    def ldin_bits(fu: int, low: int, uid: int) -> dict[str, int]:
        return payload("ldin", fuOpType=fu, src_0=0x1800 + low, imm=0,
                       robIdx_value=0x70 + uid, rfWen=1, fpWen=0, pdest=0x70 + uid,
                       lqIdx_flag=0, lqIdx_value=0)

    # Single-lane boundary cases.
    await offer_payload(env, "replay", replay_bits(0x02, 1, 0xF, 0x11))  # upBound 16 cross, wakeup suppressed
    await offer_payload(env, "replay", replay_bits(0x02, 2, 0xC, 0x12))  # upBound 15 no cross, wakeup active
    await offer_payload(env, "fast_replay", fast_bits(2, 0xD, 0x21))      # upBound 16 cross
    await offer_payload(env, "fast_replay", fast_bits(2, 0xC, 0x22))      # upBound 15
    await offer_payload(env, "replay", replay_bits(0x00, 3, 0x9, 0x13))  # replayLo upBound 16 cross
    await offer_payload(env, "ldin", ldin_bits(0x4, 0xD, 0x31))           # ldin size2 upBound 16 cross
    await offer_payload(env, "ldin", ldin_bits(0x4, 0xC, 0x32))           # ldin size2 upBound 15
    await offer_payload(env, "unalign_tail", payload("unalign_tail", accessType_instrType=1,
                                                     uop_robIdx_value=0x51, vaddr=0x810,
                                                     fullva=0x810, mask=0x0F, paddr=0x20,
                                                     uop_rfWen=1, uop_fpWen=1, uop_pdest=0x51))
    await offer_payload(env, "fast_replay", fast_bits(2, 0xF, 0x23, instr_type=4))  # noAlignCheck
    await offer_payload(env, "ldin", ldin_bits(0x5, 0xF, 0x33))                     # ldin noAlignCheck via fu[0]
    total += 10

    # Multi-lane bound source priorities (replayHi > fastReplay > replayLo > ldin).
    handles = await concurrent_offers(env, [
        ("fast_replay", fast_bits(2, 0xC, 0x61)),  # upBound 15 higher priority than ldin cross
        ("ldin", ldin_bits(0x4, 0xF, 0x62)),       # upBound 16 cross payload
    ])
    assert all(h.accepted for h in handles)
    first_tick = min(h.tick for h in handles)
    snap = env.snapshot_at(first_tick)
    model = compute_cycle(snap)
    assert model.arb_source == "fast_replay"
    assert model.up_bound == 15, model.up_bound
    total += 2

    handles = await concurrent_offers(env, [
        ("replay", replay_bits(0x00, 3, 0x8, 0x63)),  # replayLo upBound 15
        ("ldin", ldin_bits(0x4, 0xF, 0x64)),          # ldin upBound 16
    ])
    assert all(h.accepted for h in handles)
    first_tick = min(h.tick for h in handles)
    snap = env.snapshot_at(first_tick)
    model = compute_cycle(snap)
    assert model.arb_source == "replay_lo"
    assert model.up_bound == 15
    total += 2

    handles = await concurrent_offers(env, [
        ("replay", replay_bits(0x02, 1, 0xF, 0x65)),  # replayHi upBound 16 cross
        ("fast_replay", fast_bits(2, 0xC, 0x66)),     # fast upBound 15
    ])
    assert all(h.accepted for h in handles)
    first_tick = min(h.tick for h in handles)
    snap = env.snapshot_at(first_tick)
    model = compute_cycle(snap)
    assert model.arb_source == "replay_hi"
    assert model.up_bound == 16 and model.cross_bank == 1
    total += 2

    # Backpressure cycle: not accepted, no registered unalignHead update.
    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", ldin_bits(0x4, 0xD, 0x34))
    await env.advance_cycles(2)
    assert not task.done()
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(
        snaps,
        ("pipe_out.valid", "pipe_out.bits.unalignHead", "pipe_out.bits.entrance",
         "wakeup", "is128_req"),
    )
    accepted = [m for m in models if m.pipe_in_valid]
    assert any(m.cross_bank == 1 for m in accepted)
    assert any(m.cross_bank == 0 for m in accepted)
    for m in accepted:
        if m.cross_bank:
            assert m.expected["pipe_out.bits.unalignHead"] == 1
            assert m.expected["wakeup.valid"] == 0
        else:
            assert m.expected["pipe_out.bits.unalignHead"] == 0
    assert any(m.expected["wakeup.valid"] == 1 for m in accepted)
    assert any(m.no_align_check == 1 and m.up_bound >= 16 for m in accepted)
    await finish_clean(env)


@pytest.mark.scenario("S-128-IS128")
async def test_scenario_s_128_is128(env):
    """S-128-IS128: combinational is128Req formula including unalignTail backpressure."""
    start = await reset_env(env)
    total = 0

    def replay_bits(entrance: int, size: int, low: int, uid: int, instr_type: int = 1) -> dict[str, int]:
        return payload("replay", entrance=entrance, accessType_instrType=instr_type,
                       uop_robIdx_value=0x10 + uid, uop_lqIdx_flag=0, uop_lqIdx_value=0,
                       vaddr=0x400 + low, fullva=0x400 + low, size=size, mask=0x01)

    def fast_bits(size: int, low: int, uid: int, instr_type: int = 1) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=instr_type,
                       accessType_pftType=0, accessType_pftCoh=0,
                       uop_robIdx_value=0x30 + uid, vaddr=0x400 + low,
                       fullva=0x400 + low, size=size, mask=0x01, paddr=0x10)

    def ldin_bits(fu: int, low: int, uid: int) -> dict[str, int]:
        return payload("ldin", fuOpType=fu, src_0=0x1400 + low, imm=0,
                       robIdx_value=0x50 + uid, lqIdx_flag=0, lqIdx_value=0)

    # unalignTail valid with ready=1 -> is128Req=1.
    await offer_payload(env, "unalign_tail", payload("unalign_tail", accessType_instrType=1,
                                                     uop_robIdx_value=0x61, vaddr=0x4010,
                                                     fullva=0x4010, mask=0x0F, paddr=0x20))
    total += 1
    # unalignTail valid with ready=0 -> is128Req=1 despite backpressure, pipeOut=0.
    await env.set_dcache_req_ready(0)
    task = env.submit("unalign_tail", payload("unalign_tail", accessType_instrType=1,
                                              uop_robIdx_value=0x62, vaddr=0x4010,
                                              fullva=0x4010, mask=0x0F, paddr=0x21))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.is128_req") == 1
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    cases = [
        ("replay", replay_bits(0x02, 1, 0x7, 0x11)),      # upBound 8, vaddr[3]=0 -> 1
        ("replay", replay_bits(0x02, 2, 0x5, 0x12)),      # upBound 8 -> 1
        ("replay", replay_bits(0x02, 1, 0xF, 0x13)),      # upBound 16 -> 0
        ("replay", replay_bits(0x02, 0, 0x8, 0x14)),      # vaddr[3]=1 -> 0
        ("replay", replay_bits(0x02, 0, 0x4, 0x15)),      # upBound 4 bit3=0 -> 0
        ("fast_replay", fast_bits(1, 0x7, 0x21)),         # upBound 8 -> 1
        ("fast_replay", fast_bits(1, 0x8, 0x22)),         # vaddr[3]=1 -> 0
        ("fast_replay", fast_bits(1, 0x7, 0x23, instr_type=4)),  # noAlignCheck -> 0
        ("ldin", ldin_bits(0x2, 0x7, 0x31)),              # size1 offset7 -> 1
        ("ldin", ldin_bits(0x2, 0xF, 0x32)),              # upBound 16 -> 0
        ("ldin", ldin_bits(0x2, 0x8, 0x33)),              # vaddr[3]=1 -> 0
        ("ldin", ldin_bits(0x5, 0x5, 0x34)),              # noAlignCheck via fu[0] -> 0
        ("replay", replay_bits(0x00, 1, 0x7, 0x16)),      # replayLo upBound 8 -> 1
    ]
    for lane, data in cases:
        handle = await offer_payload(env, lane, data)
        assert handle.accepted
        total += 1

    # Multi-lane: fast higher priority than ldin supplies upBound.
    handles = await concurrent_offers(env, [
        ("fast_replay", fast_bits(2, 0x5, 0x41)),  # upBound 8 -> 1
        ("ldin", ldin_bits(0x2, 0xF, 0x42)),       # upBound 16
    ])
    assert all(h.accepted for h in handles)
    total += 2
    # Multi-lane: replayLo higher priority than ldin.
    handles = await concurrent_offers(env, [
        ("replay", replay_bits(0x00, 1, 0x8, 0x17)),  # upBound 9, vaddr[3]=1 -> 0
        ("ldin", ldin_bits(0x2, 0x7, 0x43)),          # upBound 8 -> 1 payload
    ])
    assert all(h.accepted for h in handles)
    first_tick = min(h.tick for h in handles)
    snap = env.snapshot_at(first_tick)
    model = compute_cycle(snap)
    assert model.arb_source == "replay_lo"
    assert model.is128_req == 0
    total += 2

    # Backpressure with ldin crossing 8B (is128Req combinational, pipeOut not updated).
    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", ldin_bits(0x2, 0x7, 0x35))
    await env.advance_cycles(1)
    assert not task.done()
    blocked2 = env.last_snapshot
    assert blocked2 is not None
    assert snapshot_value(blocked2, "outputs.is128_req") == 1
    assert snapshot_value(blocked2, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(
        snaps,
        ("is128_req", "pipe_out.valid", "pipe_out.bits.entrance"),
    )
    accepted = [m for m in models if m.pipe_in_valid]
    assert {m.is128_req for m in accepted} == {0, 1}
    assert any(m.state.dcache_req_ready == 0 and m.state.lanes["unalign_tail"].valid == 1
               and m.is128_req == 1 for m in models)
    await finish_clean(env)



@pytest.mark.scenario("S-TLB-REQ")
async def test_scenario_s_tlb_req(env):
    """S-TLB-REQ: tlbReq valid source list, vaddr chain, fullva and checkfullva."""
    start = await reset_env(env)
    total = 0

    def unalign_data(vaddr: int, fullva: int, uid: int) -> dict[str, int]:
        return payload("unalign_tail", accessType_instrType=1, uop_robIdx_value=uid,
                       uop_fuOpType=0x2, vaddr=vaddr, fullva=fullva, mask=0x0F, paddr=0x30)

    def replay_data(entrance: int, vaddr: int, fullva: int, uid: int) -> dict[str, int]:
        return payload("replay", entrance=entrance, accessType_instrType=1,
                       uop_robIdx_value=uid, uop_fuOpType=0x2,
                       uop_lqIdx_flag=0, uop_lqIdx_value=0,
                       vaddr=vaddr, fullva=fullva, size=0, mask=0x01)

    def fast_data(vaddr: int, fullva: int, uid: int) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=1,
                       uop_robIdx_value=uid, uop_fuOpType=0x2,
                       vaddr=vaddr, fullva=fullva, size=0, mask=0x01, paddr=0x40)

    def ldin_data(src0: int, uid: int) -> dict[str, int]:
        return payload("ldin", fuOpType=0x2, src_0=src0, imm=0x10,
                       robIdx_value=uid, lqIdx_flag=0, lqIdx_value=0)

    # Single sources.
    await offer_payload(env, "unalign_tail", unalign_data(0x11111, 0x1111111111111111, 0x11)); total += 1
    await offer_payload(env, "replay", replay_data(0x02, 0x22222, 0x2222222222222222, 0x12)); total += 1
    await offer_payload(env, "replay", replay_data(0x00, 0x33333, 0x3333333333333333, 0x13)); total += 1
    await offer_payload(env, "ldin", ldin_data(0x44000, 0x14)); total += 1
    await offer_payload(env, "fast_replay", fast_data(0x55555, 0x5555555555555555, 0x15)); total += 1

    # fastReplay + ldin same cycle: cross-lane vaddr (ldin) vs fullva (fastReplay).
    handles = await concurrent_offers(env, [
        ("fast_replay", fast_data(0x66666, 0x6666666666666666, 0x16)),
        ("ldin", ldin_data(0x77000, 0x17)),
    ])
    assert all(h.accepted for h in handles)
    first_tick = min(h.tick for h in handles)
    snap = env.snapshot_at(first_tick)
    model = compute_cycle(snap)
    assert model.arb_source == "fast_replay"
    assert model.expected["tlb_req.valid"] == 1
    assert model.expected["tlb_req.bits.vaddr"] == ((0x77000 + 0x10) & ((1 << 50) - 1))
    assert model.expected["tlb_req.bits.fullva"] == 0x6666666666666666
    assert model.expected["tlb_req.bits.checkfullva"] == 0
    total += 2

    # unalignTail + replayHi + ldin: chain priority unalignTail.
    handles = await concurrent_offers(env, [
        ("unalign_tail", unalign_data(0x88888, 0x8888888888888888, 0x18)),
        ("replay", replay_data(0x02, 0x99999, 0x9999999999999999, 0x19)),
        ("ldin", ldin_data(0xAA000, 0x1A)),
    ])
    assert all(h.accepted for h in handles)
    total += 3

    # replayHi + fastReplay + ldin: chain picks replayHi; arb picks replayHi.
    handles = await concurrent_offers(env, [
        ("replay", replay_data(0x02, 0xBBBBB, 0xBBBBBBBBBBBBBBBB, 0x1B)),
        ("fast_replay", fast_data(0xCCCCC, 0xCCCCCCCCCCCCCCCC, 0x1C)),
        ("ldin", ldin_data(0xDD000, 0x1D)),
    ])
    assert all(h.accepted for h in handles)
    total += 3

    # replayLo + ldin (non-younger): chain picks replayLo.
    handles = await concurrent_offers(env, [
        ("replay", replay_data(0x00, 0xEEEEE, 0xEEEEEEEEEEEEEEEE, 0x1E)),
        ("ldin", ldin_data(0x12000, 0x1F)),
    ])
    assert all(h.accepted for h in handles)
    total += 2

    # Backpressure: tlbReq.valid=0 while ready=0; after release valid=1.
    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", ldin_data(0x13000, 0x20))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.tlb_req.valid") == 0
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(
        snaps,
        ("tlb_req.valid", "tlb_req.bits.vaddr", "tlb_req.bits.fullva", "tlb_req.bits.checkfullva"),
    )
    tlb_valid_models = [m for m in models if m.expected["tlb_req.valid"] == 1]
    assert tlb_valid_models
    fast_only = [m for m in models if m.arb_source == "fast_replay" and m.arb_valid
                 and not m.state.lanes["ldin"].valid]
    assert fast_only and all(m.expected["tlb_req.valid"] == 0 for m in fast_only)
    assert any(m.state.lanes["unalign_tail"].valid for m in tlb_valid_models)
    assert any(m.state.lanes["replay"].valid for m in tlb_valid_models)
    assert any(m.state.lanes["ldin"].valid for m in tlb_valid_models)
    assert any(m.state.dcache_req_ready == 0 and m.expected["tlb_req.valid"] == 0 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-TLB-FIELDS")
async def test_scenario_s_tlb_fields(env):
    """S-TLB-FIELDS: hyperinst/hlvx/cmd/kill/fromHwPrefetch/debug_robIdx on valid cycles."""
    start = await reset_env(env)
    total = 0
    fu_values = (0x00, 0x01, 0x20, 0x21, 0x40, 0x41, 0x60, 0x61)
    for idx, fu in enumerate(fu_values):
        await offer_payload(env, "unalign_tail", payload(
            "unalign_tail", accessType_instrType=1, accessType_pftType=0, accessType_pftCoh=0,
            uop_fuOpType=fu, uop_robIdx_flag=idx & 1, uop_robIdx_value=0x10 + idx,
            uop_robIdx_isFormer=(idx >> 1) & 1,
            vaddr=0x100 + idx * 0x10, fullva=0x100 + idx * 0x10, mask=0x0F, paddr=0x20,
        ))
        total += 1
    combo_idx = 0
    for instr_type in (1, 4):
        for pft_bit1 in (0, 1):
            for pft_coh in (0, 1):
                pft_type = 2 if pft_bit1 else 0
                await offer_payload(env, "unalign_tail", payload(
                    "unalign_tail", accessType_instrType=instr_type,
                    accessType_pftType=pft_type, accessType_pftCoh=pft_coh,
                    uop_fuOpType=0x02, uop_robIdx_value=0x30 + combo_idx,
                    vaddr=0x300 + combo_idx * 0x10, fullva=0x300 + combo_idx * 0x10,
                    mask=0x0F, paddr=0x30,
                ))
                combo_idx += 1
                total += 1

    await offer_payload(env, "replay", payload(
        "replay", entrance=0x02, accessType_instrType=4,
        uop_fuOpType=0x42, uop_robIdx_flag=1, uop_robIdx_value=0x51,
        uop_robIdx_isFormer=1, uop_lqIdx_flag=0, uop_lqIdx_value=0,
        vaddr=0x510, fullva=0x510, size=0, mask=0x01, uncacheReplay=1, ncReplay=0,
    )); total += 1
    await offer_payload(env, "replay", payload(
        "replay", entrance=0x00, accessType_instrType=4,
        uop_fuOpType=0x02, uop_robIdx_value=0x52,
        uop_lqIdx_flag=0, uop_lqIdx_value=0,
        vaddr=0x520, fullva=0x520, size=0, mask=0x01, uncacheReplay=0, ncReplay=1,
    )); total += 1

    for idx, fu in enumerate((0x01, 0x00, 0x05, 0x03)):
        await offer_payload(env, "ldin", payload(
            "ldin", fuOpType=fu, src_0=0x600 + idx * 0x10, imm=0,
            robIdx_flag=idx & 1, robIdx_value=0x60 + idx,
            robIdx_isFormer=1 - (idx & 1), lqIdx_flag=0, lqIdx_value=0,
        ))
        total += 1

    # Cross-lane fastReplay + ldin: vaddr/tlbFuOpType from ldin, arb.out fields from fast.
    for idx, (fast_instr, fast_pft, fast_coh, ldin_fu) in enumerate((
        (4, 0, 1, 0x21), (4, 2, 0, 0x41),
    )):
        handles = await concurrent_offers(env, [
            ("fast_replay", payload(
                "fast_replay", entrance=0x11, accessType_instrType=fast_instr,
                accessType_pftType=fast_pft, accessType_pftCoh=fast_coh,
                uop_fuOpType=0x10 + idx, uop_robIdx_flag=idx,
                uop_robIdx_value=0x71 + idx, uop_robIdx_isFormer=1 - idx,
                vaddr=0x700 + idx * 0x20, fullva=0x70000 + idx * 0x20,
                size=0, mask=0x01, paddr=0x40 + idx,
            )),
            ("ldin", payload(
                "ldin", fuOpType=ldin_fu, src_0=0x800 + idx * 0x20, imm=0x4,
                robIdx_value=0x81 + idx, lqIdx_flag=0, lqIdx_value=0,
            )),
        ])
        assert all(h.accepted for h in handles)
        first_tick = min(h.tick for h in handles)
        snap = env.snapshot_at(first_tick)
        model = compute_cycle(snap)
        assert model.arb_source == "fast_replay"
        assert model.expected["tlb_req.valid"] == 1
        ldin_synth = (0x800 + idx * 0x20 + 4) & ((1 << 50) - 1)
        assert model.expected["tlb_req.bits.vaddr"] == ldin_synth
        assert model.expected["tlb_req.bits.fullva"] == 0x70000 + idx * 0x20
        assert model.expected["tlb_req.bits.vaddr"] != model.expected["tlb_req.bits.fullva"]
        total += 2

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("tlb_req", "pipe_out.valid"))
    valid_models = [m for m in models if m.expected["tlb_req.valid"] == 1]
    hyper_pairs = {
        (m.expected["tlb_req.bits.hyperinst"], m.expected["tlb_req.bits.hlvx"])
        for m in valid_models
    }
    assert {(1, 1), (1, 0), (0, 0)} <= hyper_pairs, hyper_pairs
    assert {m.expected["tlb_req.bits.cmd"] for m in valid_models} == {0, 1}
    assert {m.expected["tlb_req.bits.fromHwPrefetch"] for m in valid_models} == {0, 1}
    assert {m.expected["tlb_req.bits.kill"] for m in valid_models} == {0, 1}
    assert any(m.expected["tlb_req.valid"] == 0 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-DCACHE-REQ")
async def test_scenario_s_dcache_req(env):
    """S-DCACHE-REQ: prefetch_i/uncacheReplay suppression, ready gating and TLB/forward rules."""
    start = await reset_env(env)
    total = 0

    def unalign_data(instr_type: int, pft_type: int, pft_coh: int, uncache: int, uid: int) -> dict[str, int]:
        return payload("unalign_tail", accessType_instrType=instr_type,
                       accessType_pftType=pft_type, accessType_pftCoh=pft_coh,
                       uop_robIdx_value=uid, uop_fuOpType=0x2,
                       vaddr=0x100 + uid * 0x10, fullva=0x100 + uid * 0x10,
                       mask=0x0F, paddr=0x20, uncacheReplay=uncache, ncReplay=0)

    def replay_data(entrance: int, uncache: int, uid: int) -> dict[str, int]:
        return payload("replay", entrance=entrance, accessType_instrType=1,
                       uop_robIdx_value=uid, uop_fuOpType=0x2,
                       uop_lqIdx_flag=0, uop_lqIdx_value=0,
                       vaddr=0x200 + uid * 0x10, fullva=0x200 + uid * 0x10,
                       size=0, mask=0x01, uncacheReplay=uncache, ncReplay=0)

    def fast_data(instr_type: int, pft_type: int, uid: int) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=instr_type,
                       accessType_pftType=pft_type, accessType_pftCoh=0,
                       uop_robIdx_value=uid, uop_fuOpType=0x2,
                       vaddr=0x300 + uid * 0x10, fullva=0x300 + uid * 0x10,
                       size=0, mask=0x01, paddr=0x30, uncacheReplay=0, ncReplay=0)

    def ldin_data(fu: int, uid: int) -> dict[str, int]:
        return payload("ldin", fuOpType=fu, src_0=0x400 + uid * 0x10, imm=0,
                       robIdx_value=uid, lqIdx_flag=0, lqIdx_value=0)

    cases = [
        ("unalign_tail", unalign_data(4, 1, 0, 0, 0x11)),  # prefetch_i suppressed
        ("unalign_tail", unalign_data(4, 2, 0, 0, 0x12)),  # prefetch_r not suppressed
        ("unalign_tail", unalign_data(1, 0, 0, 0, 0x13)),  # normal load
        ("unalign_tail", unalign_data(1, 0, 0, 1, 0x14)),  # uncache replay suppressed
        ("replay", replay_data(0x02, 1, 0x15)),             # replayHi uncache suppressed
        ("replay", replay_data(0x00, 0, 0x16)),             # replayLo normal
        ("fast_replay", fast_data(1, 0, 0x17)),             # fast normal
        ("fast_replay", fast_data(4, 1, 0x18)),             # fast prefetch_i suppressed
        ("ldin", ldin_data(0x0, 0x19)),                     # ldin prefetch_r not suppressed
        ("ldin", ldin_data(0x1, 0x1A)),                     # ldin prefetch_i suppressed
        ("ldin", ldin_data(0x5, 0x1B)),                     # ldin write prefetch not suppressed
        ("ldin", ldin_data(0x2, 0x1C)),                     # ldin normal scalar
    ]
    for lane, data in cases:
        handle = await offer_payload(env, lane, data)
        assert handle.accepted
        total += 1

    # Backpressure ready=0: dcacheReq.valid is not gated by ready; pipeOut not updated.
    await env.set_dcache_req_ready(0)
    task = env.submit("unalign_tail", unalign_data(1, 0, 0, 0, 0x21))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.dcache_req.valid") == 1
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    await env.set_dcache_req_ready(0)
    task = env.submit("unalign_tail", unalign_data(4, 1, 0, 0, 0x22))
    await env.advance_cycles(1)
    assert not task.done()
    blocked2 = env.last_snapshot
    assert blocked2 is not None
    assert snapshot_value(blocked2, "outputs.dcache_req.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(
        snaps,
        ("dcache_req.valid", "pipe_out.valid", "tlb_req.valid",
         "sq_sb_forward_req.valid", "uncache_forward_req.valid",
         "mshr_forward_req.valid", "tld_forward_req.valid",
         "uncache_bypass_req.valid"),
    )
    assert {m.expected["dcache_req.valid"] for m in models if m.arb_valid} == {0, 1}
    assert any(m.state.dcache_req_ready == 0 and m.arb_valid and m.expected["dcache_req.valid"] == 1
               and m.pipe_in_valid == 0 for m in models)
    assert any(m.expected["tlb_req.valid"] == 1 and m.expected["dcache_req.valid"] == 0 for m in models)
    assert any(m.expected["uncache_forward_req.valid"] == 1 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-DCACHE-FIELDS")
async def test_scenario_s_dcache_fields(env):
    """S-DCACHE-FIELDS: dcache cmd/instrtype/vaddr/mask/lqIdx encoding on valid cycles."""
    start = await reset_env(env)
    total = 0

    def unalign_data(instr_type: int, pft_coh: int, uid: int, vaddr: int, mask: int, lq_flag: int, lq_val: int) -> dict[str, int]:
        return payload("unalign_tail", accessType_instrType=instr_type,
                       accessType_pftType=0, accessType_pftCoh=pft_coh,
                       uop_robIdx_value=uid, uop_lqIdx_flag=lq_flag,
                       uop_lqIdx_value=lq_val, vaddr=vaddr, fullva=vaddr,
                       mask=mask, paddr=0x20, uncacheReplay=0, ncReplay=0)

    def replay_data(instr_type: int, uid: int, vaddr: int, mask: int, lq_flag: int, lq_val: int) -> dict[str, int]:
        return payload("replay", entrance=0x02, accessType_instrType=instr_type,
                       uop_robIdx_value=uid, uop_lqIdx_flag=lq_flag,
                       uop_lqIdx_value=lq_val, vaddr=vaddr, fullva=vaddr,
                       size=0, mask=mask, uncacheReplay=0, ncReplay=0)

    def fast_data(instr_type: int, pft_coh: int, uid: int, vaddr: int, mask: int, lq_flag: int, lq_val: int) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=instr_type,
                       accessType_pftType=0, accessType_pftCoh=pft_coh,
                       uop_robIdx_value=uid, uop_lqIdx_flag=lq_flag,
                       uop_lqIdx_value=lq_val, vaddr=vaddr, fullva=vaddr,
                       size=0, mask=mask, paddr=0x30, uncacheReplay=0, ncReplay=0)

    def ldin_data(fu: int, uid: int, src0: int, lq_flag: int, lq_val: int) -> dict[str, int]:
        return payload("ldin", fuOpType=fu, src_0=src0, imm=0,
                       robIdx_value=uid, lqIdx_flag=lq_flag, lqIdx_value=lq_val)

    offers = [
        ("unalign_tail", unalign_data(1, 0, 0x11, 0x1111, 0x00F0, 0, 0x11)),
        ("unalign_tail", unalign_data(1, 1, 0x12, 0x2222, 0x0F00, 1, 0x22)),
        ("unalign_tail", unalign_data(4, 0, 0x13, 0x3333, 0x00FF, 0, 0x33)),
        ("unalign_tail", unalign_data(4, 1, 0x14, 0x4444, 0x0FF0, 1, 0x44)),
        ("fast_replay", fast_data(1, 0, 0x15, 0x5555, 0x00AA, 0, 0x15)),
        ("fast_replay", fast_data(4, 1, 0x16, 0x6666, 0x0AA0, 1, 0x26)),
        ("replay", replay_data(1, 0x17, 0x7777, 0x0077, 0, 0x37)),
        ("replay", replay_data(4, 0x18, 0x8888, 0x0880, 1, 0x48)),
        ("replay", payload("replay", entrance=0x00, accessType_instrType=1,
                           uop_robIdx_value=0x1D, uop_lqIdx_flag=1,
                           uop_lqIdx_value=0x4D, vaddr=0x7D7D, fullva=0x7D7D,
                           size=1, mask=0x007E, uncacheReplay=0, ncReplay=0)),
        ("ldin", ldin_data(0x0, 0x19, 0x9001, 0, 0x59)),
        ("ldin", ldin_data(0x2, 0x1A, 0x9003, 1, 0x6A)),
        ("ldin", ldin_data(0x5, 0x1B, 0xA005, 0, 0x7B)),
        ("ldin", ldin_data(0x3, 0x1C, 0xB007, 1, 0x1C)),
    ]
    for lane, data in offers:
        handle = await offer_payload(env, lane, data)
        assert handle.accepted
        total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("dcache_req", "pipe_out.valid"))
    valid_models = [m for m in models if m.expected["dcache_req.valid"] == 1]
    assert valid_models
    assert {m.expected["dcache_req.bits.cmd"] for m in valid_models} == {0, 2, 3}
    assert {m.expected["dcache_req.bits.instrtype"] for m in valid_models} == {0, 3}
    assert any(m.arb_source == "replay_hi" for m in valid_models)
    assert any(m.arb_source == "fast_replay" for m in valid_models)
    assert any(m.arb_source == "ldin" for m in valid_models)
    assert any(m.arb_source == "unalign_tail" for m in valid_models)
    await finish_clean(env)


@pytest.mark.scenario("S-FWD-SQSB")
async def test_scenario_s_fwd_sqsb(env):
    """S-FWD-SQSB: sqSbForwardReq valid and field mapping across lanes and backpressure."""
    start = await reset_env(env)
    total = 0

    def common_uop(tag: int) -> dict[str, int]:
        return {
            "uop_robIdx_value": 0x10 + tag,
            "uop_sqIdx_first_flag": tag & 1,
            "uop_sqIdx_second_flag": (tag >> 1) & 1,
            "uop_sqIdx_value": (tag * 7 + 1) & 0x3F,
            "uop_loadWaitBit": (tag >> 2) & 1,
            "uop_loadWaitStrict": (tag >> 3) & 1,
            "uop_waitSqIdx_first_flag": 1 - (tag & 1),
            "uop_waitSqIdx_second_flag": (tag >> 1) & 1,
            "uop_waitSqIdx_value": (tag * 11 + 3) & 0x3F,
        }

    unalign = payload("unalign_tail", accessType_instrType=1, **common_uop(1),
                      vaddr=0x11110, fullva=0x11110, mask=0x0F, paddr=0x20)
    replay_hi = payload("replay", entrance=0x02, accessType_instrType=1, **common_uop(2),
                        uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x22220,
                        fullva=0x22220, size=1, mask=0x03)
    replay_lo = payload("replay", entrance=0x00, accessType_instrType=1, **common_uop(3),
                        uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x33330,
                        fullva=0x33330, size=2, mask=0x0F)
    fast = payload("fast_replay", entrance=0x11, accessType_instrType=1, **common_uop(4),
                   vaddr=0x44440, fullva=0x44440, size=3, mask=0xFF, paddr=0x40)
    ldin = payload("ldin", fuOpType=0x4, src_0=0x55550, imm=0,
                   robIdx_value=0x55, sqIdx_first_flag=1, sqIdx_second_flag=0,
                   sqIdx_value=0x2A, loadWaitBit=0, loadWaitStrict=1,
                   waitSqIdx_first_flag=1, waitSqIdx_second_flag=1,
                   waitSqIdx_value=0x3B, lqIdx_flag=0, lqIdx_value=0)

    for lane, data in (
        ("unalign_tail", unalign), ("replay", replay_hi), ("replay", replay_lo),
        ("fast_replay", fast), ("ldin", ldin),
    ):
        handle = await offer_payload(env, lane, data)
        assert handle.accepted
        total += 1

    # Idle no-valid cycle.
    await env.advance_cycles(1)

    # Multi-lane competition rounds with distinct per-lane fields.
    for tag, replay_entrance in (("hi", 0x02), ("lo", 0x00)):
        items = [
            ("unalign_tail", payload("unalign_tail", accessType_instrType=1, **common_uop(0x21),
                                     vaddr=0x61110, fullva=0x61110, mask=0x0F, paddr=0x21)),
            ("replay", payload("replay", entrance=replay_entrance, accessType_instrType=1,
                               **common_uop(0x22), uop_lqIdx_flag=0, uop_lqIdx_value=0,
                               vaddr=0x62220, fullva=0x62220, size=1, mask=0x03)),
            ("fast_replay", payload("fast_replay", entrance=0x11, accessType_instrType=1,
                                    **common_uop(0x23), vaddr=0x64440, fullva=0x64440,
                                    size=2, mask=0x0F, paddr=0x41)),
            ("ldin", payload("ldin", fuOpType=0x6, src_0=0x65550, imm=0,
                             robIdx_value=0x66, sqIdx_first_flag=0, sqIdx_second_flag=1,
                             sqIdx_value=0x2B, loadWaitBit=1, loadWaitStrict=0,
                             waitSqIdx_first_flag=0, waitSqIdx_second_flag=1,
                             waitSqIdx_value=0x3C, lqIdx_flag=0, lqIdx_value=0)),
        ]
        handles = await concurrent_offers(env, items)
        assert all(h.accepted for h in handles)
        total += len(items)

    # Backpressure: sqSbForwardReq.valid follows arb.out_valid; pipeOut not updated.
    await env.set_dcache_req_ready(0)
    task = env.submit("unalign_tail", payload(
        "unalign_tail", accessType_instrType=1, **common_uop(0x31),
        vaddr=0x71110, fullva=0x71110, mask=0x0F, paddr=0x22,
    ))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.sq_sb_forward_req.valid") == 1
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("sq_sb_forward_req", "pipe_out.valid"))
    accepted = [m for m in models if m.pipe_in_valid]
    assert {m.arb_source for m in accepted} == {
        "unalign_tail", "replay_hi", "replay_lo", "fast_replay", "ldin"
    }
    assert any(m.arb_valid == 0 for m in models)
    assert any(m.state.dcache_req_ready == 0 and m.arb_valid == 1
               and m.expected["sq_sb_forward_req.valid"] == 1
               and m.pipe_in_valid == 0 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-FWD-REPLAY")
async def test_scenario_s_fwd_replay(env):
    """S-FWD-REPLAY: high-priority replay forward/bypass gating, low-priority/ldin no forward."""
    start = await reset_env(env)
    total = 0

    def replay_data(entrance: int, uncache: int, fwd: int, nc: int, uid: int) -> dict[str, int]:
        return payload(
            "replay", entrance=entrance, accessType_instrType=1,
            uop_robIdx_value=0x10 + uid, uop_lqIdx_flag=uid & 1,
            uop_lqIdx_value=(uid * 5 + 1) & 0x7F,
            uop_fuOpType=0x2, vaddr=0x1000 + uid * 0x10,
            fullva=0x1000 + uid * 0x10, size=1, mask=0x03,
            mshrId=(uid + 1) & 0xF, replayQueueIdx=(uid * 3) & 0x3F,
            forwardDChannel=fwd, uncacheReplay=uncache, ncReplay=nc,
        )

    uid = 0
    for uncache, fwd, nc in ((0, 0, 0), (0, 1, 0), (0, 1, 1), (1, 0, 0),
                             (1, 0, 1), (1, 1, 0), (1, 1, 1)):
        uid += 1
        handle = await offer_payload(env, "replay", replay_data(0x02, uncache, fwd, nc, uid))
        assert handle.accepted
        total += 1

    for uncache, fwd, nc in ((1, 1, 0), (1, 1, 1), (0, 1, 0), (1, 0, 1)):
        uid += 1
        handle = await offer_payload(env, "replay", replay_data(0x00, uncache, fwd, nc, uid))
        assert handle.accepted
        total += 1

    await offer_payload(env, "ldin", payload(
        "ldin", fuOpType=0x5, src_0=0x2000, imm=0,
        robIdx_value=0x70, lqIdx_flag=1, lqIdx_value=0x55))
    total += 1

    # Backpressure: ready=0 blocks replayHi and thus all forward/bypass outputs.
    await env.set_dcache_req_ready(0)
    task = env.submit("replay", replay_data(0x02, 1, 1, 1, 0x20))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    for out in ("uncache_forward_req", "mshr_forward_req", "tld_forward_req", "uncache_bypass_req"):
        assert snapshot_value(blocked, f"outputs.{out}.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(
        snaps,
        ("uncache_forward_req", "mshr_forward_req", "tld_forward_req",
         "uncache_bypass_req", "pipe_out.valid"),
    )
    accepted = [m for m in models if m.pipe_in_valid]
    assert any(m.expected["uncache_forward_req.valid"] == 1 for m in accepted)
    assert any(m.expected["mshr_forward_req.valid"] == 1 for m in accepted)
    assert any(m.expected["tld_forward_req.valid"] == 1 for m in accepted)
    assert any(m.expected["uncache_bypass_req.valid"] == 1 for m in accepted)
    low_ldin = [m for m in accepted if m.arb_source in ("replay_lo", "ldin")]
    assert low_ldin and all(
        m.expected["uncache_forward_req.valid"] == 0
        and m.expected["mshr_forward_req.valid"] == 0
        and m.expected["tld_forward_req.valid"] == 0
        and m.expected["uncache_bypass_req.valid"] == 0
        for m in low_ldin
    )
    assert any(m.state.dcache_req_ready == 0 and m.state.lanes["replay"].valid == 1
               and m.expected["uncache_forward_req.valid"] == 0 for m in models)
    assert any(m.expected["uncache_bypass_req.bits.isNCReplay"] == 1 for m in accepted)
    assert any(m.expected["uncache_bypass_req.bits.isMMIOReplay"] == 1 for m in accepted)
    await finish_clean(env)



@pytest.mark.scenario("S-WAKEUP")
async def test_scenario_s_wakeup(env):
    """S-WAKEUP: need priority, scalar/prefetch gating and crossBank wakeup suppression."""
    start = await reset_env(env)
    total = 0

    def unalign_w(uid: int, rf: int, fp: int, pdest: int, instr_type: int = 1) -> dict[str, int]:
        return payload("unalign_tail", accessType_instrType=instr_type,
                       uop_robIdx_value=0x10 + uid, uop_rfWen=rf, uop_fpWen=fp,
                       uop_pdest=pdest, vaddr=0x100 + uid * 0x10,
                       fullva=0x100 + uid * 0x10, mask=0x0F, paddr=0x20)

    def replay_w(entrance: int, uid: int, rf: int, fp: int, pdest: int,
                 size: int = 0, low: int = 0, instr_type: int = 1) -> dict[str, int]:
        return payload("replay", entrance=entrance, accessType_instrType=instr_type,
                       uop_robIdx_value=0x20 + uid, uop_rfWen=rf, uop_fpWen=fp,
                       uop_pdest=pdest, uop_lqIdx_flag=0, uop_lqIdx_value=0,
                       vaddr=0x200 + low, fullva=0x200 + low, size=size, mask=0x01)

    def fast_w(uid: int, rf: int, fp: int, pdest: int, size: int = 0,
               low: int = 0, instr_type: int = 1) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=instr_type,
                       accessType_pftType=0, accessType_pftCoh=0,
                       uop_robIdx_value=0x30 + uid, uop_rfWen=rf, uop_fpWen=fp,
                       uop_pdest=pdest, vaddr=0x300 + low, fullva=0x300 + low,
                       size=size, mask=0x01, paddr=0x30)

    def ldin_w(uid: int, rf: int, fp: int, pdest: int, fu: int = 0x2,
               low: int = 0, lq_flag: int = 0, lq_val: int = 0) -> dict[str, int]:
        return payload("ldin", fuOpType=fu, src_0=0x400 + low, imm=0,
                       robIdx_value=0x40 + uid, rfWen=rf, fpWen=fp, pdest=pdest,
                       lqIdx_flag=lq_flag, lqIdx_value=lq_val)

    # Positive single-lane wakeups.
    await offer_payload(env, "unalign_tail", unalign_w(1, 1, 0, 0x11)); total += 1
    await offer_payload(env, "replay", replay_w(0x02, 2, 0, 1, 0x12)); total += 1
    await offer_payload(env, "replay", replay_w(0x00, 3, 1, 1, 0x13)); total += 1
    await offer_payload(env, "fast_replay", fast_w(4, 1, 0, 0x14)); total += 1
    await offer_payload(env, "ldin", ldin_w(5, 0, 1, 0x15, fu=0x2, low=0)); total += 1

    # Negative: instrType[0]=0 / ldin fuOpType[0]=1 -> no need.
    await offer_payload(env, "unalign_tail", unalign_w(6, 1, 1, 0x16, instr_type=0)); total += 1
    await offer_payload(env, "replay", replay_w(0x02, 7, 1, 1, 0x17, instr_type=0)); total += 1
    await offer_payload(env, "fast_replay", fast_w(8, 1, 1, 0x18, instr_type=0)); total += 1
    await offer_payload(env, "ldin", ldin_w(9, 1, 1, 0x19, fu=0x1)); total += 1

    # Vector-like instrType[0]=0: instrType[1]=1 must pass through and produce no wakeup.
    await offer_payload(env, "fast_replay", fast_w(0x0E, 1, 1, 0x1E, instr_type=2)); total += 1
    await offer_payload(env, "fast_replay", fast_w(0x0F, 1, 1, 0x1F, instr_type=6)); total += 1

    # crossBank boundary 15 vs 16 for ldin scalar and fast scalar.
    await offer_payload(env, "ldin", ldin_w(10, 1, 0, 0x1A, fu=0x4, low=0xD)); total += 1  # upBound 16
    await offer_payload(env, "ldin", ldin_w(11, 1, 0, 0x1B, fu=0x4, low=0xC)); total += 1  # upBound 15
    await offer_payload(env, "fast_replay", fast_w(12, 1, 1, 0x1C, size=2, low=0xD)); total += 1  # upBound 16
    await offer_payload(env, "fast_replay", fast_w(13, 1, 1, 0x1D, size=2, low=0xC)); total += 1  # upBound 15

    # Multi-lane priority combinations: only the accepted lane supplies wakeup fields.
    rounds = [
        [
            ("unalign_tail", unalign_w(0x21, 1, 0, 0x21)),
            ("replay", replay_w(0x02, 0x22, 0, 1, 0x22)),
            ("fast_replay", fast_w(0x23, 1, 1, 0x23)),
            ("ldin", ldin_w(0x24, 0, 0, 0x24, fu=0x2, low=0)),
        ],
        [
            ("replay", replay_w(0x00, 0x25, 1, 0, 0x25)),
            ("fast_replay", fast_w(0x26, 0, 1, 0x26)),
            ("ldin", ldin_w(0x27, 1, 1, 0x27, fu=0x2, low=0)),
        ],
        [
            ("fast_replay", fast_w(0x28, 1, 0, 0x28)),
            ("ldin", ldin_w(0x29, 0, 1, 0x29, fu=0x2, low=0)),
        ],
        [
            ("unalign_tail", unalign_w(0x2A, 0, 1, 0x2A)),
            ("ldin", ldin_w(0x2B, 1, 0, 0x2B, fu=0x2, low=0)),
        ],
        [
            ("replay", replay_w(0x02, 0x2C, 1, 1, 0x2C)),
            ("ldin", ldin_w(0x2D, 1, 1, 0x2D, fu=0x2, low=0)),
        ],
    ]
    for items in rounds:
        handles = await concurrent_offers(env, items)
        assert all(h.accepted for h in handles)
        total += len(items)

    # Backpressure blocks wakeup through ready conditions.
    await env.set_dcache_req_ready(0)
    task = env.submit("unalign_tail", unalign_w(0x31, 1, 1, 0x31))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.wakeup.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", ldin_w(0x32, 1, 1, 0x32, fu=0x2, low=0))
    await env.advance_cycles(1)
    assert not task.done()
    blocked2 = env.last_snapshot
    assert blocked2 is not None
    assert snapshot_value(blocked2, "outputs.wakeup.valid") == 0
    await env.set_dcache_req_ready(1)
    await task
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(
        snaps, ("wakeup", "pipe_out.valid", "pipe_out.bits.accessType_instrType")
    )
    accepted = [m for m in models if m.pipe_in_valid]
    wake_sources = {m.arb_source for m in accepted if m.expected["wakeup.valid"] == 1}
    assert wake_sources == {"unalign_tail", "replay_hi", "replay_lo", "fast_replay", "ldin"}, wake_sources
    assert any(m.expected["wakeup.valid"] == 0 and m.arb_valid for m in models)
    assert any(m.cross_bank == 1 and m.expected["wakeup.valid"] == 0 for m in accepted)
    assert any(m.cross_bank == 0 and m.expected["wakeup.valid"] == 1 for m in accepted)
    vector_fast = [
        m for m in accepted
        if m.arb_source == "fast_replay"
        and (m.state.lanes["fast_replay"].bits["accessType_instrType"] & 0x2)
    ]
    assert {m.state.lanes["fast_replay"].bits["accessType_instrType"] for m in vector_fast} == {2, 6}
    assert all(m.expected["wakeup.valid"] == 0 for m in vector_fast)
    assert any(m.state.dcache_req_ready == 0 and m.arb_valid and m.expected["wakeup.valid"] == 0
               for m in models)
    multi = [m for m in models if sum(1 for l in m.state.lanes.values() if l.valid) >= 2
             and m.pipe_in_valid]
    assert multi, "missing multi-lane wakeup priority snapshot"
    await finish_clean(env)


@pytest.mark.scenario("S-REG-PIPEOUT")
async def test_scenario_s_reg_pipeout(env):
    """S-REG-PIPEOUT: single-depth pipeOut update/hold, backpressure, reset sequences."""
    start = await reset_env(env)
    total = 0

    def unalign_p(uid: int) -> dict[str, int]:
        return payload("unalign_tail", accessType_instrType=1, uop_robIdx_value=0x10 + uid,
                       vaddr=0x100 + uid * 0x10, fullva=0x100 + uid * 0x10,
                       mask=0x0F, paddr=0x20 + uid)

    def ldin_p(uid: int, fu: int = 0x2) -> dict[str, int]:
        return payload("ldin", fuOpType=fu, src_0=0x200 + uid * 0x10, imm=uid,
                       robIdx_value=0x40 + uid, lqIdx_flag=0, lqIdx_value=0)

    def fast_p(uid: int) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=1,
                       uop_robIdx_value=0x60 + uid, vaddr=0x600 + uid * 0x10,
                       fullva=0x600 + uid * 0x10, size=0, mask=0x01, paddr=0x50)

    # Continuous multi-lane issue (consecutive accepts when available).
    handles = await concurrent_offers(env, [
        ("unalign_tail", unalign_p(1)), ("fast_replay", fast_p(2)), ("ldin", ldin_p(3)),
    ])
    assert all(h.accepted for h in handles)
    total += 3

    # Gap transactions: accepted then idle edges.
    await env.advance_cycles(2)
    h = await offer_payload(env, "replay", payload(
        "replay", entrance=0x02, accessType_instrType=1, uop_robIdx_value=0x70,
        uop_lqIdx_flag=0, uop_lqIdx_value=0, vaddr=0x700, fullva=0x700,
        size=0, mask=0x01,
    ))
    assert h.accepted
    total += 1
    await env.advance_cycles(2)

    # Backpressure: no pipeOut update; after release single response at accepting edge.
    await env.set_dcache_req_ready(0)
    task = env.submit("unalign_tail", unalign_p(4))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    h = await task
    assert h.accepted
    total += 1

    # Reset in idle: valid clears; following transaction appears once.
    await env.advance_cycles(1)
    await env.reset(hold_cycles=1, dcache_req_ready=1)
    reset_snap = env.last_snapshot
    assert reset_snap is not None
    assert snapshot_value(reset_snap, "inputs.reset") == 1
    assert snapshot_value(reset_snap, "outputs.pipe_out.valid") == 0
    h = await offer_payload(env, "ldin", ldin_p(5))
    assert h.accepted
    total += 1

    # Reset after a valid response (pipeOut valid=1 on previous edge).
    await env.reset(hold_cycles=1, dcache_req_ready=1)
    h = await offer_payload(env, "fast_replay", fast_p(6))
    assert h.accepted
    total += 1
    prev_valid_snap = env.snapshot_at(h.tick)
    assert snapshot_value(prev_valid_snap, "outputs.pipe_out.valid") == 1
    await env.reset(hold_cycles=2, dcache_req_ready=1)
    await env.advance_cycles(1)
    reset_models = [compute_cycle(s) for s in snapshots_from(env, start) if compute_cycle(s).state.reset]
    assert reset_models
    assert all(m.expected["pipe_out.valid"] == 0 for m in reset_models)
    h = await offer_payload(env, "ldin", ldin_p(7))
    assert h.accepted
    total += 1

    # Reset during backpressure with pending request held.
    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", ldin_p(8))
    await env.advance_cycles(1)
    assert not task.done()
    await env.reset(hold_cycles=2, dcache_req_ready=0)
    await env.advance_cycles(1)
    assert not task.done(), "pending request must not be accepted while dcacheReq_ready=0 during reset"
    await env.set_dcache_req_ready(1)
    h = await task
    assert h.accepted
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("pipe_out",))
    assert any(m.state.reset == 1 and m.expected["pipe_out.valid"] == 0 for m in models)
    assert any(m.state.dcache_req_ready == 0 and m.arb_valid and m.pipe_in_valid == 0 for m in models)
    accepted = [m for m in models if m.pipe_in_valid]
    assert accepted and all(m.expected["pipe_out.valid"] == 1 for m in accepted)
    idle_after = [m for m in models if m.state.reset == 0 and m.arb_valid == 0]
    assert idle_after and all(m.expected["pipe_out.valid"] == 0 for m in idle_after)
    assert any(1 for m in accepted)
    # Consecutive accepted edges (continuous issue) should be produced by the concurrent round.
    consecutive = any(
        models[i].pipe_in_valid == 1 and models[i + 1].pipe_in_valid == 1
        for i in range(len(models) - 1)
    )
    assert consecutive, "expected at least one pair of consecutive accepted edges"
    await finish_clean(env)


@pytest.mark.scenario("S-PERF")
async def test_scenario_s_perf(env):
    """S-PERF: two-flop delayed pipeIn/backpressure pulse events and zero extension."""
    from reference_oracle import check_perf
    start = await reset_env(env)
    total = 0
    # Skip the two post-reset cycles where perf register history is unknown.
    await env.advance_cycles(3)

    def ldin_p(uid: int) -> dict[str, int]:
        return payload("ldin", fuOpType=0x2, src_0=0x100 + uid * 0x10, imm=0,
                       robIdx_value=0x20 + uid, lqIdx_flag=0, lqIdx_value=0)

    async def accept(lane: str, data: dict[str, int]):
        h = await env.offer(lane, data)
        assert h.accepted
        return h

    # Isolated accepted event followed by idle cycles.
    await accept("ldin", ldin_p(1)); total += 1
    await env.advance_cycles(2)
    await accept("fast_replay", payload(
        "fast_replay", entrance=0x11, accessType_instrType=1, uop_robIdx_value=0x30,
        vaddr=0x300, fullva=0x300, size=0, mask=0x01, paddr=0x30,
    )); total += 1
    await env.advance_cycles(2)

    # Backpressure event (arb_valid & ~dcacheReq_ready) followed by acceptance.
    await env.set_dcache_req_ready(0)
    task = env.submit("unalign_tail", payload(
        "unalign_tail", accessType_instrType=1, uop_robIdx_value=0x40,
        vaddr=0x400, fullva=0x400, mask=0x0F, paddr=0x40,
    ))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    m = compute_cycle(blocked)
    assert m.arb_valid & (1 - m.state.dcache_req_ready) == 1
    await env.set_dcache_req_ready(1)
    await task
    total += 1
    await env.advance_cycles(2)

    # Continuous accepted pulses from concurrent lanes.
    handles = await concurrent_offers(env, [
        ("unalign_tail", payload("unalign_tail", accessType_instrType=1, uop_robIdx_value=0x50,
                                 vaddr=0x500, fullva=0x500, mask=0x0F, paddr=0x50)),
        ("fast_replay", payload("fast_replay", entrance=0x11, accessType_instrType=1,
                                uop_robIdx_value=0x51, vaddr=0x510, fullva=0x510,
                                size=0, mask=0x01, paddr=0x51)),
        ("ldin", ldin_p(2)),
    ])
    assert all(h.accepted for h in handles)
    total += 3
    await env.advance_cycles(3)

    # Asynchronous reset in the middle; skip two cycles after reset release.
    await env.reset(hold_cycles=1, dcache_req_ready=1)
    await env.advance_cycles(3)
    await accept("ldin", ldin_p(3)); total += 1
    await env.advance_cycles(2)

    snaps = assert_all_offered_accepted(env, start, total)
    check_snapshots(snaps, ("pipe_out.valid",))
    check_perf(snaps)
    perf0_ones = [s for s in snaps if snapshot_value(s, "outputs.perf.perf_0") == 1]
    perf1_ones = [s for s in snaps if snapshot_value(s, "outputs.perf.perf_1") == 1]
    assert perf0_ones, "perf_0 never observed as a 1-event pulse"
    assert perf1_ones, "perf_1 never observed as a 1-event pulse"
    assert all(snapshot_value(s, "outputs.perf.perf_0") in (0, 1) for s in snaps)
    assert all(snapshot_value(s, "outputs.perf.perf_1") in (0, 1) for s in snaps)
    await finish_clean(env)


@pytest.mark.scenario("S-LRQALLOC")
async def test_scenario_s_lrqalloc(env):
    """S-LRQALLOC: firstIssue scalar ldin allocation valid and raw ldin identity fields."""
    start = await reset_env(env)
    total = 0

    def ldin_lr(uid: int, fu: int, rob_flag: int, rob_val: int, is_former: int,
                lq_flag: int, lq_val: int) -> dict[str, int]:
        return payload("ldin", fuOpType=fu, src_0=0x100 + uid * 0x10, imm=0,
                       robIdx_flag=rob_flag, robIdx_value=rob_val,
                       robIdx_isFormer=is_former, lqIdx_flag=lq_flag,
                       lqIdx_value=lq_val)

    # Scalar ldin accepted -> valid=1 with raw ldin identity.
    await offer_payload(env, "ldin", ldin_lr(1, 0x2, 1, 0x11, 1, 0, 0x21)); total += 1
    # Prefetch odd fuOpType[0]=1 -> valid=0.
    await offer_payload(env, "ldin", ldin_lr(2, 0x1, 0, 0x12, 0, 1, 0x22)); total += 1
    await offer_payload(env, "ldin", ldin_lr(3, 0x0, 1, 0x13, 0, 1, 0x23)); total += 1
    await offer_payload(env, "ldin", ldin_lr(4, 0x5, 0, 0x14, 1, 0, 0x24)); total += 1

    # Blocked by higher-priority lanes: first snapshot alloc=0; ldin acceptance next cycle alloc=1.
    blocking_pairs = [
        ("unalign_tail", payload("unalign_tail", accessType_instrType=1, uop_robIdx_value=0x30,
                                 vaddr=0x300, fullva=0x300, mask=0x0F, paddr=0x30)),
        ("replay", payload("replay", entrance=0x02, accessType_instrType=1,
                           uop_robIdx_value=0x31, uop_lqIdx_flag=0, uop_lqIdx_value=0,
                           vaddr=0x310, fullva=0x310, size=0, mask=0x01)),
        ("fast_replay", payload("fast_replay", entrance=0x11, accessType_instrType=1,
                                uop_robIdx_value=0x32, vaddr=0x320, fullva=0x320,
                                size=0, mask=0x01, paddr=0x32)),
    ]
    for idx, (lane, blocker) in enumerate(blocking_pairs):
        ldin_data = ldin_lr(10 + idx, 0x2, 1, 0x40 + idx, 1, 0, 0x50 + idx)
        before = env.processed_tick
        handles = await concurrent_offers(env, [(lane, blocker), ("ldin", ldin_data)])
        assert all(h.accepted for h in handles)
        first_tick = min(h.tick for h in handles)
        snap = env.snapshot_at(first_tick)
        model = compute_cycle(snap)
        expected_source = "replay_hi" if lane == "replay" else lane
        assert model.arb_source == expected_source
        assert model.state.lanes["ldin"].valid == 1
        assert model.expected["lrq_alloc.valid"] == 0
        ldin_handle = next(h for h in handles if h.lane == "ldin")
        ldin_snap = env.snapshot_at(ldin_handle.tick)
        ldin_model = compute_cycle(ldin_snap)
        assert ldin_model.arb_source == "ldin"
        assert ldin_model.expected["lrq_alloc.valid"] == 1
        total += 2

    # Backpressure: blocked ldin produces no allocation; release produces one.
    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", ldin_lr(0x30, 0x2, 1, 0x60, 0, 1, 0x61))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "outputs.lrq_alloc.valid") == 0
    await env.set_dcache_req_ready(1)
    h = await task
    assert h.accepted
    assert snapshot_value(env.snapshot_at(h.tick), "outputs.lrq_alloc.valid") == 1
    total += 1

    # No ldin valid idle cycle.
    await env.advance_cycles(1)

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("lrq_alloc", "pipe_out.valid"))
    valid_models = [m for m in models if m.expected["lrq_alloc.valid"] == 1]
    assert valid_models
    assert all(m.arb_source == "ldin" and (m.state.lanes["ldin"].bits["fuOpType"] & 1) == 0
               for m in valid_models)
    assert any(m.expected["lrq_alloc.valid"] == 0 and m.state.lanes["ldin"].valid == 1
               and m.arb_valid and not m.first_issue for m in models)
    assert any(m.expected["lrq_alloc.valid"] == 0 and m.state.lanes["ldin"].valid == 1
               and m.arb_source == "ldin" for m in models)
    assert any(m.state.dcache_req_ready == 0 and m.expected["lrq_alloc.valid"] == 0 for m in models)
    await finish_clean(env)


@pytest.mark.scenario("S-CLK-RESET")
async def test_scenario_s_clk_reset(env):
    """S-CLK-RESET: async reset clears pipeOut.valid in idle/active/backpressure contexts."""
    start = await reset_env(env)
    total = 0

    def ldin_r(uid: int) -> dict[str, int]:
        return payload("ldin", fuOpType=0x2, src_0=0x100 + uid * 0x10, imm=0x4,
                       robIdx_value=0x10 + uid, lqIdx_flag=0, lqIdx_value=0)

    # Idle reset with multi-cycle hold.
    await env.advance_cycles(2)
    await env.reset(hold_cycles=2, dcache_req_ready=1)
    await env.advance_cycles(1)
    h = await offer_payload(env, "ldin", ldin_r(1))
    assert h.accepted
    total += 1

    # Reset right after an active transaction.
    h = await offer_payload(env, "ldin", ldin_r(2))
    assert h.accepted
    total += 1
    assert snapshot_value(env.snapshot_at(h.tick), "outputs.pipe_out.valid") == 1
    await env.reset(hold_cycles=1, dcache_req_ready=1)
    await env.advance_cycles(1)
    h = await offer_payload(env, "fast_replay", payload(
        "fast_replay", entrance=0x11, accessType_instrType=1, uop_robIdx_value=0x20,
        vaddr=0x200, fullva=0x200, size=0, mask=0x01, paddr=0x20,
    ))
    assert h.accepted
    total += 1

    # Reset during backpressure with a held valid input.
    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", ldin_r(3))
    await env.advance_cycles(1)
    assert not task.done()
    await env.reset(hold_cycles=2, dcache_req_ready=0)
    await env.advance_cycles(1)
    assert not task.done()
    reset_snap = env.last_snapshot
    assert reset_snap is not None
    await env.set_dcache_req_ready(1)
    h = await task
    assert h.accepted
    total += 1

    # Reset asserted while a valid request is presented with dcacheReq_ready=1:
    # async reset keeps pipeOut.valid=0 at that edge; the reset-edge request is
    # cancelled by reset and is not counted as a completed transaction.
    await env.set_dcache_req_ready(1)
    await env.control_driver.set_control(reset=1)
    reset_handle = await env.submit("ldin", ldin_r(4))
    reset_edge = env.snapshot_at(reset_handle.tick)
    assert snapshot_value(reset_edge, "inputs.reset") == 1
    assert snapshot_value(reset_edge, "inputs.ldin.valid") == 1
    assert snapshot_value(reset_edge, "outputs.ready.ldin") == 1
    assert snapshot_value(reset_edge, "outputs.pipe_out.valid") == 0
    await env.advance_cycles(1)
    await env.control_driver.set_control(reset=0)
    await env.advance_cycles(1)
    h = await offer_payload(env, "ldin", ldin_r(5))
    assert h.accepted
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("pipe_out", "ready."))
    reset_models = [m for m in models if m.state.reset == 1]
    assert len(reset_models) >= 4, f"expected multiple reset edges, got {len(reset_models)}"
    assert all(m.expected["pipe_out.valid"] == 0 for m in reset_models)
    for m in reset_models:
        snap = snaps[models.index(m)]
        assert snapshot_value(snap, "outputs.pipe_out.valid") == 0
    post_release = [m for m in models if m.state.reset == 0 and m.pipe_in_valid == 1]
    assert post_release and all(m.expected["pipe_out.valid"] == 1 for m in post_release)
    assert any(m.state.dcache_req_ready == 0 and m.state.lanes["ldin"].valid == 1 and m.state.reset == 1
               for m in models)
    await finish_clean(env)



@pytest.mark.scenario("S-HANDSHAKE")
async def test_scenario_s_handshake(env):
    """S-HANDSHAKE: valid&ready acceptance accounting, backpressure hold and recovery."""
    start = await reset_env(env)
    total = 0

    def unalign_h(uid: int) -> dict[str, int]:
        return payload("unalign_tail", accessType_instrType=1, uop_robIdx_value=0x10 + uid,
                       vaddr=0x100 + uid * 0x10, fullva=0x100 + uid * 0x10,
                       mask=0x0F, paddr=0x20 + uid)

    def replay_h(entrance: int, uid: int) -> dict[str, int]:
        return payload("replay", entrance=entrance, accessType_instrType=1,
                       uop_robIdx_value=0x20 + uid, uop_lqIdx_flag=0, uop_lqIdx_value=0,
                       vaddr=0x200 + uid * 0x10, fullva=0x200 + uid * 0x10,
                       size=0, mask=0x01)

    def fast_h(uid: int) -> dict[str, int]:
        return payload("fast_replay", entrance=0x11, accessType_instrType=1,
                       uop_robIdx_value=0x30 + uid, vaddr=0x300 + uid * 0x10,
                       fullva=0x300 + uid * 0x10, size=0, mask=0x01, paddr=0x30)

    def ldin_h(uid: int) -> dict[str, int]:
        return payload("ldin", fuOpType=0x2, src_0=0x400 + uid * 0x10, imm=0,
                       robIdx_value=0x40 + uid, lqIdx_flag=0, lqIdx_value=0)

    # Idle cycles with ready=1 and ready=0.
    await env.advance_cycles(1)
    await env.set_dcache_req_ready(0)
    await env.advance_cycles(2)
    await env.set_dcache_req_ready(1)

    # Single-valid cases for each physical lane.
    for lane, data in (
        ("unalign_tail", unalign_h(1)), ("replay", replay_h(0x02, 2)),
        ("fast_replay", fast_h(3)), ("ldin", ldin_h(4)),
    ):
        h = await offer_payload(env, lane, data)
        assert h.accepted
        total += 1

    # Multi-valid combinations.
    combos = [
        [("unalign_tail", unalign_h(5)), ("ldin", ldin_h(6))],
        [("replay", replay_h(0x02, 7)), ("fast_replay", fast_h(8))],
        [("unalign_tail", unalign_h(9)), ("replay", replay_h(0x02, 10)),
         ("fast_replay", fast_h(11)), ("ldin", ldin_h(12))],
        [("unalign_tail", unalign_h(13)), ("replay", replay_h(0x00, 14)),
         ("fast_replay", fast_h(15)), ("ldin", ldin_h(16))],
    ]
    for items in combos:
        first_tick = env.processed_tick
        handles = await concurrent_offers(env, items)
        assert all(h.accepted for h in handles)
        round_snaps = snapshots_from(env, first_tick + 1)
        if len(items) > 1:
            assert any(len(active_lanes(s)) >= 2 for s in round_snaps), (
                "multi-valid handshake case did not present a same-cycle competition"
            )
        total += len(items)

    # Backpressure hold: valid remains but ready=0; no acceptance or pipeOut until release.
    await env.set_dcache_req_ready(0)
    task = env.submit("ldin", ldin_h(17))
    await env.advance_cycles(2)
    assert not task.done()
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "inputs.ldin.valid") == 1
    assert snapshot_value(blocked, "outputs.ready.ldin") == 0
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    h = await task
    assert h.accepted and h.source == "ldin"
    total += 1

    snaps = assert_all_offered_accepted(env, start, total)
    check_snapshots(
        snaps,
        (
            "ready.", "pipe_out.valid", "tlb_req.valid", "dcache_req.valid",
            "sq_sb_forward_req.valid", "uncache_forward_req.valid",
            "mshr_forward_req.valid", "tld_forward_req.valid",
            "uncache_bypass_req.valid", "wakeup.valid", "lrq_alloc.valid",
            "is128_req",
        ),
    )
    # Acceptance count equals pipeOut valid count and no combinational pseudo-completion.
    accepted = [s for s in snaps if accepted_lane(s) is not None]
    responses = [s for s in snaps if snapshot_value(s, "outputs.pipe_out.valid") == 1]
    assert len(accepted) == len(responses) == total
    reset_or_no_accept = [
        s for s in snaps
        if accepted_lane(s) is None
        and snapshot_value(s, "inputs.reset") == 0
        and snapshot_value(s, "outputs.pipe_out.valid") == 1
    ]
    assert not reset_or_no_accept
    await finish_clean(env)
