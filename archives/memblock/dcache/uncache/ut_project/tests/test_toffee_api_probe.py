"""Self-checks for the Uncache Toffee Bundle port mapping and ownership."""

import types

import pytest

from env.bundle import (
    DRIVER_CLAIMS,
    OBSERVER_CLAIMS,
    PORT_SPECS,
    BundleBindingError,
    actual_dut_ports,
    bind_uncache_bundle,
    validate_claims,
    validate_port_contract,
)


@pytest.mark.selftest
def test_bundle_binds_all_real_ports(native_dut):
    dut = native_dut
    actual = actual_dut_ports(dut)
    assert len(actual) == len(PORT_SPECS) == 161
    bundle = bind_uncache_bundle(dut)
    leaves = list(bundle.leaves())
    assert len(leaves) == len(PORT_SPECS)
    sample = bundle.sample()
    assert set(sample) == {
        "clock",
        "reset",
        "control",
        "tl_a",
        "tl_d",
        "lsq_req",
        "lsq_idresp",
        "lsq_resp",
        "forward",
        "wfi",
        "reri",
    }
    assert len(sample["forward"]) == 3
    assert len(sample["forward"][0]["s2_resp"]["forward_mask"]) == 16
    assert len(sample["forward"][2]["s2_resp"]["forward_data"]) == 16


@pytest.mark.selftest
def test_bundle_rejects_missing_and_extra_ports(native_dut):
    dut = native_dut
    actual = actual_dut_ports(dut)

    class MissingPort:
        pass

    proxy = MissingPort()
    for name, signal in actual.items():
        if name == "clock":
            continue
        setattr(proxy, name, signal)
    with pytest.raises(BundleBindingError, match="missing declared DUT ports"):
        validate_port_contract(proxy)

    class ExtraPort:
        pass

    proxy2 = ExtraPort()
    for name, signal in actual.items():
        setattr(proxy2, name, signal)
    setattr(proxy2, "unexpected_exported_port", actual["clock"])
    with pytest.raises(BundleBindingError, match="unmapped exported DUT ports"):
        validate_port_contract(proxy2)


@pytest.mark.selftest
def test_bundle_ownership_rejects_duplicate_and_wrong_direction_claims():
    # Duplicate driver claim for one real input port must raise.
    duplicate = {owner: list(names) for owner, names in DRIVER_CLAIMS.items()}
    duplicate["driver.extra"] = ["clock"]
    with pytest.raises(BundleBindingError, match="claim conflict for clock"):
        validate_claims(duplicate, direction="in")

    # A driver claiming a DUT output must raise.
    wrong_direction = {owner: list(names) for owner, names in DRIVER_CLAIMS.items()}
    wrong_direction["driver.bad"] = ["io_flush_empty"]
    with pytest.raises(BundleBindingError, match="cannot claim out port io_flush_empty"):
        validate_claims(wrong_direction, direction="in")

    # Missing owner for an input port must raise.
    incomplete = {owner: list(names) for owner, names in DRIVER_CLAIMS.items()}
    incomplete["driver.reset"] = []
    with pytest.raises(BundleBindingError, match="missing in claim"):
        validate_claims(incomplete, direction="in")

    # Observer claims must also be unique and complete.
    assert set(OBSERVER_CLAIMS)
    obs = {owner: list(names) for owner, names in OBSERVER_CLAIMS.items()}
    obs["monitor.extra"] = ["io_flush_empty"]
    with pytest.raises(BundleBindingError, match="claim conflict for io_flush_empty"):
        validate_claims(obs, direction="out")


@pytest.mark.selftest
def test_bundle_rejects_wrong_width_and_missing_field(native_dut):
    from toffee import Bundle, Field

    dut = native_dut
    with pytest.raises(ValueError, match="width mismatch"):
        Bundle.bind(dut, {"clock": Field("clock", width=2)}, path="probe")
    with pytest.raises(AttributeError):
        Bundle.bind(dut, {"missing": Field("missing_port", width=1)}, path="probe")
