"""Environment bundle / ownership self-check for DummyDPICWrapper_PhyFpRegState.

These are facility self-checks (``selftest`` + ``envcheck``): they prove that
the bundle maps the real 259 exported input pins, rejects missing/extra/
mis-width/mis-direction ports, enforces exactly one owner per pin and refuses
to zero-fill a value payload.  They do **not** prove any DUT behaviour: the
design has no output port and the DPI endpoint is not observable in this
build, so functional credit is left to later execution stages.
"""

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('dummy_dpic_wrapper')
import suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.bundle as bundle_mod


@pytest.fixture()
def port_bundle(dummy_dpic_wrapper__native_dut):
    native_dut = dummy_dpic_wrapper__native_dut
    return bundle_mod.build_bundle(native_dut)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_maps_the_real_259_input_pins(port_bundle):
    assert bundle_mod.EXPECTED_PIN_COUNT == 259
    assert len(bundle_mod.REQUIRED_PINS) == 259
    assert len(bundle_mod.VALUE_PINS) == 256
    assert set(port_bundle.pins) == set(bundle_mod.REQUIRED_PINS)
    assert len(port_bundle.pins) == 259

    specs = bundle_mod.SPECS_BY_NAME
    assert specs["clock"].width == 1 and specs["clock"].role == "clock"
    assert specs["reset"].width == 1 and specs["reset"].role == "reset"
    assert specs["io_bits_coreid"].width == 8
    assert specs["io_bits_coreid"].role == "coreid"
    for index in range(256):
        spec = specs[bundle_mod.value_pin(index)]
        assert (spec.width, spec.role, spec.index) == (64, "values", index)

    # The real package must expose no RTL output pin at all.
    for pin in port_bundle.pins.values():
        assert pin.IsInIO() and not pin.IsOutIO()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_write_and_read_roundtrip(port_bundle):
    values = tuple((index << 40) | (index * 0x0101010101) & ((1 << 64) - 1) for index in range(256))
    port_bundle.write_inputs(values=values, coreid=0xA5, reset=1)
    snapshot = port_bundle.read_inputs()
    assert snapshot["reset"] == 1
    assert snapshot["coreid"] == 0xA5
    assert snapshot["bits"] == values

    port_bundle.write_inputs(values=tuple(range(256)), coreid=0x00, reset=0)
    snapshot = port_bundle.read_inputs()
    assert snapshot["reset"] == 0
    assert snapshot["coreid"] == 0x00
    assert snapshot["bits"] == tuple(range(256))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_missing_and_unexpected_ports_are_rejected(port_bundle):
    pins = dict(port_bundle.pins)

    missing = dict(pins)
    missing.pop("io_bits_value_17")
    with pytest.raises(bundle_mod.MissingPortError):
        bundle_mod.probe_ports(missing)

    extra = dict(pins)
    extra["io_bits_unexpected"] = pins["clock"]
    with pytest.raises(bundle_mod.UnexpectedPortError):
        bundle_mod.probe_ports(extra)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_width_and_direction_mismatch_are_rejected(port_bundle):
    pins = dict(port_bundle.pins)

    wrong_width = dict(pins)
    wrong_width["io_bits_coreid"] = pins["io_bits_value_0"]
    with pytest.raises(bundle_mod.PortWidthError):
        bundle_mod.probe_ports(wrong_width)

    output_pin = xsp.XData(8, xsp.XData.Out)
    wrong_direction = dict(pins)
    wrong_direction["io_bits_coreid"] = output_pin
    with pytest.raises(bundle_mod.PortDirectionError):
        bundle_mod.probe_ports(wrong_direction)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_exactly_one_owner_per_pin_contract(port_bundle):
    ownership = bundle_mod.PortOwnership()
    ownership.claim("env.clock", ["clock"])
    ownership.claim("env.stimulus", ["reset", "coreid"])
    ownership.claim("env.stimulus", ["values"])
    ownership.assert_complete()
    assert ownership.unclaimed_pins() == ()
    assert ownership.owner_of("clock") == "env.clock"
    assert ownership.owner_of("io_bits_value_128") == "env.stimulus"
    assert ownership.owner_of("io_bits_coreid") == "env.stimulus"

    with pytest.raises(bundle_mod.DuplicateClaimError):
        ownership.claim("env.stimulus", ["values"])
    with pytest.raises(bundle_mod.ClaimConflictError):
        ownership.claim("env.other", ["coreid"])

    ownership.release("env.stimulus")
    assert ownership.owner_of("io_bits_coreid") is None
    with pytest.raises(bundle_mod.IncompleteOwnershipError):
        ownership.assert_complete()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_value_payload_never_zero_filled(port_bundle):
    with pytest.raises(bundle_mod.SampleShapeError):
        port_bundle.write_inputs(values=tuple(range(255)), coreid=0)
    with pytest.raises(bundle_mod.SampleShapeError):
        port_bundle.write_inputs(values=tuple(range(257)), coreid=0)
    with pytest.raises(bundle_mod.ValueRangeError):
        port_bundle.write_inputs(values=(0,) * 255 + (1 << 64,), coreid=0)
    with pytest.raises(bundle_mod.ValueRangeError):
        port_bundle.write_inputs(values=(0,) * 256, coreid=0x100)

    # No partial write happened: the coreid the previous test driven state is
    # not assumed; only an all-256 legal write is accepted.
    port_bundle.write_inputs(values=(0,) * 256, coreid=0)
    assert port_bundle.read_inputs()["bits"] == (0,) * 256
