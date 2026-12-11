"""Compare the immutable observations and settle the two physical link obligations."""

from dataclasses import dataclass

from toffee.scoreboard import ScoreboardMismatch

from .env.ledger import cov
from .transactions import SOURCES, Slot


SOURCE = "docs/spec/design/bus_error_unit.md#requirements-的前提采样及责任"
CHECKPOINTS = tuple(dict.fromkeys(point.checkpoint for point in cov.POINTS if not point.gap))


class CheckFailure(AssertionError):
    def __init__(self, code, snapshot=None, field=None, detail=""):
        self.code, self.snapshot, self.field = code, snapshot, field
        context = "" if snapshot is None else (
            f" {snapshot.phase.value} epoch={snapshot.epoch} edge={snapshot.edge} request={snapshot.request}"
        )
        super().__init__(f"{code}{context} {field or ''} {detail}".rstrip())


@dataclass
class Obligation:
    epoch: int
    payload: tuple
    accepted: tuple | None = None
    consumed: tuple | None = None


class LinkChecker:
    def __init__(self, scoreboard):
        self._scoreboard = scoreboard
        self.offered = {}
        self.accepted = []
        self.consumed = []
        self._last_tick = 0
        self._last_edge = 0

    def offer(self, request, epoch, payload):
        if request in self.offered:
            raise CheckFailure("duplicate_offer", field="request")
        self.offered[request] = Obligation(epoch, payload)

    def inspect(self, snap, expected_fields, expected_identity, *, fire=False,
                source=SOURCE, basis=cov.Basis.CHARACTERIZATION, field_sources=None):
        """Return actual comparisons and first error for the one downstream consumer."""
        phase, epoch, edge, request = expected_identity
        errors = []
        for field, expected in (("phase", phase), ("epoch", epoch), ("edge", edge), ("request", request)):
            allowed = expected if isinstance(expected, tuple) else (expected,)
            if getattr(snap, field) not in allowed:
                errors.append(CheckFailure("identity", snap, field, f"expected {expected}"))
        if snap.tick <= self._last_tick or snap.edge_input and snap.edge <= self._last_edge:
            errors.append(CheckFailure("duplicate_sample", snap, "tick/edge"))
        if errors:
            return (), errors[0]
        self._last_tick = snap.tick
        if snap.edge_input:
            self._last_edge = snap.edge
        # fire is a plan for this phase. Each actual handshake comes from its
        # own port pair in the same snapshot, even if the other pair disagrees.
        fields = dict(expected_fields)
        fields.update(accept=(int(fire), 1), consume=(int(fire), 1))
        if snap.edge_input:
            uid = (snap.epoch, snap.edge, snap.request)
            item = self.offered.get(snap.request)
            if (snap.accept or snap.consume) and item is None:
                errors.append(CheckFailure("unexpected_delivery", snap, "request"))
            if snap.accept:
                self.accepted.append(uid)
                if item is not None:
                    if item.accepted is not None:
                        errors.append(CheckFailure("duplicate_accept", snap, "accept"))
                    else:
                        item.accepted = uid
            elif fire:
                errors.append(CheckFailure("zero_accept", snap, "accept"))
            if snap.consume:
                self.consumed.append(uid)
                if item is not None:
                    if item.consumed is not None:
                        errors.append(CheckFailure("duplicate_consume", snap, "consume"))
                    else:
                        item.consumed = uid
            elif fire:
                errors.append(CheckFailure("missing_consume", snap, "consume"))
            if item is not None and (item.epoch != snap.epoch or item.payload != snap.a.payload):
                errors.append(CheckFailure("held_request", snap, "a.payload"))

        checks = []
        for field, (expected, mask) in fields.items():
            actual = snap.actual(field)
            try:
                self._scoreboard.check(expected=expected & mask, actual=actual & mask)
            except ScoreboardMismatch:
                matched = False
                errors.append(CheckFailure("field_mismatch", snap, field,
                                           f"expected={expected:#x} actual={actual:#x} mask={mask:#x}"))
            else:
                matched = True
            field_basis, field_source = (field_sources or {}).get(field, (basis, source))
            checks.extend(cov.Comparison(cp, snap, field, mask, actual, matched,
                                         field_basis, field_source) for cp in CHECKPOINTS)
        return tuple(checks), errors[0] if errors else None

    def require_settled(self):
        for request, item in self.offered.items():
            if item.accepted is None:
                raise CheckFailure("unaccepted_offer", field="accept", detail=f"request={request}")
            if item.accepted != item.consumed:
                raise CheckFailure("unfinished_request", field="consume", detail=f"request={request}")
        if self.accepted != self.consumed or len(self.accepted) != len(self.offered):
            raise CheckFailure("conservation", field="accept/consume")


def register_expected_fields(frame, read_image):
    fire = int(frame.request is not None)
    fields = {"a.valid": (fire, 1), "d.valid": (fire, 1),
              "a.ready": (fire, 1), "d.ready": (fire, 1),
              "reset": (0, 1), "irq_global": (0, 1), "irq_local": (0, 1)}
    for name, (valid, bits) in zip(SOURCES, frame.reports, strict=True):
        fields[f"{name}.valid"] = valid, 1
        fields[f"{name}.bits"] = bits, (1 << 48) - 1
    if frame.request is not None:
        opcode, size, source, address, mask, data = frame.payload
        fields.update({"a.opcode": (opcode, 15), "a.size": (size, 3),
                       "a.source": (source, 31), "a.address": (address, (1 << 30) - 1),
                       "a.mask": (mask, 255), "a.data": (data, ((1 << 64) - 1)),
                       "d.opcode": (int(opcode == 4), 15), "d.size": (size, 3),
                       "d.source": (source, 31)})
        if opcode == 4:
            lane_mask = ((1 << 64) - 1) if size == 3 else 0xff << (8 * (address % 8))
            fields["d.data"] = read_image, lane_mask
    return fields


def check_quiet_startup(sample, slot, expected, *, reset):
    assert (sample["reset"], sample["a.valid"], sample["a.ready"],
            sample["d.valid"], sample["d.ready"]) == (int(reset), 0, 0, 0, 0)
    assert (sample["irq_global"], sample["irq_local"]) == (0, 0)
    assert (sample["a.address"], sample["d.opcode"], sample["d.size"],
            sample["d.source"]) == (int(slot), 1, 3, 0)
    for source in ("icache", "dcache", "uncache", "l2"):
        assert (sample[f"{source}.valid"], sample[f"{source}.bits"]) == (0, 0)
    mask = 0xffff_0000_0000_0000 if slot == Slot.VALUE else ((1 << 64) - 1)
    assert sample["d.data"] & mask == expected, f"conditional-RTL2Spec: {slot.name}"
    return sample["clock"]
