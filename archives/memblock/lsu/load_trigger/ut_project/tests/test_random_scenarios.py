"""Constrained random scenario tests for the real MemTrigger DUT.

These cases add input and multi-slot combination space on top of the directed
scenario tests. Every sample is driven through the single MemTriggerEnv
transaction path (offer/issue -> CombStable -> monitor snapshot -> independent
checker comparison -> bounded finish reconciliation). Expectations come from
checker.py, never from the DUT output. The unresolved breakpoint encoding
(action=4'h0 with triggerCanRaiseBpExp=1) stays an explicit open classification
and is never counted as checked/passed.

The requested RunToffee seed is read from the same pytest option that the root
fixture passes to DUTMemTrigger (+verilator+seed+<seed>), so targeted and full
runs are reproducible with the same seed.
"""

from __future__ import annotations

import random

import pytest

from env import MemTriggerTransaction, TriggerSlot

VADDR_MAX = (1 << 50) - 1


def _slot(**overrides) -> TriggerSlot:
    defaults = {
        "match_type": 0,
        "select": 0,
        "timing": 0,
        "action": 1,
        "chain": 0,
        "load": 1,
        "tdata2": 0,
    }
    defaults.update(overrides)
    return TriggerSlot(**defaults)


def _make_slot(
    rng: random.Random,
    vaddr: int,
    vector: int,
    mask: int,
    *,
    hit=None,
    action=None,
    chain=None,
    timing=None,
    select=None,
    load=None,
    match_type=None,
) -> TriggerSlot:
    """Build one legal slot with randomized fields and optional hit intent."""
    if action is None:
        action = rng.choice((0, 1, 1, 2, 3, 4, 7, 0xA, 0xE, 0xF))
    if chain is None:
        chain = rng.randrange(2)
    if timing is None:
        timing = rng.randrange(2)
    if select is None:
        select = 1 if rng.randrange(6) == 0 else 0
    if load is None:
        load = 0 if rng.randrange(7) == 0 else 1
    if match_type is None:
        match_type = rng.randrange(4)

    if vector:
        if hit is True:
            if match_type == 1:
                match_type = rng.choice((0, 2, 3))
            bits = [bit for bit in range(16) if (mask >> bit) & 1]
            select_bit = rng.choice(bits)
            tdata2 = ((vaddr >> 4) << 4) | select_bit
        elif hit is False:
            high60 = (vaddr >> 4) ^ (1 << rng.randrange(60))
            tdata2 = (high60 << 4) | rng.randrange(16)
        else:
            mode = rng.randrange(4)
            if mode == 0:
                high60 = vaddr >> 4
            elif mode == 1:
                high60 = (vaddr >> 4) ^ (1 << rng.randrange(60))
            elif mode == 2:
                high60 = rng.getrandbits(60)
            else:
                high60 = (vaddr >> 4) | (rng.getrandbits(14) << 46)
            tdata2 = (high60 << 4) | rng.randrange(16)
    else:
        high = rng.getrandbits(14)
        if hit is True:
            if match_type == 1:
                match_type = rng.choice((0, 2, 3))
            if match_type == 0:
                low = vaddr
            elif match_type == 2:
                low = vaddr
            else:
                if vaddr == VADDR_MAX:
                    match_type = 2
                    low = vaddr
                else:
                    low = (vaddr + 1) & VADDR_MAX
            tdata2 = (high << 50) | low
        elif hit is False:
            match_type = 0
            low = (vaddr ^ 1) & VADDR_MAX
            tdata2 = (high << 50) | low
        else:
            mode = rng.randrange(5)
            if mode == 0:
                low = vaddr
            elif mode == 1:
                low = (vaddr - 1) & VADDR_MAX
            elif mode == 2:
                low = (vaddr + 1) & VADDR_MAX
            elif mode == 3:
                low = rng.getrandbits(50)
            else:
                low = rng.choice((0, VADDR_MAX, 1, VADDR_MAX - 1))
            tdata2 = (high << 50) | low

    return _slot(
        match_type=match_type,
        select=select,
        timing=timing,
        action=action,
        chain=chain,
        load=load,
        tdata2=tdata2,
    )


def _assert_snapshot_matches_request(snapshot, transaction) -> None:
    """Check that the sampled all-port snapshot carries the accepted request."""
    assert snapshot.vaddr == transaction.vaddr
    assert snapshot.is_vector_unit_stride == transaction.is_vector_unit_stride
    assert snapshot.mask == transaction.mask
    assert snapshot.is_prf == transaction.is_prf
    assert snapshot.debug_mode == transaction.debug_mode
    assert snapshot.trigger_can_raise_bp_exp == transaction.trigger_can_raise_bp_exp
    assert len(snapshot.slots) == 4
    for index, (actual, expected) in enumerate(zip(snapshot.slots, transaction.slots)):
        assert actual.match_type == expected.match_type, f"slot {index} matchType"
        assert actual.select == expected.select, f"slot {index} select"
        assert actual.timing == expected.timing, f"slot {index} timing"
        assert actual.action == expected.action, f"slot {index} action"
        assert actual.chain == expected.chain, f"slot {index} chain"
        assert actual.load == expected.load, f"slot {index} load"
        assert actual.tdata2 == expected.tdata2, f"slot {index} tdata2"
        assert actual.enable == transaction.t_enable_vec[index], (
            f"slot {index} tEnable"
        )


async def _apply_and_check(env, transaction, label: str) -> str:
    """Drive, sample and compare one random transaction; return its outcome."""
    result = await env.apply(transaction)
    assert result.actual == env.last_snapshot.trigger_action, label
    _assert_snapshot_matches_request(env.last_snapshot, transaction)
    if result.open:
        assert result.checked is False, label
        assert result.passed is False, label
        assert result.expected is None, label
        assert result.basis == "open", label
        assert result.reason, label
        assert 0 <= result.actual <= 0xF, label
        return "open"
    assert result.checked is True, label
    assert result.passed is True, label
    assert result.open is False, label
    assert result.expected == result.actual, label
    assert result.basis == "inferred", label
    return "checked"


async def _finish_conserved(env, total: int, open_count: int) -> None:
    """Reconcile the ledger with checked and explicitly open outcomes."""
    summary = await env.finish()
    ledger = summary["ledger"]
    assert ledger["offered"] == total
    assert ledger["issued"] == total
    assert ledger["accepted"] == total
    assert ledger["observed"] == total
    assert ledger["checked"] == total - open_count
    assert ledger["completed"] == total - open_count
    assert ledger["open"] == open_count
    checker = summary["checker"]
    assert checker["checked"] == total - open_count
    assert checker["passed"] == total - open_count
    assert checker["failed"] == 0
    assert checker["open"] == open_count
    assert env.monitor.captured_count == total


@pytest.mark.random
@pytest.mark.scenario(
    "S-SCALAR-MATCH-EQ",
    "S-SCALAR-MATCH-GE",
    "S-SCALAR-MATCH-LT",
    "S-SCALAR-MATCH-HIGHBITS",
)
async def test_random_scalar_path(env, request):
    """Random scalar match/suppress/high-bit samples over the 50-bit space."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    rng = random.Random(seed)
    total = 0
    open_count = 0
    for sample in range(240):
        vaddr = rng.getrandbits(50)
        slot = _make_slot(rng, vaddr, 0, 0)
        enable = 0 if rng.randrange(8) == 0 else 1
        transaction = MemTriggerTransaction(
            slots=(slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
            t_enable_vec=(enable, 0, 0, 0),
            debug_mode=1 if rng.randrange(10) == 0 else 0,
            trigger_can_raise_bp_exp=rng.randrange(2),
            vaddr=vaddr,
            is_vector_unit_stride=0,
            mask=rng.getrandbits(16),
            is_prf=1 if rng.randrange(8) == 0 else 0,
        )
        outcome = await _apply_and_check(env, transaction, f"scalar sample {sample}")
        total += 1
        open_count += outcome == "open"
    await _finish_conserved(env, total, open_count)


@pytest.mark.random
@pytest.mark.scenario(
    "S-VEC-MATCH-HIGH60",
    "S-VEC-MISMATCH-HIGH60-TRUNC",
)
async def test_random_vector_path(env, request):
    """Random vector high-60-bit/mask/isPrf samples over the 60-bit space."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    rng = random.Random(seed ^ 0x9E3779B97F4A7C15)
    total = 0
    open_count = 0
    for sample in range(240):
        vaddr = rng.getrandbits(50)
        mask = rng.getrandbits(16) or 1
        slot = _make_slot(rng, vaddr, 1, mask)
        enable = 0 if rng.randrange(8) == 0 else 1
        transaction = MemTriggerTransaction(
            slots=(slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
            t_enable_vec=(enable, 0, 0, 0),
            debug_mode=1 if rng.randrange(10) == 0 else 0,
            trigger_can_raise_bp_exp=rng.randrange(2),
            vaddr=vaddr,
            is_vector_unit_stride=1,
            mask=mask,
            is_prf=rng.randrange(2),
        )
        outcome = await _apply_and_check(env, transaction, f"vector sample {sample}")
        total += 1
        open_count += outcome == "open"
    await _finish_conserved(env, total, open_count)


@pytest.mark.random
@pytest.mark.scenario(
    "S-CHAIN-PREV-TIMING",
    "S-CHAIN-RAW-NOT-CANFIRE",
    "S-ACTION-DMODE",
    "S-ACTION-DMODE-PRIORITY",
    "S-ACTION-MULTI-SLOT",
    "S-ACTION-BP-PRECONDITION",
    "S-ACTION-NONE-DEFAULT",
    "S-ACTION-NONE-BP-DISABLED",
    "S-ACTION-NONE-UNSUPPORTED",
)
async def test_random_multislot_chain_action(env, request):
    """Random 4-slot combinations across chain gating and action aggregation."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    rng = random.Random(seed ^ 0x5DEECE66D)
    total = 0
    open_count = 0
    undefined_actions = (2, 3, 4, 5, 6, 7, 8, 9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF)

    for sample in range(400):
        pattern = rng.randrange(8)
        vector = rng.randrange(2)
        vaddr = rng.getrandbits(50)
        mask = rng.getrandbits(16) or 1
        is_prf = rng.randrange(2) if vector else 0
        slots = [TriggerSlot() for _ in range(4)]
        enables = [0, 0, 0, 0]
        debug_mode = 0
        bp_exp = rng.randrange(2)

        if pattern in (0, 1):
            # Generic full 4-slot constrained random combination.
            for index in range(4):
                slots[index] = _make_slot(rng, vaddr, vector, mask)
                enables[index] = 0 if rng.randrange(5) == 0 else 1
            debug_mode = 1 if rng.randrange(8) == 0 else 0
        elif pattern == 2:
            # Chain raw-hit vs canFire: previous slot raw hit but chain-blocked.
            base = rng.choice((0, 1))
            timing_base = rng.randrange(2)
            timing_equal = rng.randrange(2) == 0
            for offset in range(3):
                index = base + offset
                slots[index] = _make_slot(
                    rng,
                    vaddr,
                    vector,
                    mask,
                    hit=True,
                    chain=1 if offset < 2 else 0,
                    timing=(
                        timing_base
                        if offset < 2 or timing_equal
                        else timing_base ^ 1
                    ),
                    select=0,
                    load=1,
                    action=rng.choice((0, 1, 2, 3)),
                )
                enables[index] = 1
        elif pattern == 3:
            # DebugMode vs breakpoint coexistence and priority.
            a, b = rng.sample(range(4), 2)
            slots[a] = _make_slot(
                rng,
                vaddr,
                vector,
                mask,
                hit=True,
                chain=0,
                select=1 if rng.randrange(4) == 0 else 0,
                load=1,
                action=1,
            )
            slots[b] = _make_slot(
                rng,
                vaddr,
                vector,
                mask,
                hit=True,
                chain=0,
                select=0,
                load=1,
                action=0,
            )
            enables[a] = 1
            enables[b] = 1
        elif pattern == 4:
            # Breakpoint action=4'h0 with triggerCanRaiseBpExp=0.
            bp_exp = 0
            for index in range(4):
                slots[index] = _make_slot(
                    rng,
                    vaddr,
                    vector,
                    mask,
                    hit=True if index == 0 else rng.randrange(2) == 0,
                    chain=0,
                    select=0 if index == 0 else rng.randrange(2),
                    load=1 if index == 0 else rng.randrange(2),
                    action=0,
                )
                enables[index] = 1 if index == 0 else rng.randrange(2)
        elif pattern == 5:
            # Undefined action encodings (including codes absent from directed).
            for index in range(4):
                slots[index] = _make_slot(
                    rng,
                    vaddr,
                    vector,
                    mask,
                    hit=True,
                    chain=0,
                    select=0,
                    load=1,
                    action=rng.choice(undefined_actions),
                )
                enables[index] = 1
        elif pattern == 6:
            # Breakpoint candidates with bpExp=1 that are not allowed to fire.
            bp_exp = 1
            slots[0] = _make_slot(
                rng, vaddr, vector, mask, hit=True, chain=0, select=1, load=1, action=0
            )
            slots[1] = _make_slot(
                rng, vaddr, vector, mask, hit=True, chain=1, select=0, load=1, action=0
            )
            slots[2] = _make_slot(
                rng, vaddr, vector, mask, hit=True, chain=0, select=0, load=1, action=0
            )
            slots[3] = _make_slot(
                rng, vaddr, vector, mask, hit=False, chain=0, select=0, load=1, action=0
            )
            enables[0] = 1
            enables[1] = 1
            enables[2] = 0
            enables[3] = 1
        else:
            # All slots suppressed or non-matching: default no-action domain.
            debug_mode = rng.randrange(2)
            for index in range(4):
                mode = rng.randrange(4)
                slots[index] = _make_slot(
                    rng,
                    vaddr,
                    vector,
                    mask,
                    hit=False,
                    chain=0,
                    select=1 if mode == 0 else 0,
                    load=0 if mode == 1 else 1,
                    action=rng.randrange(16),
                )
                enables[index] = 0 if mode == 2 else 1

        transaction = MemTriggerTransaction(
            slots=tuple(slots),
            t_enable_vec=tuple(enables),
            debug_mode=debug_mode,
            trigger_can_raise_bp_exp=bp_exp,
            vaddr=vaddr,
            is_vector_unit_stride=vector,
            mask=mask,
            is_prf=is_prf,
        )
        outcome = await _apply_and_check(
            env, transaction, f"multislot sample {sample} pattern {pattern}"
        )
        total += 1
        open_count += outcome == "open"

    await _finish_conserved(env, total, open_count)
