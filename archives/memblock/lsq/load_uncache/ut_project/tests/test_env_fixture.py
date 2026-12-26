"""Environment facility positive/negative self-checks (stage 8.7).

These tests verify the interaction and comparison chain only: single-Execution
ownership, same-edge all-channel snapshots, driver shape/direction/claim
rejection, independent Scoreboard comparison, protocol hold checking, bounded
finish and per-identity obligations.  They are not DUT functional scenarios
and do not claim hardware behavior passed.
"""

import pytest

import coverage as coverage_model
from checker import (
    CheckerIncompleteError,
    ObligationError,
    ObligationLedger,
    ProtocolChecker,
    ProtocolViolation,
    UNCACHE_REQ_PAYLOAD_FIELDS,
)
from env import LoadQueueUncacheEnv, LoadQueueUncacheInputDriver
from transactions import (
    BypassS0ReqPayload,
    CycleSnapshot,
    InputCycle,
    RedirectPayload,
    ReqLanePayload,
    RobPendingPayload,
    UncacheIdRespPayload,
    UncacheRespPayload,
)


def _bus_plain(*, reset=0, valid=0, ready=0, **payload):
    request = {"valid": valid}
    for field in UNCACHE_REQ_PAYLOAD_FIELDS:
        request[field] = payload.get(field, 0)
    return {"reset": reset, "uncache_req_ready": ready, "uncache_req": request}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_fixture_single_execution_and_ownership(env):
    assert isinstance(env, LoadQueueUncacheEnv)
    assert env.execution is not None
    assert len(env.bundle) == 25
    assert len(list(env.bundle.leaves())) == 194
    assert len(env.ownership.claims()) == 25
    env.ownership.validate_complete()
    assert env.ownership.owner_of("clock") == "backend.clock"
    assert env.ownership.owner_of("reset") == "env.reset"
    assert env.ownership.owner_of("req_0") == "env.driver"
    assert env.ownership.owner_of("uncache_req_ready") == "env.driver"
    assert env.ownership.owner_of("uncache_req") == "env.monitor"
    assert len(env.signal_coverage_groups) == 7
    assert set(env.transaction_coverage_groups) == set(coverage_model.GROUP_SPECS)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_same_edge_snapshot_and_idle_return(env):
    active = InputCycle(
        req_0=ReqLanePayload(valid=1, bits_uop_robIdx_value=7, bits_vaddr=0x1234, bits_nc=1),
        redirect=RedirectPayload(valid=1, bits_level=1, bits_robIdx_value=5),
        rob_pending=RobPendingPayload(flag=1, value=3, isFormer=0),
        uncache_req_ready=1,
        uncache_id_resp=UncacheIdRespPayload(valid=1, bits_mid=2, bits_sid=3),
        uncache_resp=UncacheRespPayload(valid=1, bits_data=0xDEAD, bits_id=3),
        bypass_0_s0req=BypassS0ReqPayload(valid=1, bits_lqIdx_value=4, bits_isNCReplay=1),
    )
    snaps = await env.apply(active)
    assert len(snaps) == 1
    snap = snaps[0]
    assert isinstance(snap, CycleSnapshot)
    plain = snap.as_dict()
    assert len(plain) == 25
    assert plain["req_0"]["valid"] == 1
    assert plain["req_0"]["bits_uop_robIdx_value"] == 7
    assert plain["req_0"]["bits_vaddr"] == 0x1234
    assert plain["req_0"]["bits_nc"] == 1
    assert plain["redirect"] == {
        "valid": 1,
        "bits_level": 1,
        "bits_robIdx_flag": 0,
        "bits_robIdx_value": 5,
        "bits_robIdx_isFormer": 0,
    }
    assert plain["rob_pending"] == {"flag": 1, "value": 3, "isFormer": 0}
    assert plain["uncache_req_ready"] == 1
    assert plain["uncache_id_resp"] == {"valid": 1, "bits_mid": 2, "bits_sid": 3}
    assert plain["uncache_resp"] == {
        "valid": 1,
        "bits_data": 0xDEAD,
        "bits_id": 3,
        "bits_error": 0,
        "bits_nderr": 0,
    }
    assert plain["bypass_0_s0req"]["valid"] == 1
    assert plain["bypass_0_s0req"]["bits_lqIdx_value"] == 4
    assert plain["bypass_0_s0req"]["bits_isNCReplay"] == 1

    idle_snaps = await env.apply(InputCycle())
    assert len(idle_snaps) == 1
    idle = idle_snaps[0]
    assert idle.tick == snap.tick + 2
    idle_plain = idle.as_dict()
    assert idle_plain["req_0"]["valid"] == 0
    assert idle_plain["redirect"]["valid"] == 0
    assert idle_plain["rob_pending"]["flag"] == 0
    assert idle_plain["uncache_req_ready"] == 0
    assert idle_plain["uncache_id_resp"]["valid"] == 0
    assert idle_plain["uncache_resp"]["valid"] == 0
    assert idle_plain["bypass_0_s0req"]["valid"] == 0
    assert env.checker.observed_cycles == 2
    status = await env.finish(timeout_cycles=5)
    assert status["snapshots"] == 2
    assert status["observe_cycles"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_multi_cycle_hold_and_bounded_observe(env):
    snaps = await env.apply(
        InputCycle(redirect=RedirectPayload(valid=1, bits_robIdx_value=9), cycles=3)
    )
    assert len(snaps) == 3
    for index, snap in enumerate(snaps):
        plain = snap.as_dict()
        assert plain["redirect"]["valid"] == 1
        assert plain["redirect"]["bits_robIdx_value"] == 9
        if index:
            assert snap.tick == snaps[index - 1].tick + 2
    idle = await env.apply(InputCycle())
    assert idle[0].as_dict()["redirect"]["valid"] == 0
    observed = await env.observe_cycles(2)
    assert len(observed) == 2
    assert observed[0].tick == idle[0].tick + 2
    assert observed[1].tick == observed[0].tick + 2
    status = await env.finish(timeout_cycles=5, observe_cycles=1)
    assert status["observe_cycles"] == 1
    assert status["snapshots"] == 7


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_driver_rejects_malformed_payload_without_pin_write(env):
    assert env.bundle.redirect.valid.value == 0
    assert env.bundle.uncache_req_ready.value == 0
    with pytest.raises(ValueError, match="shape mismatch"):
        await env.driver.send(InputCycle(redirect={"valid": 1}))
    with pytest.raises(ValueError, match="shape mismatch"):
        await env.driver.send(
            InputCycle(
                redirect={
                    "valid": 1,
                    "bits_level": 0,
                    "bits_robIdx_flag": 0,
                    "bits_robIdx_value": 0,
                    "bits_robIdx_isFormer": 0,
                    "bogus": 0,
                }
            )
        )
    with pytest.raises(ValueError, match="does not fit width"):
        await env.driver.send(InputCycle(uncache_req_ready=2))
    with pytest.raises(TypeError, match="mapping payload"):
        await env.driver.send(InputCycle(req_0=[1, 2]))
    assert env.bundle.redirect.valid.value == 0
    assert env.bundle.uncache_req_ready.value == 0
    assert env.last_snapshot is None
    assert env.checker.observed_cycles == 0
    status = await env.finish(timeout_cycles=5)
    assert status["snapshots"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_duplicate_driver_claim_rejected(env):
    duplicate = LoadQueueUncacheInputDriver(env.bundle)
    with pytest.raises(RuntimeError, match="already have a driver"):
        await duplicate.__aenter__()
    # The original owner remains active and can still drive/observe one cycle.
    snaps = await env.apply(InputCycle())
    assert len(snaps) == 1
    status = await env.finish(timeout_cycles=5)
    assert status["snapshots"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_scoreboard_positive_and_negative(env):
    env.check(expected={"uid": 3, "payload": 0xA5}, actual={"uid": 3, "payload": 0xA5})
    assert env.checker.status()["scoreboard"]["passed"] == 1
    with pytest.raises(AssertionError):
        env.check(expected={"uid": 3, "payload": 0xA5}, actual={"uid": 4, "payload": 0xA5})
    status = env.checker.status()["scoreboard"]
    assert status["failed"] == 1
    assert status["passed"] == 1
    await env.finish(timeout_cycles=5)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_protocol_checker_bus_hold_positive_and_negative():
    checker = ProtocolChecker("hold-check")
    checker.observe(10, _bus_plain(valid=1, ready=0, bits_addr=0x40, bits_id=2))
    # Same payload while ready=0 is legal.
    checker.observe(12, _bus_plain(valid=1, ready=0, bits_addr=0x40, bits_id=2))
    with pytest.raises(ProtocolViolation, match="dropped while ready=0"):
        checker.observe(14, _bus_plain(valid=0, ready=0, bits_addr=0x40, bits_id=2))
    # Reset both histories so the payload-change control starts fresh.
    checker = ProtocolChecker("hold-change")
    checker.observe(20, _bus_plain(valid=1, ready=0, bits_addr=0x40, bits_id=2))
    with pytest.raises(ProtocolViolation, match="payload changed while ready=0"):
        checker.observe(22, _bus_plain(valid=1, ready=0, bits_addr=0x44, bits_id=2))
    # Reset assertion breaks the hold requirement.
    checker = ProtocolChecker("hold-reset")
    checker.observe(30, _bus_plain(valid=1, ready=0, bits_addr=0x40, bits_id=2))
    checker.observe(32, _bus_plain(reset=1, valid=0, ready=0, bits_addr=0, bits_id=0))
    checker.observe(34, _bus_plain(valid=0, ready=0, bits_addr=0, bits_id=0))
    assert checker.observed_cycles == 3


@pytest.mark.selftest
@pytest.mark.envcheck
def test_obligation_ledger_positive_and_negative():
    ledger = ObligationLedger()
    ledger.offer("u1")
    ledger.accept("u1")
    ledger.complete("u1")
    ledger.offer("u2")
    ledger.cancel("u2")
    ledger.assert_settled()
    counts = ledger.counts()
    assert (counts.completed, counts.cancelled, counts.outstanding) == (1, 1, 0)
    assert ledger.state_of("u1") == "completed"
    with pytest.raises(ObligationError, match="duplicate offer"):
        ledger.offer("u1")
    with pytest.raises(ObligationError, match="unknown identity"):
        ledger.accept("missing")
    ledger.offer("u3")
    with pytest.raises(ObligationError, match="cannot complete"):
        ledger.complete("u3")
    ledger.accept("u3")
    ledger.complete("u3")
    with pytest.raises(ObligationError, match="cannot cancel"):
        ledger.cancel("u3")
    ledger.offer("u4")
    with pytest.raises(ObligationError, match="unsettled obligations"):
        ledger.assert_settled()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_blocks_unsettled_without_reset_or_extra_response(env):
    env.checker.ledger.offer("pending-id")
    env.checker.ledger.accept("pending-id")
    with pytest.raises(CheckerIncompleteError, match="unsettled obligations"):
        await env.finish(timeout_cycles=5)
    assert env.bundle.reset.value == 0
    assert env.last_snapshot is None
    assert env.checker.observed_cycles == 0
    env.checker.ledger.complete("pending-id")
    status = await env.finish(timeout_cycles=5, observe_cycles=1)
    assert status["ledger"]["completed"] == 1
    assert status["ledger"]["outstanding"] == 0
    assert status["snapshots"] == 1
    assert env.bundle.reset.value == 0
