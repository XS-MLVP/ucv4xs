"""Environment self-checks with independent known answers."""

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.memblock.dcache.testbenches.miss_queue.coverage.ucagent import ALLOC_DEFINITION, alloc_sample_fields
from suites.memblock.dcache.testbenches.miss_queue.env.ucagent import (
    M_XRD,
    TL_ACQUIRE_BLOCK,
    block_addr,
    channel_of,
    dcache_alias,
    merge_store_bytes,
)


def first_acquire(result):
    for snap in result["snaps"] + result["pre"]:
        for ch in range(2):
            if snap["acquire"][ch]["valid"]:
                return ch, snap["acquire"][ch]
    return None


@pytest.mark.selftest
@pytest.mark.envcheck
def test_independent_store_ledger_positive_and_single_byte_control():
    background = int.from_bytes(bytes([0x5A] * 64), "little")
    stores = [(0xAA, 0x1), (0xBB00, 0x2)]
    expected = merge_store_bytes(background, stores)
    assert expected & 0xFFFF == 0xBBAA
    Scoreboard("store-ledger").check(expected=expected, actual=expected)
    wrong = expected ^ (0xFF << 8)
    with pytest.raises(ScoreboardMismatch, match="store-ledger"):
        Scoreboard("store-ledger").check(expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_sampling_is_reported_separately_from_comparison():
    group = ALLOC_DEFINITION.instantiate("envcheck.alloc", capture=False)
    assert group.point_coverage("kind") == 0.0
    group.sample(
        alloc_sample_fields(M_XRD, False, 0, False, 0, 0),
        details=False,
    )
    assert group.point_coverage("kind") > 0.0
    assert group.point_coverage("channel") > 0.0
    assert group.report()["coverage"] > 0.0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_drives_query_and_samples_acquire(uca_miss_queue_env):
    paddr = 0x8000
    vaddr = 0x1000
    await uca_miss_queue_env.reset()
    result = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD, source=0, req_id=3
    )
    first_pre = result["pre"][0]
    first_post = result["snaps"][0]
    assert result["accepted"] is True, (
        f"ready_history={result['ready_history']} "
        f"pre_ready={first_pre['query_ready']} "
        f"pre_valid={first_pre['query_valid']} "
        f"pre_wbq={first_pre['wbq_block']} "
        f"post_ready={first_post['query_ready']} "
        f"post_valid={first_post['query_valid']}"
    )
    acquire = first_acquire(result)
    assert acquire is not None, "accepted load produced no visible Acquire"
    ch, observed = acquire
    expected = {
        "channel": channel_of(paddr),
        "opcode": TL_ACQUIRE_BLOCK,
        "size": 6,
        "address": block_addr(paddr),
        "alias": dcache_alias(vaddr),
        "vaddr": vaddr >> 6,
    }
    actual = {
        "channel": ch,
        "opcode": observed["opcode"],
        "size": observed["size"],
        "address": observed["address"],
        "alias": observed["alias"],
        "vaddr": observed["vaddr"],
    }
    uca_miss_queue_env.check("load-acquire", expected=expected, actual=actual)
    assert observed["source"] == 0

    wrong = dict(actual)
    wrong["address"] ^= 0x40
    with pytest.raises(ScoreboardMismatch, match="load-acquire"):
        uca_miss_queue_env.check("load-acquire", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_accept_timeout_is_bounded_and_retry_completes(uca_miss_queue_env):
    paddr = 0x9000
    vaddr = 0x2000
    await uca_miss_queue_env.reset()
    rejected = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD, source=0, req_id=4,
        wbq_block=1, wait_cycles=1,
    )
    assert rejected["accepted"] is False
    assert first_acquire(rejected) is None

    accepted = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD, source=0, req_id=4,
        wbq_block=0, wait_cycles=1,
    )
    assert accepted["accepted"] is True
    assert first_acquire(accepted) is not None
