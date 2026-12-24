"""Native fixture self-check: real DUT wiring, not a functional scenario."""

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTWbFuBusyTable = _ucv_load_dut_class('wb_fu_busy_table')


PORTS = (
    "clock",
    "reset",
    "in_fromIssueQueue_3_valid",
    "in_fromIssueQueue_3_bits",
    "in_fromIssueQueue_4_valid",
    "in_fromIssueQueue_4_bits",
    "out_fuBusyTable_3",
    "out_fuBusyTable_4",
)


@pytest.mark.selftest
def test_native_dut_fixture(wb_fu_busy_table__native_dut):
    native_dut = wb_fu_busy_table__native_dut
    assert isinstance(native_dut, DUTWbFuBusyTable)
    for name in PORTS:
        assert getattr(native_dut, name) is not None
    assert native_dut.out_fuBusyTable_3.value == 0
    assert native_dut.out_fuBusyTable_4.value == 0


@pytest.mark.selftest
def test_native_seed_reaches_constructor(request, wb_fu_busy_table__native_seed, wb_fu_busy_table__native_dut):
    native_seed = wb_fu_busy_table__native_seed
    native_dut = wb_fu_busy_table__native_dut
    assert native_seed is not None
    assert native_seed == request.config.getoption("toffee_ut_seed")
