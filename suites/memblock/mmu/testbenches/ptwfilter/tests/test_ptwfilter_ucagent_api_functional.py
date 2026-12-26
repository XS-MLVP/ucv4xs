"""Basic transaction API functional test on the real PTWFilter DUT."""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.transactions import Ask, Ctx, CycleInput, Payload


def _basic_mode0_transaction():
    """Minimal legal mode-0 ask and full reply payload from the spec tables."""
    vpn = 0x1_2345_6789
    ctx = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x56)
    ask = Ask(vpn=vpn, s2xlate=0, get_gpa=1)
    payload = Payload(
        s2xlate=0,
        s1_entry_tag=(vpn >> 3) & ((1 << 35) - 1),
        s1_entry_asid=ctx.satp_asid,
        s1_entry_vmid=0x1234,
        s1_entry_n=0,
        s1_entry_pbmt=2,
        s1_entry_perm_d=1,
        s1_entry_perm_a=1,
        s1_entry_perm_g=0,
        s1_entry_perm_u=1,
        s1_entry_perm_x=1,
        s1_entry_perm_w=1,
        s1_entry_perm_r=1,
        s1_entry_level=3,
        s1_entry_v=1,
        s1_entry_ppn=(1 << 40) | 0x1234,
        s1_addr_low=vpn & 7,
        s1_ppn_low_0=1,
        s1_ppn_low_1=2,
        s1_ppn_low_2=3,
        s1_ppn_low_3=4,
        s1_ppn_low_4=5,
        s1_ppn_low_5=6,
        s1_ppn_low_6=7,
        s1_ppn_low_7=0,
        s1_valididx_0=1,
        s1_valididx_1=0,
        s1_valididx_2=1,
        s1_valididx_3=0,
        s1_valididx_4=1,
        s1_valididx_5=0,
        s1_valididx_6=1,
        s1_valididx_7=0,
        s1_pteidx_0=0,
        s1_pteidx_1=1,
        s1_pteidx_2=0,
        s1_pteidx_3=1,
        s1_pteidx_4=0,
        s1_pteidx_5=1,
        s1_pteidx_6=0,
        s1_pteidx_7=1,
        s1_pf=0,
        s1_af=0,
        s2_entry_tag=0x2AA,
        s2_entry_vmid=0x567,
        s2_entry_n=1,
        s2_entry_pbmt=1,
        s2_entry_ppn=0x1234_5678,
        s2_entry_perm_d=1,
        s2_entry_perm_a=1,
        s2_entry_perm_x=1,
        s2_entry_perm_w=1,
        s2_entry_perm_r=1,
        s2_entry_level=2,
        s2_gpf=0,
        s2_gaf=0,
    )
    return vpn, ctx, ask, payload


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-IN-LEGAL")
async def test_api_minimal_transaction(uca_ptwfilter_env, ut_check):
    """Offer, accept, reply, compare the first fill and settle on the real DUT."""
    env = uca_ptwfilter_env
    vpn, ctx, ask, payload = _basic_mode0_transaction()

    await env.reset()

    # Offer the legal ask. No slot existed before this edge.
    r0 = await env.step(CycleInput(ctx=ctx, ask=ask), check_id="M-IN-ENV")
    assert r0.request_offered
    assert r0.allocation_outcome == "empty"
    assert r0.snapshot.walk_valid == 0
    assert r0.snapshot.fill_valid == 0

    # Next edge: the allocated slot is presented and accepted; the reply is latched.
    r1 = await env.step(
        CycleInput(ctx=ctx, walk_ready=1, reply_valid=1, reply=payload),
        check_id="M-IN-ENV",
    )
    assert r1.snapshot.walk_valid == 1
    assert r1.snapshot.walk_vpn == vpn
    assert r1.snapshot.walk_s2xlate == 0
    assert r1.walk_accepted
    assert r1.snapshot.fill_valid == 0

    # First contract response: fill from the registered reply on the following edge.
    r2 = await env.step(CycleInput(ctx=ctx))
    assert r2.response_valid
    assert r2.snapshot.fill_valid == 1
    assert r2.snapshot.fill_get_gpa == ask.get_gpa
    assert r2.snapshot.fill_from_hw_prefetch == 0
    for name, value in payload.as_dict().items():
        assert r2.snapshot.fill_payload[name] == value

    # Matching reply released the slot; next edge is idle.
    r3 = await env.step(CycleInput(ctx=ctx))
    assert r3.snapshot.walk_valid == 0
    assert r3.snapshot.fill_valid == 0

    env.check_widths()
    assert env.width_issues() == {}
    summary = await env.finish()
    assert summary == {
        "cycles": 4,
        "outstanding_slots": 0,
        "resp_valid": 0,
        "width_issues": 0,
    }
    ut_check(
        "M-IN-ENV",
        expected={"accepted_walk": (vpn, 0), "outstanding_slots": 0},
        actual={"accepted_walk": (r1.snapshot.walk_vpn, r1.snapshot.walk_s2xlate), "outstanding_slots": summary["outstanding_slots"]},
    )


@pytest.mark.selftest
def test_api_negative_admission_boundaries():
    """Unknown/missing payload fields and out-of-range values fail at construction."""
    with pytest.raises(KeyError):
        Payload({"s2xlate": 0})
    with pytest.raises(KeyError):
        Payload(unknown_field=1)
    with pytest.raises(ValueError):
        Payload(s1_entry_tag=1 << 35)
    with pytest.raises(ValueError):
        Payload(s1_entry_ppn=1 << 41)
    with pytest.raises(TypeError):
        Ask(vpn="not-an-int")
    with pytest.raises(ValueError):
        Ask(vpn=1 << 38)
    with pytest.raises(ValueError):
        Ask(vpn=0, s2xlate=4)
    with pytest.raises(ValueError):
        Ask(vpn=0, get_gpa=2)
    with pytest.raises(ValueError):
        Ctx(satp_asid=1 << 16)
    with pytest.raises(TypeError):
        CycleInput(reply={"s2xlate": 0})
