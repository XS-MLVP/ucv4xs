"""Single-owner cycle driver for all LoadQueue input channels.

The generated LoadQueue interface has 40 independent input channel/lane views
that may fire on the same clock edge.  Toffee's single-cycle drivers target one
request bundle per driver and cannot express a same-cycle subset of many
independent channels, so this driver subclasses AsyncDriver and keeps the same
contracts: one owner for every input pin, explicit falling-edge setup, rising-
edge acceptance, and idle restoration on every exit path.  The clock pin is
owned by XCommClockBackend rather than this driver.
"""

from __future__ import annotations

from typing import Mapping

from toffee import AsyncDriver, RisingEdge


class LoadQueueDriver(AsyncDriver[Mapping[str, Mapping[str, int]], object]):
    """Drive a sparse set of input channel views for one rising edge."""

    def __init__(self, ports, clock, *, owner: str = "loadqueue.driver") -> None:
        self.ports = ports
        self.clock = clock
        self.owner = owner
        self._views = {name: ports.input_bundle(name) for name in ports.input_view_names}
        self._schemas = {name: ports.view_schema(name) for name in self._views}
        self._idle = {
            name: {field: 0 for field in schema}
            for name, schema in self._schemas.items()
        }
        # Claim every input except clock; the backend owns the clock pin.
        drivable = [
            port
            for port, direction in ports.port_directions.items()
            if direction == "input" and port != "clock"
        ]
        ports.claim_owner(owner, drivable)
        ports.claim_owner("xclock.backend", ["clock"])
        signals = tuple(getattr(ports.dut, port) for port in drivable)
        super().__init__(signals, name=owner)

    def _prepare(self, request: Mapping[str, Mapping[str, int]]):
        plans = []
        for view_name, payload in request.items():
            if view_name not in self._views:
                raise KeyError(f"unknown or non-input channel view: {view_name!r}")
            schema = self._schemas[view_name]
            if not isinstance(payload, Mapping):
                raise TypeError(f"{view_name} payload must be a mapping")
            missing = set(schema) - set(payload)
            extra = set(payload) - set(schema)
            if missing or extra:
                raise ValueError(
                    f"{view_name} payload fields mismatch: "
                    f"missing={sorted(missing)} extra={sorted(extra)}"
                )
            for field, width in schema.items():
                value = payload[field]
                if type(value) is not int:
                    raise TypeError(f"{view_name}.{field} must be int, got {type(value)!r}")
                if not 0 <= value < (1 << width):
                    raise ValueError(
                        f"{view_name}.{field}={value!r} out of {width}-bit range"
                    )
            plans.append((self._views[view_name], dict(payload), self._idle[view_name]))
        return plans

    async def _drive_one(self, request: Mapping[str, Mapping[str, int]]):
        plans = self._prepare(request)
        try:
            # Drive in the stable phase after the previous edge so the DUT
            # samples the new inputs on the next rising edge.
            for bundle, payload, _ in plans:
                bundle.drive(payload)
            return await RisingEdge(self.clock)
        finally:
            for bundle, _, idle in plans:
                bundle.drive(idle)
