"""Coordinated edge driver for the WbFuBusyTable input pins.

The DUT has no ``ready``: ``valid``/``bits`` are accepted on the next non-reset
rising edge.  A single driver owns ``reset`` and both channels so the two
channels of one edge are established before the clock advances; using two
independent one-cycle drivers would race and could sample an edge with only one
channel's inputs applied.

Every input is parsed through :mod:`env.transactions` first, so an unknown or
missing request field, an illegal channel, or a ``valid``/``bits`` value
outside the confirmed legal domain raises at the API boundary instead of being
masked or zero-filled.

``toffee.SignalDriver`` supplies the single-owner claim: driving an already
claimed pin from a second driver fails in the reactor instead of silently
overwriting it, and driving an output pin is rejected.
"""

from toffee import SignalDriver
from toffee.data import as_xdata, write_signal
from toffee.triggers import ClockCycles, DriveStable

from .transactions import ChannelRequest, EdgeRequest, check_reset


class WbFuBusyTableDriver(SignalDriver):
    """Own the reset and two channel inputs; advance one agreed edge at a time."""

    def __init__(self, clock, bundle):
        self.clock = as_xdata(clock)
        self.bundle = bundle
        driven = (
            bundle.reset,
            bundle.in_fromIssueQueue_3_valid,
            bundle.in_fromIssueQueue_3_bits,
            bundle.in_fromIssueQueue_4_valid,
            bundle.in_fromIssueQueue_4_bits,
        )
        super().__init__(driven, name="wbfubusytable.edge")
        # The generated inputs default to ``RiseWrite``: the software mirror
        # shows the new level immediately but the simulator only applies it one
        # rising edge later.  That desynchronises the observed input from the
        # level the flop actually sampled.  Immediate writes apply the level at
        # the current phase, so the next ``ClockCycles(1)`` edge accepts exactly
        # what the monitor sees.
        for pin in driven:
            pin.AsImmWrite()

    def set_reset(self, level):
        write_signal(self.bundle.reset, check_reset(level), "reset")

    def set_channels(self, ch3, ch4):
        request = EdgeRequest(ch3=ch3, ch4=ch4)
        for channel, channel_request in ((3, request.ch3), (4, request.ch4)):
            write_signal(
                getattr(self.bundle, f"in_fromIssueQueue_{channel}_valid"),
                channel_request.valid,
                f"ch{channel}.valid",
            )
            write_signal(
                getattr(self.bundle, f"in_fromIssueQueue_{channel}_bits"),
                channel_request.bits,
                f"ch{channel}.bits",
            )

    async def settle_inputs(self):
        """Settle the current input levels without crossing a rising edge."""
        await DriveStable(self.clock)

    def emit(self, request):
        """Emit a validated request onto the pins without crossing an edge."""
        request = EdgeRequest.coerce(request)
        self.set_channels(request.ch3, request.ch4)
        return request

    async def tick(self):
        """Cross exactly one rising edge, then return the channels to idle."""
        try:
            await ClockCycles(self.clock, 1)
        finally:
            self.set_channels(ChannelRequest.idle(), ChannelRequest.idle())

    async def send(self, request):
        """Emit ``request`` and cross one accepted rising edge."""
        self.emit(request)
        await self.tick()

    async def advance_edge(self, ch3, ch4):
        """Present both channels at the next rising edge, then return to idle."""
        self.set_channels(ch3, ch4)
        try:
            await ClockCycles(self.clock, 1)
        finally:
            self.set_channels(ChannelRequest.idle(), ChannelRequest.idle())
