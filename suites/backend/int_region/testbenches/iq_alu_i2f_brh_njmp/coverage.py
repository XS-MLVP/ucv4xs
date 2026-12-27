"""Functional coverage definitions for IssueQueueAluI2fBrhNjmp.

Each formal group uses Toffee CoverGroupDef/CoverPointDef and keeps default
capture=True so RunToffee reports the real sampled bins. Point and cross
descriptions start with the checkpoint IDs from the verification spec.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


RESET_DEF = CoverGroupDef(
    "issueq_reset",
    (
        CoverPointDef(
            "reset_case",
            {
                "idle_state_zero": Bin.values("idle_state_zero"),
                "enq_ready_sequence": Bin.values("enq_ready_sequence"),
                "recovered_enqueue_issue": Bin.values("recovered_enqueue_issue"),
            },
            description="[CK-RESET] observed reset/idle state, ready release sequence and recovery",
        ),
    ),
    description="FG-RESET: reset and idle behavior",
)
RESET_COV = RESET_DEF.instantiate("IssueQueueAluI2fBrhNjmp.reset")


ENQ_ACCEPT_DEF = CoverGroupDef(
    "issueq_enq_accept",
    (
        CoverPointDef(
            "enq_port",
            {
                "port0": Bin.values("port0"),
                "port1": Bin.values("port1"),
            },
            description="[CK-ENQ-ACCEPT] accepted enqueue port identity",
        ),
        CoverPointDef(
            "enq_futype",
            {
                "alu": Bin.values("alu"),
                "i2f": Bin.values("i2f"),
                "brh": Bin.values("brh"),
                "njmp": Bin.values("njmp"),
            },
            description="[CK-ENQ-ACCEPT] accepted enqueue functional-unit type",
        ),
    ),
    description="FG-ENQUEUE: accepted transactions and payload types",
)
ENQ_ACCEPT_COV = ENQ_ACCEPT_DEF.instantiate("IssueQueueAluI2fBrhNjmp.enq_accept")


ENQ_SHARED_READY_DEF = CoverGroupDef(
    "issueq_enq_shared_ready",
    (
        CoverPointDef(
            "request_mode",
            {
                "port0": Bin.values("port0"),
                "port1": Bin.values("port1"),
                "both": Bin.values("both"),
            },
            description="[CK-ENQ-SHARED-READY] requested enqueue port combination",
        ),
        CoverPointDef(
            "ready_state",
            {
                "high": Bin.values("high"),
                "low": Bin.values("low"),
            },
            description="[CK-ENQ-SHARED-READY] observed shared io_enq_0_ready state",
        ),
    ),
    (
        CrossDef(
            "request_mode_x_ready",
            ("request_mode", "ready_state"),
            description="[CK-ENQ-SHARED-READY] every request combination under ready high and low",
        ),
    ),
    description="FG-ENQUEUE: shared ready acceptance and rejection",
)
ENQ_SHARED_READY_COV = ENQ_SHARED_READY_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.enq_shared_ready"
)


ENQ_BACKPRESSURE_DEF = CoverGroupDef(
    "issueq_enq_backpressure",
    (
        CoverPointDef(
            "bp_action",
            {
                "reject_while_valid": Bin.values("reject_while_valid"),
                "hold_valid": Bin.values("hold_valid"),
                "accept_after_resume": Bin.values("accept_after_resume"),
            },
            description="[CK-ENQ-BACKPRESSURE] observed rejection, hold and resume acceptance",
        ),
        CoverPointDef(
            "bp_futype",
            {
                "alu": Bin.values("alu"),
                "i2f": Bin.values("i2f"),
                "brh": Bin.values("brh"),
                "njmp": Bin.values("njmp"),
            },
            description="[CK-ENQ-BACKPRESSURE] functional-unit type exercising backpressure",
        ),
    ),
    description="FG-ENQUEUE: enqueue backpressure behavior",
)
ENQ_BACKPRESSURE_COV = ENQ_BACKPRESSURE_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.enq_backpressure"
)


ENQ_FLUSH_GATE_DEF = CoverGroupDef(
    "issueq_enq_flush_gate",
    (
        CoverPointDef(
            "flush_case",
            {
                "flush_blocks_enq": Bin.values("flush_blocks_enq"),
                "flush_low_accepts_enq": Bin.values("flush_low_accepts_enq"),
            },
            description="[CK-ENQ-FLUSH-GATE] flush-gated enqueue versus non-flush control",
        ),
        CoverPointDef(
            "flush_futype",
            {
                "alu": Bin.values("alu"),
                "i2f": Bin.values("i2f"),
                "brh": Bin.values("brh"),
                "njmp": Bin.values("njmp"),
            },
            description="[CK-ENQ-FLUSH-GATE] functional-unit type on flush-gated enqueue",
        ),
    ),
    description="FG-ENQUEUE: flush suppresses enqueue",
)
ENQ_FLUSH_GATE_COV = ENQ_FLUSH_GATE_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.enq_flush_gate"
)


ENQ_TRANSITION_DEF = CoverGroupDef(
    "issueq_enq_transition",
    (
        CoverPointDef(
            "burst_length",
            {
                "one": Bin.values("one"),
                "two": Bin.values("two"),
                "above_two": Bin.values("above_two"),
            },
            description="[CK-ENQ-TRANSITION] continuous enqueue burst length class",
        ),
        CoverPointDef(
            "pool_path",
            {
                "enq_only": Bin.values("enq_only"),
                "through_simple": Bin.values("through_simple"),
                "through_complex": Bin.values("through_complex"),
            },
            description="[CK-ENQ-TRANSITION] observed entry pool migration path",
        ),
    ),
    description="FG-ENQUEUE: multi-entry migration",
)
ENQ_TRANSITION_COV = ENQ_TRANSITION_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.enq_transition"
)


ISSUE_CANISSUE_DEF = CoverGroupDef(
    "issueq_issue_canissue",
    (
        CoverPointDef(
            "canissue_case",
            {
                "src_busy_blocked": Bin.values("src_busy_blocked"),
                "wakeup_issued": Bin.values("wakeup_issued"),
                "busy_mask_blocked": Bin.values("busy_mask_blocked"),
                "flush_blocked": Bin.values("flush_blocked"),
                "issued_blocked": Bin.values("issued_blocked"),
            },
            description="[CK-ISSUE-CANISSUE] eligibility block reasons and wakeup-to-issue path",
        ),
    ),
    description="FG-ISSUE-SELECTION: canIssue gating",
)
ISSUE_CANISSUE_COV = ISSUE_CANISSUE_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.issue_canissue"
)


ISSUE_FUTYPE_SPLIT_DEF = CoverGroupDef(
    "issueq_issue_futype_split",
    (
        CoverPointDef(
            "issued_futype",
            {
                "deq0_alu": Bin.values("deq0_alu"),
                "deq0_i2f": Bin.values("deq0_i2f"),
                "deq1_brh": Bin.values("deq1_brh"),
                "deq1_njmp": Bin.values("deq1_njmp"),
            },
            description="[CK-ISSUE-FUTYPE-SPLIT] functional-unit type observed on its legal deq port",
        ),
        CoverPointDef(
            "deq_port",
            {
                "deq0": Bin.values("deq0"),
                "deq1": Bin.values("deq1"),
            },
            description="[CK-ISSUE-FUTYPE-SPLIT] active dequeue port identity",
        ),
    ),
    description="FG-ISSUE-SELECTION: FuType-to-port split",
)
ISSUE_FUTYPE_SPLIT_COV = ISSUE_FUTYPE_SPLIT_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.issue_futype_split"
)


ISSUE_PRIORITY_AGE_DEF = CoverGroupDef(
    "issueq_issue_priority_age",
    (
        CoverPointDef(
            "priority_case",
            {
                "complex_over_simple": Bin.values("complex_over_simple"),
                "simple_over_enq": Bin.values("simple_over_enq"),
                "oldest_same_pool": Bin.values("oldest_same_pool"),
                "dual_port_independent": Bin.values("dual_port_independent"),
            },
            description="[CK-ISSUE-PRIORITY-AGE] pool priority, oldest choice and independent port filtering",
        ),
    ),
    description="FG-ISSUE-SELECTION: age and class priority",
)
ISSUE_PRIORITY_AGE_COV = ISSUE_PRIORITY_AGE_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.issue_priority_age"
)


ISSUE_ONCE_RESP_DEF = CoverGroupDef(
    "issueq_issue_once_resp",
    (
        CoverPointDef(
            "lifecycle_event",
            {
                "issued_once": Bin.values("issued_once"),
                "no_dup_while_issued": Bin.values("no_dup_while_issued"),
                "og0_failed_retry": Bin.values("og0_failed_retry"),
                "og1_final_success_clear": Bin.values("og1_final_success_clear"),
                "og1_final_zero_hold": Bin.values("og1_final_zero_hold"),
            },
            description="[CK-ISSUE-ONCE, CK-RESP-OG0-OG1] entry issue, retry and final-response lifecycle",
        ),
        CoverPointDef(
            "resp_port",
            {
                "deq0": Bin.values("deq0"),
                "deq1": Bin.values("deq1"),
            },
            description="[CK-RESP-OG0-OG1] response channel associated with the deq port",
        ),
    ),
    description="FG-ISSUE-SELECTION + FG-COMPLETION-CANCEL: issue-once and responses",
)
ISSUE_ONCE_RESP_COV = ISSUE_ONCE_RESP_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.issue_once_resp"
)


ISSUE_DUAL_DEF = CoverGroupDef(
    "issueq_issue_dual",
    (
        CoverPointDef(
            "dual_mode",
            {
                "both_ports_same_cycle": Bin.values("both_ports_same_cycle"),
                "only_deq0": Bin.values("only_deq0"),
                "only_deq1": Bin.values("only_deq1"),
            },
            description="[CK-ISSUE-DUAL] simultaneous dual-port issue and one-sided issue",
        ),
    ),
    description="FG-ISSUE-SELECTION: dual issue",
)
ISSUE_DUAL_COV = ISSUE_DUAL_DEF.instantiate("IssueQueueAluI2fBrhNjmp.issue_dual")


VALID_CNT_DEF = CoverGroupDef(
    "issueq_valid_cnt",
    (
        CoverPointDef(
            "cnt_scenario",
            {
                "empty_zero": Bin.values("empty_zero"),
                "single_alu": Bin.values("single_alu"),
                "single_i2f": Bin.values("single_i2f"),
                "single_brh": Bin.values("single_brh"),
                "single_njmp": Bin.values("single_njmp"),
                "multi_mixed": Bin.values("multi_mixed"),
                "issued_adjusted": Bin.values("issued_adjusted"),
                "same_cycle_issue": Bin.values("same_cycle_issue"),
            },
            description="[CK-VALIDCNT] queue occupancy and issued/final-response counting scenarios",
        ),
        CoverPointDef(
            "cnt_relation",
            {
                "deq0_zero": Bin.values("deq0_zero"),
                "deq0_nonzero": Bin.values("deq0_nonzero"),
                "deq1_zero": Bin.values("deq1_zero"),
                "deq1_nonzero": Bin.values("deq1_nonzero"),
            },
            description="[CK-VALIDCNT] observed zero/nonzero valid count per deq port",
        ),
    ),
    description="FG-ISSUE-SELECTION: validCntDeqVec",
)
VALID_CNT_COV = VALID_CNT_DEF.instantiate("IssueQueueAluI2fBrhNjmp.valid_cnt")


FLUSH_DEF = CoverGroupDef(
    "issueq_flush",
    (
        CoverPointDef(
            "flush_case",
            {
                "level1_exact_match": Bin.values("level1_exact_match"),
                "level0_order_match": Bin.values("level0_order_match"),
                "unmatched_kept": Bin.values("unmatched_kept"),
            },
            description="[CK-FLUSH] level-1 exact match, level-0 order match and unmatched retention",
        ),
        CoverPointDef(
            "flush_depth",
            {
                "single_entry": Bin.values("single_entry"),
                "multi_entry": Bin.values("multi_entry"),
            },
            description="[CK-FLUSH] number of in-flight entries present at flush",
        ),
    ),
    description="FG-COMPLETION-CANCEL: redirection flush",
)
FLUSH_COV = FLUSH_DEF.instantiate("IssueQueueAluI2fBrhNjmp.flush")


CANCEL_DEF = CoverGroupDef(
    "issueq_cancel",
    (
        CoverPointDef(
            "cancel_case",
            {
                "ldcancel_blocks": Bin.values("ldcancel_blocks"),
                "ldcancel_recovers": Bin.values("ldcancel_recovers"),
                "og0cancel_blocks_bypass": Bin.values("og0cancel_blocks_bypass"),
                "og0cancel_control_issues": Bin.values("og0cancel_control_issues"),
            },
            description="[CK-CANCEL-LOAD, CK-CANCEL-OG0] load cancel and og0 cancel outcomes",
        ),
        CoverPointDef(
            "cancel_source",
            {
                "src0": Bin.values("src0"),
                "src1": Bin.values("src1"),
            },
            description="[CK-CANCEL-LOAD, CK-CANCEL-OG0] source operand index affected by cancel",
        ),
    ),
    description="FG-COMPLETION-CANCEL: load and og0 cancellation",
)
CANCEL_COV = CANCEL_DEF.instantiate("IssueQueueAluI2fBrhNjmp.cancel")


WAKEUP_SRC_DEF = CoverGroupDef(
    "issueq_wakeup_src",
    (
        CoverPointDef(
            "wakeup_path",
            {
                "iq_match": Bin.values("iq_match"),
                "iq_nomatch": Bin.values("iq_nomatch"),
                "iq_rfwen0": Bin.values("iq_rfwen0"),
                "wb_valid_match": Bin.values("wb_valid_match"),
                "wb_invalid": Bin.values("wb_invalid"),
                "nonint_blocked": Bin.values("nonint_blocked"),
            },
            description="[CK-WAKEUP-SRC] matching and non-matching WB/IQ wakeup paths",
        ),
        CoverPointDef(
            "src_index",
            {
                "src0": Bin.values("src0"),
                "src1": Bin.values("src1"),
            },
            description="[CK-WAKEUP-SRC] source operand index awakened",
        ),
    ),
    description="FG-WAKEUP-BUSY: source operand wakeup",
)
WAKEUP_SRC_COV = WAKEUP_SRC_DEF.instantiate("IssueQueueAluI2fBrhNjmp.wakeup_src")


BUSY_TABLE_DEF = CoverGroupDef(
    "issueq_busy_table",
    (
        CoverPointDef(
            "busy_futype",
            {
                "alu": Bin.values("alu"),
                "i2f": Bin.values("i2f"),
            },
            description="[CK-BUSYTABLE] functional-unit type checked against busy table",
        ),
        CoverPointDef(
            "busy_read_mode",
            {
                "bit3_set": Bin.values("bit3_set"),
                "other_bits_set": Bin.values("other_bits_set"),
                "all_zero": Bin.values("all_zero"),
            },
            description="[CK-BUSYTABLE] external fpWb busy-table read value class",
        ),
        CoverPointDef(
            "busy_write_event",
            {
                "write_shift_100": Bin.values("write_shift_100"),
                "write_shift_010": Bin.values("write_shift_010"),
                "write_shift_001": Bin.values("write_shift_001"),
                "og0_failed_clear": Bin.values("og0_failed_clear"),
                "write_read_bitmap_diff": Bin.values("write_read_bitmap_diff"),
            },
            description="[CK-BUSYTABLE] fpWb busy-table write shift, failed clear and bitmap comparison",
        ),
    ),
    (
        CrossDef(
            "busy_futype_x_read_mode",
            ("busy_futype", "busy_read_mode"),
            description="[CK-BUSYTABLE] alu/i2f response to each external busy-table read mode",
        ),
    ),
    description="FG-WAKEUP-BUSY: external and internal busy table",
)
BUSY_TABLE_COV = BUSY_TABLE_DEF.instantiate("IssueQueueAluI2fBrhNjmp.busy_table")


BUSYTABLE_I2F_DEF = CoverGroupDef(
    "issueq_busytable_i2f",
    (
        CoverPointDef(
            "busy_window",
            {
                "bit2_set": Bin.values("bit2_set"),
                "bit1_set": Bin.values("bit1_set"),
                "bit0_set": Bin.values("bit0_set"),
                "cleared": Bin.values("cleared"),
                "nofp_no_set": Bin.values("nofp_no_set"),
            },
            description="[CK-BUSYTABLE-I2F] 3-bit busyTableI2F window positions and fpWen=0 control",
        ),
    ),
    description="FG-WAKEUP-BUSY: busyTableI2F shift window",
)
BUSYTABLE_I2F_COV = BUSYTABLE_I2F_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.busytable_i2f"
)


WAKEUP_TO_IQ_DEF = CoverGroupDef(
    "issueq_wakeup_to_iq",
    (
        CoverPointDef(
            "wakeup_kind",
            {
                "alu_lat0": Bin.values("alu_lat0"),
                "i2f_lat3": Bin.values("i2f_lat3"),
                "rfwen0_no_wakeup": Bin.values("rfwen0_no_wakeup"),
                "cancel_flush": Bin.values("cancel_flush"),
                "cancel_ldcancel": Bin.values("cancel_ldcancel"),
                "cancel_og0fail": Bin.values("cancel_og0fail"),
            },
            description="[CK-WAKEUP-TO-IQ] alu/i2f wakeup paths, rfWen=0 control and cancel cases",
        ),
        CoverPointDef(
            "pdest_kind",
            {
                "nonzero": Bin.values("nonzero"),
                "zero": Bin.values("zero"),
            },
            description="[CK-WAKEUP-TO-IQ] destination register class on issued wakeup",
        ),
    ),
    description="FG-WAKEUP-BUSY: wakeupToIQ generation",
)
WAKEUP_TO_IQ_COV = WAKEUP_TO_IQ_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.wakeup_to_iq"
)


OUT_PAYLOAD_DEF = CoverGroupDef(
    "issueq_out_payload",
    (
        CoverPointDef(
            "payload_kind",
            {
                "deq0_alu": Bin.values("deq0_alu"),
                "deq0_i2f": Bin.values("deq0_i2f"),
                "deq1_brh": Bin.values("deq1_brh"),
                "deq1_njmp": Bin.values("deq1_njmp"),
            },
            description="[CK-OUT-PAYLOAD] observed dequeue payload kind",
        ),
        CoverPointDef(
            "payload_channel",
            {
                "deqdelay": Bin.values("deqdelay"),
                "og1payload": Bin.values("og1payload"),
            },
            description="[CK-OUT-PAYLOAD] observed deqDelay or deqOg1Payload channel",
        ),
    ),
    (
        CrossDef(
            "payload_kind_x_channel",
            ("payload_kind", "payload_channel"),
            description="[CK-OUT-PAYLOAD] all legal payload kinds on both output channels",
        ),
    ),
    description="FG-OUTPUT-PAYLOAD: deqDelay and deqOg1Payload",
)
OUT_PAYLOAD_COV = OUT_PAYLOAD_DEF.instantiate(
    "IssueQueueAluI2fBrhNjmp.out_payload"
)


ALL_COVERAGE_GROUPS = (
    RESET_COV,
    ENQ_ACCEPT_COV,
    ENQ_SHARED_READY_COV,
    ENQ_BACKPRESSURE_COV,
    ENQ_FLUSH_GATE_COV,
    ENQ_TRANSITION_COV,
    ISSUE_CANISSUE_COV,
    ISSUE_FUTYPE_SPLIT_COV,
    ISSUE_PRIORITY_AGE_COV,
    ISSUE_ONCE_RESP_COV,
    ISSUE_DUAL_COV,
    VALID_CNT_COV,
    FLUSH_COV,
    CANCEL_COV,
    WAKEUP_SRC_COV,
    BUSY_TABLE_COV,
    BUSYTABLE_I2F_COV,
    WAKEUP_TO_IQ_COV,
    OUT_PAYLOAD_COV,
)


def sample_reset(reset_case, metadata=None):
    RESET_COV.sample({"reset_case": reset_case}, metadata=metadata, details=False)


def sample_enq_accept(enq_port, enq_futype, metadata=None):
    ENQ_ACCEPT_COV.sample(
        {"enq_port": enq_port, "enq_futype": enq_futype},
        metadata=metadata,
        details=False,
    )


def sample_enq_shared_ready(request_mode, ready_state, metadata=None):
    ENQ_SHARED_READY_COV.sample(
        {"request_mode": request_mode, "ready_state": ready_state},
        metadata=metadata,
        details=False,
    )


def sample_enq_backpressure(bp_action, bp_futype, metadata=None):
    ENQ_BACKPRESSURE_COV.sample(
        {"bp_action": bp_action, "bp_futype": bp_futype},
        metadata=metadata,
        details=False,
    )


def sample_enq_flush_gate(flush_case, flush_futype, metadata=None):
    ENQ_FLUSH_GATE_COV.sample(
        {"flush_case": flush_case, "flush_futype": flush_futype},
        metadata=metadata,
        details=False,
    )


def sample_enq_transition(burst_length, pool_path, metadata=None):
    ENQ_TRANSITION_COV.sample(
        {"burst_length": burst_length, "pool_path": pool_path},
        metadata=metadata,
        details=False,
    )


def sample_issue_canissue(canissue_case, metadata=None):
    ISSUE_CANISSUE_COV.sample(
        {"canissue_case": canissue_case}, metadata=metadata, details=False
    )


def sample_issue_futype_split(issued_futype, deq_port, metadata=None):
    ISSUE_FUTYPE_SPLIT_COV.sample(
        {"issued_futype": issued_futype, "deq_port": deq_port},
        metadata=metadata,
        details=False,
    )


def sample_issue_priority_age(priority_case, metadata=None):
    ISSUE_PRIORITY_AGE_COV.sample(
        {"priority_case": priority_case}, metadata=metadata, details=False
    )


def sample_issue_once_resp(lifecycle_event, resp_port, metadata=None):
    ISSUE_ONCE_RESP_COV.sample(
        {"lifecycle_event": lifecycle_event, "resp_port": resp_port},
        metadata=metadata,
        details=False,
    )


def sample_issue_dual(dual_mode, metadata=None):
    ISSUE_DUAL_COV.sample({"dual_mode": dual_mode}, metadata=metadata, details=False)


def sample_valid_cnt(cnt_scenario, cnt_relation, metadata=None):
    VALID_CNT_COV.sample(
        {"cnt_scenario": cnt_scenario, "cnt_relation": cnt_relation},
        metadata=metadata,
        details=False,
    )


def sample_flush(flush_case, flush_depth, metadata=None):
    FLUSH_COV.sample(
        {"flush_case": flush_case, "flush_depth": flush_depth},
        metadata=metadata,
        details=False,
    )


def sample_cancel(cancel_case, cancel_source, metadata=None):
    CANCEL_COV.sample(
        {"cancel_case": cancel_case, "cancel_source": cancel_source},
        metadata=metadata,
        details=False,
    )


def sample_wakeup_src(wakeup_path, src_index, metadata=None):
    WAKEUP_SRC_COV.sample(
        {"wakeup_path": wakeup_path, "src_index": src_index},
        metadata=metadata,
        details=False,
    )


def sample_busy_table(busy_futype, busy_read_mode, busy_write_event, metadata=None):
    BUSY_TABLE_COV.sample(
        {
            "busy_futype": busy_futype,
            "busy_read_mode": busy_read_mode,
            "busy_write_event": busy_write_event,
        },
        metadata=metadata,
        details=False,
    )


def sample_busytable_i2f(busy_window, metadata=None):
    BUSYTABLE_I2F_COV.sample(
        {"busy_window": busy_window}, metadata=metadata, details=False
    )


def sample_wakeup_to_iq(wakeup_kind, pdest_kind, metadata=None):
    WAKEUP_TO_IQ_COV.sample(
        {"wakeup_kind": wakeup_kind, "pdest_kind": pdest_kind},
        metadata=metadata,
        details=False,
    )


def sample_out_payload(payload_kind, payload_channel, metadata=None):
    OUT_PAYLOAD_COV.sample(
        {"payload_kind": payload_kind, "payload_channel": payload_channel},
        metadata=metadata,
        details=False,
    )
