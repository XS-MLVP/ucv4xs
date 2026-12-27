"""Validated transaction values for stable TXSNP leaf observations."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


REQUEST_WIDTHS = MappingProxyType({
    "task_valid": 1,
    "set_index": 13,
    "bank": 2,
    "tag": 27,
    "target_mask": 1,
    "txn_id": 12,
    "fwd_nid": 11,
    "fwd_txn_id": 12,
    "chi_opcode": 7,
    "ret_to_src": 1,
    "do_not_go_to_sd": 1,
    "snoop_ready": 1,
})
OUTPUT_WIDTHS = MappingProxyType({
    "task_ready": 1,
    "snoop_valid": 1,
    "txn_id": 12,
    "fwd_nid": 11,
    "fwd_txn_id": 12,
    "opcode": 5,
    "address": 45,
    "do_not_go_to_sd": 1,
    "ret_to_src": 1,
    "target_mask": 1,
})


def _validate_fields(value, widths, label):
    for name, width in widths.items():
        item = getattr(value, name)
        if type(item) is not int:
            raise TypeError(f"{label}.{name} must be an integer")
        if not 0 <= item < (1 << width):
            raise ValueError(f"{label}.{name} must be an unsigned {width}-bit value")


def _from_mapping(cls, values, widths, label):
    if not isinstance(values, Mapping):
        raise TypeError(f"{label} fields must be a mapping")
    supplied = set(values)
    required = set(widths)
    missing = sorted(required - supplied)
    unknown = sorted(supplied - required, key=repr)
    if missing or unknown:
        raise ValueError(f"{label} fields mismatch: missing={missing}, unknown={unknown}")
    return cls(**{name: values[name] for name in widths})


@dataclass(frozen=True, slots=True)
class TXSNPRequest:
    """One complete, width-checked vector at the TXSNP input boundary.

    A request describes port values. It does not by itself certify that the
    combination was emitted by the LLC producer or is a legal CHI snoop.
    """

    task_valid: int
    set_index: int
    bank: int
    tag: int
    target_mask: int
    txn_id: int
    fwd_nid: int
    fwd_txn_id: int
    chi_opcode: int
    ret_to_src: int
    do_not_go_to_sd: int
    snoop_ready: int

    def __post_init__(self):
        _validate_fields(self, REQUEST_WIDTHS, "TXSNPRequest")

    @classmethod
    def from_mapping(cls, values):
        """Build a complete request while reporting missing and unknown keys."""
        return _from_mapping(cls, values, REQUEST_WIDTHS, "TXSNPRequest")

    @classmethod
    def port_probe(cls, **values):
        """Create an explicitly classified leaf-port characterization probe."""
        return TXSNPPortProbe(cls.from_mapping(values))


@dataclass(frozen=True, slots=True)
class TXSNPPortProbe:
    """A structurally valid port vector that makes no producer-legality claim."""

    request: TXSNPRequest

    def __post_init__(self):
        if not isinstance(self.request, TXSNPRequest):
            raise TypeError("TXSNPPortProbe.request must be a TXSNPRequest")


@dataclass(frozen=True, slots=True)
class TXSNPOutput:
    """All ten observed output fields, including ready and the separate mask."""

    task_ready: int
    snoop_valid: int
    txn_id: int
    fwd_nid: int
    fwd_txn_id: int
    opcode: int
    address: int
    do_not_go_to_sd: int
    ret_to_src: int
    target_mask: int

    def __post_init__(self):
        _validate_fields(self, OUTPUT_WIDTHS, "TXSNPOutput")

    @classmethod
    def from_mapping(cls, values):
        """Build a complete expected or observed output with strict keys."""
        return _from_mapping(cls, values, OUTPUT_WIDTHS, "TXSNPOutput")


@dataclass(frozen=True, slots=True)
class TXSNPSnapshot:
    """Inputs and outputs observed in one stable combinational phase."""

    ordinal: int
    request: TXSNPRequest
    output: TXSNPOutput

    def __post_init__(self):
        if type(self.ordinal) is not int or self.ordinal < 1:
            raise ValueError("TXSNPSnapshot.ordinal must be a positive integer")
        if not isinstance(self.request, TXSNPRequest):
            raise TypeError("TXSNPSnapshot.request must be a TXSNPRequest")
        if not isinstance(self.output, TXSNPOutput):
            raise TypeError("TXSNPSnapshot.output must be a TXSNPOutput")

    @property
    def permitted(self):
        """Leaf-level permission: both valid and ready pairs are high.

        This combinational predicate does not represent parent-level acceptance,
        a clocked fire event, or completion of a snoop transaction.
        """
        return bool(
            self.request.task_valid
            and self.output.task_ready
            and self.output.snoop_valid
            and self.request.snoop_ready
        )


@dataclass(frozen=True, slots=True)
class TXSNPCompared:
    """A snapshot that passed the registered complete-field comparison."""

    snapshot: TXSNPSnapshot
