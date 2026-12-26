"""Output sampling monitor for MissReadyGen combinational evaluation points.

The DUT has no clock edge; the only sampling contract is the combinational
evaluation point (CombStable) requested by the input driver.  This monitor uses
Toffee's SamplingMonitor with a CombStable trigger and captures an immutable
OutputSnapshot of all four channels' query request outputs and in_ready
outputs synchronously inside the capture callback.
"""

from __future__ import annotations

from toffee import CombStable, SamplingMonitor

from env.bundle import CHANNEL_COUNT, CHANNEL_FIELDS, DutBinding, ROLE_OBSERVE, observed_pins
from transactions import ChannelObservation, OutputSnapshot


class MissReadyGenOutputMonitor(SamplingMonitor):
    """Captures all output channels at every requested CombStable sample."""

    def __init__(self, binding: DutBinding, *, capacity: int = 64) -> None:
        if not isinstance(binding, DutBinding):
            raise TypeError(f"binding must be a DutBinding, got {type(binding).__name__}")
        self.binding = binding
        self._output_pins = observed_pins()
        super().__init__(
            CombStable(),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event) -> OutputSnapshot:
        channels: list[ChannelObservation] = []
        for channel in range(CHANNEL_COUNT):
            ports = self.binding.channel(channel)
            request = ports.request.sample()
            in_ready = ports.in_ready.sample()
            req_bits = {
                field: int(request["bits"][field])
                for field in CHANNEL_FIELDS[channel]
            }
            channels.append(
                ChannelObservation(
                    channel=channel,
                    req_valid=int(request["valid"]),
                    req_bits=req_bits,
                    in_ready=int(in_ready["ready"]),
                )
            )
        phase = getattr(getattr(event, "phase", None), "name", str(getattr(event, "phase", "")))
        kind = getattr(getattr(event, "kind", None), "name", str(getattr(event, "kind", "")))
        return OutputSnapshot(
            channels=tuple(channels),
            tick=int(getattr(event, "tick", 0)),
            delta=int(getattr(event, "delta", 0)),
            phase=f"{kind}:{phase}",
        )

    def start(self, execution):
        self.binding.claims.claim(self, self._output_pins, role=ROLE_OBSERVE)
        try:
            return super().start(execution)
        except BaseException:
            self.binding.claims.release(self)
            raise

    async def aclose(self) -> None:
        try:
            await super().aclose()
        finally:
            self.binding.claims.release(self)

    def pending(self) -> int:
        """Number of captured observations not yet consumed by the env."""

        return self._queue.qsize()


__all__ = ["MissReadyGenOutputMonitor"]
