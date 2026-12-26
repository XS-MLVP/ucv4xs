"""Basic transaction API and validation self-checks for TLBFA.

These checks confirm the public transaction interface rejects illegal requests
before they are sent, keeps offered/accepted/responded/finish distinct, records
sampled widths separately from specification-precision expectations, and
provides one minimal legal transaction with an independent fixed-answer oracle.
They are interface self-checks, not full functional sign-off.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent import OfferedTransaction, Response
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import (
    Context,
    CycleRequest,
    FillRequest,
    LookupRequest,
    OUTPUT_WIDTHS,
    SfenceRequest,
    build_minimal_mode0_transaction,
    independent_mode0_expected_ppn,
    mode0_tag_from_vpn,
)


def _full_fill_mapping(**overrides):
    values = {name: 0 for name in FillRequest.__dataclass_fields__}
    values["s1_ppn_low"] = (0, 0, 0, 0, 0, 0, 0, 0)
    values["allow_oob_way"] = False
    values.update(overrides)
    return values


@pytest.mark.selftest
def test_request_validation_rejects_illegal_ranges_and_fields():
    """Illegal widths, domains, unknown fields and missing fields fail early."""
    with pytest.raises(ValueError, match="out of 38-bit range"):
        LookupRequest(vpn=1 << 38)
    with pytest.raises(ValueError, match="out of 2-bit range"):
        LookupRequest(vpn=0, s2xlate=4)
    with pytest.raises(ValueError, match="out of 1-bit range"):
        LookupRequest(vpn=0, valid=2)
    with pytest.raises(TypeError, match="must be an integer"):
        LookupRequest(vpn=1.5)

    # Legal way range is 0..47; 48..63 is only explicit OOB negative stimulus.
    with pytest.raises(ValueError, match="outside the legal 0..47"):
        FillRequest(wayIdx=48)
    oob = FillRequest(wayIdx=63, allow_oob_way=True)
    assert oob.wayIdx == 63 and oob.allow_oob_way is True
    assert "allow_oob_way" not in oob.flat_port_values()
    with pytest.raises(ValueError, match="out of 6-bit range"):
        FillRequest(wayIdx=64, allow_oob_way=True)
    with pytest.raises(TypeError, match="allow_oob_way must be a bool"):
        FillRequest(wayIdx=48, allow_oob_way=1)

    # Mode/level/N and all scalar encodings reject out-of-domain values.
    with pytest.raises(ValueError, match="out of 2-bit range"):
        FillRequest(s2xlate=4)
    with pytest.raises(ValueError, match="out of 2-bit range"):
        FillRequest(s1_entry_level=4)
    with pytest.raises(ValueError, match="out of 2-bit range"):
        FillRequest(s2_entry_level=4)
    with pytest.raises(ValueError, match="out of 1-bit range"):
        FillRequest(s1_entry_n=2)
    with pytest.raises(ValueError, match="out of 1-bit range"):
        FillRequest(s2_entry_n=2)
    with pytest.raises(ValueError, match="out of 41-bit range"):
        FillRequest(s1_entry_ppn=1 << 41)
    with pytest.raises(ValueError, match="out of 38-bit range"):
        FillRequest(s2_entry_ppn=1 << 38)
    with pytest.raises(ValueError, match="must have 8 entries"):
        FillRequest(s1_ppn_low=(0, 1, 2))
    with pytest.raises(ValueError, match="s1_ppn_low\\[1\\] out of 3-bit range"):
        FillRequest(s1_ppn_low=(0, 8, 0, 0, 0, 0, 0, 0))
    with pytest.raises(ValueError, match="out of 50-bit range"):
        SfenceRequest(addr=1 << 50)
    with pytest.raises(ValueError, match="out of 16-bit range"):
        SfenceRequest(id=1 << 16)
    with pytest.raises(ValueError, match="out of 16-bit range"):
        Context(satp_asid=1 << 16)

    # Undeclared/unknown direct keywords are rejected instead of ignored.
    with pytest.raises(TypeError, match="unexpected keyword"):
        LookupRequest(vpn=0, unknown_field=1)
    with pytest.raises(TypeError, match="unexpected keyword"):
        Context(satp_asid=0, extra=1)

    # Strict mapping constructors reject unknown and missing fields.
    with pytest.raises(ValueError, match="unknown field"):
        LookupRequest.from_mapping({"vpn": 0, "s2xlate": 0, "valid": 1, "extra": 0})
    with pytest.raises(ValueError, match="missing required field"):
        LookupRequest.from_mapping({"vpn": 0, "s2xlate": 0})
    with pytest.raises(ValueError, match="unknown field"):
        Context.from_mapping({**Context().as_dict(), "bogus": 1})
    with pytest.raises(ValueError, match="missing required field"):
        SfenceRequest.from_mapping({"valid": 1, "rs1": 0})
    with pytest.raises(ValueError, match="unknown field"):
        FillRequest.from_mapping(_full_fill_mapping(surprise=0))
    missing_fill = _full_fill_mapping()
    del missing_fill["s1_ppn_low"]
    with pytest.raises(ValueError, match="missing required field"):
        FillRequest.from_mapping(missing_fill)
    assert FillRequest.from_mapping(_full_fill_mapping()).wayIdx == 0

    # Full mapping round trip with nested request mappings.
    cycle = CycleRequest.from_mapping(
        {
            "lookup": {"vpn": 7, "s2xlate": 0, "valid": 1},
            "fill": _full_fill_mapping(valid=0),
            "sfence": {"valid": 0, "rs1": 0, "rs2": 0, "addr": 0, "id": 0, "hv": 0, "hg": 0},
            "context": Context().as_dict(),
            "pf_clear": 0,
        }
    )
    assert cycle.lookup.vpn == 7 and cycle.fill.valid == 0


@pytest.mark.selftest
def test_minimal_legal_transaction_has_independent_fixed_answer():
    """Minimal legal mode-0 transaction and its oracle are spec-derived."""
    vpn = 0x00045
    txn = build_minimal_mode0_transaction(
        way=5,
        vpn=vpn,
        asid=0x22,
        ppn=0x00ABCDEF,
        ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
        ppn_high_bits=0xA5,
    )
    sub = vpn & 0x7
    assert txn.subentry == sub
    assert txn.fill.wayIdx == 5 and txn.fill.s2xlate == 0 and txn.fill.valid == 1
    assert txn.fill.s1_entry_tag == mode0_tag_from_vpn(vpn) == vpn >> 3
    assert txn.fill.s1_entry_level == 0 and txn.fill.s1_entry_n == 0
    assert txn.fill.s1_valididx == (1 << sub)
    assert txn.lookup.valid == 1 and txn.lookup.vpn == vpn and txn.lookup.s2xlate == 0
    assert txn.context.satp_asid == 0x22

    # Fixed answer from P-FILL/P-READ; high ppn bits 40:33 must be ignored.
    hand_ppn = ((0x00ABCDEF & ((1 << 33) - 1)) << 3) | sub
    assert txn.expected_ppn == hand_ppn
    assert txn.expected_ppn == independent_mode0_expected_ppn(
        txn.fill.s1_entry_ppn, txn.fill.s1_ppn_low, vpn
    )
    assert txn.expected_hit == 1
    assert txn.expected_fill_touch_bits == 5
    assert txn.expected_read_touch_bits == 5
    assert OUTPUT_WIDTHS["ppn"] == 36 and OUTPUT_WIDTHS["touch_bits"] == 6
    with pytest.raises(ValueError, match="wayIdx 0\\.\\.47"):
        build_minimal_mode0_transaction(way=48)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_public_api_lifecycle_and_width_recording(uca_tlbfa_env):
    """Exercise offered -> accepted -> responded -> finish on the real DUT."""
    env = uca_tlbfa_env
    txn = build_minimal_mode0_transaction(
        way=4,
        vpn=0x00043,
        asid=0x9,
        ppn=0x12345,
        ppn_low=(7, 6, 5, 4, 3, 2, 1, 0),
        ppn_high_bits=0x3C,
    )
    start_index = env.cycle_index

    # Illegal requests are rejected before any pin/edge is driven.
    with pytest.raises(TypeError, match="lookup must be a LookupRequest"):
        await env.offer(lookup={"vpn": txn.vpn})
    with pytest.raises(ValueError, match="pf_clear must be 0 or 1"):
        await env.offer(lookup=txn.lookup, pf_clear=2)
    with pytest.raises(ValueError, match="outside the legal 0..47"):
        await env.offer(fill=FillRequest(wayIdx=48))
    assert env._pending is None
    assert env.cycle_index == start_index

    # Fill: offered is not yet accepted or responded.
    fill_tx = await env.offer(fill=txn.fill)
    assert isinstance(fill_tx, OfferedTransaction)
    assert fill_tx.offered and not fill_tx.accepted and not fill_tx.responded
    assert env.cycle_index == start_index
    with pytest.raises(RuntimeError, match="not accepted"):
        fill_tx.response()
    with pytest.raises(RuntimeError, match="cannot finish"):
        await env.finish()

    await fill_tx.accept()
    assert fill_tx.accepted and not fill_tx.responded
    with pytest.raises(RuntimeError, match="cannot finish"):
        await env.finish()
    fill_resp = fill_tx.response()
    assert isinstance(fill_resp, Response)
    assert fill_tx.responded and env.cycle_index == start_index + 1
    assert fill_tx.response() is fill_resp
    assert fill_resp.hit == 0 and fill_resp.multi_hit == 0
    assert fill_resp.touch_valid == 1
    assert fill_resp.touch_bits == txn.expected_fill_touch_bits
    assert fill_resp.sampled_widths["touch_bits"] == 6
    assert fill_resp.spec_widths["touch_bits"] == 6
    assert fill_resp.width_mismatches == {}

    # Lookup: verify independent fixed answer and recorded widths.
    lookup_tx = await env.offer(lookup=txn.lookup, context=txn.context)
    await lookup_tx.accept()
    resp = lookup_tx.response()
    assert resp.hit == txn.expected_hit
    assert resp.ppn == txn.expected_ppn
    assert resp.expected.ppn == txn.expected_ppn
    assert resp.touch_valid == 1 and resp.touch_bits == txn.expected_read_touch_bits
    for field in ("ppn", "pbmt", "g_pbmt", "s2xlate", "perm_r", "g_perm_a"):
        assert resp.sampled_widths[field] == OUTPUT_WIDTHS[field]
        assert resp.spec_widths[field] == OUTPUT_WIDTHS[field]
    assert resp.width_mismatches == {}
    assert resp.sampled_width("ppn") == 36 and resp.spec_width("ppn") == 36

    # Width failure is preserved independently of specification-precision expected.
    bad_widths = dict(resp.sampled_widths)
    bad_widths["ppn"] = 32
    with pytest.raises(ScoreboardMismatch, match="ppn-width"):
        env.checker.check_cycle(
            resp.expected, dict(resp.actual), sampled_widths=bad_widths
        )
    assert resp.expected.ppn == txn.expected_ppn  # still spec precision

    await env.idle(1)
    await env.finish()
