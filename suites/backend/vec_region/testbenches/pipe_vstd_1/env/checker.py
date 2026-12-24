"""Independent checker for the IssuePipeVstd_1 environment.

The checker is driven by the environment's single monitor consumer: for every
clock rising edge it receives the input frame that was driven and one immutable
snapshot of *all* output channels.  It maintains a per-identity ledger of
offered / accepted / completed items from the input history only (never from the
DUT outputs) and compares the DUT response against that independent history.

Scope of this stage
-------------------
The checker models the confirmed four-stage pipeline contract together with the
two confirmed cancel paths:

* ``flush`` same-entry filter: ``valid & level & same robIdx flag/value &
  matching isFormer`` discards the matching in-flight item at whichever pipe
  boundary it occupies.  The ROB-wrap/``isAfter`` relation stays deferred under
  O-FLUSH-WRAP, so callers using this model keep every non-target item strictly
  older than the flush point; that domain is sufficient for S-FLUSH-SAME.
* is0 read-fail: ``RdFail & LdCancel`` (``WtFail`` has no fan-out) suppresses the
  is0 item's advance to is1 and drives the combinational is0 failure response.

Neither model is read back from the DUT: both are plain functions of the input
history and the confirmed P-PIPE / P-RESP text.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .transactions import FlushSpec, InputFrame, Is0Ctrl, OutputSnapshot, Uop


SQ_WB_FU_TYPE = 0x00020000


class CheckerError(AssertionError):
    """A confirmed contract was violated by the DUT response or ledger."""


class UnsupportedFlowControl(CheckerError):
    """Retained for API compatibility; the confirmed models are implemented."""


@dataclass
class Entry:
    """One accepted uop tracked by a stable sequence identity."""

    seq: int
    uop: Uop


@dataclass(frozen=True)
class CheckerStepResult:
    """Per-edge outcome used by the environment to mirror the ledger."""

    accepted: Entry | None = None
    ingress_dropped: Entry | None = None
    completed: Entry | None = None
    dropped: tuple[Entry, ...] = ()


def is0_failure(ctrl: Is0Ctrl) -> bool:
    """Confirmed P-RESP is0 failure term: RdFail & LdCancel (WtFail unused)."""

    return bool(ctrl.rd_fail and ctrl.ld_cancel)


def flush_same_entry_hit(flush: FlushSpec, uop: Uop) -> bool:
    """Confirmed P-PIPE same-entry flush term, independent of the RTL body.

    ``valid & level & same robIdx flag/value & matching isFormer``.  The
    ROB-wrap/``isAfter`` branch (O-FLUSH-WRAP) is deliberately not modelled; the
    current scenarios keep non-target items older than the flush point so only
    this confirmed term decides survival.
    """

    if not flush.valid or not flush.level:
        return False
    return (
        uop.robIdx_flag == flush.robIdx_flag
        and uop.robIdx_value == flush.robIdx_value
        and uop.robIdx_isFormer == flush.robIdx_isFormer
    )


class IssuePipeVstd_1Checker:
    """Ledger, four-stage model and response checker for the confirmed contract."""

    def __init__(self) -> None:
        self.offered: list[Entry] = []
        self.accepted: list[Entry] = []
        self.completed: list[Entry] = []
        self.dropped: list[Entry] = []
        self.outstanding: deque[Entry] = deque()
        self._next_seq = 0
        self.is0: Entry | None = None
        self.is1: Entry | None = None
        self.is2: Entry | None = None
        self.ex0: Entry | None = None

    # -- independent input ledger -----------------------------------------
    def _track_offer(self, uop: Uop) -> Entry:
        entry = Entry(self._next_seq, uop)
        self._next_seq += 1
        self.offered.append(entry)
        return entry

    def _forget(self, entry: Entry) -> None:
        try:
            self.outstanding.remove(entry)
        except ValueError:
            pass

    # -- per-edge comparison ----------------------------------------------
    def step(self, frame: InputFrame, snapshot: OutputSnapshot, cycle: int) -> CheckerStepResult:
        """Consume one rising-edge snapshot against the input history."""

        self._check_invariants(snapshot, cycle)

        flush = frame.flush
        failed = is0_failure(frame.is0_ctrl)

        observed_ex0 = 1 if self.ex0 is not None else 0
        if int(snapshot.ex0_valid) != observed_ex0:
            if snapshot.ex0_valid:
                raise CheckerError(
                    f"cycle {cycle}: out_ex0_valid=1 with no expected ex0 item "
                    "(phantom/excess completion)"
                )
            pending = self.ex0.uop.robIdx_value if self.ex0 is not None else None
            raise CheckerError(
                f"cycle {cycle}: out_ex0_valid=0 but ex0 item robIdx_value={pending} "
                "must be visible"
            )

        completed: Entry | None = None
        if self.ex0 is not None:
            completed = self.ex0
            self._check_ex0(completed, snapshot, cycle)
            self.completed.append(completed)
            self._forget(completed)

        ingress_entry = self._track_offer(frame.uop) if frame.valid else None
        ingress_dropped = (
            ingress_entry is not None and flush_same_entry_hit(flush, ingress_entry.uop)
        )

        drop_is0 = self.is0 is not None and (
            flush_same_entry_hit(flush, self.is0.uop) or failed
        )
        drop_is1 = self.is1 is not None and flush_same_entry_hit(flush, self.is1.uop)
        drop_is2 = self.is2 is not None and flush_same_entry_hit(flush, self.is2.uop)

        dropped: list[Entry] = []
        for entry, is_dropped in (
            (self.is2, drop_is2),
            (self.is1, drop_is1),
            (self.is0, drop_is0),
        ):
            if is_dropped:
                dropped.append(entry)
                self._forget(entry)
                self.dropped.append(entry)

        next_ex0 = self.is2 if (self.is2 is not None and not drop_is2) else None
        next_is2 = self.is1 if (self.is1 is not None and not drop_is1) else None
        next_is1 = self.is0 if (self.is0 is not None and not drop_is0) else None

        accepted: Entry | None = None
        if ingress_entry is not None and not ingress_dropped:
            self.accepted.append(ingress_entry)
            self.outstanding.append(ingress_entry)
            accepted = ingress_entry
            next_is0: Entry | None = ingress_entry
        else:
            next_is0 = None
            if ingress_entry is not None:
                self.dropped.append(ingress_entry)

        self.ex0 = next_ex0
        self.is2 = next_is2
        self.is1 = next_is1
        self.is0 = next_is0

        return CheckerStepResult(
            accepted=accepted,
            ingress_dropped=ingress_entry if ingress_dropped else None,
            completed=completed,
            dropped=tuple(dropped),
        )

    def _check_invariants(self, snapshot: OutputSnapshot, cycle: int) -> None:
        if snapshot.is0_resp["success"] != 0:
            raise CheckerError(f"cycle {cycle}: out_is0Resp_success must be constant 0")
        if snapshot.is1_resp["fail"] != 0:
            raise CheckerError(f"cycle {cycle}: out_is1Resp_fail must be constant 0")
        if snapshot.vp_wakeup["delay"] != 0:
            raise CheckerError(f"cycle {cycle}: out_vpWbM3Wakeup_delay must be constant 0")

        ex0_valid = snapshot.ex0_valid
        fu_sel = (snapshot.ex0["ctrl_fuType"] >> 17) & 1
        latency = snapshot.ex0["ctrl_latency"]
        expect_wb = 1 if (ex0_valid and fu_sel and latency == 0) else 0
        rob_valid = snapshot.rob_wb["valid"]
        sq_valid = snapshot.sq_wb["valid"]
        if rob_valid != sq_valid:
            raise CheckerError(
                f"cycle {cycle}: rob_wb.valid={rob_valid} and sq_wb.valid={sq_valid} "
                "must agree (both driven by the same VSTD writeback valid)"
            )
        if rob_valid != expect_wb:
            raise CheckerError(
                f"cycle {cycle}: writeback valid={rob_valid} but "
                f"ex0&fuSel&latency0={expect_wb} (fuSel={fu_sel}, latency={latency})"
            )
        if sq_valid and snapshot.sq_wb["fuType"] != SQ_WB_FU_TYPE:
            raise CheckerError(
                f"cycle {cycle}: sq_wb.fuType=0x{snapshot.sq_wb['fuType']:08x} "
                f"must equal 0x{SQ_WB_FU_TYPE:08x}"
            )

    def _check_ex0(self, entry: Entry, snapshot: OutputSnapshot, cycle: int) -> None:
        uop = entry.uop
        ex0 = snapshot.ex0

        self._expect_equal(cycle, "ctrl_robIdx_flag", ex0["ctrl_robIdx_flag"], uop.robIdx_flag)
        self._expect_equal(cycle, "ctrl_robIdx_value", ex0["ctrl_robIdx_value"], uop.robIdx_value)
        self._expect_equal(cycle, "ctrl_robIdx_isFormer", ex0["ctrl_robIdx_isFormer"], uop.robIdx_isFormer)
        self._expect_equal(cycle, "ctrl_uopIdx", ex0["ctrl_uopIdx"], uop.uopIdx)
        self._expect_equal(cycle, "ctrl_fuType", ex0["ctrl_fuType"], uop.fuType)
        self._expect_equal(cycle, "ctrl_opcode", ex0["ctrl_opcode"], uop.opcode)
        self._expect_equal(cycle, "ctrl_latency", ex0["ctrl_latency"], uop.latency)
        self._expect_equal(cycle, "ctrl_pdest", ex0["ctrl_pdest"], uop.pdest)
        self._expect_equal(cycle, "ctrl_sqIdx_first_flag", ex0["ctrl_sqIdx_first_flag"], uop.sqIdx_first_flag)
        self._expect_equal(cycle, "ctrl_sqIdx_second_flag", ex0["ctrl_sqIdx_second_flag"], uop.sqIdx_second_flag)
        self._expect_equal(cycle, "ctrl_sqIdx_value", ex0["ctrl_sqIdx_value"], uop.sqIdx_value)
        self._expect_equal(cycle, "ctrl_src12Rev", ex0["ctrl_src12Rev"], uop.src12Rev)
        self._expect_equal(cycle, "bypassCtrl_gpRen_0", ex0["bypassCtrl_gpRen_0"], uop.gpRen_0)
        self._expect_equal(cycle, "bypassCtrl_fpRen_0", ex0["bypassCtrl_fpRen_0"], uop.fpRen_0)
        self._expect_equal(cycle, "bypassCtrl_vpRen_0", ex0["bypassCtrl_vpRen_0"], uop.vpRen_0)
        self._expect_equal(
            cycle, "bypassCtrl_bypassSource_0_idx",
            ex0["bypassCtrl_bypassSource_0_idx"], uop.bypassSource_0_idx,
        )
        self._expect_equal(
            cycle, "bypassCtrl_bypassDelay_0", ex0["bypassCtrl_bypassDelay_0"], uop.bypassDelay_0,
        )

        if snapshot.rob_wb["valid"]:
            self._expect_equal(
                cycle, "rob_wb.robIdx_value", snapshot.rob_wb["robIdx_value"], uop.robIdx_value,
            )
            self._expect_equal(
                cycle, "sq_wb.fuOpType", snapshot.sq_wb["fuOpType"], uop.opcode,
            )
            self._expect_equal(cycle, "sq_wb.sqIdx_value", snapshot.sq_wb["sqIdx_value"], uop.sqIdx_value)
            self._expect_equal(
                cycle, "sq_wb.sqIdx_first_flag",
                snapshot.sq_wb["sqIdx_first_flag"], uop.sqIdx_first_flag,
            )
            self._expect_equal(
                cycle, "sq_wb.sqIdx_second_flag",
                snapshot.sq_wb["sqIdx_second_flag"], uop.sqIdx_second_flag,
            )

    @staticmethod
    def _expect_equal(cycle: int, field: str, actual: int, expected: int) -> None:
        if int(actual) != int(expected):
            raise CheckerError(
                f"cycle {cycle}: {field} actual=0x{int(actual):x} expected=0x{int(expected):x}"
            )

    # -- completion --------------------------------------------------------
    def finish(self) -> dict[str, int]:
        """Return the ledger counts or raise if accepted work is unfinished."""

        if self.outstanding:
            pending = [entry.uop.robIdx_value for entry in self.outstanding]
            raise CheckerError(
                f"unfinished accepted uops at finish (robIdx_value={pending}); "
                "get no completion and finish must not fabricate responses"
            )
        return {
            "offered": len(self.offered),
            "accepted": len(self.accepted),
            "completed": len(self.completed),
        }

    def reset(self) -> None:
        self.__init__()
