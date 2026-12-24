"""Environment positive/negative self-checks (``envcheck``, not functional credit).

Legal controls pass through the real fixture and the checker; each single-error
control is expected to be rejected at its named comparison point (identity,
response exclusivity, completion budget, coverage self-check).  These prove the
facility and comparison chain, not the DUT's full functional behavior.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.env import Issue0Request, RequestContractError, build_request
from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.env.checker import (
    CheckerError,
    IssuePipeChecker,
    check_identity,
    check_response_exclusive,
)
from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.env.monitor import CoverageRecorder, load_coverage_module

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _ex0_flat(robIdx_value: int, uopIdx: int) -> dict[str, int]:
    return {
        "ex0_observe.valid": 1,
        "ex0_observe.ctrl.robIdx_flag": 0,
        "ex0_observe.ctrl.robIdx_value": robIdx_value,
        "ex0_observe.ctrl.robIdx_isFormer": 0,
        "ex0_observe.ctrl.uopIdx": uopIdx,
    }


async def test_legal_transaction_is_accounted_on_real_dut(pipe_falu_fmul_fdiv__env):
    env = pipe_falu_fmul_fdiv__env
    request = Issue0Request(robIdx_value=11, uopIdx=1, fuType=1, opcode=1, fpWen=1, pdest=4)
    snapshots = await env.transact(request, idle_cycles=8)

    ex0_hits = [s for s in snapshots if s["ex0_observe.valid"]]
    assert len(ex0_hits) == 1
    assert ex0_hits[0]["ex0_observe.ctrl.robIdx_value"] == 11
    assert ex0_hits[0]["ex0_observe.ctrl.uopIdx"] == 1
    assert env.checker.ex0_observed == 1
    env.finish(require_complete=True)


def test_checker_accepts_matching_identity():
    checker = IssuePipeChecker()
    checker.record_offer(Issue0Request(robIdx_value=7, uopIdx=3))
    checker.observe(_ex0_flat(7, 3))
    assert checker.ex0_observed == 1
    assert checker.outstanding() == 0
    checker.finish(require_complete=True)


def test_identity_mismatch_rejected():
    expected = {"robIdx_flag": 0, "robIdx_value": 7, "robIdx_isFormer": 0, "uopIdx": 3}
    actual = {
        "ex0.ctrl.robIdx_flag": 0,
        "ex0.ctrl.robIdx_value": 8,
        "ex0.ctrl.robIdx_isFormer": 0,
        "ex0.ctrl.uopIdx": 3,
    }
    with pytest.raises(CheckerError, match="identity mismatch at ex0: robIdx_value"):
        check_identity(expected, actual, where="ex0")


def test_unexpected_ex0_rejected():
    checker = IssuePipeChecker()
    with pytest.raises(CheckerError, match="no offered uop is pending"):
        checker.observe(_ex0_flat(1, 0))


def test_dropped_response_is_incomplete():
    checker = IssuePipeChecker()
    checker.record_offer(Issue0Request(robIdx_value=2, uopIdx=0))
    with pytest.raises(CheckerError, match="never reached ex0"):
        checker.finish(require_complete=True)


def test_duplicate_response_rejected():
    checker = IssuePipeChecker()
    checker.record_offer(Issue0Request(robIdx_value=4, uopIdx=2))
    checker.observe(_ex0_flat(4, 2))
    with pytest.raises(CheckerError, match="no offered uop is pending"):
        checker.observe(_ex0_flat(4, 2))


def test_response_fail_success_exclusive_detected():
    flat = {
        "response.is0.fail": 0,
        "response.is0.success": 0,
        "response.is1.fail": 0,
        "response.is1.success": 0,
        "response.ex0.fail": 1,
        "response.ex0.success": 1,
        "response.ex1.fail": 0,
        "response.ex1.success": 0,
    }
    with pytest.raises(CheckerError, match="ex0: fail and success are both asserted"):
        check_response_exclusive(flat)


def test_coverage_self_check_injection_detected():
    cov = load_coverage_module()
    model = cov.CoverageModel()
    with pytest.raises(AssertionError, match="self-check violated"):
        model.assert_self_check(
            {
                "response_exclusive": 1,
                "cancel_side_effect": 0,
                "reset_side_effect": 0,
                "fdiv_busy_side_effect": 0,
            }
        )


def test_coverage_recorder_legal_idle_snapshot():
    cov = load_coverage_module()
    recorder = CoverageRecorder(cov.CoverageModel())
    idle = {
        "issue0_req.valid": 0,
        "flush.valid": 0,
        "ex0_observe.valid": 0,
        "wb.rob.valid": 0,
        "wakeup.m2.wen": 0,
        "wakeup.m4.wen": 0,
        "ex0_observe.ctrl.fuType": 0,
        "rd_addr.ch0.ren": 0,
        "rd_addr.ch1.ren": 0,
        "rd_addr.ch2.ren": 0,
        "response.failLat1Next": 0,
    }
    families = recorder.sample(idle)
    # Stage-15 model samples every formal family each edge; bypass is only
    # sampled while an ex0 transaction is exposed, so idle has no bypass entry.
    assert set(families) == {
        "entry",
        "pipe",
        "rdaddr",
        "wakeup",
        "fdiv_busy",
        "fdiv_complete",
        "response",
        "cancel",
        "flush",
        "reset",
    }
    assert recorder.samples == 1


def test_request_builder_rejects_unknown_field():
    with pytest.raises(RequestContractError, match="unknown request field"):
        build_request(robIdx_value=1, fuType=0, opcode=0, robIdx_valu=1)


def test_request_builder_rejects_missing_field():
    with pytest.raises(RequestContractError, match="missing required request field"):
        build_request(fuType=0, opcode=0)


def test_request_validate_rejects_out_of_domain():
    with pytest.raises(RequestContractError, match="outside the legal"):
        Issue0Request(robIdx_value=256).validate()
    with pytest.raises(RequestContractError, match="outside the legal"):
        Issue0Request(bypassDelay=(0, 4, 0)).validate()


def test_request_validate_accepts_minimal_legal_uop():
    request = build_request(
        robIdx_value=3, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=5
    )
    request.validate()
    values = request.to_values()
    assert values["valid"] == 1
    assert values["bits"]["robIdx_value"] == 3


@pytest.mark.envcheck
async def test_transaction_api_request_accept_response_finish(pipe_falu_fmul_fdiv__env):
    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=21, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=7, latency=0
    )
    tx = await env.request(request)
    assert env.accept(tx) is True
    assert tx.uid == 0
    assert tx.status() in ("accepted", "reached_ex0")

    await env.wait_response(tx, timeout_cycles=16)
    assert tx.ex0_seen is True
    assert tx.status() in ("completed", "reached_ex0")
    if tx.completed:
        # No writeback identity is fabricated: when a completion is observed it
        # must carry this uop's robIdx and declared fp write.
        assert tx.wb_robIdx == (0, 21, 0)
        assert tx.wb_fp_wen == 1
        assert tx.wb_fp_pdest == 7
    env.finish(require_complete=True)


@pytest.mark.envcheck
async def test_finish_charges_unsettled_transaction(pipe_falu_fmul_fdiv__env):
    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=31, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=2, latency=0
    )
    tx = await env.request(request)
    assert env.accept(tx) is True
    with pytest.raises(CheckerError, match="did not settle"):
        env.finish(require_complete=True, require_settled=True)
