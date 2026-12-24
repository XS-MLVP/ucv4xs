"""Single input driver for FpRFReadArbiter.

Every input-channel ``valid``/payload pin is driven from one place.  The driver
holds the last offered payloads (the spec requires an unselected producer to
keep its request stable until accepted), advances the clock through the shared
Execution trigger engine, and records what it offered so the checker can build
an independent expected value from the request history rather than from the DUT
output.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping

from toffee import ClockCycles, SignalDriver

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import PAYLOAD_FIELDS, ReadRequest, normalize_request

IDLE_PAYLOAD: Dict[str, int] = {field: 0 for field in PAYLOAD_FIELDS}


def channel_base(channel: str) -> str:
    """Accept a full ``io_in_<base>`` name or a bare channel base."""
    return channel[len("io_in_"):] if channel.startswith("io_in_") else channel


def _normalize_payload(value: ReadRequest | Mapping[str, Any]) -> Dict[str, int]:
    """Validate one offer through the shared transaction validator.

    Missing/unknown fields, non-integer values and out-of-range values raise;
    the driver never fills defaults or truncates a payload.
    """
    return normalize_request(value).as_fields()


class FpRFReadArbiterDriver(SignalDriver):
    """Drive all 51 input-channel payloads; never drive output/ready pins."""

    def __init__(self, clock: Any, stimulus, channels) -> None:
        self.clock = clock
        self.stimulus = stimulus
        self.channels = tuple(channels)
        self._channel_set = set(self.channels)
        self._held: Dict[str, Dict[str, int]] = {
            channel: dict(IDLE_PAYLOAD) for channel in self.channels
        }
        super().__init__(
            (signal for _, signal in stimulus.leaves()),
            name="fprf.input_driver",
        )

    # -- Offer bookkeeping -------------------------------------------------
    def apply(self, offers: Mapping[str, ReadRequest | Mapping[str, Any]]) -> None:
        """Drive the offered payloads; every other channel is held idle."""
        values: Dict[str, Dict[str, int]] = {
            f"in_{channel}": dict(IDLE_PAYLOAD) for channel in self.channels
        }
        seen = set()
        for channel, value in offers.items():
            base = channel_base(channel)
            if base not in self._channel_set:
                raise KeyError(f"unknown input channel {channel!r}")
            if base in seen:
                raise KeyError(f"duplicate offer for input channel {base!r}")
            seen.add(base)
            values[f"in_{base}"] = _normalize_payload(value)
        self.stimulus.drive(values)
        self._held = {
            channel: dict(values[f"in_{channel}"]) for channel in self.channels
        }

    def drive_idle(self) -> None:
        self.apply({})

    def held(self) -> Dict[str, Dict[str, int]]:
        """Return the payloads currently driven on the pins."""
        return {channel: dict(payload) for channel, payload in self._held.items()}

    # -- Timing ------------------------------------------------------------
    async def send(self, offers: Mapping[str, ReadRequest | Mapping[str, Any]]):
        """Apply offers and wait one clock cycle (one rising edge)."""
        self.apply(offers)
        return await ClockCycles(self.clock, 1)

    async def tick(self, cycles: int = 1):
        return await ClockCycles(self.clock, cycles)
