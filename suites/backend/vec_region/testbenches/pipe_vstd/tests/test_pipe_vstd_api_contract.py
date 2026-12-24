"""Facility self-checks for the transaction API boundary.

These verify the legal-domain admission rules and the emission / acceptance /
completion distinction implemented by ``transactions.py``, ``env/__init__.py``
and ``checker.py``.  They exercise only the public transaction API on the real
DUT and are marked ``selftest``: they do not claim DUT functional scenarios.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.transactions import (
    ISSUE_REQUEST_FIELDS,
    MINIMAL_LEGAL_REQUEST,
    MissingFieldError,
    TransactionFieldError,
    UnknownFieldError,
    IssueRequest,
)

pytestmark = pytest.mark.selftest


def _complete_fields(**overrides):
    values = dict(MINIMAL_LEGAL_REQUEST)
    values["uid"] = 1
    values.update(overrides)
    return values


def test_minimal_legal_request_is_complete_and_uid_is_not_driven():
    request = IssueRequest.minimal(uid=7)
    payload = request.inputs()

    assert set(payload) == set(ISSUE_REQUEST_FIELDS)
    assert "uid" not in payload
    assert request.valid == 1
    assert request.latency == 0
    assert ((request.fuType >> 17) & 0x1) == 1


def test_create_rejects_missing_field():
    values = _complete_fields()
    del values["opcode"]
    with pytest.raises(MissingFieldError, match="opcode"):
        IssueRequest.create(**values)


def test_create_rejects_unknown_field():
    values = _complete_fields(ghostField=1)
    with pytest.raises(UnknownFieldError, match="ghostField"):
        IssueRequest.create(**values)


def test_create_rejects_out_of_range_field():
    with pytest.raises(TransactionFieldError, match="opcode"):
        IssueRequest.create(**_complete_fields(opcode=0x1000))
    with pytest.raises(TransactionFieldError, match="robIdx_value"):
        IssueRequest.create(**_complete_fields(robIdx_value=0x100))


def test_create_rejects_non_integer_and_invalid_valid():
    with pytest.raises(TransactionFieldError, match="fuType"):
        IssueRequest.create(**_complete_fields(fuType="vector"))
    with pytest.raises(TransactionFieldError, match="valid=1"):
        IssueRequest.create(**_complete_fields(valid=0))


def test_independent_expected_is_a_fixed_forwarding_identity():
    raw = 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0
    request = IssueRequest.minimal(
        uid=5,
        opcode=0x0AB,
        robIdx_value=0x33,
        pdest=0x44,
        psrc=0x91,
    )
    expected = request.independent_expected(raw)

    assert expected.valid == 1
    assert expected.ctrl_opcode == 0x0AB
    assert expected.ctrl_robIdx_value == 0x33
    assert expected.ctrl_pdest == 0x44
    assert expected.bypassCtrl_bypassSource_0_idx == request.bypassSource_idx
    assert expected.data_src_0 == raw


async def test_offer_is_emission_not_acceptance(pipe_vstd__env):
    env = pipe_vstd__env
    request = IssueRequest.minimal(uid=11)

    emission = env.offer(request)
    assert emission.emitted is True
    assert emission.accepted is None
    assert env.checker.emitted == 1
    assert env.checker.accepted == 0
    assert env.model.outstanding == 0
    assert "uid" not in env.driver.state()
    assert all(name.startswith("in_") for name in env.driver.state())

    acceptance = await env.accept_edge()
    assert acceptance.accepted is True
    assert env.checker.accepted == 1
    assert env.model.outstanding == 1

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["emitted"] == 1
    assert summary["accepted"] == 1
    assert summary["checked_ex0"] >= 1
    assert summary["outstanding"] == 0
    assert summary["delivered_uids"] == (11,)


async def test_finish_rejects_unsampled_emission(pipe_vstd__env):
    env = pipe_vstd__env
    env.offer(IssueRequest.minimal(uid=12))
    with pytest.raises(RuntimeError, match="unsampled"):
        await env.finish(timeout_cycles=4, observe_cycles=0)

    acceptance = await env.accept_edge()
    assert acceptance.accepted is True
    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (12,)
    assert summary["outstanding"] == 0
