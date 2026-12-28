"""Environment self-checks: bindings, snapshots, and checker controls."""

from dataclasses import replace

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.soc.mbist.testbenches.mbist_pipe_frontend.checker import MbistChecker


def _scoreboard_compare(matrix_id, *, expected, actual):
    Scoreboard(f"selftest.{matrix_id}").check(expected=expected, actual=actual)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_reset_snapshot_positive(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    asserted, released = await env.reset()
    metadata = env.width_metadata()

    assert len(metadata["inputs"]) == 56
    assert len(metadata["outputs"]) == 281
    assert metadata["clock"] == {"clock": 1}
    assert metadata["inputs"]["pipeline_0_outdata"] == 138
    assert metadata["inputs"]["pipeline_14_outdata"] == 76
    assert metadata["inputs"]["sram_0_rdata"] == 48
    assert metadata["inputs"]["sram_15_rdata"] == 192
    assert metadata["outputs"]["pipeline_0_array"] == 1
    assert metadata["outputs"]["pipeline_10_be"] == 38
    assert metadata["outputs"]["pipeline_14_be"] == 76
    assert metadata["outputs"]["sram_0_wdata"] == 48
    assert metadata["outputs"]["sram_15_wdata"] == 192

    assert asserted.inputs["reset"] == 1
    assert released.inputs["reset"] == 0
    assert asserted.cycle < released.cycle
    assert released.outputs["mbist_ack"] == 0
    assert released.outputs["pipeline_0_req"] == 0
    assert released.outputs["sram_0_re"] == 0

    checker = MbistChecker(_scoreboard_compare)
    checker.check_reset_control(released)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_single_field_negative(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    _, released = await env.reset()
    checker = MbistChecker(_scoreboard_compare)
    checker.check_reset_control(released)

    wrong_outputs = dict(released.outputs)
    wrong_outputs["pipeline_0_req"] = 1
    wrong_snapshot = replace(released, outputs=wrong_outputs)
    with pytest.raises(ScoreboardMismatch, match="M-RESET-CTRL"):
        checker.check_reset_control(wrong_snapshot)
