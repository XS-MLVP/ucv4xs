"""Real RequestArb leaf histories for the active verification scenarios.

The scenarios schedule specific accepts and emissions before sampling. Input
records are the payload and identity oracle. Port eligibility, feedback and
timing relations exercise inferred leaf behavior in P-SINK through P-RESET.
Producer legality and parent consumption remain open. Width and encoding
probes exercise the generated leaf interface.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.request_arb.checker import RequestArbChecker
from suites.cache.l2.testbenches.request_arb.transactions import ExpectedSidebands, Feedback, Task


def directory_fields(task, *, replacement=False, mask=0xFF, prefetch=False, maintenance=(0, 0)):
    """Project a scheduled query from its input record and fixed case data."""
    fields = task.fields
    cmo_all, cmo_way = maintenance
    return {
        "tag": fields["tag"],
        "set": fields["set"],
        "wayMask": mask,
        "replacerInfo_channel": fields["channel"],
        "replacerInfo_opcode": fields["opcode"] % 8,
        "replacerInfo_reqSource": fields["reqSource"],
        "replacerInfo_refill_prefetch": int(prefetch),
        "refill": int(replacement),
        "mshrId": fields["mshrId"],
        "cmoAll": cmo_all,
        "cmoWay": cmo_way,
    }


class History:
    """Drive prescribed edges through the real agent and both UID ledgers."""

    def __init__(self, request_arb_env, model):
        self.env = request_arb_env
        self.model = model
        self.levels = Feedback()
        self.count = 0

    def feedback(self, **levels):
        self.levels = Feedback(**levels)
        self.env.feedback(self.levels)

    def use_feedback(self, levels):
        self.levels = levels
        self.env.feedback(levels)

    def task(self, source, *, index=None, **fields):
        self.count += 1
        channel = {"A": 1, "B": 2, "C": 4, "M": 0}[source]
        defaults = dict(channel=channel, mshrTask=int(source == "M"), tag=0x1234,
                        sourceId=0x32, set=index if index is not None else 2)
        return Task.with_fields(f"{source}-{self.count}", **(defaults | fields))

    def offer(self, source, task):
        self.model.offer(source, task)
        self.env.offer(source, task)

    async def step(self, *, sink=None, capture=None, old=None, candidate=None,
                   query=None, reads=(None, None), entrance=None, empty=False, addresses=None):
        accepts = {}
        if sink:
            source, task = sink
            accepts[source] = task.uid
            candidate = task
            if query is None:
                maintenance = (task.fields["cmoAll"], task.fields["way"]) if source == "A" else (0, 0)
                query = directory_fields(task, maintenance=maintenance)
            if source in ("B", "C"):
                entrance = task.fields["set"]
        if capture is not None:
            accepts["M"] = capture.uid
        if old is not None:
            candidate = old
        plan = self.model.edge(
            accepted=accepts, emit_mshr=old is not None,
            directory_fire=query is not None and self.levels.directory_ready,
            directory=query, refill_id=reads[0], release_id=reads[1], check_buffers=True,
            sidebands=ExpectedSidebands(query is not None, candidate, entrance,
                                       directory_set=0 if empty else None, addresses=addresses),
        )
        result = await self.env.edge(plan)
        assert result.accepted == accepts
        return result

    async def reset(self):
        await self.env.reset()
        self.model.reset()

    async def open_sinks(self):
        self.feedback()
        await self.env.idle(1024)

    async def settle(self):
        self.model.finish()
        self.env.checker.finish()
        await self.env.idle(2)

    async def finish(self):
        self.model.finish()
        await self.env.finish(observe_cycles=2)


@pytest.mark.scenario("S-SINK-SELECT")
async def test_sink_priority_and_source_feedback(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    empty = await h.step(empty=True)
    assert all(empty.source_ready(s) for s in "ABC")
    cases = [
        ("A", (), "A"), ("B", (), "B"), ("C", (), "C"),
        ("AB", (), "BA"), ("AC", (), "CA"), ("BC", (), "CB"), ("ABC", (), "CBA"),
        ("ABC", (("MainPipe", "B"), ("MainPipe", "C")), "ACB"),
    ]
    for producer in ("MSHRCtl", "MainPipe", "GrantBuffer"):
        cases.extend((source, ((producer, source),), source) for source in "ABC")
        for source, offers, order in (("B", "AB", "AB"), ("C", "AC", "AC"), ("C", "ABC", "BCA")):
            cases.append((offers, ((producer, source),), order))
    for producer in ("TXDAT", "TXRSP"):
        cases.extend([("B", ((producer, "B"),), "B"), ("AB", ((producer, "B"),), "AB"),
                      ("AC", ((producer, "B"),), "CA")])
    for offers, blocks, order in cases:
        tasks = {source: h.task(source, index=index) for index, source in enumerate(offers, 10)}
        for source, task in tasks.items():
            h.offer(source, task)
        h.feedback(sink_blocks=blocks)
        if len(offers) == 1 and blocks:
            await h.step(empty=True)
        else:
            await h.step(sink=(order[0], tasks[order[0]]))
            order = order[1:]
        for source in order:
            h.feedback(directory_ready=False)
            await h.step()
            h.feedback()
            await h.step(sink=(source, tasks[source]))
        h.feedback()
        await h.settle()
    await h.finish()


@pytest.mark.scenario("S-SINK-WAIT")
async def test_sink_wait_and_dual_admission(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    # C shares A's prior bank. B could have progressed on the other bank.
    previous, c, b = h.task("A", index=0), h.task("C", index=1022), h.task("B", index=1)
    h.offer("A", previous)
    await h.step(sink=("A", previous))
    h.offer("C", c)
    h.offer("B", b)
    await h.step(candidate=c)
    h.feedback(hint_full=True)
    for _ in range(2):
        await h.step(candidate=c)
    h.feedback(directory_ready=False)
    for _ in range(2):
        await h.step()
    h.feedback(sink_blocks={("MainPipe", s) for s in "ABC"})
    await h.step(empty=True)
    h.feedback()
    await h.step(sink=("C", c))
    await h.step(sink=("B", b))
    await h.step(empty=True)

    x, a = h.task("M", index=1, channel=1, opcode=8), h.task("A", index=4)
    h.offer("M", x)
    await h.step(capture=x)
    h.offer("A", a)
    h.feedback(hint_full=True)
    for _ in range(2):
        await h.step(candidate=x)
    h.feedback()
    await h.step(old=x)
    await h.step(sink=("A", a))
    await h.step()
    y, c = h.task("M", index=1), h.task("C", index=2)
    h.offer("M", y)
    h.offer("C", c)
    await h.step(sink=("C", c), capture=y)
    await h.step(old=y)
    await h.finish()


@pytest.mark.scenario("S-FEEDBACK-UNUSED")
async def test_unused_feedback_matched_histories(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)

    async def trace(levels, *, changed_winner=False):
        h.use_feedback(levels)
        samples = [await h.step(empty=True)]
        # Replay identical input bytes with fresh software identities.
        a, c, m = h.task("A", index=10), h.task("C", index=11), h.task("M", index=8)
        h.offer("A", a)
        h.offer("C", c)
        h.offer("M", m)
        winner = ("A", a) if changed_winner else ("C", c)
        samples.append(await h.step(sink=winner, capture=m))
        h.use_feedback(replace(levels, directory_ready=False, hint_full=True))
        # The ordinary M is on the same bank as A but on the opposite bank from C.
        if changed_winner:
            samples.append(await h.step(candidate=m))
        samples.append(await h.step(old=m))
        h.use_feedback(replace(levels, sink_blocks=frozenset()))
        loser = ("C", c) if changed_winner else ("A", a)
        if not changed_winner:
            samples.append(await h.step(candidate=a))
        samples.append(await h.step(sink=loser))
        samples.extend([await h.step(empty=True), await h.step(empty=True)])
        h.model.finish()
        request_arb_env.checker.finish()
        return samples

    # Separate reset-held observations are sampled with the same feedback
    # combinations. Live paired histories share a fully reopened Sink epoch.
    combinations = [Feedback(unused_g={name}) for name in ("MSHRCtl", "GrantBuffer")]
    for parity in (0, 1):
        combinations.append(Feedback(msinfo={
            (index, field): (1 << width) - 1
            for index in range(parity, 16, 2) for field, width in Feedback.msinfo_widths.items()
        }))
    await h.reset()
    expected_reset = await h.step(empty=True)
    for levels in combinations:
        h.use_feedback(levels)
        request_arb_env.compare_feedback_pair(expected_reset, await h.step(empty=True), equivalent=True)
    h.feedback()
    await request_arb_env.release_reset()
    await h.open_sinks()

    # Empty slots retain the last captured address on the status sideband.
    # Prime that same starting value for the baseline and every replay.
    await trace(Feedback())
    baseline = await trace(Feedback())
    for index in range(16):
        for field, width in Feedback.msinfo_widths.items():
            levels = Feedback(msinfo={(index, field): (1 << width) - 1})
            changed = await trace(levels)
            for before, after in zip(baseline, changed, strict=True):
                request_arb_env.compare_feedback_pair(before, after, equivalent=True)
    for levels in combinations:
        changed = await trace(levels)
        for before, after in zip(baseline, changed, strict=True):
            request_arb_env.compare_feedback_pair(before, after, equivalent=True)
    changed = await trace(Feedback(sink_blocks={("MainPipe", "C")}), changed_winner=True)
    request_arb_env.compare_feedback_pair(baseline[1], changed[1], equivalent=False)
    h.feedback()
    await h.finish()


@pytest.mark.scenario("S-INPUT-STABLE")
async def test_waiting_source_holds_its_offer(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    tasks = {source: h.task(source, index=index) for index, source in enumerate("ABCM")}
    for source, task in tasks.items():
        h.offer(source, task)
    h.feedback(directory_ready=False, mshr_blocks={"TXREQ"})
    for _ in range(3):
        result = await h.step()
        assert {source: result.offered_task(source) for source in tasks} == tasks
    h.feedback()
    await h.step(sink=("C", tasks["C"]), capture=tasks["M"])
    await h.step(old=tasks["M"])
    await h.step(candidate=tasks["B"])
    await h.step(sink=("B", tasks["B"]))
    await h.step(sink=("A", tasks["A"]))
    another_a = h.task("A", index=1)
    h.offer("A", another_a)
    await h.step(sink=("A", another_a))
    await h.step(empty=True)
    for source, task in tasks.items():
        h.feedback(invalid_payloads={source: task.fields})
        idle = await h.step(empty=True)
        assert idle.offered_task(source) is None
        h.feedback()
        await h.step(empty=True)

    # Isolate hold and eventual acceptance by source as well. The competing
    # history above continues to check simultaneous presentations.
    for source in "ABCM":
        task = h.task(source)
        h.feedback(directory_ready=False, mshr_blocks={"TXREQ"})
        h.offer(source, task)
        for _ in range(2):
            assert (await h.step()).offered_task(source) == task
        h.feedback()
        if source == "M":
            await h.step(capture=task)
            await h.step(old=task)
        else:
            await h.step(sink=(source, task))
        await h.settle()

    # Isolate one refused source per reset. The reset observation samples
    # one held-source value, so each episode needs its own actual refusal.
    cancelled = {source: h.task(source) for source in "ABM"}
    for source, task in cancelled.items():
        if source == "B":
            await h.open_sinks()
        h.feedback(directory_ready=False, mshr_blocks={"TXREQ"})
        h.offer(source, task)
        refused = await h.step()
        assert refused.offered_task(source) == task
        await h.reset()
        assert task.uid in request_arb_env.checker.cancelled
        assert task.uid not in request_arb_env.checker.accepted
        assert task.uid not in request_arb_env.checker.completed
        h.feedback()
        await request_arb_env.release_reset()
        await h.step(empty=True)
    cancel = cancelled["A"]
    await h.open_sinks()
    fresh = h.task("A")
    h.offer("A", fresh)
    await h.step(sink=("A", fresh))
    await h.finish()

    # Synthetic monitor records use the same offer comparison without DUT stimulus.
    control = RequestArbChecker()
    control.compare_offer("A", cancel, cancel.uid, dict(cancel.fields))
    with pytest.raises(AssertionError, match="presented UID"):
        control.compare_offer("A", cancel, None, {})
    with pytest.raises(AssertionError, match="presented payload"):
        control.compare_offer("A", cancel, cancel.uid, dict(cancel.fields, tag=0))


@pytest.mark.scenario("S-MSHR-SLOT")
async def test_mshr_wait_release_and_same_edge_refill(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    busy = dict(directory_ready=False, mainpipe_g=True)
    # Same address and MSHR ID still require distinct completion identities.
    for different_id in (False, True):
        x = h.task("M", channel=1, opcode=8, mshrId=3, sourceId=0x11)
        y = h.task("M", mshrId=5 if different_id else 3, sourceId=0x22)
        h.feedback(**busy)
        h.offer("M", x)
        await h.step(capture=x)
        h.offer("M", y)
        h.feedback(**busy, hint_full=True)
        for _ in range(3):
            await h.step(candidate=x)
        h.feedback(**busy)
        await h.step(old=x, capture=y)
        await h.step(candidate=y)
        await h.step(old=y)
        await h.settle()

    for producer in ("GrantBuffer", "TXDAT", "TXRSP", "TXREQ"):
        x, y = h.task("M", index=1), h.task("M", index=2)
        h.offer("M", x)
        h.feedback(**busy, mshr_blocks={producer})
        await h.step(empty=True)
        h.feedback(**busy)
        await h.step(capture=x)
        h.offer("M", y)
        h.feedback(**busy, mshr_blocks={producer})
        await h.step(old=x)
        await h.step(empty=True)
        h.feedback(**busy)
        await h.step(capture=y)
        await h.step(old=y)
        await h.settle()

    h.feedback(**busy)
    x = h.task("M")
    h.offer("M", x)
    await h.step(capture=x)
    await h.step(old=x)
    await h.finish()


@pytest.mark.scenario("S-MSHR-REPL")
async def test_replacement_waits_and_leaves_exchange_gap(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    for opcode in (1, 2, 4, 5):
        x = h.task("M", channel=1, opcode=opcode, replTask=1, mshrId=11)
        y = h.task("M", index=1, mshrId=12)
        h.offer("M", x)
        h.feedback(directory_ready=False)
        await h.step(capture=x)
        h.offer("M", y)
        query = directory_fields(x, replacement=True)
        await h.step(candidate=x, query=query)
        h.feedback(mainpipe_g=True)
        await h.step(candidate=x)
        if opcode != 2:
            h.feedback(hint_full=True)
            await h.step(candidate=x)
        else:
            h.feedback(directory_ready=False)
            await h.step(candidate=x, query=query)
        h.feedback()
        await h.step(old=x, query=query, reads=(11 if opcode in (1, 5) else None, None))
        await h.step(capture=y)
        await h.step(old=y)
        await h.settle()

    x, y = h.task("M", channel=0, opcode=1, replTask=1), h.task("M", index=1)
    h.feedback(directory_ready=False, mainpipe_g=True)
    h.offer("M", x)
    await h.step(capture=x)
    h.offer("M", y)
    await h.step(old=x, capture=y)
    await h.step(old=y)
    await h.finish()



@pytest.mark.scenario("S-STALL-BANK")
async def test_bank_cooldown_and_two_hint_exceptions(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    # Fixed delays for equal parity, unequal parity, and a separated history.
    cases = [
        (0, 1022, False, True), (1, 1023, False, True),
        (0, 1, False, False), (1022, 1023, False, False),
        (0, 1022, True, False), (1, 1023, True, False),
    ]
    for first, second, separated, waits in cases:
        prior = h.task("M", index=first)
        a = h.task("A", index=second)
        h.offer("M", prior)
        await h.step(capture=prior)
        await h.step(old=prior)
        if separated:
            await h.step()
        h.offer("A", a)
        if waits:
            await h.step(candidate=a)
        await h.step(sink=("A", a))
        await h.settle()

    for opcode in (5, 4):
        prior, c = h.task("A", index=0, opcode=opcode), h.task("C", index=1022)
        h.offer("A", prior)
        await h.step(sink=("A", prior))
        h.offer("C", c)
        if opcode == 4:
            await h.step(candidate=c)
        await h.step(sink=("C", c))
        await h.settle()

    # A preceding non-A transfer with the same opcode still establishes
    # cooldown. Its own acceptance and the following held UID are both checked.
    prior = h.task("B", index=1, opcode=5)
    a = h.task("A", index=1023)
    h.offer("B", prior)
    await h.step(sink=("B", prior))
    h.offer("A", a)
    await h.step(candidate=a)
    await h.step(sink=("A", a))
    await h.settle()

    # A-port encoding and mshrTask mismatches below are leaf bit-pattern probes.
    for attributes, waits, reads in [
        (dict(channel=1, opcode=5), False, (None, None)),
        (dict(channel=1, opcode=6), True, (None, None)),
        (dict(channel=2, opcode=5), True, (None, None)),
        (dict(channel=1, opcode=5, mshrTask=1, mshrId=5), True, (5, None)),
    ]:
        b, a = h.task("B", index=1), h.task("A", index=1023, **attributes)
        h.offer("B", b)
        await h.step(sink=("B", b))
        h.offer("A", a)
        if waits:
            await h.step(candidate=a)
        await h.step(sink=("A", a), reads=reads)
        await h.settle()
    await h.finish()


@pytest.mark.scenario("S-STALL-HINT")
async def test_hint_full_alone_and_with_bank_cooldown(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    # With no previous emission these fixed plans isolate Hint-full eligibility.
    cases = [
        (dict(channel=1, opcode=1), True, 9), (dict(channel=1, opcode=4), True, None),
        (dict(channel=1, opcode=5), True, 9), (dict(channel=1, opcode=8), True, None),
        (dict(channel=1, mergeA=1, aMergeTask_opcode=4), True, None),
        (dict(channel=1, mergeA=1, aMergeTask_opcode=5), True, None),
        (dict(channel=1, mergeA=0, aMergeTask_opcode=4), False, None),
        (dict(channel=1, mergeA=0, aMergeTask_opcode=5), False, None),
        (dict(channel=1, mergeA=1, aMergeTask_opcode=3), False, None),
        (dict(channel=2, mergeA=1, aMergeTask_opcode=4), False, None),
        (dict(channel=2, mergeA=1, aMergeTask_opcode=5), False, None),
        (dict(channel=2, opcode=1), False, None), (dict(channel=2, opcode=4), False, None),
        (dict(channel=2, opcode=5), False, None), (dict(channel=2, opcode=8), False, None),
        (dict(channel=1, opcode=2), False, None),
    ]
    for fields, waits, refill in cases:
        old = h.task("M", mshrId=9, **fields)
        h.feedback(hint_full=True)
        h.offer("M", old)
        await h.step(capture=old)
        if waits:
            for _ in range(3):
                await h.step(candidate=old)
            h.feedback()
        await h.step(old=old, reads=(refill, None))
        await h.settle()

    # C present before Sink opens. The no-admission check alone does not
    # resolve the independent shared-permission effect in this prestate.
    c = h.task("C", index=2)
    h.offer("C", c)
    h.feedback(hint_full=True)
    await h.step()
    await h.reset()
    await request_arb_env.release_reset()
    await h.open_sinks()

    for index, full, waits_bank in [(2, False, True), (3, False, False),
                                    (2, True, True), (3, True, False)]:
        prior, c, b = h.task("A", index=0), h.task("C", index=index), h.task("B", index=4)
        h.offer("A", prior)
        await h.step(sink=("A", prior))
        h.offer("C", c)
        h.offer("B", b)
        h.feedback(hint_full=full)
        if waits_bank or full:
            await h.step(candidate=c)
        if full:
            for _ in range(2):
                await h.step(candidate=c)
        h.feedback()
        await h.step(sink=("C", c))
        if index == 2:
            await h.step(candidate=b)
        await h.step(sink=("B", b))
        await h.settle()

    # C's individual block lets B through even with Hint-full asserted.
    b, c = h.task("B", index=1), h.task("C", index=2)
    h.offer("B", b)
    h.offer("C", c)
    h.feedback(hint_full=True, sink_blocks={("MainPipe", "C")})
    await h.step(sink=("B", b))
    h.feedback(hint_full=True, directory_ready=False)
    await h.step()
    await h.step()
    h.feedback()
    await h.step(sink=("C", c))
    await h.step()
    b = h.task("B")
    h.offer("B", b)
    h.feedback(hint_full=True)
    await h.step(sink=("B", b))
    await h.finish()


@pytest.mark.scenario("S-PIPE-CAPTURE")
async def test_first_post_edge_s2_preserves_full_task(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    # Complementary endpoint payloads exercise width/identity at the leaf.
    # Fix fields that select an event class so the edge plan stays explicit.
    for pattern in (0, 1, 2, 3):
        for source in "ABCM":
            raw = {
                name: [0, (1 << width) - 1, 0xAAAAAAAAAAA & ((1 << width) - 1),
                       0x55555555555 & ((1 << width) - 1)][pattern]
                for name, width in Task.field_widths.items()
            }
            raw.update(channel={"A": 1, "B": 2, "C": 4, "M": 0}[source],
                       opcode=0, replTask=0, mshrTask=int(source == "M"),
                       mshrRetry=0, metaWen=0, readProbeDataDown=0,
                       snpHitReleaseWithData=0, set=4 if source in "AC" else 5)
            first = h.task(source, **raw)
            second = h.task(source, **(raw | {"sourceId": first.fields["sourceId"] ^ 0xFF}))
            h.feedback()
            h.offer(source, first)
            if source == "M":
                await h.step(capture=first)
                h.offer(source, second)
                await h.step(old=first, capture=second)
                await h.step(candidate=second)
                await h.step(old=second)
            else:
                await h.step(sink=(source, first))
                h.offer(source, second)
                await h.step(candidate=second)
                await h.step(sink=(source, second))
            await h.settle()
    await h.finish()

    # A separate checker probe fails a swapped phase before interpreting values.
    checker = RequestArbChecker()
    checker.compare_phase(0, 1)
    with pytest.raises(AssertionError, match="low-to-high snapshot phase"):
        checker.compare_phase(1, 0)
    # Real-DUT wrong-field and wrong-UID controls live in test_environment.py.


@pytest.mark.scenario("S-PIPE-CAPTURE")
async def test_payload_control_and_channel_bit_pressure(request_arb_env, request_arb_model):
    """Complete 98-field pressure for controls that select event classes."""
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()

    controls = dict(mshrRetry=1, readProbeDataDown=1, metaWen=1,
                    replTask=1, snpHitReleaseWithData=1)
    for source, channel in (("A", 0b100), ("B", 0b101), ("C", 0b101)):
        task = h.task(source, index=6, channel=channel, **controls)
        h.offer(source, task)
        observed = await h.step(sink=(source, task))
        assert observed.response == task
        await h.settle()

    high = h.task("M", index=7, channel=0b100)
    h.offer("M", high)
    await h.step(capture=high)
    observed = await h.step(old=high)
    assert observed.response == high

    normal = h.task("M", index=8, channel=0)
    h.offer("M", normal)
    await h.step(capture=normal)
    observed = await h.step(old=normal)
    assert observed.response == normal
    await h.finish()


@pytest.mark.scenario("S-WAIT-SAMPLE")
async def test_wait_snapshots_without_a_handshake(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    c = h.task("C", index=3)
    h.offer("C", c)
    for levels, candidate, empty in [
        (Feedback(hint_full=True), c, False),
        (Feedback(directory_ready=False), None, False),
        (Feedback(sink_blocks={("MainPipe", "C")}), None, True),
    ]:
        h.use_feedback(levels)
        for _ in range(3):
            await h.step(candidate=candidate, empty=empty)
    h.feedback()
    await h.step(sink=("C", c))
    for _ in range(2):
        await h.step(empty=True)

    stale = h.task("M", channel=1, opcode=2, replTask=1)
    h.feedback(directory_ready=False)
    h.offer("M", stale)
    await h.step(capture=stale)
    query = directory_fields(stale, replacement=True)
    for _ in range(3):
        await h.step(candidate=stale, query=query)
    h.feedback()
    await h.step(old=stale, query=query)
    await h.finish()


@pytest.mark.scenario("S-DIR-ACCEPT")
async def test_directory_valid_and_fire_by_request_class(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    for source in "ABC":
        sink = h.task(source, reqSource=7, mshrId=5)
        h.offer(source, sink)
        for g_block in (False, True):
            h.feedback(directory_ready=False, mainpipe_g=g_block)
            await h.step()
        h.feedback(mainpipe_g=True)
        await h.step(sink=(source, sink))
        await h.settle()

    for opcode in (1, 2, 4, 5):
        x = h.task("M", channel=1, replTask=1, opcode=opcode, mshrId=11, reqSource=6)
        q = directory_fields(x, replacement=True)
        h.feedback(directory_ready=False)
        h.offer("M", x)
        await h.step(capture=x)
        await h.step(candidate=x, query=q)
        h.feedback(directory_ready=False, mainpipe_g=True)
        await h.step(candidate=x)
        h.feedback(mainpipe_g=True)
        await h.step(candidate=x)
        h.feedback()
        await h.step(old=x, query=q, reads=(11 if opcode in (1, 5) else None, None))
        await h.settle()

    # Change one qualification at a time from the opcode 1 replacement case.
    for fields, reads in [
        (dict(channel=2, replTask=1, opcode=1), (None, None)),
        (dict(channel=1, replTask=0, opcode=1, mshrId=4), (4, None)),
        (dict(channel=1, replTask=1, opcode=3), (None, None)),
    ]:
        task = h.task("M", **fields)
        h.offer("M", task)
        h.feedback(directory_ready=False, mainpipe_g=True)
        await h.step(capture=task)
        await h.step(old=task, reads=reads)
        await h.settle()

    # Isolate G from directory busy. These two ordinary old items must
    # commit with no query, including the edge where ready and G are both high.
    for g_block in (False, True):
        ordinary = h.task("M")
        h.feedback(mainpipe_g=g_block)
        h.offer("M", ordinary)
        await h.step(capture=ordinary)
        await h.step(old=ordinary)
        await h.settle()

    # Shared gate blocks an otherwise valid replacement with Directory ready.
    for ready in (False, True):
        task = h.task("M", channel=1, replTask=1, opcode=1, mshrId=7)
        h.offer("M", task)
        h.feedback(directory_ready=ready, hint_full=True)
        await h.step(capture=task)
        await h.step(candidate=task)
        await h.step(candidate=task)
        h.feedback()
        await h.step(old=task, query=directory_fields(task, replacement=True), reads=(7, None))
        await h.settle()
    await h.finish()


@pytest.mark.scenario("S-DIR-FIELDS")
async def test_directory_retry_mask_and_live_a_fields(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    masks_with_retry = (0xFE, 0xFD, 0xFB, 0xF7, 0xEF, 0xDF, 0xBF, 0x7F)
    for way, cleared in enumerate(masks_with_retry):
        for retry, mask in ((0, 0xFF), (1, cleared)):
            for ds_write in (0, 1):
                x = h.task("M", channel=1, opcode=2, replTask=1, dsWen=ds_write,
                           way=way, mshrRetry=retry, mshrId=9, reqSource=5, tag=0x345)
                h.feedback(directory_ready=False)
                h.offer("M", x)
                await h.step(capture=x)
                for maintenance in ((0, 3), (1, 6)):
                    all_ways, a_way = maintenance
                    inactive = h.task("A", cmoAll=all_ways, way=a_way)
                    h.feedback(directory_ready=False, invalid_payloads={"A": inactive.fields})
                    q = directory_fields(x, replacement=True, mask=mask, prefetch=bool(ds_write),
                                         maintenance=maintenance)
                    await h.step(candidate=x, query=q)
                h.feedback(invalid_payloads={"A": inactive.fields})
                await h.step(old=x, query=q, reads=(9 if ds_write else None, None))
                await h.settle()

    for source in "BC":
        for opcode in (2, 10):
            winner = h.task(source, index=3, opcode=opcode, mshrId=5, dsWen=1, reqSource=12)
            a = h.task("A", index=4, cmoAll=1, way=7)
            h.offer("A", a)
            h.offer(source, winner)
            h.feedback()
            query = directory_fields(winner, maintenance=(1, 7))
            await h.step(sink=(source, winner), query=query)
            await h.step(sink=("A", a))
            await h.settle()

    # Width characterization at the leaf. Compare both the effective query
    # opcode and all s2 task fields for every low3 alias.
    for opcode in range(16):
        task = h.task("A", opcode=opcode)
        h.feedback()
        h.offer("A", task)
        await h.step(sink=("A", task), query=directory_fields(task))
        await h.settle()

    # Walk both A maintenance fields. B and C query with an independent,
    # concurrently offered A task. The replacement query takes them from
    # invalid A payload, which has no acceptance or completion obligation.
    for all_ways in (0, 1):
        for way in range(8):
            maintenance = (all_ways, way)
            for source in "ABC":
                a = h.task("A", index=2, cmoAll=all_ways, way=way)
                winner = a if source == "A" else h.task(source, index=3, way=way ^ 7)
                h.feedback()
                h.offer("A", a)
                if source != "A":
                    h.offer(source, winner)
                query = directory_fields(winner, maintenance=maintenance)
                await h.step(sink=(source, winner), query=query)
                if source != "A":
                    await h.step(sink=("A", a))
                await h.settle()

            task = h.task("M", channel=1, opcode=2, replTask=1, way=way ^ 7)
            inactive_a = h.task("A", cmoAll=all_ways, way=way)
            h.feedback(invalid_payloads={"A": inactive_a.fields})
            h.offer("M", task)
            await h.step(capture=task)
            query = directory_fields(task, replacement=True, maintenance=maintenance)
            await h.step(old=task, query=query)
            await h.settle()
    h.feedback()
    await h.finish()


@pytest.mark.scenario("S-ENTRANCE")
async def test_entrance_notice_during_directory_wait(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    # Capture a new non-writing task after the writing task has completed.
    for meta_write in (1, 0):
        old = h.task("M", index=31, channel=1, opcode=1, replTask=1, metaWen=meta_write, mshrId=3)
        query = directory_fields(old, replacement=True)
        notice = 31 if meta_write else None
        h.feedback(directory_ready=False)
        h.offer("M", old)
        await h.step(capture=old)
        h.feedback(directory_ready=False, hint_full=True)
        await h.step(candidate=old)
        h.feedback(directory_ready=False)
        for _ in range(3):
            await h.step(candidate=old, query=query, entrance=notice)
            assert old.uid not in request_arb_env.checker.completed
        h.feedback()
        await h.step(old=old, query=query, entrance=notice, reads=(3, None))
        await h.settle()
    for source in "BCA":
        x = h.task(source, index=55)
        h.offer(source, x)
        h.feedback(sink_blocks={("MainPipe", source)})
        await h.step(empty=True)
        h.feedback()
        await h.step(sink=(source, x))
        await h.settle()

    # The entrance set mux gives a live old MSHR notice priority over
    # simultaneous C/B offers, then C priority after the old item drains.
    old = h.task("M", index=31, channel=1, opcode=1, replTask=1, metaWen=1, mshrId=3)
    c = h.task("C", index=54)
    b = h.task("B", index=55)
    h.feedback(directory_ready=False)
    h.offer("M", old)
    await h.step(capture=old)
    h.offer("C", c)
    h.offer("B", b)
    query = directory_fields(old, replacement=True)
    await h.step(candidate=old, query=query, entrance=old.fields["set"])
    h.feedback()
    await h.step(old=old, query=query, entrance=old.fields["set"], reads=(3, None))
    await h.step(sink=("C", c))
    await h.step(sink=("B", b))
    await h.settle()
    await h.finish()



@pytest.mark.scenario("S-BUFFER-READ")
async def test_buffer_read_classes_independent_valids_and_indices(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    cases = [
        (dict(replTask=1, txChannel=1, chiOpcode=opcode), (17, None))
        for opcode in (0x1B, 0x15, 0x42, 0x0D)
    ]
    cases.extend([
        (dict(replTask=0, txChannel=1, chiOpcode=0x1B), (None, None)),
        (dict(replTask=1, txChannel=2, chiOpcode=0x1B), (None, None)),
        (dict(replTask=1, txChannel=1, chiOpcode=0x1C), (None, None)),
        (dict(replTask=1, txChannel=1, chiOpcode=0x1B, mshrTask=0), (None, None)),
        (dict(channel=1, opcode=1), (17, None)),
        (dict(channel=1, opcode=5), (17, None)),
        (dict(channel=1, opcode=2, dsWen=1), (17, None)),
        (dict(channel=1, opcode=4, dsWen=1), (17, None)),
        (dict(channel=1, opcode=2, dsWen=0), (None, None)),
        (dict(channel=1, opcode=4, dsWen=0), (None, None)),
        (dict(channel=2, opcode=1), (None, None)),
        (dict(channel=1, opcode=6, dsWen=1), (None, None)),
        (dict(channel=1, opcode=1, useProbeData=1), (None, 17)),
        (dict(channel=1, opcode=5, useProbeData=1, snpHitRelease=1), (None, 39)),
        (dict(channel=1, opcode=2, dsWen=1, useProbeData=1), (None, 17)),
        (dict(channel=1, opcode=4, dsWen=1, useProbeData=1), (None, 17)),
        (dict(channel=1, opcode=2, dsWen=0, useProbeData=1), (None, None)),
        (dict(channel=1, opcode=4, dsWen=0, useProbeData=1), (None, None)),
        (dict(channel=1, opcode=1, readProbeDataDown=1), (17, 17)),
        (dict(channel=1, opcode=1, readProbeDataDown=1, snpHitRelease=1), (17, 39)),
        (dict(channel=1, opcode=1, readProbeDataDown=1, snpHitReleaseWithData=1), (17, 17)),
        (dict(channel=0, readProbeDataDown=1, snpHitRelease=1), (None, 39)),
        (dict(channel=0, readProbeDataDown=1), (None, 17)),
        (dict(channel=2, mshrTask=0, snpHitReleaseWithData=1, snpHitRelease=1), (None, 39)),
        (dict(channel=1, mshrTask=0, snpHitReleaseWithData=1, snpHitRelease=1), (None, None)),
        (dict(channel=2, mshrTask=0, snpHitReleaseWithData=0, snpHitRelease=1), (None, None)),
        (dict(channel=1, opcode=1, mshrId=0, readProbeDataDown=1,
              snpHitRelease=1, snpHitReleaseIdx=255), (0, 255)),
        (dict(channel=1, opcode=1, mshrId=255, readProbeDataDown=1,
              snpHitRelease=1, snpHitReleaseIdx=0), (255, 0)),
        (dict(channel=1, opcode=1, mshrId=0, readProbeDataDown=1,
              snpHitRelease=0, snpHitReleaseIdx=255), (0, 0)),
        (dict(channel=1, opcode=1, mshrId=255, readProbeDataDown=1,
              snpHitRelease=0, snpHitReleaseIdx=0), (255, 255)),
    ])
    for attributes, reads in cases:
        fields = {"mshrId": 17, "snpHitReleaseIdx": 39} | attributes
        task = h.task("M", **fields)
        h.offer("M", task)
        await h.step(capture=task)
        await h.step(old=task, reads=reads)
        await h.settle()

    await h.open_sinks()
    # Project a same-address release/snoop pair through the real C and B
    # ingresses. Allocation and the hit flags are supplied by the parent.
    for release_opcode, has_data in ((6, 0), (7, 1)):
        release = h.task("C", index=0, tag=8200, opcode=release_opcode, param=1, size=6)
        h.offer("C", release)
        await h.step(sink=("C", release))
        await h.settle()

        snoop = h.task("B", index=0, tag=8200, chiOpcode=7, size=6,
                       mshrId=5, snpHitRelease=1, snpHitReleaseIdx=3,
                       snpHitReleaseWithData=has_data)
        h.offer("B", snoop)
        observed = await h.step(sink=("B", snoop), reads=(None, 3 if has_data else None))
        assert observed.response == snoop
        await h.settle()

    for flags, reads in [
        (dict(snpHitReleaseWithData=1, snpHitRelease=0), (None, 17)),
        (dict(snpHitReleaseWithData=1, snpHitRelease=1), (None, 39)),
        (dict(snpHitReleaseWithData=0, snpHitRelease=1), (None, None)),
    ]:
        c = h.task("C", channel=2, mshrId=17, snpHitReleaseIdx=39, **flags)
        h.offer("C", c)
        await h.step(sink=("C", c), reads=reads)
        await h.settle()
    # At the leaf, isolate the task bit from the physical ingress. No
    # producer legality is assumed for a Sink carrying this bit set.
    for source in "BC":
        for task_bit in (0, 1):
            task = h.task(source, mshrTask=task_bit)
            h.offer(source, task)
            await h.step(sink=(source, task))
            await h.settle()

    # Establish two valid live reads immediately before asynchronous reset.
    task = h.task("M", channel=1, opcode=1, mshrId=17, readProbeDataDown=1)
    h.offer("M", task)
    await h.step(capture=task)
    await h.step(old=task, reads=(17, 17))
    await h.reset()
    await request_arb_env.release_reset()
    await h.finish()


@pytest.mark.scenario("S-HINT-EVENT")
async def test_sink_c_hint_and_mshr_exchange_phase(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()
    # Keep the original leaf control and sample TileLink C Release (6) and
    # ReleaseData (7) as distinct input records. Parent data movement is out of scope.
    for opcode, param in ((0, 0), (6, 1), (7, 1)):
        c = h.task("C", index=10, sourceId=18, opcode=opcode, param=param, size=6 if opcode else 0)
        h.offer("C", c)
        for levels in (Feedback(directory_ready=False), Feedback(hint_full=True)):
            h.use_feedback(levels)
            observed = await h.step(candidate=c if levels.directory_ready else None)
            assert observed.sink_c_hint is None
        h.feedback()
        observed = await h.step(sink=("C", c))
        assert observed.sink_c_hint == observed.response == c
        await h.settle()
    for source, index in (("A", 11), ("B", 12)):
        sink = h.task(source, index=index)
        h.offer(source, sink)
        observed = await h.step(sink=(source, sink))
        assert observed.sink_c_hint is None

    x, y = h.task("M", index=1, channel=1, opcode=8), h.task("M", index=2, sourceId=19)
    h.offer("M", x)
    await h.step(capture=x)
    h.offer("M", y)
    h.feedback(hint_full=True)
    for _ in range(3):
        observed = await h.step(candidate=x)
        assert observed.mshr_hint is None
    h.feedback()
    exchange = await h.step(old=x, capture=y)
    assert exchange.mshr_hint == exchange.response == x
    assert exchange.accepted == {"M": y.uid}
    handoff = await h.step(old=y)
    assert handoff.mshr_hint == handoff.response == y
    await h.finish()


@pytest.mark.scenario("S-STATUS")
async def test_status_addresses_and_phase_specific_qualification(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    await h.open_sinks()

    # These address sidebands are observed independently of valid. Sweep the
    # leaf widths with no offered task or parent address allocation.
    for bit in range(30):
        a_tag = 1 << bit
        a_set = 1 << (bit % 10)
        b_set = a_set ^ 0x3FF
        raw_b = h.task("B", index=b_set, tag=0xB1)
        h.feedback(a_tag=a_tag, a_set=a_set, invalid_payloads={"B": raw_b.fields})
        expected = ((0, 0), (0xB1, b_set), (a_tag, a_set), (0, 0))
        observed = await h.step(addresses=expected, empty=True)
        if bit == 29:
            truncated = (*expected[:2], (0, a_set), expected[3])
            with pytest.raises(AssertionError, match="status address truncation control"):
                RequestArbChecker().compare(
                    "status address truncation control", truncated, observed.status_addresses()
                )
        h.feedback()
        await h.step(addresses=((0, 0),) * 4, empty=True)

    a = h.task("A", index=44, tag=0x574, txChannel=1)
    inactive_b = h.task("B", index=20, tag=0xB1, txChannel=2)
    inactive_c = h.task("C", index=21, tag=0xC1, txChannel=3)
    invalid = {"B": inactive_b.fields, "C": inactive_c.fields}
    feedback = dict(invalid_payloads=invalid, a_tag=0xA1, a_set=12)
    addresses = ((0xC1, 21), (0xB1, 20), (0xA1, 12))
    h.feedback(**feedback)
    await h.step(addresses=(*addresses, (0, 0)))
    h.offer("A", a)
    h.feedback(**feedback, directory_ready=False)
    await h.step(addresses=(*addresses, (0, 0)))
    h.feedback(**feedback)
    await h.step(sink=("A", a), addresses=(*addresses, (0, 0)))
    await h.step()

    x = h.task("M", index=3, tag=0xD1, channel=1, opcode=8, txChannel=5)
    y = h.task("M", index=4, tag=0xD2, channel=2, txChannel=6)
    h.offer("M", x)
    await h.step(capture=x, addresses=(*addresses, (0, 0)))
    h.offer("M", y)
    h.feedback(**feedback, hint_full=True)
    for _ in range(3):
        await h.step(candidate=x, addresses=(*addresses, (0xD1, 3)))
    h.feedback(**feedback)
    exchanged = await h.step(old=x, capture=y, addresses=(*addresses, (0xD1, 3)))
    assert exchanged.status_addresses(after_edge=True) == (*addresses, (0xD2, 4))
    await h.step(old=y, addresses=(*addresses, (0xD2, 4)))
    await h.step()

    c = h.task("C", index=9, tag=0xC2, txChannel=6)
    b = h.task("B", index=10, tag=0xB2, txChannel=1)
    h.offer("C", c)
    h.offer("B", b)
    h.feedback(a_tag=0xA2, a_set=13, hint_full=True)
    for _ in range(3):
        await h.step(candidate=c, addresses=((0xC2, 9), (0xB2, 10), (0xA2, 13), (0xD2, 4)))
    h.feedback(a_tag=0xA2, a_set=13)
    await h.step(sink=("C", c))
    await h.step(sink=("B", b))
    await h.finish()


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_async_reset_clears_each_observable_prestate(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    for state in ("empty", "slot", "pipe", "both"):
        x = h.task("M", index=2, channel=1, opcode=1, mshrId=5, readProbeDataDown=1)
        y = h.task("M", index=2, sourceId=0x59)
        if state != "empty":
            h.offer("M", x)
            await h.step(capture=x)
        if state == "slot":
            h.feedback(hint_full=True)
            await h.step(candidate=x)
        if state == "pipe":
            await h.step(old=x, reads=(5, 5))
        if state == "both":
            h.offer("M", y)
            await h.step(old=x, capture=y, reads=(5, 5))
        h.feedback()
        await h.reset()
        if state == "slot":
            assert x.uid in request_arb_env.checker.cancelled
        if state in ("pipe", "both"):
            assert x.uid in request_arb_env.checker.completed
        if state == "both":
            assert y.uid in request_arb_env.checker.cancelled
        await h.step(empty=True)
        if state in ("slot", "both"):
            probe = h.task("M", index=7)
            h.offer("M", probe)
            for _ in range(2):
                observed = await h.step(empty=True)
                assert observed.offered_task("M") == probe
                assert observed.source_ready("M")
                assert observed.accepted == {}
            h.model.reset()
        await request_arb_env.release_reset()
        if state in ("slot", "both"):
            assert probe.uid in request_arb_env.checker.cancelled

        await h.step(empty=True)
        await h.step(empty=True)
        new = h.task("M", index=2)
        h.offer("M", new)
        await h.step(capture=new)
        await h.step(old=new)
        await h.settle()
    await h.finish()


@pytest.mark.scenario("S-RESET-OPEN")
async def test_sink_reopen_boundary_and_early_mshr(request_arb_env, request_arb_model):
    h = History(request_arb_env, request_arb_model)
    for source in "ABCA":
        await h.reset()
        await request_arb_env.release_reset()
        sink = h.task(source, index=3)
        h.offer(source, sink)
        if source == "A":
            early = h.task("M", index=0)
            h.offer("M", early)
            accepted = await h.step(capture=early)
            assert not accepted.source_ready("A", after_edge=True)
            await h.step(old=early)
        else:
            for _ in range(2):
                await h.step()
        for _ in range(3, 1023):
            await h.step()
        before = await h.step()
        assert not before.source_ready(source)
        assert not before.source_ready(source, after_edge=True)
        opening = await h.step()
        assert not opening.source_ready(source)
        assert opening.source_ready(source, after_edge=True)
        accepted = await h.step(sink=(source, sink))
        assert accepted.source_ready(source)
        assert accepted.cycle == opening.cycle + 1
        await h.settle()
    await h.finish()
