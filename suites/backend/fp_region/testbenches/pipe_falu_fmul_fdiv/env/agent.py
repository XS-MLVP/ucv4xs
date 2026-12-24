"""Transaction environment for ``IssuePipeFaluFmulFdiv``.

``IssuePipeEnv`` owns the single clock-advancing path (a Toffee
``Execution`` over ``XCommClockBackend(dut.GetXClock())``), the single-cycle
``issue0.req`` driver, the one immutable edge snapshot consumer, the functional
coverage recorder and the independent checker.  Tests only use the transaction
methods here; they never touch physical pins or call ``Step``.

Lifecycle: ``__aenter__`` creates the backend, driver and Execution, enters the
Execution and resets through it; ``__aexit__`` closes the Execution (which
closes its drivers) then the backend, leaving the native DUT for the fixture's
own ``Finish``.  Nothing here resets or fabricates responses during teardown.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from toffee import Execution, XCommClockBackend

from .bundle import DutPorts
from .checker import CheckerError, IssuePipeChecker
from .driver import Issue0Request, build_issue_driver
from .monitor import CoverageRecorder, flatten, load_coverage_module

_IDLE = Issue0Request(valid=0)


@dataclass
class Transaction:
    """One offered ``issue0.req`` uop plus its observed response history.

    The DUT has no ready/valid completion handshake, so the handle separates the
    three real stages of one transaction:

    * ``accepted`` - the contract acceptance at emit time (``valid`` and not a
      confirmed flush hit); this is *not* a response;
    * ``ex0_seen`` - the uop's own identity was observed at ``ex0.observe``;
    * ``completed`` / ``failed`` / ``cancelled`` - a real writeback identity or a
      stage-level ``resp.*`` outcome was observed for this transaction.

    Per design OP-01/OP-02/OP-13 the ``is0``/``is1`` response bits carry no
    transaction identity, so stage-level fail/cancel is attributed to this handle
    only while no other accepted transaction is unsettled.
    """

    uid: int
    request: Issue0Request
    accepted: bool
    offered: Any = None
    snapshots: list[dict[str, int]] = field(default_factory=list)
    ex0_seen: bool = False
    completed: bool = False
    failed: bool = False
    cancelled: bool = False
    wb_robIdx: tuple[int, int, int] | None = None
    wb_fp_wen: int = 0
    wb_fp_pdest: int = 0

    @property
    def settled(self) -> bool:
        """Whether a terminal outcome (complete/fail/cancel) was observed."""

        return self.completed or self.failed or self.cancelled

    def status(self) -> str:
        if self.completed:
            return "completed"
        if self.cancelled:
            return "cancelled"
        if self.failed:
            return "failed"
        if self.ex0_seen:
            return "reached_ex0"
        if self.accepted:
            return "accepted"
        return "rejected"


class IssuePipeEnv:
    """Drive ``issue0.req`` and observe the exported channels on one edge path."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.ports = DutPorts(dut)
        self.clock = dut.clock
        self.coverage_model = load_coverage_module().CoverageModel()
        self.coverage = CoverageRecorder(self.coverage_model)
        self.checker = IssuePipeChecker()
        self.backend: Any = None
        self.execution: Any = None
        self.driver: Any = None
        self.reset_active = False
        self.cycle = 0
        self.last_snapshot: dict[str, int] | None = None
        self.transactions: list[Transaction] = []

    async def __aenter__(self) -> "IssuePipeEnv":
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.driver = build_issue_driver(self.clock, self.ports["issue0_req"])
        self.execution = Execution(self.backend, drivers=[self.driver])
        await self.execution.__aenter__()
        try:
            await self.reset()
        except BaseException:
            await self.__aexit__(None, None, None)
            raise
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        execution = self.execution
        backend = self.backend
        self.execution = None
        self.backend = None
        self.driver = None
        try:
            if execution is not None:
                await execution.__aexit__(exc_type, exc, traceback)
        finally:
            if backend is not None:
                try:
                    backend.close()
                except Exception:  # noqa: BLE001 - backend teardown must not mask body errors
                    pass

    def _has_inflight(self) -> bool:
        return any(tx.accepted and not tx.settled for tx in self.transactions)

    def _capture(self, *, entry_request: Any = None, reset_inflight: bool = False) -> dict[str, int]:
        flat = flatten(self.ports.sample())
        self.coverage.sample(
            flat,
            reset_active=self.reset_active,
            entry_request=entry_request,
            reset_inflight=reset_inflight,
            inflight=self._has_inflight(),
        )
        self.checker.observe(flat)
        for tx in self.transactions:
            self._absorb(tx, flat)
        self.last_snapshot = flat
        self.cycle += 1
        return flat

    # ------------------------------------------------------------------
    # Input-side helpers for the confirmed flush / source-cancel contract.
    #
    # These only set the declared ``in_*`` bundle leaves; the environment's
    # single clock-advancing path (``idle``/``request``) clocks them into the
    # DUT.  Tests still never touch clock/Step directly.
    # ------------------------------------------------------------------

    def drive_flush(
        self,
        *,
        level: int,
        robIdx_flag: int,
        robIdx_value: int,
        robIdx_isFormer: int = 0,
        valid: int = 1,
    ) -> None:
        """Drive the ``flush`` bundle for the next sampled edge(s)."""

        channel = self.ports["flush"]
        channel["valid"].value = valid
        channel["bits"]["level"].value = level
        channel["bits"]["robIdx_flag"].value = robIdx_flag
        channel["bits"]["robIdx_value"].value = robIdx_value
        channel["bits"]["robIdx_isFormer"].value = robIdx_isFormer

    def clear_flush(self) -> None:
        self.ports["flush"]["valid"].value = 0

    def drive_ld_cancel(self, lane: int, kind: str, value: int = 1) -> None:
        """Drive one ``in_ldCancel_<lane>_<kind>`` pulse (``ld1Cancel``/``ld2Cancel``)."""

        if kind not in ("ld1Cancel", "ld2Cancel"):
            raise ValueError(f"unknown ldCancel kind {kind!r}")
        self.ports["ld_cancel"][f"lane{lane}_{kind}"].value = value

    def clear_ld_cancel(self, lane: int) -> None:
        for kind in ("ld1Cancel", "ld2Cancel"):
            self.ports["ld_cancel"][f"lane{lane}_{kind}"].value = 0

    def drive_is0_rd_fail(self, value: int = 1) -> None:
        self.ports["issue0_fail"]["in_is0RdFail"].value = value

    # ------------------------------------------------------------------
    # Data / config inputs observed by the combinational bypass and wakeup
    # paths.  Like the flush / ldCancel helpers above these only set declared
    # ``in_*`` bundle leaves; the environment's single clock-advancing path
    # samples them.  They are additive and leave the default idle values at 0.
    # ------------------------------------------------------------------

    def drive_fp_wb0_next(self, lanes: dict[int, int]) -> None:
        """Hold ``in_fpWb0Next_<lane>`` values for the following edges."""

        for lane, value in lanes.items():
            self.ports["fp_wb0_next"][f"lane{lane}"].value = int(value)

    def drive_fp_wb0(self, lanes: dict[int, int]) -> None:
        """Hold ``in_fpWb0_<lane>`` values for the following edges."""

        for lane, value in lanes.items():
            self.ports["fp_wb0"][f"lane{lane}"].value = int(value)

    def drive_fp_rd_data(self, lanes: dict[int, int]) -> None:
        """Hold ``in_is1FpRdDataNext_<lane>_data`` (srcData) values."""

        for lane, value in lanes.items():
            self.ports["fp_rd_data"][f"lane{lane}"].value = int(value)

    def clear_fp_data_sources(self) -> None:
        for lane in range(7):
            self.ports["fp_wb0_next"][f"lane{lane}"].value = 0
            self.ports["fp_wb0"][f"lane{lane}"].value = 0
        for lane in range(3):
            self.ports["fp_rd_data"][f"lane{lane}"].value = 0

    def drive_fp_wb_m2_vec(
        self,
        lane: int,
        *,
        wen: int,
        pdest: int = 0,
        load_dependency: tuple[int, int, int] = (0, 0, 0),
    ) -> None:
        """Drive one ``in_fpWbM2Vec_<lane>`` wakeup entry."""

        channel = self.ports["fp_wb_m2_vec"][f"lane{lane}"]
        channel["wen"].value = int(wen)
        channel["pdest"].value = int(pdest)
        for index, value in enumerate(load_dependency):
            channel[f"loadDependency_{index}"].value = int(value)

    def clear_fp_wb_m2_vec(self) -> None:
        for lane in range(7):
            self.drive_fp_wb_m2_vec(lane, wen=0, pdest=0)

    def drive_frm(self, value: int) -> None:
        self.ports["frm"]["in_frm"].value = int(value)

    def drive_busy_table_empty(self, value: int) -> None:
        self.ports["busy_table_empty"]["in_busyTableEmpty"].value = int(value)

    def drive_ex0_resp_fail_lat1(self, index: int, value: int = 1) -> None:
        self.ports["ex0_resp_fail_lat1"][f"lane{index}"].value = int(value)

    async def idle(self, cycles: int = 1) -> list[dict[str, int]]:
        """Advance ``cycles`` idle clock rising edges, sampling each edge."""

        snapshots = []
        for _ in range(cycles):
            await self.driver.send(_IDLE.to_values())
            snapshots.append(self._capture())
        return snapshots

    async def offer(self, request: Issue0Request) -> dict[str, int]:
        """Drive one ``issue0.req`` uop for one rising edge and sample the result.

        This is the low-level single-edge primitive; it performs no response
        obligation.  Use :meth:`request` for a tracked transaction.
        """

        self.checker.record_offer(request)
        await self.driver.send(request.to_values())
        return self._capture(entry_request=request)

    @staticmethod
    def _confirmed_flush_hit(request: Issue0Request, flat: dict[str, int]) -> bool:
        """Return whether a *confirmed* flush rule rejects this entry uop.

        Only the confirmed ``level=1`` same-``robIdx`` target rule is applied.
        The ``level=0`` same-robIdx / ``isFormer`` boundary and the age-wrap
        comparison stay with ``OPEN-FLUSH-SEM-01`` / the flush scenarios; the base
        API keeps flush inactive.
        """

        if not int(flat.get("flush.valid", 0)):
            return False
        if not int(flat.get("flush.bits.level", 0)):
            return False
        return (
            int(flat.get("flush.bits.robIdx_flag", 0)) == int(request.robIdx_flag)
            and int(flat.get("flush.bits.robIdx_value", 0))
            == int(request.robIdx_value)
        )

    @staticmethod
    def _response_bits(flat: dict[str, int]) -> dict[str, dict[str, Any]]:
        stages: dict[str, dict[str, Any]] = {}
        for stage in ("is0", "is1", "ex0", "ex1"):
            stages[stage] = {
                "fail": bool(int(flat.get(f"response.{stage}.fail", 0))),
                "success": bool(int(flat.get(f"response.{stage}.success", 0))),
                "srcCancel": tuple(
                    bool(int(flat.get(f"response.{stage}.srcCancel_{lane}", 0)))
                    for lane in range(3)
                ),
            }
        return stages

    def _absorb(self, tx: Transaction, flat: dict[str, int]) -> None:
        """Fold one edge snapshot into ``tx`` without reading DUT internals."""

        if int(flat.get("ex0_observe.valid", 0)) and not tx.ex0_seen:
            if (
                int(flat.get("ex0_observe.ctrl.robIdx_flag", 0)) == int(tx.request.robIdx_flag)
                and int(flat.get("ex0_observe.ctrl.robIdx_value", 0))
                == int(tx.request.robIdx_value)
                and int(flat.get("ex0_observe.ctrl.robIdx_isFormer", 0))
                == int(tx.request.robIdx_isFormer)
                and int(flat.get("ex0_observe.ctrl.uopIdx", 0)) == int(tx.request.uopIdx)
            ):
                tx.ex0_seen = True
        if int(flat.get("wb.rob.valid", 0)) and not tx.completed:
            if (
                int(flat.get("wb.rob.robIdx_flag", 0)) == int(tx.request.robIdx_flag)
                and int(flat.get("wb.rob.robIdx_value", 0))
                == int(tx.request.robIdx_value)
            ):
                tx.completed = True
                tx.wb_robIdx = (
                    int(flat.get("wb.rob.robIdx_flag", 0)),
                    int(flat.get("wb.rob.robIdx_value", 0)),
                    int(flat.get("wb.rob.robIdx_isFormer", 0)),
                )
                tx.wb_fp_wen = int(flat.get("wb.fp.wen", 0))
                tx.wb_fp_pdest = int(flat.get("wb.fp.pdest", 0))
        # Stage-level resp bits carry no transaction identity (OP-01/OP-02/OP-13),
        # so attribute them only while this is the sole unsettled accepted uop.
        others = [
            other
            for other in self.transactions
            if other is not tx and other.accepted and not other.settled
        ]
        if tx.accepted and not others and not tx.completed:
            for bits in self._response_bits(flat).values():
                if bits["fail"]:
                    tx.failed = True
                if any(bits["srcCancel"]):
                    tx.cancelled = True
            if (tx.cancelled or tx.failed) and not tx.ex0_seen and tx.offered is not None:
                # A pre-ex0 fail/cancel terminates this attempt (is0/is1 fail
                # gates the next stage), so withdraw its ex0 delivery obligation
                # instead of charging a phantom missing response.  An ex0 fail
                # (e.g. FDIV busy) already reached ex0 and keeps its charge.
                self.checker.drop(tx.offered)

    async def request(self, request: Issue0Request, *, validate: bool = True) -> Transaction:
        """Emit one ``issue0.req`` uop (request/发射) and return its handle.

        Drives exactly one rising edge and records the contract acceptance
        condition; it does not wait for a response.  Tests never touch physical
        pins or advance the clock themselves.
        """

        if validate:
            request.validate()
        uop = None
        if int(request.valid) == 1:
            uop = self.checker.record_offer(request)
        await self.driver.send(request.to_values())
        flat = self._capture(entry_request=request)
        accepted = int(request.valid) == 1 and not self._confirmed_flush_hit(
            request, flat
        )
        tx = Transaction(uid=-1 if uop is None else uop.uid, request=request,
                         accepted=accepted, offered=uop)
        tx.snapshots.append(flat)
        self.transactions.append(tx)
        if not accepted and uop is not None:
            # Confirmed flush hit (or a valid=0 non-offer): no survivor exists,
            # so withdraw the ex0 delivery charge instead of inventing one.
            self.checker.drop(uop)
            self.checker.rejected += 1
        self._absorb(tx, flat)
        return tx

    def accept(self, tx: Transaction) -> bool:
        """Return the real accept condition of an emitted request.

        There is no upstream ready; ``valid=1`` and no confirmed flush hit is the
        whole acceptance rule.  Accepting does not imply a response.
        """

        return tx.accepted

    def withdraw(self, tx: Transaction) -> None:
        """Record an independently-judged flush cancellation of an in-flight uop.

        Flush clears stage valid bits without raising a ``resp.*`` fail/cancel,
        so the checker's ex0 delivery obligation must be withdrawn by the test
        that applied the confirmed age/level comparison.  This fabricates no DUT
        response; it only stops charging a completion the flush legitimately
        prevents.
        """

        if tx.offered is not None:
            self.checker.drop(tx.offered)
        if not tx.completed:
            tx.cancelled = True

    async def wait_response(self, tx: Transaction, *, timeout_cycles: int = 32) -> Transaction:
        """Advance bounded idle edges until ``tx`` settles, or return on budget.

        Callers must inspect :meth:`Transaction.status`; an exhausted budget is a
        gap, never a pass.  This only advances through the environment's single
        edge path and never issues extra ``Step`` calls.
        """

        for _ in range(max(0, timeout_cycles)):
            if tx.settled:
                break
            snapshot = (await self.idle(1))[0]
            tx.snapshots.append(snapshot)
        return tx

    async def reset(self) -> list[dict[str, int]]:
        """Apply an explicit reset window under this environment's own edge path."""

        snapshots: list[dict[str, int]] = []
        reset_inflight = self._has_inflight()
        self.reset_active = True
        self.ports["clock_reset"]["reset"].value = 1
        try:
            for _ in range(2):
                await self.driver.send(_IDLE.to_values())
                snapshots.append(self._capture(reset_inflight=reset_inflight))
        finally:
            self.ports["clock_reset"]["reset"].value = 0
            self.reset_active = False
        await self.driver.send(_IDLE.to_values())
        snapshots.append(self._capture())
        return snapshots

    async def transact(self, request: Issue0Request, *, idle_cycles: int = 8) -> list[dict[str, int]]:
        """Offer one uop, then observe a bounded idle tail; return all snapshots."""

        snapshots = [await self.offer(request)]
        snapshots.extend(await self.idle(idle_cycles))
        return snapshots

    def finish(
        self,
        *,
        require_complete: bool = True,
        require_settled: bool = False,
    ) -> None:
        """Charge every unsettled obligation; never fabricate a response.

        ``require_complete`` charges the independent checker's ``ex0`` delivery
        obligation for every offered uop.  ``require_settled`` additionally
        requires every accepted transaction to have reached a terminal outcome
        (complete/fail/cancel); enable it only where the producer encoding makes
        completion/termination mandatory.  No auto-cleanup, resume, or reset.
        """

        if require_settled:
            unsettled = [
                tx for tx in self.transactions if tx.accepted and not tx.settled
            ]
            if unsettled:
                head = unsettled[0]
                raise CheckerError(
                    f"{len(unsettled)} accepted transaction(s) did not settle; "
                    f"uid={head.uid} status={head.status()} "
                    f"robIdx_value={head.request.robIdx_value}"
                )
        self.checker.finish(require_complete=require_complete)


__all__ = ["IssuePipeEnv", "Transaction"]
