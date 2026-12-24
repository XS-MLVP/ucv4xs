"""Constrained-random real-DUT scenarios for IssueQueueVstd.

Every stimulus value comes from ``random.Random`` seeded with the same value the
fixture used to build the native DUT, so a requested ``RunToffee`` seed
reproduces the test. Expected values come from the producer history or the
fixed contract clauses (empty-fast capacity, age order, exact-match wakeup),
never from the sampled DUT output.
"""

import random

import pytest

from suites.backend.vec_region.testbenches.iq_vstd.transactions import Uop, Wakeup

FAST_CAP = 14


def _seed(native_seed):
    assert native_seed["applied"] == native_seed["requested"], (
        "fixture applied seed %r but request was %r"
        % (native_seed["applied"], native_seed["requested"])
    )
    assert native_seed["path"] in ("constructor", "xsp.XSeed"), (
        "unknown native seed path %r" % (native_seed["path"],)
    )
    return native_seed["requested"]


def _uop(rng, *, ready=0, psrc=None, forbidden=(), src_type=None):
    if psrc is None:
        choices = [value for value in range(1, 256) if value not in forbidden]
        psrc = choices[rng.randrange(len(choices))]
    if src_type is None:
        src_type = rng.randrange(16)
    return Uop.from_fields(
        {
            "fuType": rng.randrange(1 << 32),
            "opcode": rng.randrange(1 << 12),
            "src12Rev": rng.randrange(2),
            "srcType": src_type,
            "uopIdx": rng.randrange(8),
            "latency": rng.randrange(8),
            "robIdx_flag": rng.randrange(2),
            "robIdx_value": rng.randrange(256),
            "robIdx_isFormer": rng.randrange(2),
            "chanelIdx": rng.randrange(8),
            "psrc": psrc & 0xFF,
            "pdest": rng.randrange(256),
            "srcState": int(ready),
            "sqIdx_first_flag": rng.randrange(2),
            "sqIdx_second_flag": rng.randrange(2),
            "sqIdx_value": rng.randrange(64),
        }
    )


def _assert_issue(observation, uop):
    assert observation.issue.valid == 1, (
        "expected an issue for psrc=0x%02x but out_deq_0_valid was low"
        % (uop.psrc,)
    )
    expected = uop.issue_identity()
    actual = observation.issue.subset(expected)
    assert actual == expected, (
        "issue identity mismatch for psrc=0x%02x: expected %r actual %r"
        % (uop.psrc, expected, actual)
    )


async def _enqueue(env, uop, settle=2):
    acceptance = await env.offer(0, uop)
    assert acceptance.accepted is True, (
        "enqueue of psrc=0x%02x was not accepted" % (uop.psrc,)
    )
    if settle:
        await env.idle(settle)
    return acceptance


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-SINGLE")
@pytest.mark.scenario("S-ENQ-DUAL")
async def test_random_enqueue_payload(iq_vstd__env, iq_vstd__native_seed):
    env = iq_vstd__env
    native_seed = iq_vstd__native_seed
    rng = random.Random(_seed(native_seed))
    for _ in range(8):
        await env.reset()
        if rng.random() < 0.5:
            item = _uop(rng, ready=1)
            await env.offer(0, item)
            _assert_issue(await env.step(1), item)
        else:
            first = _uop(rng, ready=1)
            second = _uop(rng, ready=1, forbidden={first.psrc})
            await env.offer_dual(first, second)
            _assert_issue(await env.step(1), first)
            _assert_issue(await env.step(1), second)
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-CAPACITY-BOUNDARY")
async def test_random_capacity_occupancy(iq_vstd__env, iq_vstd__native_seed):
    env = iq_vstd__env
    native_seed = iq_vstd__native_seed
    rng = random.Random(_seed(native_seed))
    for _ in range(5):
        await env.reset()
        count = rng.randint(0, FAST_CAP)
        used = set()
        for _ in range(count):
            item = _uop(rng, ready=0, forbidden=used)
            used.add(item.psrc)
            await _enqueue(env, item)
        observation = await env.idle(1)
        expected = 1 if (FAST_CAP - count) >= 2 else 0
        assert observation.capacity == expected, (
            "free fast entries=%d expected capacity=%d actual=%d"
            % (FAST_CAP - count, expected, observation.capacity)
        )
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-OLDEST")
@pytest.mark.scenario("S-ISSUE-DUP-SUPPRESS")
async def test_random_issue_age_order(iq_vstd__env, iq_vstd__native_seed):
    env = iq_vstd__env
    native_seed = iq_vstd__native_seed
    rng = random.Random(_seed(native_seed))
    for _ in range(6):
        await env.reset()
        size = rng.randint(1, 8)
        uops = []
        used = set()
        for _ in range(size):
            item = _uop(rng, ready=0, src_type=1, forbidden=used)
            used.add(item.psrc)
            uops.append(item)
        for item in uops:
            await _enqueue(env, item)
        ready = sorted(rng.sample(range(size), rng.randint(0, size)))
        for slot, index in enumerate(ready):
            env.set_wakeup(
                Wakeup(kind="gp", index=slot, wen=1, pdest=uops[index].psrc)
            )
        try:
            for index in ready:
                _assert_issue(await env.step(1), uops[index])
            for _ in range(2):
                observation = await env.step(1)
                assert observation.issue.valid == 0, (
                    "issued or unready item reappeared after ready set %r"
                    % (ready,)
                )
        finally:
            for slot, index in enumerate(ready):
                env.clear_wakeup(
                    Wakeup(kind="gp", index=slot, wen=1, pdest=uops[index].psrc)
                )
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-WAKEUP-MATCH")
@pytest.mark.scenario("S-WAKEUP-NO-MATCH")
@pytest.mark.scenario("S-WAKEUP-LATCH")
async def test_random_wakeup_match(iq_vstd__env, iq_vstd__native_seed):
    env = iq_vstd__env
    native_seed = iq_vstd__native_seed
    rng = random.Random(_seed(native_seed))
    for _ in range(12):
        await env.reset()
        kind = rng.choice(("gp", "fp", "vp"))
        if kind == "gp":
            index = rng.randrange(8)
            delay = 0
            psrc = rng.randrange(1, 256)
        else:
            index = rng.randrange(7)
            delay = rng.randrange(4)
            psrc = rng.randrange(1, 256 if kind == "fp" else 128)
        match = rng.random() < 0.6
        if match:
            pdest = psrc
        elif kind == "vp":
            if rng.random() < 0.5:
                pdest = rng.randrange(128)
            else:
                pdest = (psrc ^ 0x01) & 0x7F
            if psrc < 128 and pdest == psrc:
                pdest = (psrc + 1) & 0x7F
        else:
            pdest = psrc ^ 0x01

        src_type = {"gp": 1, "fp": 2, "vp": 4}[kind]
        item = _uop(rng, ready=0, psrc=psrc, src_type=src_type)
        await _enqueue(env, item)
        observation = await env.wakeup(
            Wakeup(kind=kind, index=index, wen=1, pdest=pdest, delay=delay)
        )
        if not match:
            assert observation.issue.valid == 0, (
                "non-matching %s pdest=0x%02x woke psrc=0x%02x"
                % (kind, pdest, psrc)
            )
            continue
        _assert_issue(observation, item)
        if kind == "gp":
            assert observation.issue.fields["bypassSource_0_idx"] == index, (
                "gp match expected bypassSource_0_idx=%d actual=%d"
                % (index, observation.issue.fields["bypassSource_0_idx"])
            )
        else:
            assert observation.issue.fields["bypassDelay_0"] == delay, (
                "%s match expected bypassDelay_0=%d actual=%d"
                % (kind, delay, observation.issue.fields["bypassDelay_0"])
            )
    await env.finish()
