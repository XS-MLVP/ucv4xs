"""Environment facility positive/negative self-checks for LoadUnitS4.

These are infrastructure self-checks (@pytest.mark.selftest and
@pytest.mark.envcheck), not DUT functional scenarios.  Legal controls must
pass; each single-error control must be rejected at its intended checkpoint
while the self-test itself still passes.
"""

import asyncio

import pytest
from toffee import LogicValue, ScoreboardMismatch

from env import (
    CheckerCompletionError,
    CheckerInputError,
    CheckerOutputError,
    LoadUnitS4Checker,
    LoadUnitS4Env,
)
from env.bundle import (
    PAYLOAD_FIELDS,
    PAYLOAD_FIELD_NAMES,
    PortDirectionError,
    PortOwnershipError,
    PortWidthError,
    _discover_pins,
    build_port_expectations,
    validate_pin_table,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _zero_payload():
    return {field.name: 0 for field in PAYLOAD_FIELDS}


def _ones_payload():
    return {field.name: (1 << field.width) - 1 for field in PAYLOAD_FIELDS}


def _distinct_payload(salt=0):
    payload = {}
    for index, field in enumerate(PAYLOAD_FIELDS):
        mask = (1 << field.width) - 1
        if field.width == 1:
            payload[field.name] = (index + salt) & 1
        else:
            payload[field.name] = ((index + 1) * 0x9E3779B1 + salt * 0x10001) & mask
    payload["vaddr"] = (0x123456789AB + salt) & ((1 << 50) - 1)
    payload["paddr"] = (0x5566778899AA + salt * 7) & ((1 << 48) - 1)
    payload["gpaddr"] = (0x1122334455667788 + salt) & ((1 << 64) - 1)
    payload["fullva"] = (0x8877665544332211 + salt) & ((1 << 64) - 1)
    return payload


def _output_snapshot(valid, payload):
    return {
        "valid": LogicValue(valid, 0, 1),
        "bits": {
            field.name: LogicValue(payload[field.name], 0, field.width)
            for field in PAYLOAD_FIELDS
        },
    }


async def test_envcheck_legal_vectors_compare_and_settle(env):
    """Legal positive controls cover valid=1 payload, valid toggles and valid=0."""
    vectors = [
        (1, _zero_payload()),
        (1, _ones_payload()),
        (1, _distinct_payload()),
        (0, _ones_payload()),
        (1, _zero_payload()),
        (0, _zero_payload()),
    ]
    for valid, payload in vectors:
        result = await env.apply(valid=valid, payload=payload)
        assert result.actual_output["valid"] == valid
        assert result.expected_input["valid"] == valid
        assert result.payload_compared is (valid == 1)
        if valid == 1:
            assert result.payload_fields_compared == PAYLOAD_FIELD_NAMES
            for field in PAYLOAD_FIELDS:
                assert result.actual_output["bits"][field.name] == payload[field.name]
        else:
            assert result.payload_fields_compared == ()
            assert set(result.actual_output["bits"]) == set(PAYLOAD_FIELD_NAMES)

    status = await env.finish()
    assert status["offered"] == len(vectors)
    assert status["accepted"] == len(vectors)
    assert status["observed"] == len(vectors)
    assert status["completed"] == len(vectors)
    assert status["outstanding"] == 0
    assert status["monitor_captures"] == len(vectors)
    assert status["checker"]["valid_comparisons"] == len(vectors)
    assert status["checker"]["payload_field_comparisons"] == 43 * sum(
        1 for valid, _ in vectors if valid == 1
    )
    assert status["checker"]["valid0_payload_uncompared"] == sum(
        1 for valid, _ in vectors if valid == 0
    )
    assert status["checker"]["scoreboard_failed"] == 0


def test_envcheck_checker_rejects_wrong_field_and_identity():
    """Single wrong value / swapped field identities fail at checker compare."""
    checker = LoadUnitS4Checker()
    payload = _distinct_payload()
    valid_output = _output_snapshot(1, payload)
    legal = checker.check(valid=1, payload=payload, output=valid_output)
    assert legal.payload_compared
    assert checker.checked == 1

    wrong_field = _distinct_payload()
    wrong_field["vaddr"] ^= 1
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.check(valid=1, payload=payload, output=_output_snapshot(1, wrong_field))
    assert "bits.vaddr" in str(excinfo.value)
    assert checker.scoreboard.status.failed == 1

    swapped = dict(payload)
    swapped["vaddr"], swapped["paddr"] = payload["paddr"], payload["vaddr"]
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.check(valid=1, payload=payload, output=_output_snapshot(1, swapped))
    message = str(excinfo.value)
    assert "bits.vaddr" in message and "bits.paddr" in message
    assert checker.scoreboard.status.failed == 2


def test_envcheck_checker_rejects_missing_extra_xz_and_range():
    """Missing fields, extra fields, X/Z and out-of-range values are explicit errors."""
    checker = LoadUnitS4Checker()
    payload = _distinct_payload()
    output = _output_snapshot(1, payload)

    missing = dict(payload)
    missing.pop("vaddr")
    with pytest.raises(CheckerInputError, match="missing.*vaddr"):
        checker.check(valid=1, payload=missing, output=output)

    extra = dict(payload)
    extra["unexpected_field"] = 1
    with pytest.raises(CheckerInputError, match="extra.*unexpected_field"):
        checker.check(valid=1, payload=extra, output=output)

    out_of_range = dict(payload)
    out_of_range["vaddr"] = 1 << 50
    with pytest.raises(CheckerInputError, match="vaddr.*width 50"):
        checker.check(valid=1, payload=out_of_range, output=output)

    bad_valid = dict(payload)
    with pytest.raises(CheckerOutputError, match="X/Z"):
        bad_output = _output_snapshot(1, payload)
        bad_output["valid"] = LogicValue(0, 1, 1)
        checker.check(valid=1, payload=bad_valid, output=bad_output)

    missing_output = _output_snapshot(1, payload)
    missing_output["bits"].pop("paddr")
    with pytest.raises(CheckerOutputError, match="missing.*paddr"):
        checker.check(valid=1, payload=payload, output=missing_output)

    with pytest.raises(CheckerInputError, match="valid must be integer 0 or 1"):
        checker.check(valid=2, payload=payload, output=output)


async def test_envcheck_invalid_input_rejected_before_drive(env):
    """Shape errors fail before any pin write (no silent zero-fill or acceptance)."""
    payload = _distinct_payload()

    missing = dict(payload)
    missing.pop("shouldWakeup")
    with pytest.raises(CheckerInputError, match="missing.*shouldWakeup"):
        await env.apply(valid=1, payload=missing)

    extra = dict(payload)
    extra["ghost"] = 1
    with pytest.raises(CheckerInputError, match="extra.*ghost"):
        await env.apply(valid=1, payload=extra)

    out_of_range = dict(payload)
    out_of_range["mask"] = 1 << 16
    with pytest.raises(CheckerInputError, match="mask"):
        await env.apply(valid=1, payload=out_of_range)

    assert env.offered == 0
    assert env.accepted == 0
    assert env.observed == 0
    assert env.completed == 0
    assert env.monitor_captures == 0
    status = await env.finish()
    assert status["offered"] == 0 and status["outstanding"] == 0


async def test_envcheck_missing_response_and_unsettled_failure(env, monkeypatch):
    """Lost response times out at the completion checkpoint; finish keeps failure."""
    async def never_respond():
        await asyncio.sleep(1.0)
        raise AssertionError("unreachable")

    monkeypatch.setattr(env._monitor, "recv", never_respond)
    env.response_timeout = 0.01
    payload = _distinct_payload()
    with pytest.raises(CheckerCompletionError, match="no combinational response"):
        await env.apply(valid=1, payload=payload)
    assert env.offered == 1
    assert env.accepted == 1
    assert env.observed == 0
    assert env.completed == 0
    assert env._failure is not None
    with pytest.raises(CheckerCompletionError, match="previous failure"):
        await env.finish()


async def test_envcheck_zero_acceptance_finish_does_not_clear(env, monkeypatch):
    """A refused drive is offered but not accepted; finish must not clear it."""
    async def refuse(request):
        raise RuntimeError("injected zero acceptance")

    monkeypatch.setattr(env._driver, "send", refuse)
    payload = _distinct_payload()
    with pytest.raises(RuntimeError, match="injected zero acceptance"):
        await env.apply(valid=1, payload=payload)
    assert env.offered == 1
    assert env.accepted == 0
    assert env.observed == 0
    assert env.completed == 0
    with pytest.raises(CheckerCompletionError, match="previous failure"):
        await env.finish()


async def test_envcheck_extra_response_detected_by_finish(env):
    """An extra unconsumed response is detected instead of silently ignored."""
    payload = _distinct_payload()
    result = await env.apply(valid=1, payload=payload)
    assert result.payload_compared
    # Drive one more evaluation directly so the monitor captures an extra response.
    await env._driver.send({"valid": 1, "bits": dict(payload)})
    assert env.completed == 1
    assert env.monitor_captures == 2
    with pytest.raises(CheckerCompletionError, match="response count mismatch"):
        await env.finish()


async def test_envcheck_wrong_first_response_preserved_through_cleanup(native_dut):
    """Comparison body failure is raised from apply and not masked by __aexit__."""
    payload = _distinct_payload()
    local_env = LoadUnitS4Env(native_dut, response_timeout=0.5)

    async def body():
        async with local_env:
            original = local_env._monitor.capture

            def corrupt(event):
                snapshot = original(event)
                bits = {
                    field.name: snapshot.bits[field.name].as_int()
                    for field in PAYLOAD_FIELDS
                }
                bits["vaddr"] = (payload["vaddr"] ^ 1) & ((1 << 50) - 1)
                return {"valid": snapshot.valid.as_int(), "bits": bits}

            local_env._monitor.capture = corrupt
            await local_env.apply(valid=1, payload=payload)

    with pytest.raises(ScoreboardMismatch) as excinfo:
        await body()
    assert "bits.vaddr" in str(excinfo.value)
    assert isinstance(local_env._failure, ScoreboardMismatch)
    assert local_env.offered == 1
    assert local_env.accepted == 1
    assert local_env.observed == 1
    assert local_env.completed == 0


async def test_envcheck_driver_claim_and_output_drive_rejected(env):
    """Duplicate driver claim and output driving fail at the ownership boundary."""
    from env.driver import LoadUnitS4InputDriver

    payload = _distinct_payload()
    result = await env.apply(valid=1, payload=payload)
    assert result.payload_compared

    extra_driver = LoadUnitS4InputDriver(env.bundle, name="duplicate_driver")
    with pytest.raises(RuntimeError, match="signals already have a driver"):
        await extra_driver.__aenter__()
    extra_driver.close()

    with pytest.raises(ValueError, match="DUT output"):
        env.bundle.unalign_concat.drive({
            "valid": 1,
            "bits": {field.name: 0 for field in PAYLOAD_FIELDS},
        })
    status = await env.finish()
    assert status["completed"] == 1


async def test_envcheck_transaction_api_lifecycle_and_admission(env):
    """Validated transaction API distinguishes emission/accept/response/completion."""
    from env import (
        PORT_PRESSURE_CLASSIFICATION,
        LoadUnitS4Transaction,
        make_transaction,
    )

    payload = _zero_payload()
    transaction = env.build_transaction(valid=1, payload=payload)
    assert isinstance(transaction, LoadUnitS4Transaction)
    assert transaction.transaction_id == 1
    assert transaction.classification == PORT_PRESSURE_CLASSIFICATION
    assert transaction.as_driver_request() == {"valid": 1, "bits": payload}
    assert env.offered == 0 and env.outstanding == 0

    result = await env.execute(transaction)
    assert result.payload_compared
    assert result.payload_fields_compared == PAYLOAD_FIELD_NAMES
    assert env.offered == env.accepted == env.observed == env.completed == 1
    assert env.outstanding == 0
    record = env.transactions[0]
    assert record.transaction_id == 1
    assert record.offered and record.accepted and record.responded and record.completed
    assert record.result is result
    assert env.lifecycle_snapshot()["completed"] == 1

    # Minimal valid=0 transaction compares valid only (R2 payload rule open).
    zero = make_transaction(valid=0, payload=_ones_payload(), transaction_id=99)
    zero_result = await env.execute(zero)
    assert zero_result.payload_compared is False
    assert env.checker.valid0_payload_uncompared == 1
    assert env.completed == 2

    # Admission rejects unknown classification and missing/extra fields before drive.
    with pytest.raises(CheckerInputError, match="classification"):
        make_transaction(
            valid=1,
            payload=payload,
            classification="producer-reachable",
        )
    with pytest.raises(CheckerInputError, match="missing"):
        env.build_transaction(valid=1, payload={"vaddr": 0})
    with pytest.raises(CheckerInputError, match="extra"):
        env.build_transaction(valid=1, payload={**payload, "ghost": 1})
    with pytest.raises(CheckerInputError, match="payload_class"):
        env.build_transaction(valid=1, payload=payload, payload_class="bogus")
    assert env.offered == 2
    status = await env.finish()
    assert status["completed"] == 2 and status["outstanding"] == 0
    assert [record.transaction_id for record in env.transactions] == [1, 99]
