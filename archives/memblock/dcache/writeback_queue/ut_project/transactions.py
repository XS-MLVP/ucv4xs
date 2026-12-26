"""Transaction payloads and independent identity/encoding helpers.

The helpers here are derived from the design/verification specifications, not
from live DUT outputs.  They are used by the environment driver and checker
to validate payload ranges and to compute expected source/channel/opcode/beat
values independently.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

NUM_ENTRIES = 18
FIRST_SOURCE_ID = 0x11
LAST_SOURCE_ID = 0x22

REQ_FIELDS = ("param", "voluntary", "hasData", "corrupt", "addr", "data")
REQ_FIELD_WIDTHS = {
    "param": 3,
    "voluntary": 1,
    "hasData": 1,
    "corrupt": 1,
    "addr": 48,
    "data": 512,
}


class TransactionFieldError(ValueError):
    """Raised when a request payload is missing a field or outside its domain."""


def source_for_index(index: int) -> int:
    if not 0 <= index < NUM_ENTRIES:
        raise ValueError(f"entry index out of range: {index}")
    return FIRST_SOURCE_ID + index


def index_for_source(source: int) -> int:
    if not FIRST_SOURCE_ID <= source <= LAST_SOURCE_ID:
        raise ValueError(f"source outside 0x11..0x22: {source}")
    return source - FIRST_SOURCE_ID


def expected_opcode(voluntary: int, hasData: int) -> int:
    return (1 << 2) | ((int(voluntary) & 1) << 1) | (int(hasData) & 1)


def expected_channel(addr: int) -> int:
    return (int(addr) >> 6) & 1


def expected_size() -> int:
    return 6


@dataclass(frozen=True)
class WritebackRequest:
    """One upstream io.req writeback request with validated field domains."""

    param: int
    voluntary: int
    hasData: int
    corrupt: int
    addr: int
    data: int

    def __post_init__(self) -> None:
        for field, width in REQ_FIELD_WIDTHS.items():
            value = getattr(self, field)
            if not isinstance(value, int) or isinstance(value, bool):
                raise TransactionFieldError(f"{field} must be an integer")
            if not 0 <= value < (1 << width):
                raise TransactionFieldError(
                    f"{field} out of range for {width} bits: {value}"
                )
        if self.voluntary not in (0, 1):
            raise TransactionFieldError(f"voluntary must be 0/1: {self.voluntary}")
        if self.hasData not in (0, 1):
            raise TransactionFieldError(f"hasData must be 0/1: {self.hasData}")
        if self.corrupt not in (0, 1):
            raise TransactionFieldError(f"corrupt must be 0/1: {self.corrupt}")

    @property
    def channel(self) -> int:
        return expected_channel(self.addr)

    @property
    def opcode(self) -> int:
        return expected_opcode(self.voluntary, self.hasData)

    @property
    def beats(self) -> int:
        return 2 if self.hasData else 1

    def beat_data(self, beat_index: int) -> int:
        if not 0 <= beat_index < self.beats:
            raise IndexError(f"beat index {beat_index} out of range for {self.beats} beats")
        if not self.hasData:
            return 0
        if beat_index == 0:
            return self.data & ((1 << 256) - 1)
        return (self.data >> 256) & ((1 << 256) - 1)

    def to_payload(self) -> Dict[str, int]:
        """Return the exact mapping accepted by the request Bundle."""

        return {
            "param": self.param,
            "voluntary": self.voluntary,
            "hasData": self.hasData,
            "corrupt": self.corrupt,
            "addr": self.addr,
            "data": self.data,
        }


def expected_release_fields(
    request: WritebackRequest, source: int, beat_index: int
) -> Dict[str, int]:
    """Independent expected C-channel fields for one handshake beat.

    The expected value is computed only from the accepted request history and
    the inferred opcode/size/beat mapping (WQ-FP-001..003), never from DUT
    outputs or internal state.
    """

    return {
        "opcode": expected_opcode(request.voluntary, request.hasData),
        "param": request.param,
        "size": expected_size(),
        "source": int(source),
        "address": request.addr,
        "data": request.beat_data(beat_index),
        "corrupt": request.corrupt,
    }


def expected_release_stream(
    request: WritebackRequest, source: int
) -> Tuple[Dict[str, int], ...]:
    """Return the complete expected C response beat stream for one request."""

    return tuple(
        expected_release_fields(request, source, beat_index)
        for beat_index in range(request.beats)
    )


def requires_grant_ack(request: WritebackRequest) -> bool:
    """Whether the independent lifecycle rule requires a matching D ReleaseAck."""

    return bool(request.voluntary)


def minimal_legal_probe_request() -> WritebackRequest:
    """Smallest single-beat ProbeAck request with fixed expected outputs."""

    return WritebackRequest(
        param=0, voluntary=0, hasData=0, corrupt=0, addr=0x1000, data=0
    )


def minimal_legal_release_data_request() -> WritebackRequest:
    """Minimal two-beat ReleaseData request with fixed expected outputs."""

    low = (1 << 255) | 0x1234
    high = (1 << 254) | 0xABCD
    return WritebackRequest(
        param=7,
        voluntary=1,
        hasData=1,
        corrupt=1,
        addr=0x0040,
        data=(high << 256) | low,
    )


def validate_payload(payload: Dict[str, int]) -> WritebackRequest:
    """Reject missing/extra/out-of-range request payload fields without defaults."""

    if not isinstance(payload, dict):
        raise TransactionFieldError("request payload must be a mapping")
    missing = [name for name in REQ_FIELDS if name not in payload]
    extra = sorted(set(payload) - set(REQ_FIELDS))
    if missing:
        raise TransactionFieldError("request payload missing field(s): " + ", ".join(missing))
    if extra:
        raise TransactionFieldError("request payload has unknown field(s): " + ", ".join(extra))
    return WritebackRequest(**{name: payload[name] for name in REQ_FIELDS})


__all__ = [
    "FIRST_SOURCE_ID",
    "LAST_SOURCE_ID",
    "NUM_ENTRIES",
    "REQ_FIELDS",
    "REQ_FIELD_WIDTHS",
    "TransactionFieldError",
    "WritebackRequest",
    "expected_channel",
    "expected_opcode",
    "expected_release_fields",
    "expected_release_stream",
    "expected_size",
    "index_for_source",
    "minimal_legal_probe_request",
    "minimal_legal_release_data_request",
    "requires_grant_ack",
    "source_for_index",
    "validate_payload",
]
