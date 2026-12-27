"""Self-check the independent input-side model and its checker controls."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.grant_buffer.checker import GrantBufferChecker
from suites.cache.l2.testbenches.grant_buffer.transactions import (
    SLOT_COUNT, Address, CycleIntent, DFields, GrantAck, MainPipeTask, Observation,
    Opcode, ResponseFields, SlotState,
)

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


def _grant(uid=11):
    return MainPipeTask(
        uid=uid,
        address=Address(3, 0x51),
        response=ResponseFields(
            Opcode.GRANT, source=0x35, param=0, keyword=False,
        ),
        line=0,
    )


async def _accepted_grant(grant_buffer_env, model):
    task = _grant()
    planned = model.plan(task)
    assert planned.beats[0].opcode == int(Opcode.GRANT)
    assert planned.beats[0].source == task.response.source

    ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
    assert ingress.ingress_accepted and ingress.ingress_uid == task.uid
    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first.d_fire
    assert first.d_uid == task.uid
    assert first.d == planned.beats[0]
    return task, first


async def test_input_model_first_d_and_measured_sink_grant_ack(grant_buffer_env, grant_buffer_independent_model):
    """Derive D from input intent and route later E from the accepted full sink."""
    task, first = await _accepted_grant(grant_buffer_env, grant_buffer_independent_model)
    ack = grant_buffer_env.grant_ack(task.uid)
    assert ack.token.sink == first.d.sink
    assert ack.token.cycle == first.cycle

    accepted = await grant_buffer_env.cycle(CycleIntent(ack=ack))
    assert accepted.e_fire
    assert accepted.e_sink == first.d.sink
    assert accepted.ack_uid == task.uid
    await grant_buffer_env.finish()


async def test_modelcheck_rejects_e_without_prior_accepted_d(grant_buffer_env):
    task = _grant()
    await grant_buffer_env.cycle(CycleIntent(task=task))
    with pytest.raises(ValueError, match="no eligible first accepted D grant"):
        grant_buffer_env.grant_ack(task.uid)
    await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    ack = grant_buffer_env.grant_ack(task.uid)
    await grant_buffer_env.cycle(CycleIntent(ack=ack))
    await grant_buffer_env.finish()


@pytest.mark.parametrize(
    ("fault", "expected_error"),
    [
        ("wrong_sink", r"^E UID 11 full sink: expected"),
        ("omitted_d", r"^D valid: expected"),
        ("duplicate_d", r"^D valid: expected"),
    ],
)
async def test_modelcheck_distinguishes_response_faults(
    grant_buffer_env, monkeypatch, fault, expected_error,
):
    """Inject one sampled-response fault and require the designated checker point."""
    original = GrantBufferChecker.check_edge
    injected = 0
    prior_d = None

    def check_with_fault(checker, intent, observation, slots_after):
        nonlocal injected, prior_d
        if fault == "omitted_d" and observation.d is not None and observation.d_fire:
            bad = replace(observation, d=None)
        elif fault == "wrong_sink" and observation.e_fire:
            bad = replace(observation, e_sink=observation.e_sink ^ 0x80)
        elif fault == "duplicate_d" and injected == 0 and prior_d is not None and observation.d is None:
            bad = replace(observation, d=prior_d)
        else:
            prior_d = observation.d if observation.d_fire else prior_d
            return original(checker, intent, observation, slots_after)

        with pytest.raises(AssertionError, match=expected_error):
            original(checker, intent, bad, slots_after)
        injected += 1
        result = original(checker, intent, observation, slots_after)
        prior_d = observation.d if observation.d_fire else prior_d
        return result

    monkeypatch.setattr(GrantBufferChecker, "check_edge", check_with_fault)
    task = _grant()
    await grant_buffer_env.cycle(CycleIntent(task=task))
    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    if fault == "wrong_sink":
        ack = grant_buffer_env.grant_ack(task.uid)
        accepted = await grant_buffer_env.cycle(CycleIntent(ack=ack))
        assert accepted.e_fire and accepted.e_sink == first.d.sink
    else:
        if fault == "duplicate_d":
            # The following quiet edge must reject an unsolicited second D beat.
            await grant_buffer_env.cycle()
            ack = grant_buffer_env.grant_ack(task.uid)
            await grant_buffer_env.cycle(CycleIntent(ack=ack))
        else:
            ack = grant_buffer_env.grant_ack(task.uid)
            await grant_buffer_env.cycle(CycleIntent(ack=ack))
    assert injected == 1
    await grant_buffer_env.finish()


async def test_resource_feedback_faults_on_pending_acks(grant_buffer_env, monkeypatch):
    """Replay the two-pending-acks history. Only fault copies of real samples."""
    # Hand-derived pre-edge windows. None marks only the disputed output.
    windows = {
        (15, 15): (False, False, None),
        (16, 16): (None, None, True),
        (15, 16): (None, False, True),
        (14, 16): (None, False, True),
        (14, 15): (False, False, None),
        (14, 14): (False, False, False),
    }
    seen = set()
    original = GrantBufferChecker.check_inputs
    accepted, delivered, returned = [], [], []

    def check_controls(checker, intent, sample):
        original(checker, intent, sample)
        key = len(accepted) - len(delivered), len(accepted) - len(returned)
        if key not in windows or key in seen:
            return
        assert checker.model.occupancies == (*key, 0)
        assert checker.model.resource_feedback(intent.pipes) == windows[key]
        obs = sample.observation
        bits = ((0, "A"), (2, "C"), (3, "MSHR"))
        for (index, name), want in zip(bits, windows[key], strict=True):
            if want is None:
                continue
            assert obs.feedback[index] is want
            changed = list(obs.feedback)
            changed[index] = not want
            wrong = replace(obs, feedback=tuple(changed))
            with pytest.raises(AssertionError, match=rf"^resource {name} cycle {obs.cycle} "):
                original(checker, intent, replace(sample, observation=wrong))
        seen.add(key)

    monkeypatch.setattr(GrantBufferChecker, "check_inputs", check_controls)
    for i in range(16):
        task = MainPipeTask(600 + i, Address(61 + i, 0x123D + i),
                            ResponseFields(Opcode.GRANT, 0x5D + i, 0, False), 0)
        edge = await grant_buffer_env.cycle(CycleIntent(task=task, h_ready=True))
        assert edge.ingress_accepted and edge.ingress_uid == task.uid
        accepted.append(task.uid)

    async def deliver(uid):
        edge = await grant_buffer_env.cycle(CycleIntent(d_ready=True, h_ready=True))
        assert edge.d_fire and edge.d_uid == uid
        delivered.append(uid)

    async def acknowledge(uid):
        edge = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(uid), h_ready=True))
        assert edge.e_fire and edge.ack_uid == uid
        returned.append(uid)

    for uid in accepted[:2]:
        await deliver(uid)
    for uid in accepted[:2]:
        await acknowledge(uid)
    for uid in accepted[2:]:
        await deliver(uid)
        await acknowledge(uid)
    assert seen == set(windows)
    assert accepted == delivered == returned
    await grant_buffer_env.finish(observe_cycles=3)


def _held_query_windows(history):
    """Expected pre-edge queries starting immediately after A's accepted D1."""
    # D2 is still presented unless the queued successor owns D.
    a_uid, a, successor = {
        "none": (101, Address(0x2A, 0x12345), Address(0x2B, 0x12346)),
        "other": (112, Address(0x32, 0x23457), Address(0x33, 0x23458)),
        "same": (91, Address(91, 0x125B), Address(92, 0x125C)),
    }[history]
    b = Address(0x31, 0x23456)
    near = Address(successor.set_index, a.tag ^ 1)
    held = (a_uid, 1, False)
    resume = (a_uid, 1, True)
    queued = (a_uid + 1, 0, False)
    # Window, address, expected blockB, (D UID, beat, fire), E UID.
    rows = [("held", a, True, held, None)]
    if history == "same":
        rows += [
            ("early E", a, True, held, a_uid),
            ("after early E", a, False, held, None),
        ]
    else:
        if history == "other":
            rows += [
                ("B E", b, True, held, 111),
                ("after B E", b, False, held, None),
                ("A survives", a, True, held, None),
                ("set only", near, False, held, None),
            ]
        else:
            rows += [
                ("miss before enqueue", near, False, held, None),
                ("enqueue", a, True, held, None),
                ("continued stall", a, True, held, None),
            ]
        rows += [
            ("D2 fire", a, True, resume, None),
            ("after D2", a, True, queued, None),
            ("A E", a, True, queued, a_uid),
            ("after A E", a, False, queued, None),
        ]
        if history == "none":
            rows.append(("set only", near, False, queued, None))
    addresses = {a_uid: a, a_uid + 1: successor}
    if history == "other":
        addresses[111] = b
    return a_uid, addresses, rows


@pytest.mark.parametrize("keyword", [False, True], ids=["low_high", "high_low"])
@pytest.mark.parametrize("history", ["none", "other", "same"])
async def test_held_query_faults(grant_buffer_env, monkeypatch, history, keyword):
    """Reject a one-bit query error on each real, independently labelled edge."""
    from . import test_scenario_templates as scenarios

    run = {
        "none": scenarios.test_no_e_during_held_beat,
        "other": scenarios.test_other_uid_e_during_held_beat,
        "same": scenarios.test_same_uid_e_during_held_beat,
    }[history]
    a_uid, addresses, windows = _held_query_windows(history)
    check_inputs = GrantBufferChecker.check_inputs
    check_edge = GrantBufferChecker.check_edge
    accepted, rejected, phases = {}, [], []
    started = False

    def paired(checker, intent, sample):
        check_inputs(checker, intent, sample)
        if not started or len(phases) >= len(windows):
            return
        label, query, want, _, _ = windows[len(phases)]
        assert intent.query == query, label
        obs = sample.observation
        assert obs.feedback[1] is want, label
        flipped = not want
        bits = (obs.feedback[0], flipped, *obs.feedback[2:])
        wrong = replace(sample, observation=replace(obs, feedback=bits))
        with pytest.raises(AssertionError, match=rf"^B query: expected {want}, got {flipped}$"):
            check_inputs(checker, intent, wrong)
        rejected.append((label, want, flipped))

    def observe(checker, intent, obs, slots_after):
        nonlocal started
        result = check_edge(checker, intent, obs, slots_after)
        edge = result[0]
        if edge.ingress_accepted:
            assert edge.ingress_uid not in accepted
            accepted[edge.ingress_uid] = intent.task.address
        if edge.d_fire and (edge.d_uid, edge.d_beat) == (a_uid, 0):
            assert not started and edge.d.keyword == keyword
            started = True
        elif started and len(phases) < len(windows):
            label, _, _, d_event, e_uid = windows[len(phases)]
            assert (edge.d_uid, edge.d_beat, edge.d_fire) == d_event, label
            assert (edge.e_fire, edge.ack_uid) == (e_uid is not None, e_uid), label
            phases.append(label)
        return result

    monkeypatch.setattr(GrantBufferChecker, "check_inputs", paired)
    monkeypatch.setattr(GrantBufferChecker, "check_edge", observe)
    await run(grant_buffer_env, keyword)
    assert accepted == addresses
    assert phases == [row[0] for row in windows]
    assert rejected == [(name, want, not want) for name, _, want, _, _ in windows]
    blocked = sum(want for _, want, _ in rejected)
    directions = (blocked, len(rejected) - blocked)
    assert directions == ((2, 1) if history == "same" else (6, 3))
    print("B query rejections", history, keyword, "1->0 / 0->1", directions, phases)


def _advance(model, task=None, *, d=False, ack=None, h=False):
    arrival = model.plan(task)
    model.commit(arrival, d_fire=d, ack_slot=ack, h_fire=h)
    return arrival


def _check_head(head, expected):
    delivery, index = head
    beat = delivery.beats[index]
    actual = (delivery.task.uid, index, beat.source, beat.data)
    assert actual == expected, "D delivery order or identity"


@pytest.mark.parametrize(
    "keyword,first,last", [(False, 0xA9, 0xD9), (True, 0xD9, 0xA9)],
)
def test_model_held_delivery_across_e(grant_buffer_independent_model, keyword, first, last):
    """P-D-HELD candidate order and MissQueue first-fire permission, leaf only."""
    model = grant_buffer_independent_model
    assert model.epoch == 0 and model.occupancies == (0, 0, 0)
    task = MainPipeTask(
        91, Address(91, 0x125B), ResponseFields(Opcode.GRANT_DATA, 0x91, 0, keyword),
        (0xD9 << 256) | 0xA9,
    )
    delivery = _advance(model, task)
    first_answer = (91, 0, 0x91, first)
    _advance(model)  # Waiting with D valid gives no E permission.
    _check_head(model.expected_d, first_answer)
    # A frozen low-first algorithm agrees only on the non-keyword sample.
    low_first = replace(delivery, beats=(replace(delivery.beats[0], data=0xA9),
                                         replace(delivery.beats[1], data=0xD9)))
    if keyword:
        with pytest.raises(AssertionError, match="D delivery order"):
            _check_head((low_first, 0), first_answer)
    else:
        _check_head((low_first, 0), first_answer)

    _advance(model, d=True)
    successor = _advance(model, _grant(92))
    remaining = (91, 1, 0x91, last)
    _check_head(model.expected_d, remaining)
    _advance(model, ack=delivery.slot)
    assert model.slots[delivery.slot] is None and model.slots[successor.slot] == successor
    _check_head(model.expected_d, remaining)
    # Dropping the held beat on E would expose the successor here.
    with pytest.raises(AssertionError, match="D delivery order"):
        _check_head((model.d_fifo[0], 0), remaining)
    _advance(model, d=True)
    assert model.expected_d == (successor, 0)
    _advance(model, d=True)
    assert model.expected_d is None and model.occupancies == (0, 1, 0)
    _advance(model, ack=successor.slot)
    assert model.occupancies == (0, 0, 0)


async def test_model_rejects_stale_ack_on_reuse(grant_buffer_env, grant_buffer_independent_model):
    """Repeat source across allocations, then repeat UID after an idle reset."""
    model = grant_buffer_independent_model
    assert model.epoch == 0 and model.occupancies == (0, 0, 0)
    old = None
    for uid, epoch, generation in ((11, 0, 1), (267, 0, 2), (267, 1, 1)):
        if epoch:
            await grant_buffer_env.reset()
            model.reset()
        task = _grant(uid)
        ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
        assert ingress.ingress_accepted and ingress.ingress_uid == uid
        entry = _advance(model, task)
        assert (entry.epoch, entry.allocation) == (epoch, generation)
        beat = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert beat.d_fire and (beat.d_uid, beat.d.source) == (uid, 0x35)
        _advance(model, d=True)
        ack = grant_buffer_env.grant_ack(uid)
        token = ack.token
        assert (token.uid, token.epoch, token.allocation) == (uid, epoch, generation)
        assert (token.sink, token.cycle) == (beat.d.sink, beat.cycle)
        if old is not None:
            # Reuse is a characterization precondition. Sink alone would accept both.
            assert old.token.sink == token.sink
            with pytest.raises(ValueError, match="recorded D.fire history"):
                await grant_buffer_env.cycle(CycleIntent(ack=old))
        accepted = await grant_buffer_env.cycle(CycleIntent(ack=ack))
        assert accepted.e_fire and (accepted.ack_uid, accepted.e_sink) == (uid, token.sink)
        _advance(model, ack=entry.slot)
        assert model.expected_d is None and model.occupancies == (0, 0, 0)
        old = ack
    await grant_buffer_env.finish()


def test_model_hint_debt_advances_only_on_fire(grant_buffer_independent_model):
    """P-PREFETCH event ledger, with no claim about parent backpressure."""
    model = grant_buffer_independent_model
    assert model.epoch == 0 and model.occupancies == (0, 0, 0)
    for uid, fire, pending in ((161, True, ()), (162, False, (162,)),
                               (163, True, (163,)), (None, True, ())):
        task = None if uid is None else MainPipeTask(
            uid, Address(uid, 0x1200 + uid), ResponseFields(Opcode.HINT_ACK, uid, 0, False),
            0, from_local_prefetch=True,
        )
        _advance(model, task, h=fire)
        assert tuple(model.h_fifo) == pending
        assert model.expected_d is None and model.occupancies == (0, 0, len(pending))


@pytest.mark.parametrize("fault", ["missing_h", "duplicate_h", "consumed_d"])
def test_checker_reply_exchange_faults(fault):
    """Fault one synthetic observation before commit, then settle the clean trace."""
    checker = GrantBufferChecker()
    grant = replace(_grant(), response=ResponseFields(Opcode.GRANT_DATA, 1, 0, False),
                    line=(0xA2 << 256) | 0xA1)
    parked = MainPipeTask(12, Address(4, 82), ResponseFields(Opcode.HINT_ACK, 0, 0, False),
                          0, from_local_prefetch=True)
    new = replace(parked, uid=13, address=Address(5, 83))
    empty = (SlotState(False, 0, 0),) * SLOT_COUNT
    live = (SlotState(True, 3, 0x51),) + empty[1:]
    low = DFields(Opcode.GRANT_DATA, 0, 1, 0, False, False, 0xA1, False)
    high = replace(low, data=0xA2)
    idle = Observation(cycle=0, d_ready=False, d=None, h_ready=False, h_valid=False,
                       e_valid=False, e_sink=0, slots=empty, feedback=(False,) * 4)
    checker.check_edge(CycleIntent(task=grant), idle, live)
    first = replace(idle, cycle=1, d_ready=True, d=low, slots=live)
    checker.check_edge(CycleIntent(d_ready=True), first, live)
    ack = GrantAck(checker.first_delivery(grant.uid), permit_early_candidate=True)
    hold = replace(idle, cycle=2, d=high, slots=live, h_valid=True)
    checker.check_edge(CycleIntent(task=parked), hold, live)
    exchange = replace(hold, cycle=3, h_ready=True)
    checker.check_edge(CycleIntent(task=new, h_ready=True), exchange, live)
    assert tuple(checker.model.h_fifo) == (new.uid,)
    drain = replace(exchange, cycle=4, e_valid=True)
    release = CycleIntent(ack=ack, h_ready=True)
    if fault == "missing_h":
        with pytest.raises(AssertionError, match=r"^H valid: expected"):
            checker.check_edge(release, replace(drain, h_valid=False), empty)
    checker.check_edge(release, drain, empty)
    assert checker.model.occupancies == (0, 0, 0)
    # The FIFO is empty but E and H did not consume the held D beat.
    resume = CycleIntent(d_ready=True, h_ready=True)
    last = replace(idle, cycle=5, d_ready=True, d=high, h_ready=True)
    if fault == "duplicate_h":
        with pytest.raises(AssertionError, match=r"^H valid: expected"):
            checker.check_edge(resume, replace(last, h_valid=True), empty)
    if fault == "consumed_d":
        with pytest.raises(AssertionError, match=r"^D valid: expected"):
            checker.check_edge(resume, replace(last, d=None), empty)
    checker.check_edge(resume, last, empty)
    checker.check_complete()


@pytest.mark.parametrize("keyword", [False, True], ids=["low_high", "high_low"])
async def test_reused_tail_faults(grant_buffer_env, monkeypatch, keyword):
    """Challenge actual slot snapshots and token provenance without driving faults."""
    from . import test_grant_histories as histories

    check = GrantBufferChecker.check_edge
    prefix = []
    old = None
    tail_cycle = None
    rejected = []

    def observe(checker, intent, obs, slots_after):
        nonlocal old, tail_cycle
        result = check(checker, intent, obs, slots_after)
        edge = result[0]
        if edge.e_fire and intent.ack.permit_early_candidate:
            old = intent.ack
        if edge.d_fire and edge.d_beat == 1:
            tail_cycle = edge.cycle
            assert old.token.uid == edge.d_uid and old.token.sink == edge.d.sink
            assert edge.feedback[1] and slots_after[edge.d.sink].valid
            with pytest.raises(ValueError, match="recorded D.fire history"):
                checker.validate_ack_intent(old)
            rejected.append(("stale after D2", edge.cycle))
        if edge.e_fire and intent.ack is not old and edge.e_sink == old.token.sink:
            assert intent.ack.token.allocation == old.token.allocation + 1
        prefix.append((intent, obs, slots_after))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(GrantBufferChecker, "check_edge", observe)
        await histories._reuse_across_tail(grant_buffer_env, keyword, before_tail=True)

    # Replay with tokens minted by each independent checker. Stop a faulty
    # replay at its first difference, since post-edge checks follow commit.
    for fault in ("none", "clear", "overwrite"):
        retired = None
        replay = GrantBufferChecker()
        for intent, obs, after in prefix:
            if intent.ack:
                token = replay.first_delivery(intent.ack.token.uid)
                assert token == intent.ack.token
                intent = replace(intent, ack=replace(intent.ack, token=token))
                if token.sink == old.token.sink and token.uid != old.token.uid:
                    with pytest.raises(ValueError, match="recorded D.fire history"):
                        replay.validate_ack_intent(retired)
                    rejected.append(("stale before new E", obs.cycle))
                if intent.ack.permit_early_candidate:
                    retired = intent.ack
            replay.validate_ack_intent(intent.ack)
            if fault != "none" and obs.d_fire and obs.cycle == tail_cycle:
                sink = obs.d.sink
                if fault == "clear":
                    wrong = list(after)
                    wrong[sink] = replace(after[sink], valid=False)
                    after = tuple(wrong)
                    reason = rf"^post-edge slot {sink} valid"
                else:
                    new = next(i.task for i, _, _ in prefix if i.task and i.task.address == intent.query)
                    assert new.fields.source != obs.d.source
                    obs = replace(obs, d=replace(obs.d, source=new.fields.source))
                    reason = rf"^D UID {old.token.uid} beat 2:"
                with pytest.raises(AssertionError, match=reason):
                    replay.check_edge(intent, obs, after)
                rejected.append((fault, obs.cycle))
                break
            replay.check_edge(intent, obs, after)
        else:
            assert fault == "none"
            replay.check_complete()
    assert [label for label, _ in rejected] == [
        "stale after D2", "stale before new E", "clear", "overwrite",
    ]
    print("Reuse checker rejections", keyword, rejected)
