"""Real native controls for the transaction, comparison and completion path."""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice3_pipeline.checker import IncompleteObservation
from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase, SEL_HIT as SELECT_HIT
from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import RESET_COMMANDS
from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import Command, Feedback


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

CMD0 = replace(
    Command.idle(), array=0x50, req=1, readen=1, addr=0x21, addr_rd=0x53
)
CMD1 = replace(CMD0, array=0x51)
REQ = replace(Command.idle(), req=1)
WORD0 = (1 << 147) | 0xA53
WORD1 = (1 << 136) | 0xD28
FIRST_SOURCE = "fixed C-L2S3-SEL-HIT and RETURN-EMPTY vectors"


def _first(ack=0, read_word=0, source=FIRST_SOURCE):
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import Expected

    return Expected(source, lane0=CMD0, lane1=REQ, ack=ack, read_word=read_word)


async def test_phases_and_checked_coverage(l2_slice3_pipeline_env, monkeypatch):
    received = []
    sample = l2_slice3_pipeline_env._coverage.sample

    def capture(snapshot, comparisons):
        sample(snapshot, comparisons)
        received.append((snapshot, comparisons))

    monkeypatch.setattr(l2_slice3_pipeline_env._coverage, "sample", capture)
    start = await l2_slice3_pipeline_env.reset()
    assert start.snapshot.rises == 0
    assert "mbist_outdata" not in start.matched_fields

    first = await l2_slice3_pipeline_env.edge(
        command=CMD0,
        before=RESET_COMMANDS,
        after=_first(),
        uid="select-0",
        after_checkpoints=(SELECT_HIT,),
    )
    assert (first.before.snapshot.phase, first.after.snapshot.phase) == (
        Phase.BEFORE_EDGE,
        Phase.AFTER_EDGE,
    )
    assert (first.before.snapshot.rises, first.after.snapshot.rises) == (0, 1)
    consumed, (coverage_comparison,) = received[-1]
    assert consumed is first.after.snapshot
    assert coverage_comparison.current is first.after
    assert coverage_comparison.previous is first.before

    from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import Expected

    live = Expected(
        "C-L2S3-ACK-LIVE, single feedback change",
        lane0=CMD0,
        lane1=REQ,
        ack=1,
        read_word=0,
    )
    feedback = Feedback(ack0=1, ack1=0, word0=WORD0, word1=WORD1)
    interval = await l2_slice3_pipeline_env.drive(
        feedback=feedback, expected=live, uid="live-ack"
    )
    assert interval.snapshot.phase == Phase.BETWEEN_EDGES
    assert interval.snapshot.rises == first.after.snapshot.rises
    assert first.after.snapshot.pins["mbist_ack"] == 0

    second = Expected(
        "C-L2S3-RETURN-PHASE, fixed old lane 0 word during switch",
        lane0=REQ,
        lane1=CMD1,
        ack=1,
        read_word=WORD0,
    )
    switched = await l2_slice3_pipeline_env.edge(
        command=CMD1, before=live, after=second, uid="select-1"
    )
    assert switched.after.snapshot.rises == 2

    reset_live = replace(
        RESET_COMMANDS,
        read_word=WORD0,
        source="C-L2S3-RESET-RETURN, known word stays during async reset",
    )
    asserted = await l2_slice3_pipeline_env.drive(
        reset=1, expected=reset_live, uid="assert-live"
    )
    released = await l2_slice3_pipeline_env.drive(
        reset=0, expected=reset_live, uid="release-live"
    )
    assert asserted.snapshot.rises == released.snapshot.rises == 2
    assert [snap.ordinal for snap, _ in received] == list(range(len(received)))
    with pytest.raises(TypeError):
        switched.after.snapshot.pins["mbist_outdata"] = 0
    l2_slice3_pipeline_env.finish()
    assert all(record.state == "completed" for record in l2_slice3_pipeline_env.records)
    print(
        "Checked low, rising, combinational ACK, old-lane return, and async "
        f"reset. Completed {len(l2_slice3_pipeline_env.records)} observations in two rising edges."
    )
    report = l2_slice3_pipeline_env._coverage.groups["G-L2S3-SELECT"].report()
    counts = {point["name"]: point["counts"] for point in report["points"]}
    assert report["samples"] == 1
    assert counts["hit_id"]["id_50"] == sum(counts["hit_id"].values()) == 1
    assert counts["hit_phase"] == {
        "captured": 1,
        "input_changed_before_edge": 0,
    }
    print("Isolated coverage: select id_50=1, captured=1")


async def test_wrong_expected_stops_before_coverage(l2_slice3_pipeline_env, monkeypatch):
    await l2_slice3_pipeline_env.reset()
    visited = []
    sample = l2_slice3_pipeline_env._coverage.sample

    def capture(snapshot, comparisons):
        sample(snapshot, comparisons)
        visited.append(snapshot)

    monkeypatch.setattr(l2_slice3_pipeline_env._coverage, "sample", capture)
    wrong = replace(
        _first(),
        read_word=1,
        source="facility injection: wrong read word",
    )
    with pytest.raises(
        AssertionError,
        match=r"(?s)wrong/after.*after_edge.*mbist_outdata: expected 1, actual 0",
    ) as failure:
        await l2_slice3_pipeline_env.edge(
            command=CMD0,
            before=RESET_COMMANDS,
            after=wrong,
            uid="wrong",
            after_checkpoints=(SELECT_HIT,),
        )
    assert len(visited) == 1
    assert visited[0].phase == Phase.BEFORE_EDGE
    record = l2_slice3_pipeline_env.records[-1]
    assert record.uid == "wrong/after" and record.state == "failed"
    assert record.snapshot.rises == 1 and record.evidence is None
    with pytest.raises(IncompleteObservation, match=r"wrong/after .*failed"):
        l2_slice3_pipeline_env.finish()
    print(failure.value)


async def test_missing_after_delivery_is_unsettled(l2_slice3_pipeline_env, monkeypatch):
    await l2_slice3_pipeline_env.reset()
    capture_next_rise = l2_slice3_pipeline_env._monitor.capture_next_rise

    async def drop_after_delivery():
        await capture_next_rise()
        raise TimeoutError("injected missing after-edge delivery")

    monkeypatch.setattr(
        l2_slice3_pipeline_env._monitor, "capture_next_rise", drop_after_delivery
    )
    with pytest.raises(TimeoutError, match="missing after-edge delivery"):
        await l2_slice3_pipeline_env.edge(
            command=CMD0,
            before=RESET_COMMANDS,
            after=_first(),
            uid="drop",
        )
    before, after = l2_slice3_pipeline_env.records[-2:]
    assert before.state == "completed" and before.snapshot.rises == 0
    assert after.state == "offered" and after.snapshot is None
    with pytest.raises(
        IncompleteObservation,
        match=r"drop/after .*after_edge, rise=1, offered",
    ) as failure:
        l2_slice3_pipeline_env.finish()
    assert l2_slice3_pipeline_env._monitor.rises == 1
    print(failure.value)


async def test_finish_requires_observed_output(l2_slice3_pipeline_env):
    with pytest.raises(IncompleteObservation, match="No observation was offered"):
        l2_slice3_pipeline_env.finish()
    await l2_slice3_pipeline_env.drive(uid="input-only")
    with pytest.raises(
        IncompleteObservation, match="No output comparison was performed"
    ):
        l2_slice3_pipeline_env.finish()
    await l2_slice3_pipeline_env.reset()
    l2_slice3_pipeline_env.finish()
