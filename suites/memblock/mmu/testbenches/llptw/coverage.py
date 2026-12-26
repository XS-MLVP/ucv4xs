"""LLPTW functional coverage model with FG/FC/CK/scenario traceability.

Sampling model (see SAMPLING_ENTRIES):
- Formal groups are instantiated with the default capture=True and are sampled
  from monitor-captured transaction snapshots at the documented event phase.
  They are never sampled by the coverage selftest.
- The auxiliary selftest group ``llptw.coverage_selftest`` is instantiated with
  capture=False and is checked locally through ``report()`` in
  ``run_coverage_selftest()``.
- ``CK-ENV`` coverage records legal-stimulus premise checks performed by the
  monitor/assertions; it is not a DUT correctness proof.
- Open/inferred checkpoints (CK-OPEN-*, CK-RTL-*) are deliberately kept out of
  the formal groups; see DEFERRED_CHECKPOINTS.

Each formal point/cross description starts with the literal ``[CK-...]``
association, followed by the owning scenario IDs and the observed signal or
transaction attribute.
"""

from __future__ import annotations

import re
from pathlib import Path

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

# ---------------------------------------------------------------------------
# Checkpoint accounting
# ---------------------------------------------------------------------------

PLANNED_CHECKPOINTS = (
    "CK-ENV",
    "CK-SLOT",
    "CK-WAIT",
    "CK-MEM",
    "CK-HYP",
    "CK-BIT",
    "CK-KILL",
    "CK-PERF",
)

DEFERRED_CHECKPOINTS = {
    "CK-OPEN-SRC2": "FC-ENV-SRC2 open: source=2 legal domain/expected result unconfirmed",
    "CK-OPEN-S2X2": "FC-ENV-S2X2 open: xlate mode 2 legal scope and bypass/share behavior unconfirmed",
    "CK-OPEN-SHARE": "FC-ENV-SHARE open: shared-key consistency and stale response isolation unconfirmed",
    "CK-OPEN-TAG": "FC-ENV-TAG open: HPTW 38-bit tag vs 44-bit page high bits unconfirmed",
    "CK-OPEN-FLUSH": "FC-ENV-FLUSH open: flush-cycle consumption and stale response isolation unconfirmed",
    "CK-OPEN-CACHE": "FC-CACHE-CONC open: concurrent reqcache candidates and OR-key/release semantics unconfirmed",
    "CK-RTL-FIELDS": "FC-RTL-FIELDS inferred: non-translation result h_resp_entry_* retention/inheritance lacks consumer contract",
    "CK-RTL-SIDEBAND": "FC-RTL-SIDEBAND inferred: idle-cycle pmp/refill sideband lacks sampling contract",
}

CHECKPOINT_COVERAGE = {
    "CK-ENV": ("env_legal_domain",),
    "CK-SLOT": ("slot_alloc_result",),
    "CK-WAIT": ("slot_alloc_result",),
    "CK-MEM": ("read_protect", "read_issue_share", "read_value_buffer", "hyp_fault"),
    "CK-HYP": ("hyp_request", "hyp_fault", "read_value_buffer"),
    "CK-BIT": ("bitmap_request",),
    "CK-KILL": ("flush_cancel",),
    "CK-PERF": ("perf_stats",),
}

# ---------------------------------------------------------------------------
# FG-API / FC-SLOT / CK-ENV, CK-SLOT, CK-WAIT
# ---------------------------------------------------------------------------

ENV_LEGAL_DEF = CoverGroupDef(
    "env_legal_domain",
    (
        CoverPointDef(
            "env_rule",
            {
                "hold_checked": Bin.values("hold_checked"),
                "response_checked": Bin.values("response_checked"),
                "reset_phase_checked": Bin.values("reset_phase_checked"),
                "share_checked": Bin.values("share_checked"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-ENV] S-SLOT-ENV: monitor/assertion legal-domain rule check from entry/response/pmp/reset snapshots (hold, live response, reset phase, shared-key isolation)",
        ),
        CoverPointDef(
            "env_legal",
            {
                "legal": Bin.values(1),
                "not_legal": Bin.ignore(Bin.values(0)),
            },
            description="[CK-ENV] S-SLOT-ENV: sampled legal flow at monitor check with zero legal-domain violations (premise only)",
        ),
        CoverPointDef(
            "env_violation",
            {
                "violation": Bin.values(1),
                "none": Bin.ignore(Bin.values(0)),
            },
            weight=0,
            description="[CK-ENV] S-SLOT-ENV: diagnostic distribution of legal-domain violations (comparator reports FAIL; not a coverage goal)",
        ),
    ),
    (
        CrossDef(
            "env_rule_x_legal",
            ("env_rule", "env_legal"),
            description="[CK-ENV] S-SLOT-ENV: each legal-domain rule checked on a legal flow",
        ),
    ),
    description="FG-API FC-SLOT CK-ENV environment legal-stimulus premise coverage (not DUT correctness proof).",
)

SLOT_DEF = CoverGroupDef(
    "slot_alloc_result",
    (
        CoverPointDef(
            "slot_event",
            {
                "accept_empty": Bin.values("accept_empty"),
                "result_handshake": Bin.values("result_handshake"),
                "result_backpressured": Bin.values("result_backpressured"),
                "cache_handshake": Bin.values("cache_handshake"),
                "full_reject_no_release": Bin.values("full_reject_no_release"),
                "full_reject_same_release": Bin.values("full_reject_same_release"),
                "cache_candidate_result": Bin.values("cache_candidate_result"),
                "cache_candidate_bitmap": Bin.values("cache_candidate_bitmap"),
                "cache_candidate_last_hptw": Bin.values("cache_candidate_last_hptw"),
                "share_opportunity_no_cache": Bin.values("share_opportunity_no_cache"),
                "no_candidate_idle": Bin.values("no_candidate_idle"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-SLOT] S-SLOT-ALLOC-OUT/S-SLOT-FULL-RELEASE/S-SLOT-REQCACHE: classified slot allocation/result/backpressure/full-slot/reqcache events from entry/out/cache handshake snapshots",
        ),
        CoverPointDef(
            "alloc_slot",
            {
                "slot0": Bin.values(0),
                "slot1": Bin.values(1),
                "slot2": Bin.values(2),
                "slot3": Bin.values(3),
                "slot4": Bin.values(4),
                "slot5": Bin.values(5),
                "na": Bin.ignore(Bin.values(-1)),
            },
            description="[CK-SLOT] S-SLOT-ALLOC-OUT/S-SLOT-FULL-RELEASE: lowest free slot number assigned at io_in_valid&&io_in_ready (io_out_bits_id low 3 bits)",
        ),
        CoverPointDef(
            "release_slot",
            {
                "slot0": Bin.values(0),
                "slot1": Bin.values(1),
                "slot2": Bin.values(2),
                "slot3": Bin.values(3),
                "slot4": Bin.values(4),
                "slot5": Bin.values(5),
                "na": Bin.ignore(Bin.values(-1)),
            },
            description="[CK-SLOT] S-SLOT-ALLOC-OUT/S-SLOT-REQCACHE: slot number released at result or cache handshake edge",
        ),
        CoverPointDef(
            "full_wait_kind",
            {
                "wait_no_handshake": Bin.values("wait_no_handshake"),
                "wait_with_handshake": Bin.values("wait_with_handshake"),
                "none": Bin.ignore(Bin.values("none")),
            },
            description="[CK-WAIT] S-SLOT-WAITCOVER: full-slot entry valid&&!ready wait observed without/with same-cycle result or cache handshake",
        ),
    ),
    description="FG-API FC-SLOT CK-SLOT/CK-WAIT slot allocation, result, backpressure, full-slot wait and reqcache coverage.",
)

# ---------------------------------------------------------------------------
# FG-CORE / FC-READ / CK-MEM
# ---------------------------------------------------------------------------

READ_PROTECT_DEF = CoverGroupDef(
    "read_protect",
    (
        CoverPointDef(
            "pmp0_resp",
            {
                "ok": Bin.values(0),
                "ld_only": Bin.values(1),
                "mmio_only": Bin.values(2),
                "both": Bin.values(3),
            },
            description="[CK-MEM] S-READ-DIRECT-AF: io_pmp_0_resp_ld/mmio 2-bit code sampled on the registered-address pmp0 decision cycle",
        ),
        CoverPointDef(
            "direct_path_kind",
            {
                "s2xlate0": Bin.values(0),
                "s2xlate1": Bin.values(1),
            },
            description="[CK-MEM] S-READ-DIRECT-AF: direct non-jump entry mode io_in_bits_req_info_s2xlate sampled from the accepted slot record (legal modes 0/1; mode 2 deferred)",
        ),
        CoverPointDef(
            "vpn_low3",
            {
                "low0": Bin.values(0),
                "low1": Bin.values(1),
                "low2": Bin.values(2),
                "low3": Bin.values(3),
                "low4": Bin.values(4),
                "low5": Bin.values(5),
                "low6": Bin.values(6),
                "low7": Bin.values(7),
            },
            description="[CK-MEM] S-READ-VALUE-BUFFER: io_in_bits_req_info_vpn[2:0] from the accepted slot record, including COV-MEM boundary 0 and 7",
        ),
        CoverPointDef(
            "direct_fault_result",
            {
                "protect_fault": Bin.values("protect_fault"),
                "normal_read": Bin.values("normal_read"),
            },
            description="[CK-MEM] S-READ-DIRECT-AF: result af vs independent read issue classification after the pmp0 decision",
        ),
    ),
    (
        CrossDef(
            "pmp0_resp_x_direct_path",
            ("pmp0_resp", "direct_path_kind"),
            description="[CK-MEM] S-READ-DIRECT-AF: pmp0 decision outcome on both legal direct modes 0 and 1",
        ),
    ),
    description="FG-CORE FC-READ CK-MEM direct protection, address alignment and pmp0 fault coverage.",
)

READ_ISSUE_DEF = CoverGroupDef(
    "read_issue_share",
    (
        CoverPointDef(
            "issue_event",
            {
                "issue_first": Bin.values("issue_first"),
                "share_same_cycle": Bin.values("share_same_cycle"),
                "share_wait_merge": Bin.values("share_wait_merge"),
                "no_share_diff_s2xlate": Bin.values("no_share_diff_s2xlate"),
                "no_share_diff_vpn_high": Bin.values("no_share_diff_vpn_high"),
                "source_ppn_diff_still_share": Bin.values("source_ppn_diff_still_share"),
                "mask_blocks_slot": Bin.values("mask_blocks_slot"),
                "backpressure_no_issue": Bin.values("backpressure_no_issue"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-ISSUE-SHARE: read issue/share/mask/backpressure event classified from io_mem_req_valid/ready/bits_id/addr and io_mem_resp_valid/id snapshots",
        ),
        CoverPointDef(
            "rr_grant_slot",
            {
                "slot0": Bin.values(0),
                "slot1": Bin.values(1),
                "slot2": Bin.values(2),
                "slot3": Bin.values(3),
                "slot4": Bin.values(4),
                "slot5": Bin.values(5),
                "na": Bin.ignore(Bin.values(-1)),
            },
            description="[CK-MEM] S-READ-ISSUE-SHARE: granted slot at io_mem_req_valid&&io_mem_req_ready (io_mem_req_bits_id low 3 bits)",
        ),
        CoverPointDef(
            "mask_state",
            {
                "masked_slot_excluded": Bin.values("masked_slot_excluded"),
                "unmasked_slot_granted": Bin.values("unmasked_slot_granted"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-ISSUE-SHARE: io_mem_req_mask_N effect on the candidate/grant set at the issue decision cycle",
        ),
        CoverPointDef(
            "bypass_kind",
            {
                "direct_result": Bin.values("direct_result"),
                "bitmap": Bin.values("bitmap"),
                "last_hptw": Bin.values("last_hptw"),
                "blocked_by_latch": Bin.values("blocked_by_latch"),
                "no_bypass": Bin.values("no_bypass"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-BYPASS-LATCH: same-cycle return bypass branch (mode 0/1 or mode 3 abnormal -> result/bitmap, mode 3 normal -> last hptw) classified from io_mem_resp_valid and io_mem_flush_latch_<id>",
        ),
        CoverPointDef(
            "flush_latch",
            {
                "latch_low": Bin.values("latch_low"),
                "latch_high": Bin.values("latch_high"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-BYPASS-LATCH: io_mem_flush_latch_<resp_id> value at the same-cycle return bypass check",
        ),
    ),
    (
        CrossDef(
            "bypass_x_latch",
            ("bypass_kind", "flush_latch"),
            include=(
                ("direct_result", "latch_low"),
                ("bitmap", "latch_low"),
                ("last_hptw", "latch_low"),
                ("blocked_by_latch", "latch_high"),
                ("no_bypass", "latch_low"),
                ("no_bypass", "latch_high"),
            ),
            description="[CK-MEM] S-READ-BYPASS-LATCH: bypass branch crossed with per-id flush latch low/high",
        ),
    ),
    description="FG-CORE FC-READ CK-MEM read arbitration, same-key sharing, per-slot mask and same-cycle return bypass coverage.",
)

READ_VALUE_DEF = CoverGroupDef(
    "read_value_buffer",
    (
        CoverPointDef(
            "pte_index",
            {
                "idx0": Bin.values(0),
                "idx1": Bin.values(1),
                "idx2": Bin.values(2),
                "idx3": Bin.values(3),
                "idx4": Bin.values(4),
                "idx5": Bin.values(5),
                "idx6": Bin.values(6),
                "idx7": Bin.values(7),
            },
            description="[CK-MEM] S-READ-VALUE-BUFFER: io_mem_resp_bits_value 512-bit word PTE item index selected by vpn[2:0] at return sampling",
        ),
        CoverPointDef(
            "n_flag",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
            },
            description="[CK-MEM] S-READ-VALUE-BUFFER: extracted PTE N bit (PTE[63]) at read return",
        ),
        CoverPointDef(
            "level",
            {
                "l0": Bin.values(0),
                "l1": Bin.values(1),
                "l2": Bin.values(2),
                "l3": Bin.values(3),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-L3-ADDR: io_hptw_resp_bits_h_resp_entry_level at mode-3 read address composition",
        ),
        CoverPointDef(
            "l0_n_replace",
            {
                "l0_n0_no_replace": Bin.values("l0_n0_no_replace"),
                "l0_n1_replace_low4": Bin.values("l0_n1_replace_low4"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-L3-ADDR: level=0 N=0/1 replacement of low 4 PPN bits in hpaddr",
        ),
        CoverPointDef(
            "buffer_indicator",
            {
                "buffer_high": Bin.values("buffer_high"),
                "buffer_suppressed_consecutive": Bin.values("buffer_suppressed_consecutive"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-VALUE-BUFFER: io_mem_buffer_it_* asserted after return and suppressed when previous cycle was high",
        ),
        CoverPointDef(
            "way_info_latch",
            {
                "latched_on_buffer": Bin.values("latched_on_buffer"),
                "changed_after_latch": Bin.values("changed_after_latch"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-VALUE-BUFFER: io_l0_way_info bypassed and latched on the buffer cycle, later input change ignored",
        ),
        CoverPointDef(
            "rt_config_change",
            {
                "mpbmte": Bin.values("mpbmte"),
                "hpbmte": Bin.values("hpbmte"),
                "hgatp_mode": Bin.values("hgatp_mode"),
                "bme": Bin.values("bme"),
                "cmode": Bin.values("cmode"),
                "unchanged_control": Bin.values("unchanged_control"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM] S-READ-RT-CONFIG: single real-time csr input changed (or unchanged control) between entry accept and return/consume",
        ),
        CoverPointDef(
            "pmp1_resp",
            {
                "ok": Bin.values("ok"),
                "ld_only": Bin.values("ld_only"),
                "mmio_only": Bin.values("mmio_only"),
                "both": Bin.values("both"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-MEM, CK-HYP] S-READ-L3-ADDR/S-HYP-PMP1: io_pmp_1_resp_ld/mmio 2-bit code sampled on the registered hpaddr decision cycle",
        ),
    ),
    (
        CrossDef(
            "pte_index_x_n_flag",
            ("pte_index", "n_flag"),
            description="[CK-MEM] S-READ-VALUE-BUFFER: every PTE item index 0..7 with both N=0 and N=1",
        ),
    ),
    description="FG-CORE FC-READ CK-MEM PTE extraction, N replacement, mode-3 address levels, buffer timing, way latch and realtime config coverage.",
)

# ---------------------------------------------------------------------------
# FG-CORE / FC-HYP / CK-HYP
# ---------------------------------------------------------------------------

HYP_REQUEST_DEF = CoverGroupDef(
    "hyp_request",
    (
        CoverPointDef(
            "hptw_req_phase",
            {
                "ready_low_no_valid": Bin.values("ready_low_no_valid"),
                "ready_high_valid": Bin.values("ready_high_valid"),
                "ready_high_flushed": Bin.values("ready_high_flushed"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-ISSUE-ARB: io_hptw_req_ready/io_hptw_req_valid/flush relation from translation request handshake snapshots",
        ),
        CoverPointDef(
            "candidate_class",
            {
                "first_only": Bin.values("first_only"),
                "last_only": Bin.values("last_only"),
                "both": Bin.values("both"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-ISSUE-ARB: first (state=1) vs last (state=7) translation candidate classes present at request decision",
        ),
        CoverPointDef(
            "grant_class",
            {
                "first": Bin.values("first"),
                "last": Bin.values("last"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-ISSUE-ARB: granted translation class at io_hptw_req_valid&&io_hptw_req_ready",
        ),
        CoverPointDef(
            "grant_slot",
            {
                "slot0": Bin.values(0),
                "slot1": Bin.values(1),
                "slot2": Bin.values(2),
                "slot3": Bin.values(3),
                "slot4": Bin.values(4),
                "slot5": Bin.values(5),
                "na": Bin.ignore(Bin.values(-1)),
            },
            description="[CK-HYP] S-HYP-ISSUE-ARB: zero-extended slot id at io_hptw_req_valid&&io_hptw_req_ready",
        ),
        CoverPointDef(
            "payload_source",
            {
                "from_entry_ppn": Bin.values("from_entry_ppn"),
                "from_pte_ppn": Bin.values("from_pte_ppn"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-ISSUE-ARB: io_hptw_req_bits_gvpn source (first request from entry ppn, last request from PTE page number)",
        ),
        CoverPointDef(
            "resp_match",
            {
                "match": Bin.values("match"),
                "wrong_id": Bin.values("wrong_id"),
                "wrong_tag": Bin.values("wrong_tag"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-RESP-MATCH: io_hptw_resp_valid id/tag match classification against the waiting slot",
        ),
    ),
    (
        CrossDef(
            "candidate_x_grant",
            ("candidate_class", "grant_class"),
            include=(
                ("first_only", "first"),
                ("last_only", "last"),
                ("both", "first"),
            ),
            description="[CK-HYP] S-HYP-ISSUE-ARB: legal candidate class to grant class mapping (first priority over last)",
        ),
    ),
    description="FG-CORE FC-HYP CK-HYP translation request gating, first-over-last arbitration and response matching coverage.",
)

HYP_FAULT_DEF = CoverGroupDef(
    "hyp_fault",
    (
        CoverPointDef(
            "first_fault_kind",
            {
                "none": Bin.values("none"),
                "gaf": Bin.values("gaf"),
                "gpf": Bin.values("gpf"),
                "no_read_perm_gpf": Bin.values("no_read_perm_gpf"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-FIRST-FAULT: first translation fault classification from io_hptw_resp gpf/gaf/perm_r and result first_s2xlate_fault",
        ),
        CoverPointDef(
            "last_fault_kind",
            {
                "none": Bin.values("none"),
                "gpf": Bin.values("gpf"),
                "gaf": Bin.values("gaf"),
                "both": Bin.values("both"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-LAST-FAULT: last translation gpf/gaf recorded into io_out_bits_h_resp_gpf/gaf",
        ),
        CoverPointDef(
            "pte_gate_reason",
            {
                "pass": Bin.values("pass"),
                "reserved_nz": Bin.values("reserved_nz"),
                "pbmt3": Bin.values("pbmt3"),
                "unlicensed_pbmt": Bin.values("unlicensed_pbmt"),
                "invalid_nonleaf": Bin.values("invalid_nonleaf"),
                "write_only": Bin.values("write_only"),
                "n_low4_not8": Bin.values("n_low4_not8"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-PTE-GATE: single-condition PTE gate outcome before last translation request",
        ),
        CoverPointDef(
            "pbmte_select",
            {
                "mpbmte_mode0": Bin.values("mpbmte_mode0"),
                "hpbmte_nonzero": Bin.values("hpbmte_nonzero"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-PTE-GATE: io_csr_mPBMTE (mode 0) vs io_csr_hPBMTE (nonzero) selection at PBMT permission check",
        ),
        CoverPointDef(
            "mode_range",
            {
                "mode8_inrange": Bin.values("mode8_inrange"),
                "mode8_out": Bin.values("mode8_out"),
                "mode9_inrange": Bin.values("mode9_inrange"),
                "mode9_out": Bin.values("mode9_out"),
                "other_mode_no_range": Bin.values("other_mode_no_range"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP] S-HYP-MODE-RANGE: io_csr_hgatp_mode 8 high-15 / mode 9 high-6 / other-mode range check outcome",
        ),
        CoverPointDef(
            "pmp1_resp",
            {
                "ok": Bin.values("ok"),
                "ld_only": Bin.values("ld_only"),
                "mmio_only": Bin.values("mmio_only"),
                "both": Bin.values("both"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-HYP, CK-MEM] S-HYP-PMP1/S-READ-L3-ADDR: io_pmp_1_resp_ld/mmio sampled on the first-translation pmp1 decision cycle",
        ),
    ),
    description="FG-CORE FC-HYP CK-HYP translation fault attribution, PTE gate, mode range and pmp1 protection coverage.",
)

# ---------------------------------------------------------------------------
# FG-CORE / FC-BIT / CK-BIT
# ---------------------------------------------------------------------------

BITMAP_DEF = CoverGroupDef(
    "bitmap_request",
    (
        CoverPointDef(
            "bitmap_source",
            {
                "jmp_entry": Bin.values("jmp_entry"),
                "read_derived": Bin.values("read_derived"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-JUMP/S-BIT-READ-DERIVED: explicit jump bitmap candidate vs ordinary read-derived candidate at io_bitmap_req handshake",
        ),
        CoverPointDef(
            "bitmap_enable",
            {
                "enabled": Bin.values("enabled"),
                "disabled": Bin.values("disabled"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-JUMP/S-BIT-READ-DERIVED: real-time bitmap_enable (io_csr_mbmc_BME & ~io_csr_mbmc_CMODE) at request generation and result af evaluation",
        ),
        CoverPointDef(
            "arb_group",
            {
                "high_group": Bin.values("high_group"),
                "low_group": Bin.values("low_group"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-ARB: winning bitmap arbitration group at io_bitmap_req_valid&&io_bitmap_req_ready",
        ),
        CoverPointDef(
            "arb_turn",
            {
                "reset_high_first": Bin.values("reset_high_first"),
                "alternate_high": Bin.values("alternate_high"),
                "alternate_low": Bin.values("alternate_low"),
                "within_group_history_hit": Bin.values("within_group_history_hit"),
                "within_group_fallback_low": Bin.values("within_group_fallback_low"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-ARB: two-group alternation and within-group history/low-number selection observed at bitmap request grants",
        ),
        CoverPointDef(
            "req_ready_phase",
            {
                "backpressured": Bin.values("backpressured"),
                "handshaked": Bin.values("handshaked"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-ARB: io_bitmap_req_ready backpressure vs accepted request phase",
        ),
        CoverPointDef(
            "resp_id_match",
            {
                "matched": Bin.values("matched"),
                "mismatched": Bin.values("mismatched"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-SHARE-RESP: io_bitmap_resp_bits_id match against waiting ids at io_bitmap_resp_valid&&io_bitmap_resp_ready",
        ),
        CoverPointDef(
            "share_kind",
            {
                "single": Bin.values("single"),
                "shared_same_page": Bin.values("shared_same_page"),
                "not_shared_diff_page": Bin.values("not_shared_diff_page"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-SHARE-RESP: same low-36-bit page sharing vs different page non-sharing of selected bitmap request id",
        ),
        CoverPointDef(
            "bitmap_cf",
            {
                "cf0": Bin.values("cf0"),
                "cf1": Bin.values("cf1"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-JUMP/S-BIT-READ-DERIVED: CF bit written from matching bitmap response and observed in result",
        ),
        CoverPointDef(
            "af_cause",
            {
                "no_af": Bin.values("no_af"),
                "protect_af": Bin.values("protect_af"),
                "cf_af_enabled": Bin.values("cf_af_enabled"),
                "cf_ignored_disabled": Bin.values("cf_ignored_disabled"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-BIT] S-BIT-JUMP/S-BIT-READ-DERIVED: result af cause from protect fault and real-time bitmap_enable & cf",
        ),
    ),
    (
        CrossDef(
            "enable_x_cf",
            ("bitmap_enable", "bitmap_cf"),
            include=(
                ("enabled", "cf0"),
                ("enabled", "cf1"),
                ("disabled", "cf0"),
                ("disabled", "cf1"),
            ),
            description="[CK-BIT] S-BIT-JUMP/S-BIT-READ-DERIVED: COV-BIT real-time bitmap enable crossed with CF 0/1",
        ),
    ),
    description="FG-CORE FC-BIT CK-BIT jump/read-derived bitmap request, two-group arbitration, sharing, response match and enable/CF gating coverage.",
)

# ---------------------------------------------------------------------------
# FG-RECOVERY / FC-FLUSH / CK-KILL, CK-PERF
# ---------------------------------------------------------------------------

FLUSH_DEF = CoverGroupDef(
    "flush_cancel",
    (
        CoverPointDef(
            "flush_source",
            {
                "sfence": Bin.values("sfence"),
                "satp": Bin.values("satp"),
                "vsatp": Bin.values("vsatp"),
                "hgatp": Bin.values("hgatp"),
                "priv_virt": Bin.values("priv_virt"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-KILL] S-FLUSH-FIVE: one-hot flush source (io_sfence_valid, io_csr_satp/vsatp/hgatp_changed, io_csr_priv_virtChanged) observed at the flush cycle",
        ),
        CoverPointDef(
            "flush_phase",
            {
                "during": Bin.values("during"),
                "after": Bin.values("after"),
                "recovered": Bin.values("recovered"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-KILL] S-FLUSH-FIVE: flush timeline phase (flush cycle, next cycle after flush, recovered new-key flow)",
        ),
        CoverPointDef(
            "flush_target_masked",
            {
                "mem_masked": Bin.values("mem_masked"),
                "hptw_masked": Bin.values("hptw_masked"),
                "bitmap_masked": Bin.values("bitmap_masked"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-KILL] S-FLUSH-FIVE: target request (io_mem_req/io_hptw_req/io_bitmap_req valid) forced to 0 on the flush cycle while candidate exists",
        ),
        CoverPointDef(
            "flush_ready_preserved",
            {
                "entry_ready_preserved": Bin.values("entry_ready_preserved"),
                "out_valid_preserved": Bin.values("out_valid_preserved"),
                "cache_valid_preserved": Bin.values("cache_valid_preserved"),
                "bitmap_resp_ready_preserved": Bin.values("bitmap_resp_ready_preserved"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-KILL] S-FLUSH-FIVE: visible io_in_ready/io_out_valid/io_cache_valid/io_bitmap_resp_ready not directly lowered by flush",
        ),
        CoverPointDef(
            "flush_cancel_effect",
            {
                "entry_hs_dropped": Bin.values("entry_hs_dropped"),
                "old_result_invalid": Bin.values("old_result_invalid"),
                "old_cache_invalid": Bin.values("old_cache_invalid"),
                "recovered_new_accept": Bin.values("recovered_new_accept"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-KILL] S-FLUSH-FIVE: flush cancellation effects on entry handshake, old result/cache validity and recovered new acceptance",
        ),
        CoverPointDef(
            "reset_event",
            {
                "reset_cleared_occupied": Bin.values("reset_cleared_occupied"),
                "reset_cleared_arb_history": Bin.values("reset_cleared_arb_history"),
                "reset_released_accept": Bin.values("reset_released_accept"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-KILL] S-FLUSH-RESET: asynchronous io_reset clearing slot occupancy and arbitration history, and acceptance after release",
        ),
        CoverPointDef(
            "arb_history_compare",
            {
                "flush_preserves_history": Bin.values("flush_preserves_history"),
                "reset_clears_history": Bin.values("reset_clears_history"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-KILL] S-FLUSH-RESET: post-flush vs post-reset arbitration grant order compared with the independent history ledger",
        ),
        CoverPointDef(
            "cfg_change_no_flush",
            {
                "bme": Bin.values("bme"),
                "cmode": Bin.values("cmode"),
                "mpbmte": Bin.values("mpbmte"),
                "hpbmte": Bin.values("hpbmte"),
                "hgatp_mode": Bin.values("hgatp_mode"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-KILL] S-FLUSH-CFG: single real-time configuration change with slots in flight and no flush source active",
        ),
    ),
    (
        CrossDef(
            "source_x_phase",
            ("flush_source", "flush_phase"),
            include=tuple(
                (source, phase)
                for source in ("sfence", "satp", "vsatp", "hgatp", "priv_virt")
                for phase in ("during", "after", "recovered")
            ),
            description="[CK-KILL] S-FLUSH-FIVE: each of the five flush sources observed during, after and after recovery",
        ),
    ),
    description="FG-RECOVERY FC-FLUSH CK-KILL flush gating/cancellation, reset clearing, arbitration-history contrast and non-flush config-change coverage.",
)

PERF_DEF = CoverGroupDef(
    "perf_stats",
    (
        CoverPointDef(
            "perf_event_seen",
            {
                "entry_handshake": Bin.values("entry_handshake"),
                "entry_blocked": Bin.values("entry_blocked"),
                "public_read_handshake": Bin.values("public_read_handshake"),
                "waiting_slots": Bin.values("waiting_slots"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-PERF] S-PERF-STATS: each of io_perf_0..3_value observed nonzero for its event class (entry handshake, entry blocked, public read handshake, waiting memory slots)",
        ),
        CoverPointDef(
            "perf_delay",
            {
                "two_cycle_delay_checked": Bin.values("two_cycle_delay_checked"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-PERF] S-PERF-STATS: io_perf_0..3_value matched the known event history two rising edges earlier",
        ),
        CoverPointDef(
            "perf_special",
            {
                "counted_on_flush_cycle": Bin.values("counted_on_flush_cycle"),
                "not_cleared_by_reset": Bin.values("not_cleared_by_reset"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-PERF] S-PERF-STATS: statistics counted on a flush cycle and retained across reset",
        ),
        CoverPointDef(
            "perf_width",
            {
                "zero_extended_6bit": Bin.values("zero_extended_6bit"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="[CK-PERF] S-PERF-STATS: 1/1/1/3-bit counters observed zero-extended to 6 bits on io_perf_0..3_value",
        ),
    ),
    description="FG-RECOVERY FC-FLUSH CK-PERF performance counter event mapping, two-cycle latency, flush/reset behavior and width coverage.",
)

# ---------------------------------------------------------------------------
# Formal group instances and sampling entries
# ---------------------------------------------------------------------------

ENV_LEGAL_COVERAGE = ENV_LEGAL_DEF.instantiate("llptw.env_legal_domain")
SLOT_COVERAGE = SLOT_DEF.instantiate("llptw.slot_alloc_result")
READ_PROTECT_COVERAGE = READ_PROTECT_DEF.instantiate("llptw.read_protect")
READ_ISSUE_COVERAGE = READ_ISSUE_DEF.instantiate("llptw.read_issue_share")
READ_VALUE_COVERAGE = READ_VALUE_DEF.instantiate("llptw.read_value_buffer")
HYP_REQUEST_COVERAGE = HYP_REQUEST_DEF.instantiate("llptw.hyp_request")
HYP_FAULT_COVERAGE = HYP_FAULT_DEF.instantiate("llptw.hyp_fault")
BITMAP_COVERAGE = BITMAP_DEF.instantiate("llptw.bitmap_request")
FLUSH_COVERAGE = FLUSH_DEF.instantiate("llptw.flush_cancel")
PERF_COVERAGE = PERF_DEF.instantiate("llptw.perf_stats")

FORMAL_GROUPS = {
    "env_legal_domain": ENV_LEGAL_COVERAGE,
    "slot_alloc_result": SLOT_COVERAGE,
    "read_protect": READ_PROTECT_COVERAGE,
    "read_issue_share": READ_ISSUE_COVERAGE,
    "read_value_buffer": READ_VALUE_COVERAGE,
    "hyp_request": HYP_REQUEST_COVERAGE,
    "hyp_fault": HYP_FAULT_COVERAGE,
    "bitmap_request": BITMAP_COVERAGE,
    "flush_cancel": FLUSH_COVERAGE,
    "perf_stats": PERF_COVERAGE,
}


def sample_env_legal(rule="na", legal=False, violation=False):
    """[CK-ENV] Sample one legal-domain premise check from the env monitor."""
    return ENV_LEGAL_COVERAGE.sample(
        {
            "env_rule": rule,
            "env_legal": 1 if legal else 0,
            "env_violation": 1 if violation else 0,
        }
    )


def sample_slot_event(event="na", alloc_slot=-1, release_slot=-1, full_wait="none"):
    """[CK-SLOT, CK-WAIT] Sample one slot/result/reqcache/wait event snapshot."""
    return SLOT_COVERAGE.sample(
        {
            "slot_event": event,
            "alloc_slot": alloc_slot,
            "release_slot": release_slot,
            "full_wait_kind": full_wait,
        }
    )


def sample_read_protect(pmp0_code, path_mode, vpn_low3, fault_result):
    """[CK-MEM] Sample a direct-read pmp0 decision (code 0=ok,1=ld,2=mmio,3=both)."""
    return READ_PROTECT_COVERAGE.sample(
        {
            "pmp0_resp": pmp0_code,
            "direct_path_kind": path_mode,
            "vpn_low3": vpn_low3,
            "direct_fault_result": fault_result,
        }
    )


def sample_read_issue(
    event="na",
    slot=-1,
    mask_state="na",
    bypass_kind="na",
    flush_latch="na",
):
    """[CK-MEM] Sample a read issue/share/mask/bypass snapshot."""
    return READ_ISSUE_COVERAGE.sample(
        {
            "issue_event": event,
            "rr_grant_slot": slot,
            "mask_state": mask_state,
            "bypass_kind": bypass_kind,
            "flush_latch": flush_latch,
        }
    )


def sample_read_value(
    pte_index=-1,
    n_flag=-1,
    level="na",
    l0_n_replace="na",
    buffer_indicator="na",
    way_info_latch="na",
    rt_config="na",
    pmp1_resp="na",
):
    """[CK-MEM, CK-HYP] Sample PTE extraction, level/N address, buffer, way and pmp1 state."""
    return READ_VALUE_COVERAGE.sample(
        {
            "pte_index": pte_index,
            "n_flag": n_flag,
            "level": level,
            "l0_n_replace": l0_n_replace,
            "buffer_indicator": buffer_indicator,
            "way_info_latch": way_info_latch,
            "rt_config_change": rt_config,
            "pmp1_resp": pmp1_resp,
        }
    )


def sample_hyp_request(
    phase="na",
    candidate_class="na",
    grant_class="na",
    grant_slot=-1,
    payload_source="na",
    resp_match="na",
):
    """[CK-HYP] Sample a translation request gating/arbitration/response-match snapshot."""
    return HYP_REQUEST_COVERAGE.sample(
        {
            "hptw_req_phase": phase,
            "candidate_class": candidate_class,
            "grant_class": grant_class,
            "grant_slot": grant_slot,
            "payload_source": payload_source,
            "resp_match": resp_match,
        }
    )


def sample_hyp_fault(
    first_fault_kind="na",
    last_fault_kind="na",
    pte_gate_reason="na",
    pbmte_select="na",
    mode_range="na",
    pmp1_resp="na",
):
    """[CK-HYP] Sample translation fault/PTE gate/mode range/pmp1 outcomes."""
    return HYP_FAULT_COVERAGE.sample(
        {
            "first_fault_kind": first_fault_kind,
            "last_fault_kind": last_fault_kind,
            "pte_gate_reason": pte_gate_reason,
            "pbmte_select": pbmte_select,
            "mode_range": mode_range,
            "pmp1_resp": pmp1_resp,
        }
    )


def sample_bitmap(
    source="na",
    enable="na",
    arb_group="na",
    arb_turn="na",
    req_phase="na",
    resp_id_match="na",
    share_kind="na",
    cf="na",
    af_cause="na",
):
    """[CK-BIT] Sample bitmap request/arbitration/sharing/response/af outcomes."""
    return BITMAP_COVERAGE.sample(
        {
            "bitmap_source": source,
            "bitmap_enable": enable,
            "arb_group": arb_group,
            "arb_turn": arb_turn,
            "req_ready_phase": req_phase,
            "resp_id_match": resp_id_match,
            "share_kind": share_kind,
            "bitmap_cf": cf,
            "af_cause": af_cause,
        }
    )


def sample_flush(
    source="na",
    phase="na",
    target_masked="na",
    ready_preserved="na",
    cancel_effect="na",
    reset_event="na",
    arb_history="na",
    cfg_change="na",
):
    """[CK-KILL] Sample flush/reset/arbitration-history/config-change snapshots."""
    return FLUSH_COVERAGE.sample(
        {
            "flush_source": source,
            "flush_phase": phase,
            "flush_target_masked": target_masked,
            "flush_ready_preserved": ready_preserved,
            "flush_cancel_effect": cancel_effect,
            "reset_event": reset_event,
            "arb_history_compare": arb_history,
            "cfg_change_no_flush": cfg_change,
        }
    )


def sample_perf(event_seen="na", delay="na", special="na", width="na"):
    """[CK-PERF] Sample observed performance counter event/latency/reset behavior."""
    return PERF_COVERAGE.sample(
        {
            "perf_event_seen": event_seen,
            "perf_delay": delay,
            "perf_special": special,
            "perf_width": width,
        }
    )

SAMPLING_MODE = "monitor_transaction_sample"

SAMPLING_ENTRIES = {
    "llptw.env_legal_domain": {
        "definition": ENV_LEGAL_DEF,
        "group": ENV_LEGAL_COVERAGE,
        "entry": sample_env_legal,
        "phase": "env monitor/assertion on each checked legal-domain event",
        "checkpoints": ("CK-ENV",),
    },
    "llptw.slot_alloc_result": {
        "definition": SLOT_DEF,
        "group": SLOT_COVERAGE,
        "entry": sample_slot_event,
        "phase": "slot monitor at entry/out/cache handshake and full-wait snapshots",
        "checkpoints": ("CK-SLOT", "CK-WAIT"),
    },
    "llptw.read_protect": {
        "definition": READ_PROTECT_DEF,
        "group": READ_PROTECT_COVERAGE,
        "entry": sample_read_protect,
        "phase": "direct-read monitor on the pmp0 decision cycle",
        "checkpoints": ("CK-MEM",),
    },
    "llptw.read_issue_share": {
        "definition": READ_ISSUE_DEF,
        "group": READ_ISSUE_COVERAGE,
        "entry": sample_read_issue,
        "phase": "memory-request monitor at issue/mask/backpressure and same-cycle return",
        "checkpoints": ("CK-MEM",),
    },
    "llptw.read_value_buffer": {
        "definition": READ_VALUE_DEF,
        "group": READ_VALUE_COVERAGE,
        "entry": sample_read_value,
        "phase": "read-return/buffer/pmp1 monitor snapshot",
        "checkpoints": ("CK-MEM", "CK-HYP"),
    },
    "llptw.hyp_request": {
        "definition": HYP_REQUEST_DEF,
        "group": HYP_REQUEST_COVERAGE,
        "entry": sample_hyp_request,
        "phase": "translation request/response monitor handshake snapshot",
        "checkpoints": ("CK-HYP",),
    },
    "llptw.hyp_fault": {
        "definition": HYP_FAULT_DEF,
        "group": HYP_FAULT_COVERAGE,
        "entry": sample_hyp_fault,
        "phase": "translation response/PTE-gate/mode-range/pmp1 monitor snapshot",
        "checkpoints": ("CK-HYP", "CK-MEM"),
    },
    "llptw.bitmap_request": {
        "definition": BITMAP_DEF,
        "group": BITMAP_COVERAGE,
        "entry": sample_bitmap,
        "phase": "bitmap request/response/result monitor snapshot",
        "checkpoints": ("CK-BIT",),
    },
    "llptw.flush_cancel": {
        "definition": FLUSH_DEF,
        "group": FLUSH_COVERAGE,
        "entry": sample_flush,
        "phase": "flush/reset/config-change monitor timeline snapshot",
        "checkpoints": ("CK-KILL",),
    },
    "llptw.perf_stats": {
        "definition": PERF_DEF,
        "group": PERF_COVERAGE,
        "entry": sample_perf,
        "phase": "known-history perf output monitor snapshot",
        "checkpoints": ("CK-PERF",),
    },
}

# ---------------------------------------------------------------------------
# Auxiliary selftest group (capture=False) and consistency checks
# ---------------------------------------------------------------------------

SELFTEST_DEF = CoverGroupDef(
    "coverage_selftest",
    (
        CoverPointDef(
            "probe",
            {
                "alpha": Bin.values("alpha"),
                "beta": Bin.values("beta"),
                "na": Bin.ignore(Bin.values("na")),
            },
            description="SELFTEST auxiliary local-hit probe for report() assertions; capture=False, not a formal goal",
        ),
        CoverPointDef(
            "gated",
            {
                "gated_hit": Bin.values(1),
                "gated_ignore": Bin.ignore(Bin.values(0)),
            },
            description="SELFTEST auxiliary gating probe; capture=False, not a formal goal",
        ),
    ),
    (
        CrossDef(
            "probe_x_gated",
            ("probe", "gated"),
            description="SELFTEST auxiliary local cross probe; capture=False, not a formal goal",
        ),
    ),
    description="Auxiliary coverage-definition self-test group (capture=False); never merged into formal functional coverage.",
)

SELFTEST_COVERAGE = SELFTEST_DEF.instantiate("llptw.coverage_selftest", capture=False)


def _literal_checkpoint_refs():
    text = Path(__file__).read_text(encoding="utf-8")
    refs = set()
    for match in re.finditer(r'description="\[([^\]]+)\]', text):
        for token in match.group(1).split(","):
            token = token.strip()
            if token.startswith("CK-"):
                refs.add(token)
    return refs


def run_coverage_selftest():
    """Local coverage-definition self-check (capture=False; never touches formal groups)."""
    assert set(CHECKPOINT_COVERAGE) == set(PLANNED_CHECKPOINTS)
    refs = _literal_checkpoint_refs()
    assert refs == set(PLANNED_CHECKPOINTS), f"checkpoint literal mismatch: {sorted(refs)}"
    assert not (refs & set(DEFERRED_CHECKPOINTS)), "deferred checkpoint must not have formal bins"
    for name, group in FORMAL_GROUPS.items():
        assert group is not None, name
    SELFTEST_COVERAGE.reset()
    SELFTEST_COVERAGE.sample({"probe": "alpha", "gated": 1})
    SELFTEST_COVERAGE.sample({"probe": "beta", "gated": 1})
    SELFTEST_COVERAGE.sample({"probe": "na", "gated": 0})
    report = SELFTEST_COVERAGE.report()
    points = report["points"]
    assert points[0]["counts"].get("alpha") == 1
    assert points[0]["counts"].get("beta") == 1
    assert points[1]["counts"].get("gated_hit") == 2
    assert not SELFTEST_COVERAGE.uncovered()
    return report


__all__ = [
    "PLANNED_CHECKPOINTS",
    "DEFERRED_CHECKPOINTS",
    "CHECKPOINT_COVERAGE",
    "FORMAL_GROUPS",
    "SAMPLING_MODE",
    "SAMPLING_ENTRIES",
    "SELFTEST_COVERAGE",
    "sample_env_legal",
    "sample_slot_event",
    "sample_read_protect",
    "sample_read_issue",
    "sample_read_value",
    "sample_hyp_request",
    "sample_hyp_fault",
    "sample_bitmap",
    "sample_flush",
    "sample_perf",
    "run_coverage_selftest",
]
