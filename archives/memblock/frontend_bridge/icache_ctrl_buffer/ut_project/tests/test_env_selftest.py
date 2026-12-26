"""Environment facility self-checks (positive and single-error controls).

These tests exercise the real environment fixture over the native DUT and the
checker/completion paths with controlled snapshots.  They verify infrastructure
behaviour only and provide no DUT functional coverage credit.
"""

import sys

import pytest

from checker import CheckerError, ICacheCtrlBufferChecker
from env.monitor import SNAPSHOT_KEYS
from transactions import ARequest, DResponse


def _base_snapshot(cycle, **overrides):
    snapshot = {key: 0 for key in SNAPSHOT_KEYS}
    snapshot["cycle"] = int(cycle)
    snapshot["tick"] = int(cycle) * 2
    snapshot["reset"] = 0
    snapshot["a_in_ready"] = 1
    snapshot["d_out_ready"] = 1
    snapshot.update(overrides)
    return snapshot


def _with_a_in(snapshot, request):
    for field, value in request.input_values().items():
        snapshot[f"a_in_{field}"] = value
    return snapshot


def _with_a_out(snapshot, fields):
    for field, value in fields.items():
        snapshot[f"a_out_{field}"] = value
    return snapshot


def _with_d_in(snapshot, request):
    for field, value in request.visible_values().items():
        snapshot[f"d_out_{field}"] = value
    return snapshot


def _with_d_out(snapshot, fields):
    for field, value in fields.items():
        snapshot[f"d_in_{field}"] = value
    return snapshot


def _a_request(index=0):
    return ARequest(
        opcode=(index + 5) & 0xF,
        param=index & 0x7,
        size=index & 0x3,
        source=(index + 17) & 0x1F,
        address=0x1000 + index * 4,
        mask=0x3,
        data=0xDEADBEEF00000000 | index,
        corrupt=0,
    )


def _d_response(index=0):
    return DResponse(
        opcode=(index + 1) & 0xF,
        size=index & 0x3,
        source=(index + 3) & 0x1F,
        data=0xCAFEBABE00000000 | index,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_legal_a_and_d_transaction_flow(env):
    before = env.checker.stats.checked_cycles
    assert env.checker.stats.checked_cycles == env.cycle_count

    request = _a_request(0)
    await env.send_a(request)
    await env.wait_for_deliveries(a=1, timeout_cycles=20)
    response = _d_response(0)
    await env.send_d(response)
    await env.wait_for_deliveries(d=1, timeout_cycles=20)
    await env.finish(timeout_cycles=20, observe_cycles=2)

    assert env.checker.accepted_a == env.checker.delivered_a == 1
    assert env.checker.accepted_d == env.checker.delivered_d == 1
    assert env.checker.outstanding_a == env.checker.outstanding_d == 0
    assert env.checker.stats.checked_cycles == env.cycle_count > before
    assert env.checker.stats.checked_cycles > before

    snapshot = env.checker.last_snapshot
    assert set(snapshot) == set(SNAPSHOT_KEYS)
    assert snapshot["reset"] == 0
    # The same immutable snapshot must be accepted by the coverage classifier.
    coverage_module = sys.modules[type(env.coverage).__module__]
    auxiliary = coverage_module.ICacheCtrlBufferCoverage(
        instance_prefix="envselftest.aux", capture=False
    )
    auxiliary.sample_cycle(snapshot)
    report = auxiliary.a_buffer.report()
    assert report["samples"] == 1
    assert report["collection_complete"] is True


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_backpressure_capacity_and_independence(env):
    await env.set_a_out_ready(False)
    a_handles = [env.submit_a(_a_request(i)) for i in range(5)]
    await env.wait_cycles(10)
    assert env.checker.accepted_a == 4
    assert env.checker.outstanding_a == 4
    assert env.checker.delivered_a == 0

    d_handles = [env.submit_d(_d_response(i)) for i in range(3)]
    for handle in d_handles:
        await env.await_submit(handle, timeout_cycles=20)
    await env.wait_for_deliveries(d=3, timeout_cycles=30)
    assert env.checker.delivered_d == 3
    assert env.checker.delivered_a == 0

    await env.set_a_out_ready(True)
    for handle in a_handles:
        await env.await_submit(handle, timeout_cycles=20)
    await env.wait_for_deliveries(a=5, timeout_cycles=30)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_a == env.checker.delivered_a == 5
    assert env.checker.accepted_d == env.checker.delivered_d == 3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_finish_reports_unsettled_without_clearing(env):
    await env.set_a_out_ready(False)
    await env.send_a(_a_request(7))
    assert env.checker.accepted_a == 1
    assert env.checker.delivered_a == 0
    assert env.checker.outstanding_a == 1

    with pytest.raises(TimeoutError, match="finish: obligations not settled"):
        await env.finish(timeout_cycles=4, observe_cycles=0)

    # finish neither resets the DUT nor manufactures a response to clear debt.
    assert env.checker.accepted_a == 1
    assert env.checker.delivered_a == 0
    assert env.checker.outstanding_a == 1

    await env.set_a_out_ready(True)
    await env.wait_for_deliveries(a=1, timeout_cycles=20)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.delivered_a == 1


def _check_clean_single_delivery(checker, request):
    checker.check_cycle(_base_snapshot(1, reset=1))
    checker.check_cycle(
        _with_a_in(_base_snapshot(2, a_in_valid=1, a_in_ready=1), request)
    )
    checker.check_cycle(_base_snapshot(3))
    checker.check_cycle(
        _with_a_out(
            _base_snapshot(4, a_out_valid=1, a_out_ready=0),
            request.visible_values(),
        )
    )
    checker.check_cycle(
        _with_a_out(
            _base_snapshot(5, a_out_valid=1, a_out_ready=1),
            request.visible_values(),
        )
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_positive_synthetic_and_wrong_field_identity_controls():
    request = _a_request(0)
    legal = ICacheCtrlBufferChecker()
    _check_clean_single_delivery(legal, request)
    legal.assert_complete("synthetic legal")
    assert legal.delivered_a == 1

    wrong_field = ICacheCtrlBufferChecker()
    wrong_field.check_cycle(_base_snapshot(1, reset=1))
    wrong_field.check_cycle(
        _with_a_in(_base_snapshot(2, a_in_valid=1, a_in_ready=1), request)
    )
    wrong_field.check_cycle(_base_snapshot(3))
    bad_fields = dict(request.visible_values())
    bad_fields["data"] ^= 0x1
    with pytest.raises(CheckerError) as caught:
        wrong_field.check_cycle(
            _with_a_out(
                _base_snapshot(4, a_out_valid=1, a_out_ready=0), bad_fields
            )
        )
    message = str(caught.value)
    assert "A[seq=0].data" in message
    assert "expected=" in message and "actual=" in message
    assert "ready mismatch" not in message and "valid mismatch" not in message

    # Wrong order/identity: the second accepted payload appears first.
    second = _a_request(1)
    wrong_order = ICacheCtrlBufferChecker()
    wrong_order.check_cycle(_base_snapshot(1, reset=1))
    wrong_order.check_cycle(
        _with_a_in(_base_snapshot(2, a_in_valid=1, a_in_ready=1), request)
    )
    wrong_order.check_cycle(
        _with_a_in(_base_snapshot(3, a_in_valid=1, a_in_ready=1), second)
    )
    with pytest.raises(CheckerError) as caught:
        wrong_order.check_cycle(
            _with_a_out(
                _base_snapshot(4, a_out_valid=1, a_out_ready=0),
                second.visible_values(),
            )
        )
    message = str(caught.value)
    assert "A[seq=0]" in message
    assert "valid mismatch" not in message and "ready mismatch" not in message


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_duplicate_lost_zero_accept_and_bypass_controls():
    request = _a_request(2)

    duplicate = ICacheCtrlBufferChecker()
    _check_clean_single_delivery(duplicate, request)
    with pytest.raises(CheckerError, match=r"A output valid mismatch: expected=0 actual=1"):
        duplicate.check_cycle(
            _with_a_out(
                _base_snapshot(6, a_out_valid=1, a_out_ready=1),
                request.visible_values(),
            )
        )

    lost = ICacheCtrlBufferChecker()
    lost.check_cycle(_base_snapshot(1, reset=1))
    lost.check_cycle(
        _with_a_in(_base_snapshot(2, a_in_valid=1, a_in_ready=1), request)
    )
    lost.check_cycle(_base_snapshot(3))
    with pytest.raises(CheckerError, match="completion obligation failed") as caught:
        lost.assert_complete("lost response control")
    assert "A: 1 accepted entry(ies) still outstanding" in str(caught.value)

    zero_accept = ICacheCtrlBufferChecker()
    zero_accept.check_cycle(_base_snapshot(1, reset=1))
    with pytest.raises(CheckerError, match=r"A input ready mismatch: expected=1 actual=0"):
        zero_accept.check_cycle(_base_snapshot(2, a_in_valid=1, a_in_ready=0))

    bypass = ICacheCtrlBufferChecker()
    bypass.check_cycle(_base_snapshot(1, reset=1))
    with pytest.raises(CheckerError, match=r"A output valid mismatch: expected=0 actual=1"):
        bypass.check_cycle(
            _with_a_out(
                _with_a_in(
                    _base_snapshot(2, a_in_valid=1, a_in_ready=1, a_out_valid=1, a_out_ready=1),
                    request,
                ),
                request.visible_values(),
            )
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_d_wrong_field_control():
    response = _d_response(4)
    checker = ICacheCtrlBufferChecker()
    checker.check_cycle(_base_snapshot(1, reset=1))
    checker.check_cycle(
        _with_d_in(
            _base_snapshot(2, d_out_valid=1, d_out_ready=1), response
        )
    )
    checker.check_cycle(_base_snapshot(3))
    bad_fields = dict(response.visible_values())
    bad_fields["data"] ^= 0x10
    with pytest.raises(CheckerError) as caught:
        checker.check_cycle(
            _with_d_out(
                _base_snapshot(4, d_in_valid=1, d_in_ready=0), bad_fields
            )
        )
    message = str(caught.value)
    assert "D[seq=0].data" in message
    assert "valid mismatch" not in message and "ready mismatch" not in message


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_delivery_and_strict_field_validation(env):
    with pytest.raises(ValueError, match="missing=.*unknown="):
        ARequest.from_mapping({"opcode": 0})

    complete_a = _a_request(1).input_values()
    complete_a["unexpected"] = 1
    with pytest.raises(ValueError, match=r"unknown=\['unexpected'\]"):
        ARequest.from_mapping(complete_a)
    with pytest.raises(TypeError, match="must be an integer"):
        ARequest.from_mapping({**_a_request(1).input_values(), "data": True})
    with pytest.raises(ValueError, match="does not fit unsigned 64-bit field"):
        ARequest.from_mapping({**_a_request(1).input_values(), "data": 1 << 64})
    with pytest.raises(ValueError, match=r"unknown=\['param'\]"):
        DResponse.from_mapping(
            {"opcode": 0, "size": 0, "source": 0, "data": 0, "param": 0}
        )
    with pytest.raises(TypeError, match="ready must be bool"):
        await env.set_a_out_ready(1)

    request = _a_request(3)
    await env.send_a(request)
    delivery = await env.wait_delivery_a(timeout_cycles=20)
    assert delivery.channel == "A"
    assert delivery.sequence == 0
    assert dict(delivery.expected_fields) == request.visible_values()
    assert dict(delivery.observed_fields) == request.visible_values()
    assert delivery.mismatches() == []
    delivery.assert_matches()

    response = _d_response(3)
    handle = env.submit_d(response)
    await env.await_submit(handle, timeout_cycles=20)
    delivered_d = await env.receive_d(timeout_cycles=20)
    assert delivered_d.channel == "D"
    assert delivered_d.sequence == 0
    assert dict(delivered_d.expected_fields) == response.visible_values()
    assert dict(delivered_d.observed_fields) == response.visible_values()
    delivered_d.assert_matches()
    await env.finish(timeout_cycles=20, observe_cycles=2)
