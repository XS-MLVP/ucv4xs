"""Bundle contract self-checks: real fields, widths and directions."""

import pytest
from toffee import Bundle, Field

from suites.backend.ctrl.testbenches.fusion_decoder.env.bundle import FusionDecoderBundle, _is_input, _is_output


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_contract_rejects_missing_and_wrong_width(fusion_decoder__dut):
    dut = fusion_decoder__dut
    with pytest.raises((AttributeError, KeyError)):
        Bundle.bind(dut, {"missing": Field("io_not_a_real_pin", 1)})
    with pytest.raises(ValueError):
        Bundle.bind(dut, {"bits": Field("io_in_0_bits", 31)})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_contract_direction_and_counts(fusion_decoder__dut):
    dut = fusion_decoder__dut
    bundle = FusionDecoderBundle(dut)
    assert len(bundle.input_leaves()) == 33
    assert len(bundle.drivable_leaves()) == 32
    assert len(bundle.output_leaves()) == 105
    assert all(_is_input(leaf) for leaf in bundle.input_leaves())
    assert all(_is_output(leaf) for leaf in bundle.output_leaves())
    assert not _is_input(bundle.outputs.clear.clear1)
    assert _is_output(bundle.outputs.clear.clear1)
