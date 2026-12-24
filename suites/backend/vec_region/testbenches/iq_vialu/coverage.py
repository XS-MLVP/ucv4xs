"""Functional coverage model for the IssueQueueVialu native DUT.

The groups below follow the seven behavior families and the 22 checkpoints in
``docs/spec/design/IssueQueueVialu.md``.  Every cover point keeps its exact
checkpoint and requirement IDs in ``description`` so the batch review can map a
definition back to the accepted design contract.  The formal groups use one
sampling style only: a ``CoverGroupDef`` bound to real DUT pins on the rising
clock edge through ``bind(trigger=RisingEdge(clock), fields=..., strategy="auto")``.
Derived transaction attributes must be sampled from the monitor snapshot in the
environment stages; this module never reads private DUT state.

Deferred checkpoints (C-ENQ-OVERFLOW-OR, C-WAKEUP-MULTI-OR, C-BUSY-EXTERNAL,
C-RESP-WINDOW-EXTERNAL, C-BLOCKED-RESET) keep observational definitions only.
Their legal stimulus domains are still open in the specification, so a hit here
is not proof that the requirement was checked.

``SELFTEST_GROUP`` uses ``capture=False`` so an auxiliary sampling self-check
never mixes into the formal functional coverage report.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Execution, RisingEdge


def _bool_bins():
    return {"low": Bin.values(0), "high": Bin.values(1)}


def _count_bins():
    return {
        "count_0": Bin.values(0),
        "count_1": Bin.values(1),
        "count_2": Bin.values(2),
        "count_15": Bin.values(15),
        "count_16": Bin.values(16),
        "count_other": Bin.default(),
    }


def _delay_bins():
    return {
        "delay_0": Bin.values(0),
        "delay_1": Bin.values(1),
        "delay_2": Bin.values(2),
        "delay_3": Bin.values(3),
    }


def _latency_bins():
    return {
        "latency_0": Bin.values(0),
        "latency_1": Bin.values(1),
        "latency_2": Bin.values(2),
        "latency_3": Bin.values(3),
        "latency_7": Bin.values(7),
    }


def _source_bins():
    # ``bypassSource_0_idx`` is a 4-bit field that, for a single matched wakeup,
    # carries that physical source index (gp slots 0..8, fp/vp slots 0..6).
    # Values 9..15 only arise when two or more same-class sources match the same
    # psrc on one edge (bitwise-or combination).  That same-edge multi-match
    # domain is R-WAKEUP-MULTI-OR and stays deferred (legality not confirmed by
    # the writeback level), so it is not a required functional bin here.  Only
    # the reachable single-source indices 0..8 are enumerated.
    return Bin.array("source", 0, 8)


def _identity_bins():
    return {
        "id_0": Bin.values(0),
        "id_1": Bin.values(1),
        "id_2": Bin.values(2),
        "id_3": Bin.values(3),
    }


def _busy_guard_bins():
    mask = (1 << 23) | (1 << 25)
    return {
        "guard_none": Bin.masked(0, mask, width=32),
        "guard_fuType_bit23": Bin.masked(1 << 23, mask, width=32),
        "guard_fuType_bit25": Bin.masked(1 << 25, mask, width=32),
        "guard_fuType_both": Bin.masked(mask, mask, width=32),
    }


def _busy_read_bins():
    return {
        "read_all_zero": Bin.values(0),
        "read_nonzero": Bin.range(1, (1 << 12) - 1),
    }


def _busy_bits_bins():
    return {
        "bits_3": Bin.values(3),
        "bits_4": Bin.values(4),
        "bits_5": Bin.values(5),
        "bits_10": Bin.values(10),
    }


def _imm_bins():
    return {
        "imm_low_zero": Bin.values(0),
        "imm_low_one": Bin.values(1),
        "imm_low_15": Bin.values(15),
        "imm_low_31": Bin.values(31),
    }


ENQ_ADMIT_GROUP = CoverGroupDef(
    "enq_admit",
    (
        CoverPointDef(
            "enq0_offer",
            _bool_bins(),
            description=(
                "C-ENQ-ACCEPT/R-ENQ-ACCEPT: in_enq_0_valid offer sampled on the "
                "rising clock edge; legal acceptance requires in_flush_valid=0 and "
                "a free or transferring staging slot."
            ),
        ),
        CoverPointDef(
            "enq1_offer",
            _bool_bins(),
            description=(
                "C-ENQ-ACCEPT/R-ENQ-ACCEPT: in_enq_1_valid offer sampled on the "
                "rising clock edge under the same legal acceptance precondition."
            ),
        ),
        CoverPointDef(
            "flush_gate",
            _bool_bins(),
            description=(
                "C-ENQ-ACCEPT,C-FLUSH/R-ENQ-ACCEPT,R-FLUSH: in_flush_valid blocks "
                "a same-edge enqueue; observed on the real flush pin."
            ),
        ),
        CoverPointDef(
            "enq_transfer_occupancy",
            _count_bins(),
            description=(
                "C-ENQ-TRANSFER/R-ENQ-TRANSFER: out_validNum occupancy stays "
                "unchanged across a staging-to-fast transfer (2 staging + 14 fast)."
            ),
        ),
        CoverPointDef(
            "enq_imm_low5",
            _imm_bins(),
            description=(
                "C-ENQ-IMM-TRUNC/R-ENQ-IMM-TRUNC: out_deq_0_bits_imm[4:0] is the "
                "only observable imm field; high bits stay unproven."
            ),
        ),
        CoverPointDef(
            "enq_overflow_or",
            _bool_bins(),
            description=(
                "C-ENQ-OVERFLOW-OR/R-ENQ-OVERFLOW-OR: deferred observational "
                "definition; the legal producer domain for re-asserting an occupied "
                "staging slot is not confirmed, so no hit claims this requirement."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "enq_port_pair",
            ("enq0_offer", "enq1_offer"),
            goal=100.0,
            description=(
                "C-ENQ-ACCEPT/R-ENQ-ACCEPT: enq0/enq1 offer combination; the "
                "dual-port case is the S-ENQ-ACCEPT-DUAL crossing under "
                "in_flush_valid=0 and free staging slots."
            ),
        ),
    ),
    description=(
        "G-ENQ-ADMIT: staging acceptance, EnqPolicy transfer and count ownership. "
        "Observed objects: in_enq_0/1_*, in_flush_valid, out_validNum and "
        "out_deq_0_bits_imm."
    ),
)


WAKEUP_GROUP = CoverGroupDef(
    "wakeup",
    (
        CoverPointDef(
            "gp_wen",
            _bool_bins(),
            description=(
                "C-WAKEUP-READY/R-WAKEUP-SRCSTATE: gp wakeup wen sampled; a match "
                "sets the corresponding psrc ready on the next arbitration cycle."
            ),
        ),
        CoverPointDef(
            "fp_wen",
            _bool_bins(),
            description=(
                "C-WAKEUP-READY/R-WAKEUP-SRCSTATE: fp wakeup wen sampled on the "
                "real pin; matching pdest/psrc controls readiness."
            ),
        ),
        CoverPointDef(
            "v0_wen",
            _bool_bins(),
            description=(
                "C-WAKEUP-READY/R-WAKEUP-SRCSTATE: v0 wakeup wen sampled for the "
                "vector source readiness class."
            ),
        ),
        CoverPointDef(
            "vl_wen",
            _bool_bins(),
            description=(
                "C-WAKEUP-READY/R-WAKEUP-SRCSTATE: vl wakeup wen sampled for the "
                "vector-length source readiness class."
            ),
        ),
        CoverPointDef(
            "vp_wen",
            _bool_bins(),
            description=(
                "C-WAKEUP-READY/R-WAKEUP-SRCSTATE: vp wakeup wen sampled for the "
                "vector-predicate source readiness class."
            ),
        ),
        CoverPointDef(
            "bypass_delay0",
            _delay_bins(),
            description=(
                "C-WAKEUP-BYPASS/R-WAKEUP-BYPASS: out_deq_0_bits_bypassDelay_0 "
                "metadata; gp is fixed 3, fp/vp use input delay, internal copy "
                "delay+1 saturates at 3."
            ),
        ),
        CoverPointDef(
            "bypass_source0",
            _source_bins(),
            description=(
                "C-WAKEUP-BYPASS/R-WAKEUP-BYPASS: "
                "out_deq_0_bits_bypassSource_0_idx names the actual physical "
                "wakeup source index."
            ),
        ),
        CoverPointDef(
            "wakeup_issue_ready",
            _bool_bins(),
            description=(
                "C-WAKEUP-READY/R-WAKEUP-SRCSTATE: out_deq_0_valid after readiness "
                "update; an unmatched or still-unready source must not issue."
            ),
        ),
        CoverPointDef(
            "multi_or_delay1",
            _delay_bins(),
            description=(
                "C-WAKEUP-MULTI-OR/R-WAKEUP-MULTI-OR: deferred observational "
                "definition on out_deq_0_bits_bypassDelay_1; same-edge multi-match "
                "legality is not confirmed by the writeback level."
            ),
        ),
    ),
    description=(
        "G-WAKEUP: five wakeup classes, readiness merge and bypass metadata. "
        "Observed objects: in_wakeup_* pins and out_deq_0_bits_bypass*."
    ),
)


ISSUE_GROUP = CoverGroupDef(
    "issue",
    (
        CoverPointDef(
            "issue_valid",
            _bool_bins(),
            description=(
                "C-ISSUE-READY/R-ISSUE-READY: out_deq_0_valid equals the set of "
                "valid, not-issued, source-ready and busy-allowed entries."
            ),
        ),
        CoverPointDef(
            "issue_wait_count",
            _count_bins(),
            description=(
                "C-ISSUE-READY/R-ISSUE-READY: out_validNum sampled while entries "
                "wait for readiness, busy release or an empty queue."
            ),
        ),
        CoverPointDef(
            "issue_priority_uop",
            _identity_bins(),
            description=(
                "C-ISSUE-PRIORITY/R-ISSUE-PRIORITY: out_deq_0_bits_uopIdx identifies "
                "the selected uop for fast-first and oldest-fast arbitration."
            ),
        ),
        CoverPointDef(
            "issue_priority_rob",
            _identity_bins(),
            description=(
                "C-ISSUE-PRIORITY/R-ISSUE-PRIORITY: out_deq_0_bits_robIdx_value "
                "identifies the selected entry; age comes from input history."
            ),
        ),
        CoverPointDef(
            "issue_once_valid",
            _bool_bins(),
            description=(
                "C-ISSUE-ONCE/R-ISSUE-ONCE: out_deq_0_valid sampled for at least "
                "three cycles after an issue; no fail/flush/success must suppress "
                "a duplicate selection."
            ),
        ),
    ),
    description=(
        "G-ISSUE: single-issue arbitration, fast priority, oldest age and "
        "issued-once ownership. Observed objects: out_deq_0_valid and "
        "out_deq_0_bits_robIdx/uopIdx."
    ),
)


BUSY_GROUP = CoverGroupDef(
    "busy",
    (
        CoverPointDef(
            "busy_read_vp",
            _busy_read_bins(),
            description=(
                "C-BUSY-BLOCK/R-BUSY-BLOCK: "
                "in_fromWbFuBusyTable_vpWbFuBusyTableRead_0 sampled; the shifted "
                "latency+4 bit blocks a vp entry."
            ),
        ),
        CoverPointDef(
            "busy_read_v0",
            _busy_read_bins(),
            description=(
                "C-BUSY-BLOCK/R-BUSY-BLOCK: "
                "in_fromWbFuBusyTable_v0WbFuBusyTableRead_0 sampled for v0 blocking."
            ),
        ),
        CoverPointDef(
            "busy_futype_guard",
            _busy_guard_bins(),
            description=(
                "C-BUSY-BLOCK/R-BUSY-BLOCK: in_enq_0_bits_fuType sampled for the "
                "fuType[23]/[25] guard that removes the busy interlock."
            ),
        ),
        CoverPointDef(
            "busy_latency",
            _latency_bins(),
            description=(
                "C-BUSY-BLOCK/R-BUSY-BLOCK: out_deq_0_bits_latency selects the "
                "busy read shift (latency+4) and write value (latency+3)."
            ),
        ),
        CoverPointDef(
            "busy_write_vp_valid",
            _bool_bins(),
            description=(
                "C-BUSY-WRITE/R-BUSY-WRITE: "
                "out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_valid "
                "is one only on the selected vp issue edge."
            ),
        ),
        CoverPointDef(
            "busy_write_vp_bits",
            _busy_bits_bins(),
            description=(
                "C-BUSY-WRITE/R-BUSY-WRITE: vp write bits equal latency+3 on the "
                "selected issue edge."
            ),
        ),
        CoverPointDef(
            "busy_write_v0_valid",
            _bool_bins(),
            description=(
                "C-BUSY-WRITE/R-BUSY-WRITE: v0 write valid is asserted only for the "
                "selected v0 issue edge."
            ),
        ),
        CoverPointDef(
            "busy_write_v0_bits",
            _busy_bits_bins(),
            description=(
                "C-BUSY-WRITE/R-BUSY-WRITE: v0 write bits equal latency+3."
            ),
        ),
        CoverPointDef(
            "busy_external_read",
            _busy_read_bins(),
            description=(
                "C-BUSY-EXTERNAL/R-BUSY-EXTERNAL: deferred observational definition "
                "on the external busy read value; bit order and release protocol "
                "remain open, so no hit claims this requirement."
            ),
        ),
    ),
    description=(
        "G-BUSY: local busy-mask interlock and write-occupancy output. Observed "
        "objects: in_fromWbFuBusyTable_*Read_0, in_enq_0_bits_fuType and "
        "out_toWbFuBusyTable_*Write_0."
    ),
)


RESP_GROUP = CoverGroupDef(
    "resp",
    (
        CoverPointDef(
            "resp_is0_success",
            _bool_bins(),
            description=(
                "C-RESP-SUCCESS/R-RESP-SUCCESS: in_resps_is0_0_success releases a "
                "timer-value-0 issued entry on the following rising edge."
            ),
        ),
        CoverPointDef(
            "resp_is0_fail",
            _bool_bins(),
            description=(
                "C-RESP-FAIL/R-RESP-FAIL: in_resps_is0_0_fail keeps the entry but "
                "clears issued state so it can be re-arbitrated."
            ),
        ),
        CoverPointDef(
            "resp_is1_success",
            _bool_bins(),
            description=(
                "C-RESP-SUCCESS/R-RESP-SUCCESS: in_resps_is1_0_success releases a "
                "timer-value-1 issued entry on the following rising edge."
            ),
        ),
        CoverPointDef(
            "resp_is1_fail",
            _bool_bins(),
            description=(
                "C-RESP-FAIL/R-RESP-FAIL: in_resps_is1_0_fail preserves the entry "
                "and clears issued state for replay."
            ),
        ),
        CoverPointDef(
            "resp_release_count",
            _count_bins(),
            description=(
                "C-RESP-SUCCESS/R-RESP-SUCCESS: out_validNum after a response; a "
                "successful release decrements exactly once and a failure does not."
            ),
        ),
        CoverPointDef(
            "resp_reissue_valid",
            _bool_bins(),
            description=(
                "C-RESP-FAIL/R-RESP-FAIL: out_deq_0_valid reasserts for the same "
                "identity after a failed response."
            ),
        ),
        CoverPointDef(
            "resp_window_is1",
            _bool_bins(),
            description=(
                "C-RESP-WINDOW-EXTERNAL/R-RESP-WINDOW-EXTERNAL: deferred "
                "observational definition; the external is0/is1 timing window "
                "contract is open, so no hit claims this requirement."
            ),
        ),
    ),
    description=(
        "G-RESP: timer-value success release and failure replay. Observed objects: "
        "in_resps_is0_0/is1_0_* and out_validNum/out_deq_0_valid."
    ),
)


FLUSH_RESET_GROUP = CoverGroupDef(
    "flush_reset",
    (
        CoverPointDef(
            "flush_valid",
            _bool_bins(),
            description=(
                "C-FLUSH/R-FLUSH: in_flush_valid sampled; a hit/after entry is "
                "cleared on the next rising edge and same-edge enqueue is inhibited."
            ),
        ),
        CoverPointDef(
            "flush_level",
            _bool_bins(),
            description=(
                "C-FLUSH/R-FLUSH: in_flush_bits_level participates in the hit "
                "predicate with robIdx/isFormer."
            ),
        ),
        CoverPointDef(
            "flush_isFormer",
            _bool_bins(),
            description=(
                "C-FLUSH/R-FLUSH: in_flush_bits_robIdx_isFormer participates in the "
                "flush hit predicate."
            ),
        ),
        CoverPointDef(
            "flush_issue_after",
            _bool_bins(),
            description=(
                "C-FLUSH/R-FLUSH: out_deq_0_valid after flush; matching and "
                "after-point entries must not survive."
            ),
        ),
        CoverPointDef(
            "reset_active",
            _bool_bins(),
            description=(
                "C-RESET/R-RESET: asynchronous reset pin sampled; it clears all "
                "staging and fast valid bits independent of the clock edge."
            ),
        ),
        CoverPointDef(
            "reset_valid_count",
            _count_bins(),
            description=(
                "C-RESET/R-RESET: out_validNum during and after reset must be 0."
            ),
        ),
        CoverPointDef(
            "reset_can_accept",
            _bool_bins(),
            description=(
                "C-RESET/R-RESET: out_canAccept must be 1 after reset release."
            ),
        ),
        CoverPointDef(
            "blocked_reset_issue",
            _bool_bins(),
            description=(
                "C-BLOCKED-RESET/R-BLOCKED-RESET: deferred observational definition "
                "on out_deq_0_valid after reset; the fast status_blocked reset "
                "contract is open, so no hit claims this requirement."
            ),
        ),
    ),
    description=(
        "G-FLUSH-RESET: flush hit/after clearing, same-edge enqueue suppression "
        "and asynchronous reset. Observed objects: in_flush_*, reset, out_validNum, "
        "out_deq_0_valid and out_canAccept."
    ),
)


STATUS_GROUP = CoverGroupDef(
    "status",
    (
        CoverPointDef(
            "valid_num",
            _count_bins(),
            description=(
                "C-STATUS-COUNT/R-VALIDNUM: out_validNum equals the independent sum "
                "of 2 staging + 14 fast valid entries, range 0..16 without overflow."
            ),
        ),
        CoverPointDef(
            "can_accept",
            _bool_bins(),
            description=(
                "C-STATUS-CANACCEPT/R-CANACCEPT: out_canAccept is one exactly when "
                "the 14 fast slots contain at least two free entries."
            ),
        ),
        CoverPointDef(
            "count_boundary",
            _count_bins(),
            description=(
                "C-STATUS-BOUNDARY/R-COUNT-BOUNDARY: out_validNum boundary points "
                "0, 1, 2, 15 and 16 reached through legal enqueue/transfer/response/"
                "flush history."
            ),
        ),
        CoverPointDef(
            "canaccept_boundary",
            _bool_bins(),
            description=(
                "C-STATUS-BOUNDARY/R-COUNT-BOUNDARY: out_canAccept at the fast "
                "free-slot 1/2 boundary together with out_validNum."
            ),
        ),
        CoverPointDef(
            "empty_state",
            _count_bins(),
            description=(
                "C-STATUS-COUNT/R-VALIDNUM: empty and near-empty occupancy states "
                "confirmed by independent input history, not by internal valid bits."
            ),
        ),
    ),
    description=(
        "G-STATUS: combinational validNum/canAccept and capacity boundaries. "
        "Observed objects: out_validNum and out_canAccept."
    ),
)


FORMAL_COVERAGE_GROUPS = (
    ENQ_ADMIT_GROUP,
    WAKEUP_GROUP,
    ISSUE_GROUP,
    BUSY_GROUP,
    RESP_GROUP,
    FLUSH_RESET_GROUP,
    STATUS_GROUP,
)


SELFTEST_GROUP = CoverGroupDef(
    "selftest_issue_valid",
    (
        CoverPointDef(
            "issue_valid",
            _bool_bins(),
            description=(
                "SELFTEST/C-ISSUE-READY sampling self-check only; capture=False and "
                "excluded from formal functional coverage."
            ),
        ),
    ),
    description="Auxiliary local sampling self-check; never mixed into formal coverage.",
)


CHECKPOINT_TO_GROUP = {
    "C-ENQ-ACCEPT": "enq_admit",
    "C-ENQ-TRANSFER": "enq_admit",
    "C-ENQ-OVERFLOW-OR": "enq_admit",
    "C-ENQ-IMM-TRUNC": "enq_admit",
    "C-WAKEUP-READY": "wakeup",
    "C-WAKEUP-BYPASS": "wakeup",
    "C-WAKEUP-MULTI-OR": "wakeup",
    "C-ISSUE-READY": "issue",
    "C-ISSUE-PRIORITY": "issue",
    "C-ISSUE-ONCE": "issue",
    "C-BUSY-BLOCK": "busy",
    "C-BUSY-WRITE": "busy",
    "C-BUSY-EXTERNAL": "busy",
    "C-RESP-SUCCESS": "resp",
    "C-RESP-FAIL": "resp",
    "C-RESP-WINDOW-EXTERNAL": "resp",
    "C-FLUSH": "flush_reset",
    "C-RESET": "flush_reset",
    "C-BLOCKED-RESET": "flush_reset",
    "C-STATUS-COUNT": "status",
    "C-STATUS-CANACCEPT": "status",
    "C-STATUS-BOUNDARY": "status",
}


def get_coverage_groups():
    """Return the formal functional coverage groups in traceability order."""
    return list(FORMAL_COVERAGE_GROUPS)


def get_selftest_group():
    """Return the capture=False auxiliary sampling self-check group."""
    return SELFTEST_GROUP


def _bind_group(definition, instance, dut, fields, clock=None):
    group = definition.instantiate(instance)
    group.bind(
        trigger=RisingEdge(dut.clock if clock is None else clock),
        fields=fields,
        strategy="auto",
    )
    return group


def build_enq_admit_group(dut, clock=None):
    return _bind_group(
        ENQ_ADMIT_GROUP,
        "issuequeuevialu.enq_admit",
        dut,
        {
            "enq0_offer": dut.in_enq_0_valid,
            "enq1_offer": dut.in_enq_1_valid,
            "flush_gate": dut.in_flush_valid,
            "enq_transfer_occupancy": dut.out_validNum,
            "enq_imm_low5": dut.out_deq_0_bits_imm,
            "enq_overflow_or": dut.in_enq_0_valid,
        },
        clock=clock,
    )


def build_enq_admit_execution(backend, dut):
    return Execution(backend, coverage=[build_enq_admit_group(dut)])


def build_wakeup_group(dut, clock=None):
    return _bind_group(
        WAKEUP_GROUP,
        "issuequeuevialu.wakeup",
        dut,
        {
            "gp_wen": dut.in_wakeup_gpWbVec_0_wen,
            "fp_wen": dut.in_wakeup_fpWbVec_0_wen,
            "v0_wen": dut.in_wakeup_v0WbVec_0_wen,
            "vl_wen": dut.in_wakeup_vlWb0Vec_0_wen,
            "vp_wen": dut.in_wakeup_vpWbM3Vec_0_wen,
            "bypass_delay0": dut.out_deq_0_bits_bypassDelay_0,
            "bypass_source0": dut.out_deq_0_bits_bypassSource_0_idx,
            "wakeup_issue_ready": dut.out_deq_0_valid,
            "multi_or_delay1": dut.out_deq_0_bits_bypassDelay_1,
        },
        clock=clock,
    )


def build_wakeup_execution(backend, dut):
    return Execution(backend, coverage=[build_wakeup_group(dut)])


def build_issue_group(dut, clock=None):
    return _bind_group(
        ISSUE_GROUP,
        "issuequeuevialu.issue",
        dut,
        {
            "issue_valid": dut.out_deq_0_valid,
            "issue_wait_count": dut.out_validNum,
            "issue_priority_uop": dut.out_deq_0_bits_uopIdx,
            "issue_priority_rob": dut.out_deq_0_bits_robIdx_value,
            "issue_once_valid": dut.out_deq_0_valid,
        },
        clock=clock,
    )


def build_issue_execution(backend, dut):
    return Execution(backend, coverage=[build_issue_group(dut)])


def build_busy_group(dut, clock=None):
    return _bind_group(
        BUSY_GROUP,
        "issuequeuevialu.busy",
        dut,
        {
            "busy_read_vp": dut.in_fromWbFuBusyTable_vpWbFuBusyTableRead_0,
            "busy_read_v0": dut.in_fromWbFuBusyTable_v0WbFuBusyTableRead_0,
            "busy_futype_guard": dut.in_enq_0_bits_fuType,
            "busy_latency": dut.out_deq_0_bits_latency,
            "busy_write_vp_valid": (
                dut.out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_valid
            ),
            "busy_write_vp_bits": (
                dut.out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_bits
            ),
            "busy_write_v0_valid": (
                dut.out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_valid
            ),
            "busy_write_v0_bits": (
                dut.out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_bits
            ),
            "busy_external_read": (
                dut.in_fromWbFuBusyTable_vpWbFuBusyTableRead_0
            ),
        },
        clock=clock,
    )


def build_busy_execution(backend, dut):
    return Execution(backend, coverage=[build_busy_group(dut)])


def build_resp_group(dut, clock=None):
    return _bind_group(
        RESP_GROUP,
        "issuequeuevialu.resp",
        dut,
        {
            "resp_is0_success": dut.in_resps_is0_0_success,
            "resp_is0_fail": dut.in_resps_is0_0_fail,
            "resp_is1_success": dut.in_resps_is1_0_success,
            "resp_is1_fail": dut.in_resps_is1_0_fail,
            "resp_release_count": dut.out_validNum,
            "resp_reissue_valid": dut.out_deq_0_valid,
            "resp_window_is1": dut.in_resps_is1_0_success,
        },
        clock=clock,
    )


def build_resp_execution(backend, dut):
    return Execution(backend, coverage=[build_resp_group(dut)])


def build_flush_reset_group(dut, clock=None):
    return _bind_group(
        FLUSH_RESET_GROUP,
        "issuequeuevialu.flush_reset",
        dut,
        {
            "flush_valid": dut.in_flush_valid,
            "flush_level": dut.in_flush_bits_level,
            "flush_isFormer": dut.in_flush_bits_robIdx_isFormer,
            "flush_issue_after": dut.out_deq_0_valid,
            "reset_active": dut.reset,
            "reset_valid_count": dut.out_validNum,
            "reset_can_accept": dut.out_canAccept,
            "blocked_reset_issue": dut.out_deq_0_valid,
        },
        clock=clock,
    )


def build_flush_reset_execution(backend, dut):
    return Execution(backend, coverage=[build_flush_reset_group(dut)])


def build_status_group(dut, clock=None):
    return _bind_group(
        STATUS_GROUP,
        "issuequeuevialu.status",
        dut,
        {
            "valid_num": dut.out_validNum,
            "can_accept": dut.out_canAccept,
            "count_boundary": dut.out_validNum,
            "canaccept_boundary": dut.out_canAccept,
            "empty_state": dut.out_validNum,
        },
        clock=clock,
    )


def build_status_execution(backend, dut):
    return Execution(backend, coverage=[build_status_group(dut)])


def build_selftest_group(dut, trigger=None):
    """Build the capture=False auxiliary group for a local sampling self-check."""
    group = SELFTEST_GROUP.instantiate(
        "issuequeuevialu.selftest_issue_valid", capture=False
    )
    group.bind(
        trigger=trigger if trigger is not None else RisingEdge(dut.clock),
        fields={"issue_valid": dut.out_deq_0_valid},
        strategy="auto",
    )
    return group


FORMAL_GROUP_BUILDERS = {
    "enq_admit": build_enq_admit_group,
    "wakeup": build_wakeup_group,
    "issue": build_issue_group,
    "busy": build_busy_group,
    "resp": build_resp_group,
    "flush_reset": build_flush_reset_group,
    "status": build_status_group,
}

FORMAL_EXECUTION_BUILDERS = {
    "enq_admit": build_enq_admit_execution,
    "wakeup": build_wakeup_execution,
    "issue": build_issue_execution,
    "busy": build_busy_execution,
    "resp": build_resp_execution,
    "flush_reset": build_flush_reset_execution,
    "status": build_status_execution,
}


def coverage_checkpoints():
    """Return the checkpoint IDs declared by the design specification."""
    return sorted(CHECKPOINT_TO_GROUP)


def check_coverage_consistency():
    """Self-check coverage definition, IDs and capture isolation.

    Returns a report dictionary.  Raises AssertionError when a formal group is
    missing, a checkpoint is not described by a cover point, or the auxiliary
    self-check group leaks into the formal group list.
    """
    formal_names = [group.name for group in FORMAL_COVERAGE_GROUPS]
    assert len(formal_names) == len(set(formal_names)), "duplicate formal group name"
    assert SELFTEST_GROUP not in FORMAL_COVERAGE_GROUPS, "selftest group leaked"

    described = []
    cross_names = []
    for group in FORMAL_COVERAGE_GROUPS:
        points = list(group.points)
        assert points, f"group {group.name} has no cover points"
        for point in points:
            text = point.description or ""
            described.extend(
                checkpoint for checkpoint in CHECKPOINT_TO_GROUP if checkpoint in text
            )
        for cross in group.crosses:
            cross_names.append(cross.name)
            assert len(cross.points) >= 2, f"cross {cross.name} needs two points"

    described = set(described)
    expected = set(CHECKPOINT_TO_GROUP)
    missing = sorted(expected - described)
    assert not missing, f"checkpoints without coverage description: {missing}"
    assert "enq_port_pair" in cross_names, "missing dual-port enqueue cross"

    group_names = {group.name for group in FORMAL_COVERAGE_GROUPS}
    for checkpoint, group_name in CHECKPOINT_TO_GROUP.items():
        assert group_name in group_names, (
            f"{checkpoint} mapped to unknown group {group_name}"
        )

    return {
        "formal_groups": formal_names,
        "crosses": sorted(cross_names),
        "checkpoints": sorted(expected),
        "selftest_capture": False,
        "formal_selftest_isolated": True,
    }


def selftest_report(group):
    """Return the auxiliary group report for local assertions."""
    return group.report()


__all__ = [
    "FORMAL_COVERAGE_GROUPS",
    "SELFTEST_GROUP",
    "FORMAL_GROUP_BUILDERS",
    "FORMAL_EXECUTION_BUILDERS",
    "CHECKPOINT_TO_GROUP",
    "get_coverage_groups",
    "get_selftest_group",
    "build_enq_admit_group",
    "build_wakeup_group",
    "build_issue_group",
    "build_busy_group",
    "build_resp_group",
    "build_flush_reset_group",
    "build_status_group",
    "build_enq_admit_execution",
    "build_wakeup_execution",
    "build_issue_execution",
    "build_busy_execution",
    "build_resp_execution",
    "build_flush_reset_execution",
    "build_status_execution",
    "build_selftest_group",
    "coverage_checkpoints",
    "check_coverage_consistency",
    "selftest_report",
]
