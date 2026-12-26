"""Paired self-checks for the L2TlbMissQueue environment.

These tests verify the environment's comparison, completion and coverage
sampling paths with known answers. They are not DUT functional credit.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.l2mq.coverage import L2TlbMissQueueCoverage
from suites.memblock.mmu.testbenches.l2mq.env.ucagent import (
    L2TlbMissQueueEnv,
    ReferenceQueue,
    Request,
    compare_cycle_state,
)


def _point_counts(report, name):
    return next(p for p in report["points"] if p["name"] == name)["counts"]


def _cross_count(report, name, combo):
    cross = next(c for c in report["crosses"] if c["name"] == name)
    for entry in cross["bins"]:
        if tuple(entry["tuple"]) == tuple(combo):
            return cross["counts"][entry["id"]]
    raise KeyError(combo)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_compare_cycle_state_paired_controls():
    """Known correct state passes; every single deviation fails at comparison."""
    model = ReferenceQueue()
    first = model.accept(Request(vpn=0, s2xlate=0, source=0, is_llptw=0))
    second = model.accept(Request(vpn=(1 << 38) - 1, s2xlate=3, source=2, is_llptw=1))

    good_head = first.output_tuple()
    expected, actual = compare_cycle_state(
        model, in_ready=1, out_valid=1, head=good_head
    )
    assert expected == actual == (1, 1, good_head)

    # Allowed variation: holding the head under backpressure is not a mismatch.
    compare_cycle_state(model, in_ready=1, out_valid=1, head=good_head)

    # Single deviations: wrong ready, wrong valid, swapped attribution, each field.
    with pytest.raises(ScoreboardMismatch):
        compare_cycle_state(model, in_ready=0, out_valid=1, head=good_head)
    with pytest.raises(ScoreboardMismatch):
        compare_cycle_state(model, in_ready=1, out_valid=0, head=None)
    with pytest.raises(ScoreboardMismatch):
        compare_cycle_state(
            model, in_ready=1, out_valid=1, head=second.output_tuple()
        )
    for index, flip in (
        (0, 1 << 37),
        (1, 1),
        (2, 1),
        (3, 1),
        (4, 1),
        (5, 1),
    ):
        mutated = list(good_head)
        mutated[index] ^= flip
        with pytest.raises(ScoreboardMismatch):
            compare_cycle_state(model, in_ready=1, out_valid=1, head=tuple(mutated))

    # Missing and duplicate delivery controls with the same comparison path.
    model.deliver()
    compare_cycle_state(model, in_ready=1, out_valid=1, head=second.output_tuple())
    model.deliver()
    compare_cycle_state(model, in_ready=1, out_valid=0, head=None)
    with pytest.raises(ScoreboardMismatch):
        compare_cycle_state(
            model, in_ready=1, out_valid=1, head=second.output_tuple()
        )
    with pytest.raises(ScoreboardMismatch):
        compare_cycle_state(model, in_ready=0, out_valid=0, head=None)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_compare_restored_high_bit_control():
    """Controlled spec-width snapshot passes; flipping only a high bit fails."""
    model = ReferenceQueue()
    item = model.accept(
        Request(vpn=(1 << 38) - 1, s2xlate=1, source=2, is_llptw=1)
    )
    full = item.output_tuple()
    compare_cycle_state(model, in_ready=1, out_valid=1, head=full)

    restored_flip = ((1 << 38) - 1) ^ (1 << 37)
    with pytest.raises(ScoreboardMismatch):
        compare_cycle_state(
            model,
            in_ready=1,
            out_valid=1,
            head=(restored_flip, 1, 2, 0, 1, 0),
        )

    cropped_high = ((1 << 38) - 1) & ((1 << 37) - 1)
    with pytest.raises(ScoreboardMismatch):
        compare_cycle_state(
            model,
            in_ready=1,
            out_valid=1,
            head=(cropped_high, 1, 2, 0, 1, 0),
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_reference_queue_identity_and_clear_controls():
    """Duplicate payloads keep separate identities; clear removes old state."""
    model = ReferenceQueue()
    first = model.accept(Request(vpn=0x10, s2xlate=0, source=0, is_llptw=0))
    duplicate = model.accept(Request(vpn=0x10, s2xlate=0, source=0, is_llptw=0))
    other_source = model.accept(
        Request(vpn=0x10, s2xlate=1, source=2, is_llptw=1)
    )
    assert [first.identity, duplicate.identity, other_source.identity] == [0, 1, 2]
    assert model.deliver() is first
    assert model.deliver() is duplicate
    assert model.deliver() is other_source
    assert len(model) == 0

    model.mark_blocked()  # empty queue: no head to mark
    next_item = model.accept(Request(vpn=1, s2xlate=0, source=0, is_llptw=0))
    model.mark_blocked()
    assert model.was_blocked(next_item.identity)
    model.clear()
    assert len(model) == 0
    assert not model.was_blocked(next_item.identity)
    after_clear = model.accept(Request(vpn=2, s2xlate=0, source=0, is_llptw=0))
    assert after_clear.identity == 4


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_coverage_data_and_comparison(uca_l2mq_native_dut, ut_check):
    """Real DUT sequence: comparison passes and COV-DATA hits all its bins."""
    native_dut = uca_l2mq_native_dut
    cov = L2TlbMissQueueCoverage(capture=False)
    environment = L2TlbMissQueueEnv(native_dut, ut_check=ut_check, coverage=cov)
    async with environment as env:
        env.check_widths()
        env.check_spec_widths()
        cases = (
            (Request(vpn=0, s2xlate=0, source=0, is_llptw=0), False),
            (Request(vpn=0x12345, s2xlate=1, source=1, is_llptw=0), True),
            (Request(vpn=(1 << 38) - 1, s2xlate=2, source=2, is_llptw=1), False),
            (Request(vpn=0x22222, s2xlate=3, source=3, is_llptw=1), True),
        )
        for req, blocked in cases:
            accepted = await env.offer(req, out_ready=0)
            assert accepted.accepted_request.vpn == req.vpn
            if blocked:
                held = await env.backpressure(2)
                assert all(h.occupancy_before == 1 and not h.delivered for h in held)
            delivered = await env.receive()
            assert delivered.delivered_request.vpn == req.vpn
        await env.finish(observe_cycles=1)

    report = cov.cov_data.report()
    assert report["covered"] is True, report
    assert report["coverage"] == 100.0
    vpn_counts = _point_counts(report, "vpn_extreme")
    assert vpn_counts["zero"] == 1
    assert vpn_counts["ones"] == 1
    assert vpn_counts["other"] == 2
    assert _point_counts(report, "is_llptw") == {"clear": 2, "set": 2}
    assert _point_counts(report, "was_blocked") == {"blocked": 2, "not_blocked": 2}
    for combo in (
        ("clear", "blocked"),
        ("clear", "not_blocked"),
        ("set", "blocked"),
        ("set", "not_blocked"),
    ):
        assert _cross_count(report, "is_llptw_x_blocked", combo) == 1


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_limit_and_clear_coverage(uca_l2mq_native_dut, ut_check):
    """Known cycle sequence hits COV-LIMIT and COV-CLEAR bins through the env."""
    native_dut = uca_l2mq_native_dut
    cov = L2TlbMissQueueCoverage(capture=False)
    environment = L2TlbMissQueueEnv(native_dut, ut_check=ut_check, coverage=cov)
    async with environment as env:
        # N=0 and N=1 boundaries, plus target ready both values.
        await env.cycle(in_valid=0, out_ready=0)
        await env.offer(Request(vpn=0, s2xlate=0, source=0, is_llptw=0), out_ready=0)
        await env.cycle(in_valid=0, out_ready=1)

        # Fill to 40, sample N=39 and full-wait with both target-ready values.
        for value in range(40):
            await env.offer(
                Request(vpn=value, s2xlate=0, source=0, is_llptw=0), out_ready=0
            )
        full_req = Request(vpn=0x3FF, s2xlate=1, source=1, is_llptw=1)
        await env.cycle(in_valid=1, req=full_req, out_ready=0)
        await env.cycle(in_valid=1, req=full_req, out_ready=1)
        # N=39 with simultaneous A and D (dual transfer).
        await env.cycle(in_valid=1, req=full_req, out_ready=1)

        # Partial occupancy with same-cycle A/D flush -> partial_dual.
        await env.cycle(
            in_valid=1, req=full_req, out_ready=1, flush={"sfence": 1}
        )
        # Empty flush.
        await env.cycle(in_valid=0, out_ready=0, flush={"satp": 1})

        # Full occupancy flush.
        for value in range(40):
            await env.offer(
                Request(vpn=value, s2xlate=0, source=0, is_llptw=0), out_ready=0
            )
        await env.cycle(in_valid=0, out_ready=0, flush={"vsatp": 1})

        # Multi-source flush.
        await env.cycle(in_valid=0, out_ready=0, flush={"sfence": 1, "satp": 1})
        # Non-flush edge resets consecutive tracking, then hold priv_virt high.
        await env.cycle(in_valid=0, out_ready=0)
        await env.cycle(in_valid=0, out_ready=0, flush={"priv_virt": 1})
        await env.cycle(in_valid=0, out_ready=0, flush={"priv_virt": 1})
        # Single hgatp source.
        await env.cycle(in_valid=0, out_ready=0, flush={"hgatp": 1})

        # Async reset between edges, overlapping a flush source at the edge.
        await env.offer(
            Request(vpn=0x77, s2xlate=0, source=0, is_llptw=0), out_ready=0
        )
        await env.cycle(reset=1, in_valid=0, out_ready=0, flush={"priv_virt": 1})
        await env.cycle(reset=0, in_valid=0, out_ready=0)
        await env.finish()

    limit_report = cov.cov_limit.report()
    assert limit_report["covered"] is True, limit_report
    occupancy = _point_counts(limit_report, "occupancy")
    for boundary in ("n0", "n1", "n39", "n40"):
        assert occupancy[boundary] >= 1
    assert _point_counts(limit_report, "accept_wrap")["crossed_40"] >= 1
    assert _point_counts(limit_report, "full_wait")["waiting"] >= 1
    assert _point_counts(limit_report, "target_ready")["not_ready"] >= 1
    assert _point_counts(limit_report, "target_ready")["ready"] >= 1
    assert _point_counts(limit_report, "dual_transfer")["dual"] >= 1
    for combo in (("waiting", "not_ready"), ("waiting", "ready")):
        assert _cross_count(limit_report, "full_wait_x_target_ready", combo) >= 1

    clear_report = cov.cov_clear.report()
    assert clear_report["covered"] is True, clear_report
    sources = _point_counts(clear_report, "flush_source")
    for source in ("sfence", "satp", "vsatp", "hgatp", "priv_virt", "multi"):
        assert sources[source] >= 1
    assert _point_counts(clear_report, "consecutive_flush")["consecutive"] >= 1
    assert _point_counts(clear_report, "async_reset")["asserted"] >= 1
    assert _point_counts(clear_report, "reset_overlap")["overlap"] >= 1
    assert _point_counts(clear_report, "sync_flush")["flush"] >= 1
    flush_occupancy = _point_counts(clear_report, "flush_occupancy")
    for kind in ("empty", "partial_dual", "full"):
        assert flush_occupancy[kind] >= 1
    for combo in (("flush", "empty"), ("flush", "partial_dual"), ("flush", "full")):
        assert _cross_count(clear_report, "sync_flush_x_occupancy", combo) >= 1


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_completion_controls(uca_l2mq_env):
    """finish rejects outstanding obligations without resetting or auto-delivering."""
    env = uca_l2mq_env
    req = Request(vpn=0x55, s2xlate=1, source=0, is_llptw=0)
    accepted = await env.offer(req, out_ready=0)
    assert accepted.accepted
    assert len(env.model) == 1
    with pytest.raises(AssertionError, match="outstanding"):
        await env.finish()
    # finish must not have cleared the obligation or changed DUT state.
    assert len(env.model) == 1
    live = env.ports.sample_outputs()
    assert live["out_valid"].as_int() == 1
    delivered = await env.receive()
    assert delivered.delivered_request.vpn == req.vpn
    await env.finish(observe_cycles=2)
    assert len(env.model) == 0
