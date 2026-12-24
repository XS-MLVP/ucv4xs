"""Transaction environment for IssuePipeVialuVidivVfmacVfdiv.

One ``Execution`` owns the only clock backend, the single input-cycle driver,
the single output sampling monitor and the functional coverage groups. The
driver is the only component that advances time (one clock per submitted input
snapshot); the monitor captures every rising-edge output snapshot losslessly.
Tests describe cycle inputs and read immutable output snapshots; they never
touch raw pins or step the DUT themselves.

Reset is driven through the same single driver, so there is no second clock
mover and no out-of-band pin write. ``finish`` only reports the checker result;
it never resets, injects responses or advances cycles to clear obligations.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Dict, Mapping, Optional, Sequence

from toffee import Bundle, Execution, Field, XCommClockBackend

import suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.coverage as coverage_mod
from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.checker import PipelineChecker
from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.env import bundle as bundle_mod
from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.env.driver import InputCycleDriver
from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.env.monitor import build_output_monitor
from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import (
    FlushRequest,
    OutputSnapshot,
    TransactionResult,
    Uop,
)


class Env:
    """Own the real DUT, its bundles, the single driver and monitor."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.bundles = bundle_mod.build_bundles(dut)
        specs = self.bundles.specs
        self.input_names = [
            name for name, spec in specs.items()
            if spec.direction == "input" and name != "clock"
        ]
        self.output_names = [
            name for name, spec in specs.items() if spec.direction == "output"
        ]
        self.input_fields = frozenset(self.input_names)
        self.output_fields = frozenset(self.output_names)
        self.idle: Dict[str, int] = {name: 0 for name in self.input_names}

        # Register the real clock pin with the XClock before any trigger binds.
        dut.InitClock("clock")

        self.driver_bundle = Bundle.bind(
            dut,
            {
                name: Field(getattr(dut, name), specs[name].width)
                for name in self.input_names
            },
            path="dut.inputs",
        )
        self.monitor_bundle = Bundle.bind(
            dut,
            {
                name: Field(getattr(dut, name), specs[name].width)
                for name in self.output_names
            },
            path="dut.outputs",
        )
        self.driver = InputCycleDriver(
            dut.clock,
            self.driver_bundle,
            idle=dict(self.idle),
            name="dut.input_cycle",
        )
        self.monitor = build_output_monitor(
            dut.clock, self.monitor_bundle, name="dut.output_monitor")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.checker = PipelineChecker()
        self._execution: Optional[Execution] = None
        self._cycles = 0
        self.dropped_startup_samples = 0

    @asynccontextmanager
    async def execution(self):
        """Enter the single Execution, reset the DUT, then expose the env."""
        groups = coverage_mod.build_coverage_groups(
            self.dut, clock=self.backend.clock)
        async with Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=groups,
        ) as execution:
            self._execution = execution
            try:
                await self.reset()
                yield self
            finally:
                self._execution = None

    async def __aenter__(self) -> "Env":
        """Fixture lifecycle entry: own the Execution and reset the DUT."""
        self._lifecycle = self.execution()
        await self._lifecycle.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        """Fixture lifecycle exit: close the single Execution, never reset."""
        return await self._lifecycle.__aexit__(exc_type, exc, traceback)

    def _payload(self, overrides: Optional[Mapping[str, int]] = None) -> Dict[str, int]:
        payload = dict(self.idle)
        if overrides:
            unknown = set(overrides) - self.input_fields
            if unknown:
                raise KeyError(
                    "input snapshot contains ports outside the driver bundle: "
                    + ", ".join(sorted(unknown))
                )
            payload.update({name: int(value) for name, value in overrides.items()})
        return payload

    async def _receive_for_tick(self, tick: int):
        """Consume the monitor transfer captured at exactly the driven edge.

        Execution startup may produce idle edges before the environment reset;
        those samples are discarded (and counted) rather than being reported as
        the response to a later driven edge. A transfer newer than the requested
        edge means the edge was missed and is an environment error.
        """
        while True:
            transfer = await self.monitor.recv()
            observed = getattr(transfer.event, "tick", None)
            if observed == tick:
                return transfer
            if observed is not None and observed > tick:
                raise RuntimeError(
                    f"monitor transfer tick {observed} is newer than the driven "
                    f"edge {tick}; the environment lost an edge")
            self.dropped_startup_samples += 1

    async def _send(self, payload: Mapping[str, int]) -> OutputSnapshot:
        event = await self.driver.send(dict(payload))
        transfer = await self._receive_for_tick(getattr(event, "tick", None))
        snapshot = OutputSnapshot.from_bundle_value(
            transfer.value, cycle=self._cycles)
        self._cycles += 1
        self.checker.observe(dict(payload), snapshot)
        return snapshot

    async def reset(self) -> OutputSnapshot:
        """Drive a one-cycle reset pulse and one idle cycle."""
        await self._send({**self.idle, "reset": 1})
        return await self._send(dict(self.idle))

    async def cycle(self, overrides: Optional[Mapping[str, int]] = None) -> OutputSnapshot:
        """Drive one input snapshot for exactly one clock and sample outputs."""
        return await self._send(self._payload(overrides))

    async def issue(self, uop: Uop, **status: int) -> TransactionResult:
        """Present one legal uop for exactly one clock and report the result.

        ``status`` names are the semantic same-cycle inputs of :meth:`present`
        (``rd_fail``, ``wt_fail``, ``ld_cancel``, ``fp_rd_fail``,
        ``vp_rd_data``, ``vl_rd_data``, ``fp_rd_data``, ``flush``). Raw DUT
        pins are never accepted here; a uop payload must go through ``Uop``.
        The result separates emission, acceptance and response and does not
        imply completion.
        """
        return await self.present(uop, **status)

    async def present(
        self,
        uop: Optional[Uop] = None,
        *,
        rd_fail: int = 0,
        wt_fail: int = 0,
        ld_cancel: int = 0,
        fp_rd_fail: int = 0,
        vp_rd_data: Optional[Sequence[int]] = None,
        vl_rd_data: int = 0,
        fp_rd_data: int = 0,
        flush: Optional[FlushRequest] = None,
        allow_out_of_domain: bool = False,
    ) -> TransactionResult:
        """Drive one semantic cycle: emission, status/read data and optional flush.

        The uop is validated against the legal source domain unless
        ``allow_out_of_domain`` marks an explicitly out-of-domain probe (never
        used as a functional counterexample). ``vp_rd_data`` must supply exactly
        the three vp source read values when used. Acceptance is derived from the
        independent input history at this edge; ``flush`` and reset take
        precedence over acceptance.
        """
        overrides: Dict[str, int] = {}
        if uop is not None:
            if not allow_out_of_domain:
                uop.require_legal_domain()
            overrides.update(uop.payload())
        elif allow_out_of_domain:
            raise ValueError("allow_out_of_domain requires an explicit Uop")

        overrides["in_is0RdFail"] = int(rd_fail)
        overrides["in_is0WtFail"] = int(wt_fail)
        overrides["in_is0LdCancel"] = int(ld_cancel)
        overrides["in_is2FpRdFailNext_0"] = int(fp_rd_fail)
        if vp_rd_data is not None:
            values = tuple(int(value) for value in vp_rd_data)
            if len(values) != 3:
                raise ValueError(
                    "vp_rd_data must supply the three vp source read values")
            for index, value in enumerate(values):
                overrides[f"in_is2VpRdDataNext_{index}_data"] = value
        overrides["in_is2VlRdDataNext_0_data"] = int(vl_rd_data)
        overrides["in_ex0FpRdDataNext_0_data"] = int(fp_rd_data)
        if flush is not None:
            overrides.update(flush.payload())

        cycle = self._cycles
        stale_before = self.checker.stale
        snapshot = await self.cycle(overrides)
        identity = uop.identity if uop is not None else (0, 0, 0)
        observable = not stale_before and flush is None
        accepted: Optional[bool]
        if not observable:
            accepted = None
        else:
            accepted = bool(
                uop is not None and self.checker.accepted.get(identity) == cycle)
        return TransactionResult(
            cycle=cycle,
            identity=identity,
            accepted=accepted,
            snapshot=snapshot,
            emitted_uop=uop,
            flush_emitted=flush is not None,
            observable=observable,
        )

    async def flush(self, request: FlushRequest) -> TransactionResult:
        """Present one flush request and report the same-edge snapshot."""
        cycle = self._cycles
        snapshot = await self.cycle(request.payload())
        return TransactionResult(
            cycle=cycle,
            identity=request.identity,
            accepted=None,
            snapshot=snapshot,
            flush_emitted=True,
            observable=False,
        )

    async def idle_cycle(self) -> OutputSnapshot:
        """Drive a fully idle input cycle."""
        return await self._send(dict(self.idle))

    def acceptance(self, identity: Sequence[int]) -> Optional[int]:
        """Return the acceptance cycle of an ROB identity, or ``None``."""
        return self.checker.accepted.get(tuple(int(value) for value in identity))

    def outstanding(self) -> list:
        """Accepted identities that have neither completed nor been cancelled."""
        return self.checker.outstanding()

    def writebacks(self) -> list:
        """Observed ROB writeback identities in cycle order."""
        return list(self.checker.writebacks)

    def finish(self, require_no_outstanding: bool = False) -> Dict[str, object]:
        """Report checker errors and the identity ledger; never clears them.

        ``finish`` is the end-of-test report only. It never resets the DUT,
        injects responses or advances cycles to settle obligations. With
        ``require_no_outstanding`` it additionally fails when an accepted
        identity has no observed completion or cancellation.
        """
        self.checker.assert_no_errors()
        if require_no_outstanding:
            self.checker.assert_no_outstanding()
        return self.checker.summary()
