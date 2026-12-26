"""Positive and single-error self-checks for the MissQueue environment.

All tests here are marked selftest + envcheck and are NOT DUT functional
scenarios: the env fixture instantiates coverage groups with capture=False so
local report() hits remain assertions only and never inflate functional
coverage.  Each negative control is expected to fail at its declared promise
point while the self-check itself passes.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from env import (
    CheckerError,
    EnvTimeoutError,
    GRANT_DATA_OPCODE,
    GRANT_OPCODE,
    MINIMAL_LEGAL_GRANT_SINK,
    GrantBeat,
    ProtocolChecker,
    QueryRequest,
    S2Info,
    S3Info,
    TransactionValidationError,
    expected_acquire_fields,
    expected_finish_fields,
    expected_install_fields,
    make_minimal_load_request,
)


def _accept_snapshot(request: QueryRequest, *, resp_id: int = 0, resp_handled: int = 1, **overrides):
    snapshot = {
        name: value
        for name, value in request.bundle_values().items()
        if name != "valid"
    }
    if request.port >= 1:
        snapshot["resp_id"] = resp_id
        snapshot["resp_handled"] = resp_handled
    snapshot.update(overrides)
    return snapshot


def _acquire_snapshot(request: QueryRequest, *, source: int = 0, channel: int | None = None, **overrides):
    selected = (request.addr >> 6) & 1 if channel is None else channel
    snapshot = {
        "valid": 1,
        "ready": 1,
        "opcode": 6,
        "param": 0,
        "size": 6,
        "source": source,
        "address": request.addr,
        "user_alias": request.vaddr_alias,
        "user_vaddr": request.vaddr >> 6,
        "user_req_source": 2,
        "user_need_hint": 1,
    }
    snapshot.update(overrides)
    return selected, snapshot


def _accepted_checker(request: QueryRequest):
    checker = ProtocolChecker()
    uid = checker.new_offer(request)
    checker.note_driver_accept(uid)
    checker.record_accept(uid, _accept_snapshot(request), tick=1)
    return checker, uid


# ---------------------------------------------------------------------------
# Positive controls on the real DUT through the env transaction API.
# ---------------------------------------------------------------------------
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_flow_and_coverage_entry(env):
    """Legal load miss: accept, Acquire, Grant beats, Finish, install, refill."""
    assert env._coverage_capture is False

    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)

    request = QueryRequest(
        port=1, source=0, cmd=0, addr=0x1000, vaddr=0x1000, request_id=7
    )
    accept = await env.offer(request, timeout_cycles=8)
    assert accept is not None
    assert accept.uid == 0
    assert accept.ready == 1
    assert accept.resp_id == 0
    assert accept.resp_handled == 1
    assert accept.snapshot["addr"] == 0x1000
    assert accept.snapshot["request_id"] == 7

    acquire = await env.wait_acquire(0, timeout_cycles=8)
    assert acquire.channel == 0
    assert acquire.source == 0
    assert acquire.opcode == 6
    assert acquire.size == 6
    assert acquire.address == 0x1000
    assert acquire.user_vaddr == (0x1000 >> 6)
    assert acquire.kind_code == 0

    # Coverage.py sampling entry actually recorded local (capture=False) hits.
    req_group = env.coverage_group("miss_queue.req_handshake")
    acq_group = env.coverage_group("miss_queue.acquire")
    req_report = req_group.report()
    acq_report = acq_group.report()
    assert req_group.samples >= 1
    assert acq_group.samples >= 1
    assert any(float(point.get("coverage", 0.0)) > 0 for point in req_report["points"])
    assert any(float(point.get("coverage", 0.0)) > 0 for point in acq_report["points"])

    beat0 = GrantBeat(
        channel=0, opcode=GRANT_DATA_OPCODE, param=0, size=6,
        source=0, sink=5, data=0x1111,
    )
    beat1 = GrantBeat(
        channel=0, opcode=GRANT_DATA_OPCODE, param=0, size=6,
        source=0, sink=5, data=0x2222,
    )
    await env.send_grant(0, beat0, timeout_cycles=8)
    await env.send_grant(0, beat1, timeout_cycles=8)
    finish_event = await env.wait_finish(timeout_cycles=8)
    assert finish_event.channel == 0
    assert finish_event.sink == 5

    await env.set_main_pipe_ready(1)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 0
    assert install.snapshot["addr"] == 0x1000
    assert install.snapshot["request_id"] == 7
    assert install.snapshot["source"] == 0

    await env.send_s2_info(S2Info(miss_id=0))
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["valid"] == 1
    assert refill.snapshot["store_mask"] == (1 << 64) - 1
    assert refill.snapshot["error_denied"] == 0
    assert refill.snapshot["error_corrupt"] == 0
    assert refill.snapshot["refill_latency"] == 0

    await env.send_s3_info(S3Info(miss_id=0, refill_resp=1))
    await env.send_main_pipe_resp(0)
    await env.step(2)
    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary["offers"] == 1
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["grants"] == 2
    assert summary["installs"] == 1
    assert summary["refills"] == 1
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_backpressure_holds_acquire_valid(env):
    """Acquire valid stays high across non-accepting cycles, then fires once."""
    request = QueryRequest(
        port=1, source=0, cmd=0, addr=0x2000, vaddr=0x2000, request_id=11
    )
    await env.offer(request, timeout_cycles=8)
    await env.step(2)
    held = env.observe("acquire_out_0")
    assert held["valid"] == 1
    assert held["address"] == 0x2000
    assert env.checker.acquires == []

    await env.set_acquire_ready(0, 1)
    acquire = await env.wait_acquire(0, timeout_cycles=8)
    assert acquire.address == 0x2000
    assert len(env.checker.acquires) == 1

    summary = await env.finish(timeout_cycles=8)
    assert summary["pending"] == {}


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_same_cycle_two_port_offer(env):
    """Two legal different-block misses on different ports in the same cycle."""
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    request0 = QueryRequest(
        port=1, source=0, cmd=0, addr=0x3000, vaddr=0x3000, request_id=21
    )
    request1 = QueryRequest(
        port=2, source=0, cmd=0, addr=0x3040, vaddr=0x3040, request_id=22
    )
    accepts = await env.offer_many([request0, request1], timeout_cycles=8)
    assert len(accepts) == 2
    assert {accept.port for accept in accepts} == {1, 2}
    assert {accept.resp_id for accept in accepts} == {0, 1}

    acquires = [
        await env.wait_acquire(0, timeout_cycles=8),
        await env.wait_acquire(1, timeout_cycles=8),
    ]
    assert {(event.channel, event.address) for event in acquires} == {
        (0, 0x3000),
        (1, 0x3040),
    }
    summary = await env.finish(timeout_cycles=8)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Single-error controls: each must fail at its promised checker point.
# ---------------------------------------------------------------------------
@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_wrong_field_in_accept_snapshot():
    request = QueryRequest(
        port=1, source=0, cmd=0, addr=0x1000, vaddr=0x1000, request_id=3
    )
    checker = ProtocolChecker()
    uid = checker.new_offer(request)
    checker.note_driver_accept(uid)
    bad = _accept_snapshot(request, addr=0x2000)
    with pytest.raises(ScoreboardMismatch):
        checker.record_accept(uid, bad, tick=4)
    # The accepted obligation was not silently cleared by the failure.
    assert uid in checker.awaiting_monitor


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_wrong_identity_and_duplicate_acquire():
    request = QueryRequest(
        port=1, source=0, cmd=0, addr=0x1000, vaddr=0x1000, request_id=4
    )
    checker, _ = _accepted_checker(request)
    _, wrong_channel = _acquire_snapshot(request, channel=1)
    with pytest.raises(CheckerError, match="channel mismatch"):
        checker.record_acquire(1, wrong_channel, tick=5)

    _, wrong_address = _acquire_snapshot(request, address=0x4000, user_vaddr=0x4000 >> 6)
    with pytest.raises(CheckerError, match="unattributed acquire"):
        checker.record_acquire(0, wrong_address, tick=6)

    channel, legal = _acquire_snapshot(request, channel=0, source=0)
    checker.record_acquire(channel, legal, tick=7)
    with pytest.raises(CheckerError, match="duplicate Acquire"):
        checker.record_acquire(channel, legal, tick=8)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_lost_and_duplicate_accept_response():
    request = QueryRequest(
        port=1, source=0, cmd=0, addr=0x1000, vaddr=0x1000, request_id=5
    )

    lost = ProtocolChecker()
    uid = lost.new_offer(request)
    lost.note_driver_accept(uid)
    pending = lost.pending_obligations()
    assert "missing_accept_monitor_response" in pending
    with pytest.raises(CheckerError, match="missing_accept_monitor_response"):
        lost.require_clean()

    duplicate = ProtocolChecker()
    uid2 = duplicate.new_offer(request)
    duplicate.note_driver_accept(uid2)
    duplicate.record_accept(uid2, _accept_snapshot(request), tick=5)
    with pytest.raises(CheckerError, match="duplicate acceptance response"):
        duplicate.record_accept(uid2, _accept_snapshot(request), tick=6)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_zero_accept_without_response():
    request = QueryRequest(
        port=1, source=0, cmd=0, addr=0x1000, vaddr=0x1000, request_id=6
    )
    checker = ProtocolChecker()
    uid = checker.new_offer(request)
    pending = checker.pending_obligations()
    assert pending["offers_without_acceptance"] == [
        "uid=0 port=1 addr=0x1000"
    ]
    with pytest.raises(CheckerError, match="offers_without_acceptance"):
        checker.require_clean()
    assert uid in checker.pending_accept


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_zero_accept_times_out_at_offer_checkpoint(env):
    """Blocked request must fail at bounded offer acceptance, not pass silently."""
    await env.set_wbq_block(1, 1)
    request = QueryRequest(
        port=1, source=0, cmd=0, addr=0x5000, vaddr=0x5000, request_id=8
    )
    with pytest.raises(EnvTimeoutError, match="query port 1 accept"):
        await env.offer(request, timeout_cycles=2)
    await env.set_wbq_block(1, 0)
    summary = await env.finish(timeout_cycles=4)
    assert summary["offers"] == 1
    assert summary["accepted"] == 0
    assert summary["rejected"] == 1
    assert summary["pending"] == {}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_grant_field_mismatch_and_finish_errors():
    beat = GrantBeat(
        channel=0, opcode=GRANT_DATA_OPCODE, param=0, size=6,
        source=0, sink=5, data=0x1234,
    )
    mismatch = ProtocolChecker()
    mismatch.note_grant_sent(0, beat)
    bad = {
        "opcode": GRANT_DATA_OPCODE,
        "param": 0,
        "size": 6,
        "source": 0,
        "sink": 5,
        "denied": 0,
        "data": 0x9999,
        "corrupt": 0,
    }
    with pytest.raises(ScoreboardMismatch):
        mismatch.record_grant(0, bad, tick=9)

    unattributed = ProtocolChecker()
    with pytest.raises(CheckerError, match="unattributed Finish"):
        unattributed.record_finish(0, {"valid": 1, "ready": 1, "sink": 7}, tick=1)

    duplicate = ProtocolChecker()
    duplicate.note_grant_sent(0, beat)
    duplicate.record_grant(
        0,
        {
            "opcode": GRANT_DATA_OPCODE,
            "param": 0,
            "size": 6,
            "source": 0,
            "sink": 5,
            "denied": 0,
            "data": 0x1234,
            "corrupt": 0,
        },
        tick=2,
    )
    duplicate.record_finish(0, {"valid": 1, "ready": 1, "sink": 5}, tick=3)
    with pytest.raises(CheckerError, match="duplicate Finish"):
        duplicate.record_finish(0, {"valid": 1, "ready": 1, "sink": 5}, tick=4)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_refill_error_and_mask_mismatch():
    beat = GrantBeat(
        channel=0, opcode=GRANT_DATA_OPCODE, param=0, size=6,
        source=0, sink=5, denied=1, data=0x1,
    )
    checker = ProtocolChecker()
    checker.note_grant_sent(0, beat)
    checker.record_grant(
        0,
        {
            "opcode": GRANT_DATA_OPCODE,
            "param": 0,
            "size": 6,
            "source": 0,
            "sink": 5,
            "denied": 1,
            "data": 0x1,
            "corrupt": 0,
        },
        tick=2,
    )
    legal = {
        "valid": 1,
        "store_data": 0,
        "store_mask": (1 << 64) - 1,
        "miss_param": 0,
        "error_denied": 0,
        "error_corrupt": 0,
        "refill_latency": 0,
    }
    with pytest.raises(ScoreboardMismatch):
        checker.record_refill_info(0, legal, tick=3)

    bad_mask = dict(legal)
    bad_mask["error_denied"] = 1
    bad_mask["store_mask"] = 0
    with pytest.raises(CheckerError, match="store_mask"):
        checker.record_refill_info(0, bad_mask, tick=4)


# ---------------------------------------------------------------------------
# Transaction API legal-domain and independent-expectation self-checks.
# These are pure input-domain / fixed-answer checks (no DUT functional credit).
# ---------------------------------------------------------------------------
@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_validation_rejects_unknown_missing_and_out_of_domain():
    request = make_minimal_load_request()
    assert request.port == 1
    assert request.source == 0
    assert request.addr == 0x1000
    assert request.vaddr == 0x1000
    assert request.request_id == 7
    assert QueryRequest.allowed_fields_for_port(1)[-1] == "is_spec_miss"
    assert "store_data" in QueryRequest.allowed_fields_for_port(0)

    required = {"port": 1, "source": 0, "cmd": 0, "addr": 0x1000, "vaddr": 0x1000}
    with pytest.raises(TransactionValidationError, match="missing required field"):
        QueryRequest.from_mapping({"port": 1, "source": 0, "cmd": 0, "addr": 0x1000})
    with pytest.raises(TransactionValidationError, match="unknown field"):
        QueryRequest.from_mapping({**required, "bogus": 1})
    with pytest.raises(TransactionValidationError, match="unknown field"):
        QueryRequest.from_mapping({**required, "store_data": 0})
    with pytest.raises(TransactionValidationError, match="unknown field"):
        QueryRequest.from_mapping({**required, "port": 0, "is_spec_miss": 0})
    with pytest.raises(TransactionValidationError, match="no req_bits_isSpecMiss"):
        QueryRequest(port=0, source=0, cmd=0, addr=0x1000, vaddr=0x1000, is_spec_miss=1)
    with pytest.raises(TransactionValidationError, match="block-aligned"):
        make_minimal_load_request(addr=0x1001)
    with pytest.raises(TransactionValidationError, match="outside the main-path"):
        QueryRequest(port=1, source=3, cmd=0, addr=0x1000, vaddr=0x1000)
    with pytest.raises(TypeError):
        QueryRequest(port=1, source=0, cmd=0, addr=0x1000, vaddr=0x1000, bogus=1)

    with pytest.raises(TransactionValidationError, match="size=5"):
        GrantBeat(
            channel=0,
            opcode=GRANT_DATA_OPCODE,
            param=0,
            size=5,
            source=0,
            sink=MINIMAL_LEGAL_GRANT_SINK,
        )
    with pytest.raises(TransactionValidationError, match="Grant without data"):
        GrantBeat(
            channel=0,
            opcode=GRANT_OPCODE,
            param=0,
            size=6,
            source=0,
            sink=MINIMAL_LEGAL_GRANT_SINK,
            data=1,
        )
    with pytest.raises(TransactionValidationError, match="unknown field"):
        GrantBeat.from_mapping(
            {
                "channel": 0,
                "opcode": GRANT_DATA_OPCODE,
                "param": 0,
                "size": 6,
                "source": 0,
                "sink": MINIMAL_LEGAL_GRANT_SINK,
                "bogus": 1,
            }
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_minimal_legal_transaction_independent_expectation():
    request = make_minimal_load_request()
    expected = expected_acquire_fields(request, expected_source=0)
    assert expected == {
        "channel": 0,
        "opcode": 6,
        "size": 6,
        "address": 0x1000,
        "source": 0,
        "user_alias": 0,
        "user_vaddr": 0x40,
    }
    install = expected_install_fields(request, miss_id=0)
    assert install["miss_id"] == 0
    assert install["addr"] == request.addr
    assert install["vaddr"] == request.vaddr
    assert install["request_id"] == request.request_id

    beat = GrantBeat(
        channel=0,
        opcode=GRANT_DATA_OPCODE,
        param=0,
        size=6,
        source=0,
        sink=MINIMAL_LEGAL_GRANT_SINK,
        data=0x11,
    )
    assert expected_finish_fields(beat) == {
        "channel": 0,
        "sink": MINIMAL_LEGAL_GRANT_SINK,
    }

    # Property control: address bit 6 selects the channel; a different free
    # source id is still the caller's independent input history, not a DUT read.
    alt = make_minimal_load_request(addr=0x1040, vaddr=0x1040)
    alt_expected = expected_acquire_fields(alt, expected_source=1)
    assert alt_expected["channel"] == 1
    assert alt_expected["source"] == 1

    # AMO opcode mapping is open/inferred: the helper refuses to fabricate it.
    amo = QueryRequest(port=0, source=2, cmd=0, addr=0x1000, vaddr=0x1000, amo_data=1)
    with pytest.raises(TransactionValidationError, match="open/inferred"):
        expected_acquire_fields(amo, expected_source=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_minimal_lifecycle(env):
    """Emit/accept/response/end stay distinct and compare fixed independent expected."""
    await env.set_acquire_ready(0, 1)
    request = make_minimal_load_request()
    accept = await env.accept(request, timeout_cycles=8)
    assert accept.uid == 0
    assert accept.ready == 1
    assert accept.resp_id == 0
    assert accept.resp_handled == 1
    assert env.accepted(accept.uid) is accept

    response = await env.response(0, timeout_cycles=8)
    expected = expected_acquire_fields(request, expected_source=0)
    assert response.channel == expected["channel"]
    assert response.opcode == expected["opcode"]
    assert response.size == expected["size"]
    assert response.address == expected["address"]
    assert response.source == expected["source"]
    assert response.user_alias == expected["user_alias"]
    assert response.user_vaddr == expected["user_vaddr"]
    assert env.pending_obligations() == {}

    summary = await env.end(timeout_cycles=8, observe_cycles=1)
    assert summary["offers"] == 1
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["pending"] == {}
