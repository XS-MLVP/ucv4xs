"""Real selftest: the Bundle binds each pin once and ownership rejects a second claim."""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.bundle import (
    PORT_SPECS,
    MemCtrlBundle,
    OwnershipError,
    PortOwnership,
)


@pytest.mark.selftest
def test_bundle_binds_all_pins_and_ownership_is_exclusive(mem_ctrl__native_dut):
    native_dut = mem_ctrl__native_dut
    registry = PortOwnership()
    bundle = MemCtrlBundle.from_dut(native_dut, ownership=registry)

    assert registry.unclaimed_names() == ()
    assert len(bundle.sample()) == len(PORT_SPECS)

    with pytest.raises(OwnershipError):
        registry.claim("second_owner", ("clock",))
