"""Independent expected-value helpers for IssueQueueAluCsrFenceLinkBrhNjmp."""

FU_JMP = 1 << 0
FU_LINK = 1 << 1
FU_BRH = 1 << 2
FU_CSR = 1 << 5
FU_ALU = 1 << 6
FU_FENCE = 1 << 9

PORT0_FU_TYPES = frozenset({FU_ALU, FU_CSR, FU_FENCE, FU_LINK})
PORT1_FU_TYPES = frozenset({FU_BRH, FU_JMP})

DATA_SOURCE_ZERO = 0
DATA_SOURCE_BYPASS = 1
DATA_SOURCE_IQ_WAKEUP = 2
DATA_SOURCE_REG = 4
DATA_SOURCE_IMM = 8


def _initial_data_source(src_type, psrc):
    """Project the top-level enqueue data-source encoding for one operand."""
    if (src_type & 1) and psrc == 0:
        return DATA_SOURCE_ZERO
    if src_type == 0:
        return DATA_SOURCE_REG
    return DATA_SOURCE_IMM


def expected_deq_port(fu_type):
    """Return the single legal dequeue port for one-hot fu_type."""
    if fu_type in PORT0_FU_TYPES:
        return 0
    if fu_type in PORT1_FU_TYPES:
        return 1
    raise ValueError(f"unsupported fu_type {fu_type:#x}")


def expected_port0_payload(
    tx,
    *,
    data_source_0=None,
    data_source_1=None,
    load_dependency_0=None,
    load_dependency_1=None,
    load_dependency_2=None,
):
    """Independent port-0 payload projection from the accepted enqueue input."""
    ds0 = (
        _initial_data_source(tx.src_type_0, tx.psrc_0)
        if data_source_0 is None
        else data_source_0
    )
    ds1 = (
        _initial_data_source(tx.src_type_1, tx.psrc_1)
        if data_source_1 is None
        else data_source_1
    )
    ld0 = 0 if load_dependency_0 is None else load_dependency_0
    ld1 = 0 if load_dependency_1 is None else load_dependency_1
    ld2 = 0 if load_dependency_2 is None else load_dependency_2
    return {
        "fu_type": tx.fu_type,
        "rob_flag": int(tx.rob_flag),
        "rob_value": tx.rob_value,
        "rob_is_former": int(tx.rob_is_former),
        "channel": tx.channel_idx,
        "rf_wen": int(tx.rf_wen),
        "pdest": tx.pdest,
        "ftq_flag": int(tx.ftq_flag),
        "ftq_value": tx.ftq_value,
        "ftq_offset": tx.ftq_offset,
        "data_source_0": ds0,
        "data_source_1": ds1,
        "exu_source_0": 0,
        "exu_source_1": 0,
        "load_dependency_0": ld0,
        "load_dependency_1": ld1,
        "load_dependency_2": ld2,
        "is_rvc": int(tx.is_rvc),
        "fu_op_type": tx.fu_op_type,
        "sel_imm": tx.sel_imm,
        "imm": tx.imm & 0xFFFFFFFF,
        "psrc_0": tx.psrc_0,
        "psrc_1": tx.psrc_1,
    }


def expected_port1_payload(
    tx,
    *,
    data_source_0=None,
    data_source_1=None,
    load_dependency_0=None,
    load_dependency_1=None,
    load_dependency_2=None,
):
    """Independent port-1 payload projection, including 20-bit imm output."""
    ds0 = (
        _initial_data_source(tx.src_type_0, tx.psrc_0)
        if data_source_0 is None
        else data_source_0
    )
    ds1 = (
        _initial_data_source(tx.src_type_1, tx.psrc_1)
        if data_source_1 is None
        else data_source_1
    )
    ld0 = 0 if load_dependency_0 is None else load_dependency_0
    ld1 = 0 if load_dependency_1 is None else load_dependency_1
    ld2 = 0 if load_dependency_2 is None else load_dependency_2
    return {
        "fu_type": tx.fu_type,
        "rob_flag": int(tx.rob_flag),
        "rob_value": tx.rob_value,
        "rob_is_former": int(tx.rob_is_former),
        "channel": tx.channel_idx,
        "ftq_flag": int(tx.ftq_flag),
        "ftq_value": tx.ftq_value,
        "ftq_offset": tx.ftq_offset,
        "data_source_0": ds0,
        "data_source_1": ds1,
        "exu_source_0": 0,
        "exu_source_1": 0,
        "load_dependency_0": ld0,
        "load_dependency_1": ld1,
        "load_dependency_2": ld2,
        "is_rvc": int(tx.is_rvc),
        "pred_taken": int(tx.pred_taken),
        "fu_op_type": tx.fu_op_type,
        "sel_imm": tx.sel_imm,
        "imm": tx.imm & 0xFFFFF,
        "ras_action": tx.ras_action,
        "psrc_0": tx.psrc_0,
        "psrc_1": tx.psrc_1,
    }


def expected_wakeup(tx, *, replace_rc_idx):
    """Independent port-0 wakeup projection for one non-CSR dequeue."""
    if tx.fu_type == FU_CSR:
        raise ValueError("CSR normal dequeue does not enqueue a port-0 wakeup")
    return {
        "valid": 1,
        "rf_wen": int(tx.rf_wen),
        "pdest": tx.pdest,
        "load_dependency_0": 0,
        "load_dependency_1": 0,
        "load_dependency_2": 0,
        "is0lat": 1,
        "rc_dest": replace_rc_idx,
        "pdest_copies": tuple([tx.pdest] * 7),
        "rf_wen_copies": tuple([int(tx.rf_wen)] * 7),
        "load_dependency_copies": tuple([(0, 0, 0)] * 7),
    }
