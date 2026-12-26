"""Environment self-check for the LoadUnitS2 Bundle port contract.

These checks validate binding/ownership infrastructure only; they are not DUT
functional or coverage evidence.  Negative controls exercise the same
validation path that accepts the real 331-port DUT export table.
"""

from types import SimpleNamespace

import pytest

from env.bundle import (
    CHANNEL_PORT_NAMES,
    CHANNELS,
    EXPECTED_INPUT_COUNT,
    EXPECTED_OUTPUT_COUNT,
    EXPECTED_PORT_COUNT,
    FIELD_BY_CHANNEL,
    INPUT_CHANNELS,
    OUTPUT_CHANNELS,
    PORT_BY_NAME,
    PORT_SPECS,
    DirectionMismatchError,
    DuplicatePortError,
    ExtraPortError,
    MissingPortError,
    PortClaimConflictError,
    PortOwnership,
    UnknownPortError,
    WidthMismatchError,
    bind_loadunits2,
    discover_exported_ports,
    validate_exported_ports,
)


def _fake_root(native_dut, *, remove=(), replace=None, add=None):
    """Build a proxy export table from real DUT ports for negative controls."""
    attrs = {name: getattr(native_dut, name) for name in PORT_BY_NAME}
    for name in remove:
        attrs.pop(name, None)
    if replace:
        attrs.update(replace)
    if add:
        attrs.update(add)
    return SimpleNamespace(**attrs)


@pytest.mark.selftest
def test_real_dut_binding_covers_all_331_ports(native_dut):
    """Every real exported port is bound once with matching direction/width."""
    actual = discover_exported_ports(native_dut)
    assert len(actual) == EXPECTED_PORT_COUNT == 331
    assert len(PORT_SPECS) == EXPECTED_PORT_COUNT
    assert sum(1 for spec in PORT_SPECS if spec.direction == "input") == EXPECTED_INPUT_COUNT
    assert sum(1 for spec in PORT_SPECS if spec.direction == "output") == EXPECTED_OUTPUT_COUNT

    bundles = bind_loadunits2(native_dut)
    leaves = dict(bundles.root.leaves())
    assert len(leaves) == EXPECTED_PORT_COUNT

    owners = bundles.ownership.owners
    assert len(owners) == EXPECTED_PORT_COUNT
    assert set(owners) == set(PORT_BY_NAME)
    assert set(INPUT_CHANNELS).isdisjoint(OUTPUT_CHANNELS)
    assert len(INPUT_CHANNELS) + len(OUTPUT_CHANNELS) == len(CHANNELS)

    for channel in CHANNELS:
        bundle = bundles.channel(channel)
        fields = FIELD_BY_CHANNEL[channel]
        assert set(bundle.fields) == set(fields)
        assert len(bundle) == len(fields)
        for field_name, spec in fields.items():
            leaf = leaves[f"LoadUnitS2.{channel}.{field_name}"]
            assert leaf is actual[spec.port]
            assert owners[spec.port] == channel
            assert bool(leaf.IsInIO()) is (spec.direction == "input")
            assert bool(leaf.IsOutIO()) is (spec.direction == "output")
            from toffee.signals import signal_width
            assert signal_width(leaf) == spec.width

    sampled = bundles.sample()
    assert set(sampled.keys()) == set(CHANNELS)
    assert int(sampled.pipe_in.valid) == int(native_dut.io_pipeIn_valid.value)
    assert int(sampled.perf.event_0_value) == int(native_dut.io_perf_0_value.value)
    assert int(sampled.clock_reset.clock) == int(native_dut.clock.value)


@pytest.mark.selftest
def test_complete_input_drive_and_shape_rejection(native_dut):
    """A complete input mapping drives real ports; missing/extra keys fail first."""
    bundles = bind_loadunits2(native_dut)
    pipe_in = bundles.channel("pipe_in")

    zeros = {name: 0 for name in pipe_in.fields}
    zeros["valid"] = 1
    zeros["bits_entrance"] = 0xA5
    bundles.drive("pipe_in", zeros)
    assert int(native_dut.io_pipeIn_valid.value) == 1
    assert int(native_dut.io_pipeIn_bits_entrance.value) == 0xA5
    assert int(bundles.sample_channel("pipe_in").bits_entrance) == 0xA5

    # Missing fields are never zero-filled, and rejected drives write nothing.
    partial = {"valid": 0}
    with pytest.raises(ValueError, match="shape mismatch: missing="):
        bundles.drive("pipe_in", partial)
    assert int(native_dut.io_pipeIn_valid.value) == 1
    assert int(native_dut.io_pipeIn_bits_entrance.value) == 0xA5

    extra = dict(zeros)
    extra["not_a_port"] = 0
    with pytest.raises(ValueError, match="shape mismatch: missing=\(\)"):
        bundles.drive("pipe_in", extra)
    assert int(native_dut.io_pipeIn_bits_entrance.value) == 0xA5

    # Output channels cannot be driven through the transaction API.
    with pytest.raises(DirectionMismatchError, match="only input channels can be driven"):
        bundles.drive("pipe_out", {})
    with pytest.raises(UnknownPortError, match="no_such_channel"):
        bundles.channel("no_such_channel")


@pytest.mark.selftest
def test_missing_extra_direction_width_and_duplicate_rejected(native_dut):
    """Real export-table defects are rejected at bind time, not silently defaulted."""
    validate_exported_ports(native_dut)

    missing = _fake_root(native_dut, remove=("io_pipeIn_valid",))
    with pytest.raises(MissingPortError, match="io_pipeIn_valid"):
        validate_exported_ports(missing)

    extra = _fake_root(native_dut, add={"io_unexpected_extra": native_dut.io_pipeIn_valid})
    with pytest.raises(ExtraPortError, match="io_unexpected_extra"):
        validate_exported_ports(extra)

    wrong_dir = _fake_root(
        native_dut, replace={"io_pipeIn_valid": native_dut.io_pipeOut_valid}
    )
    with pytest.raises(DirectionMismatchError, match="io_pipeIn_valid"):
        validate_exported_ports(wrong_dir)

    wrong_width = _fake_root(
        native_dut, replace={"io_pipeIn_bits_entrance": native_dut.io_pipeIn_valid}
    )
    with pytest.raises(WidthMismatchError, match="io_pipeIn_bits_entrance"):
        validate_exported_ports(wrong_width)

    duplicate_identity = _fake_root(
        native_dut,
        replace={"io_redirect_bits_robIdx_value": native_dut.io_pipeIn_bits_uop_pdest},
    )
    with pytest.raises(DuplicatePortError, match="io_redirect_bits_robIdx_value"):
        validate_exported_ports(duplicate_identity)


@pytest.mark.selftest
def test_ownership_claims_are_complete_disjoint_and_conflict_loudly():
    ownership = PortOwnership()
    ownership.claim("pipe_in", ("io_pipeIn_valid",))
    with pytest.raises(PortClaimConflictError, match="io_pipeIn_valid"):
        ownership.claim("duplicate_driver", ("io_pipeIn_valid",))
    with pytest.raises(PortClaimConflictError, match="io_pipeIn_valid"):
        ownership.claim("pipe_in", ("io_pipeIn_valid",))
    with pytest.raises(DuplicatePortError, match="io_pipeIn_bits_entrance"):
        ownership.claim("within", ("io_pipeIn_bits_entrance", "io_pipeIn_bits_entrance"))
    with pytest.raises(UnknownPortError, match="io_no_such_port"):
        ownership.claim("unknown", ("io_no_such_port",))
    with pytest.raises(MissingPortError):
        ownership.validate_complete()

    complete = PortOwnership({
        channel: CHANNEL_PORT_NAMES[channel] for channel in CHANNELS
    })
    complete.validate_complete()
    assert complete.owner_of("io_pipeIn_valid") == "pipe_in"
    assert len(complete.owners) == EXPECTED_PORT_COUNT
    complete.release("pipe_in")
    with pytest.raises(MissingPortError, match="io_pipeIn_valid"):
        complete.validate_complete()
