"""Transaction environment for the native IssuePipeVialu DUT.

This is the root fixture body: it binds the 215 exported pins through
:mod:`env.bundle`, owns the one driver and the one sampling monitor, and runs a
single Toffee ``Execution`` over ``XCommClockBackend(dut)``.  Tests use
``reset / offer / receive / step / finish`` and never drive a physical pin.

A transaction snapshot taken by the monitor at a rising edge is the only
observation consumed by the checker and the ledger.  Expected results come from
the offered-request history in :mod:`checker`, never from the live snapshot.

``finish`` proves transaction conservation (offered / accepted / completed /
cancelled / outstanding) and refuses to invent a response to balance the books.
"""

from __future__ import annotations

from typing import Mapping, Optional

from toffee import Execution, XCommClockBackend

from suites.backend.vec_region.testbenches.pipe_vialu.checker import (
    CheckpointError,
    Ex0Sample,
    FlushBoundary,
    IndependentExpected,
    IssuePipeChecker,
    OfferResult,
    StimulusDomainError,
    TransactionLedger,
    Uop,
)

from .bundle import (
    Bundles,
    BundleContractError,
    DECLARED_INPUT_COUNT,
    DECLARED_OUTPUT_COUNT,
    DECLARED_TOTAL_COUNT,
    build_bundles,
)
from .driver import UopDriver
from .monitor import CycleSnapshot, aux_selfcheck_group, build_monitor

try:
    from suites.backend.vec_region.testbenches.pipe_vialu.coverage import GROUP_SPECS, bind_group
except Exception:  # pragma: no cover - coverage is optional for pure env selftests
    GROUP_SPECS = ()
    bind_group = None


def build_coverage_groups(dut, clock):
    """Bind the formal functional coverage groups to real DUT signals.

    The signal handles are the exact exported top-level pins keyed by the same
    name the coverage model declared, so no constant or synthetic value can be
    sampled in place of a real port.  Each group samples on the DUT rising edge
    with ``strategy="auto"`` (fallback is reported by the runner).
    """

    if not GROUP_SPECS or bind_group is None:
        return []
    names = {field for spec in GROUP_SPECS for field in spec.fields}
    signals = {name: dut[name] for name in names}
    return [bind_group(spec, clock, signals) for spec in GROUP_SPECS]


class IssuePipeVialuEnv:
    """Transaction-level environment for one native DUT instance."""

    def __init__(self, dut):
        self.dut = dut
        self.bundles: Bundles = build_bundles(dut)
        self.clock = self.bundles.clock
        self.driver = UopDriver(self.bundles.inputs, self.clock)
        self.monitor = build_monitor(self.clock, self.bundles.outputs)
        self.expected = IndependentExpected()
        self.checker = IssuePipeChecker()
        self.ledger = TransactionLedger()
        self._execution: Optional[Execution] = None
        self._last: Optional[CycleSnapshot] = None
        self._cycle = 0

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self) -> "IssuePipeVialuEnv":
        backend = XCommClockBackend(self.dut)
        self._execution = Execution(
            backend,
            monitors=[self.monitor],
            coverage=build_coverage_groups(self.dut, backend.clock),
        )
        await self._execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        try:
            self.driver.close()
        finally:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, traceback)
                self._execution = None

    # -- snapshot plumbing -------------------------------------------------
    async def _recv(self) -> CycleSnapshot:
        transfer = await self.monitor.recv()
        snapshot = transfer.value
        self._last = snapshot
        self._cycle += 1
        return snapshot

    def _observe(self, snapshot: CycleSnapshot) -> None:
        """Consume the single snapshot for ledger + checker (and coverage)."""

        if snapshot.ex0_valid:
            sample = Ex0Sample.from_snapshot(snapshot)
            identity = sample.identity()
            status = self.ledger.record_completion(identity)
            if status != "ok":
                raise CheckpointError(
                    "C-INGRESS",
                    f"ex0 completion {status} for identity {identity}",
                    kind="identity",
                )
            uop = self.ledger.accepted_uops[identity]
            self.checker.check_ex0_identity(uop, sample, checkpoint="C-INGRESS")

    # -- transaction API ---------------------------------------------------
    async def reset(self, assert_cycles: int = 2, release_cycles: int = 1) -> CycleSnapshot:
        """Reset the DUT and prove the idle outputs after release."""

        edges = assert_cycles + release_cycles
        await self.driver.reset(assert_cycles=assert_cycles, release_cycles=release_cycles)
        snapshot = None
        for _ in range(edges):
            snapshot = await self._recv()
        assert snapshot is not None
        if not snapshot.is_idle():
            raise CheckpointError(
                "C-RESET",
                "reset release edge still shows an active output",
                kind="reset",
            )
        self._last = snapshot
        return snapshot

    async def offer(self, uop: Uop) -> OfferResult:
        """Present one legal request for a single acceptance edge.

        The request is domain-validated before it is driven, so an over-width
        field, an illegal encoding, an out-of-domain gp/fp/vp combination or a
        non-``Uop`` object raises :class:`StimulusDomainError` instead of being
        silently zero-filled or driven.  The returned :class:`OfferResult`
        separates *presented*, *accepted*, the observed *is0_fail* pulse and
        *cancelled* from a later response/completion; no response is fabricated
        here.
        """

        if not isinstance(uop, Uop):
            raise StimulusDomainError(
                f"offer expects a Uop request, got {type(uop).__name__}"
            )
        uop.validate_domain()
        flush_cancelled = self.expected.flush_cancels(uop)
        accepted = not flush_cancelled
        fail = self.expected.is0_fail(uop)
        cancelled = accepted and fail
        self.ledger.record_offer(
            uop, accepted=accepted, cancelled=cancelled, expected_accept=accepted
        )
        await self.driver.send(uop)
        snapshot = await self._recv()
        self._observe(snapshot)
        return OfferResult(
            identity=uop.identity(),
            presented=True,
            accepted=accepted,
            cancelled=cancelled,
            is0_fail=snapshot.is0_fail,
            snapshot=snapshot,
        )

    async def step(self, cycles: int = 1) -> CycleSnapshot:
        """Advance ``cycles`` rising edges with no new input."""

        snapshot = self._last
        for _ in range(cycles):
            await self.driver.idle()
            snapshot = await self._recv()
            self._observe(snapshot)
        assert snapshot is not None
        return snapshot

    async def set_levels(self, **pins: int) -> None:
        """Drive background level inputs (vpdata / vpwb / gpwb / fpwb / vxrm).

        These pins are not tied to a single uop; the one driver holds them until
        the test changes them, so a scenario can provide register-file read data
        and broadcast channels (``OPEN-ENV-01``/``OPEN-ENV-02``) without a test
        touching a physical pin directly.
        """

        unknown = [name for name in pins if name not in self.driver._state]
        if unknown:
            raise StimulusDomainError(f"unknown input pins {unknown}")
        self.driver.set_pins(**pins)

    async def flush_edge(self, boundary) -> CycleSnapshot:
        """Assert ``in_flush_*`` for one sampling edge, then release it."""

        self.driver.flush_once(boundary)
        snapshot = await self._recv()
        self._observe(snapshot)
        self.driver.set_pins(in_flush_valid=0)
        return snapshot

    async def fail_edge(
        self, *, rd_fail: int = 0, wt_fail: int = 0, ld_cancel: int = 0
    ) -> CycleSnapshot:
        """Hold the is0 failure inputs for one edge with no new request.

        The DUT evaluates ``is0Failed`` combinational against the *registered*
        is0 contents, so a fail pulse is produced on the cycle after the uop was
        presented while that uop sits in is0.  This helper provides that extra
        cycle without re-accepting the request.
        """

        self.driver.set_pins(
            in_is0Next_valid=0,
            in_is0RdFail=rd_fail,
            in_is0WtFail=wt_fail,
            in_is0LdCancel=ld_cancel,
        )
        snapshot = await self._recv()
        self._observe(snapshot)
        self.driver.set_pins(in_is0RdFail=0, in_is0WtFail=0, in_is0LdCancel=0)
        return snapshot

    async def reset_assert(self, cycles: int = 2) -> list:
        """Assert asynchronous reset and sample ``cycles`` edges while it holds.

        The caller is responsible for the ledger: every in-flight uop cleared by
        the reset must be recorded as cancelled (it can never complete).
        """

        self.driver.set_pins(reset=1)
        snapshots = []
        for _ in range(cycles):
            snapshot = await self._recv()
            self._observe(snapshot)
            snapshots.append(snapshot)
        self.driver.set_pins(reset=0)
        return snapshots

    async def reset_flush_edge(self, boundary) -> CycleSnapshot:
        """Assert ``control.reset`` and ``in_flush_valid`` on the same edge."""

        self.driver.set_pins(reset=1)
        self.driver.flush_once(boundary)
        snapshot = await self._recv()
        self._observe(snapshot)
        self.driver.set_pins(reset=0, in_flush_valid=0)
        return snapshot

    async def receive(self, timeout_cycles: int = 12) -> Optional[CycleSnapshot]:
        """Advance until ``out_ex0_valid`` is seen, then return that snapshot.

        Returns ``None`` on timeout; callers must treat that as "not observed",
        never as a pass.
        """

        for _ in range(timeout_cycles):
            await self.driver.idle()
            snapshot = await self._recv()
            self._observe(snapshot)
            if snapshot.ex0_valid:
                return snapshot
        return None

    async def finish(self, timeout_cycles: int = 0, observe_cycles: int = 4) -> Mapping[str, int]:
        """Drain the observation window and prove the ledger is conserved."""

        if timeout_cycles:
            if timeout_cycles < observe_cycles:
                raise ValueError("timeout_cycles must be >= observe_cycles")
        for _ in range(observe_cycles):
            await self.driver.idle()
            snapshot = await self._recv()
            self._observe(snapshot)
        self.checker.check_ledger(self.ledger, checkpoint="C-EXEC-WB")
        return self.ledger.summary()

    # -- observation helpers ----------------------------------------------
    def sample(self) -> Optional[CycleSnapshot]:
        return self._last

    def aux_selfcheck_group(self):
        """Return the ``capture=False`` auxiliary self-check group, if any."""

        return aux_selfcheck_group()

    def check_constant_zero(self) -> None:
        if self._last is None:
            raise CheckpointError("C-EXEC-WB", "no snapshot sampled yet", kind="setup")
        self.checker.check_constant_zero(self._last)

    @property
    def counts(self) -> Mapping[str, int]:
        return self.ledger.summary()


__all__ = [
    "IssuePipeVialuEnv",
    "Bundles",
    "BundleContractError",
    "DECLARED_INPUT_COUNT",
    "DECLARED_OUTPUT_COUNT",
    "DECLARED_TOTAL_COUNT",
    "CycleSnapshot",
    "Uop",
    "OfferResult",
    "FlushBoundary",
    "StimulusDomainError",
    "Ex0Sample",
    "CheckpointError",
    "IndependentExpected",
    "IssuePipeChecker",
    "TransactionLedger",
    "UopDriver",
    "build_coverage_groups",
]
