"""Check the binding against the generated native export."""

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.env.bundle import INPUTS, LCreditBundle


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_bundle_claims(l_credit2_decoupled_native_dut):
    """Independent wrappers for one native DUT share input ownership."""
    bundle = LCreditBundle(l_credit2_decoupled_native_dut)
    second = LCreditBundle(l_credit2_decoupled_native_dut)
    assert 0 <= bundle.read("io_in_flit") < (1 << 115)
    owner = object()
    names = tuple(port.name for port in INPUTS)
    bundle.claim(owner, names)
    try:
        with pytest.raises(RuntimeError, match="already claimed"):
            second.claim(object(), names)
        with pytest.raises(RuntimeError, match="requires its owner"):
            second.drive(object(), io_in_flit=1)
        with pytest.raises(ValueError, match="cannot claim clock"):
            second.claim(object(), ("clock",))
    finally:
        bundle.release(owner)
    second.claim(owner, names)
    second.release(owner)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bad_native_port_shape(l_credit2_decoupled_native_dut):
    """Reject a missing or miswired leaf before any transaction starts."""
    class Export:
        def __init__(self, replacement=None):
            self.replacement = replacement

        def __getattr__(self, name):
            if name == "io_in_flit":
                if self.replacement is None:
                    raise AttributeError(name)
                return getattr(l_credit2_decoupled_native_dut, self.replacement)
            return getattr(l_credit2_decoupled_native_dut, name)

    with pytest.raises(ValueError, match="missing required native port io_in_flit"):
        LCreditBundle(Export())
    with pytest.raises(ValueError, match="io_in_flit needs In/115"):
        LCreditBundle(Export("io_in_flitv"))
    with pytest.raises(ValueError, match="io_in_flitv needs In/1"):
        # Equal width but opposite direction.
        class WrongDirection:
            def __getattr__(self, name):
                return getattr(l_credit2_decoupled_native_dut, "io_in_lcrdv" if name == "io_in_flitv" else name)

        LCreditBundle(WrongDirection())
