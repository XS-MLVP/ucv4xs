"""Bundle port-map and ownership self-checks (not DUT functional credit)."""

import pytest
from toffee import Bundle, BundleValue, Execution, Field, SignalDriver, XCommClockBackend

from env import ICacheCtrlBufferEnv
from env.bundle import (
    CHANNEL_ROLES,
    GROUP_PORT_NAMES,
    OBSERVATION_LIMITS,
    PORT_SPECS,
    PortSpec,
    actual_port_names,
    bind_icache_ctrl_buffer_bundle,
    validate_observation_boundary,
    validate_unique_leaf_ownership,
)


pytestmark = pytest.mark.selftest


def test_bundle_binds_all_exported_ports_once(env, native_dut):
    assert isinstance(env, ICacheCtrlBufferEnv)
    exported = set(actual_port_names(native_dut))
    assert exported == set(PORT_SPECS)
    assert len(PORT_SPECS) == 36

    leaves = list(env.bundle.leaves())
    assert len(leaves) == len(PORT_SPECS)
    paths = [path for path, _signal in leaves]
    assert len(paths) == len(set(paths))

    path_set = set(paths)
    assert "ICacheCtrlBufferBundle.in_a.bits.param" in path_set
    assert "ICacheCtrlBufferBundle.in_a.bits.corrupt" in path_set
    assert "ICacheCtrlBufferBundle.out_a.bits.opcode" in path_set
    assert "ICacheCtrlBufferBundle.out_a.bits.param" not in path_set
    assert "ICacheCtrlBufferBundle.out_a.bits.corrupt" not in path_set
    assert "ICacheCtrlBufferBundle.out_d.bits.param" not in path_set
    assert "ICacheCtrlBufferBundle.out_d.bits.sink" not in path_set
    assert "ICacheCtrlBufferBundle.out_d.bits.denied" not in path_set
    assert "ICacheCtrlBufferBundle.out_d.bits.corrupt" not in path_set
    for field in ("param", "sink", "denied", "corrupt"):
        assert f"ICacheCtrlBufferBundle.in_d.bits.{field}" in path_set

    assert CHANNEL_ROLES == {
        "in_a": "producer",
        "out_a": "consumer",
        "in_d": "consumer",
        "out_d": "producer",
    }

    sample = env.bundle.sample()
    assert isinstance(sample, BundleValue)
    assert sample.in_a.valid is not None
    assert sample.in_a.bits.data is not None
    assert sample.out_a.bits.data is not None
    assert sample.out_d.bits.data is not None
    assert sample.in_d.bits.data is not None
    assert env.validate_binding().keys() == PORT_SPECS.keys()


def test_bundle_rejects_missing_field_wrong_width_and_wrong_direction(native_dut):
    specs = dict(PORT_SPECS)
    missing = dict(specs)
    del missing["auto_out_a_bits_data"]
    with pytest.raises(ValueError, match="omits required exported pins"):
        bind_icache_ctrl_buffer_bundle(native_dut, port_specs=missing)

    wrong_width = dict(specs)
    wrong_width["auto_in_a_bits_data"] = PortSpec(63, "in")
    with pytest.raises(ValueError, match="width mismatch for auto_in_a_bits_data"):
        bind_icache_ctrl_buffer_bundle(native_dut, port_specs=wrong_width)

    wrong_direction = dict(specs)
    wrong_direction["auto_in_a_valid"] = PortSpec(1, "out")
    with pytest.raises(ValueError, match="direction mismatch for auto_in_a_valid"):
        bind_icache_ctrl_buffer_bundle(native_dut, port_specs=wrong_direction)

    with pytest.raises((AttributeError, KeyError, ValueError)):
        Bundle.bind(native_dut, {"missing": Field("auto_missing_port", width=1)})

    with pytest.raises(ValueError, match="width mismatch"):
        Bundle.bind(native_dut, {"data": Field("auto_in_a_bits_data", width=32)})


def test_bundle_rejects_duplicate_signal_ownership(native_dut):
    aliased = Bundle(
        {
            "first": native_dut.auto_in_a_valid,
            "second": native_dut.auto_in_a_valid,
        },
        path="aliased",
    )
    with pytest.raises(ValueError, match="duplicate signal ownership"):
        validate_unique_leaf_ownership(aliased)


def test_observation_boundary_open_items_are_explicit():
    for field in ("param", "corrupt"):
        assert f"auto_out_a_bits_{field}" not in GROUP_PORT_NAMES
    for field in ("param", "sink", "denied", "corrupt"):
        assert f"auto_out_d_bits_{field}" not in GROUP_PORT_NAMES
        assert f"auto_in_d_bits_{field}" in GROUP_PORT_NAMES
    assert OBSERVATION_LIMITS["OBS-A-PARAM-CORRUPT"]["exported"] is False
    assert OBSERVATION_LIMITS["OBS-D-ZERO"]["exported"] is True

    validate_observation_boundary(tuple(PORT_SPECS))
    with pytest.raises(ValueError, match="observation boundary changed"):
        validate_observation_boundary(tuple(PORT_SPECS) + ("auto_out_a_bits_param",))
    with pytest.raises(ValueError, match="zero-bound fields are missing"):
        validate_observation_boundary(
            tuple(name for name in PORT_SPECS if name != "auto_in_d_bits_denied")
        )


class _ClaimProbeDriver(SignalDriver):
    def __init__(self, signal, name):
        super().__init__([signal], name=name)

    def send(self, transaction):
        raise AssertionError("claim probe driver never sends input")


async def test_duplicate_driver_claim_is_rejected(native_dut):
    backend = XCommClockBackend(native_dut.GetXClock())
    first = _ClaimProbeDriver(native_dut.auto_in_a_valid, "claim-first")
    second = _ClaimProbeDriver(native_dut.auto_in_a_valid, "claim-second")
    try:
        with pytest.raises(RuntimeError, match="already have a driver"):
            async with Execution(backend, drivers=[first, second]):
                pass
    finally:
        backend.close()
