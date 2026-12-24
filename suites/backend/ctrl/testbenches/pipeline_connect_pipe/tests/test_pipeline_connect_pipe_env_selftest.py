"""Environment/checker positive and negative facility self-checks.

These tests exercise only the testbench interaction and comparison chain.  They
are not DUT functional scenarios and do not claim functional coverage credit.
"""

import pytest

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.checker import (
    CheckError,
    EnvironmentViolation,
    PipelineChecker,
    UnsupportedObservation,
    compare_payload,
)
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.env.bundle import BundleContractError, ClaimConflictError
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import PAYLOAD_NAMES, TransactionError, all_ones, all_zero

pytestmark = [pytest.mark.envcheck, pytest.mark.selftest]


def _fields(**overrides):
    fields = {name: 0 for name in PAYLOAD_NAMES}
    fields.update(overrides)
    return fields


def _snapshot(cycle, **kwargs):
    from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import CycleSnapshot

    offered = kwargs.get("offered")
    default_in = offered.fields if offered is not None and kwargs.get("in_valid") else _fields()
    in_fields = kwargs.pop("in_fields", default_in)
    out_fields = kwargs.pop("out_fields", _fields())
    in_xmask = kwargs.pop("in_xmask", {})
    out_xmask = kwargs.pop("out_xmask", {})
    defaults = dict(
        cycle=cycle,
        reset=0,
        in_valid=0,
        in_ready=0,
        out_valid=0,
        out_ready=0,
        right_out_fire=0,
        is_flush=0,
        in_fields=in_fields,
        in_xmask=in_xmask,
        out_fields=out_fields,
        out_xmask=out_xmask,
        offered=None,
    )
    defaults.update(kwargs)
    return CycleSnapshot(**defaults)


def test_checker_positive_accept_present_consume():
    checker = PipelineChecker()
    transaction = all_zero(0)
    checker.observe(_snapshot(1))
    checker.observe(_snapshot(2, in_valid=1, in_ready=1, out_ready=1, offered=transaction))
    checker.observe(
        _snapshot(
            3,
            in_ready=1,
            out_ready=1,
            out_valid=1,
            out_fields=transaction.fields,
        )
    )
    checker.observe(
        _snapshot(
            4,
            in_ready=1,
            out_ready=1,
            out_valid=1,
            right_out_fire=1,
            out_fields=transaction.fields,
        )
    )
    checker.observe(_snapshot(5, in_ready=1, out_ready=1))
    status = checker.finish()
    assert status.accepted == 1
    assert status.completed == 1
    assert status.outstanding == 0


def test_wrong_field_is_rejected_at_payload_comparison():
    checker = PipelineChecker()
    transaction = all_zero(0)
    checker.observe(_snapshot(1))
    checker.observe(_snapshot(2, in_valid=1, in_ready=1, out_ready=1, offered=transaction))
    corrupted = _fields(instr=1)
    with pytest.raises(CheckError, match="instr"):
        checker.observe(
            _snapshot(3, in_ready=1, out_ready=1, out_valid=1, out_fields=corrupted)
        )


def test_stale_or_wrong_identity_payload_is_rejected():
    checker = PipelineChecker()
    first = all_zero(0)
    second = all_ones(1)
    checker.observe(_snapshot(1))
    checker.observe(_snapshot(2, in_valid=1, in_ready=1, out_ready=1, offered=first))
    checker.observe(_snapshot(3, in_ready=1, out_ready=1, out_valid=1, out_fields=first.fields))
    checker.observe(
        _snapshot(4, in_ready=1, out_ready=1, out_valid=1, right_out_fire=1, out_fields=first.fields)
    )
    checker.observe(_snapshot(5, in_ready=1, out_ready=1))
    checker.observe(_snapshot(6, in_valid=1, in_ready=1, out_ready=1, offered=second))
    with pytest.raises(CheckError):
        checker.observe(
            _snapshot(7, in_ready=1, out_ready=1, out_valid=1, out_fields=first.fields)
        )


def test_missing_response_is_rejected():
    checker = PipelineChecker()
    transaction = all_zero(0)
    checker.observe(_snapshot(1))
    checker.observe(_snapshot(2, in_valid=1, in_ready=1, out_ready=1, offered=transaction))
    with pytest.raises(CheckError, match="io_out_valid=0"):
        checker.observe(_snapshot(3, in_ready=1, out_ready=1, out_valid=0))


def test_duplicate_accept_identity_is_rejected():
    checker = PipelineChecker()
    transaction = all_zero(0)
    checker.observe(_snapshot(1))
    checker.observe(_snapshot(2, in_valid=1, in_ready=1, out_ready=1, offered=transaction))
    with pytest.raises(CheckError, match="accepted twice"):
        checker.observe(
            _snapshot(
                3,
                in_valid=1,
                in_ready=1,
                out_ready=1,
                out_valid=1,
                out_fields=transaction.fields,
                offered=transaction,
            )
        )


def test_zero_accept_is_detected():
    checker = PipelineChecker()
    transaction = all_zero(3)
    checker.observe(_snapshot(1))
    checker.observe(_snapshot(2, in_valid=1, in_ready=0, out_ready=0, offered=transaction))
    with pytest.raises(CheckError, match="never accepted"):
        checker.require_accepted(transaction.uid)


def test_accepted_but_not_completed_is_detected():
    checker = PipelineChecker()
    transaction = all_zero(0)
    checker.observe(_snapshot(1))
    checker.observe(_snapshot(2, in_valid=1, in_ready=1, out_ready=1, offered=transaction))
    checker.observe(_snapshot(3, in_ready=1, out_ready=1, out_valid=1, out_fields=transaction.fields))
    with pytest.raises(CheckError, match="never consumed"):
        checker.finish()


def test_x_payload_is_unsupported_not_pass():
    transaction = all_zero(0)
    xmask = {name: 0 for name in PAYLOAD_NAMES}
    xmask["instr"] = 1
    with pytest.raises(UnsupportedObservation):
        compare_payload(transaction.fields, transaction.fields, xmask, "x-control")


def test_fire_without_handshake_is_environment_violation():
    checker = PipelineChecker()
    with pytest.raises(EnvironmentViolation):
        checker.observe(_snapshot(1, right_out_fire=1, out_valid=0, out_ready=0))


def test_ready_coupling_mismatch_is_rejected():
    checker = PipelineChecker()
    with pytest.raises(CheckError, match="C-READY-COUPLE"):
        checker.observe(_snapshot(1, in_ready=0, out_ready=1))


def test_transaction_rejects_missing_unknown_and_overflow():
    with pytest.raises(TransactionError, match="missing"):
        from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import InTransaction

        InTransaction(uid=0, fields={"instr": 0})
    fields = _fields()
    fields["not_a_field"] = 1
    with pytest.raises(TransactionError, match="unknown"):
        from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import InTransaction

        InTransaction(uid=0, fields=fields)
    fields = _fields(instr=1 << 32)
    with pytest.raises(TransactionError, match="does not fit"):
        from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import InTransaction

        InTransaction(uid=0, fields=fields)


def test_bundle_rejects_claim_conflict_and_missing_pin(pipeline_connect_pipe__env):
    env = pipeline_connect_pipe__env
    with pytest.raises(ClaimConflictError):
        env.bundle.claim("intruder", ("io_out_valid",))
    with pytest.raises(BundleContractError):
        env.bundle.claim("intruder", ("not_a_real_pin",))
    owners = env.ownership()
    assert "driver" in owners
    assert "monitor" in owners


@pytest.mark.selftest
async def test_real_dut_accept_present_consume(pipeline_connect_pipe__env):
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction("mixed")
    accepted = await env.offer(transaction, out_ready=1)
    assert accepted
    env.checker.require_accepted(transaction.uid)
    observed = await env.receive()
    assert observed.valid == 1
    compare_payload(transaction.fields, observed.fields, observed.x_mask, "real-dut-smoke")
    await env.consume()
    status = env.finish()
    assert status.accepted == 1
    assert status.completed == 1


@pytest.mark.selftest
async def test_real_dut_wrong_expected_is_rejected(pipeline_connect_pipe__env):
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction("mixed")
    assert await env.offer(transaction, out_ready=1)
    observed = await env.receive()
    corrupted = dict(transaction.fields)
    corrupted["instr"] = (corrupted["instr"] + 1) & 0xFFFFFFFF
    with pytest.raises(CheckError, match="instr"):
        compare_payload(corrupted, observed.fields, observed.x_mask, "corrupted-expected")
    await env.consume()
    env.finish()
