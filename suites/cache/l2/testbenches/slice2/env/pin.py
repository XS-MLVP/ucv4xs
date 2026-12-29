"""Direct per-cycle pin control for scenario tests on the real slice2 DUT.

The transaction environment remains the default for scoreboard-backed API
checks.  Scenario tests need to hold arbitrary valid/ready channels, inject
NoC responses, and inspect Picker's candidate internal probes.  This fixture
owns no drivers, so every input pin has exactly one writer in the test body.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass

from toffee import Execution
from suites.cache.l2.testbenches.shared.env import IndexedClockBackend as XCommClockBackend

from .bundle import CHANNEL_SPECS, Slice2Bundles


@dataclass(frozen=True)
class PinSnapshot:
    """Immutable integer snapshot of one or more channel Bundles."""

    values: dict[str, dict[str, int]]

    def channel(self, name: str) -> dict[str, int]:
        return dict(self.values[name])


class Slice2PinEnv:
    """Own one driver-free Execution and expose the validated DUT bindings."""

    def __init__(self, dut: object) -> None:
        self.dut = dut
        self.bindings = Slice2Bundles(dut)
        self.clock = self.bindings.pin("clock")
        self.backend = XCommClockBackend(dut)
        self._execution: Execution | None = None
        self._input_state: dict[str, dict[str, int]] = {}
        self._probes: dict[str, object] = {}

    async def __aenter__(self) -> "Slice2PinEnv":
        self._execution = Execution(self.backend)
        await self._execution.__aenter__()
        self._initialize_inputs()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._execution is not None:
            await self._execution.__aexit__(exc_type, exc, tb)
            self._execution = None
        self.backend.close()

    def _initialize_inputs(self) -> None:
        """Drive every non-clock input to an explicit protocol-safe idle value."""
        for spec in CHANNEL_SPECS:
            for item in spec.inputs:
                if item.port != "clock":
                    self.bindings.pin(item.port).AsImmWrite()
            if spec.name == "clock_reset":
                continue
            channel = self.bindings.channel(spec.name)
            if channel.inputs is None:
                continue
            state = {
                item.field: self._idle_value(spec.name, item.field)
                for item in spec.inputs
            }
            self._input_state[spec.name] = state
            channel.inputs.drive(state)
        self.bindings.pin("reset").value = 0

    @staticmethod
    def _idle_value(channel: str, field: str) -> int:
        if field == "ready":
            return 1
        if channel == "clock_reset" and field == "reset":
            return 0
        return 0

    def drive(self, channel_name: str, values: dict[str, int], *, direction: str = "in") -> None:
        """Update selected fields and drive one complete Bundle snapshot."""
        channel = self.bindings.channel(channel_name)
        bundle = channel.inputs if direction == "in" else channel.outputs
        if bundle is None:
            raise KeyError(f"channel {channel_name!r} has no {direction} bundle")
        spec = next(item for item in CHANNEL_SPECS if item.name == channel_name)
        allowed = {item.field for item in (spec.inputs if direction == "in" else spec.outputs)}
        unknown = sorted(set(values) - allowed)
        if unknown:
            raise KeyError(f"unknown fields for {channel_name}.{direction}: {unknown}")
        if direction != "in":
            raise ValueError("output bundles are sampled, not driven")
        if channel_name == "clock_reset":
            if set(values) - {"reset"}:
                raise KeyError("clock is owned by XClock and cannot be driven here")
            self.bindings.pin("reset").value = values.get("reset", 0)
            return
        state = self._input_state[channel_name]
        state.update(values)
        bundle.drive(state)

    def sample(self, *channel_names: str, direction: str = "out") -> PinSnapshot:
        """Sample one atomic snapshot from each requested channel."""
        sampled: dict[str, dict[str, int]] = {}
        for name in channel_names:
            channel = self.bindings.channel(name)
            bundle = channel.outputs if direction == "out" else channel.inputs
            if bundle is None:
                raise KeyError(f"channel {name!r} has no {direction} bundle")
            spec = next(item for item in CHANNEL_SPECS if item.name == name)
            fields = tuple(
                item.field for item in (spec.outputs if direction == "out" else spec.inputs)
            )
            snapshot = bundle.sample()
            sampled[name] = {field: snapshot[field].as_int() for field in fields}
        return PinSnapshot(sampled)

    def pin(self, port: str) -> object:
        """Return a validated generated top-level pin."""
        return self.bindings.pin(port)

    @property
    def execution(self) -> Execution:
        """Return the active Execution for monitor bindings."""
        if self._execution is None:
            raise RuntimeError("pin environment is not active")
        return self._execution

    def probe(self, name: str):
        """Return a cached Picker internal-signal candidate or fail loudly."""
        if name in self._probes:
            return self._probes[name]
        signal = None
        try:
            signal = self.dut.GetInternalSignalView(name).PackedData()
        except (AttributeError, RuntimeError, ValueError):
            signal = None
        if signal is None:
            signal = self.dut.GetInternalSignal(name)
        if signal is None:
            raise LookupError(f"internal signal {name!r} is not available in this build")
        self._probes[name] = signal
        return signal

    def probe_int(self, name: str) -> int:
        return self.probe(name).U()


@asynccontextmanager
async def slice2_pin_env(dut: object):
    """Convenience async context for callers that do not use a pytest fixture."""
    env = Slice2PinEnv(dut)
    async with env:
        yield env
