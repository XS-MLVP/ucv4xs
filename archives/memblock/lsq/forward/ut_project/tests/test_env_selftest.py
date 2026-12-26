"""Environment facility self-checks (positive and single-error controls).

These tests validate the interaction/comparison/ownership chain itself and do
not carry DUT functional credit. All tests are marked selftest + envcheck.
"""

from __future__ import annotations

import pytest
from toffee import SignalDriver

from checker import (
    FieldMismatchError,
    ForwardChecker,
    IncompleteObligationError,
    MissingResponseError,
    PlanConflictError,
    UnexpectedResponseError,
    ZeroAcceptError,
)
from env import (
    BundleClaimError,
    BundleUnknownPortError,
    EnvironmentStateError,
    TransactionTimeoutError,
)
from transactions import (
    TRANSACTION_ACCEPTED,
    TRANSACTION_CANCELLED,
    TRANSACTION_COMPLETED,
    TRANSACTION_OFFERED,
    CtrlInfo,
    CycleSnapshot,
    ExpectedResponse,
    LaneResponse,
    LoadQuery,
    LoadRequest,
    SqPtr,
    StoreEntry,
    UnalignEntry,
    independent_minimal_expected,
    minimal_legal_forward_case,
    minimal_legal_kill_query,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


class _ProbeSignalDriver(SignalDriver):
    """Minimal concrete SignalDriver used only for ownership negative controls."""

    async def send(self, request):
        return None


def _lane(lane: int, **overrides) -> LaneResponse:
    fields = dict(
        lane=lane,
        valid=0,
        forward_mask=0,
        forward_data=(0,) * 16,
        forward_invalid=0,
        match_invalid=0,
        addr_invalid_valid=0,
        addr_invalid=SqPtr(),
        data_invalid_valid=0,
        data_invalid=SqPtr(),
    )
    fields.update(overrides)
    return LaneResponse(**fields)


def _snapshot(
    tick: int,
    lane_overrides: dict[int, dict] | None = None,
    *,
    s0_valid=(0, 0, 0),
    s1_kill=(0, 0, 0),
) -> CycleSnapshot:
    overrides = lane_overrides or {}
    responses = tuple(_lane(index, **overrides.get(index, {})) for index in range(3))
    return CycleSnapshot(
        tick=tick,
        responses=responses,
        s0_valid=tuple(s0_valid),
        s1_kill=tuple(s1_kill),
        unalign_valid=(0, 0),
        raw=None,
    )


def test_checker_legal_unit_control_passes():
    checker = ForwardChecker()
    expected = ExpectedResponse(source="unit-expected")
    checker.plan_s0(0, expected)
    checker.observe(_snapshot(1, s0_valid=(1, 0, 0)))
    checker.observe(_snapshot(2))
    checker.observe(_snapshot(3, {0: {"valid": 1}}))
    status = checker.finalize()
    assert status.accepted == 1
    assert status.completed == 1
    assert status.outstanding == 0
    assert status.response_checks == 1
    assert status.field_checks > 0
    assert status.failures == 0


def test_checker_detects_wrong_field_at_promised_checkpoint():
    checker = ForwardChecker()
    checker.plan_s0(0, ExpectedResponse(source="unit-wrong-field"))
    checker.observe(_snapshot(1, s0_valid=(1, 0, 0)))
    checker.observe(_snapshot(2))
    with pytest.raises(FieldMismatchError) as excinfo:
        checker.observe(_snapshot(3, {0: {"valid": 1, "forward_mask": 0x1}}))
    error = excinfo.value
    assert error.error_code == "FIELD_MISMATCH"
    assert error.lane == 0 and error.cycle == 2


def test_checker_detects_wrong_identity_at_promised_checkpoint():
    checker = ForwardChecker()
    expected = ExpectedResponse(
        addr_invalid_valid=1,
        addr_invalid=SqPtr(first_flag=0, second_flag=1, value=5),
        source="unit-wrong-identity",
    )
    checker.plan_s0(0, expected)
    checker.observe(_snapshot(1, s0_valid=(1, 0, 0)))
    checker.observe(_snapshot(2))
    with pytest.raises(FieldMismatchError) as excinfo:
        checker.observe(
            _snapshot(
                3,
                {
                    0: {
                        "valid": 1,
                        "addr_invalid_valid": 1,
                        "addr_invalid": SqPtr(0, 0, 5),
                    }
                },
            )
        )
    assert excinfo.value.error_code == "FIELD_MISMATCH"
    assert "addr_invalid" in str(excinfo.value)


def test_checker_detects_missing_response_at_promised_checkpoint():
    checker = ForwardChecker()
    checker.plan_s0(0, ExpectedResponse(source="unit-missing"))
    checker.observe(_snapshot(1, s0_valid=(1, 0, 0)))
    checker.observe(_snapshot(2))
    with pytest.raises(MissingResponseError) as excinfo:
        checker.observe(_snapshot(3))
    assert excinfo.value.error_code == "MISSING_RESPONSE"
    assert excinfo.value.lane == 0 and excinfo.value.cycle == 2


def test_checker_detects_duplicate_response_at_promised_checkpoint():
    checker = ForwardChecker()
    checker.plan_s0(0, ExpectedResponse(source="unit-duplicate"))
    checker.observe(_snapshot(1, s0_valid=(1, 0, 0)))
    checker.observe(_snapshot(2))
    checker.observe(_snapshot(3, {0: {"valid": 1}}))
    with pytest.raises(UnexpectedResponseError) as excinfo:
        checker.observe(_snapshot(4, {0: {"valid": 1}}))
    assert excinfo.value.error_code == "UNEXPECTED_RESPONSE"
    assert excinfo.value.lane == 0 and excinfo.value.cycle == 3


def test_checker_detects_zero_accept_at_promised_checkpoint():
    checker = ForwardChecker()
    checker.plan_s0(1, ExpectedResponse(source="unit-zero-accept"))
    with pytest.raises(ZeroAcceptError) as excinfo:
        checker.observe(_snapshot(1, s0_valid=(0, 0, 0)))
    assert excinfo.value.error_code == "ZERO_ACCEPT"
    assert excinfo.value.lane == 1 and excinfo.value.cycle == 0


def test_checker_detects_unsettled_obligation_at_finish():
    checker = ForwardChecker()
    checker.plan_s0(2, ExpectedResponse(source="unit-unsettled"))
    checker.observe(_snapshot(1, s0_valid=(0, 0, 1)))
    with pytest.raises(IncompleteObligationError) as excinfo:
        checker.finalize()
    assert excinfo.value.error_code == "INCOMPLETE_OBLIGATION"


def test_transaction_domain_validation_rejects_illegal_fields():
    with pytest.raises(ValueError):
        LoadQuery(lane=3)
    with pytest.raises(ValueError):
        LoadQuery(lane=0, size=8)
    with pytest.raises(ValueError):
        LoadQuery(lane=0, vaddr=1 << 50)
    with pytest.raises(ValueError):
        StoreEntry(slot=64)
    with pytest.raises(ValueError):
        StoreEntry(slot=0, byte_mask=1 << 16)
    with pytest.raises(ValueError):
        UnalignEntry(index=2)
    with pytest.raises(ValueError):
        SqPtr(value=64)
    with pytest.raises(ValueError):
        ExpectedResponse(forward_data=(0,) * 15)


@pytest.mark.asyncio
async def test_env_legal_control_real_dut_and_negative_controls(env):
    # env fixture already started Execution and drained the idle baseline.
    assert env.checker.status().accepted == 0
    assert len(env.direct_coverage_groups) == 6
    assert "pipe" in env.coverage_recorder.groups

    # Legal control 1: no-candidate query with independent all-zero expected.
    query = LoadQuery(lane=0, vaddr=0x1000, sq_idx=SqPtr(value=1), s1_paddr=0x1000)
    expected = ExpectedResponse(source="contract-no-candidate")
    response = await env.offer(query, expected)
    assert response.valid == 1
    assert response.forward_mask == expected.forward_mask == 0
    assert response.forward_invalid == 0 and response.match_invalid == 0
    assert response.addr_invalid_valid == 0 and response.data_invalid_valid == 0
    assert response.forward_data == expected.forward_data

    # Legal control 2: s1Kill cancels the accepted UID; no response appears.
    killed = LoadQuery(
        lane=0,
        vaddr=0x1000,
        sq_idx=SqPtr(value=2),
        s1_paddr=0x1000,
        s1_kill=1,
    )
    killed_response = await env.offer(killed, None)
    assert killed_response.valid == 0

    status = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert status.accepted == 2
    assert status.completed == 1
    assert status.cancelled == 1
    assert status.outstanding == 0
    assert status.failures == 0
    assert status.field_checks > 0

    # Negative control: duplicate/foreign claim is rejected at the claim point.
    with pytest.raises(BundleClaimError):
        env.bundle.claim("driver.query.lane_1.s0", ["io_query_0_s0Req_valid"])
    with pytest.raises(BundleClaimError):
        env.bundle.claim("driver.query.lane_0.s0", ["io_query_0_s0Req_valid"])
    with pytest.raises(BundleUnknownPortError):
        env.bundle.spec_for("not_a_real_port")

    # Negative control: second driver claiming an already-owned input fails in
    # the Execution reactor at the driver claim boundary.
    duplicate_driver = _ProbeSignalDriver(
        [env.bundle.signal("io_query_0_s0Req_valid")], name="duplicate-driver"
    )
    with pytest.raises(Exception) as excinfo:
        await duplicate_driver.__aenter__()
    message = str(excinfo.value).lower()
    assert "driv" in message or "claim" in message or "signal" in message

    # Negative control: a driver cannot claim/drive a DUT output.
    output_driver = _ProbeSignalDriver(
        [env.bundle.signal("io_query_0_s2Resp_valid")], name="output-driver"
    )
    with pytest.raises(ValueError, match="cannot drive DUT outputs"):
        await output_driver.__aenter__()


def test_api_admission_validation_and_plan_conflicts():
    query = LoadQuery(lane=0)
    killed = LoadQuery(lane=0, s1_kill=1)
    with pytest.raises(TypeError):
        LoadRequest(query=query)
    with pytest.raises(ValueError):
        LoadRequest(query=query, expected=None)
    assert LoadRequest(query=killed, expected=None).expected is None
    with pytest.raises(TypeError):
        LoadQuery(lane=0, unknown_field=1)
    with pytest.raises(TypeError):
        StoreEntry(slot=0, unknown_field=1)
    with pytest.raises(TypeError):
        ExpectedResponse(source="x", unknown_field=1)
    with pytest.raises(ValueError):
        ExpectedResponse()
    with pytest.raises(ValueError):
        ExpectedResponse(source="   ")
    with pytest.raises(ValueError):
        LoadQuery(lane=0, size=8)
    with pytest.raises(ValueError):
        LoadQuery(lane=0, vaddr=1 << 50)
    with pytest.raises(ValueError):
        StoreEntry(slot=0, vaddr=1 << 50)
    with pytest.raises(ValueError):
        StoreEntry(slot=0, paddr_high=1 << 36)
    with pytest.raises(ValueError):
        UnalignEntry(index=0, paddr=1 << 48)
    with pytest.raises(ValueError):
        SqPtr(first_flag=2)

    checker = ForwardChecker()
    with pytest.raises(PlanConflictError):
        checker.plan_s0(0, ExpectedResponse(source="unit-a"), uid=7)
        checker.plan_s0(0, ExpectedResponse(source="unit-b"), uid=8)
    checker.observe(_snapshot(1, s0_valid=(1, 0, 0)))
    checker.observe(_snapshot(2))
    checker.observe(_snapshot(3, {0: {"valid": 1}}))
    status = checker.finalize()
    assert status.accepted == 1 and status.completed == 1

    checker2 = ForwardChecker()
    checker2.plan_s0(0, ExpectedResponse(source="unit-a"), uid=7)
    with pytest.raises(PlanConflictError):
        checker2.plan_s0(1, ExpectedResponse(source="unit-b"), uid=7)
    with pytest.raises(PlanConflictError):
        checker2.plan_idle(0)


def test_minimal_legal_case_independent_rule():
    case = minimal_legal_forward_case(lane=2)
    assert case.store.data_valid == 1 and case.store.addr_valid == 1
    assert case.expected.valid == 1
    assert case.expected.forward_mask == 0x000F
    assert case.expected.forward_data[:4] == (0x20, 0x21, 0x22, 0x23)
    assert case.expected.data_invalid_valid == 0
    assert case.expected.addr_invalid_valid == 0
    assert case.expected.forward_invalid == 0 and case.expected.match_invalid == 0
    assert case.expected.source == "independent-minimal-rule"
    assert [entry.valid for entry in case.unalign_entries] == [0, 0]

    killed = minimal_legal_kill_query(case)
    assert killed.s1_kill == 1 and killed.lane == 2

    invalid_case = minimal_legal_forward_case(lane=1, data_valid=0)
    assert invalid_case.expected.data_invalid_valid == 1
    assert invalid_case.expected.data_invalid == SqPtr(0, 0, 0)

    with pytest.raises(ValueError):
        independent_minimal_expected(
            StoreEntry(
                slot=0,
                size=4,
                vaddr=0x1000,
                paddr_high=1,
                byte_mask=0xFFFF,
                data=0,
                data_valid=1,
                addr_valid=1,
            ),
            LoadQuery(lane=0, vaddr=0x1000, size=4, sq_idx=SqPtr(0, 0, 1), s1_paddr=0x1000),
            CtrlInfo(deq_ptr=SqPtr(0, 0, 0), physical_queue_upper=SqPtr(0, 1, 0)),
        )


@pytest.mark.asyncio
async def test_env_minimal_api_stages_real_dut(env):
    case = minimal_legal_forward_case(lane=0, source="selftest-minimal-forward")
    env.set_store(case.store)
    env.set_ctrl_info(case.ctrl_info)
    for entry in case.unalign_entries:
        env.set_unalign(entry)

    # driver.send waits only for S0 acceptance, not response completion.
    handle = await env.driver.send(LoadRequest(case.query, case.expected))
    assert handle.state == TRANSACTION_ACCEPTED
    assert handle.accepted_cycle is not None
    assert handle.completed_cycle is None and handle.response is None
    assert env.checker.status().accepted == 1
    assert env.checker.status().completed == 0
    assert env.checker.status().outstanding == 1
    assert env.checker.uid_status(handle.uid).state == TRANSACTION_ACCEPTED

    # receive() delivers the S2 response compared against independent expected.
    response = await env.receive(handle, timeout_cycles=5)
    assert handle.state == TRANSACTION_COMPLETED
    assert response.valid == 1
    assert response.forward_mask == case.expected.forward_mask == 0x000F
    assert response.forward_data[:4] == case.expected.forward_data[:4]
    assert response.forward_invalid == 0 and response.match_invalid == 0
    assert response.addr_invalid_valid == 0 and response.data_invalid_valid == 0
    assert env.checker.uid_status(handle.uid).state == TRANSACTION_COMPLETED

    # S1 kill: accept, cancel, observe the would-be S2 edge with valid=0.
    killed_query = minimal_legal_kill_query(case)
    killed_handle = env.submit(killed_query, None)
    assert killed_handle.state == TRANSACTION_OFFERED
    await env.accept(killed_handle, timeout_cycles=2)
    assert killed_handle.state == TRANSACTION_ACCEPTED
    killed_response = await env.receive(killed_handle, timeout_cycles=3)
    assert killed_handle.state == TRANSACTION_CANCELLED
    assert killed_response.valid == 0
    assert env.checker.uid_status(killed_handle.uid).state == TRANSACTION_CANCELLED

    # Selected candidate with dataValid=0 -> dataInvalid full SqPtr identity.
    invalid_case = minimal_legal_forward_case(
        lane=1, data_valid=0, source="selftest-minimal-data-invalid"
    )
    env.set_store(invalid_case.store)
    invalid_response = await env.offer(invalid_case.query, invalid_case.expected)
    assert invalid_response.valid == 1
    assert invalid_response.data_invalid_valid == 1
    assert invalid_response.data_invalid == SqPtr(0, 0, 0)
    assert invalid_response.forward_mask == invalid_case.expected.forward_mask
    assert invalid_response.forward_data[:4] == invalid_case.expected.forward_data[:4]
    assert invalid_response.addr_invalid_valid == 0

    # Idle invalid s0 cycles produce no obligations or valid responses.
    snapshots = await env.step(cycles=2)
    assert isinstance(snapshots, list)
    for snapshot in snapshots:
        assert all(resp.valid == 0 for resp in snapshot.responses)

    status = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert status.offered == 3
    assert status.accepted == 3
    assert status.completed == 2
    assert status.cancelled == 1
    assert status.outstanding == 0
    assert status.failures == 0
    assert len(env.checker.records()) == 3


@pytest.mark.asyncio
async def test_env_api_negative_controls_real_dut(env):
    case = minimal_legal_forward_case(lane=0, source="selftest-negative-controls")
    env.set_store(case.store)
    env.set_ctrl_info(case.ctrl_info)
    for entry in case.unalign_entries:
        env.set_unalign(entry)

    with pytest.raises(ValueError):
        env.submit(case.query, None)
    with pytest.raises(TypeError):
        env.submit("not-a-query", case.expected)
    with pytest.raises(TypeError):
        env.set_store("not-a-store")
    with pytest.raises(ValueError):
        await env.driver.send(case.query)
    with pytest.raises(ValueError):
        await env.driver.send(case.query, None)
    with pytest.raises(EnvironmentStateError):
        await env.receive(9999, timeout_cycles=1)

    handle = env.submit(case.query, case.expected)
    assert handle.state == TRANSACTION_OFFERED
    with pytest.raises(EnvironmentStateError):
        await env.offer(case.query, case.expected)
    with pytest.raises(IncompleteObligationError):
        await env.finish(timeout_cycles=4, observe_cycles=0)
    assert handle.state == TRANSACTION_OFFERED

    with pytest.raises(TransactionTimeoutError):
        await env.receive(handle, timeout_cycles=1)
    assert handle.state == TRANSACTION_ACCEPTED
    response = await env.receive(handle, timeout_cycles=5)
    assert handle.state == TRANSACTION_COMPLETED
    assert response.valid == 1
    assert response.forward_mask == case.expected.forward_mask

    status = await env.finish(timeout_cycles=5, observe_cycles=1)
    assert status.accepted == 1
    assert status.completed == 1
    assert status.cancelled == 0
    assert status.outstanding == 0
    assert status.failures == 0
