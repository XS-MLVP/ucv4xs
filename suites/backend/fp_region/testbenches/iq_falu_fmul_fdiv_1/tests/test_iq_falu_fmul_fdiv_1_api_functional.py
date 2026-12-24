"""Real-DUT basic transaction-API functional scenarios (stage 12).

Each case drives only the public ``IssueQueueEnv`` transaction API and links to an
existing verification-spec scenario.  The expected value is the independent input
history (the fields the producer actually submitted), not an inference from the
observed output.  Cases are classified ``api`` because they exercise the basic
transaction path against the real native DUT, not an environment self-check.

Field scope: this stage compares the payload fields the producer directly latches
(``fuType/opcode/robIdx/chanelIdx/uopIdx/psrc/pdest/fpWen/fflagsWen/latency/
src12Rev/frm``).  Derived ren bits and wakeup-driven bypass fields
(``bypassDelay/bypassSource/fmaSrc3*/loadDependency``) are deferred to the later
``S-WAKE-*`` comprehensive stage.  The ``S-DEQ-PAYLOAD``-tagged node here compares
only this direct subset from one entry-source; it does not claim full
``S-DEQ-PAYLOAD`` completion (both source classes and every derived export).
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env import EnvTimeout
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.transactions import EnqRequest, FlushRequest, flatten


def _request(**overrides):
    values = dict(
        fuType=0x0,
        opcode=0x2A,
        src12Rev=0,
        srcType=(1, 0, 0),
        uopIdx=1,
        lastUop=1,
        fpWen=1,
        frm=0,
        fflagsWen=1,
        latency=2,
        robIdx_flag=0,
        robIdx_value=0x17,
        robIdx_isFormer=0,
        chanelIdx=0,
        psrc=(1, 2, 3),
        pdest=0x3C,
        srcState=(1, 1, 1),
        srcLoadDependency=((0, 0, 0), (0, 0, 0), (0, 0, 0)),
    )
    values.update(overrides)
    return EnqRequest(**values)


def _direct_fields(request):
    """Fields copied straight from the submitted request into the deq payload."""
    fields = {
        "bits.fuType": request.fuType,
        "bits.opcode": request.opcode,
        "bits.robIdx.flag": request.robIdx_flag,
        "bits.robIdx.value": request.robIdx_value,
        "bits.robIdx.isFormer": request.robIdx_isFormer,
        "bits.chanelIdx": request.chanelIdx,
        "bits.uopIdx": request.uopIdx,
        "bits.pdest": request.pdest,
        "bits.fpWen": request.fpWen,
        "bits.fflagsWen": request.fflagsWen,
        "bits.latency": request.latency,
        "bits.src12Rev": request.src12Rev,
        "bits.frm": request.frm,
    }
    for i, value in enumerate(request.psrc):
        fields[f"bits.psrc_{i}"] = value
    return fields


def _matches(actual, request):
    flat = flatten("", actual)
    return all(int(flat[key]) == int(value) for key, value in _direct_fields(request).items())


def _assert_direct_fields(actual, request, label):
    flat = flatten("", actual)
    for key, value in _direct_fields(request).items():
        assert int(flat[key]) == int(value), (
            f"{label}: '{key}' expected {int(value)} but observed {int(flat[key])}"
        )


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-P0P1")
async def test_enq_both_ports_each_issued_once(iq_falu_fmul_fdiv_1__env):
    """Both entry ports accept independently; each payload issues once, in age order."""
    env = iq_falu_fmul_fdiv_1__env
    first = _request(pdest=0x3C, psrc=(1, 2, 3), robIdx_value=0x17, uopIdx=1, opcode=0x2A)
    second = _request(pdest=0x4D, psrc=(4, 5, 6), robIdx_value=0x28, uopIdx=2, opcode=0x2B)

    out_first = await env.offer_enq("enq_0", first)
    out_second = await env.offer_enq("enq_1", second)
    assert out_first.offered and out_first.accepted
    assert out_second.offered and out_second.accepted
    assert not out_first.suppressed_by_flush and not out_second.suppressed_by_flush
    assert env.current().status["validNum"] == 2

    env.checker.expect(_direct_fields(first), label="enq_0")
    env.checker.expect(_direct_fields(second), label="enq_1")
    first_issued = await env.receive(timeout_cycles=20)
    env.checker.check(first_issued.deq)
    second_issued = await env.receive(timeout_cycles=20)
    env.checker.check(second_issued.deq)

    await env.finish()
    assert env.checker.checked == 2
    assert env.checker.outstanding == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-BOTH")
async def test_same_edge_pair_latches_both_without_merge(iq_falu_fmul_fdiv_1__env):
    """A same-edge two-port offer latches two distinct entries with no field merge."""
    env = iq_falu_fmul_fdiv_1__env
    first = _request(pdest=0x11, psrc=(7, 8, 9), robIdx_value=0x01, uopIdx=1)
    second = _request(pdest=0x22, psrc=(10, 11, 12), robIdx_value=0x02, uopIdx=2)

    outcomes = await env.offer_enq_pair(first, second)
    assert [outcome.accepted for outcome in outcomes] == [True, True]
    assert env.current().status["validNum"] == 2

    observed = [await env.receive(timeout_cycles=20), await env.receive(timeout_cycles=20)]
    remaining = [first, second]
    for index, snapshot in enumerate(observed):
        matches = [request for request in remaining if _matches(snapshot.deq, request)]
        assert len(matches) == 1, (
            f"deq #{index} matched {len(matches)} submitted requests, expected exactly one"
        )
        remaining.remove(matches[0])
    assert remaining == []

    await env.finish()
    assert env.monitor.pending_deq == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-FLUSH-SUP")
async def test_flush_same_edge_suppresses_enqueue(iq_falu_fmul_fdiv_1__env):
    """A flush edge suppresses the same-edge entry write; a later legal enqueue issues."""
    env = iq_falu_fmul_fdiv_1__env
    suppressed = _request(pdest=0x5A, robIdx_value=0x40)
    flush = FlushRequest(level=0, robIdx_flag=0, robIdx_value=0x00, robIdx_isFormer=0)

    outcome = await env.offer_enq("enq_0", suppressed, flush=flush)
    assert outcome.offered is True
    assert outcome.accepted is False
    assert outcome.suppressed_by_flush is True
    assert env.current().status["validNum"] == 0

    for _ in range(4):
        snapshot = await env.step(1)
        assert snapshot.deq["valid"] == 0
        assert snapshot.status["validNum"] == 0
    assert env.monitor.pending_deq == 0

    follow_up = _request(pdest=0x6B, robIdx_value=0x41)
    accepted = await env.offer_enq("enq_0", follow_up)
    assert accepted.accepted is True
    env.checker.expect(_direct_fields(follow_up), label="post-flush")
    issued = await env.receive(timeout_cycles=20)
    env.checker.check(issued.deq)
    await env.finish()
    assert env.checker.checked == 1


@pytest.mark.api
@pytest.mark.scenario("S-DEQ-OLDEST")
async def test_same_class_oldest_issued_first(iq_falu_fmul_fdiv_1__env):
    """Three same-class entries are issued oldest-first without repetition."""
    env = iq_falu_fmul_fdiv_1__env
    requests = [
        _request(pdest=0x71, robIdx_value=0x01, uopIdx=1),
        _request(pdest=0x72, robIdx_value=0x02, uopIdx=2),
        _request(pdest=0x73, robIdx_value=0x03, uopIdx=3),
    ]
    for request in requests:
        outcome = await env.offer_enq("enq_0", request)
        assert outcome.accepted is True

    for index, request in enumerate(requests):
        env.checker.expect(_direct_fields(request), label=f"age-{index}")
        issued = await env.receive(timeout_cycles=20)
        env.checker.check(issued.deq)

    await env.finish()
    assert env.checker.checked == 3


@pytest.mark.api
@pytest.mark.scenario("S-DEQ-PAYLOAD")
async def test_deq_payload_matches_direct_input_fields(iq_falu_fmul_fdiv_1__env):
    """The first contract response returns the direct payload fields bit-for-bit."""
    env = iq_falu_fmul_fdiv_1__env
    request = _request(
        fuType=0x0012_3456,
        opcode=0xABC,
        src12Rev=1,
        srcType=(3, 2, 1),
        uopIdx=5,
        lastUop=0,
        fpWen=1,
        frm=5,
        fflagsWen=1,
        latency=6,
        robIdx_flag=1,
        robIdx_value=0x9E,
        robIdx_isFormer=1,
        chanelIdx=4,
        psrc=(0xA1, 0xB2, 0xC3),
        pdest=0xD4,
        srcState=(1, 1, 1),
    )
    outcome = await env.offer_enq("enq_0", request)
    assert outcome.accepted is True

    env.checker.expect(_direct_fields(request), label="payload")
    issued = await env.receive(timeout_cycles=20)
    _assert_direct_fields(issued.deq, request, "payload")
    env.checker.check(issued.deq)
    await env.finish()
    assert env.checker.checked == 1


@pytest.mark.api
@pytest.mark.scenario("S-DEQ-NOREPEAT")
async def test_issued_entry_not_reissued_before_response(iq_falu_fmul_fdiv_1__env):
    """An issued-but-unanswered entry does not reappear on deq within a bounded window."""
    env = iq_falu_fmul_fdiv_1__env
    request = _request(pdest=0x88, robIdx_value=0x55)
    outcome = await env.offer_enq("enq_0", request)
    assert outcome.accepted is True

    env.checker.expect(_direct_fields(request), label="first-issue")
    issued = await env.receive(timeout_cycles=20)
    env.checker.check(issued.deq)

    with pytest.raises(EnvTimeout):
        await env.receive(timeout_cycles=5)
    assert env.monitor.pending_deq == 0
    await env.finish()
    assert env.checker.checked == 1
