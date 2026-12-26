"""Real-DUT basic transaction API functional test for TLBFA.

Drives one legal mode-0 fill and matching lookup through the public
transaction API on the native DUT, checks the fixed-answer specification
oracle independently of the reference model, and settles all obligations
with a bounded finish.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import (
    build_minimal_mode0_transaction,
    independent_mode0_expected_ppn,
)


@pytest.mark.api
@pytest.mark.scenario("S-FILL-MODE0")
async def test_mode0_minimal_fill_lookup(uca_tlbfa_env, ut_check):
    """Fill one legal way, lookup the matching VPN and compare fixed answers."""
    env = uca_tlbfa_env
    txn = build_minimal_mode0_transaction(
        way=5,
        vpn=0x00045,
        asid=0x22,
        ppn=0x00ABCDEF,
        ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
        ppn_high_bits=0xA5,
    )
    sub = txn.vpn & 0x7
    expected_ppn = (
        ((txn.fill.s1_entry_ppn & ((1 << 33) - 1)) << 3)
        | txn.fill.s1_ppn_low[sub]
    )
    assert txn.expected_ppn == expected_ppn
    assert txn.expected_ppn == independent_mode0_expected_ppn(
        txn.fill.s1_entry_ppn, txn.fill.s1_ppn_low, txn.vpn
    )

    fill_tx = await env.offer(fill=txn.fill)
    assert fill_tx.offered and not fill_tx.accepted and not fill_tx.responded
    await fill_tx.accept()
    assert fill_tx.accepted and not fill_tx.responded
    fill_resp = fill_tx.response()
    assert fill_tx.responded
    assert fill_resp.hit == 0 and fill_resp.multi_hit == 0
    assert fill_resp.touch_valid == 1
    assert fill_resp.touch_bits == txn.expected_fill_touch_bits == txn.way
    assert fill_resp.width_mismatches == {}

    lookup_tx = await env.offer(
        lookup=txn.lookup,
        context=txn.context,
        units={
            "hit": "M-MODE0-HIT",
            "payload": "M-MODE0-HIT",
            "ppn": "M-MODE0-PPNLOW",
        },
    )
    assert lookup_tx.offered and not lookup_tx.accepted and not lookup_tx.responded
    await lookup_tx.accept()
    assert lookup_tx.accepted and not lookup_tx.responded
    resp = lookup_tx.response()
    assert lookup_tx.responded
    assert resp.hit == txn.expected_hit == 1
    assert resp.multi_hit == 0
    assert resp.ppn == expected_ppn
    assert resp.touch_valid == 1
    assert resp.touch_bits == txn.expected_read_touch_bits == txn.way
    assert resp.width_mismatches == {}
    assert resp.actual["pbmt"] == txn.fill.s1_entry_pbmt
    assert resp.actual["g_pbmt"] == txn.fill.s2_entry_pbmt
    assert resp.actual["perm_v"] == txn.fill.s1_entry_v
    assert resp.actual["perm_r"] == txn.fill.s1_entry_perm_r
    assert resp.actual["perm_w"] == txn.fill.s1_entry_perm_w
    assert resp.actual["perm_x"] == txn.fill.s1_entry_perm_x
    assert resp.actual["s2xlate"] == txn.fill.s2xlate

    ut_check("M-MODE0-PPNLOW", expected=expected_ppn, actual=resp.ppn)

    idle_obs = await env.idle(1)
    assert idle_obs[0].touch_valid == 0
    assert idle_obs[0].multi_hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)
