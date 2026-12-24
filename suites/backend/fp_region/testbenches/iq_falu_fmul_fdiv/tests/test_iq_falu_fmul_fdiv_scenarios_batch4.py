"""Comprehensive per-scenario cases, batch 4: multi-port wakeup and wakeup miss."""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.scenarios import collect_valid, make_request, not_ready_request, rob_values


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-04")
async def test_scenario_wake_04_multi_port_same_edge_merge(iq_falu_fmul_fdiv__env):
    """S-WAKE-04 (R-WAKEUP): same-edge multi-port wakeup merges by OR.

    Legal stimulus: one entry holds all three float sources not ready; on one edge
    three fpWbM2 ports hit sources 0/1/2 respectively and an fpWbM4 port hits
    source 2 as well (the entry is FMA-class so the M4 path applies).  Independent
    expected: every hit source becomes ready by port OR, so the entry issues
    exactly once; the entry is not double-counted or released spuriously.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = make_request("mp", robIdx_value=0x11, pdest=0x31,
                               fuType=(1 << 12), opcode=(1 << 5),
                               psrc_0=0x60, psrc_1=0x61, psrc_2=0x62,
                               srcState_0=0, srcState_1=0, srcState_2=0)
        env.issue_monitor.clear()
        await env.request(request)
        await env.wait(1)
        assert collect_valid(env) == [], "all sources not ready at first"

        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x60)
        env.pin_bank.set_wakeup("fpWbM2Vec", 1, wen=1, pdest=0x61)
        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x62)
        env.pin_bank.set_wakeup("fpWbM4Vec", 0, wen=1, pdest=0x62, is_load=0)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 2)
        env.pin_bank.clear_wakeup("fpWbM4Vec", 0)
        await env.wait(3)

        fired = collect_valid(env)
        assert rob_values(fired) == [0x11]
        assert env.current_occupancy() == 1


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-05")
async def test_scenario_wake_05_no_matching_pdest(iq_falu_fmul_fdiv__env):
    """S-WAKE-05 (R-WAKEUP): a non-matching wakeup leaves the source unchanged.

    Legal stimulus: a live entry holds source 0 not ready; an fpWbM2 beat with
    ``wen=1`` and a ``pdest`` equal to none of the entry's ``psrc`` values is
    driven.  Independent expected: the source stays not ready, the entry is not
    released and no issue appears in a bounded window; a subsequent matching wake
    proves the entry was otherwise issuable.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = not_ready_request("nm", 0x21, pdest=0x41)
        env.issue_monitor.clear()
        await env.request(request)
        await env.wait(1)

        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x7F)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        await env.wait(3)
        assert env.current_occupancy() == 1
        assert collect_valid(env) == [], "missed wakeup must not issue the entry"

        env.issue_monitor.clear()
        env.pin_bank.set_wakeup("fpWbM2Vec", 1, wen=1, pdest=0x60)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 1)
        await env.wait(3)
        assert rob_values(collect_valid(env)) == [0x21]
