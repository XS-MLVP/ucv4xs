"""Independent 96-slot software model for LqPAddrModule.

Oracle basis: design spec CAM-WRITE/CAM-HOLD/CAM-REUSE/CAM-MATCH/CAM-INIT
(inferred, derive mode) and the user-visible semantics: each slot stores an
optional 16-bit comparison key; an enabled write port updates its target slot
at the accepting rising edge; each query port returns the full 16-bit equality
mask across the 96 slots.  This model never reads DUT internal state or the
observed masks to create its expected answers.
"""

from __future__ import annotations

from transactions import (
    FULL_MASK,
    MAX_KEY,
    NUM_SLOTS,
    MaskSnapshot,
    QueryKeys,
    WriteCycle,
)


class LqPAddrModel:
    """Slot-key history model with an explicit unwritten (None) state."""

    def __init__(self) -> None:
        self._slots: list[int | None] = [None] * NUM_SLOTS

    @property
    def slots(self) -> tuple[int | None, ...]:
        return tuple(self._slots)

    def slot_value(self, slot: int) -> int | None:
        if slot < 0 or slot >= NUM_SLOTS:
            raise IndexError(f"slot {slot} outside 0..{NUM_SLOTS - 1}")
        return self._slots[slot]

    def written_count(self) -> int:
        return sum(value is not None for value in self._slots)

    def written_bitmask(self) -> int:
        mask = 0
        for slot, value in enumerate(self._slots):
            if value is not None:
                mask |= 1 << slot
        return mask

    def apply_write_cycle(self, cycle: WriteCycle) -> None:
        """Apply one accepted legal write cycle atomically."""
        if not isinstance(cycle, WriteCycle):
            raise TypeError(f"expected WriteCycle, got {type(cycle).__name__}")
        seen: set[int] = set()
        updates: list[tuple[int, int]] = []
        for port, command in enumerate(cycle.ports):
            if not command.wen:
                continue
            if command.waddr < 0 or command.waddr >= NUM_SLOTS:
                raise ValueError(
                    f"port {port} writes out-of-domain address {command.waddr}"
                )
            if command.waddr in seen:
                raise ValueError(
                    f"same-cycle duplicate write address {command.waddr} is illegal"
                )
            if command.wdata < 0 or command.wdata > MAX_KEY:
                raise ValueError(f"port {port} writes out-of-range key {command.wdata}")
            seen.add(command.waddr)
            updates.append((command.waddr, command.wdata))
        for slot, value in updates:
            self._slots[slot] = value

    def expected_mask(self, query_key: int) -> int:
        if query_key < 0 or query_key > MAX_KEY:
            raise ValueError(f"query key {query_key} outside 0..{MAX_KEY}")
        mask = 0
        for slot, value in enumerate(self._slots):
            if value is not None and value == query_key:
                mask |= 1 << slot
        return mask

    def expected_masks(self, keys: QueryKeys) -> MaskSnapshot:
        if not isinstance(keys, QueryKeys):
            raise TypeError(f"expected QueryKeys, got {type(keys).__name__}")
        return MaskSnapshot(
            viol0=self.expected_mask(keys.viol0),
            viol1=self.expected_mask(keys.viol1),
            viol2=self.expected_mask(keys.viol2),
            release2=self.expected_mask(keys.release2),
        )
