"""Environment fixture and checker positive/negative self-checks.

Every test here is marked selftest and envcheck: these checks validate the
environment interaction/comparison chain itself and do not count as DUT
functional scenario credit.
"""

from __future__ import annotations

from types import MappingProxyType, SimpleNamespace

import pytest
from toffee.coverage import Bin, CoverGroupDef, CoverPointDef
from toffee.data import LogicValue

from checker import (
    CheckerContractError,
    CheckerIncompleteError,
    PhysicalStoreQueueChecker,
)
from dut.PhysicalStoreQueue import xspcomm as xsp
from env import (
    BundleDirectionError,
    BundleOwnershipError,
    BundlePayloadError,
    BundlePortError,
    CLOCK_OWNER,
    PhysicalStoreQueueDriver,
    PhysicalStoreQueueEnv,
)
from env.bundle import (
    BundleSample,
    CHANNEL_SPECS_BY_NAME,
    ChannelSample,
    PhysicalStoreQueueBundle,
)
from env.monitor import PhysicalStoreQueueSnapshot

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _forward_payload(**overrides):
    payload = {
        "s0Req_valid": 0,
        "s0Req_vaddr": 0,
        "s0Req_sqIdx_first_flag": 0,
        "s0Req_sqIdx_second_flag": 0,
        "s0Req_sqIdx_value": 0,
        "s0Req_size": 0,
        "s0Req_loadWaitBit": 0,
        "s0Req_loadWaitStrict": 0,
        "s0Req_waitSqIdx_first_flag": 0,
        "s0Req_waitSqIdx_second_flag": 0,
        "s0Req_waitSqIdx_value": 0,
        "s1Req_paddr": 0,
        "s1Kill": 0,
    }
    payload.update(overrides)
    return payload


def _lv(width: int, value) -> LogicValue:
    if isinstance(value, LogicValue):
        return value
    return LogicValue(value=int(value), x_mask=0, width=width)


def _zero_sample(overrides=None) -> BundleSample:
    overrides = overrides or {}
    channels = {}
    for name, spec in CHANNEL_SPECS_BY_NAME.items():
        ins = {port.field: LogicValue(0, 0, port.width) for port in spec.input_ports}
        outs = {port.field: LogicValue(0, 0, port.width) for port in spec.output_ports}
        ov = overrides.get(name, {})
        for field, value in ov.get("inputs", {}).items():
            ins[field] = _lv(spec.field_spec(field).width, value)
        for field, value in ov.get("outputs", {}).items():
            outs[field] = _lv(spec.field_spec(field).width, value)
        channels[name] = ChannelSample(
            inputs=MappingProxyType(ins), outputs=MappingProxyType(outs)
        )
    return BundleSample(channels=MappingProxyType(channels))


def _snapshot(tick: int, overrides=None) -> PhysicalStoreQueueSnapshot:
    return PhysicalStoreQueueSnapshot(
        tick=tick,
        phase="TEST",
        event_id=tick,
        sample=_zero_sample(overrides),
    )


def _synthetic_checker(**kwargs) -> PhysicalStoreQueueChecker:
    defaults = {
        "require_reset": False,
        "check_reset_outputs": False,
        "startup_window_cycles": 0,
    }
    defaults.update(kwargs)
    return PhysicalStoreQueueChecker(**defaults)


def _pin_map(dut):
    pins = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if callable(getattr(value, "IsInIO", None)) and hasattr(value, "mWidth"):
            pins[name] = value
    return pins


# ---------------------------------------------------------------------------
# Bundle manifest / ownership positive and negative controls
# ---------------------------------------------------------------------------
async def test_bundle_manifest_real_dut_positive(env):
    assert len(env.bundle.channel_names()) == 27
    assert len(list(env.bundle.root_bundle.leaves())) == 453
    assert env.bundle.unclaimed_drive_pins() == ()
    assert env.bundle.unclaimed_observe_pins() == ()
    assert env.bundle.drive_owner("clock") == CLOCK_OWNER
    assert env.bundle.drive_owner("reset") is env.driver
    assert env.bundle.observe_owner("clock") is env.monitor
    snap = env.snapshot_current()
    assert snap.output("queue_status", "empty").value in (0, 1)
    assert snap.input("reset", "reset").value == 0


async def test_bundle_negative_controls(env):
    with pytest.raises(BundlePayloadError, match="payload mismatch"):
        env.drive("store_data_0", {"valid": 1})
    with pytest.raises(BundlePayloadError, match="extra"):
        env.drive(
            "store_data_0",
            {"valid": 1, "fuOpType": 0, "data": 0, "sqIdx_value": 0, "extra": 1},
        )
    with pytest.raises(BundlePayloadError, match="does not fit width"):
        env.drive(
            "store_data_0",
            {"valid": 1, "fuOpType": 0, "data": 1 << 128, "sqIdx_value": 0},
        )
    with pytest.raises(BundleOwnershipError, match="drive claim conflict"):
        env.bundle.claim_drive(object(), ["store_data_0"])
    with pytest.raises(BundleDirectionError, match="no drivable input"):
        env.drive("load_queue", {})
    with pytest.raises(BundleOwnershipError, match="clock pin is advanced only"):
        env.bundle.drive_channel(CLOCK_OWNER, "clock", {"clock": 1})

    pins = _pin_map(env.dut)
    assert len(pins) == 453

    missing = dict(pins)
    del missing["clock"]
    with pytest.raises(BundlePortError, match="missing DUT pins"):
        PhysicalStoreQueueBundle.bind(SimpleNamespace(**missing))

    extra = dict(pins)
    extra["io_extra_unmapped_pin"] = xsp.XData(1, xsp.XData.In)
    with pytest.raises(BundlePortError, match="unmapped DUT pins"):
        PhysicalStoreQueueBundle.bind(SimpleNamespace(**extra))

    bad_width = dict(pins)
    bad_width["clock"] = xsp.XData(2, xsp.XData.In)
    with pytest.raises(BundlePortError, match="width mismatch"):
        PhysicalStoreQueueBundle.bind(SimpleNamespace(**bad_width))

    bad_direction = dict(pins)
    bad_direction["reset"] = xsp.XData(1, xsp.XData.Out)
    with pytest.raises(BundlePortError, match="direction mismatch"):
        PhysicalStoreQueueBundle.bind(SimpleNamespace(**bad_direction))


async def test_driver_unique_claim_and_withdraw(env):
    second = PhysicalStoreQueueDriver(env.bundle, clock=env.dut.clock)
    with pytest.raises(BundleOwnershipError, match="drive claim conflict"):
        await second.__aenter__()
    assert second.claimed is False

    payload = {"valid": 0, "fuOpType": 0x123, "data": 0xABCD, "sqIdx_value": 3}
    env.drive("store_data_0", payload)
    env.withdraw("store_data_0")
    snap = env.snapshot_current()
    for field in ("valid", "fuOpType", "data", "sqIdx_value"):
        assert snap.input("store_data_0", field).value == 0


async def test_env_cleanup_on_exception(native_dut):
    environment = PhysicalStoreQueueEnv(native_dut)
    with pytest.raises(RuntimeError, match="boom"):
        async with environment:
            await environment.reset(cycles=1)
            assert environment.started
            raise RuntimeError("boom")
    assert environment.closed is True
    assert environment.driver.claimed is False
    assert environment.monitor.claimed is False
    assert environment.bundle.drive_owner("clock") is None
    assert environment.bundle.drive_owner("io_storeDataIn_0_valid") is None
    assert environment.bundle.observe_owner("clock") is None


# ---------------------------------------------------------------------------
# Real env fixture positive path (reset + forward pipeline obligation)
# ---------------------------------------------------------------------------
async def test_env_reset_and_forward_positive(env):
    snap = await env.reset(cycles=2)
    assert snap is not None
    assert env.checker_status()["reset_seen"] is True
    assert env.checker_status()["reset_edges"] >= 1

    env.drive("forward_0", _forward_payload(s0Req_valid=1, s0Req_vaddr=0x1234, s0Req_size=2))
    await env.wait_cycles(1)
    env.drive("forward_0", _forward_payload(s1Req_paddr=0x5678))
    await env.wait_cycles(1)
    env.drive("forward_0", _forward_payload())
    await env.wait_cycles(1)

    status = env.finish_obligations(timeout_cycles=8, observe_cycles=0)
    assert "forward_0" in status["first_response"]
    assert status["outstanding"] == {
        "backpressure_holds": {},
        "forward_pending": {},
        "forward_due": {},
    }


# ---------------------------------------------------------------------------
# Checker hold / backpressure positive and single-error controls
# ---------------------------------------------------------------------------
def _sbuffer_hold_overrides(ready=0, valid=1, data=0x1234, wline=0):
    return {
        "sbuffer_req_0": {
            "inputs": {"ready": ready},
            "outputs": {
                "valid": valid,
                "vaddr": 0x10,
                "data": data,
                "mask": 0x3,
                "addr": 0x40,
                "wline": wline,
            },
        }
    }


def test_checker_hold_positive():
    checker = _synthetic_checker()
    checker.observe(_snapshot(1, _sbuffer_hold_overrides(ready=0, valid=1)))
    checker.observe(_snapshot(2, _sbuffer_hold_overrides(ready=0, valid=1)))
    checker.observe(_snapshot(3, _sbuffer_hold_overrides(ready=1, valid=1)))
    checker.observe(_snapshot(4, _sbuffer_hold_overrides(ready=0, valid=0)))
    status = checker.finish(timeout_cycles=4, observe_cycles=0)
    assert status["fired"]["sbuffer_req_0"] == 1
    assert "sbuffer_req_0" in status["first_response"]
    assert status["outstanding"] == {
        "backpressure_holds": {},
        "forward_pending": {},
        "forward_due": {},
    }


def test_checker_hold_negative_payload_change():
    checker = _synthetic_checker()
    checker.observe(_snapshot(1, _sbuffer_hold_overrides(ready=0, valid=1, data=0x1111)))
    with pytest.raises(CheckerContractError, match="payload changed under backpressure") as excinfo:
        checker.observe(_snapshot(2, _sbuffer_hold_overrides(ready=0, valid=1, data=0x2222)))
    assert "sbuffer_req_0" in str(excinfo.value)


def test_checker_hold_negative_valid_drop():
    checker = _synthetic_checker()
    checker.observe(_snapshot(1, _sbuffer_hold_overrides(ready=0, valid=1)))
    with pytest.raises(CheckerContractError, match="dropped while ready=0") as excinfo:
        checker.observe(_snapshot(2, _sbuffer_hold_overrides(ready=0, valid=0)))
    assert "sbuffer_req_0" in str(excinfo.value)


def _sbuffer_port_override(port, *, ready, valid, data, vaddr):
    return {
        f"sbuffer_req_{port}": {
            "inputs": {"ready": ready},
            "outputs": {
                "valid": valid,
                "vaddr": vaddr,
                "data": data,
                "mask": 0x3,
                "addr": vaddr + 0x100,
                "wline": 0,
            },
        }
    }


def test_checker_esb_port1_shift_allows_payload_advance():
    checker = _synthetic_checker()
    stalled = {
        **_sbuffer_port_override(0, ready=0, valid=1, data=0x1111, vaddr=0x1000),
        **_sbuffer_port_override(1, ready=0, valid=1, data=0x2222, vaddr=0x2000),
    }
    checker.observe(_snapshot(1, stalled))
    port0_fire = {
        **_sbuffer_port_override(0, ready=1, valid=1, data=0x1111, vaddr=0x1000),
        **_sbuffer_port_override(1, ready=0, valid=1, data=0x2222, vaddr=0x2000),
    }
    checker.observe(_snapshot(2, port0_fire))
    shifted = {
        **_sbuffer_port_override(0, ready=0, valid=1, data=0x2222, vaddr=0x2000),
        **_sbuffer_port_override(1, ready=0, valid=1, data=0x3333, vaddr=0x3000),
    }
    checker.observe(_snapshot(3, shifted))
    fire_both = {
        **_sbuffer_port_override(0, ready=1, valid=1, data=0x2222, vaddr=0x2000),
        **_sbuffer_port_override(1, ready=1, valid=1, data=0x3333, vaddr=0x3000),
    }
    checker.observe(_snapshot(4, fire_both))
    checker.finish()
    assert any(event["kind"] == "backpressure_hold_shifted" for event in checker.events)


def test_checker_esb_port1_change_without_port0_fire_rejected():
    checker = _synthetic_checker()
    stalled = {
        **_sbuffer_port_override(0, ready=0, valid=1, data=0x1111, vaddr=0x1000),
        **_sbuffer_port_override(1, ready=0, valid=1, data=0x2222, vaddr=0x2000),
    }
    checker.observe(_snapshot(1, stalled))
    changed = {
        **_sbuffer_port_override(0, ready=0, valid=1, data=0x1111, vaddr=0x1000),
        **_sbuffer_port_override(1, ready=0, valid=1, data=0x3333, vaddr=0x3000),
    }
    with pytest.raises(CheckerContractError, match="payload changed under backpressure") as excinfo:
        checker.observe(_snapshot(2, changed))
    assert "sbuffer_req_1" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Forward pipeline positive and single-error controls
# ---------------------------------------------------------------------------
def _forward_query(valid=1, vaddr=0x1234, sqIdx=1, size=2, kill=0):
    return {
        "forward_0": {
            "inputs": {
                "s0Req_valid": valid,
                "s0Req_vaddr": vaddr,
                "s0Req_sqIdx_value": sqIdx,
                "s0Req_size": size,
                "s1Kill": kill,
            }
        }
    }


def _forward_response(valid=1):
    return {"forward_0": {"outputs": {"s2Resp_valid": valid}}}


def test_checker_forward_positive():
    checker = _synthetic_checker()
    checker.observe(_snapshot(1, _forward_query()))
    checker.observe(_snapshot(2, _forward_query(valid=0, kill=0)))
    checker.observe(_snapshot(3, _forward_response(valid=1)))
    status = checker.finish()
    assert "forward_0" in status["first_response"]
    assert any(event["kind"] == "forward_response" for event in checker.events)


def test_checker_forward_kill_positive():
    checker = _synthetic_checker()
    checker.observe(_snapshot(1, _forward_query()))
    checker.observe(_snapshot(2, _forward_query(valid=0, kill=1)))
    checker.observe(_snapshot(3, _forward_response(valid=0)))
    checker.finish()
    assert any(event["kind"] == "forward_killed" for event in checker.events)


def test_checker_forward_negative_missing_response():
    checker = _synthetic_checker()
    checker.observe(_snapshot(1, _forward_query()))
    checker.observe(_snapshot(2, _forward_query(valid=0, kill=0)))
    with pytest.raises(CheckerContractError, match="missing s2Resp_valid"):
        checker.observe(_snapshot(3, _forward_response(valid=0)))


def test_checker_forward_negative_unsolicited_response():
    checker = _synthetic_checker()
    with pytest.raises(CheckerContractError, match="unsolicited s2Resp_valid"):
        checker.observe(_snapshot(1, _forward_response(valid=1)))


def test_checker_forward_negative_killed_but_responded():
    checker = _synthetic_checker()
    checker.observe(_snapshot(1, _forward_query()))
    checker.observe(_snapshot(2, _forward_query(valid=0, kill=1)))
    with pytest.raises(CheckerContractError, match="unsolicited s2Resp_valid"):
        checker.observe(_snapshot(3, _forward_response(valid=1)))


# ---------------------------------------------------------------------------
# Completion obligations and snapshot/reset shape controls
# ---------------------------------------------------------------------------
def test_checker_completion_obligations():
    checker = _synthetic_checker()
    checker.observe(_snapshot(1, _sbuffer_hold_overrides(ready=0, valid=1)))
    with pytest.raises(CheckerIncompleteError, match="outstanding obligations"):
        checker.finish()
    status = checker.finish(allow_outstanding=True)
    assert "sbuffer_req_0" in status["outstanding"]["backpressure_holds"]

    forward_checker = _synthetic_checker()
    forward_checker.observe(_snapshot(1, _forward_query()))
    with pytest.raises(CheckerIncompleteError, match="outstanding obligations"):
        forward_checker.finish()
    forward_status = forward_checker.finish(allow_outstanding=True)
    assert 0 in forward_status["outstanding"]["forward_pending"]


def test_checker_snapshot_shape_negative_controls():
    sample = _zero_sample()
    channels = dict(sample.channels)
    channel = channels["sbuffer_req_0"]
    outputs = dict(channel.outputs)
    outputs.pop("wline")
    channels["sbuffer_req_0"] = ChannelSample(
        inputs=channel.inputs, outputs=MappingProxyType(outputs)
    )
    bad = PhysicalStoreQueueSnapshot(
        tick=1,
        phase="TEST",
        event_id=1,
        sample=BundleSample(channels=MappingProxyType(channels)),
    )
    with pytest.raises(CheckerContractError, match="field mismatch"):
        _synthetic_checker().observe(bad)

    channels = dict(sample.channels)
    channels.pop("perf")
    bad_channel = PhysicalStoreQueueSnapshot(
        tick=1,
        phase="TEST",
        event_id=1,
        sample=BundleSample(channels=MappingProxyType(channels)),
    )
    with pytest.raises(CheckerContractError, match="channel mismatch"):
        _synthetic_checker().observe(bad_channel)

    unknown_reset = _snapshot(
        1,
        {"reset": {"inputs": {"reset": LogicValue(0, 1, 1)}}},
    )
    with pytest.raises(CheckerContractError, match="unknown bits"):
        _synthetic_checker().observe(unknown_reset)

    checker = _synthetic_checker()
    checker.observe(_snapshot(10))
    with pytest.raises(CheckerContractError, match="moved backwards"):
        checker.observe(_snapshot(9))


def test_checker_reset_controls_and_scoreboard_negative():
    checker = PhysicalStoreQueueChecker(
        require_reset=True, check_reset_outputs=True, startup_window_cycles=0
    )
    checker.observe(
        _snapshot(
            1,
            {
                "reset": {"inputs": {"reset": 1}},
                "queue_status": {"outputs": {"empty": 1}},
            },
        )
    )
    assert checker.status()["reset_seen"] is True
    checker.observe(_snapshot(2))
    checker.finish()

    bad_empty = _synthetic_checker(
        require_reset=True, check_reset_outputs=True, startup_window_cycles=0
    )
    with pytest.raises(CheckerContractError, match="io_empty must be 1"):
        bad_empty.observe(_snapshot(1, {"reset": {"inputs": {"reset": 1}}}))

    bad_valid = _synthetic_checker(
        require_reset=True, check_reset_outputs=True, startup_window_cycles=0
    )
    with pytest.raises(CheckerContractError, match="must be 0 while reset is active"):
        bad_valid.observe(
            _snapshot(
                1,
                {
                    "reset": {"inputs": {"reset": 1}},
                    "queue_status": {"outputs": {"empty": 1}},
                    "sbuffer_req_0": {"outputs": {"valid": 1}},
                },
            )
        )

    checker2 = _synthetic_checker()
    with pytest.raises(CheckerContractError, match="mismatch"):
        checker2.compare_values("wrong_expected", {"a": 1}, {"a": 2})


# ---------------------------------------------------------------------------
# Auxiliary coverage group (capture=False) local hit report
# ---------------------------------------------------------------------------
AUX_SELFTEST_GROUP = CoverGroupDef(
    "psq_env_selftest_aux",
    (
        CoverPointDef(
            "path_result",
            {"legal_pass": Bin.values(0), "negative_detected": Bin.values(1)},
            description="C-IFACE-001 envcheck auxiliary capture=False local hit report",
        ),
    ),
)


def test_aux_coverage_group_capture_false():
    group = AUX_SELFTEST_GROUP.instantiate("env_selftest_aux", capture=False)
    sample0 = group.sample({"path_result": 0})
    sample1 = group.sample({"path_result": 1})
    assert sample0 is not None and sample1 is not None
    report = group.report()
    assert report["coverage"] == 100.0
    assert report["points"][0]["counts"] == {"legal_pass": 1, "negative_detected": 1}
    assert report["sampling_backend"] == "manual"
