"""Constrained-random scenarios for the IssueQueueVialu_1 native DUT.

Each case drives the real transaction API only.  Expected values come from the
input request history (``EnqUop.issue_expectation``), the verification contract
(port acceptance and oldest-first selection) and an independent FIFO age model;
the DUT output is only ever the actual side of a comparison.  These cases add
legal field-value and enqueue-history variation to the directed scenarios; they
do not relax any expected value or replace the directed boundary combinations.

The seed is the runner-requested seed wired through the ``ut_seed`` fixture, so
a targeted ``RunToffee(seed=...)`` and the full regression draw the same
sequences and can be reconciled by nodeid.
"""

import random

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_1.transactions import BusyRead, EnqUop

SUPPRESS_LATENCY = 1


def _random_uop(rng, **overrides):
    """Build one random but width-legal request with all sources ready."""
    values = dict(
        fu_type=rng.getrandbits(32),
        opcode=rng.randrange(1 << 12),
        vm=rng.getrandbits(1),
        src12_rev=rng.getrandbits(1),
        vtype_illegal=rng.getrandbits(1),
        vtype_vma=rng.getrandbits(1),
        vtype_vta=rng.getrandbits(1),
        vtype_vsew=rng.randrange(1 << 3),
        vtype_vlmul=rng.randrange(1 << 3),
        src_type=tuple(rng.randrange(1 << 3) for _ in range(3)),
        v0_ren=rng.getrandbits(1),
        vl_ren=rng.getrandbits(1),
        uop_idx=rng.randrange(1 << 3),
        vp_wen=rng.getrandbits(1),
        v0_wen=rng.getrandbits(1),
        sel_imm=rng.randrange(1 << 4),
        imm=rng.getrandbits(32),
        vxsat_wen=rng.getrandbits(1),
        latency=rng.randrange(1 << 3),
        rob_idx_flag=rng.getrandbits(1),
        rob_idx_value=rng.randrange(1 << 8),
        rob_idx_is_former=rng.getrandbits(1),
        chanel_idx=rng.randrange(1 << 3),
        psrc=tuple(rng.randrange(1 << 8) for _ in range(3)),
        psrc_v0=rng.randrange(1 << 5),
        psrc_vl=rng.randrange(1 << 5),
        pdest=rng.randrange(1 << 8),
        pdest_v0=rng.randrange(1 << 5),
        src_state=(1, 1, 1),
        src_state_v0=1,
        src_state_vl=1,
    )
    values.update(overrides)
    return EnqUop(**values)


def _suppressed_uop(rng, rob_idx_value):
    """A distinguishable, ready uop held off issue by the vp busy-table bit.

    The busy-table suppression is only observed for an entry that declares the
    vector source lanes and enables vp/v0 reads, so those readiness-wiring fields
    mirror the directed ``_suppressed_uop`` shape while the identity fields
    (payload, ROB index, indices) stay random.
    """
    return _random_uop(
        rng,
        fu_type=0x1,
        rob_idx_value=rob_idx_value,
        src_type=(0x7, 0x7, 0x7),
        v0_ren=1,
        vl_ren=1,
        src_state=(1, 1, 1),
        src_state_v0=1,
        src_state_vl=1,
        vp_wen=1,
        v0_wen=0,
        latency=SUPPRESS_LATENCY,
    )


def _busy_vp(latency=SUPPRESS_LATENCY):
    return BusyRead(vp=1 << (latency + 4))


def _issue_one(env, port, uid, uop):
    """Offer, latch the presented issue, then release it with an is0 success."""
    env.checker.record_offer(uid, uop)
    inputs = {f"enq{port}": uop}
    _, post = env.step_cycle(**inputs)
    env.checker.record_accept(uid)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue(uid, post.issue)
    env.step_cycle()
    pre, post = env.respond(uid, slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released entry must not issue again")
    return pre, post


@pytest.mark.random
@pytest.mark.scenario("SC-ISSUE-PAYLOAD", "SC-ENQ-PORT0", "SC-ENQ-PORT1")
def test_random_issue_payload(iq_vialu_1__env, iq_vialu_1__ut_seed):
    """Random legal payload fields must reach issue.req_0 unchanged.

    Legal stimulus: accept one ready request whose exported fields are chosen at
    random inside the frozen port widths, on a randomly chosen enqueue port.
    Independent expected: every observable issue field equals the input history
    mapping (``EnqUop.issue_expectation``); ``imm`` is only the low five bits and
    its high 27 bits remain OBS-IMM.  Completion: the identity issues once and is
    released exactly once before the next trial.
    """
    env = iq_vialu_1__env
    ut_seed = iq_vialu_1__ut_seed
    rng = random.Random(ut_seed ^ 0x5041594C)
    env.reset()
    for trial in range(6):
        uid = f"p{trial}"
        uop = _random_uop(rng)
        port = rng.randrange(2)
        _issue_one(env, port, uid, uop)
    env.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-AGE-ORDER-A", "SC-AGE-ORDER-B", "SC-OCC-PARTIAL")
def test_random_age_order(iq_vialu_1__env, iq_vialu_1__ut_seed):
    """A random legal enqueue history must issue oldest-first.

    Legal stimulus: accept two or three distinguishable ready entries one per
    edge on random ports, holding the vp busy-table bit so no entry issues while
    the history is built; then drop the busy bit and drain.
    Independent expected: an independent FIFO age model selects the first
    enqueued entry, then the next, monotonically; occupancy matches the accepted
    count and reaches zero.  Completion: every accepted identity is issued and
    released exactly once.
    """
    env = iq_vialu_1__env
    ut_seed = iq_vialu_1__ut_seed
    rng = random.Random(ut_seed ^ 0x414745)
    count = rng.choice([2, 3])
    busy = _busy_vp()
    env.reset()

    entries = []
    used_rob = set()
    for index in range(count):
        rob = rng.randrange(1 << 8)
        while rob in used_rob:
            rob = (rob + 1) % (1 << 8)
        used_rob.add(rob)
        uid = f"a{index}"
        uop = _suppressed_uop(rng, rob)
        port = rng.randrange(2)
        env.checker.record_offer(uid, uop)
        inputs = {"busy_read": busy}
        inputs[f"enq{port}"] = uop
        _, post = env.step_cycle(**inputs)
        env.checker.record_accept(uid)
        env.checker.expect_status(post.status, occupancy=index + 1, can_accept=1)
        env.checker.expect_no_issue(post.issue, "busy table suppresses while filling")
        env.step_cycle(busy_read=busy)
        env.checker.expect_status(
            env.observe().status, occupancy=index + 1, can_accept=1
        )
        entries.append(uid)

    env.step_cycle(busy_read=busy)

    pre = env.drive_cycle()
    env.checker.expect_issue(entries[0], pre.issue)
    env.commit()

    for index, uid in enumerate(entries):
        remaining = count - (index + 1)
        pre, post = env.respond(uid, slot=0, success=True, consumed=True)
        env.checker.expect_status(post.status, occupancy=remaining, can_accept=1)
        if remaining:
            env.checker.expect_issue(entries[index + 1], pre.issue)
        else:
            env.checker.expect_no_issue(post.issue, "all ordered entries released")
    env.finish()


@pytest.mark.random
@pytest.mark.scenario(
    "SC-RESP-SUCCESS-IS0",
    "SC-RESP-SUCCESS-IS1",
    "SC-RESP-FAIL-IS0",
    "SC-RESP-FAIL-IS1",
)
def test_random_response_window(iq_vialu_1__env, iq_vialu_1__ut_seed):
    """Random slot and success/fail result must follow the timer window.

    Legal stimulus: issue one random ready entry, wait the slots needed for the
    current timer (0 for is0, 1 for is1), then present a response on that slot
    with a randomly chosen success or fail result.
    Independent expected: success at the matching window releases the entry;
    fail only clears issued/timer, keeps occupancy and re-presents the identity,
    which a later is0 success then releases.  Completion: reached zero occupancy
    and no issue for every trial.
    """
    env = iq_vialu_1__env
    ut_seed = iq_vialu_1__ut_seed
    rng = random.Random(ut_seed ^ 0x52455350)
    env.reset()
    for trial in range(4):
        slot = rng.randrange(2)
        succeed = rng.getrandbits(1) == 1
        uid = f"r{trial}"
        uop = _random_uop(rng)
        env.checker.record_offer(uid, uop)
        _, post = env.step_cycle(enq0=uop)
        env.checker.record_accept(uid)
        env.checker.expect_status(post.status, occupancy=1, can_accept=1)
        env.checker.expect_issue(uid, post.issue)
        for _ in range(slot + 1):
            env.step_cycle()

        if succeed:
            pre, post = env.respond(uid, slot=slot, success=True, consumed=True)
            env.checker.expect_status(post.status, occupancy=0, can_accept=1)
            env.checker.expect_no_issue(post.issue, "released by success")
        else:
            pre, post = env.respond(uid, slot=slot, success=False, consumed=True)
            env.checker.expect_status(post.status, occupancy=1, can_accept=1)
            env.checker.expect_issue(uid, post.issue)
            env.step_cycle()
            pre, post = env.respond(uid, slot=0, success=True, consumed=True)
            env.checker.expect_status(post.status, occupancy=0, can_accept=1)
            env.checker.expect_no_issue(post.issue, "released after re-arm")
    env.finish()
