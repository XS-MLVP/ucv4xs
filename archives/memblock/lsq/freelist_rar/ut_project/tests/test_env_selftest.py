"""Environment fixture self-checks for BitMapFreeList.

These nodes validate the interaction/comparison chain (bundle contract, single
Execution, unique drivers, same-edge monitor snapshot, checker positive/negative
controls and completion obligations).  They are marked ``selftest`` and
``envcheck`` so they do not count as DUT functional coverage or functional PASS.
"""

import pytest
from toffee import Execution, ScoreboardMismatch, XCommClockBackend

from checker import BitMapFreeListChecker, CheckerError
from env import (
    BitMapFreeListBundle,
    CallerDriver,
    OwnershipConflictError,
    OwnershipLedger,
    PortContractError,
)
from transactions import CandidateSnapshot, CycleObservation, CycleRequest


def _observation(
    *,
    slots=(0, 1, 2),
    can=(True, True, True),
    allocate_count=0,
    free_bitmap=0x3F,
    reset=False,
    tick=2,
    phase="XPhase.RISING_STABLE",
):
    return CycleObservation(
        tick=tick,
        phase=phase,
        reset=reset,
        request=CycleRequest(free_bitmap=free_bitmap, allocate_count=allocate_count),
        outputs=CandidateSnapshot(
            allocate_slots=slots,
            can_allocate=can,
            tick=tick,
            phase=phase,
        ),
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_positive_chain(env):
    """Real DUT: reset -> allocate -> next cycle checked and settled."""

    initial = CandidateSnapshot(
        allocate_slots=(0, 1, 2),
        can_allocate=(True, True, True),
    )
    assert_obs, release_obs = await env.reset(expected=initial)
    assert assert_obs.reset is True
    assert release_obs.reset is False
    assert assert_obs.tick < release_obs.tick
    assert "RISING_STABLE" in assert_obs.phase
    assert release_obs.outputs.comparison_key() == initial.comparison_key()

    # Request allocateCount=1; pre-edge snapshot is still the initial window.
    alloc_obs = await env.step(CycleRequest(0x3F, 1), expected=initial)
    assert alloc_obs.request.allocate_count == 1
    assert alloc_obs.request.free_bitmap == 0x3F

    # Next edge observes the advanced window head (1,2,3).
    next_expected = CandidateSnapshot(
        allocate_slots=(1, 2, 3),
        can_allocate=(True, True, True),
    )
    next_obs = await env.step(CycleRequest(0x3E, 0), expected=next_expected)
    assert next_obs.outputs.allocate_slots == (1, 2, 3)

    status = env.finish()
    assert status["requests_accepted"] == 4
    assert status["cycles_checked"] == 4
    assert status["snapshots_compared"] == 4
    assert status["last_phase"] == "XPhase.RISING_STABLE"


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_wrong_expected_rejected_at_checkpoint(env):
    """Real DUT: a single wrong expected slot is rejected by the checker."""

    initial = CandidateSnapshot(
        allocate_slots=(0, 1, 2),
        can_allocate=(True, True, True),
    )
    await env.reset(expected=initial)
    wrong_expected = CandidateSnapshot(
        allocate_slots=(9, 1, 2),
        can_allocate=(True, True, True),
    )
    with pytest.raises(ScoreboardMismatch) as excinfo:
        await env.step(CycleRequest(0x3F, 1), expected=wrong_expected)
    message = str(excinfo.value)
    assert "expected 9, actual 0" in message


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_rejects_unchecked_accepted_cycle(env):
    """Real DUT: an accepted observation without comparison cannot finish clean."""

    await env.reset()
    await env.step(CycleRequest(0x3F, 0))
    with pytest.raises(CheckerError, match="unchecked accepted cycles"):
        env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_wrong_slot_expected():
    """Direct checker negative control: wrong slot identity is rejected."""

    checker = BitMapFreeListChecker("negative-slot")
    expected = CandidateSnapshot(
        allocate_slots=(1, 2, 3),
        can_allocate=(True, True, True),
    )
    actual = CandidateSnapshot(
        allocate_slots=(9, 2, 3),
        can_allocate=(True, True, True),
    )
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.check_outputs(expected, actual)
    assert "expected 1, actual 9" in str(excinfo.value)
    with pytest.raises(CheckerError, match="failed comparison"):
        checker.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_masks_dont_care_slot():
    """Contract: allocateSlot_r is ignored when canAllocate_r=0."""

    checker = BitMapFreeListChecker("dont-care")
    expected = CandidateSnapshot(
        allocate_slots=(5, 0, 0),
        can_allocate=(True, False, False),
    )
    actual = CandidateSnapshot(
        allocate_slots=(5, 99, 77),
        can_allocate=(True, False, False),
    )
    checker.check_outputs(expected, actual)
    status = checker.finish()
    assert status["snapshots_compared"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_overallocated_request():
    """Legal-domain negative control: allocateCount beyond prefix is rejected."""

    checker = BitMapFreeListChecker("over-alloc")
    expected = CandidateSnapshot(
        allocate_slots=(5, 0, 0),
        can_allocate=(True, False, False),
    )
    observation = _observation(
        slots=(5, 0, 0),
        can=(True, False, False),
        allocate_count=2,
    )
    checker.note_accepted(observation)
    with pytest.raises(CheckerError, match="illegal allocate_count=2"):
        checker.check_cycle(expected, observation)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_noncontiguous_can_allocate():
    """Contract negative control: non-contiguous canAllocate prefix is rejected."""

    checker = BitMapFreeListChecker("noncontiguous")
    expected = CandidateSnapshot(
        allocate_slots=(0, 1, 2),
        can_allocate=(True, True, True),
    )
    actual = CandidateSnapshot(
        allocate_slots=(0, 1, 2),
        can_allocate=(True, False, True),
    )
    with pytest.raises(CheckerError, match="contiguous prefix"):
        checker.check_outputs(expected, actual)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_finish_rejects_zero_comparison():
    """Completion negative control: an empty run cannot report success."""

    checker = BitMapFreeListChecker("empty-run")
    with pytest.raises(CheckerError, match="no snapshot was compared"):
        checker.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_contract_rejects_missing_port_and_claim_conflict():
    """Bundle/ownership negative controls fail at the boundary."""

    class _FakeSignal:
        def IsOutIO(self):
            return False

        def IsInIO(self):
            return True

        def W(self):
            return 0

    class _FakePort:
        def GetKeys(self):
            return ("clock",)

    class _FakeDut:
        clock = _FakeSignal()

        def GetXPort(self):
            return _FakePort()

    with pytest.raises(PortContractError, match="missing actual DUT ports"):
        BitMapFreeListBundle.bind(_FakeDut())

    ledger = OwnershipLedger()
    ledger.claim("io_freeBitmap", owner="caller", role="caller_driver")
    with pytest.raises(OwnershipConflictError, match="claim conflict"):
        ledger.claim("io_freeBitmap", owner="other", role="caller_driver")
    with pytest.raises(OwnershipConflictError, match="conflicts with declared owner"):
        ledger.claim("io_allocateSlot_0", owner="monitor", role="caller_driver")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_encoding_rejects_out_of_range():
    """Transaction boundary rejects 2-bit count and 96-bit bitmap overflow."""

    with pytest.raises(ValueError, match="allocate_count"):
        CycleRequest(0x3F, 4)
    with pytest.raises(ValueError, match="free_bitmap"):
        CycleRequest(1 << 96, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_duplicate_driver_claim_rejected(native_dut):
    """Toffee reactor rejects two drivers claiming the same input signals."""

    native_dut.InitClock("clock")
    bundle = BitMapFreeListBundle.bind(native_dut)
    first = CallerDriver(native_dut.clock, bundle.request_inputs, name="caller_a")
    second = CallerDriver(native_dut.clock, bundle.request_inputs, name="caller_b")
    backend = XCommClockBackend(native_dut.GetXClock())
    execution = Execution(backend, drivers=[first, second])
    with pytest.raises(RuntimeError, match="already have a driver"):
        async with execution:
            pass
