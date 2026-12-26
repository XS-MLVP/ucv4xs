"""Native coverage sweep tests for TLBFA_2.

These cases exercise all 48 ways of the real DUT through the transaction
environment, plus the write-port s2xlate derivation branches and the input pin
patterns, so native line/branch/toggle counters reflect the legal input space.

Expected values come only from the confirmed rules in
``TLBFA_2/component_spec.md`` and the accepted write history (never from DUT
internal state).  Non-global sfence scope and s2xlate==2/3 derivations are
still inferred/open in the verification specification; for those legal stimuli
only the confirmed hit/miss/field invariants that the independent model can
derive from the driven input ports are compared.
"""

from dataclasses import replace

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_store.env.ucagent import (
    CsrContext,
    ReadRequest,
    SfenceEvent,
    WriteEntry,
    expected_ppn_for_entry,
    expected_read_from_history,
    minimal_read_request,
    minimal_sector_write_entry,
)


def _full_expected(entry, vpn):
    return {
        "hit": 1,
        "ppn": expected_ppn_for_entry(entry, vpn),
        "pbmt": entry.s1_pbmt,
        "g_pbmt": entry.s2_pbmt,
        "perm.pf": entry.s1_pf,
        "perm.af": entry.s1_af,
        "perm.v": entry.s1_v,
        "perm.d": entry.s1_perm_d,
        "perm.a": entry.s1_perm_a,
        "perm.u": entry.s1_perm_u,
        "perm.x": entry.s1_perm_x,
        "perm.w": entry.s1_perm_w,
        "perm.r": entry.s1_perm_r,
        "g_perm.pf": entry.s2_gpf,
        "g_perm.af": entry.s2_gaf,
        "g_perm.d": entry.s2_perm_d,
        "g_perm.a": entry.s2_perm_a,
        "g_perm.x": entry.s2_perm_x,
        "g_perm.w": entry.s2_perm_w,
        "g_perm.r": entry.s2_perm_r,
        "s2xlate": entry.s2xlate,
        "multi_hit": 0,
        "touch_valid": 1,
        "touch_way": entry.way,
    }


async def _write(env, entry):
    handle = env.issue_write(entry)
    await env.accept(handle, timeout_cycles=1)
    assert handle.accepted
    return handle


async def _read(env, port, request):
    handle = env.issue_read(port, request)
    await env.accept(handle, timeout_cycles=1)
    return await env.receive(handle, timeout_cycles=1)


async def _sfence(env, event):
    handle = env.issue_sfence(event)
    await env.accept(handle, timeout_cycles=1)
    assert handle.accepted
    return handle


def _all_ones_entry(way):
    return WriteEntry(
        way=way,
        s2xlate=0,
        s1_tag=(1 << 35) - 1,
        s1_asid=(1 << 16) - 1,
        s1_vmid=(1 << 14) - 1,
        s1_n=1,
        s1_pbmt=3,
        s1_perm_d=1,
        s1_perm_a=1,
        s1_perm_g=1,
        s1_perm_u=1,
        s1_perm_x=1,
        s1_perm_w=1,
        s1_perm_r=1,
        s1_level=3,
        s1_v=1,
        s1_ppn=(1 << 41) - 1,
        s1_ppn_low=(7,) * 8,
        s1_valididx=(1,) * 8,
        s1_pteidx=(1,) * 8,
        s1_pf=1,
        s1_af=1,
        s2_tag=(1 << 38) - 1,
        s2_vmid=(1 << 14) - 1,
        s2_n=1,
        s2_pbmt=3,
        s2_ppn=(1 << 38) - 1,
        s2_perm_d=1,
        s2_perm_a=1,
        s2_perm_x=1,
        s2_perm_w=1,
        s2_perm_r=1,
        s2_level=3,
        s2_gpf=1,
        s2_gaf=1,
        from_hw_prefetch=1,
    )


@pytest.mark.asyncio
async def test_native_coverage_all_ways_write_read_sfence(uca_tlbfa_dtlb_store_env):
    """Sweep every legal way with all-ones/all-zeros patterns and per-way reads.

    Stimulus: write all 48 ways with all-ones fields (identical tag so a read
    is a 48-way duplicate), overwrite all 48 ways with all-zero fields, apply a
    global sfence, then write a unique leaf entry per way and read it on both
    ports.
    Expected: all-ones duplicate read is a multi-hit with no valid translation;
    all-zero table misses; after sfence only the unique written way matches and
    returns its independently derived PPN and touch way on both ports.
    Oracle: accepted input history via expected_read_from_history /
    expected_ppn_for_entry plus CK-WAY touch and CK-MULTIHIT rules.
    Completion: all writes accepted, both ports compared for every way, and
    finish reports no outstanding/undelivered transaction.
    """

    env = uca_tlbfa_dtlb_store_env
    ones_entries = [_all_ones_entry(way) for way in range(48)]
    dup_vpn = (1 << 38) - 1
    expected_dup = expected_read_from_history(
        ones_entries,
        dup_vpn,
        satp_asid=0xFFFF,
        vsatp_asid=0xFFFF,
        hgatp_vmid=0x3FFF,
    )
    assert expected_dup == {"hit": 0, "multi_hit": 1}
    for port in (0, 1):
        await env.reset()
        env.set_context(satp_asid=0xFFFF, vsatp_asid=0xFFFF, hgatp_vmid=0x3FFF)
        for entry in ones_entries:
            await _write(env, entry)
        response = await _read(env, port, minimal_read_request(dup_vpn))
        env.check_response(
            f"SWEEP-MULTIHIT-{port}",
            expected=expected_dup,
            response=response,
            local=True,
        )
        # Follow-up reads exercise the multi-hit mask latch/clear path whose
        # exact recovery timing is open in the spec; only acceptance is needed.
        await _read(env, port, minimal_read_request(dup_vpn))
        await _read(env, port, minimal_read_request(dup_vpn))

    await env.reset()
    env.set_context(satp_asid=0xFFFF, vsatp_asid=0xFFFF, hgatp_vmid=0x3FFF)
    zero_entries = [WriteEntry(way=way) for way in range(48)]
    for entry in zero_entries:
        await _write(env, entry)

    expected_zero = expected_read_from_history(
        zero_entries,
        0,
        satp_asid=0xFFFF,
        vsatp_asid=0xFFFF,
        hgatp_vmid=0x3FFF,
    )
    assert expected_zero == {"hit": 0, "multi_hit": 0}
    response = await _read(env, 0, minimal_read_request(0))
    env.check_response(
        "SWEEP-ZERO-MISS", expected=expected_zero, response=response, local=True
    )

    await _sfence(env, SfenceEvent(rs1=1, rs2=1))

    for way in range(48):
        tag = 0x1000 + way
        vpn = tag << 3
        if way % 2 == 0:
            entry = replace(
                WriteEntry(way=way),
                s1_tag=tag,
                s1_asid=0xFFFF,
                s1_vmid=0x3FFF,
                s1_pbmt=3,
                s1_perm_d=1,
                s1_perm_a=1,
                s1_perm_g=1,
                s1_perm_u=1,
                s1_perm_x=1,
                s1_perm_w=1,
                s1_perm_r=1,
                s1_v=1,
                s1_ppn=(1 << 41) - 1,
                s1_ppn_low=(7,) * 8,
                s1_valididx=(1,) * 8,
                s1_pteidx=(1,) * 8,
                s1_pf=1,
                s1_af=1,
                s2_tag=(1 << 38) - 1,
                s2_vmid=0x3FFF,
                s2_n=1,
                s2_pbmt=3,
                s2_ppn=(1 << 38) - 1,
                s2_perm_d=1,
                s2_perm_a=1,
                s2_perm_x=1,
                s2_perm_w=1,
                s2_perm_r=1,
                s2_level=3,
                s2_gpf=1,
                s2_gaf=1,
            )
        else:
            entry = replace(
                WriteEntry(way=way),
                s1_tag=tag,
                s1_perm_g=1,
                s1_v=1,
                s1_valididx=(1,) * 8,
            )
        await _write(env, entry)
        expected = _full_expected(entry, vpn)
        history_expected = expected_read_from_history(
            [entry],
            vpn,
            satp_asid=0xFFFF,
            vsatp_asid=0xFFFF,
            hgatp_vmid=0x3FFF,
        )
        assert history_expected == {
            "hit": 1,
            "ppn": expected["ppn"],
            "multi_hit": 0,
        }
        for port in (0, 1):
            response = await _read(env, port, minimal_read_request(vpn))
            env.check_response(
                f"SWEEP-WAY-{way}-P{port}",
                expected=expected,
                response=response,
                local=True,
            )

    for port in (0, 1):
        response = await _read(env, port, minimal_read_request(0))
        env.check_response(
            f"SWEEP-POST-MISS-{port}",
            expected={"hit": 0, "multi_hit": 0},
            response=response,
            local=True,
        )

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet


@pytest.mark.asyncio
async def test_native_coverage_s2xlate_write_derivation_paths(uca_tlbfa_dtlb_store_env):
    """Exercise write-port s2xlate 1/2/3 derivation and mode-mismatch rules.

    Stimulus: for every legal way drive writes with s2xlate=1, 2, 3 (both the
    s1 pf/af arm and the plain s2xlate==3 arm) and 0 so the stored mode bits and
    the inner-level selection branches toggle, then leave all ways as
    s2xlate=3 with a common tag and query with s2xlate=0.  Also write one
    s2xlate=2 and one s2xlate=3 entry whose s1/s2 port fields are mutually
    consistent and read them back with matching requests.
    Expected: mode-mismatched read misses; the consistent s2xlate=2 and
    s2xlate=3 entries hit with PPN/fields derived from the driven input ports.
    Oracle: accepted input history and the confirmed mode/identity/touch rules;
    s2xlate==2/3 field derivation remains inferred in the spec and is compared
    only where the driven s1 and s2 input fields agree.
    Completion: all writes accepted, mode-mismatch miss and both consistent
    reads compared, and finish reports no outstanding transactions.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=0x1111, vsatp_asid=0x1234, hgatp_vmid=0x3FFF)

    base = WriteEntry(way=0)
    for way in range(48):
        await _write(
            env,
            replace(
                base,
                way=way,
                s2xlate=1,
                s1_tag=0x1234,
                s1_v=1,
                s1_perm_g=1,
                s1_valididx=(1,) * 8,
                s1_pteidx=(1,) * 8,
                s1_ppn_low=(1,) * 8,
            ),
        )
        await _write(
            env,
            replace(
                base,
                way=way,
                s2xlate=2,
                s2_tag=0x1234 << 3,
                s2_ppn=0x34565,
                s1_tag=0x1234,
                s1_v=1,
                s1_perm_g=1,
                s1_valididx=(1,) * 8,
                s1_pteidx=(1,) * 8,
            ),
        )
        await _write(
            env,
            replace(
                base,
                way=way,
                s2xlate=3,
                s1_tag=0x1234,
                s1_pf=1,
                s1_v=1,
                s1_perm_g=1,
                s1_valididx=(1,) * 8,
                s1_pteidx=(1,) * 8,
            ),
        )
        await _write(
            env,
            replace(
                base,
                way=way,
                s2xlate=0,
                s1_tag=0x1234,
                s1_v=1,
                s1_perm_g=1,
                s1_valididx=(1,) * 8,
            ),
        )
        await _write(
            env,
            replace(
                base,
                way=way,
                s2xlate=3,
                s1_tag=0x1234,
                s1_v=1,
                s1_perm_g=1,
                s1_valididx=(1,) * 8,
                s1_pteidx=(1,) * 8,
            ),
        )

    mismatch_vpn = 0x1234 << 3
    response = await _read(env, 0, minimal_read_request(mismatch_vpn, s2xlate=0))
    env.check_response(
        "SWEEP-MODE-MISMATCH",
        expected={"hit": 0, "multi_hit": 0},
        response=response,
        local=True,
    )

    await env.reset()
    env.set_context(satp_asid=0x1111, vsatp_asid=0x1234, hgatp_vmid=0x3FFF)

    sub = 3
    tag = 0x1234
    s2_ppn = 0x34565
    s1_ppn = s2_ppn >> 3
    valididx = tuple(1 if i == sub else 0 for i in range(8))

    entry2 = replace(
        base,
        way=0,
        s2xlate=2,
        s1_tag=tag,
        s1_asid=0x2222,
        s1_vmid=0x3FFF,
        s1_pbmt=2,
        s1_perm_d=1,
        s1_perm_a=1,
        s1_perm_g=1,
        s1_perm_u=1,
        s1_perm_x=1,
        s1_perm_w=1,
        s1_perm_r=1,
        s1_v=1,
        s1_ppn=s1_ppn,
        s1_ppn_low=tuple(s2_ppn & 7 for _ in range(8)),
        s1_valididx=valididx,
        s1_pteidx=valididx,
        s1_pf=1,
        s1_af=1,
        s2_tag=(tag << 3) | sub,
        s2_vmid=0x3FFF,
        s2_n=0,
        s2_pbmt=1,
        s2_ppn=s2_ppn,
        s2_perm_d=1,
        s2_perm_a=1,
        s2_perm_x=1,
        s2_perm_w=1,
        s2_perm_r=1,
        s2_level=0,
        s2_gpf=1,
        s2_gaf=1,
    )
    entry3 = replace(
        base,
        way=1,
        s2xlate=3,
        s1_tag=tag,
        s1_asid=0x1234,
        s1_vmid=0x3FFF,
        s1_pbmt=1,
        s1_perm_d=1,
        s1_perm_a=1,
        s1_perm_g=0,
        s1_perm_u=1,
        s1_perm_x=1,
        s1_perm_w=1,
        s1_perm_r=1,
        s1_v=1,
        s1_ppn=s1_ppn,
        s1_ppn_low=tuple(s2_ppn & 7 for _ in range(8)),
        s1_valididx=valididx,
        s1_pteidx=valididx,
        s1_pf=1,
        s1_af=1,
        s2_tag=(tag << 3) | sub,
        s2_vmid=0x3FFF,
        s2_n=0,
        s2_pbmt=2,
        s2_ppn=s2_ppn,
        s2_perm_d=1,
        s2_perm_a=1,
        s2_perm_x=1,
        s2_perm_w=1,
        s2_perm_r=1,
        s2_level=0,
        s2_gpf=1,
        s2_gaf=1,
    )
    await _write(env, entry2)
    await _write(env, entry3)

    vpn = (tag << 3) | sub
    for port, entry, mode in ((0, entry2, 2), (1, entry3, 3)):
        expected = _full_expected(entry, vpn)
        history_expected = expected_read_from_history(
            [entry],
            vpn,
            req_s2xlate=mode,
            satp_asid=0x1111,
            vsatp_asid=0x1234,
            hgatp_vmid=0x3FFF,
        )
        assert history_expected == {
            "hit": 1,
            "ppn": expected["ppn"],
            "multi_hit": 0,
        }
        response = await _read(env, port, minimal_read_request(vpn, s2xlate=mode))
        env.check_response(
            f"SWEEP-S2-MODE-{mode}",
            expected=expected,
            response=response,
            local=True,
        )

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet


@pytest.mark.asyncio
async def test_native_coverage_input_pin_patterns(uca_tlbfa_dtlb_store_env):
    """Drive all-ones/all-zeros patterns on read, CSR and sfence input pins.

    Stimulus: on an empty table issue cold reads with complementary VPN,
    s2xlate and from_hw_prefetch patterns on both ports; step CSR context
    through all-ones/complementary values; apply sfence events covering
    rs1/rs2/hv/hg combinations and all-ones/all-zeros addr/id; pulse pfClear;
    then reset the context, write the canonical leaf entry and read it.
    Expected: every empty-table read misses (CK-COLD); non-global sfence scope
    has no confirmed oracle so only acceptance is asserted; the final confirmed
    leaf write/read returns PPN 0x34565.
    Oracle: empty-table CK-COLD rule and accepted write history.
    Completion: all cold reads compared, all control events accepted, final
    leaf hit compared, and finish reports no outstanding transactions.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    mask38 = (1 << 38) - 1
    vpns = (0, mask38, 0x2AAAAAAAAA & mask38, 0x1555555555 & mask38)
    for index, vpn in enumerate(vpns):
        for port in (0, 1):
            request = ReadRequest(
                vpn=vpn,
                s2xlate=index % 4,
                from_hw_prefetch=(index // 2) % 2,
            )
            response = await _read(env, port, request)
            expected = expected_read_from_history(
                [],
                vpn,
                req_s2xlate=request.s2xlate,
                satp_asid=env.context.satp_asid,
                vsatp_asid=env.context.vsatp_asid,
                hgatp_vmid=env.context.hgatp_vmid,
            )
            assert expected == {"hit": 0, "multi_hit": 0}
            env.check_response(
                f"SWEEP-COLD-{index}-P{port}",
                expected=expected,
                response=response,
                local=True,
            )

    for context in (
        CsrContext(
            satp_asid=0xFFFF,
            vsatp_asid=0xFFFF,
            hgatp_vmid=0xFFFF,
            mbmc_BME=1,
            mbmc_CMODE=1,
            priv_fenceVirt=1,
            pfRefresh_enable=1,
        ),
        CsrContext(
            satp_asid=0xAAAA,
            vsatp_asid=0x5555,
            hgatp_vmid=0xAAAA,
            mbmc_BME=0,
            mbmc_CMODE=1,
            priv_fenceVirt=0,
            pfRefresh_enable=0,
        ),
        CsrContext(
            satp_asid=0x5555,
            vsatp_asid=0xAAAA,
            hgatp_vmid=0x5555,
            mbmc_BME=1,
            mbmc_CMODE=0,
            priv_fenceVirt=1,
            pfRefresh_enable=1,
        ),
        CsrContext(),
    ):
        env.context = context
        await env.idle(1)

    mask50 = (1 << 50) - 1
    for event in (
        SfenceEvent(rs1=1, rs2=1, addr=mask50, id=0xFFFF, hv=0, hg=0),
        SfenceEvent(
            rs1=1, rs2=0, addr=0x2AAAAAAAAAAAA & mask50, id=0xAAAA, hv=0, hg=0
        ),
        SfenceEvent(
            rs1=0, rs2=1, addr=0x1555555555555 & mask50, id=0x5555, hv=0, hg=0
        ),
        SfenceEvent(rs1=0, rs2=0, addr=0, id=0, hv=1, hg=0),
        SfenceEvent(rs1=0, rs2=0, addr=0, id=0, hv=0, hg=1),
        SfenceEvent(rs1=1, rs2=1, addr=0, id=0, hv=0, hg=0),
    ):
        await _sfence(env, event)

    await env.tick(pf_clear=1)
    await env.tick(pf_clear=0)

    env.set_context(satp_asid=3)
    entry = minimal_sector_write_entry(way=0)
    await _write(env, entry)
    response = await _read(env, 0, minimal_read_request(0x12342))
    expected = expected_read_from_history([entry], 0x12342, satp_asid=3)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    env.check_response(
        "SWEEP-FINAL-LEAF", expected=expected, response=response, local=True
    )

    # Prefetch-clear mask path: fill every way with perm_pf entries and pulse
    # io_pfClear while pfRefresh_enable is set, toggling the 48-bit clear mask
    # both directions.  OBS-PF semantics are open, so only acceptance is used.
    await env.reset()
    env.set_context(pfRefresh_enable=1)
    for way in range(48):
        await _write(
            env,
            replace(
                WriteEntry(way=way),
                s1_tag=0x2000 + way,
                s1_pf=1,
                s1_v=1,
                s1_perm_g=1,
                s1_valididx=(1,) * 8,
            ),
        )
    await env.tick(pf_clear=1)
    await env.tick(pf_clear=0)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
