"""Frozen reference plans for public-292ba8ef6 / DefaultConfig TXSNP.

The plans cover width-checked, two-state leaf port probes. Each ordinal
requires one observation after combinational settling and before the next
drive, including when valid or ready is low. The ordinal identifies a
submission. The request carries the current transaction ID, forwarding node
ID, and forwarding transaction ID as separate roles.

See docs/spec/design/txsnp.md and docs/spec/verification/txsnp.md for the
source and evidence grades. The schedule and permission predicate come from
the input-side plan. The literal payload expectations characterize the
inferred leaf connections in inputs/rtl/TXSNP.sv L27-36. Address answers are
45-bit encoded integers. Their low three zero bits describe the leaf encoding.
Byte or line units, physical address width, and consumer alignment are OPEN.

Formal opcode and field-validity comparisons require the applicable original
CHI E.b A.4 / Table A-10 clauses and fixed XSCache producer and consumer
sources. The startup inputs contain no such independent contract. Parent
acceptance, hold/reissue, mask routing and link credit remain OPEN pending
versioned parent wiring, interface rules and integration evidence.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace

from suites.cache.llc.testbenches.txsnp.transactions import TXSNPOutput, TXSNPPortProbe, TXSNPRequest


@dataclass(frozen=True, slots=True)
class TXSNPPlannedSample:
    """One expected stable sample identified before any input is driven."""

    ordinal: int
    probe: TXSNPPortProbe
    expected: TXSNPOutput

    def __post_init__(self):
        if type(self.ordinal) is not int or self.ordinal < 1:
            raise ValueError("TXSNP planned ordinal must be a positive integer")
        if not isinstance(self.probe, TXSNPPortProbe):
            raise TypeError("TXSNP planned sample requires a TXSNPPortProbe")
        if not isinstance(self.expected, TXSNPOutput):
            raise TypeError("TXSNP planned sample requires a complete TXSNPOutput")

    @property
    def request(self) -> TXSNPRequest:
        return self.probe.request

    @property
    def expected_permission(self) -> bool:
        """Predict the leaf permission for this phase from the planned inputs."""
        return bool(self.request.task_valid and self.request.snoop_ready)


@dataclass(frozen=True, slots=True)
class TXSNPPlan:
    """An immutable, ordered set of submissions and their sample obligations.

    Drive each probe with its fixed expected output. Compare sample identity
    to the planned ordinal and pass expected_count to the existing checker
    at finish. The checker owns observed comparisons and completion counts.
    """

    samples: tuple[TXSNPPlannedSample, ...]

    def __post_init__(self):
        samples = tuple(self.samples)
        for ordinal, sample in enumerate(samples, start=1):
            if not isinstance(sample, TXSNPPlannedSample):
                raise TypeError("TXSNP plan requires TXSNPPlannedSample entries")
            if sample.ordinal != ordinal:
                raise ValueError(
                    f"TXSNP plan expected ordinal {ordinal}, got {sample.ordinal}"
                )
        object.__setattr__(self, "samples", samples)

    @classmethod
    def freeze(
        cls, vectors: Iterable[tuple[TXSNPPortProbe, TXSNPOutput]],
    ) -> "TXSNPPlan":
        """Freeze vectors and answers in submission order, including repeats."""
        return cls(tuple(
            TXSNPPlannedSample(ordinal, probe, expected)
            for ordinal, (probe, expected) in enumerate(vectors, start=1)
        ))

    @property
    def expected_count(self) -> int:
        return len(self.samples)

    @property
    def permission_ordinals(self) -> tuple[int, ...]:
        """Identify planned leaf permission samples by their submission ordinals."""
        return tuple(sample.ordinal for sample in self.samples if sample.expected_permission)


def _reference_plan() -> TXSNPPlan:
    """Hand-paired answers and single-component changes for later self-checks."""
    blocked = TXSNPRequest(
        task_valid=1, set_index=3, bank=2, tag=1, target_mask=1,
        txn_id=0x135, fwd_nid=0x2A6, fwd_txn_id=0xC59, chi_opcode=0x12,
        ret_to_src=0, do_not_go_to_sd=1, snoop_ready=0,
    )
    blocked_answer = TXSNPOutput(
        task_ready=0, snoop_valid=1, txn_id=0x135, fwd_nid=0x2A6,
        fwd_txn_id=0xC59, opcode=0x12, address=0x40070,
        do_not_go_to_sd=1, ret_to_src=0, target_mask=1,
    )
    ready = replace(blocked, snoop_ready=1)
    ready_answer = replace(blocked_answer, task_ready=1)

    zero = TXSNPRequest(
        task_valid=0, set_index=0, bank=0, tag=0, target_mask=0,
        txn_id=0, fwd_nid=0, fwd_txn_id=0, chi_opcode=0,
        ret_to_src=0, do_not_go_to_sd=0, snoop_ready=0,
    )
    zero_answer = TXSNPOutput(
        task_ready=0, snoop_valid=0, txn_id=0, fwd_nid=0, fwd_txn_id=0,
        opcode=0, address=0, do_not_go_to_sd=0, ret_to_src=0, target_mask=0,
    )
    maximum = TXSNPRequest(
        task_valid=0, set_index=0x1FFF, bank=3, tag=0x7FF_FFFF, target_mask=1,
        txn_id=0xFFF, fwd_nid=0x7FF, fwd_txn_id=0xFFF, chi_opcode=0x7F,
        ret_to_src=1, do_not_go_to_sd=1, snoop_ready=0,
    )
    maximum_answer = TXSNPOutput(
        task_ready=0, snoop_valid=0, txn_id=0xFFF, fwd_nid=0x7FF, fwd_txn_id=0xFFF,
        opcode=0x1F, address=0x1FFF_FFFF_FFF8, do_not_go_to_sd=1,
        ret_to_src=1, target_mask=1,
    )
    opcode_15 = replace(blocked_answer, opcode=0x15)

    vectors = (
        # Both blocked phases carry the same payload and have distinct ordinals.
        # Opening ready and changing the current ID give permission at 3 and 4.
        (blocked, blocked_answer),
        (blocked, blocked_answer),
        (ready, ready_answer),
        (replace(ready, txn_id=0xA36), replace(ready_answer, txn_id=0xA36)),
        (replace(ready, task_valid=0), replace(ready_answer, snoop_valid=0)),
        (zero, zero_answer),
        (maximum, maximum_answer),
        # Forwarding roles change independently of each other and the current ID.
        (replace(blocked, fwd_nid=0x7FF), replace(blocked_answer, fwd_nid=0x7FF)),
        (replace(blocked, fwd_txn_id=0xFFF), replace(blocked_answer, fwd_txn_id=0xFFF)),
        # Low-bit sensitivity and invariance under either high-bit change.
        (replace(blocked, chi_opcode=0x13), replace(blocked_answer, opcode=0x13)),
        (replace(blocked, chi_opcode=0x15), opcode_15),
        (replace(blocked, chi_opcode=0x35), opcode_15),
        (replace(blocked, chi_opcode=0x55), opcode_15),
        # Hand-calculated same-background changes to each address component.
        (replace(blocked, tag=2), replace(blocked_answer, address=0x80070)),
        (replace(blocked, set_index=4), replace(blocked_answer, address=0x40090)),
        (replace(blocked, bank=3), replace(blocked_answer, address=0x40078)),
        # Isolated encoding boundaries, including both sides of each segment join.
        (replace(zero, bank=1), replace(zero_answer, address=0x8)),
        (replace(zero, bank=2), replace(zero_answer, address=0x10)),
        (replace(zero, set_index=1), replace(zero_answer, address=0x20)),
        (replace(zero, set_index=0x1000), replace(zero_answer, address=0x20000)),
        (replace(zero, tag=1), replace(zero_answer, address=0x40000)),
        (replace(zero, tag=0x400_0000), replace(zero_answer, address=0x1000_0000_0000)),
        # An independent change of either control or the single target bit.
        (replace(blocked, ret_to_src=1), replace(blocked_answer, ret_to_src=1)),
        (replace(blocked, do_not_go_to_sd=0), replace(blocked_answer, do_not_go_to_sd=0)),
        (replace(blocked, target_mask=0), replace(blocked_answer, target_mask=0)),
    )
    return TXSNPPlan.freeze((TXSNPPortProbe(request), answer) for request, answer in vectors)


# Later self-checks can substitute a shifted address boundary, swap current
# and forwarded txn IDs, or gate the blocked payload on ready. The literal
# answers distinguish those rules. Replay sample 2 in place of sample 3 to
# test ordinal matching, or replay sample 3's payload at ordinal 4 to test
# identity matching even when handshake values agree. An extra observation
# has no pending submission. An omitted observation leaves an obligation at
# finish. Run those controls through the checker using the original plan.
REFERENCE_PLAN = _reference_plan()
