"""Basic transaction-API functional tests against the real TLBFA_1 DUT.

Each node drives a legal request through issue/accept/receive/finish, compares
the first response beat against the independent checker expectations, and
closes with a bounded finish check.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.coverage import (
    sample_clear,
    sample_cold,
    sample_reset,
    sample_response_timing,
    sample_sector,
)
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import (
    MINIMAL_SECTOR_WRITE,
    expected_minimal_cold_miss,
    expected_minimal_sector_hit,
    leaf_entry_from_write,
    minimal_legal_sector_read,
)
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.transactions import ReadRequest, SfenceRequest, WriteRequest

HIT_WRITE = WriteRequest(
    way_idx=5,
    s2xlate=0,
    s1_tag=0x2468,
    s1_asid=0,
    s1_level=0,
    s1_n=0,
    s1_ppn=0x34560 >> 3,
    s1_ppn_low=(1, 2, 5, 4, 6, 7, 0, 3),
    s1_valididx=0xFF,
    s1_v=1,
    s1_perm_r=1,
    s1_perm_w=1,
    s1_perm_x=1,
    s1_perm_a=1,
    s1_perm_d=1,
    s1_perm_u=1,
    s1_perm_g=0,
    s1_pf=0,
    s1_af=1,
    s1_pbmt=1,
    s2_pbmt=2,
    s2_gpf=1,
    s2_gaf=0,
    s2_perm_d=1,
    s2_perm_a=1,
    s2_perm_x=0,
    s2_perm_w=0,
    s2_perm_r=1,
)

RESET_WRITE_A = replace(HIT_WRITE, way_idx=0)
RESET_WRITE_B = replace(
    HIT_WRITE,
    way_idx=47,
    s1_tag=0x2469,
    s1_ppn=0x20008 >> 3,
    s1_ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
    s1_pbmt=2,
)


@pytest.mark.api
@pytest.mark.scenario("S-COLD-PERLANE")
@pytest.mark.asyncio
async def test_api_cold_perlane(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    for lane, vpn in enumerate((0x12342, 0x12340, 0x7FFFF, 0x0)):
        tx = env.issue_read(ReadRequest(lane=lane, vpn=vpn))
        assert not tx.accepted
        batch = await env.accept()
        assert batch.read_lanes == (lane,)
        assert tx.accepted_cycle == batch.cycle
        assert tx.response_cycle == batch.cycle
        response = await env.receive(tx)
        assert response.lane == lane
        assert response.width("hit") == 1
        env.check_response(
            "M-COLD-PERLANE", lane, response, expected_minimal_cold_miss()
        )
        sample_cold(lane, "perlane", "request")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-COLD-ALL4")
@pytest.mark.asyncio
async def test_api_cold_all4(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    requests = [
        ReadRequest(lane=0, vpn=0x12342),
        ReadRequest(lane=1, vpn=0x12343),
        ReadRequest(lane=2, vpn=0x7FFFF),
        ReadRequest(lane=3, vpn=0x2AAAAAA),
    ]
    txs = env.issue_read_many(requests)
    assert all(not tx.accepted for tx in txs)
    batch = await env.accept()
    assert batch.read_lanes == (0, 1, 2, 3)
    responses = await env.receive_many(txs)
    for lane, response in enumerate(responses):
        assert response.lane == lane
        assert response.width("hit") == 1
        env.check_response(
            "M-COLD-ALL4", lane, response, expected_minimal_cold_miss()
        )
        sample_cold(lane, "all4", "request")
    bubble = await env.step_cycle()
    assert bubble.request_lanes == ()
    for lane in range(4):
        with pytest.raises(KeyError):
            bubble.response(lane)
        sample_cold(lane, "all4", "bubble")
        sample_response_timing(lane, "bubble_after_request")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FIXED1")
@pytest.mark.asyncio
async def test_api_resp_fixed1(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    write_tx = env.issue_write(HIT_WRITE)
    write_batch = await env.accept()
    assert write_batch.write_accepted is True
    assert write_tx.accepted_cycle == write_batch.cycle
    entries = [leaf_entry_from_write(HIT_WRITE)]
    for lane in range(4):
        request = ReadRequest(lane=lane, vpn=0x12342)
        tx = env.issue_read(request)
        batch = await env.accept()
        assert batch.read_lanes == (lane,)
        assert tx.response_cycle == batch.cycle
        response = await env.receive(tx)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == 1
        assert expected["ppn_0"] == 0x34565
        env.check_response("M-RESP-FIXED1", lane, response, expected)
        with pytest.raises(RuntimeError):
            await env.receive(tx)
        sample_response_timing(lane, "request_response")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RESP-BUBBLE")
@pytest.mark.asyncio
async def test_api_resp_bubble(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    write_tx = env.issue_write(HIT_WRITE)
    await env.accept()
    assert write_tx.accepted
    entries = [leaf_entry_from_write(HIT_WRITE)]
    for lane in range(4):
        request = ReadRequest(lane=lane, vpn=0x12342)
        tx = env.issue_read(request)
        batch = await env.accept()
        assert batch.read_lanes == (lane,)
        response = await env.receive(tx)
        env.check_response(
            "M-RESP-BUBBLE",
            lane,
            response,
            env.expected_for(entries, request),
        )
        sample_response_timing(lane, "request_response")
        bubble = await env.step_cycle()
        assert bubble.request_lanes == ()
        with pytest.raises(KeyError):
            bubble.response(lane)
        assert tx.completed
        sample_response_timing(lane, "bubble_after_request")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-LEAF")
@pytest.mark.asyncio
async def test_api_sector_leaf(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3)
    write_tx = env.issue_write(MINIMAL_SECTOR_WRITE)
    write_batch = await env.accept()
    assert write_batch.write_accepted is True
    assert write_tx.accepted_cycle == write_batch.cycle
    entries = [leaf_entry_from_write(MINIMAL_SECTOR_WRITE)]
    fixed = expected_minimal_sector_hit()
    assert fixed["ppn_0"] == 0x34565
    for lane in range(4):
        request = minimal_legal_sector_read(lane=lane, vpn=0x12342)
        assert env.expected_for(entries, request) == fixed
        tx = env.issue_read(request)
        batch = await env.accept()
        assert batch.read_lanes == (lane,)
        assert tx.response_cycle == batch.cycle
        response = await env.receive(tx)
        assert response.width("ppn_0") == 36
        env.check_response("M-SECTOR-HIT", lane, response, fixed)
        env.check_response("M-SECTOR-FIELDS", lane, response, fixed)
        sample_sector(lane, 2, "bit2_only", "selected_hit", "leaf")
    for lane in range(4):
        request = minimal_legal_sector_read(lane=lane, vpn=0x12343)
        assert env.expected_for(entries, request) == {"hit": 0}
        tx = env.issue_read(request)
        await env.accept()
        response = await env.receive(tx)
        env.check_response("M-SECTOR-MISS-UNSEL", lane, response, {"hit": 0})
        sample_sector(lane, 3, "bit2_only", "unselected_miss", "leaf")
    for lane in range(4):
        request = minimal_legal_sector_read(lane=lane, vpn=0x12350)
        assert env.expected_for(entries, request) == {"hit": 0}
        tx = env.issue_read(request)
        await env.accept()
        response = await env.receive(tx)
        env.check_response("M-SECTOR-MISS-UNSEL", lane, response, {"hit": 0})
        sample_sector(lane, 0, "bit2_only", "unselected_miss", "leaf")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RESET-CLEAR")
@pytest.mark.asyncio
async def test_api_reset_clear(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    for write in (RESET_WRITE_A, RESET_WRITE_B):
        write_tx = env.issue_write(write)
        write_batch = await env.accept()
        assert write_batch.write_accepted is True
        assert write_tx.accepted_cycle == write_batch.cycle
    entries = [
        leaf_entry_from_write(RESET_WRITE_A),
        leaf_entry_from_write(RESET_WRITE_B),
    ]
    baseline = (
        (0, 0x12342, entries[0]),
        (1, 0x1234A, entries[1]),
    )
    for lane, vpn, entry in baseline:
        request = ReadRequest(lane=lane, vpn=vpn)
        tx = env.issue_read(request)
        await env.accept()
        response = await env.receive(tx)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == 1
        env.check_response("M-RESET-CLEAR", lane, response, expected)
        sample_reset(lane, "pre_reset_hit")
    await env.reset()
    post_reset = (
        (0, 0x12342),
        (1, 0x1234A),
        (2, 0x12342),
        (3, 0x1234A),
    )
    for lane, vpn in post_reset:
        request = ReadRequest(lane=lane, vpn=vpn)
        tx = env.issue_read(request)
        batch = await env.accept()
        assert batch.read_lanes == (lane,)
        response = await env.receive(tx)
        env.check_response("M-RESET-CLEAR", lane, response, {"hit": 0})
        sample_reset(lane, "after_reset_miss")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-CLEAR-FENCE")
@pytest.mark.asyncio
async def test_api_clear_fence(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    write_tx = env.issue_write(HIT_WRITE)
    await env.accept()
    assert write_tx.accepted
    entries = [leaf_entry_from_write(HIT_WRITE)]
    for lane in range(4):
        request = ReadRequest(lane=lane, vpn=0x12342)
        tx = env.issue_read(request)
        await env.accept()
        response = await env.receive(tx)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == 1
        env.check_response("M-CLEAR-PRE-HIT", lane, response, expected)
        sample_clear(lane, "pre_fence_hit")
    sfence_tx = env.issue_sfence(SfenceRequest())
    sfence_batch = await env.accept()
    assert sfence_batch.sfence_accepted is True
    assert sfence_tx.accepted_cycle == sfence_batch.cycle
    for lane in range(4):
        request = ReadRequest(lane=lane, vpn=0x12342)
        tx = env.issue_read(request)
        batch = await env.accept()
        assert batch.read_lanes == (lane,)
        response = await env.receive(tx)
        env.check_response("M-CLEAR-POST-MISS", lane, response, {"hit": 0})
        sample_clear(lane, "post_fence_miss")
    await env.finish(timeout_cycles=2, observe_cycles=1)
