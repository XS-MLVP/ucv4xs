"""Drive SinkC's channel levels through one Toffee ownership claim."""

from toffee import SignalDriver

from .bundle import DRIVE_PINS
from ..transactions import mshr_pins


class SinkCDriver(SignalDriver):
    """Drive an explicit edge plan for C, T ready, M and quiet reset.

    A usual ready/valid send would block a caller while C, T and the live M
    levels still need coordinated service. Execution owns time and the SDK
    claim. This driver supplies the SinkC-specific input image for each phase.
    """

    def __init__(self, ports):
        names = tuple(sorted(DRIVE_PINS))
        super().__init__((ports.bundle[name] for name in names), name="sink_c_inputs")
        self._ports = ports
        ports.claim(self, names)

    async def send(self, *, offer, task_ready, mshr, reset=False, idle_c=None):
        """Apply the edge image in the caller's falling-to-rising phase."""
        levels = dict.fromkeys(DRIVE_PINS, 0)
        levels.update(reset=int(reset), io_task_ready=int(task_ready))
        levels.update(mshr_pins(mshr))
        if offer is not None:
            levels.update(offer.beat.pins())
        elif idle_c is not None:
            levels.update(idle_c.pins(), io_c_valid=0)
        self._ports.drive(self, levels)
        return levels

    def change_mshr(self, mshr):
        levels = mshr_pins(mshr)
        self._ports.drive(self, levels)
        return levels
