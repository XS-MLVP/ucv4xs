"""Environment-facility positive and single-error controls.

These tests validate the interaction and comparison chain of the environment.
They are marked ``selftest`` and ``envcheck`` and are not DUT functional credit.
"""

import pytest
from toffee import BundleValue

from suites.backend.ctrl.testbenches.decode_stage.env.agent import AgentError
from suites.backend.ctrl.testbenches.decode_stage.env.checker import CheckerMismatch, DecodeChecker
from suites.backend.ctrl.testbenches.decode_stage.env.driver import DriverError, MopOffer
from suites.backend.ctrl.testbenches.decode_stage.env.monitor import DecodeSnapshot
from suites.backend.ctrl.testbenches.decode_stage.env.transactions import MopRequest, StallReasons, TransactionError


def _empty_bundle() -> BundleValue:
    return BundleValue(())


def _snapshot(
    *,
    mop_ready=None,
    uop_ready=None,
    uop_payload=None,
    stall_in=None,
    stall_out=None,
) -> DecodeSnapshot:
    mop_ready = tuple(mop_ready if mop_ready is not None else (0,) * 8)
    uop_ready = tuple(uop_ready if uop_ready is not None else (0,) * 8)
    if uop_payload is None:
        uop_payload = tuple(_empty_bundle() for _ in range(8))
    return DecodeSnapshot(
        tick=0,
        phase="rising",
        reset=0,
        redirect_valid=0,
        mop_valid=(0,) * 8,
        mop_payload=tuple(_empty_bundle() for _ in range(8)),
        mop_ready=mop_ready,
        uop_valid=(0,) * 8,
        uop_ready=uop_ready,
        uop_payload=tuple(uop_payload),
        trap=_empty_bundle(),
        stall_in=tuple(stall_in if stall_in is not None else (0,) * 8),
        stall_out=tuple(stall_out if stall_out is not None else (0,) * 8),
        csr=_empty_bundle(),
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_and_stall_pass(decode_stage__selftest_env):
    selftest_env = decode_stage__selftest_env
    env = selftest_env
    assert await env.cycle(1)
    await env.cycle(1)
    report = await env.finish()
    assert report.ok
    assert report.samples >= 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_monitor_same_edge_ready(decode_stage__selftest_env):
    selftest_env = decode_stage__selftest_env
    env = selftest_env
    await env.set_rename_ready(0b00000101)
    snapshots = await env.cycle(1)
    assert snapshots[-1].uop_ready == (1, 0, 1, 0, 0, 0, 0, 0)
    assert snapshots[-1].mop_ready[0] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_offer_acceptance_and_first_uop(decode_stage__selftest_env):
    selftest_env = decode_stage__selftest_env
    env = selftest_env
    await env.set_rename_ready(0xFF)
    acceptance = await env.offer(0, MopRequest(instr=0x00000013), timeout_cycles=16)
    assert acceptance.event is not None
    valid = [snapshot for snapshot in acceptance.snapshots if snapshot.uop_valid[0]]
    if not valid:
        valid = [await env.receive_uop(0, timeout_cycles=16)]
    assert valid[0].uop_valid[0] == 1
    report = await env.finish()
    assert report.ok
    assert report.accepted_mops == 1
    assert report.fired_uops >= 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_timeout_is_bounded_and_cleans_valid(decode_stage__selftest_env):
    selftest_env = decode_stage__selftest_env
    env = selftest_env
    await env.set_rename_ready(0)
    with pytest.raises(AgentError, match="mop0 acceptance"):
        await env.offer(0, MopRequest(instr=0x00000013), timeout_cycles=4)
    await env.set_rename_ready(0xFF)
    await env.cycle(1)
    snapshots = await env.cycle(1)
    assert snapshots[-1].mop_valid[0] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_receive_timeout_is_bounded(decode_stage__selftest_env):
    selftest_env = decode_stage__selftest_env
    env = selftest_env
    await env.set_rename_ready(0)
    with pytest.raises(AgentError, match="uop slot 0"):
        await env.receive_uop(0, timeout_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_ready_mismatch_detected():
    checker = DecodeChecker()
    with pytest.raises(CheckerMismatch, match="in_mop_0_ready"):
        checker.observe(_snapshot(mop_ready=(0,) * 8, uop_ready=(1,) * 8))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_mop1_ready_without_mop0_ready_detected():
    checker = DecodeChecker()
    with pytest.raises(CheckerMismatch, match="in_mop_1_ready"):
        checker.observe(
            _snapshot(mop_ready=(0, 1, 0, 0, 0, 0, 0, 0), uop_ready=(0,) * 8)
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rat_hold_mismatch_detected():
    checker = DecodeChecker()
    payload = [_empty_bundle() for _ in range(8)]
    payload[0] = BundleValue((("intRat_0_hold", 1),))
    with pytest.raises(CheckerMismatch, match="intRat_0_hold"):
        checker.observe(
            _snapshot(
                mop_ready=(1,) * 8,
                uop_ready=(1,) * 8,
                uop_payload=tuple(payload),
            )
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_stall_mismatch_detected():
    checker = DecodeChecker()
    with pytest.raises(CheckerMismatch, match="stallReason_out_reason_0"):
        checker.observe(_snapshot(stall_in=(1,) * 8, stall_out=(2,) * 8))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_mop_request_rejects_out_of_range_fields():
    with pytest.raises(TransactionError):
        MopRequest(instr=1 << 32)
    with pytest.raises(TransactionError):
        MopRequest(instr=0, trigger=16)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_mop_offer_rejects_bad_channel():
    with pytest.raises(DriverError):
        MopOffer(8, MopRequest(instr=0))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_positive_controls_keep_checker_counts(decode_stage__selftest_env):
    selftest_env = decode_stage__selftest_env
    env = selftest_env
    await env.cycle(1)
    report = await env.finish()
    assert report.ok
    assert report.samples >= 1
    assert report.ready_checks >= 8
    assert report.rat_hold_checks >= 128
