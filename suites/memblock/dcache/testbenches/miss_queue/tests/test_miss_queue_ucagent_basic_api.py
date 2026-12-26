"""Basic real-DUT transaction API scenarios."""

import pytest

from suites.memblock.dcache.testbenches.miss_queue.env.ucagent import (
    M_XRD,
    TL_ACQUIRE_BLOCK,
    block_addr,
    channel_of,
    dcache_alias,
)


def chronological_trace(result):
    return [
        snap
        for pair in zip(result["pre"], result["snaps"])
        for snap in pair
    ]


def acquire_pulses(result):
    trace = chronological_trace(result)
    pulses = []
    active = [False, False]
    for index, snap in enumerate(trace):
        for channel in range(2):
            valid = bool(snap["acquire"][channel]["valid"])
            if valid and not active[channel]:
                pulses.append({
                    "channel": channel,
                    "start": index,
                    "field_snapshot": snap["acquire"][channel],
                })
            active[channel] = valid
    return trace, pulses


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-ACQUIRE")
async def test_alloc_acquire_fields_and_side_effects(uca_miss_queue_env, ut_check):
    """Accept one legal load miss and check its unique first Acquire."""
    paddr = 0x8123
    vaddr = 0x24680
    source = 5
    req_id = 17

    await uca_miss_queue_env.reset()
    result = await uca_miss_queue_env.enqueue(
        port=0,
        paddr=paddr,
        vaddr=vaddr,
        cmd=M_XRD,
        source=source,
        req_id=req_id,
        wait_cycles=4,
        tail_cycles=3,
    )

    trace, pulses = acquire_pulses(result)
    accepted_on = result["accepted_on"]
    assert accepted_on is not None
    assert len(pulses) == 1, f"acquire pulses={pulses} ready={result['ready_history']}"

    pulse = pulses[0]
    schedule_index = 2 * accepted_on + 1
    assert pulse["start"] - schedule_index <= 1, (
        f"Acquire started too late: accepted_on={accepted_on} "
        f"pulse_start={pulse['start']} schedule_index={schedule_index}"
    )

    observed = pulse["field_snapshot"]
    expected_fields = {
        "channel": channel_of(paddr),
        "opcode": TL_ACQUIRE_BLOCK,
        "size": 6,
        "address": block_addr(paddr),
        "source": 0,
        "alias": dcache_alias(vaddr),
        "vaddr": vaddr >> 6,
    }
    actual_fields = {
        "channel": pulse["channel"],
        "opcode": observed["opcode"],
        "size": observed["size"],
        "address": observed["address"],
        "source": observed["source"],
        "alias": observed["alias"],
        "vaddr": observed["vaddr"],
    }
    ut_check("M-ALLOC-FIELDS", expected=expected_fields, actual=actual_fields)
    assert observed["ready"] == 1

    other_valid = any(
        snap["acquire"][channel]["valid"]
        for snap in trace
        for channel in range(2)
        if channel != pulse["channel"]
    )
    quiet_after = all(
        snap["acquire"][channel]["valid"] == 0
        for snap in trace[pulse["start"] + 2:]
        for channel in range(2)
    )
    side_effects = {
        "accepted": bool(result["accepted"]),
        "acquire_pulses": len(pulses),
        "other_channel_valid": other_valid,
        "quiet_after": quiet_after,
    }
    expected_side_effects = {
        "accepted": True,
        "acquire_pulses": 1,
        "other_channel_valid": False,
        "quiet_after": True,
    }
    ut_check(
        "M-ALLOC-SIDE-EFFECT",
        expected=expected_side_effects,
        actual=side_effects,
    )
