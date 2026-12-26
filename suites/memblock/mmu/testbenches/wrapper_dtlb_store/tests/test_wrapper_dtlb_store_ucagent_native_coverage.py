"""Native write-datapath coverage sweep for TlbStorageWrapper_2.

The confirmed contract has 48 fully associative ways selected internally by the
replacement state.  Writing spaced leaf/superpage entries from reset traverses
the lower and upper replacement subtrees in turn, so at least 64 spaced writes
reach every one of the 48 way write blocks.  Alternating all-ones and all-zero
write payloads toggles the stored entry bits in both directions.

Phase A/B/C use only confirmed-domain inputs and an independent oracle check.
Phase D/E/F/H/I add trial stimulus outside the currently confirmed semantic
domain (open S2/prefetch/CSR/sfence-address values and read-port combinations)
solely to exercise native line/branch/toggle points.  Those cycles deliberately
do not update the confirmed oracle and are not counted as passed semantic
checks; the corresponding functional scenarios stay deferred/gap in the
verification spec.  The final reset leaves a clean oracle for the checked
sentinel and lane-1 virtual reads.
"""

from suites.memblock.mmu.testbenches.wrapper_dtlb_store.env.ucagent import (
    make_read_payload,
    make_sfence_payload,
    make_write_payload,
)


def _all_ones_entry():
    return {
        "tag": 0x7FFFFFFFF,
        "asid": 0xFFFF,
        "vmid": 0x3FFF,
        "n": 0,
        "pbmt": 3,
        "level": 3,
        "v": 1,
        "ppn": 0x1FFFFFFFFFF,
        "ppn_low": {idx: 7 for idx in range(8)},
        "valididx": 0xFF,
        "pteidx": 0xFF,
        "pf": 0,
        "af": 1,
        "perm_d": 1,
        "perm_a": 1,
        "perm_g": 1,
        "perm_u": 1,
        "perm_x": 1,
        "perm_w": 1,
        "perm_r": 1,
    }


def _all_ones_s2():
    return {
        "tag": 0x3FFFFFFFFF,
        "vmid": 0x3FFF,
        "n": 1,
        "pbmt": 3,
        "ppn": 0x3FFFFFFFFF,
        "level": 3,
        "gpf": 1,
        "gaf": 1,
        "perm_d": 1,
        "perm_a": 1,
        "perm_x": 1,
        "perm_w": 1,
        "perm_r": 1,
    }


def _all_zero_entry():
    return {
        "tag": 0,
        "asid": 0,
        "vmid": 0,
        "n": 0,
        "pbmt": 0,
        "level": 0,
        "v": 0,
        "ppn": 0,
        "ppn_low": {idx: 0 for idx in range(8)},
        "valididx": 0,
        "pteidx": 0,
        "pf": 0,
        "af": 0,
        "perm_d": 0,
        "perm_a": 0,
        "perm_g": 0,
        "perm_u": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 0,
    }


async def _sweep(env, write_payload, count=68):
    for _ in range(count):
        await env.stimulus_cycle(write=write_payload)
        await env.idle(1)


async def test_write_datapath_way_sweep(uca_wrapper_dtlb_store_env):
    """Reach all 48 way write blocks, toggle datapath bits, and check sentinels.

    Stimulus: spaced writes from reset sweep every lower/upper replacement leaf
    with confirmed all-ones superpage and N=1 payloads, raw all-ones S2/prefetch
    payloads, and an all-zero clearing sweep.  One-off trial reads/sfence/CSR
    cycles exercise the remaining port bits and open-mode branches.  Expected:
    confirmed oracle checks only the post-reset sentinel leaf (hit and PPN) and
    the lane-0/lane-1 virtual-mode queries; trial-stimulus cycles assert no
    semantic result.  Completion: sentinel checks pass, all requests are
    accounted for, and outstanding == 0.
    """
    # A: confirmed all-ones level-3 superpage sweep (all 48 ways).  The
    # follow-up raw all-ones query matches all 48 ways at once (multi-hit trial
    # stimulus, open semantics) to toggle per-way hit vectors and multiHit
    # paths; the vpn=0 query returns them to zero.
    env = uca_wrapper_dtlb_store_env
    await _sweep(env, make_write_payload(s1=_all_ones_entry()))
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0x3FFFFFFFFF),
        read1=make_read_payload(vpn=0x3FFFFFFFFF),
    )
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0), read1=make_read_payload(vpn=0)
    )

    # B: reset, single all-ones superpage, raw hit/miss pair to drive response
    # fields through both transitions.
    await env.reset()
    await env.stimulus_cycle(write=make_write_payload(s1=_all_ones_entry()))
    await env.idle(1)
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0x3FFFFFFFFF),
        read1=make_read_payload(vpn=0x3FFFFFFFFF),
    )
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0), read1=make_read_payload(vpn=0)
    )

    # C: confirmed all-ones N=1 aligned level-0 sweep (all 48 ways).
    await env.reset()
    n1 = _all_ones_entry()
    n1["level"] = 0
    n1["n"] = 1
    await _sweep(env, make_write_payload(s1=n1))

    # D: raw S2/prefetch all-ones sweep with s2xlate=3 (all 48 ways).
    raw_s1 = _all_ones_entry()
    raw_s1["pf"] = 1
    await env.reset()
    for _ in range(68):
        await env.stimulus_cycle(
            write=make_write_payload(
                s1=raw_s1,
                s2=_all_ones_s2(),
                s2xlate=3,
                from_hw_prefetch=1,
                pf_clear=1,
            )
        )
        await env.idle(1)
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0x3FFFFFFFFF, s2xlate=3),
        read1=make_read_payload(vpn=0x3FFFFFFFFF, s2xlate=3),
        write=make_write_payload(valid=0, pf_clear=1),
        csr={"pfRefresh_enable": 1},
    )
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0), read1=make_read_payload(vpn=0)
    )

    # E: reset, single all-ones S2 entry (s2xlate=2), raw hit/miss pair to
    # exercise guest-permission, g_pbmt and s2xlate response fields.
    await env.reset()
    await env.stimulus_cycle(
        write=make_write_payload(
            s1=raw_s1,
            s2=_all_ones_s2(),
            s2xlate=2,
            from_hw_prefetch=0,
            pf_clear=0,
        )
    )
    await env.idle(1)
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0x3FFFFFFFFF, s2xlate=2),
        read1=make_read_payload(vpn=0x3FFFFFFFFF, s2xlate=2),
    )
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0), read1=make_read_payload(vpn=0)
    )

    # F: s2xlate=3 without exceptions/pf/af hits the inner_level else branch.
    await env.reset()
    no_exc = _all_ones_entry()
    no_exc["pf"] = 0
    no_exc["af"] = 0
    no_exc_s2 = _all_ones_s2()
    no_exc_s2["gpf"] = 0
    no_exc_s2["gaf"] = 0
    for _ in range(4):
        await env.stimulus_cycle(
            write=make_write_payload(
                s1=no_exc, s2=no_exc_s2, s2xlate=3, from_hw_prefetch=0
            )
        )
        await env.idle(1)

    # G: confirmed all-zero clearing sweep (all 48 ways, both toggle directions).
    await env.reset()
    await _sweep(env, make_write_payload(s1=_all_zero_entry()))

    # H: raw prefetch/S2 read requests on both lanes to cover prefetch branches
    # and full vpn/s2xlate input bit transitions.
    await env.reset()
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0x3FFFFFFFFF, s2xlate=3, from_hw_prefetch=1),
        read1=make_read_payload(vpn=0x3FFFFFFFFF, s2xlate=3, from_hw_prefetch=1),
    )
    await env.stimulus_cycle(
        read0=make_read_payload(vpn=0, s2xlate=0, from_hw_prefetch=0),
        read1=make_read_payload(vpn=0, s2xlate=0, from_hw_prefetch=0),
    )

    # I: raw inactive sfence and CSR port-bit activity (no transaction valid).
    await env.stimulus_cycle(
        sfence=make_sfence_payload(
            valid=0,
            rs1=1,
            rs2=1,
            addr=(1 << 50) - 1,
            id=0xFFFF,
            hv=1,
            hg=1,
        )
    )
    await env.idle(1)
    await env.stimulus_cycle(write=make_write_payload(valid=0, pf_clear=1))
    await env.idle(1)
    await env.stimulus_cycle(
        sfence=make_sfence_payload(valid=1, rs1=1, rs2=1, hv=0, hg=0)
    )
    await env.stimulus_cycle(
        sfence=make_sfence_payload(valid=1, rs1=1, rs2=1, hv=1, hg=0)
    )
    await env.stimulus_cycle(
        sfence=make_sfence_payload(valid=1, rs1=1, rs2=1, hv=0, hg=1)
    )
    await env.idle(1)
    await env.stimulus_cycle(
        csr={
            "satp_asid": 0xFFFF,
            "vsatp_asid": 0xFFFF,
            "hgatp_vmid": 0xFFFF,
            "mbmc_BME": 1,
            "mbmc_CMODE": 1,
            "priv_fenceVirt": 1,
            "pfRefresh_enable": 1,
        }
    )
    await env.idle(1)

    # J: clean oracle state for checked sentinel and lane-1 virtual reads.
    await env.reset()
    env.configure_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=0)
    leaf = {
        "tag": 0x2468,
        "asid": 3,
        "vmid": 0,
        "v": 1,
        "level": 0,
        "n": 0,
        "perm_g": 0,
        "perm_r": 1,
        "perm_a": 1,
        "ppn": 0x34560 >> 3,
        "valididx": 1 << 2,
        "ppn_low": {2: 5},
    }
    await env.write(s1=leaf)
    await env.idle(1)
    vpn = 0x12342
    exp = env.predict(vpn=vpn)
    resp = await env.read(0, vpn=vpn)
    assert resp.hit == exp["hit"] == 1
    assert resp.ppn_0 == exp["ppn_0"] == 0x34565

    vmid = 5
    env.configure_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=vmid)
    await env.write(
        s1={
            "tag": 0x2468,
            "asid": 3,
            "vmid": vmid,
            "v": 1,
            "level": 0,
            "n": 0,
            "perm_g": 0,
            "perm_r": 1,
            "perm_a": 1,
            "ppn": 0x34560 >> 3,
            "valididx": 1 << 2,
            "ppn_low": {2: 5},
        },
        s2xlate=1,
    )
    await env.idle(1)
    exp0 = env.predict(vpn=vpn, s2xlate=1)
    resp0 = await env.read(0, vpn=vpn, s2xlate=1)
    assert resp0.hit == exp0["hit"] == 1
    assert resp0.ppn_0 == exp0["ppn_0"]
    exp1 = env.predict(vpn=vpn, s2xlate=1)
    resp1 = await env.read(1, vpn=vpn, s2xlate=1)
    assert resp1.hit == exp1["hit"] == 1
    assert resp1.ppn_0 == exp1["ppn_0"]
    assert env.outstanding == 0
