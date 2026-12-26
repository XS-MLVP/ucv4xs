"""Environment infrastructure self-checks for BitMapFreeList_3.

These tests are marked `selftest` and `envcheck`: they validate the sample,
compare, identity, legal-domain and completion machinery with positive and
single-error controls.  They are not DUT functional scenario credit.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch, XCommClockBackend

from checker import (
    BitMapFreeListChecker,
    CheckerError,
    IncompleteBeatError,
    SnapshotStructureError,
)
from env import BitMapFreeListEnv
from env.bundle import ClaimConflictError, DirectionMismatchError
from model import ConservationLedger, IllegalInputError, ModelError
from transactions import BeatSnapshot, MissingFieldError

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _snap(
    *,
    reset: int = 0,
    free: int = 0xFFFF,
    alloc: int = 0,
    can: int = 7,
    slots: tuple[int, int, int] = (0, 1, 2),
    tick: int = 1,
) -> BeatSnapshot:
    return BeatSnapshot(
        reset=reset,
        free_bitmap=free,
        allocate_count=alloc,
        can_allocate=can,
        allocate_slots=slots,
        tick=tick,
    )


def _checker_at_initial() -> BitMapFreeListChecker:
    checker = BitMapFreeListChecker()
    checker.check_reset_asserted(
        _snap(reset=1, free=0xFFFF, alloc=0, can=7, slots=(0, 1, 2))
    )
    return checker


# ---------------------------------------------------------------------------
# Positive legal control through the real env/monitor/checker path
# ---------------------------------------------------------------------------


async def test_env_legal_sequence_positive(env):
    reset_snapshot = await env.reset()
    assert reset_snapshot.output_view() == {
        "can_allocate": 7,
        "valid_offers": [0, 1, 2],
    }
    assert env.held_slots == ()

    alloc1 = await env.allocate(1)
    assert alloc1.pre.output_view() == {
        "can_allocate": 7,
        "valid_offers": [0, 1, 2],
    }
    assert alloc1.post.output_view() == {
        "can_allocate": 7,
        "valid_offers": [1, 2, 3],
    }
    assert alloc1.conservation_effect.held_after == frozenset({0})

    idle = await env.idle()
    assert idle.pre.output_view() == idle.post.output_view()
    assert idle.post.output_view() == {
        "can_allocate": 7,
        "valid_offers": [1, 2, 3],
    }
    assert idle.effect is not None
    assert idle.effect.refill_count == 1

    alloc2 = await env.allocate(1)
    assert alloc2.post.output_view() == {
        "can_allocate": 7,
        "valid_offers": [2, 3, 4],
    }
    assert alloc2.conservation_effect.held_after == frozenset({0, 1})

    released = await env.release([0])
    assert released.conservation_pre is not None
    assert released.conservation_pre.released == (0,)
    assert released.conservation_effect.held_after == frozenset({1})
    assert released.post.output_view() == {
        "can_allocate": 7,
        "valid_offers": [2, 3, 4],
    }

    alloc3 = await env.allocate(1)
    assert alloc3.post.output_view() == {
        "can_allocate": 7,
        "valid_offers": [3, 4, 5],
    }
    assert env.held_slots == (1, 2)

    summary = await env.finish()
    assert summary["beats_checked"] == 5
    assert summary["edges_sent"] == 5
    assert summary["beats_consumed"] == 5
    assert summary["pre_checked"] == 5
    assert summary["pre_passed"] == 5
    assert summary["post_checked"] == 5
    assert summary["post_passed"] == 5
    assert summary["reset_checks"] == 2
    assert summary["reset_passed"] == 2


# ---------------------------------------------------------------------------
# Single-error comparison controls (pre-offer, post-completion, zero-accept)
# ---------------------------------------------------------------------------


def test_checker_pre_offer_mismatch_control():
    checker = _checker_at_initial()
    with pytest.raises(ScoreboardMismatch) as caught:
        checker.consume_beat(
            _snap(free=0xFFFF, alloc=0, can=7, slots=(0, 2, 1), tick=1),
            _snap(free=0xFFFF, alloc=0, can=7, slots=(0, 1, 2), tick=2),
        )
    message = str(caught.value)
    assert "checker.pre mismatch" in message
    assert any("known_offers" in diff.path for diff in caught.value.differences)
    assert checker.pre_scoreboard.status.checked == 1
    assert checker.pre_scoreboard.status.failed == 1
    assert checker.post_scoreboard.status.checked == 0


def test_checker_post_not_completed_control():
    checker = _checker_at_initial()
    with pytest.raises(ScoreboardMismatch) as caught:
        checker.consume_beat(
            _snap(free=0xFFFF, alloc=1, can=7, slots=(0, 1, 2), tick=1),
            _snap(free=0xFFFF, alloc=1, can=7, slots=(0, 1, 2), tick=2),
        )
    assert "checker.post mismatch" in str(caught.value)
    assert checker.pre_scoreboard.status.passed == 1
    assert checker.post_scoreboard.status.failed == 1
    assert checker.beats_checked == 0


def test_checker_zero_accept_spurious_advance_control():
    checker = _checker_at_initial()
    with pytest.raises(ScoreboardMismatch) as caught:
        checker.consume_beat(
            _snap(free=0xFFFF, alloc=0, can=7, slots=(0, 1, 2), tick=1),
            _snap(free=0xFFFF, alloc=0, can=7, slots=(1, 2, 3), tick=2),
        )
    assert "checker.post mismatch" in str(caught.value)
    assert any("known_offers" in diff.path for diff in caught.value.differences)


# ---------------------------------------------------------------------------
# Snapshot structure / missing-field / illegal-domain controls
# ---------------------------------------------------------------------------


def test_checker_structure_and_missing_field_controls():
    checker = _checker_at_initial()
    with pytest.raises(SnapshotStructureError, match="duplicate valid offer"):
        checker.validate_output_structure(
            _snap(can=7, slots=(0, 0, 2)), "probe.duplicate"
        )
    with pytest.raises(SnapshotStructureError, match="not a contiguous prefix"):
        checker.validate_output_structure(
            _snap(can=2, slots=(0, 1, 2)), "probe.non_contiguous"
        )
    incomplete = {
        "reset": 0,
        "free_bitmap": 0xFFFF,
        "allocate_count": 0,
        "allocate_slot_0": 0,
        "allocate_slot_1": 1,
        "can_allocate_0": 1,
        "can_allocate_1": 1,
        "can_allocate_2": 1,
    }
    with pytest.raises(MissingFieldError, match="allocate_slot_2"):
        BeatSnapshot.from_bundle_value(incomplete)


def test_checker_illegal_input_and_forbidden_side_effect_controls():
    ledger = ConservationLedger()
    with pytest.raises(IllegalInputError, match="exceeds valid prefix"):
        ledger.check_pre(_snap(free=0xFFFF, alloc=2, can=1, slots=(0, 1, 2)))
    with pytest.raises(IllegalInputError, match="non-held slots"):
        ledger.check_pre(_snap(free=0xFFFF & ~(1 << 7), alloc=0, can=7, slots=(0, 1, 2)))

    alloc = _snap(free=0xFFFF, alloc=1, can=7, slots=(0, 1, 2))
    pre = ledger.check_pre(alloc)
    ledger.apply_beat(alloc, pre)
    with pytest.raises(
        IllegalInputError, match="allocated on previous beat still has free_bitmap=1"
    ):
        ledger.check_pre(_snap(free=0xFFFF, alloc=0, can=7, slots=(1, 2, 3)))

    hold = _snap(free=0xFFFF & ~1, alloc=0, can=7, slots=(1, 2, 3))
    hold_pre = ledger.check_pre(hold)
    ledger.apply_beat(hold, hold_pre)
    with pytest.raises(
        ModelError, match="released on this beat was offered on the same beat"
    ):
        ledger.check_pre(_snap(free=0xFFFF, alloc=0, can=7, slots=(0, 1, 2)))


def test_checker_uninitialized_and_pending_release_finish_controls():
    checker = BitMapFreeListChecker()
    with pytest.raises(IncompleteBeatError, match="no initialized reset"):
        checker.finish()
    with pytest.raises(CheckerError, match="not initialized"):
        checker.consume_beat(
            _snap(free=0xFFFF, alloc=0, can=7, slots=(0, 1, 2), tick=1),
            _snap(free=0xFFFF, alloc=0, can=7, slots=(0, 1, 2), tick=2),
        )


async def test_env_completion_pending_release_control(env):
    await env.reset()
    await env.allocate(1)
    await env.idle()
    await env.release([0])
    with pytest.raises(IncompleteBeatError, match="not been returned"):
        await env.finish(require_released_returned=True)


# ---------------------------------------------------------------------------
# Ownership/claim and exception-path cleanup controls
# ---------------------------------------------------------------------------


async def test_env_claim_and_snapshot_contract_controls(env):
    expected_ports = {spec.port for spec in env.bundle.specs.values()}
    assert set(env.bundle.claims.claims) == expected_ports
    with pytest.raises(ClaimConflictError, match="claim conflict"):
        env.bundle.claims.claim("io_freeBitmap", "other.driver")
    with pytest.raises(DirectionMismatchError, match="cannot own output port"):
        env.bundle.claims.claim("io_canAllocate_0", "env.driver", role="driver")
    with pytest.raises(Exception):
        env.bundle.driver.drive({"reset": 0})


async def test_env_cleanup_on_exception_control(native_dut):
    backend = XCommClockBackend(native_dut.GetXClock())
    environment = BitMapFreeListEnv(native_dut, backend)
    with pytest.raises(RuntimeError, match="injected body failure"):
        async with environment as active:
            await active.reset()
            raise RuntimeError("injected body failure")
    assert environment._execution is None
    assert environment.driver._claimed is False
    assert backend._owner is None
    backend.close()
