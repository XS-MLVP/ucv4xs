"""Self-check for the LoadQueueReplay Toffee Bundle port mapping and ownership.

These tests verify the port contract and binding infrastructure against the
real native DUT. They are infrastructure self-checks (`selftest`), not DUT
functional scenarios, and provide no functional verification credit.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from toffee import Bundle, Field, Execution, SignalDriver, XCommClockBackend

import env.bundle as bundle


def _replace_channel(channels, name, *, role=None, ports=None):
    out = []
    for channel in channels:
        if channel.name == name:
            out.append(
                bundle.ChannelSpec(
                    channel.name,
                    channel.owner,
                    role if role is not None else channel.role,
                    tuple(ports) if ports is not None else channel.ports,
                )
            )
        else:
            out.append(channel)
    return tuple(out)


@pytest.mark.selftest
def test_registry_totals_and_unique_ownership():
    summary = bundle.validate_registry()
    assert summary == {
        "channels": len(bundle.CHANNELS),
        "ports": 560,
        "inputs": 414,
        "outputs": 146,
    }
    assert summary["ports"] == bundle.EXPECTED_TOTAL_PORTS
    assert summary["inputs"] == bundle.EXPECTED_INPUT_PORTS
    assert summary["outputs"] == bundle.EXPECTED_OUTPUT_PORTS
    owners = bundle.DEFAULT_PORT_OWNERS
    assert len(owners) == 560
    for port, (channel, spec) in owners.items():
        assert port == spec.port
        if channel.role in ("clock", "driver"):
            assert spec.direction == "input"
        else:
            assert spec.direction == "output"


@pytest.mark.selftest
def test_bind_real_dut_bundle(native_dut):
    bound = bundle.bind_dut_bundle(native_dut)
    assert len(bound.discovered) == 560
    assert len(bound.channels) == len(bundle.CHANNELS)
    assert set(bound.root.fields) == {channel.name for channel in bundle.CHANNELS}
    for channel in bundle.CHANNELS:
        channel_bundle = bound.channel(channel.name)
        assert set(channel_bundle.fields) == {spec.port for spec in channel.ports}
        leaves = bound.channel_signals(channel.name)
        assert len(leaves) == len(channel.ports)
        for leaf in leaves:
            assert callable(getattr(leaf, "Set", None)) or hasattr(leaf, "value")
    snapshot = bound.root.sample()
    assert set(snapshot) == set(bound.root.fields)
    # Output channels are monitor-owned and cannot be bound as a driver channel.
    assert bound.port_owner("io_lqFull").role == "monitor"
    assert bound.port_owner("io_enq_0_valid").role == "driver"
    with pytest.raises(bundle.BundlePortError):
        bound.port_owner("no_such_port")
    with pytest.raises(bundle.BundlePortError):
        bound.channel("no_such_channel")


@pytest.mark.selftest
def test_missing_declared_port_and_unmapped_real_port_raise(native_dut):
    missing_declared = (
        bundle.ChannelSpec(
            "bogus",
            "bogus_driver",
            "driver",
            (bundle.PortSpec("io_does_not_exist", "input", 1),),
        ),
    )
    with pytest.raises(bundle.BundlePortError, match="missing from DUT"):
        bundle.verify_dut_contract(native_dut, missing_declared)
    with pytest.raises(bundle.BundlePortError, match="not mapped by Bundle"):
        bundle.verify_dut_contract(native_dut, (bundle.CHANNELS[0],))
    with pytest.raises(AttributeError):
        Bundle.bind(native_dut, {"no_such_port": Field("no_such_port", 1)})


@pytest.mark.selftest
def test_width_and_direction_mismatch_raise(native_dut):
    # Width mismatch on one real port.
    redirect = next(c for c in bundle.CHANNELS if c.name == "redirect")
    bad_ports = []
    for spec in redirect.ports:
        if spec.port == "io_redirect_bits_robIdx_value":
            bad_ports.append(bundle.PortSpec(spec.port, spec.direction, 7))
        else:
            bad_ports.append(spec)
    bad_width_channels = _replace_channel(
        bundle.CHANNELS, "redirect", ports=bad_ports
    )
    with pytest.raises(bundle.BundlePortError, match="width mismatch"):
        bundle.verify_dut_contract(native_dut, bad_width_channels)

    # Direction mismatch: declare a real output as a driver input.
    status = next(c for c in bundle.CHANNELS if c.name == "status")
    flipped = tuple(
        bundle.PortSpec(spec.port, "input", spec.width) for spec in status.ports
    )
    bad_dir_channels = _replace_channel(
        bundle.CHANNELS, "status", role="driver", ports=flipped
    )
    with pytest.raises(bundle.BundlePortError, match="direction mismatch"):
        bundle.verify_dut_contract(native_dut, bad_dir_channels)


@pytest.mark.selftest
def test_duplicate_ownership_and_role_conflicts_rejected():
    duplicate = (
        bundle.ChannelSpec(
            "a",
            "driver_a",
            "driver",
            (bundle.PortSpec("io_enq_0_valid", "input", 1),),
        ),
        bundle.ChannelSpec(
            "b",
            "driver_b",
            "driver",
            (bundle.PortSpec("io_enq_0_valid", "input", 1),),
        ),
    )
    with pytest.raises(bundle.BundlePortError, match="duplicate ownership"):
        bundle.validate_registry(duplicate, check_totals=False)

    bad_role = (
        bundle.ChannelSpec(
            "m",
            "monitor_m",
            "monitor",
            (bundle.PortSpec("io_enq_0_valid", "input", 1),),
        ),
    )
    with pytest.raises(bundle.BundlePortError, match="cannot own input port"):
        bundle.validate_registry(bad_role, check_totals=False)

    bad_driver = (
        bundle.ChannelSpec(
            "d",
            "driver_d",
            "driver",
            (bundle.PortSpec("io_lqFull", "output", 1),),
        ),
    )
    with pytest.raises(bundle.BundlePortError, match="cannot own output port"):
        bundle.validate_registry(bad_driver, check_totals=False)


class _ProbeDriver(SignalDriver):
    async def send(self, *args, **kwargs):
        return None


@pytest.mark.selftest
async def test_duplicate_signal_driver_claim_raises(native_dut):
    backend = XCommClockBackend(native_dut.GetXClock())
    signal = native_dut.io_alloc_0_valid
    async with Execution(backend):
        async with _ProbeDriver([signal], name="first_driver"):
            with pytest.raises(RuntimeError, match="already have a driver"):
                async with _ProbeDriver([signal], name="second_driver"):
                    pass
