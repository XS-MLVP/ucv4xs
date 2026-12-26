"""Bundle binding self-check for LoadUnitS4 (no DUT functional credit)."""

import pytest

from dut.LoadUnitS4 import DUTLoadUnitS4, xsp
from env import LoadUnitS4Bundle, LoadUnitS4Env
from env.bundle import (
    MissingPortError,
    PAYLOAD_FIELDS,
    PAYLOAD_FIELD_NAMES,
    PortDirectionError,
    PortOwnershipError,
    PortWidthError,
    UnexpectedPortError,
    _discover_pins,
    build_port_expectations,
    validate_pin_table,
)

pytestmark = [pytest.mark.envcheck]


@pytest.mark.selftest
def test_bundle_binds_all_real_ports_with_unique_ownership(native_dut):
    """Bind real generated ports through Toffee Bundle and check mapping."""
    bundle = LoadUnitS4Bundle.bind(native_dut)
    env = LoadUnitS4Env(native_dut)

    assert isinstance(native_dut, DUTLoadUnitS4)
    assert len(bundle.payload_names) == 43
    assert len(PAYLOAD_FIELD_NAMES) == 43
    assert sum(field.width for field in PAYLOAD_FIELDS) == 301
    assert len(bundle.input_names()) == 44
    assert len(bundle.output_names()) == 44
    assert len(bundle.port_owner) == 88
    assert len(set(bundle.port_owner.values())) == 88
    assert set(bundle.input_names()) | set(bundle.output_names()) == set(bundle.port_owner)

    input_leaves = dict(bundle.pipe_in.leaves())
    output_leaves = dict(bundle.unalign_concat.leaves())
    assert len(input_leaves) == 44
    assert len(output_leaves) == 44
    assert all(pin.IsInIO() and not pin.IsOutIO() for pin in input_leaves.values())
    assert all(pin.IsOutIO() and not pin.IsInIO() for pin in output_leaves.values())
    assert all(pin is getattr(native_dut, name) for name, pin in
               zip(bundle.input_names(), bundle.input_signals()))
    assert all(pin is getattr(native_dut, name) for name, pin in
               zip(bundle.output_names(), bundle.output_signals()))

    assert bundle.inputs is bundle.pipe_in
    assert bundle.outputs is bundle.unalign_concat
    assert env.bundle.port_owner["io_pipeIn_bits_vaddr"] == "pipe_in.bits.vaddr"
    assert env.bundle.port_owner["io_unalignConcat_bits_vaddr"] == "unalign_concat.bits.vaddr"
    bundle.assert_port_owner("io_pipeIn_valid", "pipe_in.valid")
    bundle.assert_port_owner("io_unalignConcat_bits_vaddr", "unalign_concat.bits.vaddr")

    with pytest.raises(PortOwnershipError):
        bundle.assert_port_owner("io_pipeIn_valid", "unalign_concat.valid")


@pytest.mark.selftest
def test_bundle_rejects_missing_and_unexpected_ports(native_dut):
    expectations = build_port_expectations()
    actual = _discover_pins(native_dut)

    missing = dict(actual)
    missing.pop("io_pipeIn_bits_vaddr")
    with pytest.raises(MissingPortError, match="io_pipeIn_bits_vaddr"):
        validate_pin_table(missing, expectations)

    extra = dict(actual)
    extra["io_pipeIn_bits_unexpected"] = xsp.XData(1, xsp.XData.In)
    with pytest.raises(UnexpectedPortError, match="io_pipeIn_bits_unexpected"):
        validate_pin_table(extra, expectations)

    with pytest.raises(UnexpectedPortError):
        LoadUnitS4Bundle.bind(native_dut, fields=PAYLOAD_FIELDS[:-1])


@pytest.mark.selftest
def test_bundle_rejects_direction_and_width_mismatch(native_dut):
    expectations = build_port_expectations()
    actual = _discover_pins(native_dut)

    wrong_direction = dict(actual)
    wrong_direction["io_pipeIn_bits_vaddr"] = xsp.XData(50, xsp.XData.Out)
    with pytest.raises(PortDirectionError, match="io_pipeIn_bits_vaddr"):
        validate_pin_table(wrong_direction, expectations)

    wrong_width = dict(actual)
    wrong_width["io_pipeIn_bits_vaddr"] = xsp.XData(49, xsp.XData.In)
    with pytest.raises(PortWidthError, match="io_pipeIn_bits_vaddr"):
        validate_pin_table(wrong_width, expectations)

    bad_field = PAYLOAD_FIELDS[12].__class__("vaddr", 49)
    fields = list(PAYLOAD_FIELDS)
    fields[12] = bad_field
    with pytest.raises(PortWidthError, match="io_pipeIn_bits_vaddr"):
        LoadUnitS4Bundle.bind(native_dut, fields=fields)


@pytest.mark.selftest
def test_bundle_rejects_duplicate_claim_and_duplicate_fields(native_dut):
    expectations = build_port_expectations()
    actual = _discover_pins(native_dut)

    shared = dict(actual)
    shared["io_unalignConcat_bits_vaddr"] = shared["io_pipeIn_bits_vaddr"]
    with pytest.raises(PortOwnershipError):
        validate_pin_table(shared, expectations)

    with pytest.raises(PortOwnershipError, match="duplicate payload field names"):
        build_port_expectations([
            PAYLOAD_FIELDS[0],
            PAYLOAD_FIELDS[0],
        ])
