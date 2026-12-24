"""Transaction environment for the real WbFuBusyTable DUT.

One ``Execution`` owns the single native clock backend, the coordinated edge
driver and the rising-edge sampling monitor.  All time advancement goes through
that Execution (``ClockCycles``/``DriveStable``), so tests never call
``dut.Step`` or drive physical pins.

The public API separates the four phases of a transaction:

* ``make_request`` / ``emit`` - validate and establish the request; nothing is
  accepted before the next rising edge;
* ``tick`` / ``step`` / ``offer`` / ``drive`` - cross exactly one rising edge,
  which is where the DUT accepts ``valid``/``bits``;
* ``observe`` - read the registered windows between edges without advancing;
* ``finish`` - settle the completion obligation: every captured edge was
  compared and no reset-release edge is still outstanding.

Per accepted rising edge the monitor captures one immutable snapshot of the two
input channels plus both registered windows.  The same snapshot feeds the
independent checker and the functional coverage sampler, so check and coverage
never race on a second observation path.  A high ``reset`` is observed at the
drive-stable phase before any rising edge, so the asynchronous clear is checked
without attributing it to a clock edge.
"""

from __future__ import annotations

import asyncio
import contextvars

from toffee import (
    Execution,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    XCommClockBackend,
)

from suites.backend.vec_region.testbenches.wb_fu_busy_table.checker import WindowChecker
from suites.backend.vec_region.testbenches.wb_fu_busy_table.coverage import CoverageSampler
from .bundle import WbFuBusyTableBundle
from .driver import WbFuBusyTableDriver
from .transactions import (
    CHANNELS,
    EdgeRequest,
    EdgeResponse,
    check_channel,
)

MASK = (1 << 12) - 1


class WbFuBusyTableEnv:
    """Own the real DUT interaction, independent check and coverage sampling."""

    def __init__(self, dut, *, sample_coverage=True):
        self.dut = dut
        self.bundle = WbFuBusyTableBundle.bind_dut(dut)
        self.checker = WindowChecker()
        self.sample_coverage = bool(sample_coverage)
        self.coverage = CoverageSampler() if self.sample_coverage else None
        self.driver = WbFuBusyTableDriver(dut.clock, self.bundle)
        self.monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=self._capture,
            delivery="latest",
            capacity=8,
        )
        self.execution = None
        self._context = None
        self._last_snapshot = None
        self._captured_edges = 0
        self._release_pending = False
        self._pending_request = None
        self.reset_assert_prior = None
        self.reset_assert_sample = None
        self._reset_coverage_history()

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self):
        backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(
            backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        await self.execution.__aenter__()
        self._context = contextvars.copy_context()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        await self.execution.__aexit__(exc_type, exc, traceback)

    async def _run(self, coro):
        task = asyncio.create_task(coro, context=self._context)
        return await task

    # -- observation -------------------------------------------------------
    def _read_inputs_outputs(self):
        bundle = self.bundle
        return {
            "reset": int(bundle.reset.value),
            "ch3_valid": int(bundle.in_fromIssueQueue_3_valid.value),
            "ch3_bits": int(bundle.in_fromIssueQueue_3_bits.value),
            "ch4_valid": int(bundle.in_fromIssueQueue_4_valid.value),
            "ch4_bits": int(bundle.in_fromIssueQueue_4_bits.value),
            "busy3": int(bundle.out_fuBusyTable_3.value),
            "busy4": int(bundle.out_fuBusyTable_4.value),
        }

    def _capture(self, event):
        snapshot = self._read_inputs_outputs()
        self._captured_edges += 1
        self._last_snapshot = snapshot
        return snapshot

    def observe(self):
        """Read the current registered windows between edges (no pin drive/advance)."""
        return self._read_inputs_outputs()

    def peek(self):
        """Backward-compatible alias for :meth:`observe`."""
        return self.observe()

    # -- edge bookkeeping --------------------------------------------------
    def _after_edge(self, snapshot):
        reset = bool(int(snapshot["reset"]))
        self.checker.check_edge(snapshot)
        if reset:
            self._sample_reset_coverage("held", snapshot)
        else:
            self._sample_edge_coverage(snapshot)
            if self._release_pending:
                self._sample_reset_coverage("release", snapshot)
                self._release_pending = False

    def _reset_coverage_history(self):
        self._prev_window = {channel: 0 for channel in CHANNELS}
        self._prev_edge_set = {channel: None for channel in CHANNELS}
        self._visible3 = 0
        self._anchor3 = None

    # -- transaction API ---------------------------------------------------
    def make_request(self, ch3, ch4) -> EdgeRequest:
        """Build and validate a full edge request; both channels are required."""
        return EdgeRequest(ch3=ch3, ch4=ch4)

    def _emit_only(self, request):
        request = EdgeRequest.coerce(request)
        self.driver.emit(request)
        self._pending_request = request
        return request

    async def emit(self, request):
        """Establish a validated request on the pins without crossing an edge."""
        async def _impl():
            return self._emit_only(request)

        return await self._run(_impl())

    async def _accept_pending(self):
        if self._pending_request is None:
            raise AssertionError(
                "no emitted request to accept; call emit(request) before accept()"
            )
        request = self._pending_request
        # Sample the registered output with the request already established but
        # before the accepting edge, so no combinational feed-through can hide.
        pre = self.observe()
        await self.driver.tick()
        snapshot = self._last_snapshot
        if snapshot is None:
            raise AssertionError("monitor produced no rising-edge snapshot")
        self._pending_request = None
        self._after_edge(snapshot)
        return EdgeResponse(
            snapshot,
            request=request,
            edge=self._captured_edges,
            pre=pre,
        )

    async def accept(self):
        """Cross one rising edge for the request established by :meth:`emit`."""
        return await self._run(self._accept_pending())

    async def _emit_and_accept(self, request):
        self._emit_only(request)
        return await self._accept_pending()

    async def drive(self, request):
        """Emit one validated request and cross exactly one accepted edge."""
        return await self._run(self._emit_and_accept(request))

    async def tick(self):
        """Cross one idle rising edge (both channels ``valid=0``)."""
        return await self.drive(EdgeRequest.idle())

    async def step(self, ch3, ch4):
        """Drive both channel levels and cross one accepted edge."""
        return await self.drive(self.make_request(ch3=ch3, ch4=ch4))

    async def offer(self, channel, bits, *, valid=1):
        """Drive one channel's request while the other channel stays idle."""
        channel = check_channel(channel)
        if channel == 3:
            request = self.make_request(ch3=(valid, bits), ch4=(0, 0))
        else:
            request = self.make_request(ch3=(0, 0), ch4=(valid, bits))
        return await self.drive(request)

    async def idle(self, cycles=1):
        snapshot = None
        for _ in range(int(cycles)):
            snapshot = await self.tick()
        return snapshot

    async def reset(self, *, hold_bits=4):
        async def _impl():
            # Align to a checked rising-stable boundary.  Every earlier edge was
            # already compared, so this idle edge is a real accepted edge rather
            # than an out-of-band clock push.
            await self._emit_and_accept(EdgeRequest.idle())
            prior = self._read_inputs_outputs()
            self.driver.set_reset(1)
            # Falling stable is later in the same cycle: no rising edge is
            # crossed, so a cleared window here is the asynchronous reset and
            # not a clocked update.
            await FallingEdge(self.dut.clock)
            snapshot = self._read_inputs_outputs()
            # Expose the between-edge observation so a scenario can assert the
            # asynchronous clear directly, not only through the checker.
            self.reset_assert_prior = prior
            self.reset_assert_sample = snapshot
            self.checker.check_reset_assert(snapshot)
            self._reset_coverage_history()
            self._sample_reset_coverage(
                "assert",
                snapshot,
                prior_window={3: prior["busy3"], 4: prior["busy4"]},
            )
            # Hold reset high across one rising edge with valid=1; the reset
            # must dominate the set.
            await self._emit_and_accept(
                self.make_request(ch3=(1, hold_bits), ch4=(1, hold_bits))
            )
            self.driver.set_reset(0)
            self._release_pending = True
            return self._last_snapshot

        return await self._run(_impl())

    async def finish(self):
        """Settle the completion obligation; return the checked-edge ledger."""
        async def _impl():
            result = self.checker.finish()
            outstanding = self._captured_edges - self.checker.checked_edges
            result["captured_edges"] = self._captured_edges
            result["outstanding_edges"] = outstanding
            result["release_pending"] = self._release_pending
            if outstanding != 0:
                raise AssertionError(
                    "edge conservation violated: "
                    f"captured={self._captured_edges} "
                    f"checked={self.checker.checked_edges}"
                )
            if self._release_pending:
                raise AssertionError(
                    "reset release outstanding: no non-reset rising edge observed "
                    "after reset deassertion"
                )
            return result

        return await self._run(_impl())

    # -- functional coverage fields ---------------------------------------
    def _sample_edge_coverage(self, snapshot):
        if self.coverage is None:
            return
        b3 = int(snapshot["busy3"])
        b4 = int(snapshot["busy4"])
        v3 = int(snapshot["ch3_valid"])
        v4 = int(snapshot["ch4_valid"])
        k3 = int(snapshot["ch3_bits"])
        k4 = int(snapshot["ch4_bits"])
        pop3 = bin(b3).count("1")

        if b3 == 0:
            visible = 0
            self._anchor3 = None
        elif v3 and k3 < 12 and b3 == (1 << k3):
            # A fresh in-range set lands as the only visible lane: new anchor.
            visible = 1
            self._anchor3 = k3
        elif self._anchor3 is not None and self._visible3 < self._anchor3 + 1:
            # The anchor set bit is still inside the window; keep counting its
            # age even when a second accepted set adds another visible lane.
            visible = self._visible3 + 1
        else:
            visible = 0
            self._anchor3 = None
        self._visible3 = visible

        if v3 and v4:
            channel_case = 3 if k3 == k4 else 2
        elif v3 or v4:
            channel_case = 1
        else:
            channel_case = 0

        if v3:
            set_index = k3
            set_response = 1 if k3 < 12 else 2
        elif v4:
            set_index = k4
            set_response = 1 if k4 < 12 else 2
        else:
            set_index = 0
            set_response = 0

        repeat_case = 0
        for channel, valid, index in ((3, v3, k3), (4, v4, k4)):
            if not valid:
                continue
            if self._prev_edge_set[channel] == index and index < 12:
                repeat_case = max(repeat_case, 1)
            else:
                mask = (1 << index) & MASK if index < 12 else 0
                if mask & (self._prev_window[channel] >> 1):
                    repeat_case = max(repeat_case, 2)
            self._prev_edge_set[channel] = index

        if b3 == 0:
            boundary_class = 0
        elif b3 == 0x001:
            boundary_class = 1
        elif b3 == 0x800:
            boundary_class = 2
        elif b3 == 0xFFF:
            boundary_class = 3
        else:
            boundary_class = -1

        shifted_bit_lane = b3 & (-b3) if b3 else 0
        self.coverage.sample_edge(
            {
                "visible_cycles": visible,
                "set_bits_after_edge": pop3,
                "shifted_bit_lane": shifted_bit_lane,
                "set_index": set_index,
                "set_response": set_response,
                "repeat_case": repeat_case,
                "ch3_valid": v3,
                "ch4_valid": v4,
                "channel_case": channel_case,
                "ch3_window_pattern": b3,
                "ch4_window_pattern": b4,
                "boundary_class": boundary_class,
            }
        )
        for channel in CHANNELS:
            if not (v3 if channel == 3 else v4):
                self._prev_edge_set[channel] = None
        self._prev_window = {3: b3, 4: b4}

    def _sample_reset_coverage(self, phase, snapshot, *, prior_window=None):
        if self.coverage is None:
            return
        if phase == "assert":
            nonzero = bool(prior_window) and any(prior_window.values())
            reset_phase = 1 if nonzero else 2
        elif phase == "held":
            reset_phase = 3
        elif phase == "release":
            reset_phase = 4
        else:
            raise ValueError(f"unknown reset phase {phase!r}")
        self.coverage.sample_reset(
            {
                "reset_phase": reset_phase,
                "reset_window_value": int(snapshot["busy3"]),
            }
        )
