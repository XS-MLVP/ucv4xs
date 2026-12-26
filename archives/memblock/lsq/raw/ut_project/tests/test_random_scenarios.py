"""Constrained-random scenario tests against the real LoadQueueRAW DUT.

Each test derives its legal stimulus space from the inferred scenario contract in
`docs/spec/verification/LoadQueueRAW.md`, seeds Python's generator from the same
`toffee_ut_seed` option that `conftest.native_dut` passes to the Verilator
constructor, and checks every output with the independent input-history oracle
in `expectations.py`.  These tests complement, not replace, the directed
boundary scenarios; expected values never read DUT state or outputs.
"""

from __future__ import annotations

import asyncio
import random

import pytest

from expectations import select_oldest_violation
from scenario_helpers import (
    allocate_queries_sequential,
    check_planned_rollbacks,
    offer_queries_same_cycle,
    probe_store,
    probe_store_quiet,
    reset_env,
    rollback_response_tick,
)
from transactions import (
    FtqPtr,
    QueryRequest,
    RobIdx,
    SqPtr,
    StoreRequest,
    minimal_query,
    minimal_store,
)

ROB_RING = 512
LINE_BITS_MASK = (1 << 22) - 1


def _rob_key(rob: RobIdx) -> int:
    return (rob.flag << 8) | rob.value


def _rob_from_key(key: int, is_former: int) -> RobIdx:
    key &= ROB_RING - 1
    return RobIdx((key >> 8) & 1, key & 0xFF, is_former)


def _random_rob(rng: random.Random) -> RobIdx:
    return _rob_from_key(rng.randrange(ROB_RING), rng.randint(0, 1))


def _older_rob(rng: random.Random, ref_rob: RobIdx, max_delta: int = 200) -> RobIdx:
    """Return a legal ROB index older than ref_rob on the 9-bit ring."""

    delta = rng.randint(1, max_delta)
    return _rob_from_key((_rob_key(ref_rob) - delta) & (ROB_RING - 1), rng.randint(0, 1))


def _random_line_base(rng: random.Random) -> int:
    high = rng.getrandbits(20)
    line = rng.getrandbits(22)
    while line == 0:
        line = rng.getrandbits(22)
    return (high << 28) | (line << 6)


def _alias_addr(paddr: int, rng: random.Random) -> int:
    """Change only paddr[47:28], preserving the 24-bit partial paddr."""

    old_high = (paddr >> 28) & 0xFFFFF
    new_high = (old_high + rng.randint(1, 0xFFFFF)) & 0xFFFFF
    return (new_high << 28) | (paddr & 0x0FFFFFFF)


def _other_line_addr(base_line: int, rng: random.Random) -> int:
    line = (base_line >> 6) & LINE_BITS_MASK
    new_line = (line + rng.randint(1, LINE_BITS_MASK)) & LINE_BITS_MASK
    word = rng.randrange(4)
    high = rng.getrandbits(20)
    return (high << 28) | (new_line << 6) | (word << 4)


def _random_nonzero_mask(rng: random.Random) -> int:
    kind = rng.randrange(3)
    if kind == 0:
        return 1 << rng.randrange(16)
    if kind == 1:
        return 0xFFFF
    return rng.randint(1, 0xFFFF)


def _overlap_mask(rng: random.Random, mask: int) -> int:
    choices = [mask, 0xFFFF, (mask | rng.getrandbits(16)) & 0xFFFF]
    subset = mask & rng.getrandbits(16)
    if subset:
        choices.append(subset)
    return rng.choice(choices) & 0xFFFF


def _random_store_meta(rng: random.Random):
    return {
        "ftq_ptr": FtqPtr(rng.randint(0, 1), rng.randrange(64)),
        "ftq_offset": rng.randrange(32),
        "is_rvc": rng.randint(0, 1),
    }


def _make_random_load_pool(rng: random.Random):
    """Build legal queries covering address, mask, age, former/latter and dataValid."""

    num_loads = rng.randint(6, 9)
    base_line = _random_line_base(rng)
    pair_key = rng.randrange(ROB_RING)
    pair_word = rng.randrange(4)

    # Reserve one mask bit that load masks never use, giving a guaranteed
    # nonzero all-load-disjoint store mask for the negative probe.
    allowed_bits = rng.getrandbits(16) or 0x00FF
    reserved_bit = 1 << rng.randrange(16)
    allowed_bits &= ~reserved_bit
    if allowed_bits == 0:
        allowed_bits = 0xFFFF & ~reserved_bit

    def load_mask() -> int:
        value = rng.getrandbits(16) & allowed_bits
        if value == 0:
            bits = [1 << bit for bit in range(16) if (allowed_bits >> bit) & 1]
            value = rng.choice(bits)
        return value

    pair_mask = load_mask()
    zero_count = rng.randint(1, min(2, num_loads - 4))
    zero_indices = set(rng.sample(range(2, num_loads), zero_count))

    loads: list[QueryRequest] = []
    for index in range(num_loads):
        if index == 0:
            # Allocate the latter half first so allocation order disagrees with
            # the former-before-latter rule.
            rob = _rob_from_key(pair_key, 0)
            paddr = base_line | (pair_word << 4)
            mask = pair_mask
            data_valid = 1
        elif index == 1:
            rob = _rob_from_key(pair_key, 1)
            paddr = base_line | (pair_word << 4)
            mask = pair_mask
            data_valid = 1
        else:
            rob = _random_rob(rng)
            word = rng.randrange(4)
            paddr = base_line | (word << 4)
            if rng.randrange(5) == 0:
                paddr = _alias_addr(paddr, rng)
            mask = load_mask()
            data_valid = 0 if index in zero_indices else 1
        loads.append(
            minimal_query(
                rob_idx=rob,
                paddr=paddr,
                sq_idx=SqPtr(0, 0, index + 1),
                data_valid=data_valid,
                mask=mask,
                is_rvc=rng.randint(0, 1),
                ftq_ptr=FtqPtr(rng.randint(0, 1), rng.randrange(64)),
                ftq_offset=index % 32,
            )
        )
    pair_loads = [loads[0], loads[1]]
    return loads, base_line, pair_loads, allowed_bits


def _make_test1_store(
    rng: random.Random,
    category: str,
    loads: list[QueryRequest],
    base_line: int,
    pair_loads: list[QueryRequest],
    allowed_bits: int,
) -> StoreRequest:
    valid_loads = [load for load in loads if load.data_valid == 1]
    ref = rng.choice(valid_loads)
    tlb_miss = 0

    if category == "former":
        ref = rng.choice(pair_loads)
        paddr = ref.paddr
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = 0
    elif category == "word":
        paddr = ref.paddr
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = 0
    elif category == "line":
        paddr = base_line | (rng.randrange(4) << 4)
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = 1
    elif category == "alias":
        paddr = _alias_addr(ref.paddr, rng)
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = 0
    elif category == "diff_line":
        paddr = _other_line_addr(base_line, rng)
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = rng.randint(0, 1)
    elif category == "mask_zero":
        paddr = ref.paddr
        mask = 0
        wlineflag = rng.randint(0, 1)
    elif category == "mask_disjoint":
        complement = (~allowed_bits) & 0xFFFF
        mask = (complement & rng.getrandbits(16)) or complement
        paddr = ref.paddr
        wlineflag = rng.randint(0, 1)
    elif category == "data_invalid":
        zero_loads = [load for load in loads if load.data_valid == 0]
        ref = rng.choice(zero_loads)
        paddr = ref.paddr
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = 0
    elif category == "random":
        paddr = rng.choice(
            [
                ref.paddr,
                base_line | (rng.randrange(4) << 4),
                _alias_addr(ref.paddr, rng),
                _other_line_addr(base_line, rng),
            ]
        )
        mask = rng.choice([0, _overlap_mask(rng, ref.mask), rng.getrandbits(16)])
        wlineflag = rng.randint(0, 1)
    else:
        raise ValueError(f"unknown store category: {category}")

    meta = _random_store_meta(rng)
    return minimal_store(
        rob_idx=_older_rob(rng, ref.rob_idx),
        paddr=paddr,
        mask=mask,
        wlineflag=wlineflag,
        tlb_miss=tlb_miss,
        **meta,
    )


@pytest.mark.random
@pytest.mark.scenario(
    "S-ADDR-WORD",
    "S-ADDR-LINE",
    "S-ADDR-MISMATCH",
    "S-ADDR-ALIAS",
    "S-MASK-OVERLAP",
    "S-MASK-DISJOINT",
    "S-DATA-VALID",
    "S-ORDER-AGE",
    "S-ORDER-FORMER",
    "S-ORDER-TWO-PORT",
    "S-TRAIN-SELECT",
    "S-ROLLBACK-FIELDS",
)
async def test_random_address_mask_age_store_selection(env, native_seed):
    """Random legal load pool with boundary category stores and dual-port probes.

    The requested seed seeds both the native constructor (via native_dut) and
    this test's Python generator.  Every store category is derived from input
    transactions only and the expected result comes from the independent
    select_oldest_violation oracle.
    """

    rng = random.Random(int(native_seed) ^ 0x5EED1)
    await reset_env(env)
    loads, base_line, pair_loads, allowed_bits = _make_random_load_pool(rng)
    offers = await allocate_queries_sequential(env, loads)
    assert len(offers) == len(loads)

    expected_rollbacks = 0
    expected_mdp = 0
    categories = [
        "word",
        "line",
        "alias",
        "former",
        "diff_line",
        "mask_zero",
        "mask_disjoint",
        "data_invalid",
        "random",
    ]
    rng.shuffle(categories)
    positive_categories = 0

    for category in categories:
        store = _make_test1_store(
            rng, category, loads, base_line, pair_loads, allowed_bits
        )
        expected = select_oldest_violation(loads, store)
        if expected is None:
            await probe_store_quiet(env, 0, store)
        else:
            await probe_store(env, 0, store, expected_query=expected)
            expected_rollbacks += 1
            expected_mdp += 1
            positive_categories += 1

    assert positive_categories >= 3
    assert positive_categories < len(categories)

    async def run_dual(cat0: str, cat1: str):
        nonlocal expected_rollbacks, expected_mdp
        store0 = _make_test1_store(
            rng, cat0, loads, base_line, pair_loads, allowed_bits
        )
        store1 = _make_test1_store(
            rng, cat1, loads, base_line, pair_loads, allowed_bits
        )
        start = len(env.history)
        e0, e1 = await asyncio.gather(
            env.send_store(0, store0), env.send_store(1, store1)
        )
        assert e0.emitted_tick == e1.emitted_tick
        await env.wait_cycles(8)
        plan_ports = {}
        for port, store in ((0, store0), (1, store1)):
            expected = select_oldest_violation(loads, store)
            if expected is not None:
                plan_ports[port] = (expected, store)
                expected_rollbacks += 1
        if plan_ports:
            expected_mdp += 1
        observed = [
            snapshot
            for snapshot in env.history[start:]
            if snapshot.tick >= e0.emitted_tick
        ]
        check_planned_rollbacks(
            env, observed, {rollback_response_tick(e0.emitted_tick): plan_ports}
        )
        return plan_ports

    dual_both = await run_dual("word", "line")
    assert len(dual_both) == 2
    dual_one = await run_dual("alias", "mask_zero")
    assert len(dual_one) == 1

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_mdp
    assert completion.checked_mdp_train == expected_mdp
    assert completion.scoreboard.failed == 0


def _make_test2_store(
    rng: random.Random,
    category: str,
    loads: list[QueryRequest],
    base_line: int,
    nonalloc_paddrs: list[int],
) -> StoreRequest:
    ref = rng.choice(loads)
    tlb_miss = 0

    if category == "pos":
        paddr = ref.paddr
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = 0
    elif category == "line_pos":
        paddr = base_line | (rng.randrange(4) << 4)
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = 1
    elif category == "alias_pos":
        paddr = _alias_addr(ref.paddr, rng)
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = rng.randint(0, 1)
    elif category == "neg_line":
        paddr = _other_line_addr(base_line, rng)
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = rng.randint(0, 1)
    elif category == "neg_mask_zero":
        paddr = ref.paddr
        mask = 0
        wlineflag = rng.randint(0, 1)
    elif category == "tlbmiss":
        paddr = ref.paddr
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = 0
        tlb_miss = 1
    elif category == "nonalloc":
        paddr = rng.choice(nonalloc_paddrs)
        mask = _overlap_mask(rng, ref.mask)
        wlineflag = rng.randint(0, 1)
    elif category == "random":
        paddr = rng.choice(
            [
                ref.paddr,
                base_line | (rng.randrange(4) << 4),
                _alias_addr(ref.paddr, rng),
                _other_line_addr(base_line, rng),
            ]
        )
        mask = rng.choice([0, _overlap_mask(rng, ref.mask), rng.getrandbits(16)])
        wlineflag = rng.randint(0, 1)
    else:
        raise ValueError(f"unknown pipeline store category: {category}")

    meta = _random_store_meta(rng)
    return minimal_store(
        rob_idx=_older_rob(rng, ref.rob_idx),
        paddr=paddr,
        mask=mask,
        wlineflag=wlineflag,
        tlb_miss=tlb_miss,
        **meta,
    )


@pytest.mark.random
@pytest.mark.scenario(
    "S-ALLOC-PACK",
    "S-PIPE-CONT",
    "S-PIPE-TLBMISS",
    "S-ROLLBACK-NONE",
)
async def test_random_packing_and_continuous_store_pipeline(env, native_seed):
    """Random sparse 3-lane packing followed by a random store pipeline.

    Only lanes whose random sqIdx needs allocation create records; later
    non-allocating lane addresses must stay quiet.  The random store sequence
    mixes adjacent and gapped cycles, single/dual ports and tlbMiss suppression,
    with every response checked against the independent input-history oracle.
    """

    rng = random.Random(int(native_seed) ^ 0x5EED2)
    await reset_env(env)
    base_line = _random_line_base(rng)
    nonalloc_base = _other_line_addr(base_line, rng) & ~0xF
    need_mask = rng.randint(1, 7)
    lane_queries: list[tuple[int, QueryRequest]] = []
    lane_needs: dict[int, bool] = {}
    nonalloc_paddrs: list[int] = []

    for lane in range(3):
        needs_alloc = bool(need_mask & (1 << lane))
        lane_needs[lane] = needs_alloc
        if needs_alloc:
            paddr = base_line | (rng.randrange(4) << 4)
            if rng.randrange(5) == 0:
                paddr = _alias_addr(paddr, rng)
            sq_idx = SqPtr(0, 0, lane + 1)
        else:
            paddr = nonalloc_base | (lane << 4) | (rng.randrange(4) << 4)
            nonalloc_paddrs.append(paddr)
            sq_idx = SqPtr(0, 0, 0)
        query = minimal_query(
            rob_idx=_random_rob(rng),
            paddr=paddr,
            sq_idx=sq_idx,
            data_valid=1,
            mask=_random_nonzero_mask(rng),
            is_rvc=rng.randint(0, 1),
            ftq_ptr=FtqPtr(rng.randint(0, 1), rng.randrange(64)),
            ftq_offset=rng.randrange(32),
        )
        lane_queries.append((lane, query))

    offers, snapshot = await offer_queries_same_cycle(env, lane_queries)
    assert len(offers) == 3
    for lane in range(3):
        assert snapshot.query[lane].req_ready == 1
    active_loads = [
        query
        for lane, query in lane_queries
        if lane_needs[lane]
    ]
    assert active_loads

    categories = [
        "pos",
        "line_pos",
        "alias_pos",
        "neg_line",
        "neg_mask_zero",
        "tlbmiss",
        "random",
    ]
    if nonalloc_paddrs:
        categories.append("nonalloc")
    rng.shuffle(categories)

    actions = []
    if len(categories) >= 2:
        actions.append(
            {
                "kind": "dual",
                "categories": [categories.pop(), categories.pop()],
                "gap": 0,
            }
        )
    while categories:
        gap = rng.choice([0, 1, 2])
        if len(categories) >= 2 and rng.random() < 0.4:
            actions.append(
                {
                    "kind": "dual",
                    "categories": [categories.pop(), categories.pop()],
                    "gap": gap,
                }
            )
        else:
            actions.append(
                {
                    "kind": "single",
                    "port": rng.randint(0, 1),
                    "categories": [categories.pop()],
                    "gap": gap,
                }
            )
    if len(actions) > 1 and not any(a["gap"] == 0 for a in actions[1:]):
        actions[1]["gap"] = 0
    if all(a["gap"] == 0 for a in actions[1:]) and len(actions) > 1:
        actions[-1]["gap"] = 1

    emitted: list[tuple[int, StoreRequest, int]] = []
    start = len(env.history)
    for action in actions:
        if action["gap"]:
            await env.wait_cycles(action["gap"])
        stores = [
            _make_test2_store(
                rng, category, active_loads, base_line, nonalloc_paddrs
            )
            for category in action["categories"]
        ]
        if action["kind"] == "dual":
            e0, e1 = await asyncio.gather(
                env.send_store(0, stores[0]), env.send_store(1, stores[1])
            )
            assert e0.emitted_tick == e1.emitted_tick
            emitted.append((0, stores[0], e0.emitted_tick))
            emitted.append((1, stores[1], e1.emitted_tick))
        else:
            port = action["port"]
            emission = await env.send_store(port, stores[0])
            emitted.append((port, stores[0], emission.emitted_tick))

    await env.wait_cycles(10)
    plan = {}
    expected_rollbacks = 0
    for port, store, tick in emitted:
        expected = (
            None
            if store.tlb_miss == 1
            else select_oldest_violation(active_loads, store)
        )
        response_tick = rollback_response_tick(tick)
        plan.setdefault(response_tick, {})[port] = (
            None if expected is None else (expected, store)
        )
        if expected is not None:
            expected_rollbacks += 1
    expected_mdp = sum(
        1
        for ports in plan.values()
        if any(pair is not None for pair in ports.values())
    )
    observed = [
        snap for snap in env.history[start:] if snap.tick >= min(e[2] for e in emitted)
    ]
    check_planned_rollbacks(env, observed, plan)
    assert expected_rollbacks >= 3
    assert expected_rollbacks < len(emitted)

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_mdp
    assert completion.checked_mdp_train == expected_mdp
    assert completion.scoreboard.failed == 0
