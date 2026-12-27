"""Exercise the specified two-rise API sequence on the native Slice 3 leaf."""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice3_pipeline.checker import IncompleteObservation
from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import (
    ACK_LIVE,
    REQ_BROADCAST,
    RETURN_EMPTY,
    RETURN_HOLD,
    RETURN_PHASE,
    SEL_HIT,
    Phase,
)
from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import RESET_COMMANDS
from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import Command, Feedback, input_levels


# Fixed vectors from the verification specification's minimal API sequence.
_A_WORD = (1 << 147) + (1 << 136) + 0x25
_U0 = (1 << 147) + (1 << 142) + 0x15
_U1 = (1 << 136) + 0x2A
_COMMAND = Command(
    array=0x50,
    all=0,
    req=1,
    writeen=0,
    be=0xA5,
    addr=0x1555,
    indata=_A_WORD,
    readen=1,
    addr_rd=0x0AAA,
)
_LANE0 = Command(
    array=0x50,
    all=0,
    req=1,
    writeen=0,
    be=0xA5,
    addr=0x155,
    indata=_A_WORD,
    readen=1,
    addr_rd=0x2AA,
)
_LANE1 = replace(Command.idle(), req=1, be=1, indata=(1 << 136) + 0x25)
_FEEDBACK = Feedback(ack0=0, ack1=0, word0=_U0, word1=_U1)
_ACK0_HIGH = replace(_FEEDBACK, ack0=1)


async def _sample_two_rises(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, *, second_read_word):
    before_first = l2_slice3_pipeline_model_answer(
        RESET_COMMANDS.source,
        command=_COMMAND,
        feedback=_FEEDBACK,
        phase=Phase.BEFORE_EDGE,
        lane0=Command.idle(),
        lane1=Command.idle(),
        ack=0,
    )
    after_first = l2_slice3_pipeline_model_answer(
        f"{SEL_HIT}, {REQ_BROADCAST}, {RETURN_EMPTY}: sample A from empty selection",
        command=_COMMAND,
        feedback=_FEEDBACK,
        phase=Phase.AFTER_EDGE,
        lane0=_LANE0,
        lane1=_LANE1,
        ack=0,
        read_word=0,
    )
    between = l2_slice3_pipeline_model_answer(
        f"{ACK_LIVE}, {RETURN_HOLD}: only ACK0 changes",
        command=_COMMAND,
        feedback=_ACK0_HIGH,
        phase=Phase.BETWEEN_EDGES,
        lane0=_LANE0,
        lane1=_LANE1,
        ack=1,
        read_word=0,
    )
    before_second = replace(between, phase=Phase.BEFORE_EDGE)
    after_second = l2_slice3_pipeline_model_answer(
        f"{RETURN_PHASE}, {RETURN_HOLD}: first capture from established lane 0",
        command=_COMMAND,
        feedback=_ACK0_HIGH,
        phase=Phase.AFTER_EDGE,
        lane0=_LANE0,
        lane1=_LANE1,
        ack=1,
        read_word=second_read_word,
    )

    reset = await l2_slice3_pipeline_env.reset(uid="reset")
    first = await l2_slice3_pipeline_env.edge(
        uid="select",
        command=_COMMAND,
        feedback=_FEEDBACK,
        before=before_first,
        after=after_first,
        after_checkpoints=(SEL_HIT, REQ_BROADCAST, RETURN_EMPTY),
    )
    ack = await l2_slice3_pipeline_env.drive(
        uid="ack0",
        feedback=_ACK0_HIGH,
        expected=between,
        checkpoints=(ACK_LIVE, RETURN_HOLD),
    )
    second = await l2_slice3_pipeline_env.edge(
        uid="read",
        before=before_second,
        after=after_second,
        after_checkpoints=(RETURN_PHASE, RETURN_HOLD),
    )
    return (
        (reset, first.before, first.after, ack, second.before, second.after),
        (before_first, after_first, between, before_second, after_second),
    )


@pytest.mark.api
@pytest.mark.scenario(
    "S-L2S3-SEL-HIT",
    "S-L2S3-REQ-BROADCAST",
    "S-L2S3-ACK-LIVE",
    "S-L2S3-RETURN-EMPTY",
    "S-L2S3-RETURN-PHASE",
    "S-L2S3-RETURN-HOLD",
)
async def test_two_rise_leaf_sequence(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Observe leaf command capture and the first stable ACK and read samples."""
    delivered, answers = await _sample_two_rises(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, second_read_word=_U0
    )
    records = l2_slice3_pipeline_env.records
    expected_uids = (
        "reset/before",
        "reset/assert",
        "reset/release",
        "select/before",
        "select/after",
        "ack0",
        "read/before",
        "read/after",
    )
    low = Phase.BETWEEN_EDGES
    before, after = Phase.BEFORE_EDGE, Phase.AFTER_EDGE
    phases_and_rises = (
        (low, 0),
        (low, 0),
        (low, 0),
        (before, 0),
        (after, 1),
        (low, 1),
        (before, 1),
        (after, 2),
    )
    assert tuple(record.uid for record in records) == expected_uids
    assert tuple(record.evidence for record in records[2:]) == delivered

    idle_command, idle_feedback = Command.idle(), Feedback.idle()
    reset_matches = (
        input_levels(idle_command, idle_feedback, 0),
        {
            **input_levels(idle_command, idle_feedback, 1),
            **RESET_COMMANDS.output_fields(),
        },
        {
            **input_levels(idle_command, idle_feedback, 0),
            **RESET_COMMANDS.output_fields(),
        },
    )
    matches = reset_matches + tuple(
        {**answer.input_fields, **answer.output_fields()} for answer in answers
    )
    for ordinal, (record, (phase, rises), fields) in enumerate(
        zip(records, phases_and_rises, matches, strict=True)
    ):
        assert record.state == "completed", record.uid
        assert (record.phase, record.rises) == (phase, rises), record.uid
        sample = record.evidence.snapshot
        assert (sample.phase, sample.rises, sample.ordinal) == (
            phase,
            rises,
            ordinal,
        ), record.uid
        assert record.evidence.matched_fields == {
            **fields,
            "clock": int(phase is Phase.AFTER_EDGE),
        }, record.uid

    l2_slice3_pipeline_env.finish()
    assert l2_slice3_pipeline_env.records == records

    # Retain the stable low-phase ACK sample even when the FST only dumps ticks.
    for record in records[4:]:
        actual = record.evidence.matched_fields
        print(
            f"{record.uid} {record.phase.value} rise={record.rises}: "
            f"clock={actual['clock']} child_ack="
            f"{actual['toNextPipeline_0_ack']}{actual['toNextPipeline_1_ack']} "
            f"mbist_ack={actual['mbist_ack']} "
            f"mbist_outdata=0x{actual['mbist_outdata']:037x}"
        )


@pytest.mark.selftest
async def test_second_rise_rejects_other_lane_word(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Replacing only the final expected word leaves that UID unsettled."""
    with pytest.raises(
        AssertionError,
        match=r"(?s)read/after after_edge rise=2.*mbist_outdata",
    ) as mismatch:
        await _sample_two_rises(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, second_read_word=_U1)
    print(mismatch.value)

    *completed, failed = l2_slice3_pipeline_env.records
    assert len(completed) == 7
    assert all(record.state == "completed" for record in completed)
    assert failed.uid == "read/after"
    assert failed.state == "failed"
    assert failed.snapshot.pins["mbist_outdata"] == _U0
    assert failed.evidence is None
    with pytest.raises(
        IncompleteObservation,
        match=r"read/after \(after_edge, rise=2, failed\)",
    ):
        l2_slice3_pipeline_env.finish()
