"""Independent candidate reference ledger for VirtualStoreQueue.

Basis: docs/spec/design/VirtualStoreQueue.md R-ADMIT-ORDER, R-ADMIT-SNAPSHOT,
R-ENDPTR-TAIL, R-EMPTY, R-RESET-ASYNC (all inferred in derive mode). This model
is driven only by transaction inputs and reset history; it never reads DUT
outputs or internal registers to construct expected values. Phase-open outputs
(retiredPtr multi-stage delay, redirect recovery, preCommit valid masking) are
left unmodeled here and must not be compared as if confirmed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from transactions import (
    DispatchRequest,
    OutputSnapshot,
    PhysicalPtr,
    RobIdx,
)


class ReferenceModelError(ValueError):
    """Raised on invalid model usage."""


@dataclass(frozen=True, slots=True)
class AcceptedUop:
    seq: int
    rob_idx: RobIdx
    num_ls_elem: int
    end_ptr: PhysicalPtr


@dataclass
class StoreQueueReferenceModel:
    """Input-history ledger for virtual occupancy, physical tail and empty."""

    VIRTUAL_SLOTS: int = 128

    enq_ptr_virtual: int = 0
    deq_ptr_virtual: int = 0
    enq_ptr: PhysicalPtr = field(default_factory=lambda: PhysicalPtr(0, 0, 0))
    retired_ptr: PhysicalPtr = field(default_factory=lambda: PhysicalPtr(0, 0, 0))
    entries: list[AcceptedUop] = field(default_factory=list)
    next_seq: int = 0
    offered: int = 0
    accepted: int = 0
    completed: int = 0
    cancelled: int = 0

    def __post_init__(self) -> None:
        if self.VIRTUAL_SLOTS != 128:
            raise ReferenceModelError("VirtualStoreQueue virtual size is 128 slots")
        self.reset()

    def reset(self) -> dict[str, Any]:
        """Apply the async reset contract to the independent ledger."""

        self.enq_ptr_virtual = 0
        self.deq_ptr_virtual = 0
        self.enq_ptr = PhysicalPtr(0, 0, 0)
        self.retired_ptr = PhysicalPtr(0, 0, 0)
        self.entries = []
        self.next_seq = 0
        self.offered = 0
        self.accepted = 0
        self.completed = 0
        self.cancelled = 0
        return self.expected_reset_fields()

    @property
    def outstanding(self) -> int:
        return len(self.entries)

    @property
    def flow_total(self) -> int:
        return sum(entry.num_ls_elem for entry in self.entries)

    def _base_fields(self) -> dict[str, Any]:
        # Predicted fields are limited to the inferred legal-domain consequences
        # that are independent of the open redirect/retire/precommit phases.
        return {
            "empty": int(self.enq_ptr_virtual == self.deq_ptr_virtual),
            "enq_ptr": self.enq_ptr,
            "sq_recover_stall": 0,
            "redirect_ptr_valid": 0,
        }

    def expected_reset_fields(self) -> dict[str, Any]:
        return {
            "empty": 1,
            "enq_ptr": PhysicalPtr(0, 0, 0),
            "sq_recover_stall": 0,
            "redirect_ptr_valid": 0,
        }

    def apply_dispatch(self, request: DispatchRequest) -> dict[str, Any]:
        """Apply one accepted dispatch cycle and return expected public fields."""

        if not isinstance(request, DispatchRequest):
            raise ReferenceModelError("apply_dispatch requires a DispatchRequest")
        accepted = request.accepted_lanes()
        if accepted:
            for _, lane in accepted:
                self.entries.append(
                    AcceptedUop(
                        seq=self.next_seq,
                        rob_idx=lane.rob_idx,
                        num_ls_elem=lane.num_ls_elem,
                        end_ptr=lane.req_end_ptr,
                    )
                )
                self.next_seq += 1
                self.offered += 1
                self.accepted += 1
            # Full 8-bit virtual pointer {flag, value[6:0]} wraps as a byte;
            # keep the flag bit so 0x80 (full/flag set) is not compared equal
            # to 0x00 (empty) when the low 7 value bits coincide.
            self.enq_ptr_virtual = (
                self.enq_ptr_virtual + len(accepted)
            ) & 0xFF
            self.enq_ptr = accepted[-1][1].req_end_ptr
        return self._base_fields()

    def apply_idle(self) -> dict[str, Any]:
        """Apply one idle cycle (no dispatch/redirect)."""

        return self._base_fields()

    def apply_deq_advance(self, new_deq_phys: PhysicalPtr) -> dict[str, Any]:
        """Track legal PSQ consumer progress for empty/occupancy bookkeeping.

        The deqPtr-to-release contract remains open (SV has no deqCount port);
        this only records the consumer pointer for later consequence checks.
        """

        if not isinstance(new_deq_phys, PhysicalPtr):
            raise ReferenceModelError("apply_deq_advance requires a PhysicalPtr")
        # Virtual deq slot cannot be derived from physical ptr without the open
        # release contract; keep virtual head unchanged until that contract is
        # confirmed. This prevents fabricating an expected empty transition.
        return self._base_fields()


def compare_snapshot_fields(
    snapshot: OutputSnapshot, expected_fields: dict[str, Any]
) -> dict[str, Any]:
    """Return only the subset of fields that the model predicts."""

    observed: dict[str, Any] = {}
    for name in expected_fields:
        if not hasattr(snapshot, name):
            raise ReferenceModelError(f"unknown output field {name}")
        value = getattr(snapshot, name)
        if isinstance(value, PhysicalPtr):
            value = value.as_int()
        elif isinstance(value, RobIdx):
            value = value.as_key()
        observed[name] = value
    return observed
