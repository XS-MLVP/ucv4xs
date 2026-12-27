"""Admission and phase controls for the public Slice 3 transaction API."""

from dataclasses import asdict, replace
from types import MappingProxyType

import pytest

from suites.soc.mbist.testbenches.l2_slice3_pipeline.checker import IncompleteObservation
from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase
from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import RESET_COMMANDS
from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import Command, Feedback


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

COMMAND_WIDTHS = {
    "array": 7, "all": 1, "req": 1, "writeen": 1, "be": 8,
    "addr": 13, "indata": 148, "readen": 1, "addr_rd": 13,
}
FEEDBACK_WIDTHS = {"ack0": 1, "ack1": 1, "word0": 148, "word1": 137}


@pytest.mark.parametrize(
    ("vector", "widths"),
    [(Command, COMMAND_WIDTHS), (Feedback, FEEDBACK_WIDTHS)],
)
def test_complete_vector_admission(vector, widths):
    idle = dict.fromkeys(widths, 0)
    assert asdict(vector.idle()) == idle
    maximum = {field: (1 << width) - 1 for field, width in widths.items()}
    assert asdict(vector(**maximum)) == maximum
    assert asdict(vector.from_mapping(MappingProxyType(maximum))) == maximum

    for field, width in widths.items():
        missing = {key: value for key, value in idle.items() if key != field}
        with pytest.raises(TypeError, match=field):
            vector(**missing)
        with pytest.raises(ValueError, match=rf"missing=.*{field}"):
            vector.from_mapping(missing)

        for value in (-1, 1 << width, True, "1", None):
            invalid = {**idle, field: value}
            with pytest.raises(ValueError, match=rf"^{field}:"):
                vector(**invalid)
            with pytest.raises(ValueError, match=rf"^{field}:"):
                vector.from_mapping(invalid)

    with pytest.raises(TypeError, match="phase"):
        vector(**idle, phase=Phase.AFTER_EDGE)
    with pytest.raises(ValueError, match="unknown=.*phase"):
        vector.from_mapping({**idle, "phase": Phase.AFTER_EDGE, 1: 0})
    with pytest.raises(TypeError, match="complete mapping"):
        vector.from_mapping(list(idle.items()))


@pytest.mark.parametrize("operation", ["drive", "edge"])
async def test_invalid_public_input_has_no_side_effect(
    l2_slice3_pipeline_env, monkeypatch, operation
):
    await l2_slice3_pipeline_env.reset()
    records = l2_slice3_pipeline_env.records
    send = l2_slice3_pipeline_env._driver.send
    driven = []

    async def record_drive(vector):
        driven.append(vector)
        return await send(vector)

    monkeypatch.setattr(l2_slice3_pipeline_env._driver, "send", record_drive)
    command = asdict(replace(Command.idle(), req=1))
    bad_command = {**command, "indata": 1 << 148}
    feedback = asdict(replace(Feedback.idle(), ack0=1, word1=1 << 136))
    apply = getattr(l2_slice3_pipeline_env, operation)
    cases = [
        ({"command": {"req": 1}}, ValueError, "missing="),
        ({"command": bad_command}, ValueError, "indata"),
        ({"command": {**command, "readen": True}}, ValueError, "readen"),
        ({"command": {**command, "address": 0}}, ValueError, "unknown=.*address"),
        (
            {"command": command, "feedback": [1, 0, 0, 0]},
            TypeError,
            "Feedback",
        ),
        ({"command": command, "feedback": {"ack0": 1}}, ValueError, "word0"),
        ({"feedback": {**feedback, "word1": 1 << 137}}, ValueError, "word1"),
        (
            {"feedback": {**feedback, "phase": "after_edge"}},
            ValueError,
            "phase",
        ),
        (
            {"command": command, "feedback": feedback, "reset": 2},
            ValueError,
            "reset",
        ),
        ({"reset": True}, ValueError, "reset"),
        ({"phase": Phase.AFTER_EDGE}, TypeError, "phase"),
    ]
    for kwargs, error, match in cases:
        with pytest.raises(error, match=match):
            await apply(uid="retry", **kwargs)
    assert not driven
    assert l2_slice3_pipeline_env.records == records

    sample = await l2_slice3_pipeline_env.drive(expected=RESET_COMMANDS, uid="retained")
    assert sample.snapshot.rises == 0
    assert sample.matched_fields["mbist_req"] == 0
    assert sample.matched_fields["toNextPipeline_0_ack"] == 0
    assert sample.matched_fields["reset"] == 0

    if operation == "edge":
        edge = await apply(
            command=command,
            feedback=feedback,
            uid="retry",
            before=RESET_COMMANDS,
        )
        before, after = edge.before, edge.after
        assert after.snapshot.phase is Phase.AFTER_EDGE
        assert after.snapshot.rises == 1
        assert after.matched_fields["mbist_req"] == 1
    else:
        before = await apply(
            command=command,
            feedback=feedback,
            uid="retry",
            expected=RESET_COMMANDS,
        )
        assert before.snapshot.phase is Phase.BETWEEN_EDGES
    assert before.snapshot.rises == 0
    assert before.matched_fields["mbist_req"] == 1
    assert before.matched_fields["toNextPipeline_1_outdata"] == 1 << 136
    assert len(driven) == 2
    l2_slice3_pipeline_env.finish()


async def test_duplicate_after_uid_does_not_offer_before_or_change_levels(
    l2_slice3_pipeline_env,
):
    await l2_slice3_pipeline_env.reset()
    await l2_slice3_pipeline_env.drive(uid="pair/after", expected=RESET_COMMANDS)
    records = l2_slice3_pipeline_env.records

    with pytest.raises(
        ValueError, match="Duplicate observation UID 'pair/after'"
    ):
        await l2_slice3_pipeline_env.edge(uid="pair", command=replace(Command.idle(), req=1))

    assert l2_slice3_pipeline_env.records == records
    sample = await l2_slice3_pipeline_env.drive(expected=RESET_COMMANDS)
    assert sample.snapshot.rises == 0
    assert sample.matched_fields["mbist_req"] == 0
    l2_slice3_pipeline_env.finish()


async def test_wrong_capture_phase_leaves_edge_unsettled(l2_slice3_pipeline_env, monkeypatch):
    await l2_slice3_pipeline_env.reset()
    capture = l2_slice3_pipeline_env._monitor.capture

    def wrong_after_phase(phase):
        snapshot = capture(phase)
        if phase is Phase.AFTER_EDGE:
            return replace(snapshot, phase=Phase.BETWEEN_EDGES)
        return snapshot

    monkeypatch.setattr(l2_slice3_pipeline_env._monitor, "capture", wrong_after_phase)
    with pytest.raises(
        AssertionError,
        match="expected after_edge/1, observed between_edges/1",
    ):
        await l2_slice3_pipeline_env.edge(
            uid="wrong-phase",
            before=RESET_COMMANDS,
            after=RESET_COMMANDS,
        )

    before, after = l2_slice3_pipeline_env.records[-2:]
    assert before.state == "completed"
    assert after.state == "failed"
    assert after.evidence is None
    with pytest.raises(IncompleteObservation, match=r"wrong-phase/after .*failed"):
        l2_slice3_pipeline_env.finish()
