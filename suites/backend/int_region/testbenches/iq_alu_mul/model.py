"""Independent issue-queue ledger and field oracle."""

from dataclasses import dataclass, replace

from suites.backend.int_region.testbenches.iq_alu_mul.transactions import (
    DATA_IMM,
    DATA_REG,
    DATA_ZERO,
    SRC_IMM,
    IssueRequest,
)


@dataclass
class ModelEntry:
    request: IssueRequest
    accepted_cycle: int
    source_ready_0: bool
    source_ready_1: bool
    issued: bool = False
    issue_count: int = 0
    completed: bool = False
    cancelled: bool = False


class IssueQueueModel:
    """Transaction ledger independent of DUT internals."""

    def __init__(self):
        self.entries: dict[int, ModelEntry] = {}
        self.accepted_order: list[int] = []
        self.issued_order: list[int] = []
        self.cancelled: set[int] = set()

    def accept(self, request: IssueRequest, cycle: int) -> ModelEntry:
        if request.uid in self.entries:
            raise ValueError(f"duplicate request uid {request.uid}")
        entry = ModelEntry(
            request=request,
            accepted_cycle=cycle,
            source_ready_0=bool(request.src_state_0),
            source_ready_1=bool(request.src_state_1),
        )
        self.entries[request.uid] = entry
        self.accepted_order.append(request.uid)
        return entry

    def apply_wakeup(
        self, pdest: int, rf_wen: int = 1, *, cancelled: bool = False
    ) -> list[int]:
        """Resolve matching pending sources; return affected UIDs."""
        affected: list[int] = []
        if cancelled or not rf_wen:
            return affected
        for uid, entry in self.entries.items():
            if entry.completed or entry.cancelled:
                continue
            req = entry.request
            changed = False
            if not entry.source_ready_0 and req.src_type_0 == 1 and req.psrc_0 == pdest:
                entry.source_ready_0 = True
                changed = True
            if not entry.source_ready_1 and req.src_type_1 == 1 and req.psrc_1 == pdest:
                entry.source_ready_1 = True
                changed = True
            if changed:
                affected.append(uid)
        return affected

    def is_ready(self, uid: int) -> bool:
        entry = self.entries[uid]
        return (
            not entry.issued
            and not entry.completed
            and not entry.cancelled
            and entry.source_ready_0
            and entry.source_ready_1
        )

    def ready_uids(self) -> list[int]:
        return [uid for uid in self.accepted_order if self.is_ready(uid)]

    def mark_issued(self, uid: int) -> None:
        entry = self.entries[uid]
        if entry.completed or entry.cancelled:
            raise AssertionError(f"cannot issue settled uid {uid}")
        entry.issued = True
        entry.issue_count += 1
        self.issued_order.append(uid)

    def fail(self, uid: int) -> None:
        entry = self.entries[uid]
        entry.issued = False

    def complete(self, uid: int) -> None:
        entry = self.entries[uid]
        entry.completed = True
        entry.issued = False

    def cancel(self, uids: list[int]) -> None:
        for uid in uids:
            self.entries[uid].cancelled = True
            self.entries[uid].issued = False
            self.cancelled.add(uid)

    def outstanding(self) -> list[int]:
        return [
            uid
            for uid in self.accepted_order
            if not self.entries[uid].completed and not self.entries[uid].cancelled
        ]

    @staticmethod
    def expected_data_source(src_type: int, psrc: int) -> int:
        if src_type == SRC_IMM:
            return DATA_IMM
        if src_type == 1 and psrc == 0:
            return DATA_ZERO
        return DATA_REG

    @classmethod
    def expected_issue_fields(cls, request: IssueRequest) -> dict:
        return {
            "rob_flag": request.rob_flag,
            "rob_value": request.effective_rob_value,
            "rob_is_former": request.rob_is_former,
            "chanel_idx": request.chanel_idx,
            "fu_type": request.fu_type,
            "pdest": request.effective_pdest,
            "rf_wen": request.rf_wen,
            "data_source_0": cls.expected_data_source(
                request.src_type_0, request.psrc_0
            ),
            "data_source_1": cls.expected_data_source(
                request.src_type_1, request.psrc_1
            ),
            "fu_op_type": request.fu_op_type,
            "sel_imm": request.sel_imm,
            "imm": request.imm,
            "psrc_0": request.psrc_0,
            "psrc_1": request.psrc_1,
        }
