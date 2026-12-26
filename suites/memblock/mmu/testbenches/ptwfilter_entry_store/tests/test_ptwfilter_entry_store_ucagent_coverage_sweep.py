"""Directed native-coverage sweep for PTWFilterEntry_2.

These tests use only legal transactions through the public environment API and
rely on the environment's per-cycle independent model comparison.  They widen
stimulus diversity (full-width vpn/s2xlate/attribute values across all eight
slots, CSR full-width toggles, response field toggles, and cross-lane duplicate
matching at high slot indices) so that reachable native line/branch/toggle
points are actually exercised by the real DUT.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent import CycleInputs, PTWResponse, TLBRequest

ALL38 = (1 << 38) - 1
ALL35 = (1 << 35) - 1


def _handshakes(observations):
    return [
        (obs.snapshot.vpn, obs.snapshot.s2xlate)
        for obs in observations
        if obs.snapshot.valid == 1 and obs.inputs.ready == 1
    ]


@pytest.mark.api
async def test_native_toggle_sweep(uca_ptwfilter_entry_store_env):
    """Toggle full-width CSR/vpn/attr/response bits and all sent flags."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()

    # CSR full-width 0 -> all-ones -> 0 toggles every bit both directions.
    await env.cycle(
        CycleInputs(satp_asid=0xFFFF, vsatp_asid=0xFFFF, hgatp_vmid=0xFFFF)
    )
    await env.cycle(
        CycleInputs(satp_asid=0x0000, vsatp_asid=0x0000, hgatp_vmid=0x0000)
    )

    # Three fill rounds across all eight slots with complementary vpn bits and
    # alternating s2xlate/getGpa/fromHwPrefetch values.
    rounds = (
        dict(base=ALL38, s2xlate=0, getGpa=1, prefetch=0, issue=True),
        dict(base=0, s2xlate=3, getGpa=0, prefetch=1, issue=False),
        dict(base=ALL38, s2xlate=0, getGpa=1, prefetch=0, issue=False),
    )

    for round_index, spec in enumerate(rounds):
        if round_index > 0:
            # Round 1 follows the reset cycle that already cleared occupancy;
            # rounds after a full fill are cleared with flush.
            await env.cycle(CycleInputs(flush=1))
        keys = [
            TLBRequest(
                vpn=(spec["base"] ^ i) if spec["base"] == ALL38 else i,
                s2xlate=spec["s2xlate"],
                getGpa=spec["getGpa"],
                fromHwPrefetch=spec["prefetch"],
            )
            for i in range(8)
        ]
        accepted = []
        for i, key in enumerate(keys):
            lane = 0 if i < 4 else 1
            outcome = await env.offer_request(key, lane=lane, ready=0)
            assert outcome.accepted is True
            assert outcome.slot == i
            accepted.append(outcome.slot)
        assert accepted == list(range(8))

        if spec["issue"]:
            observations = []
            for _ in range(8):
                observations.append(await env.cycle(CycleInputs(ready=1)))
            assert _handshakes(observations) == [key.key for key in keys]
            # Reset clears the sent flags (sent_i 1 -> 0) and occupancy.
            await env.cycle(CycleInputs(reset=1))

    # Final flush clears round-2 occupancy.
    await env.cycle(CycleInputs(flush=1))

    # Drive every response field to all-ones then all-zeros while no entries
    # are stored, toggling response input ports and tag comparators safely.
    resp_ones = PTWResponse(
        s2xlate=3,
        s1_entry_tag=ALL35,
        s1_entry_asid=0xFFFF,
        s1_entry_vmid=0x3FFF,
        s1_entry_n=1,
        s1_entry_perm_g=1,
        s1_entry_level=3,
        s1_addr_low=7,
        s1_valididx=0xFF,
        s2_entry_tag=ALL38,
        s2_entry_vmid=0x3FFF,
        s2_entry_n=1,
        s2_entry_level=3,
    )
    resp_zeros = PTWResponse(s2xlate=0)
    first = await env.send_response(resp_ones, ready=0)
    second = await env.send_response(resp_zeros, ready=0)
    assert first.returned == 0 and second.returned == 0

    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-CROSS-LANE-DUP")
async def test_alloc_cross_lane_dup_high_slots(uca_ptwfilter_entry_store_env):
    """Cross-lane duplicates matching lane slots 2/3 and 6 are suppressed.

    The original cross-lane test only duplicated the first slot of each lane;
    this case fills both lanes and duplicates the lane-0 slots 2 and 3 from
    lane 1 and the lane-1 slot 6 from lane 0.  Confirmed R-ALLOC requires a
    single global dedup on (vpn, s2xlate) with the original key handshaking
    exactly once.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)

    lane0_keys = [
        TLBRequest(vpn=0x10100 + i * 0x1000, s2xlate=0, getGpa=i & 1)
        for i in range(4)
    ]
    lane1_keys = [
        TLBRequest(vpn=0x50100 + i * 0x1000, s2xlate=0, getGpa=i & 1)
        for i in range(4)
    ]

    accepted_slots = []
    for i, key in enumerate(lane0_keys):
        outcome = await env.offer_request(key, lane=0, ready=0)
        assert outcome.accepted is True and outcome.slot == i
        accepted_slots.append(outcome.slot)
    for i, key in enumerate(lane1_keys):
        outcome = await env.offer_request(key, lane=1, ready=0)
        assert outcome.accepted is True and outcome.slot == 4 + i
        accepted_slots.append(outcome.slot)
    assert accepted_slots == list(range(8))

    dup_lane1_slot2 = await env.offer_request(
        TLBRequest(vpn=lane0_keys[2].vpn, s2xlate=0), lane=1, ready=0
    )
    dup_lane1_slot3 = await env.offer_request(
        TLBRequest(vpn=lane0_keys[3].vpn, s2xlate=0), lane=1, ready=0
    )
    dup_lane0_slot6 = await env.offer_request(
        TLBRequest(vpn=lane1_keys[2].vpn, s2xlate=0), lane=0, ready=0
    )
    dup_lane0_slot7 = await env.offer_request(
        TLBRequest(vpn=lane1_keys[3].vpn, s2xlate=0), lane=0, ready=0
    )

    for dup in (
        dup_lane1_slot2,
        dup_lane1_slot3,
        dup_lane0_slot6,
        dup_lane0_slot7,
    ):
        assert dup.duplicate is True
        assert dup.accepted is False
        assert dup.overflow is False

    observations = []
    for _ in range(8):
        observations.append(await env.cycle(CycleInputs(ready=1)))
    assert _handshakes(observations) == [
        key.key for key in lane0_keys + lane1_keys
    ]

    await env.cycle(CycleInputs(flush=1))
    status = await env.finish()
    assert status["outstanding"] == 0
