"""Directed native checks of the SinkC transaction API."""

import pytest

from suites.cache.l2.testbenches.sink_c.env.transactions import CBeat, Offer, Task, TransactionProgress


@pytest.mark.api
@pytest.mark.scenario("S-SC-FORM-HANDOFF", "S-SC-FIELDS-PROJECTION")
async def test_release_one(sink_c_env, record_property):
    """One no-data Release registers and hands off once from the empty leaf."""
    # Stage 9 O1 stimulus from the fixture's quiet reset. A leaf-port
    # candidate only: producer permission and consumer retirement are OPEN.
    uid = "release-one"
    beat = CBeat(opcode=6, param=1, size=6, source=0x2A, address=0x48D5500,
                 data=0, corrupt=0)
    ingress = await sink_c_env.cycle(offer=Offer(uid, beat, last=True), task_ready=False)
    assert ingress.cycle == 1 and ingress.pre.accepts_c
    assert not ingress.pre["io_task_valid"]
    assert ingress.post["io_task_valid"] and not ingress.post.accepts_task
    pending = sink_c_env.progress(uid)
    assert pending.offered == pending.accepted == (1,)
    assert pending.task_accepted is None and not pending.completed

    # No polling: E2- is the first eligible handoff. cycle() checks all 98
    # fields against the accepted reference model; these hand-calculated
    # literals additionally pin the non-sideband fields to the fixed sample.
    handoff = await sink_c_env.cycle(task_ready=True, selected=Task(uid, slot=0, last_beat=beat))
    assert handoff.cycle == 2 and handoff.pre.accepts_task
    assert not handoff.pre.accepts_c
    fixed = dict(channel=4, opcode=6, param=1, size=6, sourceId=0x2A,
                 tag=0x123, set=0x155, off=0, bufIdx=0, wayMask=255,
                 denied=0, corrupt=0)
    assert {field: handoff.pre.task(field) for field in fixed} == fixed

    # Keep the peer ready to detect a duplicate; cycle compares the notice
    # valids as well. No read is due for this task, and no reset clears debt.
    tail = await sink_c_env.cycle(task_ready=True)
    assert tail.cycle == 3 and tail.pre["io_task_ready"] and not tail.pre["io_task_valid"]
    assert not tail.pre.accepts_c
    assert sink_c_env.progress(uid, generation=0) == TransactionProgress(
        generation=0, uid=uid, offered=(1,), accepted=(1,), task_accepted=2,
        probe_notices=(), release_notice=None, refill_notice=None, read_observed=None,
        completed=True, cancelled=False,
    )
    sink_c_env.sample_coverage("S-SC-FORM-HANDOFF", focus=1, follow=2)
    sink_c_env.sample_coverage("S-SC-FIELDS-PROJECTION", focus=2, prior=1, expected_slot=0)
    sink_c_env.finish(observe_cycles=1)
    record_property("api_progress", "offered=1, accepted=1, task=2, completed=true")
    record_property("api_fixed_projection", "channel=4 opcode=6 slot=0 tag=0x123 set=0x155")
