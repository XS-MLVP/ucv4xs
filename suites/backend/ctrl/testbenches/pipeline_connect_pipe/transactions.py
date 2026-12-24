"""Transaction definitions for the PipelineConnectPipe unit testbench.

The 65 payload fields and their widths are taken from the accepted coverage
contract (``coverage.PAYLOAD_FIELDS``).  Transactions reject missing, unknown
or out-of-range fields instead of silently padding them with zeros.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.coverage import PAYLOAD_FIELDS


PAYLOAD_WIDTHS = MappingProxyType({name: width for name, width in PAYLOAD_FIELDS})
PAYLOAD_NAMES = tuple(name for name, _ in PAYLOAD_FIELDS)


class TransactionError(ValueError):
    """Raised when a transaction does not match the declared port contract."""


def _normalize_fields(fields):
    if not isinstance(fields, Mapping):
        raise TransactionError("payload must be a mapping of field names to integers")
    unknown = tuple(sorted(set(fields) - set(PAYLOAD_NAMES)))
    if unknown:
        raise TransactionError("unknown payload fields: %s" % (unknown,))
    missing = tuple(name for name in PAYLOAD_NAMES if name not in fields)
    if missing:
        raise TransactionError("missing payload fields: %s" % (missing,))
    normalized = {}
    for name in PAYLOAD_NAMES:
        width = PAYLOAD_WIDTHS[name]
        value = fields[name]
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise TransactionError("field %r must be an integer, got %r" % (name, value))
        if value < 0 or value >= (1 << width):
            raise TransactionError(
                "field %r value %r does not fit %d bit(s)" % (name, value, width)
            )
        normalized[name] = value
    return MappingProxyType(normalized)


@dataclass(frozen=True)
class InTransaction:
    """One upstream instruction transaction offered to the DUT."""

    uid: int
    fields: Mapping

    def __post_init__(self):
        if not isinstance(self.uid, int) or isinstance(self.uid, bool) or self.uid < 0:
            raise TransactionError("uid must be a non-negative integer")
        object.__setattr__(self, "fields", _normalize_fields(self.fields))

    def port_values(self):
        return {name: self.fields[name] for name in PAYLOAD_NAMES}

    def tuple(self):
        return tuple(self.fields[name] for name in PAYLOAD_NAMES)


@dataclass(frozen=True)
class OutTransaction:
    """An observed output transaction (only meaningful when ``valid`` is set)."""

    valid: int
    fields: Mapping
    x_mask: Mapping

    def __post_init__(self):
        if isinstance(self.valid, bool):
            valid = int(self.valid)
        elif isinstance(self.valid, int):
            valid = self.valid
        else:
            raise TransactionError("valid must be 0 or 1, got %r" % (self.valid,))
        if valid not in (0, 1):
            raise TransactionError("valid must be 0 or 1, got %r" % (self.valid,))
        if not isinstance(self.fields, Mapping):
            raise TransactionError("fields must be a mapping")
        if not isinstance(self.x_mask, Mapping):
            raise TransactionError("x_mask must be a mapping")
        object.__setattr__(self, "valid", valid)
        object.__setattr__(self, "fields", MappingProxyType(dict(self.fields)))
        object.__setattr__(self, "x_mask", MappingProxyType(dict(self.x_mask)))


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable same-edge snapshot of every relevant physical port."""

    cycle: int
    reset: int
    in_valid: int
    in_ready: int
    out_valid: int
    out_ready: int
    right_out_fire: int
    is_flush: int
    in_fields: Mapping
    in_xmask: Mapping
    out_fields: Mapping
    out_xmask: Mapping
    offered: InTransaction = None
    presented_transfer: object = None


@dataclass(frozen=True)
class OfferReceipt:
    """Result of issuing one request to the DUT.

    The fields keep the four transaction phases apart:

    * ``transaction`` records the immutable request that was driven (issue);
    * ``accepted`` is the sampled input-handshake fire
      (``io_in_valid & io_in_ready`` at the edge); it is **not** presentation
      and **not** completion;
    * ``snapshot`` is the same-edge port snapshot that decided ``accepted``.

    A caller that only looks at this receipt still has to observe
    ``out_valid`` (``receive``) and settle consumption (``consume``/``finish``)
    before claiming a transaction finished.
    """

    transaction: InTransaction
    accepted: bool
    snapshot: CycleSnapshot


def validate_level(name, value):
    """Return a validated 1-bit control level, or ``None`` when absent.

    Missing control arguments stay ``None`` so the driver keeps the previous
    level; explicit values must be exactly 0 or 1 and are never coerced from
    out-of-range integers or arbitrary truthy objects.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if not isinstance(value, int):
        raise TransactionError("%s must be 0 or 1, got %r" % (name, value))
    if value not in (0, 1):
        raise TransactionError("%s must be 0 or 1, got %r" % (name, value))
    return value


def build_transaction(uid, fields):
    return InTransaction(uid=uid, fields=fields)


def all_zero(uid):
    return InTransaction(uid=uid, fields={name: 0 for name in PAYLOAD_NAMES})


def all_ones(uid):
    return InTransaction(
        uid=uid,
        fields={name: (1 << PAYLOAD_WIDTHS[name]) - 1 for name in PAYLOAD_NAMES},
    )


def mixed(uid, seed=0x5EED):
    """Return a deterministic mixed payload built independently of the RTL."""
    state = (seed + (uid + 1) * 0x9E3779B1) & 0xFFFFFFFF
    fields = {}
    for index, name in enumerate(PAYLOAD_NAMES):
        state = (state * 1664525 + 1013904223 + index) & 0xFFFFFFFF
        fields[name] = state & ((1 << PAYLOAD_WIDTHS[name]) - 1)
    return InTransaction(uid=uid, fields=fields)


__all__ = [
    "PAYLOAD_WIDTHS",
    "PAYLOAD_NAMES",
    "TransactionError",
    "InTransaction",
    "OutTransaction",
    "CycleSnapshot",
    "OfferReceipt",
    "validate_level",
    "build_transaction",
    "all_zero",
    "all_ones",
    "mixed",
]
