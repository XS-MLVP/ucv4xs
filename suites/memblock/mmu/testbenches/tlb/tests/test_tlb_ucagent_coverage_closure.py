"""Directed coverage-closure tests for line/branch/toggle gaps.

The stimulus remains within the confirmed TLB contract
(``TLB/component_spec.md`` P-QUERY/P-LOOKUP).  Each query response is compared
on its t+1 snapshot against expectations computed from the independent
reference helpers in ``env/tlb_ref.py``; expectations never read DUT output or
internal state.
"""

import pytest

from suites.memblock.mmu.testbenches.tlb.env.ucagent.tlb_ref import (
    MASK38,
    apply_config,
    bare_expectation,
    cfg_bare,
    cfg_stage0,
    cfg_stage1,
    cfg_stage3,
    hit_expectation,
    hit_expectation_paddr,
    idle,
    miss_expectation,
    paddr_level,
    query,
    refill,
    s1_payload,
    s3_payload,
)

_MASK35 = (1 << 35) - 1
_MASK50 = (1 << 50) - 1
_MASK64 = (1 << 64) - 1


def _canonical_sv48(vpn, offset):
    vaddr = ((vpn << 12) | offset) & _MASK50
    sign = (vaddr >> 47) & 1
    expected_high = _MASK64 if sign else 0
    fullva = (vaddr & _MASK50) | (expected_high & ~_MASK50)
    return vaddr, fullva


def _complement_sv48_vaddr(vaddr):
    low48 = (~vaddr) & ((1 << 48) - 1)
    return ((3 << 48) | low48) & _MASK50


def _stage0_payload(vpn, *, round_id):
    if round_id == "A":
        payload = s1_payload(
            vpn,
            stage=0,
            ppn0=0xFFFFFFFFF,
            level=0,
            asid=0xFFFF,
            vmid=0x3FFF,
            pbmt=3,
            valididx=0xFF,
            pteidx=0xFF,
            perms={"r": 1, "x": 1, "a": 1, "w": 1, "d": 1, "u": 0, "g": 1},
            s1_pf=0,
            s1_af=0,
            from_hw_prefetch=0,
            s2_pbmt=3,
            s2_ppn=0x3FFFFFFFFF,
            s2_level=3,
            s2_gpf=1,
            s2_gaf=1,
        )
        for index in range(8):
            payload[f"io_ptw_resp_bits_s1_ppn_low_{index}"] = 7
        payload["io_ptw_resp_bits_s2_entry_tag"] = 0x3FFFFFFFFF
        payload["io_ptw_resp_bits_s2_entry_n"] = 1
        payload["io_ptw_resp_bits_s2_entry_perm_r"] = 1
        payload["io_ptw_resp_bits_s2_entry_perm_x"] = 1
        payload["io_ptw_resp_bits_s2_entry_perm_a"] = 1
        payload["io_ptw_resp_bits_s2_entry_perm_w"] = 1
        payload["io_ptw_resp_bits_s2_entry_perm_d"] = 1
        return payload
    if round_id == "B":
        payload = s1_payload(
            vpn,
            stage=0,
            ppn0=0,
            level=0,
            asid=0,
            vmid=0,
            pbmt=0,
            s1_v=0,
            valididx=0x00,
            pteidx=0x00,
            perms={"r": 0, "x": 0, "a": 0, "w": 0, "d": 0, "u": 1, "g": 0},
            s1_pf=1,
            s1_af=1,
            from_hw_prefetch=1,
            s2_pbmt=0,
            s2_ppn=0,
            s2_level=0,
            s2_gpf=0,
            s2_gaf=0,
        )
        payload["io_ptw_resp_bits_s2_entry_tag"] = 0
        payload["io_ptw_resp_bits_s2_entry_n"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_r"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_x"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_a"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_w"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_d"] = 0
        return payload
    if round_id == "L":
        payload = s1_payload(
            vpn,
            stage=0,
            ppn0=0xFFFFFFFFF,
            level=3,
            asid=0xFFFF,
            vmid=0x3FFF,
            pbmt=3,
            n=True,
            valididx=0xFF,
            pteidx=0xFF,
            perms={"r": 1, "x": 1, "a": 1, "w": 1, "d": 1, "u": 0, "g": 1},
            s1_pf=0,
            s1_af=0,
            from_hw_prefetch=0,
            s2_pbmt=0,
            s2_ppn=0,
            s2_level=0,
            s2_gpf=0,
            s2_gaf=0,
        )
        for index in range(8):
            payload[f"io_ptw_resp_bits_s1_ppn_low_{index}"] = 7
        payload["io_ptw_resp_bits_s2_entry_tag"] = 0
        payload["io_ptw_resp_bits_s2_entry_n"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_r"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_x"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_a"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_w"] = 0
        payload["io_ptw_resp_bits_s2_entry_perm_d"] = 0
        return payload
    raise ValueError(round_id)


def _round_page_vpn(index):
    group = index & 0x3F
    vpn = (group << 27) & ((1 << 35) - 1)
    vpn |= (group & 0x3F) << 21
    vpn &= (1 << 35) - 1
    return vpn


@pytest.mark.scenario("S-MAP-HIT")
async def test_coverage_closure_refill_way_and_data_toggle(uca_tlb_env):
    """Coverage closure for the 48-way table write/read datapath.

    Five legal refill rounds write all 48 ways with complementary payloads
    (all-ones hit, all-zeros miss/fake, all-ones hit, level-3/N hit,
    all-ones hit).  Each immediately following query compares its t+1 result
    against the independent OR-LOOKUP expectation for that round; finish()
    confirms every accepted query is settled.
    """
    env = uca_tlb_env
    await env.reset(config=cfg_stage0(mode=9, asid=0))
    rounds = ("A", "B", "A", "L", "A")
    for round_id in rounds:
        for index in range(64):
            vpn1 = _round_page_vpn(index)
            vaddr1, fullva1 = _canonical_sv48(vpn1, 0xFFF)
            if round_id == "B":
                vaddr_q = _complement_sv48_vaddr(vaddr1)
                fullva_q = vaddr_q | (_MASK64 & ~_MASK50)
                vpn_q = (vaddr_q >> 12) & MASK38
            else:
                vaddr_q = vaddr1
                fullva_q = fullva1
                vpn_q = vpn1
            payload = _stage0_payload(vpn_q, round_id=round_id)
            await refill(env, payload)
            _, record = await query(env, vaddr_q, fullva=fullva_q)
            if round_id in ("A", "L"):
                if round_id == "A":
                    expected = hit_expectation(vaddr_q, 0xFFFFFFFFF, pbmt=3)
                else:
                    expected = hit_expectation_paddr(
                        paddr_level(vaddr_q, 0xFFFFFFFFF, 3), pbmt=3
                    )
                env.compare(expected, record, label=f"closure-{round_id}-{index}")
            else:
                env.compare(
                    miss_expectation(vaddr_q, stage=0),
                    record,
                    label=f"closure-B-{index}",
                )
    await env.reset(config=cfg_stage0(mode=9, asid=0))
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


_TOGGLE_FIELDS = {
    "io_csr_satp_asid": 0xFFFF,
    "io_csr_vsatp_asid": 0xFFFF,
    "io_csr_hgatp_vmid": 0x3FFF,
    "io_csr_satp_changed": 1,
    "io_csr_vsatp_changed": 1,
    "io_csr_hgatp_changed": 1,
    "io_csr_mbmc_BME": 1,
    "io_csr_mbmc_CMODE": 1,
    "io_csr_priv_mxr": 1,
    "io_csr_priv_sum": 1,
    "io_csr_priv_vmxr": 1,
    "io_csr_priv_vsum": 1,
    "io_csr_priv_virt": 1,
    "io_csr_priv_virtChanged": 1,
    "io_csr_priv_fenceVirt": 1,
    "io_csr_priv_spvp": 1,
    "io_csr_priv_dmode": 3,
    "io_csr_pfRefresh_enable": 1,
    "io_csr_pmm_mseccfg": 3,
    "io_csr_pmm_menvcfg": 3,
    "io_csr_pmm_henvcfg": 3,
    "io_csr_pmm_hstatus": 3,
    "io_csr_pmm_senvcfg": 3,
}


async def _pulse_fence(env, **fields):
    on = {
        "io_sfence_valid": 1,
        "io_sfence_bits_rs1": 0,
        "io_sfence_bits_rs2": 0,
        "io_sfence_bits_addr": 0,
        "io_sfence_bits_id": 0,
        "io_sfence_bits_hv": 0,
        "io_sfence_bits_hg": 0,
    }
    on.update(fields)
    await env.cycle(
        updates={
            **on,
            "io_requestor_0_req_valid": 0,
            "io_flushPipe_0": 0,
            "io_ptw_resp_valid": 0,
        }
    )
    off = dict(on)
    off["io_sfence_valid"] = 0
    for _ in range(3):
        await env.cycle(
            updates={
                **off,
                "io_requestor_0_req_valid": 0,
                "io_flushPipe_0": 0,
                "io_ptw_resp_valid": 0,
            }
        )


@pytest.mark.scenario("S-PRE-MODE")
async def test_coverage_closure_config_fence_address_sweep(uca_tlb_env):
    """Toggle control/address inputs while independent bare expectations hold.

    Translation modes remain bare/zero (no undefined OPEN-LEGAL encoding is
    driven).  Each config change is allowed to pass the two-stage delay before
    the t+1 bare response is compared; fences are pulsed with complementary
    address/id/flag values and followed by the same bare comparison.
    """
    env = uca_tlb_env
    base_cfg = cfg_bare()
    await env.reset(config=base_cfg)

    address_cases = (
        0x0000_0000_0000_0000,
        0x0000_0000_0000_0FFF,
        0x0000_AAAA_AAAA_AAAA,
        0x0000_5555_5555_5555,
        0x0000_FFFF_FFFF_FFFF,
        0x0000_0000_0000_0000,
    )
    for vaddr in address_cases:
        _, rec = await query(env, vaddr)
        env.compare(bare_expectation(vaddr), rec, label="closure-bare-addr")

    af_cases = (
        (0x0001_0000_0000_2000, 0x0001_0000_0000_2000),
        (0x0002_0000_0000_2000, 0x0002_0000_0000_2000),
        (0x0000_0000_0000_2000, (1 << 50) | 0x2000),
        (0x0000_0000_0000_2000, 0xFFFF_C000_0000_2000),
        (0x0000_0000_0000_2000, 0x0000_0000_0000_2000),
    )
    for vaddr, fullva in af_cases:
        vaddr = vaddr & _MASK50
        if (fullva & _MASK50) != vaddr:
            fullva = (fullva & ~_MASK50) | vaddr
        _, rec = await query(env, vaddr, fullva=fullva)
        if (fullva >> 48) != 0:
            expected = {
                "io_requestor_0_resp_bits_excp_0_af_instr": 1,
                "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
                "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
                "io_requestor_0_resp_bits_miss": 0,
                "io_requestor_0_resp_bits_isForVSnonLeafPTE": 0,
                "io_requestor_0_resp_bits_gpaddr_0": fullva & ((1 << 51) - 1),
                "io_ptw_req_0_valid": 0,
                "io_ptw_req_0_bits_vpn": (vaddr >> 12) & MASK38,
                "io_ptw_req_0_bits_s2xlate": 0,
                "io_ptw_req_0_bits_getGpa": 0,
            }
            env.compare(expected, rec, label="closure-af-addr")
        else:
            env.compare(bare_expectation(vaddr), rec, label="closure-bare-addr2")

    vaddr = 0x0000_1234_5678
    for setting in ("ones", "zeros"):
        updates = (
            dict(_TOGGLE_FIELDS)
            if setting == "ones"
            else {name: 0 for name in _TOGGLE_FIELDS}
        )
        await env.cycle(updates={"io_requestor_0_req_valid": 0, "io_flushPipe_0": 0, "io_ptw_resp_valid": 0})
        await env.cycle(
            updates={
                **updates,
                "io_requestor_0_req_valid": 0,
                "io_flushPipe_0": 0,
                "io_ptw_resp_valid": 0,
            }
        )
        await idle(env)
        await idle(env)
        _, rec = await query(env, vaddr)
        env.compare(bare_expectation(vaddr), rec, label=f"closure-config-{setting}")

    for imode in (0, 3, 1, 2, 0):
        if imode == 2:
            continue
        await env.cycle(
            updates={
                "io_csr_priv_imode": imode,
                "io_requestor_0_req_valid": 0,
                "io_flushPipe_0": 0,
                "io_ptw_resp_valid": 0,
            }
        )
        await idle(env)
        await idle(env)
        _, rec = await query(env, vaddr)
        env.compare(bare_expectation(vaddr), rec, label=f"closure-imode-{imode}")

    fence_sets = (
        {"io_sfence_bits_addr": _MASK50, "io_sfence_bits_id": 0xFFFF,
         "io_sfence_bits_rs1": 1, "io_sfence_bits_rs2": 1,
         "io_sfence_bits_hv": 1, "io_sfence_bits_hg": 1},
        {"io_sfence_bits_addr": 0, "io_sfence_bits_id": 0,
         "io_sfence_bits_rs1": 0, "io_sfence_bits_rs2": 0,
         "io_sfence_bits_hv": 0, "io_sfence_bits_hg": 0},
        {"io_sfence_bits_addr": 0x2AAA_AAAA_AAAA, "io_sfence_bits_id": 0xAAAA,
         "io_sfence_bits_rs1": 1, "io_sfence_bits_rs2": 0,
         "io_sfence_bits_hv": 0, "io_sfence_bits_hg": 1},
    )
    for fields in fence_sets:
        await _pulse_fence(env, **fields)
        _, rec = await query(env, vaddr, flush=1)
        env.compare(bare_expectation(vaddr), rec, label="closure-fence")
        _, rec = await query(env, vaddr)
        env.compare(bare_expectation(vaddr), rec, label="closure-fence-recover")
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-MULTIHIT")
async def test_coverage_closure_multihit_mask_all_ways(uca_tlb_env):
    """Duplicate mapping in all 48 ways exercises multi-hit mask vectors.

    After 64 legal writes the deterministic victim walk has written every way
    with the same stage-0 mapping.  Querying that page must report miss/walk
    (multi-hit is rejected per OR-LOOKUP), and after the conflict cleanup
    settles the same page must still miss; every response is compared on its
    t+1 snapshot.
    """
    env = uca_tlb_env
    asid = 0x12
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    vpn = (0x10 << 27) | 0x1555
    vaddr, fullva = _canonical_sv48(vpn, 0x120)
    payload = s1_payload(vpn, stage=0, ppn0=0x123456789, asid=asid)
    for _ in range(320):
        await refill(env, payload)
    for index in range(3):
        _, rec = await query(env, vaddr, fullva=fullva)
        env.compare(
            miss_expectation(vaddr, stage=0), rec,
            label=f"closure-multihit-{index}",
        )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-PREFETCH")
async def test_coverage_closure_prefetch_pf_flush_all_ways(uca_tlb_env):
    """Prefetch-PF entries in all ways exercise redirect/clear masks.

    With pfRefresh_enable=1 a flush cycle asserts the prefetch-PF clear mask
    for every entry, clearing valid bits; the follow-up query must miss with
    no PF (the prefetch PF entry was cleared, not rejected), per component_spec
    P-LOOKUP.  The t+1 response is compared after finish settles the query.
    """
    env = uca_tlb_env
    asid = 0x12
    await env.reset(
        config=cfg_stage0(mode=9, asid=asid, io_csr_pfRefresh_enable=1)
    )
    vpn = (0x11 << 27) | 0x2AAA
    vaddr, fullva = _canonical_sv48(vpn, 0x404)
    payload = s1_payload(
        vpn,
        stage=0,
        ppn0=0x222222222,
        asid=asid,
        s1_pf=1,
        from_hw_prefetch=1,
    )
    for _ in range(64):
        await refill(env, payload)
    await env.cycle(
        updates={
            "io_flushPipe_0": 1,
            "io_requestor_0_req_valid": 0,
            "io_ptw_resp_valid": 0,
        }
    )
    await idle(env)
    _, rec = await query(env, vaddr, fullva=fullva)
    expected = miss_expectation(vaddr, stage=0)
    expected["io_requestor_0_resp_bits_excp_0_pf_instr"] = 0
    env.compare(expected, rec, label="closure-prefetch-pf-flush-allways")
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MAP-HIT")
async def test_coverage_closure_stage3_stage0_all_ways(uca_tlb_env):
    """Stage-3 then stage-0 writes toggle every entry's s2xlate field.

    Each refill is followed by an independent OR-LOOKUP comparison: stage 3
    checks paddr from the G-stage PPN and first-stage PBMT priority, stage 0
    checks paddr/PBMT from the S1 entry.  A final stage-1 refresh with level 3
    then level 0 toggles the input-level selection wires.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A
    await env.reset(
        config=cfg_stage3(
            vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )
    )
    s1_ppn = 0x1234567
    s2_ppn = 0x7654321
    for index in range(64):
        vpn1 = _round_page_vpn(index)
        vaddr, fullva = _canonical_sv48(vpn1, 0xFFF)
        payload = s3_payload(
            vpn1,
            s1_ppn0=s1_ppn,
            s2_ppn0=s2_ppn,
            asid=asid,
            vmid=vmid,
            s1_pbmt=1,
            s2_pbmt=2,
        )
        await refill(env, payload)
        _, rec = await query(env, vaddr, fullva=fullva)
        env.compare(
            hit_expectation(vaddr, s2_ppn, pbmt=1), rec,
            label=f"closure-stage3-{index}",
        )
    await apply_config(env, cfg_stage0(mode=9, asid=asid), settle_cycles=3)
    for index in range(64):
        vpn1 = _round_page_vpn(index)
        vaddr, fullva = _canonical_sv48(vpn1, 0xFFF)
        payload = _stage0_payload(vpn1, round_id="A")
        await refill(env, payload)
        _, rec = await query(env, vaddr, fullva=fullva)
        env.compare(
            hit_expectation(vaddr, 0xFFFFFFFFF, pbmt=3), rec,
            label=f"closure-stage0-after-s3-{index}",
        )
    await apply_config(
        env,
        cfg_stage1(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9),
        settle_cycles=3,
    )
    vpn_r = _round_page_vpn(0)
    await refill(
        env, s1_payload(vpn_r, stage=1, level=3, ppn0=0x123, asid=asid, vmid=vmid)
    )
    await refill(
        env, s1_payload(vpn_r, stage=1, level=0, ppn0=0x123, asid=asid, vmid=vmid)
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.scenario("S-MISS-WAIT")
async def test_coverage_closure_gpa_record_and_saturation(uca_tlb_env):
    """Toggle GPA record fields and the 9-bit saturating wait counter.

    A stage-3 GPF hit arms the GPA record; matched getGpa returns save high
    then low PPN values (independent expected gpaddr from OR-WALK), then a
    long sequence of legal getGpa returns drives the 9-bit counter to all ones
    and clears the record; a repeated query must issue a fresh walk with
    getGpa=1.  Every query is compared on its t+1 snapshot and finish settles.
    """
    env = uca_tlb_env
    asid = 0x12
    vmid = 0x2A

    def _stage3_config():
        return cfg_stage3(
            vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=9, hgatp_mode=9
        )

    vpn = (1 << 38) - 1
    vaddr, _ = _canonical_sv48(vpn, 0xFFF)
    fullva = _MASK64

    async def _arm_gpf():
        await refill(
            env,
            s3_payload(
                vpn,
                s1_ppn0=0x100,
                s2_ppn0=0x333333333,
                asid=asid,
                vmid=vmid,
                s2_gpf=1,
            ),
        )
        _, rec = await query(env, vaddr, fullva=fullva)
        env.compare(
            miss_expectation(vaddr, stage=3, get_gpa=1), rec,
            label="closure-gpa-trigger",
        )
        await idle(env)

    # First: high PPN save then low PPN save to toggle resp_gpa_gvpn bits.
    await env.reset(config=_stage3_config())
    await _arm_gpf()
    high_ret = s3_payload(
        vpn, s1_ppn0=0xFFFFFFFFF, s2_ppn0=0x200, asid=asid, vmid=vmid
    )
    high_ret["io_ptw_resp_bits_getGpa"] = 1
    high_ret["io_ptw_resp_bits_s1_entry_ppn"] = (1 << 41) - 1
    await refill(env, high_ret)
    _, rec = await query(env, vaddr, fullva=fullva)
    env.compare(
        {
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
            "io_requestor_0_resp_bits_gpaddr_0": (1 << 56) - 1,
        },
        rec,
        label="closure-gpa-high",
    )

    await env.reset(config=_stage3_config())
    await _arm_gpf()
    low_ret = s3_payload(
        vpn, s1_ppn0=0, s2_ppn0=0x200, asid=asid, vmid=vmid
    )
    low_ret["io_ptw_resp_bits_getGpa"] = 1
    low_ret["io_ptw_resp_bits_s1_entry_ppn"] = 0
    await refill(env, low_ret)
    _, rec = await query(env, vaddr, fullva=fullva)
    env.compare(
        {
            "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
            "io_requestor_0_resp_bits_miss": 0,
            "io_ptw_req_0_valid": 0,
            "io_requestor_0_resp_bits_gpaddr_0": 0xFFF,
        },
        rec,
        label="closure-gpa-low",
    )

    # Second: level-3 return toggles resp_s1_level bits; reset clears it.
    await env.reset(config=_stage3_config())
    await _arm_gpf()
    lvl3_ret = s3_payload(
        vpn, s1_ppn0=0x100, s2_ppn0=0x200, asid=asid, vmid=vmid
    )
    lvl3_ret["io_ptw_resp_bits_getGpa"] = 1
    lvl3_ret["io_ptw_resp_bits_s1_entry_level"] = 3
    lvl3_ret["io_ptw_resp_bits_s2_entry_level"] = 3
    await refill(env, lvl3_ret)
    await env.reset(config=_stage3_config())

    # Third: saturate the 9-bit wait counter with legal getGpa returns.
    await _arm_gpf()
    vpn_mismatch = 0x40 << 27
    loop_payload = s3_payload(
        vpn_mismatch,
        s1_ppn0=0x123,
        s2_ppn0=0x456,
        asid=asid,
        vmid=vmid,
    )
    loop_payload["io_ptw_resp_bits_getGpa"] = 1
    for _ in range(512):
        await env.cycle(
            updates={
                **loop_payload,
                "io_requestor_0_req_valid": 0,
                "io_flushPipe_0": 0,
            }
        )
    _, rec = await query(env, vaddr, fullva=fullva)
    env.compare(
        miss_expectation(vaddr, stage=3, get_gpa=1), rec,
        label="closure-gpa-sat-reissue",
    )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True
