"""Transaction environment for the real IssueQueueFaluFmulFdiv_1 DUT.

The environment owns the whole interaction chain for one test:

* one ``XCommClockBackend`` over the real ``dut.GetXClock()`` and one
  ``Execution`` are the only clock advancer and the only coverage sampler;
* ``env.bundle`` binds every exported port to a channel with verified direction,
  width and unique ownership;
* ``InputDriver`` is the only component that writes input pins (immediate-write,
  whole-payload bundles) and never advances the clock;
* ``OutputMonitor`` takes one same-edge snapshot of deq/status/busy per cycle;
* ``DeqChecker`` compares payloads against caller-supplied independent
  expectations and refuses to finish with outstanding obligations.

Tests describe transactions only and call the public ``offer_*``/``pulse_*``/
``receive``/``finish`` methods; they never touch raw pins.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import ClockCycles, Execution, XCommClockBackend

import suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.coverage as cov_model
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.checker import DeqChecker
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env import bundle as bundle_mod
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env.driver import InputDriver
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env.monitor import OutputMonitor, OutputSnapshot
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.transactions import EnqRequest, FlushRequest, Response, Wakeup

_SEQUENCE = 0


class EnvError(AssertionError):
    """Environment contract violation (not a DUT functional failure)."""


class EnvTimeout(EnvError):
    """No deq transaction arrived within the configured cycle budget."""


@dataclass(frozen=True)
class EnqOutcome:
    """Result of offering one enqueue request at an edge.

    The three events are deliberately distinct:

    * ``offered`` - the driver presented ``valid`` and the payload; a returned
      driver call is not itself an acceptance.
    * ``accepted`` - the no-ready input-history gate held at the sampled edge:
      ``valid & ~reset & ~flush.valid``.  It describes the request presented on
      that edge; a retained keep-next entry is a separate history handled by the
      reference model.
    * ``issued``/``completed`` - observed later through ``receive`` (deq) and a
      matched ``pulse_response``; neither is implied by ``accepted``.
    """

    channel: str
    request: EnqRequest
    offer_cycle: int
    accepted: bool
    suppressed_by_flush: bool
    in_reset: bool
    offered: bool = True


class IssueQueueEnv:
    """One test's transaction environment over the real native DUT."""

    def __init__(self, dut: Any, *, timeout_cycles: int = 200) -> None:
        global _SEQUENCE
        _SEQUENCE += 1
        # One stable coverage instance across the whole run so per-test samples
        # accumulate into the same group instead of fragmenting into env1/env2/...
        self.suffix = "run"
        self.dut = dut
        self.timeout_cycles = timeout_cycles
        self.bundles = bundle_mod.build_bundles(dut)
        self.driver = InputDriver(dut, self.bundles)
        self.monitor = OutputMonitor(self.bundles)
        self.checker = DeqChecker()
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None
        self.cover_groups: dict[str, Any] = {}
        self.cycle = 0
        self.reset_active = False
        self._staged: dict[str, Mapping[str, int]] = {}
        self._entered = False

    async def __aenter__(self) -> "IssueQueueEnv":
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.cover_groups = cov_model.instantiate_signal_groups(
            self.dut, self.backend.clock, suffix=self.suffix, capture=True
        )
        # cov_bypass is monitor-sampled (not bound to the rising edge) because
        # its issue-edge deq fields are only visible before the aged bit latches.
        self.bypass_group = cov_model.make_bypass_group(suffix=self.suffix)
        self.execution = Execution(
            self.backend, coverage=list(self.cover_groups.values())
        )
        await self.execution.__aenter__()
        self._entered = True
        self.driver.idle_all()
        await self.reset()
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        try:
            if self.execution is not None:
                await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            if self.backend is not None:
                self.backend.close()
            self._entered = False

    def _require_entered(self) -> None:
        if not self._entered:
            raise EnvError("environment is not entered; use 'async with IssueQueueEnv(dut)'")

    def _flush_cancels_deq(self, snapshot: OutputSnapshot) -> bool:
        """Return True when the staged same-edge flush cancels this deq entry.

        Uses the documented robIdx cancel expression (P-FLUSH).  A cancelled
        entry is not a surviving issue even if its combinational deq.valid was
        high in the cycle before the flush edge.
        """
        staged = self._staged.get("flush")
        if not staged or not int(staged.get("valid", 0)):
            return False
        level = int(staged.get("bits.level", 0))
        f_flag = int(staged.get("bits.robIdx.flag", 0))
        f_value = int(staged.get("bits.robIdx.value", 0))
        f_former = int(staged.get("bits.robIdx.isFormer", 0))
        rob = snapshot.deq.get("bits", {}).get("robIdx", {})
        flag = int(rob.get("flag", 0))
        value = int(rob.get("value", 0))
        former = int(rob.get("isFormer", 0))
        flag_eq = flag == f_flag
        value_eq = value == f_value
        former_eq = former == f_former
        term_level = bool(level) and flag_eq and value_eq and former_eq
        term_younger = bool(flag ^ f_flag) ^ (value > f_value)
        term_former = flag_eq and value_eq and (not former) and bool(f_former)
        return bool(term_level or term_younger or term_former)

    def _sample_bypass(self, snapshot: OutputSnapshot) -> None:
        """Feed the real issue-edge bypass fields to the cov_bypass group.

        The bound rising-edge group alone does not observe the issue-edge values
        because the registered ``issued`` bit deasserts the deq mux right after
        the edge.  This monitor-sampled path records the same combinational deq
        snapshot that the scenario has already compared against an independent
        expectation, so the bins reflect real issued transactions.
        """
        group = getattr(self, "bypass_group", None)
        if group is None:
            return
        bits = snapshot.deq.get("bits", {})
        cov_model.sample_bypass(group, bits)

    async def step(self, cycles: int = 1) -> OutputSnapshot:
        """Advance the single owned clock and take one snapshot per edge."""
        self._require_entered()
        if cycles < 0:
            raise EnvError("step cycles must be non-negative")
        snapshot = self.monitor.latest
        for _ in range(cycles):
            # The deq port has no ready: a micro-op is issued at the posedge
            # where ``out_deq_0_valid`` is high just *before* the edge.  Sample
            # that combinational deq pre-edge so same-cycle wakeup-driven issues
            # (which deassert ``valid`` right after the issuing edge via the
            # registered ``issued`` bit) are still observed.  ``refresh_comb``
            # re-evaluates the combinational logic against the just-driven pins
            # without advancing the clock, so the sample sees the current round.
            self.backend.refresh_comb()
            captured = self.monitor.sample_deq(self.cycle + 1)
            cancelled = captured.deq_valid and self._flush_cancels_deq(captured)
            if cancelled:
                # A same-edge flush cancels this entry, so the combinational deq
                # pulse is not a committed issue (flush wins over issue).  Drop it
                # so the scenario observes only issues that actually survive.
                self.monitor.deq_events.pop()
            if captured.deq_valid and not cancelled:
                self._sample_bypass(captured)
            await ClockCycles(self.backend.clock, 1)
            self.cycle += 1
            snapshot = self.monitor.sample(self.cycle)
        if snapshot is None:
            snapshot = self.monitor.sample(self.cycle)
        return snapshot

    async def reset(self) -> OutputSnapshot:
        """Pulse the asynchronous high-active reset through real edges."""
        await self.assert_reset(cycles=1)
        return await self.release_reset(cycles=1)

    async def assert_reset(self, *, cycles: int = 1) -> OutputSnapshot:
        """Hold the harness reset high for ``cycles`` edges (async, active high)."""
        self._require_entered()
        if cycles < 1:
            raise EnvError("reset assert cycles must be at least one edge")
        self.dut.reset.AsImmWrite()
        self.reset_active = True
        self.dut.reset.value = 1
        return await self.step(cycles)

    async def release_reset(self, *, cycles: int = 1) -> OutputSnapshot:
        """Release the harness reset before the first sampled edge."""
        self._require_entered()
        if cycles < 1:
            raise EnvError("reset release cycles must be at least one edge")
        self.dut.reset.value = 0
        self.reset_active = False
        return await self.step(cycles)

    def _stage(self, channel: str, fields: Mapping[str, int]) -> None:
        """Drive one channel for the next ``commit`` edge without advancing."""
        self._require_entered()
        if channel in self._staged:
            raise EnvError(
                f"channel '{channel}' is already staged for this edge; "
                "use commit() to advance before staging it again"
            )
        self.driver.drive(channel, fields)
        self._staged[channel] = dict(fields)

    def stage_enq(self, channel: str, request: EnqRequest) -> EnqOutcome:
        """Stage one enqueue request; acceptance is decided by ``commit``."""
        if channel not in ("enq_0", "enq_1"):
            raise EnvError(f"unknown enqueue channel '{channel}'")
        request.validate()
        fields = request.fields()
        fields["valid"] = 1
        self._stage(channel, fields)
        suppressed = "flush" in self._staged and bool(
            self._staged["flush"].get("valid")
        )
        return EnqOutcome(
            channel=channel,
            request=request,
            offer_cycle=self.cycle + 1,
            accepted=(not self.reset_active) and (not suppressed),
            suppressed_by_flush=suppressed,
            in_reset=self.reset_active,
        )

    def stage_flush(self, request: FlushRequest) -> None:
        request.validate()
        fields = request.fields()
        fields["valid"] = 1
        self._stage("flush", fields)

    def stage_response(self, channel: str, response: Response) -> None:
        if channel not in ("resps_is0", "resps_is1", "resps_ex0", "resps_ex1"):
            raise EnvError(f"unknown response channel '{channel}'")
        response.validate()
        self._stage(channel, response.fields())

    def stage_wakeup(self, kind: str, lane: int, wakeup: Wakeup) -> None:
        names = {"m2": "wakeup_m2", "m2d1": "wakeup_m2d1", "m4": "wakeup_m4"}
        if kind not in names:
            raise EnvError(f"unknown wakeup kind '{kind}'")
        if not 0 <= lane < 7:
            raise EnvError("wakeup lane must be in [0, 6]")
        wakeup.validate()
        channel = names[kind]
        fields = {f"lane_{lane}.{key}": value for key, value in wakeup.fields().items()}
        fields[f"lane_{lane}.wen"] = 1
        self._stage(channel, fields)

    def stage_ld_cancel(self, src: int) -> None:
        if not 0 <= src < 3:
            raise EnvError("ldCancel source must be in [0, 2]")
        self._stage("ld_cancel", {f"src{src}": 1})

    async def commit(self, *, hold: int = 1) -> OutputSnapshot:
        """Advance ``hold`` sampled edges with all staged channels asserted.

        Tests drive transactions through ``stage_*``/``offer_*``; this is the
        only place the environment advances the clock for a staged edge.  All
        staged pins return to idle after the last sampled edge.
        """
        self._require_entered()
        if hold < 1:
            raise EnvError("commit hold must be at least one edge")
        snapshot = await self.step(hold)
        for channel in list(self._staged):
            self.driver.idle(channel)
        self._staged.clear()
        return snapshot

    async def offer_enq(
        self,
        channel: str,
        request: EnqRequest,
        *,
        hold: int = 1,
        flush: FlushRequest | None = None,
    ) -> EnqOutcome:
        """Present one enqueue request and report offered vs accepted at the edge.

        ``flush`` optionally stages a same-edge redirect so the enqueue can be
        suppressed exactly as a real dispatch/redirect collision would.
        ``accepted`` reports the input-history gate on this edge, not a driver
        return value.
        """
        if flush is not None:
            self.stage_flush(flush)
        outcome = self.stage_enq(channel, request)
        await self.commit(hold=hold)
        return EnqOutcome(
            channel=outcome.channel,
            request=outcome.request,
            offer_cycle=self.cycle,
            accepted=outcome.accepted,
            suppressed_by_flush=outcome.suppressed_by_flush,
            in_reset=outcome.in_reset,
        )

    async def offer_enq_pair(
        self,
        request_0: EnqRequest,
        request_1: EnqRequest,
        *,
        hold: int = 1,
        flush: FlushRequest | None = None,
    ) -> tuple[EnqOutcome, EnqOutcome]:
        """Present both enqueue ports on the same edge (two independent entries)."""
        if flush is not None:
            self.stage_flush(flush)
        first = self.stage_enq("enq_0", request_0)
        second = self.stage_enq("enq_1", request_1)
        await self.commit(hold=hold)
        cycle = self.cycle
        return (
            EnqOutcome(
                first.channel,
                first.request,
                cycle,
                first.accepted,
                first.suppressed_by_flush,
                first.in_reset,
            ),
            EnqOutcome(
                second.channel,
                second.request,
                cycle,
                second.accepted,
                second.suppressed_by_flush,
                second.in_reset,
            ),
        )

    async def offer_flush(self, request: FlushRequest, *, hold: int = 1) -> OutputSnapshot:
        self.stage_flush(request)
        return await self.commit(hold=hold)

    async def pulse_response(self, channel: str, response: Response) -> OutputSnapshot:
        self.stage_response(channel, response)
        return await self.commit()

    async def pulse_wakeup(self, kind: str, lane: int, wakeup: Wakeup) -> OutputSnapshot:
        self.stage_wakeup(kind, lane, wakeup)
        return await self.commit()

    async def pulse_ld_cancel(self, src: int) -> OutputSnapshot:
        self.stage_ld_cancel(src)
        return await self.commit()

    def set_busy_read(self, value: int, *, normal_block: int = 0, nonfixed_block: int = 0) -> None:
        self.driver.drive(
            "busy_read",
            {
                "fpWbFuBusyTableRead_0": value,
                "fpCtrlBlockRead_0.normalFuBlock": normal_block,
                "fpCtrlBlockRead_0.nonFixedLatFuBlock": nonfixed_block,
            },
        )

    async def receive(self, *, timeout_cycles: int | None = None) -> OutputSnapshot:
        """Return the first not-yet-consumed deq transaction in order."""
        self._require_entered()
        budget = self.timeout_cycles if timeout_cycles is None else timeout_cycles
        for _ in range(budget + 1):
            snapshot = self.monitor.pop_deq()
            if snapshot is not None:
                return snapshot
            if _ == budget:
                break
            await self.step(1)
        raise EnvTimeout(
            f"no deq transaction within {budget} cycles at cycle {self.cycle}"
        )

    def current(self) -> OutputSnapshot:
        self._require_entered()
        if self.monitor.latest is None:
            raise EnvError("no output snapshot has been sampled yet")
        return self.monitor.latest

    async def finish(
        self, *, timeout_cycles: int = 0, observe_cycles: int = 0
    ) -> None:
        """Settle the run without inventing responses or resetting the DUT."""
        if self._staged:
            raise EnvError(
                "staged drives were never committed: " + ", ".join(sorted(self._staged))
            )
        if observe_cycles:
            await self.step(observe_cycles)
        if timeout_cycles:
            await self.step(timeout_cycles)
        if self.monitor.pending_deq:
            raise EnvError(
                f"{self.monitor.pending_deq} observed deq transactions were not consumed"
            )
        self.checker.finish()

    async def check_next(
        self,
        expected: Mapping[str, Any],
        *,
        label: str = "",
        timeout_cycles: int | None = None,
    ) -> OutputSnapshot:
        """Receive the next deq transaction and compare it to an expectation."""
        self.checker.expect(expected, label=label)
        snapshot = await self.receive(timeout_cycles=timeout_cycles)
        self.checker.check(snapshot.deq)
        return snapshot
