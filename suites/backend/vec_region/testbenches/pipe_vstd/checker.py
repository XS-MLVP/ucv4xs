"""Independent comparison and completion obligations for IssuePipeVstd.

The checker consumes immutable output snapshots sampled by the environment at a
single ``posedge clock`` and compares them against ``ReferenceModel`` expected
values (pure forwarding identity, not RTL-derived).  It never reads the live DUT
to build an expected value.

Compared / enforced here:

* ``ex0.uop.valid`` and every forwarded control/data field, only while valid.
* exactly-once / in-order delivery of every offered UID (completion obligation).
* no execution-level output without a matching offer (forbidden side effect).
* writeback completion predicate: when ``sq.wb.valid`` is high the most recent
  execution-level uop must have ``latency==0`` and ``fuType[17]==1``; the ROB
  writeback must be valid with the same ROB index, ``sq.wb.fuOpType`` must equal
  the opcode, and ``sq.wb.fuType`` must equal the documented constant.
"""

from typing import Any, Dict, Optional

from suites.backend.vec_region.testbenches.pipe_vstd.transactions import EX0_FIELDS, SQ_WB_FU_TYPE_CONST

__all__ = ["CheckerError", "IssuePipeChecker"]


class CheckerError(AssertionError):
    """Raised when an independent comparison or completion obligation fails."""


class IssuePipeChecker:
    def __init__(self, model: Any, *, check_writeback: bool = True) -> None:
        self.model = model
        self.check_writeback = check_writeback
        self.cycles = 0
        self.checked_ex0 = 0
        self.checked_writebacks = 0
        self.compared_fields = {name: 0 for name in EX0_FIELDS}
        self._last_ex0: Optional[Dict[str, int]] = None
        self.emitted = 0
        self.accepted = 0
        self.entry_cancelled = 0

    # -- submission --------------------------------------------------------
    def note_emission(self, request: Any) -> None:
        """Record that a request was driven; this is not acceptance."""
        self.emitted += 1

    def note_accept(self, request: Any) -> None:
        """Record that the DUT entry condition accepted the sampled request."""
        self.accepted += 1

    def note_entry_cancel(self, request: Any) -> None:
        """Record an emitted request legitimately cancelled at the entry edge.

        A same-cycle flush can suppress the incoming candidate before it is
        latched, so the request is neither accepted nor owed at ``ex0``.  This
        accounting keeps that case distinct from an unaccepted emission.
        """
        self.entry_cancelled += 1

    def submit(self, request: Any, raw_data: int = 0) -> None:
        """Register an accepted request as an outstanding expected obligation."""
        self.model.offer(request, raw_data)

    # -- observation -------------------------------------------------------
    def observe(self, snapshot: Dict[str, Any]) -> None:
        self.cycles += 1
        ex0 = snapshot["ex0_uop"]
        valid = int(ex0["valid"])
        if valid:
            pending = self.model.peek()
            if pending is None:
                raise CheckerError(
                    f"cycle {self.cycles}: ex0.uop.valid with no outstanding "
                    "offered request (unexpected execution-level transaction)"
                )
            uid, expected = pending
            self._compare_ex0(uid, expected, ex0)
            self.model.retire()
            self.checked_ex0 += 1
            self._last_ex0 = {name: int(ex0[name]) for name in EX0_FIELDS}

        if self.check_writeback:
            self._check_writeback(snapshot)

    def _compare_ex0(self, uid: int, expected: Any, ex0: Any) -> None:
        for name in EX0_FIELDS:
            actual = int(ex0[name])
            wanted = int(getattr(expected, name))
            self.compared_fields[name] += 1
            if actual != wanted:
                raise CheckerError(
                    f"cycle {self.cycles}: ex0 field mismatch for uid={uid} "
                    f"field={name}: expected={wanted:#x} actual={actual:#x}"
                )

    def _check_writeback(self, snapshot: Dict[str, Any]) -> None:
        sq = snapshot["sq_wb"]
        rob = snapshot["rob_wb"]
        if not int(sq["valid"]):
            return
        self.checked_writebacks += 1
        if self._last_ex0 is None:
            raise CheckerError(
                f"cycle {self.cycles}: sq.wb.valid without a preceding "
                "execution-level uop"
            )
        last = self._last_ex0
        if last["ctrl_latency"] != 0:
            raise CheckerError(
                f"cycle {self.cycles}: sq.wb.valid with latency="
                f"{last['ctrl_latency']} (completion requires latency 0)"
            )
        if ((last["ctrl_fuType"] >> 17) & 0x1) != 1:
            raise CheckerError(
                f"cycle {self.cycles}: sq.wb.valid but fuType[17]=0 "
                "(write-enable select not set)"
            )
        if int(sq["fuType"]) != SQ_WB_FU_TYPE_CONST:
            raise CheckerError(
                f"cycle {self.cycles}: sq.wb.fuType={int(sq['fuType']):#x} "
                f"!= documented {SQ_WB_FU_TYPE_CONST:#x}"
            )
        if int(sq["fuOpType"]) != last["ctrl_opcode"]:
            raise CheckerError(
                f"cycle {self.cycles}: sq.wb.fuOpType={int(sq['fuOpType']):#x} "
                f"!= ex0 opcode {last['ctrl_opcode']:#x}"
            )
        if int(rob["valid"]) != 1:
            raise CheckerError(
                f"cycle {self.cycles}: sq.wb.valid with rob.wb.valid=0"
            )
        for field in ("robIdx_flag", "robIdx_value", "robIdx_isFormer"):
            if int(rob[field]) != last[f"ctrl_{field}"]:
                raise CheckerError(
                    f"cycle {self.cycles}: rob.wb.{field} mismatch against ex0"
                )

    # -- completion --------------------------------------------------------
    def finish(self) -> None:
        settled_emissions = self.accepted + self.entry_cancelled
        if settled_emissions > self.emitted:
            raise CheckerError(
                f"finish: accepted ({self.accepted}) + entry-cancelled "
                f"({self.entry_cancelled}) exceeds emitted ({self.emitted}); "
                "emission/acceptance accounting is inconsistent"
            )
        if settled_emissions != self.emitted:
            raise CheckerError(
                f"finish: {self.emitted - settled_emissions} emitted request(s) were "
                "never accepted or entry-cancelled by the DUT; obligations not settled"
            )
        outstanding = self.model.outstanding
        if outstanding:
            pending = self.model.peek()
            uid = pending[0] if pending else "?"
            raise CheckerError(
                f"finish: {outstanding} accepted UID(s) never reached ex0 "
                f"(next uid={uid}); obligations not settled"
            )

    def summary(self) -> Dict[str, Any]:
        return {
            "cycles": self.cycles,
            "emitted": self.emitted,
            "accepted": self.accepted,
            "entry_cancelled": self.entry_cancelled,
            "checked_ex0": self.checked_ex0,
            "checked_writebacks": self.checked_writebacks,
            "outstanding": self.model.outstanding,
            "offered_uids": self.model.offered_uids,
            "delivered_uids": self.model.delivered_uids,
        }
