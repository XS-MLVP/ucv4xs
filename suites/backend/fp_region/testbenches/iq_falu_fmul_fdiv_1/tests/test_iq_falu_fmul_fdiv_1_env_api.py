"""Transaction-API self-checks for the IssueQueueFaluFmulFdiv_1 environment.

These checks prove the API boundary described by the verification spec:

* unknown keys, missing transaction fields and out-of-domain values are rejected
  at the documented boundary instead of being truncated or zero-filled;
* ``offered`` and ``accepted`` are distinct outcomes of an enqueue;
* the minimal legal transaction is compared against an independent input-history
  expectation (the same accepted payload is issued exactly once with matching
  fields, and does not repeat before a response).

They are environment self-checks (``selftest`` + ``envcheck``): they validate the
API and its comparison path, and carry no scenario PASS credit.  The full set of
active scenarios is implemented and executed in later stages.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env import EnvError, EnvTimeout
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env.bundle import BundleContractError
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.transactions import (
    EnqRequest,
    FlushRequest,
    Response,
    TransactionError,
    Wakeup,
)


def _values(**overrides):
    values = dict(
        fuType=0x0,
        opcode=0x2A,
        src12Rev=0,
        srcType=(0, 0, 0),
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
    return values


def _request(**overrides):
    return EnqRequest(**_values(**overrides))


def _expected_payload(request):
    """Independent expected fields: copied from the submitted input history."""
    expected = {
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
        expected[f"bits.psrc_{i}"] = value
    return expected


@pytest.mark.selftest
def test_out_of_domain_values_are_rejected_at_construction():
    with pytest.raises(TransactionError):
        _request(latency=8)
    with pytest.raises(TransactionError):
        _request(pdest=1 << 8)
    with pytest.raises(TransactionError):
        _request(srcState=(1, 1, 2))
    with pytest.raises(TransactionError):
        Response(success=2)
    with pytest.raises(TransactionError):
        FlushRequest(robIdx_value=1 << 8)
    with pytest.raises(TransactionError):
        Wakeup(pdest=1 << 8)


@pytest.mark.selftest
def test_require_complete_rejects_missing_and_unknown_fields():
    assert isinstance(EnqRequest.require_complete(_values()), EnqRequest)

    missing = _values()
    del missing["pdest"]
    with pytest.raises(TransactionError) as absent:
        EnqRequest.require_complete(missing)
    assert "pdest" in str(absent.value)

    unknown = _values(bogus=1)
    with pytest.raises(TransactionError) as extra:
        EnqRequest.require_complete(unknown)
    assert "bogus" in str(extra.value)


@pytest.mark.selftest
async def test_unknown_or_unowned_channel_is_rejected(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    with pytest.raises(BundleContractError):
        env.driver.drive("enq_0", {"bits.notAField": 1})
    with pytest.raises(BundleContractError):
        env.driver.drive("deq", {"valid": 1})
    with pytest.raises(EnvError):
        env.stage_enq("enq_7", _request())


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_transaction_accept_issue_finish(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    request = _request()
    before = env.current().status["validNum"]
    outcome = await env.offer_enq("enq_0", request)

    assert outcome.offered is True
    assert outcome.accepted is True
    assert outcome.suppressed_by_flush is False
    assert outcome.in_reset is False
    assert env.current().status["validNum"] == before + 1

    env.checker.expect(_expected_payload(request), label="minimal-enq")
    issued = await env.receive(timeout_cycles=20)
    env.checker.check(issued.deq)
    assert issued.status["validNum"] == before + 1

    with pytest.raises(EnvTimeout):
        await env.receive(timeout_cycles=3)

    await env.finish()
    assert env.checker.checked == 1
    assert env.checker.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_same_edge_two_port_offers_are_staged_and_issued(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    first = _request(pdest=0x11, robIdx_value=1)
    second = _request(pdest=0x22, robIdx_value=2)

    outcomes = await env.offer_enq_pair(first, second)
    assert [outcome.accepted for outcome in outcomes] == [True, True]
    assert env.current().status["validNum"] == 2

    observed = []
    observed.append((await env.receive(timeout_cycles=20)).deq)
    observed.append((await env.receive(timeout_cycles=20)).deq)
    assert {int(snapshot["bits"]["pdest"]) for snapshot in observed} == {0x11, 0x22}

    await env.finish()
