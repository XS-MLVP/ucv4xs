"""Unique-writer driver for the SelectOldest combinational input lanes.

Toffee's standard clocked/ready-valid Driver classes target handshaked or
sequential interfaces.  SelectOldest is a pure combinational DUT with no
clock, reset or ready port, so the environment provides this small driver
adapter that still enforces the same ownership discipline: it claims every
input pin once through `SelectOldestBundle`, writes only claimed input pins,
and rejects unknown/missing/out-of-range payload fields through the bundle.
"""

from __future__ import annotations

from typing import Iterable, Mapping

try:
    from .bundle import ClaimConflictError, PayloadEncodingError, SelectOldestBundle
except ImportError:  # pragma: no cover - direct module import fallback
    from env.bundle import ClaimConflictError, PayloadEncodingError, SelectOldestBundle

import toffee


class Driver(toffee.Driver):
    """Exclusive driver claim holder for all SelectOldest input ports."""

    def __init__(self, bundle: SelectOldestBundle, owner: str = "selectoldest.driver"):
        if not isinstance(bundle, SelectOldestBundle):
            raise TypeError("SelectOldestDriver requires a SelectOldestBundle")
        self._bundle = bundle
        self._owner = owner
        self._claimed = False
        self._closed = False
        self._bundle.claim_inputs(owner)
        self._claimed = True

    @property
    def owner(self) -> str:
        return self._owner

    def bind(self, bundle):
        if bundle is not self._bundle:
            raise ClaimConflictError("driver is already bound to another bundle")
        return self

    def _require_open(self):
        if self._closed:
            raise ClaimConflictError("driver is closed and its input claims released")

    def drive_lanes(self, lanes: Iterable[Mapping[str, int]]):
        self._require_open()
        self._bundle.drive_all_lanes(lanes, self._owner)

    def drive_lane(self, lane: int, valid: int, payload: Mapping[str, int]):
        self._require_open()
        self._bundle.write_lane(lane, valid, payload, self._owner)

    def send(self, lanes):
        return self.drive_lanes(lanes)

    def drive(self, lanes):
        return self.drive_lanes(lanes)

    def write(self, lanes):
        return self.drive_lanes(lanes)

    def idle(self):
        self._require_open()
        self._bundle.reset_idle(self._owner)

    def release(self):
        if self._claimed:
            self._bundle.release(self._owner)
            self._claimed = False
        self._closed = True

    def close(self):
        self.release()


SelectOldestDriver = Driver
DriverComponent = Driver
ToffeeDriver = toffee.Driver

__all__ = ["Driver", "DriverComponent", "SelectOldestDriver", "ToffeeDriver"]
