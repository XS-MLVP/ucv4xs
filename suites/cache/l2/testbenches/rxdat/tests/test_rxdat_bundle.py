"""Environment controls for the real Picker Bundle."""

import pytest

from suites.cache.l2.testbenches.rxdat.env import RxdatBundle
from suites.cache.l2.testbenches.rxdat.env.binding_controls import bind_with_fault, claim_matches_export


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_native_binding_and_claim(rxdat_native_dut):
    bundle = RxdatBundle(rxdat_native_dut)
    try:
        assert claim_matches_export(bundle, rxdat_native_dut, "driver")
        with pytest.raises(RuntimeError, match="driver claim conflict"):
            claim_matches_export(bundle, rxdat_native_dut, "other driver")
        with pytest.raises(RuntimeError, match="already has a bound Bundle"):
            RxdatBundle(rxdat_native_dut)
    finally:
        bundle.close()


@pytest.mark.parametrize("fault", ["missing", "width", "direction", "alias"])
def test_reject_incorrect_native_shape(rxdat_native_dut, fault):
    message = {
        "missing": "missing native port",
        "alias": "duplicate port binding",
        "width": "width/direction",
        "direction": "width/direction",
    }[fault]
    with pytest.raises(ValueError, match=message):
        bind_with_fault(rxdat_native_dut, fault)
