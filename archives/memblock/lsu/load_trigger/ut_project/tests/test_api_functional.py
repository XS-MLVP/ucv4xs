"""Real-DUT basic transaction API functional tests for MemTrigger.

Every test here drives the registered native DUTMemTrigger through the stable
MemTriggerEnv transaction API (offer/issue -> driver acceptance and CombStable
-> single monitor first snapshot -> independent checker comparison -> bounded
finish reconciliation).  Scenario tags refer to existing scenarios in
ut_project/docs/spec/verification/MemTrigger.md.

These are functional API cases (@pytest.mark.api, non-selftest).  Expectations
come from the verification-spec formulas implemented in checker.py, never from
reading the actual DUT output.  The unresolved breakpoint action=4'h0 with
triggerCanRaiseBpExp=1 branch (open 4'h0 vs RTL 4'hA conflict) is never
asserted as a fixed expected value or PASS; tests may drive legal open-branch
stimuli and assert only the explicit open classification recorded by the
checker, while the conflict stays preserved in the verification spec.
"""

from __future__ import annotations

import pytest

from env import (
    MemTriggerTransaction,
    TransactionResponse,
    TransactionTicket,
    TriggerSlot,
    minimal_legal_transaction,
)

VADDR_MAX = (1 << 50) - 1


def _slot(**overrides) -> TriggerSlot:
    """Build a legal trigger slot; defaults are a scalar EQ hit action=4'h1."""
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


def _txn(
    slots=None,
    enables=(0, 0, 0, 0),
    *,
    debug_mode=0,
    bp_exp=0,
    vaddr=0,
    vector=0,
    mask=0,
    is_prf=0,
) -> MemTriggerTransaction:
    if slots is None:
        slots = (TriggerSlot(), TriggerSlot(), TriggerSlot(), TriggerSlot())
    return MemTriggerTransaction(
        slots=tuple(slots),
        t_enable_vec=tuple(enables),
        debug_mode=debug_mode,
        trigger_can_raise_bp_exp=bp_exp,
        vaddr=vaddr,
        is_vector_unit_stride=vector,
        mask=mask,
        is_prf=is_prf,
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
    for index, (actual, expected) in enumerate(
        zip(snapshot.slots, transaction.slots)
    ):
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


def _assert_conserved(summary, *, count: int) -> None:
    ledger = summary["ledger"]
    assert ledger["offered"] == count
    assert ledger["issued"] == count
    assert ledger["accepted"] == count
    assert ledger["observed"] == count
    assert ledger["checked"] == count
    assert ledger["completed"] == count
    assert ledger["open"] == 0
    checker = summary["checker"]
    assert checker["checked"] == count
    assert checker["passed"] == count
    assert checker["failed"] == 0
    assert checker["open"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ACTION-NONE-DEFAULT")
async def test_api_minimal_legal_transaction_has_no_action(env):
    """Minimal explicit legal transaction is accepted, compared and settled."""
    transaction = minimal_legal_transaction()
    result = await env.apply(transaction)
    assert result.checked is True
    assert result.passed is True
    assert result.open is False
    assert result.expected == 0xF
    assert result.actual == 0xF
    assert result.basis == "inferred"
    _assert_snapshot_matches_request(env.last_snapshot, transaction)
    assert env.last_snapshot.trigger_action == 0xF

    # S-ACTION-NONE-DEFAULT completion: each no-hit source must yield 4'hF.
    base_slot = _slot(match_type=0, action=1, load=1, tdata2=0x20)
    no_hit_cases = (
        (
            "select=1",
            _txn(
                slots=(
                    _slot(match_type=0, select=1, action=1, load=1, tdata2=0x20),
                    TriggerSlot(),
                    TriggerSlot(),
                    TriggerSlot(),
                ),
                enables=(1, 0, 0, 0),
                vaddr=0x20,
            ),
        ),
        (
            "debugMode=1",
            _txn(
                slots=(base_slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
                enables=(1, 0, 0, 0),
                debug_mode=1,
                vaddr=0x20,
            ),
        ),
        (
            "tEnable=0",
            _txn(
                slots=(base_slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
                enables=(0, 0, 0, 0),
                vaddr=0x20,
            ),
        ),
        (
            "load=0",
            _txn(
                slots=(
                    _slot(match_type=0, action=1, load=0, tdata2=0x20),
                    TriggerSlot(),
                    TriggerSlot(),
                    TriggerSlot(),
                ),
                enables=(1, 0, 0, 0),
                vaddr=0x20,
            ),
        ),
        (
            "address mismatch",
            _txn(
                slots=(base_slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
                enables=(1, 0, 0, 0),
                vaddr=0x21,
            ),
        ),
    )
    for label, transaction in no_hit_cases:
        result = await env.apply(transaction)
        assert result.checked is True, label
        assert result.passed is True, label
        assert result.open is False, label
        assert result.expected == 0xF, label
        assert result.actual == 0xF, label
        _assert_snapshot_matches_request(env.last_snapshot, transaction)

    summary = await env.finish()
    _assert_conserved(summary, count=1 + len(no_hit_cases))


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-MATCH-EQ")
async def test_api_scalar_eq_first_response_ordering_and_mismatch(env):
    """Issue two scalar EQ transactions before receiving the first response."""
    hit = _txn(
        slots=(_slot(match_type=0, action=1, load=1, tdata2=0x20),)
        + (TriggerSlot(),) * 3,
        enables=(1, 0, 0, 0),
        vaddr=0x20,
    )
    miss = _txn(
        slots=(_slot(match_type=0, action=1, load=1, tdata2=0x20),)
        + (TriggerSlot(),) * 3,
        enables=(1, 0, 0, 0),
        vaddr=0x21,
    )

    ticket_hit = await env.issue(hit)
    assert isinstance(ticket_hit, TransactionTicket)
    assert env.ledger["offered"] == 1
    assert env.ledger["issued"] == 1
    assert env.ledger["accepted"] == 1
    assert env.ledger["observed"] == 0
    assert env.monitor.captured_count == 1

    ticket_miss = await env.issue(miss)
    assert env.ledger["offered"] == 2
    assert env.ledger["issued"] == 2
    assert env.ledger["accepted"] == 2
    assert env.monitor.captured_count == 2
    assert ticket_miss.uid == ticket_hit.uid + 1

    first = await env.receive(ticket_hit)
    assert isinstance(first, TransactionResponse)
    assert first.uid == ticket_hit.uid
    assert first.request == hit
    assert env.ledger["observed"] == 1
    assert env.ledger["checked"] == 0
    _assert_snapshot_matches_request(first.snapshot, hit)
    assert first.snapshot.trigger_action == 0x1
    first_result = env.complete(first)
    assert first_result.checked is True
    assert first_result.passed is True
    assert first_result.expected == 0x1
    assert first_result.actual == 0x1
    assert first_result.basis == "inferred"
    assert env.ledger["checked"] == 1
    assert env.ledger["completed"] == 1

    second = await env.receive(ticket_miss)
    assert second.uid == ticket_miss.uid
    assert second.request == miss
    _assert_snapshot_matches_request(second.snapshot, miss)
    assert second.snapshot.trigger_action == 0xF
    second_result = env.complete(second)
    assert second_result.checked is True
    assert second_result.passed is True
    assert second_result.expected == 0xF
    assert second_result.actual == 0xF
    assert second_result.basis == "inferred"

    summary = await env.finish()
    _assert_conserved(summary, count=2)
    assert env.monitor.captured_count == 2

    # S-SCALAR-MATCH-EQ completion: zero and 2^50-1 boundary pairs.
    for label, tdata2, vaddr, expected in (
        ("eq zero endpoint", 0, 0, 0x1),
        ("eq zero mismatch", 0, 1, 0xF),
        ("eq max endpoint", VADDR_MAX, VADDR_MAX, 0x1),
        ("eq max mismatch", VADDR_MAX, VADDR_MAX - 1, 0xF),
    ):
        transaction = _txn(
            slots=(
                _slot(match_type=0, action=1, load=1, tdata2=tdata2),
            )
            + (TriggerSlot(),) * 3,
            enables=(1, 0, 0, 0),
            vaddr=vaddr,
        )
        result = await env.apply(transaction)
        assert result.checked is True, label
        assert result.passed is True, label
        assert result.expected == expected, label
        assert result.actual == expected, label
        _assert_snapshot_matches_request(env.last_snapshot, transaction)

    summary = await env.finish()
    _assert_conserved(summary, count=6)
    assert env.monitor.captured_count == 6


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-SUPPRESS-DEBUGMODE")
async def test_api_scalar_suppression_debug_mode(env):
    """debugMode=1 suppresses every configured scalar slot; control still hits."""
    slots = tuple(
        _slot(match_type=0, action=1, load=1, tdata2=0x30) for _ in range(4)
    )
    control = _txn(
        slots=slots,
        enables=(1, 1, 1, 1),
        debug_mode=0,
        vaddr=0x30,
    )
    suppressed = _txn(
        slots=slots,
        enables=(1, 1, 1, 1),
        debug_mode=1,
        vaddr=0x30,
    )

    control_result = await env.apply(control)
    assert control_result.passed is True
    assert control_result.expected == 0x1
    assert control_result.actual == 0x1

    suppressed_result = await env.apply(suppressed)
    assert suppressed_result.passed is True
    assert suppressed_result.expected == 0xF
    assert suppressed_result.actual == 0xF
    _assert_snapshot_matches_request(env.last_snapshot, suppressed)

    summary = await env.finish()
    _assert_conserved(summary, count=2)


@pytest.mark.api
@pytest.mark.scenario("S-VEC-MATCH-HIGH60")
async def test_api_vector_high60_and_selected_mask_bit(env):
    """Vector match uses vaddr[49:4]/tdata2[63:4] and tdata2[3:0] mask select."""
    base_slot = _slot(match_type=0, action=1, load=1, tdata2=0x1200)
    hit = _txn(
        slots=(base_slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
        enables=(1, 0, 0, 0),
        vaddr=0x1204,
        vector=1,
        mask=0x0001,
    )
    hit_result = await env.apply(hit)
    assert hit_result.passed is True
    assert hit_result.expected == 0x1
    assert hit_result.actual == 0x1
    _assert_snapshot_matches_request(env.last_snapshot, hit)

    # tdata2[63:50] nonzero makes the zero-extended high-60 compare mismatch.
    mismatch_slot = _slot(
        match_type=0, action=1, load=1, tdata2=0x1200 | (1 << 50)
    )
    mismatch = _txn(
        slots=(
            mismatch_slot,
            TriggerSlot(),
            TriggerSlot(),
            TriggerSlot(),
        ),
        enables=(1, 0, 0, 0),
        vaddr=0x1204,
        vector=1,
        mask=0x0001,
    )
    mismatch_result = await env.apply(mismatch)
    assert mismatch_result.passed is True
    assert mismatch_result.expected == 0xF
    assert mismatch_result.actual == 0xF

    # S-VEC-MATCH-HIGH60 completion: all 16 vaddr[3:0] values still hit.
    for low in range(16):
        transaction = _txn(
            slots=(base_slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
            enables=(1, 0, 0, 0),
            vaddr=0x1200 | low,
            vector=1,
            mask=0x0001,
        )
        result = await env.apply(transaction)
        assert result.checked is True, f"vaddr[3:0]={low}"
        assert result.passed is True, f"vaddr[3:0]={low}"
        assert result.expected == 0x1, f"vaddr[3:0]={low}"
        assert result.actual == 0x1, f"vaddr[3:0]={low}"
        _assert_snapshot_matches_request(env.last_snapshot, transaction)

    summary = await env.finish()
    _assert_conserved(summary, count=18)


@pytest.mark.api
@pytest.mark.scenario("S-VEC-MATCH-ISPRF")
async def test_api_vector_ignores_is_prf(env):
    """Vector hit result is unchanged for isPrf=0 and isPrf=1."""
    slot = _slot(match_type=0, action=1, load=1, tdata2=0x1200)
    for is_prf in (0, 1):
        transaction = _txn(
            slots=(slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
            enables=(1, 0, 0, 0),
            vaddr=0x1204,
            vector=1,
            mask=0x0001,
            is_prf=is_prf,
        )
        result = await env.apply(transaction)
        assert result.checked is True
        assert result.passed is True
        assert result.expected == 0x1
        assert result.actual == 0x1
        _assert_snapshot_matches_request(env.last_snapshot, transaction)

    # S-VEC-MATCH-ISPRF completion: mismatch configs x isPrf=0/1 stay 4'hF.
    miss_cases = (
        (
            "high60 mismatch",
            _slot(match_type=0, action=1, load=1, tdata2=0x1200 | (1 << 50)),
            0x0001,
        ),
        (
            "mask selected bit 0",
            _slot(match_type=0, action=1, load=1, tdata2=0x1200),
            0x0002,
        ),
    )
    for label, miss_slot, mask in miss_cases:
        for is_prf in (0, 1):
            transaction = _txn(
                slots=(
                    miss_slot,
                    TriggerSlot(),
                    TriggerSlot(),
                    TriggerSlot(),
                ),
                enables=(1, 0, 0, 0),
                vaddr=0x1204,
                vector=1,
                mask=mask,
                is_prf=is_prf,
            )
            result = await env.apply(transaction)
            assert result.checked is True, f"{label} isPrf={is_prf}"
            assert result.passed is True, f"{label} isPrf={is_prf}"
            assert result.expected == 0xF, f"{label} isPrf={is_prf}"
            assert result.actual == 0xF, f"{label} isPrf={is_prf}"
            _assert_snapshot_matches_request(env.last_snapshot, transaction)

    summary = await env.finish()
    _assert_conserved(summary, count=6)


@pytest.mark.api
@pytest.mark.scenario("S-CHAIN-PREV-TIMING")
async def test_api_chain_prev_timing_gate(env):
    """Previous slot chain=1 requires previous raw hit and equal timing."""
    samples = 0
    # S-CHAIN-PREV-TIMING completion: all adjacent pairs (0,1), (1,2), (2,3)
    # with previous chain=1 and previous-hit/timing combinations.
    for base in (0, 1, 2):
        for prev_hit in (True, False):
            for timing_equal in (True, False):
                slots = [TriggerSlot() for _ in range(4)]
                slots[base] = _slot(
                    match_type=0,
                    action=1,
                    load=1,
                    chain=1,
                    timing=0,
                    tdata2=0x40 if prev_hit else 0x50,
                )
                slots[base + 1] = _slot(
                    match_type=0,
                    action=1,
                    load=1,
                    chain=0,
                    timing=0 if timing_equal else 1,
                    tdata2=0x40,
                )
                enables = [0, 0, 0, 0]
                enables[base] = 1
                enables[base + 1] = 1
                request = _txn(
                    slots=tuple(slots),
                    enables=tuple(enables),
                    vaddr=0x40,
                )
                expected = 0x1 if (prev_hit and timing_equal) else 0xF
                label = (
                    f"pair({base},{base + 1}) prev_hit={prev_hit} "
                    f"timing_equal={timing_equal}"
                )
                result = await env.apply(request)
                assert result.checked is True, label
                assert result.passed is True, label
                assert result.expected == expected, label
                assert result.actual == expected, label
                _assert_snapshot_matches_request(env.last_snapshot, request)
                samples += 1

        # Previous chain=0 must ignore timing equality and allow downstream.
        slots = [TriggerSlot() for _ in range(4)]
        slots[base] = _slot(
            match_type=0, action=1, load=1, chain=0, timing=0, tdata2=0x40
        )
        slots[base + 1] = _slot(
            match_type=0, action=1, load=1, chain=0, timing=1, tdata2=0x40
        )
        enables = [0, 0, 0, 0]
        enables[base] = 1
        enables[base + 1] = 1
        request = _txn(
            slots=tuple(slots), enables=tuple(enables), vaddr=0x40
        )
        result = await env.apply(request)
        assert result.checked is True
        assert result.passed is True
        assert result.expected == 0x1
        assert result.actual == 0x1
        _assert_snapshot_matches_request(env.last_snapshot, request)
        samples += 1

    assert samples == 15
    summary = await env.finish()
    _assert_conserved(summary, count=samples)


@pytest.mark.api
@pytest.mark.scenario("S-ACTION-DMODE-PRIORITY")
async def test_api_action_debug_mode_priority_over_breakpoint(env):
    """Firing DebugMode wins over action=4'h0; only-bp open branch stays open."""
    checked = 0
    opened = 0

    async def apply_checked(transaction, expected, label):
        nonlocal checked
        result = await env.apply(transaction)
        assert result.checked is True, label
        assert result.passed is True, label
        assert result.open is False, label
        assert result.expected == expected, label
        assert result.actual == expected, label
        _assert_snapshot_matches_request(env.last_snapshot, transaction)
        checked += 1

    async def apply_open(transaction, label):
        nonlocal opened
        result = await env.apply(transaction)
        assert result.open is True, label
        assert result.checked is False, label
        assert result.passed is False, label
        assert result.expected is None, label
        assert result.basis == "open", label
        assert result.reason
        assert result.actual == env.last_snapshot.trigger_action, label
        assert 0 <= result.actual <= 0xF, label
        _assert_snapshot_matches_request(env.last_snapshot, transaction)
        opened += 1

    dmode_slot = _slot(match_type=0, action=1, load=1, tdata2=0x50)
    bp_slot = _slot(match_type=0, action=0, load=1, tdata2=0x50)
    bp_slot_2 = _slot(match_type=0, action=0, load=1, tdata2=0x50)

    # Original slot order: DebugMode slot 0, breakpoint slot 1.
    slots = (dmode_slot, bp_slot, TriggerSlot(), TriggerSlot())
    for bp_exp in (0, 1):
        await apply_checked(
            _txn(slots=slots, enables=(1, 1, 0, 0), bp_exp=bp_exp, vaddr=0x50),
            0x1,
            f"dmode slot0 vs bp slot1 bpExp={bp_exp}",
        )

    # Swapped slot order: breakpoint slot 0, DebugMode slot 1.
    swapped = (bp_slot, dmode_slot, TriggerSlot(), TriggerSlot())
    for bp_exp in (0, 1):
        await apply_checked(
            _txn(slots=swapped, enables=(1, 1, 0, 0), bp_exp=bp_exp, vaddr=0x50),
            0x1,
            f"bp slot0 vs dmode slot1 bpExp={bp_exp}",
        )

    # Third slot repeat: DebugMode slot 0, breakpoint slots 1 and 2.
    three_slot = (dmode_slot, bp_slot, bp_slot_2, TriggerSlot())
    await apply_checked(
        _txn(slots=three_slot, enables=(1, 1, 1, 0), bp_exp=1, vaddr=0x50),
        0x1,
        "dmode slot0 vs two bp slots",
    )

    # Suppress the DebugMode slot so only the breakpoint slot can fire.
    dmode_select_off = _slot(
        match_type=0, select=1, action=1, load=1, tdata2=0x50
    )
    dmode_chain_blocked = _slot(
        match_type=0, chain=1, action=1, load=1, tdata2=0x50
    )
    for label, dmode_variant in (
        ("dmode select suppressed", dmode_select_off),
        ("dmode chain blocked", dmode_chain_blocked),
    ):
        only_bp_slots = (
            dmode_variant,
            bp_slot,
            TriggerSlot(),
            TriggerSlot(),
        )
        await apply_checked(
            _txn(
                slots=only_bp_slots,
                enables=(1, 1, 0, 0),
                bp_exp=0,
                vaddr=0x50,
            ),
            0xF,
            f"{label}, only bp bpExp=0",
        )
        await apply_open(
            _txn(
                slots=only_bp_slots,
                enables=(1, 1, 0, 0),
                bp_exp=1,
                vaddr=0x50,
            ),
            f"{label}, only bp bpExp=1 open",
        )

    # Single-slot and multi-slot breakpoint-only open configurations.
    single_bp = (bp_slot, TriggerSlot(), TriggerSlot(), TriggerSlot())
    await apply_open(
        _txn(slots=single_bp, enables=(1, 0, 0, 0), bp_exp=1, vaddr=0x50),
        "single breakpoint slot bpExp=1 open",
    )
    multi_bp = (bp_slot, bp_slot, TriggerSlot(), TriggerSlot())
    await apply_open(
        _txn(slots=multi_bp, enables=(1, 1, 0, 0), bp_exp=1, vaddr=0x50),
        "multi breakpoint slots bpExp=1 open",
    )

    total = checked + opened
    summary = await env.finish()
    ledger = summary["ledger"]
    assert ledger["offered"] == total
    assert ledger["issued"] == total
    assert ledger["accepted"] == total
    assert ledger["observed"] == total
    assert ledger["checked"] == checked
    assert ledger["completed"] == checked
    assert ledger["open"] == opened
    checker = summary["checker"]
    assert checker["checked"] == checked
    assert checker["passed"] == checked
    assert checker["failed"] == 0
    assert checker["open"] == opened
    assert env.monitor.captured_count == total


@pytest.mark.api
@pytest.mark.scenario("S-ACTION-NONE-BP-DISABLED")
async def test_api_action_breakpoint_disabled_by_bp_exp_zero(env):
    """Firing action=4'h0 slot yields 4'hF when triggerCanRaiseBpExp=0."""
    slot = _slot(match_type=0, action=0, load=1, tdata2=0x60)
    transaction = _txn(
        slots=(slot, TriggerSlot(), TriggerSlot(), TriggerSlot()),
        enables=(1, 0, 0, 0),
        bp_exp=0,
        vaddr=0x60,
    )
    result = await env.apply(transaction)
    assert result.checked is True
    assert result.passed is True
    assert result.open is False
    assert result.expected == 0xF
    assert result.actual == 0xF
    _assert_snapshot_matches_request(env.last_snapshot, transaction)

    # S-ACTION-NONE-BP-DISABLED completion: multi-slot bpExp=0 also yields 4'hF.
    multi_transaction = _txn(
        slots=(
            _slot(match_type=0, action=0, load=1, tdata2=0x60),
            _slot(match_type=0, action=0, load=1, tdata2=0x60),
            TriggerSlot(),
            TriggerSlot(),
        ),
        enables=(1, 1, 0, 0),
        bp_exp=0,
        vaddr=0x60,
    )
    multi_result = await env.apply(multi_transaction)
    assert multi_result.checked is True
    assert multi_result.passed is True
    assert multi_result.open is False
    assert multi_result.expected == 0xF
    assert multi_result.actual == 0xF
    _assert_snapshot_matches_request(env.last_snapshot, multi_transaction)

    summary = await env.finish()
    _assert_conserved(summary, count=2)
