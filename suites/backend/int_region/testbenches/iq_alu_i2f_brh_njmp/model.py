"""Independent reference state tracking for IssueQueueAluI2fBrhNjmp.

The model is derived from the queue contract (age order, per-port FuType
filtering, source readiness, issue-once, cancel/flush/response lifecycle), not
by mirroring internal entry slot numbers. Flush and busy-table details stay
explicitly marked as inferred/open in the design/verification specs.
"""

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import (
    CycleSnapshot,
    IssueRequest,
    SRC_TYPE_XP,
)


@dataclass
class ModelEntry:
    uid: int
    port: int
    request: IssueRequest
    accepted_cycle: int
    src_ready: List[bool]
    valid: bool = True
    issued: bool = False
    issued_port: Optional[int] = None
    issued_cycle: Optional[int] = None
    attempts: int = 0

    @property
    def identity(self) -> Tuple[int, int, int]:
        return (
            self.request.rob_idx,
            self.request.rob_flag,
            self.request.rob_is_former,
        )


class ReferenceModel:
    """Track accepted entries and predict legal per-port issue choices."""

    def __init__(self) -> None:
        self.entries: List[ModelEntry] = []
        self._next_uid = 0
        self.accepted: List[ModelEntry] = []
        self.completed: List[ModelEntry] = []
        self.cancelled: List[ModelEntry] = []

    def reset(self) -> None:
        self.entries.clear()
        self._next_uid = 0
        self.accepted.clear()
        self.completed.clear()
        self.cancelled.clear()

    def accept(self, port: int, request: IssueRequest, cycle: int) -> ModelEntry:
        entry = ModelEntry(
            uid=self._next_uid,
            port=port,
            request=request,
            accepted_cycle=cycle,
            src_ready=[bool(request.src_state_0), bool(request.src_state_1)],
        )
        self._next_uid += 1
        self.entries.append(entry)
        self.accepted.append(entry)
        return entry

    def _eligible(self, entry: ModelEntry, port: int) -> bool:
        if not entry.valid or entry.issued:
            return False
        if entry.request.deq_port != port:
            return False
        return entry.src_ready[0] and entry.src_ready[1]

    def predicted_issue_identity(self, port: int) -> Optional[Tuple[int, int, int]]:
        candidates = [entry for entry in self.entries if self._eligible(entry, port)]
        if not candidates:
            return None
        candidates.sort(key=lambda e: (e.accepted_cycle, e.uid))
        return candidates[0].identity

    def eligible_entries(self, port: int) -> List[ModelEntry]:
        return [entry for entry in self.entries if self._eligible(entry, port)]

    def find_by_identity(
        self,
        rob_idx: int,
        rob_flag: int,
        rob_is_former: int,
        *,
        valid_only: bool = True,
    ) -> Optional[ModelEntry]:
        for entry in reversed(self.entries):
            req = entry.request
            if (
                req.rob_idx == rob_idx
                and req.rob_flag == rob_flag
                and req.rob_is_former == rob_is_former
                and (not valid_only or entry.valid)
            ):
                return entry
        return None

    def apply_wakeup(
        self,
        *,
        pdest: int,
        rf_wen: int,
        src_index: Optional[int] = None,
    ) -> None:
        if not rf_wen:
            return
        for entry in self.entries:
            if not entry.valid:
                continue
            for idx in range(2):
                if src_index is not None and idx != src_index:
                    continue
                req = entry.request
                src_type = req.src_type_0 if idx == 0 else req.src_type_1
                psrc = req.psrc_0 if idx == 0 else req.psrc_1
                if src_type == SRC_TYPE_XP and psrc == pdest:
                    entry.src_ready[idx] = True

    def apply_load_cancel(self, ld_cancel: Sequence[int]) -> None:
        for entry in self.entries:
            if not entry.valid:
                continue
            req = entry.request
            deps0 = req.src_load_dependency_0
            deps1 = req.src_load_dependency_1
            cancel0 = any(ld_cancel[i] and (deps0[i] & 0x2) for i in range(3))
            cancel1 = any(ld_cancel[i] and (deps1[i] & 0x2) for i in range(3))
            if cancel0:
                entry.src_ready[0] = False
            if cancel1:
                entry.src_ready[1] = False

    def apply_flush(
        self,
        *,
        valid: int,
        level: int,
        rob_idx: int,
        rob_flag: int,
        rob_is_former: int,
    ) -> None:
        if not valid:
            return
        for entry in self.entries:
            if not entry.valid:
                continue
            req = entry.request
            same_flag = req.rob_flag == rob_flag
            same_value = req.rob_idx == rob_idx
            order_match = bool(req.rob_flag ^ rob_flag ^ int(req.rob_idx > rob_idx))
            flush_match = (
                (level and same_flag and same_value and req.rob_is_former == rob_is_former)
                or order_match
                or (
                    same_flag
                    and same_value
                    and not req.rob_is_former
                    and rob_is_former
                )
            )
            if flush_match:
                entry.valid = False
                self.cancelled.append(entry)

    def observe_issue(self, snapshot: CycleSnapshot) -> List[ModelEntry]:
        issued: List[ModelEntry] = []
        for port in (0, 1):
            fields = snapshot.deq_fields(port)
            if not fields.get("valid", 0):
                continue
            entry = self.find_by_identity(
                fields.get("robIdx_value", 0),
                fields.get("robIdx_flag", 0),
                fields.get("robIdx_isFormer", 0),
            )
            if entry is not None:
                entry.issued = True
                entry.issued_port = port
                entry.issued_cycle = snapshot.cycle
                entry.attempts += 1
                issued.append(entry)
        return issued

    def apply_og0_failed(
        self, port: int, at_cycle: Optional[int] = None
    ) -> Optional[ModelEntry]:
        candidates = [
            entry
            for entry in self.entries
            if entry.valid and entry.issued and entry.issued_port == port
            and (
                at_cycle is None
                or entry.issued_cycle == at_cycle - 1
            )
        ]
        if not candidates:
            return None
        entry = sorted(
            candidates,
            key=lambda e: (e.issued_cycle or -1, e.uid),
            reverse=True,
        )[0]
        entry.issued = False
        entry.issued_port = None
        entry.issued_cycle = None
        return entry

    def apply_og1_final_success(
        self, port: int, at_cycle: Optional[int] = None
    ) -> Optional[ModelEntry]:
        candidates = [
            entry
            for entry in self.entries
            if entry.valid and entry.issued and entry.issued_port == port
            and (
                at_cycle is None
                or (entry.issued_cycle is not None and entry.issued_cycle <= at_cycle - 2)
            )
        ]
        if not candidates:
            return None
        entry = sorted(candidates, key=lambda e: (e.issued_cycle or -1, e.uid))[0]
        entry.valid = False
        self.completed.append(entry)
        return entry

    def apply_cycle_inputs(self, snapshot: CycleSnapshot) -> List[ModelEntry]:
        """Consume wakeup/cancel/flush/issue events, then add newly accepted enq."""
        for source in range(9):
            rf = snapshot.input("wakeup_from_iq", f"src{source}_rfWen")
            pdest = snapshot.input("wakeup_from_iq", f"src{source}_pdest")
            if rf:
                self.apply_wakeup(pdest=pdest, rf_wen=1)
        if snapshot.input("wakeup_from_wb", "valid"):
            self.apply_wakeup(
                pdest=snapshot.input("wakeup_from_wb", "pdest"),
                rf_wen=snapshot.input("wakeup_from_wb", "rfWen"),
            )
        for source in range(9):
            rf = snapshot.input("wakeup_from_iq_delayed", f"src{source}_rfWen")
            pdest = snapshot.input("wakeup_from_iq_delayed", f"src{source}_pdest")
            if rf:
                self.apply_wakeup(pdest=pdest, rf_wen=1)
        if snapshot.input("wakeup_from_wb_delayed", "valid"):
            self.apply_wakeup(
                pdest=snapshot.input("wakeup_from_wb_delayed", "pdest"),
                rf_wen=snapshot.input("wakeup_from_wb_delayed", "rfWen"),
            )

        ld_cancel = [
            snapshot.input("cancel", f"ldCancel_{i}_ld2Cancel")
            for i in range(3)
        ]
        self.apply_load_cancel(ld_cancel)
        self.apply_flush(
            valid=snapshot.input("control", "flush_valid"),
            level=snapshot.input("control", "flush_level"),
            rob_idx=snapshot.input("control", "flush_robIdx_value"),
            rob_flag=snapshot.input("control", "flush_robIdx_flag"),
            rob_is_former=snapshot.input("control", "flush_robIdx_isFormer"),
        )
        issued = self.observe_issue(snapshot)

        for enq_port in (0, 1):
            if snapshot.accepted(enq_port):
                fields = snapshot.inputs[f"enq{enq_port}"]
                req = _request_from_driven_fields(fields)
                entry = ModelEntry(
                    uid=self._next_uid,
                    port=enq_port,
                    request=req,
                    accepted_cycle=snapshot.cycle,
                    src_ready=[
                        bool(fields["srcState_0"]),
                        bool(fields["srcState_1"]),
                    ],
                )
                self._next_uid += 1
                self.entries.append(entry)
                self.accepted.append(entry)
        return issued

    @property
    def outstanding(self) -> List[ModelEntry]:
        return [entry for entry in self.entries if entry.valid]

    def clear(self) -> None:
        self.reset()


def _request_from_driven_fields(fields) -> IssueRequest:
    return IssueRequest(
        rob_idx=fields["robIdx_value"],
        fu_type=fields["fuType"],
        fu_op_type=fields["fuOpType"],
        channel_idx=fields["chanelIdx"],
        rob_flag=fields["robIdx_flag"],
        rob_is_former=fields["robIdx_isFormer"],
        is_rvc=fields["isRVC"],
        pred_taken=fields["predTaken"],
        ftq_ptr_flag=fields["ftqPtr_flag"],
        ftq_ptr_value=fields["ftqPtr_value"],
        ftq_offset=fields["ftqOffset"],
        src_type_0=fields["srcType_0"],
        src_type_1=fields["srcType_1"],
        src_state_0=fields["srcState_0"],
        src_state_1=fields["srcState_1"],
        psrc_0=fields["psrc_0"],
        psrc_1=fields["psrc_1"],
        pdest=fields["pdest"],
        rf_wen=fields["rfWen"],
        fp_wen=fields["fpWen"],
        sel_imm=fields["selImm"],
        imm=fields["imm"],
        frm=fields["frm"],
        fflags_wen=fields["fflagsWen"],
        ras_action=fields["rasAction"],
        src_load_dependency_0=(
            fields["srcLoadDependency_0_0"],
            fields["srcLoadDependency_0_1"],
            fields["srcLoadDependency_0_2"],
        ),
        src_load_dependency_1=(
            fields["srcLoadDependency_1_0"],
            fields["srcLoadDependency_1_1"],
            fields["srcLoadDependency_1_2"],
        ),
        use_reg_cache_0=fields["useRegCache_0"],
        use_reg_cache_1=fields["useRegCache_1"],
        reg_cache_idx_0=fields["regCacheIdx_0"],
        reg_cache_idx_1=fields["regCacheIdx_1"],
    )
