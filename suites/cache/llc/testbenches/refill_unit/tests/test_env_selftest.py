"""Environment self-checks for refill_unit (not DUT functional credit).

These tests verify the test environment itself: real port binding through the
single Execution, snapshot decoding, Scoreboard comparison and rejection
controls.  Selftest nodes pause managed functional coverage and do not mark
any DUT requirement as covered.
"""

from copy import deepcopy

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.cache.llc.testbenches.refill_unit.env import (
    DriverConflictError,
    DriverValueError,
    INPUT_PORT_SPECS,
    OUTPUT_PORT_SPECS,
    OutstandingTransactionError,
    TASK_FIELDS,
)


AUX_ENV_COVERAGE = CoverGroupDef(
    "env-selftest",
    (
        CoverPointDef(
            "sample_kind",
            {"empty": Bin.values("empty"), "alloc": Bin.values("alloc")},
            description="[ENV-SELFTEST] auxiliary capture=False group",
        ),
    ),
    goal=100.0,
    description="Auxiliary capture=False cover group for environment selftests.",
)


def _empty_outputs() -> dict:
    return {
        "task_valid": 0,
        "task": {field: 0 for field in TASK_FIELDS},
        "data0": 0,
        "data1": 0,
        "refill": [
            {"valid": 0, "set": 0, "tag": 0, "reqID": 0} for _ in range(16)
        ],
    }


def _alloc_outputs(set_value: int, tag_value: int, req_id: int) -> dict:
    expected = _empty_outputs()
    expected["refill"][0] = {
        "valid": 1,
        "set": set_value,
        "tag": tag_value,
        "reqID": req_id,
    }
    return expected


def _alloc_fields() -> dict:
    return dict(
        set=0x0123,
        bank=2,
        tag=0x1234567,
        off=0x2A,
        size=5,
        bufID=0xE,
        reqID=0x456,
        replSnp=0,
        snpVec_0=0,
        tgtID=0x321,
        srcID=0x654,
        txnID=0x789,
        dbID=0xABC,
        fwdNID=0x111,
        fwdTxnID=0x222,
        chiOpcode=0x22,
        resp=1,
        fwdState=3,
        pCrdType=7,
        retToSrc=1,
        doNotGoToSD=1,
        expCompAck=1,
        allowRetry=1,
        order=2,
        memAttr_allocate=1,
        memAttr_cacheable=1,
        memAttr_device=0,
        memAttr_ewa=1,
        snpAttr=1,
        state_w_snpRsp=0,
        isWrite=0,
    )


def _expected_issue_outputs(beat0: int, beat1: int) -> dict:
    expected = _empty_outputs()
    expected["task_valid"] = 1
    expected["task"] = {
        **{field: 0 for field in TASK_FIELDS},
        "set": 0x0123,
        "bank": 2,
        "tag": 0x1234567,
        "off": 0x2A,
        "size": 5,
        "refillTask": 1,
        "bufID": 0,
        "reqID": 0x456,
        "replSnp": 0,
        "snpVec_0": 0,
        "tgtID": 0x321,
        "srcID": 0x654,
        "txnID": 0x789,
        "dbID": 0xABC,
        "fwdNID": 0x111,
        "fwdTxnID": 0x222,
        "chiOpcode": 0x22,
        "resp": 0,
        "fwdState": 3,
        "pCrdType": 7,
        "retToSrc": 1,
        "doNotGoToSD": 1,
        "expCompAck": 1,
        "allowRetry": 1,
        "order": 2,
        "memAttr_allocate": 1,
        "memAttr_cacheable": 1,
        "memAttr_device": 0,
        "memAttr_ewa": 1,
        "snpAttr": 1,
    }
    expected["data0"] = beat0
    expected["data1"] = beat1
    expected["refill"][0] = {
        "valid": 1,
        "set": 0x0123,
        "tag": 0x1234567,
        "reqID": 0x456,
    }
    return expected


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_sampling(refill_unit_env):
    """Asynchronous reset clears every observable output across hold/release."""
    observation = await refill_unit_env.reset(hold_cycles=2)
    expected = _empty_outputs()
    refill_unit_env.compare(
        expected=expected,
        actual=observation.immediate.to_dict(),
        name="refill.env.reset.immediate",
    )
    for index, held in enumerate(observation.held):
        refill_unit_env.compare(
            expected=expected,
            actual=held.to_dict(),
            name=f"refill.env.reset.held[{index}]",
        )
    refill_unit_env.compare(
        expected=expected,
        actual=observation.released.to_dict(),
        name="refill.env.reset.released",
    )

    negative = deepcopy(observation.released.to_dict())
    negative["refill"][3]["valid"] = 1
    with pytest.raises(ScoreboardMismatch, match="refill"):
        refill_unit_env.compare(
            expected=expected,
            actual=negative,
            name="refill.env.reset.released",
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_alloc_sampling(refill_unit_env):
    """One allocation lands at index 0 and is visible in the sampled snapshot."""
    await refill_unit_env.reset()
    snapshot = await refill_unit_env.alloc(set=0x1234, tag=0x5A5A5A, reqID=0x345, bufID=0xF)
    expected = _alloc_outputs(0x1234, 0x5A5A5A, 0x345)
    refill_unit_env.compare(
        expected=expected,
        actual=snapshot.to_dict(),
        name="refill.env.alloc",
    )

    negative = deepcopy(snapshot.to_dict())
    negative["refill"][0]["reqID"] ^= 0x1
    with pytest.raises(ScoreboardMismatch, match="reqID"):
        refill_unit_env.compare(
            expected=expected,
            actual=negative,
            name="refill.env.alloc",
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_two_beat_issue_and_read(refill_unit_env):
    """Two data beats make buffer 0 eligible; read clears valid and keeps data."""
    await refill_unit_env.reset()
    await refill_unit_env.alloc(**_alloc_fields())
    beat0 = (1 << 255) | 0xAA
    beat1 = (1 << 254) | 0x55
    await refill_unit_env.resp_data(
        txnID=0x456, opcode=0x22, resp=0, srcID=0x654, dataID=1, data=beat0
    )
    issue = await refill_unit_env.resp_data(
        txnID=0x456, opcode=0x22, resp=0, srcID=0x654, dataID=2, data=beat1
    )
    expected = _expected_issue_outputs(beat0, beat1)
    refill_unit_env.compare(
        expected=expected,
        actual=issue.to_dict(),
        name="refill.env.issue",
    )

    negative = deepcopy(issue.to_dict())
    negative["task"]["resp"] ^= 0x1
    with pytest.raises(ScoreboardMismatch, match="resp"):
        refill_unit_env.compare(
            expected=expected,
            actual=negative,
            name="refill.env.issue",
        )

    read_snapshot = await refill_unit_env.read(0)
    expected_after_read = _empty_outputs()
    expected_after_read["data0"] = beat0
    expected_after_read["data1"] = beat1
    expected_after_read["refill"][0] = {
        "valid": 0,
        "set": 0x0123,
        "tag": 0x1234567,
        "reqID": 0x456,
    }
    refill_unit_env.compare(
        expected=expected_after_read,
        actual=read_snapshot.to_dict(),
        name="refill.env.read",
    )

    negative_read = deepcopy(read_snapshot.to_dict())
    negative_read["data1"] ^= 1 << 254
    with pytest.raises(ScoreboardMismatch, match="data1"):
        refill_unit_env.compare(
            expected=expected_after_read,
            actual=negative_read,
            name="refill.env.read",
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_width_restoration_control(refill_unit_env):
    """The same comparison path checks the restored top bit at spec width."""
    expected = _empty_outputs()
    expected["data0"] = 1 << 255
    expected["data1"] = 1 << 254
    refill_unit_env.compare(expected=expected, actual=deepcopy(expected), name="refill.env.width")

    negative = deepcopy(expected)
    negative["data0"] ^= 1 << 255
    with pytest.raises(ScoreboardMismatch, match="data0"):
        refill_unit_env.compare(
            expected=expected,
            actual=negative,
            name="refill.env.width",
        )

    report = refill_unit_env.width_report()
    assert set(report) == {"clock", *INPUT_PORT_SPECS, *OUTPUT_PORT_SPECS}
    assert all(width > 0 for width in report.values())


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_driver_ownership_controls(refill_unit_env):
    """The single driver accepts a legal claim and rejects conflicts/overruns."""
    driver = refill_unit_env.driver
    driver.begin_cycle()
    accepted = driver.claim("alloc", {"io_alloc_valid": 1})
    assert accepted == {"io_alloc_valid": 1}

    with pytest.raises(DriverConflictError):
        driver.claim("second", {"io_alloc_valid": 1})

    with pytest.raises(DriverValueError):
        driver.claim("too_wide", {"io_alloc_bits_task_set": 1 << 13})

    with pytest.raises(DriverValueError):
        driver.claim("unknown", {"no_such_port": 1})

    driver.begin_cycle()
    with pytest.raises(DriverValueError):
        driver.claim("negative", {"io_read_bits_id": -1})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_coverage_hit_control():
    """Auxiliary capture=False coverage records hits without formal credit."""
    group = AUX_ENV_COVERAGE.instantiate("env.selftest.aux", capture=False)
    assert group.samples == 0
    group.sample({"sample_kind": "empty"}, details=False)
    assert group.report()["points"][0]["counts"]["empty"] == 1
    assert group.report()["points"][0]["counts"]["alloc"] == 0
    group.sample({"sample_kind": "alloc"}, details=False)
    assert group.report()["points"][0]["counts"]["alloc"] == 1
    assert group.samples == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_completion_controls(refill_unit_env):
    """finish passes after settlement and rejects one unresolved obligation."""
    await refill_unit_env.reset()
    await refill_unit_env.alloc(**_alloc_fields())
    beat0 = (1 << 255) | 0xAA
    beat1 = (1 << 254) | 0x55
    await refill_unit_env.resp_data(
        txnID=0x456, opcode=0x22, resp=0, srcID=0x654, dataID=1, data=beat0
    )
    issue = await refill_unit_env.resp_data(
        txnID=0x456, opcode=0x22, resp=0, srcID=0x654, dataID=2, data=beat1
    )
    assert issue.task_valid == 1
    assert issue.task["reqID"] == 0x456

    refill_unit_env.expect_task(0x456)
    task = await refill_unit_env.wait_task(accept=True, timeout_cycles=2)
    expected_issue = _expected_issue_outputs(beat0, beat1)
    refill_unit_env.compare(
        expected=expected_issue["task"],
        actual=task.task,
        name="refill.env.finish.task",
    )
    refill_unit_env.compare(
        expected={"data0": beat0, "data1": beat1},
        actual={"data0": task.data0, "data1": task.data1},
        name="refill.env.finish.data",
    )
    await refill_unit_env.read(0)
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()
    assert report.task_responses_observed == 1
    assert report.task_responses_accepted == 1

    # Keep the known-good state and alter one obligation: finish must report
    # the first error and leave debt intact rather than fabricating completion.
    refill_unit_env.expect_task(0x456)
    with pytest.raises(OutstandingTransactionError, match=r"task:1110"):
        await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert refill_unit_env.outstanding == ("task:1110",)
