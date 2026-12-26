"""Native coverage closure sweeps over the real LoadQueueRAR DUT.

These tests add legal, model-checked stimulus for reachable native line,
branch and toggle zero points identified from the signed full run:

* every RAR slot written through each query lane with alternating payload
  values (covers generated per-slot/per-lane write branches and uop/data
  toggle bits);
* all 96 slots filled with distinct hashes/ROB values, then each hash released
  and probed on all lanes (covers release/violation masks and history bits);
* free-list refill tail positions that exercise all three refill requests.

All comparisons still come from the independent per-cycle checker; these
cases only extend the legal input coverage and settle their one-cycle
response obligations through finish().
"""

from __future__ import annotations

import pytest

from model import partial_paddr_hash
from transactions import CycleInputs, LqPtr, QueryRequest, Release, RobPtr


pytestmark = pytest.mark.api


# Addresses whose independent 16-bit partial hashes cover all 16 bits.
_HASH_ZERO_PADDR = 0x00000
_HASH_ONES_A_PADDR = 0x107C0
_HASH_ONES_B_PADDR = 0x0F800


def _q(
    lq_value: int,
    paddr: int,
    rob_value: int,
    *,
    lq_flag: int = 0,
    rob_flag: int = 0,
    data_valid: int = 1,
    nc: int = 0,
    is_former: int = 0,
) -> QueryRequest:
    return QueryRequest(
        rob=RobPtr(flag=rob_flag, value=rob_value, is_former=is_former),
        lq=LqPtr(flag=lq_flag, value=lq_value),
        paddr=paddr,
        data_valid=data_valid,
        nc=nc,
    )


def _distinct_paddrs(count: int, start: int = 0x100040) -> list[int]:
    result: list[int] = []
    seen: set[int] = set()
    candidate = start
    while len(result) < count:
        h = partial_paddr_hash(candidate)
        if h not in seen:
            seen.add(h)
            result.append(candidate)
        candidate += 0x40
    return result


async def _finish(env):
    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0
    assert summary.passed > 0
    return summary


@pytest.mark.scenario("S-ALLOC-WRITE")
async def test_native_coverage_all_slot_lane_write_and_payload_toggle_sweep(env):
    """Write every RAR slot through lanes 0/1/2 with alternating payloads.

    Four fill/drain rounds each allocate all 96 slots on one lane; the lane
    order is 0, 1, 2, 0 and the stored identity/hash fields alternate between
    complementary values so every per-slot uop field and CAM data bit toggles
    in both directions.  ldWbPtr advances monotonically with alternating flag
    across ring laps and drains all entries between rounds.
    """
    assert partial_paddr_hash(_HASH_ZERO_PADDR) == 0x0000
    assert partial_paddr_hash(_HASH_ONES_A_PADDR) == 0x83FF
    assert partial_paddr_hash(_HASH_ONES_B_PADDR) == 0x7C1F
    assert (
        partial_paddr_hash(_HASH_ONES_A_PADDR)
        | partial_paddr_hash(_HASH_ONES_B_PADDR)
    ) == 0xFFFF

    await env.reset(assert_cycles=2, warmup_cycles=4)
    rounds = (
        dict(lane=0, wb=LqPtr(0, 0), lq_flag=0, lq_val=63, rob_flag=0, rob_val=127, former=0, paddr=_HASH_ZERO_PADDR),
        dict(lane=1, wb=LqPtr(1, 0), lq_flag=1, lq_val=64, rob_flag=1, rob_val=128, former=1, paddr=_HASH_ONES_A_PADDR),
        dict(lane=2, wb=LqPtr(0, 0), lq_flag=0, lq_val=63, rob_flag=0, rob_val=127, former=0, paddr=_HASH_ONES_B_PADDR),
        dict(lane=0, wb=LqPtr(1, 0), lq_flag=1, lq_val=64, rob_flag=1, rob_val=128, former=1, paddr=_HASH_ZERO_PADDR),
    )
    for spec in rounds:
        lane = spec["lane"]
        wb = spec["wb"]
        query = _q(
            spec["lq_val"],
            spec["paddr"],
            spec["rob_val"],
            lq_flag=spec["lq_flag"],
            rob_flag=spec["rob_flag"],
            is_former=spec["former"],
            data_valid=1,
            nc=0,
        )
        lane_queries = [None, None, None]
        lane_queries[lane] = query
        queries = tuple(lane_queries)
        for index in range(96):
            snapshot = await env.step(CycleInputs(queries=queries, ld_wb_ptr=wb))
            assert snapshot.outputs.req_ready[lane] == 1, (lane, index)
            assert snapshot.outputs.req_ready == (1, 1, 1)
        assert snapshot.outputs.lq_full == 1

        drain_wb = LqPtr(spec["lq_flag"], 119)
        drained = await env.step(env.idle_cycle())
        # Drive the draining pointer explicitly.
        drained = await env.step(CycleInputs(ld_wb_ptr=drain_wb))
        assert drained.outputs.resp_valid == (0, 0, 0)
        for _ in range(2):
            refill = await env.step(CycleInputs(ld_wb_ptr=drain_wb))
        assert refill.outputs.lq_full == 0
        assert refill.outputs.req_ready == (1, 1, 1)

    await _finish(env)


@pytest.mark.scenario("S-RELEASE-EXISTING")
async def test_native_coverage_release_and_probe_mask_sweep(env):
    """Release every distinct stored hash and probe it through all lanes.

    Fills all 96 slots with unique hashes and distinct ROB values, releases
    each hash once (toggling release match/history registers), then issues
    older-ROB probes matching every stored hash on each query lane so the
    per-slot release-violation and ld-ld violation masks toggle.
    """
    await env.reset(assert_cycles=2, warmup_cycles=4)
    paddrs = _distinct_paddrs(96)
    wb = LqPtr(0, 0)
    for index, paddr in enumerate(paddrs):
        query = _q(index + 1, paddr, 64 + index, data_valid=1, nc=0)
        snapshot = await env.step(
            CycleInputs(queries=(query, None, None), ld_wb_ptr=wb)
        )
        assert snapshot.outputs.req_ready[0] == 1
    assert snapshot.outputs.lq_full == 1

    for paddr in paddrs:
        released = await env.step(
            CycleInputs(
                queries=(None, None, None),
                ld_wb_ptr=wb,
                release=Release(paddr=paddr),
            )
        )
        assert released.outputs.lq_full == 1
    # Let the final release mark become visible in the released state.
    await env.step(CycleInputs(ld_wb_ptr=wb))

    older = _q(0, paddrs[0], 0, data_valid=0, nc=0)
    for lane in range(3):
        for paddr in paddrs:
            probe = QueryRequest(
                rob=RobPtr(flag=0, value=0, is_former=0),
                lq=LqPtr(flag=0, value=0),
                paddr=paddr,
                data_valid=0,
                nc=0,
            )
            lane_queries = [None, None, None]
            lane_queries[lane] = probe
            snapshot = await env.step(
                CycleInputs(queries=tuple(lane_queries), ld_wb_ptr=wb)
            )
            assert snapshot.outputs.req_ready[lane] == 1
        # Clear the registered violation mask and settle the response pulse.
        await env.step(CycleInputs(ld_wb_ptr=wb))
    _ = older
    await _finish(env)


@pytest.mark.scenario("S-CAP-READY")
async def test_native_coverage_free_list_refill_request_tail_sweep(env):
    """Exercise three-slot free-list refills at the two remaining tail positions.

    Starting from reset, allocation burst patterns [2, 3] and [2, 3, 3]
    reach windowCount<4 with tailPtr=2 and tailPtr=5 respectively; the next
    cycle's refillReq_2 updates allocateWindow_4 and allocateWindow_1.
    """
    for pattern in ([2, 3], [2, 3, 3]):
        await env.reset(assert_cycles=2, warmup_cycles=4)
        wb = LqPtr(0, 0)
        lq = 1
        for count in pattern:
            queries = []
            for lane in range(count):
                queries.append(_q(lq, 0x200000 + 0x40 * lq, lq, nc=1))
                lq += 1
            while len(queries) < 3:
                queries.append(None)
            snapshot = await env.step(
                CycleInputs(queries=tuple(queries), ld_wb_ptr=wb)
            )
            assert snapshot.outputs.req_ready == (1, 1, 1)
            assert snapshot.outputs.lq_full == 0
        # Idle cycle with windowCount<4 and tailPtr=2 or 5: refillReq_2 fires.
        snapshot = await env.step(CycleInputs(ld_wb_ptr=wb))
        assert snapshot.outputs.req_ready == (1, 1, 1)
        assert snapshot.outputs.lq_full == 0
        assert env.model.free_count >= 3
    await _finish(env)
