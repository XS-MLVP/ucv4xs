"""Replayable constrained-random tests for slice1 legal histories."""

from __future__ import annotations

import random
from collections import Counter

import pytest

try:
    from suites.cache.l2.testbenches.slice1.tests.scenario_support import (
        TX_REQ_FIELDS,
        drain_d_responses,
        initialize,
        perform_miss,
        read_cached_line,
        send_compdata,
        start_miss,
    )
except ImportError:
    from suites.cache.l2.testbenches.slice1.tests.scenario_support import (
        TX_REQ_FIELDS,
        drain_d_responses,
        initialize,
        perform_miss,
        read_cached_line,
        send_compdata,
        start_miss,
    )


def _random_line(rng: random.Random, index: int, *, base: int) -> dict[str, int]:
    """Build a legal 4 KiB-aligned line while keeping unresolved set[9] clear."""
    return {
        "source": rng.randrange(0x20, 0xE0),
        "address": base + index * 0x8000 + rng.randrange(0, 8) * 0x1000,
        "data": rng.getrandbits(256),
    }


def _random_lines(
    rng: random.Random,
    count: int,
    *,
    base: int,
) -> list[dict[str, int]]:
    sources = rng.sample(range(0x20, 0xE0), count)
    lines = [_random_line(rng, index, base=base) for index in range(count)]
    for line, source in zip(lines, sources):
        line["source"] = source
    return lines


@pytest.mark.scenario("S-A-ACCEPT")
@pytest.mark.asyncio
async def test_random_a_accept_identity_stream(
    slice1_env,
    slice1_random_seed,
    ut_check,
) -> None:
    """Unconfirmed diagnostic probe for random A/D data ownership; not random evidence."""
    await initialize(slice1_env)
    rng = random.Random(slice1_random_seed)
    lines = _random_lines(rng, 4, base=0x9000_0000)
    accepted = 0
    matched_responses = 0
    tx_addr_matches = 0
    extra_completion = 0
    flow_error = ""
    try:
        for line in lines:
            result = await perform_miss(
                slice1_env,
                source=line["source"],
                address=line["address"],
                data=line["data"],
                opcode=4,
                req_source=1,
            )
            second = await slice1_env.receive_d(timeout_cycles=20)
            responses = [result["response"], second]
            accepted += int(result["offer"].accepted)
            matched_responses += int(
                all(response.source == line["source"] for response in responses)
                and responses[0].data == line["data"]
            )
            tx_addr_matches += int(
                result["tx_fields"]["tx_req_addr"] == (line["address"] | 0x40)
            )
        try:
            await slice1_env.receive_d(timeout_cycles=4)
            extra_completion = 1
        except TimeoutError:
            pass
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    single_actual = {
        "accepted_count": accepted,
        "matched_responses": matched_responses,
        "tx_addr_matches": tx_addr_matches,
        "extra_completion": extra_completion,
    }
    identity_actual = {
        "distinct_sources": len({line["source"] for line in lines}),
        "distinct_addresses": len({line["address"] for line in lines}),
        "matched_responses": matched_responses,
    }
    if flow_error:
        single_actual["flow_error"] = flow_error
        identity_actual["flow_error"] = flow_error
    ut_check(
        "M-A-SINGLE-ONCE",
        expected={
            "accepted_count": 4,
            "matched_responses": 4,
            "tx_addr_matches": 4,
            "extra_completion": 0,
        },
        actual=single_actual,
    )
    ut_check(
        "M-A-MULTI-IDENTITY",
        expected={
            "distinct_sources": 4,
            "distinct_addresses": 4,
            "matched_responses": 4,
        },
        actual=identity_actual,
    )


async def _held_d_miss(
    slice1_env,
    *,
    source: int,
    address: int,
    data: int,
) -> tuple[dict[str, int], dict[str, int]]:
    """Complete one miss while holding D ready low to capture raw D handshakes."""
    started = await start_miss(
        slice1_env,
        source=source,
        address=address,
        opcode=4,
        size=5,
        req_source=1,
        hold_cycles=1,
    )
    slice1_env.drive_inputs({"d_ready": 0})
    await send_compdata(
        slice1_env,
        txn_id=started["tx_fields"]["tx_req_txn_id"],
        data=data,
        size=5,
    )
    _, first = await slice1_env.wait_for_output(
        "d_valid",
        timeout_cycles=80,
        fields=("d_source", "d_data"),
    )
    await slice1_env.pulse_ready("d_ready", cycles=1)
    _, second = await slice1_env.wait_for_output(
        "d_valid",
        timeout_cycles=80,
        fields=("d_source", "d_data"),
    )
    await slice1_env.pulse_ready("d_ready", cycles=1)
    await slice1_env.receive_d(timeout_cycles=20)
    await slice1_env.receive_d(timeout_cycles=20)
    return first, second


@pytest.mark.scenario("S-A-ACCEPT")
@pytest.mark.asyncio
async def test_directed_sequential_miss_data_identity(slice1_env, ut_check) -> None:
    """Compare immediate and idle-separated sequential misses for data ownership."""
    await initialize(slice1_env)
    immediate = [
        (0x61, 0x9001_0000, 0x1111_0000_0000_0001),
        (0x62, 0x9001_8000, 0x2222_0000_0000_0002),
    ]
    idle_separated = [
        (0x63, 0x9002_0000, 0x3333_0000_0000_0003),
        (0x64, 0x9002_8000, 0x4444_0000_0000_0004),
    ]
    different_tag = [
        (0x65, 0x9004_0000, 0x5555_0000_0000_0005),
        (0x66, 0x9008_0000, 0x6666_0000_0000_0006),
    ]
    immediate_data_matches = 0
    idle_data_matches = 0
    different_tag_matches = 0
    immediate_observed = -1
    idle_observed = -1
    different_tag_observed = -1
    flow_error = ""
    try:
        for index, (source, address, data) in enumerate(immediate):
            first, second = await _held_d_miss(
                slice1_env,
                source=source,
                address=address,
                data=data,
            )
            if index == 1:
                immediate_observed = first["d_data"]
                immediate_data_matches = int(
                    first["d_data"] == data
                    and first["d_source"] == source
                    and second["d_source"] == source
                )
        for index, (source, address, data) in enumerate(idle_separated):
            first, second = await _held_d_miss(
                slice1_env,
                source=source,
                address=address,
                data=data,
            )
            if index == 0:
                await slice1_env.observe_cycles(4)
            else:
                idle_observed = first["d_data"]
                idle_data_matches = int(
                    first["d_data"] == data
                    and first["d_source"] == source
                    and second["d_source"] == source
                )
        for index, (source, address, data) in enumerate(different_tag):
            first, second = await _held_d_miss(
                slice1_env,
                source=source,
                address=address,
                data=data,
            )
            if index == 1:
                different_tag_observed = first["d_data"]
                different_tag_matches = int(
                    first["d_data"] == data
                    and first["d_source"] == source
                    and second["d_source"] == source
                )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    actual = {
        "immediate_data_matches": immediate_data_matches,
        "idle_data_matches": idle_data_matches,
        "different_tag_matches": different_tag_matches,
        "immediate_observed": immediate_observed,
        "idle_observed": idle_observed,
        "different_tag_observed": different_tag_observed,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    ut_check(
        "M-A-MULTI-IDENTITY",
        expected={
            "immediate_data_matches": 1,
            "idle_data_matches": 1,
            "different_tag_matches": 1,
            "immediate_observed": 0x2222_0000_0000_0002,
            "idle_observed": 0x4444_0000_0000_0004,
            "different_tag_observed": 0x6666_0000_0000_0006,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-HIT-READ")
@pytest.mark.asyncio
async def test_random_hit_read_multi_line(
    slice1_env,
    slice1_random_seed,
    ut_check,
) -> None:
    """Unconfirmed diagnostic probe for hit-read data ownership; not random evidence."""
    await initialize(slice1_env)
    rng = random.Random(slice1_random_seed)
    lines = _random_lines(rng, 3, base=0xA000_0000)
    hit_reads = 0
    data_matches = 0
    source_matches = 0
    tx_req_seen = 0
    flow_error = ""
    try:
        for line in lines:
            await perform_miss(
                slice1_env,
                source=line["source"],
                address=line["address"],
                data=line["data"],
                opcode=4,
                req_source=1,
            )
            await slice1_env.receive_d(timeout_cycles=20)
            read_source = line["source"] ^ 0x80
            hit = await read_cached_line(
                slice1_env,
                source=read_source,
                address=line["address"],
                response_beats=2,
            )
            responses = hit["responses"]
            hit_reads += 1
            data_matches += int(
                bool(responses) and responses[0].data == line["data"]
            )
            source_matches += int(
                bool(responses)
                and all(response.source == read_source for response in responses)
            )
            tx_req_seen += hit["tx_req_seen"]
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    data_actual = {
        "hit_reads": hit_reads,
        "data_matches": data_matches,
        "source_matches": source_matches,
    }
    quiet_actual = {
        "hit_reads": hit_reads,
        "tx_req_seen": tx_req_seen,
    }
    if flow_error:
        data_actual["flow_error"] = flow_error
        quiet_actual["flow_error"] = flow_error
    ut_check(
        "M-HIT-READ-DATA",
        expected={
            "hit_reads": 3,
            "data_matches": 3,
            "source_matches": 3,
        },
        actual=data_actual,
    )
    ut_check(
        "M-HIT-READ-NOTX",
        expected={"hit_reads": 3, "tx_req_seen": 0},
        actual=quiet_actual,
    )


@pytest.mark.random
@pytest.mark.scenario("S-MISS-CONCURRENT")
@pytest.mark.asyncio
async def test_random_miss_concurrent_permutations(
    slice1_env,
    slice1_random_seed,
    ut_check,
) -> None:
    """Four random misses drain exactly once under a shuffled RX response order."""
    await initialize(slice1_env)
    rng = random.Random(slice1_random_seed)
    lines = _random_lines(rng, 4, base=0xB000_0000)
    started = []
    responses = []
    response_order = list(range(len(lines)))
    rng.shuffle(response_order)
    flow_error = ""
    try:
        for line in lines:
            started.append(
                await start_miss(
                    slice1_env,
                    source=line["source"],
                    address=line["address"],
                    opcode=4,
                    size=5,
                    req_source=1,
                )
            )
        slice1_env.drive_inputs({"tx_req_ready": 1, "d_ready": 1})
        for index in response_order:
            await send_compdata(
                slice1_env,
                txn_id=started[index]["tx_fields"]["tx_req_txn_id"],
                data=lines[index]["data"],
                size=5,
            )
        responses = await drain_d_responses(
            slice1_env,
            max_responses=16,
            timeout_cycles=40,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    counts = Counter(response.source for response in responses)
    source_counts = {
        f"0x{line['source']:x}": counts.get(line["source"], 0)
        for line in lines
    }
    txn_ids = [
        item["tx_fields"]["tx_req_txn_id"]
        for item in started
        if "tx_fields" in item
    ]
    actual = {
        "started_count": sum(int(item["offer"].accepted) for item in started),
        "distinct_tx_identities": int(len(set(txn_ids)) == len(lines)),
        "response_beat_count": len(responses),
        "source_beat_counts": source_counts,
        "data_matches": int(
            all(
                any(
                    response.source == line["source"]
                    and response.data == line["data"]
                    for response in responses
                )
                for line in lines
            )
        ),
    }
    if flow_error:
        actual["flow_error"] = flow_error
    ut_check(
        "M-MISS-CONC-DRAIN",
        expected={
            "started_count": 4,
            "distinct_tx_identities": 1,
            "response_beat_count": 8,
            "source_beat_counts": {
                f"0x{line['source']:x}": 2
                for line in lines
            },
            "data_matches": 1,
        },
        actual=actual,
    )


@pytest.mark.random
@pytest.mark.scenario("S-TX-RESP-MATCH")
@pytest.mark.asyncio
async def test_random_tx_response_permutation(
    slice1_env,
    slice1_random_seed,
    ut_check,
) -> None:
    """Random TX identities and response order retain per-source payload matching."""
    await initialize(slice1_env)
    rng = random.Random(slice1_random_seed)
    lines = _random_lines(rng, 3, base=0xC000_0000)
    started = []
    responses = []
    response_order = list(range(len(lines)))
    rng.shuffle(response_order)
    flow_error = ""
    try:
        for line in lines:
            started.append(
                await start_miss(
                    slice1_env,
                    source=line["source"],
                    address=line["address"],
                    opcode=4,
                    size=5,
                    req_source=1,
                )
            )
        slice1_env.drive_inputs({"tx_req_ready": 1, "d_ready": 1})
        for index in response_order:
            await send_compdata(
                slice1_env,
                txn_id=started[index]["tx_fields"]["tx_req_txn_id"],
                data=lines[index]["data"],
                size=5,
            )
        responses = await drain_d_responses(
            slice1_env,
            max_responses=12,
            timeout_cycles=40,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    counts = Counter(response.source for response in responses)
    txn_ids = [item["tx_fields"]["tx_req_txn_id"] for item in started]
    actual = {
        "distinct_tx_identities": int(len(set(txn_ids)) == len(lines)),
        "response_beat_count": len(responses),
        "source_beat_counts": {
            f"0x{line['source']:x}": counts.get(line["source"], 0)
            for line in lines
        },
        "data_matches": int(
            all(
                any(
                    response.source == line["source"]
                    and response.data == line["data"]
                    for response in responses
                )
                for line in lines
            )
        ),
    }
    if flow_error:
        actual["flow_error"] = flow_error
    ut_check(
        "M-TX-RESP-MATCH",
        expected={
            "distinct_tx_identities": 1,
            "response_beat_count": 6,
            "source_beat_counts": {
                f"0x{line['source']:x}": 2
                for line in lines
            },
            "data_matches": 1,
        },
        actual=actual,
    )


@pytest.mark.random
@pytest.mark.scenario("S-TX-STABLE")
@pytest.mark.asyncio
async def test_random_tx_backpressure_durations(
    slice1_env,
    slice1_random_seed,
    ut_check,
) -> None:
    """Random legal TX hold lengths preserve valid and every TXREQ payload bit."""
    await initialize(slice1_env)
    rng = random.Random(slice1_random_seed)
    lines = _random_lines(rng, 3, base=0xD000_0000)
    hold_cycles = [rng.randint(1, 7) for _ in lines]
    accepted = 0
    stable_requests = 0
    completion_beats = 0
    flow_error = ""
    try:
        for line, held_count in zip(lines, hold_cycles):
            result = await start_miss(
                slice1_env,
                source=line["source"],
                address=line["address"],
                opcode=4,
                size=5,
                req_source=1,
                hold_cycles=held_count,
            )
            accepted += int(result["offer"].accepted)
            stable_requests += int(
                len(result["tx_hold"]) == held_count
                and all(
                    snapshot["valid"] == 1
                    and all(
                        snapshot[name] == result["tx_fields"][name]
                        for name in TX_REQ_FIELDS
                    )
                    for snapshot in result["tx_hold"]
                )
            )
            await send_compdata(
                slice1_env,
                txn_id=result["tx_fields"]["tx_req_txn_id"],
                data=line["data"],
                size=5,
            )
            await slice1_env.receive_d(timeout_cycles=40)
            await slice1_env.receive_d(timeout_cycles=40)
            completion_beats += 2
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    actual = {
        "accepted_count": accepted,
        "stable_requests": stable_requests,
        "held_cycles": sum(hold_cycles),
        "completion_beats": completion_beats,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    ut_check(
        "M-TX-STABLE",
        expected={
            "accepted_count": 3,
            "stable_requests": 3,
            "held_cycles": sum(hold_cycles),
            "completion_beats": 6,
        },
        actual=actual,
    )
