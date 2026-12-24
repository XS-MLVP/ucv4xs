"""Environment positive and single-error self-checks (not DUT functional credit).

Every negative control is expected to be rejected at the declared checker
checkpoint (occupancy comparison, issue identity, response matching, or finish
conservation).  The tests themselves pass because the injected wrong value or
missing obligation is observed by the intended check, not by a setup error.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu.checker import CheckerError, ContractError, Entry, IssueQueueModel, Ledger
from suites.backend.vec_region.testbenches.iq_vialu.coverage import build_selftest_group, get_coverage_groups, get_selftest_group
from toffee import Scoreboard, ScoreboardMismatch


READY_PAYLOAD = {
    "fuType": 0x1,
    "opcode": 0x2,
    "robIdx_flag": 0,
    "uopIdx": 1,
    "psrc_0": 4,
    "psrc_1": 5,
    "psrc_2": 6,
    "pdest": 7,
    "latency": 0,
    "srcState_0": 1,
    "srcState_1": 1,
    "srcState_2": 1,
    "srcStateV0": 1,
    "srcStateVl": 1,
}


def _payload(rob_idx_value):
    payload = dict(READY_PAYLOAD)
    payload["robIdx_value"] = rob_idx_value
    return payload


def _empty_values(**overrides):
    values = {
        "reset": 0,
        "flush_valid": 0,
        "resp_is0_success": 0,
        "resp_is0_fail": 0,
        "resp_is1_success": 0,
        "resp_is1_fail": 0,
        "enq0_valid": 0,
        "enq1_valid": 0,
        "deq_valid": 0,
        "valid_num": 0,
        "can_accept": 1,
    }
    values.update(overrides)
    return values


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_legal_accept_issue_and_complete(iq_vialu__env):
    env = iq_vialu__env
    result = await env.offer(0, _payload(1))
    assert result.accepted is True
    assert env.model.ledger.accepted == 1
    assert env.model.valid_num() == 1

    issue_seen = False
    for _ in range(20):
        snapshot = (await env.idle(1))[0]
        if snapshot.deq_valid:
            issue_seen = True
            break
    assert issue_seen is True, "ready entry was never issued"
    await env.flush(level=0, robIdx_flag=0, robIdx_value=0, isFormer=0)
    await env.idle(1)
    assert env.last_snapshot.valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["issued"] >= 1
    assert summary["cancelled"] >= 1


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_legal_multi_accept_flush_conservation(iq_vialu__env):
    env = iq_vialu__env
    for rob in (1, 2, 3):
        result = await env.offer(0, _payload(rob))
        assert result.accepted is True
    assert env.model.ledger.accepted == 3
    assert env.model.valid_num() == 3

    await env.flush(level=0, robIdx_flag=0, robIdx_value=0, isFormer=0)
    await env.idle(1)
    assert env.last_snapshot.valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["offered"] == 3
    assert summary["accepted"] == 3
    assert summary["cancelled"] >= 1
    assert summary["accepted"] == (
        summary["completed"] + summary["cancelled"] + summary["outstanding"]
    )


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_zero_accept_when_flush_suppresses_enq(iq_vialu__env):
    env = iq_vialu__env
    plan = env._enq_plan(0, _payload(9))
    plan.update(
        {
            "flush_valid": 1,
            "flush_level": 0,
            "flush_robIdx_flag": 0,
            "flush_robIdx_value": 0,
            "flush_robIdx_isFormer": 0,
        }
    )
    await env.pulse(plan)
    assert env.model.ledger.offered == 1
    assert env.model.ledger.rejected == 1
    assert env.model.ledger.accepted == 0
    assert env.model.valid_num() == 0
    summary = await env.finish(require_empty=True)
    assert summary["accepted"] == 0


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_finish_detects_accepted_without_completion(iq_vialu__env):
    env = iq_vialu__env
    result = await env.offer(0, _payload(11))
    assert result.accepted is True
    assert env.model.ledger.outstanding
    with pytest.raises(CheckerError, match="unretired"):
        await env.finish(require_empty=True)


@pytest.mark.envcheck
@pytest.mark.selftest
def test_checker_rejects_wrong_occupancy():
    model = IssueQueueModel()
    board = Scoreboard("occupancy-negative")
    with pytest.raises(ScoreboardMismatch):
        model.step(_empty_values(valid_num=5), board)


@pytest.mark.envcheck
@pytest.mark.selftest
def test_checker_rejects_unknown_issue_identity():
    model = IssueQueueModel()
    board = Scoreboard("issue-negative")
    values = _empty_values(
        deq_valid=1,
        deq_bits_robIdx_flag=0,
        deq_bits_robIdx_value=7,
        deq_bits_robIdx_isFormer=0,
        deq_bits_uopIdx=1,
    )
    with pytest.raises(CheckerError, match="not a live entry"):
        model.step(values, board)


@pytest.mark.envcheck
@pytest.mark.selftest
def test_checker_rejects_duplicate_and_dropped_response():
    model = IssueQueueModel()
    entry = Entry(identity=(0, 1, 0, 1), port=0)
    entry.issued = True
    entry.timer = 0
    model.staging[0] = entry
    model.ledger.accept(entry.identity)
    model._apply_responses({"resp_is0_success": 1})
    assert entry.identity not in model.ledger.outstanding
    with pytest.raises(CheckerError, match="matched 0"):
        model._apply_responses({"resp_is0_success": 1})

    dropped = IssueQueueModel()
    with pytest.raises(CheckerError, match="matched 0"):
        dropped._apply_responses({"resp_is1_fail": 1})


@pytest.mark.envcheck
@pytest.mark.selftest
def test_checker_accepts_matching_success_and_fail():
    success = IssueQueueModel()
    done = Entry(identity=(0, 1, 0, 1), port=0)
    done.issued = True
    done.timer = 0
    success.staging[0] = done
    success.ledger.accept(done.identity)
    success._apply_responses({"resp_is0_success": 1})
    assert success.ledger.completed == 1
    assert done.identity not in success.ledger.outstanding

    replay = IssueQueueModel()
    pending = Entry(identity=(0, 2, 0, 1), port=0)
    pending.issued = True
    pending.timer = 1
    replay.staging[0] = pending
    replay.ledger.accept(pending.identity)
    replay._apply_responses({"resp_is1_fail": 1})
    assert pending.issued is False
    assert pending.timer == 0
    assert replay.ledger.outstanding == {pending.identity}
    assert replay.ledger.completed == 0


@pytest.mark.envcheck
@pytest.mark.selftest
def test_ledger_rejects_broken_conservation():
    ledger = Ledger()
    ledger.offer(True)
    ledger.accept((0, 1, 0, 1))
    with pytest.raises(CheckerError, match="unretired"):
        ledger.finish(require_empty=True)
    ledger.offer(True)
    with pytest.raises(CheckerError, match="offer conservation"):
        ledger.finish()


@pytest.mark.envcheck
@pytest.mark.selftest
def test_staging_reassert_without_transfer_is_illegal():
    model = IssueQueueModel()
    entry = Entry(identity=(0, 1, 0, 1), port=0)
    model.staging[0] = entry
    for index in range(14):
        model.fast[index] = Entry(identity=(0, 100 + index, 0, 0), port=0)
    assert model.legal_offer(0, valid=1, flush=False) is False
    with pytest.raises(ContractError, match="occupied"):
        model._apply_enq(_enq_values_for_illegal())


def _enq_values_for_illegal():
    values = _empty_values(enq0_valid=1)
    prefix = "enq0_bits_"
    for name in (
        "robIdx_flag",
        "robIdx_value",
        "robIdx_isFormer",
        "uopIdx",
    ):
        values[prefix + name] = 1
    return values


@pytest.mark.envcheck
@pytest.mark.selftest
def test_auxiliary_coverage_group_is_capture_false_and_isolated(iq_vialu__native_dut):
    native_dut = iq_vialu__native_dut
    group = get_selftest_group()
    assert group not in get_coverage_groups()
    bound = build_selftest_group(native_dut)
    native_dut.Step(1)
    bound.sample({"issue_valid": int(native_dut.out_deq_0_valid.value)})
    report = bound.report()
    assert report["samples"] >= 1
    assert report["schema"]["name"] == "selftest_issue_valid"
