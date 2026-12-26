"""Toffee agent assembling the AMOALU input driver and output monitor.

`AmoaluAgent` groups the single input driver and the single observation
monitor under one Toffee `Agent`, which the root `Execution` manages as
one component.  AMOALU has no clock, valid/ready handshake or asynchronous
response channel, so the agent does not configure a response monitor or an
async scoreboard; each transaction is one drive followed by one same-phase
COMB_STABLE snapshot.

The agent exposes the four lifecycle steps explicitly without inventing clock
waits:

* `offer(request)` emits the complete input vector and returns an
  `AmoaluOffer` whose `accept_event` is the driver's COMB_STABLE event
  (emission and acceptance are one atomic combinational phase here);
* `response()` consumes the single same-phase snapshot from the observation
  monitor;
* `exchange(request)` composes offer + response into an `AmoaluExchange`;
* comparison/completion is performed by the environment/checker after the
  exchange, never by reading DUT internals or stepping a clock.
"""

from __future__ import annotations

from toffee import Agent, XEvent, XEventKind

from .driver import AmoaluInputDriver
from .monitor import AmoaluOutputMonitor
from transactions import AmoaluExchange, AmoaluObservation, AmoaluOffer, AmoaluRequest


class AmoaluAgent(Agent[AmoaluInputDriver]):
    """Agent owning the AMOALU input driver and output observation monitor."""

    def __init__(
        self,
        *,
        name: str = "amoalu",
        driver: AmoaluInputDriver,
        monitor: AmoaluOutputMonitor,
    ) -> None:
        if not isinstance(driver, AmoaluInputDriver):
            raise TypeError("AmoaluAgent requires an AmoaluInputDriver")
        if not isinstance(monitor, AmoaluOutputMonitor):
            raise TypeError("AmoaluAgent requires an AmoaluOutputMonitor")
        super().__init__(name, driver=driver, monitors={"observation": monitor})

    @property
    def output_monitor(self) -> AmoaluOutputMonitor:
        return self.monitors["observation"]

    async def offer(self, request: AmoaluRequest) -> AmoaluOffer:
        """Emit one request and record its combinational acceptance.

        The driver applies the complete input vector and awaits `CombStable`;
        the returned event is the acceptance of that same combinational phase.
        No clock edge or handshake wait is added.
        """

        if not isinstance(request, AmoaluRequest):
            raise TypeError("AmoaluAgent.offer requires an AmoaluRequest")
        event: XEvent = await self.send(request)
        if getattr(event, "kind", None) is not XEventKind.COMB_STABLE:
            raise RuntimeError(
                f"expected COMB_STABLE acceptance event, got {event!r}"
            )
        return AmoaluOffer(request=request, accept_event=event)

    async def response(self) -> AmoaluObservation:
        """Receive the single same-phase response snapshot from the monitor."""

        transfer = await self.recv("observation")
        observation = transfer.value
        if not isinstance(observation, AmoaluObservation):
            raise TypeError(
                "observation monitor returned unexpected value type: "
                f"{type(observation).__name__}"
            )
        return observation

    async def exchange(self, request: AmoaluRequest) -> AmoaluExchange:
        """Offer one request, receive its response and return both phases.

        The returned `AmoaluExchange` is still `checked=False`; the
        environment/checker marks completion after comparing the independent
        expected value.  It remains unpackable as `(accept_event, observation)`.
        """

        offer = await self.offer(request)
        observation = await self.response()
        return AmoaluExchange(offer=offer, observation=observation)


__all__ = ["AmoaluAgent"]
