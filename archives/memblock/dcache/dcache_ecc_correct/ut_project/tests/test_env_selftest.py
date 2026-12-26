"""Positive and negative self-checks for the DCacheEccCorrect environment.

All tests are marked selftest + envcheck: they validate the interaction,
sampling, comparison and completion plumbing, not DUT functional acceptance.
"""

import pytest
from toffee import ScoreboardMismatch

from env import (
    DCacheEccEnv,
    DCacheEccInputDriver,
    OutputSnapshot,
)


TAGS = (0x012345679, 0x0ABCDEF01, 0x0FEDCBA98, 1)
TAG_MASKS = (1, 1 << 35, 3, 1 << 17)
NEW_TAGS = (0x00000000F, 0x0000000F0, 0x000000F00, 0x00000F000)
NEW_TAG_MASKS = (3, 5, 0x11, 0)
DATA = tuple((0xA500 + 0x11 * index) & 0xFFFF for index in range(32))
DATA_MASKS = tuple(1 << (index % 16) for index in range(32))


def xor_tags(tags, masks):
    return tuple(tag ^ mask for tag, mask in zip(tags, masks))


def xor_data(data, masks):
    return tuple(value ^ mask for value, mask in zip(data, masks))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_tag_data_and_hold_paths(env):
    asserted, released = await env.reset()
    assert asserted.channel == "comb_stable"
    assert released.channel == "comb_stable"
    assert asserted.corrected_tags == (0, 0, 0, 0)
    assert released.corrected_tags == (0, 0, 0, 0)

    data_snap = await env.data_cycle(DATA, DATA_MASKS)
    assert data_snap.channel == "comb_stable"
    assert data_snap.corrected_tags == (0, 0, 0, 0)
    env.checker.check_data(xor_data(DATA, DATA_MASKS), data_snap.corrected_data)

    expected_tags = xor_tags(TAGS, TAG_MASKS)
    tag_snap = await env.tag_cycle(TAGS, TAG_MASKS, enable=1)
    assert tag_snap.channel == "clock_rise"
    assert tag_snap.tick > data_snap.tick
    env.checker.check_tags(expected_tags, tag_snap.corrected_tags)
    env.checker.check_data(xor_data(DATA, DATA_MASKS), tag_snap.corrected_data)

    hold_snap = await env.tag_cycle(NEW_TAGS, NEW_TAG_MASKS, enable=0)
    assert hold_snap.tick > tag_snap.tick
    env.checker.check_tags(expected_tags, hold_snap.corrected_tags)

    reenabled = await env.tag_cycle(NEW_TAGS, NEW_TAG_MASKS, enable=1)
    assert reenabled.tick > hold_snap.tick
    env.checker.check_tags(
        xor_tags(NEW_TAGS, NEW_TAG_MASKS), reenabled.corrected_tags
    )
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_and_same_tick_control_path(env):
    await env.reset()
    expected_data = xor_data(DATA, DATA_MASKS)
    first = await env.data_cycle(DATA, DATA_MASKS, reset=0, tag_enable=1)
    env.checker.check_data(expected_data, first.corrected_data)

    expected_tags = xor_tags(TAGS, TAG_MASKS)
    captured = await env.tag_cycle(TAGS, TAG_MASKS, enable=1)
    env.checker.check_tags(expected_tags, captured.corrected_tags)

    reset_mid = await env.control_cycle(reset=1, tag_enable=1)
    assert reset_mid.channel == "comb_stable"
    env.checker.check_tags((0, 0, 0, 0), reset_mid.corrected_tags)
    env.checker.check_data(expected_data, reset_mid.corrected_data)

    reset_rel = await env.control_cycle(reset=0)
    env.checker.check_tags((0, 0, 0, 0), reset_rel.corrected_tags)

    after_reset = await env.tag_cycle(NEW_TAGS, NEW_TAG_MASKS, enable=1)
    env.checker.check_tags(
        xor_tags(NEW_TAGS, NEW_TAG_MASKS), after_reset.corrected_tags
    )
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_invalid_requests_rejected_before_touch(env):
    with pytest.raises(ValueError, match="requires 4 values"):
        await env.tag_cycle([0, 0, 0], [0, 0, 0, 0])
    with pytest.raises(ValueError, match="does not fit in 36 unsigned bits"):
        await env.tag_cycle([1 << 36, 0, 0, 0], [0, 0, 0, 0])
    with pytest.raises(ValueError, match="requires 32 values"):
        await env.data_cycle([0] * 31, [0] * 32)
    with pytest.raises(ValueError, match="io_dataErrorMask\[0\]"):
        await env.data_cycle([0] * 32, [-1] + [0] * 31)
    with pytest.raises(ValueError, match="io_tagEnable must be 0 or 1"):
        await env.tag_cycle([0, 0, 0, 0], [0, 0, 0, 0], enable=2)
    with pytest.raises(TypeError, match="unsupported driver request"):
        await env.driver.send(object())
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_duplicate_driver_claim_rejected(env):
    await env.reset()
    second = DCacheEccInputDriver(env.bundle, clock=env.dut.clock)
    try:
        with pytest.raises(Exception) as excinfo:
            await second.__aenter__()
        message = str(excinfo.value).lower()
        assert "claim" in message or "already" in message or "driven" in message
    finally:
        second.close()
    snap = await env.tag_cycle(TAGS, TAG_MASKS, enable=1)
    env.checker.check_tags(xor_tags(TAGS, TAG_MASKS), snap.corrected_tags)
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_rejects_wrong_expected_at_compare_point(env):
    await env.reset()
    snap = await env.tag_cycle(TAGS, TAG_MASKS, enable=1)
    expected = xor_tags(TAGS, TAG_MASKS)
    env.checker.check_tags(expected, snap.corrected_tags)

    ignore_mask = TAGS
    assert ignore_mask != expected
    with pytest.raises(ScoreboardMismatch, match="dcache_ecc_direct mismatch"):
        env.checker.check_tags(ignore_mask, snap.corrected_tags)

    wrong_or = tuple(tag | mask for tag, mask in zip(TAGS, TAG_MASKS))
    assert wrong_or != expected
    with pytest.raises(ScoreboardMismatch, match="dcache_ecc_direct mismatch"):
        env.checker.check_tags(wrong_or, snap.corrected_tags)

    swapped_ways = (expected[1], expected[0], expected[2], expected[3])
    assert swapped_ways != expected
    with pytest.raises(ScoreboardMismatch, match="dcache_ecc_direct mismatch"):
        env.checker.check_tags(swapped_ways, snap.corrected_tags)

    data_snap = await env.data_cycle(DATA, DATA_MASKS)
    expected_data = xor_data(DATA, DATA_MASKS)
    env.checker.check_data(expected_data, data_snap.corrected_data)
    wrong_data_or = tuple(
        value | mask for value, mask in zip(DATA, DATA_MASKS)
    )
    assert wrong_data_or != expected_data
    with pytest.raises(ScoreboardMismatch, match="dcache_ecc_direct mismatch"):
        env.checker.check_data(wrong_data_or, data_snap.corrected_data)
    with pytest.raises(ScoreboardMismatch, match="dcache_ecc_direct mismatch"):
        env.checker.check_data(DATA, data_snap.corrected_data)

    env.checker.check_tags(expected, snap.corrected_tags)
    env.checker.check_data(expected_data, data_snap.corrected_data)
    assert env.checker.status.failed >= 5
    assert env.checker.status.passed >= 4
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_rejects_malformed_expected_and_snapshot(env):
    with pytest.raises(ValueError, match="correctedTag expected requires 4 values"):
        env.checker.check_tags((0, 0, 0), (0, 0, 0, 0))
    with pytest.raises(ValueError, match="does not fit in 36 bits"):
        env.checker.check_tags((1 << 36, 0, 0, 0), (0, 0, 0, 0))
    with pytest.raises(ValueError, match="correctedData expected requires 32 values"):
        env.checker.check_data((0,) * 31, (0,) * 32)
    with pytest.raises(ValueError, match="must be an integer"):
        env.checker.check_data(("bad",) + (0,) * 31, (0,) * 32)

    bad_snapshot = OutputSnapshot(
        corrected_tags=(0, 0, 0),
        corrected_data=(0,) * 31,
        channel="selftest",
        tick=0,
        phase="TEST",
        event_kind="TEST",
    )
    with pytest.raises(AssertionError, match="3 ways"):
        env.checker.check_tags((0, 0, 0, 0), bad_snapshot.corrected_tags)
    with pytest.raises(AssertionError, match="31 banks"):
        env.checker.check_data((0,) * 32, bad_snapshot.corrected_data)
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_completion_detects_unconsumed_snapshot(env):
    await env.reset()
    # Negative control injected at the driver/monitor boundary: trigger a
    # monitored event without consuming its snapshot through the env API.
    await env.driver.control_cycle(reset=0)
    with pytest.raises(AssertionError, match="unconsumed monitor snapshots"):
        env.finish()
    snapshot = await env.monitor.next_comb_snapshot()
    assert snapshot.channel == "comb_stable"
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_lifecycle_cleanup_preserves_body_failure(native_dut):
    instance = DCacheEccEnv(native_dut)
    await instance.start()
    try:
        snap = await instance.tag_cycle(TAGS, TAG_MASKS, enable=1)
        instance.checker.check_tags(xor_tags(TAGS, TAG_MASKS), snap.corrected_tags)
        instance.finish()
    finally:
        await instance.close()
    assert instance._started is False

    second = DCacheEccEnv(native_dut)
    with pytest.raises(RuntimeError, match="expected-body-failure"):
        async with second:
            raise RuntimeError("expected-body-failure")
    assert second._started is False
