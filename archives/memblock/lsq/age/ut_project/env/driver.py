"""Single input driver for the AgeDetector_36 public interface.

The driver owns only the public input pins reset/io_enq_0/1/2/io_deq/io_ready
through one Toffee SignalDriver claim.  The clock pin is owned by the
XCommClockBackend/XClock and is never written here.  Inputs are updated only
after the falling edge and held stable through the rising edge per contract.

Combinational observation note: the exported XData pins default to a delayed
write mode, so the driver configures its input pins as immediate writes and
requests one CombStable evaluation after driving.  This lets the passive
DriveStable monitor sample the true regOut=true combinational io_out for the
new held ready subset while the registered age is still the pre-edge state.
"""

from __future__ import annotations

from typing import Any

from toffee import Bundle, CombStable, DriveStable, FallingEdge, SignalDriver

from transactions import BeatRequest

DRIVER_FIELDS = (
    "reset",
    "io_enq_0",
    "io_enq_1",
    "io_enq_2",
    "io_deq",
    "io_ready",
)


class AgeDetectorDriver(SignalDriver[BeatRequest]):
    """Single driver that applies one legal BeatRequest at the falling edge."""

    def __init__(self, ports: Any, clock: Any, *, name: str = "agedetector36.inputs"):
        self.ports = ports
        self.clock = clock
        self.bits = Bundle(
            {field: ports.bundle[field] for field in DRIVER_FIELDS},
            path=f"{ports.path}.driver",
        )
        signals = tuple(ports.bundle[field] for field in DRIVER_FIELDS)
        super().__init__(signals, name=name)
        self._last_request = None
        for signal in signals:
            configure = getattr(signal, "AsImmWrite", None)
            if callable(configure):
                configure()

    @property
    def last_request(self):
        return self._last_request

    async def send(self, request: BeatRequest) -> BeatRequest:
        """Claim ownership, drive after FallingEdge and wait for DriveStable."""
        self._claim()
        request.validate_static()
        await FallingEdge(self.clock)
        self.bits.drive(request.as_drive_values())
        self._last_request = request
        await CombStable(self.clock)
        await DriveStable(self.clock)
        return request
