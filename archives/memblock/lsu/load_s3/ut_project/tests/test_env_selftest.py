"""Facility self-checks for the LoadUnitS3 environment (not DUT credit).

Normal controls run legal transactions through the single-Execution
environment and compare with independent input-derived expectations.  Single
error controls inject a wrong field/identity, a dropped or unexpected response,
a duplicate/illegal drive, a claim conflict, or a failed comparison and verify
the promised checkpoint rejects them while coverage sampling stays isolated.
All tests are @pytest.mark.selftest and @pytest.mark.envcheck.
"""

from __future__ import annotations

from types import MappingProxyType

import pytest
from toffee import Execution, ScoreboardMismatch, SignalDriver, XCommClockBackend

from checker import (
    CheckerError,
    DroppedResponseError,
    DuplicateResponseError,
    IncompleteObligationError,
    LoadUnitS3Checker,
    ObligationTracker,
    UnexpectedResponseError,
)
from env import (
    ClaimConflictError,
    build_domain_snapshot,
    ClockOwnershipError,
    DuplicatePortError,
    IllegalDriveError,
    LoadUnitS3Bundle,
    LoadUnitS3InputDriver,
    MissingFieldError,
    UnknownPortError,
    ValueRangeError,
)
from env.monitor import CycleSnapshot
from env.semantics import expected_comb_outputs


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _snapshot(kind, inputs, outputs):
    return CycleSnapshot(
        kind=kind,
        tick=0,
        phase="synthetic",
        event_id=0,
        inputs=MappingProxyType(dict(inputs)),
        outputs=MappingProxyType(dict(outputs)),
    )


def _formal_samples(environment):
    return sum(group.samples for group in environment.coverage.formal_groups())


async def test_env_fixture_single_execution_and_snapshot_completeness(env):
    await env.reset()
    assert env._entered is True
    assert env.bundle.summary()["total_ports"] == 383
    values = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_entrance=0x5A,
        io_pipeIn_bits_unalignHead=1,
        io_unalignTailValid=1,
        io_pipeIn_bits_shouldWriteback=1,
        io_pipeIn_bits_shouldWakeup=1,
        io_pipeIn_bits_uop_rfWen=1,
        io_pipeIn_bits_uop_pdest=0x12,
        io_pipeIn_bits_uop_robIdx_value=0x34,
    )
    comb, edge = await env.cycle(values)
    assert set(comb.inputs) == set(env.bundle.input_ports)
    assert set(comb.outputs) == set(env.bundle.output_ports)
    assert set(edge.inputs) == set(env.bundle.input_ports)
    assert set(edge.outputs) == set(env.bundle.output_ports)
    assert comb.kind == "comb" and edge.kind == "edge"
    assert edge.tick > comb.tick
    # cancel_T=1 suppresses same-cycle writeback outputs but captures pipeOut next edge.
    assert comb.outputs["io_ldout_toRob_valid"] == 0
    assert comb.outputs["io_lqWrite_valid"] == 0
    assert edge.outputs["io_pipeOut_valid"] == 1
    assert edge.outputs["io_pipeOut_bits_entrance"] == 0x5A
    status = await env.finish()
    assert status["pipeout"] == {
        "offered": 1, "cancelled": 0, "completed": 1, "outstanding": 0,
    }


async def test_env_legal_control_cycle_compare_and_obligations(env):
    await env.reset()
    # Normal scalar writeback: ldout valid, RF writes, pdest 8-bit vs 7-bit wakeup.
    values = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_entrance=0xA5,
        io_pipeIn_bits_shouldWriteback=1,
        io_pipeIn_bits_shouldWakeup=1,
        io_pipeIn_bits_uop_rfWen=1,
        io_pipeIn_bits_uop_fpWen=1,
        io_pipeIn_bits_uop_v0Wen=1,
        io_pipeIn_bits_uop_pdest=0xA5,
        io_pipeIn_bits_uop_robIdx_flag=1,
        io_pipeIn_bits_uop_robIdx_value=0x55,
        io_pipeIn_bits_uncacheReplay=1,
        io_pipeIn_bits_ncReplay=0,
        io_pipeIn_bits_pmp_mmio=1,
    )
    comb, edge = await env.cycle(values)
    assert comb.outputs["io_ldout_toRob_valid"] == 1
    assert comb.outputs["io_vldout_toRob_valid"] == 0
    assert comb.outputs["io_ldout_toIntRf_valid"] == 1
    assert comb.outputs["io_ldout_toFpRf_valid"] == 1
    assert comb.outputs["io_vldout_toV0Rf_valid"] == 1
    assert comb.outputs["io_vldS3WakeUp_wen"] == 0
    assert comb.outputs["io_ldout_toIntRf_bits_pdest"] == 0xA5
    assert comb.outputs["io_vldS3WakeUp_pdest"] == 0x25
    assert comb.outputs["io_ldout_toRob_bits_debugInfo_isMMIO"] == 1
    assert comb.outputs["io_ldout_toRob_bits_debugInfo_isNCIO"] == 0
    assert edge.outputs["io_pipeOut_valid"] == 0  # cancel_T=0
    # FastReplay accepted: lqWrite must be suppressed.
    accepted = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_entrance=0x33,
        io_pipeIn_bits_shouldFastReplay=1,
        io_pipeIn_bits_rrBankConflictFastReplay=0,
        io_pipeIn_bits_shouldWriteback=1,
        io_pipeIn_bits_shouldWakeup=1,
        io_pipeIn_bits_uop_pdest=0x80,
        io_fastReplay_ready=1,
    )
    comb_acc, _ = await env.cycle(accepted)
    assert comb_acc.outputs["io_fastReplay_valid"] == 1
    assert comb_acc.outputs["io_lqWrite_valid"] == 0
    # Backpressured fastReplay: still offers fastReplay and writes LQ.
    backpressured = dict(accepted)
    backpressured["io_fastReplay_ready"] = 0
    comb_bp, _ = await env.cycle(backpressured)
    assert comb_bp.outputs["io_fastReplay_valid"] == 1
    assert comb_bp.outputs["io_lqWrite_valid"] == 1
    status = await env.finish()
    assert status["fast_replay"] == {
        "offered": 2, "accepted": 1, "backpressured": 1,
    }
    assert status["pipeout"]["offered"] == 3
    assert status["pipeout"]["cancelled"] == 3
    assert status["pipeout"]["outstanding"] == 0


async def test_env_concat_fault_and_reset_legal_controls(env):
    await env.reset()
    # Tail exception + replay selection with differing head/tail values.
    values = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_entrance=0x11,
        io_pipeIn_bits_vaddr=0x123,
        io_pipeIn_bits_fullva=0x1111,
        io_pipeIn_bits_mask=0x00F0,
        io_pipeIn_bits_paddr=0x222,
        io_pipeIn_bits_gpaddr=0x3333,
        io_pipeIn_bits_tlbException_isHyper=1,
        io_pipeIn_bits_tlbException_vaNeedExt=0,
        io_pipeIn_bits_cause_1=1,
        io_pipeIn_bits_cause_3=1,
        io_pipeIn_bits_unalignHead=1,
        io_unalignTailValid=1,
        io_pipeIn_bits_shouldWriteback=1,
        io_pipeIn_bits_shouldWakeup=1,
        io_pipeIn_bits_uop_robIdx_value=0x77,
        io_unalignConcat_valid=1,
        io_unalignConcat_bits_entrance=0x22,
        io_unalignConcat_bits_hasException=1,
        io_unalignConcat_bits_causeOrR=1,
        io_unalignConcat_bits_cause_0=1,
        io_unalignConcat_bits_cause_6=1,
        io_unalignConcat_bits_vaddr=0x456,
        io_unalignConcat_bits_fullva=0x7777,
        io_unalignConcat_bits_mask=0x0F00,
        io_unalignConcat_bits_paddr=0x888,
        io_unalignConcat_bits_gpaddr=0x9999,
        io_unalignConcat_bits_tlbException_vaNeedExt=1,
        io_unalignConcat_bits_uop_trigger=0x5,
        io_unalignConcat_bits_shouldWakeup=1,
        io_unalignConcat_bits_headAlwaysWriteback=1,
        io_unalignConcat_bits_handledByMSHR=1,
        io_unalignConcat_bits_mshrId=0xA,
        io_unalignConcat_bits_tlbId=0x7,
        io_unalignConcat_bits_tlbFull=1,
        io_unalignConcat_bits_replayQueueIdx=0x2A,
    )
    comb, edge = await env.cycle(values)
    assert edge.outputs["io_pipeOut_valid"] == 1
    assert edge.outputs["io_pipeOut_bits_entrance"] == 0x11  # head only
    assert edge.outputs["io_pipeOut_bits_vaddr"] == 0x123
    assert comb.outputs["io_lqWrite_bits_vaddr"] == 0x456
    assert comb.outputs["io_lqWrite_bits_fullva"] == 0x7777
    assert comb.outputs["io_lqWrite_bits_isHyper"] == 1  # always head
    assert comb.outputs["io_lqWrite_bits_rep_info_cause_0"] == 1
    assert comb.outputs["io_lqWrite_bits_rep_info_cause_6"] == 0
    assert comb.outputs["io_lqWrite_bits_rep_info_cause_7"] == 0
    assert comb.outputs["io_lqWrite_bits_rep_info_cause_12"] == 0
    assert comb.outputs["io_exceptionInfo_bits_vaNeedExt"] == 1
    assert comb.outputs["io_exceptionInfo_bits_isHyper"] == 1

    # dcache denied priority over corrupt, wakeup suppressed, writeback armed.
    fault = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_entrance=0x44,
        io_pipeIn_bits_unalignHead=1,
        io_unalignTailValid=1,
        io_pipeIn_bits_shouldWakeup=1,
        io_pipeIn_bits_shouldWriteback=0,
        io_pipeIn_bits_troubleMaker=1,
        io_csrCtrl_cacheErrorEnable=1,
        io_dcacheDenied=1,
        io_dcacheCorrupt=1,
        io_pipeIn_bits_uop_robIdx_value=0x78,
    )
    comb_f, edge_f = await env.cycle(fault)
    assert edge_f.outputs["io_pipeOut_valid"] == 1
    assert edge_f.outputs["io_pipeOut_bits_uop_exceptionVec_5"] == 1
    assert edge_f.outputs["io_pipeOut_bits_uop_exceptionVec_19"] == 0
    assert edge_f.outputs["io_pipeOut_bits_shouldWakeup"] == 0
    assert edge_f.outputs["io_pipeOut_bits_hasException"] == 1
    assert comb_f.outputs["io_ldout_toRob_valid"] == 0  # cancel_T suppresses writeback
    # Same fault without cancel_T: fault arms writeback and sets exceptionVec_5/19.
    fault_wb = dict(fault)
    fault_wb["io_pipeIn_bits_unalignHead"] = 0
    fault_wb["io_unalignTailValid"] = 0
    comb_fw, edge_fw = await env.cycle(fault_wb)
    assert comb_fw.outputs["io_ldout_toRob_valid"] == 1
    assert comb_fw.outputs["io_ldout_toRob_bits_exceptionVec_5"] == 1
    assert comb_fw.outputs["io_ldout_toRob_bits_exceptionVec_19"] == 0
    assert edge_fw.outputs["io_pipeOut_valid"] == 0
    await env.finish()


async def test_env_async_reset_clears_pipeout_valid_without_clock_edge(env):
    await env.reset()
    values = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_unalignHead=1,
        io_unalignTailValid=1,
        io_pipeIn_bits_entrance=0x66,
        io_pipeIn_bits_uop_robIdx_value=0x01,
    )
    _, edge = await env.cycle(values)
    assert edge.outputs["io_pipeOut_valid"] == 1
    reset_comb = await env.comb_only(env.idle(reset=1), check_comb=True)
    assert reset_comb.outputs["io_pipeOut_valid"] == 0  # async reset, no clock edge
    assert reset_comb.outputs["io_cancel"] == 0
    release_comb = await env.comb_only(env.idle(reset=0), check_comb=True)
    assert release_comb.outputs["io_pipeOut_valid"] == 0
    status = await env.finish()
    assert status["pipeout"]["outstanding"] == 0


async def test_env_wrong_field_and_identity_rejected_at_checkpoint(env):
    await env.reset()
    values = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_entrance=0x77,
        io_pipeIn_bits_shouldWriteback=1,
        io_pipeIn_bits_shouldWakeup=1,
        io_pipeIn_bits_uop_rfWen=1,
        io_pipeIn_bits_uop_robIdx_value=0x42,
    )
    comb, edge = await env.cycle(values)
    expected = {
        name: value
        for name, value in expected_comb_outputs(comb.inputs).items()
        if not name.startswith("io_pipeOut_")
    }
    # wrong field control
    wrong_field = dict(expected)
    wrong_field["io_ldout_toRob_bits_debugInfo_isMMIO"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="io_ldout_toRob_bits_debugInfo_isMMIO"):
        env.checker.check(
            checkpoint="C-TEST.wrong_field", expected=wrong_field, actual=comb.outputs
        )
    # wrong identity control (robIdx)
    wrong_identity = dict(expected)
    wrong_identity["io_ldout_toRob_bits_robIdx_value"] ^= 0x1
    with pytest.raises(ScoreboardMismatch, match="io_ldout_toRob_bits_robIdx_value"):
        env.checker.check(
            checkpoint="C-TEST.wrong_identity",
            expected=wrong_identity,
            actual=comb.outputs,
        )
    # corrupt pipeOut payload identity at the edge checkpoint
    bad_edge_outputs = dict(edge.outputs)
    bad_edge_outputs["io_pipeOut_bits_entrance"] ^= 1
    bad_edge = _snapshot("edge", edge.inputs, bad_edge_outputs)
    # use a fresh checker to exercise the completion checkpoint on the same comb snapshot
    completion_comb = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_unalignHead=1,
        io_unalignTailValid=1,
        io_pipeIn_bits_entrance=0x77,
        io_pipeIn_bits_uop_robIdx_value=0x43,
    )
    comb2, edge2 = await env.cycle(completion_comb)
    bad_edge2_outputs = dict(edge2.outputs)
    bad_edge2_outputs["io_pipeOut_bits_entrance"] ^= 1
    bad_edge2 = _snapshot("edge", edge2.inputs, bad_edge2_outputs)
    fresh = LoadUnitS3Checker()
    with pytest.raises(ScoreboardMismatch, match="io_pipeOut_bits_entrance"):
        fresh.observe_cycle(comb2, bad_edge2)
    # wrong identity field on a synthetic comb snapshot
    assert edge.outputs["io_pipeOut_valid"] == 0
    await env.finish()


async def test_env_dropped_duplicate_and_incomplete_response_controls(env):
    await env.reset()
    values = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_unalignHead=1,
        io_unalignTailValid=1,
        io_pipeIn_bits_entrance=0x88,
        io_pipeIn_bits_uop_robIdx_value=0x09,
    )
    comb, edge = await env.cycle(values)
    assert edge.outputs["io_pipeOut_valid"] == 1

    # dropped response: expected completion but pipeOutValid observed 0
    dropped_outputs = dict(edge.outputs)
    dropped_outputs["io_pipeOut_valid"] = 0
    dropped_edge = _snapshot("edge", edge.inputs, dropped_outputs)
    checker = LoadUnitS3Checker()
    with pytest.raises(DroppedResponseError, match="C-REG"):
        checker.observe_cycle(comb, dropped_edge)
    assert checker.pipeout.outstanding() == 1
    with pytest.raises(IncompleteObligationError):
        checker.finish()

    # unexpected/duplicate response: pipeOutValid=1 without an offered obligation
    idle_comb = await env.comb_only(env.idle())
    idle_edge_outputs = dict(idle_comb.outputs)
    idle_edge_outputs["io_pipeOut_valid"] = 1
    idle_edge = _snapshot("edge", idle_comb.inputs, idle_edge_outputs)
    checker2 = LoadUnitS3Checker()
    with pytest.raises(UnexpectedResponseError, match="C-REG"):
        checker2.observe_cycle(idle_comb, idle_edge)

    # duplicate completion for the same identity
    tracker = ObligationTracker("dup")
    tracker.offer(("id",), tick=0, completion_expected=True, payload={"x": 1})
    tracker.complete(("id",))
    with pytest.raises(DuplicateResponseError, match="dup"):
        tracker.complete(("id",))

    # offer without completion stays outstanding and blocks finish (no auto-clear)
    pending = ObligationTracker("pending")
    pending.offer(("id2",), tick=0, completion_expected=True, payload={"x": 1})
    assert pending.outstanding() == 1
    with pytest.raises(IncompleteObligationError, match="pending"):
        pending.finish()
    assert pending.outstanding() == 1
    status = await env.finish()
    assert status["pipeout"]["outstanding"] == 0


async def test_env_drive_contract_and_claim_conflict_controls(env):
    # duplicate drive in one cycle before commit
    idle = env.idle()
    env.driver.drive(idle, complete=True)
    with pytest.raises(DuplicatePortError, match="io_pipeIn_valid"):
        env.driver.drive(env.idle(io_pipeIn_valid=1), complete=True)
    env.driver.commit_cycle()
    # missing field in a complete transaction
    incomplete = env.idle()
    incomplete.pop("io_pipeIn_valid")
    with pytest.raises(MissingFieldError, match="io_pipeIn_valid"):
        env.driver.drive(incomplete, complete=True)
    # unknown port override / output drive / clock drive / range
    with pytest.raises(UnknownPortError):
        env.idle(not_a_port=1)
    with pytest.raises(IllegalDriveError, match="io_pipeOut_valid"):
        env.bundle.write_inputs({"io_pipeOut_valid": 1})
    with pytest.raises(ClockOwnershipError, match="clock"):
        env.bundle.write_inputs({"clock": 1})
    with pytest.raises(ValueRangeError, match="io_pipeIn_bits_entrance"):
        env.bundle.write_inputs({"io_pipeIn_bits_entrance": 0x100})
    # explicit ownership claim conflict
    with pytest.raises(ClaimConflictError, match="io_pipeIn_valid"):
        env.ownership.claim("second_driver", ["io_pipeIn_valid"])
    with pytest.raises(ClaimConflictError, match="clock"):
        env.ownership.claim("second_driver", ["clock"])
    await env.finish()


class _ClaimOnlyDriver(SignalDriver):
    def __init__(self, signals, name="claim_only"):
        super().__init__(signals, name=name)

    async def send(self, transaction):
        raise NotImplementedError


async def test_toffee_signal_driver_claim_conflict_at_execution_entry(native_dut):
    native_dut.InitClock("clock")
    backend = XCommClockBackend(native_dut.GetXClock())
    first = _ClaimOnlyDriver([native_dut.io_pipeIn_valid], name="first")
    second = _ClaimOnlyDriver([native_dut.io_pipeIn_valid], name="second")
    with pytest.raises(RuntimeError, match="signals already have a driver"):
        async with Execution(backend, drivers=[first, second]):
            pass


async def test_env_coverage_sampled_after_compare_and_aux_isolation(env):
    await env.reset()
    # formal groups: 14 groups, auxiliary capture=False and excluded from formal list
    assert len(env.coverage.formal_groups()) == 14
    assert env.aux_coverage.group._capture is False
    assert env.aux_coverage.group not in env.coverage.formal_groups()
    assert env.aux_coverage.group.instance not in {
        group.instance for group in env.coverage.formal_groups()
    }
    # auxiliary capture=False group still samples locally during selftest
    aux_fields = {
        "trigger_conflict_case": 1,
        "special_mode_conflict_case": 0,
        "illegal_domain_case": 0,
        "missing_lq_field_case": 0,
        "missing_replay_field_case": 0,
        "static_obs_case": 1,
    }
    aux_before = env.aux_coverage.report()
    env.aux_coverage.sample(aux_fields)
    aux_after = env.aux_coverage.report()
    assert aux_after["samples"] == aux_before["samples"] + 1
    # missing coverage field raises instead of silently defaulting
    with pytest.raises(KeyError, match="reset_asserted"):
        env.coverage.sample_domain({})
    # successful cycle reaches the sampling path strictly after comparison
    calls = []
    original_sample_coverage = env._sample_coverage

    def _record_sample_coverage(comb, edge, d):
        calls.append((comb.kind, edge.kind))
        return original_sample_coverage(comb, edge, d)

    env._sample_coverage = _record_sample_coverage
    values = env.idle(
        io_pipeIn_valid=1,
        io_pipeIn_bits_entrance=0x91,
        io_pipeIn_bits_unalignHead=1,
        io_unalignTailValid=1,
        io_pipeIn_bits_shouldWriteback=1,
        io_pipeIn_bits_shouldWakeup=1,
        io_pipeIn_bits_uop_rfWen=1,
        io_pipeIn_bits_uop_pdest=0x7F,
        io_pipeIn_bits_uop_robIdx_value=0x21,
    )
    comb, edge = await env.cycle(values)
    assert calls == [("comb", "edge")]
    formal_result = env.coverage.sample(
        "domain", build_domain_snapshot(edge, env.history)
    )
    assert formal_result is not None
    # comparison failure prevents formal sampling
    calls_before_failure = list(calls)
    original_check = env.checker.check

    def _boom(**kwargs):
        raise CheckerError("injected compare failure")

    env.checker.check = _boom
    try:
        with pytest.raises(CheckerError, match="injected compare failure"):
            await env.cycle(env.idle(io_pipeIn_valid=1, io_pipeIn_bits_uop_robIdx_value=0x22))
    finally:
        env.checker.check = original_check
        env.driver.commit_cycle()
    assert calls == calls_before_failure
    status = await env.finish()
    assert status["pipeout"]["outstanding"] == 0
