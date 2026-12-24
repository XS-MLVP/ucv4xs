"""Functional coverage model for IssueQueueVialuVimacVmoveVfcvtVfmac.

The groups in this module are organised by the design behaviour families
``G-ENQ``, ``G-STORE``, ``G-WAKEUP``, ``G-ISSUE``, ``G-RESP`` and ``G-FLUSH``.
Each group keeps the requirement, checkpoint and scenario identifiers from the
accepted design/verification specifications in its point descriptions so the
sampled bins can be traced back to a concrete contract clause.

Only externally observable pins are bound here.  Behaviour that needs identity
matching, age ordering or an independent expected value is sampled later from
the single monitor snapshot path; the corresponding group definitions stay in
this module so the same coverage point identity is shared by both sampling
mechanisms.
"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


def _binary_bins() -> Dict[str, Any]:
    """Return a two-way idle/active bin set for a one-bit observation."""

    return {"idle": Bin.values(0), "active": Bin.values(1)}


def _valid_num_bins() -> Dict[str, Any]:
    """Return exact bins for the legal 0..14 occupancy range.

    The counter is physically five bits wide, but the documented producer
    admission (RQ-CAP-STATUS/RQ-ENQ-PRODUCER-CONSTRAINT, note in the verification
    spec section 14.1) only allows an enqueue while at least two fast slots are
    free.  Two entry items can therefore coexist only with at most twelve
    occupied fast slots, so the maximum reachable ``validNum`` is 14.  States 15
    and 16 cannot be constructed from a legal producer history and are not
    required functional bins; the full-occupancy boundary is n14.
    """

    return {f"n{value}": Bin.values(value) for value in range(15)}


COV_ENQ = CoverGroupDef(
    "COV-ENQ",
    (
        CoverPointDef(
            "in_enq_0_valid",
            _binary_bins(),
            description="COV-ENQ RQ-ENQ-ACCEPT C-ENQ-ACCEPT S-ENQ-SINGLE port0",
        ),
        CoverPointDef(
            "in_enq_1_valid",
            _binary_bins(),
            description="COV-ENQ RQ-ENQ-ACCEPT C-ENQ-ACCEPT S-ENQ-SINGLE port1",
        ),
        CoverPointDef(
            "in_flush_valid",
            _binary_bins(),
            description=(
                "COV-ENQ RQ-ENQ-ACCEPT C-ENQ-ACCEPT S-ENQ-FLUSH-SUPPRESS "
                "flush suppresses enqueue in the same cycle"
            ),
        ),
    ),
)

COV_CAP = CoverGroupDef(
    "COV-CAP",
    (
        CoverPointDef(
            "out_validNum",
            _valid_num_bins(),
            description=(
                "COV-CAP RQ-CAP-STATUS C-CAP-STATUS S-CAP-STATUS-BOUNDARY "
                "validNum is the sum of two entry slots and fourteen fast slots; "
                "legal admission gates enqueue to at least two free fast slots, "
                "so the reachable full boundary is 14 (15/16 not constructible)"
            ),
        ),
        CoverPointDef(
            "out_canAccept",
            _binary_bins(),
            description=(
                "COV-CAP RQ-CAP-STATUS C-CAP-STATUS S-CAP-STATUS-ENTRY-OCCUPIED "
                "canAccept depends only on at least two free fast slots"
            ),
        ),
    ),
)

_COV_READY_POINTS: List[Any] = []
for _index in range(9):
    _COV_READY_POINTS.append(
        CoverPointDef(
            f"in_wakeup_gpWbVec_{_index}_wen",
            _binary_bins(),
            description=(
                "COV-READY RQ-WAKEUP-READY C-WAKEUP-READY S-WAKEUP-SAME-CYCLE "
                f"gp wakeup group {_index}"
            ),
        )
    )
for _index in range(7):
    _COV_READY_POINTS.append(
        CoverPointDef(
            f"in_wakeup_fpWbVec_{_index}_wen",
            _binary_bins(),
            description=(
                "COV-READY RQ-WAKEUP-READY C-WAKEUP-READY S-WAKEUP-SAME-CYCLE "
                f"fp wakeup group {_index}"
            ),
        )
    )
for _index in range(7):
    _COV_READY_POINTS.append(
        CoverPointDef(
            f"in_wakeup_vpWbM3Vec_{_index}_wen",
            _binary_bins(),
            description=(
                "COV-READY RQ-WAKEUP-READY C-WAKEUP-READY S-WAKEUP-VP-WIDTH "
                f"vp wakeup group {_index}"
            ),
        )
    )
_COV_READY_POINTS.append(
    CoverPointDef(
        "in_wakeup_v0WbVec_0_wen",
        _binary_bins(),
        description="COV-READY RQ-WAKEUP-READY C-WAKEUP-READY S-WAKEUP-V0-VL v0",
    )
)
_COV_READY_POINTS.append(
    CoverPointDef(
        "in_wakeup_vlWb0Vec_0_wen",
        _binary_bins(),
        description="COV-READY RQ-WAKEUP-READY C-WAKEUP-READY S-WAKEUP-V0-VL vl",
    )
)
_COV_READY_POINTS.append(
    CoverPointDef(
        "out_deq_0_valid",
        _binary_bins(),
        description=(
            "COV-READY RQ-WAKEUP-READY C-WAKEUP-READY S-WAKEUP-STORED "
            "readiness result is observed through the issue candidate"
        ),
    )
)

COV_READY = CoverGroupDef("COV-READY", tuple(_COV_READY_POINTS))

COV_ISSUE = CoverGroupDef(
    "COV-ISSUE",
    (
        CoverPointDef(
            "out_deq_0_valid",
            _binary_bins(),
            description=(
                "COV-ISSUE RQ-ISSUE-OLDEST C-ISSUE-OLDEST S-ISSUE-AT-MOST-ONE "
                "at most one selected item per cycle"
            ),
        ),
        CoverPointDef(
            "out_deq_0_bits_psrcV0_valid",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-PAYLOAD-FIELDS psrcV0",
        ),
        CoverPointDef(
            "out_deq_0_bits_psrcVl_valid",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-PAYLOAD-FIELDS psrcVl",
        ),
        CoverPointDef(
            "out_deq_0_bits_gpWen",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-WBTABLE gp write enable",
        ),
        CoverPointDef(
            "out_deq_0_bits_fpWen",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-WBTABLE fp write enable",
        ),
        CoverPointDef(
            "out_deq_0_bits_vpWen",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-WBTABLE vp write enable",
        ),
        CoverPointDef(
            "out_deq_0_bits_v0Wen",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-WBTABLE v0 write enable",
        ),
        CoverPointDef(
            "out_toWbFuBusyTable_intWbFuBusyTableIn_fromIssueQueue_0_valid",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-WBTABLE int busy-table report",
        ),
        CoverPointDef(
            "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-WBTABLE fp busy-table report",
        ),
        CoverPointDef(
            "out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_valid",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-WBTABLE vp busy-table report",
        ),
        CoverPointDef(
            "out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_valid",
            _binary_bins(),
            description="COV-ISSUE RQ-ISSUE-PAYLOAD C-ISSUE-PAYLOAD S-ISSUE-WBTABLE v0 busy-table report",
        ),
    ),
)

COV_RESP = CoverGroupDef(
    "COV-RESP",
    (
        CoverPointDef(
            "in_resps_is0_0_success",
            _binary_bins(),
            description="COV-RESP RQ-RESP-SUCCESS C-RESP-SUCCESS S-RESP-SUCCESS-IS0",
        ),
        CoverPointDef(
            "in_resps_is0_0_fail",
            _binary_bins(),
            description="COV-RESP RQ-RESP-FAIL C-RESP-FAIL S-RESP-FAIL-REPLAY is0 failure",
        ),
        CoverPointDef(
            "in_resps_is1_0_success",
            _binary_bins(),
            description="COV-RESP RQ-RESP-SUCCESS C-RESP-SUCCESS S-RESP-SUCCESS-IS1",
        ),
        CoverPointDef(
            "in_resps_is1_0_fail",
            _binary_bins(),
            description="COV-RESP RQ-RESP-FAIL C-RESP-FAIL S-RESP-FAIL-REPLAY is1 failure",
        ),
    ),
)

COV_FLUSH = CoverGroupDef(
    "COV-FLUSH",
    (
        CoverPointDef(
            "in_flush_valid",
            _binary_bins(),
            description="COV-FLUSH RQ-FLUSH-SCOPE C-FLUSH-SCOPE S-FLUSH-MIDDLE flush active",
        ),
        CoverPointDef(
            "reset",
            _binary_bins(),
            description="COV-FLUSH RQ-RESET-ASYNC C-RESET-ASYNC S-RESET-INFLIGHT reset active",
        ),
        CoverPointDef(
            "in_flush_bits_level",
            _binary_bins(),
            description="COV-FLUSH RQ-FLUSH-SCOPE C-FLUSH-SCOPE S-FLUSH-MIDDLE level selector",
        ),
        CoverPointDef(
            "in_flush_bits_robIdx_flag",
            _binary_bins(),
            description="COV-FLUSH RQ-FLUSH-SCOPE C-FLUSH-SCOPE S-FLUSH-FLAG-DIFF robIdx flag selector",
        ),
        CoverPointDef(
            "in_flush_bits_robIdx_isFormer",
            _binary_bins(),
            description="COV-FLUSH RQ-FLUSH-ISFORMER C-FLUSH-ISFORMER S-FLUSH-ISFORMER robIdx isFormer selector",
        ),
        CoverPointDef(
            "out_deq_0_valid",
            _binary_bins(),
            description=(
                "COV-FLUSH RQ-FLUSH-ISSUE-MASK C-FLUSH-ISSUE-MASK S-FLUSH-ISSUE-MASK "
                "same-cycle flush issue is only observed here; masking is a consumer duty"
            ),
        ),
    ),
)

SIGNAL_GROUPS: Tuple[Tuple[str, CoverGroupDef, Tuple[str, ...]], ...] = (
    ("COV-ENQ", COV_ENQ, ("in_enq_0_valid", "in_enq_1_valid", "in_flush_valid")),
    ("COV-CAP", COV_CAP, ("out_validNum", "out_canAccept")),
    (
        "COV-READY",
        COV_READY,
        tuple(
            [f"in_wakeup_gpWbVec_{index}_wen" for index in range(9)]
            + [f"in_wakeup_fpWbVec_{index}_wen" for index in range(7)]
            + [f"in_wakeup_vpWbM3Vec_{index}_wen" for index in range(7)]
            + ["in_wakeup_v0WbVec_0_wen", "in_wakeup_vlWb0Vec_0_wen", "out_deq_0_valid"]
        ),
    ),
    (
        "COV-ISSUE",
        COV_ISSUE,
        (
            "out_deq_0_valid",
            "out_deq_0_bits_psrcV0_valid",
            "out_deq_0_bits_psrcVl_valid",
            "out_deq_0_bits_gpWen",
            "out_deq_0_bits_fpWen",
            "out_deq_0_bits_vpWen",
            "out_deq_0_bits_v0Wen",
            "out_toWbFuBusyTable_intWbFuBusyTableIn_fromIssueQueue_0_valid",
            "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid",
            "out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_valid",
            "out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_valid",
        ),
    ),
    (
        "COV-RESP",
        COV_RESP,
        (
            "in_resps_is0_0_success",
            "in_resps_is0_0_fail",
            "in_resps_is1_0_success",
            "in_resps_is1_0_fail",
        ),
    ),
    (
        "COV-FLUSH",
        COV_FLUSH,
        (
            "in_flush_valid",
            "reset",
            "in_flush_bits_level",
            "in_flush_bits_robIdx_flag",
            "in_flush_bits_robIdx_isFormer",
            "out_deq_0_valid",
        ),
    ),
)

COVERAGE_GROUPS: Dict[str, CoverGroupDef] = {
    name: group for name, group, _ports in SIGNAL_GROUPS
}

COVERAGE_TRACEABILITY: Dict[str, Dict[str, Sequence[str]]] = {
    "COV-ENQ": {
        "requirements": ("RQ-ENQ-ACCEPT", "RQ-ENQ-PRODUCER-CONSTRAINT"),
        "checkpoints": ("C-ENQ-ACCEPT", "C-ENQ-CONSTRAINT"),
        "scenarios": ("S-ENQ-SINGLE", "S-ENQ-DUAL", "S-ENQ-FLUSH-SUPPRESS"),
        "observation": ("in_enq_0_valid", "in_enq_1_valid", "in_flush_valid"),
    },
    "COV-CAP": {
        "requirements": ("RQ-CAP-TRANSFER", "RQ-CAP-STATUS"),
        "checkpoints": ("C-CAP-TRANSFER", "C-CAP-STATUS"),
        "scenarios": (
            "S-CAP-TRANSFER-PORT0",
            "S-CAP-TRANSFER-PORT1",
            "S-CAP-STATUS-BOUNDARY",
            "S-CAP-STATUS-ENTRY-OCCUPIED",
        ),
        "observation": ("out_validNum", "out_canAccept"),
    },
    "COV-READY": {
        "requirements": ("RQ-WAKEUP-READY", "RQ-BUSY-GATE"),
        "checkpoints": ("C-WAKEUP-READY", "C-BUSY-GATE"),
        "scenarios": (
            "S-WAKEUP-STORED",
            "S-WAKEUP-SAME-CYCLE",
            "S-WAKEUP-NOT-READY",
            "S-WAKEUP-VP-WIDTH",
            "S-WAKEUP-V0-VL",
            "S-BUSY-HIT",
            "S-BUSY-EXEMPT",
            "S-BUSY-INDEX",
        ),
        "observation": ("wakeup.*.wen", "out_deq_0_valid"),
    },
    "COV-ISSUE": {
        "requirements": ("RQ-ISSUE-OLDEST", "RQ-ISSUE-PAYLOAD", "RQ-ISSUE-ONCE"),
        "checkpoints": ("C-ISSUE-OLDEST", "C-ISSUE-PAYLOAD", "C-ISSUE-ONCE"),
        "scenarios": (
            "S-ISSUE-FAST-PRIORITY",
            "S-ISSUE-OLDEST-FAST",
            "S-ISSUE-ENTRY-OLDEST",
            "S-ISSUE-AT-MOST-ONE",
            "S-ISSUE-PAYLOAD-FIELDS",
            "S-ISSUE-WBTABLE",
            "S-ISSUE-ONCE",
        ),
        "observation": ("out_deq_0_valid", "out_deq_0_bits_*", "out_toWbFuBusyTable_*"),
    },
    "COV-RESP": {
        "requirements": ("RQ-RESP-SUCCESS", "RQ-RESP-FAIL", "RQ-RESP-TIMING"),
        "checkpoints": ("C-RESP-SUCCESS", "C-RESP-FAIL", "C-RESP-TIMING"),
        "scenarios": (
            "S-RESP-SUCCESS-IS0",
            "S-RESP-SUCCESS-IS1",
            "S-RESP-FAIL-REPLAY",
            "S-RESP-TIMING-MATRIX",
        ),
        "observation": (
            "in_resps_is0_0_success",
            "in_resps_is0_0_fail",
            "in_resps_is1_0_success",
            "in_resps_is1_0_fail",
        ),
    },
    "COV-FLUSH": {
        "requirements": (
            "RQ-FLUSH-SCOPE",
            "RQ-FLUSH-ISFORMER",
            "RQ-RESET-ASYNC",
            "RQ-FLUSH-ISSUE-MASK",
        ),
        "checkpoints": (
            "C-FLUSH-SCOPE",
            "C-FLUSH-ISFORMER",
            "C-RESET-ASYNC",
            "C-FLUSH-ISSUE-MASK",
        ),
        "scenarios": (
            "S-FLUSH-MIDDLE",
            "S-FLUSH-FLAG-DIFF",
            "S-FLUSH-ENQ-SUPPRESS",
            "S-FLUSH-ISFORMER",
            "S-RESET-INFLIGHT",
            "S-FLUSH-ISSUE-MASK",
        ),
        "observation": (
            "in_flush_valid",
            "in_flush_bits_level",
            "in_flush_bits_robIdx_*",
            "reset",
            "out_deq_0_valid",
        ),
    },
}


def signal_groups(dut: Any, clock: Any = None) -> list[Any]:
    """Instantiate and bind the direct-signal coverage groups to the DUT.

    Binding samples on the rising edge of the single DUT clock with the
    documented ``auto`` strategy.  ``clock`` must be the exact clock object
    owned by the registering ``Execution`` backend (``backend.clock``); when
    omitted it falls back to the DUT clock for callers that build the backend
    from the same object.  The caller owns the returned groups and must
    register them with the single ``Execution``.
    """

    sample_clock = dut.clock if clock is None else clock
    groups = []
    for name, group_def, ports in SIGNAL_GROUPS:
        group = group_def.instantiate(f"IssueQueueVialuVimacVmoveVfcvtVfmac.{name}")
        fields = {port: getattr(dut, port) for port in ports}
        group.bind(trigger=RisingEdge(sample_clock), fields=fields, strategy="auto")
        groups.append(group)
    return groups


def bind_signal_groups(backend: Any, dut: Any) -> Execution:
    """Bind the direct-signal coverage groups into one owned execution."""

    return Execution(backend, coverage=signal_groups(dut))


__all__ = [
    "COV_ENQ",
    "COV_CAP",
    "COV_READY",
    "COV_ISSUE",
    "COV_RESP",
    "COV_FLUSH",
    "COVERAGE_GROUPS",
    "COVERAGE_TRACEABILITY",
    "SIGNAL_GROUPS",
    "bind_signal_groups",
    "signal_groups",
]
