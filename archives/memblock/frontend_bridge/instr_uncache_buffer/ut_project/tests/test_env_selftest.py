"""Environment infrastructure positive and single-error self-checks.

Every test is marked both `selftest` and `envcheck`: it exercises the
environment's sampling, independent comparison, completion and coverage
plumbing against the real native DUT or the checker directly, and is not DUT
functional credit.  Negative controls inject one concrete error and assert it
is raised at the promised checkpoint (comparison, stability/ready property,
duplicate/lost response or finish conservation), not merely as a setup error.
"""

import asyncio

import pytest
from toffee import ScoreboardMismatch

import coverage as cov
from checker import InstrUncacheChecker
from env import InstrUncacheEnv
from env.monitor import CycleSnapshot
from transactions import ARequest, DRequest


def _snapshot(tick: int, **overrides) -> CycleSnapshot:
    base = dict(
        tick=tick,
        phase="DRIVE_STABLE",
        reset=0,
        a_in_ready=1,
        a_in_valid=0,
        a_in_address=0,
        a_in_nc=0,
        a_in_mm=0,
        a_out_ready=1,
        a_out_valid=0,
        a_out_param=0,
        a_out_address=0,
        a_out_nc=0,
        a_out_mm=0,
        a_out_corrupt=0,
        d_in_ready=1,
        d_in_valid=0,
        d_in_opcode=0,
        d_in_param=0,
        d_in_size=0,
        d_in_source=0,
        d_in_sink=0,
        d_in_denied=0,
        d_in_data=0,
        d_in_corrupt=0,
        d_out_valid=0,
        d_out_source=0,
        d_out_denied=0,
        d_out_data=0,
        d_out_corrupt=0,
    )
    base.update(overrides)
    return CycleSnapshot(**base)


def _local_groups(prefix: str):
    """Capture=False local groups so selftest assertions can inspect hits."""

    return {
        key: definition.instantiate(f"selftest.{prefix}.{key}", capture=False)
        for key, definition in cov.MONITOR_GROUP_DEFS.items()
    }


def _point_counts(group, point_name: str):
    report = group.report()
    for point in report["points"]:
        if point["name"] == point_name:
            return point["counts"]
    raise AssertionError(f"coverage point {point_name!r} not found")


# ---------------------------------------------------------------------------
# Real DUT environment controls
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_flow_backpressure_and_conservation(env):
    await env.reset()
    env.set_a_ready(0)

    uid0 = await env.offer_a(0x111, uid=0, user_memPageType_NC=0, user_memBackType_MM=0)
    uid1 = await env.offer_a(0x222, uid=1, user_memPageType_NC=1, user_memBackType_MM=0)
    assert (uid0, uid1) == (0, 1)

    did0 = await env.offer_d(source=0, denied=0, data=0x1111, corrupt=0, did=0)
    did1 = await env.offer_d(
        source=1, denied=1, data=0x2222_3333_4444_5555, corrupt=1, did=1
    )
    assert (did0, did1) == (0, 1)

    # Hold A output valid with ready=0 for two cycles via the env helper while D
    # streams concurrently; the checker verifies stability on every cycle.
    await env.backpressure(cycles=2)
    a0 = await env.receive_a(timeout_cycles=20)
    a1 = await env.receive_a(timeout_cycles=20)
    d0 = await env.receive_d(timeout_cycles=20)
    d1 = await env.receive_d(timeout_cycles=20)

    assert (a0.uid, a1.uid) == (0, 1)
    assert a0.address == 0x111 and a0.user_memPageType_NC == 0
    assert a1.address == 0x222 and a1.user_memPageType_NC == 1
    assert a0.param == 0 and a0.corrupt == 0 and a1.param == 0 and a1.corrupt == 0
    assert a0.latency_cycles >= 2 and a1.latency_cycles >= 2
    assert a0.wait_cycles >= 1

    assert (d0.did, d1.did) == (0, 1)
    assert (d0.source, d0.denied, d0.data, d0.corrupt) == (0, 0, 0x1111, 0)
    assert (d1.source, d1.denied, d1.data, d1.corrupt) == (
        1,
        1,
        0x2222_3333_4444_5555,
        1,
    )
    assert d0.latency_cycles == 2 and d1.latency_cycles == 2

    summary = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == 2
    assert summary["counts"]["a"]["completed"] == 2
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["counts"]["d"]["offered"] == 2
    assert summary["counts"]["d"]["completed"] == 2
    assert summary["counts"]["d"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == 2
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["d_scoreboard"]["checked"] == 2
    assert summary["d_scoreboard"]["failed"] == 0

    # Real monitor path sampled the formal monitor groups after comparison.
    # (selftest runs keep capture disabled, so count sample calls directly.)
    samples = env.checker.sample_counts
    assert samples["a_delivery"] == 2
    assert samples["d_delivery"] == 2
    assert samples["reset_state"] == 2
    assert samples["reset_recovery"] == 2
    assert samples["a_cycle"] >= 1
    assert samples["d_cycle"] >= 1
    env.sample_channel_indep("a_backpressure_with_d_stream")
    assert env.checker.sample_counts["channel_indep"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_reports_accepted_but_not_completed(env):
    await env.reset()
    env.set_a_ready(0)
    await env.offer_a(0xABC, uid=0)

    with pytest.raises(AssertionError) as exc:
        await env.finish(timeout_cycles=4, observe_cycles=0)
    message = str(exc.value)
    assert "finish timeout" in message
    counts = env.counts()["a"]
    assert counts["offered"] == 1
    assert counts["accepted"] == 1
    assert counts["completed"] == 0
    assert counts["outstanding"] == 1

    # finish must not reset or invent responses: release ready and drain for real.
    env.set_a_ready(1)
    summary = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert summary["counts"]["a"]["completed"] == 1
    assert summary["counts"]["a"]["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_zero_acceptance_under_backpressure_and_cancel_ledger(env):
    await env.reset()
    env.set_a_ready(0)

    for i in range(4):
        await env.offer_a(0x100 + i, uid=i)

    counts = env.counts()["a"]
    assert counts["accepted"] == 4
    assert counts["outstanding"] == 4

    task = asyncio.create_task(env.offer_a(0x200, uid=4))
    for _ in range(20):
        if env.counts()["a"]["offered"] == 5:
            break
        await asyncio.sleep(0)
    assert env.counts()["a"]["offered"] == 5

    await env.wait_cycles(4)
    counts = env.counts()["a"]
    assert counts["accepted"] == 4  # fifth offer was not accepted while full
    assert counts["pending_offers"] == 1
    assert counts["outstanding"] == 5
    assert not task.done()

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    counts = env.counts()["a"]
    assert counts["accepted"] == 4
    assert counts["cancelled"] == 1
    assert counts["pending_offers"] == 0
    assert counts["outstanding"] == 4

    env.set_a_ready(1)
    summary = await env.finish(timeout_cycles=30, observe_cycles=1)
    assert summary["counts"]["a"]["offered"] == 5
    assert summary["counts"]["a"]["completed"] == 4
    assert summary["counts"]["a"]["cancelled"] == 1
    assert summary["counts"]["a"]["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_cancels_inflight_and_recovers(env):
    await env.reset()
    env.set_a_ready(0)
    await env.offer_a(0xA1, uid=0)
    await env.offer_a(0xA2, uid=1)
    await env.offer_d(source=1, denied=0, data=0xD1, corrupt=0, did=0)

    await env.reset()
    counts = env.counts()
    assert counts["a"]["cancelled"] == 2
    assert counts["a"]["outstanding"] == 0
    assert counts["d"]["cancelled"] == 1
    assert counts["d"]["outstanding"] == 0

    env.set_a_ready(1)
    await env.offer_a(0xBEEF, uid=10)
    await env.offer_d(source=0, denied=1, data=0xCAFE, corrupt=0, did=10)
    a = await env.receive_a(timeout_cycles=20)
    d = await env.receive_d(timeout_cycles=20)
    assert a.uid == 10 and a.address == 0xBEEF
    assert d.did == 10 and d.data == 0xCAFE and d.denied == 1

    summary = await env.finish(timeout_cycles=30, observe_cycles=1)
    assert summary["counts"]["a"]["offered"] == 3
    assert summary["counts"]["a"]["completed"] == 1
    assert summary["counts"]["a"]["cancelled"] == 2
    assert summary["counts"]["d"]["offered"] == 2
    assert summary["counts"]["d"]["completed"] == 1
    assert summary["counts"]["d"]["cancelled"] == 1
    assert summary["reset_asserted"] == 2
    assert summary["reset_released"] == 2


# ---------------------------------------------------------------------------
# Checker comparison / sampling / completion controls
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_same_cycle_all_channels_and_legal_sampling():
    groups = _local_groups("legal")
    checker = InstrUncacheChecker(groups)
    checker.register_offered_a(ARequest(uid=0, address=0x10))
    checker.register_offered_d(DRequest(did=0, source=0, denied=0, data=0x100, corrupt=0))

    checker.process(
        _snapshot(
            1,
            a_in_valid=1,
            a_in_ready=1,
            a_in_address=0x10,
            d_in_valid=1,
            d_in_ready=1,
            d_in_source=0,
            d_in_data=0x100,
        )
    )

    # New offers accepted on the same edge as the older deliveries.
    checker.register_offered_a(ARequest(uid=1, address=0x20))
    checker.register_offered_d(DRequest(did=1, source=1, denied=1, data=0x200, corrupt=1))
    checker.process(
        _snapshot(
            5,
            a_out_valid=1,
            a_out_ready=1,
            a_out_address=0x10,
            a_out_param=0,
            a_out_corrupt=0,
            a_in_valid=1,
            a_in_ready=1,
            a_in_address=0x20,
            d_out_valid=1,
            d_out_source=0,
            d_out_denied=0,
            d_out_data=0x100,
            d_out_corrupt=0,
            d_in_valid=1,
            d_in_ready=1,
            d_in_source=1,
            d_in_denied=1,
            d_in_data=0x200,
            d_in_corrupt=1,
        )
    )
    counts = checker.counts()
    assert counts["a"]["accepted"] == 2 and counts["a"]["completed"] == 1
    assert counts["d"]["accepted"] == 2 and counts["d"]["completed"] == 1
    assert groups["a_delivery"].report()["samples"] == 1
    assert groups["d_delivery"].report()["samples"] == 1
    assert groups["a_cycle"].report()["samples"] == 2
    assert groups["d_cycle"].report()["samples"] == 2
    assert _point_counts(groups["a_cycle"], "a_handshake")["both"] == 1
    assert _point_counts(groups["d_cycle"], "d_handshake")["both"] == 1

    checker.process(
        _snapshot(
            9,
            a_out_valid=1,
            a_out_ready=1,
            a_out_address=0x20,
            d_out_valid=1,
            d_out_source=1,
            d_out_denied=1,
            d_out_data=0x200,
            d_out_corrupt=1,
        )
    )
    assert groups["a_delivery"].report()["samples"] == 2
    assert groups["d_delivery"].report()["samples"] == 2
    checker.assert_conservation()
    assert checker.counts()["a"]["outstanding"] == 0
    assert checker.counts()["d"]["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_wrong_field_detected_at_compare_and_not_sampled():
    groups = _local_groups("wrong_field")
    checker = InstrUncacheChecker(groups)
    checker.register_offered_a(ARequest(uid=0, address=0x11))
    checker.process(_snapshot(1, a_in_valid=1, a_in_ready=1, a_in_address=0x11))
    checker.process(_snapshot(3))

    with pytest.raises(ScoreboardMismatch) as exc:
        checker.process(
            _snapshot(
                5,
                a_out_valid=1,
                a_out_ready=1,
                a_out_address=0x12,
                a_out_param=0,
                a_out_corrupt=0,
            )
        )
    assert "address" in str(exc.value)
    # Comparison failed before coverage sampling: no bin hit may be recorded.
    assert groups["a_delivery"].report()["samples"] == 0
    with pytest.raises(ScoreboardMismatch):
        checker.raise_if_error()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_wrong_identity_order_and_duplicate_uid():
    groups = _local_groups("wrong_id")
    checker = InstrUncacheChecker(groups)
    checker.register_offered_a(ARequest(uid=0, address=0x10))
    checker.register_offered_a(ARequest(uid=1, address=0x20))
    checker.process(_snapshot(1, a_in_valid=1, a_in_ready=1, a_in_address=0x10))
    checker.process(_snapshot(3, a_in_valid=1, a_in_ready=1, a_in_address=0x20))

    # Deliver uid=1's payload first while uid=0 is the expected head.
    with pytest.raises(ScoreboardMismatch) as exc:
        checker.process(
            _snapshot(
                7,
                a_out_valid=1,
                a_out_ready=1,
                a_out_address=0x20,
                a_out_param=0,
                a_out_corrupt=0,
            )
        )
    assert "address" in str(exc.value)
    assert checker.counts()["a"]["completed"] == 0

    with pytest.raises(AssertionError) as dup_exc:
        checker.register_offered_a(ARequest(uid=0, address=0x30))
    assert "duplicate A uid" in str(dup_exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_lost_duplicate_and_zero_acceptance():
    # Lost response / accepted but not completed.
    lost = InstrUncacheChecker(_local_groups("lost"))
    lost.register_offered_a(ARequest(uid=0, address=0x10))
    lost.process(_snapshot(1, a_in_valid=1, a_in_ready=1, a_in_address=0x10))
    with pytest.raises(AssertionError) as exc:
        lost.assert_conservation()
    assert "unresolved identities [0]" in str(exc.value)

    # Zero acceptance: offered identity never handshaked.
    zero = InstrUncacheChecker(_local_groups("zero"))
    zero.register_offered_a(ARequest(uid=0, address=0x10))
    zero.process(_snapshot(1))
    zero.process(_snapshot(3))
    assert zero.counts()["a"]["accepted"] == 0
    assert zero.counts()["a"]["pending_offers"] == 1
    with pytest.raises(AssertionError) as exc:
        zero.assert_conservation()
    assert "unresolved identities [0]" in str(exc.value)

    # Duplicate response on A after the single accepted item completed.
    dup = InstrUncacheChecker(_local_groups("dup_a"))
    dup.register_offered_a(ARequest(uid=0, address=0x10))
    dup.process(_snapshot(1, a_in_valid=1, a_in_ready=1, a_in_address=0x10))
    dup.process(
        _snapshot(
            5,
            a_out_valid=1,
            a_out_ready=1,
            a_out_address=0x10,
        )
    )
    with pytest.raises(AssertionError) as exc:
        dup.process(
            _snapshot(
                7,
                a_out_valid=1,
                a_out_ready=1,
                a_out_address=0x10,
            )
        )
    assert "no accepted A expectation" in str(exc.value)

    # Duplicate implicit D delivery after the single response completed.
    dup_d = InstrUncacheChecker(_local_groups("dup_d"))
    dup_d.register_offered_d(
        DRequest(did=0, source=0, denied=0, data=0x100, corrupt=0)
    )
    dup_d.process(
        _snapshot(
            1,
            d_in_valid=1,
            d_in_ready=1,
            d_in_source=0,
            d_in_data=0x100,
        )
    )
    dup_d.process(
        _snapshot(5, d_out_valid=1, d_out_source=0, d_out_data=0x100)
    )
    with pytest.raises(AssertionError) as exc:
        dup_d.process(
            _snapshot(7, d_out_valid=1, d_out_source=0, d_out_data=0x100)
        )
    assert "no accepted D expectation" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_ready_and_stability_negative_controls():
    # D ready must stay constant 1.
    ready = InstrUncacheChecker(_local_groups("ready"))
    with pytest.raises(AssertionError) as exc:
        ready.process(_snapshot(1, d_in_ready=0))
    assert "R-D-READY" in str(exc.value)

    # Empty A queue must not assert backpressure.
    empty_bp = InstrUncacheChecker(_local_groups("empty_bp"))
    with pytest.raises(AssertionError) as exc:
        empty_bp.process(_snapshot(1, a_in_ready=0))
    assert "R-A-BACKPRESSURE" in str(exc.value)

    # A output payload change while valid && !ready is detected on the next edge.
    stability = InstrUncacheChecker(_local_groups("stability"))
    stability.register_offered_a(ARequest(uid=0, address=0x10))
    stability.process(_snapshot(1, a_in_valid=1, a_in_ready=1, a_in_address=0x10))
    stability.process(
        _snapshot(
            5,
            a_out_valid=1,
            a_out_ready=0,
            a_out_address=0x10,
        )
    )
    with pytest.raises(AssertionError) as exc:
        stability.process(
            _snapshot(
                7,
                a_out_valid=1,
                a_out_ready=0,
                a_out_address=0x11,
            )
        )
    assert "R-A-STABLE" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_primary_error_survives_independent_cleanup(native_dut):
    """A test-body failure must propagate unchanged after Execution cleanup."""

    primary_message = "R-D-READY"
    with pytest.raises(AssertionError) as exc:
        async with InstrUncacheEnv(native_dut) as environment:
            await environment.reset()
            with pytest.raises(AssertionError) as direct:
                environment.checker.process(_snapshot(999, d_in_ready=0))
            assert primary_message in str(direct.value)
            # The recorded first error resurfaces from the env API instead of a
            # later cleanup error.
            await environment.wait_cycles(1)
    assert exc.value is direct.value
    assert primary_message in str(exc.value)
    assert not environment._entered


# ---------------------------------------------------------------------------
# Transaction API field validation and phase distinction
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_field_validation_rejects_unknown_missing_and_out_of_range():
    with pytest.raises(TypeError):
        ARequest(uid=0, address=0, source=0)  # unknown field
    with pytest.raises(TypeError):
        ARequest(uid=0)  # missing required address
    with pytest.raises(TypeError):
        DRequest(did=0, source=0, denied=0, data=0, corrupt=0, bogus=1)
    with pytest.raises(TypeError):
        DRequest(did=0, source=0, denied=0, data=0)  # missing required corrupt
    with pytest.raises(ValueError):
        ARequest(uid=0, address=1 << 48)
    with pytest.raises(ValueError):
        ARequest(uid=0, address=-1)
    with pytest.raises(ValueError):
        ARequest(uid=0, address=0, user_memPageType_NC=2)
    with pytest.raises(ValueError):
        ARequest(uid=True, address=0)
    with pytest.raises(ValueError):
        DRequest(did=0, source=0, denied=0, data=1 << 64, corrupt=0)
    with pytest.raises(ValueError):
        DRequest(did=0, source=0, denied=0, data=0, corrupt=0, opcode=16)
    with pytest.raises(ValueError):
        DRequest(did=0, source=0, denied=0, data=0, corrupt=0, param=4)
    with pytest.raises(ValueError):
        DRequest(did=0, source=0, denied=0, data=0, corrupt=0, size=4)
    with pytest.raises(ValueError):
        DRequest(did=0, source=0, denied=0, data=0, corrupt=0, sink=2)

    # Maximum legal values remain accepted without truncation.
    ARequest(
        uid=0,
        address=(1 << 48) - 1,
        user_memPageType_NC=1,
        user_memBackType_MM=1,
    )
    DRequest(
        did=0,
        source=1,
        denied=1,
        data=(1 << 64) - 1,
        corrupt=1,
        opcode=15,
        param=3,
        size=3,
        sink=1,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_emit_accept_receive_finish_phase_distinction(env):
    await env.reset()
    a_task = env.emit_a(0x123, uid=0, user_memPageType_NC=1, user_memBackType_MM=0)
    d_task = env.emit_d(source=1, denied=0, data=0xDEAD, corrupt=0, did=0)

    # Emission registers offered identities before any acceptance happens.
    counts = env.counts()
    assert counts["a"]["offered"] == 1 and counts["a"]["accepted"] == 0
    assert counts["d"]["offered"] == 1 and counts["d"]["accepted"] == 0
    assert not a_task.done() and not d_task.done()

    # Awaiting the emission handle resolves only at real acceptance.
    assert await a_task == 0
    assert await d_task == 0
    counts = env.counts()
    assert counts["a"]["accepted"] == 1 and counts["a"]["completed"] == 0
    assert counts["d"]["accepted"] == 1 and counts["d"]["completed"] == 0

    # Responses are completed deliveries matched to the accepted identities.
    a = await env.receive_a(timeout_cycles=10)
    d = await env.receive_d(timeout_cycles=10)
    assert a.uid == 0 and a.address == 0x123 and a.user_memPageType_NC == 1
    assert d.did == 0 and d.data == 0xDEAD and d.source == 1

    summary = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert summary["counts"]["a"]["completed"] == 1
    assert summary["counts"]["d"]["completed"] == 1
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["counts"]["d"]["outstanding"] == 0
