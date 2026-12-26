"""Transaction API contract self-checks for BitMapFreeList_2.

These are environment/API self-checks (selftest + envcheck), not DUT
functional scenario credit. They verify:
- strict request field validation (missing/unknown keys rejected, no zero pad);
- legal-domain admission before any pin drive or clock edge;
- explicit request emission / acceptance / response / completion phases;
- minimal legal transactions with fixed independent expected values taken from
  the verification specification (candidate inferred basis).
"""

import pytest

from env import CycleRequest, OfferResponse
from model import IllegalStimulusError
from transactions import FULL_MASK


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_rejects_missing_unknown_and_illegal_before_drive(env):
    # Required request fields have no silent zero defaults.
    with pytest.raises(TypeError):
        env.build_request(allocate_count=0)
    with pytest.raises(TypeError):
        env.build_request(reset=0)
    with pytest.raises(TypeError):
        env.build_request(reset=0, allocate_count=0, bogus=1)
    with pytest.raises(TypeError):
        await env.cycle(allocate_count=0)
    with pytest.raises(TypeError):
        await env.cycle(reset=0)
    with pytest.raises(TypeError):
        await env.cycle(reset=0, allocate_count=0, bogus=1)

    # Mapping form rejects missing and unknown keys instead of padding.
    with pytest.raises(ValueError, match="missing"):
        CycleRequest.from_mapping({"reset": 0, "free_bitmap": FULL_MASK})
    with pytest.raises(ValueError, match="extra"):
        CycleRequest.from_mapping(
            {
                "reset": 0,
                "free_bitmap": FULL_MASK,
                "allocate_count": 0,
                "bogus": 1,
            }
        )
    with pytest.raises(ValueError, match="either free_bitmap or release"):
        env.build_request(
            reset=0, allocate_count=0, free_bitmap=FULL_MASK, release=(0,)
        )

    # Illegal legal-domain requests are rejected at the API boundary before
    # any pin write or clock edge.
    illegal_cases = [
        (
            dict(reset=0, allocate_count=0, free_bitmap=FULL_MASK & ~1),
            "cleared reserved window slot",
        ),
        (
            dict(reset=0, allocate_count=0, release=(0,)),
            "does not hold",
        ),
        (
            dict(reset=1, allocate_count=1, free_bitmap=FULL_MASK),
            "reset cycle cannot confirm",
        ),
        (
            dict(reset=1, allocate_count=0, release=(0,)),
            "release cannot be requested during reset",
        ),
    ]
    for kwargs, pattern in illegal_cases:
        with pytest.raises(IllegalStimulusError, match=pattern):
            env.build_request(**kwargs)

    assert env.phase_counters() == {
        "offered": 0,
        "accepted": 0,
        "completed": 0,
        "cancelled": 0,
        "outstanding": 0,
    }
    assert env.cycles_executed == 0
    assert env.captured_snapshots == 0
    summary = await env.finish(timeout_cycles=1, observe_cycles=0)
    assert summary["outstanding"] == 0
    assert summary["cycles_executed"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_phases_request_response_accept_and_completion(env):
    reset_outcome = await env.reset(hold_cycles=2)
    assert reset_outcome.emitted == reset_outcome.request == CycleRequest(
        reset=0, free_bitmap=FULL_MASK, allocate_count=0
    )
    assert reset_outcome.accepted is True
    assert reset_outcome.accepted_slots == ()
    assert isinstance(reset_outcome.response, OfferResponse)
    assert reset_outcome.response.valid_prefix == (0, 1, 2)
    assert reset_outcome.response.slots == (0, 1, 2)
    assert reset_outcome.response.valid_slots == (0, 1, 2)

    alloc = await env.allocate(1)
    assert alloc.emitted == CycleRequest(
        reset=0, free_bitmap=FULL_MASK, allocate_count=1
    )
    assert alloc.accepted is True
    assert alloc.accepted_slots == (0,)
    assert alloc.response.valid_slots == (0, 1, 2)

    counters = env.phase_counters()
    assert counters == {
        "offered": 4,
        "accepted": 4,
        "completed": 4,
        "cancelled": 0,
        "outstanding": 0,
    }
    summary = await env.finish(timeout_cycles=10, observe_cycles=0)
    assert summary["offered"] == 4
    assert summary["accepted"] == 4
    assert summary["completed"] == 4
    assert summary["cancelled"] == 0
    assert summary["outstanding"] == 0
    assert summary["cycles_executed"] == 4


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_minimal_legal_transactions_fixed_expected(env):
    # Fixed candidate expected values from the verification spec
    # (S-RESET-INIT / S-ALLOC-SINGLE / S-PREFETCH-NEXT), not read from DUT.
    reset_outcome = await env.reset(hold_cycles=2)
    assert reset_outcome.response.valid_slots == (0, 1, 2)
    assert reset_outcome.accepted_slots == ()

    alloc = await env.allocate(1)
    assert alloc.response.valid_slots == (0, 1, 2)
    assert alloc.accepted_slots == (0,)
    assert alloc.step.head_before == 0
    assert alloc.step.head_after == 1
    assert alloc.step.window_count_before == 6
    assert alloc.step.window_count_after == 5
    assert alloc.step.reserved_mask_before == 0x3F
    assert alloc.step.reserved_mask_after == 0x3E
    assert alloc.step.held_mask_before == 0
    assert alloc.step.held_mask_after == 0x1

    released = await env.release_slots([0])
    assert released.response.valid_slots == (1, 2, 3)
    assert released.accepted_slots == ()
    assert released.step.released_slots == (0,)
    assert released.step.refilled_slots == (0,)
    assert released.step.window_count_before == 5
    assert released.step.window_count_after == 6
    assert released.step.reserved_mask_before == 0x3E
    assert released.step.reserved_mask_after == 0x3F
    assert released.step.held_mask_before == 0x1
    assert released.step.held_mask_after == 0

    summary = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert summary["outstanding"] == 0
    assert summary["offered"] == 6
    assert summary["accepted"] == 6
    assert summary["completed"] == 6
    assert summary["cycles_executed"] == 6


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_overconfirm_rejected_before_drive(env):
    await env.reset(hold_cycles=2)
    guard = 0
    while env.model.window_count > 0 and guard < 30:
        await env.allocate(min(3, env.model.window_count))
        guard += 1
    assert env.model.window_count == 0
    assert guard < 30

    before_counters = env.phase_counters()
    before_cycles = env.cycles_executed
    before_captured = env.captured_snapshots
    with pytest.raises(IllegalStimulusError, match="exceeds model window_count=0"):
        await env.cycle(reset=0, allocate_count=1)
    assert env.phase_counters() == before_counters
    assert env.cycles_executed == before_cycles
    assert env.captured_snapshots == before_captured

    summary = await env.finish(timeout_cycles=10, observe_cycles=0)
    assert summary["outstanding"] == 0
