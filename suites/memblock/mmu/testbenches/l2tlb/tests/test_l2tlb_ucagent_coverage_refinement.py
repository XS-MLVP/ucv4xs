"""Targeted native-coverage refinement cases for L2TLB.

These cases exercise legal top-level stimulus that the scenario suite only
sampled sparsely: all 64x4 L0 cache set/way slots (fill and hit) and the
documented distributeCsr configuration write datapath.  Expectations follow
the same independent Sv39 page-table response contract used by the scenario
suite.
"""

import pytest


L2_ROOT_ADDR = 0x80000000
L2_L1_BASE = 0x80001000
L1_PPN_BASE = 0x80100
L1_LINE_BASE = 0x80100000

PMP_WRITE_ADDRS = (
    0x7DE, 0x3C9, 0x3CE, 0x3B4, 0x3B7, 0x7CB, 0x3C2, 0x7CF,
    0x7C4, 0x3B1, 0x3A2, 0x7E4, 0x3CD, 0x7DA, 0x3A6, 0x7C8,
    0x3B5, 0x7D7, 0x3C6, 0x7E1, 0x3BC, 0x7D2, 0x7DB, 0x7D0,
    0x3BD, 0x3B8, 0x7DF, 0x7E7, 0x3CA, 0x7D6, 0x7C0, 0x3B9,
    0x7CC, 0x7D1, 0x3C5, 0x3CF, 0x7E0, 0x3BE, 0x7CD, 0x3B3,
    0x7C9, 0x3C4, 0x3A4, 0x3BF, 0x7E6, 0x7D5, 0x3B0, 0x7C6,
    0x3C8, 0x3CB, 0x7DC, 0x3BA, 0x7DD, 0x7CE, 0x3C1, 0x3C3,
    0x3B2, 0x7D4, 0x7D9, 0x7CA, 0x7E3, 0x7D3, 0x3C7, 0x3B6,
    0x7D8, 0x7C2, 0x3C0, 0x3BB, 0x7E5, 0x3A0, 0x7E2, 0x3CC,
)


def leaf_pte(ppn=0x80000, flags=0xCF, pbmt=0, n=0):
    return (ppn << 10) | (flags & 0xFF) | (pbmt << 61) | (n << 63)


def pointer_pte(ppn):
    return (ppn << 10) | 0x1


async def configure(env, *, a_ready=1, r0_ready=1, settle=3):
    await env.reset()
    env.set_a_ready(a_ready)
    env.set_r0_ready(r0_ready)
    await env.configure_pmp_allow_all()
    await env.configure_translation(settle_cycles=settle)


def sweep_leaf_ppn(set_index, way):
    value = (set_index * 4 + way + 1) * 0x111 + 0x1000
    if (set_index + way) & 1:
        value ^= 0xAAAAAA
    return value & ((1 << 40) - 1)


def sweep_leaf_flags(set_index, way):
    return 0xCF if ((set_index + way) & 1) == 0 else 0x5B


def sweep_leaf_pbmt(set_index, way):
    return (set_index + way) & 1


def sweep_responder(addr, _source):
    if addr == L2_ROOT_ADDR:
        return pointer_pte(0x80001)
    if L2_L1_BASE <= addr < L2_L1_BASE + 0x100 and (addr & 0x3F) == 0:
        way = (addr - L2_L1_BASE) // 0x40
        pointer = pointer_pte(L1_PPN_BASE + way)
        line = 0
        for slice_index in range(4):
            line |= pointer << (64 * slice_index)
        return line
    if L1_LINE_BASE <= addr < L1_LINE_BASE + 0x4000 and (addr & 0x3F) == 0:
        way = (addr - L1_LINE_BASE) // 0x1000
        set_index = (addr & 0xFFF) // 0x40
        return leaf_pte(
            sweep_leaf_ppn(set_index, way),
            flags=sweep_leaf_flags(set_index, way),
            pbmt=sweep_leaf_pbmt(set_index, way),
        )
    raise AssertionError(f"unexpected page-table read address {addr:#x}")


def response_fields(ppn, flags, pbmt, level):
    return (
        0,
        0,
        0,
        1,
        level,
        ppn >> 3,
        pbmt,
        (flags >> 7) & 1,
        (flags >> 6) & 1,
        (flags >> 5) & 1,
        (flags >> 4) & 1,
        (flags >> 3) & 1,
        (flags >> 2) & 1,
        (flags >> 1) & 1,
    )


RESPONSE_KEYS = (
    "s2xlate",
    "s1_pf",
    "s1_af",
    "s1_entry_v",
    "s1_entry_level",
    "s1_entry_ppn",
    "s1_entry_pbmt",
    "s1_entry_perm_d",
    "s1_entry_perm_a",
    "s1_entry_perm_g",
    "s1_entry_perm_u",
    "s1_entry_perm_x",
    "s1_entry_perm_w",
    "s1_entry_perm_r",
)


def new_snapshots(env, last_tick):
    fresh = []
    for snapshot in reversed(env.cycles):
        if snapshot.tick <= last_tick:
            break
        fresh.append(snapshot)
    fresh.reverse()
    return fresh


class TableWalker:
    def __init__(self, env, responder):
        self.env = env
        self.responder = responder
        self.scan_tick = env.last_cycle().tick

    async def service(self, channel, vpn, *, max_cycles=2048):
        env = self.env
        rec = await env.request(channel, vpn, 0, timeout_cycles=512)
        resp_channel = "r0" if channel == "q0" else "r1"
        reads = []
        waited = 0
        response_tick = None
        while response_tick is None:
            fresh = new_snapshots(env, self.scan_tick)
            if not fresh:
                if waited >= max_cycles:
                    raise TimeoutError(
                        f"no response for vpn={vpn:#x} accept={rec.accept_tick} "
                        f"scan_tick={self.scan_tick} reads={len(reads)}"
                    )
                await env.wait_cycles(1)
                waited += 1
                continue
            for snapshot in fresh:
                self.scan_tick = snapshot.tick
                if (
                    snapshot.a["valid"].as_int() == 1
                    and snapshot.a["ready"].as_int() == 1
                ):
                    addr = snapshot.a["address"].as_int()
                    source = snapshot.a["source"].as_int()
                    if snapshot.tick >= rec.accept_tick:
                        reads.append((snapshot.tick, source, addr))
                    data = self.responder(addr, source)
                    await env.send_d(
                        opcode=0, size=0, source=source, data=data
                    )
                if snapshot.tick < rec.accept_tick:
                    continue
                if resp_channel == "r0":
                    consumed = (
                        snapshot.r0["valid"].as_int() == 1
                        and snapshot.r0["ready"].as_int() == 1
                    )
                else:
                    consumed = snapshot.r1["valid"].as_int() == 1
                if consumed:
                    response_tick = snapshot.tick
                    break
        resp = await env.receive_response(resp_channel, timeout_cycles=512)
        if not rec.accept_tick <= resp.tick < rec.accept_tick + 2000:
            raise AssertionError(
                f"stale response tick={resp.tick} for accept={rec.accept_tick}"
            )
        return rec, resp, reads

    async def drain(self, *, idle_cycles=200, max_cycles=4000):
        env = self.env
        idle = 0
        served_any = 0
        for _ in range(max_cycles):
            served = False
            for snapshot in new_snapshots(env, self.scan_tick):
                self.scan_tick = snapshot.tick
                if (
                    snapshot.a["valid"].as_int() == 1
                    and snapshot.a["ready"].as_int() == 1
                ):
                    addr = snapshot.a["address"].as_int()
                    source = snapshot.a["source"].as_int()
                    data = self.responder(addr, source)
                    await env.send_d(
                        opcode=0, size=0, source=source, data=data
                    )
                    served = True
                    served_any += 1
            if served:
                idle = 0
            else:
                idle += 1
                if idle >= idle_cycles:
                    return served_any
            await env.wait_cycles(1)
        return served_any


@pytest.mark.api
@pytest.mark.scenario(
    "S-LOOKUP-HIT-MISS",
    "S-READ-SINGLE",
    "S-READ-DOUBLE",
    "S-TRACK-RELEASE",
    "S-RETIRE-SOURCE",
    "S-CREDIT-COUNT",
)
@pytest.mark.asyncio
async def test_cache_l0_full_set_way_fill_and_hit(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env)
    env.drive_ctl({"mPBMTE": 1})
    await env.wait_cycles(4)

    expected_responses = []
    actual_responses = []
    read_sources_ok = True
    align_ok = True
    read_count = 0
    walker = TableWalker(env, sweep_responder)
    for set_index in range(64):
        for way in range(4):
            index = set_index * 4 + way
            channel = "q0" if (index & 1) == 0 else "q1"
            vpn = (way << 12) | ((set_index & 1) << 9) | (set_index << 3)
            _rec, resp, reads = await walker.service(channel, vpn)
            read_count += len(reads)
            for _tick, source, addr in reads:
                align_ok = align_ok and (addr & 0x3F) == 0
                if addr >= L1_LINE_BASE:
                    read_sources_ok = read_sources_ok and 0 <= source <= 5
                else:
                    read_sources_ok = read_sources_ok and source == 6
            expected = response_fields(
                sweep_leaf_ppn(set_index, way),
                sweep_leaf_flags(set_index, way),
                sweep_leaf_pbmt(set_index, way),
                level=0,
            )
            actual = tuple(resp.values[key] for key in RESPONSE_KEYS)
            expected_responses.append(expected)
            actual_responses.append(actual)

    ut_check(
        "M-RETIRE-FIELDS",
        expected=tuple(expected_responses),
        actual=tuple(actual_responses),
    )
    ut_check(
        "M-READ-ALIGN",
        expected=(True, True, True),
        actual=(
            align_ok,
            read_sources_ok,
            read_count >= 64 * 4,
        ),
    )
    await walker.drain()
    await env.finish(observe_cycles=2)


async def run_pipelined(walker, requests):
    env = walker.env
    accepted = []
    for channel, vpn, _expected in requests:
        rec = await env.request(channel, vpn, 0, timeout_cycles=512)
        accepted.append((channel, vpn, rec))
    expected_counts = {
        "r0": sum(1 for item in requests if item[0] == "q0"),
        "r1": sum(1 for item in requests if item[0] == "q1"),
    }
    responses = {"r0": [], "r1": []}
    waited = 0
    while (
        len(responses["r0"]) < expected_counts["r0"]
        or len(responses["r1"]) < expected_counts["r1"]
    ):
        fresh = new_snapshots(env, walker.scan_tick)
        if not fresh:
            waited += 1
            if waited > 4000:
                raise TimeoutError(
                    f"pipelined responses incomplete: "
                    f"r0={len(responses['r0'])}/{expected_counts['r0']} "
                    f"r1={len(responses['r1'])}/{expected_counts['r1']}"
                )
            await env.wait_cycles(1)
            continue
        for snapshot in fresh:
            walker.scan_tick = snapshot.tick
            if (
                snapshot.a["valid"].as_int() == 1
                and snapshot.a["ready"].as_int() == 1
            ):
                addr = snapshot.a["address"].as_int()
                source = snapshot.a["source"].as_int()
                data = walker.responder(addr, source)
                await env.send_d(opcode=0, size=0, source=source, data=data)
            for resp_channel, item in (("r0", snapshot.r0), ("r1", snapshot.r1)):
                if len(responses[resp_channel]) >= expected_counts[resp_channel]:
                    continue
                if resp_channel == "r0":
                    consumed = (
                        item["valid"].as_int() == 1
                        and item["ready"].as_int() == 1
                    )
                else:
                    consumed = item["valid"].as_int() == 1
                if consumed:
                    resp = await env.receive_response(
                        resp_channel, timeout_cycles=128
                    )
                    responses[resp_channel].append(resp)
    return accepted, responses


def expected_for_vpn(vpn):
    set_index = (vpn >> 3) & 0x3F
    way = (vpn >> 12) & 0x3
    return response_fields(
        sweep_leaf_ppn(set_index, way),
        sweep_leaf_flags(set_index, way),
        sweep_leaf_pbmt(set_index, way),
        level=0,
    )


@pytest.mark.api
@pytest.mark.scenario(
    "S-ADMIT-HOLD",
    "S-LOOKUP-HIT-MISS",
    "S-READ-SINGLE",
    "S-QUEUE-FIFO",
    "S-RETIRE-SOURCE",
    "S-CREDIT-COUNT",
)
@pytest.mark.asyncio
async def test_concurrent_leaf_requests_fill_llptw_entries(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env)
    env.drive_ctl({"mPBMTE": 1})
    await env.wait_cycles(4)
    walker = TableWalker(env, sweep_responder)
    for way in range(4):
        vpn = (way << 12)
        _rec, resp, _reads = await walker.service("q0", vpn)
        expected = expected_for_vpn(vpn)
        actual = tuple(resp.values[key] for key in RESPONSE_KEYS)
        ut_check("M-RETIRE-FIELDS", expected=expected, actual=actual)

    requests = []
    for index in range(8):
        way = index % 4
        set_index = 1 + index
        channel = "q0" if (index & 1) == 0 else "q1"
        vpn = (way << 12) | ((set_index & 1) << 9) | (set_index << 3)
        requests.append((channel, vpn, expected_for_vpn(vpn)))

    accepted, responses = await run_pipelined(walker, requests)
    ut_check(
        "M-ADMIT-ONCE",
        expected=len(requests),
        actual=len(accepted),
    )
    expected_by_channel = {
        "r0": sorted(
            item[2] for item in requests if item[0] == "q0"
        ),
        "r1": sorted(
            item[2] for item in requests if item[0] == "q1"
        ),
    }
    actual_by_channel = {
        "r0": sorted(
            tuple(resp.values[key] for key in RESPONSE_KEYS)
            for resp in responses["r0"]
        ),
        "r1": sorted(
            tuple(resp.values[key] for key in RESPONSE_KEYS)
            for resp in responses["r1"]
        ),
    }
    ut_check(
        "M-RETIRE-FIELDS",
        expected=(expected_by_channel["r0"], expected_by_channel["r1"]),
        actual=(actual_by_channel["r0"], actual_by_channel["r1"]),
    )
    await walker.drain()
    await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-CONFIG-COPY", "S-RESET-INFLIGHT", "S-RETIRE-SOURCE")
@pytest.mark.asyncio
async def test_pmp_pma_distribute_csr_write_sweep(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env)
    for addr in PMP_WRITE_ADDRS:
        await env.write_distribute_csr(addr, (1 << 64) - 1)
    for addr in PMP_WRITE_ADDRS:
        await env.write_distribute_csr(addr, 0)

    await configure(env)
    ppn = 0x40000
    flags = 0x7B
    await env.request("q0", 8 << 18, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(
        opcode=0, size=0, source=read.source, data=leaf_pte(ppn, flags=flags)
    )
    resp = await env.receive_response("r0", timeout_cycles=256)
    expected = response_fields(ppn, flags, 0, level=2)
    actual = tuple(resp.values[key] for key in RESPONSE_KEYS)
    ut_check("M-RETIRE-FIELDS", expected=expected, actual=actual)
    await env.finish(observe_cycles=1)
