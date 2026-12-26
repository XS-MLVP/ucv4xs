"""Self-checks for the public AtomicsUnit transaction API.

These validate the request/accept/response/finish phase boundary, input
validation and response sampling-width reporting.  They are environment
self-checks, not DUT functional scenario credit.
"""

import pytest

from ut_project.env import (
    AMO_OPCODE_LR,
    OUTPUT_PINS,
    SIZE_B,
    SPEC_WIDTHS,
    DcacheResponse,
    DtlbsResponse,
    EnvError,
    EnvValidationError,
    StaRequest,
    StdRequest,
    coerce_dcache_response,
    coerce_dtlb_response,
    coerce_sta_request,
    coerce_std_request,
    encode_fu_op_type,
)


VALID_STA = {
    "fu_op_type": encode_fu_op_type(AMO_OPCODE_LR, SIZE_B),
    "src0": 0x1000,
    "rob_idx_value": 7,
    "rob_idx_flag": 0,
    "rob_idx_is_former": 0,
    "pdest": 5,
}
VALID_STD = {"lane": 0, "uop_idx": 0, "src0": 0x1122334455667788}
VALID_DTLB = {
    "paddr": 0x2000,
    "gpaddr": 0,
    "fullva": 0x1000,
    "pbmt": 0,
    "miss": 0,
    "is_vs_nonleaf": 0,
    "gpf_ld": 0,
    "gpf_st": 0,
    "pf_ld": 0,
    "pf_st": 0,
    "af_ld": 0,
    "af_st": 0,
}
VALID_DCACHE = {
    "data": 0x1122334455667788,
    "id": 0,
    "miss": 0,
    "replay": 0,
    "error": 0,
    "tl_denied": 0,
    "tl_corrupt": 0,
}


def _assert_missing(fn, fields, field_name):
    try:
        fn(fields)
    except EnvValidationError as exc:
        assert "missing required fields" in str(exc)
        assert field_name in str(exc)
    else:
        raise AssertionError("missing field was not rejected")


def _assert_unknown(fn, fields, field_name):
    try:
        fn(fields)
    except EnvValidationError as exc:
        assert "unknown fields" in str(exc)
        assert field_name in str(exc)
    else:
        raise AssertionError("unknown field was not rejected")


@pytest.mark.selftest
def test_transaction_api_mapping_validation():
    """Unknown, missing and out-of-range transaction fields are rejected."""
    assert coerce_sta_request(VALID_STA) == StaRequest(**VALID_STA)
    assert coerce_std_request(VALID_STD) == StdRequest(**VALID_STD)
    assert coerce_dtlb_response(VALID_DTLB) == DtlbsResponse(**VALID_DTLB)
    assert coerce_dcache_response(VALID_DCACHE) == DcacheResponse(**VALID_DCACHE)

    missing_sta = dict(VALID_STA)
    del missing_sta["src0"]
    _assert_missing(coerce_sta_request, missing_sta, "src0")
    _assert_unknown(coerce_sta_request, {**VALID_STA, "bogus": 1}, "bogus")
    with pytest.raises(EnvValidationError, match="invalid sta request"):
        coerce_sta_request({**VALID_STA, "pdest": 0x100})
    with pytest.raises(EnvValidationError, match="invalid sta request"):
        coerce_sta_request({**VALID_STA, "fu_op_type": 0x1000})
    with pytest.raises(EnvValidationError, match="invalid sta request"):
        coerce_sta_request({**VALID_STA, "src0": 1 << 64})

    missing_std = dict(VALID_STD)
    del missing_std["uop_idx"]
    _assert_missing(coerce_std_request, missing_std, "uop_idx")
    _assert_unknown(coerce_std_request, {**VALID_STD, "uopIdx": 0}, "uopIdx")
    with pytest.raises(EnvValidationError, match="invalid std request"):
        coerce_std_request({**VALID_STD, "lane": 2})

    missing_dtlb = dict(VALID_DTLB)
    del missing_dtlb["paddr"]
    _assert_missing(coerce_dtlb_response, missing_dtlb, "paddr")
    _assert_unknown(coerce_dtlb_response, {**VALID_DTLB, "error": 0}, "error")
    with pytest.raises(EnvValidationError, match="invalid dtlb response"):
        coerce_dtlb_response({**VALID_DTLB, "pbmt": 4})

    missing_dcache = dict(VALID_DCACHE)
    del missing_dcache["id"]
    _assert_missing(coerce_dcache_response, missing_dcache, "id")
    _assert_unknown(coerce_dcache_response, {**VALID_DCACHE, "ready": 1}, "ready")
    with pytest.raises(EnvValidationError, match="invalid dcache response"):
        coerce_dcache_response({**VALID_DCACHE, "data": 1 << 128})

    # Typed dataclass constructors reject the same value domains.
    with pytest.raises(ValueError):
        StaRequest(fu_op_type=0x1000)
    with pytest.raises(ValueError):
        StdRequest(lane=2, uop_idx=0, src0=0)
    with pytest.raises(ValueError):
        DtlbsResponse(pbmt=4)
    with pytest.raises(ValueError):
        DcacheResponse(miss=2)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_transaction_api_rejects_bad_mapping_and_static(env):
    """The public environment entry rejects bad fields before driving any cycle."""
    bad_sta = dict(VALID_STA)
    del bad_sta["rob_idx_value"]
    with pytest.raises(EnvValidationError) as excinfo:
        await env.offer_request(bad_sta)
    assert "rob_idx_value" in str(excinfo.value)
    with pytest.raises(EnvValidationError) as excinfo:
        await env.offer_request({**VALID_STA, "extra_field": 0})
    assert "extra_field" in str(excinfo.value)
    with pytest.raises(EnvValidationError):
        await env.offer_request({**VALID_STA, "pdest": 256})
    with pytest.raises(EnvValidationError):
        env.set_static(unknown_level=1)
    with pytest.raises(EnvValidationError):
        env.set_static(sbuf_empty=2)
    assert env._active_transaction() is None


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_transaction_api_offer_accept_response_finish(env):
    """Offer, acceptance, response and finish are distinct callable phases."""
    session = await env.offer_request(
        VALID_STA,
        stds=[VALID_STD],
        dtlb_responses=[VALID_DTLB],
        dcache_responses=[VALID_DCACHE],
        max_cycles=40,
    )
    assert session.offered_cycle == 1
    assert session.step == 1

    acceptance = await env.wait_accepted(session, timeout_cycles=8)
    assert acceptance.accepted is True
    assert acceptance.accepted_cycle == 1
    assert acceptance.waited_cycles == 0
    assert acceptance.fields == StaRequest(**VALID_STA).fields

    response = await env.receive_response(session, timeout_cycles=40)
    assert response.acceptance.accepted is True
    assert len(response.to_rob_events) == 1
    assert len(response.to_int_rf_events) == 1
    assert len(response.dcache_req_handshakes) == 1
    assert set(response.sampled_widths) == set(OUTPUT_PINS)
    for field_name, pin in OUTPUT_PINS.items():
        assert response.sampled_widths[field_name] == SPEC_WIDTHS[pin]
    assert response.last_snapshot() is not None

    report = await env.finish(session, observe_cycles=2, timeout_cycles=8)
    assert report.completed is True
    assert report.idle is True
    assert report.quiet_cycles == 2
    assert report.extra_to_rob == 0
    assert report.extra_to_int_rf == 0
    assert report.to_rob_count == 1
    assert report.to_int_rf_count == 1
    assert env._active_transaction() is None


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_transaction_api_phase_order_enforced(env):
    """finish cannot silently perform the response phase."""
    session = await env.offer_request(
        VALID_STA,
        stds=[VALID_STD],
        dtlb_responses=[VALID_DTLB],
        dcache_responses=[VALID_DCACHE],
        max_cycles=40,
    )
    await env.wait_accepted(session, timeout_cycles=8)
    with pytest.raises(EnvError, match="call receive_response before finish"):
        await env.finish(session, observe_cycles=2)
