"""Basic transaction API contract self-checks for refill_unit.

These nodes verify the public transaction API itself: field validation
(unknown, missing and out-of-range keys), the four-phase distinction between
request, acceptance, returned response and finish, sampled-width recording and
bounded task waits.  They drive the real DUT through ``env`` but are marked
selftest/envcheck so they do not count as functional scenario credit.
"""

import pytest

from suites.cache.llc.testbenches.refill_unit.env import (
    DriverValueError,
    MissingFieldError,
    OutstandingTransactionError,
    RangeValueError,
    ResponseTimeoutError,
    SPEC_SAMPLE_WIDTHS,
    TASK_FIELDS,
    TASK_WIDTHS,
    UnknownFieldError,
)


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


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_field_validation_rejects_before_driving(refill_unit_env):
    """Unknown, missing and out-of-range fields fail before any pin is claimed."""
    assert issubclass(MissingFieldError, DriverValueError)
    assert issubclass(UnknownFieldError, DriverValueError)
    assert issubclass(RangeValueError, DriverValueError)

    with pytest.raises(MissingFieldError):
        await refill_unit_env.send_alloc(set=0x10, tag=0x20)
    with pytest.raises(UnknownFieldError):
        await refill_unit_env.send_alloc(set=0x10, tag=0x20, reqID=0x30, bogus=1)
    with pytest.raises(RangeValueError):
        await refill_unit_env.send_alloc(set=1 << 13, tag=0x20, reqID=0x30)
    with pytest.raises(RangeValueError):
        await refill_unit_env.send_alloc(set=0x10, tag=0x20, reqID=0x30, valid=2)
    with pytest.raises(RangeValueError):
        await refill_unit_env.send_alloc(set=0x10, tag=0x20, reqID=0x30, resp=True)
    with pytest.raises(MissingFieldError):
        await refill_unit_env.send_resp_data(txnID=0x30, dataID=0)
    with pytest.raises(UnknownFieldError):
        await refill_unit_env.send_resp_data(txnID=0x30, dataID=0, data=0, spare=1)
    with pytest.raises(RangeValueError):
        await refill_unit_env.send_resp_data(txnID=0x30, dataID=0, data=0, valid=-1)
    with pytest.raises(RangeValueError):
        await refill_unit_env.send_resp_data(txnID=0x30, dataID=4, data=0)
    with pytest.raises(RangeValueError):
        await refill_unit_env.send_read(16)
    with pytest.raises(RangeValueError):
        await refill_unit_env.send_read(True)
    with pytest.raises(MissingFieldError):
        await refill_unit_env.send_bypass()
    with pytest.raises(MissingFieldError):
        await refill_unit_env.send_bypass(ch0={"txnID": 1})
    with pytest.raises(UnknownFieldError):
        await refill_unit_env.send_bypass(ch0={"txnID": 1, "data": 0, "extra": 1})
    with pytest.raises(RangeValueError):
        await refill_unit_env.send_cycle(task_ready=2)

    assert refill_unit_env.driver.claimed == {}


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_four_phases_and_sampled_widths(refill_unit_env):
    """Request, acceptance, response and finish are distinct and width-aware."""
    await refill_unit_env.reset()
    fields = _alloc_fields()

    # --- request offered and accepted at the rising edge ---------------------
    alloc = await refill_unit_env.send_alloc(**fields)
    assert alloc.kind == "alloc"
    assert alloc.request["valid"] == 1
    assert alloc.request["set"] == fields["set"]
    assert alloc.request["tag"] == fields["tag"]
    assert alloc.request["reqID"] == fields["reqID"]
    assert alloc.accepted is True
    assert alloc.accepted_channels == ("alloc",)

    snapshot = alloc.response
    assert snapshot.refill[0].valid == 1
    assert (snapshot.refill[0].set, snapshot.refill[0].tag) == (
        fields["set"],
        fields["tag"],
    )
    assert snapshot.refill[0].reqID == fields["reqID"]

    # Every sampled field carries its own actual width, separate from the
    # spec-precision expected values used for comparisons.
    assert set(snapshot.widths) == set(SPEC_SAMPLE_WIDTHS)
    assert snapshot.width_of("data0") == 256
    assert snapshot.width_of("data1") == 256
    assert snapshot.width_of("task.set") == TASK_WIDTHS["set"]
    assert snapshot.width_of("refill.0.reqID") == TASK_WIDTHS["reqID"]

    # A deasserted valid offers no request and is not accepted.
    noop = await refill_unit_env.send_alloc(valid=0, **fields)
    assert noop.accepted is False
    assert noop.accepted_channels == ()
    assert noop.request["valid"] == 0

    # --- responses captured, fixed answers derived from the inputs -----------
    beat0 = (1 << 255) | 0x00A1
    beat1 = (1 << 254) | 0x005B
    first_beat = await refill_unit_env.send_resp_data(
        txnID=fields["reqID"],
        opcode=fields["chiOpcode"],
        resp=0,
        srcID=fields["srcID"],
        dataID=1,
        data=beat0,
    )
    assert first_beat.accepted is True
    assert first_beat.response.task_valid == 0

    second_beat = await refill_unit_env.send_resp_data(
        txnID=fields["reqID"],
        opcode=fields["chiOpcode"],
        resp=0,
        srcID=fields["srcID"],
        dataID=2,
        data=beat1,
    )
    assert second_beat.accepted is True
    assert second_beat.response.task_valid == 1
    assert second_beat.response.data0 == beat0
    assert second_beat.response.data1 == beat1

    expected_task = {name: 0 for name in TASK_FIELDS}
    for name in TASK_FIELDS:
        if name in fields and name not in ("bufID", "resp"):
            expected_task[name] = fields[name]
    expected_task["refillTask"] = 1
    expected_task["bufID"] = 0
    expected_task["resp"] = 0
    assert dict(second_beat.response.task) == expected_task

    # --- response returned (observed) then accepted by an explicit handshake --
    refill_unit_env.expect_task(fields["reqID"])
    assert refill_unit_env.outstanding == (f"task:{fields['reqID']}",)

    offered = await refill_unit_env.wait_task(accept=False, timeout_cycles=0)
    assert offered.valid == 1
    assert offered.ready == 0
    assert offered.accepted is False
    assert offered.reqID == fields["reqID"]
    assert dict(offered.task) == expected_task
    assert offered.widths["data0"] == 256
    assert offered.resolved_obligations == (f"task:{fields['reqID']}",)
    assert refill_unit_env.outstanding == ()

    handshake = await refill_unit_env.wait_task(accept=True, timeout_cycles=0)
    assert handshake.valid == 1
    assert handshake.ready == 1
    assert handshake.accepted is True
    assert handshake.reqID == fields["reqID"]
    assert handshake.after.task_valid == 0

    # --- read response and finish --------------------------------------------
    read = await refill_unit_env.send_read(0)
    assert read.accepted is True
    assert read.response.refill[0].valid == 0
    assert read.response.data0 == beat0
    assert read.response.data1 == beat1
    assert read.response.width_of("data0") == 256

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()
    assert report.task_responses_accepted == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_finish_rejects_unresolved_obligation(refill_unit_env):
    """finish fails on an unmet response obligation and wait_task times out."""
    await refill_unit_env.reset()
    refill_unit_env.expect_task(0x123)
    assert refill_unit_env.outstanding == ("task:291",)
    with pytest.raises(OutstandingTransactionError, match="task:291"):
        await refill_unit_env.finish()
    with pytest.raises(ResponseTimeoutError):
        await refill_unit_env.wait_task(timeout_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-FIELDS")
async def test_api_real_dut_allocation_response_and_finish(
    refill_unit_env, refill_unit_reference_model, refill_unit_ut_check
):
    """Offer, accept, compare the first response, and settle with a bound."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    fields = _alloc_fields()
    allocation = await refill_unit_env.send_alloc(**fields)
    assert allocation.accepted is True
    assert allocation.accepted_channels == ("alloc",)
    assert allocation.request["valid"] == 1

    expected_response = refill_unit_reference_model.step(alloc=fields)
    refill_unit_env.compare(
        expected=expected_response.to_dict(),
        actual=allocation.response.to_dict(),
        name="refill.api.contract.alloc",
    )
    refill_unit_ut_check(
        "M-ALLOC-FIELDS-INFO",
        expected=[
            (item.valid, item.set, item.tag, item.reqID)
            for item in expected_response.refill
        ],
        actual=[
            (item.valid, item.set, item.tag, item.reqID)
            for item in allocation.response.refill
        ],
    )

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()
    expected_finish = None
    for _ in range(2):
        expected_finish = refill_unit_reference_model.step()
    refill_unit_env.compare(
        expected=expected_finish.to_dict(),
        actual=report.current.to_dict(),
        name="refill.api.contract.finish",
    )
