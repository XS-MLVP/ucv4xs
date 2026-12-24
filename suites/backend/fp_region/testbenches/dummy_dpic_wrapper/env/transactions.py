"""Transaction types for ``DummyDPICWrapper_PhyFpRegState``.

One transaction is one ``clock`` rising edge with a complete, legal input
payload: 256 64-bit values, an 8-bit core id and the reset level that was
visible at the edge.  The identity of a transaction is its channel index (the
fixed mapping ``io_bits_value_i -> argument i``) and its edge sequence; there is
no handshake, tag or queue in this DUT.

Missing fields are rejected here rather than filled with zero: a payload always
has exactly 256 values.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from .bundle import COREID_WIDTH, VALUE_COUNT, VALUE_WIDTH

#: The only keys a stable transaction mapping may contain.
STIMULUS_FIELDS = frozenset({"reset", "values", "coreid"})


class TransactionError(ValueError):
    """A transaction is not a legal input to this DUT."""


def _normalize_values(values: Sequence[int]) -> tuple[int, ...]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise TransactionError("values must be a sequence of 256 integers")
    if len(values) != VALUE_COUNT:
        raise TransactionError(
            f"values must contain exactly {VALUE_COUNT} entries, got {len(values)}; "
            "missing channels are not filled with zero"
        )
    normalized: list[int] = []
    for index, value in enumerate(values):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TransactionError(f"values[{index}] is not an integer: {value!r}")
        if not 0 <= value < (1 << VALUE_WIDTH):
            raise TransactionError(
                f"values[{index}]={value} does not fit {VALUE_WIDTH} bits"
            )
        normalized.append(value)
    return tuple(normalized)


@dataclass(frozen=True)
class Stimulus:
    """One legal input edge: reset level, 256 values and core id."""

    reset: int
    values: tuple[int, ...]
    coreid: int

    def __post_init__(self) -> None:
        if self.reset not in (0, 1):
            raise TransactionError(f"reset must be 0 or 1, got {self.reset!r}")
        object.__setattr__(self, "values", _normalize_values(self.values))
        if isinstance(self.coreid, bool) or not isinstance(self.coreid, int):
            raise TransactionError(f"coreid is not an integer: {self.coreid!r}")
        if not 0 <= self.coreid < (1 << COREID_WIDTH):
            raise TransactionError(
                f"coreid={self.coreid} does not fit {COREID_WIDTH} bits"
            )

    @property
    def enable(self) -> int:
        return 0 if self.reset else 1

    @classmethod
    def from_mapping(cls, fields: Mapping[str, object]) -> "Stimulus":
        """Build a request from an explicit mapping.

        This is the stable admission boundary for callers that carry a field
        dictionary: unknown keys and missing keys are rejected with a typed
        ``TransactionError`` instead of being ignored or zero-filled.  The
        returned object is validated by the normal dataclass constructor.
        """

        if not isinstance(fields, Mapping):
            raise TransactionError(
                f"stimulus fields must be a mapping, got {type(fields).__name__}"
            )
        unknown = sorted(set(fields) - STIMULUS_FIELDS)
        if unknown:
            raise TransactionError(
                f"unknown stimulus field(s): {unknown}; "
                f"allowed fields are {sorted(STIMULUS_FIELDS)}"
            )
        missing = sorted(STIMULUS_FIELDS - set(fields))
        if missing:
            raise TransactionError(
                f"missing stimulus field(s): {missing}; "
                "missing fields are never filled with a default"
            )
        return cls(
            reset=fields["reset"],
            values=fields["values"],
            coreid=fields["coreid"],
        )

    @classmethod
    def minimal(cls) -> "Stimulus":
        """Return a minimal legal representative request, not a boundary sample.

        The independent expected answer for this request is simply "these are
        the written inputs"; later API tests start from this shape and replace
        fields with distinguishable values.
        """

        return cls(reset=0, values=(0,) * VALUE_COUNT, coreid=0)


@dataclass(frozen=True)
class Emission:
    """One request written to the DUT input pins.

    ``sequence`` is the environment's monotonic transaction id (not a DUT tag:
    this DUT has no handshake or transaction id).  An emission only means the
    complete payload was offered; it does **not** mean the edge was accepted or
    that any DPI response happened.
    """

    sequence: int
    request: Stimulus


@dataclass(frozen=True)
class PinSnapshot:
    """One immutable snapshot of the input pins at a rising edge.

    ``values`` is ordered by channel index ``0..255``; ``sequence`` is the
    monitor's monotonic event id and ``tick`` the simulator tick of the edge.
    """

    sequence: int
    tick: int
    clock: int
    reset: int
    values: tuple[int, ...]
    coreid: int


@dataclass(frozen=True)
class Acceptance:
    """One rising-edge sampling event for an emitted request.

    ``accepted`` is the contract-level accept decision for this edge
    (``enable = ~reset = 1``).  It is derived from the edge snapshot, not from
    the DPI response: with ``reset=1`` the edge is *suppressed* and the request
    is not accepted.  A separate :class:`DpiBoundaryObservation` carries the
    response domain, which may be unavailable in this build.
    """

    emission: Emission
    snapshot: PinSnapshot

    @property
    def accepted(self) -> bool:
        return self.snapshot.reset == 0

    @property
    def suppressed(self) -> bool:
        return not self.accepted


@dataclass(frozen=True)
class DpiCall:
    """One recorded DPI-boundary call (only available with a real endpoint)."""

    sequence: int
    tick: int
    values: tuple[int, ...]
    coreid: int


@dataclass(frozen=True)
class DpiBoundaryObservation:
    """What (if anything) was observable at the DPI call boundary.

    ``present=False`` means no endpoint/record was available in this build, so
    call count and actual arguments are *unknown*, not verified zero.  The
    environment never fabricates calls to satisfy a comparison.
    """

    present: bool
    calls: tuple[DpiCall, ...] | None
    reason: str
