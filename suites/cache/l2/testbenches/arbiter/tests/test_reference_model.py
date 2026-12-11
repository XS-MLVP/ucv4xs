"""Stage 11 fixed answers from docs/spec/verification/arbiter.md.

The bit patterns describe the inferred two-state arbiter leaf. Transfer UIDs
refer to authored producer occurrences in the specified harness schedules.
"""

from dataclasses import dataclass, replace

import pytest

from suites.cache.l2.testbenches.arbiter.model import predict_leaf
from suites.cache.l2.testbenches.arbiter.transactions import InputFrame, Payload, SampleKind, Transfer


pytestmark = pytest.mark.selftest

Z = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
A = (0x401, 0xA51, 1, 2, 3, 0, 0, (1 << 255) | 0x25, 0x80000003, 0xB)
B = (0x712, 0xA51, 2, 1, 0, 1, 0x80000001, (1 << 254) | 0x5A, 0x40000004, 0x4)
C = (0x102, 0x053, 3, 3, 2, 0, 0x00000010, (1 << 192) | 0xC3, 0x80000007, 0x8)
BITS = (A,) + (Z,) * 14 + (B,)
CHANGED = (A,) + (Z,) * 14 + (C,)


@dataclass(frozen=True)
class PinAnswer:
    winner: int | None
    out_valid: int
    ready_mask: int
    out_payload: Payload
    ingress_accepts: tuple[int, ...]
    egress_accept: bool


@dataclass(frozen=True)
class Probe:
    frame: InputFrame
    answer: PinAnswer


EMPTY_LOW = Probe(InputFrame(0x0000, 0, BITS), PinAnswer(None, 0, 0x0000, B, (), False))
EMPTY_HIGH = Probe(InputFrame(0x0000, 1, BITS), PinAnswer(None, 0, 0xffff, B, (), False))
EMPTY_CHANGED = Probe(InputFrame(0x0000, 1, CHANGED), PinAnswer(None, 0, 0xffff, C, (), False))
SOLO15_LOW = Probe(InputFrame(0x8000, 0, BITS), PinAnswer(15, 1, 0x0000, B, (), False))
SOLO15_HIGH = Probe(InputFrame(0x8000, 1, BITS), PinAnswer(15, 1, 0xffff, B, (15,), True))
CONTEND_LOW = Probe(InputFrame(0x8001, 0, BITS), PinAnswer(0, 1, 0x0000, A, (), False))
CONTEND_HIGH = Probe(InputFrame(0x8001, 1, BITS), PinAnswer(0, 1, 0x0001, A, (0,), True))
SOLO0_LOW = Probe(InputFrame(0x0001, 0, BITS), PinAnswer(0, 1, 0x0000, A, (), False))
SOLO0_HIGH = Probe(InputFrame(0x0001, 1, BITS), PinAnswer(0, 1, 0x0001, A, (0,), True))


def compare_pins(candidate, answer, *, at):
    # Decode the literal ready mask only. No selection or handshake formula.
    ready_lanes = tuple(lane for lane in range(16) if answer.ready_mask & (1 << lane))
    assert candidate.winner == answer.winner, f"{at} winner"
    assert candidate.out_valid == answer.out_valid, f"{at} out_valid"
    assert candidate.ready_lanes == ready_lanes, f"{at} ready_lanes"
    assert candidate.out_payload == answer.out_payload, f"{at} out_payload"
    assert candidate.ingress_accepts == answer.ingress_accepts, f"{at} ingress_accepts"
    assert candidate.egress_accept is answer.egress_accept, f"{at} egress_accept"


@dataclass(frozen=True)
class HistoryStep:
    probe: Probe
    offers: tuple[Transfer, ...] = ()
    transfers: tuple[Transfer, ...] = ()

    def producer_map(self):
        return {offer.lane: offer.uid for offer in self.offers}


OLD15 = Transfer(15, "old15", B)
NEW0 = Transfer(0, "new0", A)
OLD0 = Transfer(0, "old0", A)
NEW15 = Transfer(15, "new15", B)
FIRST = Transfer(0, "first", A)
SECOND = Transfer(0, "second", A)

PREEMPT = (
    HistoryStep(SOLO15_LOW, (OLD15,)),
    HistoryStep(CONTEND_LOW, (NEW0, OLD15)),
    HistoryStep(CONTEND_HIGH, (NEW0, OLD15), (NEW0,)),
    HistoryStep(SOLO15_HIGH, (OLD15,), (OLD15,)),
    HistoryStep(EMPTY_CHANGED),
    HistoryStep(EMPTY_HIGH),
)
REVERSE = (
    HistoryStep(SOLO0_LOW, (OLD0,)),
    HistoryStep(CONTEND_LOW, (OLD0, NEW15)),
    HistoryStep(CONTEND_HIGH, (OLD0, NEW15), (OLD0,)),
    HistoryStep(SOLO15_HIGH, (NEW15,), (NEW15,)),
    HistoryStep(EMPTY_CHANGED),
    HistoryStep(EMPTY_HIGH),
)
REOFFER = (
    HistoryStep(SOLO0_HIGH, (FIRST,), (FIRST,)),
    HistoryStep(SOLO0_HIGH, (SECOND,), (SECOND,)),
    HistoryStep(EMPTY_HIGH),
    HistoryStep(EMPTY_HIGH),
)


def compare_transfers(candidate, expected, *, at):
    assert candidate == expected, f"{at} transfers"


def commit_step(model, sequence, row):
    plan = model.prepare(row.probe.frame, kind=SampleKind.HISTORY, offers=row.producer_map())
    assert plan.sequence == sequence
    assert plan.frame == row.probe.frame
    assert plan.kind is SampleKind.HISTORY
    compare_pins(plan.leaf, row.probe.answer, at=f"step {sequence}")
    assert plan.offers == row.offers
    compare_transfers(plan.transfers, row.transfers, at=f"step {sequence}")
    model.commit(plan)


@pytest.mark.modelcheck
@pytest.mark.parametrize("arbiter_reference_model", [9], indirect=True)
@pytest.mark.parametrize("kind", [SampleKind.SNAPSHOT, SampleKind.MASK_SWEEP], ids=["snapshot", "mask-sweep"])
def test_literal_probes(arbiter_reference_model, kind):
    # Repetition tests rotation. An idle following lane 0 tests raw retention.
    rows = (EMPTY_LOW, SOLO15_LOW, SOLO15_HIGH, CONTEND_LOW, CONTEND_HIGH,
            CONTEND_HIGH, EMPTY_HIGH, EMPTY_CHANGED, EMPTY_HIGH)
    for sequence, row in enumerate(rows):
        compare_pins(predict_leaf(row.frame), row.answer, at=f"pure probe {sequence}")
        plan = arbiter_reference_model.prepare(row.frame, kind=kind)
        assert plan.sequence == sequence
        assert plan.frame == row.frame
        assert plan.kind is kind
        compare_pins(plan.leaf, row.answer, at=f"planned probe {sequence}")
        assert plan.offers == plan.transfers == ()
        arbiter_reference_model.commit(plan)
    assert arbiter_reference_model.issued_uids == frozenset()
    arbiter_reference_model.finish()
    assert arbiter_reference_model.finished


@pytest.mark.modelcheck
@pytest.mark.parametrize("arbiter_reference_model", [6], indirect=True)
@pytest.mark.parametrize("rows, issued", [
    pytest.param(PREEMPT, {"old15", "new0"}, id="15-then-0"),
    pytest.param(REVERSE, {"old0", "new15"}, id="0-then-15"),
])
def test_literal_arrival_history(arbiter_reference_model, rows, issued):
    for sequence, row in enumerate(rows):
        commit_step(arbiter_reference_model, sequence, row)
        if sequence == 1:
            with pytest.raises(AssertionError, match=r"^CK-API incomplete UID ledger at finish$"):
                arbiter_reference_model.finish()
        if sequence == 4:
            with pytest.raises(AssertionError, match=r"^CK-API two checked ready-high idle tail samples required$"):
                arbiter_reference_model.finish()
    assert arbiter_reference_model.issued_uids == issued
    arbiter_reference_model.finish()
    assert arbiter_reference_model.finished
    compare_pins(predict_leaf(EMPTY_CHANGED.frame), EMPTY_CHANGED.answer, at="pure post-drain control")


@pytest.mark.modelcheck
@pytest.mark.parametrize("arbiter_reference_model, has_extra_slot", [
    pytest.param(4, False, id="budget-4"),
    pytest.param(5, True, id="budget-5"),
    pytest.param(4, False, id="budget-4-repeat"),
], indirect=["arbiter_reference_model"])
def test_fixture_isolation_and_reoffer(arbiter_reference_model, has_extra_slot):
    # Separate pytest cases reuse the same UIDs and the same lane/DAT.
    # Distinct budgets yield different admission after an identical checked prefix.
    assert not arbiter_reference_model.finished
    assert arbiter_reference_model.issued_uids == frozenset()
    with pytest.raises(AssertionError, match=r"^CK-API no checked samples$"):
        arbiter_reference_model.finish()
    commit_step(arbiter_reference_model, 0, REOFFER[0])
    with pytest.raises(AssertionError, match=r"^CK-API previously issued UID 'first' reused$"):
        arbiter_reference_model.prepare(SOLO0_HIGH.frame, kind=SampleKind.HISTORY, offers={0: "first"})
    assert arbiter_reference_model.issued_uids == {"first"}
    for sequence, row in enumerate(REOFFER[1:], start=1):
        commit_step(arbiter_reference_model, sequence, row)
    idle = EMPTY_HIGH.frame
    if not has_extra_slot:
        with pytest.raises(AssertionError, match=r"^CK-API sample budget exhausted or checker finished$"):
            arbiter_reference_model.prepare(idle, kind=SampleKind.HISTORY, offers={})
    else:
        extra = arbiter_reference_model.prepare(idle, kind=SampleKind.HISTORY, offers={})
        assert extra.sequence == 4
        compare_pins(extra.leaf, EMPTY_HIGH.answer, at="unused fifth slot")
        assert extra.offers == extra.transfers == ()
    assert arbiter_reference_model.issued_uids == {"first", "second"}
    arbiter_reference_model.finish()
    assert arbiter_reference_model.finished


@pytest.mark.modelcheck
@pytest.mark.parametrize("arbiter_reference_model", [6], indirect=True)
def test_withdrawal_is_rejected_before_commit(arbiter_reference_model):
    commit_step(arbiter_reference_model, 0, PREEMPT[0])
    with pytest.raises(AssertionError, match=r"^CK-API pending offer withdrawn on lane 15$"):
        arbiter_reference_model.prepare(EMPTY_LOW.frame, kind=SampleKind.HISTORY, offers={})
    assert arbiter_reference_model.issued_uids == {"old15"}
    for sequence, row in enumerate(PREEMPT[1:], start=1):
        commit_step(arbiter_reference_model, sequence, row)
    arbiter_reference_model.finish()
    assert arbiter_reference_model.finished


@dataclass(frozen=True)
class WrongPins:
    """Frozen candidate from a representative wrong rule on a particular row."""

    winner: int | None
    out_valid: int
    ready_lanes: tuple[int, ...]
    out_payload: Payload
    ingress_accepts: tuple[int, ...]
    egress_accept: bool


# Construct candidate predictions from fixed rows, outside the checked assertion.
# Each pair has a preceding authored control and a target with the specific fault.
@pytest.mark.modelcheck
@pytest.mark.parametrize("control, target, wrong, first_field", [
    pytest.param(EMPTY_HIGH, EMPTY_CHANGED, {"out_payload": Z}, "out_payload", id="zero-idle"),
    pytest.param(EMPTY_HIGH, EMPTY_CHANGED, {"out_payload": B}, "out_payload", id="stale-lane15"),
    pytest.param(CONTEND_HIGH, EMPTY_HIGH, {"out_payload": A}, "out_payload", id="old-winner-idle"),
    pytest.param(SOLO15_HIGH, CONTEND_HIGH, {"winner": 15, "out_payload": B, "ingress_accepts": (15,)},
                 "winner", id="highest-index"),
    pytest.param(CONTEND_HIGH, CONTEND_HIGH, {"winner": 15}, "winner", id="rotating-grant"),
    pytest.param(CONTEND_HIGH, SOLO15_HIGH, {"ready_lanes": (15,)}, "ready_lanes", id="one-hot-ready"),
    pytest.param(SOLO15_HIGH, EMPTY_HIGH, {"ready_lanes": ()}, "ready_lanes", id="own-valid-ready"),
    pytest.param(SOLO15_HIGH, CONTEND_HIGH, {"ready_lanes": ()}, "ready_lanes", id="prefix-off-by-one"),
    pytest.param(CONTEND_HIGH, CONTEND_LOW, {"out_valid": 0, "out_payload": Z},
                 "out_valid", id="ready-gated-valid"),
    pytest.param(CONTEND_HIGH, CONTEND_LOW, {"out_payload": Z}, "out_payload", id="ready-gated-raw"),
    pytest.param(CONTEND_HIGH, CONTEND_LOW, {"ingress_accepts": (0,), "egress_accept": True},
                 "ingress_accepts", id="stall-is-an-accept"),
    pytest.param(CONTEND_HIGH, CONTEND_LOW, {"egress_accept": True}, "egress_accept", id="egress-only-accept"),
    pytest.param(SOLO15_HIGH, EMPTY_HIGH, {"egress_accept": True}, "egress_accept", id="ready-only-accept"),
    pytest.param(PREEMPT[0].probe, PREEMPT[1].probe, {"winner": 15, "out_payload": B},
                 "winner", id="locked-stall"),
    pytest.param(REVERSE[0].probe, REVERSE[1].probe, {"winner": 15, "out_payload": B},
                 "winner", id="newest-arrival"),
])
def test_wrong_pin_answer_is_rejected(control, target, wrong, first_field):
    compare_pins(predict_leaf(control.frame), control.answer, at="control")
    compare_pins(predict_leaf(target.frame), target.answer, at="target")
    fixed = target.answer
    ready_lanes = tuple(lane for lane in range(16) if fixed.ready_mask & (1 << lane))
    candidate = replace(WrongPins(fixed.winner, fixed.out_valid, ready_lanes, fixed.out_payload,
                                  fixed.ingress_accepts, fixed.egress_accept), **wrong)
    with pytest.raises(AssertionError) as caught:
        compare_pins(candidate, fixed, at="target")
    assert str(caught.value).splitlines()[0] == f"target {first_field}"
    print(f"Rejected wrong prediction at target {first_field}")


@pytest.mark.modelcheck
@pytest.mark.parametrize("rows, step, wrong", [
    pytest.param(PREEMPT, 0, (OLD15,), id="completion-by-visibility"),
    pytest.param(PREEMPT, 3, (), id="dedupe-by-txnID"),
    pytest.param(REOFFER, 1, (), id="dedupe-by-lane"),
    pytest.param(REOFFER, 1, (FIRST,), id="right-count-wrong-uid"),
])
def test_wrong_transfer_answer_is_rejected(rows, step, wrong):
    candidate = tuple(row.transfers if index != step else wrong for index, row in enumerate(rows))
    with pytest.raises(AssertionError) as caught:
        for index, row in enumerate(rows):
            compare_transfers(candidate[index], row.transfers, at=f"step {index}")
    assert str(caught.value).splitlines()[0] == f"step {step} transfers"
    print(f"Rejected wrong prediction at step {step} transfers")


@pytest.mark.parametrize("step, injected_log", [
    pytest.param(2, (), id="missing"),
    pytest.param(2, (Transfer(0, "wrong", A),), id="wrong-uid"),
    pytest.param(2, (NEW0, NEW0), id="duplicate"),
    pytest.param(1, (NEW0,), id="spurious-at-stall"),
])
def test_injected_consumer_log(step, injected_log):
    """Run the checker on authored observation records with one altered log."""
    from suites.cache.l2.testbenches.arbiter.checker import ArbiterChecker
    from suites.cache.l2.testbenches.arbiter.coverage import SettledObservation

    checker = ArbiterChecker(sample_budget=6)
    for sequence, row in enumerate(PREEMPT):
        frame, pins = row.probe.frame, row.probe.answer
        record = SettledObservation(sequence, 0, True, frame.valid_mask, frame.ready,
                                    frame.lane_payloads, pins.ready_mask, pins.out_valid,
                                    pins.out_payload)
        prepared = checker.prepare(frame, kind=SampleKind.HISTORY, offers=row.producer_map())
        if sequence == step:
            with pytest.raises((Exception, pytest.fail.Exception)) as caught:
                checker.check_prepared(prepared, record, consumer_events=injected_log)
            error = caught.value
            assert type(error).__name__ == "ScoreboardMismatch"
            assert f"CK-API sample {step} consumer accounts for each physical transfer" in str(error)
            assert error.expected == row.transfers
            assert error.actual == injected_log
            print(error)
        # The same prepared sample and pin readback must pass with the fixed log.
        receipt = checker.check_prepared(prepared, record, consumer_events=row.transfers)
        assert receipt.accepted_uid == (row.transfers[0].uid if row.transfers else None)
    checker.finish()
    assert checker.finished
