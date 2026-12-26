"""API-layer legal-domain and phase-semantics self-checks for BitMapFreeList_3.

These controls are marked `selftest` only (not DUT functional credit and not
bound to any verification-spec scenario).  They verify the transaction API
rejects invalid requests before emission, distinguishes request emission /
sampling edge / pre-edge response / post-edge response / settlement, and does
not touch raw pins or issue extra Steps.
"""

from __future__ import annotations

import pytest

from checker import CheckerError, IncompleteBeatError
from model import IllegalInputError
from transactions import CycleRequest, TransactionError, coerce_request

pytestmark = pytest.mark.selftest


def test_request_shape_and_width_controls():
    request = CycleRequest(free_bitmap=0xFFFF, allocate_count=0, reset=0)
    assert request.drive_mapping() == {
        "reset": 0,
        "free_bitmap": 0xFFFF,
        "allocate_count": 0,
    }

    # All fields are required; no silent zero-fill or unknown-key ignore.
    with pytest.raises(TypeError):
        CycleRequest(free_bitmap=0xFFFF)
    with pytest.raises(TypeError):
        CycleRequest(free_bitmap=0xFFFF, allocate_count=0, reset=0, extra=1)
    with pytest.raises(TransactionError, match="missing"):
        coerce_request({"free_bitmap": 0xFFFF})
    with pytest.raises(TransactionError, match="missing"):
        coerce_request({"free_bitmap": 0xFFFF, "allocate_count": 0})
    with pytest.raises(TransactionError, match="extra"):
        coerce_request(
            {
                "free_bitmap": 0xFFFF,
                "allocate_count": 0,
                "reset": 0,
                "unknown": 1,
            }
        )
    with pytest.raises(TransactionError):
        coerce_request("not-a-request")

    for bad in (-1, 0x10000):
        with pytest.raises(TransactionError, match="free_bitmap"):
            CycleRequest(free_bitmap=bad, allocate_count=0, reset=0)
    for bad in (-1, 4):
        with pytest.raises(TransactionError, match="allocate_count"):
            CycleRequest(free_bitmap=0xFFFF, allocate_count=bad, reset=0)
    for bad in (-1, 2):
        with pytest.raises(TransactionError, match="reset"):
            CycleRequest(free_bitmap=0xFFFF, allocate_count=0, reset=bad)


async def test_env_api_entry_errors_before_edge(env):
    with pytest.raises(IncompleteBeatError, match="no initialized reset"):
        await env.finish()
    with pytest.raises(CheckerError, match="not initialized"):
        await env.allocate(1)
    with pytest.raises(CheckerError, match="not initialized"):
        await env.step(free_bitmap=0xFFFF, allocate_count=0, reset=0)
    assert env.outstanding == {
        "held": (),
        "pending_releases": (),
        "must_be_zero": (),
        "edges_sent": 0,
        "beats_consumed": 0,
        "beats_checked": 0,
    }

    await env.reset()
    with pytest.raises(TransactionError, match="missing"):
        await env.step(free_bitmap=0xFFFF, allocate_count=0)
    with pytest.raises(TransactionError, match="missing"):
        await env.step(request={"free_bitmap": 0xFFFF, "allocate_count": 0})
    with pytest.raises(TransactionError, match="extra"):
        await env.step(
            request={
                "free_bitmap": 0xFFFF,
                "allocate_count": 0,
                "reset": 0,
                "extra": 1,
            }
        )
    with pytest.raises(TransactionError, match="either request or explicit"):
        await env.step(
            free_bitmap=0xFFFF,
            allocate_count=0,
            reset=0,
            request={"free_bitmap": 0xFFFF, "allocate_count": 0, "reset": 0},
        )

    # Reset-period combinations are rejected before emission.
    with pytest.raises(IllegalInputError, match="reset beat must use allocate_count=0"):
        await env.step(free_bitmap=0xFFFF, allocate_count=1, reset=1)
    with pytest.raises(
        IllegalInputError, match="reset beat must use legal initial free_bitmap"
    ):
        await env.step(free_bitmap=0xFFFE, allocate_count=0, reset=1)

    # State-dependent legal freeBitmap is rejected before emission.
    with pytest.raises(IllegalInputError, match="non-held slots"):
        await env.step(free_bitmap=0x0000, allocate_count=0, reset=0)
    assert env.outstanding["edges_sent"] == 0
    assert env.outstanding["beats_consumed"] == 0

    # The minimal legal no-op beat is accepted and counted once.
    idle = await env.step(free_bitmap=0xFFFF, allocate_count=0, reset=0)
    assert idle.sampled_input == {
        "reset": 0,
        "free_bitmap": 0xFFFF,
        "allocate_count": 0,
    }
    assert idle.consumed_slots == ()
    assert idle.released_slots == ()
    assert idle.response_before_edge == {
        "can_allocate": 7,
        "valid_offers": [0, 1, 2],
    }
    assert idle.response_after_edge == idle.response_before_edge
    assert env.outstanding["edges_sent"] == 1


async def test_env_state_dependent_domain_and_release_controls(env):
    await env.reset()
    with pytest.raises(IllegalInputError, match="0..3"):
        await env.allocate(4)
    with pytest.raises(
        IllegalInputError, match="cannot release slots not currently held"
    ):
        await env.release([0])
    with pytest.raises(IllegalInputError, match="outside legal range"):
        await env.release([16])
    with pytest.raises(IllegalInputError, match="outside legal range"):
        await env.release([-1])
    with pytest.raises(IllegalInputError, match="duplicate release slots"):
        await env.release([0, 0])
    assert env.outstanding["edges_sent"] == 0

    # Five legal full-bandwidth allocations leave a valid prefix of one.
    for _ in range(5):
        await env.allocate(3)
    assert env.outstanding["edges_sent"] == 5
    last = env.last_result
    assert last is not None
    assert last.response_after_edge["can_allocate"] == 1
    assert len(last.response_after_edge["valid_offers"]) == 1

    with pytest.raises(IllegalInputError, match="exceeds current valid prefix 1"):
        await env.allocate(2)
    assert env.outstanding["edges_sent"] == 5

    final = await env.allocate(1)
    assert final.response_after_edge == {
        "can_allocate": 0,
        "valid_offers": [],
    }
    with pytest.raises(IllegalInputError, match="exceeds current valid prefix 0"):
        await env.allocate(1)
    assert env.outstanding["edges_sent"] == 6
    with pytest.raises(IncompleteBeatError, match="held slots remain unsettled"):
        await env.finish(require_no_held=True)


async def test_env_phase_views_outstanding_and_finish_controls(env):
    released = await env.reset()
    assert released.output_view() == {
        "can_allocate": 7,
        "valid_offers": [0, 1, 2],
    }
    assert env.outstanding["held"] == ()
    assert env.outstanding["pending_releases"] == ()

    alloc = await env.allocate(1)
    assert alloc.sampled_input == {
        "reset": 0,
        "free_bitmap": 0xFFFF,
        "allocate_count": 1,
    }
    assert alloc.response_before_edge == {
        "can_allocate": 7,
        "valid_offers": [0, 1, 2],
    }
    assert alloc.response_after_edge == {
        "can_allocate": 7,
        "valid_offers": [1, 2, 3],
    }
    assert alloc.consumed_slots == (0,)
    assert alloc.released_slots == ()
    assert env.outstanding["held"] == (0,)

    # The newly allocated slot must be 0 on the next beat; non-held bits stay 1.
    with pytest.raises(
        IllegalInputError, match="allocated on previous beat still has free_bitmap=1"
    ):
        await env.step(free_bitmap=0xFFFF, allocate_count=0, reset=0)
    with pytest.raises(IllegalInputError, match="non-held slots"):
        await env.step(free_bitmap=0xFFFC, allocate_count=0, reset=0)
    assert env.outstanding["edges_sent"] == 1

    # Next beat must keep the allocated slot at 0; only then may it be released.
    idle = await env.idle()
    assert idle.sampled_input["free_bitmap"] == 0xFFFE
    assert idle.response_after_edge == {
        "can_allocate": 7,
        "valid_offers": [1, 2, 3],
    }
    assert env.outstanding["edges_sent"] == 2

    release = await env.release([0])
    assert release.sampled_input == {
        "reset": 0,
        "free_bitmap": 0xFFFF,
        "allocate_count": 0,
    }
    assert release.consumed_slots == ()
    assert release.released_slots == (0,)
    assert release.response_before_edge == {
        "can_allocate": 7,
        "valid_offers": [1, 2, 3],
    }
    assert release.response_after_edge == release.response_before_edge
    assert env.outstanding["held"] == ()
    assert env.outstanding["pending_releases"] == (0,)

    with pytest.raises(IncompleteBeatError, match="not been returned"):
        await env.finish(require_released_returned=True)
    assert env.outstanding["edges_sent"] == 3

    summary = await env.finish()
    assert summary["edges_sent"] == 3
    assert summary["beats_consumed"] == 3
    assert summary["outstanding"]["pending_releases"] == (0,)
    assert summary["outstanding"]["edges_sent"] == 3
