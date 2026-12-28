"""Independent expected values for IssueQueueAluDivBrhNjmp transactions."""

from dataclasses import dataclass, field

from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.transactions import FU_ALU, FU_BRH, FU_DIV, FU_NJMP, Uop


def expected_port(fu_type):
    """FuType-to-issue-port map from the declared instance contract."""
    if fu_type in (FU_ALU, FU_DIV):
        return 0
    if fu_type in (FU_BRH, FU_NJMP):
        return 1
    raise ValueError(f"unsupported fu_type {fu_type:#x}")


def expected_payload(uop: Uop, port):
    """Expected fields actually exported on the selected issue port."""
    expected = {
        "rob": uop.rob,
        "fu_type": uop.fu_type,
        "chanelIdx": uop.chan,
        "fuOpType": uop.fu_op_type,
        "selImm": uop.sel_imm,
        "psrc_0": uop.psrc_0,
        "psrc_1": uop.psrc_1,
    }
    if port == 0:
        expected.update(
            {
                "imm": uop.imm,
                "rfWen": uop.rf_wen,
                "pdest": uop.pdest,
            }
        )
    elif port == 1:
        # Port 1 exports a 20-bit immediate.  The upper 12 input bits are a
        # known observation boundary, not permission to narrow the input spec.
        expected.update(
            {
                "imm": uop.imm & 0xFFFFF,
                "isRVC": uop.is_rvc,
                "predTaken": uop.pred_taken,
                "rasAction": uop.ras_action,
                "ftqIdx_flag": uop.ftq_flag,
                "ftqIdx_value": uop.ftq_value,
                "ftqOffset": uop.ftq_offset,
            }
        )
    else:
        raise ValueError(f"invalid issue port {port}")
    return expected


@dataclass
class OutstandingModel:
    """Identity-only bookkeeping independent of DUT internal state."""

    accepted: dict = field(default_factory=dict)
    issued_counts: dict = field(default_factory=dict)
    completed: set = field(default_factory=set)
    cancelled: set = field(default_factory=set)

    def accept(self, uop: Uop):
        if uop.rob in self.accepted or uop.rob in self.completed:
            raise ValueError(f"ROB identity {uop.rob} is not unique")
        self.accepted[uop.rob] = uop
        self.issued_counts.setdefault(uop.rob, 0)

    def record_issue(self, rob):
        if rob not in self.accepted:
            raise AssertionError(f"unexpected issue identity ROB {rob}")
        self.issued_counts[rob] += 1

    def retire(self, rob):
        if rob not in self.accepted:
            raise AssertionError(f"retire for unknown ROB {rob}")
        self.accepted.pop(rob)
        self.completed.add(rob)

    def cancel(self, rob):
        if rob not in self.accepted:
            raise AssertionError(f"cancel for unknown ROB {rob}")
        self.accepted.pop(rob)
        self.cancelled.add(rob)

    @property
    def outstanding(self):
        return frozenset(self.accepted)
