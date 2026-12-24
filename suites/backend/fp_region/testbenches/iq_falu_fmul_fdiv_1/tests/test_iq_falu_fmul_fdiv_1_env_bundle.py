"""Self-checks for the channel<->port Bundle contract (stage 8.2).

These are structural self-checks against the real generated DUT wrapper: they
prove complete field coverage, direction/width agreement and claim ownership,
and that the negative controls fail at the intended boundary.  They are not DUT
functional scenarios and carry no hardware-pass credit.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env import bundle as bundle_mod


@pytest.mark.selftest
def test_contract_matches_real_exported_ports(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    report = bundle_mod.validate_contract(native_dut)
    assert report["dut"] == "IssueQueueFaluFmulFdiv_1"
    assert report["variant"] == "FltRegionModule/fp_region/iq_falu_fmul_fdiv_1"
    assert report["rtl_baseline"] == "a0c2a26cb"
    assert report["exported_ports"] == 242
    assert report["inputs"] == 194
    assert report["outputs"] == 48
    assert report["claimed_ports"] == 242
    assert report["channels"]["enq_0"] == 33
    assert report["channels"]["enq_1"] == 33
    assert report["channels"]["resps_is0"] == 5
    assert report["channels"]["wakeup_m4"] == 21
    assert report["channels"]["wakeup_m2"] == 35
    assert report["channels"]["wakeup_m2d1"] == 35
    assert report["channels"]["deq"] == 43
    assert report["channels"]["busy_out"] == 3
    assert report["channels"]["status"] == 2


@pytest.mark.selftest
def test_bundles_bind_and_sample_real_ports(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    bundles = bundle_mod.build_bundles(native_dut)
    expected = {c.name for c in bundle_mod.CHANNELS if c.name != "control"}
    assert set(bundles) == expected
    for name in bundle_mod.MONITORED_CHANNELS:
        assert name in bundles

    status = bundles["status"].sample().as_dict()
    assert status["validNum"] == 0
    assert status["canAccept"] == 1
    assert bundles["deq"].sample().as_dict()["valid"] == 0
    assert bundles["busy_out"].sample().as_dict()["valid"] == 0


@pytest.mark.selftest
def test_duplicate_claim_is_rejected(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    channel = lambda name: bundle_mod.ChannelSpec(
        name, bundle_mod.DRIVER, "in", {"valid": bundle_mod.PortSpec("in_enq_0_valid", 1)}
    )
    with pytest.raises(bundle_mod.DuplicateClaimError):
        bundle_mod.validate_contract(native_dut, channels=(channel("a"), channel("b")))


@pytest.mark.selftest
def test_missing_field_is_rejected(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    broken = (
        bundle_mod.ChannelSpec(
            "broken",
            bundle_mod.DRIVER,
            "in",
            {"valid": bundle_mod.PortSpec("in_enq_0_valid_missing", 1)},
        ),
    )
    with pytest.raises(bundle_mod.MissingPortError):
        bundle_mod.validate_contract(native_dut, channels=broken)


@pytest.mark.selftest
def test_width_mismatch_is_rejected(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    broken = (
        bundle_mod.ChannelSpec(
            "broken",
            bundle_mod.DRIVER,
            "in",
            {"fuType": bundle_mod.PortSpec("in_enq_0_bits_fuType", 8)},
        ),
    )
    with pytest.raises(bundle_mod.WidthMismatchError):
        bundle_mod.validate_contract(native_dut, channels=broken)


@pytest.mark.selftest
def test_direction_mismatch_is_rejected(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    broken = (
        bundle_mod.ChannelSpec(
            "broken",
            bundle_mod.MONITOR,
            "out",
            {"valid": bundle_mod.PortSpec("in_enq_0_valid", 1)},
        ),
    )
    with pytest.raises(bundle_mod.DirectionMismatchError):
        bundle_mod.validate_contract(native_dut, channels=broken)


@pytest.mark.selftest
def test_unclaimed_exported_port_is_rejected(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    partial = (
        bundle_mod.ChannelSpec(
            "partial",
            bundle_mod.DRIVER,
            "in",
            {"valid": bundle_mod.PortSpec("in_enq_0_valid", 1)},
        ),
    )
    with pytest.raises(bundle_mod.UnclaimedPortError):
        bundle_mod.validate_contract(native_dut, channels=partial)
