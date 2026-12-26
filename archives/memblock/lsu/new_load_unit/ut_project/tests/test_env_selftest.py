"""Positive and single-error self-checks for the NewLoadUnit environment.

These tests verify the current interaction, sampling, comparison and
completion chain.  They are environment self-checks only and do not provide
DUT functional or coverage acceptance credit.
"""

import pytest

import coverage as coverage_model
from checker import (
    DuplicateResponseError,
    IncompleteTransactionError,
    TransactionLedger,
    UnexpectedResponseError,
    UnknownTransactionError,
    WritebackChecker,
    ZeroAcceptanceError,
)
from env import (
    ClaimConflictError,
    DirectionMismatchError,
    DuplicateClaimError,
    ExtraPortError,
    MissingPortError,
    NewLoadUnitBundle,
    PORT_SPECS,
    WidthMismatchError,
    bind_bundle,
    validate_directions_and_widths,
    validate_port_set,
)
from toffee import ScoreboardMismatch
from transactions import (
    CycleSnapshot,
    LDIN_PAYLOAD_FIELDS,
    LdinRequest,
    WRITEBACK_REQUIRED_FIELDS,
    WritebackEvent,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _writeback_fields(request, **overrides):
    fields = {name: 0 for name in WRITEBACK_REQUIRED_FIELDS}
    fields.update(
        {
            "io_lqWrite_valid": 1,
            "io_lqWrite_bits_uop_robIdx_flag": request.robIdx_flag,
            "io_lqWrite_bits_uop_robIdx_value": request.robIdx_value,
            "io_lqWrite_bits_uop_robIdx_isFormer": request.robIdx_isFormer,
            "io_lqWrite_bits_uop_lqIdx_flag": request.lqIdx_flag,
            "io_lqWrite_bits_uop_lqIdx_value": request.lqIdx_value,
            "io_lqWrite_bits_uop_pdest": request.pdest,
        }
    )
    fields.update(overrides)
    return fields


def _accepted_checker(uid=1, robIdx_value=5, pdest=3, lqIdx_value=2):
    request = LdinRequest.scalar_load(
        uid=uid,
        robIdx_value=robIdx_value,
        pdest=pdest,
        lqIdx_value=lqIdx_value,
    )
    ledger = TransactionLedger()
    ledger.record_offered(request)
    ledger.record_accepted(uid, 8)
    checker = WritebackChecker(ledger)
    checker.register_request(request)
    return request, ledger, checker


async def test_envcheck_legal_interaction_control(env):
    """Real DUT reset -> offer -> bounded completion -> finish conservation."""
    await env.reset(2)
    snapshot = env.last_snapshot
    assert snapshot is not None
    for name in (
        "reset",
        "io_ldout_toRob_valid",
        "io_vldout_toRob_valid",
        "io_lqWrite_valid",
        "io_exceptionInfo_valid",
        "io_cancel",
    ):
        assert snapshot[name] == 0, f"{name} not clear after reset release"

    request = LdinRequest.scalar_load(
        uid=1, robIdx_value=5, pdest=3, lqIdx_value=2
    )
    accept = await env.offer(request)
    assert env.ledger.entry(1).accepted
    assert env.ledger.entry(1).accepted_tick == accept.tick
    assert env.ledger.outstanding_uids() == [1]

    # finish must not reset or invent completion to clear an accepted debt.
    with pytest.raises(IncompleteTransactionError) as excinfo:
        await env.finish(timeout_cycles=0, observe_cycles=0)
    assert "uid=1" in str(excinfo.value)
    assert env.ledger.outstanding_uids() == [1]

    response = await env.receive(timeout_cycles=20)
    assert response.tick > accept.tick
    assert response.has_completion
    assert env.ledger.entry(1).completed
    if response.lqWrite_valid:
        assert response.fields["io_lqWrite_bits_uop_robIdx_value"] == 5
        assert response.fields["io_lqWrite_bits_uop_lqIdx_value"] == 2
        assert response.fields["io_lqWrite_bits_uop_pdest"] == 3
    assert env.checker.checked_count >= 1
    assert env.checker.scoreboard.status.failed == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "cancelled": 0,
        "outstanding": 0,
    }
    assert len(env.coverage_adapter.groups) == len(coverage_model.GROUP_DEFS)
    env.audit_static_coverage()


async def test_envcheck_emit_accept_receive_finish_distinction(env):
    """Emission, acceptance, completion and finish are distinct API stages."""
    await env.reset(2)
    request = LdinRequest.scalar_load(
        uid=1, robIdx_value=7, pdest=4, lqIdx_value=3
    )
    with pytest.raises(TypeError):
        env.emit({"robIdx_value": 7})
    handle = env.emit(request)
    assert handle.accepted is False
    assert env.ledger.offered_uids() == [1]
    assert env.ledger.accepted_uids() == []
    assert env.ledger.summary() == {
        "offered": 1,
        "accepted": 0,
        "completed": 0,
        "cancelled": 0,
        "outstanding": 0,
    }
    # Emitted-but-unaccepted is a zero-acceptance debt, not a completion.
    with pytest.raises(ZeroAcceptanceError):
        await env.finish(timeout_cycles=0, observe_cycles=0)
    accept_event = await env.accept(handle)
    assert handle.accepted is True
    assert env.ledger.entry(1).accepted_tick == accept_event.tick
    assert env.ledger.entry(1).outstanding
    with pytest.raises(UnknownTransactionError):
        await env.accept(handle)
    response = await env.receive(timeout_cycles=20)
    assert response.tick > accept_event.tick
    assert response.has_completion
    assert env.ledger.entry(1).completed
    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "cancelled": 0,
        "outstanding": 0,
    }


async def test_envcheck_checker_legal_and_wrong_field():
    """Legal writeback comparison passes; a single wrong field is rejected."""
    request, ledger, checker = _accepted_checker()
    event = WritebackEvent.from_fields(12, _writeback_fields(request))
    assert checker.on_event(event) == 1
    assert ledger.entry(1).completed
    assert checker.checked_count == 1
    assert checker.passed_count == 1

    request2, ledger2, checker2 = _accepted_checker(uid=2)
    bad_event = WritebackEvent.from_fields(
        12,
        _writeback_fields(request2, io_lqWrite_bits_uop_pdest=99),
    )
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker2.on_event(bad_event)
    message = str(excinfo.value)
    assert "io_lqWrite_bits_uop_pdest" in message
    assert not ledger2.entry(2).completed
    assert ledger2.outstanding_uids() == [2]
    assert checker2.scoreboard.status.failed == 1


def test_envcheck_checker_wrong_identity_and_duplicate():
    """Wrong identity and duplicate response fail at the checker checkpoint."""
    request, ledger, checker = _accepted_checker(uid=1)
    wrong_identity = WritebackEvent.from_fields(
        12,
        _writeback_fields(request, io_lqWrite_bits_uop_robIdx_value=6),
    )
    with pytest.raises(UnexpectedResponseError) as excinfo:
        checker.on_event(wrong_identity)
    assert "unexpected writeback" in str(excinfo.value)
    assert ledger.outstanding_uids() == [1]
    assert len(checker.unexpected_events) == 1

    good_event = WritebackEvent.from_fields(12, _writeback_fields(request))
    assert checker.on_event(good_event) == 1
    with pytest.raises(DuplicateResponseError) as excinfo:
        checker.on_event(good_event)
    assert "duplicate writeback" in str(excinfo.value)
    assert ledger.entry(1).response_count == 1


def test_envcheck_lost_response_and_zero_acceptance():
    """Unaccepted offers and accepted-but-uncompleted debts are rejected."""
    request = LdinRequest.scalar_load(uid=1, robIdx_value=5, pdest=3)
    ledger = TransactionLedger()
    ledger.record_offered(request)
    with pytest.raises(ZeroAcceptanceError) as excinfo:
        ledger.assert_conservation()
    assert "uid=1" in str(excinfo.value)

    ledger.record_accepted(1, 8)
    with pytest.raises(IncompleteTransactionError) as excinfo:
        ledger.assert_conservation()
    assert "uid=1" in str(excinfo.value)
    assert ledger.outstanding_uids() == [1]


def test_envcheck_bundle_ownership_and_port_errors(native_dut):
    """Bundle binds real ports and rejects claim/port conflicts explicitly."""
    wrapper = NewLoadUnitBundle(native_dut)
    assert len(wrapper.bundle) == len(PORT_SPECS) == 672
    assert len(wrapper.sample()) == 672
    assert bind_bundle(native_dut) is not None

    wrapper.claim("ldin_driver", ["io_ldin_valid"])
    with pytest.raises(DuplicateClaimError) as excinfo:
        wrapper.claim("ldin_driver", ["io_ldin_valid"])
    assert "io_ldin_valid" in str(excinfo.value)
    with pytest.raises(ClaimConflictError) as excinfo:
        wrapper.claim("replay_driver", ["io_ldin_valid"])
    assert "declared owner" in str(excinfo.value)
    with pytest.raises(ClaimConflictError) as excinfo:
        wrapper.claim("monitor", ["io_ldin_ready"])
    assert "cannot drive output port" in str(excinfo.value)
    wrapper.release("ldin_driver")

    all_names = list(PORT_SPECS)

    class FakeXPort:
        def __init__(self, keys):
            self._keys = keys

        def GetKeys(self):
            return tuple(self._keys)

    class FakeDut:
        def __init__(self, keys):
            self.xport = FakeXPort(keys)

    with pytest.raises(MissingPortError):
        validate_port_set(FakeDut(all_names[:-1]))
    with pytest.raises(ExtraPortError):
        validate_port_set(FakeDut(all_names + ["io_not_real"]))

    class FakeSignal:
        def __init__(self, width, direction):
            self._width = width
            self._direction = direction

        def W(self):
            return self._width

        def IsOutIO(self):
            return self._direction == "output"

        def IsInIO(self):
            return self._direction == "input"

    class FakeSignalDut:
        def __init__(self, overrides):
            self._overrides = overrides

        def __getattr__(self, name):
            if name not in PORT_SPECS:
                raise AttributeError(name)
            spec = PORT_SPECS[name]
            width, direction = self._overrides.get(
                name, (spec.width, spec.direction)
            )
            return FakeSignal(width, direction)

    with pytest.raises(WidthMismatchError):
        validate_directions_and_widths(
            FakeSignalDut({"io_ldin_valid": (2, "input")})
        )
    with pytest.raises(DirectionMismatchError):
        validate_directions_and_widths(
            FakeSignalDut({"io_ldin_valid": (1, "output")})
        )


def test_envcheck_no_silent_zero_fill():
    """Missing fields and unknown snapshot bits fail instead of defaulting."""
    fields = {name: 0 for name in LDIN_PAYLOAD_FIELDS}
    with pytest.raises(ValueError) as excinfo:
        LdinRequest.from_fields(1, {})
    assert "missing=" in str(excinfo.value)
    extra = dict(fields)
    extra["io_ldin_bits_unknown"] = 0
    with pytest.raises(ValueError) as excinfo:
        LdinRequest.from_fields(1, extra)
    assert "extra=" in str(excinfo.value)

    snapshot = CycleSnapshot(
        tick=1,
        values={"io_ldin_valid": 1},
        xmask={"io_ldin_valid": 1},
    )
    with pytest.raises(ValueError) as excinfo:
        snapshot.require_known("io_ldin_valid")
    assert "unknown X/Z" in str(excinfo.value)

    group = coverage_model.GROUP_DEFS["G-WB"].instantiate(
        "envcheck.wb.missing_field", capture=False
    )
    with pytest.raises(KeyError):
        coverage_model.sample_snapshot("G-WB", group, {})
