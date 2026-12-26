"""Targeted dynamic re-checks for LoadQueueRAR static candidates.

Each case drives the registered native DUT through the transaction environment
with legal inputs, relies on the independent model comparison for every sampled
cycle, and settles every response obligation.  These cases are focused on the
falsifiable hypotheses recorded in docs/reviews/LoadQueueRAR-static-review.md:

* S-RELEASE-STALE-1: release-hit + same-edge free + earliest slot reuse.
* S-CAM-LATENCY-1: CAM visibility at N+1 and N+2 after allocation.
* S-RESET-PIPE-1: first query after reset with different warmup counts.

The S-RELEASE-WINDOW-1 distance 0/1/2/3 check is already implemented by
tests/test_scenario_templates.py::test_release_init_window_and_nc_datavalid_initialization
and is re-run alongside these cases.
"""

from __future__ import annotations

import pytest

from model import partial_paddr_hash
from transactions import (
    CycleInputs,
    LqPtr,
    QueryRequest,
    Redirect,
    Release,
    RobPtr,
)


pytestmark = pytest.mark.api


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


def _probe(
    paddr: int,
    *,
    rob_value: int,
    lq_value: int = 0,
    lq_flag: int = 0,
    rob_flag: int = 0,
    is_former: int = 0,
) -> QueryRequest:
    return QueryRequest(
        rob=RobPtr(flag=rob_flag, value=rob_value, is_former=is_former),
        lq=LqPtr(flag=lq_flag, value=lq_value),
        paddr=paddr,
        data_valid=0,
        nc=0,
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


async def _wait_response(env, receipt, *, nuke: int):
    response = await env.receive_response(receipt)
    assert response.cycle == receipt.cycle + 1
    assert response.valid == 1
    assert response.nuke == nuke
    return response


async def _probe_nuke(env, paddr: int, *, rob_value: int, lq_value: int) -> int:
    wb = LqPtr(0, lq_value)
    probe = _probe(paddr, rob_value=rob_value, lq_value=lq_value)
    receipt = await env.issue_query(probe, lane=0, ld_wb_ptr=wb)
    assert receipt.fired and receipt.req_ready == 1
    assert not receipt.need_enqueue and not receipt.allocated
    response = await env.receive_response(receipt)
    assert response.cycle == receipt.cycle + 1
    assert response.valid == 1
    return response.nuke


async def _finish(env):
    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0
    assert summary.passed > 0
    return summary


@pytest.mark.scenario("S-RACE-REUSE")
async def test_static_release_stale_release_hit_same_edge_free_and_earliest_reuse(env):
    """S-RELEASE-STALE-1: stale REG_i cannot contaminate a reused slot.

    For each free cause (ldWbPtr or redirect) and with/without a release hit on
    the old entry at edge N, the old slot is freed at N and the free-list model
    shows it is not reusable at N+1 (earliest reuse is N+2).  The new record at
    the reused slot uses nc=0/dataValid=0 and a different cacheline; an older
    same-hash probe must see nuke=0 in both the release and no-release control.
    """
    P = _distinct_paddrs(16)
    old_paddr = P[0]
    new_paddr = P[1]
    observed: dict[tuple[str, bool], list[int]] = {}
    for free_mode in ("ldwbp", "redirect"):
        wb_after = LqPtr(0, 3) if free_mode == "ldwbp" else LqPtr(0, 0)
        probe_lq = wb_after.value
        for with_release in (False, True):
            await env.reset(assert_cycles=2, warmup_cycles=4)
            wb0 = LqPtr(0, 0)
            old = _q(3, old_paddr, 30, nc=0, data_valid=1)
            first_slot = env.model.free_window_snapshot()[0]
            rec = await env.issue_query(old, lane=0, ld_wb_ptr=wb0)
            assert rec.fired and rec.allocated
            await _wait_response(env, rec, nuke=0)

            # Edge N: release-hit on the old entry and free it on the same edge.
            release = Release(old_paddr) if with_release else None
            redirect = (
                Redirect(level=1, rob=RobPtr(0, 30, 0))
                if free_mode == "redirect"
                else None
            )
            await env.step(
                CycleInputs(
                    release=release,
                    redirect=redirect,
                    ld_wb_ptr=wb_after,
                )
            )

            # N+1: the freed slot is not in the allocation window yet.
            assert first_slot not in env.model.free_window_snapshot(), (
                free_mode,
                with_release,
                env.model.free_window_snapshot(),
            )
            fillers_n1 = tuple(
                _q(4 + i, P[2 + i], 40 + i, nc=1) for i in range(3)
            )
            s_n1 = await env.step(CycleInputs(queries=fillers_n1, ld_wb_ptr=wb_after))
            assert s_n1.outputs.req_ready == (1, 1, 1)

            # N+2: still not reusable; consume the remaining window slots.
            assert first_slot not in env.model.free_window_snapshot()
            fillers_n2 = tuple(
                _q(7 + i, P[5 + i], 43 + i, nc=1) for i in range(3)
            )
            s_n2 = await env.step(CycleInputs(queries=fillers_n2, ld_wb_ptr=wb_after))
            assert s_n2.outputs.req_ready == (1, 1, 1)

            # N+3: earliest point the freed slot reaches the window head.
            slots_n3 = tuple(env.model.free_window_snapshot())
            assert first_slot in slots_n3, (free_mode, slots_n3, first_slot)
            assert slots_n3.index(first_slot) == 0, (free_mode, slots_n3, first_slot)
            new_record = _q(10, new_paddr, 52, nc=0, data_valid=0)
            s_n3 = await env.step(
                CycleInputs(queries=(new_record, None, None), ld_wb_ptr=wb_after)
            )
            assert s_n3.outputs.req_ready == (1, 1, 1)

            # Probe the reused slot with an older same-hash query: not released.
            new_nuke = await _probe_nuke(
                env, new_paddr, rob_value=10, lq_value=probe_lq
            )
            old_nuke = await _probe_nuke(
                env, old_paddr, rob_value=10, lq_value=probe_lq
            )
            filler_nuke = await _probe_nuke(
                env, P[2], rob_value=10, lq_value=probe_lq
            )
            assert new_nuke == 0
            assert old_nuke == 0
            assert filler_nuke == 1
            observed[(free_mode, with_release)] = [new_nuke, old_nuke, filler_nuke]
            await _finish(env)

    for free_mode in ("ldwbp", "redirect"):
        assert observed[(free_mode, False)] == observed[(free_mode, True)] == [0, 0, 1]


@pytest.mark.scenario("S-ALLOC-WRITE")
async def test_static_cam_latency_query_visible_at_n_plus_one_and_n_plus_two(env):
    """S-CAM-LATENCY-1: measure first matchable cycle after allocation.

    A released record is allocated at cycle N.  Older same-hash probes are
    issued at N+1 and N+2; zero-latency CAM predicts nuke=1 at both, while a
    two-cycle write pipeline would miss the N+1 probe.  A different-hash probe
    at N+1 is the negative control.
    """
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(3)
    base = P[0]
    other = P[1]
    wb = LqPtr(0, 0)

    alloc = await env.issue_query(_q(3, base, 20, nc=1, data_valid=1), lane=0, ld_wb_ptr=wb)
    assert alloc.fired and alloc.allocated

    # Cycle N+1: same-hash probe on lane1 and different-hash probe on lane2.
    snap_n1 = await env.step(
        CycleInputs(
            queries=(
                None,
                _probe(base, rob_value=10, lq_value=0),
                _probe(other, rob_value=10, lq_value=0),
            ),
            ld_wb_ptr=wb,
        )
    )
    assert snap_n1.outputs.resp_valid == (1, 0, 0)  # allocation query response
    assert snap_n1.outputs.req_ready == (1, 1, 1)

    # Cycle N+2: responses to N+1 probes, plus a second same-hash probe.
    snap_n2 = await env.step(
        CycleInputs(
            queries=(_probe(base, rob_value=11, lq_value=0), None, None),
            ld_wb_ptr=wb,
        )
    )
    assert snap_n2.outputs.resp_valid == (0, 1, 1)
    assert snap_n2.outputs.resp_nuke[1] == 1  # N+1 probe matched
    assert snap_n2.outputs.resp_nuke[2] == 0  # different hash control

    # Cycle N+3: response to the N+2 probe.
    snap_n3 = await env.step(env.idle_cycle())
    assert snap_n3.outputs.resp_valid == (1, 0, 0)
    assert snap_n3.outputs.resp_nuke[0] == 1  # N+2 probe matched
    await _finish(env)


async def _dirty_pre_reset_state(env, P) -> None:
    """Create pending response, nuke/perf, release, revoke and accept history."""
    wb = LqPtr(0, 0)
    a = await env.issue_query(_q(3, P[0], 30, nc=1), lane=0, ld_wb_ptr=wb)
    assert a.fired and a.allocated
    await env.step(
        CycleInputs(
            queries=(
                _probe(P[0], rob_value=10, lq_value=0),
                _q(4, P[1], 31, nc=1),
                None,
            ),
            release=Release(P[0]),
            ld_wb_ptr=wb,
        )
    )
    await env.step(
        CycleInputs(
            queries=(None, None, _probe(P[1], rob_value=11, lq_value=0)),
            revoke_last_last=(1, 0, 0),
            release=Release(P[1]),
            ld_wb_ptr=wb,
        )
    )


async def _reset_case(env, P, warmup):
    await env.reset(assert_cycles=2, warmup_cycles=4)
    await _dirty_pre_reset_state(env, P)

    # Two idle reset cycles while a pre-reset response is still pending.
    env.model.pipeline_known = False
    await env.step(env.idle_cycle(reset=1))
    await env.step(env.idle_cycle(reset=1))

    for index in range(warmup):
        env.model.pipeline_known = index != 0
        await env.step(env.idle_cycle())
    env.model.pipeline_known = True

    wb = LqPtr(0, 0)
    first = _q(3, P[2], 20, nc=1, data_valid=1)
    snap_q = await env.step(
        CycleInputs(
            queries=(first, None, None),
            revoke_last=(1, 1, 1),
            revoke_last_last=(1, 1, 1),
            ld_wb_ptr=wb,
        )
    )
    snap_r = await env.step(env.idle_cycle())
    old0 = await _probe_nuke(env, P[0], rob_value=10, lq_value=0)
    old1 = await _probe_nuke(env, P[1], rob_value=10, lq_value=0)
    new_ok = await _probe_nuke(env, P[2], rob_value=10, lq_value=0)
    await _finish(env)
    return snap_q, snap_r, old0, old1, new_ok


@pytest.mark.scenario("S-RESET-WARMUP")
async def test_static_reset_pipe_first_query_clean_across_warmup_counts(env):
    """S-RESET-PIPE-1: first post-reset query after 0..4 warmup idle cycles.

    A dirty pre-reset state with a pending response, nuke/perf pipeline,
    release/REG and revoke history is reset with two idle reset cycles.  The
    first effective query is then issued after 0, 1, 2, 3 or 4 idle warmup
    cycles with revoke flags asserted.  Warmup 2..4 is the candidate legal
    minimum; warmup 0/1 characterises the OPEN-7 boundary, where warmup 0
    still exposes the unreset two-stage perf1 value from the pre-reset nuke.
    """
    P = _distinct_paddrs(4)
    perf_at_first_query = {}
    for warmup in (0, 1, 2, 3, 4):
        snap_q, snap_r, old0, old1, new_ok = await _reset_case(env, P, warmup)
        assert snap_q.outputs.req_ready == (1, 1, 1), warmup
        assert snap_q.outputs.lq_full == 0, warmup
        assert snap_q.outputs.resp_valid == (0, 0, 0), warmup
        assert snap_r.outputs.resp_valid == (1, 0, 0), warmup
        assert snap_r.outputs.resp_nuke[0] == 0, warmup
        assert old0 == 0 and old1 == 0, warmup
        assert new_ok == 1, warmup  # allocation survived stale revoke history
        perf_at_first_query[warmup] = (
            snap_q.outputs.perf0,
            snap_q.outputs.perf1,
        )

    # Boundary observation: without post-reset idle warmup the unreset two-stage
    # perf1 pipeline still exposes the pre-reset nuke; one idle cycle clears it.
    assert perf_at_first_query[0] == (0, 1)
    assert perf_at_first_query[1] == (0, 0)
    for warmup in (2, 3, 4):
        assert perf_at_first_query[warmup] == (0, 0), warmup
