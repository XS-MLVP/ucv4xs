"""Replayable constrained-random real-DUT scenarios for L2TLB.

The task seed is read from the same ``toffee_ut_seed`` option that the root
fixture wires into the native Verilator build, so every sample can be replayed
by requesting the same seed.  Expected values come from the independent port
contract in ``docs/spec/verification/L2TLB.md`` and the legal Sv39 page-table
stimulus conventions already used by the directed scenario suite.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.l2tlb.env.ucagent import L2TLBModel


def leaf_pte(ppn=0x80000, flags=0xCF, pbmt=0, n=0):
    return (ppn << 10) | (flags & 0xFF) | (pbmt << 61) | (n << 63)


def pointer_pte(ppn):
    return (ppn << 10) | 0x1


def root_pte_address(vpn, root_ppn=0x80000):
    raw = ((root_ppn & ((1 << 36) - 1)) << 12) | (((vpn >> 18) & 0x1FF) << 3)
    return raw & ~0x3F


def model_at(env, tick):
    model = L2TLBModel()
    for snapshot in env.cycles:
        if snapshot.tick > tick:
            break
        model.observe(snapshot)
    return model


def cycles_since(env, tick):
    return [snapshot for snapshot in env.cycles if snapshot.tick >= tick]


def last_tick(env):
    return env.last_cycle().tick


def is_handshake(snapshot, channel):
    item = snapshot.q0 if channel == "q0" else snapshot.q1
    return item["valid"].as_int() == 1 and item["ready"].as_int() == 1


def response_channel(channel):
    return "r0" if channel == "q0" else "r1"


async def configure(env, *, a_ready=1, r0_ready=1, settle=3):
    await env.reset()
    env.set_a_ready(a_ready)
    env.set_r0_ready(r0_ready)
    await env.configure_pmp_allow_all()
    await env.configure_translation(settle_cycles=settle)


async def wait_snapshot(env, predicate, *, since_tick, timeout=256):
    for _ in range(timeout):
        for snapshot in env.cycles:
            if snapshot.tick >= since_tick and predicate(snapshot):
                return snapshot
        await env.wait_cycles(1)
    raise TimeoutError("expected snapshot condition was not observed")


def random_leaf_flags(rng):
    v = 1
    r = rng.randint(0, 1)
    if r:
        w = rng.randint(0, 1)
        x = rng.randint(0, 1)
    else:
        w = 0
        x = 1
    u = rng.randint(0, 1)
    g = rng.randint(0, 1)
    a = 1
    d = rng.randint(0, 1)
    return (
        v
        | (r << 1)
        | (w << 2)
        | (x << 3)
        | (u << 4)
        | (g << 5)
        | (a << 6)
        | (d << 7)
    )


def expected_leaf_fields(ppn, flags, *, pbmt=0, s2xlate=0, level=2):
    return {
        "s2xlate": s2xlate,
        "s1_pf": 0,
        "s1_af": 0,
        "s1_entry_v": 1,
        "s1_entry_level": level,
        "s1_entry_ppn": ppn >> 3,
        "s1_entry_pbmt": pbmt,
        "s1_entry_perm_d": (flags >> 7) & 1,
        "s1_entry_perm_a": (flags >> 6) & 1,
        "s1_entry_perm_g": (flags >> 5) & 1,
        "s1_entry_perm_u": (flags >> 4) & 1,
        "s1_entry_perm_x": (flags >> 3) & 1,
        "s1_entry_perm_w": (flags >> 2) & 1,
        "s1_entry_perm_r": (flags >> 1) & 1,
    }


async def send_pte_response(env, rng, *, source, pte, slice_index):
    line = pte << (64 * slice_index)
    double = slice_index > 3 or rng.random() < 0.5
    if double:
        beat0 = line & ((1 << 256) - 1)
        beat1 = (line >> 256) & ((1 << 256) - 1)
        gap = rng.choice([0, 1, 2])
        await env.send_d_beats(
            [
                {"opcode": 1, "size": 6, "source": source, "data": beat0},
                {"opcode": 1, "size": 6, "source": source, "data": beat1},
            ],
            gap_cycles=gap,
        )
    else:
        await env.send_d(
            opcode=0,
            size=0,
            source=source,
            data=line & ((1 << 256) - 1),
        )
    return double


def track_waiting_duplicates(env):
    waiting = set()
    double_state = {}
    duplicates = 0
    for snapshot in env.cycles:
        if snapshot.sys["reset"].as_int():
            waiting.clear()
            double_state.clear()
            continue
        if snapshot.a["valid"].as_int() == 1 and snapshot.a["ready"].as_int() == 1:
            source = snapshot.a["source"].as_int()
            if source in waiting:
                duplicates += 1
            waiting.add(source)
            double_state.pop(source, None)
        if snapshot.d["valid"].as_int() == 1:
            source = snapshot.d["source"].as_int()
            double = (
                snapshot.d["opcode"].as_int() & 1
            ) == 1 and snapshot.d["size"].as_int() >= 6
            if double and source not in double_state:
                double_state[source] = True
            else:
                double_state.pop(source, None)
                waiting.discard(source)
    return duplicates


def d_tail_tick(env, source, since_tick):
    ticks = [
        snapshot.tick
        for snapshot in cycles_since(env, since_tick)
        if snapshot.d["valid"].as_int() == 1
        and snapshot.d["source"].as_int() == source
    ]
    return ticks[-1] if ticks else None


@pytest.mark.random
@pytest.mark.scenario(
    "S-LOOKUP-HIT-MISS",
    "S-READ-SINGLE",
    "S-READ-DOUBLE",
    "S-RETIRE-R0",
    "S-RETIRE-R1",
    "S-RETIRE-SOURCE",
    "S-CREDIT-COUNT",
)
@pytest.mark.asyncio
async def test_random_translation_payloads_and_retire(uca_l2tlb_env, request, ut_check):
    env = uca_l2tlb_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await configure(env)
    env.drive_ctl(
        {
            "mPBMTE": 1,
            "hPBMTE": 1,
            "vsatp_mode": 8,
            "vsatp_ppn": 0x81000,
        }
    )
    await env.wait_cycles(4)
    for line in rng.sample(range(64), 6):
        slice_index = rng.randrange(0, 8)
        root_index = line * 8 + slice_index
        vpn = (root_index << 18) | rng.randrange(0, 1 << 18)
        s2xlate = rng.choice([0, 1])
        channel = rng.choice(["q0", "q1"])
        ppn = rng.randrange(1, 0x100) * 0x40000
        flags = random_leaf_flags(rng)
        pbmt = rng.choice([0, 1])
        leaf = leaf_pte(ppn, flags=flags, pbmt=pbmt)
        root_ppn = 0x80000 if s2xlate == 0 else 0x81000
        expected = expected_leaf_fields(ppn, flags, pbmt=pbmt, s2xlate=s2xlate)
        fields = tuple(expected)
        backpressure = channel == "q0" and rng.random() < 0.5
        env.set_r0_ready(0 if backpressure else 1)
        rec = await env.request(channel, vpn, s2xlate, timeout_cycles=128)
        read = await env.receive_read_request(timeout_cycles=256)
        ut_check("M-READ-ALIGN", expected=0, actual=read.address & 0x3F)
        ut_check(
            "M-READ-SOURCE",
            expected=6 if s2xlate == 0 else True,
            actual=read.source if s2xlate == 0 else (0 <= read.source <= 7),
        )
        ut_check(
            "M-ARB-MISS-ROUTE",
            expected=(root_pte_address(vpn, root_ppn), 0),
            actual=(read.address, read.address & 0x3F),
        )
        before_response = last_tick(env)
        double = await send_pte_response(
            env, rng, source=read.source, pte=leaf, slice_index=slice_index
        )
        await env.wait_cycles(1)
        tail = d_tail_tick(env, read.source, before_response)
        if channel == "q0" and backpressure:
            await wait_snapshot(
                env,
                lambda snapshot: snapshot.r0["valid"].as_int() == 1,
                since_tick=before_response,
                timeout=256,
            )
            await env.wait_cycles(rng.randint(1, 3))
            waiting_consumed = [
                snapshot.tick
                for snapshot in cycles_since(env, before_response)
                if snapshot.r0["valid"].as_int() == 1
                and snapshot.r0["ready"].as_int() == 1
            ]
            env.set_r0_ready(1)
            resp = await env.receive_response("r0", timeout_cycles=256)
            ut_check("M-RETIRE-NO-CONSUME", expected=0, actual=len(waiting_consumed))
        else:
            resp = await env.receive_response(
                response_channel(channel), timeout_cycles=256
            )
        print(
            "translation compare:",
            f"expected={tuple(expected[field] for field in fields)}",
            f"actual={tuple(resp.values[field] for field in fields)}",
        )
        ut_check(
            "M-RETIRE-FIELDS",
            expected=tuple(expected[field] for field in fields),
            actual=tuple(resp.values[field] for field in fields),
        )
        if channel == "q0":
            consumed = [
                snapshot.tick
                for snapshot in cycles_since(env, rec.accept_tick)
                if snapshot.r0["valid"].as_int() == 1
                and snapshot.r0["ready"].as_int() == 1
            ]
            ut_check(
                "M-RETIRE-R0",
                expected=(True, 1),
                actual=(
                    bool(consumed) and resp.tick == consumed[0],
                    len(consumed),
                ),
            )
        else:
            valid_ticks = [
                snapshot.tick
                for snapshot in cycles_since(env, rec.accept_tick)
                if snapshot.r1["valid"].as_int() == 1
            ]
            ut_check(
                "M-RETIRE-R1",
                expected=(True, 1),
                actual=(
                    bool(valid_ticks) and resp.tick == valid_ticks[0],
                    len(valid_ticks),
                ),
            )
        ut_check(
            "M-CREDIT-INC",
            expected=1,
            actual=model_at(env, rec.accept_tick).credit,
        )
        ut_check(
            "M-CREDIT-DEC",
            expected=0,
            actual=model_at(env, resp.tick).credit,
        )
        waiting_after_tail = model_at(env, tail).waiting[read.source]
        if double:
            ut_check(
                "M-READ-DOUBLE",
                expected=False,
                actual=waiting_after_tail,
            )
        else:
            ut_check(
                "M-READ-SINGLE",
                expected=False,
                actual=waiting_after_tail,
            )
        print(
            "random translation:",
            f"seed={seed}",
            f"channel={channel}",
            f"s2xlate={s2xlate}",
            f"vpn={vpn:#x}",
            f"slice={slice_index}",
            f"double={double}",
            f"ppn={ppn:#x}",
            f"flags={flags:#x}",
            f"pbmt={pbmt}",
        )
        if s2xlate == 0 and rng.random() < 0.5:
            hit_channel = rng.choice(["q0", "q1"])
            hit_backpressure = hit_channel == "q0" and rng.random() < 0.5
            env.set_r0_ready(0 if hit_backpressure else 1)
            hit_rec = await env.request(
                hit_channel, vpn, s2xlate, timeout_cycles=128
            )
            if hit_backpressure:
                await wait_snapshot(
                    env,
                    lambda snapshot: snapshot.r0["valid"].as_int() == 1,
                    since_tick=hit_rec.accept_tick,
                    timeout=256,
                )
                await env.wait_cycles(rng.randint(1, 3))
                env.set_r0_ready(1)
            hit_resp = await env.receive_response(
                response_channel(hit_channel), timeout_cycles=256
            )
            hit_reads = [
                snapshot.tick
                for snapshot in cycles_since(env, hit_rec.accept_tick)
                if snapshot.a["valid"].as_int() == 1
                and snapshot.a["ready"].as_int() == 1
            ]
            ut_check(
                "M-ARB-HIT",
                expected=(0, tuple(expected[field] for field in fields)),
                actual=(
                    len(hit_reads),
                    tuple(hit_resp.values[field] for field in fields),
                ),
            )
            print(
                "random hit:",
                f"channel={hit_channel}",
                f"reads={len(hit_reads)}",
                f"backpressure={hit_backpressure}",
            )
            env.set_r0_ready(1)
    await env.finish(observe_cycles=2)


@pytest.mark.random
@pytest.mark.scenario("S-QUEUE-FIFO", "S-CREDIT-COUNT")
@pytest.mark.asyncio
async def test_random_queue_fifo_order_and_fields(uca_l2tlb_env, request, ut_check):
    env = uca_l2tlb_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await configure(env, a_ready=0, r0_ready=1)
    count = rng.randint(3, 8)
    items = []
    for line in rng.sample(range(64), count):
        slice_index = rng.randrange(0, 4)
        root_index = line * 8 + slice_index
        vpn = (root_index << 18) | rng.randrange(0, 1 << 18)
        channel = rng.choice(["q0", "q1"])
        ppn = rng.randrange(1, 0x100) * 0x40000
        flags = random_leaf_flags(rng)
        items.append(
            {
                "channel": channel,
                "vpn": vpn,
                "slice": slice_index,
                "ppn": ppn,
                "leaf": leaf_pte(ppn, flags),
            }
        )
    for item in items:
        await env.request(item["channel"], item["vpn"], 0, timeout_cycles=128)
    await env.wait_cycles(15)
    settled = last_tick(env)
    accept_events = [
        snapshot.tick
        for snapshot in env.cycles
        if any(is_handshake(snapshot, channel) for channel in ("q0", "q1"))
    ]
    ut_check(
        "M-QUEUE-NO-CREDIT",
        expected=(count, count),
        actual=(model_at(env, settled).credit, len(accept_events)),
    )
    env.set_a_ready(1)
    reads = []
    for item in items:
        read = await env.receive_read_request(timeout_cycles=512)
        reads.append(read)
        data = item["leaf"] << (64 * item["slice"])
        await env.send_d(
            opcode=0, size=0, source=read.source, data=data
        )
    responses = [
        await env.receive_response(response_channel(item["channel"]), timeout_cycles=512)
        for item in items
    ]
    expected_addresses = tuple(root_pte_address(item["vpn"]) for item in items)
    actual_addresses = tuple(read.address for read in reads)
    ut_check("M-QUEUE-FIFO", expected=expected_addresses, actual=actual_addresses)
    expected_fields = tuple(
        (item["ppn"] >> 3, 0, 1, 2, 0) for item in items
    )
    actual_fields = tuple(
        (
            resp.values["s1_entry_ppn"],
            resp.values["s2xlate"],
            resp.values["s1_entry_v"],
            resp.values["s1_entry_level"],
            resp.values["s1_pf"],
        )
        for resp in responses
    )
    print(
        "queue compare:",
        f"expected={expected_fields}",
        f"actual={actual_fields}",
    )
    ut_check(
        "M-QUEUE-FIELDS",
        expected=(
            True,
            tuple(response_channel(item["channel"]) for item in items),
            expected_fields,
        ),
        actual=(
            actual_addresses == expected_addresses,
            tuple(resp.channel for resp in responses),
            actual_fields,
        ),
    )
    ut_check(
        "M-CREDIT-INC",
        expected=count,
        actual=model_at(env, settled).credit,
    )
    ut_check(
        "M-CREDIT-DEC",
        expected=0,
        actual=model_at(env, last_tick(env)).credit,
    )
    print(
        "random queue:",
        f"seed={seed}",
        f"count={count}",
        f"channels={[item['channel'] for item in items]}",
        f"addresses={[hex(address) for address in actual_addresses]}",
    )
    await env.finish(observe_cycles=2)


@pytest.mark.random
@pytest.mark.scenario(
    "S-LOOKUP-HIT-MISS",
    "S-READ-SINGLE",
    "S-READ-DOUBLE",
    "S-TRACK-RELEASE",
    "S-RETIRE-SOURCE",
    "S-CREDIT-COUNT",
)
@pytest.mark.asyncio
async def test_random_multilevel_walk_and_source_tracking(uca_l2tlb_env, request, ut_check):
    env = uca_l2tlb_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    for _ in range(2):
        await configure(env)
        channel = rng.choice(["q0", "q1"])
        root_index = rng.randrange(0, 512)
        l1_index = rng.randrange(0, 512)
        l0_index = rng.randrange(0, 512)
        vpn = (root_index << 18) | (l1_index << 9) | l0_index
        ppn_l2 = 0x80001 + rng.randrange(0, 0x1000)
        ppn_l1 = 0x82001 + rng.randrange(0, 0x1000)
        leaf_ppn = rng.randrange(0x1000, 0x100000)
        flags = random_leaf_flags(rng)
        pbmt = rng.choice([0, 1])
        expected = expected_leaf_fields(
            leaf_ppn, flags, pbmt=pbmt, s2xlate=0, level=0
        )
        fields = tuple(expected)
        env.drive_ctl({"mPBMTE": 1})
        await env.wait_cycles(4)
        rec = await env.request(channel, vpn, 0, timeout_cycles=128)
        levels = (
            (
                "l2",
                root_pte_address(vpn),
                pointer_pte(ppn_l2),
                root_index & 7,
                6,
            ),
            (
                "l1",
                (ppn_l2 << 12) | (((l1_index << 3)) & ~0x3F),
                pointer_pte(ppn_l1),
                l1_index & 7,
                6,
            ),
            (
                "l0",
                (ppn_l1 << 12) | (((l0_index << 3)) & ~0x3F),
                leaf_pte(leaf_ppn, flags, pbmt=pbmt),
                l0_index & 7,
                None,
            ),
        )
        double_outcomes = []
        single_outcomes = []
        for name, expected_address, pte, slice_index, expected_source in levels:
            read = await env.receive_read_request(timeout_cycles=512)
            ut_check("M-READ-ALIGN", expected=0, actual=read.address & 0x3F)
            ut_check("M-ARB-MISS-ROUTE", expected=expected_address, actual=read.address)
            if expected_source is not None:
                ut_check("M-READ-SOURCE", expected=expected_source, actual=read.source)
            else:
                ut_check(
                    "M-READ-SOURCE",
                    expected=True,
                    actual=0 <= read.source <= 5,
                )
            ut_check(
                "M-TRACK-SET",
                expected=True,
                actual=model_at(env, read.tick).waiting[read.source],
            )
            before_response = last_tick(env)
            double = await send_pte_response(
                env, rng, source=read.source, pte=pte, slice_index=slice_index
            )
            await env.wait_cycles(1)
            tail = d_tail_tick(env, read.source, before_response)
            released = tail is not None and not model_at(env, tail).waiting[
                read.source
            ]
            if name == "l0":
                ut_check("M-TRACK-CLEAR", expected=False, actual=not released)
            if double:
                double_outcomes.append(released)
            else:
                single_outcomes.append(released)
            print(
                "random walk read:",
                f"seed={seed}",
                f"level={name}",
                f"source={read.source}",
                f"address={read.address:#x}",
                f"slice={slice_index}",
                f"double={double}",
            )
        resp = await env.receive_response(
            response_channel(channel), timeout_cycles=512
        )
        ut_check(
            "M-RETIRE-FIELDS",
            expected=tuple(expected[field] for field in fields),
            actual=tuple(resp.values[field] for field in fields),
        )
        ut_check(
            "M-READ-DOUBLE",
            expected=(True,),
            actual=(all(double_outcomes),),
        )
        ut_check(
            "M-READ-SINGLE",
            expected=(True,),
            actual=(all(single_outcomes),),
        )
        ut_check(
            "M-TRACK-REUSE",
            expected=0,
            actual=track_waiting_duplicates(env),
        )
        ut_check(
            "M-CREDIT-INC",
            expected=1,
            actual=model_at(env, rec.accept_tick).credit,
        )
        ut_check(
            "M-CREDIT-DEC",
            expected=0,
            actual=model_at(env, resp.tick).credit,
        )
        print(
            "random walk response:",
            f"channel={channel}",
            f"vpn={vpn:#x}",
            f"ppn={leaf_ppn:#x}",
            f"flags={flags:#x}",
            f"pbmt={pbmt}",
        )
    await env.finish(observe_cycles=2)
