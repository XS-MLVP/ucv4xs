"""Paired positive/negative checks for the ProbeQueue environment."""

import pytest
from toffee import ScoreboardMismatch


def _check_snapshot(ut_check, expected, actual):
    ut_check("M-ACCEPT-IDLE", expected=expected, actual=actual)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_comparison_control(ut_check):
    """Keep the legal snapshot and reject one-field mutations at the same check."""
    expected = (1, 1, 3)
    legal = (1, 1, 3)
    _check_snapshot(ut_check, expected, legal)
    for wrong in ((0, 1, 3), (1, 0, 3), (1, 1, 4)):
        with pytest.raises(ScoreboardMismatch, match="M-ACCEPT-IDLE"):
            _check_snapshot(ut_check, expected, wrong)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_real_probe_accept_and_pipe_req(uca_probe_queue_env):
    """Exercise the real reset, accept, sampling and finish path."""
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        await uca_probe_queue_env.offer_probe(param=2, address=0x1234, data=0x5)
        assert uca_probe_queue_env.accepted_probe_count == 1
        req = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
        assert req.output("pipe_req_valid") == 1
        assert req.output("pipe_req_local_evict") == 0
        assert req.output("pipe_req_probe_param") == 2
        assert req.output("pipe_req_probe_need_data") == 1
        assert req.output("pipe_req_addr") == 0x1234
        await uca_probe_queue_env.finish(observe_cycles=1)
        assert uca_probe_queue_env.last_snapshot.input("reset") == 0
        assert uca_probe_queue_env.last_snapshot.input("pipe_resp_valid") == 0
