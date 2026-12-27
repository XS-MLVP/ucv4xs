"""Native port binding and single-writer ownership checks."""

from types import SimpleNamespace

import pytest


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_native_irq_bundle(l2top_native_dut):
    from suites.cache.l2.testbenches.l2top.env.bundle import IrqBundle

    bundle = IrqBundle(l2top_native_dut)
    competing_bundle = IrqBundle(l2top_native_dut)
    assert bundle.sample() == ((0,) * 7, (0,) * 7)
    values = bundle.snapshot()
    assert values == ((0,) * 7, (0,) * 7, (1,) * 7, (1,) * 7)
    with bundle.claim_inputs("irq driver") as inputs:
        assert len(inputs) == 7
        with pytest.raises(RuntimeError, match="claim conflict.*second driver.*irq driver"):
            with competing_bundle.claim_inputs("second driver"):
                pytest.fail("another driver obtained the IRQ input claim")
    with competing_bundle.claim_inputs("replacement driver") as inputs:
        assert len(inputs) == 7


def test_native_irq_bundle_rejects_invalid_shape(l2top_native_dut):
    from suites.cache.l2.testbenches.l2top.env.bundle import IrqBundle

    field = "auto_inner_nmi_int_in_0"
    pin = getattr(l2top_native_dut, field)
    wrong_width = SimpleNamespace(mIOType=pin.In, mWidth=2, In=pin.In)
    for substituted_pin, diagnostic in (
        (None, f"missing native field or metadata for {field}"),
        (l2top_native_dut.auto_inner_nmi_int_out_0, f"{field} expected direction In"),
        (wrong_width, f"{field} expected width 1"),
        (l2top_native_dut.auto_inner_nmi_int_in_1, f"duplicate native signal.*{field}"),
    ):
        # Keep the registered wrapper and native pins untouched. Substitute
        # one field in the binding view presented to the Bundle.
        fields = vars(l2top_native_dut).copy()
        if substituted_pin is None:
            del fields[field]
        else:
            fields[field] = substituted_pin
        with pytest.raises(ValueError, match=diagnostic):
            IrqBundle(SimpleNamespace(**fields))
