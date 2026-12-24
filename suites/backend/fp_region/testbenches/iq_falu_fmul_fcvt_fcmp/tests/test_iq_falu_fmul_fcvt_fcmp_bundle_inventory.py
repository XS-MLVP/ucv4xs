"""Selftest: bundle inventory and driver-ownership against the real DUT export.

This checks infrastructure only. It proves the declared bundle groups match the
actual generated Picker pins (count, direction, width) and that claim conflicts
are rejected. It does not prove any queued behaviour and is not DUT functional
credit.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.bundle import (
    ALL_GROUPS,
    ClaimConflict,
    IssueQueueBundles,
    MissingPortError,
    WidthMismatchError,
    expected_width,
)


pytestmark = [pytest.mark.selftest]


def test_exported_pin_inventory(iq_falu_fmul_fcvt_fcmp__native_dut):
    native_dut = iq_falu_fmul_fcvt_fcmp__native_dut
    bundles = IssueQueueBundles(native_dut)
    inventory = bundles.inventory
    assert inventory.port_count == 245
    assert inventory.input_group_count == len([g for g in ALL_GROUPS if ALL_GROUPS[g]["direction"] == "in"])
    assert inventory.output_group_count == len([g for g in ALL_GROUPS if ALL_GROUPS[g]["direction"] == "out"])

    inputs = [p for p in inventory.ports.values() if p.direction == "in"]
    outputs = [p for p in inventory.ports.values() if p.direction == "out"]
    assert len(inputs) == 195
    assert len(outputs) == 50

    assert len(ALL_GROUPS["enq0"]["fields"]) == 34
    assert len(ALL_GROUPS["enq1"]["fields"]) == 34
    assert len(ALL_GROUPS["deq0"]["fields"]) == 44
    assert len(ALL_GROUPS["flush"]["fields"]) == 5
    for phase in ("is0", "is1", "ex0", "ex1"):
        assert len(ALL_GROUPS[f"resp_{phase}"]["fields"]) == 5
    assert len(ALL_GROUPS["resp_ex0_fail_lat1"]["fields"]) == 4
    for lane in range(7):
        assert len(ALL_GROUPS[f"wakeup_m4_{lane}"]["fields"]) == 3
        assert len(ALL_GROUPS[f"wakeup_m2_{lane}"]["fields"]) == 5
        assert len(ALL_GROUPS[f"wakeup_m2d1_{lane}"]["fields"]) == 5
    assert len(ALL_GROUPS["ldcancel"]["fields"]) == 3
    assert len(ALL_GROUPS["wb_busy_int"]["fields"]) == 2
    assert len(ALL_GROUPS["wb_busy_fp"]["fields"]) == 2
    assert len(ALL_GROUPS["status"]["fields"]) == 2


def test_sample_uses_declared_fields(iq_falu_fmul_fcvt_fcmp__native_dut):
    native_dut = iq_falu_fmul_fcvt_fcmp__native_dut
    bundles = IssueQueueBundles(native_dut)
    status = bundles.bundle("status").sample()
    assert set(status.keys()) == {"canAccept", "validNum"}
    deq = bundles.bundle("deq0").sample()
    assert "valid" in deq and "fuType" in deq and "loadDependency_2_2" in deq
    enq = bundles.bundle("enq0").sample()
    assert "valid" in enq and "srcState_0" in enq and "srcLoadDependency_2_2" in enq


def test_claim_conflict_rejected(iq_falu_fmul_fcvt_fcmp__native_dut):
    native_dut = iq_falu_fmul_fcvt_fcmp__native_dut
    bundles = IssueQueueBundles(native_dut)
    bundles.claim_driver("enq_driver", "enq0")
    with pytest.raises(ClaimConflict):
        bundles.claim_driver("second_driver", "enq0")
    bundles.claim_driver("enq1_driver", "enq1")
    bundles.release_driver("enq_driver")
    bundles.claim_driver("second_driver", "enq0")


def test_unknown_width_contract_rejected():
    with pytest.raises(WidthMismatchError):
        expected_width("not_a_declared_leaf")


def test_missing_field_is_not_zero_filled():
    class _EmptyDut:
        pass

    with pytest.raises(MissingPortError):
        IssueQueueBundles(_EmptyDut())
