"""Environment self-check for the declared port contract and Bundle binding.

These tests are environment evidence (`selftest` marker), not DUT functional
credit.  They prove that:

* every one of the 1786 real exported ports is bound through Toffee `Bundle`
  with the direction/width declared by appendix A of `inputs/docs/Rename.md`;
* the live bundle reads real native pins (no Python mirror, no zero fill);
* a missing/extra/wrong-width/wrong-direction declaration raises instead of
  silently producing a partial environment;
* uniqueness of ownership is enforced: a second driver or a competing monitor
  for the same port is rejected.
"""

import dataclasses

import pytest

from suites.backend.ctrl.testbenches.rename.env.bundle import (
    DEFAULT_DRIVERS,
    INPUT,
    OUTPUT,
    ROLE_DRIVER,
    ROLE_MONITOR,
    ClaimRegistry,
    DUTPortBinding,
    MissingPortError,
    OwnershipError,
    PortDirectionError,
    PortWidthError,
    UnexpectedPortError,
    bind_dut,
    load_port_specs,
)

pytestmark = pytest.mark.selftest

EXPECTED_PORTS = 1794
EXPECTED_INPUTS = 960
EXPECTED_OUTPUTS = 834


def test_contract_matches_native_port_inventory(rename__native_dut):
    native_dut = rename__native_dut
    binding = bind_dut(native_dut)
    assert isinstance(binding, DUTPortBinding)
    counts = binding.counts()
    assert counts == {
        "ports": EXPECTED_PORTS,
        "inputs": EXPECTED_INPUTS,
        "outputs": EXPECTED_OUTPUTS,
    }
    native_names = set(str(name) for name in native_dut.xport.GetKeys())
    assert set(binding.specs) == native_names
    assert len(binding.registry.claims()) == EXPECTED_PORTS

    # Declared widths are the independent requirement values, checkable directly
    # on the live native pins.
    assert binding.registry.owner_of("clock") == (ROLE_DRIVER, "clock_reset")
    assert binding.registry.owner_of("io_in_0_ready") == (ROLE_MONITOR, "ingress")
    assert binding.specs["clock"].width == 1
    assert binding.specs["io_in_0_bits_instr"].width == 32
    assert binding.specs["io_perf_0_value"].width == 6


def test_bundle_reads_live_native_pins(rename__native_dut):
    native_dut = rename__native_dut
    binding = bind_dut(native_dut)
    pin = binding.input("in_uops", "io_in_0_valid")
    try:
        pin.value = 1
        sampled = binding.sample()["inputs"]["in_uops"]["io_in_0_valid"]
        assert int(sampled.value) == 1
        pin.value = 0
        assert int(binding.inputs["in_uops"]["io_in_0_valid"].value) == 0
    finally:
        pin.value = 0


def test_missing_declared_port_raises(rename__native_dut):
    native_dut = rename__native_dut
    specs = load_port_specs()
    specs["io_port_that_does_not_exist"] = dataclasses.replace(
        specs["io_in_0_valid"], name="io_port_that_does_not_exist"
    )
    with pytest.raises(MissingPortError) as error:
        bind_dut(native_dut, specs=specs)
    assert "io_port_that_does_not_exist" in str(error.value)


def test_unexpected_exported_port_raises(rename__native_dut):
    native_dut = rename__native_dut
    specs = load_port_specs()
    specs.pop("io_in_0_valid")
    with pytest.raises(UnexpectedPortError) as error:
        bind_dut(native_dut, specs=specs)
    assert "io_in_0_valid" in str(error.value)


def test_width_mismatch_raises(rename__native_dut):
    native_dut = rename__native_dut
    specs = load_port_specs()
    port = "io_in_0_bits_instr"
    specs[port] = dataclasses.replace(specs[port], width=specs[port].width + 1)
    with pytest.raises(PortWidthError) as error:
        bind_dut(native_dut, specs=specs)
    assert port in str(error.value)


def test_direction_mismatch_raises(rename__native_dut):
    native_dut = rename__native_dut
    specs = load_port_specs()
    port = "io_in_0_valid"
    flipped = OUTPUT if specs[port].direction == INPUT else INPUT
    specs[port] = dataclasses.replace(specs[port], direction=flipped)
    with pytest.raises(PortDirectionError) as error:
        bind_dut(native_dut, specs=specs)
    assert port in str(error.value)


def test_duplicate_driver_is_rejected():
    registry = ClaimRegistry(load_port_specs())
    registry.claim("io_in_0_valid", role=ROLE_DRIVER, owner="decode_a")
    # The same owner re-claiming is idempotent.
    registry.claim("io_in_0_valid", role=ROLE_DRIVER, owner="decode_a")
    with pytest.raises(OwnershipError) as error:
        registry.claim("io_in_0_valid", role=ROLE_DRIVER, owner="decode_b")
    message = str(error.value)
    assert "io_in_0_valid" in message and "decode_a" in message and "decode_b" in message


def test_duplicate_monitor_claim_is_rejected():
    registry = ClaimRegistry(load_port_specs())
    registry.claim("io_out_0_valid", role=ROLE_MONITOR, owner="egress_a")
    with pytest.raises(OwnershipError) as error:
        registry.claim("io_out_0_valid", role=ROLE_MONITOR, owner="egress_b")
    assert "io_out_0_valid" in str(error.value)


def test_role_must_follow_port_direction():
    registry = ClaimRegistry(load_port_specs())
    with pytest.raises(OwnershipError):
        registry.claim("io_out_0_valid", role=ROLE_DRIVER, owner="decode")
    with pytest.raises(OwnershipError):
        registry.claim("io_in_0_valid", role=ROLE_MONITOR, owner="egress")


def test_unowned_input_is_rejected_at_bind_time(rename__native_dut):
    native_dut = rename__native_dut
    drivers = dict(DEFAULT_DRIVERS)
    drivers["in_uops"] = ""
    with pytest.raises(OwnershipError):
        bind_dut(native_dut, drivers=drivers)


def test_incomplete_registry_is_rejected():
    specs = load_port_specs()
    registry = ClaimRegistry(specs)
    for name, spec in specs.items():
        registry.claim(name, role=spec.role, owner="owner")
    first_input = next(name for name, spec in specs.items() if spec.direction == INPUT)
    partial = ClaimRegistry(specs)
    for name, spec in specs.items():
        if name == first_input:
            continue
        partial.claim(name, role=spec.role, owner="owner")
    with pytest.raises(OwnershipError) as error:
        partial.assert_complete()
    assert first_input in str(error.value)
