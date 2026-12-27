"""Compare real stable windows and replay isolated monitor/checker faults."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.sink_a.checker import SinkACheckError, SinkAChecker
from suites.cache.l2.testbenches.sink_a.coverage import create_formal_group_instances, sample_checked_sequence
from suites.cache.l2.testbenches.sink_a.transactions import APayload, Offer, PrefetchPayload, Window


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]
A = Offer("A", APayload(
    opcode=4, param=1, size=3, source=0xB1, address=0x800001001025,
    user_reqSource=0x12, user_alias=2, user_vaddr=0xBCD12345678,
    user_needHint=1, echo_isKeyword=1, corrupt=1,
))
Y = Offer("Y", replace(A.payload, source=0x4D, user_vaddr=0x9874321))
P = Offer("P", PrefetchPayload(
    tag=0x9831223B, set=0x29F, vaddr=0x123456789AB,
    needT=1, source=0x17, pfSource=9, cdpPfDepth=3,
))
IDLE_READY = Window(task_ready=True)
IDLE_STOP = Window()
PREEMPT = (
    Window(prefetch=P),
    Window(a=A, prefetch=P),
    Window(a=A, prefetch=P, task_ready=True),
    Window(prefetch=P, task_ready=True),
    IDLE_READY,
    IDLE_STOP,
)
NO_PREEMPT = (
    Window(prefetch=P),
    Window(prefetch=P),
    Window(prefetch=P, task_ready=True),
    IDLE_READY,
    IDLE_READY,
    IDLE_STOP,
)


@pytest.mark.parametrize("history,handshakes,task_sources", [
    (PREEMPT, ("000", "000", "101", "011", "000", "000"), (P, A, A, P, None, None)),
    (NO_PREEMPT, ("000", "000", "011", "000", "000", "000"), (P, P, P, None, None, None)),
], ids=["preempt_and_resume", "resume_without_a"])
async def test_prefetch_history_observes_all_channels(sink_a_env, history, handshakes, task_sources):
    samples = await sink_a_env.run(history)
    assert tuple("".join(str(int(bit)) for bit in s.handshakes) for s in samples) == handshakes
    assert tuple(
        sample.task.payload.sourceId if sample.task.valid else None for sample in samples
    ) == tuple(offer.payload.source if offer else None for offer in task_sources)
    assert tuple(
        sample.task.payload.isKeyword if sample.task.valid else None for sample in samples
    ) == tuple(
        (offer.payload.echo_isKeyword if type(offer.payload) is APayload else 0)
        if offer else None
        for offer in task_sources
    )
    assert all(sample.prefetch.payload == P.payload for sample in samples if sample.prefetch.valid)


@pytest.mark.parametrize("next_offer,expected_source", [
    (A, A.payload.source), (None, None), (Y, Y.payload.source),
], ids=["hold", "withdraw", "replace"])
async def test_a_wait_history(sink_a_env, next_offer, expected_source):
    # These bit-level fixtures exercise the checker. This workspace has no
    # independent A protocol document, so they are structural controls only.
    history = (Window(a=A), Window(a=next_offer, task_ready=True), IDLE_READY, IDLE_STOP)
    samples = await sink_a_env.run(history)
    assert not any(samples[0].handshakes)
    delivery = samples[1]
    assert (delivery.task.payload.sourceId if delivery.task.fire else None) == expected_source
    assert delivery.a.fire == delivery.task.fire
    assert not any(fire for sample in samples[2:] for fire in sample.handshakes)


@pytest.mark.parametrize("fault,diagnostic", [
    ("wrong_delivery_uid", "window 3 task delivery identity a/A"),
    ("wrong_task_field", "window 2 task waiting candidate fields a/A"),
    ("wrong_keyword_field", "window 2 task waiting candidate fields a/A"),
    ("wrong_held_input_bit", "window 4 prefetch hold P"),
    ("missing_monitor_window", "window 2 monitor window number"),
    ("extra_tail_delivery", "window 5 leaf control truth cell"),
    ("unfinished_history", "history incomplete: 5 of 6"),
], ids=[
    "wrong_delivery_uid", "wrong_task_field", "isKeyword_mapping",
    "prefetch_102_bit_hold", "missing_monitor_window", "extra_tail_delivery",
    "unfinished_history",
])
async def test_checker_rejects_one_observation_fault(sink_a_env, fault, diagnostic):
    samples = list(await sink_a_env.run(PREEMPT))
    if fault == "wrong_delivery_uid":
        samples[2] = replace(samples[2], task=replace(samples[2].task, payload=samples[0].task.payload))
    elif fault == "wrong_task_field":
        task = samples[1].task
        samples[1] = replace(samples[1], task=replace(task, payload=replace(task.payload, alias=3)))
    elif fault == "wrong_keyword_field":
        task = samples[1].task
        samples[1] = replace(
            samples[1],
            task=replace(task, payload=replace(task.payload, isKeyword=task.payload.isKeyword ^ 1)),
        )
    elif fault == "wrong_held_input_bit":
        prefetch = samples[3].prefetch
        payload = replace(prefetch.payload, set=prefetch.payload.set ^ 1)
        samples[3] = replace(samples[3], prefetch=replace(prefetch, payload=payload))
    elif fault == "missing_monitor_window":
        del samples[1]
    elif fault == "extra_tail_delivery":
        samples[4] = replace(samples[4], task=replace(samples[4].task, valid=True))
    elif fault == "unfinished_history":
        samples.pop()

    checker = SinkAChecker()
    checker.register(PREEMPT)
    with pytest.raises(SinkACheckError, match=diagnostic):
        for sample in samples:
            checker.observe(sample)
        checker.finish()


async def test_local_coverage_uses_each_compared_control_window_once(sink_a_env):
    actual = await sink_a_env.run(PREEMPT)
    checker = SinkAChecker()
    checker.register(PREEMPT)
    for sample in actual:
        checker.observe(sample)
    checked = checker.finish()

    groups = create_formal_group_instances(capture=False)
    sample_checked_sequence(groups, checked)
    arb = _bin_counts(groups["CK-ARBITRATE"], "control_cell")
    assert arb == {"000": 1, "001": 1, "010": 1, "011": 1,
                   "100": 0, "101": 0, "110": 1, "111": 1}
    assert set(_bin_counts(groups["CK-A-ACCEPT"], "sample_class").values()) == {0}
    assert set(_bin_counts(groups["CK-PF-MAP"], "compared_field").values()) == {2}
    expected_handshakes = {
        "zero_handshakes": 4, "matching_single_transfer": 2,
    }
    assert groups["CK-WAIT-EMPTY"] is not groups["CK-COMB"]
    assert _bin_counts(groups["CK-WAIT-EMPTY"], "handshake_result") == expected_handshakes
    assert _bin_counts(groups["CK-COMB"], "handshake_result") == expected_handshakes


def _bin_counts(group, point):
    report = next(item for item in group.report()["points"] if item["name"] == point)
    return report["counts"]
