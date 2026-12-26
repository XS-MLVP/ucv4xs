"""Transaction types and legal-domain validation for LqMaskModule.

Units and identities follow ``docs/spec/design/LqMaskModule.md`` and
``docs/spec/verification/LqMaskModule.md``:

* one cycle carries up to three write-port requests and two 16-bit query
  byte masks;
* enabled write addresses are slot indices in 0..55 and must be distinct in
  the same cycle (same-cycle same-address multi-write is explicitly
  out-of-domain per ``LoadQueueData.scala:127-132``);
* disabled write ports may carry arbitrary legal 6-bit address and 16-bit
  data poison values (0..63 / 0..0xFFFF) that must never alter storage;
* query results are the two 56-bit candidate vectors observed on
  ``io_violationMmask_0_0..55`` and ``io_violationMmask_1_0..55``.

Missing fields or out-of-range values fail at construction time; no default
zero substitution is performed by the transaction layer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional, Sequence, Tuple

NUM_SLOTS = 56
NUM_BANKS = 8
SLOTS_PER_BANK = 7
NUM_WRITE_PORTS = 3
NUM_QUERY_PORTS = 2
ADDR_WIDTH = 6
ADDR_MODULO = 1 << ADDR_WIDTH  # 64 physical 6-bit address values
MASK_WIDTH = 16
FULL_MASK = (1 << MASK_WIDTH) - 1
SLOT_MASK = (1 << NUM_SLOTS) - 1
MAX_LEGAL_SLOT = NUM_SLOTS - 1  # 55


class TransactionError(ValueError):
    """Raised when a transaction field or encoding violates the legal domain."""


def _require_int(name: str, value: object, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionError(f"{name} must be an integer, got {value!r}")
    if not low <= value <= high:
        raise TransactionError(f"{name} must be in {low}..{high}, got {value}")
    return value


@dataclass(frozen=True)
class PortWrite:
    """One write port's input for a cycle: enable, address and 16-bit mask."""

    enabled: bool
    slot: int
    data: int

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise TransactionError(f"enabled must be bool, got {self.enabled!r}")
        if self.enabled:
            _require_int("enabled write slot", self.slot, 0, MAX_LEGAL_SLOT)
        else:
            # The physical port is 6 bits; poison values 0..63 are permitted
            # on disabled ports and must not be treated as writes.
            _require_int("disabled write slot", self.slot, 0, ADDR_MODULO - 1)
        _require_int("write data", self.data, 0, FULL_MASK)

    @classmethod
    def write(cls, slot: int, data: int) -> "PortWrite":
        """Construct an enabled legal write to slot 0..55."""
        return cls(True, slot, data)

    @classmethod
    def disabled(cls, slot: int = 0, data: int = 0) -> "PortWrite":
        """Construct a disabled port, optionally carrying poison address/data."""
        return cls(False, slot, data)


def _parse_port_write(value: object, index: int) -> PortWrite:
    if isinstance(value, PortWrite):
        return value
    if isinstance(value, Mapping):
        required = {"enabled", "slot", "data"}
        keys = set(value)
        missing = sorted(required - keys)
        unknown = sorted(str(key) for key in keys - required)
        if missing:
            raise TransactionError(
                f"write port {index} mapping requires enabled, slot and data fields; "
                f"missing {missing}"
            )
        if unknown:
            raise TransactionError(
                f"write port {index} mapping has unknown fields: {unknown}"
            )
        return PortWrite(
            enabled=value["enabled"], slot=value["slot"], data=value["data"]
        )
    raise TransactionError(
        f"write port {index} must be PortWrite or explicit field mapping, got {value!r}"
    )


@dataclass(frozen=True)
class CycleInput:
    """One rising-edge sampling cycle's full legal input vector."""

    writes: Tuple[PortWrite, PortWrite, PortWrite]
    query_masks: Tuple[int, int]

    def __post_init__(self) -> None:
        if not isinstance(self.writes, tuple) or len(self.writes) != NUM_WRITE_PORTS:
            raise TransactionError(
                f"writes must be a tuple of exactly {NUM_WRITE_PORTS} PortWrite values"
            )
        parsed = tuple(
            _parse_port_write(item, index) for index, item in enumerate(self.writes)
        )
        if not all(isinstance(item, PortWrite) for item in parsed):
            raise TransactionError("write ports must normalize to PortWrite")
        object.__setattr__(self, "writes", parsed)
        enabled_slots = [port.slot for port in parsed if port.enabled]
        if len(set(enabled_slots)) != len(enabled_slots):
            duplicates = sorted(
                slot for slot in set(enabled_slots) if enabled_slots.count(slot) > 1
            )
            raise TransactionError(
                "same-cycle same-address multi-write is out of domain "
                f"(duplicate slots {duplicates}); see LoadQueueData.scala:127-132"
            )
        if not isinstance(self.query_masks, tuple) or len(self.query_masks) != NUM_QUERY_PORTS:
            raise TransactionError(
                f"query_masks must be a tuple of exactly {NUM_QUERY_PORTS} 16-bit masks"
            )
        masks = tuple(
            _require_int(f"query mask port {index}", mask, 0, FULL_MASK)
            for index, mask in enumerate(self.query_masks)
        )
        object.__setattr__(self, "query_masks", masks)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, object]) -> "CycleInput":
        """Build a cycle from an explicit two-key mapping.

        Unknown or missing top-level keys are rejected instead of ignored or
        filled with zero.  The value of writes must be an explicit sequence
        of exactly three entries; each entry may be a PortWrite or a strict
        three-field mapping.
        """
        if not isinstance(mapping, Mapping):
            raise TransactionError(
                f"CycleInput.from_mapping requires a mapping, got {type(mapping).__name__}"
            )
        required = {"writes", "query_masks"}
        keys = set(mapping)
        missing = sorted(required - keys)
        unknown = sorted(str(key) for key in keys - required)
        if missing:
            raise TransactionError(
                f"CycleInput mapping missing required fields: {missing}"
            )
        if unknown:
            raise TransactionError(
                f"CycleInput mapping has unknown fields: {unknown}"
            )
        writes = mapping["writes"]
        query_masks = mapping["query_masks"]
        if isinstance(writes, (str, bytes)) or not isinstance(writes, Sequence):
            raise TransactionError("CycleInput mapping writes must be an explicit sequence")
        if not isinstance(query_masks, (tuple, list)):
            raise TransactionError("CycleInput mapping query_masks must be a 2-entry sequence")
        return cls(writes=tuple(writes), query_masks=tuple(query_masks))

    @classmethod
    def idle(cls, query_masks: Tuple[int, int] = (0, 0)) -> "CycleInput":
        """All write ports disabled with zero data/address and given query masks."""
        return cls(
            writes=(PortWrite.disabled(), PortWrite.disabled(), PortWrite.disabled()),
            query_masks=query_masks,
        )

    @classmethod
    def single_write(
        cls,
        slot: int,
        data: int,
        *,
        port: int = 0,
        query_masks: Tuple[int, int] = (0, 0),
        disabled_poison: Tuple[int, int] = (0, 0),
    ) -> "CycleInput":
        """One enabled write port and two explicitly disabled ports."""
        _require_int("write port", port, 0, NUM_WRITE_PORTS - 1)
        _require_int("disabled poison slot", disabled_poison[0], 0, ADDR_MODULO - 1)
        _require_int("disabled poison data", disabled_poison[1], 0, FULL_MASK)
        writes = []
        for index in range(NUM_WRITE_PORTS):
            if index == port:
                writes.append(PortWrite.write(slot, data))
            else:
                writes.append(PortWrite.disabled(*disabled_poison))
        return cls(writes=tuple(writes), query_masks=query_masks)

    @classmethod
    def parallel_writes(
        cls,
        writes: Sequence[PortWrite],
        *,
        query_masks: Tuple[int, int] = (0, 0),
    ) -> "CycleInput":
        """Explicit per-port write tuple; missing port entries are rejected."""
        items = tuple(writes)
        if len(items) != NUM_WRITE_PORTS:
            raise TransactionError(
                f"parallel_writes requires {NUM_WRITE_PORTS} explicit entries, got {len(items)}"
            )
        return cls(writes=items, query_masks=query_masks)

    def port_inputs(self) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]:
        """Return (wen, waddr, wdata) numeric tuples matching the DUT ports."""
        wen = tuple(1 if port.enabled else 0 for port in self.writes)
        waddr = tuple(port.slot for port in self.writes)
        wdata = tuple(port.data for port in self.writes)
        return wen, waddr, wdata


@dataclass(frozen=True)
class PortSnapshot:
    """Immutable snapshot of all DUT inputs and query outputs at a phase."""

    phase: str
    cycle: Optional[int]
    clock: int
    wen: Tuple[int, int, int]
    waddr: Tuple[int, int, int]
    wdata: Tuple[int, int, int]
    query_masks: Tuple[int, int]
    result_masks: Tuple[int, int]

    def __post_init__(self) -> None:
        if len(self.wen) != NUM_WRITE_PORTS or len(self.waddr) != NUM_WRITE_PORTS:
            raise TransactionError("snapshot write-port fields must have length 3")
        if len(self.wdata) != NUM_WRITE_PORTS:
            raise TransactionError("snapshot wdata must have length 3")
        if len(self.query_masks) != NUM_QUERY_PORTS or len(self.result_masks) != NUM_QUERY_PORTS:
            raise TransactionError("snapshot query fields must have length 2")
        _require_int("snapshot query mask", self.query_masks[0], 0, FULL_MASK)
        _require_int("snapshot query mask", self.query_masks[1], 0, FULL_MASK)
        _require_int("snapshot result mask", self.result_masks[0], 0, SLOT_MASK)
        _require_int("snapshot result mask", self.result_masks[1], 0, SLOT_MASK)

    def hit(self, port: int, slot: int) -> bool:
        """Return the observed candidate hit bit for query port and slot."""
        _require_int("query port", port, 0, NUM_QUERY_PORTS - 1)
        _require_int("slot", slot, 0, MAX_LEGAL_SLOT)
        return bool((self.result_masks[port] >> slot) & 1)

    def hit_slots(self, port: int) -> Tuple[int, ...]:
        """Return the sorted hit slot indices observed on query port."""
        mask = self.result_masks[port]
        return tuple(slot for slot in range(NUM_SLOTS) if (mask >> slot) & 1)


@dataclass(frozen=True)
class CycleObservation:
    """Pre-edge stable and post-edge snapshots for one driven cycle."""

    cycle: int
    request: CycleInput
    pre: PortSnapshot
    post: PortSnapshot

    def __post_init__(self) -> None:
        if not isinstance(self.request, CycleInput):
            raise TransactionError("request must be CycleInput")
        if self.pre.phase != "comb_stable":
            raise TransactionError(f"unexpected pre snapshot phase: {self.pre.phase!r}")
        if self.post.phase != "rising_stable":
            raise TransactionError(f"unexpected post snapshot phase: {self.post.phase!r}")
