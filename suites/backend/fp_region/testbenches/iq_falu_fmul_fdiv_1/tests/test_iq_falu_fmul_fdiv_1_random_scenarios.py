"""Constrained-random real-DUT cases for the IssueQueueFaluFmulFdiv_1 spec.

Only the scenarios whose input/history space is genuinely large use random
sampling here: the exported payload field space (S-DEQ-PAYLOAD) and the
long-latency occupancy/no-repeat window (S-DEQ-NOREPEAT).  Every case derives
its stimulus deterministically from the runner-requested native seed
(``toffee_ut_seed``) through a local ``random.Random`` instance, then compares
each issued payload against the recorded input history plus the documented
``P-*`` rules.  These cases widen the space; they do not replace the directed
boundary/priority cases and they never read DUT internal state.
"""

import random

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.transactions import EnqRequest, Response, flatten


def _declared_seed(request):
    """Return the seed the native fixture actually declared for this node."""
    properties = dict(request.node.user_properties)
    declared = properties.get("toffee_ut_seed")
    requested = request.config.getoption("toffee_ut_seed", default=1)
    assert declared is not None, "native fixture did not record toffee_ut_seed"
    assert declared == requested, (
        f"native fixture seed {declared} != runner-requested seed {requested}"
    )
    return int(declared)


def _direct_fields(enq):
    fields = {
        "bits.fuType": enq.fuType,
        "bits.opcode": enq.opcode,
        "bits.robIdx.flag": enq.robIdx_flag,
        "bits.robIdx.value": enq.robIdx_value,
        "bits.robIdx.isFormer": enq.robIdx_isFormer,
        "bits.chanelIdx": enq.chanelIdx,
        "bits.uopIdx": enq.uopIdx,
        "bits.pdest": enq.pdest,
        "bits.fpWen": enq.fpWen,
        "bits.fflagsWen": enq.fflagsWen,
        "bits.latency": enq.latency,
        "bits.src12Rev": enq.src12Rev,
        "bits.frm": enq.frm,
    }
    for index, value in enumerate(enq.psrc):
        fields[f"bits.psrc_{index}"] = value
    return fields


def _assert_direct(actual, enq, label):
    flat = flatten("", actual)
    for key, value in _direct_fields(enq).items():
        assert int(flat[key]) == int(value), (
            f"{label}: '{key}' expected {int(value)} but observed {int(flat[key])}"
        )


def _unique_byte(rng, used):
    while True:
        value = rng.getrandbits(8)
        if value not in used:
            used.add(value)
            return value


def _random_request(rng, *, robidx_value=None, pdest=None, fu_type=None):
    """Build a legal immediately-ready request from the seeded RNG.

    ``srcState=(1,1,1)`` keeps the entry free of wakeup dependencies so the
    payload comparison isolates the enqueue -> dequeue field pipeline.  fuType is
    drawn from the low 12 bits (avoiding the documented fuType[12]/[14]/[23]
    special roles) unless a caller pins it.
    """
    if fu_type is None:
        fu_type = rng.getrandbits(12)
    if robidx_value is None:
        robidx_value = rng.getrandbits(8)
    if pdest is None:
        pdest = rng.getrandbits(8)
    return EnqRequest(
        fuType=int(fu_type) & 0xFFFFFFFF,
        opcode=rng.getrandbits(12),
        src12Rev=rng.getrandbits(1),
        srcType=tuple(rng.getrandbits(4) for _ in range(3)),
        uopIdx=rng.getrandbits(3),
        lastUop=rng.getrandbits(1),
        fpWen=rng.getrandbits(1),
        frm=rng.getrandbits(3),
        fflagsWen=rng.getrandbits(1),
        latency=rng.randrange(8),
        robIdx_flag=rng.getrandbits(1),
        robIdx_value=int(robidx_value) & 0xFF,
        robIdx_isFormer=rng.getrandbits(1),
        chanelIdx=rng.getrandbits(3),
        psrc=tuple(rng.getrandbits(8) for _ in range(3)),
        pdest=int(pdest) & 0xFF,
        srcState=(1, 1, 1),
        srcLoadDependency=tuple(
            tuple(rng.getrandbits(2) for _ in range(3)) for _ in range(3)
        ),
    )


async def _release_all(env):
    for channel in ("resps_is0", "resps_is1", "resps_ex0", "resps_ex1"):
        env.stage_response(channel, Response(success=1))
    return await env.commit()


async def _drain(env, limit=64):
    count = 0
    while env.monitor.pending_deq > 0 and count < limit:
        await env.receive(timeout_cycles=5)
        count += 1


@pytest.mark.random
@pytest.mark.scenario("S-DEQ-PAYLOAD")
async def test_random_payload_fields(iq_falu_fmul_fdiv_1__env, request):
    """S-DEQ-PAYLOAD: every issued payload matches the seeded input history.

    Twelve legal immediately-ready requests are generated from the native
    fixture seed; each is offered alone, issued once and compared field by field
    against the input history (independent expected), then released so the next
    draw starts from a proven empty state.
    """
    env = iq_falu_fmul_fdiv_1__env
    seed = _declared_seed(request)
    rng = random.Random(seed)
    for index in range(12):
        enq = _random_request(rng)
        outcome = await env.offer_enq("enq_0", enq)
        assert outcome.accepted, f"random payload {index}: request not accepted"
        snapshot = await env.receive(timeout_cycles=30)
        _assert_direct(snapshot.deq, enq, f"random-payload-{index}")
        assert env.monitor.pending_deq == 0, (
            f"random payload {index}: a single request produced extra issues"
        )
        await _release_all(env)
        await _drain(env)
        assert env.current().status["validNum"] == 0, (
            f"random payload {index}: entry did not release"
        )


@pytest.mark.random
@pytest.mark.scenario("S-DEQ-NOREPEAT")
async def test_random_no_repeat_under_hold(iq_falu_fmul_fdiv_1__env, request):
    """S-DEQ-NOREPEAT: an issued entry never re-issues before its response.

    The seeded RNG picks the first entry's latency and a bounded hold length.
    While the entry is issued but unreleased, it must stay occupying
    (``validNum`` unchanged) and must not appear again; only a later, distinct
    request may issue.  A matched broadcast success then releases both.
    """
    env = iq_falu_fmul_fdiv_1__env
    seed = _declared_seed(request)
    rng = random.Random(seed)
    used_pdest = set()
    used_robidx = set()
    first = _random_request(
        rng,
        robidx_value=_unique_byte(rng, used_robidx),
        pdest=_unique_byte(rng, used_pdest),
    )
    assert (await env.offer_enq("enq_0", first)).accepted
    snapshot = await env.receive(timeout_cycles=30)
    _assert_direct(snapshot.deq, first, "norepeat-first")
    assert env.current().status["validNum"] == 1
    hold = rng.randint(1, 6)
    for cycle in range(hold):
        await env.step(1)
        assert env.monitor.pending_deq == 0, (
            f"norepeat hold {cycle}: an issued-but-unreleased entry re-issued"
        )
        assert env.current().status["validNum"] == 1, (
            f"norepeat hold {cycle}: issued entry did not keep its slot"
        )
    second = _random_request(
        rng,
        robidx_value=_unique_byte(rng, used_robidx),
        pdest=_unique_byte(rng, used_pdest),
    )
    assert (await env.offer_enq("enq_0", second)).accepted
    snapshot2 = await env.receive(timeout_cycles=30)
    _assert_direct(snapshot2.deq, second, "norepeat-second")
    assert env.current().status["validNum"] == 2
    await _release_all(env)
    await _drain(env)
    assert env.current().status["validNum"] == 0
