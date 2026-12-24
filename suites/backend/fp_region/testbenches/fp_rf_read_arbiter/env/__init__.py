"""FpRFReadArbiter transaction environment.

The environment owns the real native DUT supplied by the root fixture, a single
:class:`toffee.Execution` that advances the clock, one input driver, one
same-edge monitor and an independent checker.  It never substitutes a Python
model for the RTL and never reads DUT-internal state to build an expected value.

Transaction API (tests never touch physical pins):

* ``drive(offers)`` emits/holds requests on input channels without advancing;
* ``await cycle(offers=None)`` advances one rising edge and returns a
  :class:`CycleResult` that keeps emission, actual accept and output separate;
* ``await advance(cycles)`` holds the current offers for several edges;
* ``await offer(channel, request)`` is the single-channel convenience form;
* ``finish()`` returns checker plus transaction accounting and never pads,
  resets or re-emits requests to clear an obligation.

Lifecycle: construct, ``await start()``, drive/sample with ``cycle()``/
``advance()``, then ``await close()``.  The root conftest owns the single
fixture registration and releases Execution/Backend before the native DUT.
"""

from __future__ import annotations

import importlib.util
import os
from dataclasses import dataclass
from typing import Dict, List

from toffee import Execution, XCommClockBackend

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import (
    AcceptedRequest,
    CycleResult,
    OutputTransaction,
    ReadRequest,
    TransactionObligationError,
)

from .bundle import InterfaceBundles, bind_interface
from .checker import FpRFReadArbiterChecker
from .driver import FpRFReadArbiterDriver
from .monitor import CycleSnapshot, FpRFReadArbiterMonitor

_RESET_CYCLES = 2


def _load_coverage_model():
    """Load the project ``coverage.py`` by path to avoid package-name clashes."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "coverage.py")
    if not os.path.exists(path):
        raise FileNotFoundError(f"project coverage model not found: {path}")
    spec = importlib.util.spec_from_file_location("fprf_coverage_model", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "formal_coverage_groups"):
        raise ImportError(f"{path} does not export formal_coverage_groups")
    return module


_COVERAGE = _load_coverage_model()


@dataclass(frozen=True)
class _Emission:
    """One emitted request identity held on an input channel."""

    uid: int
    payload: Dict[str, int]


class FpRFReadArbiterEnv:
    """Bind the real FpRFReadArbiter and expose transaction-level operations."""

    def __init__(self, dut):
        self.dut = dut
        self.bundles: InterfaceBundles = bind_interface(dut)
        self.driver = FpRFReadArbiterDriver(
            dut.clock, self.bundles.stimulus, self.bundles.input_channels
        )
        self.monitor = FpRFReadArbiterMonitor(
            dut.clock, self.bundles.stimulus, self.bundles.observe
        )
        self.checker = FpRFReadArbiterChecker(
            pass_routes=_COVERAGE.PASS_ROUTES,
            arb_groups=_COVERAGE.ARB_GROUPS,
            unused_inputs=_COVERAGE.UNUSED_INPUTS,
        )
        self.backend = None
        self.execution = None
        self._offered = self.driver.held()
        self._emitted: Dict[str, _Emission] = {}
        self._accepted_uids: set[int] = set()
        self._next_uid = 1
        self._txn = {
            "emissions": 0,
            "accepted": 0,
            "accept_events": 0,
            "duplicate_accepts": 0,
            "abandoned": 0,
            "output_events": 0,
        }

    # -- lifecycle ---------------------------------------------------------
    async def start(self) -> "FpRFReadArbiterEnv":
        if self.execution is not None:
            raise RuntimeError("environment already started")
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=_COVERAGE.formal_coverage_groups(
                self.dut, clock=self.backend.clock
            ),
        )
        await self.execution.__aenter__()
        return self

    async def close(self) -> None:
        execution, self.execution = self.execution, None
        if execution is not None:
            await execution.__aexit__(None, None, None)

    async def __aenter__(self) -> "FpRFReadArbiterEnv":
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    # -- stimulus / transaction API ---------------------------------------
    async def reset(self, cycles: int = _RESET_CYCLES) -> None:
        """Asynchronous active-high reset advanced through the Execution engine."""
        self.driver.drive_idle()
        self.dut.reset.value = 1
        await self.driver.tick(cycles)
        self.dut.reset.value = 0
        await self.driver.tick(1)
        for _ in range(cycles + 1):
            await self.monitor.recv()
        self._offered = self.driver.held()

    def set_reset(self, level: int) -> None:
        """Drive the asynchronous reset pin (harness control) between edges.

        Reset scenarios need to observe the reset-active and release phases on
        real pins, which the one-shot :meth:`reset` helper does not expose.  The
        ``reset`` pin is owned by the harness, not the input driver, so this is
        the only physical control the scenario tests touch.
        """
        if level not in (0, 1):
            raise ValueError(f"reset level must be 0 or 1, got {level!r}")
        self.dut.reset.value = level

    @property
    def reset_level(self) -> int:
        return int(self.dut.reset.value)

    def drive(self, offers) -> None:
        """Emit/hold requests on the given channels without advancing the clock.

        ``offers`` may use a full ``io_in_<base>`` name or the bare channel base;
        unknown channels, duplicate channels, missing/unknown fields and
        out-of-range values raise before any pin is written.
        """
        self.driver.apply(offers)
        self._offered = self.driver.held()

    async def cycle(self, offers=None) -> CycleResult:
        """Advance one rising edge; return emission/accept/output separately."""
        if offers is not None:
            self.drive(offers)
        self._offered = self.driver.held()
        self._sync_emissions()
        await self.driver.tick(1)
        transfer = await self.monitor.recv()
        snapshot = transfer.value
        self.checker.check_cycle(self._offered, snapshot)
        return self._build_cycle_result(snapshot)

    async def advance(self, cycles: int = 1) -> List[CycleResult]:
        """Hold the current offers for ``cycles`` rising edges."""
        if cycles < 1:
            raise ValueError(f"advance cycles must be >= 1, got {cycles}")
        return [await self.cycle(None) for _ in range(cycles)]

    async def offer(self, channel: str, request) -> CycleResult:
        """Emit one request on ``channel`` for one edge (other channels idle)."""
        return await self.cycle({channel: request})

    async def step(self, offers=None) -> CycleSnapshot:
        """Backward-compatible raw snapshot form of :meth:`cycle`."""
        result = await self.cycle(offers)
        return result.snapshot

    async def run(self, offers, cycles: int = 1):
        """Hold ``offers`` for ``cycles`` edges, returning raw snapshots."""
        self.drive(offers)
        return [(await self.cycle(None)).snapshot for _ in range(cycles)]

    def finish(self, require_settled: bool = False):
        """Return checker and transaction accounting.

        ``require_settled`` raises when an emitted request was never accepted;
        it never pads responses, resets, or re-emits requests to clear debt.
        """
        pending = self.pending()
        summary = dict(self.checker.summary())
        summary.update(
            {
                "txn_emissions": self._txn["emissions"],
                "txn_accepted": self._txn["accepted"],
                "txn_accept_events": self._txn["accept_events"],
                "txn_duplicate_accepts": self._txn["duplicate_accepts"],
                "txn_abandoned": self._txn["abandoned"],
                "txn_output_events": self._txn["output_events"],
                "txn_pending": len(pending),
                "txn_pending_channels": tuple(sorted(pending)),
            }
        )
        if require_settled and pending:
            raise TransactionObligationError(
                "unsettled emitted requests on channels "
                f"{sorted(pending)}; finish never fabricates acceptance"
            )
        return summary

    # -- transaction bookkeeping ------------------------------------------
    def _sync_emissions(self) -> None:
        """Assign/keep an identity for every request actually driven at an edge.

        A payload change or a ``valid`` 0->1 transition starts a new transaction
        UID; an unchanged held request keeps its UID.  A dropped unaccepted
        request is counted as abandoned, not silently forgotten.
        """
        for channel in self.bundles.input_channels:
            payload = dict(self._offered[channel])
            previous = self._emitted.get(channel)
            if not payload["valid"]:
                if previous is not None:
                    self._emitted.pop(channel, None)
                    if previous.uid not in self._accepted_uids:
                        self._txn["abandoned"] += 1
                continue
            if previous is None or previous.payload != payload:
                if previous is not None and previous.uid not in self._accepted_uids:
                    self._txn["abandoned"] += 1
                uid = self._next_uid
                self._next_uid += 1
                self._emitted[channel] = _Emission(uid=uid, payload=payload)
                self._txn["emissions"] += 1

    def _build_cycle_result(self, snapshot: CycleSnapshot) -> CycleResult:
        offered = {
            channel: ReadRequest.from_fields(self._offered[channel])
            for channel in self.bundles.input_channels
        }
        accepted = []
        for channel in self.bundles.input_channels:
            request = offered[channel]
            if not request.valid or snapshot.input_ready(channel) != 1:
                continue
            emission = self._emitted.get(channel)
            if emission is None:
                raise RuntimeError(
                    f"internal error: accepted channel {channel!r} has no emission UID"
                )
            repeat = emission.uid in self._accepted_uids
            if repeat:
                self._txn["duplicate_accepts"] += 1
            else:
                self._accepted_uids.add(emission.uid)
                self._txn["accepted"] += 1
            self._txn["accept_events"] += 1
            accepted.append(
                AcceptedRequest(
                    channel=channel,
                    uid=emission.uid,
                    request=request,
                    repeat=repeat,
                )
            )

        outputs = []
        for channel in self.bundles.output_channels:
            fields = snapshot.output_fields(channel)
            if fields["valid"]:
                outputs.append(
                    OutputTransaction(
                        channel=channel,
                        tick=snapshot.tick,
                        request=ReadRequest.from_fields(fields),
                    )
                )
        self._txn["output_events"] += len(outputs)

        return CycleResult(
            tick=snapshot.tick,
            offered=offered,
            accepted=tuple(accepted),
            outputs=tuple(outputs),
            snapshot=snapshot,
        )

    def pending(self) -> Dict[str, int]:
        """Return ``{channel: uid}`` for emitted requests not yet accepted."""
        return {
            channel: emission.uid
            for channel, emission in self._emitted.items()
            if emission.uid not in self._accepted_uids
        }

    # -- accessors ---------------------------------------------------------
    @property
    def offered(self):
        """Payloads currently driven for every input channel (independent history)."""
        return self.driver.held()

    @property
    def input_channels(self):
        return self.bundles.input_channels

    @property
    def output_channels(self):
        return self.bundles.output_channels

    def claim_report(self):
        return self.bundles.claim_report()
