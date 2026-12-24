"""Constrained-random real-DUT scenarios for IssueQueueFaluFmulFdiv.

Each case derives its stimulus from ``random.Random(task_seed)`` where
``task_seed`` is the same value requested through ``RunToffee(seed=...)`` and
wired into the native ``+verilator+seed+<N>`` argv, so a targeted run and the
full selection replay identical stimulus.  Every expectation is reconstructed
from the test-side accepted history / confirmed contracts (never read from the
DUT egress); the DUT output is only compared against that independent result.

Randomness is only added where it enlarges a genuine input / history /
combination space (payload field space, accept-age permutations across slots and
arbitration, multi-port wakeup merging, flush tag subset, occupancy and timer
sequences).  Finite or deterministic scenarios stay covered by their directed
cases and are marked ``not-applicable`` in the stage evidence.
"""

from __future__ import annotations

import random

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.scenarios import (_dual_accept, accept_one, collect_valid, make_request,
                           not_ready_request, rob_values, wake_m2)

_CHANNELS = ("is0", "is1", "ex0", "ex1")


def _rand_ready_payload(rng: random.Random, tag: str, rob: int):
    """A width-legal, all-sources-ready payload over the confirmed field domain.

    ``fuType`` is restricted to the low 12 bits plus the confirmed ``[12]`` is
    added only where the FMA/M4 path is intentionally exercised; here the random
    caller leaves it out.  Bits ``[14]``/``[23]`` are known not to suppress an
    issue, so they are free to vary.  The three ``srcType`` nibbles vary over the
    0..7 exported bits; all three sources are marked ready so the entry is
    immediately issuable regardless of the (metadata) source type.
    """
    fu_type = (rng.randrange(1 << 12)
               | (rng.randrange(2) << 14)
               | (rng.randrange(2) << 23))
    return make_request(
        tag,
        fuType=fu_type,
        opcode=rng.randrange(1 << 12),
        src12Rev=rng.randrange(2),
        srcType_0=rng.randrange(8),
        srcType_1=rng.randrange(8),
        srcType_2=rng.randrange(8),
        uopIdx=rng.randrange(8),
        lastUop=rng.randrange(2),
        fpWen=rng.randrange(2),
        frm=rng.randrange(8),
        fflagsWen=rng.randrange(2),
        latency=rng.randrange(8),
        robIdx_flag=rng.randrange(2),
        robIdx_value=rob,
        robIdx_isFormer=rng.randrange(2),
        chanelIdx=rng.randrange(8),
        psrc_0=0x40 + rng.randrange(0x20),
        psrc_1=0x40 + rng.randrange(0x20),
        psrc_2=0x40 + rng.randrange(0x20),
        pdest=0x40 + rng.randrange(0x20),
        srcState_0=1,
        srcState_1=1,
        srcState_2=1,
    )


def _rob_tag_key(request) -> int:
    return int(request.robIdx_value)


def _check_payload_and_src_type(request, sample) -> None:
    """Independent direct-field + srcType bit-map comparison for one issue beat."""
    expected = request.direct_payload()
    actual = {name: int(sample.bits[name]) for name in expected}
    assert actual == expected, (
        f"direct payload mismatch for {request.tag}: "
        f"expected={expected} observed={actual}")
    for src in range(3):
        bits = getattr(request, f"srcType_{src}")
        assert sample.bits[f"gpRen_{src}"] == (bits >> 0) & 1
        assert sample.bits[f"fpRen_{src}"] == (bits >> 1) & 1
        assert sample.bits[f"vpRen_{src}"] == (bits >> 2) & 1
    assert sample.bits["src12Rev"] == request.src12Rev


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-01", "S-ENQ-02", "S-PAYLOAD-01", "S-OBS-01")
async def test_random_payload_issue_matches_input(iq_falu_fmul_fdiv__env, iq_falu_fmul_fdiv__task_seed):
    """Random payloads: dual accept then per-entry issue reproduce the input.

    S-ENQ-02: a randomly chosen pair of distinct ready entries is accepted on the
    same edge and both issue.  S-ENQ-01/S-PAYLOAD-01/S-OBS-01: several randomly
    built ready entries are accepted and, on their issue beat, their direct
    input-to-egress fields plus the ``srcType`` bit map / ``src12Rev`` passthrough
    equal the independently constructed request.  Completion: every accepted
    identity issues exactly once.
    """
    env = iq_falu_fmul_fdiv__env
    task_seed = iq_falu_fmul_fdiv__task_seed
    rng = random.Random(task_seed)
    async with env:
        dual_robs = rng.sample(range(0x80, 0xC0), 2)
        a = _rand_ready_payload(rng, "rand-dual-a", dual_robs[0])
        b = _rand_ready_payload(rng, "rand-dual-b", dual_robs[1])
        env.issue_monitor.clear()
        out_a, out_b = await _dual_accept(env, a, b)
        assert out_a.accepted is True and out_b.accepted is True
        assert env.current_occupancy() == 2
        await env.wait(4)
        fired = collect_valid(env)
        assert len(fired) == 2
        by_rob = {_rob_tag_key(req): req for req in (a, b)}
        assert sorted(rob_values(fired)) == sorted(by_rob)
        for sample in fired:
            _check_payload_and_src_type(by_rob[_rob_tag_key_sample(sample)], sample)

        used = set(dual_robs)
        for i in range(4):
            rob = rng.choice([v for v in range(0xC0, 0xF0) if v not in used])
            used.add(rob)
            request = _rand_ready_payload(rng, f"rand-single-{i}", rob)
            env.issue_monitor.clear()
            outcome = await env.request(request, slot=rng.randrange(2))
            assert outcome.accepted is True
            await env.wait(2)
            issued = collect_valid(env)
            assert len(issued) == 1, f"exactly one issue expected for {request.tag}"
            env.checker.check_issue(request, issued[0])
            _check_payload_and_src_type(request, issued[0])


def _rob_tag_key_sample(sample) -> int:
    return int(sample.bits["robIdx_value"])


@pytest.mark.random
@pytest.mark.scenario("S-ARB-01", "S-ARB-03", "S-WAKE-02")
async def test_random_arbitration_age_order(iq_falu_fmul_fdiv__env, iq_falu_fmul_fdiv__task_seed):
    """Random candidates wake together: one issue per edge in accept-age order.

    S-ARB-01/S-ARB-03: ``n`` (2..4) not-ready entries sharing one source are
    accepted in a random order / slot assignment; S-WAKE-02: one randomly chosen
    ``fpWbM2Vec`` port hit readies all of them.  Independent expected: each edge
    carries at most one issue and the issue order equals the accept-age order,
    which is not a fixed physical index.
    """
    env = iq_falu_fmul_fdiv__env
    task_seed = iq_falu_fmul_fdiv__task_seed
    rng = random.Random(task_seed ^ 0x5A5A)
    async with env:
        n = rng.randint(2, 4)
        accept_age = rng.sample(range(0x10, 0x60), n)
        psrc0 = 0x60
        for i, rob in enumerate(accept_age):
            request = not_ready_request(f"rand-arb-{i}", rob, psrc0=psrc0,
                                        pdest=0x40 + i)
            await accept_one(env, request, slot=rng.randrange(2))
        assert env.current_occupancy() == n

        env.issue_monitor.clear()
        port = rng.randrange(7)
        await wake_m2(env, index=port, pdest=psrc0, edges=1)
        await env.wait(n + 6)
        fired = collect_valid(env)
        assert rob_values(fired) == accept_age, "issue order must follow accept age"
        assert len(fired) == n, "every candidate issues exactly once"


@pytest.mark.random
@pytest.mark.scenario("S-WAKE-01", "S-WAKE-04")
async def test_random_multi_port_wakeup_merge(iq_falu_fmul_fdiv__env, iq_falu_fmul_fdiv__task_seed):
    """Random multi-port same-edge wakeup: every hit source readies, one issue.

    S-WAKE-01/S-WAKE-04: an FMA-class entry holds all three float sources not
    ready.  On one edge three randomly chosen ``fpWbM2Vec`` ports hit sources
    0/1/2, one non-selected M2 port duplicates the source-2 hit, and a random
    ``fpWbM4Vec`` port also hits source 2.  Independent expected: the OR of the
    hits readies every source, so the entry issues exactly once and the entry is
    not double-counted.
    """
    env = iq_falu_fmul_fdiv__env
    task_seed = iq_falu_fmul_fdiv__task_seed
    rng = random.Random(task_seed ^ 0x1234)
    async with env:
        request = make_request(
            "rand-mp", robIdx_value=0x71, pdest=0x31,
            fuType=(1 << 12), opcode=(1 << 5),
            psrc_0=0x50, psrc_1=0x51, psrc_2=0x52,
            srcState_0=0, srcState_1=0, srcState_2=0)
        env.issue_monitor.clear()
        outcome = await env.request(request)
        assert outcome.accepted is True
        await env.wait(1)
        assert collect_valid(env) == [], "all sources not ready at first"

        source_ports = rng.sample(range(7), 3)
        dup_port = rng.choice([p for p in range(7) if p != source_ports[2]])
        m4_port = rng.randrange(7)
        env.pin_bank.set_wakeup("fpWbM2Vec", source_ports[0], wen=1, pdest=0x50)
        env.pin_bank.set_wakeup("fpWbM2Vec", source_ports[1], wen=1, pdest=0x51)
        env.pin_bank.set_wakeup("fpWbM2Vec", source_ports[2], wen=1, pdest=0x52)
        env.pin_bank.set_wakeup("fpWbM2Vec", dup_port, wen=1, pdest=0x52)
        env.pin_bank.set_wakeup("fpWbM4Vec", m4_port, wen=1, pdest=0x52,
                                is_load=rng.randrange(2))
        try:
            await env.wait(1)
        finally:
            for port in set(source_ports) | {dup_port}:
                env.pin_bank.clear_wakeup("fpWbM2Vec", port)
            env.pin_bank.clear_wakeup("fpWbM4Vec", m4_port)
        await env.wait(3)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x71]
        assert env.current_occupancy() == 1, "multi-port merge must not double count"


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-01", "S-FLUSH-03")
async def test_random_flush_subset_survives(iq_falu_fmul_fdiv__env, iq_falu_fmul_fdiv__task_seed):
    """Random flush tag: only the strictly-newer resident entries are invalidated.

    S-FLUSH-01/S-FLUSH-03: ``m`` (3..5) distinct not-ready residents with small,
    non-wrapping ROB values 0x10..0x17, accepted in a random order.  A random
    resident value is used as the flush tag at ``level=0`` (same flag/former).
    Independent expected from the confirmed older/newer relation: residents with
    ``rob_value <= tag`` survive (accept age preserved) and issue once after a
    wake; strictly-newer residents never issue.  ``level``/``isFormer``
    containment stays ``OPEN-FLUSH-01`` and is not relied on beyond level=0.
    """
    env = iq_falu_fmul_fdiv__env
    task_seed = iq_falu_fmul_fdiv__task_seed
    rng = random.Random(task_seed ^ 0xF1F1)
    async with env:
        m = rng.randint(3, 5)
        accept_age = rng.sample(range(0x10, 0x18), m)
        for i, rob in enumerate(accept_age):
            await accept_one(
                env, not_ready_request(f"rand-flush-{i}", rob, pdest=0x40 + i),
                slot=i % 2)
        assert env.current_occupancy() == m

        tag = rng.choice(accept_age)
        await env.flush(level=0, rob_flag=0, rob_value=tag, rob_is_former=0,
                        cycles=1)
        await env.wait(1)
        survivors = [rob for rob in accept_age if rob <= tag]
        assert env.current_occupancy() == len(survivors)

        env.issue_monitor.clear()
        await wake_m2(env, index=rng.randrange(7), pdest=0x60, edges=1)
        await env.wait(len(survivors) + 6)
        assert rob_values(collect_valid(env)) == survivors


@pytest.mark.random
@pytest.mark.scenario("S-CAP-02", "S-RESP-01", "S-RESP-04")
async def test_random_capacity_and_success_release(iq_falu_fmul_fdiv__env, iq_falu_fmul_fdiv__task_seed):
    """Random live-set size: occupancy, timer self-stability and success release.

    S-CAP-02: ``n`` (1..6) ready entries are accepted; after each accept
    ``out_validNum`` equals the accepted count (the test-side model) and, after
    the batch, every identity issues exactly once.  S-RESP-04: a random idle
    window does not self-release an issued entry.  S-RESP-01: success on every
    channel drains the issued target set monotonically to zero within a bound and
    no released identity re-issues.
    """
    env = iq_falu_fmul_fdiv__env
    task_seed = iq_falu_fmul_fdiv__task_seed
    rng = random.Random(task_seed ^ 0xC0DE)
    async with env:
        n = rng.randint(1, 6)
        robs = rng.sample(range(0x10, 0x60), n)
        env.issue_monitor.clear()
        for i in range(n):
            request = make_request(
                f"rand-cap-{i}", robIdx_value=robs[i], pdest=0x40 + i,
                psrc_0=0x60 + i, psrc_1=0x70 + i, psrc_2=0x80 + i)
            outcome = await env.request(request, slot=rng.randrange(2))
            assert outcome.accepted is True
            assert env.current_occupancy() == i + 1
            assert env.current_occupancy() == env.model.occupancy()
        await env.wait(n + 6)
        fired = collect_valid(env)
        assert len(fired) == n
        assert sorted(rob_values(fired)) == sorted(robs)

        idle = rng.randint(0, 6)
        if idle:
            env.issue_monitor.clear()
            for _ in range(idle):
                await env.wait(1)
                assert env.current_occupancy() == n, "issued timer must not self-release"
            assert collect_valid(env) == []

        released = 0
        for _ in range(n + 4):
            before = env.current_occupancy()
            if before == 0:
                break
            for channel in _CHANNELS:
                env.pin_bank.set_response(channel, success=1)
            try:
                await env.wait(1)
            finally:
                for channel in _CHANNELS:
                    env.pin_bank.clear_response(channel)
            await env.wait(1)
            after = env.current_occupancy()
            assert after <= before, "success completion must only release"
            released += before - after
        assert env.current_occupancy() == 0
        assert released == n, "every issued identity must be released exactly once"
