"""Constrained-random scenario tests for the IssueQueueFaluFmulFcvtFcmp DUT.

These cases widen only the input/history/combination space of scenarios whose
behaviour is legal over a large field, age, lane, robIdx or reservation space.
They do not replace the directed scenario tests and do not fabricate new
oracles: every expected value still comes from the recorded input history plus
the accepted contract (``env.oracle``), never from a DUT output.

Randomisation is driven by the ``seed`` fixture, i.e. the run seed requested
through ``RunToffee`` and declared by the fixture in the run receipt. The frozen
RTL has no ``$random``, so the seed is the only stimulus-randomisation input; it
feeds a private ``random.Random`` per case, making a run reproducible from the
requested seed (the receipt alone does not prove native argv, but here the
requested seed is the generator input).

Oracle summary per case:

* dual enqueue    - input-history identities accepted in one cycle;
* wakeup lanes    - independent per-lane ``wen & pdest == psrc`` readiness;
* wakeup miss     - an off-target broadcast never readies a source;
* load dependency - the injected ``loadDependency`` vector of the last-woken
                    source exported on the emission cycle;
* age order       - enqueue-history order (all counted items fit the fast body);
* payload fields  - per-field input-history identity;
* flush robIdx    - the independent ``flush_hits`` predicate;
* wbbusy          - the independent reservation formula;
* response mix    - ``srcCancel`` never releases; exactly one ``success`` phase
                    releases the item (single-phase unique-hit invariant).
"""

import random

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import (
    flush_hit_items,
    identity,
    sources,
    waiting_item,
)
from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.transactions import DEQ_IDENTITY_FIELDS, deq_identity


pytestmark = [pytest.mark.random]


def _rng(seed, name):
    """Deterministic generator derived from the requested run seed."""
    return random.Random(f"{seed}:{name}")


def _new_item(rng, slot, *, shared=None, **overrides):
    """One legal waiting item with a disjoint source block per slot.

    ``srcState``/``srcType`` stay at the legal waiting baseline from
    ``waiting_item`` so the item is only readied by an explicit matching wakeup.
    """
    base = 40 + 6 * int(slot)
    fields = {
        "robIdx_value": rng.randrange(0, 256),
        "robIdx_flag": rng.randrange(0, 2),
        "robIdx_isFormer": rng.randrange(0, 2),
        "psrc_0": base if shared is None else int(shared),
        "psrc_1": base + 1,
        "psrc_2": base + 2,
        "opcode": rng.randrange(0, 1 << 12),
        "uopIdx": rng.randrange(0, 8),
        "chanelIdx": rng.randrange(0, 8),
        "pdest": rng.randrange(0, 256),
        "fuType": rng.choice((0x00000004, 0x00000010, 0x00000000)),
        "latency": rng.randrange(0, 8),
        "gpWen": rng.randrange(0, 2),
        "fpWen": rng.randrange(0, 2),
        "fflagsWen": rng.randrange(0, 2),
        "src12Rev": rng.randrange(0, 2),
        "frm": rng.randrange(0, 8),
    }
    fields.update(overrides)
    return waiting_item(**fields)


async def _wake_item(env, rng, payload):
    """Ready all three sources of one item via M2 on random independent lanes."""
    for source in sources(payload):
        await env.wakeup("m2", rng.randrange(0, 7), pdest=source)


def _emission_snapshot(env, txn, start=0):
    for snapshot in reversed(env.history[start:]):
        if snapshot.deq_valid() and deq_identity(snapshot.deq) == txn.identity():
            return snapshot
    return None


@pytest.mark.scenario("S-ENQ-DUAL")
async def test_random_enq_dual_identities(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """Two distinct payloads accepted in one cycle both emit with their own
    identity; same-cycle channel order is not asserted, only the identity set."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "enq_dual")
    print(f"[random] test=enq_dual seed={seed}")
    for _ in range(6):
        await env.reset()
        first = _new_item(rng, 0)
        second = _new_item(rng, 1)
        txn0, txn1 = await env.offer_pair(first, second)
        assert txn0.accepted is True and txn1.accepted is True
        settled = await env.cycle(1)
        assert settled.valid_num() == 2, (
            f"dual accept: expected 2 occupants, observed {settled.valid_num()}"
        )
        await _wake_item(env, rng, first)
        await _wake_item(env, rng, second)
        emitted = {
            (await env.wait_issue(after=0, timeout_cycles=32)).identity(),
            (await env.wait_issue(after=1, timeout_cycles=32)).identity(),
        }
        assert emitted == {identity(first), identity(second)}, (
            f"dual identities: expected {identity(first)} and {identity(second)}, "
            f"observed {emitted}"
        )
        await env.cycle(2)
        assert env.issue_count() == 2


@pytest.mark.scenario("S-WAKEUP-MULTILANE", "S-WAKEUP-HIT")
async def test_random_wakeup_lane_combinations(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """A shared source broadcast on several random lanes readies every item once
    and the items emit in enqueue (age) order with no duplicate."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "wakeup_lanes")
    print(f"[random] test=wakeup_lanes seed={seed}")
    for _ in range(6):
        await env.reset()
        count = rng.randrange(2, 5)
        shared = 240
        items = [_new_item(rng, slot, shared=shared) for slot in range(count)]
        for payload in items:
            assert (await env.offer(0, **payload)).accepted is True
        await env.cycle(1)
        for payload in items:
            src = sources(payload)
            await env.wakeup("m2", rng.randrange(0, 7), pdest=src[1])
            await env.wakeup("m2", rng.randrange(0, 7), pdest=src[2])
        lanes = rng.sample(range(0, 7), rng.randrange(2, 5))
        await env.compose_cycle(
            wakeups=[("m2", lane, shared, {}) for lane in lanes]
        )
        emitted = [
            (await env.wait_issue(after=index, timeout_cycles=32)).identity()
            for index in range(count)
        ]
        assert emitted == [identity(payload) for payload in items], (
            f"lane-combination emission order/identity wrong: {emitted}"
        )
        await env.cycle(2)
        assert env.issue_count() == count


@pytest.mark.scenario("S-WAKEUP-MISS")
async def test_random_wakeup_miss_no_false_ready(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """Random off-target broadcasts never ready the item; a later matching
    wakeup does, and only then does the item emit."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "wakeup_miss")
    print(f"[random] test=wakeup_miss seed={seed}")
    for _ in range(6):
        await env.reset()
        payload = _new_item(rng, 0)
        assert (await env.offer(0, **payload)).accepted is True
        targets = set(sources(payload))
        for _ in range(rng.randrange(2, 5)):
            pdest = rng.randrange(0, 256)
            while pdest in targets:
                pdest = rng.randrange(0, 256)
            await env.wakeup("m2", rng.randrange(0, 7), pdest=pdest)
        for _ in range(2):
            snapshot = await env.cycle(1)
            assert snapshot.deq_valid() is False, (
                "off-target wakeup produced a false emission"
            )
            assert env.issue_count() == 0
        await _wake_item(env, rng, payload)
        issued = await env.wait_issue(after=0, timeout_cycles=32)
        assert issued.identity() == identity(payload)


@pytest.mark.scenario("S-WAKEUP-LOADDEP")
async def test_random_wakeup_loaddep_vectors(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """Random 3x2-bit ``loadDependency`` vectors on the last-woken source are
    exported field-by-field on the emission cycle."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "wakeup_loaddep")
    print(f"[random] test=wakeup_loaddep seed={seed}")
    for _ in range(6):
        await env.reset()
        payload = _new_item(rng, 0)
        assert (await env.offer(0, **payload)).accepted is True
        await env.cycle(1)
        src = sources(payload)
        await env.wakeup(
            "m2", rng.randrange(0, 7), pdest=src[0],
            loadDependency=tuple(rng.randrange(0, 4) for _ in range(3)),
        )
        await env.wakeup(
            "m2", rng.randrange(0, 7), pdest=src[1],
            loadDependency=tuple(rng.randrange(0, 4) for _ in range(3)),
        )
        last_dep = tuple(rng.randrange(0, 4) for _ in range(3))
        mark = len(env.history)
        await env.wakeup(
            "m2", rng.randrange(0, 7), pdest=src[2], loadDependency=last_dep
        )
        issued = await env.wait_issue(after=0, timeout_cycles=32)
        assert issued.identity() == identity(payload)
        emission = _emission_snapshot(env, issued, start=mark)
        assert emission is not None, "no sampled emission cycle for the issued id"
        for component, value in enumerate(last_dep):
            field = f"loadDependency_2_{component}"
            observed = int(emission.deq.get(field, 0))
            assert observed == value, (
                f"{field}: expected {value}, observed {observed}"
            )


@pytest.mark.scenario("S-ISSUE-OLDEST-MULTI", "S-ISSUE-DEQ-VALID")
async def test_random_issue_age_order(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """A random number of items becomes ready on one shared broadcast and emits
    in enqueue order; deq.valid is low before the broadcast and after the drain
    and exactly ``count`` emissions occur (no false/missed valid)."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "issue_age")
    print(f"[random] test=issue_age seed={seed}")
    for _ in range(6):
        await env.reset()
        count = rng.randrange(2, 6)
        shared = 241
        items = [_new_item(rng, slot, shared=shared) for slot in range(count)]
        for payload in items:
            assert (await env.offer(0, **payload)).accepted is True
        for _ in range(2):
            snapshot = await env.cycle(1)
            assert snapshot.deq_valid() is False, "false deq.valid with no ready source"
            assert env.issue_count() == 0
        for payload in items:
            src = sources(payload)
            await env.wakeup("m2", rng.randrange(0, 7), pdest=src[1])
            await env.wakeup("m2", rng.randrange(0, 7), pdest=src[2])
        await env.wakeup("m2", rng.randrange(0, 7), pdest=shared)
        emitted = [
            (await env.wait_issue(after=index, timeout_cycles=32)).identity()
            for index in range(count)
        ]
        assert emitted == [identity(payload) for payload in items], (
            f"age order wrong: expected {[identity(p) for p in items]}, got {emitted}"
        )
        for _ in range(2):
            snapshot = await env.cycle(1)
            assert snapshot.deq_valid() is False, "deq.valid stayed high after drain"
        assert env.issue_count() == count


@pytest.mark.scenario("S-ISSUE-PAYLOAD-FIELDS", "S-ISSUE-SINGLE")
async def test_random_payload_fields(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """A single item with random exported identity fields emits with every field
    equal to its input history."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "payload_fields")
    print(f"[random] test=payload_fields seed={seed}")
    for _ in range(8):
        await env.reset()
        payload = _new_item(rng, 0)
        assert (await env.offer(0, **payload)).accepted is True
        await env.cycle(1)
        mark = len(env.history)
        await _wake_item(env, rng, payload)
        issued = await env.wait_issue(after=0, timeout_cycles=32)
        assert issued.identity() == identity(payload)
        emission = _emission_snapshot(env, issued, start=mark)
        assert emission is not None, "no sampled emission cycle for the issued id"
        for name in DEQ_IDENTITY_FIELDS:
            expected = int(payload[name])
            observed = int(emission.deq.get(name, 0))
            assert observed == expected, (
                f"deq.{name}: expected {expected}, observed {observed}"
            )


@pytest.mark.scenario("S-FLUSH-HIT", "S-FLUSH-MISS")
async def test_random_flush_robidx(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """A random robIdx clear point over a random queue clears exactly the items
    matched by the independent predicate; survivors emit, hits never do."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "flush_robidx")
    print(f"[random] test=flush_robidx seed={seed}")
    for _ in range(8):
        await env.reset()
        count = rng.randrange(2, 6)
        items = [_new_item(rng, slot) for slot in range(count)]
        for payload in items:
            assert (await env.offer(0, **payload)).accepted is True
        settled = await env.cycle(1)
        assert settled.valid_num() == count, (
            f"setup occupancy: expected {count}, observed {settled.valid_num()}"
        )
        flush_kwargs = dict(
            level=rng.randrange(0, 2),
            robIdx_flag=rng.randrange(0, 2),
            robIdx_value=rng.randrange(0, 256),
            robIdx_isFormer=rng.randrange(0, 2),
        )
        hits = flush_hit_items(items, **flush_kwargs)
        survivors = [payload for payload in items if payload not in hits]
        await env.flush(**flush_kwargs)
        env.checker.record_flush(len(hits))
        after = await env.cycle(1)
        assert after.valid_num() == len(survivors), (
            f"flush {flush_kwargs}: expected {len(survivors)} survivors, "
            f"observed {after.valid_num()}"
        )
        for payload in survivors:
            await _wake_item(env, rng, payload)
        emitted = [
            (await env.wait_issue(after=index, timeout_cycles=32)).identity()
            for index in range(len(survivors))
        ]
        assert emitted == [identity(payload) for payload in survivors], (
            f"survivor order wrong: {emitted}"
        )
        hit_ids = {identity(payload) for payload in hits}
        assert not (hit_ids & {txn.identity() for txn in env.checker.issued}), (
            "a flushed item was emitted"
        )
        await env.cycle(2)
        assert env.issue_count() == len(survivors)


@pytest.mark.scenario(
    "S-WBBUSY-INT", "S-WBBUSY-FP", "S-WBBUSY-GPWEN-ABSENT", "S-WBBUSY-BIT14-SET"
)
async def test_random_wbbusy_reservation(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """Random gpWen/fpWen/fuType[14]/latency combinations follow the independent
    writeback-busy reservation formula on the emission cycle."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "wbbusy")
    print(f"[random] test=wbbusy seed={seed}")
    for _ in range(10):
        await env.reset()
        gp_wen = rng.randrange(0, 2)
        fp_wen = rng.randrange(0, 2)
        bit14 = rng.randrange(0, 2)
        latency = rng.randrange(0, 8)
        fu_type = (0x00004000 if bit14 else 0x00000000) | 0x00000004
        payload = _new_item(
            rng, 0, fuType=fu_type, gpWen=gp_wen, fpWen=fp_wen, latency=latency
        )
        assert (await env.offer(0, **payload)).accepted is True
        mark = len(env.history)
        await _wake_item(env, rng, payload)
        issued = await env.wait_issue(after=0, timeout_cycles=32)
        emission = _emission_snapshot(env, issued, start=mark)
        assert emission is not None, "no sampled emission cycle for the issued id"
        expected_int = 1 if (gp_wen and not bit14) else 0
        expected_fp = 1 if not bit14 else 0
        reserve_bits = (latency + 3) & 0xF
        assert int(emission.wb_busy_int.get("valid", 0)) == expected_int, (
            f"int valid: gpWen={gp_wen} bit14={bit14}"
        )
        assert int(emission.wb_busy_fp.get("valid", 0)) == expected_fp, (
            f"fp valid: bit14={bit14}"
        )
        assert int(emission.wb_busy_int.get("bits", 0)) == (
            reserve_bits if expected_int else 0
        )
        assert int(emission.wb_busy_fp.get("bits", 0)) == (
            reserve_bits if expected_fp else 0
        )


@pytest.mark.scenario("S-RESP-SUCCESS", "S-RESP-SRCCANCEL")
async def test_random_response_type_mix(iq_falu_fmul_fcvt_fcmp__env, iq_falu_fmul_fcvt_fcmp__seed):
    """Random response-type/phase order: ``srcCancel`` never releases an issued
    item, and exactly one ``success`` phase releases it once, with no re-emission
    and no phantom occupancy afterwards."""
    env = iq_falu_fmul_fcvt_fcmp__env
    seed = iq_falu_fmul_fcvt_fcmp__seed
    rng = _rng(seed, "response_mix")
    print(f"[random] test=response_mix seed={seed}")
    phases = ("is0", "is1", "ex0", "ex1")
    for _ in range(4):
        await env.reset()
        payload = _new_item(rng, 0)
        assert (await env.offer(0, **payload)).accepted is True
        await _wake_item(env, rng, payload)
        issued = await env.wait_issue(after=0, timeout_cycles=32)
        assert issued.identity() == identity(payload)
        await env.cycle(1)
        occupied = env.latest.valid_num()
        assert occupied == 1
        order = list(phases)
        rng.shuffle(order)
        for phase in order:
            await env.respond(phase, "srccancel", src=rng.randrange(0, 3))
            check = await env.cycle(1)
            assert check.valid_num() == occupied, (
                f"srcCancel on {phase} released the issued item"
            )
            assert env.issue_count() == 1
        rng.shuffle(order)
        releases = 0
        for phase in order:
            await env.respond(phase, "success")
            check = await env.cycle(1)
            if check.valid_num() == 0:
                releases += 1
                break
        assert releases == 1, "matched success did not release exactly once"
        for _ in range(3):
            check = await env.cycle(1)
            assert check.valid_num() == 0, "phantom occupancy after release"
            assert check.deq_valid() is False, "re-emission after release"
        assert env.issue_count() == 1
