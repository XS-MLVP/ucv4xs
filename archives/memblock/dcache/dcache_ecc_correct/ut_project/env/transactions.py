"""Typed request/outcome API for DCacheEccCorrect transactions.

The DUT has no ready/valid handshake.  This module makes the four stages
explicit:

- emission: the caller submits a validated request to the single driver;
- acceptance: tag requests are accepted only on a rising edge with enable=1
  and reset=0; data requests are combinational stimuli settled without an
  edge;
- response: an immutable output snapshot consumed from the SamplingMonitor;
- completion: env.check_outcome() compares against the independent
  input-history expected and env.finish() rejects unconsumed snapshots or
  unchecked outcomes.

Unknown or missing request fields and out-of-range values are rejected at the
transaction boundary before any pin is touched.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .bundle import DATA_BITS, N_BANKS, N_WAYS, TAG_BITS


class TransactionValidationError(ValueError):
    """A transaction request was rejected before any pin was touched."""


def _require_mapping(kind: str, fields: object) -> Mapping[str, Any]:
    if not isinstance(fields, Mapping):
        raise TransactionValidationError(
            f"{kind}: request fields must be a mapping, got {type(fields).__name__}"
        )
    return fields


def _check_exact_keys(
    kind: str,
    fields: Mapping[str, Any],
    *,
    required: tuple[str, ...],
    optional: tuple[str, ...] = (),
) -> None:
    allowed = set(required) | set(optional)
    unknown = sorted(set(fields) - allowed)
    if unknown:
        raise TransactionValidationError(
            f"{kind}: unknown field(s): {', '.join(unknown)}; "
            f"allowed fields: {', '.join(sorted(allowed))}"
        )
    missing = sorted(set(required) - set(fields))
    if missing:
        raise TransactionValidationError(
            f"{kind}: missing required field(s): {', '.join(missing)}"
        )


def _check_bit(kind: str, name: str, value: object) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int) or value not in (0, 1):
        raise TransactionValidationError(
            f"{kind}.{name} must be 0 or 1, got {value!r}"
        )
    return value


def _check_vector(
    kind: str, name: str, values: object, count: int, width: int
) -> tuple[int, ...]:
    if isinstance(values, (str, bytes)):
        raise TransactionValidationError(
            f"{kind}.{name} must be a sequence of {count} {width}-bit integers"
        )
    try:
        items = tuple(values)  # type: ignore[arg-type]
    except TypeError as error:
        raise TransactionValidationError(
            f"{kind}.{name} must be a sequence of {count} {width}-bit integers"
        ) from error
    if len(items) != count:
        raise TransactionValidationError(
            f"{kind}.{name} requires {count} values, got {len(items)}"
        )
    limit = 1 << width
    checked: list[int] = []
    for index, value in enumerate(items):
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise TransactionValidationError(
                f"{kind}.{name}[{index}] must be an integer, got {value!r}"
            )
        if value < 0 or value >= limit:
            raise TransactionValidationError(
                f"{kind}.{name}[{index}]={value} does not fit in {width} unsigned bits"
            )
        checked.append(value)
    return tuple(checked)


@dataclass(frozen=True)
class TagRequest:
    """One tag-path clock-edge transaction; all fields are required."""

    tags: tuple[int, ...]
    masks: tuple[int, ...]
    enable: int
    reset: int

    REQUIRED_FIELDS = ("tags", "masks", "enable", "reset")
    OPTIONAL_FIELDS = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "tags", _check_vector("TagRequest", "tags", self.tags, N_WAYS, TAG_BITS)
        )
        object.__setattr__(
            self, "masks", _check_vector("TagRequest", "masks", self.masks, N_WAYS, TAG_BITS)
        )
        object.__setattr__(self, "enable", _check_bit("TagRequest", "enable", self.enable))
        object.__setattr__(self, "reset", _check_bit("TagRequest", "reset", self.reset))

    @classmethod
    def from_mapping(cls, fields: object) -> "TagRequest":
        mapping = _require_mapping("TagRequest", fields)
        _check_exact_keys(
            "TagRequest",
            mapping,
            required=cls.REQUIRED_FIELDS,
            optional=cls.OPTIONAL_FIELDS,
        )
        return cls(
            tags=mapping["tags"],
            masks=mapping["masks"],
            enable=mapping["enable"],
            reset=mapping["reset"],
        )

    @property
    def accepted_on_edge(self) -> bool:
        return self.reset == 0 and self.enable == 1

    @property
    def acceptance_reason(self) -> str:
        if self.reset == 1:
            return "reset_priority"
        return "enabled_edge" if self.enable == 1 else "hold_disabled"


@dataclass(frozen=True)
class DataRequest:
    """One combinational data-path transaction.

    Only data and masks are required; the optional control/tag fields mirror
    the single-variable control inputs needed by the verification spec.  A
    value of None means that pin keeps its previous driven value.
    """

    data: tuple[int, ...]
    masks: tuple[int, ...]
    reset: int | None = None
    tag_enable: int | None = None
    tags: tuple[int, ...] | None = None
    tag_masks: tuple[int, ...] | None = None

    REQUIRED_FIELDS = ("data", "masks")
    OPTIONAL_FIELDS = ("reset", "tag_enable", "tags", "tag_masks")

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "data", _check_vector("DataRequest", "data", self.data, N_BANKS, DATA_BITS)
        )
        object.__setattr__(
            self, "masks", _check_vector("DataRequest", "masks", self.masks, N_BANKS, DATA_BITS)
        )
        if self.reset is not None:
            object.__setattr__(self, "reset", _check_bit("DataRequest", "reset", self.reset))
        if self.tag_enable is not None:
            object.__setattr__(
                self, "tag_enable", _check_bit("DataRequest", "tag_enable", self.tag_enable)
            )
        if self.tags is not None:
            object.__setattr__(
                self, "tags", _check_vector("DataRequest", "tags", self.tags, N_WAYS, TAG_BITS)
            )
        if self.tag_masks is not None:
            object.__setattr__(
                self,
                "tag_masks",
                _check_vector("DataRequest", "tag_masks", self.tag_masks, N_WAYS, TAG_BITS),
            )

    @classmethod
    def from_mapping(cls, fields: object) -> "DataRequest":
        mapping = _require_mapping("DataRequest", fields)
        _check_exact_keys(
            "DataRequest",
            mapping,
            required=cls.REQUIRED_FIELDS,
            optional=cls.OPTIONAL_FIELDS,
        )
        return cls(**dict(mapping))


@dataclass(frozen=True)
class ControlRequest:
    """One asynchronous control transaction; at least one field is required.

    `clock_level` requests a single-variable clock phase change (0 lowers the
    clock through a falling edge, 1 raises it through a rising edge) without
    touching reset, tag_enable or the data/tag inputs.
    """

    reset: int | None = None
    tag_enable: int | None = None
    clock_level: int | None = None

    REQUIRED_FIELDS = ()
    OPTIONAL_FIELDS = ("reset", "tag_enable", "clock_level")

    def __post_init__(self) -> None:
        if self.reset is None and self.tag_enable is None and self.clock_level is None:
            raise TransactionValidationError(
                "ControlRequest: missing required field(s): reset, tag_enable or clock_level"
            )
        if self.reset is not None:
            object.__setattr__(self, "reset", _check_bit("ControlRequest", "reset", self.reset))
        if self.tag_enable is not None:
            object.__setattr__(
                self,
                "tag_enable",
                _check_bit("ControlRequest", "tag_enable", self.tag_enable),
            )
        if self.clock_level is not None:
            object.__setattr__(
                self,
                "clock_level",
                _check_bit("ControlRequest", "clock_level", self.clock_level),
            )

    @classmethod
    def from_mapping(cls, fields: object) -> "ControlRequest":
        mapping = _require_mapping("ControlRequest", fields)
        _check_exact_keys(
            "ControlRequest",
            mapping,
            required=cls.REQUIRED_FIELDS,
            optional=cls.OPTIONAL_FIELDS,
        )
        if not mapping:
            raise TransactionValidationError(
                "ControlRequest: missing required field(s): reset, tag_enable or clock_level"
            )
        return cls(**dict(mapping))


@dataclass(frozen=True)
class ResetRequest:
    """Assert asynchronous reset with a chosen enable level, then release idle."""

    tag_enable: int

    REQUIRED_FIELDS = ("tag_enable",)
    OPTIONAL_FIELDS = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "tag_enable", _check_bit("ResetRequest", "tag_enable", self.tag_enable)
        )

    @classmethod
    def from_mapping(cls, fields: object) -> "ResetRequest":
        mapping = _require_mapping("ResetRequest", fields)
        _check_exact_keys(
            "ResetRequest",
            mapping,
            required=cls.REQUIRED_FIELDS,
            optional=cls.OPTIONAL_FIELDS,
        )
        return cls(tag_enable=mapping["tag_enable"])


@dataclass(frozen=True)
class TagOutcome:
    """Result of one submitted tag transaction."""

    request: TagRequest
    emitted: bool
    accepted: bool
    acceptance: str
    response: Any
    expected_tags: tuple[int, ...]
    mask_domains: tuple[str, ...]
    completed: bool


@dataclass(frozen=True)
class DataOutcome:
    """Result of one submitted combinational data transaction."""

    request: DataRequest
    emitted: bool
    accepted: None
    acceptance: str
    response: Any
    expected_data: tuple[int, ...]
    mask_domains: tuple[str, ...]
    completed: bool


@dataclass(frozen=True)
class ControlOutcome:
    """Result of one submitted asynchronous control transaction."""

    request: ControlRequest
    emitted: bool
    accepted: None
    acceptance: str
    response: Any
    expected_tags: tuple[int, ...]
    expected_data: tuple[int, ...]
    completed: bool


@dataclass(frozen=True)
class ResetOutcome:
    """Result of an asynchronous reset assert/release transaction."""

    request: ResetRequest
    emitted: bool
    accepted: bool
    acceptance: str
    asserted_response: Any
    released_response: Any
    expected_tags_asserted: tuple[int, ...]
    expected_tags_released: tuple[int, ...]
    expected_data: tuple[int, ...]
    completed: bool


__all__ = [
    "TransactionValidationError",
    "TagRequest",
    "DataRequest",
    "ControlRequest",
    "ResetRequest",
    "TagOutcome",
    "DataOutcome",
    "ControlOutcome",
    "ResetOutcome",
]
