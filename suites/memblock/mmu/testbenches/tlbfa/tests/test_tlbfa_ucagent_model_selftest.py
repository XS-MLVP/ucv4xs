"""Independent model self-checks for TLBFA (not DUT functional credit)."""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.checker import TLBFAChecker
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.model import TLBFAReferenceModel, read_ppn, transform_fill
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import (
    Context,
    CycleRequest,
    FillRequest,
    LookupRequest,
    SfenceRequest,
)


def _tag_from_vpn(vpn: int) -> int:
    return (
        (((vpn >> 27) & 0x7FF) << 24)
        | (((vpn >> 18) & 0x1FF) << 15)
        | (((vpn >> 9) & 0x1FF) << 6)
        | ((vpn >> 3) & 0x3F)
    )


def _step(model, *, lookup=None, fill=None, sfence=None, context=None, pf_clear=0):
    req = CycleRequest(
        lookup=lookup or LookupRequest(valid=0),
        fill=fill or FillRequest(valid=0),
        sfence=sfence or SfenceRequest(valid=0),
        context=context or Context(),
        pf_clear=pf_clear,
    )
    return model.step(req)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_mode0_hand_vector_and_ppn_width():
    """Mode 0 stores s1 fields, selects ppn_low by sub-entry, ignores high ppn."""
    model = TLBFAReferenceModel()
    vpn = (0x2A5B << 3) | 0b011
    sub = vpn & 0x7
    ctx = Context(satp_asid=0x1234)
    fill = FillRequest(
        wayIdx=5,
        s2xlate=0,
        s1_entry_tag=_tag_from_vpn(vpn),
        s1_entry_asid=0x1234,
        s1_entry_vmid=0x77,
        s1_entry_level=0,
        s1_entry_n=0,
        s1_entry_ppn=(0x1F << 33) | 0x00ABCDEF,
        s1_ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
        s1_valididx=1 << sub,
        s1_entry_pbmt=2,
        s1_entry_perm_r=1,
        s1_af=1,
        s2_entry_pbmt=1,
        s2_entry_perm_x=1,
    )
    exp_fill, _ = _step(model, fill=fill, context=ctx)
    assert exp_fill.read_valid == 0
    assert exp_fill.touch_valid == 1 and exp_fill.touch_bits == 5
    assert model.entries[5].valid == 1

    exp, info = _step(model, lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=0), context=ctx)
    assert exp.read_valid == 1
    assert exp.hit == 1 and exp.multi_hit == 0
    assert info.matched_way == 5
    hand_ppn = ((0x00ABCDEF & ((1 << 33) - 1)) << 3) | sub
    assert exp.ppn == hand_ppn
    assert exp.pbmt == 2 and exp.g_pbmt == 1
    assert exp.perm_af == 1 and exp.perm_r == 1 and exp.g_perm_x == 1
    assert exp.s2xlate == 0
    assert exp.touch_valid == 1 and exp.touch_bits == 5


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_mode2_transform_and_vmid_high_bits():
    """Mode 2 stores s2 fields, replaces PPN low bits by s2 level and checks VMID."""
    model = TLBFAReferenceModel()
    s2_tag = (((0x123456789 & ((1 << 35) - 1)) << 3) | 0b101) & ((1 << 38) - 1)
    s2_ppn = (0x3 << 36) | 0x812345678
    fill = FillRequest(
        wayIdx=7,
        s2xlate=2,
        s1_entry_tag=0x5A5A5A5A5,
        s1_entry_asid=0x9999,
        s1_entry_vmid=0x111,
        s1_entry_level=3,
        s1_entry_n=1,
        s1_entry_ppn=0x1FFFFFFFF,
        s1_entry_pbmt=1,
        s2_entry_tag=s2_tag,
        s2_entry_vmid=0x2A,
        s2_entry_level=1,
        s2_entry_n=0,
        s2_entry_ppn=s2_ppn,
        s2_entry_pbmt=3,
        s2_entry_perm_d=1,
    )
    ctx = Context(vsatp_asid=0x2222, hgatp_vmid=0x2A)
    _step(model, fill=fill, context=ctx)

    entry = model.entries[7]
    assert entry.mode == 2 and entry.valid == 1
    assert entry.tag == (s2_tag >> 3) & ((1 << 35) - 1)
    assert entry.vmid == 0x2A
    assert entry.asid == 0x9999
    assert entry.level == 1 and entry.n == 0
    # level 1: low 9 bits of PPN replaced by s2_entry_tag[8:0]
    transformed = (s2_ppn & ((1 << 36) - 1) & ~0x1FF) | (s2_tag & 0x1FF)
    assert entry.ppn == (transformed >> 3)
    assert entry.ppn_low == (transformed & 0x7,) * 8
    assert entry.valididx == 0xFF
    assert entry.pteidx == (1 << 5)

    stored_tag = entry.tag
    vpn = (
        (((stored_tag >> 24) & 0x7FF) << 27)
        | (((stored_tag >> 15) & 0x1FF) << 18)
        | (((stored_tag >> 6) & 0x1FF) << 9)
        | 0x155
    )
    exp, info = _step(model, lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=2), context=ctx)
    assert exp.read_valid == 1 and exp.hit == 1 and exp.multi_hit == 0
    assert info.matched_way == 7
    hand_ppn = (transformed & ~0x1FF) | (vpn & 0x1FF)
    assert exp.ppn == hand_ppn
    # naive algorithms must differ: no tag low replacement vs s1 ppn
    assert exp.ppn != (s2_ppn & ~0x7)
    assert exp.ppn != ((fill.s1_entry_ppn << 3) & ((1 << 36) - 1))
    assert exp.pbmt == 1 and exp.g_pbmt == 3
    assert exp.g_perm_d == 1 and exp.s2xlate == 2

    # VMID 14-bit stored value is zero-extended to 16 bits: high bits must miss.
    bad_ctx = ctx.replace(hgatp_vmid=0x2A | (1 << 14))
    exp_miss, _ = _step(model, lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=2), context=bad_ctx)
    assert exp_miss.read_valid == 1 and exp_miss.hit == 0 and exp_miss.multi_hit == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_multihit_reports_conflict_then_clears():
    """Two matching ways report conflict/ no hit and are cleared at cycle end."""
    model = TLBFAReferenceModel()
    vpn = (0x77 << 3) | 0b010
    sub = vpn & 0x7
    ctx = Context(satp_asid=0x55)
    base = dict(
        s2xlate=0,
        s1_entry_tag=_tag_from_vpn(vpn),
        s1_entry_asid=0x55,
        s1_entry_level=0,
        s1_entry_n=0,
        s1_entry_ppn=0x12345,
        s1_ppn_low=(1, 1, 1, 1, 1, 1, 1, 1),
        s1_valididx=1 << sub,
    )
    _step(model, fill=FillRequest(wayIdx=0, **base), context=ctx)
    _step(model, fill=FillRequest(wayIdx=1, **base), context=ctx)
    conflict, _ = _step(
        model, lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=0), context=ctx
    )
    assert conflict.read_valid == 1
    assert conflict.multi_hit == 1 and conflict.hit == 0

    idle, info = _step(model, context=ctx)
    assert idle.multi_hit == 0
    assert info.multihit_cleared_mask == 0b11
    assert model.entries[0].valid == 0 and model.entries[1].valid == 0

    miss, _ = _step(model, lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=0), context=ctx)
    assert miss.read_valid == 1 and miss.hit == 0 and miss.multi_hit == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_checker_rejects_single_deviation():
    """The checker accepts an exact match and rejects a one-bit ppn deviation."""
    model = TLBFAReferenceModel()
    vpn = (0x321 << 3) | 0b001
    sub = vpn & 0x7
    ctx = Context(satp_asid=0x77)
    fill = FillRequest(
        wayIdx=9,
        s2xlate=0,
        s1_entry_tag=_tag_from_vpn(vpn),
        s1_entry_asid=0x77,
        s1_entry_level=0,
        s1_entry_ppn=0x1ABCDE,
        s1_ppn_low=(7, 6, 5, 4, 3, 2, 1, 0),
        s1_valididx=1 << sub,
    )
    _step(model, fill=fill, context=ctx)
    expected, _ = _step(model, lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=0), context=ctx)
    assert expected.hit == 1
    checker = TLBFAChecker()
    actual = expected.output_dict()
    checker.check_cycle(expected, actual, units=None)

    bad = dict(actual)
    bad["ppn"] ^= 1 << 20
    with pytest.raises(ScoreboardMismatch, match="ppn"):
        checker.check_cycle(expected, bad, units=None)

    bad_perm = dict(actual)
    bad_perm["perm_r"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="perm_r"):
        checker.check_cycle(expected, bad_perm, units=None)
