"""Independent expectation model for MissReadyGen.

The model derives expected outputs *only* from the driven transaction and the
statements in the inference-marked specification (MRG-FP-001/002/004/005):

* channel `i` query request valid equals the same channel's input valid;
* every exported payload field is forwarded bit-for-bit on the same channel;
* `io_in_i_ready` equals the same channel's `io_queryMQ_i_ready`;
* channels do not interact and there is no state or clock.

It never reads the live DUT, internal signals or observed outputs.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Mapping

from env.bundle import CHANNEL_COUNT, CHANNEL_FIELDS
from transactions import ObservationVector, StimulusVector


@dataclass(frozen=True)
class ChannelExpectation:
    """Expected output values for one channel at one evaluation point."""

    channel: int
    req_valid: int
    req_bits: Mapping[str, int]
    in_ready: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "req_valid", int(self.req_valid))
        object.__setattr__(self, "in_ready", int(self.in_ready))
        object.__setattr__(
            self, "req_bits", MappingProxyType(dict(self.req_bits))
        )


@dataclass(frozen=True)
class ExpectedVector:
    """Expected outputs for all four channels at one evaluation point."""

    channels: tuple[ChannelExpectation, ...]
    tag: str = ""

    def __post_init__(self) -> None:
        channels = tuple(self.channels)
        by_channel = {item.channel: item for item in channels}
        if len(channels) != CHANNEL_COUNT or set(by_channel) != set(range(CHANNEL_COUNT)):
            raise ValueError(
                "ExpectedVector must contain channel expectations 0..3 exactly once"
            )
        object.__setattr__(
            self, "channels", tuple(by_channel[index] for index in range(CHANNEL_COUNT))
        )

    def channel(self, index: int) -> ChannelExpectation:
        if not 0 <= index < CHANNEL_COUNT:
            raise ValueError(
                f"channel must be in 0..{CHANNEL_COUNT - 1}, got {index!r}"
            )
        return self.channels[index]

    def replace_channel(self, index: int, **changes) -> "ExpectedVector":
        """Return a copy with one channel expectation modified (for controls)."""

        channels = list(self.channels)
        channels[index] = replace(channels[index], **changes)
        return ExpectedVector(channels=tuple(channels), tag=self.tag)


def predict(stimulus: StimulusVector) -> ExpectedVector:
    """Compute the independent expected outputs for one stimulus vector."""

    if not isinstance(stimulus, StimulusVector):
        raise TypeError(
            f"predict expects StimulusVector, got {type(stimulus).__name__}"
        )
    expectations: list[ChannelExpectation] = []
    for request in stimulus.channels:
        fields = CHANNEL_FIELDS[request.channel]
        expected_bits = {name: int(request.bits[name]) for name in fields}
        expectations.append(
            ChannelExpectation(
                channel=request.channel,
                req_valid=int(request.valid),
                req_bits=expected_bits,
                in_ready=stimulus.ready_for(request.channel),
            )
        )
    return ExpectedVector(channels=tuple(expectations), tag=stimulus.tag)


def expected_from_observation_stimulus(observation: ObservationVector) -> ExpectedVector:
    """Recompute expected outputs from the observation's frozen stimulus."""

    if not isinstance(observation, ObservationVector):
        raise TypeError(
            f"expected_from_observation_stimulus expects ObservationVector, got "
            f"{type(observation).__name__}"
        )
    return predict(observation.stimulus)


__all__ = [
    "ChannelExpectation",
    "ExpectedVector",
    "expected_from_observation_stimulus",
    "predict",
]
