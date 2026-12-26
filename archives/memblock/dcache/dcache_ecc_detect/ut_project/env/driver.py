"""Unique input driver for the combinational DCacheEccDetect Bundle.

The DUT has no clock, reset, handshake or ready/valid channel. The driver
therefore owns the level-driven input pins io_encoded[21:0] and io_valid
through the Bundle's exclusive drive claims and applies one stable input
vector per evaluation window. It never polls or reads DUT outputs to decide
requests, never masks/truncates values, and never drives output pins.

Toffee's clock-edge/ready-valid Driver variants are not applicable to a
clockless combinational DUT; this component keeps the same ownership and
drive/keep/withdraw contract while using the verified Bundle pin map.
"""

from dataclasses import dataclass
from typing import Optional

from transactions import DetectRequest

try:  # Keep the component identity aligned with Toffee Driver where available.
    from toffee import Driver as _ToffeeDriver
except Exception:  # pragma: no cover
    _ToffeeDriver = object


@dataclass
class DriverStats:
    offered: int = 0
    driven: int = 0
    settled: int = 0


class DCacheEccDetectDriver(_ToffeeDriver):
    """Exclusive driver for io_encoded and io_valid using the verified Bundle."""

    INPUT_PORTS = ("io_encoded", "io_valid")

    def __init__(self, bundle, dut, owner: str = "dcache_ecc_detect.driver"):
        if not getattr(bundle, "bound", False):
            raise ValueError("DCacheEccDetectDriver requires a bound Bundle")
        self.bundle = bundle
        self.dut = dut
        self.owner = owner
        # Claims are exclusive: a second driver on the same Bundle fails here.
        self.claims = bundle.claim_inputs(owner)
        self.stats = DriverStats()
        self._last_request: Optional[DetectRequest] = None
        self._closed = False

    @property
    def last_request(self) -> Optional[DetectRequest]:
        return self._last_request

    def drive(self, request: DetectRequest) -> DetectRequest:
        """Apply one legal input vector to the real input pins."""
        if self._closed:
            raise RuntimeError("driver is closed")
        if not isinstance(request, DetectRequest):
            raise TypeError(
                f"drive expects DetectRequest, got {type(request).__name__}"
            )
        self.stats.offered += 1
        self.bundle.write("io_encoded", request.encoded, owner=self.owner)
        self.bundle.write("io_valid", request.valid, owner=self.owner)
        self._last_request = request
        self.stats.driven += 1
        return request

    def settle(self) -> None:
        """Evaluate the combinational DUT after the input vector is stable."""
        if self._closed:
            raise RuntimeError("driver is closed")
        # Native combinational evaluation: a zero-clock Step matches the
        # generated wrapper example (dut.Step(1)) and guarantees Verilator
        # propagates immediate pin writes to the output XData.
        step = getattr(self.dut, "Step", None)
        if callable(step):
            step(1)
        else:
            refresh = getattr(self.dut, "RefreshComb", None)
            if not callable(refresh):
                raise RuntimeError(
                    "real DUT exposes neither Step nor RefreshComb for evaluation"
                )
            refresh()
        self.stats.settled += 1

    async def send(self, request: DetectRequest) -> DetectRequest:
        """Drive one request and settle its combinational evaluation."""
        self.drive(request)
        self.settle()
        return request

    def close(self) -> None:
        self._closed = True
