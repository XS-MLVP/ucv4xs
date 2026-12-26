"""Pytest entry templates for active verification scenarios.

Each template names its active scenario from docs/spec/verification/TLB.md and
records the legal stimulus, independent expected result, and completion
condition to implement in the batch implementation stage. The explicit
assertion failure keeps an unimplemented template from being counted as a
passing check; collection or placeholder failure is not DUT evidence.
"""

import pytest

from suites.memblock.mmu.testbenches.tlb.env.ucagent import MINIMAL_LEGAL_CONFIG, minimal_legal_expectation, minimal_legal_query
from suites.memblock.mmu.testbenches.tlb.env.ucagent.tlb_ref import (
    apply_config,
    bare_expectation,
    check_cell,
    cfg_bare,
    cfg_stage0,
    cfg_stage1,
    cfg_stage2,
    cfg_stage3,
    gpaddr_from_s1,
    hit_expectation,
    hit_expectation_paddr,
    idle,
    miss_expectation,
    paddr_from_ppn0,
    paddr_level,
    query,
    refill,
    s1_payload,
    s2_payload,
    s3_payload,
    tag_for,
)

_ZERO_SFENCE = {
    "io_sfence_valid": 0,
    "io_sfence_bits_rs1": 0,
    "io_sfence_bits_rs2": 0,
    "io_sfence_bits_addr": 0,
    "io_sfence_bits_id": 0,
    "io_sfence_bits_hv": 0,
    "io_sfence_bits_hg": 0,
}


async def _pulse_sfence(env, *, hg=0, hv=0, rs1=0, rs2=0, addr=0, id=0):
    """Drive one legal sfence request and let the two-stage delay settle."""
    on = {
        "io_sfence_valid": 1,
        "io_sfence_bits_rs1": rs1,
        "io_sfence_bits_rs2": rs2,
        "io_sfence_bits_addr": addr,
        "io_sfence_bits_id": id,
        "io_sfence_bits_hv": hv,
        "io_sfence_bits_hg": hg,
    }
    await env.cycle(updates={**on, "io_requestor_0_req_valid": 0,
                             "io_flushPipe_0": 0, "io_ptw_resp_valid": 0})
    await env.cycle(updates={**_ZERO_SFENCE, "io_requestor_0_req_valid": 0,
                             "io_flushPipe_0": 0, "io_ptw_resp_valid": 0})
    await idle(env)
    await idle(env)


async def _gate_refill(env, payload, on, off):
    """Refill while a two-stage-delayed gate is active on the write edge."""
    await env.cycle(updates={**on, "io_requestor_0_req_valid": 0,
                             "io_flushPipe_0": 0, "io_ptw_resp_valid": 0})
    await env.cycle(updates={**off, "io_requestor_0_req_valid": 0,
                             "io_flushPipe_0": 0, "io_ptw_resp_valid": 0})
    await refill(env, payload)
    await idle(env)


async def _gate_query_refill(env, vaddr, payload, on, off):
    """Query and refill in one cycle while a delayed gate blocks the write."""
    await env.cycle(updates={**on, "io_requestor_0_req_valid": 0,
                             "io_flushPipe_0": 0, "io_ptw_resp_valid": 0})
    await env.cycle(updates={**off, "io_requestor_0_req_valid": 0,
                             "io_flushPipe_0": 0, "io_ptw_resp_valid": 0})
    return await query(env, vaddr, refill_payload=payload, **off)


def _cov_lookup(env, record, *, result, stage, level, perm, match):
    pbmt = int(record.values["io_requestor_0_resp_bits_pbmt_0"])
    env.coverage.sample_lookup(result, stage, level, pbmt, perm, match)


def _cov_pre_perm_override(env, record, *, fullva, mode):
    env.coverage.sample_precheck(
        mode,
        "pf",
        int(record.values["io_ptw_req_0_bits_s2xlate"]),
        env._classify_boundary(fullva),
        "perm_overridden",
        response_valid=True,
    )


def _cov_walk(env, record, *, event, refill_match="not_applicable"):
    env.coverage.sample_walk_event(
        event,
        int(record.values["io_ptw_req_0_valid"]),
        int(record.values["io_ptw_req_0_bits_getGpa"]),
        refill_match,
    )


def _cov_fence(env, *, kind, cleanup="none", recheck="not_applicable"):
    env.coverage.sample_fence_event(kind, cleanup, recheck)


def _cov_cross(env, *, bypass, gate, recheck):
    env.coverage.sample_cross_event(bypass, gate, recheck)


def _cov_cancel(env, *, source, flush="not_applicable", reset="not_applicable"):
    env.coverage.sample_cancel_event(source, flush, reset)


def _precheck_expectation(
    vaddr, fullva, *, pf=0, gpf=0, af=0, stage=0, walk_valid=1, get_gpa=0
):
    return {
        "io_requestor_0_resp_bits_excp_0_pf_instr": pf,
        "io_requestor_0_resp_bits_excp_0_gpf_instr": gpf,
        "io_requestor_0_resp_bits_excp_0_af_instr": af,
        "io_requestor_0_resp_bits_miss": 0,
        "io_requestor_0_resp_bits_isForVSnonLeafPTE": 0,
        "io_requestor_0_resp_bits_gpaddr_0": fullva & ((1 << 51) - 1),
        "io_ptw_req_0_valid": walk_valid,
        "io_ptw_req_0_bits_vpn": (vaddr >> 12) & ((1 << 38) - 1),
        "io_ptw_req_0_bits_s2xlate": stage,
        "io_ptw_req_0_bits_getGpa": get_gpa,
    }


@pytest.mark.scenario("S-ENV-SAMPLE")
async def test_template_env_sample_query_cycle(uca_tlb_env, ut_check):
    """S-ENV-SAMPLE (CK-ENV; M-ENV-SINGLE, M-ENV-CONT, M-ENV-INVALID).

    Legal stimulus: release reset, hold config stable, submit one valid bare
    query, then a back-to-back sequence of valid bare queries with distinct
    addresses, then an idle cycle between two valid queries.
    Independent expected: each valid query has exactly one t+1 response equal
    to vaddr[47:0] with pbmt=0, miss=0, no exception and no walk; idle cycles
    create no response obligation and do not overwrite the held result.
    Completion: every submitted valid query is compared once on its response
    cycle and finish() confirms no uncompared accepted response.
    """
    env = uca_tlb_env
    await env.reset(config=MINIMAL_LEGAL_CONFIG)

    single = minimal_legal_query(0x0000_0000_1200)
    tx, record = await query(env, single.vaddr)
    check_cell(env, ut_check, "M-ENV-SINGLE", minimal_legal_expectation(single).values, record)

    sequence = [
        0x0000_0000_2000,
        0x0000_0000_3000,
        0x0000_0000_4000,
        0x0000_0000_5000,
    ]
    previous_cycle = None
    for vaddr in sequence:
        tx, record = await query(env, vaddr)
        assert tx.accepted and tx.response is record
        if previous_cycle is not None:
            assert record.cycle == previous_cycle + 1
        previous_cycle = record.cycle
        check_cell(env, ut_check, "M-ENV-CONT", bare_expectation(vaddr), record)

    held = await idle(env)
    assert held.req_valid is False
    invalid_expected = {
        "io_requestor_0_resp_bits_paddr_0": sequence[-1] & ((1 << 48) - 1),
        "io_requestor_0_resp_bits_miss": 0,
        "io_requestor_0_resp_bits_pbmt_0": 0,
        "io_ptw_req_0_valid": 0,
    }
    check_cell(env, ut_check, "M-ENV-INVALID", invalid_expected, held)

    after_idle = await query(env, 0x0000_0000_6000)
    check_cell(
        env,
        ut_check,
        "M-ENV-INVALID",
        bare_expectation(0x0000_0000_6000),
        after_idle[1],
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-ENV-WARMUP")
async def test_template_env_warmup_config_delay(uca_tlb_env, ut_check):
    """S-ENV-WARMUP (CK-ENV; M-ENV-WARMUP, M-ENV-DELAY).

    Legal stimulus: reset with a settled Sv39 configuration and query a cold
    page; reset with bare configuration and query; then keep bare, submit a
    query, change only satp_mode to 8 and submit queries on the change cycle
    and the following cycle.
    Independent expected: after two warmup cycles the delayed configuration
    is active (Sv39 cold query misses and walks, bare returns vaddr[47:0]).
    A single-field change keeps the old value on the change cycle and becomes
    effective on the next response cycle (two register stages).
    Completion: warmup result, pre-change old value, delayed old value and
    post-change new value are each compared.
    """
    env = uca_tlb_env
    sv39_cfg = cfg_stage0(mode=8, asid=0x12)
    await env.reset(config=sv39_cfg)
    cold = 0x0000_0000_7000
    _, record = await query(env, cold)
    check_cell(env, ut_check, "M-ENV-WARMUP", miss_expectation(cold, stage=0), record)

    await env.reset(config=cfg_bare())
    warm_vaddr = 0x0000_0000_8000
    _, record = await query(env, warm_vaddr)
    check_cell(env, ut_check, "M-ENV-WARMUP", bare_expectation(warm_vaddr), record)

    await env.reset(config=cfg_bare())
    vaddr = 0x0000_0000_9000
    _, before = await query(env, vaddr)
    check_cell(env, ut_check, "M-ENV-DELAY", bare_expectation(vaddr), before)

    # Change satp_mode to 8 on the next query cycle; old mode remains in the
    # first delayed stage for this response.
    _, on_change = await query(env, vaddr, io_csr_satp_mode=8)
    check_cell(env, ut_check, "M-ENV-DELAY", bare_expectation(vaddr), on_change)

    # Second response after the change uses the new Sv39 configuration.
    _, after = await query(env, vaddr)
    check_cell(env, ut_check, "M-ENV-DELAY", miss_expectation(vaddr, stage=0), after)
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-PRE-PRIO")
async def test_template_pre_priority_combinations(uca_tlb_env, ut_check):
    """S-PRE-PRIO (CK-PRE; M-PRE-PRIO-PF-GPF, M-PRE-PRIO-PERM).

    Legal stimulus: after warmup submit legal queries that simultaneously
    satisfy PF and GPF conditions, and precheck exception plus permission or
    miss conditions in the same cycle.
    Independent expected: PF takes priority over GPF, precheck exception takes
    priority over permission/miss and clears public miss, matching OR-PRE /
    OR-LOOKUP (component_spec.md).
    Completion: each simultaneous-condition case is compared on its t+1
    response and flipping the priority would change the observed output.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A

    # ---- PF over GPF: two-stage reports PF when GPF bits also violate ----
    await env.reset(
        config=cfg_stage3(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=8, hgatp_mode=9)
    )
    vaddr = 0x0001_0000_0000_2000
    _, rec = await query(env, vaddr)
    check_cell(
        env, ut_check, "M-PRE-PRIO-PF-GPF",
        _precheck_expectation(vaddr, vaddr, pf=1, stage=3, walk_valid=1), rec,
    )

    # ---- G-only reports GPF when the same fullva would also violate PF ----
    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=9))
    vaddr2 = 0x0000_0000_0000_2000
    fullva2 = 0x0004_0000_0000_2000
    _, rec = await query(env, vaddr2, fullva=fullva2)
    check_cell(
        env, ut_check, "M-PRE-PRIO-PF-GPF",
        _precheck_expectation(vaddr2, fullva2, gpf=1, stage=2, walk_valid=1), rec,
    )

    # ---- Precheck exception overrides a permission fault and miss ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_g = (1 << 36) | (0x01 << 27)
    addr_g = (vpn_g << 12) | 0x100
    await refill(
        env,
        s1_payload(vpn_g, stage=0, ppn0=0x111111111, asid=asid, perms={"x": 0}),
    )
    _, rec = await query(env, addr_g)
    check_cell(
        env, ut_check, "M-PRE-PRIO-PERM",
        _precheck_expectation(addr_g, addr_g, pf=1, stage=0, walk_valid=0), rec,
    )

    vpn_p = 0x02 << 27
    addr_p = (vpn_p << 12) | 0x100
    await refill(
        env,
        s1_payload(vpn_p, stage=0, ppn0=0x222222222, asid=asid, perms={"x": 0}),
    )
    _, rec = await query(env, addr_p)
    check_cell(
        env, ut_check, "M-PRE-PRIO-PERM",
        {
            "io_requestor_0_resp_bits_excp_0_pf_instr": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
        },
        rec,
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-PRE-OVERRIDE")
async def test_template_pre_override_of_lookup_results(uca_tlb_env, ut_check):
    """S-PRE-OVERRIDE (CK-PRE; M-PRE-OVR-MS, M-PRE-OVR-GPA, M-PRE-OVR-PERM).

    Legal stimulus: on a precheck-exception cycle also prepare table entries
    or a refill return that would hit or raise a permission fault, covering
    bare AF and mode-extension PF/GPF cases.
    Independent expected: precheck hit clears miss and isForVSnonLeafPTE,
    drives gpaddr_0 to zero-extended fullva[50:0], suppresses permission
    translation faults, and reports only the precheck exception per OR-PRE
    (component_spec.md).
    Completion: each precheck exception class is compared at least once
    against a table/permission conflict sample to confirm the override.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A

    # ---- Cold precheck PF clears public miss and isForVSnonLeafPTE ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vaddr = 0x0001_0000_0000_2000
    _, rec = await query(env, vaddr)
    check_cell(
        env, ut_check, "M-PRE-OVR-MS",
        _precheck_expectation(vaddr, vaddr, pf=1, stage=0, walk_valid=1), rec,
    )

    # ---- Non-leaf entry with precheck PF still clears isForVSnonLeafPTE ----
    vpn_nl = (1 << 36) | (0x03 << 27)
    addr_nl = (vpn_nl << 12) | 0x120
    await refill(
        env,
        s1_payload(
            vpn_nl, stage=0, ppn0=0x333333333, asid=asid,
            perms={"r": 0, "x": 0, "w": 0, "a": 1},
        ),
    )
    _, rec = await query(env, addr_nl)
    check_cell(
        env, ut_check, "M-PRE-OVR-MS",
        _precheck_expectation(addr_nl, addr_nl, pf=1, stage=0, walk_valid=0), rec,
    )

    # ---- Precheck GPA is zero-extended fullva[50:0] ----
    vaddr_g = 0x0001_0000_0000_2000
    fullva_g = (1 << 50) | (1 << 48) | 0x2000
    _, rec = await query(env, vaddr_g, fullva=fullva_g)
    check_cell(
        env, ut_check, "M-PRE-OVR-GPA",
        _precheck_expectation(vaddr_g, fullva_g, pf=1, stage=0, walk_valid=1), rec,
    )

    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=9))
    vaddr_gpf = 0x2000
    fullva_gpf = (1 << 50) | 0x2000
    _, rec = await query(env, vaddr_gpf, fullva=fullva_gpf)
    check_cell(
        env, ut_check, "M-PRE-OVR-GPA",
        _precheck_expectation(vaddr_gpf, fullva_gpf, gpf=1, stage=2, walk_valid=1), rec,
    )

    await env.reset(config=cfg_bare())
    vaddr_af = (1 << 48) | 0x2000
    _, rec = await query(env, vaddr_af)
    check_cell(
        env, ut_check, "M-PRE-OVR-GPA",
        _precheck_expectation(vaddr_af, vaddr_af, af=1, stage=0, walk_valid=0), rec,
    )

    # ---- Precheck PF overrides a lookup permission fault ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_g = (1 << 36) | (0x04 << 27)
    addr_g = (vpn_g << 12) | 0x140
    await refill(
        env,
        s1_payload(vpn_g, stage=0, ppn0=0x444444444, asid=asid, perms={"x": 0}),
    )
    _, rec = await query(env, addr_g)
    check_cell(
        env, ut_check, "M-PRE-OVR-PERM",
        _precheck_expectation(addr_g, addr_g, pf=1, stage=0, walk_valid=0), rec,
    )
    _cov_pre_perm_override(env, rec, fullva=addr_g, mode="sv48")

    # ---- Precheck PF overrides a two-stage lookup GPF ----
    await env.reset(
        config=cfg_stage3(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=8, hgatp_mode=9)
    )
    vpn_p = (1 << 36) | (0x05 << 27)
    addr_p = (vpn_p << 12) | 0x150
    await refill(
        env,
        s3_payload(
            vpn_p, s1_ppn0=0x100, s2_ppn0=0x555555555,
            asid=asid, vmid=vmid, s2_gpf=1,
        ),
    )
    _, rec = await query(env, addr_p)
    check_cell(
        env, ut_check, "M-PRE-OVR-PERM",
        _precheck_expectation(
            addr_p, addr_p, pf=1, stage=3, walk_valid=0, get_gpa=0
        ),
        rec,
    )
    _cov_pre_perm_override(env, rec, fullva=addr_p, mode="two_stage")
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-HIT")
async def test_template_map_hit_translation_fields(uca_tlb_env, ut_check):
    """S-MAP-HIT (CK-MAP; M-MAP-PADDR36, M-MAP-PADDR-NOTRANS, M-MAP-PBMT,
    M-MAP-GPA, M-MAP-LEVEL, M-MAP-EXCP-CLEAN).

    Legal stimulus: prefill valid entries for reachable stages (0/1/2/3) and
    levels (0..3) through legal refill returns, then submit matching legal
    queries plus translation-disabled queries.
    Independent expected: paddr_0={36-bit ppn, vaddr[11:0]} for translations
    or vaddr[47:0] when disabled, PBMT selected by stage/double-stage rules,
    gpaddr_0 concatenated by leaf level and N-form rules, miss=0 with no
    translation exception, matching OR-LOOKUP (component_spec.md).
    Completion: each reachable stage/level and PBMT value is compared at
    least once on its t+1 response and all submitted queries are settled.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A

    # ---- Stage 0 (Sv48 so distinct canonical high vpn groups are legal) ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))

    base_vpn = {
        0: (0x01 << 27) | 0x12345,
        1: (0x02 << 27) | 0x12345,
        2: (0x04 << 27) | 0x12345,
        3: (0x08 << 27) | 0x12345,
    }
    ppn0_by_level = {
        0: 0xABCDEF123,
        1: (0x20100 << 9),
        2: (0x20200 << 18),
        3: (0x1A5 << 27),
    }
    for level in range(4):
        refill_vpn = base_vpn[level]
        if level == 0:
            query_vpn = refill_vpn
        else:
            ignored = (1 << (9 * level)) - 1
            pattern = (0x1555_5555 >> (27 - 9 * level)) & ignored
            query_vpn = (refill_vpn & ~ignored) | pattern
        vaddr = (query_vpn << 12) | 0x2AB
        payload = s1_payload(
            refill_vpn,
            stage=0,
            ppn0=ppn0_by_level[level],
            level=level,
            asid=asid,
        )
        await refill(env, payload)
        _, record = await query(env, vaddr)
        expected = hit_expectation_paddr(
            paddr_level(vaddr, ppn0_by_level[level], level),
        )
        check_cell(env, ut_check, "M-MAP-LEVEL", expected, record)
        _cov_lookup(
            env, record, result="table_hit", stage=0, level=level,
            perm="ok", match="stage_match",
        )
        if level == 0:
            check_cell(
                env,
                ut_check,
                "M-MAP-PADDR36",
                hit_expectation_paddr(
                    paddr_level(vaddr, ppn0_by_level[0], 0),
                ),
                record,
            )
            clean = {
                "io_requestor_0_resp_bits_miss": 0,
                "io_requestor_0_resp_bits_isForVSnonLeafPTE": 0,
                "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
                "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
                "io_requestor_0_resp_bits_excp_0_af_instr": 0,
                "io_ptw_req_0_valid": 0,
            }
            check_cell(env, ut_check, "M-MAP-EXCP-CLEAN", clean, record)

    # Level 0 non-N compares vpn[8:3]: flipping vpn[3] must miss.
    bad_vpn = base_vpn[0] ^ 0x8
    bad_vaddr = (bad_vpn << 12) | 0x2AB
    _, record = await query(env, bad_vaddr)
    check_cell(env, ut_check, "M-MAP-LEVEL", miss_expectation(bad_vaddr, stage=0), record)

    # Stage 0 PBMT value selected from the first-stage entry.
    pbmt_vpn = (0x10 << 27) | 0x1111
    pbmt_vaddr = (pbmt_vpn << 12) | 0x044
    pbmt_ppn = 0x3456789AB
    await refill(
        env,
        s1_payload(pbmt_vpn, stage=0, ppn0=pbmt_ppn, level=0, asid=asid, pbmt=2),
    )
    _, record = await query(env, pbmt_vaddr)
    check_cell(
        env,
        ut_check,
        "M-MAP-PBMT",
        hit_expectation(pbmt_vaddr, pbmt_ppn, pbmt=2),
        record,
    )
    _cov_lookup(
        env, record, result="table_hit", stage=0, level=0,
        perm="ok", match="stage_match",
    )

    # ---- Stage 2 (only G): PBMT from G stage, GPA = zero-extended vaddr ----
    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=9))
    s2_vpn = (0x20 << 27) | 0x2222
    s2_vaddr = (s2_vpn << 12) | 0x0F0
    s2_ppn = 0x222222222
    payload = s2_payload(s2_vpn, ppn0=s2_ppn, vmid=vmid, pbmt=2)
    _, record = await query(env, s2_vaddr, refill_payload=payload)
    expected = hit_expectation(s2_vaddr, s2_ppn, pbmt=2)
    expected["io_requestor_0_resp_bits_gpaddr_0"] = s2_vaddr & ((1 << 50) - 1)
    check_cell(env, ut_check, "M-MAP-PBMT", expected, record)
    check_cell(env, ut_check, "M-MAP-GPA", expected, record)
    _cov_lookup(
        env, record, result="bypass_hit", stage=2, level=0,
        perm="ok", match="not_applicable",
    )

    # ---- Stage 3 (two-stage) bypass: PBMT priority and GPA/PA split ----
    await env.reset(
        config=cfg_stage3(
            vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    s3_vpn = (0x40 << 27) | 0x3333
    s3_vaddr = (s3_vpn << 12) | 0x0CC
    s3_s1_ppn = 0x1234567
    s3_s2_ppn = 0x7654321
    payload = s3_payload(
        s3_vpn,
        s1_ppn0=s3_s1_ppn,
        s2_ppn0=s3_s2_ppn,
        asid=asid,
        vmid=vmid,
        s1_pbmt=1,
        s2_pbmt=2,
    )
    _, record = await query(env, s3_vaddr, refill_payload=payload)
    expected = hit_expectation(s3_vaddr, s3_s2_ppn, pbmt=1)
    expected["io_requestor_0_resp_bits_gpaddr_0"] = (s3_s1_ppn << 12) | (
        s3_vaddr & 0xFFF
    )
    check_cell(env, ut_check, "M-MAP-PBMT", expected, record)
    check_cell(env, ut_check, "M-MAP-GPA", expected, record)
    _cov_lookup(
        env, record, result="bypass_hit", stage=3, level=0,
        perm="ok", match="not_applicable",
    )

    # Stage 3 fallback: first-stage PBMT zero selects G PBMT.
    payload = s3_payload(
        s3_vpn,
        s1_ppn0=s3_s1_ppn,
        s2_ppn0=s3_s2_ppn,
        asid=asid,
        vmid=vmid,
        s1_pbmt=0,
        s2_pbmt=3,
    )
    _, record = await query(env, s3_vaddr, refill_payload=payload)
    expected = hit_expectation(s3_vaddr, s3_s2_ppn, pbmt=3)
    check_cell(env, ut_check, "M-MAP-PBMT", expected, record)
    _cov_lookup(
        env, record, result="bypass_hit", stage=3, level=0,
        perm="ok", match="not_applicable",
    )

    # ---- Bypass GPA across leaf levels and N form (stage 0) ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    gpa_cases = [
        (0, False, (0x80 << 27) | 0x4444, 0x12345678),
        (1, False, (0x81 << 27) | 0x4444, 0x23456789),
        (2, False, (0x82 << 27) | 0x4444, 0x3456789A),
        (3, False, (0x83 << 27) | 0x4444, 0x456789AB),
        (0, True, (0x84 << 27) | 0x4444, 0x56789AB5),
    ]
    for level, n_form, vpn, ppn0 in gpa_cases:
        vaddr = (vpn << 12) | 0x0A5
        payload = s1_payload(
            vpn,
            stage=0,
            ppn0=ppn0,
            level=level,
            n=n_form,
            asid=asid,
        )
        s1_ppn41 = payload["io_ptw_resp_bits_s1_entry_ppn"]
        s1_low = payload["io_ptw_resp_bits_s1_ppn_low_0"]
        expected_gp = gpaddr_from_s1(
            vaddr, s1_ppn41, s1_low, level=level, n=n_form
        )
        if n_form:
            expected_pa = (
                ((ppn0 & ~0xF) | ((vpn & 0xF))) << 12
            ) | (vaddr & 0xFFF)
        else:
            expected_pa = paddr_level(vaddr, ppn0, level)
        expected = hit_expectation(vaddr, 0, pbmt=0)
        expected["io_requestor_0_resp_bits_paddr_0"] = expected_pa
        expected["io_requestor_0_resp_bits_gpaddr_0"] = expected_gp
        _, record = await query(env, vaddr, refill_payload=payload)
        check_cell(env, ut_check, "M-MAP-GPA", expected, record)

    # ---- Translation disabled ----
    await env.reset(config=cfg_bare())
    bare_vaddr = 0x0000_1234_5678
    _, record = await query(env, bare_vaddr)
    check_cell(
        env,
        ut_check,
        "M-MAP-PADDR-NOTRANS",
        bare_expectation(bare_vaddr),
        record,
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-MATCH")
async def test_template_map_match_dimensions_and_replacement(uca_tlb_env, ut_check):
    """S-MAP-MATCH (CK-MAP; M-MAP-STAGE-MATCH, M-MAP-ASID, M-MAP-VMID,
    M-MAP-SUBIDX, M-MAP-NFORM, M-MAP-REPLACE).

    Legal stimulus: build matching and non-matching entries across stage,
    ASID, VMID, level, N-form, sub-index, and valid-sub-bit dimensions,
    including a full-table replacement and touch sequence.
    Independent expected: only entries that are valid, same-stage, not on a
    replacement way, sub-index-valid, ASID/VMID matched (with global relaxation
    and zero-extension), and level/N-form compliant hit; replacement masks the
    old way, matching OR-LOOKUP (component_spec.md).
    Completion: each match field has positive and negative comparisons and the
    replacement/touch result matches the independent table model.
    """
    env = uca_tlb_env
    asid0 = 0x12
    vmid = 0x2A

    # ---- Stage 0 table hits, ASID and stage match ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid0))

    def vaddr_of(group, low=0, offset=0x120):
        return (((group << 27) | low) << 12) | offset

    g = 0x11
    ppn = 0x111111111
    await refill(env, s1_payload(g << 27, stage=0, ppn0=ppn, asid=asid0))
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-STAGE-MATCH", hit_expectation(v, ppn), rec)
    check_cell(env, ut_check, "M-MAP-ASID", hit_expectation(v, ppn), rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=0, level=0,
        perm="ok", match="stage_match",
    )

    g = 0x12
    ppn = 0x222222222
    await refill(env, s1_payload(g << 27, stage=0, ppn0=ppn, asid=0x13))
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-ASID", miss_expectation(v, stage=0), rec)
    _cov_lookup(
        env, rec, result="miss", stage=0, level=0,
        perm="ok", match="asid_mismatch",
    )

    g = 0x13
    ppn = 0x333333333
    await refill(
        env,
        s1_payload(
            g << 27, stage=0, ppn0=ppn, asid=0x13, perms={"g": 1}
        ),
    )
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-ASID", hit_expectation(v, ppn), rec)

    # Switch to stage 1 (VS) without reset: the stage-0 entry must not hit.
    await apply_config(env, cfg_stage1(vsatp_asid=asid0, vsatp_mode=9))
    v = vaddr_of(0x11)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-STAGE-MATCH", miss_expectation(v, stage=1), rec)
    _cov_lookup(
        env, rec, result="miss", stage=1, level=0,
        perm="ok", match="stage_mismatch",
    )

    g = 0x14
    ppn = 0x444444444
    await refill(env, s1_payload(g << 27, stage=1, ppn0=ppn, asid=asid0))
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-STAGE-MATCH", hit_expectation(v, ppn), rec)
    check_cell(env, ut_check, "M-MAP-ASID", hit_expectation(v, ppn), rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=1, level=0,
        perm="ok", match="asid_match",
    )

    g = 0x15
    await refill(env, s1_payload(g << 27, stage=1, ppn0=0x555555555, asid=0x13))
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-ASID", miss_expectation(v, stage=1), rec)

    g = 0x16
    await refill(
        env,
        s1_payload(
            g << 27, stage=1, ppn0=0x666666666, asid=0x13, perms={"g": 1}
        ),
    )
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-ASID", hit_expectation(v, 0x666666666), rec)

    # ---- VMID across stage 1/2/3, ASID independence for stage 2 ----
    await env.reset(
        config=cfg_stage1(vsatp_asid=asid0, hgatp_vmid=vmid, vsatp_mode=9)
    )
    g = 0x21
    ppn = 0x121212121
    await refill(env, s1_payload(g << 27, stage=1, ppn0=ppn, asid=asid0, vmid=vmid))
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-VMID", hit_expectation(v, ppn), rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=1, level=0,
        perm="ok", match="vmid_match",
    )

    g = 0x22
    await refill(
        env,
        s1_payload(g << 27, stage=1, ppn0=0x222222222, asid=asid0, vmid=0x2B),
    )
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-VMID", miss_expectation(v, stage=1), rec)
    _cov_lookup(
        env, rec, result="miss", stage=1, level=0,
        perm="ok", match="vmid_mismatch",
    )

    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=9))
    g = 0x23
    ppn = 0x232323232
    await refill(
        env,
        s2_payload(g << 27, ppn0=ppn, vmid=vmid, s1_asid=0x99),
    )
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-VMID", hit_expectation(v, ppn), rec)
    check_cell(env, ut_check, "M-MAP-ASID", hit_expectation(v, ppn), rec)

    g = 0x24
    await refill(env, s2_payload(g << 27, ppn0=0x242424242, vmid=0x2B))
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-VMID", miss_expectation(v, stage=2), rec)

    # Stage 2 subindex: valididx/pteidx are derived from s2 tag low bits.
    g = 0x25
    ppn = 0x252525252
    await refill(env, s2_payload(g << 27, ppn0=ppn, vmid=vmid))
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-SUBIDX", hit_expectation(v, ppn), rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=2, level=0,
        perm="ok", match="subidx_valid",
    )
    v_bad = vaddr_of(g) | 0x1000
    _, rec = await query(env, v_bad)
    check_cell(env, ut_check, "M-MAP-SUBIDX", miss_expectation(v_bad, stage=2), rec)
    _cov_lookup(
        env, rec, result="miss", stage=2, level=0,
        perm="ok", match="subidx_invalid",
    )

    await env.reset(
        config=cfg_stage3(
            vsatp_asid=0x34, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    g = 0x26
    s2_ppn = 0x262626262
    await refill(
        env,
        s3_payload(
            g << 27,
            s1_ppn0=0x100,
            s2_ppn0=s2_ppn,
            asid=0x34,
            vmid=vmid,
        ),
    )
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-VMID", hit_expectation(v, s2_ppn), rec)
    check_cell(env, ut_check, "M-MAP-ASID", hit_expectation(v, s2_ppn), rec)

    g = 0x27
    await refill(
        env,
        s3_payload(
            g << 27,
            s1_ppn0=0x100,
            s2_ppn0=0x272727272,
            asid=0x35,
            vmid=vmid,
        ),
    )
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-ASID", miss_expectation(v, stage=3), rec)

    g = 0x28
    p = s3_payload(
        g << 27,
        s1_ppn0=0x100,
        s2_ppn0=0x282828282,
        asid=0x35,
        vmid=vmid,
    )
    p["io_ptw_resp_bits_s1_entry_perm_g"] = 1
    await refill(env, p)
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-ASID", hit_expectation(v, 0x282828282), rec)

    g = 0x29
    await refill(
        env,
        s3_payload(
            g << 27,
            s1_ppn0=0x100,
            s2_ppn0=0x292929292,
            asid=0x34,
            vmid=0x2B,
        ),
    )
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-VMID", miss_expectation(v, stage=3), rec)

    # Stage 3 PTE-index check at level 0.
    g = 0x2A
    s2_ppn = 0x2A2A2A2A2
    await refill(
        env,
        s3_payload(
            g << 27,
            s1_ppn0=0x100,
            s2_ppn0=s2_ppn,
            asid=0x34,
            vmid=vmid,
            s1_valididx=0xFF,
            s1_pteidx=0x01,
        ),
    )
    v = vaddr_of(g)
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-SUBIDX", hit_expectation(v, s2_ppn), rec)
    v_bad = vaddr_of(g) | 0x1000
    _, rec = await query(env, v_bad)
    check_cell(env, ut_check, "M-MAP-SUBIDX", miss_expectation(v_bad, stage=3), rec)

    # ---- Stage 0 sub-index and N form ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid0))
    g = 0x31
    base_vpn = (g << 27) | 0x1000
    ppn = 0x777777777
    await refill(
        env,
        s1_payload(base_vpn, stage=0, ppn0=ppn, asid=asid0, valididx=0xAA),
    )
    for k in range(8):
        v = (((base_vpn | k) << 12) | 0x012)
        _, rec = await query(env, v)
        if (0xAA >> k) & 1:
            check_cell(env, ut_check, "M-MAP-SUBIDX", hit_expectation(v, ppn), rec)
        else:
            check_cell(env, ut_check, "M-MAP-SUBIDX", miss_expectation(v, stage=0), rec)

    g = 0x32
    refill_vpn = (g << 27) | 0x150
    ppn = 0x123456789
    await refill(
        env, s1_payload(refill_vpn, stage=0, ppn0=ppn, asid=asid0, n=True)
    )
    v = (((refill_vpn & ~0xF) | 0x5) << 12) | 0x033
    exp_ppn0 = (ppn & ~0xF) | 0x5
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-NFORM", hit_expectation(v, exp_ppn0), rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=0, level=0,
        perm="ok", match="n_form",
    )
    v_miss = (((refill_vpn & ~0xFF) | 0x165) << 12) | 0x033
    _, rec = await query(env, v_miss)
    check_cell(env, ut_check, "M-MAP-NFORM", miss_expectation(v_miss, stage=0), rec)

    g = 0x33
    refill_vpn = (g << 27) | 0x250
    ppn = 0x23456789A
    await refill(
        env, s1_payload(refill_vpn, stage=0, ppn0=ppn, asid=asid0, n=False)
    )
    v = (refill_vpn << 12) | 0x044
    _, rec = await query(env, v)
    check_cell(env, ut_check, "M-MAP-NFORM", hit_expectation(v, ppn), rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=0, level=0,
        perm="ok", match="non_n_form",
    )
    v_bad = ((refill_vpn | 0x8) << 12) | 0x044
    _, rec = await query(env, v_bad)
    check_cell(env, ut_check, "M-MAP-NFORM", miss_expectation(v_bad, stage=0), rec)

    # ---- Full-table replacement and touch ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid0))
    count = 48
    pages = []
    for i in range(count):
        group = i + 1
        vpn = group << 27
        ppn = 0x100000 + i
        vaddr = (vpn << 12) | 0x010
        await refill(env, s1_payload(vpn, stage=0, ppn0=ppn, asid=asid0))
        pages.append((vpn, vaddr, ppn))
    # Touch the first entry, then insert a 49th entry.
    vpn0, vaddr0, ppn0 = pages[0]
    _, rec = await query(env, vaddr0)
    check_cell(env, ut_check, "M-MAP-REPLACE", hit_expectation(vaddr0, ppn0), rec)
    new_vpn = (count + 1) << 27
    new_vaddr = (new_vpn << 12) | 0x010
    new_ppn = 0x200000
    await refill(env, s1_payload(new_vpn, stage=0, ppn0=new_ppn, asid=asid0))
    pages.append((new_vpn, new_vaddr, new_ppn))

    hits = []
    for index, (vpn, vaddr, ppn) in enumerate(pages):
        _, rec = await query(env, vaddr)
        env.compare(
            {"io_ptw_req_0_bits_vpn": vpn, "io_ptw_req_0_bits_s2xlate": 0}, rec
        )
        if index == 48:
            _cov_lookup(
                env, rec, result="table_hit", stage=0, level=0,
                perm="ok", match="replace_full",
            )
        hits.append(rec.values["io_requestor_0_resp_bits_miss"] == 0)
    actual_summary = {
        "entry0_touched_hit": int(hits[0]),
        "entry48_new_hit": int(hits[48]),
        "old_other_hits": sum(hits[1:48]),
        "evicted_old_count": 48 - sum(hits[0:48]),
        "total_hits": sum(hits),
        "missing_indices": [i for i in range(48) if not hits[i]],
    }
    expected_summary = {
        "entry0_touched_hit": 1,
        "entry48_new_hit": 1,
        "old_other_hits": 46,
        "evicted_old_count": 1,
        "total_hits": 48,
    }
    ut_check("M-MAP-REPLACE", expected=expected_summary, actual=actual_summary)
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-PERM")
async def test_template_map_permission_and_exception_priority(uca_tlb_env, ut_check):
    """S-MAP-PERM (CK-MAP; M-PERM-XA, M-PERM-U, M-PERM-AF-PRIO,
    M-PERM-FAKEPTE, M-PERM-S2-GPF).

    Legal stimulus: hit or refill legal payloads while varying fetch X/A,
    user/supervisor U bits, SUM/MXR configuration, AF/PF/GPF combinations,
    fake-PTE/non-leaf, and G-only cases.
    Independent expected: fetch requires X/A; user access to non-user pages or
    supervisor access to user pages faults PF and SUM does not relax fetch;
    AF>PF>GPF; fake PTE/non-leaf suppresses ordinary PF and G-only excludes
    fake PTE, matching OR-LOOKUP (component_spec.md).
    Completion: each permission/exception-priority outcome domain is compared
    at least once and erroneous SUM relaxation or priority is distinguishable.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A
    pf_only = {
        "io_requestor_0_resp_bits_excp_0_pf_instr": 1,
        "io_requestor_0_resp_bits_miss": 0,
        "io_ptw_req_0_valid": 0,
    }

    # ---- M-PERM-XA: fetch requires X and A ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_x = 0x08 << 27
    addr_x = (vpn_x << 12) | 0x300
    await refill(
        env, s1_payload(vpn_x, stage=0, ppn0=0x101010101, asid=asid, perms={"x": 0})
    )
    _, rec = await query(env, addr_x)
    check_cell(env, ut_check, "M-PERM-XA", pf_only, rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=0, level=0,
        perm="x_missing", match="stage_match",
    )

    vpn_a = 0x09 << 27
    addr_a = (vpn_a << 12) | 0x304
    await refill(
        env, s1_payload(vpn_a, stage=0, ppn0=0x202020202, asid=asid, perms={"a": 0})
    )
    _, rec = await query(env, addr_a)
    check_cell(env, ut_check, "M-PERM-XA", pf_only, rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=0, level=0,
        perm="a_missing", match="stage_match",
    )

    vpn_ok = 0x0A << 27
    addr_ok = (vpn_ok << 12) | 0x308
    await refill(env, s1_payload(vpn_ok, stage=0, ppn0=0x303030303, asid=asid))
    _, rec = await query(env, addr_ok)
    check_cell(env, ut_check, "M-PERM-XA", hit_expectation(addr_ok, 0x303030303), rec)

    # ---- M-PERM-U: user/supervisor rules, SUM does not relax fetch ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid, imode=0))
    vpn_u0 = 0x10 << 27
    addr_u0 = (vpn_u0 << 12) | 0x310
    await refill(
        env, s1_payload(vpn_u0, stage=0, ppn0=0x404040404, asid=asid, perms={"u": 0})
    )
    _, rec = await query(env, addr_u0)
    check_cell(env, ut_check, "M-PERM-U", pf_only, rec)
    _cov_lookup(
        env, rec, result="table_hit", stage=0, level=0,
        perm="u_violation", match="stage_match",
    )
    vpn_u1 = 0x11 << 27
    addr_u1 = (vpn_u1 << 12) | 0x314
    await refill(
        env, s1_payload(vpn_u1, stage=0, ppn0=0x505050505, asid=asid, perms={"u": 1})
    )
    _, rec = await query(env, addr_u1)
    check_cell(env, ut_check, "M-PERM-U", hit_expectation(addr_u1, 0x505050505), rec)

    await env.reset(config=cfg_stage0(mode=9, asid=asid, imode=1, io_csr_priv_sum=1))
    vpn_s0 = 0x12 << 27
    addr_s0 = (vpn_s0 << 12) | 0x318
    await refill(
        env, s1_payload(vpn_s0, stage=0, ppn0=0x606060606, asid=asid, perms={"u": 0})
    )
    _, rec = await query(env, addr_s0)
    check_cell(env, ut_check, "M-PERM-U", hit_expectation(addr_s0, 0x606060606), rec)
    vpn_s1 = 0x13 << 27
    addr_s1 = (vpn_s1 << 12) | 0x31C
    await refill(
        env, s1_payload(vpn_s1, stage=0, ppn0=0x707070707, asid=asid, perms={"u": 1})
    )
    _, rec = await query(env, addr_s1)
    check_cell(env, ut_check, "M-PERM-U", pf_only, rec)

    # ---- M-PERM-AF-PRIO: AF beats PF and GPF ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_af = 0x18 << 27
    addr_af = (vpn_af << 12) | 0x320
    await refill(
        env,
        s1_payload(
            vpn_af, stage=0, ppn0=0x808080808, asid=asid,
            perms={"x": 0, "a": 0}, s1_af=1,
        ),
    )
    _, rec = await query(env, addr_af)
    check_cell(
        env, ut_check, "M-PERM-AF-PRIO",
        {
            "io_requestor_0_resp_bits_excp_0_af_instr": 1,
            "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
        },
        rec,
    )
    _cov_lookup(
        env, rec, result="table_hit", stage=0, level=0,
        perm="af", match="stage_match",
    )

    await env.reset(
        config=cfg_stage3(
            vsatp_asid=0x34, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    vpn_af3 = 0x19 << 27
    addr_af3 = (vpn_af3 << 12) | 0x324
    payload_af3 = s3_payload(
        vpn_af3, s1_ppn0=0x100, s2_ppn0=0x909090909,
        asid=0x34, vmid=vmid, s1_af=1, s2_gpf=1, s2_gaf=1,
    )
    payload_af3["io_ptw_resp_bits_s1_entry_perm_x"] = 0
    await refill(env, payload_af3)
    _, rec = await query(env, addr_af3)
    check_cell(
        env, ut_check, "M-PERM-AF-PRIO",
        {
            "io_requestor_0_resp_bits_excp_0_af_instr": 1,
            "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
        },
        rec,
    )

    # ---- M-PERM-FAKEPTE: fake PTE / non-leaf suppress ordinary PF ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_fp = 0x1A << 27
    addr_fp = (vpn_fp << 12) | 0x330
    await refill(
        env,
        s1_payload(
            vpn_fp, stage=0, ppn0=0xA0A0A0A0A, asid=asid,
            s1_v=0, perms={"x": 0},
        ),
    )
    _, rec = await query(env, addr_fp)
    check_cell(
        env, ut_check, "M-PERM-FAKEPTE",
        {
            "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
            "io_requestor_0_resp_bits_isForVSnonLeafPTE": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
        },
        rec,
    )
    _cov_lookup(
        env, rec, result="table_hit", stage=0, level=0,
        perm="fake_pte", match="stage_match",
    )
    vpn_nl = 0x1B << 27
    addr_nl = (vpn_nl << 12) | 0x334
    await refill(
        env,
        s1_payload(
            vpn_nl, stage=0, ppn0=0xB0B0B0B0B, asid=asid,
            perms={"r": 0, "x": 0, "w": 0, "a": 1},
        ),
    )
    _, rec = await query(env, addr_nl)
    check_cell(
        env, ut_check, "M-PERM-FAKEPTE",
        {
            "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
            "io_requestor_0_resp_bits_isForVSnonLeafPTE": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
        },
        rec,
    )

    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=9))
    vpn_gfp = 0x1C << 27
    addr_gfp = (vpn_gfp << 12) | 0x338
    await refill(env, s2_payload(vpn_gfp, ppn0=0xC0C0C0C0C, vmid=vmid))
    _, rec = await query(env, addr_gfp)
    check_cell(
        env, ut_check, "M-PERM-FAKEPTE",
        {
            "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
            "io_requestor_0_resp_bits_excp_0_af_instr": 0,
            "io_requestor_0_resp_bits_isForVSnonLeafPTE": 0,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
        },
        rec,
    )

    # ---- M-PERM-S2-GPF: second-stage GPF reported without higher priority ----
    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=9))
    vpn_s2 = 0x1D << 27
    addr_s2 = (vpn_s2 << 12) | 0x340
    await refill(env, s2_payload(vpn_s2, ppn0=0xD0D0D0D0D, vmid=vmid, gpf=1))
    _, rec = await query(env, addr_s2)
    check_cell(
        env, ut_check, "M-PERM-S2-GPF",
        {
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
            "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
            "io_requestor_0_resp_bits_excp_0_af_instr": 0,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
        },
        rec,
    )
    _cov_lookup(
        env, rec, result="table_hit", stage=2, level=0,
        perm="gpf", match="vmid_match",
    )

    await env.reset(
        config=cfg_stage3(
            vsatp_asid=0x34, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    vpn_s3 = 0x1E << 27
    addr_s3 = (vpn_s3 << 12) | 0x344
    await refill(
        env,
        s3_payload(
            vpn_s3, s1_ppn0=0x100, s2_ppn0=0xE0E0E0E0E,
            asid=0x34, vmid=vmid, s2_gpf=1,
        ),
    )
    _, rec = await query(env, addr_s3)
    check_cell(
        env, ut_check, "M-PERM-S2-GPF",
        {
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
            "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
            "io_requestor_0_resp_bits_excp_0_af_instr": 0,
            "io_requestor_0_resp_bits_miss": 1,
            "io_ptw_req_0_valid": 1,
            "io_ptw_req_0_bits_getGpa": 1,
        },
        rec,
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-FENCE")
async def test_template_map_fence_scope_and_refill_gating(uca_tlb_env, ut_check):
    """S-MAP-FENCE (CK-MAP; M-FENCE-G, M-FENCE-VS, M-FENCE-NORMAL-WIDE,
    M-FENCE-NORMAL-ADDR, M-FENCE-CHANGED, M-FENCE-REFILL).

    Legal stimulus: prefill entries, apply delayed G/VS/ordinary sfence
    (rs1/rs2/BME/CMODE/hv/hg combinations), root changed bits, and
    virtChanged, then re-query.
    Independent expected: the matching scope branch invalidates matching
    entries while preserving unmatched entries; root/virtualization changes
    and sfence gate ordinary refill writes; re-query matches the independent
    invalidation model (OR-LOOKUP, component_spec.md).
    Completion: each fence branch and gating condition has at least one paired
    comparison of matched invalidation and unmatched retention.
    """
    env = uca_tlb_env
    asid0 = 0x12
    vmid_a = 0x2A
    vmid_b = 0x2B

    # ---- G fence (hg=1): global rs2=1 and VMID-scoped rs2=0 ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid0))
    vpn0 = 0x0C << 27
    addr0 = (vpn0 << 12) | 0x030
    await refill(env, s1_payload(vpn0, stage=0, ppn0=0x010101010, asid=asid0))

    await apply_config(env, cfg_stage2(hgatp_vmid=vmid_a, hgatp_mode=9))
    vpn2a = 0x0D << 27
    addr2a = (vpn2a << 12) | 0x044
    vpn2b = 0x0E << 27
    addr2b = (vpn2b << 12) | 0x048
    await refill(env, s2_payload(vpn2a, ppn0=0x020202020, vmid=vmid_a))
    await refill(env, s2_payload(vpn2b, ppn0=0x030303030, vmid=vmid_b))
    _, rec = await query(env, addr2a)
    check_cell(env, ut_check, "M-FENCE-REFILL", hit_expectation(addr2a, 0x020202020), rec)
    _cov_fence(env, kind="none")

    await _pulse_sfence(env, hg=1, rs2=1)
    _, rec = await query(env, addr2a)
    check_cell(env, ut_check, "M-FENCE-G", miss_expectation(addr2a, stage=2), rec)
    check_cell(env, ut_check, "M-FENCE-REFILL", miss_expectation(addr2a, stage=2), rec)
    _cov_fence(env, kind="g_all", recheck="invalidated")
    await apply_config(env, cfg_stage0(mode=9, asid=asid0))
    _, rec = await query(env, addr0)
    check_cell(env, ut_check, "M-FENCE-G", hit_expectation(addr0, 0x010101010), rec)

    await env.reset(config=cfg_stage2(hgatp_vmid=vmid_a, hgatp_mode=9))
    vpn2c = 0x0F << 27
    addr2c = (vpn2c << 12) | 0x050
    vpn2d = 0x10 << 27
    addr2d = (vpn2d << 12) | 0x054
    await refill(env, s2_payload(vpn2c, ppn0=0x040404040, vmid=vmid_a))
    await refill(env, s2_payload(vpn2d, ppn0=0x050505050, vmid=vmid_b))
    await _pulse_sfence(env, hg=1, rs2=0, id=vmid_a)
    _, rec = await query(env, addr2c)
    check_cell(env, ut_check, "M-FENCE-G", miss_expectation(addr2c, stage=2), rec)
    _cov_fence(env, kind="g_vmid", recheck="invalidated")
    await apply_config(env, cfg_stage2(hgatp_vmid=vmid_b, hgatp_mode=9))
    _, rec = await query(env, addr2d)
    check_cell(env, ut_check, "M-FENCE-G", hit_expectation(addr2d, 0x050505050), rec)
    _cov_fence(env, kind="g_vmid", recheck="retained")

    # ---- VS fence (hv=1): scoped to current VMID, ASID/global rules ----
    await env.reset(
        config=cfg_stage1(vsatp_asid=asid0, hgatp_vmid=vmid_a, vsatp_mode=9)
    )
    vpn1a = 0x11 << 27
    addr1a = (vpn1a << 12) | 0x060
    vpn1g = 0x12 << 27
    addr1g = (vpn1g << 12) | 0x064
    vpn1b = 0x13 << 27
    addr1b = (vpn1b << 12) | 0x068
    await refill(env, s1_payload(vpn1a, stage=1, ppn0=0x060606060, asid=asid0, vmid=vmid_a))
    await refill(
        env,
        s1_payload(vpn1g, stage=1, ppn0=0x070707070, asid=0x13, vmid=vmid_a, perms={"g": 1}),
    )
    await refill(env, s1_payload(vpn1b, stage=1, ppn0=0x080808080, asid=asid0, vmid=vmid_b))

    await _pulse_sfence(env, hv=1, rs2=1)
    _, rec = await query(env, addr1a)
    check_cell(env, ut_check, "M-FENCE-VS", miss_expectation(addr1a, stage=1), rec)
    _cov_fence(env, kind="vs_all", recheck="invalidated")
    _, rec = await query(env, addr1g)
    check_cell(env, ut_check, "M-FENCE-VS", miss_expectation(addr1g, stage=1), rec)
    await apply_config(
        env, cfg_stage1(vsatp_asid=asid0, hgatp_vmid=vmid_b, vsatp_mode=9)
    )
    _, rec = await query(env, addr1b)
    check_cell(env, ut_check, "M-FENCE-VS", hit_expectation(addr1b, 0x080808080), rec)
    check_cell(env, ut_check, "M-FENCE-REFILL", hit_expectation(addr1b, 0x080808080), rec)

    await env.reset(
        config=cfg_stage1(vsatp_asid=asid0, hgatp_vmid=vmid_a, vsatp_mode=9)
    )
    vpn1c = 0x14 << 27
    addr1c = (vpn1c << 12) | 0x06C
    vpn1h = 0x15 << 27
    addr1h = (vpn1h << 12) | 0x070
    vpn1d = 0x16 << 27
    addr1d = (vpn1d << 12) | 0x074
    await refill(env, s1_payload(vpn1c, stage=1, ppn0=0x090909090, asid=asid0, vmid=vmid_a))
    await refill(
        env,
        s1_payload(vpn1h, stage=1, ppn0=0x0A0A0A0A0, asid=0x13, vmid=vmid_a, perms={"g": 1}),
    )
    await refill(env, s1_payload(vpn1d, stage=1, ppn0=0x0B0B0B0B0, asid=0x13, vmid=vmid_a))
    await _pulse_sfence(env, hv=1, rs2=0, id=asid0)
    _, rec = await query(env, addr1c)
    check_cell(env, ut_check, "M-FENCE-VS", miss_expectation(addr1c, stage=1), rec)
    _cov_fence(env, kind="vs_asid", recheck="invalidated")
    _, rec = await query(env, addr1h)
    check_cell(env, ut_check, "M-FENCE-VS", hit_expectation(addr1h, 0x0A0A0A0A0), rec)
    await apply_config(
        env, cfg_stage1(vsatp_asid=0x13, hgatp_vmid=vmid_a, vsatp_mode=9)
    )
    _, rec = await query(env, addr1d)
    check_cell(env, ut_check, "M-FENCE-VS", hit_expectation(addr1d, 0x0B0B0B0B0), rec)
    _cov_fence(env, kind="vs_asid", recheck="retained")

    # ---- Normal fence wide branch: rs1, BME & ~CMODE, fenceVirt ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid0))
    vpnw_a = 0x20 << 27
    addrw_a = (vpnw_a << 12) | 0x080
    vpnw_b = 0x21 << 27
    addrw_b = (vpnw_b << 12) | 0x084
    vpnw_g = 0x22 << 27
    addr_wg = (vpnw_g << 12) | 0x088
    await refill(env, s1_payload(vpnw_a, stage=0, ppn0=0x101010101, asid=asid0))
    await refill(env, s1_payload(vpnw_b, stage=0, ppn0=0x111111111, asid=0x13))
    await refill(
        env, s1_payload(vpnw_g, stage=0, ppn0=0x121212121, asid=0x99, perms={"g": 1})
    )
    await _pulse_sfence(env, rs1=1, rs2=0, id=asid0)
    _, rec = await query(env, addrw_a)
    check_cell(env, ut_check, "M-FENCE-NORMAL-WIDE", miss_expectation(addrw_a, stage=0), rec)
    _cov_fence(env, kind="normal_wide", recheck="invalidated")
    _, rec = await query(env, addr_wg)
    check_cell(env, ut_check, "M-FENCE-NORMAL-WIDE", hit_expectation(addr_wg, 0x121212121), rec)
    check_cell(env, ut_check, "M-FENCE-REFILL", hit_expectation(addr_wg, 0x121212121), rec)
    _cov_fence(env, kind="normal_wide", recheck="retained")
    await apply_config(env, cfg_stage0(mode=9, asid=0x13))
    _, rec = await query(env, addrw_b)
    check_cell(env, ut_check, "M-FENCE-NORMAL-WIDE", hit_expectation(addrw_b, 0x111111111), rec)

    await env.reset(
        config=cfg_stage0(mode=9, asid=asid0, io_csr_mbmc_BME=1, io_csr_mbmc_CMODE=0)
    )
    vpnbme = 0x23 << 27
    addrbme = (vpnbme << 12) | 0x08C
    await refill(env, s1_payload(vpnbme, stage=0, ppn0=0x131313131, asid=asid0))
    await _pulse_sfence(env, rs1=0, rs2=1)
    _, rec = await query(env, addrbme)
    check_cell(env, ut_check, "M-FENCE-NORMAL-WIDE", miss_expectation(addrbme, stage=0), rec)

    await env.reset(
        config=cfg_stage2(
            hgatp_vmid=vmid_a, hgatp_mode=9, io_csr_priv_fenceVirt=1
        )
    )
    vpnfv = 0x24 << 27
    addrfv = (vpnfv << 12) | 0x090
    await refill(env, s2_payload(vpnfv, ppn0=0x141414141, vmid=vmid_a))
    await _pulse_sfence(env, rs1=0, rs2=1)
    _, rec = await query(env, addrfv)
    check_cell(env, ut_check, "M-FENCE-NORMAL-WIDE", miss_expectation(addrfv, stage=2), rec)

    # ---- Normal fence address branch: rs2 global and specified id ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid0))
    vpna1 = 0x30 << 27
    addra1 = (vpna1 << 12) | 0x0A0
    vpna2 = 0x31 << 27
    addra2 = (vpna2 << 12) | 0x0A4
    await refill(env, s1_payload(vpna1, stage=0, ppn0=0x151515151, asid=asid0))
    await refill(env, s1_payload(vpna2, stage=0, ppn0=0x161616161, asid=asid0))
    await _pulse_sfence(env, rs1=0, rs2=1, addr=addra1)
    _, rec = await query(env, addra1)
    check_cell(env, ut_check, "M-FENCE-NORMAL-ADDR", miss_expectation(addra1, stage=0), rec)
    check_cell(env, ut_check, "M-FENCE-REFILL", miss_expectation(addra1, stage=0), rec)
    _cov_fence(env, kind="normal_addr", recheck="invalidated")
    _, rec = await query(env, addra2)
    check_cell(env, ut_check, "M-FENCE-NORMAL-ADDR", hit_expectation(addra2, 0x161616161), rec)
    _cov_fence(env, kind="normal_addr", recheck="retained")

    await env.reset(config=cfg_stage0(mode=9, asid=asid0))
    vpna3 = 0x32 << 27
    addra3 = (vpna3 << 12) | 0x0A8
    await refill(env, s1_payload(vpna3, stage=0, ppn0=0x171717171, asid=asid0))
    await refill(env, s1_payload(vpna3, stage=0, ppn0=0x181818181, asid=0x13))
    await _pulse_sfence(env, rs1=0, rs2=0, id=asid0, addr=addra3)
    _, rec = await query(env, addra3)
    check_cell(env, ut_check, "M-FENCE-NORMAL-ADDR", miss_expectation(addra3, stage=0), rec)
    _cov_fence(env, kind="normal_id", recheck="invalidated")
    await apply_config(env, cfg_stage0(mode=9, asid=0x13))
    _, rec = await query(env, addra3)
    check_cell(env, ut_check, "M-FENCE-NORMAL-ADDR", hit_expectation(addra3, 0x181818181), rec)
    _cov_fence(env, kind="normal_id", recheck="retained")

    # ---- Delayed sfence/root-changed/virtChanged gate ordinary writes ----
    gate_cases = [
        ("sfence", {**_ZERO_SFENCE, "io_sfence_valid": 1,
                    "io_sfence_bits_rs1": 1, "io_sfence_bits_rs2": 1}, dict(_ZERO_SFENCE)),
        ("satp_changed", {"io_csr_satp_changed": 1}, {"io_csr_satp_changed": 0}),
        ("vsatp_changed", {"io_csr_vsatp_changed": 1}, {"io_csr_vsatp_changed": 0}),
        ("hgatp_changed", {"io_csr_hgatp_changed": 1}, {"io_csr_hgatp_changed": 0}),
        ("virtChanged", {"io_csr_priv_virtChanged": 1}, {"io_csr_priv_virtChanged": 0}),
    ]
    for index, (label, gate_on, gate_off) in enumerate(gate_cases):
        await env.reset(config=cfg_stage0(mode=9, asid=asid0))
        vpn_g = (0x40 + index) << 27
        addr_g = (vpn_g << 12) | 0x0B0
        await _gate_refill(
            env,
            s1_payload(vpn_g, stage=0, ppn0=0x20000000 + index, asid=asid0),
            gate_on,
            gate_off,
        )
        _, rec = await query(env, addr_g)
        check_cell(
            env,
            ut_check,
            "M-FENCE-CHANGED",
            miss_expectation(addr_g, stage=0),
            rec,
            label=f"gate-{label}",
        )
        _cov_fence(env, kind="changed_gate", recheck="invalidated")
        vpn_ctl = (0x50 + index) << 27
        addr_ctl = (vpn_ctl << 12) | 0x0B4
        await refill(env, s1_payload(vpn_ctl, stage=0, ppn0=0x30000000 + index, asid=asid0))
        _, rec = await query(env, addr_ctl)
        check_cell(
            env,
            ut_check,
            "M-FENCE-CHANGED",
            hit_expectation(addr_ctl, 0x30000000 + index),
            rec,
            label=f"control-{label}",
        )
        _cov_fence(env, kind="changed_gate", recheck="retained")

    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-MULTIHIT")
async def test_template_map_multihit_rejection_and_recheck(uca_tlb_env, ut_check):
    """S-MAP-MULTIHIT (CK-MAP; M-MAP-MULTIHIT-REJ, M-MAP-MULTIHIT-CONS).

    Legal stimulus: create two legal entries matching the same query, then
    clear the bypass influence and re-query.
    Independent expected: multi-hit or intersecting reject masks do not count
    as a hit and produce miss/walk while clearing conflicting ways; re-query
    matches the independent model (internal multiHit pulse has no direct port,
    so observation is indirect through miss/walk/re-query) per OR-LOOKUP /
    OR-WALK (component_spec.md).
    Completion: at least one multi-hit consequence and its post-cleanup
    re-query are compared, or legal unreachability is recorded as residual.
    """
    env = uca_tlb_env
    asid = 0x12
    await env.reset(config=cfg_stage0(mode=9, asid=asid))

    # An unrelated single entry must survive the conflicting-way cleanup.
    q_vpn = 0x05 << 27
    q_ppn = 0x0A0A0A0A0
    q_addr = (q_vpn << 12) | 0x040
    await refill(env, s1_payload(q_vpn, stage=0, ppn0=q_ppn, asid=asid))

    # Two legal entries with the same tag form a multi-hit on this query.
    p_vpn = 0x09 << 27
    p_addr = (p_vpn << 12) | 0x155
    await refill(env, s1_payload(p_vpn, stage=0, ppn0=0x111111111, asid=asid))
    await refill(env, s1_payload(p_vpn, stage=0, ppn0=0x222222222, asid=asid))

    _, rec = await query(env, p_addr)
    check_cell(env, ut_check, "M-MAP-MULTIHIT-REJ", miss_expectation(p_addr, stage=0), rec)
    _cov_lookup(
        env, rec, result="multi_reject", stage=0, level=0,
        perm="ok", match="stage_match",
    )

    # Let the multi-hit conflict clear settle, then re-query the same page.
    await idle(env)
    await idle(env)
    _, rec = await query(env, p_addr)
    check_cell(env, ut_check, "M-MAP-MULTIHIT-CONS", miss_expectation(p_addr, stage=0), rec)

    _, rec = await query(env, q_addr)
    check_cell(env, ut_check, "M-MAP-MULTIHIT-CONS", hit_expectation(q_addr, q_ppn), rec)
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-PREFETCH")
async def test_template_map_prefetch_refresh_cleanup(uca_tlb_env, ut_check):
    """S-MAP-PREFETCH (CK-MAP; M-PREFETCH-ON, M-PREFETCH-OFF).

    Legal stimulus: write a PF entry with io_ptw_resp_bits_fromHwPrefetch=1,
    then apply flush with io_csr_pfRefresh_enable=1 and 0 as paired controls
    and re-query.
    Independent expected: pfRefresh_enable=1 with flush clears the prefetch PF
    entry so re-query no longer hits; the enable=0 control follows the
    independent model (OR-LOOKUP, component_spec.md).
    Completion: both on and off paired experiments compare the re-query hit
    result at least once.
    """
    env = uca_tlb_env
    asid = 0x12

    # ---- ON: pfRefresh_enable=1 with flush clears the prefetch PF entry ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid, io_csr_pfRefresh_enable=1))
    vpn_on = 0x20 << 27
    addr_on = (vpn_on << 12) | 0x400
    await refill(
        env,
        s1_payload(
            vpn_on, stage=0, ppn0=0x111111111, asid=asid,
            s1_pf=1, from_hw_prefetch=1,
        ),
    )
    await env.cycle(
        updates={
            "io_flushPipe_0": 1,
            "io_requestor_0_req_valid": 0,
            "io_ptw_resp_valid": 0,
        }
    )
    _, rec = await query(env, addr_on)
    exp_on = miss_expectation(addr_on, stage=0)
    exp_on["io_requestor_0_resp_bits_excp_0_pf_instr"] = 0
    check_cell(env, ut_check, "M-PREFETCH-ON", exp_on, rec)
    _cov_fence(
        env, kind="none", cleanup="enabled_cleared", recheck="invalidated",
    )

    # ---- OFF: pfRefresh_enable=0 keeps the entry across flush ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_off = 0x21 << 27
    addr_off = (vpn_off << 12) | 0x404
    await refill(
        env,
        s1_payload(
            vpn_off, stage=0, ppn0=0x222222222, asid=asid,
            s1_pf=1, from_hw_prefetch=1,
        ),
    )
    await env.cycle(
        updates={
            "io_flushPipe_0": 1,
            "io_requestor_0_req_valid": 0,
            "io_ptw_resp_valid": 0,
        }
    )
    _, rec = await query(env, addr_off)
    check_cell(
        env, ut_check, "M-PREFETCH-OFF",
        {
            "io_requestor_0_resp_bits_excp_0_pf_instr": 1,
            "io_requestor_0_resp_bits_miss": 1,
            "io_ptw_req_0_valid": 1,
        },
        rec,
    )
    _cov_lookup(
        env, rec, result="miss", stage=0, level=0,
        perm="pf", match="stage_match",
    )
    _cov_fence(
        env, kind="none", cleanup="disabled_kept", recheck="not_applicable",
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MISS-COLD")
async def test_template_miss_cold_walk_issue(uca_tlb_env, ut_check):
    """S-MISS-COLD (CK-MISS; M-MISS-COLD, M-MISS-PRE, M-MISS-GONLY,
    M-MISS-WALKFFLD, M-MISS-NOACCEPT).

    Legal stimulus: after warmup submit cold-page queries (including
    precheck-exception cold pages and G-only mode) with finite PTW returns.
    Independent expected: a cold page exposes public miss=1 (without precheck
    exception) and t+1 walk valid/vpn/s2xlate/getGpa matching OR-WALK
    (component_spec.md); precheck-exception pages have miss=0 while walk is
    still gated by internal miss; G-only GPA is the zero-extended query
    address; no timeout is treated as completion or acceptance.
    Completion: every issued walk request is explicitly resolved (matching
    return or cancellation) and public miss plus walk are compared per cycle.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A

    # ---- M-MISS-COLD: cold page miss and walk, resolved by a return ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_c = 0x30 << 27
    addr_c = (vpn_c << 12) | 0x500
    _, rec = await query(env, addr_c)
    check_cell(env, ut_check, "M-MISS-COLD", miss_expectation(addr_c, stage=0), rec)
    check_cell(env, ut_check, "M-MISS-WALKFFLD", miss_expectation(addr_c, stage=0), rec)
    await refill(env, s1_payload(vpn_c, stage=0, ppn0=0x111111111, asid=asid))
    _, rec = await query(env, addr_c)
    check_cell(env, ut_check, "M-MISS-COLD", hit_expectation(addr_c, 0x111111111), rec)

    # ---- M-MISS-PRE: precheck-exception cold page has miss=0 but walk=1 ----
    bad_vaddr = 0x0001_0000_0000_5000
    _, rec = await query(env, bad_vaddr)
    check_cell(
        env, ut_check, "M-MISS-PRE",
        _precheck_expectation(bad_vaddr, bad_vaddr, pf=1, stage=0, walk_valid=1), rec,
    )
    await refill(
        env, s1_payload(bad_vaddr >> 12, stage=0, ppn0=0x222222222, asid=asid)
    )

    # ---- M-MISS-WALKFFLD: two-stage cold and GPF-hit walk fields ----
    await env.reset(
        config=cfg_stage3(
            vsatp_asid=0x34, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    vaddr_s3 = 0x0000_0000_5200
    _, rec = await query(env, vaddr_s3)
    check_cell(
        env, ut_check, "M-MISS-WALKFFLD",
        miss_expectation(vaddr_s3, stage=3), rec,
    )
    vpn_gpf = 0x34 << 27
    addr_gpf = (vpn_gpf << 12) | 0x530
    await refill(
        env,
        s3_payload(
            vpn_gpf, s1_ppn0=0x100, s2_ppn0=0x333333333,
            asid=0x34, vmid=vmid, s2_gpf=1,
        ),
    )
    _, rec = await query(env, addr_gpf)
    check_cell(
        env, ut_check, "M-MISS-WALKFFLD",
        {
            "io_requestor_0_resp_bits_miss": 1,
            "io_ptw_req_0_valid": 1,
            "io_ptw_req_0_bits_vpn": vpn_gpf,
            "io_ptw_req_0_bits_s2xlate": 3,
            "io_ptw_req_0_bits_getGpa": 1,
        },
        rec,
    )

    # ---- M-MISS-GONLY: G-only walk has no getGpa; resolved GPA is query ----
    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=9))
    vpn_g = 0x36 << 27
    addr_g = (vpn_g << 12) | 0x550
    _, rec = await query(env, addr_g)
    check_cell(env, ut_check, "M-MISS-GONLY", miss_expectation(addr_g, stage=2), rec)
    _cov_walk(env, rec, event="g_only_miss")
    await refill(env, s2_payload(vpn_g, ppn0=0x444444444, vmid=vmid))
    _, rec = await query(env, addr_g)
    exp_g = hit_expectation(addr_g, 0x444444444)
    exp_g["io_requestor_0_resp_bits_gpaddr_0"] = addr_g
    check_cell(env, ut_check, "M-MISS-GONLY", exp_g, rec)

    # ---- M-MISS-NOACCEPT: waiting without a return does not complete ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_wait = 0x35 << 27
    addr_wait = (vpn_wait << 12) | 0x540
    _, rec = await query(env, addr_wait)
    check_cell(
        env, ut_check, "M-MISS-NOACCEPT",
        miss_expectation(addr_wait, stage=0), rec,
    )
    for _ in range(5):
        await idle(env)
    _, rec = await query(env, addr_wait)
    check_cell(
        env, ut_check, "M-MISS-NOACCEPT",
        miss_expectation(addr_wait, stage=0), rec,
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MISS-WAIT")
async def test_template_miss_wait_getgpa_and_refill(uca_tlb_env, ut_check):
    """S-MISS-WAIT (CK-MISS; M-MISS-GETGPA, M-MISS-OTHERKEY, M-MISS-SAMEKEY,
    M-MISS-NONLEAF, M-MISS-REFILLMATCH).

    Legal stimulus: trigger a getGpa walk on a GPF hit, insert an other-key
    cold query before the return, then send a matching GPA return and
    re-query the same key; include non-leaf and fake-PTE cases.
    Independent expected: while waiting, other-key walk is suppressed without
    blocking entry; a matching return saves guest page number/leaf info and
    the same-key re-query yields the correct gpaddr_0 and releases the record;
    non-leaf/fake-PTE GPA concatenation follows OR-WALK (component_spec.md).
    Completion: other-key wait, same-key completion, and non-leaf/fake-PTE
    each compared at least once and the GPA record settled per the model.
    """
    env = uca_tlb_env
    asid = 0x34
    vmid = 0x2A

    def gpa_return(vpn, *, get_gpa=1, raw_ppn=None, ppn_low=None, level=0,
                   nonleaf=False, fake=False):
        payload = s3_payload(
            vpn, s1_ppn0=0x100, s2_ppn0=0x200, asid=asid, vmid=vmid
        )
        payload["io_ptw_resp_bits_getGpa"] = get_gpa
        payload["io_ptw_resp_bits_s1_entry_level"] = level
        payload["io_ptw_resp_bits_s2_entry_level"] = level
        if raw_ppn is not None:
            payload["io_ptw_resp_bits_s1_entry_ppn"] = raw_ppn
            for i in range(8):
                payload[f"io_ptw_resp_bits_s1_ppn_low_{i}"] = ppn_low
        if nonleaf:
            payload["io_ptw_resp_bits_s1_entry_perm_r"] = 0
            payload["io_ptw_resp_bits_s1_entry_perm_x"] = 0
            payload["io_ptw_resp_bits_s1_entry_perm_w"] = 0
        if fake:
            payload["io_ptw_resp_bits_s1_entry_v"] = 0
            payload["io_ptw_resp_bits_s1_entry_perm_r"] = 0
            payload["io_ptw_resp_bits_s1_entry_perm_x"] = 0
            payload["io_ptw_resp_bits_s1_entry_perm_w"] = 0
        return payload

    # ---- GETGPA, OTHERKEY, SAMEKEY ----
    await env.reset(
        config=cfg_stage3(
            vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    vpn_gpf = (0x40 << 27) | 7
    addr_gpf = (vpn_gpf << 12) | 0x174
    await refill(
        env,
        s3_payload(
            vpn_gpf, s1_ppn0=0x100, s2_ppn0=0x333333333,
            asid=asid, vmid=vmid, s2_gpf=1,
        ),
    )
    _, rec = await query(env, addr_gpf)
    check_cell(
        env, ut_check, "M-MISS-GETGPA",
        {
            "io_requestor_0_resp_bits_miss": 1,
            "io_ptw_req_0_valid": 1,
            "io_ptw_req_0_bits_vpn": vpn_gpf,
            "io_ptw_req_0_bits_s2xlate": 3,
            "io_ptw_req_0_bits_getGpa": 1,
        },
        rec,
    )

    await idle(env)
    vpn_other = 0x41 << 27
    addr_other = (vpn_other << 12) | 0x178
    _, rec = await query(env, addr_other)
    check_cell(
        env, ut_check, "M-MISS-OTHERKEY",
        {"io_requestor_0_resp_bits_miss": 1, "io_ptw_req_0_valid": 0}, rec,
    )
    _cov_walk(env, rec, event="other_key_suppressed")

    # A mismatched getGpa return must not fill the pending GPA record.
    mismatch_payload = gpa_return(
        vpn_gpf, get_gpa=1, raw_ppn=0x999, ppn_low=7, level=0
    )
    mismatch_payload["io_ptw_resp_bits_s1_entry_tag"] = tag_for(0x7F << 27)
    mismatch_payload["io_ptw_resp_bits_s2_entry_tag"] = (
        (0x7F << 27) & ((1 << 38) - 1)
    )
    await refill(env, mismatch_payload)
    _, rec = await query(env, addr_gpf)
    check_cell(
        env, ut_check, "M-MISS-REFILLMATCH",
        miss_expectation(addr_gpf, stage=3, get_gpa=1), rec,
    )
    _cov_walk(
        env, rec, event="get_gpa_request", refill_match="mismatched_rejected",
    )

    await refill(env, gpa_return(vpn_gpf, get_gpa=1), idle_after=1)
    exp_gpa = (0x100 << 12) | (addr_gpf & 0xFFF)
    _, rec = await query(env, addr_gpf)
    check_cell(
        env, ut_check, "M-MISS-SAMEKEY",
        {
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
            "io_requestor_0_resp_bits_gpaddr_0": exp_gpa,
        },
        rec,
    )
    _cov_walk(
        env, rec, event="same_key_refill", refill_match="matched_saved",
    )
    vpn_rel = 0x43 << 27
    addr_rel = (vpn_rel << 12) | 0x17C
    _, rec = await query(env, addr_rel)
    check_cell(
        env, ut_check, "M-MISS-SAMEKEY",
        miss_expectation(addr_rel, stage=3), rec,
    )

    # ---- NONLEAF: level-1 non-leaf GPA concatenation ----
    await env.reset(
        config=cfg_stage3(
            vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    vpn_nl = (0x42 << 27) | 3
    addr_nl = (vpn_nl << 12) | 0x180
    await refill(
        env,
        s3_payload(
            vpn_nl, s1_ppn0=0x100, s2_ppn0=0x333333333,
            asid=asid, vmid=vmid, s2_gpf=1,
        ),
    )
    _, rec = await query(env, addr_nl)
    env.compare(
        miss_expectation(addr_nl, stage=3, get_gpa=1), rec, label="nl-trigger"
    )
    await idle(env)
    await refill(
        env,
        gpa_return(
            vpn_nl, get_gpa=1, raw_ppn=0x12345, ppn_low=5, level=1, nonleaf=True
        ),
    )
    resp_gvpn = (0x12345 << 3) | 5
    exp_nl = (resp_gvpn << 12) | (((addr_nl >> 12) & 0x1FF) << 3)
    _, rec = await query(env, addr_nl)
    check_cell(
        env, ut_check, "M-MISS-NONLEAF",
        {
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
            "io_requestor_0_resp_bits_gpaddr_0": exp_nl,
        },
        rec,
    )

    # ---- FAKE PTE: Sv39 VS mode selects the top-level index ----
    await env.reset(
        config=cfg_stage3(
            vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=8, hgatp_mode=9
        )
    )
    vpn_fp = (0x05 << 18) | 7
    addr_fp = (vpn_fp << 12) | 0x184
    await refill(
        env,
        s3_payload(
            vpn_fp, s1_ppn0=0x100, s2_ppn0=0x333333333,
            asid=asid, vmid=vmid, s2_gpf=1,
        ),
    )
    _, rec = await query(env, addr_fp)
    env.compare(
        miss_expectation(addr_fp, stage=3, get_gpa=1), rec, label="fp-trigger"
    )
    await idle(env)
    await refill(
        env,
        gpa_return(
            vpn_fp, get_gpa=1, raw_ppn=0x12345, ppn_low=5, level=0, fake=True
        ),
    )
    exp_fp = (resp_gvpn << 12) | (((addr_fp >> 30) & 0x1FF) << 3)
    _, rec = await query(env, addr_fp)
    check_cell(
        env, ut_check, "M-MISS-NONLEAF",
        {
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
            "io_requestor_0_resp_bits_gpaddr_0": exp_fp,
        },
        rec,
    )

    # ---- REFILLMATCH: matching return without getGpa still saves ----
    await env.reset(
        config=cfg_stage3(
            vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    vpn_rm = (0x45 << 27) | 7
    addr_rm = (vpn_rm << 12) | 0x188
    await refill(
        env,
        s3_payload(
            vpn_rm, s1_ppn0=0x100, s2_ppn0=0x333333333,
            asid=asid, vmid=vmid, s2_gpf=1,
        ),
    )
    _, rec = await query(env, addr_rm)
    env.compare(
        miss_expectation(addr_rm, stage=3, get_gpa=1), rec, label="rm-trigger"
    )
    await idle(env)
    await refill(env, gpa_return(vpn_rm, get_gpa=0))
    exp_rm = (0x100 << 12) | (addr_rm & 0xFFF)
    _, rec = await query(env, addr_rm)
    check_cell(
        env, ut_check, "M-MISS-REFILLMATCH",
        {
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
            "io_requestor_0_resp_bits_gpaddr_0": exp_rm,
        },
        rec,
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MISS-DEDUP")
async def test_template_miss_walk_dedup_suppression(uca_tlb_env, ut_check):
    """S-MISS-DEDUP (CK-MISS; M-MISS-SUPP-CUR, M-MISS-SUPP-PREV, M-MISS-NEAR).

    Legal stimulus: submit cold queries with same-key/neighbor returns in the
    query cycle and adjacent cycles, including a configuration switch that
    makes the query cycle not match while the result cycle matches.
    Independent expected: a current-cycle or previous-cycle valid return that
    matches stage/identifier/level page number suppresses a duplicate walk
    request; a neighbor mismatch does not suppress; public miss and walk match
    OR-WALK (component_spec.md) per cycle.
    Completion: current suppression, previous-cycle suppression, and neighbor
    non-suppression each compared at least once.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A

    # ---- M-MISS-SUPP-CUR: same-cycle matching return suppresses walk ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_cur = 0x50 << 27
    addr_cur = (vpn_cur << 12) | 0x600
    ppn_cur = 0x111111111
    _, rec = await query(
        env,
        addr_cur,
        refill_payload=s1_payload(vpn_cur, stage=0, ppn0=ppn_cur, asid=asid),
    )
    check_cell(env, ut_check, "M-MISS-SUPP-CUR", hit_expectation(addr_cur, ppn_cur), rec)
    _cov_walk(env, rec, event="dedup_current")

    # ---- M-MISS-NEAR: neighbor returns do not suppress the walk ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_q = 0x51 << 27
    addr_q = (vpn_q << 12) | 0x610
    vpn_nb = 0x52 << 27
    _, rec = await query(
        env,
        addr_q,
        refill_payload=s1_payload(vpn_nb, stage=0, ppn0=0x222222222, asid=asid),
    )
    check_cell(env, ut_check, "M-MISS-NEAR", miss_expectation(addr_q, stage=0), rec)
    _cov_walk(env, rec, event="near_no_suppress")

    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_q2 = 0x53 << 27
    addr_q2 = (vpn_q2 << 12) | 0x620
    vpn_nb2 = 0x54 << 27
    await refill(env, s1_payload(vpn_nb2, stage=0, ppn0=0x333333333, asid=asid))
    _, rec = await query(env, addr_q2)
    check_cell(env, ut_check, "M-MISS-NEAR", miss_expectation(addr_q2, stage=0), rec)

    # ---- M-MISS-SUPP-PREV: config switch makes return match only at result ----
    await env.reset(
        config=cfg_stage1(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9)
    )
    asid_ret = 0x13
    vpn_prev = 0x55 << 27
    addr_prev = (vpn_prev << 12) | 0x630
    await env.cycle(
        updates={
            "io_csr_vsatp_asid": asid_ret,
            "io_requestor_0_req_valid": 0,
            "io_flushPipe_0": 0,
            "io_ptw_resp_valid": 0,
        }
    )
    _, rec = await query(
        env,
        addr_prev,
        refill_payload=s1_payload(
            vpn_prev, stage=1, ppn0=0x444444444, asid=asid_ret, vmid=vmid
        ),
    )
    check_cell(
        env, ut_check, "M-MISS-SUPP-PREV",
        {"io_requestor_0_resp_bits_miss": 1, "io_ptw_req_0_valid": 0}, rec,
    )
    _cov_walk(env, rec, event="dedup_prev")
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-CROSS-BYPASS")
async def test_template_cross_bypass_priority_and_lifetime(uca_tlb_env, ut_check):
    """S-CROSS-BYPASS (CK-CROSS; M-CROSS-BYPASS-PRIO, M-CROSS-BYPASS-NOWRITE,
    M-CROSS-BYPASS-NOEXTEND).

    Legal stimulus: issue a valid query in the same cycle as a legal refill
    return, covering bypass matching with a simultaneous table hit, blocked
    write permission, and idle cycles.
    Independent expected: bypass hit takes priority over table hit and the
    next cycle selects bypass ppn/permission/attributes; bypass determination
    requires neither write permission nor query validity, idle cycles do not
    extend validity, and re-query after clearing bypass reflects the write
    outcome, matching OR-LOOKUP (component_spec.md).
    Completion: bypass priority, write blocking, and idle-cycle cases each
    compared at least once plus one re-query confirming the write outcome.
    """
    env = uca_tlb_env
    asid = 0x12

    # ---- Bypass priority over a simultaneous table hit ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn0 = 0x08 << 27
    addr0 = (vpn0 << 12) | 0x110
    ppn_old = 0x111111111
    ppn_new = 0x222222222
    await refill(env, s1_payload(vpn0, stage=0, ppn0=ppn_old, asid=asid))
    _, rec = await query(env, addr0)
    check_cell(env, ut_check, "M-CROSS-BYPASS-PRIO", hit_expectation(addr0, ppn_old), rec)
    _, rec = await query(
        env,
        addr0,
        refill_payload=s1_payload(vpn0, stage=0, ppn0=ppn_new, asid=asid),
    )
    check_cell(env, ut_check, "M-CROSS-BYPASS-PRIO", hit_expectation(addr0, ppn_new), rec)
    _cov_cross(
        env, bypass="bypass_over_table", gate="permitted",
        recheck="not_applicable",
    )

    # ---- Bypass does not require write permission; blocked write persists ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn1 = 0x09 << 27
    addr1 = (vpn1 << 12) | 0x120
    ppn1 = 0x333333333
    _, rec = await query(
        env,
        addr1,
        refill_payload=s1_payload(
            vpn1, stage=0, ppn0=ppn1, asid=asid, get_gpa=1
        ),
    )
    check_cell(env, ut_check, "M-CROSS-BYPASS-NOWRITE", hit_expectation(addr1, ppn1), rec)
    check_cell(env, ut_check, "M-CROSS-BYPASS-NOEXTEND", hit_expectation(addr1, ppn1), rec)
    _cov_cross(
        env, bypass="bypass_no_write_permit", gate="blocked_get_gpa",
        recheck="not_applicable",
    )
    await idle(env)
    _, rec = await query(env, addr1)
    check_cell(env, ut_check, "M-CROSS-BYPASS-NOEXTEND", miss_expectation(addr1, stage=0), rec)
    check_cell(env, ut_check, "M-CROSS-BYPASS-NOWRITE", miss_expectation(addr1, stage=0), rec)
    _cov_cross(
        env, bypass="bypass_not_extended", gate="blocked_get_gpa",
        recheck="blocked_miss",
    )

    # ---- Invalid query cycle cannot leak a persistent bypass ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn2 = 0x0A << 27
    addr2 = (vpn2 << 12) | 0x130
    payload2 = s1_payload(vpn2, stage=0, ppn0=0x444444444, asid=asid, get_gpa=1)
    await env.cycle(
        updates={
            **payload2,
            "io_requestor_0_req_valid": 0,
            "io_requestor_0_req_bits_vaddr": addr2,
            "io_requestor_0_req_bits_fullva": addr2,
            "io_flushPipe_0": 0,
        }
    )
    _, rec = await query(env, addr2)
    check_cell(env, ut_check, "M-CROSS-BYPASS-NOWRITE", miss_expectation(addr2, stage=0), rec)
    _cov_cross(
        env, bypass="bypass_no_query_valid", gate="blocked_get_gpa",
        recheck="blocked_miss",
    )

    # ---- Clearing bypass: allowed write is visible on re-query ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn3 = 0x0B << 27
    addr3 = (vpn3 << 12) | 0x140
    ppn3 = 0x555555555
    _, rec = await query(
        env,
        addr3,
        refill_payload=s1_payload(vpn3, stage=0, ppn0=ppn3, asid=asid),
    )
    check_cell(env, ut_check, "M-CROSS-BYPASS-NOEXTEND", hit_expectation(addr3, ppn3), rec)
    _cov_cross(
        env, bypass="bypass_over_table", gate="permitted",
        recheck="not_applicable",
    )
    _, rec = await query(env, addr3)
    check_cell(env, ut_check, "M-CROSS-BYPASS-NOEXTEND", hit_expectation(addr3, ppn3), rec)
    _cov_cross(
        env, bypass="bypass_over_table", gate="permitted",
        recheck="written_hit",
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-CROSS-GATE")
async def test_template_cross_refill_write_gating(uca_tlb_env, ut_check):
    """S-CROSS-GATE (CK-CROSS; M-CROSS-GATE-BLOCK).

    Legal stimulus: with a same-cycle query plus refill return, separately
    block ordinary table writes via getGpa, need_gpa, pending new allocation,
    sfence, root changed, and virtChanged.
    Independent expected: each gate prevents the table write so a later
    re-query misses that return (or keeps the old entry per the independent
    model), and the current-cycle result matches the model per OR-LOOKUP
    (component_spec.md).
    Completion: each write gate has at least one paired control comparison
    and a re-query confirming whether the write occurred.
    """
    env = uca_tlb_env
    asid = 0x12

    # ---- getGpa and delayed control gates under stage 0 ----
    delayed_gates = [
        ("sfence", {**_ZERO_SFENCE, "io_sfence_valid": 1,
                    "io_sfence_bits_rs1": 1, "io_sfence_bits_rs2": 1}, dict(_ZERO_SFENCE)),
        ("satp_changed", {"io_csr_satp_changed": 1}, {"io_csr_satp_changed": 0}),
        ("vsatp_changed", {"io_csr_vsatp_changed": 1}, {"io_csr_vsatp_changed": 0}),
        ("hgatp_changed", {"io_csr_hgatp_changed": 1}, {"io_csr_hgatp_changed": 0}),
        ("virtChanged", {"io_csr_priv_virtChanged": 1}, {"io_csr_priv_virtChanged": 0}),
    ]

    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn_g = 0x60 << 27
    addr_g = (vpn_g << 12) | 0x160
    ppn_g = 0x600000000
    _, rec = await query(
        env,
        addr_g,
        refill_payload=s1_payload(vpn_g, stage=0, ppn0=ppn_g, asid=asid, get_gpa=1),
    )
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_g, ppn_g), rec)
    _cov_cross(
        env, bypass="bypass_no_write_permit", gate="blocked_get_gpa",
        recheck="not_applicable",
    )
    _, rec = await query(env, addr_g)
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", miss_expectation(addr_g, stage=0), rec)
    _cov_cross(
        env, bypass="bypass_no_write_permit", gate="blocked_get_gpa",
        recheck="blocked_miss",
    )

    vpn_ctl = 0x61 << 27
    addr_ctl = (vpn_ctl << 12) | 0x164
    ppn_ctl = 0x610000000
    _, rec = await query(
        env,
        addr_ctl,
        refill_payload=s1_payload(vpn_ctl, stage=0, ppn0=ppn_ctl, asid=asid),
    )
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_ctl, ppn_ctl), rec)
    _, rec = await query(env, addr_ctl)
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_ctl, ppn_ctl), rec)
    _cov_cross(
        env, bypass="bypass_over_table", gate="permitted",
        recheck="written_hit",
    )

    for index, (label, gate_on, gate_off) in enumerate(delayed_gates):
        await env.reset(config=cfg_stage0(mode=9, asid=asid))
        vpn_b = (0x62 + index) << 27
        addr_b = (vpn_b << 12) | 0x168
        ppn_b = 0x620000000 + index
        _, rec = await _gate_query_refill(
            env,
            addr_b,
            s1_payload(vpn_b, stage=0, ppn0=ppn_b, asid=asid),
            gate_on,
            gate_off,
        )
        check_cell(
            env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_b, ppn_b), rec,
            label=f"bypass-{label}",
        )
        _, rec = await query(env, addr_b)
        check_cell(
            env, ut_check, "M-CROSS-GATE-BLOCK", miss_expectation(addr_b, stage=0), rec,
            label=f"blocked-{label}",
        )
        gate_name = {
            "sfence": "blocked_sfence",
            "satp_changed": "blocked_root_changed",
            "vsatp_changed": "blocked_root_changed",
            "hgatp_changed": "blocked_root_changed",
            "virtChanged": "blocked_virt_changed",
        }[label]
        _cov_cross(
            env, bypass="bypass_no_write_permit", gate=gate_name,
            recheck="blocked_miss",
        )

        vpn_c = (0x70 + index) << 27
        addr_c = (vpn_c << 12) | 0x16C
        ppn_c = 0x630000000 + index
        _, rec = await query(
            env,
            addr_c,
            refill_payload=s1_payload(vpn_c, stage=0, ppn0=ppn_c, asid=asid),
        )
        check_cell(
            env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_c, ppn_c), rec,
            label=f"control-bypass-{label}",
        )
        _, rec = await query(env, addr_c)
        check_cell(
            env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_c, ppn_c), rec,
            label=f"control-written-{label}",
        )
        _cov_cross(
            env, bypass="bypass_over_table", gate="permitted",
            recheck="written_hit",
        )

    # ---- need_gpa_wire (new allocation) and need_gpa (pending) ----
    vmid = 0x2A
    await env.reset(
        config=cfg_stage3(
            vsatp_asid=0x34, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    vpn_nctl = 0x78 << 27
    addr_nctl = (vpn_nctl << 12) | 0x170
    ppn_nctl = 0x640000000
    _, rec = await query(
        env,
        addr_nctl,
        refill_payload=s3_payload(
            vpn_nctl, s1_ppn0=0x101, s2_ppn0=ppn_nctl, asid=0x34, vmid=vmid
        ),
    )
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_nctl, ppn_nctl), rec)
    _, rec = await query(env, addr_nctl)
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_nctl, ppn_nctl), rec)

    vpn_gpf = 0x79 << 27
    addr_gpf = (vpn_gpf << 12) | 0x174
    await refill(
        env,
        s3_payload(
            vpn_gpf, s1_ppn0=0x102, s2_ppn0=0x650000000, asid=0x34, vmid=vmid, s2_gpf=1
        ),
    )
    _, rec = await query(env, addr_gpf)
    env.compare(
        miss_expectation(addr_gpf, stage=3, get_gpa=1),
        rec,
        label="gpf-trigger",
    )

    # Immediate next cycle: need_gpa_wire blocks the ordinary refill write.
    vpn_wire = 0x7A << 27
    addr_wire = (vpn_wire << 12) | 0x178
    ppn_wire = 0x660000000
    _, rec = await query(
        env,
        addr_wire,
        refill_payload=s3_payload(
            vpn_wire, s1_ppn0=0x103, s2_ppn0=ppn_wire, asid=0x34, vmid=vmid
        ),
    )
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_wire, ppn_wire), rec)
    _, rec = await query(env, addr_wire)
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", miss_expectation(addr_wire, stage=3), rec)
    _cov_cross(
        env, bypass="bypass_no_write_permit", gate="blocked_new_gpa",
        recheck="blocked_miss",
    )

    # Re-arm a pending GPA record without a simultaneous fast bypass so the
    # delayed bypass cleanup does not clear it.
    _, rec = await query(env, addr_gpf)
    env.compare(
        miss_expectation(addr_gpf, stage=3, get_gpa=1),
        rec,
        label="gpf-trigger-2",
    )
    vpn_other = 0x7C << 27
    await refill(
        env,
        s3_payload(
            vpn_other, s1_ppn0=0x105, s2_ppn0=0x680000000, asid=0x34, vmid=vmid
        ),
    )
    await idle(env)

    # Pending need_gpa remains set and blocks a later ordinary refill write.
    vpn_pend = 0x7B << 27
    addr_pend = (vpn_pend << 12) | 0x17C
    ppn_pend = 0x670000000
    _, rec = await query(
        env,
        addr_pend,
        refill_payload=s3_payload(
            vpn_pend, s1_ppn0=0x104, s2_ppn0=ppn_pend, asid=0x34, vmid=vmid
        ),
    )
    check_cell(env, ut_check, "M-CROSS-GATE-BLOCK", hit_expectation(addr_pend, ppn_pend), rec)
    _, rec = await query(env, addr_pend)
    check_cell(
        env, ut_check, "M-CROSS-GATE-BLOCK",
        {"io_requestor_0_resp_bits_miss": 1, "io_ptw_req_0_valid": 0}, rec,
    )
    _cov_cross(
        env, bypass="bypass_no_write_permit", gate="blocked_need_gpa",
        recheck="blocked_miss",
    )

    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-PERF-EVENT")
async def test_template_perf_event_delay_and_high_bits(uca_tlb_env, ut_check):
    """S-PERF-EVENT (CK-PERF; M-PERF-EV0, M-PERF-EV1, M-PERF-PULSE).

    Legal stimulus: after warmup with stable configuration, submit continuous
    queries, idle cycles, and flush while toggling walk and translation-enable
    conditions.
    Independent expected: io_perf_0_value delayed two cycles equals
    permission-check-cycle translation enable times raw query valid and is not
    filtered by flush; io_perf_1_value delayed two cycles equals that cycle's
    walk valid; both use only bit0 with high 5 bits always zero, per OR-WALK
    (component_spec.md).
    Completion: both channels cover 0/1/continuous pulses and query/flush
    combinations with at least one comparison each; cycles with insufficient
    history at start are excluded from comparison.
    """
    env = uca_tlb_env
    asid = 0x12
    await env.reset(config=cfg_stage0(mode=9, asid=asid))

    sequence = [
        (None, 0),       # 0
        (None, 0),       # 1
        (0x6000, 0),     # 2 cold query -> walk 1
        (0x7000, 0),     # 3 cold query -> walk 1 (continuous)
        (0x8000, 1),     # 4 flush query -> walk 0, raw req 1
        (None, 0),       # 5 idle
        (0x9000, 0),     # 6 cold query -> walk 1
        (0xA000, 1),     # 7 flush query -> walk 0
        (None, 0),       # 8 idle
        (None, 0),       # 9 idle
        (0xB000, 0),     # 10 cold query -> walk 1
        (None, 0),       # 11 idle
        (None, 0),       # 12 idle
        (None, 0),       # 13 idle
        (None, 0),       # 14 idle
    ]

    raw_req = []
    records = []
    for index, (vaddr, flush) in enumerate(sequence):
        updates = {
            "io_requestor_0_req_valid": 1 if vaddr is not None else 0,
            "io_flushPipe_0": flush,
            "io_ptw_resp_valid": 0,
        }
        if vaddr is not None:
            updates["io_requestor_0_req_bits_vaddr"] = vaddr
            updates["io_requestor_0_req_bits_fullva"] = vaddr
        rec = await env.cycle(updates=updates)
        raw_req.append(1 if vaddr is not None else 0)
        records.append(rec)
        if vaddr is not None:
            if flush:
                env.compare(
                    {"io_requestor_0_resp_bits_miss": 1, "io_ptw_req_0_valid": 0},
                    rec,
                    label=f"flush-query-{index}",
                )
            else:
                env.compare(
                    miss_expectation(vaddr, stage=0), rec,
                    label=f"cold-query-{index}",
                )

    for c in range(2, len(sequence)):
        exp0 = raw_req[c - 2]
        exp1 = records[c - 2].values["io_ptw_req_0_valid"] & 1
        act0 = records[c].values["io_perf_0_value"]
        act1 = records[c].values["io_perf_1_value"]
        ut_check("M-PERF-EV0", expected={"io_perf_0_value": exp0},
                 actual={"io_perf_0_value": act0})
        ut_check("M-PERF-EV1", expected={"io_perf_1_value": exp1},
                 actual={"io_perf_1_value": act1})
        ut_check(
            "M-PERF-PULSE",
            expected={"io_perf_0_value": exp0, "io_perf_1_value": exp1},
            actual={"io_perf_0_value": act0, "io_perf_1_value": act1},
        )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-KILL-FLUSH")
async def test_template_kill_flush_cancel_and_recovery(uca_tlb_env, ut_check):
    """S-KILL-FLUSH (CK-KILL; M-KILL-FLUSH-NEXT, M-KILL-FLUSH-OLD,
    M-KILL-FLUSH-WALK).

    Legal stimulus: assert io_flushPipe_0=1 in the same cycle as a missing
    query at cycle t, and separately apply flush after a walk has been issued.
    Independent expected: table lookup/precheck and old outputs at cycle t are
    not retroactively cancelled, but the t+1 walk valid is inactive; an
    already issued walk is not withdrawn and subsequent eligibility is cleared
    per the model, matching OR-CANCEL (component_spec.md).
    Completion: flush cancelling the next-cycle walk and not retroactively
    cancelling the cycle-t old output are each compared at least once.
    """
    env = uca_tlb_env
    asid = 0x12
    await env.reset(config=cfg_stage0(mode=9, asid=asid))

    # ---- Flush on a missing query cancels the walk but keeps public miss ----
    vpn_cold = 0x0A << 27
    addr_cold = (vpn_cold << 12) | 0x200
    _, rec = await query(env, addr_cold, flush=1)
    expected = {
        "io_requestor_0_resp_bits_miss": 1,
        "io_ptw_req_0_valid": 0,
    }
    check_cell(env, ut_check, "M-KILL-FLUSH-NEXT", expected, rec)
    check_cell(env, ut_check, "M-KILL-FLUSH-OLD", expected, rec)
    _cov_cancel(
        env, source="flush_miss", flush="next_walk_suppressed",
        reset="not_applicable",
    )
    _cov_cancel(
        env, source="flush_miss", flush="old_output_preserved",
        reset="not_applicable",
    )

    # ---- Precheck exception on a flush cycle is still reported ----
    bad_fullva = 0x0001_0000_0000_0000
    _, rec = await query(env, bad_fullva, flush=1)
    expected_pf = {
        "io_requestor_0_resp_bits_excp_0_pf_instr": 1,
        "io_requestor_0_resp_bits_miss": 0,
        "io_ptw_req_0_valid": 0,
    }
    check_cell(env, ut_check, "M-KILL-FLUSH-OLD", expected_pf, rec)

    # ---- Flush does not block same-cycle table read ----
    vpn_hit = 0x0B << 27
    addr_hit = (vpn_hit << 12) | 0x210
    ppn_hit = 0x123456789
    await refill(env, s1_payload(vpn_hit, stage=0, ppn0=ppn_hit, asid=asid))
    _, rec = await query(env, addr_hit, flush=1)
    expected_hit = hit_expectation(addr_hit, ppn_hit)
    check_cell(env, ut_check, "M-KILL-FLUSH-OLD", expected_hit, rec)
    _cov_cancel(
        env, source="flush_hit", flush="old_output_preserved",
        reset="not_applicable",
    )

    # ---- Issued walk is observed; next-cycle flush cancels new eligibility ----
    vpn_w = 0x0C << 27
    addr_w = (vpn_w << 12) | 0x220
    _, rec = await query(env, addr_w)
    check_cell(
        env, ut_check, "M-KILL-FLUSH-WALK",
        miss_expectation(addr_w, stage=0), rec,
    )
    _cov_cancel(
        env, source="flush_after_walk", flush="walk_not_retracted",
        reset="not_applicable",
    )
    _, rec = await query(env, addr_w, flush=1)
    check_cell(
        env, ut_check, "M-KILL-FLUSH-WALK",
        {"io_requestor_0_resp_bits_miss": 1, "io_ptw_req_0_valid": 0}, rec,
    )
    _cov_cancel(
        env, source="flush_after_walk", flush="next_walk_suppressed",
        reset="not_applicable",
    )
    _, rec = await query(env, addr_w)
    check_cell(
        env, ut_check, "M-KILL-FLUSH-WALK",
        miss_expectation(addr_w, stage=0), rec,
    )
    _cov_cancel(
        env, source="flush_recover", flush="not_applicable",
        reset="not_applicable",
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-KILL-RESET")
async def test_template_kill_async_reset_cancel_and_recover(uca_tlb_env, ut_check):
    """S-KILL-RESET (CK-KILL; M-KILL-RESET-NOWALK, M-KILL-RESET-BUS,
    M-KILL-RESET-RECOVER).

    Legal stimulus: assert active-high asynchronous reset during a request
    without injecting a valid return before or after reset, then release,
    warm up again, and submit a new cold-page query.
    Independent expected: after reset assertion walk is inactive and valid
    history plus walk eligibility are cleared; result bus/perf are not
    guaranteed to clear immediately; after recovery the new cold-page query
    re-issues a walk matching the independent prediction and no old request
    leaks, per OR-CANCEL (component_spec.md).
    Completion: reset cancellation, the non-guaranteed-zero warmup convention,
    and the post-recovery new request are each compared at least once.
    """
    env = uca_tlb_env
    asid = 0x12
    await env.reset(config=cfg_stage0(mode=9, asid=asid))

    # ---- Issue a cold walk, then assert async reset while it is in flight ----
    vpn_old = 0x0D << 27
    addr_old = (vpn_old << 12) | 0x240
    _, rec = await query(env, addr_old)
    env.compare(miss_expectation(addr_old, stage=0), rec, label="pre-reset-walk")

    rec_rst = await env.cycle(
        updates={
            "reset": 1,
            "io_requestor_0_req_valid": 0,
            "io_flushPipe_0": 0,
            "io_ptw_resp_valid": 0,
        }
    )
    check_cell(
        env, ut_check, "M-KILL-RESET-NOWALK",
        {"io_ptw_req_0_valid": 0}, rec_rst,
    )
    _cov_cancel(
        env, source="reset", flush="not_applicable", reset="walk_invalid",
    )

    # ---- Release reset and warm up: result/perf are compared after warmup ----
    for _ in range(3):
        await env.cycle(
            updates={
                "reset": 0,
                "io_requestor_0_req_valid": 0,
                "io_flushPipe_0": 0,
                "io_ptw_resp_valid": 0,
            }
        )

    vpn_new = 0x0E << 27
    addr_new = (vpn_new << 12) | 0x244
    _, rec = await query(env, addr_new)
    check_cell(
        env, ut_check, "M-KILL-RESET-BUS",
        {"io_perf_0_value": 0, "io_perf_1_value": 0}, rec,
    )
    _cov_cancel(
        env, source="reset_recover", flush="not_applicable",
        reset="bus_unwarmed_ignored",
    )
    check_cell(
        env, ut_check, "M-KILL-RESET-RECOVER",
        miss_expectation(addr_new, stage=0), rec,
    )
    _cov_cancel(
        env, source="reset_recover", flush="not_applicable",
        reset="recover_new_request",
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-PRE-MODE")
async def test_template_pre_mode_and_boundaries(uca_tlb_env, ut_check):
    """S-PRE-MODE (CK-PRE; M-PRE-NOTRANS, M-PRE-STAGE, M-PRE-TRANSEN,
    M-PRE-PF-SV39, M-PRE-PF-SV48, M-PRE-GPF-G, M-PRE-AF).

    Legal stimulus: after warmup switch between translation-disabled, main
    (Sv39/Sv48), VS, G-only and two-stage configurations and query across the
    sign/zero-extension boundaries at bits 38, 47 and 50.
    Independent expected: stage code 0/1/2/3, translation enable, PF/GPF/AF,
    bare paddr=vaddr[47:0], pbmt=0 and precheck GPA follow OR-PRE
    (component_spec.md#P-QUERY) on each t+1 response and walk.
    Completion: each mode and boundary side and each precheck exception class
    is compared at least once and all submitted queries are settled.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A

    # ---- M-PRE-NOTRANS: bare legal boundaries ----
    await env.reset(config=cfg_bare())
    for vaddr in (0x0000_1234_5678, 0x0000_FFFF_FFFF_FFFF):
        _, rec = await query(env, vaddr)
        check_cell(env, ut_check, "M-PRE-NOTRANS", bare_expectation(vaddr), rec)

    # ---- M-PRE-AF: bare bits 63:48 nonzero ----
    await env.reset(config=cfg_bare())
    vaddr_ok = 0x0000_8000_0000_0000
    _, rec = await query(env, vaddr_ok)
    check_cell(env, ut_check, "M-PRE-AF", bare_expectation(vaddr_ok), rec)
    vaddr_af = 0x0001_0000_0000_2000
    _, rec = await query(env, vaddr_af)
    check_cell(
        env, ut_check, "M-PRE-AF",
        _precheck_expectation(vaddr_af, vaddr_af, af=1, stage=0, walk_valid=0), rec,
    )

    # ---- M-PRE-STAGE: stage code and walk s2xlate per mode ----
    stage_cases = [
        (cfg_stage0(mode=8, asid=asid), 0),
        (cfg_stage1(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=8), 1),
        (cfg_stage2(hgatp_vmid=vmid, hgatp_mode=8), 2),
        (cfg_stage3(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=8, hgatp_mode=8), 3),
    ]
    for idx, (config, stage) in enumerate(stage_cases):
        await env.reset(config=config)
        vaddr = 0x2000 + idx * 0x1000
        _, rec = await query(env, vaddr)
        check_cell(
            env, ut_check, "M-PRE-STAGE",
            miss_expectation(vaddr, stage=stage), rec,
        )

    # ---- M-PRE-TRANSEN: imode and root-mode translation enable ----
    await env.reset(config=cfg_stage0(mode=8, asid=asid, imode=3))
    vaddr_t = 0x0000_0000_6000
    _, rec = await query(env, vaddr_t)
    check_cell(env, ut_check, "M-PRE-TRANSEN", bare_expectation(vaddr_t), rec)

    virt_zero = {
        "io_csr_priv_imode": 1,
        "io_csr_priv_virt": 1,
        "io_csr_satp_mode": 0,
        "io_csr_vsatp_mode": 0,
        "io_csr_hgatp_mode": 0,
    }
    await env.reset(config=virt_zero)
    vaddr_z = 0x0000_0000_7000
    _, rec = await query(env, vaddr_z)
    check_cell(env, ut_check, "M-PRE-TRANSEN", bare_expectation(vaddr_z), rec)

    await env.reset(config=cfg_stage0(mode=8, asid=asid))
    vaddr_on = 0x0000_0000_8000
    _, rec = await query(env, vaddr_on)
    check_cell(
        env, ut_check, "M-PRE-TRANSEN",
        miss_expectation(vaddr_on, stage=0), rec,
    )

    # ---- M-PRE-PF-SV39 ----
    await env.reset(config=cfg_stage0(mode=8, asid=asid))
    fullva_hi39 = (1 << 64) - (1 << 38)
    vaddr_hi39 = fullva_hi39 & ((1 << 50) - 1)
    _, rec = await query(env, vaddr_hi39, fullva=fullva_hi39)
    check_cell(
        env, ut_check, "M-PRE-PF-SV39",
        miss_expectation(vaddr_hi39, stage=0), rec,
    )
    vaddr_bad39 = 1 << 39
    _, rec = await query(env, vaddr_bad39)
    check_cell(
        env, ut_check, "M-PRE-PF-SV39",
        _precheck_expectation(vaddr_bad39, vaddr_bad39, pf=1, stage=0, walk_valid=1), rec,
    )

    # ---- M-PRE-PF-SV48 ----
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    fullva_hi48 = (1 << 64) - (1 << 47)
    vaddr_hi48 = fullva_hi48 & ((1 << 50) - 1)
    _, rec = await query(env, vaddr_hi48, fullva=fullva_hi48)
    check_cell(
        env, ut_check, "M-PRE-PF-SV48",
        miss_expectation(vaddr_hi48, stage=0), rec,
    )
    vaddr_bad48 = 1 << 48
    _, rec = await query(env, vaddr_bad48)
    check_cell(
        env, ut_check, "M-PRE-PF-SV48",
        _precheck_expectation(vaddr_bad48, vaddr_bad48, pf=1, stage=0, walk_valid=1), rec,
    )

    # ---- M-PRE-GPF-G ----
    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=8))
    vaddr_g_ok = 0x0000_0000_9000
    _, rec = await query(env, vaddr_g_ok)
    check_cell(
        env, ut_check, "M-PRE-GPF-G",
        miss_expectation(vaddr_g_ok, stage=2), rec,
    )
    vaddr_g_bad = 1 << 41
    _, rec = await query(env, vaddr_g_bad)
    check_cell(
        env, ut_check, "M-PRE-GPF-G",
        _precheck_expectation(vaddr_g_bad, vaddr_g_bad, gpf=1, stage=2, walk_valid=1), rec,
    )

    await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=9))
    vaddr_g_ok9 = 1 << 41
    _, rec = await query(env, vaddr_g_ok9)
    check_cell(
        env, ut_check, "M-PRE-GPF-G",
        miss_expectation(vaddr_g_ok9, stage=2), rec,
    )
    vaddr_g_bad9 = 0x2000
    fullva_g_bad9 = (1 << 50) | 0x2000
    _, rec = await query(env, vaddr_g_bad9, fullva=fullva_g_bad9)
    check_cell(
        env, ut_check, "M-PRE-GPF-G",
        _precheck_expectation(vaddr_g_bad9, fullva_g_bad9, gpf=1, stage=2, walk_valid=1), rec,
    )

    # ---- VS-only (stage 1) sign-extension PF for Sv39 and Sv48 ----
    await env.reset(config=cfg_stage1(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=8))
    vaddr_vs39 = 1 << 39
    _, rec = await query(env, vaddr_vs39)
    check_cell(
        env, ut_check, "M-PRE-PF-SV39",
        _precheck_expectation(vaddr_vs39, vaddr_vs39, pf=1, stage=1, walk_valid=1), rec,
    )
    await env.reset(config=cfg_stage1(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9))
    vaddr_vs48 = 1 << 48
    _, rec = await query(env, vaddr_vs48)
    check_cell(
        env, ut_check, "M-PRE-PF-SV48",
        _precheck_expectation(vaddr_vs48, vaddr_vs48, pf=1, stage=1, walk_valid=1), rec,
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True
