"""Independent behavioural model for the PipeGroupConnect environment.

Oracle provenance (verification spec, oracle 来源表 O1/O2/O4/O5/O6/O7/O8):

* O1 P-ACCEPT unified acceptance: canAcc = io_outAllFire | (all egress valid 0);
* O2 P-ACCEPT one-cycle latch of every ingress field;
* O4 P-DRAIN per-lane hold while ready is low and clear when ready is high;
* O5 P-BYPASS same-cycle replace under a legal io_outAllFire;
* O6/O7 P-FLUSH/P-RESET non-gated dataVec write and reset clearing valid only;
* O8 flush/reset priority: reset keeps the stored-valid bits at zero.

The model deliberately does **not** read the DUT.  It advances from the input
history and from its own previous state, so a same-source mistake in the RTL
boundary expression cannot be copied into the expected answer.
"""
from __future__ import annotations

from typing import Mapping, Tuple

from .transactions import (
    LANES,
    CycleInputs,
    ModelState,
    Payload,
)


def expected_can_acc(out_all_fire: int, out_valid_mask: int) -> int:
    """O1: acceptance is the all-fire flag OR an empty egress vector."""
    return 1 if (int(out_all_fire) & 1) or (int(out_valid_mask) & ((1 << LANES) - 1)) == 0 else 0


def all_fire_is_legal(out_all_fire: int, out_valid_mask: int, out_ready_mask: int) -> bool:
    """O10 environment premise: a high all-fire requires all lanes valid & ready."""
    if not (int(out_all_fire) & 1):
        return True
    completed = int(out_valid_mask) & int(out_ready_mask) & ((1 << LANES) - 1)
    return completed == ((1 << LANES) - 1)


class PipeModel:
    """Depth-one, eight-lane expected state machine."""

    def __init__(self, lane_fields: Tuple[Tuple[str, ...], ...]) -> None:
        if len(lane_fields) != LANES:
            raise ValueError("PipeModel requires the field list of all 8 lanes")
        self._lane_fields = tuple(tuple(fields) for fields in lane_fields)
        self.reset()

    def reset(self) -> None:
        self._valid = tuple(0 for _ in range(LANES))
        self._bits = tuple(
            {field: 0 for field in fields} for fields in self._lane_fields
        )

    def clear_valid(self) -> None:
        """O7 asynchronous reset: clear validVec but leave dataVec untouched.

        The RTL reset branch only assigns the eight validVec bits; the dataVec
        registers have no reset.  Keeping the payload avoids copying a wrong
        "reset clears data too" assumption into the expected state.
        """
        self._valid = tuple(0 for _ in range(LANES))

    @property
    def lane_fields(self) -> Tuple[Tuple[str, ...], ...]:
        return self._lane_fields

    @property
    def valid(self) -> Tuple[int, ...]:
        return self._valid

    @property
    def bits(self) -> Tuple[Payload, ...]:
        return self._bits

    @property
    def valid_mask(self) -> int:
        return sum(int(v) << lane for lane, v in enumerate(self._valid))

    def can_acc(self, inputs: CycleInputs) -> int:
        """Acceptance seen by the edge that is about to be sampled.

        During reset the asynchronous clear forces validVec to zero, hence the
        structural canAcc is high.  The model mirrors that only for the
        non-observable dataVec write; the next valid state stays zero.
        """
        if inputs.reset:
            return 1
        return expected_can_acc(inputs.out_all_fire, self.valid_mask)

    def snapshot(self) -> ModelState:
        return ModelState(
            valid=tuple(int(v) for v in self._valid),
            bits=tuple({field: int(value) for field, value in lane.items()}
                       for lane in self._bits),
        )

    def next_state(self, inputs: CycleInputs) -> ModelState:
        """Return the expected post-edge egress state for this input cycle."""
        can_acc = self.can_acc(inputs)
        next_valid = []
        next_bits = []
        for lane in range(LANES):
            in_valid = int(inputs.in_valid[lane]) & 1
            out_ready = int(inputs.out_ready[lane]) & 1
            accept = in_valid & can_acc

            # O6/O7: dataVec is written by (in_valid & canAcc) and is neither
            # gated by flush nor reset.  Its value is unobservable while valid
            # is low, which the checker honours.
            if inputs.reset:
                write_bits = bool(in_valid)
            else:
                write_bits = bool(accept)
            lane_bits = (
                {field: int(value) for field, value in inputs.in_bits[lane].items()}
                if write_bits
                else {field: int(value) for field, value in self._bits[lane].items()}
            )

            if inputs.reset:
                valid_next = 0
            elif inputs.flush:
                valid_next = 0
            else:
                hold = (1 - out_ready) & int(self._valid[lane])
                valid_next = 1 if (accept or hold) else 0

            next_valid.append(valid_next)
            next_bits.append(lane_bits)

        return ModelState(valid=tuple(next_valid), bits=tuple(next_bits))

    def apply(self, state: ModelState) -> None:
        """Commit a previously computed expected state."""
        self._valid = tuple(int(v) for v in state.valid)
        self._bits = tuple(
            {field: int(value) for field, value in lane.items()}
            for lane in state.bits
        )
