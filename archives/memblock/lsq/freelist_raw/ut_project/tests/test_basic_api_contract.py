"""Basic transaction API contract self-checks and real-DUT API scenarios.

The selftest nodes exercise the stable environment API (required/unknown field
rejection, legal-domain admission before emission, offer/accept/response/
completion receipt and finish obligations). The non-selftest @pytest.mark.api
nodes drive the real DUT only through the transaction API and compare each
first contract response against fixed expected answers and the independent
window model for the basic API-level scenarios: reset initial state, minimal
legal transaction, legal-domain admission/prefix boundaries and idle hold.
"""

from __future__ import annotations

import pytest

from transactions import (
    ALL_FREE_BITMAP,
    RESERVED_ONLY_BITMAP,
    BitMapCycleRequest,
    CycleSnapshot,
    LegalDomainError,
    TransactionError,
)

pytestmark = [pytest.mark.api]

SNAPSHOT_VALUE = {
    "reset": 0,
    "io_freeBitmap": ALL_FREE_BITMAP,
    "io_allocateCount": 1,
    "io_canAllocate_0": 1,
    "io_canAllocate_1": 1,
    "io_canAllocate_2": 1,
    "io_allocateSlot_0": 0,
    "io_allocateSlot_1": 1,
    "io_allocateSlot_2": 2,
}


@pytest.mark.selftest
def test_request_contract_rejects_missing_unknown_and_out_of_range():
    with pytest.raises(TypeError):
        BitMapCycleRequest(reset=0, free_bitmap=ALL_FREE_BITMAP)
    with pytest.raises(TypeError):
        BitMapCycleRequest(
            reset=0,
            free_bitmap=ALL_FREE_BITMAP,
            allocate_count=0,
            unexpected=1,
        )
    with pytest.raises(TransactionError):
        BitMapCycleRequest.from_mapping(
            {"reset": 0, "free_bitmap": ALL_FREE_BITMAP}
        )
    with pytest.raises(TransactionError):
        BitMapCycleRequest.from_mapping(
            {
                "reset": 0,
                "free_bitmap": ALL_FREE_BITMAP,
                "allocate_count": 0,
                "unexpected": 1,
            }
        )
    with pytest.raises(TransactionError):
        BitMapCycleRequest.from_mapping([("reset", 0)])

    bad_fields = (
        {"reset": 2, "free_bitmap": ALL_FREE_BITMAP, "allocate_count": 0},
        {"reset": 0, "free_bitmap": -1, "allocate_count": 0},
        {"reset": 0, "free_bitmap": 1 << 56, "allocate_count": 0},
        {"reset": 0, "free_bitmap": ALL_FREE_BITMAP, "allocate_count": 4},
        {"reset": 0, "free_bitmap": ALL_FREE_BITMAP, "allocate_count": -1},
    )
    for fields in bad_fields:
        with pytest.raises(TransactionError):
            BitMapCycleRequest(**fields)

    request = BitMapCycleRequest.from_mapping(
        {"reset": 1, "free_bitmap": RESERVED_ONLY_BITMAP, "allocate_count": 0}
    )
    assert request.as_pins() == {
        "reset": 1,
        "io_freeBitmap": RESERVED_ONLY_BITMAP,
        "io_allocateCount": 0,
    }

    snapshot = CycleSnapshot.from_bundle_value(
        SNAPSHOT_VALUE,
        tick=3,
        phase="RISING_STABLE",
    )
    assert snapshot.can_allocate == (1, 1, 1)
    assert snapshot.allocate_slots == (0, 1, 2)
    assert snapshot.valid_slots == (0, 1, 2)

    missing = dict(SNAPSHOT_VALUE)
    missing.pop("io_allocateSlot_2")
    with pytest.raises(TransactionError):
        CycleSnapshot.from_bundle_value(missing, tick=3, phase="RISING_STABLE")
    extra = dict(SNAPSHOT_VALUE)
    extra["unexpected_port"] = 0
    with pytest.raises(TransactionError):
        CycleSnapshot.from_bundle_value(extra, tick=3, phase="RISING_STABLE")


@pytest.mark.selftest
async def test_basic_api_minimal_legal_transaction_fixed_expected(env):
    assert env.obligations == {
        "offered": 0,
        "accepted": 0,
        "completed": 0,
        "outstanding": 0,
    }

    reset_receipt = await env.offer(
        BitMapCycleRequest(
            reset=1,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=0,
        )
    )
    assert reset_receipt.offered_index == 1
    assert reset_receipt.accepted is True
    assert reset_receipt.completed is True
    assert reset_receipt.outstanding == 0
    assert reset_receipt.accepted_tick == reset_receipt.response.tick
    assert reset_receipt.response.phase == "RISING_STABLE"
    # Fixed expected from the verification specification reset constants:
    # window [0,1,2,3,4,5] -> canAllocate=111, allocateSlot=(0,1,2).
    assert reset_receipt.response.can_allocate == (1, 1, 1)
    assert reset_receipt.response.allocate_slots == (0, 1, 2)
    assert env.obligations == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "outstanding": 0,
    }

    consume_receipt = await env.offer(
        BitMapCycleRequest(
            reset=0,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=1,
        )
    )
    assert consume_receipt.offered_index == 2
    assert consume_receipt.accepted is True
    assert consume_receipt.completed is True
    assert consume_receipt.outstanding == 0
    assert consume_receipt.accepted_tick == consume_receipt.response.tick
    assert consume_receipt.pre_snapshot.tick < consume_receipt.response.tick
    assert consume_receipt.pre_snapshot.can_allocate == (1, 1, 1)
    assert consume_receipt.pre_snapshot.allocate_slots == (0, 1, 2)
    # Fixed expected after consuming one prefix candidate with no refill source.
    assert consume_receipt.response.can_allocate == (1, 1, 1)
    assert consume_receipt.response.allocate_slots == (1, 2, 3)

    summary = await env.finish(timeout_cycles=10, observe_cycles=0)
    assert summary["offered"] == 2
    assert summary["accepted"] == 2
    assert summary["completed"] == 2
    assert summary["outstanding"] == 0
    assert summary["response_checks"] == 2
    assert summary["stable_checks"] == 1


@pytest.mark.selftest
async def test_basic_api_legal_domain_rejected_before_emission(env):
    await env.reset(free_bitmap=RESERVED_ONLY_BITMAP)

    consume_three = await env.offer(
        BitMapCycleRequest(
            reset=0,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=3,
        )
    )
    assert consume_three.response.allocate_slots == (3, 4, 5)

    before = env.obligations
    tick_before = env.backend.tick

    # Delivered slots 0..2 must now be allocated (freeBitmap bits 0).
    with pytest.raises(LegalDomainError):
        await env.offer(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=RESERVED_ONLY_BITMAP,
                allocate_count=1,
            )
        )
    assert env.backend.tick == tick_before
    assert env.obligations == before

    # Reserved window slots 3..5 must remain free in freeBitmap.
    with pytest.raises(LegalDomainError):
        await env.offer(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=0x30,
                allocate_count=0,
            )
        )
    assert env.backend.tick == tick_before
    assert env.obligations == before

    with pytest.raises(TransactionError):
        await env.offer("not a request")  # type: ignore[arg-type]
    assert env.backend.tick == tick_before
    assert env.obligations == before

    consume_two = await env.offer(
        BitMapCycleRequest(
            reset=0,
            free_bitmap=0x38,
            allocate_count=2,
        )
    )
    assert consume_two.response.can_allocate == (1, 0, 0)
    assert consume_two.response.valid_slots == (5,)

    before = env.obligations
    tick_before = env.backend.tick
    # Only one valid candidate remains, so allocate_count=2 exceeds the prefix.
    with pytest.raises(LegalDomainError):
        await env.offer(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=0x20,
                allocate_count=2,
            )
        )
    assert env.backend.tick == tick_before
    assert env.obligations == before

    summary = await env.finish(timeout_cycles=10, observe_cycles=0)
    assert summary["offered"] == summary["accepted"] == summary["completed"] == 3
    assert summary["outstanding"] == 0


def _assert_fixed_response(receipt, expected_can, expected_valid_slots, label):
    """Check one accepted first response against the fixed contract expectation.

    Only valid canAllocate ranks are compared; invalid ranks are don't-care.
    The response is the same-edge post-edge all-channel snapshot, and the
    pre-edge snapshot must precede the acceptance edge.
    """
    assert receipt.accepted is True, f"{label}: request not accepted"
    assert receipt.completed is True, f"{label}: request not completed"
    assert receipt.outstanding == 0, f"{label}: outstanding={receipt.outstanding}"
    assert receipt.accepted_tick == receipt.response.tick, (
        f"{label}: accepted_tick={receipt.accepted_tick}, "
        f"response_tick={receipt.response.tick}"
    )
    assert receipt.response.phase == "RISING_STABLE", label
    assert receipt.pre_snapshot.tick < receipt.response.tick, label
    assert receipt.response.can_allocate == expected_can, (
        f"{label}: canAllocate={receipt.response.can_allocate}, expected={expected_can}"
    )
    assert receipt.response.valid_slots == expected_valid_slots, (
        f"{label}: valid_slots={receipt.response.valid_slots}, "
        f"expected={expected_valid_slots}"
    )
    assert receipt.response.effective_candidates == len(expected_valid_slots), label
    for slot in expected_valid_slots:
        assert 0 <= slot < 56, f"{label}: slot {slot} outside 0..55"
    assert len(set(expected_valid_slots)) == len(expected_valid_slots), (
        f"{label}: duplicate slot in valid prefix {expected_valid_slots}"
    )


async def _finish_balanced(env, *, cycles, stable_checks):
    """Require bounded obligation closure with exact check counts."""
    summary = await env.finish(timeout_cycles=10, observe_cycles=0)
    assert summary["offered"] == cycles, summary
    assert summary["accepted"] == cycles, summary
    assert summary["completed"] == cycles, summary
    assert summary["outstanding"] == 0, summary
    assert summary["response_checks"] == cycles, summary
    assert summary["stable_checks"] == stable_checks, summary
    assert summary["stable_passed"] == stable_checks, summary
    assert summary["response_passed"] == cycles, summary
    assert env.checker.failed == 0, summary
    return summary


@pytest.mark.scenario("S-RESET-BASIC")
async def test_api_reset_basic_two_legal_initial_states(env):
    """Reset from both legal initial freeBitmap states and hold two edges each."""
    total = 0
    for free_bitmap in (RESERVED_ONLY_BITMAP, ALL_FREE_BITMAP):
        reset_receipt = await env.offer(
            BitMapCycleRequest(
                reset=1,
                free_bitmap=free_bitmap,
                allocate_count=0,
            )
        )
        assert reset_receipt.offered_index == total + 1
        _assert_fixed_response(
            reset_receipt,
            (1, 1, 1),
            (0, 1, 2),
            f"reset freeBitmap=0x{free_bitmap:014x}",
        )
        total += 1
        for cycle_index in range(2):
            idle_receipt = await env.offer(
                BitMapCycleRequest(
                    reset=0,
                    free_bitmap=free_bitmap,
                    allocate_count=0,
                )
            )
            assert idle_receipt.offered_index == total + 1
            _assert_fixed_response(
                idle_receipt,
                (1, 1, 1),
                (0, 1, 2),
                f"post-reset idle 0x{free_bitmap:014x} cycle {cycle_index}",
            )
            total += 1
    await _finish_balanced(env, cycles=total, stable_checks=total - 2)


@pytest.mark.scenario("S-LEGAL-DOMAIN-GUARD", "S-ALLOC-ORDER-SEQ")
async def test_api_minimal_legal_transaction_independent_oracle(env):
    """Minimal legal reset+consume transaction with fixed and model oracle."""
    reset_receipt = await env.offer(
        BitMapCycleRequest(
            reset=1,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=0,
        )
    )
    _assert_fixed_response(reset_receipt, (1, 1, 1), (0, 1, 2), "reset")
    assert reset_receipt.offered_index == 1
    assert reset_receipt.request.reset == 1
    assert reset_receipt.request.free_bitmap == RESERVED_ONLY_BITMAP
    assert reset_receipt.request.allocate_count == 0

    consume_receipt = await env.offer(
        BitMapCycleRequest(
            reset=0,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=1,
        )
    )
    _assert_fixed_response(consume_receipt, (1, 1, 1), (1, 2, 3), "consume-1")
    assert consume_receipt.offered_index == 2
    assert consume_receipt.pre_snapshot.can_allocate == (1, 1, 1)
    assert consume_receipt.pre_snapshot.valid_slots == (0, 1, 2)
    await _finish_balanced(env, cycles=2, stable_checks=1)


@pytest.mark.scenario("S-LEGAL-DOMAIN-GUARD", "S-PREFIX-EDGE")
async def test_api_legal_domain_admission_and_prefix_boundaries(env):
    """Legal boundary cycles succeed; illegal requests are rejected pre-emission."""
    receipts = []

    reset = await env.offer(
        BitMapCycleRequest(
            reset=1,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=0,
        )
    )
    _assert_fixed_response(reset, (1, 1, 1), (0, 1, 2), "reset")
    receipts.append(reset)

    consume_three = await env.offer(
        BitMapCycleRequest(
            reset=0,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=3,
        )
    )
    _assert_fixed_response(consume_three, (1, 1, 1), (3, 4, 5), "consume-3")
    receipts.append(consume_three)

    # Delivered slots 0..2 must be allocated (freeBitmap bit 0) next cycle.
    before = env.obligations
    tick_before = env.backend.tick
    with pytest.raises(LegalDomainError):
        await env.offer(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=RESERVED_ONLY_BITMAP,
                allocate_count=0,
            )
        )
    assert env.backend.tick == tick_before
    assert env.obligations == before

    idle_038 = await env.offer(
        BitMapCycleRequest(reset=0, free_bitmap=0x38, allocate_count=0)
    )
    _assert_fixed_response(idle_038, (1, 1, 1), (3, 4, 5), "idle-0x38")
    receipts.append(idle_038)

    # Reserved window slot 3 must remain free in freeBitmap.
    before = env.obligations
    tick_before = env.backend.tick
    with pytest.raises(LegalDomainError):
        await env.offer(
            BitMapCycleRequest(reset=0, free_bitmap=0x30, allocate_count=0)
        )
    assert env.backend.tick == tick_before
    assert env.obligations == before

    consume_two = await env.offer(
        BitMapCycleRequest(reset=0, free_bitmap=0x38, allocate_count=2)
    )
    _assert_fixed_response(consume_two, (1, 0, 0), (5,), "consume-2-to-count-1")
    receipts.append(consume_two)

    idle_020 = await env.offer(
        BitMapCycleRequest(reset=0, free_bitmap=0x20, allocate_count=0)
    )
    _assert_fixed_response(idle_020, (1, 0, 0), (5,), "idle-0x20")
    receipts.append(idle_020)

    # allocateCount=2 exceeds the one-item valid prefix.
    before = env.obligations
    tick_before = env.backend.tick
    with pytest.raises(LegalDomainError):
        await env.offer(
            BitMapCycleRequest(reset=0, free_bitmap=0x20, allocate_count=2)
        )
    assert env.backend.tick == tick_before
    assert env.obligations == before

    consume_last = await env.offer(
        BitMapCycleRequest(reset=0, free_bitmap=0x20, allocate_count=1)
    )
    _assert_fixed_response(consume_last, (0, 0, 0), (), "consume-last-to-empty")
    receipts.append(consume_last)

    assert [receipt.offered_index for receipt in receipts] == [1, 2, 3, 4, 5, 6]
    await _finish_balanced(env, cycles=6, stable_checks=5)


@pytest.mark.scenario("S-IDLE-HOLD")
async def test_api_idle_hold_full_window_and_no_refill_source(env):
    """Hold two idle edges for full-window and no-source states, then consume."""
    total = 0

    reset_full = await env.offer(
        BitMapCycleRequest(
            reset=1,
            free_bitmap=ALL_FREE_BITMAP,
            allocate_count=0,
        )
    )
    _assert_fixed_response(reset_full, (1, 1, 1), (0, 1, 2), "reset-full")
    total += 1
    for index in range(2):
        hold = await env.offer(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=ALL_FREE_BITMAP,
                allocate_count=0,
            )
        )
        _assert_fixed_response(hold, (1, 1, 1), (0, 1, 2), f"full-idle-{index}")
        total += 1

    reset_small = await env.offer(
        BitMapCycleRequest(
            reset=1,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=0,
        )
    )
    _assert_fixed_response(reset_small, (1, 1, 1), (0, 1, 2), "reset-0x3F")
    total += 1

    consume_three = await env.offer(
        BitMapCycleRequest(
            reset=0,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=3,
        )
    )
    _assert_fixed_response(consume_three, (1, 1, 1), (3, 4, 5), "consume-3")
    total += 1

    for index in range(2):
        hold = await env.offer(
            BitMapCycleRequest(reset=0, free_bitmap=0x38, allocate_count=0)
        )
        _assert_fixed_response(hold, (1, 1, 1), (3, 4, 5), f"no-source-idle-{index}")
        total += 1

    consume_one = await env.offer(
        BitMapCycleRequest(reset=0, free_bitmap=0x38, allocate_count=1)
    )
    _assert_fixed_response(consume_one, (1, 1, 0), (4, 5), "post-idle-consume-1")
    total += 1
    await _finish_balanced(env, cycles=total, stable_checks=total - 2)
