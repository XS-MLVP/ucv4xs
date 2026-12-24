"""Real selftest: the declared 153-port manifest matches the live DUT exactly.

Every declared port must exist with the exported width and direction, and no
real exported pin may be left unmentioned.  The independent ownership registry
must be able to cover the manifest exactly.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.bundle import (
    PORT_INDEX,
    PORT_SPECS,
    MemCtrlBundle,
    PortOwnership,
    validate_export,
)


@pytest.mark.selftest
def test_port_manifest_matches_live_export(mem_ctrl__native_dut):
    native_dut = mem_ctrl__native_dut
    names = [spec.name for spec in PORT_SPECS]
    assert len(names) == len(set(names)) == 153
    assert sum(1 for spec in PORT_SPECS if spec.is_input) == 89
    assert sum(1 for spec in PORT_SPECS if spec.is_output) == 64

    pins = validate_export(native_dut)
    assert set(pins) == set(names) == set(PORT_INDEX)

    MemCtrlBundle.from_dut(native_dut)

    registry = PortOwnership()
    for spec in PORT_SPECS:
        registry.claim("manifest_" + spec.name, (spec.name,))
    registry.assert_complete()
