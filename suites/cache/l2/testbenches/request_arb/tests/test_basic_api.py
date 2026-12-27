"""Real RequestArb API checks for the fixed ordinary MSHR leaf sample."""

import pytest

from suites.cache.l2.testbenches.request_arb.transactions import Feedback, Task


def check_rejected_inputs(request_arb_env, original):
    """Try invalid admissions while the valid MSHR offer owns its source slot."""
    contender = Task.with_fields("rejected", mshrTask=1, mshrId=4, set=3, tag=0x34)
    with pytest.raises(ValueError, match="Unknown source invalid"):
        request_arb_env.offer("invalid", contender)
    with pytest.raises(ValueError, match="UID already presented"):
        request_arb_env.offer("B", original)
    with pytest.raises(ValueError, match="existing offer must be accepted or reset"):
        request_arb_env.offer("M", contender)

    missing_field = dict(contender.fields)
    del missing_field["tag"]
    with pytest.raises(ValueError, match=r"missing=\{'tag'\}"):
        Task(contender.uid, missing_field)
    with pytest.raises(ValueError, match=r"extra=\{'unknown_field'\}"):
        Task(contender.uid, dict(contender.fields, unknown_field=0))
    with pytest.raises(ValueError, match=r"Feedback\.a_set.*exceeds unsigned 10 bits"):
        Feedback(a_set=1024)


@pytest.mark.api
@pytest.mark.scenario("S-MSHR-SLOT", "S-HINT-EVENT", "S-BUFFER-READ")
@pytest.mark.parametrize("try_invalid_inputs", [False, True], ids=["baseline", "after-rejected-inputs"])
async def test_ordinary_mshr_transaction(request_arb_env, request_arb_model, try_invalid_inputs):
    """Compare the first capture and handoff against the original full Task."""
    # Fixed answer from the verification spec's basic transaction API sample.
    # Producer field relationships and parent-level consumption remain OPEN.
    task = Task.with_fields("ordinary-mshr", mshrTask=1, mshrId=3, set=2, tag=0x12)
    request_arb_model.offer("M", task)
    capture_plan = request_arb_model.edge(accepted={"M": task.uid}, directory_fire=False)
    handoff_plan = request_arb_model.edge(emit_mshr=True, directory_fire=False, check_buffers=True)

    request_arb_env.feedback(Feedback())
    request_arb_env.offer("M", task)
    if try_invalid_inputs:
        check_rejected_inputs(request_arb_env, task)

    capture = await request_arb_env.edge(capture_plan)
    assert capture.cycle == 1
    assert capture.uids == {"M": task.uid}
    assert capture.accepted == {"M": task.uid}
    assert capture.response is None
    assert capture.mshr_hint is None
    assert capture.sink_c_hint is None
    assert not capture.directory_fire
    assert capture.refill_id is None
    assert capture.release_id is None

    handoff = await request_arb_env.edge(handoff_plan)
    assert handoff.cycle == 2
    assert handoff.uids == {}
    assert handoff.accepted == {}
    assert handoff.response == task
    assert handoff.mshr_hint == task
    assert handoff.sink_c_hint is None
    assert not handoff.directory_fire
    assert handoff.refill_id is None
    assert handoff.release_id is None

    request_arb_model.finish()
    await request_arb_env.finish(observe_cycles=2)
