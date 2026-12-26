"""Self-checks for InstrUncacheBuffer Bundle port mapping and ownership.

These tests are verification-infrastructure evidence only (`selftest`); they
do not execute any DUT functional scenario and do not claim functional
correctness.  They bind the real native DUT ports and exercise both positive
and single-error controls for missing fields, direction/width mismatches and
duplicate/conflicting ownership claims.
"""

from types import SimpleNamespace

import pytest
from toffee.signals import signal_width

from env.bundle import (
    BUNDLE_SPECS,
    PORT_SPECS,
    BundleBindingError,
    BundleField,
    ChannelSpec,
    PortClaims,
    PortOwnershipError,
    _bind_channel,
    bind_ports,
    check_port_contract,
    signal_direction,
    validate_channel_specs,
)


@pytest.mark.selftest
def test_bundle_maps_all_real_ports(native_dut):
    ports = bind_ports(native_dut)
    assert set(ports.channels) == {"global", "a_in", "a_out", "d_in", "d_out"}
    assert len(PORT_SPECS) == 29
    assert set(ports.validate()) == set(PORT_SPECS)

    seen_ports = set()
    for channel in ports.channels.values():
        leaves = channel.leaves()
        declared = {field.field: field for field in channel.spec.fields}
        assert set(leaves) == set(declared)
        for field_name, signal in leaves.items():
            field = declared[field_name]
            assert signal is getattr(native_dut, field.port), (channel.spec.name, field_name)
            assert signal_direction(signal) == field.direction
            assert signal_width(signal) == field.width
            assert field.port not in seen_ports
            seen_ports.add(field.port)
    assert seen_ports == set(PORT_SPECS)

    # Every channel exposes a sample snapshot; D output must not invent a ready.
    assert ports.a_in.sample() is not None
    assert ports.a_out.sample() is not None
    assert ports.d_in.sample() is not None
    assert ports.d_out.sample() is not None

    assert ports.a_in.as_ready_valid().role.value == "producer"
    assert ports.a_out.as_ready_valid().role.value == "consumer"
    assert ports.d_in.as_ready_valid().role.value == "producer"
    with pytest.raises(BundleBindingError) as exc:
        ports.d_out.as_ready_valid()
    assert "no ready port" in str(exc.value)


@pytest.mark.selftest
def test_channel_ownership_claims_partition_all_ports(native_dut):
    ports = bind_ports(native_dut)
    claims = ports.claims

    ports.claim_clock("execution")
    ports.claim_reset("reset")
    a_in_drive = ports.a_in.claim_drive("a-producer", claims)
    a_in_obs = ports.a_in.claim_observe("a-input-monitor", claims)
    a_out_drive = ports.a_out.claim_drive("a-consumer", claims)
    a_out_obs = ports.a_out.claim_observe("a-output-monitor", claims)
    d_in_drive = ports.d_in.claim_drive("d-producer", claims)
    d_in_obs = ports.d_in.claim_observe("d-input-monitor", claims)
    d_out_obs = ports.d_out.claim_observe("d-output-monitor", claims)

    assert set(a_in_drive) == {
        "valid", "bits.address", "bits.user_memPageType_NC", "bits.user_memBackType_MM"
    }
    assert set(a_in_obs) == {"ready"}
    assert set(a_out_drive) == {"ready"}
    assert set(a_out_obs) == {
        "valid", "bits.param", "bits.address",
        "bits.user_memPageType_NC", "bits.user_memBackType_MM", "bits.corrupt",
    }
    assert set(d_in_drive) == {
        "valid", "bits.opcode", "bits.param", "bits.size", "bits.source",
        "bits.sink", "bits.denied", "bits.data", "bits.corrupt",
    }
    assert set(d_in_obs) == {"ready"}
    assert set(d_out_obs) == {
        "valid", "bits.source", "bits.denied", "bits.data", "bits.corrupt"
    }

    assert claims.missing_ports() == ()
    ports.assert_fully_owned()
    assert len(claims.claimed_ports()) == 29
    assert claims.owner_of("clock").kind == "clock"
    assert claims.owner_of("reset").kind == "drive"
    assert claims.owner_of("auto_in_a_valid").owner == "a-producer"
    assert claims.owner_of("auto_out_a_valid").owner == "a-output-monitor"
    assert claims.owner_of("auto_out_a_ready").owner == "a-consumer"
    assert claims.owner_of("auto_in_d_valid").owner == "d-output-monitor"

    # Releasing one owner frees only that owner's ports.
    released = claims.release("a-producer")
    assert set(released) == {
        "auto_in_a_valid", "auto_in_a_bits_address",
        "auto_in_a_bits_user_memPageType_NC",
        "auto_in_a_bits_user_memBackType_MM",
    }
    assert "auto_in_a_valid" in claims.missing_ports()


@pytest.mark.selftest
def test_duplicate_and_wrong_direction_claims_rejected():
    claims = PortClaims()
    claims.claim("auto_in_a_valid", "drv1", "drive")

    with pytest.raises(PortOwnershipError) as exc:
        claims.claim("auto_in_a_valid", "drv2", "drive")
    assert "already claimed" in str(exc.value)

    with pytest.raises(PortOwnershipError) as exc:
        claims.claim("auto_out_a_valid", "drv", "drive")
    assert "cannot drive DUT output" in str(exc.value)

    with pytest.raises(PortOwnershipError) as exc:
        claims.claim("auto_in_a_valid", "mon", "observe")
    assert "cannot observe DUT input" in str(exc.value)

    with pytest.raises(PortOwnershipError) as exc:
        claims.claim("clock", "drv", "drive")
    assert "kind='clock'" in str(exc.value)

    with pytest.raises(PortOwnershipError) as exc:
        claims.claim("reset", "ex", "clock")
    assert "only applies to the clock pin" in str(exc.value)

    # A fabricated auto_in_d_ready is not a real port and must not be claimable.
    with pytest.raises(PortOwnershipError) as exc:
        claims.claim("auto_in_d_ready", "drv", "drive")
    assert "unknown DUT port" in str(exc.value)

    # A failing batch is atomic: no partial claim is committed.
    claims2 = PortClaims()
    claims2.claim("auto_in_a_valid", "other", "drive")
    with pytest.raises(PortOwnershipError):
        claims2.claim_batch(
            "drv",
            [
                ("auto_in_a_bits_address", "drive"),
                ("auto_in_a_valid", "drive"),
            ],
        )
    assert claims2.owner_of("auto_in_a_bits_address") is None
    assert claims2.owner_of("auto_in_a_valid").owner == "other"

    with pytest.raises(PortOwnershipError) as exc:
        claims2.claim_batch(
            "drv",
            [
                ("auto_in_a_bits_address", "drive"),
                ("auto_in_a_bits_address", "drive"),
            ],
        )
    assert "duplicate port" in str(exc.value)


@pytest.mark.selftest
def test_missing_extra_and_mismatched_ports_rejected(native_dut):
    real_keys = list(native_dut.GetXPort().GetKeys())

    class _FakePort:
        def __init__(self, keys):
            self._keys = keys

        def GetKeys(self):
            return tuple(self._keys)

    class _FakeDut:
        def __init__(self, keys):
            self._xport = _FakePort(keys)

        def GetXPort(self):
            return self._xport

    with pytest.raises(BundleBindingError) as exc:
        check_port_contract(_FakeDut(real_keys[:-1]))
    assert "missing_on_dut" in str(exc.value)

    with pytest.raises(BundleBindingError) as exc:
        check_port_contract(_FakeDut(real_keys + ["auto_in_d_ready"]))
    assert "unknown_extra_ports" in str(exc.value)

    # Live binding rejects a missing real port instead of zero-filling.
    partial = SimpleNamespace(
        **{name: getattr(native_dut, name) for name in PORT_SPECS if name != "auto_in_a_valid"}
    )
    with pytest.raises(BundleBindingError) as exc:
        _bind_channel(partial, BUNDLE_SPECS["a_in"], clock=native_dut.clock)
    assert "missing" in str(exc.value)

    base = BUNDLE_SPECS["a_in"]
    bad_width_fields = tuple(
        BundleField(
            f.field,
            f.port,
            f.direction,
            f.width + 1 if f.field == "valid" else f.width,
        )
        for f in base.fields
    )
    bad_width = ChannelSpec(
        name="a_in",
        path="instr_uncache_buffer.a_in",
        role="producer",
        has_ready=True,
        fields=bad_width_fields,
    )
    with pytest.raises(BundleBindingError) as exc:
        _bind_channel(native_dut, bad_width, clock=native_dut.clock)
    assert "expected width" in str(exc.value)

    bad_dir_fields = tuple(
        BundleField(
            f.field,
            f.port,
            "out" if f.field == "valid" else f.direction,
            f.width,
        )
        for f in base.fields
    )
    bad_dir = ChannelSpec(
        name="a_in",
        path="instr_uncache_buffer.a_in",
        role="producer",
        has_ready=True,
        fields=bad_dir_fields,
    )
    with pytest.raises(BundleBindingError) as exc:
        _bind_channel(native_dut, bad_dir, clock=native_dut.clock)
    assert "expected DUT direction" in str(exc.value)

    # Schema-level duplicate port and missing field are both rejected.
    duplicate_specs = dict(BUNDLE_SPECS)
    duplicate_specs["a_in"] = ChannelSpec(
        name="a_in",
        path="instr_uncache_buffer.a_in",
        role="producer",
        has_ready=True,
        fields=base.fields + (
            BundleField("dup_valid", "auto_in_a_valid", "in", 1),
        ),
    )
    with pytest.raises(BundleBindingError) as exc:
        validate_channel_specs(duplicate_specs)
    assert "mapped twice" in str(exc.value)

    missing_specs = dict(BUNDLE_SPECS)
    missing_specs["a_in"] = ChannelSpec(
        name="a_in",
        path="instr_uncache_buffer.a_in",
        role="producer",
        has_ready=True,
        fields=tuple(f for f in base.fields if f.field != "valid"),
    )
    with pytest.raises(BundleBindingError) as exc:
        validate_channel_specs(missing_specs)
    assert "missing=" in str(exc.value)
