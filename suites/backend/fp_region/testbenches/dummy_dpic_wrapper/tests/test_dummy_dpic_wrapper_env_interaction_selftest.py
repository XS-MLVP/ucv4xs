"""Environment interaction self-check (facility only) for the real DUT.

These tests prove the current interaction and comparison chain: a unique-pin
driver writes a complete payload, one Toffee ``Execution`` advances the clock,
the ``SamplingMonitor`` captures all 256 values/coreid/reset at a rising edge,
and the checker compares that snapshot with the offered history and settles the
ledger without fabricating observations.

They do **not** prove DUT behaviour: the DPI boundary is unobservable in this
build, so call-boundary results are INCOMPLETE.  Functional coverage samples only
the observable rising-edge stimulus classes (acceptance/reset/value/coreid) and
never fabricates DPI call or argument bins from pin echo.
"""

import pytest

import suites.backend.fp_region.testbenches.dummy_dpic_wrapper.coverage as cov
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env import checker as checker_mod
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.bundle import PortOwnership
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.checker import (
    CheckerIncompleteError,
    CheckerMismatchError,
    CheckerProtocolError,
    PhyFpRegChecker,
)
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.driver import DriverOwnershipError, PhyFpRegDriver
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.monitor import DpiBoundaryMonitor
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.transactions import (
    DpiBoundaryObservation,
    PinSnapshot,
    Stimulus,
    TransactionError,
)


def _values(seed: int) -> tuple[int, ...]:
    return tuple(((index + 1) * 0x0101010101010101 ^ seed) & ((1 << 64) - 1) for index in range(256))


def _snapshot(**overrides) -> PinSnapshot:
    base = dict(
        sequence=7,
        tick=14,
        clock=1,
        reset=0,
        values=_values(0),
        coreid=0x5A,
    )
    base.update(overrides)
    return PinSnapshot(**base)


ABSENT = DpiBoundaryObservation(present=False, calls=None, reason="no endpoint")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_drives_and_observes_complete_payloads(dummy_dpic_wrapper__env):
    env = dummy_dpic_wrapper__env
    reset_values = _values(0x1000)
    active_values = _values(0x2000)

    reset_results = await env.hold_reset(1, reset_values, 0x00)
    active_result = await env.offer(active_values, 0x80)
    summary = await env.finish()

    assert len(reset_results) == 1
    assert active_result.expected.coreid == 0x80
    assert active_result.observed.values == active_values
    assert active_result.observed.coreid == 0x80
    assert active_result.observed.reset == 0
    assert active_result.pin_echo_status == checker_mod.PASS
    assert active_result.call_boundary_status == checker_mod.INCOMPLETE

    assert summary.offered == 2
    assert summary.observed == 2
    assert summary.pin_echo_pass == 2
    assert summary.pin_echo_fail == 0
    assert summary.call_boundary_incomplete == 2
    assert summary.endpoint_present is False
    assert summary.status == checker_mod.INCOMPLETE
    assert "DIFFTEST" in summary.boundary_reason

    # finish must not reset or rewrite the last offered payload.
    assert env.bundle.read_inputs()["reset"] == 0
    assert env.bundle.read_inputs()["bits"] == active_values


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_coverage_samples_edge_class_not_dpi_boundary(dummy_dpic_wrapper__native_dut):
    """Only observable edge classes are sampled; no DPI bin is fabricated.

    The DPI boundary reports ``present=False``; the coverage model has no
    call-count / endpoint groups, so a legal edge credits the observable
    acceptance/reset/value/coreid classes once and never invents a DPI result.
    """

    native_dut = dummy_dpic_wrapper__native_dut
    from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.environment import PhyFpRegEnvironment

    model = cov.build_coverage_model(prefix="envcheck", capture=False)
    async with PhyFpRegEnvironment(native_dut, coverage_model=model) as environment:
        assert environment.dpi_boundary_present is False
        result = await environment.offer(_values(0x3000), 0x01)
        assert result.boundary.present is False
        assert result.boundary.calls is None
        summary = await environment.finish()
        assert summary.status == checker_mod.INCOMPLETE
        assert environment.coverage_skipped == 0

    reports = model.reports()
    assert set(reports) == set(cov.FORMAL_GROUP_DEFS)
    assert "call_count" not in reports
    assert "env_link" not in reports
    for name, report in reports.items():
        assert report["samples"] == 1, name
    accept_points = {point["name"]: point for point in reports["accept"]["points"]}
    assert accept_points["edge"]["counts"]["accepted"] == 1
    assert accept_points["edge"]["counts"]["suppressed"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_detects_wrong_channel_and_coreid():
    checker = PhyFpRegChecker()
    expected = Stimulus(reset=0, values=_values(0), coreid=0x5A)
    checker.expect(expected)

    bad_values = list(_values(0))
    bad_values[17] ^= 1 << 40
    result = checker.observe(_snapshot(values=tuple(bad_values)), ABSENT)
    assert result.pin_echo_status == checker_mod.FAIL
    assert any("values[17]" in mismatch for mismatch in result.mismatches)
    with pytest.raises(CheckerMismatchError):
        checker.assert_facility_ok()
    with pytest.raises(CheckerMismatchError):
        checker.finish()

    checker = PhyFpRegChecker()
    checker.expect(expected)
    result = checker.observe(_snapshot(coreid=0x5B), ABSENT)
    assert result.pin_echo_status == checker_mod.FAIL
    assert any("coreid" in mismatch for mismatch in result.mismatches)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_requires_every_offer_and_rejects_orphan_observation():
    checker = PhyFpRegChecker()
    checker.expect(Stimulus(reset=0, values=_values(1), coreid=0x01))
    with pytest.raises(CheckerIncompleteError):
        checker.finish()

    checker = PhyFpRegChecker()
    with pytest.raises(CheckerProtocolError):
        checker.observe(_snapshot(), ABSENT)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_dpi_boundary_reports_absent_without_endpoint():
    boundary = DpiBoundaryMonitor()
    assert boundary.present is False
    observed = boundary.observe(tick=2)
    assert observed.present is False
    assert observed.calls is None
    assert "DIFFTEST" in observed.reason


@pytest.mark.selftest
@pytest.mark.envcheck
def test_driver_and_transaction_reject_missing_or_duplicate_fields(dummy_dpic_wrapper__native_dut):
    native_dut = dummy_dpic_wrapper__native_dut
    from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.bundle import build_bundle

    bundle = build_bundle(native_dut)
    ownership = PortOwnership()
    driver = PhyFpRegDriver(bundle, ownership)
    with pytest.raises(DriverOwnershipError):
        PhyFpRegDriver(bundle, ownership)
    ownership.claim("env.clock", ("clock",))
    ownership.assert_complete()
    with pytest.raises(DriverOwnershipError):
        driver.offer(object())

    with pytest.raises(TransactionError):
        Stimulus(reset=0, values=tuple(range(255)), coreid=0)
    with pytest.raises(TransactionError):
        Stimulus(reset=0, values=tuple(range(256)), coreid=0x100)
    with pytest.raises(TransactionError):
        Stimulus(reset=2, values=tuple(range(256)), coreid=0)
