"""Independent transaction-level reference model for the Trace DUT.

The model is derived from the accepted Trace specification, not from DUT
internals.  It reproduces the documented phases:

* ROB inputs are captured at a rising edge; the entry capture is visible to the
  buffer one clock later (``TR-INGRESS``).
* Groups are formed from the captured prefix on a boundary where ``itype`` is
  nonzero or no later block is valid, and written at the next clock
  (``TR-GROUP-FORM``/``TR-BUFFER-CAPACITY``).
* ``pcMem`` shows the dequeue window after the write; ``encoder`` is the same
  window one cycle later (``TR-OUTPUT``).
* ``rob.commit`` is ``enable AND (occupancy_after != 0 OR stall)`` registered
  at the edge (``TR-BACKPRESSURE``).

The model never reads ``traceEntries``/``enqPtr``/``deqPtr``/``s3_out_groups``
or any live DUT output.  Its group identities are local environment identities,
not hardware tags.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .transactions import (
    BLOCK_COUNT,
    OUTPUT_SLOTS,
    ExpectedCycle,
    InputRequest,
    RobBlock,
    TraceGroup,
    ZERO_ENCODER_SLOT,
    ZERO_PC_SLOT,
    idle_block,
)

RING_DEPTH = 8
POINTER_MASK = 0xF
MAX_DEQUEUE = 3


@dataclass(frozen=True)
class _Window:
    """Three output slots; a slot is a TraceGroup or None (invalid)."""

    slots: tuple

    def pc_slots(self) -> tuple:
        return tuple(
            group.pc_fields() if group is not None else dict(ZERO_PC_SLOT)
            for group in self.slots
        )

    def encoder_slots(self) -> tuple:
        return tuple(
            group.encoder_fields() if group is not None else dict(ZERO_ENCODER_SLOT)
            for group in self.slots
        )

    def group_ids(self) -> tuple:
        return tuple(
            group.group_id if group is not None else None for group in self.slots
        )


def _empty_window() -> _Window:
    return _Window(tuple(None for _ in range(OUTPUT_SLOTS)))


class TraceReferenceModel:
    """Cycle-accurate expected state for one Trace instance."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.ingress = tuple(idle_block() for _ in range(BLOCK_COUNT))
        self.entries = [None for _ in range(RING_DEPTH)]
        self.enq_ptr = 0
        self.deq_ptr = 0
        self.deq_ptr_pre = 0
        self.block_commit = 0
        self.prev_pc_window = _empty_window()
        self.encoder_window = _empty_window()
        self._next_group_id = 0
        self.accepted_groups = []
        self.last_group_meta = []
        self.last_enqueue_count = 0
        self.last_dequeue_count = 0
        self.last_occupancy_predequeue = 0
        self.last_occupancy_after = 0
        self.last_wrap = 0

    @property
    def has_valid_ingress(self) -> bool:
        """True while a captured ROB valid block is still waiting to be formed."""
        return any(block.valid for block in self.ingress)

    def current_expected(self, tick: int) -> ExpectedCycle:
        """Return the pre-edge snapshot for the next rising edge at ``tick``."""
        pc_window = self._window(self.deq_ptr_pre, self.enq_ptr)
        return ExpectedCycle(
            tick=tick,
            pcMem=pc_window.pc_slots(),
            encoder=self.encoder_window.encoder_slots(),
            commit=self.block_commit,
            pc_groups=pc_window.group_ids(),
            enc_groups=self.encoder_window.group_ids(),
        )

    def step(self, request: InputRequest) -> tuple:
        """Advance one rising edge with the offered request; return formed groups."""
        previous_commit = self.block_commit
        raw_groups = []
        if previous_commit == 0:
            raw_groups = self._form_groups(self.ingress)

        formed = []
        self.last_group_meta = []
        for raw in raw_groups:
            fields = raw["fields"]
            group = TraceGroup(
                group_id=self._next_group_id,
                ftqIdx=fields[0],
                ftqOffset=fields[1],
                itype=fields[2],
                iretire=fields[3],
                ilastsize=fields[4],
            )
            self._next_group_id += 1
            formed.append(group)
            self.last_group_meta.append(
                {
                    "group_block_count": raw["block_count"],
                    "boundary_reason": raw["boundary_reason"],
                    "group_itype": int(fields[2] != 0),
                    "group_ilastsize": fields[4],
                    "iretire_sum": fields[3],
                }
            )
        self.accepted_groups.extend(formed)

        old_enq = self.enq_ptr
        old_deq = self.deq_ptr
        enq_next = (old_enq + len(formed)) & POINTER_MASK
        distance = (enq_next - old_deq) & POINTER_MASK
        if distance <= MAX_DEQUEUE:
            deq_next = enq_next
        else:
            deq_next = (old_deq + MAX_DEQUEUE) & POINTER_MASK

        for offset, group in enumerate(formed):
            self.entries[(old_enq + offset) & (RING_DEPTH - 1)] = group

        pc_post = self._window(old_deq, enq_next)
        self.encoder_window = self.prev_pc_window
        self.prev_pc_window = pc_post

        self.enq_ptr = enq_next
        self.deq_ptr = deq_next
        self.deq_ptr_pre = old_deq

        self.last_enqueue_count = len(formed)
        self.last_dequeue_count = (deq_next - old_deq) & POINTER_MASK
        self.last_occupancy_predequeue = distance
        self.last_occupancy_after = (enq_next - deq_next) & POINTER_MASK
        self.last_wrap = int(bool(formed) and (old_enq + len(formed)) > RING_DEPTH)
        self.block_commit = int(
            bool(request.enable)
            and (self.last_occupancy_after != 0 or bool(request.stall))
        )
        self.ingress = self._capture_ingress(request.blocks, previous_commit)
        return tuple(formed)

    def _capture_ingress(self, request_blocks, previous_commit: int) -> tuple:
        """Model the entry register stage exactly as the accepted contract.

        When the previous cycle's ``blockCommit`` is low, each block valid is
        sampled and payload latched where the input is valid.  When it is high
        the previous valid bits are held while payload is still latched only at
        input-valid positions; a new payload is not consumed as a group that
        cycle because group formation is suppressed.
        """
        if previous_commit == 0:
            return request_blocks
        updated = []
        for held, incoming in zip(self.ingress, request_blocks):
            if incoming.valid:
                updated.append(replace(incoming, valid=held.valid))
            else:
                updated.append(held)
        return tuple(updated)

    def _form_groups(self, ingress) -> list:
        """Form groups from the captured prefix using the documented boundaries."""
        need_boundary = []
        for index, block in enumerate(ingress):
            tail_valid = any(later.valid for later in ingress[index + 1 :])
            need_boundary.append(
                bool(block.valid) and (block.itype != 0 or not tail_valid)
            )

        groups = []
        start = 0
        for index, is_boundary in enumerate(need_boundary):
            if not is_boundary:
                continue
            members = ingress[start : index + 1]
            if not members or any(not member.valid for member in members):
                raise RuntimeError(
                    "model received a non-prefix captured ROB block; "
                    "the producer contract is violated"
                )
            ftq_idx = ingress[start].ftqIdx
            ftq_offset = ingress[start].ftqOffset
            itype = ingress[index].itype
            ilastsize = ingress[index].ilastsize
            iretire = sum(member.iretire for member in members)
            groups.append(
                {
                    "fields": (ftq_idx, ftq_offset, itype, iretire, ilastsize),
                    "block_count": len(members),
                    "boundary_reason": 0 if ingress[index].itype != 0 else 1,
                }
            )
            start = index + 1
        return groups

    def _window(self, start: int, end: int) -> _Window:
        distance = (end - start) & POINTER_MASK
        valid_slots = min(distance, OUTPUT_SLOTS)
        slots = []
        for offset in range(OUTPUT_SLOTS):
            if offset < valid_slots:
                group = self.entries[(start + offset) & (RING_DEPTH - 1)]
                if group is None:
                    raise RuntimeError(
                        "model pointer window references an empty entry; "
                        "the independent model state is inconsistent"
                    )
                slots.append(group)
            else:
                slots.append(None)
        return _Window(tuple(slots))


__all__ = ["TraceReferenceModel", "RING_DEPTH", "MAX_DEQUEUE"]
