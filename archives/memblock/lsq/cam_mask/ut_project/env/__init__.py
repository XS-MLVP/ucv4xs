"""Root environment for LqMaskModule.

Responsibilities
----------------

* ``env/bundle.py``: validated live Toffee Bundle over the real 124 exported
  ports (field inventory, direction, width, unique ownership).
* ``env/driver.py``: single-owner SignalDriver for the 11 data input pins;
  the clock is owned by ``XCommClockBackend``.
* ``env/monitor.py``: two SamplingMonitors capturing immutable snapshots at
  the combinational-stable pre-edge phase and the rising-edge phase.
* ``checker.py``: independent snapshot comparator backed by Toffee Scoreboard.
* ``transactions.py``: legal-domain validation for write cycles and query
  results.

The DUT has no reset, no handshake and no backpressure.  Tests never touch
physical pins or call raw Step/RefreshComb; they use the environment API:

* ``offer(request)`` - emit one validated CycleInput after a falling edge
  and observe the pre-edge combinational response (request issued, not yet
  accepted);
* ``accept()`` - advance to rising sampling edge N, accepting the offered
  request and returning the post-edge response (writes become visible after
  N+1 and are tracked as outstanding);
* ``respond(mask0, mask1)`` / ``query_without_clock`` - change both query
  masks and observe the combinational response without accepting a clock;
* ``step(request)`` - convenience composition of offer + accept returning
  a CycleObservation;
* ``finish(observe_cycles)`` - accept bounded idle cycles to drain in-flight
  writes and require zero outstanding write obligations.

``obligations()`` exposes issued/accepted/visible/outstanding counters.

``LqMaskEnv`` is an async context manager; the project root ``conftest.py``
registers the ``env`` fixture that owns this context and releases resources in
the order Execution/components -> backend -> native DUT (the native_dut
fixture finishes the DUT after the env fixture exits).
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import replace
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from toffee import Execution, XCommClockBackend

from checker import LqMaskChecker
from dut.LqMaskModule import DUTLqMaskModule
from transactions import (
    CycleInput,
    CycleObservation,
    FULL_MASK,
    NUM_SLOTS,
    NUM_WRITE_PORTS,
    PortSnapshot,
    SLOT_MASK,
)


def _load_project_coverage():
    """Load the project-local coverage.py without relying on sys.path order."""
    module_path = Path(__file__).resolve().parent.parent / "coverage.py"
    module_name = "_lqmask_project_coverage"
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load project coverage module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(module_name, module)
    spec.loader.exec_module(module)
    return module


_PROJECT_COVERAGE = _load_project_coverage()
LqMaskCoverage = _PROJECT_COVERAGE.LqMaskCoverage

from .bundle import (
    BundleOwnershipError,
    LqMaskPortBundle,
    OWNERSHIP,
    PORT_SPECS,
    PortBindingError,
    PortSpec,
    actual_port_names,
    expected_port_names,
    port_schema,
    validate_port_surface,
)
from .driver import LqMaskDriver
from .monitor import LqMaskMonitor, decode_sample


class LqMaskEnv:
    """Per-test environment owning one Execution over the real DUT."""

    def __init__(self, dut) -> None:
        if dut is None:
            raise PortBindingError("LqMaskEnv requires the real native DUT")
        self.dut = dut
        self.ports = LqMaskPortBundle(dut)
        self.backend = XCommClockBackend(dut.GetXClock())
        self.driver = LqMaskDriver(self.ports.clock, self.ports)
        self.monitor = LqMaskMonitor(self.ports)
        self.checker = LqMaskChecker("lqmask_env_checker")
        self.coverage = LqMaskCoverage()
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=list(self.monitor.monitors),
        )
        self._cycle = 0
        self._entered = False
        self._offered_request: Optional[CycleInput] = None
        self._offered_pre: Optional[PortSnapshot] = None
        self._cov_slots: List[Optional[int]] = [None] * NUM_SLOTS
        self._cov_pending: List[Tuple[int, int]] = []
        self._cov_timing_pending: List[Tuple[int, Optional[int], int]] = []
        self._pending_visible_writes = 0
        self._issued_requests = 0
        self._issued_writes = 0
        self._accepted_cycles = 0
        self._accepted_writes = 0
        self._visible_writes = 0

    async def __aenter__(self) -> "LqMaskEnv":
        if self._entered:
            raise RuntimeError("LqMaskEnv cannot be entered twice")
        await self.execution.__aenter__()
        self._entered = True
        self._cycle = 0
        self._offered_request = None
        self._offered_pre = None
        self._cov_slots = [None] * NUM_SLOTS
        self._cov_pending = []
        self._cov_timing_pending = []
        self._pending_visible_writes = 0
        self._issued_requests = 0
        self._issued_writes = 0
        self._accepted_cycles = 0
        self._accepted_writes = 0
        self._visible_writes = 0
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        try:
            if self._entered:
                await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            close = getattr(self.backend, "close", None)
            if callable(close):
                close()
            self._entered = False
            self._offered_request = None
            self._offered_pre = None
        return False

    @property
    def cycle(self) -> int:
        """Number of rising sampling edges advanced by env.step so far."""
        return self._cycle

    def _require_active(self) -> None:
        if not self._entered:
            raise RuntimeError("LqMaskEnv must be used inside its async context")

    def obligations(self) -> Dict[str, int]:
        """Return request/write obligation counters for the DUT transaction API.

        The DUT has no per-transaction handshake identity, so obligation
        accounting is per cycle and per enabled write port:

        * issued: request driven onto the pins after a falling edge;
        * accepted: rising edge N sampled the request;
        * visible: an accepted write became observable after its N+1 edge;
        * outstanding: accepted writes not yet made visible by a later edge.
        """
        return {
            "issued_requests": self._issued_requests,
            "issued_writes": self._issued_writes,
            "accepted_cycles": self._accepted_cycles,
            "accepted_writes": self._accepted_writes,
            "visible_writes": self._visible_writes,
            "outstanding_writes": self._pending_visible_writes,
            "pending_request": 1 if self._offered_request is not None else 0,
        }

    # -- functional coverage sampling (same snapshot consumption path) -----

    def _sample_query_state(
        self, snapshot: PortSnapshot, visible_slots: List[Optional[int]]
    ) -> None:
        """Sample query-side groups from one real port snapshot.

        Only slots with a value established by legal write history are used
        for classification; M-INIT slots remain masked (None) exactly as in
        the independent comparison.
        """
        known = {
            slot: value
            for slot, value in enumerate(visible_slots)
            if value is not None
        }
        known_mask = 0
        for slot in known:
            known_mask |= 1 << slot
        for port in (0, 1):
            hit = snapshot.result_masks[port] & known_mask
            self.coverage.sample_match_set(port, hit)
            if known_mask == SLOT_MASK:
                self.coverage.sample_match_slots(port, hit)
            self.coverage.sample_byte_bits(port, snapshot.query_masks[port], known)
            self.coverage.sample_byte_classes(
                port, snapshot.query_masks[port], known, hit
            )
        self.coverage.sample_query_pair(
            snapshot.query_masks[0], snapshot.query_masks[1]
        )

    def _sample_rising_inputs(self, snapshot: PortSnapshot, *, in_flight: bool) -> None:
        """Sample write-route, reuse and hold groups from the pins sampled at edge N."""
        enabled = [
            (port, snapshot.waddr[port])
            for port in range(NUM_WRITE_PORTS)
            if snapshot.wen[port] == 1
        ]
        disabled = [
            (port, snapshot.waddr[port], snapshot.wdata[port])
            for port in range(NUM_WRITE_PORTS)
            if snapshot.wen[port] != 1
        ]
        self.coverage.sample_hold_cycle(
            enabled, disabled, in_flight_present=in_flight
        )
        self.coverage.sample_write_cycle(enabled)

    def _sample_pipeline(self, pending_count: int, query_mask: int) -> None:
        self.coverage.sample_timing_pipeline(pending_count, query_mask)

    @staticmethod
    def _key_transitions(
        old_value: Optional[int], new_value: int, query_masks: Tuple[int, int]
    ) -> Tuple[str, ...]:
        if old_value is None:
            return ()
        found: List[str] = []
        for mask in query_masks:
            old_hit = (old_value & mask) != 0
            new_hit = (new_value & mask) != 0
            if old_hit and not new_hit:
                found.append("old_hit_to_new_miss")
            elif (not old_hit) and new_hit:
                found.append("old_miss_to_new_hit")
        return tuple(dict.fromkeys(found))

    def _sample_accept_coverage(
        self, pre: PortSnapshot, post: PortSnapshot, request: CycleInput
    ) -> None:
        """Sample coverage for the rising edge N using pre/post snapshots."""
        enabled_current = [
            (port, request.writes[port].slot, request.writes[port].data)
            for port in range(NUM_WRITE_PORTS)
            if request.writes[port].enabled
        ]
        pre_slots = list(self._cov_slots)

        # Pre-edge N window: query outputs and pipeline before pending writes apply.
        self._sample_query_state(pre, self._cov_slots)
        self._sample_pipeline(len(self._cov_pending), pre.query_masks[0])

        # Rising edge N input sampling (write route, reuse, held disabled ports).
        self._sample_rising_inputs(post, in_flight=bool(self._cov_pending))

        # N+1 pre-edge window for writes accepted at the previous edge.
        for _slot, old_value, new_value in self._cov_timing_pending:
            for transition in self._key_transitions(
                old_value, new_value, pre.query_masks
            ):
                self.coverage.sample_timing_edges("N1_pre", transition)

        # Apply writes accepted at the previous edge: visible after edge N.
        for slot, data in self._cov_pending:
            self._cov_slots[slot] = data

        # N+1 post-edge window for the writes that just became visible.
        for _slot, old_value, new_value in self._cov_timing_pending:
            for transition in self._key_transitions(
                old_value, new_value, post.query_masks
            ):
                self.coverage.sample_timing_edges("N1_post", transition)

        # Edge N writes: sample N_pre/N_post key transitions and queue for N+1.
        new_timing: List[Tuple[int, Optional[int], int]] = []
        for _port, slot, data in enabled_current:
            old_effective = self._cov_slots[slot]
            old_pre = pre_slots[slot]
            if (
                old_pre is not None
                and old_effective is not None
                and old_pre == old_effective
            ):
                for transition in self._key_transitions(
                    old_pre, data, pre.query_masks
                ):
                    self.coverage.sample_timing_edges("N_pre", transition)
            if old_effective is not None:
                for transition in self._key_transitions(
                    old_effective, data, post.query_masks
                ):
                    self.coverage.sample_timing_edges("N_post", transition)
            new_timing.append((slot, old_effective, data))
        self._cov_timing_pending = new_timing
        self._cov_pending = [(slot, data) for _port, slot, data in enabled_current]

        # Post-edge N window: query outputs reflect previous pending writes only.
        self._sample_query_state(post, self._cov_slots)
        self._sample_pipeline(len(self._cov_pending), post.query_masks[0])

    async def offer(self, cycle_input: CycleInput) -> PortSnapshot:
        """Emit one request after a falling edge and return its pre-edge response.

        Request emission is not acceptance: the pins are driven in the low
        phase and the combinational query outputs are captured in the
        combinational-stable window before rising edge N.  The request becomes
        accepted only by a following accept() call.
        """
        self._require_active()
        if self._offered_request is not None:
            raise RuntimeError("a request is already offered and awaiting accept()")
        if not isinstance(cycle_input, CycleInput):
            raise TypeError("offer requires a CycleInput transaction")
        await self.driver.drive(cycle_input)
        pre = await self.monitor.recv_pre()
        pre = replace(pre, cycle=self._cycle)
        self._offered_request = cycle_input
        self._offered_pre = pre
        writes = sum(1 for port in cycle_input.writes if port.enabled)
        self._issued_requests += 1
        self._issued_writes += writes
        return pre

    async def accept(self) -> PortSnapshot:
        """Advance to rising edge N, accepting the offered request.

        Returns the post-edge response snapshot for edge N.  Enabled writes
        accepted at edge N are not visible in this snapshot; they become
        visible after edge N+1 and are tracked as outstanding until then.
        """
        self._require_active()
        if self._offered_request is None:
            raise RuntimeError("accept() requires a previously offered request")
        request = self._offered_request
        pre = self._offered_pre
        writes = sum(1 for port in request.writes if port.enabled)
        await self.driver.accept()
        post = await self.monitor.recv_post()
        post = replace(post, cycle=self._cycle)
        if pre is not None:
            self._sample_accept_coverage(pre, post, request)
        self._visible_writes += self._pending_visible_writes
        self._pending_visible_writes = writes
        self._accepted_cycles += 1
        self._accepted_writes += writes
        self._offered_request = None
        self._offered_pre = None
        self._cycle += 1
        return post

    async def respond(self, mask0: int, mask1: int) -> PortSnapshot:
        """Change both query masks and return the combinational response.

        This drives only the two query-data inputs after a falling edge and
        captures the stable response without accepting any clock edge.  It is
        the response observation path, not a new transaction acceptance.
        """
        self._require_active()
        if self._offered_request is not None:
            raise RuntimeError("respond() cannot be called while a request awaits accept()")
        await self.driver.drive_query_only((mask0, mask1))
        snapshot = await self.monitor.recv_pre()
        snapshot = replace(snapshot, cycle=self._cycle)
        self._sample_query_state(snapshot, self._cov_slots)
        self._sample_pipeline(len(self._cov_pending), snapshot.query_masks[0])
        return snapshot

    async def step(self, cycle_input: CycleInput) -> CycleObservation:
        """Offer one legal request, accept its sampling edge and return both phases.

        The pre snapshot is the stable combination after the driver applies
        inputs in the low phase (before rising edge N).  The post snapshot is
        taken after rising edge N.  Per the design contract, writes sampled
        at N are not yet visible at post N; they become visible at post N+1.
        """
        self._require_active()
        if not isinstance(cycle_input, CycleInput):
            raise TypeError("step requires a CycleInput transaction")
        if self._offered_request is not None:
            raise RuntimeError("step() requires no pending offered request")
        pre = await self.offer(cycle_input)
        observation_cycle = pre.cycle
        post = await self.accept()
        return CycleObservation(
            cycle=observation_cycle,
            request=cycle_input,
            pre=pre,
            post=post,
        )

    async def idle(
        self,
        cycles: int = 1,
        *,
        query_masks: Tuple[int, int] = (0, 0),
    ) -> List[CycleObservation]:
        """Run one or more full idle cycles with all write ports disabled."""
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles <= 0:
            raise ValueError(f"cycles must be a positive integer, got {cycles!r}")
        observations = []
        request = CycleInput.idle(query_masks=query_masks)
        for _ in range(cycles):
            observations.append(await self.step(request))
        return observations

    async def flush_pipeline(self, cycles: int = 3) -> List[CycleObservation]:
        """Apply idle cycles to clear in-flight writes from random init state.

        The DUT has no reset; the verification contract requires startup idle
        cycles (wen=0) to drain the two-stage write pipeline before establishing
        a known pool state through legal writes.
        """
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles < 2:
            raise ValueError("flush_pipeline requires at least 2 idle cycles")
        return await self.idle(cycles)

    async def query_without_clock(self, mask0: int, mask1: int) -> PortSnapshot:
        """Backward-compatible alias of respond()."""
        return await self.respond(mask0, mask1)

    async def finish(self, observe_cycles: int = 2) -> List[CycleObservation]:
        """Drain in-flight writes with idle cycles and verify no obligations remain.

        finish() does not issue writes, reset the DUT or synthesize responses:
        it accepts observe_cycles idle transactions (wen=0) so any accepted
        write reaches its N+1 visibility edge, then requires the
        outstanding-write count to be zero.
        """
        self._require_active()
        if self._offered_request is not None:
            raise RuntimeError("finish() requires all offered requests to be accepted first")
        if (
            isinstance(observe_cycles, bool)
            or not isinstance(observe_cycles, int)
            or observe_cycles < 1
        ):
            raise ValueError(f"observe_cycles must be a positive integer, got {observe_cycles!r}")
        observations = await self.idle(observe_cycles)
        if self._pending_visible_writes != 0:
            raise RuntimeError(
                f"finish() left {self._pending_visible_writes} accepted writes outstanding"
            )
        return observations

    def check_query(self, expected, snapshot: PortSnapshot, **kwargs) -> None:
        """Compare a snapshot's 2x56-bit results via the environment checker."""
        self.checker.check_query(expected, snapshot, **kwargs)

    def check_inputs(self, request: CycleInput, snapshot: PortSnapshot) -> None:
        """Compare monitored input fields against the driven transaction."""
        self.checker.check_inputs(request, snapshot)


# Backward-compatible aliases for earlier scaffold imports.
LqMaskModuleEnv = LqMaskEnv
Env = LqMaskEnv

__all__ = [
    "LqMaskEnv",
    "LqMaskModuleEnv",
    "Env",
    "DUTLqMaskModule",
    "LqMaskPortBundle",
    "LqMaskDriver",
    "LqMaskMonitor",
    "LqMaskChecker",
    "decode_sample",
    "PortSpec",
    "PortBindingError",
    "BundleOwnershipError",
    "PORT_SPECS",
    "OWNERSHIP",
    "actual_port_names",
    "expected_port_names",
    "port_schema",
    "validate_port_surface",
]
