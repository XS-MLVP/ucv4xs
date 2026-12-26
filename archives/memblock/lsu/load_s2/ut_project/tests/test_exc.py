"""Scenario tests for LoadUnitS2 AF/AM/HWE recomputation."""

import pytest

from transactions import LoadUnitS2Request


def _apply(request, channel_updates):
    for channel, values in channel_updates.items():
        request = request.update_fields(channel, **values)
    return request


async def _settle(env, request, *, expect_valid=1):
    """Offer one valid transaction, settle its bounded response, and finish."""
    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.uid == 0
    assert outcome.cycle_index == 0
    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == expect_valid
    assert response.expected_valid == expect_valid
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


@pytest.mark.scenario("S-AF-SOURCES")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_af",
    [
        ("zero-control", {}, {}, 0),
        ("input-exc5", {"bits_uop_exceptionVec_5": 1}, {}, 1),
        ("instrtype1-is-uncache", {"bits_accessType_instrType": 2, "bits_pbmt": 1}, {}, 1),
        ("unalign-is-mmio", {"bits_align": 0, "bits_pbmt": 2}, {}, 1),
        (
            "mshr-denied",
            {},
            {"mshr_forward": {"valid": 1, "bits_denied": 1, "bits_corrupt": 0}},
            1,
        ),
        (
            "tld-denied",
            {},
            {"tld_forward": {"valid": 1, "bits_denied": 1, "bits_corrupt": 0}},
            1,
        ),
        (
            "bypass-nderr",
            {},
            {"uncache_bypass": {"valid": 1, "bits_nderr": 1, "bits_derr": 0}},
            1,
        ),
        (
            "mshr-and-tld-denied",
            {},
            {
                "mshr_forward": {"valid": 1, "bits_denied": 1, "bits_corrupt": 0},
                "tld_forward": {"valid": 1, "bits_denied": 1, "bits_corrupt": 0},
            },
            1,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_af_sources_or_and_zero_control(
    env, case_id, pipe_updates, channel_updates, expected_af
):
    """Isolate each AF source and compare with an all-zero control.

    Stimulus: valid=1, instrType[1]=0, align=1 baseline; each sample sets one
    AF source (input exceptionVec_5, instrType[1]&isUncache, ~align&isMMIO,
    mshr/tld forward denied, uncache bypass nderr) plus a two-source sample.

    Expected: next-cycle exceptionVec_5 equals the OR of the sources; each
    source sets it, the zero control does not; downstream valid/dcacheKill/
    shouldWakeup/shouldWriteback reflect exception participation.

    Completion: every isolated source and the zero control are driven through
    the real DUT, checked at t+1 and same-cycle dcacheKill, then reconciled by
    env.finish().
    """
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_uop_exceptionVec_5"] == expected_af
    assert out["bits_uop_exceptionVec_4"] == 0
    assert out["bits_uop_exceptionVec_19"] == 0
    assert out["bits_uop_exceptionVec_3"] == 0
    assert out["bits_troubleMaker"] == (1 if expected_af == 0 else 0)
    assert out["bits_causeOrR"] == 0
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0
    assert out["bits_shouldWakeup"] == (1 if expected_af == 0 else 0)
    assert out["bits_shouldWriteback"] == 1
    assert outcome.sample.field("comb", "dcacheKill") == (1 if expected_af else 0)
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    expected_data_valid = int(
        case_id not in ("instrtype1-is-uncache", "unalign-is-mmio")
    )
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == expected_data_valid
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == expected_data_valid


@pytest.mark.scenario("S-AF-PMP-LD")
@pytest.mark.parametrize(
    "pmp_ld,tlb_hit,expected_af",
    [(0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 1)],
    ids=["ld0-hit0", "ld0-hit1", "ld1-hit0", "ld1-hit1"],
)
async def test_af_pmp_ld_tlb_hit_common_term(env, pmp_ld, tlb_hit, expected_af):
    """Traverse pmp.ld x tlb hit for the shared pmpUnaccessable term.

    Stimulus: valid=1; pmp.instr=0, fuOpType non-HLVX, align=1, instrType[1]=0
    and no other AF source; pmp.ld and tlbAccessResult[1] swept over 2x2.

    Expected: next-cycle exceptionVec_5 = pmp.ld & tlbAccessResult[1] with the
    tlb-hit gate; tlb hit=0 or pmp.ld=0 leaves exceptionVec_5 and derived
    dcacheKill/troubleMaker/shouldWakeup at the no-fault baseline.

    Completion: all four combinations run through the DUT, compared at t+1
    and same-cycle dcacheKill, then reconciled by env.finish().
    """
    tlb_access = 0b010 if tlb_hit else 0b000
    request = LoadUnitS2Request.minimal_load(
        bits_align=1,
        bits_accessType_instrType=0,
        bits_uop_exceptionVec_5=0,
        bits_tlbAccessResult=tlb_access,
    ).update_fields("pmp", ld=pmp_ld, instr=0, mmio=0)
    assert request.pipe_in["valid"] == 1
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_uop_exceptionVec_5"] == expected_af
    assert out["bits_uop_exceptionVec_4"] == 0
    assert out["bits_uop_exceptionVec_19"] == 0
    assert out["bits_nc"] == 0
    assert out["bits_mmio"] == 0
    assert out["bits_troubleMaker"] == (0 if expected_af else 1)
    assert out["bits_causeOrR"] == 0
    assert out["bits_shouldWakeup"] == (0 if expected_af else 1)
    assert out["bits_shouldWriteback"] == 1
    assert outcome.sample.field("comb", "dcacheKill") == expected_af
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == 1


@pytest.mark.scenario("S-AM-TRUTH")
@pytest.mark.parametrize(
    "case_id,align,instr_type_bit0,is_nc,pmp_unaccessable,expected_am",
    [
        ("all-conditions", 0, 1, 1, 0, 1),
        ("align-blocks", 1, 1, 1, 0, 0),
        ("instrtype0-blocks", 0, 0, 1, 0, 0),
        ("not-nc-blocks", 0, 1, 0, 0, 0),
        ("pmp-unaccessable-blocks", 0, 1, 1, 1, 0),
        ("all-off", 1, 0, 0, 1, 0),
        ("nc-with-pmp-blocks", 0, 1, 0, 1, 0),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_am_truth_table_and_blockers(
    env, case_id, align, instr_type_bit0, is_nc, pmp_unaccessable, expected_am
):
    """Truth-table rows and blockers for ~align & instrType[0] & isNC & ~pmp.

    Stimulus: valid=1; align, instrType[0], isNC (via tlb hit, pbmt=01) and
    pmpUnaccessable (pmp.ld & tlb hit) are combined with all other exception
    sources zero.

    Expected: next-cycle exceptionVec_4 = ~align & instrType[0] & isNC &
    ~pmpUnaccessable; exceptionVec_5 independently reflects pmpUnaccessable
    with no AM/AF crosstalk; derived troubleMaker/cause_0/causeOrR/
    shouldWakeup/shouldWriteback/dcacheKill follow the model.

    Completion: key rows plus one blocker per factor run through the DUT and
    are compared at t+1 and same-cycle dcacheKill, then finished.
    """
    request = LoadUnitS2Request.minimal_load(
        bits_align=align,
        bits_accessType_instrType=instr_type_bit0,
        bits_pbmt=1 if is_nc else 0,
        bits_tlbAccessResult=0b010,
    ).update_fields("pmp", ld=pmp_unaccessable, instr=0, mmio=0)
    assert request.pipe_in["valid"] == 1
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    expected_af = pmp_unaccessable
    exception = bool(expected_af or expected_am)
    trouble_maker = int(not exception)
    cause_0 = int(trouble_maker and is_nc)
    cause_or = cause_0
    should_wakeup = int(not cause_or and not is_nc and not exception)
    should_writeback = int(should_wakeup or exception)
    dcache_kill = int(exception or is_nc)
    assert out["bits_uop_exceptionVec_4"] == expected_am
    assert out["bits_uop_exceptionVec_5"] == expected_af
    assert out["bits_uop_exceptionVec_19"] == 0
    assert out["bits_uop_exceptionVec_3"] == 0
    assert out["bits_nc"] == int(is_nc)
    assert out["bits_mmio"] == 0
    assert out["bits_troubleMaker"] == trouble_maker
    assert out["bits_cause_0"] == cause_0
    assert out["bits_causeOrR"] == cause_or
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == should_writeback
    assert outcome.sample.field("comb", "dcacheKill") == dcache_kill
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1


@pytest.mark.scenario("S-HWE-SOURCES")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_hwe",
    [
        ("zero-control", {}, {}, 0),
        ("input-exc19", {"bits_uop_exceptionVec_19": 1}, {}, 1),
        (
            "mshr-corrupt",
            {},
            {"mshr_forward": {"valid": 1, "bits_corrupt": 1, "bits_denied": 0}},
            1,
        ),
        (
            "mshr-denied-corrupt",
            {},
            {"mshr_forward": {"valid": 1, "bits_corrupt": 1, "bits_denied": 1}},
            0,
        ),
        (
            "mshr-valid0-corrupt",
            {},
            {"mshr_forward": {"valid": 0, "bits_corrupt": 1, "bits_denied": 0}},
            0,
        ),
        (
            "tld-corrupt",
            {},
            {"tld_forward": {"valid": 1, "bits_corrupt": 1, "bits_denied": 0}},
            1,
        ),
        (
            "tld-denied-corrupt",
            {},
            {"tld_forward": {"valid": 1, "bits_corrupt": 1, "bits_denied": 1}},
            0,
        ),
        (
            "tld-valid0-corrupt",
            {},
            {"tld_forward": {"valid": 0, "bits_corrupt": 1, "bits_denied": 0}},
            0,
        ),
        (
            "bypass-derr",
            {},
            {"uncache_bypass": {"valid": 1, "bits_derr": 1, "bits_nderr": 0}},
            1,
        ),
        (
            "bypass-valid0-derr",
            {},
            {"uncache_bypass": {"valid": 0, "bits_derr": 1, "bits_nderr": 0}},
            0,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_hwe_sources_or_and_denied_gate(
    env, case_id, pipe_updates, channel_updates, expected_hwe
):
    """HWE source OR and ~denied/valid gating with isolated controls."""
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    af_expected = int(case_id in ("mshr-denied-corrupt", "tld-denied-corrupt"))
    exception = bool(af_expected or expected_hwe)
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_uop_exceptionVec_19"] == expected_hwe
    assert out["bits_uop_exceptionVec_5"] == af_expected
    assert out["bits_uop_exceptionVec_4"] == 0
    assert out["bits_uop_exceptionVec_3"] == 0
    assert out["bits_troubleMaker"] == int(not exception)
    assert out["bits_causeOrR"] == 0
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, (case_id, cause)
    assert out["bits_shouldWakeup"] == int(not exception)
    assert out["bits_shouldWriteback"] == 1
    assert outcome.sample.field("comb", "dcacheKill") == int(exception)
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == 1
