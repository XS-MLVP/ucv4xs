"""Self-check for the Bundle port mapping and ownership contract.

Positive: every exported port is bound exactly once with its real direction and
width, and each channel bundle samples the fields it owns.

Negative controls: width mismatch, missing required field, unmapped exported
port, duplicate claim and wrong direction must all be rejected at the binding
boundary. These checks do not advance the clock or claim DUT functionality.
"""

import pytest

import toffee

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.env import bundle as bundle_mod


@pytest.mark.selftest
def test_bundle_mapping_binds_all_exported_ports(pipe_vialu_vidiv_vfmac_vfdiv__native_dut):
    native_dut = pipe_vialu_vidiv_vfmac_vfdiv__native_dut
    summary = bundle_mod.assert_bundle_mapping(native_dut)
    assert summary["ports"] == summary["inputs"] + summary["outputs"]
    assert summary["ports"] > 0
    assert summary["channels"] == (
        len(summary["input_channels"]) + len(summary["output_channels"])
    )
    assert len(summary["claims"]) == summary["ports"]
    for name in bundle_mod.REQUIRED_FIELDS:
        assert name in summary["widths"], f"required field not bound: {name}"
    for name, width in summary["widths"].items():
        assert width > 0, f"{name} has non-positive width"
    for name, owner in summary["claims"].items():
        assert owner, f"{name} has no owner"
        if name.startswith("out_"):
            assert owner.startswith("monitor:"), (name, owner)
        elif name.startswith("in_"):
            assert owner.startswith("driver:"), (name, owner)


@pytest.mark.selftest
def test_bundle_channels_sample_owned_fields(pipe_vialu_vidiv_vfmac_vfdiv__native_dut):
    native_dut = pipe_vialu_vidiv_vfmac_vfdiv__native_dut
    bound = bundle_mod.build_bundles(native_dut)
    for channel, channel_bundle in bound.all.items():
        expected = {
            name for name, spec in bound.specs.items()
            if spec.channel == channel
        }
        sample = channel_bundle.sample()
        assert set(sample.keys()) == expected, channel
        for name in expected:
            assert sample[name] is not None, (channel, name)


@pytest.mark.selftest
def test_bundle_rejects_width_mismatch(pipe_vialu_vidiv_vfmac_vfdiv__native_dut):
    native_dut = pipe_vialu_vidiv_vfmac_vfdiv__native_dut
    with pytest.raises(ValueError, match="width mismatch"):
        toffee.Bundle.bind(
            native_dut,
            {"valid": toffee.Field(native_dut.in_is0Next_valid, 2)},
            path="negative.width",
        )


@pytest.mark.selftest
def test_bundle_rejects_missing_required_field(pipe_vialu_vidiv_vfmac_vfdiv__native_dut, monkeypatch):
    native_dut = pipe_vialu_vidiv_vfmac_vfdiv__native_dut
    real_table = bundle_mod.exported_port_table

    def truncated_table(dut):
        table = real_table(dut)
        table.pop("in_is0Next_valid", None)
        return table

    monkeypatch.setattr(bundle_mod, "exported_port_table", truncated_table)
    with pytest.raises(bundle_mod.BundleSpecError, match="missing required fields"):
        bundle_mod.build_bundles(native_dut)


@pytest.mark.selftest
def test_bundle_rejects_unmapped_exported_port():
    with pytest.raises(bundle_mod.BundleSpecError, match="claimed by 0 channels"):
        bundle_mod._classify("in_not_a_real_channel")


@pytest.mark.selftest
def test_bundle_rejects_duplicate_claim():
    specs = {
        "a": bundle_mod.PortSpec("same_port", "input", 1, "ch_a", "driver:ch_a"),
        "b": bundle_mod.PortSpec("same_port", "input", 1, "ch_b", "driver:ch_b"),
    }
    with pytest.raises(bundle_mod.BundleSpecError, match="claim conflict"):
        bundle_mod.assert_unique_ownership(specs)


@pytest.mark.selftest
def test_bundle_rejects_wrong_direction(pipe_vialu_vidiv_vfmac_vfdiv__native_dut):
    native_dut = pipe_vialu_vidiv_vfmac_vfdiv__native_dut
    spec = bundle_mod.PortSpec(
        "out_ex0_valid", "input", 1, "ex0_entry", "driver:ex0_entry")
    with pytest.raises(bundle_mod.BundleSpecError, match="declared input"):
        bundle_mod._validate_port(native_dut, spec)
