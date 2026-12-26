"""Self-checks for the CounterFilter port Bundle and unique ownership.

These tests are marked `selftest`: they validate the real exported-port
mapping, direction/width checks, missing-field rejection and duplicate-claim
controls.  They do not constitute DUT functional verification.
"""

from __future__ import annotations

import pytest
from toffee import Bundle, Field
from toffee.signals import signal_width

from env.bundle import (
    EXPECTED_PORT_NAMES,
    INPUT_PORT_NAMES,
    OUTPUT_PORT_NAMES,
    PORT_SPECS,
    PORTS_BY_NAME,
    OwnershipConflictError,
    PortOwnership,
    bind_counterfilter_bundle,
    bundle_schema,
    create_default_ownership,
    validate_bundle_directions,
    validate_bundle_widths,
    validate_exported_ports,
)


_SKIP_ATTRS = {
    "dut",
    "event",
    "xcfg",
    "xclock",
    "xport",
    "internal_signals",
}


def _discover_exported_ports(root):
    names = set()
    for name in dir(root):
        if name.startswith("_") or name in _SKIP_ATTRS:
            continue
        obj = getattr(root, name)
        if callable(getattr(obj, "W", None)) and callable(getattr(obj, "IsOutIO", None)):
            names.add(name)
    return names


@pytest.mark.selftest
def test_bundle_binds_all_real_exported_ports(native_dut):
    discovered = _discover_exported_ports(native_dut)
    assert discovered == set(EXPECTED_PORT_NAMES), (
        sorted(discovered - set(EXPECTED_PORT_NAMES)),
        sorted(set(EXPECTED_PORT_NAMES) - discovered),
    )
    assert len(EXPECTED_PORT_NAMES) == 23

    bundle = bind_counterfilter_bundle(native_dut)
    assert tuple(bundle.keys()) == EXPECTED_PORT_NAMES
    sample = bundle.sample()
    assert set(sample.keys()) == set(EXPECTED_PORT_NAMES)

    for spec in PORT_SPECS:
        signal = bundle.fields[spec.name]
        assert signal_width(signal) == spec.width, spec.name
        assert bool(signal.IsOutIO()) == (spec.direction == "output"), spec.name
        assert bool(signal.IsInIO()) == (spec.direction == "input"), spec.name
        value = sample[spec.name]
        assert value.width == spec.width, spec.name
        assert value.is_known, spec.name

    ownership = create_default_ownership()
    for name in INPUT_PORT_NAMES:
        assert ownership.owner_of(name) is not None, name
    for name in OUTPUT_PORT_NAMES:
        assert ownership.owner_of(name) is None, name


@pytest.mark.selftest
def test_bundle_missing_port_is_error_without_zero_fill(native_dut):
    class _MissingPortRoot:
        def __init__(self, root, missing):
            object.__setattr__(self, "_root", root)
            object.__setattr__(self, "_missing", missing)

        def __getattr__(self, name):
            if name == object.__getattribute__(self, "_missing"):
                raise AttributeError(name)
            return getattr(object.__getattribute__(self, "_root"), name)

    missing = "io_ld_in_1_bits_way"
    proxy = _MissingPortRoot(native_dut, missing)
    with pytest.raises(ValueError) as exc_info:
        validate_exported_ports(proxy)
    message = str(exc_info.value)
    assert "missing exported ports" in message
    assert missing in message

    with pytest.raises(ValueError) as exc_info:
        bind_counterfilter_bundle(proxy)
    assert missing in str(exc_info.value)


@pytest.mark.selftest
def test_bundle_width_mismatch_is_error(native_dut):
    schema = bundle_schema()
    schema["io_ld_in_0_bits_idx"] = Field("io_ld_in_0_bits_idx", width=7)
    with pytest.raises(ValueError) as exc_info:
        Bundle.bind(native_dut, schema, path="counterfilter_bad_width")
    message = str(exc_info.value)
    assert "width mismatch" in message
    assert "io_ld_in_0_bits_idx" in message

    # Binding a narrower real port under a wider field name fails our
    # explicit re-check even when Field.width was omitted.
    wrong_leaf = {name: Field(name) for name in EXPECTED_PORT_NAMES}
    wrong_leaf["io_ld_in_0_bits_idx"] = Field("io_ld_in_0_bits_way")
    unchecked = Bundle.bind(
        native_dut, wrong_leaf, path="counterfilter_unchecked_width"
    )
    with pytest.raises(ValueError) as exc_info:
        validate_bundle_widths(unchecked)
    message = str(exc_info.value)
    assert "width mismatch" in message
    assert "io_ld_in_0_bits_idx" in message


@pytest.mark.selftest
def test_bundle_direction_mismatch_is_error(native_dut):
    schema = {name: Field(name, width=spec.width) for name, spec in PORTS_BY_NAME.items()}
    # Point the declared query response at a real input port to model a
    # direction mismatch without changing the DUT.
    schema["io_query_0_resp"] = Field("io_query_0_req_valid", width=1)
    bundle = Bundle.bind(native_dut, schema, path="counterfilter_bad_direction")
    with pytest.raises(ValueError) as exc_info:
        validate_bundle_directions(bundle)
    message = str(exc_info.value)
    assert "direction mismatch" in message
    assert "io_query_0_resp" in message


@pytest.mark.selftest
def test_bundle_ownership_unique_and_conflict_controls():
    ownership = create_default_ownership()
    assert set(ownership.claims) == {
        "clock_backend",
        "reset_sequencer",
        "enqueue_driver",
        "query_driver",
    }
    assert ownership.owner_of("io_ld_in_0_valid") == "enqueue_driver"
    assert ownership.owner_of("io_query_0_req_valid") == "query_driver"

    conflict = PortOwnership()
    conflict.claim_driver("enqueue_driver", ("io_ld_in_0_valid", "io_ld_in_0_bits_idx"))
    with pytest.raises(OwnershipConflictError) as exc_info:
        conflict.claim_driver("other_driver", ("io_ld_in_0_valid",))
    message = str(exc_info.value)
    assert "io_ld_in_0_valid" in message
    assert "enqueue_driver" in message
    assert "other_driver" in message

    with pytest.raises(ValueError) as exc_info:
        PortOwnership().claim_driver("bad", ("io_query_0_resp",))
    assert "output" in str(exc_info.value)

    with pytest.raises(ValueError) as exc_info:
        PortOwnership().claim_driver("bad", ("no_such_port",))
    assert "unknown" in str(exc_info.value)

    with pytest.raises(ValueError) as exc_info:
        PortOwnership().claim_driver("bad", ("io_ld_in_0_valid", "io_ld_in_0_valid"))
    assert "duplicate" in str(exc_info.value)

    incomplete = PortOwnership()
    incomplete.claim_driver("clock_backend", ("clock",))
    with pytest.raises(ValueError) as exc_info:
        incomplete.validate_complete()
    assert "unclaimed input ports" in str(exc_info.value)
    assert "io_ld_in_0_valid" in str(exc_info.value)


@pytest.mark.selftest
def test_bundle_sample_is_live_and_output_drive_is_rejected(native_dut):
    bundle = bind_counterfilter_bundle(native_dut)
    sample = bundle.sample()
    for spec in PORT_SPECS:
        leaf = bundle.fields[spec.name]
        assert sample[spec.name].as_int() == int(leaf.value), spec.name

    payload = {name: 0 for name in EXPECTED_PORT_NAMES}
    payload["clock"] = int(native_dut.clock.value)
    payload["reset"] = int(native_dut.reset.value)
    before = {name: int(bundle.fields[name].value) for name in INPUT_PORT_NAMES}
    with pytest.raises(ValueError) as exc_info:
        bundle.drive(payload)
    message = str(exc_info.value)
    assert "io_query_0_resp" in message
    assert "output" in message
    # Failed validation must not partially drive any input leaf.
    after = {name: int(bundle.fields[name].value) for name in INPUT_PORT_NAMES}
    assert after == before
