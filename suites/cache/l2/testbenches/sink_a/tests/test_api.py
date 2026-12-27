"""Native API checks for empty windows and single-ingress prefetch structure."""

from dataclasses import asdict

import pytest

from suites.cache.l2.testbenches.sink_a.transactions import APayload, Offer, PrefetchPayload, TaskPayload, Window


P = Offer("prefetch-p", PrefetchPayload(
    tag=0x9831223B, set=0x29F, vaddr=0x123456789AB,
    needT=1, source=0x17, pfSource=9, cdpPfDepth=3,
))
Q = Offer("prefetch-q", PrefetchPayload(
    tag=0x04D15A26, set=0x1D3, vaddr=0xAB123450067,
    needT=0, source=0xC2, pfSource=7, cdpPfDepth=0,
))
# Fixed answers from the design specification's prefetch mapping column.
# These bit patterns qualify for the two-state leaf comparison only.
P_TASK = TaskPayload(
    set=0x3A7, tag=0x260C488E, off=0, alias=0, vaddr=0x123456789AB,
    isKeyword=0, opcode=5, param=1, size=6, sourceId=0x17, corrupt=0,
    fromL2pft=1, needHint=0, cdpPfDepth=3, reqSource=9,
)
Q_TASK = TaskPayload(
    set=0x274, tag=0x01345689, off=0, alias=0, vaddr=0xAB123450067,
    isKeyword=0, opcode=5, param=0, size=6, sourceId=0xC2, corrupt=0,
    fromL2pft=0, needHint=0, cdpPfDepth=0, reqSource=7,
)

A0 = Offer("a-keyword-0", APayload(
    opcode=4, param=0, size=6, source=0x90, address=0x80000000,
    user_reqSource=1, user_alias=0, user_vaddr=0,
    user_needHint=0, echo_isKeyword=0, corrupt=0,
))
A0_TASK = TaskPayload(
    set=0, tag=0x2000, off=0, alias=0, vaddr=0, isKeyword=0,
    opcode=4, param=0, size=6, sourceId=0x90, corrupt=0,
    fromL2pft=0, needHint=0, cdpPfDepth=0, reqSource=1,
)
A1 = Offer("a-keyword-1", APayload(
    opcode=4, param=2, size=5, source=0x91, address=0x80000100,
    user_reqSource=0x1F, user_alias=2, user_vaddr=0x123456789AB,
    user_needHint=1, echo_isKeyword=1, corrupt=1,
))
A1_TASK = TaskPayload(
    set=1, tag=0x2000, off=0, alias=2, vaddr=0x123456789AB, isKeyword=1,
    opcode=4, param=2, size=5, sourceId=0x91, corrupt=1,
    fromL2pft=0, needHint=1, cdpPfDepth=0, reqSource=0x1F,
)


def _assert_empty_windows(samples, ready_history):
    for sample, ready in zip(samples, ready_history, strict=True):
        assert sample.task.ready == ready
        assert (sample.a.valid, sample.prefetch.valid, sample.task.valid) == (False, False, False)
        # Empty input history requires zero transfers, regardless of ready.
        assert sample.handshakes == (False, False, False)


def _assert_prefetch_window(sample, offer, expected_task, *, ready):
    assert (sample.a.valid, sample.prefetch.valid, sample.task.valid) == (False, True, True)
    assert (sample.a.ready, sample.prefetch.ready, sample.task.ready) == (ready, ready, ready)
    assert sample.prefetch.payload == offer.payload, offer.uid
    assert sample.task.payload.signature == expected_task.signature, offer.uid
    assert sample.task.payload == expected_task, offer.uid
    assert sample.handshakes == (False, ready, ready), offer.uid


def _assert_a_window(sample, offer, expected_task, *, ready):
    assert (sample.a.valid, sample.prefetch.valid, sample.task.valid) == (True, False, True)
    assert (sample.a.ready, sample.prefetch.ready, sample.task.ready) == (ready, 0, ready)
    assert sample.a.payload == offer.payload, offer.uid
    assert sample.task.payload.signature == expected_task.signature, offer.uid
    assert sample.task.payload == expected_task, offer.uid
    assert sample.handshakes == (ready, False, ready), offer.uid


@pytest.mark.api
@pytest.mark.scenario("SC-COMB-EMPTY-WINDOW")
async def test_empty_windows_have_zero_transfers(sink_a_env):
    samples = await sink_a_env.run((Window(task_ready=False), Window(task_ready=True)))

    assert tuple(sample.number for sample in samples) == (1, 2)
    _assert_empty_windows(samples, (False, True))


@pytest.mark.api
@pytest.mark.scenario("SC-COMB-WAIT-HISTORY", "SC-PF-TASK-MAP")
@pytest.mark.parametrize("after_candidate", [False, True], ids=["fresh", "after-distinct-candidate"])
async def test_prefetch_wait_then_same_window_delivery(sink_a_env, after_candidate):
    prefix = (Window(prefetch=Q, task_ready=True),) if after_candidate else ()
    samples = await sink_a_env.run(prefix + (
        Window(prefetch=P, task_ready=False),
        Window(prefetch=P, task_ready=True),
        Window(task_ready=True),
        Window(task_ready=False),
    ))

    assert tuple(sample.number for sample in samples) == tuple(range(1, len(prefix) + 5))
    if after_candidate:
        _assert_prefetch_window(samples[0], Q, Q_TASK, ready=True)

    first_candidate, delivery, *tail = samples[len(prefix):]
    _assert_prefetch_window(first_candidate, P, P_TASK, ready=False)
    _assert_prefetch_window(delivery, P, P_TASK, ready=True)
    _assert_empty_windows(tail, (True, False))


@pytest.mark.api
@pytest.mark.scenario("SC-A-ACCEPT-HISTORY", "SC-A-TASK-MAP")
@pytest.mark.parametrize(
    "offer,expected_task",
    [(A0, A0_TASK), (A1, A1_TASK)],
    ids=["isKeyword-0", "isKeyword-1"],
)
async def test_a_wait_then_same_window_delivery(sink_a_env, offer, expected_task):
    samples = await sink_a_env.run((
        Window(a=offer, task_ready=False),
        Window(a=offer, task_ready=True),
        Window(task_ready=True),
        Window(),
    ))

    assert tuple(sample.number for sample in samples) == (1, 2, 3, 4)
    candidate, delivery, *tail = samples
    _assert_a_window(candidate, offer, expected_task, ready=False)
    _assert_a_window(delivery, offer, expected_task, ready=True)
    _assert_empty_windows(tail, (True, False))


@pytest.mark.api
@pytest.mark.scenario("SC-ARB-CONTROL-8GRID", "SC-A-ACCEPT-HISTORY", "SC-A-TASK-MAP")
async def test_dual_valid_accepts_only_a_and_returns_first_a_response(sink_a_env):
    samples = await sink_a_env.run((
        Window(a=A1, prefetch=P, task_ready=True),
        Window(prefetch=P, task_ready=True),
        Window(task_ready=True),
        Window(),
    ))

    first, second, *tail = samples
    assert (first.a.valid, first.prefetch.valid, first.task.valid) == (True, True, True)
    assert (first.a.ready, first.prefetch.ready, first.task.ready) == (True, False, True)
    assert first.prefetch.payload == P.payload
    assert first.task.payload == A1_TASK
    assert first.handshakes == (True, False, True)
    _assert_prefetch_window(second, P, P_TASK, ready=True)
    _assert_empty_windows(tail, (True, False))


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    "payload_type,payload,required,overflow_value",
    [
        (APayload, APayload(
            opcode=0, param=0, size=0, source=0, address=0,
            user_reqSource=0, user_alias=0, user_vaddr=0,
            user_needHint=0, echo_isKeyword=0, corrupt=0,
        ), "opcode", 1 << 4),
        (PrefetchPayload, P.payload, "tag", 1 << 32),
        (TaskPayload, P_TASK, "set", 1 << 10),
    ],
    ids=["a", "prefetch", "task"],
)
def test_payload_api_rejects_missing_unknown_and_out_of_domain_fields(
    payload_type, payload, required, overflow_value,
):
    fields = asdict(payload)
    missing = dict(fields)
    missing.pop(required)
    with pytest.raises(TypeError, match=rf"missing.*required.*{required}"):
        payload_type(**missing)

    with pytest.raises(TypeError, match="unexpected keyword argument 'unknown'"):
        payload_type(**fields, unknown=0)

    with pytest.raises(ValueError, match=rf"{payload_type.__name__}\.{required}=.*does not fit"):
        payload_type(**{**fields, required: overflow_value})

    with pytest.raises(TypeError, match=rf"{payload_type.__name__}\.{required} must be an int"):
        payload_type(**{**fields, required: True})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_api_rejects_bad_offer_and_window_fields():
    with pytest.raises(TypeError, match="unexpected keyword argument 'unknown'"):
        Offer("offer", P.payload, unknown=True)
    with pytest.raises(TypeError, match="missing.*required.*payload"):
        Offer(uid="offer")
    with pytest.raises(ValueError, match="offer UID must be a nonempty string"):
        Offer(" ", P.payload)
    with pytest.raises(TypeError, match=r"A requires Offer\[APayload\]"):
        Window(a=P)
    with pytest.raises(TypeError, match="task_ready must be bool"):
        Window(task_ready=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_run_rejects_history_without_explicit_terminal_empty_window(sink_a_env):
    with pytest.raises(ValueError, match="explicit final empty observation window"):
        await sink_a_env.run((Window(prefetch=P, task_ready=True),))
