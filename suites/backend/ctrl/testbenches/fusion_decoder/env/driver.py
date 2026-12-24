"""Single legal-cycle driver for the FusionDecoder exported inputs.

FusionDecoder has no output ready/valid channel.  A cycle request carries the
full input level vector for one rising edge; the driver owns every drivable
leaf exactly once and waits for the next rising edge.  Tests must use this
driver rather than writing physical pins.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from toffee import SyncSingleCycleDriver


def _check_bit(value, label):
    if value not in (0, 1, False, True):
        raise ValueError(f"{label} must be a 0/1 level, got {value!r}")


@dataclass(frozen=True)
class CycleRequest:
    """One legal input cycle: 8 slots, 7 pair-ready levels and 7 dec inputs."""

    slot_valid: tuple = (0,) * 8
    slot_bits: tuple = (0,) * 8
    ready: tuple = (0,) * 7
    dec_optype: tuple = (0,) * 7
    disable_fusion: int = 0
    reset: int = 0

    def __post_init__(self):
        object.__setattr__(self, "slot_valid", tuple(self.slot_valid))
        object.__setattr__(self, "slot_bits", tuple(self.slot_bits))
        object.__setattr__(self, "ready", tuple(self.ready))
        object.__setattr__(self, "dec_optype", tuple(self.dec_optype))
        if len(self.slot_valid) != 8:
            raise ValueError("slot_valid must have 8 entries")
        if len(self.slot_bits) != 8:
            raise ValueError("slot_bits must have 8 entries")
        if len(self.ready) != 7:
            raise ValueError("ready must have 7 entries")
        if len(self.dec_optype) != 7:
            raise ValueError("dec_optype must have 7 entries")
        for i, value in enumerate(self.slot_valid):
            _check_bit(value, f"slot_valid[{i}]")
        for i, value in enumerate(self.slot_bits):
            if not 0 <= int(value) < (1 << 32):
                raise ValueError(f"slot_bits[{i}] is not a 32-bit value")
        for i, value in enumerate(self.ready):
            _check_bit(value, f"ready[{i}]")
        for i, value in enumerate(self.dec_optype):
            if not 0 <= int(value) < (1 << 12):
                raise ValueError(f"dec_optype[{i}] is not a 12-bit value")
        _check_bit(self.disable_fusion, "disable_fusion")
        _check_bit(self.reset, "reset")

    def as_mapping(self) -> dict:
        return {
            "reset": int(self.reset),
            "disableFusion": int(self.disable_fusion),
            "slots": {
                f"slot{i}": {
                    "valid": int(self.slot_valid[i]),
                    "bits": int(self.slot_bits[i]),
                }
                for i in range(8)
            },
            "ready": {f"ready{i}": int(self.ready[i]) for i in range(7)},
            "dec": {f"dec{i}": int(self.dec_optype[i]) for i in range(7)},
        }

    @classmethod
    def idle(cls, *, disable_fusion=0, reset=0) -> "CycleRequest":
        return cls(disable_fusion=disable_fusion, reset=reset)

    @classmethod
    def for_pair(
        cls,
        pair: int,
        first_word: int,
        second_word: int,
        *,
        ready: int = 1,
        dec_optype: int = 0,
        disable_fusion: int = 0,
        reset: int = 0,
    ) -> "CycleRequest":
        if not 0 <= pair <= 6:
            raise ValueError(f"pair must be 0..6, got {pair}")
        slot_valid = [0] * 8
        slot_bits = [0] * 8
        ready_levels = [0] * 7
        dec = [0] * 7
        slot_valid[pair] = 1
        slot_valid[pair + 1] = 1
        slot_bits[pair] = first_word
        slot_bits[pair + 1] = second_word
        ready_levels[pair] = int(ready)
        dec[pair] = dec_optype
        return cls(
            tuple(slot_valid),
            tuple(slot_bits),
            tuple(ready_levels),
            tuple(dec),
            disable_fusion,
            reset,
        )

    @classmethod
    def from_pairs(cls, pairs: Mapping[int, tuple], *, disable_fusion=0, reset=0) -> "CycleRequest":
        slot_valid = [0] * 8
        slot_bits = [0] * 8
        ready_levels = [0] * 7
        dec = [0] * 7
        for pair, values in pairs.items():
            if not 0 <= pair <= 6:
                raise ValueError(f"pair must be 0..6, got {pair}")
            if len(values) != 4:
                raise ValueError("pair values must be (first_word, second_word, ready, dec_optype)")
            first_word, second_word, ready, dec_optype = values
            for slot, word in ((pair, first_word), (pair + 1, second_word)):
                if slot_valid[slot] and slot_bits[slot] != word:
                    raise ValueError(f"conflicting payload for slot{slot}")
                slot_valid[slot] = 1
                slot_bits[slot] = word
            ready_levels[pair] = int(ready)
            dec[pair] = dec_optype
        return cls(
            tuple(slot_valid),
            tuple(slot_bits),
            tuple(ready_levels),
            tuple(dec),
            disable_fusion,
            reset,
        )


class FusionDecoderDriver(SyncSingleCycleDriver[CycleRequest]):
    """Own the drivable input leaves and emit one legal cycle per ``send``."""

    def __init__(self, bundle) -> None:
        self.bundle = bundle
        super().__init__(
            bundle.dut.GetXClock(),
            bundle.drivable,
            idle=CycleRequest.idle().as_mapping(),
            name="fusiondecoder.input",
            encoder=lambda request: request.as_mapping(),
        )
        for leaf in bundle.drivable_leaves():
            leaf.AsImmWrite()
