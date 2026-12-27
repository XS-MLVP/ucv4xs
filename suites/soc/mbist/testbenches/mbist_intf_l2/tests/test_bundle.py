"""Native port contract self-checks for MbistIntfL2."""

import pytest

from suites.soc.mbist.testbenches.mbist_intf_l2.env.bundle import MbistPortBundle, PortBindingError, PortClaimError


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_native_bundle_and_exclusive_claim(mbist_intf_l2_native_dut, record_property):
    bundle = MbistPortBundle(mbist_intf_l2_native_dut)
    second_binding = MbistPortBundle(mbist_intf_l2_native_dut)

    assert len(bundle.read_inputs()) == len(bundle.read_outputs()) == 11
    with bundle.claim_inputs("first driver"):
        with pytest.raises(PortClaimError, match="already claimed by first driver") as caught:
            with second_binding.claim_inputs("second driver"):
                pytest.fail("duplicate driver acquired the native inputs")
    record_property("expected_diagnostic", str(caught.value))
    with second_binding.claim_inputs("successor") as inputs:
        assert set(inputs.keys()) == set(bundle.read_inputs())


def test_missing_export_is_rejected(mbist_intf_l2_native_dut, monkeypatch, record_property):
    port = mbist_intf_l2_native_dut.GetXPort()
    keys = tuple(port.GetKeys())
    monkeypatch.setattr(port, "GetKeys", lambda: set(keys) - {"mbist_outdata"})

    with pytest.raises(PortBindingError, match=r"missing=\['mbist_outdata'\]") as caught:
        MbistPortBundle(mbist_intf_l2_native_dut)
    record_property("expected_diagnostic", str(caught.value))


@pytest.mark.parametrize(
    ("name", "substitute", "diagnostic"),
    [
        ("mbist_array", "mbist_be", "mbist_array: expected width 7, got 64"),
        ("mbist_array", "toPipeline_0_array", "mbist_array: expected input direction"),
        ("mbist_addr_rd", "mbist_addr", "mbist_addr_rd: native pin already bound as mbist_addr"),
    ],
    ids=["wrong_width", "wrong_direction", "aliased_port"],
)
def test_incompatible_native_export_is_rejected(
    mbist_intf_l2_native_dut, monkeypatch, name, substitute, diagnostic, record_property
):
    port = mbist_intf_l2_native_dut.GetXPort()
    get_pin = port.Get
    monkeypatch.setattr(port, "Get", lambda key: get_pin(substitute if key == name else key))

    with pytest.raises(PortBindingError, match=diagnostic) as caught:
        MbistPortBundle(mbist_intf_l2_native_dut)
    record_property("expected_diagnostic", str(caught.value))
