"""Scenario tests for LoadUnitS2 NC/MMIO classification and replay derivation."""

import pytest

from transactions import LoadUnitS2Request


def _class_request(
    *,
    tlb_access,
    pbmt,
    pmp_mmio,
    fault_field=None,
    uncache_replay=0,
    nc_replay=0,
):
    pipe_updates = {
        "bits_tlbAccessResult": tlb_access,
        "bits_pbmt": pbmt,
        "bits_uncacheReplay": uncache_replay,
        "bits_ncReplay": nc_replay,
    }
    if fault_field is not None:
        pipe_updates[fault_field] = 1
    request = LoadUnitS2Request.minimal_load(**pipe_updates)
    request = request.update_fields("pmp", mmio=pmp_mmio)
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


async def _check_classification(env, request, *, expected_nc, expected_mmio, fault_field):
    pmp_mmio = request.channel("pmp")["mmio"]
    is_uncache = bool(expected_nc or expected_mmio)
    exception = fault_field is not None
    trouble_maker = int(not exception)
    cause_0 = int(trouble_maker and is_uncache)
    cause_or = cause_0
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_nc"] == expected_nc
    assert out["bits_mmio"] == expected_mmio
    assert out["bits_pmp_mmio"] == pmp_mmio
    assert out["bits_uop_exceptionVec_4"] == 0
    af_expected = int(fault_field == "bits_uop_exceptionVec_5")
    assert out["bits_uop_exceptionVec_5"] == af_expected
    if fault_field == "bits_uop_exceptionVec_13":
        assert out["bits_uop_exceptionVec_13"] == 1
    if fault_field == "bits_uop_exceptionVec_21":
        assert out["bits_uop_exceptionVec_21"] == 1
    assert out["bits_troubleMaker"] == trouble_maker
    assert out["bits_cause_0"] == cause_0
    assert out["bits_causeOrR"] == cause_or
    for cause in (1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, cause
    should_wakeup = int(not cause_or and not is_uncache and not exception)
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == int(should_wakeup or exception)
    assert outcome.sample.field("comb", "dcacheKill") == int(exception or is_uncache)
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    expected_data_valid = int(not is_uncache)
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == expected_data_valid
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == expected_data_valid


@pytest.mark.scenario("S-CLASS-NCMMIO")
@pytest.mark.parametrize(
    "case_id,tlb_access,pbmt,pmp_mmio,fault_field,expected_nc,expected_mmio",
    [
        ("normal", 0b010, 0b00, 0, None, 0, 0),
        ("mmio-by-pmp", 0b010, 0b00, 1, None, 0, 1),
        ("nc-by-pbmt01", 0b010, 0b01, 0, None, 1, 0),
        ("nc-by-pbmt01-pmp1", 0b010, 0b01, 1, None, 1, 0),
        ("mmio-by-pbmt10", 0b010, 0b10, 0, None, 0, 1),
        ("pbmt11-neither", 0b010, 0b11, 1, None, 0, 0),
        ("tlb-miss-block", 0b000, 0b01, 0, None, 0, 0),
        ("fault5-block-nc", 0b010, 0b01, 0, "bits_uop_exceptionVec_5", 0, 0),
        ("fault13-block-mmio", 0b010, 0b10, 0, "bits_uop_exceptionVec_13", 0, 0),
        ("fault21-block-pmp-mmio", 0b010, 0b00, 1, "bits_uop_exceptionVec_21", 0, 0),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_class_nc_mmio_formula(
    env,
    case_id,
    tlb_access,
    pbmt,
    pmp_mmio,
    fault_field,
    expected_nc,
    expected_mmio,
):
    """NC/MMIO classification table with fault and TLB-miss blocking."""
    request = _class_request(
        tlb_access=tlb_access,
        pbmt=pbmt,
        pmp_mmio=pmp_mmio,
        fault_field=fault_field,
    )
    assert request.pipe_in["valid"] == 1
    await _check_classification(
        env,
        request,
        expected_nc=expected_nc,
        expected_mmio=expected_mmio,
        fault_field=fault_field,
    )


@pytest.mark.scenario("S-CLASS-FAULT-BLOCK")
@pytest.mark.parametrize(
    "case_id,tlb_access,pbmt,pmp_mmio,fault_field,expected_nc,expected_mmio",
    [
        ("positive-nc", 0b010, 0b01, 0, None, 1, 0),
        ("positive-mmio", 0b010, 0b10, 0, None, 0, 1),
        ("fault5-blocks-nc", 0b010, 0b01, 0, "bits_uop_exceptionVec_5", 0, 0),
        ("fault13-blocks-mmio", 0b010, 0b10, 0, "bits_uop_exceptionVec_13", 0, 0),
        ("fault21-blocks-pmp-mmio", 0b010, 0b00, 1, "bits_uop_exceptionVec_21", 0, 0),
        ("tlb-miss-bit1-zero-blocks", 0b000, 0b01, 0, None, 0, 0),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_class_fault_blocks_nc_mmio(
    env,
    case_id,
    tlb_access,
    pbmt,
    pmp_mmio,
    fault_field,
    expected_nc,
    expected_mmio,
):
    """Fault bits 5/13/21 or TLB miss block classification, with controls."""
    request = _class_request(
        tlb_access=tlb_access,
        pbmt=pbmt,
        pmp_mmio=pmp_mmio,
        fault_field=fault_field,
    )
    assert request.pipe_in["valid"] == 1
    await _check_classification(
        env,
        request,
        expected_nc=expected_nc,
        expected_mmio=expected_mmio,
        fault_field=fault_field,
    )


@pytest.mark.scenario("S-CLASS-REPLAY-DERIVE")
@pytest.mark.parametrize(
    "case_id,uncache_replay,nc_replay,reason,expected_is_nc_replay,expected_is_mmio_replay,expected_cause0",
    [
        ("no-replay", 0, 0, "isUncache", 0, 0, None),
        ("replay-nc-replay0", 0, 1, "isUncache", 0, 0, None),
        ("replay-mmio", 1, 0, "isUncache", 0, 1, 0),
        ("replay-nc-no-reason", 1, 1, None, 1, 0, 0),
        ("replay-nc-sq-data-invalid", 1, 1, "sqDataInvalid", 1, 0, 1),
        ("replay-nc-rar-nack", 1, 1, "rarNack", 1, 0, 1),
        ("replay-nc-raw-nack", 1, 1, "rawNack", 1, 0, 1),
        ("replay-nc-nuke", 1, 1, "nuke", 1, 0, 1),
        ("replay-nc-forward-invalid", 1, 1, "forwardInvalid", 1, 0, 1),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_class_replay_derivation_and_cause0(
    env,
    case_id,
    uncache_replay,
    nc_replay,
    reason,
    expected_is_nc_replay,
    expected_is_mmio_replay,
    expected_cause0,
):
    """Replay label derivation and cause_0 replay/non-replay reason factors."""
    request = _class_request(
        tlb_access=0b010,
        pbmt=0b01,
        pmp_mmio=0,
        uncache_replay=uncache_replay,
        nc_replay=nc_replay,
    )
    if reason == "sqDataInvalid":
        request = request.update_fields(
            "sq_forward", valid=1, bits_dataInvalid_valid=1
        )
    elif reason == "forwardInvalid":
        request = request.update_fields(
            "sq_forward", valid=1, bits_forwardInvalid=1
        )
    elif reason == "rarNack":
        request = request.update_fields("rar_query_ready", ready=0)
    elif reason == "rawNack":
        request = request.update_fields("raw_query_ready", ready=0)
    elif reason == "nuke":
        request = request.update_fields(
            "sta_nuke_query",
            req0_valid=1,
            req0_bits_robIdx_flag=0,
            req0_bits_robIdx_value=0x10,
            req0_bits_robIdx_isFormer=0,
            req0_bits_paddr=0x1230,
            req0_bits_mask=0x0001,
            req0_bits_matchType=0,
        )
    assert request.pipe_in["valid"] == 1
    assert expected_is_nc_replay == int(bool(uncache_replay) and bool(nc_replay))
    assert expected_is_mmio_replay == int(bool(uncache_replay) and not bool(nc_replay))
    is_nc_replay = bool(expected_is_nc_replay)
    is_mmio_replay = bool(expected_is_mmio_replay)
    trouble_maker = int(not is_mmio_replay)
    is_uncache = True  # fixed NC classification base: tlb hit, pbmt=01, no fault
    if expected_cause0 is None:
        resolved_cause0 = int(trouble_maker and is_uncache and not uncache_replay)
    else:
        resolved_cause0 = expected_cause0
    companion = {
        "replay-nc-sq-data-invalid": "bits_cause_4",
        "replay-nc-rar-nack": "bits_cause_9",
        "replay-nc-raw-nack": "bits_cause_10",
        "replay-nc-nuke": "bits_cause_11",
        "replay-nc-forward-invalid": "bits_cause_1",
    }.get(case_id)
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_uncacheReplay"] == uncache_replay
    assert out["bits_ncReplay"] == nc_replay
    assert out["bits_nc"] == 1
    assert out["bits_mmio"] == 0
    assert out["bits_cause_0"] == resolved_cause0
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        field = f"bits_cause_{cause}"
        wanted = resolved_cause0 if field == "bits_cause_0" else int(field == companion)
        assert out[field] == wanted, (case_id, field)
    expected_cause_or = int(bool(resolved_cause0) or bool(companion))
    assert out["bits_causeOrR"] == expected_cause_or
    assert out["bits_troubleMaker"] == trouble_maker
    expected_should_wakeup = int(
        not expected_cause_or and not is_uncache and not is_mmio_replay
    )
    assert out["bits_shouldWakeup"] == expected_should_wakeup
    assert out["bits_shouldWriteback"] == expected_should_wakeup
    assert outcome.sample.field("comb", "dcacheKill") == 1
    expected_query_valid = int(not is_mmio_replay)
    assert outcome.sample.field("rar_nuke_query", "valid") == expected_query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == expected_query_valid
    assert outcome.sample.field("rar_nuke_query", "bits_nc") == int(is_nc_replay)
    expected_data_valid = int(is_nc_replay)
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == expected_data_valid
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == expected_data_valid
