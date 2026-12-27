"""Scenario-linked tests for active L2Slice_2 verification scenarios.

The five dynamic scenarios are linked to real API tests in
``test_l2_slice2_pipeline_api.py``. This module provides the real native-DUT
check for the remaining active interface scenario.
"""

import pytest


# Frozen from P-INTERFACE in the current verification specification. This is
# intentionally independent of the live DUT and of ut_project.env.bundle.PORTS.
EXPECTED_INTERFACE = {
    "clock": ("input", 1),
    "reset": ("input", 1),
    "mbist_array": ("input", 7),
    "mbist_all": ("input", 1),
    "mbist_req": ("input", 1),
    "mbist_writeen": ("input", 1),
    "mbist_readen": ("input", 1),
    "mbist_be": ("input", 8),
    "mbist_addr": ("input", 13),
    "mbist_addr_rd": ("input", 13),
    "mbist_indata": ("input", 148),
    "mbist_ack": ("output", 1),
    "mbist_outdata": ("output", 148),
    "toNextPipeline_0_array": ("output", 6),
    "toNextPipeline_0_all": ("output", 1),
    "toNextPipeline_0_req": ("output", 1),
    "toNextPipeline_0_writeen": ("output", 1),
    "toNextPipeline_0_readen": ("output", 1),
    "toNextPipeline_0_be": ("output", 8),
    "toNextPipeline_0_addr": ("output", 10),
    "toNextPipeline_0_addr_rd": ("output", 10),
    "toNextPipeline_0_indata": ("output", 148),
    "toNextPipeline_0_ack": ("input", 1),
    "toNextPipeline_0_outdata": ("input", 148),
    "toNextPipeline_1_array": ("output", 7),
    "toNextPipeline_1_all": ("output", 1),
    "toNextPipeline_1_req": ("output", 1),
    "toNextPipeline_1_writeen": ("output", 1),
    "toNextPipeline_1_readen": ("output", 1),
    "toNextPipeline_1_be": ("output", 1),
    "toNextPipeline_1_addr": ("output", 13),
    "toNextPipeline_1_addr_rd": ("output", 13),
    "toNextPipeline_1_indata": ("output", 137),
    "toNextPipeline_1_ack": ("input", 1),
    "toNextPipeline_1_outdata": ("input", 137),
}


@pytest.mark.scenario("SC-INTERFACE-KNOWN")
def test_fixed_interface_shape(l2_slice2_pipeline_native_dut, record_property):
    """Compare the fixed zero-parameter L2Slice_2 interface on the native DUT.

    Independent expected: every name, direction, and width in
    ``EXPECTED_INTERFACE`` matches P-INTERFACE; there are no missing, extra, or
    bidirectional ports. The expected table is frozen from the verification
    specification and does not import ``ut_project.env.bundle.PORTS``.
    """
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import bind_ports

    xport = l2_slice2_pipeline_native_dut.GetXPort()
    actual_names = tuple(sorted(xport.GetKeys(raw_key=True)))
    bound = bind_ports(l2_slice2_pipeline_native_dut)

    assert xport.PortCount() == len(EXPECTED_INTERFACE)
    assert actual_names == tuple(sorted(EXPECTED_INTERFACE))
    assert set(bound) == set(EXPECTED_INTERFACE)

    actual_interface = {}
    for name in sorted(EXPECTED_INTERFACE):
        signal = bound[name]
        native_signal = getattr(l2_slice2_pipeline_native_dut, name)
        assert int(signal.CSelf()) == int(native_signal.CSelf())

        is_input = bool(signal.IsInIO())
        is_output = bool(signal.IsOutIO())
        is_bidirectional = bool(signal.IsBiIO())
        if is_input and not is_output and not is_bidirectional:
            direction = "input"
        elif is_output and not is_input and not is_bidirectional:
            direction = "output"
        else:
            direction = "bidirectional-or-invalid"
        actual_interface[name] = (direction, signal.W() or 1)

    assert actual_interface == EXPECTED_INTERFACE

    compared_ports = tuple(sorted(actual_interface))
    assert len(compared_ports) == 35
    assert len(set(compared_ports)) == 35
    assert sum(direction == "input" for direction, _ in actual_interface.values()) == 15
    assert sum(direction == "output" for direction, _ in actual_interface.values()) == 20

    record_property(
        "checked_interface_ports",
        tuple((name, *actual_interface[name]) for name in compared_ports),
    )
    record_property("compared_port_count", len(compared_ports))
