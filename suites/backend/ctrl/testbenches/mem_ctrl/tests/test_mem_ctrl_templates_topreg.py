"""Active MemCtrl top-level register scenarios (S-TOPREG-DELAY / S-TOPREG-DIRECT).

These two scenarios exercise the documented direct/registered split of
``P-TOP-REG``: ``redirect``, ``dispatch.req`` and the SSIT read port are direct
inputs, while ``mempred.update``, ``store.issue`` and the ``config.lvpred``
slice are captured by a top-level register and therefore take effect one edge
later.  Both scenarios need a same-edge, multi-kind issue, which the
environment provides through ``MemCtrlApiMixin.issue_composite`` on the single
clock backend (no direct pin writes and no second stepper).

Expectations come from the recorded input history plus the documented rule and
``env/model.py`` helpers; no expected value is read from a DUT output.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.model import dispatch_hit, dispatch_miss, dispatch_wait, folded_pc_ssid


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )


def _sqidx(result):
    return (result["first_flag"], result["second_flag"], result["value"])


def _assert_hit(result, expected_sqidx, valid_items=1):
    expected = dispatch_hit(*expected_sqidx, valid_items=valid_items)
    assert result["should_wait"] == expected.should_wait
    assert result["strict_should_wait"] == expected.strict_should_wait
    assert _sqidx(result) == expected.sqidx


def _assert_miss(result):
    expected = dispatch_miss()
    assert result["should_wait"] == expected.should_wait
    assert result["strict_should_wait"] == expected.strict_should_wait


def _ssit_read(receipt, lane):
    assert receipt.response is not None
    assert receipt.response.latency_edges == 1
    return receipt.response.results[lane]


@pytest.mark.scenario("S-TOPREG-DELAY")
async def test_template_topreg_delayed_inputs_are_one_edge_late(env):
    """S-TOPREG-DELAY (R-TOP-REG, category T0-TOP-REG, domains D1/D5).

    Legal stimulus (producer encoding / precondition)
        Non-reset release; edge N is the single accepting edge for all three
        registered inputs:
        * io_csrCtrl_lvpred_disable changes 0 -> 1 before edge N and is held;
        * io_memPredUpdate_valid=1 with ldpc=10_h0A5 and stpc=10_h1C3;
        * io_stIn_0_valid=1 with bits_ssid=6_h12, bits_sqIdx={0,0,6_h05},
          bits_storeSetHit=1.
        Nothing is re-driven after edge N; clock and reset are not modified.

    Independent expectation (oracle)
        A per-edge input-history model applying the documented one-edge
        register rule (P-TOP-REG): the registered CSR slice, the registered
        update and the registered store-issue each take effect exactly one
        edge later than their sampling edge.
        * edge N combinational dispatch resp still uses the old configuration
          (lvpred_disable=0);
        * from edge N+1 the region under lvpred_disable=1 is trimmed;
        * the store clear is queryable after edge N+2;
        * the SSIT write is readable only after edge N+5.
        The expected old/new ssid pair is fixed by the documented merge rule:
        0x0A5 (old ssid 0x27) and 0x1C3 (old ssid 0x04) are both hits, so both
        take the smaller old ssid 0x04.  Values are never sampled from the DUT.

    Completion obligation
        For each registered field one paired sampling/effect comparison, then
        after edge N+6 query the LFST clear and read back the SSIT write to
        retire both in-flight effects; observe two idle edges with no extra
        response.  Same-edge issue of csr/update/store uses issue_composite,
        never three separate edges.
    """

    addr_ld = 0x0A5       # folds to 0x27
    partner_ld = 0x0E4    # folds to 0x27 as well, distinct address
    addr_st = 0x1C3       # folds to 0x04
    partner_st = 0x182    # folds to 0x04 as well, distinct address
    lfst_q = 0x07         # group that keeps its item (control)
    lfst_q_item = (0, 0, 0x0A)
    lfst_s = 0x12         # group whose matching item the store clear drops
    lfst_s_item = (0, 0, 0x05)
    assert folded_pc_ssid(addr_ld) == 0x27
    assert folded_pc_ssid(partner_ld) == 0x27
    assert folded_pc_ssid(addr_st) == 0x04
    assert folded_pc_ssid(partner_st) == 0x04
    assert len({addr_ld, partner_ld, addr_st, partner_st}) == 4

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Seed the two SSIT addresses with known old ssids.  Both pairs are first
    # allocations, so they stay strict=0 and give an unambiguous merge target.
    await env.update(valid=1, ldpc=addr_ld, stpc=partner_ld)
    await env.advance(5)
    view = _ssit_read(await env.read(lane=0, ren=1, raddr=addr_ld), 0)
    assert view["valid"] == 1 and view["ssid"] == 0x27 and view["strict"] == 0

    await env.update(valid=1, ldpc=addr_st, stpc=partner_st)
    await env.advance(5)
    view = _ssit_read(await env.read(lane=0, ren=1, raddr=addr_st), 0)
    assert view["valid"] == 1 and view["ssid"] == 0x04 and view["strict"] == 0

    # Seed two LFST groups: Q keeps a hit item, S holds the item the registered
    # store-issue below must clear.
    await env.dispatch(lane=0, valid=1, isstore=1, ssid=lfst_q,
                       first_flag=lfst_q_item[0], second_flag=lfst_q_item[1],
                       value=lfst_q_item[2])
    await env.advance(2)
    await env.dispatch(lane=0, valid=1, isstore=1, ssid=lfst_s,
                       first_flag=lfst_s_item[0], second_flag=lfst_s_item[1],
                       value=lfst_s_item[2])
    await env.advance(2)

    confirm_q = await env.dispatch(lane=0, valid=1, isstore=0, ssid=lfst_q,
                                   first_flag=0, second_flag=0, value=0)
    _assert_hit(confirm_q.response.results[0], lfst_q_item)
    confirm_s = await env.dispatch(lane=0, valid=1, isstore=0, ssid=lfst_s,
                                   first_flag=0, second_flag=0, value=0)
    _assert_hit(confirm_s.response.results[0], lfst_s_item)

    # Edge N: CSR, update, store-issue and a direct dispatch query together.
    composite = await env.issue_composite([
        ("csr", {"lvpred_disable": 1, "no_spec_load": 0,
                 "storeset_wait_store": 0, "lvpred_timeout": 0}),
        ("update", {"valid": 1, "ldpc": addr_ld, "stpc": addr_st}),
        ("store", {"lane": 0, "valid": 1, "ssid": lfst_s,
                   "first_flag": lfst_s_item[0], "second_flag": lfst_s_item[1],
                   "value": lfst_s_item[2], "store_set_hit": 1}),
        ("dispatch", {"lane": 0, "valid": 1, "isstore": 0, "ssid": lfst_q,
                      "first_flag": 0, "second_flag": 0, "value": 0}),
    ])
    resp_n = composite.accept.snapshot.dispatch_resp(0)
    old_cfg_wait = dispatch_wait(hit=True, req_valid=1, isstore=0,
                                 storeset_wait_store=0, lvpred_disable=0,
                                 no_spec_load=0)
    assert old_cfg_wait == 1
    assert resp_n.should_wait == old_cfg_wait
    assert (resp_n.sqidx.first_flag, resp_n.sqidx.second_flag,
            resp_n.sqidx.value) == lfst_q_item

    # Edge N+1: the registered lvpred_disable=1 trims shouldWait.
    q_next = await env.dispatch(lane=0, valid=1, isstore=0, ssid=lfst_q,
                                first_flag=0, second_flag=0, value=0)
    new_cfg_wait = dispatch_wait(hit=True, req_valid=1, isstore=0,
                                 storeset_wait_store=0, lvpred_disable=1,
                                 no_spec_load=0)
    assert new_cfg_wait == 0
    assert q_next.response.results[0]["should_wait"] == new_cfg_wait

    # Restore lvpred_disable=0 (the trim was already observed on N+1) so the
    # later store-clear query is a genuine hit probe.
    await env.set_csr(lvpred_disable=0, no_spec_load=0,
                      storeset_wait_store=0, lvpred_timeout=0)
    await env.advance(1)  # let the registered restore take effect

    # Edge N+4 read of 0x0A5: response on N+5 must already carry the new ssid.
    late = _ssit_read(await env.read(lane=0, ren=1, raddr=addr_ld), 0)
    assert late["valid"] == 1
    assert late["ssid"] == 0x04  # both-hit merge keeps the smaller old ssid
    assert late["strict"] == 0   # load/store folds differ: no strict train

    # After edge N+6 the store clear must have dropped S; Q is the live control.
    s_query = await env.dispatch(lane=0, valid=1, isstore=0, ssid=lfst_s,
                                 first_flag=0, second_flag=0, value=0)
    _assert_miss(s_query.response.results[0])
    q_query = await env.dispatch(lane=0, valid=1, isstore=0, ssid=lfst_q,
                                 first_flag=0, second_flag=0, value=0)
    _assert_hit(q_query.response.results[0], lfst_q_item)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 3


@pytest.mark.scenario("S-TOPREG-DIRECT")
async def test_template_topreg_direct_paths_act_on_same_edge(env):
    """S-TOPREG-DIRECT (R-TOP-REG, category T0-TOP-REG, domain D3).

    Legal stimulus (producer encoding / precondition)
        On edge N:
        * io_sqRedirectPtr_valid=1, bits_first_flag=0, bits_second_flag=0,
          bits_value=6_h08;
        * io_dispatchLFSTio_req_0_valid=1, bits_isstore=1, bits_ssid=6_h21,
          bits_sqIdx={0,0,6_h0B};
        * io_mdpFoldPcVecVld_0=1, io_mdpFlodPcVec_0=10_h155.
        On edge N+1 the redirect and the dispatch request are withdrawn.

    Independent expectation (oracle)
        Input history plus the documented direct/registered split (P-TOP-REG):
        * the dispatch resp for req_0 is combinational and is sampled on the
          same edge N (no extra register stage);
        * the redirect acts on edge N, so a query of the affected ssid on edge
          N+1 already reflects the cleared set;
        * io_ssit2Rename_0_* for 10_h155 is sampled one edge after the ren edge,
          i.e. on edge N+1.
        The surviving redirect set comes from ``env/model.py:redirect_clears``
        (0x04 survives, 0x08 is cleared) and the SSIT value from the recorded
        update history, never from the DUT outputs.

    Completion obligation
        Sample the req_0 resp exactly once on the same edge; query the affected
        ssid on edge N+1 and compare it field by field with the ring model;
        sample the SSIT result once on edge N+1.  After withdrawal, two idle
        edges must show no residual response.
    """

    redirect_group = 0x33
    surviving_item = (0, 0, 0x04)
    cleared_item = (0, 0, 0x08)
    dispatch_group = 0x21
    dispatch_item = (0, 0, 0x0B)
    ssit_addr = 0x155
    ssit_partner = 0x114
    assert folded_pc_ssid(ssit_addr) == 0x10
    assert folded_pc_ssid(ssit_partner) == 0x10
    assert ssit_addr != ssit_partner

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Seed the SSIT entry the direct read port must return one edge later.
    await env.update(valid=1, ldpc=ssit_addr, stpc=ssit_partner)
    await env.advance(5)
    view = _ssit_read(await env.read(lane=0, ren=1, raddr=ssit_addr), 0)
    assert view["valid"] == 1 and view["ssid"] == 0x10 and view["strict"] == 0

    # Seed two LFST items into one group so the redirect keeps the older one
    # (0x04) and clears the newer one (0x08) by the documented ring rule.
    await env.dispatch(lane=0, valid=1, isstore=1, ssid=redirect_group,
                       first_flag=surviving_item[0],
                       second_flag=surviving_item[1],
                       value=surviving_item[2])
    await env.advance(2)
    await env.dispatch(lane=0, valid=1, isstore=1, ssid=redirect_group,
                       first_flag=cleared_item[0],
                       second_flag=cleared_item[1],
                       value=cleared_item[2])
    await env.advance(2)
    confirm = await env.dispatch(lane=0, valid=1, isstore=0,
                                 ssid=redirect_group, first_flag=0,
                                 second_flag=0, value=0)
    _assert_hit(confirm.response.results[0], cleared_item, valid_items=2)

    # Edge N: redirect, dispatch and SSIT read all on the same direct edge.
    composite = await env.issue_composite([
        ("redirect", {"valid": 1, "first_flag": 0, "second_flag": 0,
                      "value": 0x08}),
        ("dispatch", {"lane": 0, "valid": 1, "isstore": 1,
                      "ssid": dispatch_group,
                      "first_flag": dispatch_item[0],
                      "second_flag": dispatch_item[1],
                      "value": dispatch_item[2]}),
        ("read", {"lane": 0, "ren": 1, "raddr": ssit_addr}),
    ])
    resp_n = composite.accept.snapshot.dispatch_resp(0)
    direct_wait = dispatch_wait(hit=False, req_valid=1, isstore=1,
                                storeset_wait_store=0, lvpred_disable=0,
                                no_spec_load=0)
    assert direct_wait == 0
    assert resp_n.should_wait == direct_wait

    # Edge N+1: query the affected ssid (survivor only) and sample the SSIT
    # result registered by the read issued on N.
    g_next = await env.dispatch(lane=0, valid=1, isstore=0, ssid=redirect_group,
                                first_flag=0, second_flag=0, value=0)
    _assert_hit(g_next.response.results[0], surviving_item)
    ssit_at_n1 = g_next.accept.snapshot.ssit(0)
    assert ssit_at_n1.valid == 1
    assert ssit_at_n1.ssid == 0x10
    assert ssit_at_n1.strict == 0

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 2