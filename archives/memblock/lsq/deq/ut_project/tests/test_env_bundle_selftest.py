"""Environment Bundle port-map and unique-ownership selftest.

These checks validate the stage 8.2 port-binding infrastructure against the
real native DUT.  They are infrastructure selftests and do not claim DUT
functional correctness.
"""

from types import MappingProxyType

import pytest
from toffee import Bundle, Field

import env


def _mutated_channels(mutator):
    channels = {
        name: dict(fields)
        for name, fields in env.CHANNEL_PORTS.items()
    }
    mutator(channels)
    return {
        name: MappingProxyType(fields)
        for name, fields in channels.items()
    }


@pytest.mark.selftest
def test_bundle_port_map_covers_real_dut_exactly(native_dut):
    port_map = env.bind_port_map(native_dut)
    assert len(port_map.channels) == 18
    assert len(port_map.input_pins()) == env.EXPECTED_INPUT_COUNT == 66
    assert len(port_map.output_pins()) == env.EXPECTED_OUTPUT_COUNT == 55
    assert len(set(port_map.pin_specs)) == 121

    sampled = port_map.sample_all()
    assert set(sampled) == set(env.CHANNEL_PORTS)
    for channel, fields in env.CHANNEL_PORTS.items():
        assert set(sampled[channel]) == set(fields)
        for field_name, spec in fields.items():
            assert port_map.channel_of(spec.pin) == channel
            assert port_map.spec(spec.pin) == spec
            assert port_map.bundle(channel)[field_name] is getattr(native_dut, spec.pin)

    # Every physical pin is bound through a Bundle leaf exactly once.
    leaf_identities = [
        id(signal) for _, signal in port_map.bundle("rdata_lane0").leaves()
    ]
    assert len(leaf_identities) == len(set(leaf_identities))


@pytest.mark.selftest
def test_missing_duplicate_direction_and_width_are_rejected(native_dut):
    def drop_vaddr(channels):
        del channels["rdata_lane0"]["vaddr"]

    with pytest.raises(env.PortMapError, match="missing port mapping"):
        env.validate_port_schema(native_dut, _mutated_channels(drop_vaddr))

    def duplicate_pin(channels):
        channels["deq_lane0"]["duplicate_clock"] = env.PortSpec("clock", "in", 1)

    with pytest.raises(env.PortMapError, match="duplicate port mapping"):
        env.validate_port_schema(native_dut, _mutated_channels(duplicate_pin))

    def wrong_direction(channels):
        channels["clock_reset"]["clock"] = env.PortSpec("clock", "out", 1)

    with pytest.raises(env.PortMapError, match="direction mismatch"):
        env.validate_port_schema(native_dut, _mutated_channels(wrong_direction))

    def wrong_width(channels):
        channels["counts"]["sq_deq_cnt"] = env.PortSpec("io_sqDeqCnt", "out", 3)

    with pytest.raises(env.PortMapError, match="width mismatch"):
        env.validate_port_schema(native_dut, _mutated_channels(wrong_width))

    # Bundle's own Field width check must also fail rather than default zero.
    with pytest.raises(ValueError, match="width mismatch"):
        Bundle.bind(native_dut, {"sq_deq_cnt": Field("io_sqDeqCnt", 3)}, path="probe")


@pytest.mark.selftest
def test_ownership_conflicts_and_release(native_dut):
    port_map = env.bind_port_map(native_dut)
    ledger = port_map.ownership

    ledger.claim("driver-a", ["clock", "reset"], role="driver")
    assert ledger.owner_of("clock") == ("driver-a", "driver")
    assert "clock" not in ledger.unclaimed()
    assert "reset" not in ledger.unclaimed()
    assert "clock" not in ledger.unclaimed(direction="in")
    assert "io_writeBack_valid" in ledger.unclaimed(direction="out")

    with pytest.raises(env.OwnershipError, match="claim conflict"):
        ledger.claim("driver-b", ["clock"], role="driver")

    with pytest.raises(env.OwnershipError, match="cannot claim output pin"):
        ledger.claim("driver-a", ["io_writeBack_valid"], role="driver")

    with pytest.raises(env.OwnershipError, match="unknown pin"):
        ledger.claim("driver-a", ["not_a_real_pin"], role="driver")

    ledger.claim("monitor-a", ["io_writeBack_valid"], role="monitor")
    with pytest.raises(env.OwnershipError, match="claim conflict"):
        ledger.claim("monitor-b", ["io_writeBack_valid"], role="monitor")

    ledger.release("driver-a")
    assert ledger.owner_of("clock") is None
    ledger.claim("driver-b", ["clock"], role="driver")
    assert ledger.owner_of("clock") == ("driver-b", "driver")

    # Atomic failure: a rejected multi-pin claim must not leave partial state.
    with pytest.raises(env.OwnershipError, match="claim conflict"):
        ledger.claim("driver-c", ["reset", "clock"], role="driver")
    assert ledger.owner_of("reset") is None
