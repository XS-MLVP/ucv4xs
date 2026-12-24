"""Positive and negative self-checks for the WbFuBusyTable environment.

Legal controls drive the real native DUT and settle the completion obligation.
Single-error controls start from a real snapshot and inject exactly one
representative error (out-of-range set, wrong channel identity, reset residual,
or a dropped edge) so the checker must raise at the intended checkpoint while
the self-check itself still passes.
"""

import pytest

from suites.backend.vec_region.testbenches.wb_fu_busy_table.checker import WindowChecker, WindowMismatch, WindowReferenceModel


class _OutOfRangeSetsBit0(WindowReferenceModel):
    """Wrong model: bits 12..15 set bit 0 instead of being accepted with no set."""

    def step(self, *, reset, inputs):
        self.edges += 1
        if reset:
            self.reset()
            return dict(self._window)
        for channel in (3, 4):
            valid, bits = inputs[channel]
            shifted = self._window[channel] >> 1
            if valid:
                shifted |= (1 << bits) if bits < 12 else 1
            self._window[channel] = shifted & 0xFFF
        return dict(self._window)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_multichannel_sequence(wb_fu_busy_table__env):
    """Legal control: both channels, a shift, and idle drain all compare."""
    env = wb_fu_busy_table__env
    await env.reset()
    snapshot = await env.step(ch3=(1, 3), ch4=(1, 7))
    assert snapshot["busy3"] == 0x008
    assert snapshot["busy4"] == 0x080

    snapshot = await env.step(ch3=(1, 1), ch4=(0, 0))
    assert snapshot["busy3"] == 0x006
    assert snapshot["busy4"] == 0x040

    snapshot = await env.idle(2)
    assert snapshot["busy3"] == 0x001
    assert snapshot["busy4"] == 0x010

    result = await env.finish()
    assert result["checked_edges"] == result["captured_edges"]
    assert result["release_pending"] is False


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_detects_out_of_range_set(wb_fu_busy_table__env):
    """Error control: an out-of-range index must not be misread as a bit0 set."""
    env = wb_fu_busy_table__env
    await env.reset()
    snapshot = await env.offer(3, 12)
    assert snapshot["busy3"] == 0x000

    wrong = WindowChecker(model=_OutOfRangeSetsBit0())
    with pytest.raises(WindowMismatch) as caught:
        wrong.check_edge(snapshot)
    error = caught.value
    assert error.channel == 3
    assert error.expected == 0x001
    assert error.actual == 0x000
    assert wrong.first_mismatch is error


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_detects_wrong_channel_identity(wb_fu_busy_table__env):
    """Error control: a value on the wrong channel is attributed to that channel."""
    env = wb_fu_busy_table__env
    await env.reset()
    snapshot = await env.offer(3, 5)
    corrupted = dict(snapshot)
    corrupted["busy4"] = 0x001

    checker = WindowChecker()
    with pytest.raises(WindowMismatch) as caught:
        checker.check_edge(corrupted)
    error = caught.value
    assert error.channel == 4
    assert error.expected == 0x000
    assert error.actual == 0x001


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_detects_reset_residual(wb_fu_busy_table__env):
    """Error control: a residual window at async reset assertion is rejected."""
    env = wb_fu_busy_table__env
    await env.reset()
    snapshot = await env.offer(3, 3)
    residual = dict(snapshot)
    residual["reset"] = 1

    checker = WindowChecker()
    with pytest.raises(WindowMismatch) as caught:
        checker.check_reset_assert(residual)
    error = caught.value
    assert error.expected == 0
    assert error.actual == 0x008
    assert error.reset is True


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_finish_detects_dropped_edge(wb_fu_busy_table__env):
    """Error control: a captured but unchecked edge fails the completion ledger."""
    env = wb_fu_busy_table__env
    await env.reset()

    async def _drop_one_edge():
        await env.driver.send({"ch3": (1, 0), "ch4": (0, 0)})

    await env._run(_drop_one_edge())
    with pytest.raises(AssertionError, match="edge conservation"):
        await env.finish()
