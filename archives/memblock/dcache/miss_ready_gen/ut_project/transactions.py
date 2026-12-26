"""Transaction types for the MissReadyGen combinational pass-through DUT.

MissReadyGen has four independent combinational channels: each channel forwards
`io_in_i_valid` and every exported payload field to
`io_queryMQ_i_req_valid` / `io_queryMQ_i_req_bits_*`, and forwards
`io_queryMQ_i_ready` back to `io_in_i_ready`.  There is no clock, reset,
handshake acceptance or internal state.  A transaction is therefore one full
four-channel input vector together with a four-bit query-ready bitmap, and an
observation is the frozen snapshot of all real outputs sampled at the same
combinational evaluation point.

The transaction API keeps four stages distinct:

* **request emission** - a :class:`StimulusVector` carries every producer
  `valid`/payload field plus the MissQueue `query_ready` bitmap and is
  applied through `MissReadyGenEnv.apply` / `evaluate` (or
  `MissReadyGenInputDriver.send`);
* **acceptance** - not modeled: the DUT has no clock edge, reset, state or
  handshake consumption, so emitting a vector never implies an accepted
  transaction and no acceptance counter exists;
* **response** - :class:`ObservationVector` pairs the frozen stimulus with
  the :class:`OutputSnapshot` captured at the same `CombStable` evaluation
  point;
* **completion** - `MissReadyGenEnv.finish` verifies that every captured
  observation was consumed, all pins keep unique ownership and no comparison
  failed, without inventing responses or resetting the DUT.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from env.bundle import (
    CHANNEL_COUNT,
    CHANNEL_FIELDS,
    FIELD_WIDTHS,
    PayloadShapeError,
    channel_fields,
    validate_payload,
)


def zero_payload(channel: int) -> dict[str, int]:
    """Explicit all-zero payload for one channel.

    This helper exists for readable scenario setup; it is never used as an
    implicit fallback for a missing field or channel.
    """

    return {name: 0 for name in channel_fields(channel)}


def _freeze_request_payload(channel: int, bits: Mapping[str, Any]) -> Mapping[str, int]:
    return MappingProxyType(validate_payload(channel, bits))


def _coerce_bit(value: Any, label: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if not isinstance(value, int) or value not in (0, 1):
        raise ValueError(f"{label} must be 0 or 1, got {value!r}")
    return value


@dataclass(frozen=True)
class ChannelRequest:
    """One channel's producer request: valid plus the real exported payload."""

    channel: int
    valid: int
    bits: Mapping[str, int]

    def __post_init__(self) -> None:
        if not isinstance(self.channel, int) or isinstance(self.channel, bool):
            raise TypeError(f"channel must be an integer, got {self.channel!r}")
        if self.channel not in CHANNEL_FIELDS:
            raise ValueError(
                f"channel must be in 0..{CHANNEL_COUNT - 1}, got {self.channel!r}"
            )
        object.__setattr__(self, "valid", _coerce_bit(self.valid, "valid"))
        if not isinstance(self.bits, Mapping):
            raise PayloadShapeError(
                f"channel {self.channel} bits must be a field mapping, "
                f"got {type(self.bits).__name__}"
            )
        object.__setattr__(
            self, "bits", _freeze_request_payload(self.channel, self.bits)
        )

    def field(self, name: str) -> int:
        return self.bits[name]


@dataclass(frozen=True)
class StimulusVector:
    """Emitted request vector for all four channels at one evaluation point.

    This is the request-emission record only.  Driving it does not model a
    clock-edge acceptance or any state transition.
    """

    channels: tuple[ChannelRequest, ...]
    query_ready: int
    tag: str = ""

    def __post_init__(self) -> None:
        requests = tuple(self.channels)
        if any(not isinstance(req, ChannelRequest) for req in requests):
            raise TypeError("channels must contain ChannelRequest instances")
        if len(requests) != CHANNEL_COUNT:
            raise ValueError(
                f"stimulus must contain exactly {CHANNEL_COUNT} channels, "
                f"got {len(requests)}"
            )
        by_channel = {req.channel: req for req in requests}
        if set(by_channel) != set(range(CHANNEL_COUNT)) or len(by_channel) != len(requests):
            raise ValueError(
                "stimulus must contain each channel 0..3 exactly once; "
                f"got channels {[req.channel for req in requests]}"
            )
        object.__setattr__(
            self, "channels", tuple(by_channel[index] for index in range(CHANNEL_COUNT))
        )
        ready = self.query_ready
        if isinstance(ready, bool):
            ready = int(ready)
        if not isinstance(ready, int) or not 0 <= ready < (1 << CHANNEL_COUNT):
            raise ValueError(
                f"query_ready must be a {CHANNEL_COUNT}-bit bitmap, got {self.query_ready!r}"
            )
        object.__setattr__(self, "query_ready", ready)
        if not isinstance(self.tag, str):
            raise TypeError(f"tag must be a string, got {type(self.tag).__name__}")

    def channel(self, index: int) -> ChannelRequest:
        if not isinstance(index, int) or not 0 <= index < CHANNEL_COUNT:
            raise ValueError(
                f"channel index must be in 0..{CHANNEL_COUNT - 1}, got {index!r}"
            )
        return self.channels[index]

    def valid_bitmap(self) -> int:
        return sum(int(req.valid) << req.channel for req in self.channels)

    def ready_for(self, channel: int) -> int:
        return (self.query_ready >> channel) & 1

    def payloads(self) -> tuple[Mapping[str, int], ...]:
        return tuple(req.bits for req in self.channels)


def _coerce_payload_map(
    payloads: Mapping[int, Mapping[str, Any]] | Sequence[Mapping[str, Any]],
) -> dict[int, Mapping[str, Any]]:
    if isinstance(payloads, Mapping):
        provided = {int(channel): bits for channel, bits in payloads.items()}
    elif isinstance(payloads, Sequence) and not isinstance(payloads, (str, bytes)):
        if len(payloads) != CHANNEL_COUNT:
            raise PayloadShapeError(
                f"payload sequence must contain {CHANNEL_COUNT} channel mappings, "
                f"got {len(payloads)}"
            )
        provided = {index: bits for index, bits in enumerate(payloads)}
    else:
        raise PayloadShapeError(
            "payloads must be a mapping or sequence of four channel payload mappings"
        )
    expected = set(range(CHANNEL_COUNT))
    if set(provided) != expected:
        missing = sorted(expected - set(provided))
        unknown = sorted(set(provided) - expected)
        raise PayloadShapeError(
            f"payloads must provide every channel 0..3 without implicit defaults: "
            f"missing={missing}, unknown={unknown}"
        )
    return provided


def make_stimulus(
    valid: int = 0,
    payloads: Mapping[int, Mapping[str, Any]] | Sequence[Mapping[str, Any]] | None = None,
    *,
    query_ready: int = 0,
    tag: str = "",
) -> StimulusVector:
    """Build a complete stimulus vector with explicit per-channel payloads.

    Missing channels or missing fields raise `PayloadShapeError`; callers may
    use :func:`zero_payload` explicitly when all-zero payload is intended.
    """

    if isinstance(valid, bool):
        valid = int(valid)
    if not isinstance(valid, int) or not 0 <= valid < (1 << CHANNEL_COUNT):
        raise ValueError(f"valid must be a {CHANNEL_COUNT}-bit bitmap, got {valid!r}")
    if payloads is None:
        raise PayloadShapeError(
            "explicit payload mappings are required for all channels; "
            "use zero_payload(channel) to construct explicit zeros"
        )
    provided = _coerce_payload_map(payloads)
    requests = tuple(
        ChannelRequest(
            channel=channel,
            valid=(valid >> channel) & 1,
            bits=provided[channel],
        )
        for channel in range(CHANNEL_COUNT)
    )
    return StimulusVector(channels=requests, query_ready=query_ready, tag=tag)


def minimal_stimulus(
    *,
    valid: int = 0,
    query_ready: int = 0,
    tag: str = "",
) -> StimulusVector:
    """Return the minimal legal transaction with explicit all-zero payloads.

    Every channel still receives its full exported field set (19 fields on
    channel 0, 12 on channels 1..3) built explicitly by :func:`zero_payload`;
    nothing is back-filled implicitly.  With `valid=0, query_ready=0` this is
    the all-zero legal vector; with a single valid/ready bit it is the minimal
    active single-channel request used by basic API tests.
    """

    return make_stimulus(
        valid=valid,
        payloads=[zero_payload(channel) for channel in range(CHANNEL_COUNT)],
        query_ready=query_ready,
        tag=tag,
    )


@dataclass(frozen=True)
class ChannelObservation:
    """Frozen observation of one channel's real output pins."""

    channel: int
    req_valid: int
    req_bits: Mapping[str, int]
    in_ready: int

    def __post_init__(self) -> None:
        if not isinstance(self.channel, int) or isinstance(self.channel, bool):
            raise TypeError(f"channel must be an integer, got {self.channel!r}")
        if self.channel not in CHANNEL_FIELDS:
            raise ValueError(
                f"channel must be in 0..{CHANNEL_COUNT - 1}, got {self.channel!r}"
            )
        object.__setattr__(self, "req_valid", _coerce_bit(self.req_valid, "req_valid"))
        object.__setattr__(self, "in_ready", _coerce_bit(self.in_ready, "in_ready"))
        if not isinstance(self.req_bits, Mapping):
            raise TypeError(
                f"req_bits must be a mapping, got {type(self.req_bits).__name__}"
            )
        # Observation payloads are not normalized against the request schema
        # here: the independent checker must observe and report malformed,
        # missing or unexpected output fields as comparison failures rather
        # than hiding them behind a construction error.
        object.__setattr__(
            self,
            "req_bits",
            MappingProxyType(dict(self.req_bits)),
        )


@dataclass(frozen=True)
class OutputSnapshot:
    """All four channels' outputs captured at one combinational evaluation."""

    channels: tuple[ChannelObservation, ...]
    tick: int = 0
    delta: int = 0
    phase: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "channels", tuple(self.channels))

    def channel(self, index: int) -> ChannelObservation:
        for observation in self.channels:
            if observation.channel == index:
                return observation
        raise KeyError(f"channel {index} is not present in the output snapshot")


@dataclass(frozen=True)
class ObservationVector:
    """Response snapshot paired with the exact emitted stimulus.

    `stimulus` is the request-emission record; `snapshot` is the response
    captured at the same combinational evaluation point.  No acceptance event
    exists between the two for this DUT.
    """

    stimulus: StimulusVector
    snapshot: OutputSnapshot

    @property
    def request(self) -> StimulusVector:
        """The frozen emitted request vector (emission stage)."""

        return self.stimulus

    @property
    def response(self) -> OutputSnapshot:
        """The frozen response snapshot at the same evaluation point."""

        return self.snapshot

    @property
    def channels(self) -> tuple[ChannelObservation, ...]:
        return self.snapshot.channels

    @property
    def tick(self) -> int:
        return self.snapshot.tick

    @property
    def delta(self) -> int:
        return self.snapshot.delta

    def channel(self, index: int) -> ChannelObservation:
        return self.snapshot.channel(index)

    def as_coverage_snapshot(self):
        """Return the coverage module's immutable observable snapshot.

        Only fields from the frozen stimulus and the frozen output snapshot are
        used; the independent comparison must have passed before sampling.
        """

        from coverage import EvalSnapshot

        return EvalSnapshot(
            in_valid=tuple(int(req.valid) for req in self.stimulus.channels),
            in_ready=tuple(
                self.stimulus.ready_for(channel) for channel in range(CHANNEL_COUNT)
            ),
            in_payloads=tuple(dict(req.bits) for req in self.stimulus.channels),
            req_valid=tuple(int(obs.req_valid) for obs in self.channels),
            in_ready_out=tuple(int(obs.in_ready) for obs in self.channels),
            req_payloads=tuple(dict(obs.req_bits) for obs in self.channels),
        )


__all__ = [
    "ChannelObservation",
    "ChannelRequest",
    "ObservationVector",
    "OutputSnapshot",
    "StimulusVector",
    "make_stimulus",
    "minimal_stimulus",
    "zero_payload",
]
