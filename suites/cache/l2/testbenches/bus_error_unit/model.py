"""Input-history model for the maintained leaf spec (conditional-RTL2Spec).

State has no DUT or snapshot interface. See the design spec's reference model
section for the applicable phases and the verification spec for fixed controls.
"""

from dataclasses import dataclass, replace

from .transactions import REGISTER_BASE, SOURCES, Frame, Slot, uint


WORD_MASK = (1 << 64) - 1
VALUE_MASK = (1 << 48) - 1
FIXED_HIGH = WORD_MASK ^ VALUE_MASK
ALL_VALUE_LANES = 0x3F


def _check_frame(frame, offline_write):
    if type(frame) is not Frame:
        raise TypeError("model requires a Frame")
    req = frame.request
    if req is not None and req.write_data is not None and not req.source_put and offline_write is not True:
        raise ValueError("candidate write is supported only with offline_write=True")


@dataclass(frozen=True)
class State:
    """State() denotes the planned quiet-reset history. Low value bytes start unknown."""

    cause: int = 0
    value: int = 0
    known: int = 0  # bit i records input provenance for value byte i (lane 0 is least significant)
    enable: int = 0xF
    global_mask: int = 0
    accrued: int = 0
    local_mask: int = 0

    def __post_init__(self):
        for name, width in (("cause", 2), ("value", 48), ("known", 6), ("enable", 4),
                            ("global_mask", 4), ("accrued", 4), ("local_mask", 4)):
            uint(name, getattr(self, name), width)

    def reset_defaults(self):
        """Apply a quiet no-clock reset assertion, preserving value provenance."""
        return State(value=self.value, known=self.known)

    def read(self, slot):
        if not isinstance(slot, Slot):
            raise ValueError("model requires a named local slot")
        if slot is Slot.VALUE:
            known_bytes = sum(0xFF << (8 * lane) for lane in range(6) if self.known & (1 << lane))
            return self.value & known_bytes, FIXED_HIGH | known_bytes
        return getattr(self, slot.name.lower()), WORD_MASK

    def project(self, frame, *, offline_write=False):
        """Predict E+ from one edge's input plan and the E- state.

        Frame excludes reset-high activity, multiple reports and write/report
        coincidence. Hold, reset level and report spacing across frames belong
        to the agent. The offline write case is one full-byte-mask hypothesis.
        """
        _check_frame(frame, offline_write)
        if frame.reset:
            # Frame permits only quiet high-reset edges. Value only holds here.
            return self.reset_defaults()

        event = frame.event
        if event is not None:
            code = SOURCES.index(event.source)
            bit = 1 << code
            accrued = self.accrued | bit
            if self.cause == 0 and self.enable & bit:
                return replace(self, accrued=accrued, cause=code, value=event.bits, known=ALL_VALUE_LANES)
            return replace(self, accrued=accrued)

        request = frame.request
        if not frame.ready or request is None or request.write_data is None:
            return self
        lanes = request.put_mask if request.source_put else 0xFF
        if request.slot is Slot.VALUE:
            selected = lanes & ALL_VALUE_LANES
            bitmask = sum(0xFF << (8 * byte) for byte in range(6) if selected & (1 << byte))
            return replace(self, value=(self.value & ~bitmask) | (request.write_data & bitmask),
                           known=self.known | selected)
        if not lanes & 1:
            return self
        width = 2 if request.slot is Slot.CAUSE else 4
        return replace(self, **{request.slot.name.lower(): request.write_data & ((1 << width) - 1)})

    def expected(self, frame, *, offline_write=False):
        """Get stable fields for this state's phase as (value, comparison mask)."""
        _check_frame(frame, offline_write)
        data, mask = self.read(frame.slot)
        opcode, size, source, address, request_mask, request_data = frame.payload
        fields = {
            "reset": (int(frame.reset), 1),
            "a.valid": (int(frame.request is not None), 1),
            "a.ready": (int(frame.ready), 1),
            "a.opcode": (opcode, 15),
            "a.size": (size, 3),
            "a.source": (source, 31),
            "a.address": (address, (1 << 30) - 1),
            "a.mask": (request_mask, 255),
            "a.data": (request_data, WORD_MASK),
            "d.ready": (int(frame.ready), 1),
            "d.valid": (int(frame.request is not None), 1),
            "d.opcode": (int(opcode == 4), 15),
            "d.size": (size, 3),
            "d.source": (source, 31),
            "d.data": (data, mask),
            "irq_global": (int(bool(self.accrued & self.global_mask)), 1),
            "irq_local": (int(bool(self.accrued & self.local_mask)), 1),
        }
        for source, (valid, bits) in zip(SOURCES, frame.reports, strict=True):
            fields[f"{source}.valid"] = (valid, 1)
            fields[f"{source}.bits"] = (bits, VALUE_MASK)
        return fields


def report_register_state(before, access, ready, source, payload):
    """Input-only prediction from pinned BusErrorUnit and RegField semantics."""
    after = dict(before)
    if source is not None:
        raw_bit = 1 << source
        after[Slot.ACCRUED] |= raw_bit
        if before[Slot.CAUSE] == 0 and before[Slot.ENABLE] & raw_bit:
            after[Slot.CAUSE], after[Slot.VALUE] = source, payload
    if access is not None and ready and access.opcode == 1:
        slot = Slot(access.address - REGISTER_BASE)
        if slot == Slot.VALUE and access.mask & 0x3f:
            old_bytes = before[slot].to_bytes(6, 'little')
            write_bytes = access.data.to_bytes(8, 'little')
            after[slot] = int.from_bytes(bytes(write_bytes[i] if access.mask & (1 << i)
                                               else old_bytes[i] for i in range(6)), 'little')
        elif slot != Slot.VALUE and access.mask & 1:
            after[slot] = access.data & (3 if slot == Slot.CAUSE else 15)
    return after



def matrix_register_state(before, access, events):
    """Predict the winning report and full raw accumulation independently."""
    raw = sum(1 << source for source, _ in events)
    eligible = raw & before[Slot.ENABLE] if before[Slot.CAUSE] == 0 else 0
    winner = eligible.bit_length() - 1 if eligible else None
    payload = dict(events)[winner] if winner is not None else 0
    after = report_register_state(before, access, access is not None, winner, payload)
    if not (access is not None and access.opcode == 1 and access.address == REGISTER_BASE + Slot.ACCRUED):
        after[Slot.ACCRUED] = before[Slot.ACCRUED] | raw
    return after
