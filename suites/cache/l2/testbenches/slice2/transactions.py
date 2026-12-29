"""Transaction values and independent expectations for slice2.

The transaction layer is deliberately separate from physical pin access:
tests construct validated requests, the environment owns drivers/monitors and
returns snapshots, and the comparators evaluate only independently defined
fields.  Actual responses retain the widths observed in this run; expectations
retain the widths declared by the inferred design contract so truncation of a
matching value does not silently pass.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any


class TransactionRangeError(ValueError):
    """Raised when a value does not fit its declared field width."""


class TransactionSchemaError(ValueError):
    """Raised when a mapping or snapshot has missing or unknown fields."""


def _require_uint(name: str, value: int, width: int) -> None:
    if type(value) is not int or not 0 <= value < (1 << width):
        raise TransactionRangeError(
            f"{name} must be an unsigned {width}-bit integer, got {value!r}"
        )


def _require_mapping_fields(
    payload: Mapping[str, Any],
    *,
    context: str,
    required: tuple[str, ...],
    optional: tuple[str, ...] = (),
) -> None:
    if not isinstance(payload, Mapping):
        raise TransactionSchemaError(
            f"{context} must be a mapping, got {type(payload).__name__}"
        )
    allowed = set(required) | set(optional)
    missing = [name for name in required if name not in payload]
    unknown = [name for name in payload if name not in allowed]
    problems: list[str] = []
    if missing:
        problems.append(f"missing fields {missing!r}")
    if unknown:
        problems.append(f"unknown fields {unknown!r}")
    if problems:
        raise TransactionSchemaError(f"{context}: {'; '.join(problems)}")


def _freeze_widths(
    context: str,
    widths: Mapping[str, int] | tuple[tuple[str, int], ...],
    field_order: tuple[str, ...],
) -> tuple[tuple[str, int], ...]:
    if isinstance(widths, Mapping):
        raw_items = tuple(widths.items())
    else:
        raw_items = tuple(widths)

    by_field: dict[str, int] = {}
    for item in raw_items:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise TransactionSchemaError(
                f"{context} widths must contain (field, width) pairs, got {item!r}"
            )
        field, width = item
        if field in by_field:
            raise TransactionSchemaError(
                f"{context} repeats width for field {field!r}"
            )
        if type(width) is not int or width < 1:
            raise TransactionRangeError(
                f"{context}.{field} width must be a positive integer, got {width!r}"
            )
        by_field[field] = width

    allowed = set(field_order)
    missing = [field for field in field_order if field not in by_field]
    unknown = [field for field in by_field if field not in allowed]
    problems: list[str] = []
    if missing:
        problems.append(f"missing width fields {missing!r}")
    if unknown:
        problems.append(f"unknown width fields {unknown!r}")
    if problems:
        raise TransactionSchemaError(f"{context}: {'; '.join(problems)}")
    return tuple((field, by_field[field]) for field in field_order)


def _snapshot_words(
    snapshot: Mapping[str, Any],
    *,
    context: str,
    fields: tuple[str, ...],
) -> dict[str, tuple[int, int]]:
    _require_mapping_fields(snapshot, context=context, required=fields)
    words: dict[str, tuple[int, int]] = {}
    for name in fields:
        word = snapshot[name]
        width = getattr(word, "width", None)
        if type(width) is not int or width < 1:
            raise TransactionSchemaError(
                f"{context}.{name} has invalid sampled width {width!r}"
            )
        try:
            # LogicValue.as_int() is strict by default, so X/Z never become zero.
            value = word.as_int()
        except Exception as exc:
            raise TransactionSchemaError(
                f"{context}.{name} is not a fully known LogicValue: {exc}"
            ) from exc
        _require_uint(f"{context}.{name}", value, width)
        words[name] = (value, width)
    return words


A_REQUEST_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "opcode": 4,
        "param": 3,
        "size": 3,
        "source": 8,
        "address": 48,
        "user_reqSource": 5,
        "user_alias": 2,
        "user_vaddr": 44,
        "user_needHint": 1,
        "echo_isKeyword": 1,
        "corrupt": 1,
    }
)

BORE_REQUEST_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "array": 7,
        "writeen": 1,
        "be": 8,
        "addr": 13,
        "indata": 148,
        "readen": 1,
        "addr_rd": 13,
        "all": 1,
        "expected_ack": 1,
    }
)

D_RESPONSE_SPEC_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "opcode": 4,
        "param": 2,
        "source": 8,
        "sink": 8,
        "denied": 1,
        "echo_isKeyword": 1,
        "data": 256,
        "corrupt": 1,
    }
)

BORE_RESPONSE_SPEC_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "ack": 1,
        "outdata": 148,
    }
)


@dataclass(frozen=True)
class ResetPulse:
    """One active-high asynchronous reset pulse, held for whole clock cycles."""

    cycles: int = 2

    def __post_init__(self) -> None:
        if type(self.cycles) is not int or self.cycles < 1:
            raise TransactionRangeError("reset cycles must be a positive integer")

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "ResetPulse":
        """Build a reset pulse while rejecting missing and unknown fields."""
        _require_mapping_fields(
            payload,
            context="ResetPulse",
            required=("cycles",),
        )
        return cls(**payload)


@dataclass(frozen=True)
class ARequest:
    """One producer request on the slice2 A channel.

    Required identity fields have no defaults.  Unknown keys are rejected by
    the generated dataclass constructor, and ``from_mapping`` reports missing
    and unknown keys together at a data-file boundary.  Protocol-level opcode
    legality remains OPEN because no independent CHI contract was staged.
    """

    opcode: int
    param: int
    size: int
    source: int
    address: int
    user_reqSource: int = 0
    user_alias: int = 0
    user_vaddr: int = 0
    user_needHint: int = 0
    echo_isKeyword: int = 0
    corrupt: int = 0

    def __post_init__(self) -> None:
        for name, width in A_REQUEST_WIDTHS.items():
            _require_uint(name, getattr(self, name), width)

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "ARequest":
        """Build an A request and validate its exact schema and field widths."""
        required = ("opcode", "param", "size", "source", "address")
        optional = (
            "user_reqSource",
            "user_alias",
            "user_vaddr",
            "user_needHint",
            "echo_isKeyword",
            "corrupt",
        )
        _require_mapping_fields(
            payload,
            context="ARequest",
            required=required,
            optional=optional,
        )
        return cls(**payload)

    def bits(self) -> dict[str, int]:
        """Return only the payload fields driven by the A-channel driver."""
        return {name: getattr(self, name) for name in A_REQUEST_WIDTHS}


@dataclass(frozen=True)
class DResponse:
    """One accepted response observed on the slice2 D channel.

    ``field_widths`` records the widths of the LogicValues sampled in this
    run.  The default is the inferred specification width and is intended for
    controlled comparator self-tests; monitor decoding always supplies the
    actual sampled widths from the snapshot.
    """

    opcode: int
    param: int
    source: int
    sink: int
    denied: int
    echo_isKeyword: int
    data: int
    corrupt: int
    field_widths: tuple[tuple[str, int], ...] = tuple(
        D_RESPONSE_SPEC_WIDTHS.items()
    )

    def __post_init__(self) -> None:
        widths = _freeze_widths(
            "DResponse",
            self.field_widths,
            tuple(D_RESPONSE_SPEC_WIDTHS),
        )
        object.__setattr__(self, "field_widths", widths)
        by_field = dict(widths)
        for name, width in widths:
            _require_uint(f"DResponse.{name}", getattr(self, name), width)

    @classmethod
    def from_snapshot(cls, snapshot: Mapping[str, Any]) -> "DResponse":
        """Decode a D-channel snapshot and retain each sampled LogicValue width."""
        words = _snapshot_words(
            snapshot,
            context="DResponse",
            fields=tuple(D_RESPONSE_SPEC_WIDTHS),
        )
        return cls(
            **{name: value for name, (value, _width) in words.items()},
            field_widths=tuple(
                (name, words[name][1]) for name in D_RESPONSE_SPEC_WIDTHS
            ),
        )

    @property
    def sampled_widths(self) -> Mapping[str, int]:
        """Read-only mapping of widths observed in this response sample."""
        return MappingProxyType(dict(self.field_widths))

    def sampled_width(self, field: str) -> int:
        """Return the sampled width for one response field."""
        try:
            return dict(self.field_widths)[field]
        except KeyError as exc:
            raise KeyError(f"DResponse has no width for field {field!r}") from exc


@dataclass(frozen=True)
class DExpectation:
    """The independently known part of a D response for one A request.

    The external CHI/response contract is not present in this workspace, so
    this stage defines only identity conservation from accepted input history.
    Response widths remain the full inferred specification widths and are
    checked independently of the observed response.
    """

    source: int

    def __post_init__(self) -> None:
        _require_uint("source", self.source, D_RESPONSE_SPEC_WIDTHS["source"])

    @property
    def spec_widths(self) -> Mapping[str, int]:
        """Return the specification widths used for structural comparison."""
        return D_RESPONSE_SPEC_WIDTHS


@dataclass(frozen=True)
class BoreRequest:
    """One MBIST/bore request from the top-level testbench.

    Width validation defines the transport boundary.  The inferred active
    array range 0x35..0x46 and the meaning of ``all`` are not an independent
    protocol contract; out-of-range probes remain explicitly OPEN pressure and
    must not be relabelled as legal functional behavior.
    """

    array: int
    writeen: int = 0
    be: int = 0
    addr: int = 0
    indata: int = 0
    readen: int = 0
    addr_rd: int = 0
    all: int = 0
    expected_ack: int = 1
    expected_outdata: int | None = None

    def __post_init__(self) -> None:
        for name, width in BORE_REQUEST_WIDTHS.items():
            _require_uint(name, getattr(self, name), width)
        if self.expected_outdata is not None:
            _require_uint(
                "expected_outdata",
                self.expected_outdata,
                BORE_RESPONSE_SPEC_WIDTHS["outdata"],
            )

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "BoreRequest":
        """Build a bore request and validate its exact schema and widths."""
        _require_mapping_fields(
            payload,
            context="BoreRequest",
            required=("array",),
            optional=(
                "writeen",
                "be",
                "addr",
                "indata",
                "readen",
                "addr_rd",
                "all",
                "expected_ack",
                "expected_outdata",
            ),
        )
        return cls(**payload)

    def bits(self) -> dict[str, int]:
        """Return the payload fields; ``req`` is the separate valid signal."""
        return {
            name: getattr(self, name)
            for name in (
                "array",
                "all",
                "writeen",
                "be",
                "addr",
                "indata",
                "readen",
                "addr_rd",
            )
        }


@dataclass(frozen=True)
class BoreResponse:
    """One bore request acknowledged by the DUT.

    The monitor fires only on a positive ready/valid handshake, so ``ack`` is
    one for that event.  Its width is still captured from the bound output pin
    by the environment.  ``outdata`` carries the actual sampled width.
    """

    ack: int
    outdata: int
    field_widths: tuple[tuple[str, int], ...] = tuple(
        BORE_RESPONSE_SPEC_WIDTHS.items()
    )

    def __post_init__(self) -> None:
        widths = _freeze_widths(
            "BoreResponse",
            self.field_widths,
            tuple(BORE_RESPONSE_SPEC_WIDTHS),
        )
        object.__setattr__(self, "field_widths", widths)
        for name, width in widths:
            _require_uint(f"BoreResponse.{name}", getattr(self, name), width)

    @classmethod
    def from_snapshot(
        cls,
        snapshot: Mapping[str, Any],
        *,
        ack_width: int = BORE_RESPONSE_SPEC_WIDTHS["ack"],
    ) -> "BoreResponse":
        """Decode a handshake snapshot and retain sampled widths."""
        words = _snapshot_words(
            snapshot,
            context="BoreResponse",
            fields=("outdata",),
        )
        outdata, outdata_width = words["outdata"]
        return cls(
            ack=1,
            outdata=outdata,
            field_widths=(("ack", ack_width), ("outdata", outdata_width)),
        )

    @property
    def sampled_widths(self) -> Mapping[str, int]:
        """Read-only mapping of widths observed in this response sample."""
        return MappingProxyType(dict(self.field_widths))

    def sampled_width(self, field: str) -> int:
        """Return the sampled width for one response field."""
        try:
            return dict(self.field_widths)[field]
        except KeyError as exc:
            raise KeyError(f"BoreResponse has no width for field {field!r}") from exc


@dataclass(frozen=True)
class BoreExpectation:
    """Expected acknowledgement and optional read payload for a bore request."""

    ack: int
    outdata: int | None

    def __post_init__(self) -> None:
        _require_uint("ack", self.ack, BORE_RESPONSE_SPEC_WIDTHS["ack"])
        if self.outdata is not None:
            _require_uint(
                "outdata",
                self.outdata,
                BORE_RESPONSE_SPEC_WIDTHS["outdata"],
            )

    @property
    def spec_widths(self) -> Mapping[str, int]:
        """Return the specification widths used for structural comparison."""
        return BORE_RESPONSE_SPEC_WIDTHS


def expect_d_response(request: ARequest, _context: object) -> DExpectation:
    """Derive the observable identity expectation from accepted input history."""
    if not isinstance(request, ARequest):
        raise TypeError(f"expected ARequest, got {type(request).__name__}")
    return DExpectation(source=request.source)


def expect_bore_response(request: BoreRequest, _context: object) -> BoreExpectation:
    """Derive acknowledgement and optional data from the request history."""
    if not isinstance(request, BoreRequest):
        raise TypeError(f"expected BoreRequest, got {type(request).__name__}")
    return BoreExpectation(ack=request.expected_ack, outdata=request.expected_outdata)


def _compare_response_widths(
    context: str,
    expected_widths: Mapping[str, int],
    actual: DResponse | BoreResponse,
) -> None:
    for field, expected_width in expected_widths.items():
        actual_width = actual.sampled_width(field)
        if actual_width != expected_width:
            raise AssertionError(
                f"{context} {field} width mismatch: expected {expected_width}, "
                f"sampled {actual_width}"
            )


def compare_d_response(expected: DExpectation, actual: DResponse) -> None:
    """Compare structural widths and the independently known identity field."""
    if not isinstance(expected, DExpectation):
        raise TypeError(f"expected DExpectation, got {type(expected).__name__}")
    if not isinstance(actual, DResponse):
        raise TypeError(f"expected DResponse, got {type(actual).__name__}")
    _compare_response_widths("D response", expected.spec_widths, actual)
    if actual.source != expected.source:
        raise AssertionError(
            f"D response source mismatch: expected {expected.source}, "
            f"actual {actual.source}"
        )


def compare_bore_response(expected: BoreExpectation, actual: BoreResponse) -> None:
    """Compare complete acknowledgement and any expected read payload."""
    if not isinstance(expected, BoreExpectation):
        raise TypeError(f"expected BoreExpectation, got {type(expected).__name__}")
    if not isinstance(actual, BoreResponse):
        raise TypeError(f"expected BoreResponse, got {type(actual).__name__}")
    _compare_response_widths("bore response", expected.spec_widths, actual)
    if actual.ack != expected.ack:
        raise AssertionError(
            f"bore ack mismatch: expected {expected.ack}, actual {actual.ack}"
        )
    if expected.outdata is not None and actual.outdata != expected.outdata:
        raise AssertionError(
            f"bore outdata mismatch: expected {expected.outdata:#x}, "
            f"actual {actual.outdata:#x}"
        )
