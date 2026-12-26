"""Reproducible constrained-random scenario coverage on the real DUT."""

import random

import pytest

from suites.memblock.dcache.testbenches.miss_queue.env.ucagent import (
    M_XA_ADD,
    M_XA_SWAP,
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


def _rng(request):
    seed = request.config.getoption("toffee_ut_seed")
    return random.Random(f"{seed}:{request.node.name}")


def _paddr(rng):
    return rng.randrange(1, 1 << 30) << 6


def _vaddr(rng):
    return rng.randrange(0, 1 << 40) << 6


def _req_id(rng):
    return rng.randrange(64)


def _trace(result):
    return [
        snap
        for pair in zip(result["pre"], result["snaps"])
        for snap in pair
    ]


def _acquire_pulses(trace):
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


def _pulses_of(result):
    return _acquire_pulses(_trace(result))


def _first_acquire(result):
    pulses = _pulses_of(result)
    if not pulses:
        return None
    fields = dict(pulses[0]["fields"])
    fields["channel"] = pulses[0]["channel"]
    return fields


def _first_handled(result, port):
    for snap in _trace(result):
        entry = snap["resp"][port]
        if entry["handled"]:
            return dict(entry)
    return None


def _finish_pulses(trace):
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


def _first_valid_snapshot(trace, path):
    for snap in trace:
        current = snap
        for key in path:
            current = current[key]
        if current.get("valid"):
            return current
    return None


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-ACQUIRE")
async def test_random_alloc_port_fields_and_side_effects(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    fields_actual = []
    fields_expected = []
    side_actual = []
    side_expected = []
    for _ in range(4):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        port = rng.randrange(4)
        source = rng.choice([0, 2])
        req_id = _req_id(rng)
        result = await uca_miss_queue_env.enqueue(
            port=port, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=source, req_id=req_id, wait_cycles=4, tail_cycles=3,
        )
        trace = _trace(result)
        pulses = _pulses_of(result)
        fields = _first_acquire(result)
        handled = _first_handled(result, port)
        fields_actual.append({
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
        })
        fields_expected.append({
            "accepted": True,
            "port": port,
            "pulses": 1,
            "channel": channel_of(paddr),
            "opcode": TL_ACQUIRE_BLOCK,
            "size": 6,
            "address": block_addr(paddr),
            "source": 0,
            "alias": dcache_alias(vaddr),
            "vaddr": vaddr >> 6,
        })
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
        side_actual.append({
            "accepted": result["accepted"],
            "port_handled": None if handled is None else handled["handled"],
            "port_id": None if handled is None else handled["id"],
            "acquire_pulses": len(pulses),
            "other_channel_valid": other_valid,
            "quiet_after": quiet_after,
        })
        side_expected.append({
            "accepted": True,
            "port_handled": None if port == 0 else 1,
            "port_id": None if port == 0 else 0,
            "acquire_pulses": 1,
            "other_channel_valid": False,
            "quiet_after": True,
        })
    ut_check("M-ALLOC-FIELDS", expected=fields_expected, actual=fields_actual)
    ut_check(
        "M-ALLOC-SIDE-EFFECT",
        expected=side_expected,
        actual=side_actual,
    )


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-PRIORITY")
async def test_random_alloc_priority_and_release_reuse(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    priority_actual = []
    priority_expected = []
    reuse_actual = []
    reuse_expected = []
    for _ in range(2):
        await uca_miss_queue_env.reset()
        base_paddr = rng.randrange(1, 1 << 28) << 6
        base_vaddr = rng.randrange(0, 1 << 32) << 6
        for index in range(3):
            paddr = base_paddr + index * 64
            vaddr = base_vaddr + index * 64
            port = rng.randrange(4)
            result = await uca_miss_queue_env.enqueue(
                port=port, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
                source=2, req_id=_req_id(rng), tail_cycles=1,
            )
            fields = _first_acquire(result)
            priority_actual.append({
                "accepted": result["accepted"],
                "source": None if fields is None else fields["source"],
                "address": None if fields is None else fields["address"],
            })
            priority_expected.append({
                "accepted": True,
                "source": index,
                "address": paddr,
            })
        release_id = rng.randrange(3)
        await uca_miss_queue_env.refill(
            miss_id=release_id,
            beat0=rng.getrandbits(256), beat1=rng.getrandbits(256),
            channel=channel_of(base_paddr + release_id * 64),
            sink=rng.randrange(1024), param=rng.randrange(4),
            s2_cycles=2, drive_s2=False, tail_cycles=0,
        )
        completed = await uca_miss_queue_env.complete(miss_id=release_id, idle=3)
        retry = await uca_miss_queue_env.enqueue(
            port=rng.randrange(4),
            paddr=base_paddr + 3 * 64,
            vaddr=base_vaddr + 3 * 64,
            cmd=M_XRD, source=2, req_id=_req_id(rng), tail_cycles=1,
        )
        retry_fields = _first_acquire(retry)
        reuse_actual.append({
            "accepted": retry["accepted"],
            "source": (
                None if retry_fields is None else retry_fields["source"]
            ),
            "address": (
                None if retry_fields is None else retry_fields["address"]
            ),
            "release_completed": completed is not None,
        })
        reuse_expected.append({
            "accepted": True,
            "source": release_id,
            "address": base_paddr + 3 * 64,
            "release_completed": True,
        })
    ut_check("M-ALLOC-PRIORITY", expected=priority_expected, actual=priority_actual)
    ut_check("M-ALLOC-REUSE", expected=reuse_expected, actual=reuse_actual)


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-WINDOW")
async def test_random_merge_accept_closed_and_alias(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    accept_actual = []
    accept_expected = []
    closed_actual = []
    closed_expected = []
    alias_actual = []
    alias_expected = []
    for _ in range(2):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        merge_port = rng.choice([1, 2, 3])
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=0, req_id=_req_id(rng), tail_cycles=1,
        )
        first_fields = _first_acquire(first)
        merge = await uca_miss_queue_env.enqueue(
            port=merge_port, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=0, req_id=_req_id(rng), tail_cycles=1,
        )
        handled = _first_handled(merge, merge_port)
        accept_actual.append({
            "first_accepted": first["accepted"],
            "first_source": (
                None if first_fields is None else first_fields["source"]
            ),
            "merge_accepted": merge["accepted"],
            "handled": None if handled is None else handled["handled"],
            "entry_id": None if handled is None else handled["id"],
            "new_acquire_pulses": len(_pulses_of(merge)),
        })
        accept_expected.append({
            "first_accepted": True,
            "first_source": 0,
            "merge_accepted": True,
            "handled": 1,
            "entry_id": 0,
            "new_acquire_pulses": 0,
        })
        grant = await uca_miss_queue_env.send_grant_beat(
            channel=channel_of(paddr), miss_id=0, beat_index=0,
            data=beat_pattern(rng.randrange(256)),
            sink=rng.randrange(1024), wait_cycles=4,
        )
        closed = await uca_miss_queue_env.enqueue(
            port=rng.choice([1, 2, 3]), paddr=paddr, vaddr=vaddr,
            cmd=M_XRD, source=0, req_id=_req_id(rng),
            wait_cycles=2, tail_cycles=1,
        )
        closed_actual.append({
            "first_accepted": first["accepted"],
            "grant_accepted": grant["accepted"],
            "closed_accepted": closed["accepted"],
            "ready_history": closed["ready_history"],
            "new_acquire_pulses": len(_pulses_of(closed)),
        })
        closed_expected.append({
            "first_accepted": True,
            "grant_accepted": True,
            "closed_accepted": False,
            "ready_history": [0, 0],
            "new_acquire_pulses": 0,
        })

        await uca_miss_queue_env.reset()
        alias_paddr = _paddr(rng)
        alias_vaddr = _vaddr(rng)
        alias_port = rng.choice([1, 2, 3])
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=alias_paddr, vaddr=alias_vaddr, cmd=M_XRD,
            source=0, req_id=_req_id(rng), tail_cycles=1,
        )
        mismatch = await uca_miss_queue_env.enqueue(
            port=alias_port, paddr=alias_paddr,
            vaddr=alias_vaddr ^ (1 << 12), cmd=M_XRD,
            source=0, req_id=_req_id(rng), wait_cycles=2, tail_cycles=1,
        )
        alias_actual.append({
            "first_accepted": first["accepted"],
            "mismatch_accepted": mismatch["accepted"],
            "ready_history": mismatch["ready_history"],
            "new_acquire_pulses": len(_pulses_of(mismatch)),
        })
        alias_expected.append({
            "first_accepted": True,
            "mismatch_accepted": False,
            "ready_history": [0, 0],
            "new_acquire_pulses": 0,
        })
    ut_check("M-MERGE-ACCEPT", expected=accept_expected, actual=accept_actual)
    ut_check("M-MERGE-CLOSED", expected=closed_expected, actual=closed_actual)
    ut_check("M-MERGE-ALIAS", expected=alias_expected, actual=alias_actual)


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-MULTIPORT")
async def test_random_multiport_merge_and_single_entry(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    actual = []
    expected = []
    for _ in range(2):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        other_port = rng.choice([1, 2, 3])
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=0, req_id=_req_id(rng), tail_cycles=1,
        )
        parallel = await uca_miss_queue_env.enqueue_parallel(
            [
                {"port": 0, "paddr": paddr, "vaddr": vaddr, "cmd": M_XRD,
                 "source": 0, "req_id": _req_id(rng)},
                {"port": other_port, "paddr": paddr, "vaddr": vaddr,
                 "cmd": M_XRD, "source": 0, "req_id": _req_id(rng)},
            ],
            wait_cycles=2, tail_cycles=1,
        )
        first_fields = _first_acquire(first)
        handled = _first_handled(parallel, other_port)
        actual.append({
            "first_accepted": first["accepted"],
            "first_source": (
                None if first_fields is None else first_fields["source"]
            ),
            "parallel_accepted": parallel["accepted"],
            "other_handled": None if handled is None else handled["handled"],
            "other_entry_id": None if handled is None else handled["id"],
            "new_acquire_pulses": len(_pulses_of(parallel)),
        })
        expected.append({
            "first_accepted": True,
            "first_source": 0,
            "parallel_accepted": [True, True],
            "other_handled": 1,
            "other_entry_id": 0,
            "new_acquire_pulses": 0,
        })
    ut_check("M-MERGE-MULTIPORT", expected=expected, actual=actual)


@pytest.mark.random
@pytest.mark.scenario("S-STORE-PERM")
async def test_random_store_partial_and_full_permissions(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    partial_actual = []
    partial_expected = []
    full_actual = []
    full_expected = []
    for index in range(4):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        data = rng.getrandbits(512)
        if index < 2:
            mask = rng.getrandbits(64) or 1
            if mask == (1 << 64) - 1:
                mask ^= 1
            full_overwrite = False
        else:
            full_overwrite = True
            mask = (
                (1 << 64) - 1
                if index == 3
                else (rng.getrandbits(64) or 1)
            )
        result = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XWR,
            source=1, req_id=_req_id(rng), store_data=data,
            store_mask=mask, full_overwrite=full_overwrite,
            tail_cycles=2,
        )
        fields = _first_acquire(result)
        record = {
            "accepted": result["accepted"],
            "pulses": len(_pulses_of(result)),
            "channel": None if fields is None else fields["channel"],
            "opcode": None if fields is None else fields["opcode"],
            "param": None if fields is None else fields["param"],
            "size": None if fields is None else fields["size"],
            "source": None if fields is None else fields["source"],
            "address": None if fields is None else fields["address"],
        }
        if index < 2:
            partial_actual.append(record)
            partial_expected.append({
                "accepted": True,
                "pulses": 1,
                "channel": channel_of(paddr),
                "opcode": TL_ACQUIRE_BLOCK,
                "param": 1,
                "size": 6,
                "source": 0,
                "address": block_addr(paddr),
            })
        else:
            full_actual.append(record)
            full_expected.append({
                "accepted": True,
                "pulses": 1,
                "channel": channel_of(paddr),
                "opcode": TL_ACQUIRE_PERM,
                "param": 1,
                "size": 6,
                "source": 0,
                "address": block_addr(paddr),
            })
    ut_check(
        "M-STORE-PARTIAL-PERM",
        expected=partial_expected,
        actual=partial_actual,
    )
    ut_check("M-STORE-FULL-PERM", expected=full_expected, actual=full_actual)


@pytest.mark.random
@pytest.mark.scenario("S-STORE-DATA")
async def test_random_store_data_merge_and_full_mask(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    partial_actual = []
    partial_expected = []
    full_actual = []
    full_expected = []
    for index in range(4):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        beat0 = rng.getrandbits(256)
        beat1 = rng.getrandbits(256)
        background = line_from_beats(beat0, beat1)
        store_data = rng.getrandbits(512)
        if index < 2:
            mask = rng.getrandbits(64) or 1
            if mask == (1 << 64) - 1:
                mask ^= 1
            expected_line = merge_store_bytes(
                background, [(store_data, mask)]
            )
        else:
            mask = (1 << 64) - 1
            expected_line = store_data
        result = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XWR,
            source=1, req_id=_req_id(rng), store_data=store_data,
            store_mask=mask, full_overwrite=(index >= 2), tail_cycles=2,
        )
        refill = await uca_miss_queue_env.refill(
            miss_id=0, beat0=beat0, beat1=beat1,
            channel=channel_of(paddr), sink=rng.randrange(1024),
            param=rng.randrange(4), s2_cycles=3, drive_s2=True,
            tail_cycles=1,
        )
        trace = _trace(refill)
        info = _first_valid_snapshot(trace, ("refill_info",))
        main_req = _first_valid_snapshot(trace, ("main_pipe_req",))
        record = {
            "accepted": result["accepted"],
            "refill_info_valid": info is not None,
            "store_data": None if info is None else info["data"],
            "expected_data": expected_line,
            "store_mask": None if info is None else info["mask"],
            "main_pipe_cmd": None if main_req is None else main_req["cmd"],
            "main_pipe_addr": None if main_req is None else main_req["addr"],
            "main_pipe_vaddr": None if main_req is None else main_req["vaddr"],
            "main_pipe_source": (
                None if main_req is None else main_req["source"]
            ),
        }
        expected_record = {
            "accepted": True,
            "refill_info_valid": True,
            "store_data": expected_line,
            "expected_data": expected_line,
            "store_mask": (1 << 64) - 1,
            "main_pipe_cmd": M_XWR,
            "main_pipe_addr": block_addr(paddr),
            "main_pipe_vaddr": vaddr,
            "main_pipe_source": 1,
        }
        if index < 2:
            partial_actual.append(record)
            partial_expected.append(expected_record)
        else:
            full_actual.append(record)
            full_expected.append(expected_record)
    ut_check(
        "M-STORE-BYTE-MERGE",
        expected=partial_expected,
        actual=partial_actual,
    )
    ut_check("M-STORE-MASK-ALL1", expected=full_expected, actual=full_actual)


@pytest.mark.random
@pytest.mark.scenario("S-AMO")
async def test_random_amo_and_btot_fields(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    amo_actual = []
    amo_expected = []
    btot_actual = []
    btot_expected = []
    for index in range(3):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        cmd = rng.choice([M_XA_ADD, M_XA_SWAP])
        word_idx = rng.randrange(8)
        amo_data = rng.getrandbits(128)
        amo_mask = rng.getrandbits(16)
        amo_cmp = rng.getrandbits(128)
        is_btot = index == 0
        occupy_way = rng.randrange(16) if is_btot else 0
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=cmd,
            source=2, req_id=_req_id(rng), word_idx=word_idx,
            amo_data=amo_data, amo_mask=amo_mask, amo_cmp=amo_cmp,
            is_btot=is_btot, occupy_way=occupy_way, tail_cycles=1,
        )
        acquires = _first_acquire(first)
        refill = await uca_miss_queue_env.refill(
            miss_id=0, beat0=rng.getrandbits(256),
            beat1=rng.getrandbits(256),
            channel=channel_of(paddr), sink=rng.randrange(1024),
            param=rng.randrange(4), s2_cycles=3, drive_s2=False,
            tail_cycles=0,
        )
        main_req = _first_valid_snapshot(_trace(refill), ("main_pipe_req",))
        record = {
            "accepted": first["accepted"],
            "channel": None if acquires is None else acquires["channel"],
            "main_pipe_valid": main_req is not None,
            "miss_id": None if main_req is None else main_req["miss_id"],
            "cmd": None if main_req is None else main_req["cmd"],
            "word_idx": None if main_req is None else main_req["word_idx"],
            "amo_data": None if main_req is None else main_req["amo_data"],
            "amo_mask": None if main_req is None else main_req["amo_mask"],
            "amo_cmp": None if main_req is None else main_req["amo_cmp"],
            "addr": None if main_req is None else main_req["addr"],
            "vaddr": None if main_req is None else main_req["vaddr"],
            "source": None if main_req is None else main_req["source"],
            "occupy_way": (
                None if main_req is None else main_req["occupy_way"]
            ),
        }
        expected_record = {
            "accepted": True,
            "channel": channel_of(paddr),
            "main_pipe_valid": True,
            "miss_id": 0,
            "cmd": cmd,
            "word_idx": word_idx,
            "amo_data": amo_data,
            "amo_mask": amo_mask,
            "amo_cmp": amo_cmp,
            "addr": block_addr(paddr),
            "vaddr": vaddr,
            "source": 2,
            "occupy_way": occupy_way,
        }
        amo_actual.append(record)
        amo_expected.append(expected_record)
        if is_btot:
            btot_actual.append({
                "accepted": first["accepted"],
                "main_pipe_valid": main_req is not None,
                "miss_id": None if main_req is None else main_req["miss_id"],
                "occupy_way": (
                    None if main_req is None else main_req["occupy_way"]
                ),
                "source": None if main_req is None else main_req["source"],
            })
            btot_expected.append({
                "accepted": True,
                "main_pipe_valid": True,
                "miss_id": 0,
                "occupy_way": occupy_way,
                "source": 2,
            })
    ut_check("M-AMO-FIELDS", expected=amo_expected, actual=amo_actual)
    ut_check("M-AMO-BTOT", expected=btot_expected, actual=btot_actual)


@pytest.mark.random
@pytest.mark.scenario("S-REFILL")
async def test_random_refill_assembly_install_and_info(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    assemble_actual = []
    assemble_expected = []
    install_actual = []
    install_expected = []
    info_actual = []
    info_expected = []
    for _ in range(3):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        word_idx = rng.randrange(8)
        beat0 = rng.getrandbits(256)
        beat1 = rng.getrandbits(256)
        expected_line = line_from_beats(beat0, beat1)
        sink = rng.randrange(1024)
        param = rng.randrange(4)
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=_req_id(rng), word_idx=word_idx,
            tail_cycles=1,
        )
        refill = await uca_miss_queue_env.refill(
            miss_id=0, beat0=beat0, beat1=beat1,
            channel=channel_of(paddr), sink=sink, param=param,
            s2_cycles=3, drive_s2=True, tail_cycles=1,
        )
        trace = _trace(refill)
        main_req = _first_valid_snapshot(trace, ("main_pipe_req",))
        info = _first_valid_snapshot(trace, ("refill_info",))
        assemble_actual.append({
            "accepted": first["accepted"],
            "refill_info_valid": info is not None,
            "store_data": None if info is None else info["data"],
            "expected_line": expected_line,
        })
        assemble_expected.append({
            "accepted": True,
            "refill_info_valid": True,
            "store_data": expected_line,
            "expected_line": expected_line,
        })
        install_actual.append({
            "main_pipe_valid": main_req is not None,
            "miss_id": None if main_req is None else main_req["miss_id"],
            "cmd": None if main_req is None else main_req["cmd"],
            "addr": None if main_req is None else main_req["addr"],
            "vaddr": None if main_req is None else main_req["vaddr"],
            "source": None if main_req is None else main_req["source"],
            "word_idx": None if main_req is None else main_req["word_idx"],
            "occupy_way": (
                None if main_req is None else main_req["occupy_way"]
            ),
        })
        install_expected.append({
            "main_pipe_valid": True,
            "miss_id": 0,
            "cmd": M_XRD,
            "addr": block_addr(paddr),
            "vaddr": vaddr,
            "source": 2,
            "word_idx": word_idx,
            "occupy_way": 0,
        })
        info_actual.append({
            "valid": info is not None,
            "data": None if info is None else info["data"],
            "mask": None if info is None else info["mask"],
            "param": None if info is None else info["param"],
            "denied": None if info is None else info["denied"],
            "corrupt": None if info is None else info["corrupt"],
        })
        info_expected.append({
            "valid": True,
            "data": expected_line,
            "mask": (1 << 64) - 1,
            "param": param,
            "denied": 0,
            "corrupt": 0,
        })
    ut_check("M-REFILL-ASSEMBLE", expected=assemble_expected, actual=assemble_actual)
    ut_check("M-REFILL-INSTALL", expected=install_expected, actual=install_actual)
    ut_check("M-REFILL-INFO", expected=info_expected, actual=info_actual)


@pytest.mark.random
@pytest.mark.scenario("S-REFILL-ERR")
async def test_random_refill_error_pattern_accumulation(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    actual = []
    expected = []
    for _ in range(4):
        await uca_miss_queue_env.reset()
        pattern = rng.randrange(1, 16)
        denied = (bool(pattern & 1), bool(pattern & 2))
        corrupt = (bool(pattern & 4), bool(pattern & 8))
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        beat0 = rng.getrandbits(256)
        beat1 = rng.getrandbits(256)
        expected_line = line_from_beats(beat0, beat1)
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=_req_id(rng), tail_cycles=1,
        )
        refill = await uca_miss_queue_env.refill(
            miss_id=0, beat0=beat0, beat1=beat1,
            denied=denied, corrupt=corrupt,
            channel=channel_of(paddr), sink=rng.randrange(1024),
            param=rng.randrange(4), s2_cycles=2, drive_s2=True,
            tail_cycles=1,
        )
        info = _first_valid_snapshot(_trace(refill), ("refill_info",))
        actual.append({
            "accepted": first["accepted"],
            "beats_accepted": [beat["accepted"] for beat in refill["beats"]],
            "info_valid": info is not None,
            "denied": None if info is None else info["denied"],
            "corrupt": None if info is None else info["corrupt"],
            "data": None if info is None else info["data"],
            "expected_data": expected_line,
            "mask": None if info is None else info["mask"],
        })
        expected.append({
            "accepted": True,
            "beats_accepted": [True, True],
            "info_valid": True,
            "denied": int(any(denied)),
            "corrupt": int(any(corrupt)),
            "data": expected_line,
            "expected_data": expected_line,
            "mask": (1 << 64) - 1,
        })
    ut_check("M-REFILL-ERR-ACCUM", expected=expected, actual=actual)


@pytest.mark.random
@pytest.mark.scenario("S-FINISH")
async def test_random_finish_sink_route_and_completion(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    value_actual = []
    value_expected = []
    route_actual = []
    route_expected = []
    completion_actual = []
    completion_expected = []
    for _ in range(3):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        sink = rng.randrange(1, 1 << 10)
        channel = channel_of(paddr)
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=_req_id(rng), tail_cycles=1,
        )
        grant = await uca_miss_queue_env.send_grant_beat(
            channel=channel, miss_id=0, beat_index=0,
            data=rng.getrandbits(256), sink=sink,
            opcode=TL_GRANT_DATA, wait_cycles=4,
        )
        trace = _trace(grant)
        pulses = _finish_pulses(trace)
        target = [pulse for pulse in pulses if pulse["channel"] == channel]
        other = [pulse for pulse in pulses if pulse["channel"] != channel]
        value_actual.append({
            "grant_accepted": grant["accepted"],
            "valid": bool(target),
            "sink": None if not target else target[0]["fields"]["sink"],
        })
        value_expected.append({
            "grant_accepted": True,
            "valid": True,
            "sink": sink,
        })
        route_actual.append({
            "target_channel": channel,
            "target_pulses": len(target),
            "other_channel_pulses": len(other),
            "target_channels": [pulse["channel"] for pulse in target],
        })
        route_expected.append({
            "target_channel": channel,
            "target_pulses": 1,
            "other_channel_pulses": 0,
            "target_channels": [channel],
        })
        completion_actual.append({
            "grant_accepted": grant["accepted"],
            "finish_seen": bool(target),
            "bounded": bool(target) and target[0]["start"] <= 8,
        })
        completion_expected.append({
            "grant_accepted": True,
            "finish_seen": True,
            "bounded": True,
        })
    ut_check("M-FINISH-VALUE", expected=value_expected, actual=value_actual)
    ut_check("M-FINISH-ROUTE", expected=route_expected, actual=route_actual)
    ut_check(
        "M-FINISH-COMPLETION",
        expected=completion_expected,
        actual=completion_actual,
    )


@pytest.mark.random
@pytest.mark.scenario("S-BLOCK")
async def test_random_block_match_and_mismatch_after_last_beat(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    match_actual = []
    match_expected = []
    mismatch_actual = []
    mismatch_expected = []
    for _ in range(3):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        other_paddr = block_addr(paddr) ^ (1 << 7)
        alias_vaddr = vaddr ^ (1 << 12)
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=_req_id(rng), tail_cycles=1,
        )
        refill = await uca_miss_queue_env.refill(
            miss_id=0, beat0=rng.getrandbits(256),
            beat1=rng.getrandbits(256),
            channel=channel_of(paddr), sink=rng.randrange(1024),
            param=rng.randrange(4), s2_cycles=1, drive_s2=False,
            tail_cycles=0,
        )
        late = await uca_miss_queue_env.check_block(paddr=paddr, vaddr=vaddr)
        other = await uca_miss_queue_env.check_block(paddr=other_paddr, vaddr=vaddr)
        alias = await uca_miss_queue_env.check_block(paddr=paddr, vaddr=alias_vaddr)
        match_actual.append({
            "accepted": first["accepted"],
            "beats_accepted": [beat["accepted"] for beat in refill["beats"]],
            "probe": late["probe_block"],
            "replace": late["replace_block"],
        })
        match_expected.append({
            "accepted": True,
            "beats_accepted": [True, True],
            "probe": 1,
            "replace": 1,
        })
        mismatch_actual.append({
            "other_probe": other["probe_block"],
            "other_replace": other["replace_block"],
            "alias_probe": alias["probe_block"],
            "alias_replace": alias["replace_block"],
        })
        mismatch_expected.append({
            "other_probe": 0,
            "other_replace": 0,
            "alias_probe": 0,
            "alias_replace": 0,
        })
    ut_check("M-BLOCK-MATCH", expected=match_expected, actual=match_actual)
    ut_check(
        "M-BLOCK-MISMATCH",
        expected=mismatch_expected,
        actual=mismatch_actual,
    )


@pytest.mark.random
@pytest.mark.scenario("S-CMO")
async def test_random_cmo_mapping_channels_and_responses(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    records = {}
    modes = ["ok", "denied", "corrupt"]
    rng.shuffle(modes)
    for opcode in range(3):
        address = rng.randrange(1, 1 << 24) << 6
        mode = modes[opcode]
        denied = mode == "denied"
        corrupt = mode == "corrupt"
        result = await uca_miss_queue_env.cmo_request(
            opcode=opcode, address=address, denied=denied,
            corrupt=corrupt, wait_cycles=4, response_cycles=6,
        )
        pulses = _pulses_of(result)
        fields = None
        if pulses:
            fields = dict(pulses[0]["fields"])
            fields["channel"] = pulses[0]["channel"]
        response = result["response"]
        records[opcode] = {
            "address": address,
            "accepted": result["accepted"],
            "fields": fields,
            "channel": result["channel"],
            "response": response,
            "denied": denied,
            "corrupt": corrupt,
            "mode": mode,
        }
    cell_names = {0: "M-CMO-CLEAN", 1: "M-CMO-FLUSH", 2: "M-CMO-INVAL"}
    expected_codes = {0: 12, 1: 13, 2: 14}
    for opcode in range(3):
        item = records[opcode]
        fields = item["fields"]
        ut_check(
            cell_names[opcode],
            expected={
                "accepted": True,
                "channel": channel_of(item["address"]),
                "opcode": expected_codes[opcode],
            },
            actual={
                "accepted": item["accepted"],
                "channel": None if fields is None else fields["channel"],
                "opcode": None if fields is None else fields["opcode"],
            },
        )
    fields_actual = [
        {
            "size": None if records[opcode]["fields"] is None else records[opcode]["fields"]["size"],
            "source": None if records[opcode]["fields"] is None else records[opcode]["fields"]["source"],
            "address": None if records[opcode]["fields"] is None else records[opcode]["fields"]["address"],
            "expected_address": block_addr(records[opcode]["address"]),
        }
        for opcode in range(3)
    ]
    fields_expected = [
        {
            "size": 6,
            "source": 17,
            "address": block_addr(records[opcode]["address"]),
            "expected_address": block_addr(records[opcode]["address"]),
        }
        for opcode in range(3)
    ]
    ut_check("M-CMO-FIELDS", expected=fields_expected, actual=fields_actual)
    channel_actual = []
    channel_expected = []
    for opcode in range(3):
        item = records[opcode]
        fields = item["fields"]
        channel_actual.append({
            "address": item["address"],
            "expected_channel": channel_of(item["address"]),
            "channel": None if fields is None else fields["channel"],
        })
        channel_expected.append({
            "address": item["address"],
            "expected_channel": channel_of(item["address"]),
            "channel": channel_of(item["address"]),
        })
    ut_check("M-CMO-CHANNEL", expected=channel_expected, actual=channel_actual)
    cell_for_mode = {
        "ok": "M-CMO-RESP-OK",
        "denied": "M-CMO-RESP-DENIED",
        "corrupt": "M-CMO-RESP-CORRUPT",
    }
    for opcode in range(3):
        item = records[opcode]
        response = item["response"]
        ut_check(
            cell_for_mode[item["mode"]],
            expected={
                "valid": True,
                "denied": item["denied"],
                "corrupt": item["corrupt"],
                "channel": channel_of(item["address"]),
            },
            actual={
                "valid": response is not None and bool(response["cmo_resp"]),
                "denied": None if response is None else bool(response["cmo_denied"]),
                "corrupt": None if response is None else bool(response["cmo_corrupt"]),
                "channel": item["channel"],
            },
        )
    first_opcode = rng.randrange(3)
    next_opcode = rng.randrange(3)
    first_address = rng.randrange(1, 1 << 24) << 6
    next_address = rng.randrange(1, 1 << 24) << 6
    combined = await uca_miss_queue_env.cmo_request(
        opcode=first_opcode, address=first_address, denied=False,
        corrupt=False, wait_cycles=4, response_cycles=6,
        next_opcode=next_opcode, next_address=next_address,
    )
    first_pulses = _pulses_of(combined)
    first_fields = None
    if first_pulses:
        first_fields = dict(first_pulses[0]["fields"])
        first_fields["channel"] = first_pulses[0]["channel"]
    next_result = combined["next"]
    next_fields = None
    if next_result is not None and _pulses_of(next_result):
        next_fields = dict(_pulses_of(next_result)[0]["fields"])
        next_fields["channel"] = _pulses_of(next_result)[0]["channel"]
    ut_check(
        "M-CMO-NEXT",
        expected={
            "first_accepted": True,
            "first_opcode": 12 + first_opcode,
            "next_accepted": True,
            "next_opcode": 12 + next_opcode,
            "next_channel": channel_of(next_address),
            "next_size": 6,
            "next_source": 17,
        },
        actual={
            "first_accepted": combined["accepted"],
            "first_opcode": None if first_fields is None else first_fields["opcode"],
            "next_accepted": None if next_result is None else next_result["accepted"],
            "next_opcode": None if next_fields is None else next_fields["opcode"],
            "next_channel": None if next_fields is None else next_fields["channel"],
            "next_size": None if next_fields is None else next_fields["size"],
            "next_source": None if next_fields is None else next_fields["source"],
        },
    )


@pytest.mark.random
@pytest.mark.scenario("S-WBQ")
async def test_random_wbq_block_and_retry_on_nonzero_ports(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    block_actual = []
    block_expected = []
    release_actual = []
    release_expected = []
    for _ in range(3):
        await uca_miss_queue_env.reset()
        port = rng.choice([1, 2, 3])
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        req_id = _req_id(rng)
        blocked = await uca_miss_queue_env.enqueue(
            port=port, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=req_id, wbq_block=1 << port,
            wait_cycles=2, tail_cycles=1,
        )
        retry = await uca_miss_queue_env.enqueue(
            port=port, paddr=paddr, vaddr=vaddr, cmd=M_XRD,
            source=2, req_id=req_id, wbq_block=0,
            wait_cycles=3, tail_cycles=2,
        )
        fields = _first_acquire(retry)
        block_actual.append({
            "accepted": blocked["accepted"],
            "ready_history": blocked["ready_history"],
            "new_acquires": len(_pulses_of(blocked)),
        })
        block_expected.append({
            "accepted": False,
            "ready_history": [0, 0],
            "new_acquires": 0,
        })
        release_actual.append({
            "blocked_accepted": blocked["accepted"],
            "retry_accepted": retry["accepted"],
            "retry_pulses": len(_pulses_of(retry)),
            "retry_source": None if fields is None else fields["source"],
            "retry_address": None if fields is None else fields["address"],
            "retry_channel": None if fields is None else fields["channel"],
        })
        release_expected.append({
            "blocked_accepted": False,
            "retry_accepted": True,
            "retry_pulses": 1,
            "retry_source": 0,
            "retry_address": block_addr(paddr),
            "retry_channel": channel_of(paddr),
        })
    ut_check("M-WBQ-BLOCK", expected=block_expected, actual=block_actual)
    ut_check("M-WBQ-RELEASE", expected=release_expected, actual=release_actual)


@pytest.mark.random
@pytest.mark.scenario("S-STORE-MERGE")
async def test_random_store_merge_disjoint_byte_masks(uca_miss_queue_env, ut_check, request):
    rng = _rng(request)
    data_actual = []
    data_expected = []
    completion_actual = []
    completion_expected = []
    for _ in range(2):
        await uca_miss_queue_env.reset()
        paddr = _paddr(rng)
        vaddr = _vaddr(rng)
        beat0 = rng.getrandbits(256)
        beat1 = rng.getrandbits(256)
        background = line_from_beats(beat0, beat1)
        byte_a, byte_b = rng.sample(range(64), 2)
        store1_data = rng.getrandbits(8) << (8 * byte_a)
        store1_mask = 1 << byte_a
        store2_data = rng.getrandbits(8) << (8 * byte_b)
        store2_mask = 1 << byte_b
        expected_line = merge_store_bytes(
            background,
            [(store1_data, store1_mask), (store2_data, store2_mask)],
        )
        first = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XWR,
            source=1, req_id=_req_id(rng), store_data=store1_data,
            store_mask=store1_mask, tail_cycles=2,
        )
        first_fields = _first_acquire(first)
        second = await uca_miss_queue_env.enqueue(
            port=0, paddr=paddr, vaddr=vaddr, cmd=M_XWR,
            source=1, req_id=_req_id(rng), store_data=store2_data,
            store_mask=store2_mask, tail_cycles=2,
        )
        second_pulses = _pulses_of(second)
        refill = await uca_miss_queue_env.refill(
            miss_id=0, beat0=beat0, beat1=beat1,
            channel=channel_of(paddr), sink=rng.randrange(1024),
            param=rng.randrange(4), s2_cycles=3, drive_s2=True,
            tail_cycles=1,
        )
        trace = _trace(refill)
        info = _first_valid_snapshot(trace, ("refill_info",))
        main_req = _first_valid_snapshot(trace, ("main_pipe_req",))
        completion_actual.append({
            "first_accepted": first["accepted"],
            "second_accepted": second["accepted"],
            "second_new_acquires": len(second_pulses),
            "refill_info_seen": info is not None,
            "main_pipe_seen": main_req is not None,
            "bounded": len(trace) <= 60,
        })
        completion_expected.append({
            "first_accepted": True,
            "second_accepted": True,
            "second_new_acquires": 0,
            "refill_info_seen": True,
            "main_pipe_seen": True,
            "bounded": True,
        })
        data_actual.append({
            "first_source": (
                None if first_fields is None else first_fields["source"]
            ),
            "second_accepted": second["accepted"],
            "store_data": None if info is None else info["data"],
            "expected_line": expected_line,
            "expected_low16": expected_line & 0xFFFF,
            "observed_low16": (
                None if info is None else info["data"] & 0xFFFF
            ),
            "store_mask": None if info is None else info["mask"],
            "main_pipe_cmd": None if main_req is None else main_req["cmd"],
            "main_pipe_addr": None if main_req is None else main_req["addr"],
            "main_pipe_vaddr": None if main_req is None else main_req["vaddr"],
            "main_pipe_source": (
                None if main_req is None else main_req["source"]
            ),
        })
        data_expected.append({
            "first_source": 0,
            "second_accepted": True,
            "store_data": expected_line,
            "expected_line": expected_line,
            "expected_low16": expected_line & 0xFFFF,
            "observed_low16": expected_line & 0xFFFF,
            "store_mask": (1 << 64) - 1,
            "main_pipe_cmd": M_XWR,
            "main_pipe_addr": block_addr(paddr),
            "main_pipe_vaddr": vaddr,
            "main_pipe_source": 1,
        })
    ut_check(
        "M-STORE-MERGE-COMPLETION",
        expected=completion_expected,
        actual=completion_actual,
    )
    ut_check("M-STORE-MERGE-DATA", expected=data_expected, actual=data_actual)
