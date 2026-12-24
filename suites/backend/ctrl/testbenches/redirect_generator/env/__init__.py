"""Environment entry point for the RedirectGenerator unit-test project.

This module binds the real native RedirectGenerator model produced by this
round's BuildToffeeDUT build (package dut/RedirectGenerator, class
DUTRedirectGenerator). It owns:

* construction of that native DUT;
* the Bundle port mapping layer (env/bundle.py) that gives every physical pin a
  single owner and rejects missing/extra fields instead of zero-filling;
* one Execution-managed transaction environment: a single-cycle input driver,
  a stage2 output monitor that samples the whole output channel at the same
  phase, and an independent Scoreboard-based checker.

Tests never instantiate or emulate the design in Python and never poke
`dut.io_*` pins directly; they call the transaction API on the `env` fixture.

Phase contract established from the real build (verified by the Stage 8.7
envcheck, not assumed): the monitor samples at RISING_STABLE before the register
update, so a transaction driven at edge N appears on the stage2 output at edge
N+1. `offer()` therefore drives the request, advances exactly one idle cycle,
and publishes that cycle's full output snapshot. `reset()`/`observe()` return
their snapshots directly so they do not pollute the response queue.

Why a custom monitor instead of a permanently armed `SamplingMonitor`:
this DUT has no ready/ack, so idle cycles carry no meaning, while an always
armed rising-edge subscription would force the xreactor pump to free-run the
clock between test statements and overflow the monitor queue (see
`Reactor.has_clock_work`). The monitor below is still a real Toffee
`Monitor` with exactly one consumer; it is captured once per advanced cycle.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional

from toffee import (
    ClockCycles,
    Execution,
    Monitor,
    Scoreboard,
    SyncDriver,
    XCommClockBackend,
)

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTRedirectGenerator = _ucv_load_dut_class('redirect_generator')

from suites.backend.ctrl.testbenches.redirect_generator.env.bundle import (
    ALL_PORTS,
    PortMappingError,
    PortOwnership,
    PortSpec,
    assert_exported_port_set,
    bind_redirect_bundles,
    physical_port_names,
)

from suites.backend.ctrl.testbenches.redirect_generator.coverage import (
    instantiate_formal,
    sample_formal_observation,
)

__all__ = [
    "DUTRedirectGenerator",
    "create_dut",
    "InputTransaction",
    "Stage2Snapshot",
    "Observation",
    "RedirectInputDriver",
    "Stage2Monitor",
    "RedirectChecker",
    "RedirectEnv",
    "ResponseTimeout",
    "OutstandingTransactions",
    "ALL_PORTS",
    "PortMappingError",
    "PortOwnership",
    "PortSpec",
    "assert_exported_port_set",
    "bind_redirect_bundles",
    "physical_port_names",
]

_STAGE2_PREFIX = "io_stage2Redirect_"
_STAGE2_BITS = "io_stage2Redirect_bits_"


def create_dut(*args, **kwargs):
    """Construct the real native RedirectGenerator model of this build."""
    return DUTRedirectGenerator(*args, **kwargs)


def _logical_output_name(physical: str) -> str:
    """Flatten a physical stage2 port name to its spec-level field name."""
    if physical == _STAGE2_PREFIX + "valid":
        return "valid"
    if physical.startswith(_STAGE2_BITS):
        return physical[len(_STAGE2_BITS):]
    if physical.startswith(_STAGE2_PREFIX):
        return physical[len(_STAGE2_PREFIX):]
    return physical


def _physical_output_name(logical: str) -> str:
    if logical == "valid":
        return _STAGE2_PREFIX + "valid"
    return _STAGE2_BITS + logical


def _idle_mapping(bundle) -> Dict[str, int]:
    """Explicit all-zero payload for an inactive channel (not a partial drive)."""
    return {name: 0 for name in bundle.keys()}


@dataclass(frozen=True)
class InputTransaction:
    """One single-cycle drive of the three input channels.

    A channel passed as None is explicitly inactive for that cycle and is driven
    with the complete idle mapping (valid=0, payload=0). A provided mapping must
    be complete for that channel: Bundle.drive raises on a missing or extra key,
    so an active payload is never silently zero-filled.
    """

    exu: Optional[Mapping[str, int]] = None
    replay: Optional[Mapping[str, int]] = None
    rob_flush: Optional[Mapping[str, int]] = None

    def is_idle(self) -> bool:
        return self.exu is None and self.replay is None and self.rob_flush is None


@dataclass(frozen=True)
class Stage2Snapshot:
    """Immutable snapshot of the whole stage2Redirect output channel."""

    _value: Any

    @classmethod
    def from_bundle(cls, bundle) -> "Stage2Snapshot":
        return cls(bundle.sample())

    def as_dict(self) -> Dict[str, int]:
        """Physical port name -> integer value, for all 30 output ports."""
        return dict(self._value.as_dict())

    def as_logical(self) -> Dict[str, int]:
        """Spec-level field name -> integer value (e.g. valid, pc, target)."""
        return {
            _logical_output_name(name): int(value)
            for name, value in self._value.items()
        }

    @property
    def valid(self) -> int:
        return int(self._value["io_stage2Redirect_valid"])

    def field(self, name: str) -> int:
        """Read one field by logical or physical name."""
        physical = name if name in self._value else _physical_output_name(name)
        return int(self._value[physical])

    def matches(self, expected: Mapping[str, int]) -> bool:
        """True only when every supplied spec-level field equals the snapshot."""
        actual = self.as_logical()
        return all(actual[key] == int(value) for key, value in expected.items())


@dataclass(frozen=True)
class Observation:
    """One advanced cycle: the driving request plus the sampled stage2 output.

    For an `offer()` response the `inputs` field is the transaction that
    produced this snapshot even though the response cycle itself drove idle.
    """

    event: Any
    inputs: InputTransaction
    stage2: Stage2Snapshot

    @property
    def tick(self) -> int:
        return int(self.event.tick)

    @property
    def valid(self) -> int:
        return self.stage2.valid

    @property
    def output(self) -> Stage2Snapshot:
        return self.stage2


class RedirectInputDriver(SyncDriver):
    """Single-cycle driver for the three no-ready input channels plus reset.

    `send(InputTransaction)` drives the complete channel payloads, waits one
    clock edge (the acceptance edge), then returns the inputs to idle. It never
    waits for a response; response observation and checking are the monitor and
    checker's job. The clock is owned by the XCommClockBackend; this driver only
    uses it as the advance reference and never writes it.
    """

    def __init__(self, clock, bundles, reset_signal: Any) -> None:
        self.clock = clock
        self._bundles = bundles
        self._reset = reset_signal
        self._idle = {
            "exu": _idle_mapping(bundles.exu_redirect),
            "replay": _idle_mapping(bundles.load_replay),
            "rob_flush": _idle_mapping(bundles.rob_flush),
        }
        self.last_driven: Optional[InputTransaction] = None
        signals: List[Any] = []
        for bundle in (
            bundles.exu_redirect,
            bundles.load_replay,
            bundles.rob_flush,
        ):
            signals.extend(bundle.values())
        signals.append(reset_signal)
        super().__init__(signals, name="redirect.inputs")

    def _apply(self, transaction: InputTransaction) -> None:
        self.last_driven = transaction
        self._bundles.exu_redirect.drive(
            self._idle["exu"] if transaction.exu is None else transaction.exu
        )
        self._bundles.load_replay.drive(
            self._idle["replay"] if transaction.replay is None else transaction.replay
        )
        self._bundles.rob_flush.drive(
            self._idle["rob_flush"]
            if transaction.rob_flush is None
            else transaction.rob_flush
        )

    def drive_idle(self) -> None:
        """Drive the complete idle tuple without advancing the clock."""
        self._apply(InputTransaction())

    def set_reset(self, value: int) -> None:
        """Set the asynchronous, active-high reset level."""
        self._reset.value = int(value)

    async def wait_cycle(self) -> Any:
        """Advance exactly one clock edge and return its event."""
        return await ClockCycles(self.clock, 1)

    async def _drive_one(self, request: InputTransaction) -> Any:
        self._apply(request)
        try:
            return await self.wait_cycle()
        finally:
            self.drive_idle()


class Stage2Monitor(Monitor):
    """Single-consumer monitor for the whole stage2Redirect output channel.

    `capture` is called synchronously at the sampled boundary of every cycle the
    environment advances. It samples all 30 output ports at once, so no field is
    read at a different phase. Only snapshots explicitly published by
    `offer()` enter the response queue; reset/observation cycles are returned
    directly to their caller. The monitor never derives expected values.
    """

    def __init__(self, stage2_bundle) -> None:
        self._stage2 = stage2_bundle
        self._responses: "asyncio.Queue[Observation]" = asyncio.Queue()
        self._closed = False
        self._execution = None
        self.captured = 0
        self.published = 0

    def start(self, execution: Any) -> "Stage2Monitor":
        self._execution = execution
        return self

    def capture(self, event: Any, inputs: Optional[InputTransaction] = None) -> Observation:
        if self._closed:
            raise RuntimeError("stage2 monitor is closed")
        observation = Observation(
            event=event,
            inputs=inputs if inputs is not None else InputTransaction(),
            stage2=Stage2Snapshot.from_bundle(self._stage2),
        )
        self.captured += 1
        return observation

    def publish(self, observation: Observation) -> Observation:
        if self._closed:
            raise RuntimeError("stage2 monitor is closed")
        self._responses.put_nowait(observation)
        self.published += 1
        return observation

    async def recv(self) -> Observation:
        if self._closed:
            raise RuntimeError("stage2 monitor is closed")
        return await self._responses.get()

    def pending(self) -> int:
        return self._responses.qsize()

    async def aclose(self) -> None:
        self._closed = True


class RedirectChecker:
    """Independent field checker for observed stage2 snapshots.

    Every expected value is supplied by the caller from an independent oracle
    (verification spec section 4). This class never reads the DUT to build
    expected data; it only compares a caller-supplied mapping against one
    immutable snapshot through a Toffee Scoreboard.
    """

    def __init__(self, name: str = "redirect.stage2") -> None:
        self.scoreboard = Scoreboard(name, compare=_assert_equal)

    def check_fields(self, expected: Mapping[str, int], actual: Stage2Snapshot) -> None:
        logical = actual.as_logical()
        unknown = sorted(set(expected) - set(logical))
        if unknown:
            raise KeyError("unknown stage2 field(s): " + ", ".join(unknown))
        for name, expected_value in expected.items():
            self.scoreboard.check(
                expected=int(expected_value),
                actual=logical[name],
                context=None,
            )

    def check_valid(self, expected_valid: int, actual: Stage2Snapshot) -> None:
        self.check_fields({"valid": int(expected_valid)}, actual)

    def check(self, expected: Mapping[str, int], actual: Stage2Snapshot) -> None:
        """Alias used by scenarios: compare a caller-supplied expected mapping."""
        self.check_fields(expected, actual)


def _assert_equal(expected, actual) -> None:
    if expected != actual:
        raise AssertionError(f"expected {expected!r} != actual {actual!r}")


class ResponseTimeout(RuntimeError):
    """No response appeared within the bounded number of observed cycles."""


class OutstandingTransactions(RuntimeError):
    """The environment still holds unconsumed published responses at finish()."""


class RedirectEnv:
    """One Execution-owned transaction environment around the real native DUT."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.bundles = bind_redirect_bundles(dut)
        # The generated wrapper only exposes the clock pin to the XClock
        # trigger engine after it is registered; without this the backend
        # advances its own tick but never toggles the DUT clock.
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut)
        # ClockCycles must reference the backend's XClock object, not the bare
        # clock pin XData.
        self.driver = RedirectInputDriver(
            dut.GetXClock(), self.bundles, self.bundles.clock_reset["reset"]
        )
        self.monitor = Stage2Monitor(self.bundles.stage2_redirect)
        self.checker = RedirectChecker()
        # Formal coverage groups are instantiated with capture=True here and
        # sampled manually through sample_coverage() on the same comparison
        # path as the independent expected values. They are deliberately NOT
        # handed to Execution: these are semantic sampling groups with no
        # signal binding, and Execution.__aenter__ requires every coverage
        # group to be bound before start (see Guide_Doc/ut-coverage.md).
        self.coverage_groups = instantiate_formal()
        self._execution: Optional[Execution] = None
        self.offered = 0
        self.received = 0

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self) -> "RedirectEnv":
        if self._execution is not None:
            raise RuntimeError("environment is already active")
        execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        await execution.__aenter__()
        self._execution = execution
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        execution, self._execution = self._execution, None
        if execution is None:
            return
        # Execution closes drivers and monitors, then releases the backend
        # before the native_dut fixture closes the native model.
        await execution.__aexit__(exc_type, exc, traceback)

    @property
    def active(self) -> bool:
        return self._execution is not None

    def _require_active(self) -> None:
        if self._execution is None:
            raise RuntimeError("environment must be entered before use")

    # -- functional coverage ----------------------------------------------
    def sample_coverage(self, observation: Mapping[str, Any]):
        """Sample the eight formal groups from one scenario observation.

        The observation is built by the caller from the same independent model
        decision that produces the expected stage2 mapping, so coverage never
        reads the DUT snapshot to decide a bin.  Auxiliary self-check groups
        stay capture=False and are not part of this path.
        """
        self._require_active()
        if not isinstance(observation, Mapping):
            raise TypeError("coverage observation must be a mapping")
        return sample_formal_observation(self.coverage_groups, observation)

    # -- low-level cycle advancement --------------------------------------
    async def _advance(self, transaction: InputTransaction) -> Observation:
        event = await self.driver.send(transaction)
        return self.monitor.capture(event, transaction)

    # -- transaction API ---------------------------------------------------
    async def reset(self, cycles: int = 3) -> List[Observation]:
        """Assert reset for cycles cycles, release it, and return snapshots.

        Reset observations are returned directly and are not put on the
        response queue, so they cannot be mistaken for a transaction response.
        """
        self._require_active()
        if int(cycles) <= 0:
            raise ValueError("reset cycles must be positive")
        observations: List[Observation] = []
        self.driver.set_reset(1)
        self.driver.drive_idle()
        for _ in range(int(cycles)):
            event = await self.driver.wait_cycle()
            observations.append(self.monitor.capture(event, InputTransaction()))
        self.driver.set_reset(0)
        event = await self.driver.wait_cycle()
        observations.append(self.monitor.capture(event, InputTransaction()))
        return observations

    async def offer(
        self,
        *,
        exu: Optional[Mapping[str, int]] = None,
        replay: Optional[Mapping[str, int]] = None,
        rob_flush: Optional[Mapping[str, int]] = None,
    ) -> Observation:
        """Submit one transaction and return/publish its stage2 response.

        The request is driven at edge N; the one-cycle registered response is
        sampled at edge N+1. Only that response cycle is published.
        """
        self._require_active()
        transaction = InputTransaction(exu=exu, replay=replay, rob_flush=rob_flush)
        await self._advance(transaction)
        response = await self._advance(InputTransaction())
        response = Observation(
            event=response.event,
            inputs=transaction,
            stage2=response.stage2,
        )
        self.offered += 1
        self.monitor.publish(response)
        return response

    async def observe(self, cycles: int = 1) -> List[Observation]:
        """Advance idle cycles and return their snapshots without publishing."""
        self._require_active()
        if int(cycles) <= 0:
            raise ValueError("cycles must be positive")
        return [await self._advance(InputTransaction()) for _ in range(int(cycles))]

    async def receive(self, timeout_cycles: int = 8) -> Observation:
        """Return the next published response, advancing idle cycles if needed.

        It never selects a sample by comparing against expected data; it returns
        the first cycle snapshot offered by the contract, valid or not.
        """
        self._require_active()
        if int(timeout_cycles) <= 0:
            raise ValueError("timeout_cycles must be positive")
        for _ in range(int(timeout_cycles) + 1):
            if self.monitor.pending():
                self.received += 1
                return await self.monitor.recv()
            await self._advance(InputTransaction())
        raise ResponseTimeout(
            f"no stage2 response within {timeout_cycles} idle cycles"
        )

    async def finish(
        self,
        *,
        timeout_cycles: int = 8,
        observe_cycles: int = 0,
        allow_pending: int = 0,
    ) -> None:
        """Settle the environment without resetting or fabricating responses.

        A requested tail is a real idle advance; pending published responses are
        reported rather than silently discarded or back-filled.
        """
        self._require_active()
        if int(observe_cycles) < 0:
            raise ValueError("observe_cycles must be non-negative")
        if int(observe_cycles):
            await self.observe(int(observe_cycles))
        pending = self.monitor.pending()
        if pending > int(allow_pending):
            raise OutstandingTransactions(
                f"{pending} published response(s) were not consumed; "
                f"allow_pending={allow_pending}"
            )

    @property
    def api(self):
        """Lazily build the stable logical transaction API for this env.

        Imported lazily so env/__init__ does not import env/api at module load
        time (env/api imports the RedirectEnv symbols from this module).
        """
        from suites.backend.ctrl.testbenches.redirect_generator.env.api import TransactionAPI

        current = getattr(self, "_api", None)
        if current is None or current.env is not self:
            current = TransactionAPI(self)
            self._api = current
        return current
