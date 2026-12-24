"""Transaction contract for the handshake-free FltWbDataPath interface.

The DUT has no ``valid``/``ready`` handshake: the producer side is the nine
``in_fromExus_*`` sources and the single acceptance point is the ``posedge``
sample. This module makes that separation explicit and validates the legal
input domain *before* anything reaches a physical pin:

* :class:`SourceRequest` is one emitted source request. It requires all four
  fields (``source``, ``wen``, ``pdest``, ``data``); a missing field or an
  unknown key is an error, never silently zero-filled.
* :func:`validate_input_state` checks the resulting nine-source state for the
  documented legal-domain rule: a merge slot may have at most one valid source,
  or two sources with the *same* destination and data ("compatible
  same-destination"). The arbitrary conflicting double-source case is
  out-of-domain while OPEN-ENV-01 is open, so it is rejected instead of being
  turned into a functional expectation.

Request emission, acceptance, response and end live in
:class:`~env.FltWbDataPathEnv`: ``emit``/``emit_all`` only stage pins,
``accept`` advances the clock to the acceptance edge, ``response`` reads the
one-cycle registered writeback and ``finish`` closes the direct comparison.
Scenarios never need raw pins or their own ``Step``.
"""

from dataclasses import dataclass
from typing import Mapping

from .bundle import DATA_WIDTH, PDEST_WIDTH, SOURCE_PORTS, WEN_WIDTH

DATA_MASK = (1 << DATA_WIDTH) - 1
PDEST_MASK = (1 << PDEST_WIDTH) - 1

# Logical source name -> writeback slot it feeds.
SOURCE_TO_SLOT = {
    "eu0_2": 0,
    "eu1_0": 0,
    "eu1_1": 1,
    "eu1_2": 2,
    "eu1_3": 3,
    "eu0_6": 4,
    "eu0_7": 5,
    "eu0_8": 6,
    "eu2_0": 6,
}

# Writeback slot -> the source(s) that can drive it (slot0/slot6 merge two).
SLOT_SOURCES = {
    0: ("eu0_2", "eu1_0"),
    1: ("eu1_1",),
    2: ("eu1_2",),
    3: ("eu1_3",),
    4: ("eu0_6",),
    5: ("eu0_7",),
    6: ("eu0_8", "eu2_0"),
}

# Merge slots and their two sources; only these have a two-source legal-domain
# constraint.
MERGE_SOURCES = {
    0: ("eu0_2", "eu1_0"),
    6: ("eu0_8", "eu2_0"),
}

REQUEST_FIELDS = ("source", "wen", "pdest", "data")


class TransactionError(ValueError):
    """Base class for transaction contract violations."""


class UnknownFieldError(TransactionError):
    """A request mapping contains a key that is not part of the contract."""


class MissingFieldError(TransactionError):
    """A request mapping omits one or more required fields."""


class UnknownSourceError(TransactionError):
    """The logical source name is not one of the nine real DUT sources."""


class FieldRangeError(TransactionError):
    """A field value is outside its declared bit width."""


class IllegalRequestError(TransactionError):
    """The request is outside the confirmed legal input domain."""


def _as_wen(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise FieldRangeError(f"wen must be exactly 0 or 1 (got {value!r})")


def _as_uint(value, width, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise FieldRangeError(f"{name} must be an integer (got {value!r})")
    if value < 0 or value > (1 << width) - 1:
        raise FieldRangeError(
            f"{name}={value} does not fit in {width} bits (0..{(1 << width) - 1})"
        )
    return value


@dataclass(frozen=True)
class SourceRequest:
    """One request emitted on one logical upstream source.

    All four fields are mandatory. ``wen=0`` is an explicit idle request, not an
    omission: callers must still state the source and payload, so a missing
    field can never be mistaken for a deliberate zero.
    """

    source: str
    wen: int
    pdest: int
    data: int

    def __post_init__(self):
        if self.source not in SOURCE_PORTS:
            raise UnknownSourceError(
                f"unknown source {self.source!r}; expected one of {sorted(SOURCE_PORTS)}"
            )
        wen = _as_wen(self.wen)
        pdest = _as_uint(self.pdest, PDEST_WIDTH, "pdest")
        data = _as_uint(self.data, DATA_WIDTH, "data")
        object.__setattr__(self, "wen", wen)
        object.__setattr__(self, "pdest", pdest)
        object.__setattr__(self, "data", data)

    @classmethod
    def from_mapping(cls, mapping):
        """Build a request from a mapping, rejecting unknown/missing fields."""
        if not isinstance(mapping, Mapping):
            raise TypeError(
                "request must be a SourceRequest or mapping, "
                f"got {type(mapping).__name__}"
            )
        keys = set(mapping)
        unknown = sorted(keys - set(REQUEST_FIELDS))
        if unknown:
            raise UnknownFieldError(
                f"unknown request field(s) {unknown}; "
                f"allowed fields are {list(REQUEST_FIELDS)}"
            )
        missing = [field for field in REQUEST_FIELDS if field not in mapping]
        if missing:
            raise MissingFieldError(
                f"missing request field(s) {missing}; "
                f"all of {list(REQUEST_FIELDS)} are required"
            )
        return cls(
            source=mapping["source"],
            wen=mapping["wen"],
            pdest=mapping["pdest"],
            data=mapping["data"],
        )

    @property
    def slot(self):
        return SOURCE_TO_SLOT[self.source]

    def as_input(self):
        return (self.wen, self.pdest, self.data)


def coerce_request(value):
    """Return a :class:`SourceRequest` for a request object or mapping."""
    if isinstance(value, SourceRequest):
        return value
    if isinstance(value, Mapping):
        return SourceRequest.from_mapping(value)
    raise TypeError(
        f"request must be a SourceRequest or mapping, got {type(value).__name__}"
    )


def state_from_inputs(inputs):
    """Copy a ``source -> (wen, pdest, data)`` snapshot into a mutable dict."""
    return {source: tuple(inputs[source]) for source in SOURCE_PORTS}


def apply_requests(state, requests):
    """Return a new input-state dict with ``requests`` applied."""
    updated = state_from_inputs(state)
    for request in requests:
        updated[request.source] = request.as_input()
    return updated


def merge_slot_conflict(slot, state):
    """Return the conflict description for one merge slot, or ``None``.

    A double-source frame is only tolerated when both sources carry the same
    destination and data (the compatible same-destination case named by the
    design contract). Differing payloads are the OPEN-ENV-01 conflict and are
    out of the current legal domain, so they are not converted into an oracle
    expectation.
    """
    sources = MERGE_SOURCES.get(slot)
    if not sources:
        return None
    active = []
    for source in sources:
        wen, pdest, data = state[source]
        if wen:
            active.append((source, pdest, data))
    if len(active) < 2:
        return None
    (first, first_pdest, first_data), (second, second_pdest, second_data) = active[:2]
    if (first_pdest, first_data) == (second_pdest, second_data):
        return None
    return (
        f"slot{slot}: {first} and {second} both wen=1 with conflicting payloads "
        f"(pdest 0x{first_pdest:02x}/0x{second_pdest:02x}, "
        f"data 0x{first_data:016x}/0x{second_data:016x}); OPEN-ENV-01"
    )


def validate_input_state(state):
    """Reject the documented out-of-domain merge conflicts.

    ``state`` must contain all nine sources as ``(wen, pdest, data)``. Only the
    arbitrary conflicting double-source frame is rejected; every single-source
    and the compatible same-destination frame stays in the legal domain.
    """
    problems = []
    for slot in MERGE_SOURCES:
        conflict = merge_slot_conflict(slot, state)
        if conflict:
            problems.append(conflict)
    if problems:
        raise IllegalRequestError(
            "request set is outside the confirmed legal input domain: "
            + "; ".join(problems)
            + ". Provide the upstream scheduling contract before driving a "
            "conflicting frame."
        )


def validate_request_batch(state, requests):
    """Validate requests applied to ``state`` as one same-cycle frame.

    Rejects duplicate requests for the same source, unknown/missing fields (via
    :func:`coerce_request`) and the merge-slot conflict described above.
    """
    requests = tuple(coerce_request(request) for request in requests)
    seen = set()
    duplicates = []
    for request in requests:
        if request.source in seen:
            duplicates.append(request.source)
        seen.add(request.source)
    if duplicates:
        raise IllegalRequestError(
            "the same source is emitted more than once in one frame: "
            + ", ".join(sorted(set(duplicates)))
        )
    updated = apply_requests(state, requests)
    validate_input_state(updated)
    return updated


__all__ = [
    "DATA_MASK",
    "PDEST_MASK",
    "MERGE_SOURCES",
    "SOURCE_TO_SLOT",
    "SLOT_SOURCES",
    "SOURCE_PORTS",
    "WEN_WIDTH",
    "REQUEST_FIELDS",
    "TransactionError",
    "UnknownFieldError",
    "MissingFieldError",
    "UnknownSourceError",
    "FieldRangeError",
    "IllegalRequestError",
    "SourceRequest",
    "coerce_request",
    "state_from_inputs",
    "apply_requests",
    "merge_slot_conflict",
    "validate_input_state",
    "validate_request_batch",
]
