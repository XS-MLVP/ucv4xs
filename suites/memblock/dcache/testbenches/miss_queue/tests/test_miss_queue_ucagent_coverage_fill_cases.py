"""Targeted real-DUT coverage closure nodes for MissQueue."""

import pytest

from suites.memblock.dcache.testbenches.miss_queue.env.ucagent import (
    M_XA_ADD,
    M_XA_SWAP,
    M_XRD,
    M_XWR,
    beat_pattern,
    block_addr,
    channel_of,
)


def _trace(result):
    return [
        snap
        for pair in zip(result["pre"], result["snaps"])
        for snap in pair
    ]


def _acquire_pulses(trace):
    pulses = []
    active = [False, False]
    for snap in trace:
        for channel in range(2):
            valid = bool(snap["acquire"][channel]["valid"])
            if valid and not active[channel]:
                pulses.append((channel, snap["acquire"][channel]))
            active[channel] = valid
    return pulses


def _first_main_req(trace):
    for snap in trace:
        if snap["main_pipe_req"]["valid"]:
            return snap["main_pipe_req"]
    return None


@pytest.mark.scenario("S-REFILL")
async def test_coverage_all_slot_arbiter_and_payload(uca_miss_queue_env):
    all_ones_128 = (1 << 128) - 1
    for slot in range(16):
        await uca_miss_queue_env.reset()
        base = 0x10000 + slot * 0x1000
        for index in range(slot):
            port = 1 + (index % 3)
            paddr = base + index * 64
            vaddr = 0x100000 + paddr
            filler = await uca_miss_queue_env.enqueue(
                port=port,
                paddr=paddr,
                vaddr=vaddr,
                cmd=M_XRD,
                source=0,
                req_id=(index + 1) & 0x3F,
                tail_cycles=0,
            )
            assert filler["accepted"] is True
        paddr = base + slot * 64
        vaddr = 0x200000 + paddr
        target = await uca_miss_queue_env.enqueue(
            port=0,
            paddr=paddr,
            vaddr=vaddr,
            cmd=M_XA_ADD,
            source=2,
            req_id=0x3F,
            word_idx=7,
            full_overwrite=True,
            is_btot=True,
            occupy_way=0xF,
            coh=3,
            alias=3,
            pf_source=7,
            amo_data=all_ones_128,
            amo_mask=0xFFFF,
            amo_cmp=all_ones_128,
            store_data=(1 << 512) - 1,
            store_mask=(1 << 64) - 1,
            tail_cycles=0,
        )
        assert target["accepted"] is True
        feedback = await uca_miss_queue_env.mainpipe_feedback(
            miss_id=slot, evict_btot=True, next_way=0xF, cycles=1,
        )
        assert feedback["snaps"]
        feedback = await uca_miss_queue_env.mainpipe_feedback(
            miss_id=slot, evict_btot=False, next_way=0xF, cycles=1,
        )
        assert feedback["snaps"]
        refill = await uca_miss_queue_env.refill(
            miss_id=slot,
            beat0=beat_pattern(slot * 2),
            beat1=beat_pattern(slot * 2 + 1),
            channel=channel_of(paddr),
            s2_cycles=2,
            drive_s2=False,
            tail_cycles=0,
        )
        request = _first_main_req(_trace(refill))
        assert request is not None
        assert request["miss_id"] == slot
        assert request["addr"] == block_addr(paddr)
        assert request["source"] == 2
        assert request["cmd"] == M_XA_ADD
        assert request["word_idx"] == 7
        assert request["occupy_way"] == 0xF
        assert request["amo_data"] == all_ones_128
        assert request["amo_mask"] == 0xFFFF
        assert request["amo_cmp"] == all_ones_128


@pytest.mark.scenario("S-MERGE-MULTIPORT")
async def test_coverage_parallel_pipe_merge_targets(uca_miss_queue_env):
    for pipe in (1, 2, 3):
        await uca_miss_queue_env.reset()
        paddr = 0x50000 + pipe * 0x1000
        vaddr = 0x700000 + paddr
        merged = await uca_miss_queue_env.enqueue_staggered(
            [
                {
                    "port": pipe,
                    "paddr": paddr,
                    "vaddr": vaddr,
                    "cmd": M_XRD,
                    "source": 0,
                    "req_id": 0x15,
                    "coh": 3,
                },
                {
                    "port": 0,
                    "paddr": paddr,
                    "vaddr": vaddr,
                    "cmd": M_XRD,
                    "source": 0,
                    "req_id": 0x2A,
                    "coh": 1,
                },
            ],
            tail_cycles=3,
        )
        assert merged["accepted"] == [True, True]
        assert merged["ready_history"][0][pipe] == 1
        assert merged["ready_history"][1][0] == 1
        assert len(_acquire_pulses(_trace(merged))) == 1

    await uca_miss_queue_env.reset()
    paddr = 0x58000
    vaddr = 0x780000 + paddr
    parallel = await uca_miss_queue_env.enqueue_parallel(
        [
            {
                "port": port,
                "paddr": paddr,
                "vaddr": vaddr,
                "cmd": M_XRD,
                "source": 0,
                "req_id": port + 1,
            }
            for port in range(4)
        ],
        wait_cycles=2,
        tail_cycles=1,
    )
    assert parallel["accepted"] == [True, True, True, True]
    assert len(_acquire_pulses(_trace(parallel))) == 1

    for leader in (1, 2):
        await uca_miss_queue_env.reset()
        paddr = 0x5C000 + leader * 0x1000
        vaddr = 0x7C0000 + paddr
        pair = await uca_miss_queue_env.enqueue_parallel(
            [
                {
                    "port": 3,
                    "paddr": paddr,
                    "vaddr": vaddr,
                    "cmd": M_XRD,
                    "source": 0,
                    "req_id": 0x20 + leader,
                },
                {
                    "port": leader,
                    "paddr": paddr,
                    "vaddr": vaddr,
                    "cmd": M_XRD,
                    "source": 0,
                    "req_id": 0x30 + leader,
                },
            ],
            wait_cycles=2,
            tail_cycles=1,
        )
        assert pair["accepted"] == [True, True]
        assert len(_acquire_pulses(_trace(pair))) == 1


@pytest.mark.scenario("S-REFILL")
async def test_coverage_evict_btot_feedback_updates_occupy_way(uca_miss_queue_env):
    paddr = 0x60000
    vaddr = 0x900000 + paddr
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0,
        paddr=paddr,
        vaddr=vaddr,
        cmd=M_XRD,
        source=0,
        req_id=1,
        is_btot=True,
        occupy_way=3,
        tail_cycles=1,
    )
    assert first["accepted"] is True
    feedback = await uca_miss_queue_env.mainpipe_feedback(
        miss_id=0,
        replay=False,
        evict_btot=True,
        next_way=0xA,
        cycles=2,
    )
    assert feedback["snaps"]
    refill = await uca_miss_queue_env.refill(
        miss_id=0,
        beat0=beat_pattern(0x10),
        beat1=beat_pattern(0x50),
        channel=channel_of(paddr),
        s2_cycles=2,
        drive_s2=False,
        tail_cycles=0,
    )
    request = _first_main_req(_trace(refill))
    assert request is not None
    assert request["miss_id"] == 0
    assert request["occupy_way"] == 0xA


@pytest.mark.scenario("S-MERGE-MULTIPORT")
async def test_coverage_prefetch_merge_paths(uca_miss_queue_env):
    paddr = 0x70000
    vaddr = 0xA00000 + paddr
    await uca_miss_queue_env.reset()
    first = await uca_miss_queue_env.enqueue(
        port=0,
        paddr=paddr,
        vaddr=vaddr,
        cmd=2,
        source=3,
        req_id=2,
        pf_source=2,
        tail_cycles=1,
    )
    assert first["accepted"] is True
    assert len(_acquire_pulses(_trace(first))) == 1
    second = await uca_miss_queue_env.enqueue(
        port=0,
        paddr=paddr,
        vaddr=vaddr,
        cmd=2,
        source=0,
        req_id=3,
        tail_cycles=1,
    )
    assert second["accepted"] is True
    assert len(_acquire_pulses(_trace(second))) == 0
    refill = await uca_miss_queue_env.refill(
        miss_id=0,
        beat0=beat_pattern(0x20),
        beat1=beat_pattern(0x60),
        channel=channel_of(paddr),
        s2_cycles=2,
        drive_s2=False,
        tail_cycles=0,
    )
    request = _first_main_req(_trace(refill))
    assert request is not None
    assert request["miss_id"] == 0
    assert request["cmd"] == 2
    assert request["pf_source"] == 1


@pytest.mark.scenario("S-REFILL")
async def test_coverage_toggle_high_address_and_fields_sweep(uca_miss_queue_env):
    mask48 = (1 << 48) - 1
    mask50 = (1 << 50) - 1
    mask64 = (1 << 64) - 1
    mask128 = (1 << 128) - 1
    mask512 = (1 << 512) - 1
    mask16 = (1 << 16) - 1

    paddr_a = 0x555555555555
    paddr_b = (~paddr_a) & mask48
    vaddr_a = 0x1555555555555 & mask50
    vaddr_b = (~vaddr_a) & mask50

    phases = [
        {
            "cmd": M_XA_ADD, "source": 3, "req_id": 0x3F, "word_idx": 7,
            "occupy_way": 0xF, "pf_source": 7, "coh": 3, "is_btot": True,
            "full_overwrite": False, "store_data": 0, "store_mask": 0,
            "amo_data": mask128, "amo_mask": mask16, "amo_cmp": mask128,
            "paddr": paddr_a, "vaddr": vaddr_a,
        },
        {
            "cmd": M_XRD, "source": 0, "req_id": 0, "word_idx": 0,
            "occupy_way": 0, "pf_source": 0, "coh": 0, "is_btot": False,
            "full_overwrite": False, "store_data": 0, "store_mask": 0,
            "amo_data": 0, "amo_mask": 0, "amo_cmp": 0,
            "paddr": paddr_b, "vaddr": vaddr_b,
        },
        {
            "cmd": M_XWR, "source": 1, "req_id": 0x2A, "word_idx": 5,
            "occupy_way": 0, "pf_source": 0, "coh": 0, "is_btot": False,
            "full_overwrite": True, "store_data": mask512,
            "store_mask": mask64, "amo_data": 0, "amo_mask": 0,
            "amo_cmp": 0, "paddr": paddr_a, "vaddr": vaddr_a,
        },
        {
            "cmd": M_XRD, "source": 2, "req_id": 0x15, "word_idx": 2,
            "occupy_way": 0, "pf_source": 0, "coh": 0, "is_btot": False,
            "full_overwrite": False, "store_data": 0, "store_mask": 0,
            "amo_data": 0, "amo_mask": 0, "amo_cmp": 0,
            "paddr": paddr_b, "vaddr": vaddr_b,
        },
        {
            "cmd": M_XA_SWAP, "source": 0, "req_id": 0x33, "word_idx": 3,
            "occupy_way": 0, "pf_source": 0, "coh": 0, "is_btot": False,
            "full_overwrite": False, "store_data": 0, "store_mask": 0,
            "amo_data": 0, "amo_mask": mask16, "amo_cmp": 0,
            "paddr": paddr_a, "vaddr": vaddr_a,
        },
        {
            "cmd": 2, "source": 3, "req_id": 0x0C, "word_idx": 1,
            "occupy_way": 0, "pf_source": 5, "coh": 0, "is_btot": False,
            "full_overwrite": False, "store_data": 0, "store_mask": 0,
            "amo_data": 0, "amo_mask": 0, "amo_cmp": 0,
            "paddr": paddr_b, "vaddr": vaddr_b,
        },
        {
            "cmd": 15, "source": 1, "req_id": 0x1B, "word_idx": 4,
            "occupy_way": 0, "pf_source": 0, "coh": 0, "is_btot": False,
            "full_overwrite": True, "store_data": mask512,
            "store_mask": mask64, "amo_data": mask128,
            "amo_mask": mask16, "amo_cmp": mask128,
            "paddr": paddr_a, "vaddr": vaddr_a,
        },
        {
            "cmd": 17, "source": 1, "req_id": 0x27, "word_idx": 6,
            "occupy_way": 0, "pf_source": 0, "coh": 0, "is_btot": False,
            "full_overwrite": True, "store_data": mask512,
            "store_mask": mask64, "amo_data": 0, "amo_mask": 0,
            "amo_cmp": 0, "paddr": paddr_b, "vaddr": vaddr_b,
        },
        {
            "cmd": 24, "source": 1, "req_id": 0x36, "word_idx": 0,
            "occupy_way": 0, "pf_source": 0, "coh": 0, "is_btot": False,
            "full_overwrite": False, "store_data": 0, "store_mask": 0,
            "amo_data": 0, "amo_mask": mask16, "amo_cmp": mask128,
            "paddr": paddr_a, "vaddr": vaddr_a,
        },
        {
            "cmd": M_XRD, "source": 0, "req_id": 0, "word_idx": 0,
            "occupy_way": 0, "pf_source": 0, "coh": 0, "is_btot": False,
            "full_overwrite": False, "store_data": 0, "store_mask": 0,
            "amo_data": 0, "amo_mask": 0, "amo_cmp": 0,
            "paddr": paddr_b, "vaddr": vaddr_b,
        },
    ]

    for phase_index, phase in enumerate(phases):
        await uca_miss_queue_env.reset()
        first_paddr = None
        first_vaddr = None
        for slot in range(16):
            paddr = (phase["paddr"] ^ (slot << 6)) & mask48
            vaddr = (phase["vaddr"] ^ (slot << 6)) & mask50
            if slot == 0:
                first_paddr = paddr
                first_vaddr = vaddr
            result = await uca_miss_queue_env.enqueue(
                port=0, paddr=paddr, vaddr=vaddr, cmd=phase["cmd"],
                source=phase["source"],
                req_id=(phase["req_id"] ^ slot) & 0x3F,
                store_data=phase["store_data"],
                store_mask=phase["store_mask"],
                full_overwrite=phase["full_overwrite"],
                is_btot=phase["is_btot"], occupy_way=phase["occupy_way"],
                coh=phase["coh"], pf_source=phase["pf_source"],
                word_idx=phase["word_idx"], amo_data=phase["amo_data"],
                amo_mask=phase["amo_mask"], amo_cmp=phase["amo_cmp"],
                tail_cycles=0,
            )
            assert result["accepted"] is True
        if phase_index in (0, 1):
            refill = await uca_miss_queue_env.refill(
                miss_id=0, beat0=beat_pattern(phase_index * 2),
                beat1=beat_pattern(phase_index * 2 + 1),
                channel=channel_of(first_paddr), s2_cycles=2,
                drive_s2=False, tail_cycles=0,
            )
            request = _first_main_req(_trace(refill))
            assert request is not None
            assert request["addr"] == block_addr(first_paddr)
            assert request["vaddr"] == first_vaddr
            assert request["cmd"] == phase["cmd"]

    for port in (1, 2, 3):
        await uca_miss_queue_env.reset()
        for slot in range(16):
            paddr = (0x2A2A2A2A2A2A ^ (slot << 6)) & mask48
            vaddr = ((0x0AAAAAAAAAAAA ^ (slot << 6)) & mask50)
            result = await uca_miss_queue_env.enqueue(
                port=port, paddr=paddr, vaddr=vaddr, cmd=2, source=2,
                req_id=(0x40 + slot) & 0x3F, tail_cycles=0,
            )
            assert result["accepted"] is True
        await uca_miss_queue_env.reset()
        for slot in range(16):
            paddr = (0x555555555555 ^ (slot << 6)) & mask48
            vaddr = ((0x1555555555555 ^ (slot << 6)) & mask50)
            result = await uca_miss_queue_env.enqueue(
                port=port, paddr=paddr, vaddr=vaddr, cmd=M_XRD, source=0,
                req_id=(0x50 + slot) & 0x3F, tail_cycles=0,
            )
            assert result["accepted"] is True

    cmo_addr_a = 0x5555555555555540
    cmo_addr_b = ((~cmo_addr_a) & mask64) & ~0x3F
    await uca_miss_queue_env.reset()
    for opcode, address in (
        (0, cmo_addr_a), (1, cmo_addr_b), (2, cmo_addr_a)
    ):
        await uca_miss_queue_env.cmo_request(
            opcode=opcode, address=address, denied=False, corrupt=False,
            wait_cycles=4, response_cycles=6,
        )

    await uca_miss_queue_env.reset()
    uca_miss_queue_env.set_ready(cmo_resp=0)
    await uca_miss_queue_env.cmo_request(
        opcode=0, address=cmo_addr_a, denied=False, corrupt=False,
        wait_cycles=4, response_cycles=6,
    )
    uca_miss_queue_env.set_ready(cmo_resp=1)
    await uca_miss_queue_env.run_cycles(2)

    await uca_miss_queue_env.reset()
    for address in (paddr_a, paddr_b):
        await uca_miss_queue_env.check_block(paddr=address, vaddr=address)
        await uca_miss_queue_env.check_store_block(paddr=address, valid=1)
    await uca_miss_queue_env.check_store_block(paddr=0, valid=0)
