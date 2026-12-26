"""Self-check the PMPChecker_9 port bundles against the real compiled DUT."""

import pytest
from toffee import Bundle, Field

from suites.memblock.mmu.testbenches.pmp_checker_memblock.env.ucagent import (
    EXPECTED_DRIVEN_INPUT_PINS,
    EXPECTED_OUTPUT_PINS,
    EXPECTED_TOTAL_PORTS,
    PMPCheckerPorts,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_port_bundles_bind_all_491_ports_with_checked_widths(uca_pmp_checker_memblock_native_dut):
    native_dut = uca_pmp_checker_memblock_native_dut
    ports = PMPCheckerPorts(native_dut)
    assert len(list(ports.inputs.leaves())) == EXPECTED_DRIVEN_INPUT_PINS
    assert len(list(ports.outputs.leaves())) == EXPECTED_OUTPUT_PINS
    assert len(list(ports.clock.leaves())) == 1
    assert (
        len(list(ports.inputs.leaves()))
        + len(list(ports.outputs.leaves()))
        + len(list(ports.clock.leaves()))
        == EXPECTED_TOTAL_PORTS
    )
    snapshot = ports.outputs.sample()
    assert set(snapshot.as_dict()) == {
        "io_resp_ld",
        "io_resp_st",
        "io_resp_instr",
        "io_resp_mmio",
    }
    assert all(snapshot[name].width == 1 for name in snapshot.as_dict())
    with pytest.raises(Exception):
        Bundle.bind(native_dut, {"bad": Field("io_req_bits_addr", width=46)})
    with pytest.raises(Exception):
        Bundle.bind(
            native_dut,
            {"bad": Field("io_check_env_pmp_0_addr", width=48)},
        )
