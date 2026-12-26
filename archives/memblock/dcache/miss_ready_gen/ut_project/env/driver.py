"""Unique input driver for the MissReadyGen combinational DUT.

MissReadyGen has no clock or reset: inputs are written as immediate values
(AsImmWrite) and the combinational result is evaluated by awaiting a single
CombStable trigger at the current tick.  This driver is the only component
that writes the DUT input pins (producer valid/payload plus query ready) and
claims every input pin through both the Toffee SignalDriver claim and the
environment's PinClaims registry.
"""

from __future__ import annotations

from toffee import CombStable, SignalDriver

from env.bundle import DutBinding, ROLE_DRIVE, producer_pins, query_ready_pins
from transactions import StimulusVector


class MissReadyGenInputDriver(SignalDriver):
    """Single owner of all MissReadyGen input pins."""

    def __init__(self, binding: DutBinding) -> None:
        if not isinstance(binding, DutBinding):
            raise TypeError(f"binding must be a DutBinding, got {type(binding).__name__}")
        self.binding = binding
        self._input_pins = producer_pins() + query_ready_pins()
        signals = [binding.pins[name] for name in self._input_pins]
        super().__init__(signals, name="MissReadyGenInputDriver")
        self._configured = False

    async def __aenter__(self):
        self.binding.claims.claim(self, self._input_pins, role=ROLE_DRIVE)
        try:
            active = await super().__aenter__()
        except BaseException:
            self.binding.claims.release(self)
            raise
        if not self._configured:
            # The DUT is pure combinational: make every input write immediate
            # so the following CombStable evaluation observes the new vector.
            for signal in self._driven_signals:
                signal.AsImmWrite()
            self._configured = True
        return active

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            return await super().__aexit__(exc_type, exc, traceback)
        finally:
            self.binding.claims.release(self)

    async def send(self, stimulus: StimulusVector):
        """Drive one complete four-channel stimulus vector and settle comb.

        Returns the CombStable XEvent for the evaluation point.  No clock edge
        is advanced and no handshake acceptance is inferred.
        """

        if not isinstance(stimulus, StimulusVector):
            raise TypeError(
                f"driver expects StimulusVector, got {type(stimulus).__name__}"
            )
        for request in stimulus.channels:
            ports = self.binding.channel(request.channel)
            ports.input.drive(
                {"valid": int(request.valid), "bits": dict(request.bits)}
            )
            ports.query_ready.drive({"ready": stimulus.ready_for(request.channel)})
        return await CombStable()


__all__ = ["MissReadyGenInputDriver"]
