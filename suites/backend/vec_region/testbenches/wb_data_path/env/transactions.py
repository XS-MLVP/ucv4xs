"""Transaction types and legal-domain validation for WbDataPath.

The DUT has no ready/valid handshake.  The transaction lifecycle used by the
environment and tests is:

* **emit** - write one all-lane request tuple onto ``wb_req`` *without* advancing
  the clock.  Emission is not acceptance.
* **accept** - on a ``posedge clock`` with ``wen=1`` the DUT captures that lane;
  acceptance is observed as the post-edge ``wb0`` write enable/payload.
* **response** - the ``wb0`` response is visible on the same post-edge snapshot,
  and ``wb1`` data follows one further edge.
* **finish** - drain the ``wb1`` tail and settle every injected write's compare
  obligation; it never fabricates responses or resets to erase debt.
* **reset** - an asynchronous high ``reset`` cancels the ``wb0`` write enables
  (and any still-pending ``wb1`` obligation); the first edge after release
  resumes normal input sampling.

All legal-domain checks live at this constructor/API boundary.  Unknown keys,
missing lanes/fields, wrong lane counts and over-width ``wen``/``pdest``/``data``
raise :class:`StimulusError` instead of being ignored or zero-filled.  These are
stimulus errors (``R-INPUT-CONTRACT``), never DUT functional failures.

Unknown power-up/reset payload values are represented as ``None`` in the
reference expectations; they are never silently compared as zero.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from .bundle import LANES

LANE_INDEX = {lane: index for index, lane in enumerate(LANES)}
INDEX_LANE = dict(enumerate(LANES))

FIELDS = ("wen", "pdest", "data")
FIELD_WIDTHS = {"wen": 1, "pdest": 7, "data": 128}
P_DEST_LIMIT = 1 << FIELD_WIDTHS["pdest"]
DATA_LIMIT = 1 << FIELD_WIDTHS["data"]


class StimulusError(ValueError):
    """A request violated the legal transaction domain; it is not DUT FAIL."""


def lane_index(lane) -> int:
    """Resolve a lane name or index to its fixed position, or raise."""

    if isinstance(lane, bool):
        raise StimulusError(f"lane must be a name or integer index, got {lane!r}")
    if isinstance(lane, int):
        if not 0 <= lane < len(LANES):
            raise StimulusError(f"lane index out of range 0..{len(LANES) - 1}: {lane!r}")
        return lane
    if isinstance(lane, str):
        try:
            return LANE_INDEX[lane]
        except KeyError:
            raise StimulusError(
                f"unknown lane {lane!r}; expected one of {LANES}"
            ) from None
    raise StimulusError(f"lane must be a name or integer index, got {type(lane).__name__}")


@dataclass(frozen=True)
class LaneRequest:
    """One lane's write request for a single rising edge."""

    wen: int
    pdest: int = 0
    data: int = 0

    def __post_init__(self):
        for name in FIELDS:
            value = getattr(self, name)
            if isinstance(value, bool):
                if name != "wen":
                    raise StimulusError(f"{name} must be an integer, not bool")
                object.__setattr__(self, name, int(value))
                continue
            if not isinstance(value, int):
                raise StimulusError(
                    f"{name} must be an integer, got {type(value).__name__}"
                )
        if self.wen not in (0, 1):
            raise StimulusError(f"wen must be 0 or 1, got {self.wen!r}")
        if not 0 <= self.pdest < P_DEST_LIMIT:
            raise StimulusError(
                f"pdest out of 7-bit range [0, {P_DEST_LIMIT - 1}]: {self.pdest!r}"
            )
        if not 0 <= self.data < DATA_LIMIT:
            raise StimulusError(
                f"data out of 128-bit range [0, {DATA_LIMIT - 1}]"
            )

    @classmethod
    def from_mapping(cls, mapping, *, context="request"):
        """Build from a mapping that must contain exactly ``wen``/``pdest``/``data``."""

        if not isinstance(mapping, Mapping):
            raise StimulusError(
                f"{context}: expected a mapping, got {type(mapping).__name__}"
            )
        unknown = set(mapping) - set(FIELDS)
        if unknown:
            raise StimulusError(f"{context}: unknown field(s) {sorted(unknown)}")
        missing = set(FIELDS) - set(mapping)
        if missing:
            raise StimulusError(f"{context}: missing field(s) {sorted(missing)}")
        return cls(mapping["wen"], mapping["pdest"], mapping["data"])

    def as_mapping(self) -> dict:
        return {"wen": self.wen, "pdest": self.pdest, "data": self.data}


def _coerce_lane_request(value, *, context) -> LaneRequest:
    if isinstance(value, LaneRequest):
        return value
    if isinstance(value, Mapping):
        return LaneRequest.from_mapping(value, context=context)
    raise StimulusError(
        f"{context}: expected LaneRequest or mapping, got {type(value).__name__}"
    )


def normalize_requests(requests) -> tuple:
    """Return one validated :class:`LaneRequest` per fixed lane.

    ``requests`` may be a mapping keyed by lane name or a sequence of exactly
    seven entries.  Unknown/missing lanes or fields, extra entries and bad
    widths raise :class:`StimulusError`; nothing is silently repaired.
    """

    if isinstance(requests, Mapping):
        unknown = set(requests) - set(LANES)
        if unknown:
            raise StimulusError(f"unknown lane(s) {sorted(unknown)}")
        missing = set(LANES) - set(requests)
        if missing:
            raise StimulusError(f"missing lane(s) {sorted(missing)}")
        return tuple(
            _coerce_lane_request(requests[lane], context=f"lane {lane}")
            for lane in LANES
        )

    if isinstance(requests, (str, bytes)):
        raise StimulusError(
            f"requests must be a lane mapping or a 7-element sequence, got {type(requests).__name__}"
        )
    try:
        items = tuple(requests)
    except TypeError:
        raise StimulusError(
            "requests must be a lane mapping or a 7-element sequence, "
            f"got {type(requests).__name__}"
        ) from None
    if len(items) != len(LANES):
        raise StimulusError(
            f"expected {len(LANES)} lane requests, got {len(items)}"
        )
    return tuple(
        _coerce_lane_request(item, context=f"lane {LANES[index]} (index {index})")
        for index, item in enumerate(items)
    )


IDLE_REQUEST = LaneRequest(wen=0, pdest=0, data=0)


def idle_requests() -> tuple:
    """Return one idle (wen=0) request per lane in fixed lane order."""

    return tuple(IDLE_REQUEST for _ in LANES)


def single_lane_request(lane, pdest=0, data=0, *, wen=1) -> tuple:
    """Build a full all-lane tuple with one lane set and the rest idle."""

    index = lane_index(lane)
    values = [IDLE_REQUEST] * len(LANES)
    values[index] = LaneRequest(wen=wen, pdest=pdest, data=data)
    return tuple(values)


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable all-lane snapshot captured at one observation point."""

    phase: str
    tick: int
    reset: int
    req_wen: tuple
    req_pdest: tuple
    req_data: tuple
    wb0_wen: tuple
    wb0_pdest: tuple
    wb0_data: tuple
    wb1_data: tuple

    def __post_init__(self):
        width = len(LANES)
        for name in (
            "req_wen",
            "req_pdest",
            "req_data",
            "wb0_wen",
            "wb0_pdest",
            "wb0_data",
            "wb1_data",
        ):
            if len(getattr(self, name)) != width:
                raise ValueError(f"{name} must have {width} lanes")

    def request(self, lane: str) -> LaneRequest:
        index = LANE_INDEX[lane]
        return LaneRequest(
            self.req_wen[index], self.req_pdest[index], self.req_data[index]
        )


def requests_from_snapshot(snapshot: CycleSnapshot) -> tuple:
    """Recover the per-lane input tuple from a captured snapshot."""

    return tuple(snapshot.request(lane) for lane in LANES)


def request_payload(requests) -> dict:
    """Encode a validated per-lane request tuple into the driver mapping."""

    payload = {}
    for lane, request in zip(LANES, normalize_requests(requests)):
        payload[lane] = {
            "wen": request.wen,
            "pdest": request.pdest,
            "data": request.data,
        }
    return payload
