"""Transaction types and legal encodings for IssueQueueAluMul."""

from dataclasses import dataclass, replace


FU_ALU = 1 << 6
FU_MUL = 1 << 7

SRC_IMM = 0
SRC_XP = 1

DATA_ZERO = 0
DATA_REG = 8
DATA_IMM = 4


@dataclass(frozen=True)
class IssueRequest:
    """One integer ALU/MUL micro-operation offered to the issue queue."""

    uid: int
    kind: int = 0  # 0 = ALU, 1 = MUL
    fu_op_type: int = 0
    rf_wen: int = 1
    sel_imm: int = 0
    imm: int = 0
    rob_flag: int = 0
    rob_value: int | None = None
    rob_is_former: int = 0
    chanel_idx: int = 0
    psrc_0: int = 1
    psrc_1: int = 2
    pdest: int | None = None
    src_type_0: int = SRC_XP
    src_type_1: int = SRC_XP
    src_state_0: int = 1
    src_state_1: int = 1
    src_load_dependency_0: tuple[int, int, int] = (0, 0, 0)
    src_load_dependency_1: tuple[int, int, int] = (0, 0, 0)
    use_reg_cache_0: int = 0
    use_reg_cache_1: int = 0
    reg_cache_idx_0: int = 0
    reg_cache_idx_1: int = 0

    @property
    def fu_type(self) -> int:
        return FU_MUL if self.kind else FU_ALU

    @property
    def effective_rob_value(self) -> int:
        return self.uid & 0xFF if self.rob_value is None else self.rob_value

    @property
    def effective_pdest(self) -> int:
        return (self.uid + 1) & 0xFF if self.pdest is None else self.pdest

    @property
    def source_route(self) -> int:
        """Return 0/1/2 for zero/imm/reg on source 0."""
        if self.src_type_0 == SRC_IMM:
            return 1
        if self.src_type_0 == SRC_XP and self.psrc_0 == 0:
            return 0
        return 2

    def with_fields(self, **changes) -> "IssueRequest":
        return replace(self, **changes)

    def __post_init__(self):
        checks = (
            ("uid", self.uid, 0, 0xFF),
            ("kind", self.kind, 0, 1),
            ("fu_op_type", self.fu_op_type, 0, 0xFFF),
            ("rf_wen", self.rf_wen, 0, 1),
            ("sel_imm", self.sel_imm, 0, 0xF),
            ("imm", self.imm, 0, 0xFFFFFFFF),
            ("rob_flag", self.rob_flag, 0, 1),
            ("rob_value", self.effective_rob_value, 0, 0xFF),
            ("rob_is_former", self.rob_is_former, 0, 1),
            ("chanel_idx", self.chanel_idx, 0, 0x7),
            ("psrc_0", self.psrc_0, 0, 0xFF),
            ("psrc_1", self.psrc_1, 0, 0xFF),
            ("pdest", self.effective_pdest, 0, 0xFF),
            ("src_type_0", self.src_type_0, 0, 1),
            ("src_type_1", self.src_type_1, 0, 1),
            ("src_state_0", self.src_state_0, 0, 1),
            ("src_state_1", self.src_state_1, 0, 1),
            ("use_reg_cache_0", self.use_reg_cache_0, 0, 1),
            ("use_reg_cache_1", self.use_reg_cache_1, 0, 1),
            ("reg_cache_idx_0", self.reg_cache_idx_0, 0, 0x3F),
            ("reg_cache_idx_1", self.reg_cache_idx_1, 0, 0x3F),
        )
        for name, value, low, high in checks:
            if not isinstance(value, int) or not low <= value <= high:
                raise ValueError(
                    f"{name}={value!r} is outside legal range [{low}, {high}]"
                )
        for src_idx, deps in enumerate(
            (self.src_load_dependency_0, self.src_load_dependency_1)
        ):
            if len(deps) != 3:
                raise ValueError(
                    f"src_load_dependency_{src_idx} must contain three lanes"
                )
            for lane, dep in enumerate(deps):
                if not isinstance(dep, int) or not 0 <= dep <= 3:
                    raise ValueError(
                        f"src_load_dependency_{src_idx}_{lane}={dep!r} "
                        "is outside legal range [0, 3]"
                    )


@dataclass(frozen=True)
class StepObservation:
    """All externally visible state around one rising edge."""

    cycle: int
    pre: dict[str, int]
    post: dict[str, int]
    inputs: dict[str, int]

    @property
    def accepted(self) -> bool:
        return bool(self.pre["enqReady"]) and not bool(self.inputs["flush_valid"])

    def accepted_on(self, port: int) -> bool:
        return self.accepted and bool(self.inputs[f"enq{port}_valid"])

    @property
    def deq_valid(self) -> bool:
        return bool(self.post["deq_valid"])

    @property
    def wakeup_valid(self) -> bool:
        return bool(self.post["wakeup_valid"])


@dataclass(frozen=True)
class IssueResponse:
    """A snapshot of one valid dequeue response."""

    cycle: int
    uid: int | None
    rob_flag: int
    rob_value: int
    rob_is_former: int
    chanel_idx: int
    fu_type: int
    pdest: int
    rf_wen: int
    data_source_0: int
    data_source_1: int
    exu_source_0: int
    exu_source_1: int
    load_dependency_0: int
    load_dependency_1: int
    load_dependency_2: int
    fu_op_type: int
    sel_imm: int
    imm: int
    psrc_0: int
    psrc_1: int

    @classmethod
    def from_snapshot(cls, cycle: int, snapshot: dict[str, int], uid: int | None = None):
        return cls(
            cycle=cycle,
            uid=uid,
            rob_flag=snapshot["deq_robIdx_flag"],
            rob_value=snapshot["deq_robIdx_value"],
            rob_is_former=snapshot["deq_robIdx_isFormer"],
            chanel_idx=snapshot["deq_chanelIdx"],
            fu_type=snapshot["deq_fuType"],
            pdest=snapshot["deq_pdest"],
            rf_wen=snapshot["deq_rfWen"],
            data_source_0=snapshot["deq_dataSource_0"],
            data_source_1=snapshot["deq_dataSource_1"],
            exu_source_0=snapshot["deq_exuSource_0"],
            exu_source_1=snapshot["deq_exuSource_1"],
            load_dependency_0=snapshot["deq_loadDependency_0"],
            load_dependency_1=snapshot["deq_loadDependency_1"],
            load_dependency_2=snapshot["deq_loadDependency_2"],
            fu_op_type=snapshot["og1_fuOpType"],
            sel_imm=snapshot["og1_selImm"],
            imm=snapshot["og1_imm"],
            psrc_0=snapshot["og1_psrc_0"],
            psrc_1=snapshot["og1_psrc_1"],
        )


def expected_response_fields(req: IssueRequest) -> dict:
    """Independent expected fields from an accepted request snapshot."""
    return {
        "rob_flag": req.rob_flag,
        "rob_value": req.effective_rob_value,
        "rob_is_former": req.rob_is_former,
        "chanel_idx": req.chanel_idx,
        "fu_type": req.fu_type,
        "pdest": req.effective_pdest,
        "rf_wen": req.rf_wen,
        "fu_op_type": req.fu_op_type,
        "sel_imm": req.sel_imm,
        "imm": req.imm,
        "psrc_0": req.psrc_0,
        "psrc_1": req.psrc_1,
    }
