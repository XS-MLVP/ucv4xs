"""Environment self-checks for the LsqWrapper verification fixture.

These tests validate the plumbing only (binding, clocked sampling, comparison
and coverage hand-off) and are marked ``selftest`` + ``envcheck`` so they do
not count as DUT functional coverage or verified DUT behavior.
"""

from __future__ import annotations

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from ut_project.env import LsqWrapperChecker, PortBindingError


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


_AUX_GROUP_DEF = CoverGroupDef(
    "envcheck_aux",
    (
        CoverPointDef(
            "outcome",
            {"mask_valid0_no_alloc": Bin.values("mask_valid0_no_alloc")},
            description="[ENVCHECK] auxiliary capture=False group for env self-check",
        ),
    ),
)
_AUX_GROUP = _AUX_GROUP_DEF.instantiate("env.envcheck_aux", capture=False)


class _RecordingCoverage:
    """Auxiliary coverage facade recording what the checker hands to sampling."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def sample(self, checkpoint: str, value=None, *, metadata=None, **fields):
        self.calls.append((checkpoint, value, dict(fields), dict(metadata or {})))
        observed = fields.get("enq_gate_outcome", value)
        return _AUX_GROUP.sample({"outcome": observed})


async def test_env_binding_schema_and_ownership_guards(env):
    """Binding covers all real ports, rejects wrong-direction/unknown writes."""
    summary = env.ports.schema_summary()
    assert summary == {
        "channels": 31,
        "input_fields": 611,
        "output_fields": 460,
        "total_ports": 1071,
    }
    assert len(env.ports.drive_fields) == 610  # clock is backend-owned
    # clock is backend-owned: direct drive must fail at the binding boundary.
    with pytest.raises(PortBindingError, match="clock"):
        env.ports.drive_inputs({"clock": 1})
    # driving an output field must fail rather than silently writing/ignoring.
    with pytest.raises(PortBindingError, match="output"):
        env.ports.drive_inputs({"sqEmpty": 1})
    # unknown input field must fail rather than default to zero.
    with pytest.raises(PortBindingError, match="unknown input field"):
        env.ports.drive_inputs({"not_a_real_port": 1})
    # channel-scoped drive rejects a field from another channel.
    with pytest.raises(PortBindingError, match="input channel"):
        env.ports.drive_channel("enq", {"std_storeDataIn_0_valid": 1})


async def test_env_clocked_sampling_and_reset_sequence(env):
    """The fixture advances real clock edges through one Execution and samples."""
    records = await env.reset(assert_cycles=2, release_cycles=1)
    assert len(records) == 3
    assert [record.index for record in records] == [0, 1, 2]
    for record in records:
        env.validate_snapshot_widths(record.pre)
        env.validate_snapshot_widths(record.post)
        assert isinstance(record.pre_tick, int) or record.pre_tick is None
        assert isinstance(record.post_tick, int) or record.post_tick is None
    assert records[0].inputs.get("reset") == 1
    assert records[1].inputs.get("reset") == 1
    assert records[2].inputs.get("reset", 0) == 0

    # Snapshot immutability: a saved pre/post snapshot must not be altered by
    # subsequent cycles/reads of live DUT signals.
    saved_post = records[0].post
    before = saved_post["sqEmpty"].as_int()
    await env.step({"rob_headIsLoad": 1})
    assert saved_post["sqEmpty"].as_int() == before
    assert len(env.history) == 4
    assert env.last_record().index == 3
    assert env.driver.value("rob_headIsLoad") == 1


async def test_env_checker_positive_and_negative_field_controls(env):
    """Same input/compare path: valid sample passes, one-field change fails."""
    matrix_id = "M-ENQ-GATE-MASK-VALID0"
    expected = {"sqEmpty": 1, "sqFull": 0}
    actual_good = {"sqEmpty": 1, "sqFull": 0}
    compared = env.checker.check_fields(matrix_id, expected=expected, actual=actual_good)
    assert compared == expected

    # Single controlled deviation: same total fields, one wrong field.
    actual_bad = dict(actual_good)
    actual_bad["sqFull"] = 1
    with pytest.raises(ScoreboardMismatch, match=matrix_id):
        env.checker.check_fields(matrix_id, expected=expected, actual=actual_bad)

    # Missing field must raise KeyError, not silently fill zero.
    with pytest.raises(KeyError, match="sqFull"):
        env.checker.check_fields(
            matrix_id,
            expected=expected,
            actual={"sqEmpty": 1},
        )

    # Strict integer comparison over a controlled 64-bit payload.
    full = (1 << 64) - 1
    wide_expected = {"uncache_req_bits_data": full}
    env.checker.check_fields(
        matrix_id,
        expected=wide_expected,
        actual={"uncache_req_bits_data": full},
    )
    with pytest.raises(ScoreboardMismatch, match=matrix_id):
        env.checker.check_fields(
            matrix_id,
            expected=wide_expected,
            actual={"uncache_req_bits_data": full ^ (1 << 63)},
        )


async def test_env_checker_width_controls_and_restored_bit(env):
    """Binding widths are sampled dynamically; width/restored-bit errors fail."""
    record = await env.step()
    bound_widths = env.output_widths_snapshot()
    sampled_widths = {
        field: record.post[field].width for field in bound_widths
    }
    env.checker.check_widths(
        "M-ALLOC-STATUS-UNEXPORTED",
        expected_widths=bound_widths,
        actual_widths=sampled_widths,
    )

    # Controlled clipped-width negative: same compare path reports mismatch.
    wide_field = max(bound_widths, key=lambda field: bound_widths[field])
    expected_widths = {wide_field: bound_widths[wide_field]}
    clipped = dict(sampled_widths)
    clipped[wide_field] = bound_widths[wide_field] - 1
    with pytest.raises(ScoreboardMismatch, match="M-ALLOC-STATUS-UNEXPORTED"):
        env.checker.check_widths(
            "M-ALLOC-STATUS-UNEXPORTED",
            expected_widths=expected_widths,
            actual_widths=clipped,
        )

    # Controlled width restoration: full-width value passes, flipping only the
    # top restored bit fails in the very same field compare path.
    width = bound_widths[wide_field]
    full = (1 << width) - 1
    restored_expected = {wide_field: full}
    env.checker.check_fields(
        "M-UC-REQ-LOAD",
        expected=restored_expected,
        actual={wide_field: full},
    )
    with pytest.raises(ScoreboardMismatch, match="M-UC-REQ-LOAD"):
        env.checker.check_fields(
            "M-UC-REQ-LOAD",
            expected=restored_expected,
            actual={wide_field: full ^ (1 << (width - 1))},
        )


async def test_env_coverage_handoff_is_separate_from_value_compare(env):
    """Comparison failure prevents sampling; success samples actual outcome."""
    recorder = _RecordingCoverage()
    checker = LsqWrapperChecker(env.checker.ut_check, coverage=recorder)
    matrix_id = "M-ENQ-GATE-MASK-VALID0"

    with pytest.raises(ScoreboardMismatch, match=matrix_id):
        checker.check_and_sample(
            matrix_id,
            expected={"sqEmpty": 1},
            actual={"sqEmpty": 0},
            checkpoint="CK-ENQ-GATE",
            coverage_fields={"enq_gate_outcome": "mask_valid0_no_alloc"},
            metadata={"phase": "envcheck"},
        )
    assert recorder.calls == []

    checker.check_and_sample(
        matrix_id,
        expected={"sqEmpty": 1},
        actual={"sqEmpty": 1},
        checkpoint="CK-ENQ-GATE",
        coverage_fields={"enq_gate_outcome": "mask_valid0_no_alloc"},
        metadata={"phase": "envcheck"},
    )
    assert len(recorder.calls) == 1
    checkpoint, value, fields, metadata = recorder.calls[0]
    assert checkpoint == "CK-ENQ-GATE"
    assert fields == {"enq_gate_outcome": "mask_valid0_no_alloc"}
    assert metadata == {"phase": "envcheck"}
    # Auxiliary capture=False group records the local hit for self-check use.
    assert _AUX_GROUP.point_coverage("outcome") == 100.0


async def test_env_replay_payload_single_restored_bit_control(env):
    """Replay payload compare rejects a single restored exceptionVec bit error."""
    expected_payload = {
        "replay_0_bits_uop_exceptionVec_23": 1,
        "replay_0_bits_uop_exceptionVec_19": 0,
        "replay_0_bits_uop_exceptionVec_15": 0,
        "replay_0_bits_uop_exceptionVec_7": 1,
        "replay_0_bits_uop_exceptionVec_6": 0,
        "replay_0_bits_uop_robIdx_value": 7,
        "replay_0_bits_replayQueueIdx": 0,
    }
    env.checker.check_fields(
        "M-REPLAY-PAYLOAD-MATCH",
        expected=expected_payload,
        actual=dict(expected_payload),
    )
    for bit in ("uop_exceptionVec_23", "uop_exceptionVec_7"):
        actual = dict(expected_payload)
        actual[f"replay_0_bits_{bit}"] = 0
        with pytest.raises(
            ScoreboardMismatch, match="M-REPLAY-PAYLOAD-MATCH"
        ):
            env.checker.check_fields(
                "M-REPLAY-PAYLOAD-MATCH",
                expected=expected_payload,
                actual=actual,
            )
