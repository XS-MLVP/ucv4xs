"""Scenario tests for LoadUnitS2 five-source forward coverage and sqDataInvalid."""

import pytest

from transactions import LoadUnitS2Request


def _forward_mask_fields(value):
    return {f"bits_forwardMask_{bit}": (value >> bit) & 1 for bit in range(16)}


def _build_forward_request(
    *,
    mask,
    sq_valid=0,
    sq_mask=0,
    sbuffer_valid=0,
    sbuffer_mask=0,
    uncache_valid=0,
    uncache_mask=0,
    mshr_valid=0,
    mshr_mask=0,
    tld_valid=0,
    sq_data_invalid_valid=0,
    sq_data_invalid_value=0x2A,
):
    request = LoadUnitS2Request.minimal_load(bits_mask=mask)
    request = request.update_fields(
        "sq_forward",
        valid=sq_valid,
        bits_dataInvalid_valid=sq_data_invalid_valid,
        bits_dataInvalid_bits_first_flag=0,
        bits_dataInvalid_bits_second_flag=0,
        bits_dataInvalid_bits_value=sq_data_invalid_value,
        **_forward_mask_fields(sq_mask),
    )
    request = request.update_fields(
        "sbuffer_forward",
        valid=sbuffer_valid,
        **_forward_mask_fields(sbuffer_mask),
    )
    request = request.update_fields(
        "uncache_forward",
        valid=uncache_valid,
        **_forward_mask_fields(uncache_mask),
    )
    request = request.update_fields(
        "mshr_forward",
        valid=mshr_valid,
        bits_denied=0,
        bits_corrupt=0,
        **_forward_mask_fields(mshr_mask),
    )
    request = request.update_fields("tld_forward", valid=tld_valid)
    return request


async def _settle(env, request, *, expect_valid=1):
    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.uid == 0
    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == expect_valid
    assert response.completed is (expect_valid == 1)
    assert response.cancelled is (expect_valid == 0)
    assert response.input_identity == request.pipe_identity()
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 1,
        "accepted": 1,
        "completed": expect_valid,
        "cancelled": 1 - expect_valid,
        "outstanding": 0,
    }
    assert result["cycles"] == 2
    assert result["scoreboard"].failed == 0
    return outcome, response


async def _check_forward_projection(
    env, request, *, expected_full, expected_need_dcache, sq_data_invalid=0
):
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_cause_4"] == sq_data_invalid
    assert out["bits_cause_5"] == 0
    assert out["bits_cause_6"] == expected_need_dcache
    assert out["bits_cause_8"] == 0
    for cause in (0, 1, 2, 3, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, cause
    assert out["bits_causeOrR"] == expected_need_dcache
    assert out["bits_troubleMaker"] == 1
    assert out["bits_shouldFastReplay"] == 0
    assert out["bits_shouldWakeup"] == expected_full
    assert out["bits_shouldWriteback"] == expected_full
    assert outcome.sample.field("comb", "dcacheKill") == 0
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == expected_full
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == expected_full


@pytest.mark.scenario("S-FWD-COVER-FULL")
@pytest.mark.parametrize(
    "case_id,mask,sq_mask,sbuffer_mask,uncache_mask,mshr_mask,tld_valid,expected_full,expected_need_dcache",
    [
        ("sq-full", 0x000F, 0x000F, 0, 0, 0, 0, 1, 0),
        ("store-union-full", 0x000F, 0x0003, 0x000C, 0, 0, 0, 1, 0),
        ("mshr-full", 0x000F, 0, 0, 0, 0x000F, 0, 1, 0),
        ("tld-valid", 0x000F, 0, 0, 0, 0, 1, 1, 0),
        ("mask-zero", 0, 0, 0, 0, 0, 0, 1, 0),
        ("uncovered", 0x000F, 0x0007, 0, 0, 0, 0, 0, 1),
        ("store-and-mshr-not-union", 0x000F, 0x0003, 0, 0, 0x000C, 0, 0, 1),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_fwd_cover_full_classification(
    env,
    case_id,
    mask,
    sq_mask,
    sbuffer_mask,
    uncache_mask,
    mshr_mask,
    tld_valid,
    expected_full,
    expected_need_dcache,
):
    """Full/partial forward cover through cause_6 and query dataValid."""
    request = _build_forward_request(
        mask=mask,
        sq_valid=int(sq_mask != 0),
        sq_mask=sq_mask,
        sbuffer_valid=int(sbuffer_mask != 0),
        sbuffer_mask=sbuffer_mask,
        uncache_valid=int(uncache_mask != 0),
        uncache_mask=uncache_mask,
        mshr_valid=int(mshr_mask != 0),
        mshr_mask=mshr_mask,
        tld_valid=tld_valid,
    )
    # Project needDCacheAccess through cause_6 and dataValid.
    request = request.update_fields("dcache_resp", bits_miss=1)
    assert request.pipe_in["valid"] == 1
    await _check_forward_projection(
        env,
        request,
        expected_full=expected_full,
        expected_need_dcache=expected_need_dcache,
    )


@pytest.mark.scenario("S-FWD-PARTIAL-BOUNDARY")
@pytest.mark.parametrize(
    "case_id,mask,sq_mask,sbuffer_mask,mshr_mask,tld_valid,expected_full,expected_need_dcache",
    [
        ("sq-missing-byte3", 0x000F, 0x0007, 0, 0, 0, 0, 1),
        ("union-covers-byte3", 0x000F, 0x0007, 0x0008, 0, 0, 1, 0),
        ("mshr-partial", 0x000F, 0, 0, 0x0007, 0, 0, 1),
        ("tld-valid-alone", 0x000F, 0, 0, 0, 1, 1, 0),
        ("single-byte-covered", 0x0001, 0x0001, 0, 0, 0, 1, 0),
        ("single-byte-uncovered", 0x0001, 0x0002, 0, 0, 0, 0, 1),
        ("full16-mask-uncovered", 0xFFFF, 0x7FFF, 0, 0, 0, 0, 1),
        ("zero-mask", 0, 0, 0, 0, 0, 1, 0),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_fwd_partial_byte_boundary(
    env,
    case_id,
    mask,
    sq_mask,
    sbuffer_mask,
    mshr_mask,
    tld_valid,
    expected_full,
    expected_need_dcache,
):
    """Byte-level partial coverage boundary compared through projections."""
    request = _build_forward_request(
        mask=mask,
        sq_valid=int(sq_mask != 0),
        sq_mask=sq_mask,
        sbuffer_valid=int(sbuffer_mask != 0),
        sbuffer_mask=sbuffer_mask,
        mshr_valid=int(mshr_mask != 0),
        mshr_mask=mshr_mask,
        tld_valid=tld_valid,
    )
    request = request.update_fields("dcache_resp", bits_miss=1)
    assert request.pipe_in["valid"] == 1
    await _check_forward_projection(
        env,
        request,
        expected_full=expected_full,
        expected_need_dcache=expected_need_dcache,
    )


@pytest.mark.scenario("S-FWD-SQINVALID")
@pytest.mark.parametrize(
    "sq_valid,data_invalid_valid,expected_sq_data_invalid,expected_cause4",
    [
        (1, 1, 1, 1),
        (1, 0, 0, 0),
        (0, 1, 0, 0),
        (0, 0, 0, 0),
    ],
    ids=["sq1-dinv1", "sq1-dinv0", "sq0-dinv1", "sq0-dinv0"],
)
async def test_fwd_sq_data_invalid_gate_and_idx_passthrough(
    env, sq_valid, data_invalid_valid, expected_sq_data_invalid, expected_cause4
):
    """sqDataInvalid valid gate, cause_4 projection and SqIdx passthrough."""
    request = _build_forward_request(
        mask=0x000F,
        sq_valid=sq_valid,
        sq_mask=0x000F,
        sq_data_invalid_valid=data_invalid_valid,
        sq_data_invalid_value=0x2A,
    )
    request = request.update_fields("dcache_resp", bits_miss=1)
    assert request.pipe_in["valid"] == 1
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_cause_4"] == expected_cause4
    expected_full = int(not expected_sq_data_invalid)
    expected_need_dcache = expected_sq_data_invalid
    assert out["bits_cause_5"] == 0
    assert out["bits_cause_6"] == expected_need_dcache
    assert out["bits_cause_8"] == 0
    assert out["bits_causeOrR"] == expected_sq_data_invalid
    assert out["bits_shouldWakeup"] == expected_full
    assert out["bits_shouldWriteback"] == expected_full
    assert outcome.sample.field("comb", "dcacheKill") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == expected_full
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == expected_full
    sq = request.channel("sq_forward")
    assert out["bits_dataInvalidSqIdx_first_flag"] == sq["bits_dataInvalid_bits_first_flag"]
    assert out["bits_dataInvalidSqIdx_second_flag"] == sq["bits_dataInvalid_bits_second_flag"]
    assert out["bits_dataInvalidSqIdx_value"] == 0x2A
