"""Unique channel drivers for InstrUncacheBuffer.

Every driven pin belongs to exactly one driver instance:

* `AInputDriver` owns the A input handshake (auto_in_a_valid + exported bits);
* `DInputDriver` owns the D input handshake (auto_out_d_valid + full bits);
* `AReadyDriver` owns the A output consumer ready input (auto_out_a_ready);
* `ResetDriver` owns the asynchronous active-high reset input.

Drivers subclass Toffee `SyncDriver`/`SignalDriver`, so `Execution` claims
their real signal leaves through the reactor and rejects a second driver on the
same pin.  `env.bundle.PortClaims` additionally proves the full port partition
before simulation starts.

Input pins are configured with `AsImmWrite()` by the environment so a value
written at a stable phase is seen by the DUT at the next rising edge (default
`RiseWrite` delays input updates by an extra cycle).  All handshakes are
sampled at `DriveStable(clock)` (pre-rising-edge stable values); the driver
waits for that `ReadyValid.fire` event and then for the committing
`RisingEdge` before it deasserts or replaces the payload.
"""

from toffee import ClockCycles, RisingEdge, Role, SignalDriver, SyncDriver
from toffee.signals import write_signal

from transactions import ARequest, DRequest


class AInputDriver(SyncDriver):
    """Drive offered A requests until auto_in_a accepts them."""

    def __init__(self, clock, channel, *, name: str = "a-in-driver"):
        self.clock = clock
        self.channel = channel
        self._drive_bundle = channel.drive_view()
        if self._drive_bundle is None:
            raise ValueError("a_in channel has no input fields to drive")
        self._ready_valid = channel.as_ready_valid(Role.PRODUCER)
        super().__init__(channel.drive_inputs().values(), name=name, max_active=1)

    async def __aenter__(self):
        await super().__aenter__()
        self._drive_bundle.drive(ARequest.idle_fields())
        return self

    async def _drive_one(self, request: ARequest):
        if not isinstance(request, ARequest):
            raise TypeError(f"AInputDriver expects ARequest, got {type(request).__name__}")
        self._drive_bundle.drive(request.to_drive_fields())
        try:
            # fire is sampled at DriveStable(clock): pre-rising-edge handshake.
            await self._ready_valid.fire
            # Keep valid asserted through the committing rising edge.
            return await RisingEdge(self.clock)
        finally:
            self._drive_bundle.drive(ARequest.idle_fields())


class DInputDriver(SyncDriver):
    """Drive offered D responses until auto_out_d accepts them."""

    def __init__(self, clock, channel, *, name: str = "d-in-driver"):
        self.clock = clock
        self.channel = channel
        self._drive_bundle = channel.drive_view()
        if self._drive_bundle is None:
            raise ValueError("d_in channel has no input fields to drive")
        self._ready_valid = channel.as_ready_valid(Role.PRODUCER)
        super().__init__(channel.drive_inputs().values(), name=name, max_active=1)

    async def __aenter__(self):
        await super().__aenter__()
        self._drive_bundle.drive(DRequest.idle_fields())
        return self

    async def _drive_one(self, request: DRequest):
        if not isinstance(request, DRequest):
            raise TypeError(f"DInputDriver expects DRequest, got {type(request).__name__}")
        self._drive_bundle.drive(request.to_drive_fields())
        try:
            await self._ready_valid.fire
            return await RisingEdge(self.clock)
        finally:
            self._drive_bundle.drive(DRequest.idle_fields())


class _LevelDriver(SignalDriver):
    """Single-pin level driver owned by the Execution reactor."""

    _default_level = 0

    def __init__(self, clock, signal, *, name: str):
        super().__init__((signal,), name=name)
        self.clock = clock
        self.signal = signal
        self.value = None

    async def __aenter__(self):
        await super().__aenter__()
        self.set(self._default_level)
        return self

    def set(self, value) -> int:
        level = 1 if bool(value) else 0
        write_signal(self.signal, level, self.name)
        self.value = level
        return level

    async def send(self, transaction):
        self._claim()
        self.set(transaction)
        return await ClockCycles(self.clock, 1)


class AReadyDriver(_LevelDriver):
    """Drive the downstream A consumer ready input (default ready)."""

    _default_level = 1

    def __init__(self, clock, signal, *, name: str = "a-out-ready-driver"):
        super().__init__(clock, signal, name=name)


class ResetDriver(_LevelDriver):
    """Drive the asynchronous active-high reset input (default released)."""

    _default_level = 0

    def __init__(self, clock, signal, *, name: str = "reset-driver"):
        super().__init__(clock, signal, name=name)
