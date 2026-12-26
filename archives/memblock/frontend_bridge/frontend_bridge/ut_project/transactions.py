"""Transaction types and independent expected-field rules for FrontendBridge.

Only exported top-level fields are represented.  Unexported internal fields
(ICache A mask/data, ICacheCtrl A param/corrupt, InstrUncache A
opcode/size/source/mask/data, ICache D param/size/sink, InstrUncache D
opcode/param/size/sink) are intentionally absent and remain observation gaps.

Field widths are fixed from the real generated DUT wrapper and design spec.
Constructors reject unknown fields, missing fields and out-of-range values.
"""

from dataclasses import dataclass, fields as dataclass_fields
from typing import Any, Dict, Mapping


class TransactionFieldError(ValueError):
    """Invalid transaction field name, value or width."""


class _CheckedTransaction:
    FIELDS: Mapping[str, int] = {}

    def __post_init__(self) -> None:
        for name, width in self.FIELDS.items():
            value = getattr(self, name)
            if not isinstance(value, int):
                raise TransactionFieldError(
                    f"{type(self).__name__}.{name} must be an int, got {type(value).__name__}"
                )
            if value < 0 or value >= (1 << width):
                raise TransactionFieldError(
                    f"{type(self).__name__}.{name}={value} outside {width}-bit range"
                )

    def bits_values(self) -> Dict[str, int]:
        return {name: int(getattr(self, name)) for name in self.FIELDS}

    def with_changes(self, **changes: int):
        """Return a validated copy with selected exported fields changed.

        Unknown field names are rejected rather than ignored; changed values are
        re-validated against the fixed exported field widths.
        """
        unknown = sorted(set(changes) - set(self.FIELDS))
        if unknown:
            raise TransactionFieldError(
                f"{type(self).__name__} unknown field(s): {unknown}"
            )
        values = self.bits_values()
        values.update(changes)
        return type(self)(**values)


@dataclass(frozen=True)
class ICacheARequest(_CheckedTransaction):
    source: int
    address: int
    user_alias: int

    FIELDS = {"source": 4, "address": 48, "user_alias": 2}


@dataclass(frozen=True)
class ICacheCtrlARequest(_CheckedTransaction):
    opcode: int
    param: int
    size: int
    source: int
    address: int
    mask: int
    data: int
    corrupt: int

    FIELDS = {
        "opcode": 4, "param": 3, "size": 2, "source": 5,
        "address": 30, "mask": 8, "data": 64, "corrupt": 1,
    }


@dataclass(frozen=True)
class InstrUncacheARequest(_CheckedTransaction):
    address: int
    user_memPageType_NC: int
    user_memBackType_MM: int

    FIELDS = {
        "address": 48, "user_memPageType_NC": 1, "user_memBackType_MM": 1,
    }


@dataclass(frozen=True)
class ICacheDResponse(_CheckedTransaction):
    opcode: int
    param: int
    size: int
    source: int
    sink: int
    denied: int
    data: int
    corrupt: int

    FIELDS = {
        "opcode": 4, "param": 2, "size": 3, "source": 4,
        "sink": 10, "denied": 1, "data": 256, "corrupt": 1,
    }


@dataclass(frozen=True)
class ICacheCtrlDResponse(_CheckedTransaction):
    opcode: int
    size: int
    source: int
    data: int

    FIELDS = {"opcode": 4, "size": 2, "source": 5, "data": 64}


@dataclass(frozen=True)
class InstrUncacheDResponse(_CheckedTransaction):
    opcode: int
    param: int
    size: int
    source: int
    sink: int
    denied: int
    data: int
    corrupt: int

    FIELDS = {
        "opcode": 4, "param": 2, "size": 2, "source": 1,
        "sink": 1, "denied": 1, "data": 64, "corrupt": 1,
    }


A_REQUEST_TYPES = {
    "icache": ICacheARequest,
    "icachectrl": ICacheCtrlARequest,
    "instr_uncache": InstrUncacheARequest,
}

D_RESPONSE_TYPES = {
    "icache": ICacheDResponse,
    "icachectrl": ICacheCtrlDResponse,
    "instr_uncache": InstrUncacheDResponse,
}


def minimal_a_request(path: str):
    """Return the minimal port-domain legal A request for a path.

    Every exported field is zero, the smallest in-width value set.  This only
    certifies the exported width/unknown-field contract; TL semantic legality
    of the chosen encoding is not asserted (inferred/open in the verification
    specification).  Use ``with_changes(...)`` to build distinguishable
    identities without losing validation.
    """
    cls = A_REQUEST_TYPES.get(path)
    if cls is None:
        raise TransactionFieldError(f"unknown A path {path!r}")
    return cls(**{name: 0 for name in cls.FIELDS})


def minimal_d_response(path: str):
    """Return the minimal port-domain legal D response for a path."""
    cls = D_RESPONSE_TYPES.get(path)
    if cls is None:
        raise TransactionFieldError(f"unknown D path {path!r}")
    return cls(**{name: 0 for name in cls.FIELDS})


# Exported fixed-field rules (inferred from ICacheBuffer.sv / ICacheCtrlBuffer.sv /
# InstrUncacheBuffer.sv and MemBlock.scala; NOT an independent TL contract).
FIXED_OUTPUTS = {
    ("icache", "out_a"): {
        "opcode": 4, "param": 0, "size": 6, "user_reqSource": 1, "corrupt": 0,
    },
    ("instr_uncache", "out_a"): {"param": 0, "corrupt": 0},
    ("icachectrl", "in_d"): {"param": 0, "sink": 0, "denied": 0, "corrupt": 0},
}

# Exported passthrough fields per output channel (mapped from the accepted input
# fields of the same path).  Unexported fields are deliberately not listed.
PASSTHROUGH_OUTPUTS = {
    ("icache", "out_a"): ("source", "address", "user_alias"),
    ("icachectrl", "out_a"): ("opcode", "size", "source", "address", "mask", "data"),
    ("instr_uncache", "out_a"): (
        "address", "user_memPageType_NC", "user_memBackType_MM",
    ),
    ("icache", "in_d"): ("opcode", "source", "denied", "data", "corrupt"),
    ("icachectrl", "in_d"): ("opcode", "size", "source", "data"),
    ("instr_uncache", "in_d"): ("source", "denied", "data", "corrupt"),
}

OUTPUT_SOURCE_CHANNEL = {"out_a": "in_a", "in_d": "out_d"}

# Exported output field names per path/channel (for layout consistency checks).
EXPORTED_OUTPUT_FIELDS = {
    ("icache", "out_a"): (
        "opcode", "param", "size", "source", "address",
        "user_alias", "user_reqSource", "corrupt",
    ),
    ("icachectrl", "out_a"): (
        "opcode", "size", "source", "address", "mask", "data",
    ),
    ("instr_uncache", "out_a"): (
        "param", "address", "user_memPageType_NC",
        "user_memBackType_MM", "corrupt",
    ),
    ("icache", "in_d"): ("opcode", "source", "denied", "data", "corrupt"),
    ("icachectrl", "in_d"): (
        "opcode", "param", "size", "source", "sink",
        "denied", "data", "corrupt",
    ),
    ("instr_uncache", "in_d"): ("source", "denied", "data", "corrupt"),
}


def expected_output_fields(
    path: str, output_channel: str, input_fields: Mapping[str, int]
) -> Dict[str, int]:
    """Derive expected exported output fields from accepted input fields."""
    key = (path, output_channel)
    if key not in PASSTHROUGH_OUTPUTS:
        raise TransactionFieldError(f"no output rule for {path}.{output_channel}")
    fixed = FIXED_OUTPUTS.get(key, {})
    passthrough = PASSTHROUGH_OUTPUTS[key]
    missing = [name for name in passthrough if name not in input_fields]
    if missing:
        raise TransactionFieldError(
            f"input snapshot for {path}.{output_channel} misses passthrough fields {missing}"
        )
    expected: Dict[str, int] = {name: int(input_fields[name]) for name in passthrough}
    expected.update({name: int(value) for name, value in fixed.items()})
    declared_output = set(EXPORTED_OUTPUT_FIELDS[key])
    if set(expected) != declared_output:
        raise TransactionFieldError(
            f"expected field set for {path}.{output_channel} does not match exported layout: "
            f"expected={sorted(expected)}, exported={sorted(declared_output)}"
        )
    return expected


def _coerce(cls, transaction: Any, kind: str, path: str):
    if isinstance(transaction, cls):
        return transaction
    if isinstance(transaction, Mapping):
        names = {field.name for field in dataclass_fields(cls)}
        missing = sorted(names - set(transaction))
        extra = sorted(set(transaction) - names)
        if missing or extra:
            raise TransactionFieldError(
                f"{path} {kind} shape mismatch: missing={missing}, extra={extra}"
            )
        return cls(**{name: transaction[name] for name in names})
    if isinstance(transaction, _CheckedTransaction):
        raise TransactionFieldError(
            f"{path} {kind} must be {cls.__name__}, got {type(transaction).__name__}"
        )
    raise TypeError(f"{path} {kind} must be {cls.__name__} or a mapping")


def coerce_a_request(path: str, transaction: Any):
    cls = A_REQUEST_TYPES.get(path)
    if cls is None:
        raise TransactionFieldError(f"unknown A path {path!r}")
    return _coerce(cls, transaction, "A request", path)


def coerce_d_response(path: str, transaction: Any):
    cls = D_RESPONSE_TYPES.get(path)
    if cls is None:
        raise TransactionFieldError(f"unknown D path {path!r}")
    return _coerce(cls, transaction, "D response", path)


def validate_transaction_layout(layout: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> None:
    """Check transaction field tables match the declared exported layout."""
    for path, channel, table in (
        ("icache", "in_a", ICacheARequest.FIELDS),
        ("icachectrl", "in_a", ICacheCtrlARequest.FIELDS),
        ("instr_uncache", "in_a", InstrUncacheARequest.FIELDS),
        ("icache", "out_d", ICacheDResponse.FIELDS),
        ("icachectrl", "out_d", ICacheCtrlDResponse.FIELDS),
        ("instr_uncache", "out_d", InstrUncacheDResponse.FIELDS),
    ):
        declared = {
            name: int(item[2]) for name, item in layout[path][channel]["bits"].items()
        }
        if dict(table) != declared:
            raise TransactionFieldError(
                f"transaction table mismatch for {path}.{channel}: "
                f"table={dict(table)}, layout={declared}"
            )
    for (path, channel), names in EXPORTED_OUTPUT_FIELDS.items():
        declared = set(layout[path][channel]["bits"])
        if set(names) != declared:
            raise TransactionFieldError(
                f"exported output table mismatch for {path}.{channel}: "
                f"table={sorted(names)}, layout={sorted(declared)}"
            )
