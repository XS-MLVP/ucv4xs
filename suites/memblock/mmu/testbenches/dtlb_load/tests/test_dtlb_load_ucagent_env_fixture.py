"""Environment self-checks for TLB_1: positive and negative controls.

These tests exercise the environment interaction, sampling, comparison and
completion chain itself.  They are marked ``selftest`` and ``envcheck`` and do
not count as DUT functional scenario credit or formal coverage hits.
"""

from types import SimpleNamespace

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.mmu.testbenches.dtlb_load.env.ucagent import (
    LANE_RESPONSE_FIELDS,
    OUTPUT_SPEC_WIDTHS,
    expected_response_valid,
)


_ENV_PIPE_COV = CoverGroupDef(
    "env-selftest-pipe",
    (
        CoverPointDef(
            "resp_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-VALID] env selftest resp_valid classification",
        ),
    ),
).instantiate("env-selftest-pipe", capture=False)

_ENV_CMP_COV = CoverGroupDef(
    "env-selftest-compare",
    (
        CoverPointDef(
            "outcome",
            {"match": Bin.values(0), "mismatch": Bin.values(1)},
            description="[CK-VALID] env selftest comparison outcome classification",
        ),
    ),
).instantiate("env-selftest-compare", capture=False)


class _FakeLogic:
    """Controlled LogicValue-like leaf for comparison-path selftests."""

    def __init__(self, value: int, width: int) -> None:
        self._value = value
        self.width = width

    def as_int(self) -> int:
        return self._value


def _controlled_outputs(values=None, widths=None):
    values = values or {}
    widths = widths or {}
    return {
        name: _FakeLogic(values.get(name, 0), widths.get(name, spec))
        for name, spec in OUTPUT_SPEC_WIDTHS.items()
    }


def _lane0_expected(**overrides):
    expected = {field: 0 for field in LANE_RESPONSE_FIELDS[0]}
    expected.update(overrides)
    return expected


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_pipeline_positive_controls(uca_dtlb_load_env):
    """Real DUT: qualification, bundle/late kill, idle settlement and finish."""
    env = uca_dtlb_load_env
    reset = await env.reset()
    assert reset["startup_satisfied"] is True
    assert reset["async_valid"] == [0, 0, 0, 0]
    assert reset["startup_valid"] == []

    # Single lane 0 request accepted -> n+1 resp_valid only on lane 0.
    record = await env.step({
        "io_requestor_0_req_valid": 1,
        "io_requestor_0_req_bits_vaddr": 0x1234,
        "io_requestor_0_req_bits_fullva": 0x1234,
        "io_requestor_0_req_bits_cmd": 0,
    })
    assert record.accepted == (0,)
    env.check_pipeline(record)
    assert record.resp_valid == (0,)
    high_sample = _ENV_PIPE_COV.sample({"resp_valid": 1})
    assert high_sample is not None and high_sample.point_bins

    # Idle cycle: no residual response.
    idle = await env.step()
    env.check_pipeline(idle)
    assert idle.resp_valid == ()
    low_sample = _ENV_PIPE_COV.sample({"resp_valid": 0})
    assert low_sample is not None and low_sample.point_bins

    # Bundle kill cancels the response obligation.
    killed = await env.step({
        "io_requestor_1_req_valid": 1,
        "io_requestor_1_req_bits_kill": 1,
    })
    assert killed.cancelled == (1,)
    env.check_pipeline(killed)
    assert killed.resp_valid == ()

    # Late kill (lanes 0..2) does not cancel an already accepted request.
    late = await env.step({
        "io_requestor_2_req_valid": 1,
        "io_requestor_2_req_kill": 1,
    })
    assert late.late_killed == (2,)
    env.check_pipeline(late)
    assert late.resp_valid == (2,)

    # Multi-lane: lanes 0 and 3 together.
    both = await env.step({
        "io_requestor_0_req_valid": 1,
        "io_requestor_3_req_valid": 1,
    })
    env.check_pipeline(both)
    assert both.resp_valid == (0, 3)

    status = await env.finish(observe_cycles=1)
    assert status["settled"] is True
    report = _ENV_PIPE_COV.report()
    assert isinstance(report, dict) and report


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_model_negative_controls(uca_dtlb_load_env):
    """A wrong qualification model is rejected at the comparison point."""
    env = uca_dtlb_load_env
    await env.reset()

    # Bundle-killed request: correct model expects resp_valid=0.
    killed = await env.step({
        "io_requestor_0_req_valid": 1,
        "io_requestor_0_req_bits_kill": 1,
    })
    env.check_pipeline(killed)
    assert expected_response_valid(killed.inputs, 0) == 0
    assert killed.resp_valid == ()

    # Wrong algorithm ignores bundle kill; same input/observation window must fail.
    wrong_expected = {
        f"lane{lane}_resp_valid": int(
            bool(killed.inputs[f"io_requestor_{lane}_req_valid"])
        )
        for lane in env.LANES
    }
    actual = {
        f"lane{lane}_resp_valid": killed.outputs[
            f"io_requestor_{lane}_resp_valid"
        ].as_int()
        for lane in env.LANES
    }
    with pytest.raises(ScoreboardMismatch, match="ENV-PIPE-QUAL"):
        from toffee import Scoreboard
        Scoreboard("ENV-PIPE-QUAL").check(expected=wrong_expected, actual=actual)

    # Late kill still produces a response; treating it as cancel must fail.
    late = await env.step({
        "io_requestor_0_req_valid": 1,
        "io_requestor_0_req_kill": 1,
    })
    env.check_pipeline(late)
    assert late.resp_valid == (0,)
    wrong_late_expected = {
        f"lane{lane}_resp_valid": 0 for lane in env.LANES
    }
    late_actual = {
        f"lane{lane}_resp_valid": late.outputs[
            f"io_requestor_{lane}_resp_valid"
        ].as_int()
        for lane in env.LANES
    }
    with pytest.raises(ScoreboardMismatch, match="ENV-PIPE-QUAL"):
        from toffee import Scoreboard
        Scoreboard("ENV-PIPE-QUAL").check(
            expected=wrong_late_expected, actual=late_actual
        )
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_compare_lane_positive_negative(uca_dtlb_load_env):
    """Full-field lane comparison accepts a compliant snapshot and rejects one flipped field."""
    env = uca_dtlb_load_env
    expected = _lane0_expected(
        resp_valid=1,
        resp_bits_paddr_0=0x1234_5678_9ABC,
        resp_bits_pbmt_0=1,
    )
    values = {f"io_requestor_0_{k}": v for k, v in expected.items()}
    record = SimpleNamespace(outputs=_controlled_outputs(values), inputs={})
    env.compare_lane(record, 0, expected)
    match_sample = _ENV_CMP_COV.sample({"outcome": 0})
    assert match_sample is not None and match_sample.point_bins

    # Same total payload, one field bit flipped -> mismatch at the target field.
    mutated_values = dict(values)
    mutated_values["io_requestor_0_resp_bits_paddr_0"] ^= 1 << 47
    bad_record = SimpleNamespace(
        outputs=_controlled_outputs(mutated_values), inputs={}
    )
    with pytest.raises(ScoreboardMismatch, match="ENV-LANE"):
        env.compare_lane(bad_record, 0, expected)
    mismatch_sample = _ENV_CMP_COV.sample({"outcome": 1})
    assert mismatch_sample is not None and mismatch_sample.point_bins

    # Missing expected field is an environment error, not a silent pass.
    incomplete = dict(expected)
    incomplete.pop("resp_bits_pbmt_0")
    with pytest.raises(ValueError, match="misses public fields"):
        env.compare_lane(record, 0, incomplete)
    report = _ENV_CMP_COV.report()
    assert isinstance(report, dict) and report


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_width_controls(uca_dtlb_load_env):
    """Spec-width controlled snapshots and restored-bit single-error controls."""
    env = uca_dtlb_load_env
    expected = _lane0_expected(
        resp_valid=1,
        resp_bits_paddr_0=0xFFFF_FFFF_FFFF,
    )
    values = {f"io_requestor_0_{k}": v for k, v in expected.items()}
    full = _controlled_outputs(values)
    assert env.ports.width_mismatches(full) == {}
    env.compare_lane(SimpleNamespace(outputs=full, inputs={}), 0, expected)

    # Flipping only the restored high bit must be detected by the same path.
    flipped = dict(values)
    flipped["io_requestor_0_resp_bits_paddr_0"] ^= 1 << 47
    flip_outputs = _controlled_outputs(flipped)
    with pytest.raises(ScoreboardMismatch, match="ENV-LANE"):
        env.compare_lane(SimpleNamespace(outputs=flip_outputs, inputs={}), 0, expected)

    # A cropped readable width is reported separately (not silently accepted).
    cropped_widths = dict(OUTPUT_SPEC_WIDTHS)
    cropped_widths["io_requestor_0_resp_bits_paddr_0"] = 32
    cropped_values = dict(values)
    cropped_values["io_requestor_0_resp_bits_paddr_0"] = (
        expected["resp_bits_paddr_0"] & 0xFFFF_FFFF
    )
    cropped = _controlled_outputs(cropped_values, widths=cropped_widths)
    mismatches = env.ports.width_mismatches(cropped)
    assert mismatches["io_requestor_0_resp_bits_paddr_0"] == (48, 32)
    # High expected bits nonzero -> value comparison keeps the width failure.
    with pytest.raises(ScoreboardMismatch, match="ENV-LANE"):
        env.compare_lane(SimpleNamespace(outputs=cropped, inputs={}), 0, expected)

    # If expected high bits are zero, readable low bits still compare while the
    # width gap remains separately reported.
    low_expected = _lane0_expected(resp_valid=1, resp_bits_paddr_0=0x1234)
    low_values = {f"io_requestor_0_{k}": v for k, v in low_expected.items()}
    low_cropped = _controlled_outputs(low_values, widths=cropped_widths)
    assert env.ports.width_mismatches(low_cropped)
    env.compare_lane(
        SimpleNamespace(outputs=low_cropped, inputs={}), 0, low_expected
    )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_async_reset_observation(uca_dtlb_load_env):
    """Async reset asserted between edges clears resp_valid before the next edge."""
    env = uca_dtlb_load_env
    await env.reset()
    record = await env.step({"io_requestor_0_req_valid": 1})
    assert record.resp_valid == (0,)

    snapshot = await env.assert_reset_between_edges()
    assert [
        snapshot[f"io_requestor_{lane}_resp_valid"].as_int()
        for lane in env.LANES
    ] == [0, 0, 0, 0]

    await env.release_reset_between_edges()
    idle = await env.step()
    assert idle.resp_valid == ()
    fresh = await env.step({"io_requestor_0_req_valid": 1})
    assert fresh.resp_valid == (0,)
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_finish_negative_control(uca_dtlb_load_env):
    """Completion check passes when settled and fails on an outstanding obligation."""
    env = uca_dtlb_load_env
    await env.reset()
    record = await env.step({"io_requestor_0_req_valid": 1})
    env.check_pipeline(record)
    status = await env.finish(observe_cycles=1)
    assert status["settled"] is True

    # Controlled obligation injection: one accepted-but-not-completed lane.
    env.ledger[1].accepted += 1
    env.ledger[1].outstanding += 1
    with pytest.raises(AssertionError, match="outstanding obligations"):
        await env.finish()

    # Re-establish a clean epoch for fixture teardown.
    await env.reset()
    assert (await env.finish())["settled"] is True
