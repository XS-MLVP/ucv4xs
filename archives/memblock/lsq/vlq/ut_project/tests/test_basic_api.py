"""Real-DUT basic transaction API functional tests for VirtualLoadQueue.

Each node drives the exported top only through the validated env transaction
API, checks acceptance on the captured rising-edge snapshot, compares observed
outputs with independent contract properties (valid-gated payload comparison;
expected values come from input history and pointer arithmetic, never from DUT
internals), and settles per-identity obligations with a bounded finish.
"""

import pytest

from env import (
    advance_lq_pointer,
    build_dispatch_request,
    build_redirect_request,
    build_writeback_request,
    minimal_completion_writeback,
    minimal_single_stream_dispatch,
)


def _expected_outputs(
    *,
    ld_wb_ptr_flag=0,
    ld_wb_ptr_value=0,
    lq_deq_valid=0,
    lq_deq_bits=0,
    lq_redirect_valid=0,
    lq_redirect_flag=0,
    lq_redirect_value=0,
    lq_recover_stall=0,
):
    """Raw canonical output mapping; valid-gated payloads are ignored by checker."""
    return {
        "ld_wb_ptr_flag": ld_wb_ptr_flag,
        "ld_wb_ptr_value": ld_wb_ptr_value,
        "lq_deq_valid": lq_deq_valid,
        "lq_deq_bits": lq_deq_bits,
        "lq_redirect_valid": lq_redirect_valid,
        "lq_redirect_flag": lq_redirect_flag,
        "lq_redirect_value": lq_redirect_value,
        "lq_recover_stall": lq_recover_stall,
    }


def _check(env, outcome, expected):
    actual = outcome.response.to_mapping()
    env.checker.check_outputs(expected, actual)
    return actual


async def _reset_and_check_baseline(env):
    snapshot = await env.reset(cycles=6, settle_cycles=1)
    snapshots = list(env.snapshots)
    reset_edges = [edge for edge in snapshots if edge.reset == 1]
    assert len(reset_edges) >= 6, "reset must be held for at least 6 accepted edges"
    for edge in reset_edges:
        assert edge.enq_valid_mask == 0
        assert edge.ldin_valid_mask == 0
        assert edge.redirect[0] == 0
    last_reset_index = max(
        index for index, edge in enumerate(snapshots) if edge.reset == 1
    )
    post_reset = snapshots[last_reset_index + 1 :]
    assert post_reset, "reset release must leave at least one settle edge"
    for edge in post_reset:
        assert edge.reset == 0
        env.checker.check_outputs(_expected_outputs(), edge.raw_output_dict())
    assert snapshot.reset == 0
    return snapshot


async def _emit_valid_dispatch(
    env, *, uid, lane=0, start_flag=0, start_value=0, rob_value=0
):
    request = minimal_single_stream_dispatch(
        lane=lane,
        lq_flag=start_flag,
        lq_value=start_value,
        rob_flag=0,
        rob_value=rob_value,
        is_former=0,
    )
    env.checker.obligations.offer(uid, meta={"lane": lane, "streams": 1})
    outcome = await env.emit_dispatch(request)
    assert outcome.emitted.dispatch == request
    assert outcome.accepted.tick == outcome.tick
    assert outcome.accepted.reset is False
    assert outcome.accepted.dispatch_lanes == (lane,)
    assert outcome.accepted.dispatch_streams == 1
    assert outcome.accepted.writeback_entries == ()
    assert outcome.accepted.redirect is False
    snapshot = outcome.snapshot
    assert snapshot.enq_valid_mask == (1 << lane)
    assert snapshot.enq[lane][6] == 1
    assert snapshot.enq[lane][4] == start_flag
    assert snapshot.enq[lane][5] == start_value
    _check(
        env,
        outcome,
        _expected_outputs(ld_wb_ptr_flag=start_flag, ld_wb_ptr_value=start_value),
    )
    env.checker.obligations.accept(uid)
    return outcome


async def _emit_valid_writeback(env, *, uid, entry=0, start_flag=0, start_value=0):
    request = minimal_completion_writeback(entry=entry, lq_idx_value=start_value)
    outcome = await env.emit_writeback(request)
    assert outcome.emitted.writeback == request
    assert outcome.accepted.tick == outcome.tick
    assert outcome.accepted.reset is False
    assert outcome.accepted.dispatch_lanes == ()
    assert outcome.accepted.dispatch_streams == 0
    assert outcome.accepted.writeback_entries == (entry,)
    assert outcome.accepted.redirect is False
    snapshot = outcome.snapshot
    assert snapshot.ldin_valid_mask == (1 << entry)
    assert snapshot.ldin[entry][1] == start_value
    assert snapshot.ldin[entry][2] == 1
    assert snapshot.ldin[entry][3] == 0
    actual = _check(
        env,
        outcome,
        _expected_outputs(ld_wb_ptr_flag=start_flag, ld_wb_ptr_value=start_value),
    )
    # A completion writeback accepted on this edge is not released zero-latency.
    assert actual["lq_deq_valid"] == 0
    assert actual["ld_wb_ptr_flag"] == start_flag
    assert actual["ld_wb_ptr_value"] == start_value
    env.checker.obligations.complete(uid)
    return outcome


async def _assert_single_release(env, *, start_flag=0, start_value=0, max_edges=6):
    new_flag, new_value = advance_lq_pointer(start_flag, start_value, 1)
    release_events = 0
    released_streams = 0
    first_release_edge = None
    post_release_edges = 0
    for edge_index in range(1, max_edges + 1):
        outcome = await env.emit_idle()
        actual = outcome.response.to_mapping()
        if actual["lq_deq_valid"]:
            if first_release_edge is None:
                first_release_edge = edge_index
            release_events += 1
            released_streams += actual["lq_deq_bits"]
            expected = _expected_outputs(
                ld_wb_ptr_flag=new_flag,
                ld_wb_ptr_value=new_value,
                lq_deq_valid=1,
                lq_deq_bits=1,
            )
        elif release_events == 0:
            expected = _expected_outputs(
                ld_wb_ptr_flag=start_flag, ld_wb_ptr_value=start_value
            )
        else:
            post_release_edges += 1
            expected = _expected_outputs(
                ld_wb_ptr_flag=new_flag, ld_wb_ptr_value=new_value
            )
        env.checker.check_outputs(expected, actual)
        assert actual["lq_redirect_valid"] == 0
        assert actual["lq_recover_stall"] == 0
        assert release_events <= 1
        assert released_streams <= 1
    assert (
        first_release_edge is not None
    ), "no lqDeq release was observed within %d bounded idle edges" % max_edges
    assert release_events == 1
    assert released_streams == 1
    assert post_release_edges >= 1
    return new_flag, new_value


async def _finish_clean(
    env, *, expected_completed, final_flag, final_value
):
    counts = await env.finish(timeout_cycles=2, observe_cycles=2)
    assert counts["completed"] == expected_completed
    assert counts["outstanding"] == 0
    assert counts["offered"] == 0
    assert counts["total"] == expected_completed
    final_actual = env.last_snapshot.raw_output_dict()
    env.checker.check_outputs(
        _expected_outputs(ld_wb_ptr_flag=final_flag, ld_wb_ptr_value=final_value),
        final_actual,
    )
    return counts


@pytest.mark.api
@pytest.mark.scenario("S-RESET-EMPTY")
@pytest.mark.scenario("S-IDLE-EMPTY")
@pytest.mark.scenario("S-ALLOC-SINGLE")
@pytest.mark.scenario("S-COMPLETE-NORMAL")
async def test_api_reset_baseline_idle_and_first_release(env):
    await _reset_and_check_baseline(env)
    idle_outcomes = await env.observe(4)
    for outcome in idle_outcomes:
        assert outcome.accepted.dispatch_lanes == ()
        assert outcome.accepted.writeback_entries == ()
        assert outcome.accepted.redirect is False
        actual = _check(env, outcome, _expected_outputs())
        assert actual["lq_deq_valid"] == 0
        assert actual["lq_redirect_valid"] == 0
        assert actual["lq_recover_stall"] == 0
    uid = ("lq-token", 0, 0)
    await _emit_valid_dispatch(
        env, uid=uid, lane=0, start_flag=0, start_value=0, rob_value=0
    )
    await _emit_valid_writeback(
        env, uid=uid, entry=0, start_flag=0, start_value=0
    )
    final_flag, final_value = await _assert_single_release(
        env, start_flag=0, start_value=0
    )
    await _finish_clean(
        env,
        expected_completed=1,
        final_flag=final_flag,
        final_value=final_value,
    )


@pytest.mark.api
@pytest.mark.scenario("S-IFACE-BIND")
@pytest.mark.scenario("S-IDLE-TOXIC")
async def test_api_valid_gating_toxic_invalid_payloads(env):
    await _reset_and_check_baseline(env)
    toxic_enq = build_dispatch_request(
        {
            0: {
                "valid": 0,
                "rob_flag": 1,
                "rob_value": 0xA5,
                "is_former": 1,
                "lq_flag": 1,
                "lq_value": 119,
                "num_ls_elem": 7,
            },
            7: {
                "valid": 0,
                "rob_flag": 0,
                "rob_value": 0x5A,
                "is_former": 0,
                "lq_flag": 0,
                "lq_value": 1,
                "num_ls_elem": 3,
            },
        }
    )
    toxic_wb = build_writeback_request(
        {
            0: {
                "valid": 0,
                "lq_idx_value": 119,
                "update_addr_valid": 1,
                "need_rep": 1,
            }
        }
    )
    toxic_redirect = build_redirect_request(
        {
            "valid": 0,
            "level": 1,
            "rob_flag": 1,
            "rob_value": 0xEE,
            "is_former": 1,
        }
    )
    for _ in range(3):
        outcome = await env.emit_cycle(
            dispatch=toxic_enq, writeback=toxic_wb, redirect=toxic_redirect
        )
        assert outcome.emitted.dispatch[0]["rob_value"] == 0xA5
        assert outcome.emitted.dispatch[0]["valid"] == 0
        assert outcome.emitted.writeback[0]["need_rep"] == 1
        assert outcome.emitted.redirect["rob_value"] == 0xEE
        assert outcome.accepted.dispatch_lanes == ()
        assert outcome.accepted.dispatch_streams == 0
        assert outcome.accepted.writeback_entries == ()
        assert outcome.accepted.redirect is False
        assert outcome.accepted.reset is False
        assert outcome.snapshot.toxic_invalid_payload is True
        actual = _check(env, outcome, _expected_outputs())
        assert actual["lq_deq_valid"] == 0
        assert actual["lq_redirect_valid"] == 0
        assert actual["lq_recover_stall"] == 0
    # Recovering to a valid transaction after the toxic window still works.
    uid = ("lq-token", 0, 0)
    await _emit_valid_dispatch(
        env, uid=uid, lane=0, start_flag=0, start_value=0, rob_value=0
    )
    await _emit_valid_writeback(
        env, uid=uid, entry=0, start_flag=0, start_value=0
    )
    final_flag, final_value = await _assert_single_release(
        env, start_flag=0, start_value=0
    )
    await _finish_clean(
        env,
        expected_completed=1,
        final_flag=final_flag,
        final_value=final_value,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-SINGLE")
@pytest.mark.scenario("S-COMPLETE-NORMAL")
@pytest.mark.scenario("S-COMPLETE-NEEDREP")
@pytest.mark.scenario("S-COMPLETE-NOADDR")
@pytest.mark.scenario("S-COMPLETE-BOTH")
async def test_api_completion_gating_blocks_head_until_legal_writeback(env):
    await _reset_and_check_baseline(env)
    uid = ("lq-token", 0, 0)
    await _emit_valid_dispatch(
        env, uid=uid, lane=0, start_flag=0, start_value=0, rob_value=0
    )
    suppressed_cases = (
        {"update_addr_valid": 1, "need_rep": 1},
        {"update_addr_valid": 1, "need_rep": 1},
        {"update_addr_valid": 0, "need_rep": 0},
        {"update_addr_valid": 0, "need_rep": 1},
    )
    for fields in suppressed_cases:
        request = build_writeback_request(
            {0: {"valid": 1, "lq_idx_value": 0, **fields}}
        )
        outcome = await env.emit_writeback(request)
        assert outcome.emitted.writeback == request
        assert outcome.accepted.writeback_entries == (0,)
        assert outcome.accepted.dispatch_lanes == ()
        assert outcome.accepted.redirect is False
        actual = _check(env, outcome, _expected_outputs())
        assert actual["lq_deq_valid"] == 0
        assert actual["ld_wb_ptr_flag"] == 0
        assert actual["ld_wb_ptr_value"] == 0
    for _ in range(4):
        outcome = await env.emit_idle()
        actual = _check(env, outcome, _expected_outputs())
        assert actual["lq_deq_valid"] == 0
        assert actual["ld_wb_ptr_flag"] == 0
        assert actual["ld_wb_ptr_value"] == 0
        assert actual["lq_redirect_valid"] == 0
        assert actual["lq_recover_stall"] == 0
    assert env.checker.obligations.outstanding() == {uid}
    await _emit_valid_writeback(
        env, uid=uid, entry=0, start_flag=0, start_value=0
    )
    final_flag, final_value = await _assert_single_release(
        env, start_flag=0, start_value=0
    )
    await _finish_clean(
        env,
        expected_completed=1,
        final_flag=final_flag,
        final_value=final_value,
    )
