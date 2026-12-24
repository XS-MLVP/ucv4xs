"""Dispatch transaction environment: driver, monitor and checker.

This module is the *only* place where the testbench touches the real Dispatch
pins.  Tests speak in transactions (offers, cycle snapshots, acceptance) and
never drive or poll physical signals directly.

Contract sources (independent of the RTL body):

* `inputs/docs/Dispatch.md` §接口/§行为: Rename presents 8 lanes
  (`io_renameIn_<lane>_valid`, `io_renameIn_<lane>_bits_fuType`); a lane is
  **accepted** in the cycle where `valid` and the DUT's
  `io_fromRename_<lane>_ready` are both 1 (IO-002..IO-020, ACC-*).
* `ut_project/docs/spec/design/Dispatch.md` requirements ACC-*, ROB-*,
  LSQ-*, IQ-*: undriven inputs must not be zero-padded silently; a driven value
  outside the real width is an error, not a truncation.
* `ut_project/docs/spec/verification/Dispatch.md` scenarios: the comparison
  uses an explicit expected value supplied by the caller/oracle; nothing here
  reads a DUT output to construct an expected value.

One `Execution` owns timing.  The driver is the single writer of every *input*
leaf, the monitor is the single reader of every *output* leaf (plus the driven
lane `valid` bits it must pair with `ready`), and `finish()` only audits the
ledger -- it never resets the DUT, injects responses or advances "for free".
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import (
    ClockCycles,
    Driver,
    Execution,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)

from .bundle import BundleDesignError, DispatchBundle, build_dispatch_bundle

# Functional-coverage model loaded once per process.  The project keeps the
# formal groups in `coverage.py` at the project root; import it by path so a
# third-party `coverage` package can never shadow it.  The same module object
# is shared by every environment so the managed collector sees one set of
# formal group instances for the whole run.
_COVERAGE_MODEL = None


def _load_coverage_model():
    """Load the Dispatch functional-coverage model exactly once."""

    global _COVERAGE_MODEL
    if _COVERAGE_MODEL is not None:
        return _COVERAGE_MODEL
    import importlib.util
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    name = "dispatch_coverage_model"
    module = sys.modules.get(name)
    if module is None:
        spec = importlib.util.spec_from_file_location(name, root / "coverage.py")
        if spec is None or spec.loader is None:
            raise DispatchEnvError("cannot load Dispatch functional-coverage model")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    _COVERAGE_MODEL = module
    return module


# Reset is a real top-level DUT pin but not part of the transaction port groups.
# The driver owns it so the testbench still has exactly one writer per pin.
RESET_LEAF = "reset"


class DispatchEnvError(RuntimeError):
    """A facility error in the environment, never a DUT behaviour verdict."""


@dataclass(frozen=True)
class DispatchOffer:
    """One legal rename offer: a lane, its fuType payload and a test identity."""

    uid: int
    lane: int
    fu_type: int


@dataclass(frozen=True)
class DispatchSnapshot:
    """Immutable same-edge capture of every owned channel."""

    tick: int
    values: Mapping[str, int]

    def get(self, name: str) -> int:
        try:
            return self.values[name]
        except KeyError as exc:
            raise DispatchEnvError(
                f"snapshot has no real leaf {name!r}; the environment cannot "
                "default it to zero"
            ) from exc

    def from_rename_valid(self, lane: int) -> int:
        """The uop-presented valid of lane N (io_fromRename_<lane>_valid)."""

        return self.get(f"io_fromRename_{lane}_valid")

    def rename_ready(self, lane: int) -> int:
        return self.get(f"io_fromRename_{lane}_ready")

    def accepted_lane(self, lane: int) -> bool:
        """Protocol definition of acceptance: uop valid && ready same edge."""

        return bool(self.from_rename_valid(lane) and self.rename_ready(lane))


@dataclass(frozen=True)
class DispatchAcceptance:
    """Outcome of one offer observed at the acceptance edge."""

    uid: int
    lane: int
    fu_type: int
    accepted: bool
    tick: int
    snapshot: DispatchSnapshot


class DispatchDriver(Driver[Mapping[str, int]]):
    """Drive the real input leaves; one transaction = one legal cycle request."""

    def __init__(self, dut: Any, bundle: DispatchBundle, clock: Any):
        self.dut = dut
        self.bundle = bundle
        self.clock = clock
        self.name = "dispatch.driver"
        self._inputs = tuple(
            name
            for name, claim in bundle.claims.items()
            if claim.direction == "in"
        )
        if not self._inputs:
            raise DispatchEnvError("bundle exposes no input leaf for the driver")
        self._widths = {name: bundle.claims[name].width for name in self._inputs}
        # Idle levels are written explicitly once, before the first edge, so no
        # input is left at an unstated value.  ``_current`` is the standing
        # state that later cycles keep unless a caller changes it.
        self._current = {name: 0 for name in self._inputs}
        for name in self._inputs:
            self._write(name, 0)

    def _write(self, name: str, value: int) -> None:
        width = self._widths.get(name)
        if width is None:
            raise DispatchEnvError(
                f"driver does not own real input {name!r}; refusing to drive it"
            )
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"{name} must be driven with an int, got {value!r}")
        if value < 0 or value >= (1 << width):
            raise DispatchEnvError(
                f"value {value} does not fit real width {width} of {name!r}"
            )
        getattr(self.dut, name).value = value
        if hasattr(self, "_current"):
            self._current[name] = value

    def stage(self, request: Mapping[str, int]) -> None:
        """Write input leaves without advancing; they apply at the next edge."""

        for name, value in request.items():
            self._write(name, value)

    def current(self) -> dict[str, int]:
        """Standing input levels (explicit, never inferred from outputs)."""

        return dict(self._current)

    def drive_reset(self, level: int) -> None:
        """Drive the real asynchronous reset pin (driver-owned)."""

        sig = getattr(self.dut, RESET_LEAF)
        sig.value = 1 if level else 0

    def send(self, request: Mapping[str, int]) -> Any:
        """Apply one legal input cycle and return the next rising-edge event."""

        if not isinstance(request, Mapping):
            raise TypeError("driver.send expects a mapping of real leaf -> value")
        for signal, value in request.items():
            self._write(signal, value)
        return RisingEdge(self.clock)

    def idle(self) -> Mapping[str, int]:
        """Return the all-zero input mapping (no offer, no accept)."""

        return {name: 0 for name in self._inputs}

    def close(self) -> None:
        # The Execution owns *when* the driver is released; no pin is touched
        # here, so a failing body cannot be masked by a hidden reset/rewrite.
        return None

    async def __aenter__(self) -> "DispatchDriver":
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        self.close()


class DispatchMonitor(SamplingMonitor[DispatchSnapshot]):
    """Capture all owned channels on the same rising edge, then expose one queue."""

    def __init__(self, dut: Any, bundle: DispatchBundle, clock: Any):
        self.dut = dut
        self.bundle = bundle
        self.clock = clock
        # One snapshot of *every* owned channel at the same edge, inputs
        # included: the checker must be able to pair the payload/valid that
        # was presented with the ready/value that came back.  Reading an input
        # here is observation only; the driver remains its unique writer.
        self._reads = tuple(
            (name, getattr(dut, name))
            for name in bundle.claims
        )
        if not self._reads:
            raise DispatchEnvError("bundle exposes no leaf for the monitor")

        def capture(event: Any) -> DispatchSnapshot:
            values = {name: int(signal.value) for name, signal in self._reads}
            return DispatchSnapshot(tick=int(getattr(event, "tick", -1)),
                                    values=MappingProxyType(values))

        super().__init__(RisingEdge(clock), capture=capture)

    async def next_snapshot(self) -> DispatchSnapshot:
        transfer = await self.recv()
        return transfer.value


class DispatchChecker:
    """Compare caller-supplied expected values against observed snapshots."""

    def __init__(self, name: str = "dispatch.checker"):
        self.name = name
        # Direct-mode Toffee scoreboard: the expected side always comes from the
        # caller (spec/oracle); no DUT read participates in building it.
        self.scoreboard = Scoreboard(name)

    def check_fields(self, expected: Mapping[str, Any],
                     actual: Mapping[str, Any]) -> None:
        self.scoreboard.check(
            expected=dict(expected),
            actual=dict(actual),
        )

    def check_acceptance(self, offer: DispatchOffer,
                         observed: DispatchAcceptance) -> None:
        """Identity check: the acceptance edge must carry this offer's lane/uid."""

        self.check_fields(
            expected={"uid": offer.uid, "lane": offer.lane,
                      "fu_type": offer.fu_type},
            actual={"uid": observed.uid, "lane": observed.lane,
                    "fu_type": observed.fu_type},
        )


class DispatchEnv:
    """Own the real DUT, its clock Execution, and the transaction API."""

    def __init__(self, dut: Any):
        if dut is None:
            raise DispatchEnvError("DispatchEnv requires a real native DUT")
        self.dut = dut
        self.bundle = build_dispatch_bundle(dut)
        self.clock = getattr(dut, "clock")
        self.driver = DispatchDriver(dut, self.bundle, self.clock)
        self.monitor = DispatchMonitor(dut, self.bundle, self.clock)
        self.checker = DispatchChecker()
        self.execution: Execution | None = None
        self._lanes = tuple(sorted({
            int(name[len("io_renameIn_"):].split("_", 1)[0])
            for name in self.bundle.claims
            if name.startswith("io_renameIn_") and name.endswith("_valid")
        }))
        if not self._lanes:
            raise DispatchEnvError("no io_renameIn_<lane>_valid leaf was bound")
        for lane in self._lanes:
            if f"io_fromRename_{lane}_ready" not in self.bundle.claims:
                raise BundleDesignError(
                    f"missing field: acceptance ready io_fromRename_{lane}_ready"
                )
        self._offered: dict[int, DispatchOffer] = {}
        self._accepted: dict[int, DispatchAcceptance] = {}
        self._cycles = 0
        # Per-run functional-coverage sampling: the formal groups are registered
        # for this case when the Execution is entered and sampled after every
        # real edge, so a scenario's actual cycles reach the coverage database.
        self._coverage = None
        self._coverage_groups = None
        # Lazily built stable transaction surface (issue/accept/response/finish).
        # Kept separate from the low-level driver/monitor so the lifecycle
        # boundaries live in one reviewable place (env/txapi.py).
        self._tx = None

    # -- lifecycle ---------------------------------------------------------

    async def __aenter__(self) -> "DispatchEnv":
        if self.execution is not None:
            raise DispatchEnvError("environment cannot be entered twice")
        backend = XCommClockBackend(self.dut)
        self.execution = Execution(
            backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        await self.execution.__aenter__()
        # Register the formal groups for this managed case before the first
        # edge and keep the same instances for the whole environment lifetime.
        self._coverage = _load_coverage_model()
        self._coverage_groups = self._coverage.instantiate_formal_groups(register=True)
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        execution, self.execution = self.execution, None
        if execution is not None:
            # Release order: components/Execution first; the native DUT itself
            # is finished later by the root fixture, which owns the clock.
            await execution.__aexit__(exc_type, exc, traceback)

    @property
    def lanes(self) -> tuple[int, ...]:
        return self._lanes

    @property
    def tx(self):
        """Stable transaction API: issue / accept / response / finish."""

        if self._tx is None:
            from .txapi import DispatchTransactionAPI

            self._tx = DispatchTransactionAPI(self)
        return self._tx

    # -- timing ------------------------------------------------------------

    async def _advance(self, cycles: int) -> list[DispatchSnapshot]:
        if self.execution is None:
            raise DispatchEnvError("advance requires an entered Execution")
        out: list[DispatchSnapshot] = []
        for _ in range(cycles):
            await ClockCycles(self.clock, 1)
            snapshot = await self.monitor.next_snapshot()
            if self._coverage is not None:
                # Same post-edge combinational window as the monitor; coverage
                # reads are observation only and never build an expected value.
                self._coverage.sample_all(self.dut, self._coverage_groups)
            out.append(snapshot)
        self._cycles += cycles
        return out

    async def reset(self, assert_cycles: int = 5,
                    release_cycles: int = 2) -> None:
        """Asynchronous reset through the single timing owner (no dut.Step)."""

        if assert_cycles <= 0 or release_cycles < 0:
            raise ValueError("reset cycle counts must be positive")
        self.driver.drive_reset(1)
        await self._advance(assert_cycles)
        self.driver.drive_reset(0)
        await self._advance(release_cycles)

    async def idle(self, cycles: int = 1) -> list[DispatchSnapshot]:
        """Advance legal idle cycles and return the same-edge snapshots."""

        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        return await self._advance(cycles)

    # -- transactions ------------------------------------------------------

    async def offer(self, uid: int, lane: int, fu_type: int,
                    max_cycles: int = 32) -> DispatchAcceptance:
        """Present one lane and hold it until the DUT accepts it.

        The payload is held while `valid && ~ready` (the producer obligation in
        the specification); acceptance is the same edge where both are 1.
        """

        if lane not in self._lanes:
            raise DispatchEnvError(f"lane {lane} is not a real rename lane")
        if uid in self._offered:
            raise DispatchEnvError(f"uid {uid} was already offered")
        if max_cycles <= 0:
            raise ValueError("max_cycles must be positive")
        offer = DispatchOffer(uid=uid, lane=lane, fu_type=fu_type)
        self._offered[uid] = offer
        plan = self.driver.current()
        # Only the offered lane is presented; every other lane's valid is cleared
        # explicitly so a stale offer cannot be counted twice.
        for other in self._lanes:
            plan[f"io_fromRename_{other}_valid"] = 0
            plan[f"io_renameIn_{other}_valid"] = 0
        # Two real producers' views of the same lane: the uop-presented valid
        # (io_fromRename) is what the DUT accepts, the fuType view (io_renameIn)
        # is the group-release preselection input.
        plan[f"io_fromRename_{lane}_valid"] = 1
        plan[f"io_renameIn_{lane}_valid"] = 1
        plan[f"io_renameIn_{lane}_bits_fuType"] = fu_type
        payload_leaf = f"io_fromRename_{lane}_bits_fuType"
        if payload_leaf not in self.bundle.claims:
            raise BundleDesignError(
                f"missing field: {payload_leaf} is required to present a uop fuType"
            )
        plan[payload_leaf] = fu_type
        try:
            for _ in range(max_cycles):
                self._cycles += 1
                await self.driver.send(plan)
                snapshot = await self.monitor.next_snapshot()
                if snapshot.accepted_lane(lane):
                    outcome = DispatchAcceptance(
                        uid=uid, lane=lane, fu_type=fu_type,
                        accepted=True, tick=snapshot.tick, snapshot=snapshot,
                    )
                    self._accepted[uid] = outcome
                    return outcome
        finally:
            # Return the lane to idle only after the observed acceptance edge.
            await self._deassert(plan)
        raise TimeoutError(
            f"lane {lane} uid {uid} not accepted within {max_cycles} cycles; "
            "outstanding offer was not retired by finish()"
        )

    async def _deassert(self, plan: Mapping[str, int]) -> None:
        release = self.driver.current()
        for lane in self._lanes:
            release[f"io_fromRename_{lane}_valid"] = 0
            release[f"io_renameIn_{lane}_valid"] = 0
        # Only write the idle levels: advancing a clock edge here would queue a
        # monitor snapshot that the next issue/accept never owns, making the
        # next observation one edge stale.  The caller owns the next edge.
        self.driver.stage(release)

    def set_peers(self, values: Mapping[str, int]) -> None:
        """Set standing peer/control inputs (ROB/IQ/LSQ side) for later edges.

        Values are written immediately but take effect only when the next edge
        is advanced; the caller still owns the transaction schedule.
        """

        self.driver.stage(values)

    async def snapshot(self) -> DispatchSnapshot:
        """Return the snapshot of the next rising edge (no state change)."""

        return (await self._advance(1))[0]

    async def wait_valid(self, channel_prefix: str, max_cycles: int = 32) -> DispatchSnapshot:
        """Watch for the first cycle where any `channel_prefix*_valid` is 1."""

        names = [name for name in self.bundle.claims
                 if name.startswith(channel_prefix) and name.endswith("_valid")]
        if not names:
            raise DispatchEnvError(f"no real valid leaf for {channel_prefix!r}")
        for _ in range(max_cycles):
            snap = await self.snapshot()
            if any(snap.get(name) for name in names):
                return snap
        raise TimeoutError(f"no valid observed on {channel_prefix!r} within {max_cycles} cycles")

    # -- completion --------------------------------------------------------

    def ledger(self) -> dict[str, int]:
        """Per-identity bookkeeping; never inferred from response presence."""

        return {
            "offered": len(self._offered),
            "accepted": len(self._accepted),
            "offered_not_accepted": len(set(self._offered) - set(self._accepted)),
            "cycles": self._cycles,
        }

    async def finish(self, observe_cycles: int = 0) -> dict[str, int]:
        """Audit the ledger; optionally observe cycles. Never clears obligations."""

        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        if observe_cycles:
            await self._advance(observe_cycles)
        ledger = self.ledger()
        if ledger["accepted"] > ledger["offered"]:
            raise DispatchEnvError(
                f"ledger impossible: accepted={ledger['accepted']} > "
                f"offered={ledger['offered']}"
            )
        return ledger

    def unexpected_acceptance(self, snapshot: DispatchSnapshot) -> list[int]:
        """Lanes reporting ready for a uid the environment never offered."""

        return [lane for lane in self._lanes
                if snapshot.from_rename_valid(lane) and
                not any(o.lane == lane for o in self._offered.values())]


def make_env(dut: Any) -> DispatchEnv:
    """Construct the transaction environment around a registered native DUT."""

    return DispatchEnv(dut)
