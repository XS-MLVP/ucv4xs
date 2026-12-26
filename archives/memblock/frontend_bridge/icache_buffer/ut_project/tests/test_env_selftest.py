"""Environment self-checks for the real ICacheBuffer Toffee environment.

These tests verify the binding/ownership contract, driver/monitor/checker/
coverage wiring and completion obligations.  They are marked `selftest` and
`envcheck`: a PASS here is infrastructure evidence and never counts as DUT
functional coverage.  The `env` fixture uses auxiliary coverage groups with
`capture=False` for selftest nodes, so local `report()` assertions are possible
without polluting the managed functional coverage database.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest
from toffee import (
    Bundle,
    Execution,
    Scoreboard,
    ScoreboardMismatch,
    SignalDriver,
    XCommClockBackend,
)

from checker import CheckerError, ICacheBufferChecker
from env import (
    AReadyDriver,
    ARequestDriver,
    DResponseDriver,
    ICacheBufferEnv,
    PORT_SPECS,
    ResetDriver,
    build_port_bundle,
    validate_driver_ownership,
)
from transactions import (
    ARequest,
    ADelivery,
    DDelivery,
    DResponse,
    expected_a_output,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _point_counts(report: dict, name: str) -> dict[str, int]:
    for point in report["points"]:
        if point["name"] == name:
            return point["counts"]
    raise AssertionError(f"coverage point {name!r} missing from report")


def _driver_set(dut):
    bundle, _ = build_port_bundle(dut)
    a_bundle = Bundle(
        {"valid": bundle["in_a"]["valid"], "bits": bundle["in_a"]["bits"]},
        path="a_in",
    )
    d_bundle = Bundle(
        {"valid": bundle["out_d"]["valid"], "bits": bundle["out_d"]["bits"]},
        path="d_in",
    )
    ready_bundle = Bundle({"ready": bundle["out_a"]["ready"]}, path="a_ready")
    reset_bundle = Bundle({"reset": bundle["reset"]}, path="reset")
    drivers = [
        ARequestDriver(
            a_bundle,
            ready_signal=bundle["in_a"]["ready"],
            clock=bundle["clock"],
            max_wait_cycles=8,
        ),
        DResponseDriver(
            d_bundle,
            ready_signal=bundle["out_d"]["ready"],
            clock=bundle["clock"],
            max_wait_cycles=8,
        ),
        AReadyDriver(ready_bundle),
        ResetDriver(reset_bundle),
    ]
    return bundle, drivers


def test_bundle_binds_all_real_ports_with_unique_ownership(native_dut):
    """All 33 actual ports bind with checked width/direction and one owner each."""
    assert len(PORT_SPECS) == 33
    bundle, drivers = _driver_set(native_dut)
    leaves = dict(bundle.leaves())
    assert len(leaves) == 33
    assert set(leaves) == {f"ports.{'.'.join(spec.path)}" for spec in PORT_SPECS}

    owners = validate_driver_ownership(drivers, native_dut)
    expected_driven = {
        spec.port
        for spec in PORT_SPECS
        if spec.direction == "input" and spec.port != "clock"
    }
    assert set(owners) == expected_driven
    assert len(owners) == 15
    assert owners["auto_out_a_ready"] == "a_ready"
    assert owners["auto_in_a_valid"] == "a_request"
    assert owners["auto_out_d_valid"] == "d_response"
    assert owners["reset"] == "reset"
    assert "clock" not in owners

    # Direction is verified against the real generated XData objects too.
    assert native_dut.auto_in_a_ready.IsOutIO() is True
    assert native_dut.auto_in_a_valid.IsOutIO() is False
    assert native_dut.auto_out_d_ready.IsOutIO() is True
    assert native_dut.auto_out_d_valid.IsOutIO() is False


def test_bundle_contract_rejects_missing_duplicate_width_and_direction(native_dut):
    """Single contract defects fail at binding/validation, never silently zero-fill."""
    missing = tuple(spec for spec in PORT_SPECS if spec.port != "auto_out_a_bits_corrupt")
    with pytest.raises(ValueError, match="missing DUT port"):
        build_port_bundle(native_dut, missing)

    duplicate = PORT_SPECS + (
        type(PORT_SPECS[0])(
            ("out_a", "bits", "corrupt_copy"), "auto_out_a_bits_corrupt", 1, "output"
        ),
    )
    with pytest.raises(ValueError, match="duplicate DUT port mapping"):
        build_port_bundle(native_dut, duplicate)

    width_specs = tuple(
        replace(spec, width=47) if spec.port == "auto_out_a_bits_address" else spec
        for spec in PORT_SPECS
    )
    with pytest.raises(ValueError, match="width mismatch"):
        build_port_bundle(native_dut, width_specs)

    direction_specs = tuple(
        replace(spec, direction="output") if spec.port == "auto_in_a_valid" else spec
        for spec in PORT_SPECS
    )
    with pytest.raises(ValueError, match="direction mismatch"):
        build_port_bundle(native_dut, direction_specs)


def test_driver_ownership_rejects_duplicate_and_output_claim(native_dut):
    """A second owner for one port or a driver claiming an output/clock fails."""
    bundle, drivers = _driver_set(native_dut)
    ready_bundle = Bundle({"ready": bundle["out_a"]["ready"]}, path="a_ready_dup")
    duplicate = drivers + [AReadyDriver(ready_bundle)]
    with pytest.raises(ValueError, match="duplicate driver ownership"):
        validate_driver_ownership(duplicate, native_dut)

    bad_bundle = Bundle({"ready": bundle["in_a"]["ready"]}, path="bad_output_claim")
    bad = AReadyDriver(bad_bundle)
    with pytest.raises(ValueError, match="claims non-driven, clock or output port"):
        validate_driver_ownership([*drivers[:2], bad, drivers[3]], native_dut)


class _ClaimDriver(SignalDriver):
    def __init__(self, bundle: Bundle, name: str) -> None:
        super().__init__([signal for _, signal in bundle.leaves()], name=name)

    async def send(self, value):
        return None


async def test_claim_conflict_is_rejected_by_execution(native_dut):
    """Toffee's reactor rejects two drivers claiming the same signal."""
    native_dut.InitClock("clock")
    bundle = Bundle({"ready": native_dut.auto_out_a_ready}, path="claim")
    first = _ClaimDriver(bundle, "first")
    second = _ClaimDriver(bundle, "second")
    backend = XCommClockBackend(native_dut.GetXClock())
    execution = Execution(backend, drivers=[first, second])
    try:
        with pytest.raises(RuntimeError, match="signals already have a driver"):
            await execution.__aenter__()
    finally:
        backend.close()


def test_checker_legal_control_and_completion():
    """Legal A/D snapshots match the independent FIFO oracle and balance."""
    scoreboard = Scoreboard("selftest-checker-legal")
    checker = ICacheBufferChecker(scoreboard)
    request = ARequest(source=0xF, address=(1 << 48) - 1, user_alias=0x3)
    checker.record_a_accept(request)
    checker.mark_a_head_backpressured()
    delivery = ADelivery(
        opcode=0x4,
        param=0x0,
        size=0x6,
        source=request.source,
        address=request.address,
        user_alias=request.user_alias,
        user_reqSource=0x1,
        corrupt=0x0,
    )
    inflight, was_backpressured = checker.check_a_delivery(delivery)
    assert inflight == 1
    assert was_backpressured is True
    assert checker.a_accepted == 1
    assert checker.a_delivered == 1
    assert checker.a_outstanding == 0
    checker.assert_balanced()

    response = DResponse(
        opcode=0xF,
        param=0x3,
        size=0x7,
        source=0x5,
        sink=0x3FF,
        denied=1,
        data=(1 << 256) - 1,
        corrupt=1,
    )
    checker.record_d_accept(response)
    output = DDelivery(
        opcode=response.opcode,
        source=response.source,
        denied=response.denied,
        data=response.data,
        corrupt=response.corrupt,
    )
    checker.check_d_output(output)
    assert checker.d_accepted == 1
    assert checker.d_delivered == 1
    assert checker.d_outstanding == 0
    checker.assert_balanced()
    assert scoreboard.status.passed == 2


def test_checker_single_error_controls_rejected():
    """Wrong field/identity, extra output, zero accept and unfinished items fail."""
    # Wrong passthrough field at the delivery comparison checkpoint.
    checker = ICacheBufferChecker(Scoreboard("selftest-checker-wrong-field"))
    checker.record_a_accept(ARequest(source=0x1, address=0x1234, user_alias=0x2))
    wrong = ADelivery(
        opcode=4, param=0, size=6, source=1, address=0x1235, user_alias=2,
        user_reqSource=1, corrupt=0,
    )
    with pytest.raises(ScoreboardMismatch) as error:
        checker.check_a_delivery(wrong)
    assert "address" in str(error.value)
    assert checker.a_delivered == 1
    checker.assert_balanced()

    # Wrong constant field.
    checker = ICacheBufferChecker(Scoreboard("selftest-checker-wrong-const"))
    checker.record_a_accept(ARequest(source=0x2, address=0x20, user_alias=0x0))
    wrong_const = ADelivery(
        opcode=0, param=0, size=6, source=2, address=0x20, user_alias=0,
        user_reqSource=1, corrupt=0,
    )
    with pytest.raises(ScoreboardMismatch) as error:
        checker.check_a_delivery(wrong_const)
    assert "opcode" in str(error.value)
    checker.assert_balanced()

    # Wrong identity/order: second accepted request delivered first.
    checker = ICacheBufferChecker(Scoreboard("selftest-checker-order"))
    first = ARequest(source=0x1, address=0x11, user_alias=0)
    second = ARequest(source=0x2, address=0x22, user_alias=1)
    checker.record_a_accept(first)
    checker.record_a_accept(second)
    wrong_order = ADelivery(
        opcode=4, param=0, size=6, source=second.source, address=second.address,
        user_alias=second.user_alias, user_reqSource=1, corrupt=0,
    )
    with pytest.raises(ScoreboardMismatch) as error:
        checker.check_a_delivery(wrong_order)
    assert "source" in str(error.value) or "address" in str(error.value)
    assert checker.a_outstanding == 1
    with pytest.raises(CheckerError, match="incomplete transaction obligations"):
        checker.assert_balanced()

    # Zero accept: an output with no accepted input is rejected.
    checker = ICacheBufferChecker(Scoreboard("selftest-checker-zero"))
    with pytest.raises(CheckerError, match="unexpected A delivery"):
        checker.check_a_delivery(
            ADelivery(
                opcode=4, param=0, size=6, source=0, address=0, user_alias=0,
                user_reqSource=1, corrupt=0,
            )
        )

    # Accepted-not-completed obligation.
    checker = ICacheBufferChecker(Scoreboard("selftest-checker-unfinished"))
    checker.record_a_accept(ARequest(source=0x3, address=0x33, user_alias=0))
    checker.record_d_accept(
        DResponse(
            opcode=0, param=0, size=0, source=0, sink=0, denied=0, data=0, corrupt=0
        )
    )
    with pytest.raises(CheckerError, match="incomplete transaction obligations") as error:
        checker.assert_balanced()
    assert "A channel" in str(error.value) and "D channel" in str(error.value)

    # D duplicate response and wrong field.
    checker = ICacheBufferChecker(Scoreboard("selftest-checker-d"))
    response = DResponse(
        opcode=0x6, param=1, size=2, source=0x4, sink=0x12, denied=0,
        data=0x1234, corrupt=0,
    )
    checker.record_d_accept(response)
    good = DDelivery(opcode=0x6, source=0x4, denied=0, data=0x1234, corrupt=0)
    checker.check_d_output(good)
    with pytest.raises(CheckerError, match="unexpected D output beat"):
        checker.check_d_output(good)
    checker.assert_balanced()

    checker = ICacheBufferChecker(Scoreboard("selftest-checker-d-wrong"))
    checker.record_d_accept(response)
    with pytest.raises(ScoreboardMismatch) as error:
        checker.check_d_output(
            DDelivery(opcode=0x6, source=0x4, denied=0, data=0x1235, corrupt=0)
        )
    assert "data" in str(error.value)
    checker.assert_balanced()

    # Out-of-range transaction values are rejected, not truncated.
    with pytest.raises(ValueError, match="outside the 4-bit"):
        ARequest(source=0x10, address=0, user_alias=0)
    with pytest.raises(ValueError, match="outside the 256-bit"):
        DResponse(
            opcode=0, param=0, size=0, source=0, sink=0, denied=0,
            data=1 << 256, corrupt=0,
        )


async def test_env_legal_a_and_d_transactions(env):
    """Real DUT legal control exercises drivers, monitor, checker, scoreboard and coverage."""
    await env.reset()
    assert env.checker.outstanding == 0
    assert env.monitor is not None
    assert env.execution is not None

    request = ARequest(source=0xA, address=0x00A5, user_alias=0x2)
    await env.offer_a(request)
    a_out = await env.receive_a(timeout_cycles=20)
    assert a_out == ADelivery(
        opcode=4, param=0, size=6, source=0xA, address=0x00A5, user_alias=2,
        user_reqSource=1, corrupt=0,
    )
    assert env.checker.a_accepted == 1
    assert env.checker.a_delivered == 1

    response = DResponse(
        opcode=0xF, param=0x3, size=0x7, source=0x5, sink=0x3FF,
        denied=1, data=(1 << 256) - 1, corrupt=1,
    )
    await env.offer_d(response)
    d_out = await env.receive_d(timeout_cycles=20)
    assert d_out == DDelivery(
        opcode=0xF, source=0x5, denied=1, data=(1 << 256) - 1, corrupt=1
    )
    assert env.checker.d_accepted == 1
    assert env.checker.d_delivered == 1

    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.snapshot_counts() == {
        "a_accepted": 1,
        "a_delivered": 1,
        "a_outstanding": 0,
        "d_accepted": 1,
        "d_delivered": 1,
        "d_outstanding": 0,
    }
    assert env.scoreboard.status.passed >= 2

    # Local auxiliary coverage groups were sampled by the unique consumer and
    # by the bound pin collectors; capture=False keeps this out of DUT credit.
    a_report = env.transaction_groups["a_fields_obs"].report()
    d_report = env.transaction_groups["d_fields_obs"].report()
    assert a_report["samples"] >= 1
    assert d_report["samples"] >= 1
    assert _point_counts(a_report, "a_out_opcode").get("const_4", 0) >= 1
    assert _point_counts(a_report, "a_out_source").get("source_mid", 0) >= 1
    assert _point_counts(d_report, "d_out_denied").get("denied_1", 0) >= 1
    assert _point_counts(d_report, "d_out_corrupt").get("corrupt_1", 0) >= 1
    assert _point_counts(d_report, "d_out_data_class").get("data_all_ones", 0) >= 1
    assert env.pin_groups["a_buffer_obs"].report()["samples"] >= 1
    assert env.pin_groups["d_buffer_obs"].report()["samples"] >= 1
    assert env.pin_groups["channel_independence_obs"].report()["samples"] >= 1
    assert env.pin_groups["reset_observation_obs"].report()["samples"] >= 1


async def test_env_same_edge_dual_channel_fires_not_lost(env):
    """A and D accepted on the same rising edge are both captured and checked."""
    await env.reset()
    await env.set_a_ready(0)
    request = ARequest(source=0x3, address=0xABC, user_alias=0x1)
    response = DResponse(
        opcode=0x7, param=0x1, size=0x2, source=0x9, sink=0x15,
        denied=1, data=0x5A5A, corrupt=1,
    )
    a_event, d_event = await asyncio.gather(
        env.offer_a(request), env.offer_d(response)
    )
    assert a_event.tick == d_event.tick
    assert env.checker.a_accepted == 1
    assert env.checker.d_accepted == 1
    assert env.checker.a_outstanding == 1

    d_out = await env.receive_d(timeout_cycles=20)
    assert d_out == DDelivery(
        opcode=0x7, source=0x9, denied=1, data=0x5A5A, corrupt=1
    )
    await env.set_a_ready(1)
    a_out = await env.receive_a(timeout_cycles=20)
    assert a_out == ADelivery(
        opcode=4, param=0, size=6, source=0x3, address=0xABC, user_alias=1,
        user_reqSource=1, corrupt=0,
    )
    await env.finish(timeout_cycles=20, observe_cycles=2)


async def test_env_rejects_inflight_reset_and_reports_unfinished_finish(env):
    """Open in-flight reset is refused and finish flags outstanding items."""
    await env.reset()
    await env.set_a_ready(0)
    await env.offer_a(ARequest(source=0x4, address=0x44, user_alias=0x0))
    assert env.checker.a_outstanding == 1

    with pytest.raises(CheckerError, match="In-flight reset is open"):
        await env.reset()

    with pytest.raises(CheckerError, match="outstanding transactions"):
        await env.finish(timeout_cycles=3, observe_cycles=0)

    await env.set_a_ready(1)
    a_out = await env.receive_a(timeout_cycles=20)
    assert a_out.source == 0x4 and a_out.address == 0x44
    await env.finish(timeout_cycles=20, observe_cycles=2)
