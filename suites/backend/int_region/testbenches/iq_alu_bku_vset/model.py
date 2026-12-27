"""Independent issue-order oracle and expected payload projections.

The model is intentionally small: it tracks acceptance order and source
readiness from the specification. It never reads DUT internals or live
outputs to construct expected values.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import CycleObservation, IssueUop


@dataclass
class ExpectedEntry:
    uid: int
    cycle: int
    uop: IssueUop
    source_ready: bool = True


@dataclass
class IssueQueueOracle:
    """Age-ordered software model for non-cancelled issue obligations."""

    next_uid: int = 0
    pending: list[ExpectedEntry] = field(default_factory=list)

    def accept(self, cycle: int, *, enq0: IssueUop | None = None, enq1: IssueUop | None = None):
        """Record accepted inputs in their specified same-cycle age order."""

        accepted = []
        for uop in (enq0, enq1):
            if uop is None:
                continue
            entry = ExpectedEntry(uid=self.next_uid, cycle=cycle, uop=uop)
            self.next_uid += 1
            self.pending.append(entry)
            accepted.append(entry)
        return accepted

    def set_source_ready(self, uid: int, ready: bool = True) -> None:
        for entry in self.pending:
            if entry.uid == uid:
                entry.source_ready = ready
                return
        raise KeyError(f"unknown pending uid {uid}")

    def choose(
        self,
        *,
        blocked_uids: set[int] | None = None,
        allow_blocked: bool = False,
    ) -> ExpectedEntry | None:
        blocked_uids = set() if blocked_uids is None else set(blocked_uids)
        for entry in self.pending:
            if not entry.source_ready:
                continue
            if entry.uid in blocked_uids and not allow_blocked:
                continue
            return entry
        return None

    def complete(self, expected_entry: ExpectedEntry | None = None) -> ExpectedEntry:
        if not self.pending:
            raise AssertionError("completion observed with no pending accepted entry")
        selected = self.choose() if expected_entry is None else expected_entry
        if selected not in self.pending:
            raise AssertionError(f"expected entry {selected!r} is not pending")
        self.pending.remove(selected)
        return selected

    def outstanding(self) -> list[ExpectedEntry]:
        return list(self.pending)


def expected_deq_projection(uop: IssueUop) -> dict[str, int]:
    """Expected fields from deqDelay for the basic valid-input domain."""

    return {
        "fuType": uop.fu_type,
        "robIdx_flag": uop.rob_idx_flag,
        "robIdx_value": uop.rob_idx,
        "robIdx_isFormer": uop.rob_idx_is_former,
        "chanelIdx": uop.channel,
        "rfWen": uop.rf_wen,
        "vlWen": uop.vl_wen,
        "pdest": uop.pdest,
        "pdestVl": uop.pdest_vl,
        "rcIdx_0": uop.reg_cache_idx_0,
        "rcIdx_1": uop.reg_cache_idx_1,
    }


def actual_deq_projection(observation: CycleObservation) -> dict[str, int]:
    return {
        "fuType": observation.deq_fu_type,
        "robIdx_flag": observation.deq_rob_idx_flag,
        "robIdx_value": observation.deq_rob_idx_value,
        "robIdx_isFormer": observation.deq_rob_idx_is_former,
        "chanelIdx": observation.deq_channel,
        "rfWen": observation.deq_rf_wen,
        "vlWen": observation.deq_vl_wen,
        "pdest": observation.deq_pdest,
        "pdestVl": observation.deq_pdest_vl,
        "rcIdx_0": observation.deq_rc_idx_0,
        "rcIdx_1": observation.deq_rc_idx_1,
    }


def expected_og1_projection(uop: IssueUop) -> dict[str, int]:
    return {
        "fuOpType": uop.fu_op_type,
        "selImm": uop.sel_imm,
        "imm": uop.imm,
        "vtype_illegal": uop.vtype_illegal,
        "vtype_vma": uop.vtype_vma,
        "vtype_vta": uop.vtype_vta,
        "vtype_vsew": uop.vtype_vsew,
        "vtype_vlmul": uop.vtype_vlmul,
        "psrc_0": uop.psrc_0,
        "psrc_1": uop.psrc_1,
        "psrcVl": uop.psrc_vl,
    }


def actual_og1_projection(observation: CycleObservation) -> dict[str, int]:
    return {
        "fuOpType": observation.og1_fu_op_type,
        "selImm": observation.og1_sel_imm,
        "imm": observation.og1_imm,
        "vtype_illegal": observation.og1_vtype_illegal,
        "vtype_vma": observation.og1_vtype_vma,
        "vtype_vta": observation.og1_vtype_vta,
        "vtype_vsew": observation.og1_vtype_vsew,
        "vtype_vlmul": observation.og1_vtype_vlmul,
        "psrc_0": observation.og1_psrc_0,
        "psrc_1": observation.og1_psrc_1,
        "psrcVl": observation.og1_psrc_vl,
    }
