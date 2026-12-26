"""Batch 1 real-DUT scenario implementations."""

import pytest

from suites.memblock.dcache.testbenches.miss_queue.env.ucagent import (
    M_XA_ADD,
    M_XRD,
    M_XWR,
    TL_ACQUIRE_BLOCK,
    TL_ACQUIRE_PERM,
    TL_GRANT_DATA,
    beat_pattern,
    block_addr,
    channel_of,
    dcache_alias,
    line_from_beats,
    merge_store_bytes,
)


def trace_of(result):
    return [
        snap
        for pair in zip(result["pre"], result["snaps"])
        for snap in pair
    ]


def acquire_pulses_in_trace(trace):
    pulses = []
    active = [False, False]
    for index, snap in enumerate(trace):
        for channel in range(2):
            valid = bool(snap["acquire"][channel]["valid"])
            if valid and not active[channel]:
                pulses.append({
                    "channel": channel,
                    "start": index,
                    "fields": snap["acquire"][channel],
                })
            active[channel] = valid
    return pulses


def acquire_pulses(result):
    return acquire_pulses_in_trace(trace_of(result))


def first_acquire_fields(result):
    pulses = acquire_pulses(result)
    if not pulses:
        return None
    pulse = pulses[0]
    fields = dict(pulse["fields"])
    fields["channel"] = pulse["channel"]
    return fields


def first_handled(result, port):
    for snap in trace_of(result):
        entry = snap["resp"][port]
        if entry["handled"]:
            return dict(entry)
    return None


def finish_pulses_in_trace(trace):
    pulses = []
    active = [False, False]
    for index, snap in enumerate(trace):
        for channel in range(2):
            valid = bool(snap["finish"][channel]["valid"])
            if valid and not active[channel]:
                pulses.append({
                    "channel": channel,
                    "start": index,
                    "fields": dict(snap["finish"][channel]),
                })
            active[channel] = valid
    return pulses


def first_valid_snapshot(trace, path):
    node = trace
    for key in path[:-1]:
        node = node[key]
    for snap in trace:
        current = snap
        for key in path:
            current = current[key]
        if current.get("valid"):
            return current
    return None


def first_cmo_acquire(result):
    pulses = acquire_pulses(result)
    if not pulses:
        return None
    pulse = pulses[0]
    fields = dict(pulse["fields"])
    fields["channel"] = pulse["channel"]
    return fields


def check_acquire_pulse_count(pulses, expected_channel, expected_start_max=None):
    if len(pulses) != 1 or pulses[0]["channel"] != expected_channel:
        return False
    if expected_start_max is not None and pulses[0]["start"] > expected_start_max:
        return False
    return True


@pytest.mark.scenario("S-ALLOC-PRIORITY")
async def test_alloc_priority_and_lowest_slot_reuse(uca_miss_queue_env, ut_check):
    addresses = [
        (0x8000, 0x1000),
        (0x8040, 0x1040),
    ]
    await uca_miss_queue_env.reset()
    allocated = []
    for index, (paddr, vaddr) in enumerate(addresses):
        result = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=index, tail_cycles=1,
        )
        fields = first_acquire_fields(result)
        allocated.append({
            "accepted": result["accepted"],
            "source": None if fields is None else fields["source"],
            "address": None if fields is None else fields["address"],
        })

    grant = await uca_miss_queue_env.send_grant_beat(
        channel=channel_of(addresses[0][0]),
        miss_id=0,
        beat_index=0,
        data=beat_pattern(0x11),
        sink=0x21,
    )
    completed = await uca_miss_queue_env.complete(miss_id=0, idle=3)
    retry = await uca_miss_queue_env.enqueue(
        port=0, paddr=0x8080, vaddr=0x1080, cmd=M_XRD,
        source=2, req_id=2, tail_cycles=1,
    )
    retry_fields = first_acquire_fields(retry)
    actual_priority = {
        "allocated": allocated,
        "reuse_accepted": retry["accepted"],
        "reuse_source": None if retry_fields is None else retry_fields["source"],
        "no_duplicate_sources": len({
            item["source"] for item in allocated if item["source"] is not None
        }) == 2,
    }
    expected_priority = {
        "allocated": [
            {"accepted": True, "source": 0, "address": addresses[0][0]},
            {"accepted": True, "source": 1, "address": addresses[1][0]},
        ],
        "reuse_accepted": True,
        "reuse_source": 0,
        "no_duplicate_sources": True,
    }
    ut_check(
        "M-ALLOC-PRIORITY",
        expected=expected_priority,
        actual=actual_priority,
    )
    actual_reuse = {
        "grant_accepted": grant["accepted"],
        "release_completed": completed is not None,
        "accepted": retry["accepted"],
        "source": None if retry_fields is None else retry_fields["source"],
        "address": None if retry_fields is None else retry_fields["address"],
    }
    expected_reuse = {
        "grant_accepted": True,
        "release_completed": True,
        "accepted": True,
        "source": 0,
        "address": 0x8080,
    }
    ut_check("M-ALLOC-REUSE", expected=expected_reuse, actual=actual_reuse)


@pytest.mark.scenario("S-ALLOC-ACQUIRE")
async def test_alloc_port3_load_acquire_fields_and_response(uca_miss_queue_env, ut_check):
    paddr = 0x8180
    vaddr = 0x2180
    source = 3
    req_id = 19
    await uca_miss_queue_env.reset()
    result = await uca_miss_queue_env.enqueue(
        port=3, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=source, req_id=req_id, wait_cycles=4, tail_cycles=3,
    )
    trace = trace_of(result)
    pulses = acquire_pulses(result)
    fields = first_acquire_fields(result)
    handled = first_handled(result, 3)
    actual_fields = {
        "accepted": result["accepted"],
        "port": result["port"],
        "pulses": len(pulses),
        "channel": None if fields is None else fields["channel"],
        "opcode": None if fields is None else fields["opcode"],
        "size": None if fields is None else fields["size"],
        "address": None if fields is None else fields["address"],
        "source": None if fields is None else fields["source"],
        "alias": None if fields is None else fields["alias"],
        "vaddr": None if fields is None else fields["vaddr"],
    }
    expected_fields = {
        "accepted": True,
        "port": 3,
        "pulses": 1,
        "channel": channel_of(paddr),
        "opcode": TL_ACQUIRE_BLOCK,
        "size": 6,
        "address": block_addr(paddr),
        "source": 0,
        "alias": dcache_alias(vaddr),
        "vaddr": vaddr >> 6,
    }
    ut_check("M-ALLOC-FIELDS", expected=expected_fields, actual=actual_fields)
    other_valid = any(
        snap["acquire"][ch]["valid"]
        for snap in trace
        for ch in range(2)
        if ch != channel_of(paddr)
    )
    quiet_after = all(
        snap["acquire"][ch]["valid"] == 0
        for snap in trace[-3:]
        for ch in range(2)
    )
    actual_side_effects = {
        "accepted": result["accepted"],
        "port3_handled": None if handled is None else handled["handled"],
        "port3_id": None if handled is None else handled["id"],
        "acquire_pulses": len(pulses),
        "other_channel_valid": other_valid,
        "quiet_after": quiet_after,
    }
    expected_side_effects = {
        "accepted": True,
        "port3_handled": 1,
        "port3_id": 0,
        "acquire_pulses": 1,
        "other_channel_valid": False,
        "quiet_after": True,
    }
    ut_check(
        "M-ALLOC-SIDE-EFFECT",
        expected=expected_side_effects,
        actual=actual_side_effects,
    )


@pytest.mark.scenario("S-CHANNEL")
async def test_channel_routing_and_idle_channel(uca_miss_queue_env, ut_check):
    cases = [
        (0x8100, 0x1100),
        (0x8140, 0x1140),
    ]
    observed = []
    for paddr, vaddr in cases:
        await uca_miss_queue_env.reset()
        result = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=0, tail_cycles=2,
        )
        trace = trace_of(result)
        pulses = acquire_pulses_in_trace(trace)
        fields = first_acquire_fields(result)
        target = channel_of(paddr)
        observed.append({
            "target": target,
            "pulses": pulses,
            "fields": fields,
            "trace": trace,
            "accepted": result["accepted"],
        })

    actual_route = []
    actual_idle = []
    for item in observed:
        fields = item["fields"]
        actual_route.append({
            "channel": None if fields is None else fields["channel"],
            "address": None if fields is None else fields["address"],
            "source": None if fields is None else fields["source"],
            "pulses_on_target": sum(
                1 for pulse in item["pulses"]
                if pulse["channel"] == item["target"]
            ),
        })
        other = 1 - item["target"]
        actual_idle.append({
            "target": item["target"],
            "other_channel_pulses": sum(
                1 for pulse in item["pulses"]
                if pulse["channel"] == other
            ),
            "target_pulses": sum(
                1 for pulse in item["pulses"]
                if pulse["channel"] == item["target"]
            ),
        })
    expected_route = [
        {"channel": 0, "address": 0x8100, "source": 0, "pulses_on_target": 1},
        {"channel": 1, "address": 0x8140, "source": 0, "pulses_on_target": 1},
    ]
    expected_idle = [
        {"target": 0, "other_channel_pulses": 0, "target_pulses": 1},
        {"target": 1, "other_channel_pulses": 0, "target_pulses": 1},
    ]
    ut_check("M-CHANNEL-ROUTE", expected=expected_route, actual=actual_route)
    ut_check("M-CHANNEL-IDLE", expected=expected_idle, actual=actual_idle)


@pytest.mark.scenario("S-MERGE-WINDOW")
async def test_merge_window_accept_closed_and_alias(uca_miss_queue_env, ut_check):
    paddr = 0x8200
    vaddr = 0x2000
    alias_vaddr = vaddr ^ (1 << 12)
    assert dcache_alias(alias_vaddr) != dcache_alias(vaddr)
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=0, req_id=0, tail_cycles=1,
    )
    first_fields = first_acquire_fields(first)
    merge = await uca_miss_queue_env.enqueue(
        port=1, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=0, req_id=1, tail_cycles=1,
    )
    handled = first_handled(merge, 1)
    actual_accept = {
        "first_accepted": first["accepted"],
        "first_source": None if first_fields is None else first_fields["source"],
        "merge_accepted": merge["accepted"],
        "handled": None if handled is None else handled["handled"],
        "entry_id": None if handled is None else handled["id"],
        "new_acquire_pulses": len(acquire_pulses(merge)),
    }
    uca_miss_queue_env.coverage.sample_merge(
        before_grant=True,
        alias_match=True,
        accepted=bool(merge["accepted"]),
        multi_port=False,
        store_merge_stage="non_store",
    )
    expected_accept = {
        "first_accepted": True,
        "first_source": 0,
        "merge_accepted": True,
        "handled": 1,
        "entry_id": 0,
        "new_acquire_pulses": 0,
    }
    ut_check("M-MERGE-ACCEPT", expected=expected_accept, actual=actual_accept)

    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=0, req_id=0, tail_cycles=1,
    )
    grant = await uca_miss_queue_env.send_grant_beat(
        channel=channel_of(paddr), miss_id=0, beat_index=0,
        data=beat_pattern(0x20), sink=0x31,
    )
    closed = await uca_miss_queue_env.enqueue(
        port=1, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=0, req_id=1, wait_cycles=2, tail_cycles=1,
    )
    after_grant_mismatch = await uca_miss_queue_env.enqueue(
        port=1, paddr=paddr, vaddr=alias_vaddr, cmd=M_XRD,
        source=0, req_id=2, wait_cycles=2, tail_cycles=1,
    )
    actual_closed = {
        "first_accepted": first["accepted"],
        "grant_accepted": grant["accepted"],
        "closed_accepted": closed["accepted"],
        "ready_history": closed["ready_history"],
        "new_acquire_pulses": len(acquire_pulses(closed)),
    }
    uca_miss_queue_env.coverage.sample_merge(
        before_grant=False,
        alias_match=True,
        accepted=bool(closed["accepted"]),
        multi_port=False,
        store_merge_stage="non_store",
    )
    uca_miss_queue_env.coverage.sample_merge(
        before_grant=False,
        alias_match=False,
        accepted=bool(after_grant_mismatch["accepted"]),
        multi_port=False,
        store_merge_stage="non_store",
    )
    expected_closed = {
        "first_accepted": True,
        "grant_accepted": True,
        "closed_accepted": False,
        "ready_history": [0, 0],
        "new_acquire_pulses": 0,
    }
    ut_check("M-MERGE-CLOSED", expected=expected_closed, actual=actual_closed)

    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=0, req_id=0, tail_cycles=1,
    )
    mismatch = await uca_miss_queue_env.enqueue(
        port=1, paddr=paddr, vaddr=alias_vaddr, cmd=M_XRD,
        source=0, req_id=1, wait_cycles=2, tail_cycles=1,
    )
    actual_alias = {
        "first_accepted": first["accepted"],
        "mismatch_accepted": mismatch["accepted"],
        "ready_history": mismatch["ready_history"],
        "new_acquire_pulses": len(acquire_pulses(mismatch)),
        "after_grant_mismatch_accepted": after_grant_mismatch["accepted"],
        "after_grant_ready_history": after_grant_mismatch["ready_history"],
        "after_grant_new_acquire_pulses": len(acquire_pulses(
            after_grant_mismatch
        )),
    }
    uca_miss_queue_env.coverage.sample_merge(
        before_grant=True,
        alias_match=False,
        accepted=bool(mismatch["accepted"]),
        multi_port=False,
        store_merge_stage="non_store",
    )
    expected_alias = {
        "first_accepted": True,
        "mismatch_accepted": False,
        "ready_history": [0, 0],
        "new_acquire_pulses": 0,
        "after_grant_mismatch_accepted": False,
        "after_grant_ready_history": [0, 0],
        "after_grant_new_acquire_pulses": 0,
    }
    ut_check("M-MERGE-ALIAS", expected=expected_alias, actual=actual_alias)


@pytest.mark.scenario("S-MERGE-MULTIPORT")
async def test_merge_multiport_single_entry_and_acquire(uca_miss_queue_env, ut_check):
    paddr = 0x8300
    vaddr = 0x3000
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=0, req_id=0, tail_cycles=1,
    )
    first_fields = first_acquire_fields(first)
    parallel = await uca_miss_queue_env.enqueue_parallel(
        [
            {"port": 0, "paddr": paddr, "vaddr": vaddr, "cmd": M_XRD,
             "source": 0, "req_id": 1},
            {"port": 1, "paddr": paddr, "vaddr": vaddr, "cmd": M_XRD,
             "source": 0, "req_id": 2},
        ],
        wait_cycles=2,
        tail_cycles=1,
    )
    handled = first_handled(parallel, 1)
    other = await uca_miss_queue_env.enqueue(
        port=2, paddr=0x8340, vaddr=0x3040, cmd=M_XRD,
        source=0, req_id=3, tail_cycles=1,
    )
    other_fields = first_acquire_fields(other)
    actual = {
        "first_accepted": first["accepted"],
        "first_source": None if first_fields is None else first_fields["source"],
        "parallel_accepted": parallel["accepted"],
        "port1_handled": None if handled is None else handled["handled"],
        "port1_entry_id": None if handled is None else handled["id"],
        "new_acquire_pulses": len(acquire_pulses(parallel)),
        "next_free_source": None if other_fields is None else other_fields["source"],
    }
    expected = {
        "first_accepted": True,
        "first_source": 0,
        "parallel_accepted": [True, True],
        "port1_handled": 1,
        "port1_entry_id": 0,
        "new_acquire_pulses": 0,
        "next_free_source": 1,
    }
    uca_miss_queue_env.coverage.sample_merge(
        before_grant=True,
        alias_match=True,
        accepted=bool(parallel["accepted"][0] and parallel["accepted"][1]),
        multi_port=True,
        store_merge_stage="non_store",
    )
    ut_check("M-MERGE-MULTIPORT", expected=expected, actual=actual)


@pytest.mark.scenario("S-AMO")
async def test_amo_and_btot_fields_reach_main_pipe(uca_miss_queue_env, ut_check):
    paddr = 0x8400
    vaddr = 0x4000
    amo_data = 0x123456789ABCDEF0011223344556677
    amo_mask = 0x5A5A
    amo_cmp = 0x0F0F0F0F0F0F0F0F00FF00FF00FF00FF
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XA_ADD,
        source=2, req_id=5, word_idx=3,
        amo_data=amo_data, amo_mask=amo_mask, amo_cmp=amo_cmp,
        tail_cycles=1,
    )
    refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x30), beat1=beat_pattern(0x70),
        channel=channel_of(paddr), sink=0x41, param=1,
        s2_cycles=3, drive_s2=False, tail_cycles=0,
    )
    main_req = first_valid_snapshot(trace_of(refill), ("main_pipe_req",))
    actual_amo = {
        "accepted": first["accepted"],
        "main_pipe_valid": main_req is not None,
        "miss_id": None if main_req is None else main_req["miss_id"],
        "cmd": None if main_req is None else main_req["cmd"],
        "word_idx": None if main_req is None else main_req["word_idx"],
        "amo_data": None if main_req is None else main_req["amo_data"],
        "amo_mask": None if main_req is None else main_req["amo_mask"],
        "amo_cmp": None if main_req is None else main_req["amo_cmp"],
    }
    expected_amo = {
        "accepted": True,
        "main_pipe_valid": True,
        "miss_id": 0,
        "cmd": M_XA_ADD,
        "word_idx": 3,
        "amo_data": amo_data,
        "amo_mask": amo_mask,
        "amo_cmp": amo_cmp,
    }
    ut_check("M-AMO-FIELDS", expected=expected_amo, actual=actual_amo)

    await uca_miss_queue_env.reset()
    btot_paddr = 0x8440
    btot_vaddr = 0x4040
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=btot_paddr, vaddr=btot_vaddr, cmd=M_XRD,
        source=2, req_id=6, is_btot=True, occupy_way=9, tail_cycles=1,
    )
    refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x31), beat1=beat_pattern(0x71),
        channel=channel_of(btot_paddr), sink=0x42, param=1,
        s2_cycles=3, drive_s2=False, tail_cycles=0,
    )
    main_req = first_valid_snapshot(trace_of(refill), ("main_pipe_req",))
    actual_btot = {
        "accepted": first["accepted"],
        "main_pipe_valid": main_req is not None,
        "miss_id": None if main_req is None else main_req["miss_id"],
        "occupy_way": None if main_req is None else main_req["occupy_way"],
        "source": None if main_req is None else main_req["source"],
    }
    expected_btot = {
        "accepted": True,
        "main_pipe_valid": True,
        "miss_id": 0,
        "occupy_way": 9,
        "source": 2,
    }
    ut_check("M-AMO-BTOT", expected=expected_btot, actual=actual_btot)


@pytest.mark.scenario("S-AMO")
async def test_amo_channel1_fields_reach_main_pipe(uca_miss_queue_env, ut_check):
    paddr = 0x84C0
    vaddr = 0x40C0
    assert channel_of(paddr) == 1
    amo_data = 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0
    amo_mask = 0xA5A5
    amo_cmp = 0x11223344556677889900AABBCCDDEEFF
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XA_ADD,
        source=2, req_id=7, word_idx=5,
        amo_data=amo_data, amo_mask=amo_mask, amo_cmp=amo_cmp,
        tail_cycles=1,
    )
    fields = first_acquire_fields(first)
    refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x32), beat1=beat_pattern(0x72),
        channel=channel_of(paddr), sink=0x43, param=1,
        s2_cycles=3, drive_s2=False, tail_cycles=0,
    )
    main_req = first_valid_snapshot(trace_of(refill), ("main_pipe_req",))
    actual = {
        "accepted": first["accepted"],
        "channel": None if fields is None else fields["channel"],
        "main_pipe_valid": main_req is not None,
        "miss_id": None if main_req is None else main_req["miss_id"],
        "cmd": None if main_req is None else main_req["cmd"],
        "word_idx": None if main_req is None else main_req["word_idx"],
        "amo_data": None if main_req is None else main_req["amo_data"],
        "amo_mask": None if main_req is None else main_req["amo_mask"],
        "amo_cmp": None if main_req is None else main_req["amo_cmp"],
        "addr": None if main_req is None else main_req["addr"],
        "vaddr": None if main_req is None else main_req["vaddr"],
    }
    expected = {
        "accepted": True,
        "channel": 1,
        "main_pipe_valid": True,
        "miss_id": 0,
        "cmd": M_XA_ADD,
        "word_idx": 5,
        "amo_data": amo_data,
        "amo_mask": amo_mask,
        "amo_cmp": amo_cmp,
        "addr": block_addr(paddr),
        "vaddr": vaddr,
    }
    ut_check("M-AMO-FIELDS", expected=expected, actual=actual)


@pytest.mark.scenario("S-REFILL")
async def test_refill_assembly_install_info_and_completion(uca_miss_queue_env, ut_check):
    paddr = 0x8500
    vaddr = 0x5000
    beat0 = beat_pattern(0x10)
    beat1 = beat_pattern(0x50)
    expected_line = (beat0 & ((1 << 256) - 1)) | (beat1 << 256)
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=7, word_idx=2, tail_cycles=1,
    )
    refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat0, beat1=beat1,
        channel=channel_of(paddr), sink=0x51, param=2,
        s2_cycles=3, drive_s2=True, tail_cycles=1,
    )
    trace = trace_of(refill)
    main_req = first_valid_snapshot(trace, ("main_pipe_req",))
    info = first_valid_snapshot(trace, ("refill_info",))
    actual_assemble = {
        "accepted": first["accepted"],
        "refill_info_valid": info is not None,
        "store_data": None if info is None else info["data"],
        "expected_line": expected_line,
    }
    ut_check(
        "M-REFILL-ASSEMBLE",
        expected={
            "accepted": True,
            "refill_info_valid": True,
            "store_data": expected_line,
            "expected_line": expected_line,
        },
        actual=actual_assemble,
    )
    actual_install = {
        "main_pipe_valid": main_req is not None,
        "miss_id": None if main_req is None else main_req["miss_id"],
        "cmd": None if main_req is None else main_req["cmd"],
        "addr": None if main_req is None else main_req["addr"],
        "vaddr": None if main_req is None else main_req["vaddr"],
        "source": None if main_req is None else main_req["source"],
        "word_idx": None if main_req is None else main_req["word_idx"],
        "occupy_way": None if main_req is None else main_req["occupy_way"],
    }
    expected_install = {
        "main_pipe_valid": True,
        "miss_id": 0,
        "cmd": M_XRD,
        "addr": block_addr(paddr),
        "vaddr": vaddr,
        "source": 2,
        "word_idx": 2,
        "occupy_way": 0,
    }
    ut_check("M-REFILL-INSTALL", expected=expected_install, actual=actual_install)
    actual_info = {
        "valid": info is not None,
        "data": None if info is None else info["data"],
        "mask": None if info is None else info["mask"],
        "param": None if info is None else info["param"],
        "denied": None if info is None else info["denied"],
        "corrupt": None if info is None else info["corrupt"],
    }
    expected_info = {
        "valid": True,
        "data": expected_line,
        "mask": (1 << 64) - 1,
        "param": 2,
        "denied": 0,
        "corrupt": 0,
    }
    ut_check("M-REFILL-INFO", expected=expected_info, actual=actual_info)
    actual_completion = {
        "second_beat_accepted": all(b["accepted"] for b in refill["beats"]),
        "main_pipe_seen": main_req is not None,
        "refill_info_seen": info is not None,
        "bounded": len(trace) <= 40,
    }
    expected_completion = {
        "second_beat_accepted": True,
        "main_pipe_seen": True,
        "refill_info_seen": True,
        "bounded": True,
    }
    ut_check(
        "M-REFILL-COMPLETION",
        expected=expected_completion,
        actual=actual_completion,
    )


@pytest.mark.scenario("S-FINISH")
async def test_finish_value_route_and_completion(uca_miss_queue_env, ut_check):
    paddr = 0x8600
    vaddr = 0x6000
    sink = 0x155
    channel = channel_of(paddr)
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=8, tail_cycles=1,
    )
    grant = await uca_miss_queue_env.send_grant_beat(
        channel=channel, miss_id=0, beat_index=0,
        data=beat_pattern(0x40), sink=sink, opcode=TL_GRANT_DATA,
        wait_cycles=4,
    )
    trace = trace_of(grant)
    pulses = finish_pulses_in_trace(trace)
    target_pulses = [p for p in pulses if p["channel"] == channel]
    other_pulses = [p for p in pulses if p["channel"] != channel]
    if target_pulses:
        uca_miss_queue_env.coverage.sample_finish(target_pulses[0]["channel"])
    actual_value = {
        "grant_accepted": grant["accepted"],
        "valid": bool(target_pulses),
        "sink": None if not target_pulses else target_pulses[0]["fields"]["sink"],
    }
    expected_value = {
        "grant_accepted": True,
        "valid": True,
        "sink": sink,
    }
    ut_check("M-FINISH-VALUE", expected=expected_value, actual=actual_value)
    actual_route = {
        "target_channel": channel,
        "target_pulses": len(target_pulses),
        "other_channel_pulses": len(other_pulses),
        "target_channels": [p["channel"] for p in target_pulses],
    }
    expected_route = {
        "target_channel": channel,
        "target_pulses": 1,
        "other_channel_pulses": 0,
        "target_channels": [channel],
    }
    ut_check("M-FINISH-ROUTE", expected=expected_route, actual=actual_route)
    actual_completion = {
        "grant_accepted": grant["accepted"],
        "finish_seen": bool(target_pulses),
        "bounded": bool(target_pulses) and target_pulses[0]["start"] <= 8,
    }
    expected_completion = {
        "grant_accepted": True,
        "finish_seen": True,
        "bounded": True,
    }
    ut_check(
        "M-FINISH-COMPLETION",
        expected=expected_completion,
        actual=actual_completion,
    )


@pytest.mark.scenario("S-FINISH")
async def test_finish_route_channel1_and_completion(uca_miss_queue_env, ut_check):
    paddr = 0x8640
    vaddr = 0x6040
    sink = 0x1AA
    channel = channel_of(paddr)
    assert channel == 1
    await uca_miss_queue_env.reset()
    await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=10, tail_cycles=1,
    )
    grant = await uca_miss_queue_env.send_grant_beat(
        channel=channel, miss_id=0, beat_index=0,
        data=beat_pattern(0x41), sink=sink, opcode=TL_GRANT_DATA,
        wait_cycles=4,
    )
    trace = trace_of(grant)
    pulses = finish_pulses_in_trace(trace)
    target_pulses = [p for p in pulses if p["channel"] == channel]
    other_pulses = [p for p in pulses if p["channel"] != channel]
    if target_pulses:
        uca_miss_queue_env.coverage.sample_finish(target_pulses[0]["channel"])
    actual_value = {
        "grant_accepted": grant["accepted"],
        "valid": bool(target_pulses),
        "sink": None if not target_pulses else target_pulses[0]["fields"]["sink"],
    }
    expected_value = {
        "grant_accepted": True,
        "valid": True,
        "sink": sink,
    }
    ut_check("M-FINISH-VALUE", expected=expected_value, actual=actual_value)
    actual_route = {
        "target_channel": channel,
        "target_pulses": len(target_pulses),
        "other_channel_pulses": len(other_pulses),
        "target_channels": [p["channel"] for p in target_pulses],
    }
    expected_route = {
        "target_channel": channel,
        "target_pulses": 1,
        "other_channel_pulses": 0,
        "target_channels": [channel],
    }
    ut_check("M-FINISH-ROUTE", expected=expected_route, actual=actual_route)
    actual_completion = {
        "grant_accepted": grant["accepted"],
        "finish_seen": bool(target_pulses),
        "bounded": bool(target_pulses) and target_pulses[0]["start"] <= 8,
    }
    expected_completion = {
        "grant_accepted": True,
        "finish_seen": True,
        "bounded": True,
    }
    ut_check(
        "M-FINISH-COMPLETION",
        expected=expected_completion,
        actual=actual_completion,
    )


@pytest.mark.scenario("S-BLOCK")
async def test_block_probe_replace_early_match_and_mismatch(uca_miss_queue_env, ut_check):
    paddr = 0x8700
    vaddr = 0x7000
    other_paddr = 0x8740
    alias_vaddr = vaddr ^ (1 << 12)
    assert dcache_alias(alias_vaddr) != dcache_alias(vaddr)
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=9, tail_cycles=1,
    )
    early = await uca_miss_queue_env.check_block(paddr=paddr, vaddr=vaddr)
    early_mismatch = await uca_miss_queue_env.check_block(paddr=other_paddr, vaddr=vaddr)
    uca_miss_queue_env.coverage.sample_probe_replace(
        bool(early["probe_block"]),
        bool(early["replace_block"]),
        "before_last_beat",
    )
    uca_miss_queue_env.coverage.sample_probe_replace(
        bool(early_mismatch["probe_block"]),
        bool(early_mismatch["replace_block"]),
        "before_last_beat",
    )
    actual_early = {
        "accepted": first["accepted"],
        "probe": early["probe_block"],
        "replace": early["replace_block"],
        "other_probe": early_mismatch["probe_block"],
        "other_replace": early_mismatch["replace_block"],
    }
    expected_early = {
        "accepted": True,
        "probe": 0,
        "replace": 0,
        "other_probe": 0,
        "other_replace": 0,
    }
    ut_check("M-BLOCK-EARLY", expected=expected_early, actual=actual_early)


@pytest.mark.scenario("S-BLOCK")
async def test_block_probe_replace_match_and_mismatch_after_refill(uca_miss_queue_env, ut_check):
    paddr = 0x8700
    vaddr = 0x7000
    other_paddr = 0x8740
    alias_vaddr = vaddr ^ (1 << 12)
    assert dcache_alias(alias_vaddr) != dcache_alias(vaddr)
    await uca_miss_queue_env.reset()
    no_entry = await uca_miss_queue_env.check_block(paddr=paddr, vaddr=vaddr)
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=9, tail_cycles=1,
    )
    refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x60), beat1=beat_pattern(0x20),
        channel=channel_of(paddr), sink=0x61, param=1,
        s2_cycles=1, drive_s2=False, tail_cycles=0,
    )
    late = await uca_miss_queue_env.check_block(paddr=paddr, vaddr=vaddr)
    late_other = await uca_miss_queue_env.check_block(paddr=other_paddr, vaddr=vaddr)
    late_alias = await uca_miss_queue_env.check_block(paddr=paddr, vaddr=alias_vaddr)
    uca_miss_queue_env.coverage.sample_probe_replace(
        bool(no_entry["probe_block"]),
        bool(no_entry["replace_block"]),
        "no_entry",
    )
    uca_miss_queue_env.coverage.sample_probe_replace(
        bool(late["probe_block"]),
        bool(late["replace_block"]),
        "after_last_beat",
    )
    uca_miss_queue_env.coverage.sample_probe_replace(
        bool(late_other["probe_block"]),
        bool(late_other["replace_block"]),
        "after_last_beat",
    )
    uca_miss_queue_env.coverage.sample_probe_replace(
        bool(late_alias["probe_block"]),
        bool(late_alias["replace_block"]),
        "after_last_beat",
    )
    actual_match = {
        "accepted": first["accepted"],
        "beats_accepted": [b["accepted"] for b in refill["beats"]],
        "probe": late["probe_block"],
        "replace": late["replace_block"],
    }
    expected_match = {
        "accepted": True,
        "beats_accepted": [True, True],
        "probe": 1,
        "replace": 1,
    }
    ut_check("M-BLOCK-MATCH", expected=expected_match, actual=actual_match)
    actual_mismatch = {
        "no_entry": {
            "probe": no_entry["probe_block"],
            "replace": no_entry["replace_block"],
        },
        "other_block": {
            "probe": late_other["probe_block"],
            "replace": late_other["replace_block"],
        },
        "other_alias": {
            "probe": late_alias["probe_block"],
            "replace": late_alias["replace_block"],
        },
    }
    expected_mismatch = {
        "no_entry": {"probe": 0, "replace": 0},
        "other_block": {"probe": 0, "replace": 0},
        "other_alias": {"probe": 0, "replace": 0},
    }
    ut_check(
        "M-BLOCK-MISMATCH",
        expected=expected_mismatch,
        actual=actual_mismatch,
    )


@pytest.mark.scenario("S-FULL")
async def test_full_flag_and_rejection_with_release(uca_miss_queue_env, ut_check):
    base_paddr = 0x9000
    base_vaddr = 0x8000
    await uca_miss_queue_env.reset()
    initial_full = await uca_miss_queue_env.full_state()
    accepted = []
    uca_miss_queue_env.coverage.sample_full(0)
    for index in range(16):
        paddr = base_paddr + index * 64
        vaddr = base_vaddr + index * 64
        result = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=index & 0x3F, wait_cycles=1, tail_cycles=0,
        )
        accepted.append(result["accepted"])
        accepted_count = sum(1 for value in accepted if value)
        if accepted_count == 1:
            uca_miss_queue_env.coverage.sample_full(accepted_count)
    full_after_16 = await uca_miss_queue_env.full_state()
    occupied = sum(1 for value in accepted if value)
    uca_miss_queue_env.coverage.sample_full(occupied)
    actual_flag = {
        "initial_full": initial_full,
        "accepted_count": occupied,
        "full_after_16": full_after_16,
    }
    expected_flag = {
        "initial_full": False,
        "accepted_count": 16,
        "full_after_16": True,
    }
    ut_check("M-FULL-FLAG", expected=expected_flag, actual=actual_flag)

    blocked_paddr = base_paddr + 16 * 64
    blocked_vaddr = base_vaddr + 16 * 64
    blocked = await uca_miss_queue_env.enqueue(
        port=0, paddr=blocked_paddr, vaddr=blocked_vaddr, cmd=M_XRD,
        source=2, req_id=20, wait_cycles=2, tail_cycles=1,
    )
    grant = await uca_miss_queue_env.send_grant_beat(
        channel=channel_of(base_paddr), miss_id=0, beat_index=0,
        data=beat_pattern(0x80), sink=0x71,
    )
    completed = await uca_miss_queue_env.complete(miss_id=0, idle=3)
    retry_paddr = base_paddr + 17 * 64
    retry_vaddr = base_vaddr + 17 * 64
    retry = await uca_miss_queue_env.enqueue(
        port=0, paddr=retry_paddr, vaddr=retry_vaddr, cmd=M_XRD,
        source=2, req_id=21, wait_cycles=2, tail_cycles=1,
    )
    retry_fields = first_acquire_fields(retry)
    actual_reject = {
        "blocked_accepted": blocked["accepted"],
        "blocked_ready_history": blocked["ready_history"],
        "blocked_new_acquires": len(acquire_pulses(blocked)),
        "grant_accepted": grant["accepted"],
        "release_completed": completed is not None,
        "retry_accepted": retry["accepted"],
        "retry_source": None if retry_fields is None else retry_fields["source"],
        "retry_address": None if retry_fields is None else retry_fields["address"],
    }
    expected_reject = {
        "blocked_accepted": False,
        "blocked_ready_history": [0, 0],
        "blocked_new_acquires": 0,
        "grant_accepted": True,
        "release_completed": True,
        "retry_accepted": True,
        "retry_source": 0,
        "retry_address": retry_paddr,
    }
    if full_after_16 and not blocked["accepted"]:
        uca_miss_queue_env.coverage.sample_full_reject()
    ut_check("M-FULL-REJECT", expected=expected_reject, actual=actual_reject)


@pytest.mark.scenario("S-CMO")
async def test_cmo_mapping_fields_channel_and_responses(uca_miss_queue_env, ut_check):
    calls = [
        ("clean", 0, 0x1000, 0),
        ("flush", 1, 0x1040, 1),
        ("inval", 2, 0x1080, 0),
    ]
    mapping = []
    for name, opcode, address, expected_channel in calls:
        result = await uca_miss_queue_env.cmo_request(
            opcode=opcode, address=address, denied=False, corrupt=False,
            wait_cycles=4, response_cycles=6,
        )
        fields = first_cmo_acquire(result)
        mapping.append({
            "name": name,
            "opcode_in": opcode,
            "address_in": address,
            "expected_channel": expected_channel,
            "accepted": result["accepted"],
            "fields": fields,
            "channel": None if fields is None else fields["channel"],
            "acquire_opcode": None if fields is None else fields["opcode"],
            "size": None if fields is None else fields["size"],
            "source": None if fields is None else fields["source"],
            "address": None if fields is None else fields["address"],
            "response": result["response"],
        })
    expected_codes = {"clean": 12, "flush": 13, "inval": 14}
    actual_clean = {
        "accepted": mapping[0]["accepted"],
        "channel": mapping[0]["channel"],
        "opcode": mapping[0]["acquire_opcode"],
    }
    ut_check(
        "M-CMO-CLEAN",
        expected={"accepted": True, "channel": 0, "opcode": 12},
        actual=actual_clean,
    )
    actual_flush = {
        "accepted": mapping[1]["accepted"],
        "channel": mapping[1]["channel"],
        "opcode": mapping[1]["acquire_opcode"],
    }
    ut_check(
        "M-CMO-FLUSH",
        expected={"accepted": True, "channel": 1, "opcode": 13},
        actual=actual_flush,
    )
    actual_inval = {
        "accepted": mapping[2]["accepted"],
        "channel": mapping[2]["channel"],
        "opcode": mapping[2]["acquire_opcode"],
    }
    ut_check(
        "M-CMO-INVAL",
        expected={"accepted": True, "channel": 0, "opcode": 14},
        actual=actual_inval,
    )
    actual_fields = [
        {
            "size": item["size"],
            "source": item["source"],
            "address": item["address"],
            "expected_address": block_addr(item["address_in"]),
        }
        for item in mapping
    ]
    expected_fields = [
        {
            "size": 6,
            "source": 17,
            "address": block_addr(item["address_in"]),
            "expected_address": block_addr(item["address_in"]),
        }
        for item in mapping
    ]
    ut_check("M-CMO-FIELDS", expected=expected_fields, actual=actual_fields)
    actual_channel = [
        {
            "address": item["address_in"],
            "expected_channel": item["expected_channel"],
            "channel": item["channel"],
        }
        for item in mapping
    ]
    expected_channel = [
        {
            "address": item["address_in"],
            "expected_channel": item["expected_channel"],
            "channel": item["expected_channel"],
        }
        for item in mapping
    ]
    ut_check("M-CMO-CHANNEL", expected=expected_channel, actual=actual_channel)
    for item in mapping:
        assert item["acquire_opcode"] == expected_codes[item["name"]]

    response_cases = [
        ("M-CMO-RESP-OK", 0, 0x1100, False, False),
        ("M-CMO-RESP-DENIED", 1, 0x1140, True, False),
        ("M-CMO-RESP-CORRUPT", 2, 0x1180, False, True),
        ("M-CMO-RESP-DENIED", 0, 0x11C0, True, False),
        ("M-CMO-RESP-CORRUPT", 0, 0x1200, False, True),
        ("M-CMO-RESP-CORRUPT", 1, 0x1280, False, True),
        ("M-CMO-RESP-DENIED", 2, 0x12C0, True, False),
    ]
    for cell, opcode, address, denied, corrupt in response_cases:
        result = await uca_miss_queue_env.cmo_request(
            opcode=opcode, address=address, denied=denied, corrupt=corrupt,
            wait_cycles=4, response_cycles=6,
        )
        response = result["response"]
        actual_response = {
            "valid": response is not None and bool(response["cmo_resp"]),
            "denied": None if response is None else bool(response["cmo_denied"]),
            "corrupt": None if response is None else bool(response["cmo_corrupt"]),
            "channel": result["channel"],
        }
        expected_response = {
            "valid": True,
            "denied": denied,
            "corrupt": corrupt,
            "channel": channel_of(address),
        }
        ut_check(cell, expected=expected_response, actual=actual_response)

    first = await uca_miss_queue_env.cmo_request(
        opcode=0, address=0x1200, denied=False, corrupt=False,
        wait_cycles=4, response_cycles=6,
        next_opcode=2, next_address=0x1240,
    )
    first_fields = first_cmo_acquire(first)
    next_result = first["next"]
    next_fields = None if next_result is None else first_cmo_acquire(next_result)
    actual_next = {
        "first_accepted": first["accepted"],
        "first_opcode": None if first_fields is None else first_fields["opcode"],
        "next_accepted": None if next_result is None else next_result["accepted"],
        "next_opcode": None if next_fields is None else next_fields["opcode"],
        "next_channel": None if next_fields is None else next_fields["channel"],
        "next_size": None if next_fields is None else next_fields["size"],
        "next_source": None if next_fields is None else next_fields["source"],
    }
    expected_next = {
        "first_accepted": True,
        "first_opcode": 12,
        "next_accepted": True,
        "next_opcode": 14,
        "next_channel": 1,
        "next_size": 6,
        "next_source": 17,
    }
    ut_check("M-CMO-NEXT", expected=expected_next, actual=actual_next)


@pytest.mark.scenario("S-STORE-MERGE")
async def test_store_merge_second_store_bytes_and_completion(uca_miss_queue_env, ut_check):
    paddr = 0x8800
    vaddr = 0x8000
    beat0 = beat_pattern(0x80)
    beat1 = beat_pattern(0x40)
    background = line_from_beats(beat0, beat1)
    store1_data = 0xAA
    store1_mask = 1 << 0
    store2_data = 0xBB << 8
    store2_mask = 1 << 1
    expected_line = merge_store_bytes(
        background, [(store1_data, store1_mask), (store2_data, store2_mask)]
    )
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XWR, source=1, req_id=10,
        store_data=store1_data, store_mask=store1_mask, tail_cycles=2,
    )
    first_fields = first_acquire_fields(first)
    second = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XWR, source=1, req_id=11,
        store_data=store2_data, store_mask=store2_mask, tail_cycles=2,
    )
    second_pulses = acquire_pulses(second)
    refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat0, beat1=beat1,
        channel=channel_of(paddr), sink=0x71, param=1,
        s2_cycles=3, drive_s2=True, tail_cycles=1,
    )
    trace = trace_of(refill)
    info = first_valid_snapshot(trace, ("refill_info",))
    main_req = first_valid_snapshot(trace, ("main_pipe_req",))
    uca_miss_queue_env.coverage.sample_merge(
        before_grant=True,
        alias_match=True,
        accepted=bool(second["accepted"]),
        multi_port=False,
        store_merge_stage="accepted",
    )
    if info is not None:
        uca_miss_queue_env.coverage.sample_merge(
            before_grant=False,
            alias_match=True,
            accepted=bool(second["accepted"]),
            multi_port=False,
            store_merge_stage="refill_compared",
        )
    if main_req is not None:
        uca_miss_queue_env.coverage.sample_merge(
            before_grant=False,
            alias_match=True,
            accepted=bool(second["accepted"]),
            multi_port=False,
            store_merge_stage="install_compared",
        )
    actual_completion = {
        "first_accepted": first["accepted"],
        "second_accepted": second["accepted"],
        "second_new_acquires": len(second_pulses),
        "refill_info_seen": info is not None,
        "main_pipe_seen": main_req is not None,
        "bounded": len(trace) <= 60,
    }
    expected_completion = {
        "first_accepted": True,
        "second_accepted": True,
        "second_new_acquires": 0,
        "refill_info_seen": True,
        "main_pipe_seen": True,
        "bounded": True,
    }
    ut_check(
        "M-STORE-MERGE-COMPLETION",
        expected=expected_completion,
        actual=actual_completion,
    )
    observed_low16 = None if info is None else info["data"] & 0xFFFF
    actual_data = {
        "first_source": None if first_fields is None else first_fields["source"],
        "second_accepted": second["accepted"],
        "store_data": None if info is None else info["data"],
        "expected_line": expected_line,
        "expected_low16": expected_line & 0xFFFF,
        "observed_low16": observed_low16,
        "store_mask": None if info is None else info["mask"],
        "main_pipe_cmd": None if main_req is None else main_req["cmd"],
        "main_pipe_addr": None if main_req is None else main_req["addr"],
        "main_pipe_vaddr": None if main_req is None else main_req["vaddr"],
        "main_pipe_source": None if main_req is None else main_req["source"],
    }
    expected_data = {
        "first_source": 0,
        "second_accepted": True,
        "store_data": expected_line,
        "expected_line": expected_line,
        "expected_low16": 0xBBAA,
        "observed_low16": 0xBBAA,
        "store_mask": (1 << 64) - 1,
        "main_pipe_cmd": M_XWR,
        "main_pipe_addr": block_addr(paddr),
        "main_pipe_vaddr": vaddr,
        "main_pipe_source": 1,
    }
    ut_check("M-STORE-MERGE-DATA", expected=expected_data, actual=actual_data)


@pytest.mark.scenario("S-STORE-DATA")
async def test_store_partial_and_full_data_merge(uca_miss_queue_env, ut_check):
    paddr = 0x8900
    vaddr = 0x8100
    beat0 = beat_pattern(0x90)
    beat1 = beat_pattern(0xD0)
    background = line_from_beats(beat0, beat1)
    store_mask = (1 << 0) | (1 << 31) | (1 << 63)
    store_data = (
        (0xA1 << 0) | (0xB2 << (8 * 31)) | (0xC3 << (8 * 63))
    )
    expected_partial = merge_store_bytes(
        background, [(store_data, store_mask)]
    )
    await uca_miss_queue_env.reset()
    partial = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XWR, source=1, req_id=20,
        store_data=store_data, store_mask=store_mask, full_overwrite=False,
        tail_cycles=2,
    )
    refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat0, beat1=beat1,
        channel=channel_of(paddr), sink=0x72, param=1,
        s2_cycles=3, drive_s2=True, tail_cycles=1,
    )
    trace = trace_of(refill)
    info = first_valid_snapshot(trace, ("refill_info",))
    main_req = first_valid_snapshot(trace, ("main_pipe_req",))
    actual_partial = {
        "accepted": partial["accepted"],
        "refill_info_valid": info is not None,
        "store_data": None if info is None else info["data"],
        "expected_data": expected_partial,
        "store_mask": None if info is None else info["mask"],
        "main_pipe_cmd": None if main_req is None else main_req["cmd"],
        "main_pipe_addr": None if main_req is None else main_req["addr"],
        "main_pipe_vaddr": None if main_req is None else main_req["vaddr"],
        "main_pipe_source": None if main_req is None else main_req["source"],
    }
    expected_partial_actual = {
        "accepted": True,
        "refill_info_valid": True,
        "store_data": expected_partial,
        "expected_data": expected_partial,
        "store_mask": (1 << 64) - 1,
        "main_pipe_cmd": M_XWR,
        "main_pipe_addr": block_addr(paddr),
        "main_pipe_vaddr": vaddr,
        "main_pipe_source": 1,
    }
    ut_check(
        "M-STORE-BYTE-MERGE",
        expected=expected_partial_actual,
        actual=actual_partial,
    )

    await uca_miss_queue_env.reset()
    full_paddr = 0x8940
    full_vaddr = 0x8140
    full_data = line_from_beats(beat_pattern(0x30), beat_pattern(0x70))
    full_mask = (1 << 64) - 1
    full = await uca_miss_queue_env.enqueue(
        port=0, paddr=full_paddr, vaddr=full_vaddr, cmd=M_XWR, source=1,
        req_id=21, store_data=full_data, store_mask=full_mask,
        full_overwrite=True, tail_cycles=2,
    )
    full_refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x10), beat1=beat_pattern(0x50),
        channel=channel_of(full_paddr), sink=0x73, param=1,
        s2_cycles=3, drive_s2=True, tail_cycles=1,
    )
    full_trace = trace_of(full_refill)
    full_info = first_valid_snapshot(full_trace, ("refill_info",))
    full_main_req = first_valid_snapshot(full_trace, ("main_pipe_req",))
    actual_full = {
        "accepted": full["accepted"],
        "refill_info_valid": full_info is not None,
        "store_data": None if full_info is None else full_info["data"],
        "expected_data": full_data,
        "store_mask": None if full_info is None else full_info["mask"],
        "main_pipe_cmd": None if full_main_req is None else full_main_req["cmd"],
        "main_pipe_addr": None if full_main_req is None else full_main_req["addr"],
        "main_pipe_vaddr": None if full_main_req is None else full_main_req["vaddr"],
        "main_pipe_source": None if full_main_req is None else full_main_req["source"],
    }
    expected_full = {
        "accepted": True,
        "refill_info_valid": True,
        "store_data": full_data,
        "expected_data": full_data,
        "store_mask": full_mask,
        "main_pipe_cmd": M_XWR,
        "main_pipe_addr": block_addr(full_paddr),
        "main_pipe_vaddr": full_vaddr,
        "main_pipe_source": 1,
    }
    ut_check("M-STORE-MASK-ALL1", expected=expected_full, actual=actual_full)


@pytest.mark.scenario("S-STORE-PERM")
async def test_store_partial_and_full_acquire_permissions(uca_miss_queue_env, ut_check):
    partial_paddr = 0x8A00
    partial_vaddr = 0x8200
    await uca_miss_queue_env.reset()
    partial = await uca_miss_queue_env.enqueue(
        port=0, paddr=partial_paddr, vaddr=partial_vaddr, cmd=M_XWR,
        source=1, req_id=30, store_data=0xA5, store_mask=1 << 0,
        full_overwrite=False, tail_cycles=2,
    )
    partial_fields = first_acquire_fields(partial)
    partial_pulses = acquire_pulses(partial)
    actual_partial = {
        "accepted": partial["accepted"],
        "pulses": len(partial_pulses),
        "channel": None if partial_fields is None else partial_fields["channel"],
        "opcode": None if partial_fields is None else partial_fields["opcode"],
        "param": None if partial_fields is None else partial_fields["param"],
        "size": None if partial_fields is None else partial_fields["size"],
        "source": None if partial_fields is None else partial_fields["source"],
        "address": None if partial_fields is None else partial_fields["address"],
    }
    expected_partial = {
        "accepted": True,
        "pulses": 1,
        "channel": channel_of(partial_paddr),
        "opcode": TL_ACQUIRE_BLOCK,
        "param": 1,
        "size": 6,
        "source": 0,
        "address": block_addr(partial_paddr),
    }
    ut_check(
        "M-STORE-PARTIAL-PERM",
        expected=expected_partial,
        actual=actual_partial,
    )

    await uca_miss_queue_env.reset()
    full_paddr = 0x8A40
    full_vaddr = 0x8240
    full = await uca_miss_queue_env.enqueue(
        port=0, paddr=full_paddr, vaddr=full_vaddr, cmd=M_XWR, source=1,
        req_id=31, store_data=line_from_beats(beat_pattern(0x20), beat_pattern(0x60)),
        store_mask=(1 << 64) - 1, full_overwrite=True, tail_cycles=2,
    )
    full_fields = first_acquire_fields(full)
    full_pulses = acquire_pulses(full)
    actual_full = {
        "accepted": full["accepted"],
        "pulses": len(full_pulses),
        "channel": None if full_fields is None else full_fields["channel"],
        "opcode": None if full_fields is None else full_fields["opcode"],
        "param": None if full_fields is None else full_fields["param"],
        "size": None if full_fields is None else full_fields["size"],
        "source": None if full_fields is None else full_fields["source"],
        "address": None if full_fields is None else full_fields["address"],
    }
    expected_full = {
        "accepted": True,
        "pulses": 1,
        "channel": channel_of(full_paddr),
        "opcode": TL_ACQUIRE_PERM,
        "param": 1,
        "size": 6,
        "source": 0,
        "address": block_addr(full_paddr),
    }
    ut_check("M-STORE-FULL-PERM", expected=expected_full, actual=actual_full)

    await uca_miss_queue_env.reset()
    overwrite_paddr = 0x8A80
    overwrite_vaddr = 0x8280
    overwrite = await uca_miss_queue_env.enqueue(
        port=0, paddr=overwrite_paddr, vaddr=overwrite_vaddr, cmd=M_XWR,
        source=1, req_id=32, store_data=0x5C, store_mask=1 << 0,
        full_overwrite=True, tail_cycles=2,
    )
    overwrite_fields = first_acquire_fields(overwrite)
    overwrite_pulses = acquire_pulses(overwrite)
    actual_overwrite = {
        "accepted": overwrite["accepted"],
        "pulses": len(overwrite_pulses),
        "channel": (
            None if overwrite_fields is None else overwrite_fields["channel"]
        ),
        "opcode": (
            None if overwrite_fields is None else overwrite_fields["opcode"]
        ),
        "param": (
            None if overwrite_fields is None else overwrite_fields["param"]
        ),
        "size": None if overwrite_fields is None else overwrite_fields["size"],
        "source": (
            None if overwrite_fields is None else overwrite_fields["source"]
        ),
        "address": (
            None if overwrite_fields is None else overwrite_fields["address"]
        ),
    }
    expected_overwrite = {
        "accepted": True,
        "pulses": 1,
        "channel": channel_of(overwrite_paddr),
        "opcode": TL_ACQUIRE_PERM,
        "param": 1,
        "size": 6,
        "source": 0,
        "address": block_addr(overwrite_paddr),
    }
    ut_check(
        "M-STORE-FULL-PERM",
        expected=expected_overwrite,
        actual=actual_overwrite,
    )


async def _observe_refill_error(uca_miss_queue_env, paddr, vaddr, denied, corrupt):
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=40, tail_cycles=1,
    )
    beat0 = beat_pattern(0x20)
    beat1 = beat_pattern(0x60)
    refill = await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat0, beat1=beat1,
        denied=denied, corrupt=corrupt,
        channel=channel_of(paddr), sink=0x74, param=1,
        s2_cycles=2, drive_s2=True, tail_cycles=1,
    )
    trace = trace_of(refill)
    info = first_valid_snapshot(trace, ("refill_info",))
    return first, refill, info, line_from_beats(beat0, beat1)


@pytest.mark.scenario("S-REFILL-ERR")
async def test_refill_single_beat_denied_reaches_info(uca_miss_queue_env, ut_check):
    paddr = 0x8B00
    vaddr = 0x8300
    first, refill, info, expected_line = await _observe_refill_error(
        uca_miss_queue_env, paddr, vaddr, denied=(True, False), corrupt=False,
    )
    actual = {
        "accepted": first["accepted"],
        "beats_accepted": [beat["accepted"] for beat in refill["beats"]],
        "info_valid": info is not None,
        "denied": None if info is None else info["denied"],
        "corrupt": None if info is None else info["corrupt"],
        "data": None if info is None else info["data"],
        "expected_data": expected_line,
    }
    expected = {
        "accepted": True,
        "beats_accepted": [True, True],
        "info_valid": True,
        "denied": 1,
        "corrupt": 0,
        "data": expected_line,
        "expected_data": expected_line,
    }
    ut_check("M-REFILL-ERR-DENIED", expected=expected, actual=actual)


@pytest.mark.scenario("S-REFILL-ERR")
async def test_refill_single_beat_corrupt_reaches_info(uca_miss_queue_env, ut_check):
    paddr = 0x8B40
    vaddr = 0x8340
    first, refill, info, expected_line = await _observe_refill_error(
        uca_miss_queue_env, paddr, vaddr, denied=False, corrupt=(True, False),
    )
    actual = {
        "accepted": first["accepted"],
        "beats_accepted": [beat["accepted"] for beat in refill["beats"]],
        "info_valid": info is not None,
        "denied": None if info is None else info["denied"],
        "corrupt": None if info is None else info["corrupt"],
        "data": None if info is None else info["data"],
        "expected_data": expected_line,
    }
    expected = {
        "accepted": True,
        "beats_accepted": [True, True],
        "info_valid": True,
        "denied": 0,
        "corrupt": 1,
        "data": expected_line,
        "expected_data": expected_line,
    }
    ut_check("M-REFILL-ERR-CORRUPT", expected=expected, actual=actual)


@pytest.mark.scenario("S-REFILL-ERR")
async def test_refill_two_beat_error_accumulation(uca_miss_queue_env, ut_check):
    paddr = 0x8B80
    vaddr = 0x8380
    first, refill, info, expected_line = await _observe_refill_error(
        uca_miss_queue_env, paddr, vaddr, denied=(True, False), corrupt=(False, True),
    )
    actual = {
        "accepted": first["accepted"],
        "beats_accepted": [beat["accepted"] for beat in refill["beats"]],
        "info_valid": info is not None,
        "denied": None if info is None else info["denied"],
        "corrupt": None if info is None else info["corrupt"],
        "data": None if info is None else info["data"],
        "expected_data": expected_line,
        "mask": None if info is None else info["mask"],
    }
    expected = {
        "accepted": True,
        "beats_accepted": [True, True],
        "info_valid": True,
        "denied": 1,
        "corrupt": 1,
        "data": expected_line,
        "expected_data": expected_line,
        "mask": (1 << 64) - 1,
    }
    ut_check("M-REFILL-ERR-ACCUM", expected=expected, actual=actual)


@pytest.mark.scenario("S-RELEASE")
async def test_release_condition_requires_finish_ack_s3(uca_miss_queue_env, ut_check):
    paddr0 = 0x8C00
    vaddr0 = 0x8400
    paddr1 = 0x8C40
    vaddr1 = 0x8440
    paddr2 = 0x8C80
    vaddr2 = 0x8480

    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr0, vaddr=vaddr0, cmd=M_XRD,
        source=2, req_id=50, tail_cycles=2,
    )
    uca_miss_queue_env.set_ready(finish=[0, 0])
    await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x12), beat1=beat_pattern(0x52),
        channel=channel_of(paddr0), sink=0x33, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=0, idle=3)
    probe_missing_finish = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr1, vaddr=vaddr1, cmd=M_XRD,
        source=2, req_id=51, tail_cycles=2,
    )
    probe_missing_fields = first_acquire_fields(probe_missing_finish)
    uca_miss_queue_env.set_ready(finish=[1, 1])
    await uca_miss_queue_env.run_cycles(3)
    retry_after_finish = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr2, vaddr=vaddr2, cmd=M_XRD,
        source=2, req_id=52, tail_cycles=2,
    )
    retry_after_fields = first_acquire_fields(retry_after_finish)

    await uca_miss_queue_env.reset()
    await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr0, vaddr=vaddr0, cmd=M_XRD,
        source=2, req_id=53, tail_cycles=2,
    )
    await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x13), beat1=beat_pattern(0x53),
        channel=channel_of(paddr0), sink=0x34, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=1, idle=3)
    probe_wrong_id = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr1, vaddr=vaddr1, cmd=M_XRD,
        source=2, req_id=54, tail_cycles=2,
    )
    probe_wrong_fields = first_acquire_fields(probe_wrong_id)
    await uca_miss_queue_env.complete(miss_id=0, idle=3)
    retry_right_id = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr2, vaddr=vaddr2, cmd=M_XRD,
        source=2, req_id=55, tail_cycles=2,
    )
    retry_right_fields = first_acquire_fields(retry_right_id)

    await uca_miss_queue_env.reset()
    await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr0, vaddr=vaddr0, cmd=M_XRD,
        source=2, req_id=56, tail_cycles=2,
    )
    uca_miss_queue_env.set_ready(finish=[1, 1])
    await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x17), beat1=beat_pattern(0x57),
        channel=channel_of(paddr0), sink=0x38, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=0, idle=3, ack=False, s3_refill_resp=True)
    probe_missing_ack = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr1, vaddr=vaddr1, cmd=M_XRD,
        source=2, req_id=57, tail_cycles=2,
    )
    probe_missing_ack_fields = first_acquire_fields(probe_missing_ack)
    await uca_miss_queue_env.complete(miss_id=0, idle=3, ack=True, s3_refill_resp=True)
    retry_after_ack = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr2, vaddr=vaddr2, cmd=M_XRD,
        source=2, req_id=58, tail_cycles=2,
    )
    retry_after_ack_fields = first_acquire_fields(retry_after_ack)

    await uca_miss_queue_env.reset()
    await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr0, vaddr=vaddr0, cmd=M_XRD,
        source=3, req_id=59, tail_cycles=2,
    )
    uca_miss_queue_env.set_ready(finish=[1, 1])
    await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x18), beat1=beat_pattern(0x58),
        channel=channel_of(paddr0), sink=0x39, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=0, idle=3, ack=True, s3_refill_resp=False)
    probe_missing_s3 = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr1, vaddr=vaddr1, cmd=M_XRD,
        source=2, req_id=60, tail_cycles=2,
    )
    probe_missing_s3_fields = first_acquire_fields(probe_missing_s3)
    await uca_miss_queue_env.complete(miss_id=0, idle=3, ack=True, s3_refill_resp=True)
    retry_after_s3 = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr2, vaddr=vaddr2, cmd=M_XRD,
        source=2, req_id=61, tail_cycles=2,
    )
    retry_after_s3_fields = first_acquire_fields(retry_after_s3)

    if probe_missing_finish["accepted"] and (
        probe_missing_fields is None or probe_missing_fields["source"] != 0
    ):
        uca_miss_queue_env.coverage.sample_release(None, guard="missing_finish")
    if retry_after_finish["accepted"] and retry_after_fields is not None:
        uca_miss_queue_env.coverage.sample_release(
            retry_after_fields["source"], guard="complete"
        )
    if probe_missing_ack["accepted"] and (
        probe_missing_ack_fields is None
        or probe_missing_ack_fields["source"] != 0
    ):
        uca_miss_queue_env.coverage.sample_release(None, guard="missing_ack")
    if retry_after_ack["accepted"] and retry_after_ack_fields is not None:
        uca_miss_queue_env.coverage.sample_release(
            retry_after_ack_fields["source"], guard="complete"
        )
    if probe_missing_s3["accepted"] and (
        probe_missing_s3_fields is None
        or probe_missing_s3_fields["source"] != 0
    ):
        uca_miss_queue_env.coverage.sample_release(None, guard="missing_s3")
    if retry_after_s3["accepted"] and retry_after_s3_fields is not None:
        uca_miss_queue_env.coverage.sample_release(
            retry_after_s3_fields["source"], guard="complete"
        )

    actual = {
        "first_accepted": first["accepted"],
        "missing_finish_probe_accepted": probe_missing_finish["accepted"],
        "missing_finish_probe_source": (
            None if probe_missing_fields is None
            else probe_missing_fields["source"]
        ),
        "after_finish_retry_accepted": retry_after_finish["accepted"],
        "after_finish_retry_source": (
            None if retry_after_fields is None
            else retry_after_fields["source"]
        ),
        "after_finish_retry_address": (
            None if retry_after_fields is None
            else retry_after_fields["address"]
        ),
        "wrong_id_probe_accepted": probe_wrong_id["accepted"],
        "wrong_id_probe_source": (
            None if probe_wrong_fields is None
            else probe_wrong_fields["source"]
        ),
        "right_id_retry_accepted": retry_right_id["accepted"],
        "right_id_retry_source": (
            None if retry_right_fields is None
            else retry_right_fields["source"]
        ),
        "right_id_retry_address": (
            None if retry_right_fields is None
            else retry_right_fields["address"]
        ),
        "missing_ack_probe_accepted": probe_missing_ack["accepted"],
        "missing_ack_probe_source": (
            None if probe_missing_ack_fields is None
            else probe_missing_ack_fields["source"]
        ),
        "after_ack_retry_accepted": retry_after_ack["accepted"],
        "after_ack_retry_source": (
            None if retry_after_ack_fields is None
            else retry_after_ack_fields["source"]
        ),
        "after_ack_retry_address": (
            None if retry_after_ack_fields is None
            else retry_after_ack_fields["address"]
        ),
        "missing_s3_probe_accepted": probe_missing_s3["accepted"],
        "missing_s3_probe_source": (
            None if probe_missing_s3_fields is None
            else probe_missing_s3_fields["source"]
        ),
        "after_s3_retry_accepted": retry_after_s3["accepted"],
        "after_s3_retry_source": (
            None if retry_after_s3_fields is None
            else retry_after_s3_fields["source"]
        ),
        "after_s3_retry_address": (
            None if retry_after_s3_fields is None
            else retry_after_s3_fields["address"]
        ),
    }
    expected = {
        "first_accepted": True,
        "missing_finish_probe_accepted": True,
        "missing_finish_probe_source": 1,
        "after_finish_retry_accepted": True,
        "after_finish_retry_source": 0,
        "after_finish_retry_address": paddr2,
        "wrong_id_probe_accepted": True,
        "wrong_id_probe_source": 1,
        "right_id_retry_accepted": True,
        "right_id_retry_source": 0,
        "right_id_retry_address": paddr2,
        "missing_ack_probe_accepted": True,
        "missing_ack_probe_source": 1,
        "after_ack_retry_accepted": True,
        "after_ack_retry_source": 0,
        "after_ack_retry_address": paddr2,
        "missing_s3_probe_accepted": True,
        "missing_s3_probe_source": 1,
        "after_s3_retry_accepted": True,
        "after_s3_retry_source": 0,
        "after_s3_retry_address": paddr2,
    }
    ut_check("M-RELEASE-CONDITION", expected=expected, actual=actual)


@pytest.mark.scenario("S-RELEASE")
async def test_release_reuses_lowest_free_slot(uca_miss_queue_env, ut_check):
    paddr0 = 0x8D00
    vaddr0 = 0x8500
    paddr1 = 0x8D40
    vaddr1 = 0x8540
    paddr2 = 0x8D80
    vaddr2 = 0x8580
    paddr3 = 0x8DC0
    vaddr3 = 0x85C0
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr0, vaddr=vaddr0, cmd=M_XRD,
        source=2, req_id=60, tail_cycles=2,
    )
    second = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr1, vaddr=vaddr1, cmd=M_XRD,
        source=2, req_id=61, tail_cycles=2,
    )
    first_fields = first_acquire_fields(first)
    second_fields = first_acquire_fields(second)
    await uca_miss_queue_env.refill(
        miss_id=1, beat0=beat_pattern(0x14), beat1=beat_pattern(0x54),
        channel=channel_of(paddr1), sink=0x35, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=1, idle=3)
    reuse_high = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr2, vaddr=vaddr2, cmd=M_XRD,
        source=2, req_id=62, tail_cycles=2,
    )
    reuse_high_fields = first_acquire_fields(reuse_high)
    await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x15), beat1=beat_pattern(0x55),
        channel=channel_of(paddr0), sink=0x36, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=0, idle=3)
    reuse_low = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr3, vaddr=vaddr3, cmd=M_XRD,
        source=2, req_id=63, tail_cycles=2,
    )
    reuse_low_fields = first_acquire_fields(reuse_low)
    if reuse_high["accepted"] and reuse_high_fields is not None:
        uca_miss_queue_env.coverage.sample_release(reuse_high_fields["source"])
    if reuse_low["accepted"] and reuse_low_fields is not None:
        uca_miss_queue_env.coverage.sample_release(reuse_low_fields["source"])
    actual = {
        "first_source": None if first_fields is None else first_fields["source"],
        "second_source": None if second_fields is None else second_fields["source"],
        "reuse_high_accepted": reuse_high["accepted"],
        "reuse_high_source": (
            None if reuse_high_fields is None else reuse_high_fields["source"]
        ),
        "reuse_high_address": (
            None if reuse_high_fields is None else reuse_high_fields["address"]
        ),
        "reuse_low_accepted": reuse_low["accepted"],
        "reuse_low_source": (
            None if reuse_low_fields is None else reuse_low_fields["source"]
        ),
        "reuse_low_address": (
            None if reuse_low_fields is None else reuse_low_fields["address"]
        ),
    }
    expected = {
        "first_source": 0,
        "second_source": 1,
        "reuse_high_accepted": True,
        "reuse_high_source": 1,
        "reuse_high_address": paddr2,
        "reuse_low_accepted": True,
        "reuse_low_source": 0,
        "reuse_low_address": paddr3,
    }
    ut_check("M-RELEASE-REUSE", expected=expected, actual=actual)


@pytest.mark.scenario("S-RELEASE")
async def test_release_multi_slot_including_id0_and_id15(uca_miss_queue_env, ut_check):
    base_paddr = 0xA000
    base_vaddr = 0x9000
    await uca_miss_queue_env.reset()
    accepted = []
    sources = []
    for index in range(16):
        paddr = base_paddr + index * 64
        vaddr = base_vaddr + index * 64
        result = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=index, wait_cycles=1, tail_cycles=1,
        )
        fields = first_acquire_fields(result)
        accepted.append(result["accepted"])
        sources.append(None if fields is None else fields["source"])
    paddr15 = base_paddr + 15 * 64
    await uca_miss_queue_env.refill(
        miss_id=15, beat0=beat_pattern(0x18), beat1=beat_pattern(0x58),
        channel=channel_of(paddr15), sink=0x45, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=15, idle=3)
    paddr16 = base_paddr + 16 * 64
    reuse15 = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr16, vaddr=base_vaddr + 16 * 64, cmd=M_XRD,
        source=2, req_id=16, tail_cycles=2,
    )
    reuse15_fields = first_acquire_fields(reuse15)
    await uca_miss_queue_env.refill(
        miss_id=0, beat0=beat_pattern(0x19), beat1=beat_pattern(0x59),
        channel=channel_of(base_paddr), sink=0x46, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=0, idle=3)
    paddr17 = base_paddr + 17 * 64
    reuse0 = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr17, vaddr=base_vaddr + 17 * 64, cmd=M_XRD,
        source=2, req_id=17, tail_cycles=2,
    )
    reuse0_fields = first_acquire_fields(reuse0)
    paddr_middle = base_paddr + 7 * 64
    await uca_miss_queue_env.refill(
        miss_id=7, beat0=beat_pattern(0x1A), beat1=beat_pattern(0x5A),
        channel=channel_of(paddr_middle), sink=0x47, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=7, idle=3)
    paddr18 = base_paddr + 18 * 64
    reuse_middle = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr18, vaddr=base_vaddr + 18 * 64, cmd=M_XRD,
        source=2, req_id=18, tail_cycles=2,
    )
    reuse_middle_fields = first_acquire_fields(reuse_middle)
    if reuse15["accepted"] and reuse15_fields is not None:
        uca_miss_queue_env.coverage.sample_release(reuse15_fields["source"])
    if reuse0["accepted"] and reuse0_fields is not None:
        uca_miss_queue_env.coverage.sample_release(reuse0_fields["source"])
    if reuse_middle["accepted"] and reuse_middle_fields is not None:
        uca_miss_queue_env.coverage.sample_release(reuse_middle_fields["source"])
    actual = {
        "accepted": accepted,
        "sources": sources,
        "reuse15_accepted": reuse15["accepted"],
        "reuse15_source": (
            None if reuse15_fields is None else reuse15_fields["source"]
        ),
        "reuse15_address": (
            None if reuse15_fields is None else reuse15_fields["address"]
        ),
        "reuse0_accepted": reuse0["accepted"],
        "reuse0_source": None if reuse0_fields is None else reuse0_fields["source"],
        "reuse0_address": None if reuse0_fields is None else reuse0_fields["address"],
        "reuse_middle_accepted": reuse_middle["accepted"],
        "reuse_middle_source": (
            None if reuse_middle_fields is None
            else reuse_middle_fields["source"]
        ),
        "reuse_middle_address": (
            None if reuse_middle_fields is None
            else reuse_middle_fields["address"]
        ),
    }
    expected = {
        "accepted": [True] * 16,
        "sources": list(range(16)),
        "reuse15_accepted": True,
        "reuse15_source": 15,
        "reuse15_address": paddr16,
        "reuse0_accepted": True,
        "reuse0_source": 0,
        "reuse0_address": paddr17,
        "reuse_middle_accepted": True,
        "reuse_middle_source": 7,
        "reuse_middle_address": paddr18,
    }
    ut_check("M-RELEASE-SLOT", expected=expected, actual=actual)


@pytest.mark.scenario("S-STORE-FLAG")
async def test_store_flag_clear_and_restore(uca_miss_queue_env, ut_check):
    paddr_load = 0x8E00
    vaddr_load = 0x8600
    paddr_store = 0x8E40
    vaddr_store = 0x8640
    await uca_miss_queue_env.reset()
    initial = (await uca_miss_queue_env.run_cycles(1))[-1]["mshr_store_empty"]
    load = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr_load, vaddr=vaddr_load, cmd=M_XRD,
        source=2, req_id=30, tail_cycles=2,
    )
    after_load = trace_of(load)[-1]["mshr_store_empty"]
    store = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr_store, vaddr=vaddr_store, cmd=M_XWR,
        source=1, req_id=31, store_data=0x5A, store_mask=1 << 0,
        tail_cycles=3,
    )
    after_store = trace_of(store)[-1]["mshr_store_empty"]
    store_fields = first_acquire_fields(store)
    store_id = 1 if store_fields is None else store_fields["source"]
    await uca_miss_queue_env.refill(
        miss_id=store_id, beat0=beat_pattern(0x16), beat1=beat_pattern(0x56),
        channel=channel_of(paddr_store), sink=0x37, param=1,
        s2_cycles=1, drive_s2=False,
    )
    await uca_miss_queue_env.complete(miss_id=store_id, idle=3)
    after_release = (await uca_miss_queue_env.run_cycles(2))[-1]["mshr_store_empty"]
    uca_miss_queue_env.coverage.sample_store_flag(bool(initial))
    uca_miss_queue_env.coverage.sample_store_flag(bool(after_load))
    uca_miss_queue_env.coverage.sample_store_flag(bool(after_store))
    uca_miss_queue_env.coverage.sample_store_flag(bool(after_release))
    actual_clear = {
        "initial": initial,
        "after_load": after_load,
        "after_store": after_store,
        "store_accepted": store["accepted"],
    }
    expected_clear = {
        "initial": 1,
        "after_load": 1,
        "after_store": 0,
        "store_accepted": True,
    }
    ut_check("M-STORE-FLAG-CLEAR", expected=expected_clear, actual=actual_clear)
    actual_restore = {
        "initial": initial,
        "after_release": after_release,
    }
    expected_restore = {
        "initial": 1,
        "after_release": 1,
    }
    ut_check("M-STORE-FLAG-RESTORE", expected=expected_restore, actual=actual_restore)


@pytest.mark.scenario("S-WBQ")
async def test_wbq_blocked_port_rejects_without_side_effect(uca_miss_queue_env, ut_check):
    paddr = 0x8F00
    vaddr = 0x8700
    await uca_miss_queue_env.reset()
    blocked = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=34, wbq_block=1 << 0,
        wait_cycles=2, tail_cycles=1,
    )
    new_acquires = len(acquire_pulses(blocked))
    if not blocked["accepted"] and new_acquires == 0:
        uca_miss_queue_env.coverage.sample_wbq(blocked=True, held=True)
    actual = {
        "accepted": blocked["accepted"],
        "ready_history": blocked["ready_history"],
        "new_acquires": new_acquires,
    }
    expected = {
        "accepted": False,
        "ready_history": [0, 0],
        "new_acquires": 0,
    }
    ut_check("M-WBQ-BLOCK", expected=expected, actual=actual)


@pytest.mark.scenario("S-WBQ")
async def test_wbq_retry_after_clearing_backpressure(uca_miss_queue_env, ut_check):
    paddr = 0x8F40
    vaddr = 0x8740
    await uca_miss_queue_env.reset()
    blocked = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=35, wbq_block=1 << 0,
        wait_cycles=2, tail_cycles=1,
    )
    retry = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=35, wbq_block=0,
        wait_cycles=3, tail_cycles=2,
    )
    fields = first_acquire_fields(retry)
    if not blocked["accepted"] and not acquire_pulses(blocked):
        uca_miss_queue_env.coverage.sample_wbq(blocked=True, held=True)
    if retry["accepted"]:
        uca_miss_queue_env.coverage.sample_wbq(blocked=False, held=False)
    actual = {
        "blocked_accepted": blocked["accepted"],
        "retry_accepted": retry["accepted"],
        "retry_pulses": len(acquire_pulses(retry)),
        "retry_source": None if fields is None else fields["source"],
        "retry_address": None if fields is None else fields["address"],
        "retry_channel": None if fields is None else fields["channel"],
    }
    expected = {
        "blocked_accepted": False,
        "retry_accepted": True,
        "retry_pulses": 1,
        "retry_source": 0,
        "retry_address": block_addr(paddr),
        "retry_channel": channel_of(paddr),
    }
    ut_check("M-WBQ-RELEASE", expected=expected, actual=actual)


@pytest.mark.scenario("S-WBQ")
async def test_wbq_other_port_accepts_normally(uca_miss_queue_env, ut_check):
    blocked_paddr = 0x8F80
    blocked_vaddr = 0x8780
    other_paddr = 0x8FC0
    other_vaddr = 0x87C0
    await uca_miss_queue_env.reset()
    uca_miss_queue_env.set_wbq_block(1 << 0)
    parallel = await uca_miss_queue_env.enqueue_parallel(
        [
            {"port": 0, "paddr": blocked_paddr, "vaddr": blocked_vaddr,
             "cmd": M_XRD, "source": 2, "req_id": 36},
            {"port": 1, "paddr": other_paddr, "vaddr": other_vaddr,
             "cmd": M_XRD, "source": 2, "req_id": 37},
        ],
        wait_cycles=2,
        tail_cycles=2,
    )
    uca_miss_queue_env.set_wbq_block(0)
    fields = first_acquire_fields(parallel)
    pulses = acquire_pulses(parallel)
    if not parallel["accepted"][0]:
        uca_miss_queue_env.coverage.sample_wbq(blocked=True, held=True)
    if parallel["accepted"][1]:
        uca_miss_queue_env.coverage.sample_wbq(blocked=False, held=False)
    actual = {
        "accepted": parallel["accepted"],
        "blocked_ready": [row[0] for row in parallel["ready_history"]],
        "other_first_ready": parallel["ready_history"][0][1],
        "new_acquire_pulses": len(pulses),
        "source": None if fields is None else fields["source"],
        "address": None if fields is None else fields["address"],
        "channel": None if fields is None else fields["channel"],
    }
    expected = {
        "accepted": [False, True],
        "blocked_ready": [0, 0],
        "other_first_ready": 1,
        "new_acquire_pulses": 1,
        "source": 0,
        "address": block_addr(other_paddr),
        "channel": channel_of(other_paddr),
    }
    ut_check("M-WBQ-OTHER", expected=expected, actual=actual)


@pytest.mark.scenario("S-STORE-BLOCK")
async def test_store_block_query_match_mismatch_and_invalid(uca_miss_queue_env, ut_check):
    paddr = 0x9040
    vaddr = 0x9040
    other_paddr = 0x9080
    await uca_miss_queue_env.reset()
    no_entry = await uca_miss_queue_env.check_store_block(paddr=paddr, valid=1)
    no_entry_valid0 = await uca_miss_queue_env.check_store_block(paddr=paddr, valid=0)
    first = await uca_miss_queue_env.enqueue(
        port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
        source=2, req_id=38, tail_cycles=2,
    )
    matched = await uca_miss_queue_env.check_store_block(paddr=paddr, valid=1)
    other = await uca_miss_queue_env.check_store_block(paddr=other_paddr, valid=1)
    valid0 = await uca_miss_queue_env.check_store_block(paddr=paddr, valid=0)
    uca_miss_queue_env.coverage.sample_store_block(
        "match" if matched["store_block"] else "nomatch"
    )
    uca_miss_queue_env.coverage.sample_store_block(
        "match" if other["store_block"] else "nomatch"
    )
    uca_miss_queue_env.coverage.sample_store_block(
        "match" if no_entry["store_block"] else "nomatch"
    )
    if not no_entry_valid0["store_block"] and not valid0["store_block"]:
        uca_miss_queue_env.coverage.sample_store_block("valid0")
    actual_match = {
        "accepted": first["accepted"],
        "store_block": matched["store_block"],
    }
    expected_match = {
        "accepted": True,
        "store_block": 1,
    }
    ut_check("M-STORE-BLOCK-MATCH", expected=expected_match, actual=actual_match)
    actual_nomatch = {
        "no_entry": no_entry["store_block"],
        "other_block": other["store_block"],
    }
    expected_nomatch = {
        "no_entry": 0,
        "other_block": 0,
    }
    ut_check("M-STORE-BLOCK-NOMATCH", expected=expected_nomatch, actual=actual_nomatch)
    actual_valid0 = {
        "no_entry": no_entry_valid0["store_block"],
        "with_entry": valid0["store_block"],
    }
    expected_valid0 = {
        "no_entry": 0,
        "with_entry": 0,
    }
    ut_check("M-STORE-BLOCK-VALID0", expected=expected_valid0, actual=actual_valid0)
