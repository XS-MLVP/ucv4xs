"""Queue leaf transactions and immutable observations returned by the environment."""

from collections.abc import Mapping
from dataclasses import dataclass

from suites.cache.l2.testbenches.queue.coverage import (
    EXTRA_FIELDS,
    EXTRA_WIDTHS,
    PAYLOAD_FIELDS,
    PAYLOAD_WIDTHS,
    Payload,
    QueueEdge,
    ResetTransition,
)


ZERO_EXTRAS = (0,) * len(EXTRA_FIELDS)


def _validate_fields(group, values, fields, widths) -> None:
    if not isinstance(values, tuple) or len(values) != len(fields):
        raise ValueError(
            f"Queue {group} must supply all fields in order: {', '.join(fields)}"
        )
    for field, width, value in zip(fields, widths, values, strict=True):
        if type(value) is not int or not 0 <= value < (1 << width):
            raise ValueError(
                f"Queue {group}.{field} requires an unsigned {width}-bit integer"
            )


def validate_payload(values: Payload) -> None:
    _validate_fields("payload", values, PAYLOAD_FIELDS, PAYLOAD_WIDTHS)


def _ordered_fields(group: str, values: Mapping[str, int], fields: tuple[str, ...]):
    if not isinstance(values, Mapping):
        raise TypeError(f"Queue {group} requires a mapping of field names to values")
    missing = set(fields) - values.keys()
    unknown = values.keys() - set(fields)
    if missing or unknown:
        raise ValueError(
            f"Queue {group} field mismatch: missing={sorted(missing)}, "
            f"unknown={sorted(map(repr, unknown))}"
        )
    return tuple(values[field] for field in fields)


@dataclass(frozen=True)
class Offer:
    """One complete proposal for a rising edge, with a test-assigned attempt UID.

    Every payload field and every extras field is required at this API boundary;
    callers must use ``ZERO_EXTRAS`` explicitly for the quiet leaf stimulus.
    Attribute validation only establishes port encodings. Current producer
    permissions and business-domain combinations remain OPEN.
    """

    uid: int
    payload: Payload
    extras: tuple[int, ...]

    def __post_init__(self):
        if type(self.uid) is not int or self.uid < 0:
            raise ValueError("Queue proposal UID must be a nonnegative integer")
        validate_payload(self.payload)
        _validate_fields("extras", self.extras, EXTRA_FIELDS, EXTRA_WIDTHS)

    @classmethod
    def from_fields(
        cls,
        uid: int,
        *,
        payload: Mapping[str, int],
        extras: Mapping[str, int],
    ) -> "Offer":
        """Construct an offer from two complete named groups in port order."""
        ordered_payload = _ordered_fields("payload", payload, PAYLOAD_FIELDS)
        ordered_extras = _ordered_fields("extras", extras, EXTRA_FIELDS)
        return cls(uid, ordered_payload, ordered_extras)


@dataclass(frozen=True)
class QueueSnapshot:
    """Coherent stable sample of all public channels, with valid guarding data."""

    reset: bool
    ready: bool
    enq: Payload | None
    extras: tuple[int, ...] | None
    head: Payload | None
    raw_enq: Payload

    @property
    def transfer(self) -> Payload | None:
        return self.head if self.ready and not self.reset else None


@dataclass(frozen=True, kw_only=True)
class QueueCycle(QueueEdge):
    """One checked edge, with monitor observations and separate UID attribution.

    offered_uid identifies a proposal verified on the input pins. Acceptance
    and rejection are predictions from history. delivered_uid associates the
    observed transfer with the expected UID after comparing all five fields.
    """

    offered_uid: int | None
    expected_accepted_uid: int | None
    expected_rejected_uid: int | None
    delivered_uid: int | None
    idle_payload: Payload | None = None


@dataclass(frozen=True, kw_only=True)
class QueueReset(ResetTransition):
    """Settled reset window and the logical UIDs cancelled by assertion."""

    cancelled_uids: tuple[int, ...]
