"""Native DUT fixture self-check (no functional scenario credit)."""

import pytest
from dut.LoadQueueRAW import DUTLoadQueueRAW


@pytest.mark.selftest
def test_native_dut_fixture_type(native_dut):
    """The fixture must yield the real native LoadQueueRAW class."""
    assert isinstance(native_dut, DUTLoadQueueRAW)
    assert native_dut.SIMULATOR == "verilator"
    assert hasattr(native_dut, "Step")
    assert hasattr(native_dut, "io_query_0_req_ready")
