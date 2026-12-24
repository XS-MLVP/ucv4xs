"""Interface self-checks for the validated IssueQueueVstd transaction API.

These checks cover the transaction boundary only: legal field domains, explicit
rejection of unknown/missing/out-of-domain encoding, the request/accept/
response/finish split, and the fixed post-reset empty-queue oracle. They are
not DUT functional scenarios and do not claim functional credit.
"""

import pytest

from toffee import ScoreboardMismatch

from suites.backend.vec_region.testbenches.iq_vstd.checker import IssueChecker, expected_acceptance, expected_empty_issue
from suites.backend.vec_region.testbenches.iq_vstd.transactions import (
    IssueView,
    Observation,
    Request,
    Response,
    TransactionError,
    Uop,
    Wakeup,
)


def _full_uop_fields(**overrides):
    fields = {
        "fuType": 0x21,
        "opcode": 0x33,
        "src12Rev": 1,
        "srcType": 2,
        "uopIdx": 1,
        "latency": 6,
        "robIdx_flag": 1,
        "robIdx_value": 0x5A,
        "robIdx_isFormer": 0,
        "chanelIdx": 3,
        "psrc": 0x42,
        "pdest": 0x77,
        "srcState": 1,
        "sqIdx_first_flag": 1,
        "sqIdx_second_flag": 0,
        "sqIdx_value": 0x1F,
    }
    fields.update(overrides)
    return fields


def _uop():
    return Uop.from_fields(_full_uop_fields())


@pytest.mark.selftest
def test_request_accepts_full_legal_payload():
    uop = _uop()
    request = Request(port=0, uop=uop)
    payload = request.fields()
    assert payload["valid"] == 1
    assert payload["psrc_0"] == 0x42
    assert payload["srcState_0"] == 1
    assert expected_acceptance(request) is True
    assert expected_acceptance(request, reset=True) is False
    assert expected_acceptance(request, flush=True) is False


@pytest.mark.selftest
def test_uop_from_fields_rejects_unknown_field():
    with pytest.raises(TransactionError, match="unknown field"):
        Uop.from_fields(_full_uop_fields(bogus=1))


@pytest.mark.selftest
def test_uop_from_fields_rejects_missing_field():
    fields = _full_uop_fields()
    del fields["psrc"]
    with pytest.raises(TransactionError, match="missing required field"):
        Uop.from_fields(fields)


@pytest.mark.selftest
def test_uop_rejects_out_of_domain_width():
    with pytest.raises(TransactionError, match="outside legal"):
        Uop(opcode=1 << 12)
    with pytest.raises(TransactionError, match="must be an integer"):
        Uop(fuType="not-an-int")


@pytest.mark.selftest
def test_request_rejects_bad_port_and_foreign_payload():
    uop = _uop()
    with pytest.raises(TransactionError, match="port must be 0 or 1"):
        Request(port=2, uop=uop)
    with pytest.raises(TransactionError, match="must be a Uop"):
        Request(port=0, uop={"fuType": 1})


@pytest.mark.selftest
def test_wakeup_rejects_out_of_domain_encoding():
    with pytest.raises(TransactionError, match="kind"):
        Wakeup(kind="xx")
    with pytest.raises(TransactionError, match="outside gp port range"):
        Wakeup(kind="gp", index=9)
    with pytest.raises(TransactionError, match="outside vp port range"):
        Wakeup(kind="vp", index=7)
    with pytest.raises(TransactionError, match="pdest"):
        Wakeup(kind="vp", pdest=1 << 7)
    with pytest.raises(TransactionError, match="gp wakeup has no delay"):
        Wakeup(kind="gp", delay=1)
    with pytest.raises(TransactionError, match="missing required field"):
        Wakeup.from_fields({"kind": "fp", "index": 0, "wen": 1, "pdest": 1})


@pytest.mark.selftest
def test_response_rejects_conflicting_ports():
    with pytest.raises(TransactionError, match="port0"):
        Response(is0_success=1, is0_fail=1)


@pytest.mark.selftest
def test_empty_queue_oracle_matches_fixed_expectation():
    observation = Observation(
        tick=0,
        issue=IssueView(expected_empty_issue()),
        capacity=1,
    )
    checker = IssueChecker()
    checker.check_empty_queue(observation)
    assert checker.statuses["issue"].failed == 0
    assert checker.statuses["capacity"].failed == 0


@pytest.mark.selftest
def test_empty_queue_oracle_rejects_wrong_capacity():
    observation = Observation(
        tick=0,
        issue=IssueView(expected_empty_issue()),
        capacity=0,
    )
    checker = IssueChecker()
    with pytest.raises(ScoreboardMismatch):
        checker.check_empty_queue(observation)
    assert checker.statuses["capacity"].failed == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_request_accept_smoke(iq_vstd__env):
    env = iq_vstd__env
    empty = await env.idle(1)
    env.check_empty_queue(empty)

    request = env.request(0, _uop())
    acceptance = await env.accept(request)
    assert acceptance.accepted is True
    assert acceptance.uop is request.uop
    assert acceptance.observation.tick == acceptance.tick
    assert env.bundle.snapshot("enq0")["valid"] == 0
    await env.finish()
