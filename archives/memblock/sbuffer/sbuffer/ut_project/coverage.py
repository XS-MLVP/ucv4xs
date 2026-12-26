"""Functional coverage model for the Sbuffer DUT.

The definitions below follow ut_project/docs/spec/design/Sbuffer.md and
ut_project/docs/spec/verification/Sbuffer.md. Each formal covergroup corresponds
to one requirement FC-* and is linked to its design behavior group FG-* and
checkpoint CK-* in the description. Every coverage point starts with a bracketed
CK tag so checkpoint <-> coverage association is explicit and machine-readable.

Sampling is transaction-field based: the environment monitor/scoreboard consumer
captures one immutable DUT snapshot and calls sample_group() with the observed
values. This module only declares the model and sampling entry; no run-time hit
or PASS claim is made here. Formal groups keep capture=True (the default) so the
same-round functional coverage JSON can be checked by later RunToffee runs.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


FC_ENQ_01 = CoverGroupDef(
    "FC-ENQ-01",
    (
        CoverPointDef(
            "accept_pattern",
            {
                "port0_only": Bin.values("port0_only"),
                "port1_only": Bin.values("port1_only"),
                "dual_same_cycle": Bin.values("dual_same_cycle"),
                "port0_blocked": Bin.values("port0_blocked"),
                "port1_blocked_by_port0": Bin.values("port1_blocked_by_port0"),
            },
            description="[CK-ENQ-01] Accepted in.req[0/1] valid&&ready handshake pattern on the rising edge; sampled from in.req valid/ready and payload snapshot.",
        ),
    ),
    description="FG-ENQ / FC-ENQ-01 / CK-ENQ-01 (scenario S-ENQ-01): enqueue acceptance and port1 ready dependency; counted from observed in.req handshake at rising edge.",
    goal=100.0,
)

FC_ENQ_02 = CoverGroupDef(
    "FC-ENQ-02",
    (
        CoverPointDef(
            "row_action",
            {
                "insert_new_row": Bin.values("insert_new_row"),
                "merge_active_row": Bin.values("merge_active_row"),
                "same_ptag_inflight_new_row": Bin.values("same_ptag_inflight_new_row"),
            },
            description="[CK-ENQ-02] Row action for an accepted enqueue: insert new ptag, merge active ptag row, or allocate new row while same ptag is inflight; sampled from independent row-model and DUT payload snapshots.",
        ),
    ),
    description="FG-ENQ / FC-ENQ-02 / CK-ENQ-02 (scenario S-ENQ-02): merge/insert selection and same-ptag inflight behavior; counted from accepted-request history and observed forward/dcache payload.",
    goal=100.0,
)

FC_ENQ_03 = CoverGroupDef(
    "FC-ENQ-03",
    (
        CoverPointDef(
            "dual_port_overlap",
            {
                "different_ptag": Bin.values("different_ptag"),
                "same_ptag_different_lane": Bin.values("same_ptag_different_lane"),
                "same_ptag_disjoint_bytes": Bin.values("same_ptag_disjoint_bytes"),
                "same_ptag_overlap_port1_wins": Bin.values("same_ptag_overlap_port1_wins"),
            },
            description="[CK-ENQ-03] Same-cycle dual-port interaction: different ptag, same ptag different lane, disjoint bytes, or overlapping bytes where port1 wins; sampled from the two accepted requests and independent byte model.",
        ),
    ),
    description="FG-ENQ / FC-ENQ-03 / CK-ENQ-03 (scenario S-ENQ-03): same-cycle two-port enqueue merge/overlap semantics; counted from accepted dual-port snapshot and observed row bytes.",
    goal=100.0,
)

FC_ENQ_04 = CoverGroupDef(
    "FC-ENQ-04",
    (
        CoverPointDef(
            "lane_selection",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            description="[CK-ENQ-04] addr[5:4] selects one of four 16B lanes in a 64B line; sampled from accepted in.req addr and observed forward/dcache lane bytes.",
        ),
        CoverPointDef(
            "write_shape",
            {
                "single_byte": Bin.values("single_byte"),
                "whole_lane": Bin.values("whole_lane"),
                "sparse_cross_byte": Bin.values("sparse_cross_byte"),
                "addr_low_nibble_varied": Bin.values("addr_low_nibble_varied"),
            },
            description="[CK-ENQ-04] Byte-mask shape and addr[3:0] variation for accepted writes; sampled from in.req mask/data/addr and compared lane bytes.",
        ),
        CoverPointDef(
            "wline_mode",
            {
                "wline0_partial": Bin.values(0),
                "wline1_zero_full_row": Bin.values(1),
            },
            description="[CK-ENQ-04] wline=0 byte-masked write vs wline=1 zero-payload full-row write in the parent legal domain; sampled from accepted in.req wline/data and full-row mask/data.",
        ),
    ),
    description="FG-ENQ / FC-ENQ-04 / CK-ENQ-04 (scenario S-ENQ-04): lane/byte mapping and wline zero-payload write; counted from accepted request fields and observed row content.",
    goal=100.0,
)

FC_ENQ_05 = CoverGroupDef(
    "FC-ENQ-05",
    (
        CoverPointDef(
            "capacity_event",
            {
                "full_sbFull_high": Bin.values("full_sbFull_high"),
                "full_insert_blocked": Bin.values("full_insert_blocked"),
                "full_merge_accepted": Bin.values("full_merge_accepted"),
                "release_insert_accepted": Bin.values("release_insert_accepted"),
                "release_sbFull_low": Bin.values("release_sbFull_low"),
            },
            description="[CK-ENQ-05] Capacity 16 full/restore events: sbFull high, insert blocked, merge accepted, release insert accepted, sbFull low; sampled from in.req ready, sbFull and independent row count.",
        ),
    ),
    description="FG-ENQ / FC-ENQ-05 / CK-ENQ-05 (scenario S-ENQ-05): 16-row capacity, sbFull registered behavior and recovery after hit_resp; counted from row count and observed ready/sbFull.",
    goal=100.0,
)

FC_ENQ_06 = CoverGroupDef(
    "FC-ENQ-06",
    (
        CoverPointDef(
            "cross_vtag_merge",
            {
                "merge_vtag_mismatch_drain": Bin.values("merge_vtag_mismatch_drain"),
                "write_vaddr_original_vtag": Bin.values("write_vaddr_original_vtag"),
                "drain_blocks_enqueue": Bin.values("drain_blocks_enqueue"),
                "drain_recovered": Bin.values("drain_recovered"),
            },
            description="[CK-ENQ-06] Cross-vtag merge triggers uarch drain, retains original vtag on write, blocks enqueue during drain and recovers after rows clear; sampled from merge history, dcache.req and in.req ready.",
        ),
    ),
    description="FG-ENQ / FC-ENQ-06 / CK-ENQ-06 (scenario S-ENQ-06): cross-vtag merge and uarch drain trigger/recovery; counted from accepted merge history and observed write/ready behavior.",
    goal=100.0,
)

FC_ENQ_07 = CoverGroupDef(
    "FC-ENQ-07",
    (
        CoverPointDef(
            "ready_by_state",
            {
                "idle_accept": Bin.values("idle_accept"),
                "replace_accept": Bin.values("replace_accept"),
                "drain_all_accept": Bin.values("drain_all_accept"),
                "drain_sbuffer_blocked": Bin.values("drain_sbuffer_blocked"),
                "port1_dep_hold": Bin.values("port1_dep_hold"),
            },
            description="[CK-ENQ-07] Enqueue ready gating in x_idle/x_replace/x_drain_all/x_drain_sbuffer and port1 dependency; sampled from public trigger events, in.req ready and accepted requests.",
        ),
    ),
    description="FG-ENQ / FC-ENQ-07 / CK-ENQ-07 (scenario S-ENQ-07): ready combination by public state interval; counted from flush/capacity/mismatch triggers and observed in.req ready.",
    goal=100.0,
)

FC_WRITE_01 = CoverGroupDef(
    "FC-WRITE-01",
    (
        CoverPointDef(
            "write_trigger",
            {
                "replay_timeout": Bin.values("replay_timeout"),
                "need_drain": Bin.values("need_drain"),
                "coh_timeout": Bin.values("coh_timeout"),
                "capacity_eviction": Bin.values("capacity_eviction"),
            },
            description="[CK-WR-01] dcache.req write trigger cause: replay timeout, need_drain, coh timeout, or capacity eviction; sampled from response history, timeout/eviction conditions and write fire.",
        ),
        CoverPointDef(
            "write_priority",
            {
                "replay_over_drain": Bin.values("replay_over_drain"),
                "drain_over_coh": Bin.values("drain_over_coh"),
            },
            description="[CK-WR-01] Priority when multiple write causes hold simultaneously: replay timeout over drain, drain over coh timeout; sampled from simultaneous trigger snapshot and selected write row.",
        ),
    ),
    description="FG-WRITE / FC-WRITE-01 / CK-WR-01 (scenario S-WR-01): write selection causes and priority; counted from observed triggers, row model and dcache.req fire.",
    goal=100.0,
)

FC_WRITE_02 = CoverGroupDef(
    "FC-WRITE-02",
    (
        CoverPointDef(
            "payload_shape",
            {
                "single_byte": Bin.values("single_byte"),
                "partial_mask": Bin.values("partial_mask"),
                "cross_lane": Bin.values("cross_lane"),
                "wline_zero_full_row": Bin.values("wline_zero_full_row"),
            },
            description="[CK-WR-02] dcache.req fire payload shape: single byte, partial mask, cross-lane bytes, wline zero full row; sampled from fired 512b data/64b mask and independent row model.",
        ),
        CoverPointDef(
            "block_relation",
            {
                "same_block": Bin.values("same_block"),
                "different_block": Bin.values("different_block"),
            },
            description="[CK-WR-02] Fired write request relative to an existing row block (same block vs different block); sampled from dcache.req addr/id and row model.",
        ),
    ),
    description="FG-WRITE / FC-WRITE-02 / CK-WR-02 (scenario S-WR-02): write payload, aligned address and id invariants; counted from dcache.req fire snapshots compared with independent byte model.",
    goal=100.0,
)

FC_WRITE_03 = CoverGroupDef(
    "FC-WRITE-03",
    (
        CoverPointDef(
            "same_block_serial",
            {
                "accept_new_while_old_inflight": Bin.values("accept_new_while_old_inflight"),
                "old_inflight_blocks_new_write": Bin.values("old_inflight_blocks_new_write"),
                "new_write_after_hit_resp": Bin.values("new_write_after_hit_resp"),
            },
            description="[CK-WR-03] Same-ptag serialization: new store accepted while old write inflight, old inflight blocks new write, new write occurs after hit_resp; sampled from per-ptag inflight model and dcache.req sequence.",
        ),
    ),
    description="FG-WRITE / FC-WRITE-03 / CK-WR-03 (scenario S-WR-03): same-block inflight serialization; counted from observed per-ptag write order and response history.",
    goal=100.0,
)

FC_WRITE_04 = CoverGroupDef(
    "FC-WRITE-04",
    (
        CoverPointDef(
            "backpressure_behavior",
            {
                "ready_hold_stable": Bin.values("ready_hold_stable"),
                "conflict_window_fire": Bin.values("conflict_window_fire"),
                "payload_after_conflict_complete": Bin.values("payload_after_conflict_complete"),
            },
            description="[CK-WR-04] dcache.req backpressure stability, fire during/after same-row enqueue conflict window, and payload containing all accepted bytes; sampled from repeated valid/payload snapshots and independent row model.",
        ),
    ),
    description="FG-WRITE / FC-WRITE-04 / CK-WR-04 (scenario S-WR-04): backpressure hold and write-vs-enqueue conflict window; counted from observed dcache.req valid/payload sequence and model.",
    goal=100.0,
)

FC_RESP_01 = CoverGroupDef(
    "FC-RESP-01",
    (
        CoverPointDef(
            "hit_resp_effect",
            {
                "release_row": Bin.values("release_row"),
                "mask_cleared": Bin.values("mask_cleared"),
                "same_cycle_s0_release_wins": Bin.values("same_cycle_s0_release_wins"),
                "reallocate_new_data": Bin.values("reallocate_new_data"),
            },
            description="[CK-RSP-01] main_pipe_hit_resp releases the inflight row, clears mask, wins same-cycle s0 race, and allows reallocation with new data; sampled from hit_resp snapshot, subsequent forward/dcache snapshots and row model.",
        ),
    ),
    description="FG-RESP / FC-RESP-01 / CK-RSP-01 (scenario S-RSP-01): hit response release, mask clear and reallocation; counted from observed response and post-release port behavior.",
    goal=100.0,
)

FC_RESP_02 = CoverGroupDef(
    "FC-RESP-02",
    (
        CoverPointDef(
            "replay_effect",
            {
                "resend_same_payload": Bin.values("resend_same_payload"),
                "replay_resets_count": Bin.values("replay_resets_count"),
                "hit_resp_stops_resend": Bin.values("hit_resp_stops_resend"),
            },
            description="[CK-RSP-02] replay_resp resends the same row payload in the wait window, a second replay resets the count/window, and hit_resp stops resend; sampled from replay_resp/hit_resp snapshots and observed dcache.req resend sequence.",
        ),
    ),
    description="FG-RESP / FC-RESP-02 / CK-RSP-02 (scenario S-RSP-02): replay response and timeout resend; counted from observed request/response history and dcache.req payload comparison.",
    goal=100.0,
)

FC_FLUSH_01 = CoverGroupDef(
    "FC-FLUSH-01",
    (
        CoverPointDef(
            "empty_flag_values",
            {
                "sbempty_high": Bin.values("sbempty_high"),
                "flush_empty_high": Bin.values("flush_empty_high"),
                "sbFull_high": Bin.values("sbFull_high"),
                "reset_zero": Bin.values("reset_zero"),
            },
            description="[CK-FL-01] Observed sbempty/flush.empty/sbFull levels and reset-zero values at rising edges; sampled from the three output ports and independent condition model.",
        ),
        CoverPointDef(
            "empty_flag_gating",
            {
                "req_valid_blocks_cmo_empty": Bin.values("req_valid_blocks_cmo_empty"),
                "sqempty_only_affects_flush_empty": Bin.values("sqempty_only_affects_flush_empty"),
                "one_cycle_registered_delay": Bin.values("one_cycle_registered_delay"),
            },
            description="[CK-FL-01] Gating of cmo_empty by in.req.valid, sqempty affecting only flush.empty, and one-cycle registered delay; sampled from port levels across clock edges.",
        ),
    ),
    description="FG-FLUSH / FC-FLUSH-01 / CK-FL-01 (scenario S-FL-01): two-level empty and sbFull semantics; counted from port snapshots and independent row/condition model.",
    goal=100.0,
)

FC_FLUSH_02 = CoverGroupDef(
    "FC-FLUSH-02",
    (
        CoverPointDef(
            "flush_is_cmo",
            {
                "normal_is_cmo0": Bin.values(0),
                "cmo_is_cmo1": Bin.values(1),
            },
            description="[CK-FL-02] Flush request isCmo=0 (normal fence/atomics) or isCmo=1 (CMO) observed on flush.valid; sampled from flush port at request entry.",
        ),
        CoverPointDef(
            "flush_sqempty",
            {
                "sq_not_empty": Bin.values(0),
                "sq_empty": Bin.values(1),
            },
            description="[CK-FL-02] sqempty level observed during flush completion; sampled from sqempty port at completion check.",
        ),
        CoverPointDef(
            "flush_completion",
            {
                "cmo_completes_without_sqempty": Bin.values("cmo_completes_without_sqempty"),
                "normal_requires_all_empty": Bin.values("normal_requires_all_empty"),
                "single_pulse_drains_all": Bin.values("single_pulse_drains_all"),
                "flush_priority_over_drain_evict": Bin.values("flush_priority_over_drain_evict"),
            },
            description="[CK-FL-02] Flush completion behavior: CMO completes without sqempty, normal requires all_empty, single pulse drains all, flush priority over drain/eviction; sampled from flush triggers, empty flags and observed write sequence.",
        ),
    ),
    (
        CrossDef(
            "flush_is_cmo_x_sqempty",
            ("flush_is_cmo", "flush_sqempty"),
            description="[CK-FL-02] Combined isCmo and sqempty state during flush completion (cmo_empty vs all_empty completion condition).",
        ),
    ),
    description="FG-FLUSH / FC-FLUSH-02 / CK-FL-02 (scenario S-FL-02): normal/CMO flush completion and priority; counted from flush/isCmo/sqempty snapshots and observed drain completion.",
    goal=100.0,
)

FC_FLUSH_03 = CoverGroupDef(
    "FC-FLUSH-03",
    (
        CoverPointDef(
            "uarch_drain_event",
            {
                "enter_from_merge_mismatch": Bin.values("enter_from_merge_mismatch"),
                "enter_from_forward_mismatch": Bin.values("enter_from_forward_mismatch"),
                "exit_ignores_mshr_sq": Bin.values("exit_ignores_mshr_sq"),
                "flush_upgrade_drain_all": Bin.values("flush_upgrade_drain_all"),
            },
            description="[CK-FL-03] uarch drain entry from cross-vtag merge or forward mismatch, exit without MSHR/SQ empty, and flush upgrade to x_drain_all; sampled from trigger history, ready gating and completion.",
        ),
    ),
    description="FG-FLUSH / FC-FLUSH-03 / CK-FL-03 (scenario S-FL-03): uarch drain trigger, exit condition and flush upgrade; counted from observed trigger/ready/write completion behavior.",
    goal=100.0,
)

FC_FLUSH_04 = CoverGroupDef(
    "FC-FLUSH-04",
    (
        CoverPointDef(
            "eviction_trigger",
            {
                "active_ge_9_force0": Bin.values("active_ge_9_force0"),
                "active_ge_8_force1": Bin.values("active_ge_8_force1"),
                "active_eq_15": Bin.values("active_eq_15"),
                "valid_eq_16": Bin.values("valid_eq_16"),
                "recover_idle": Bin.values("recover_idle"),
            },
            description="[CK-FL-04] Capacity eviction trigger thresholds under force_write=0/1, active/valid boundary and recovery to idle; sampled from independent row counts, force_write and observed write behavior.",
        ),
    ),
    description="FG-FLUSH / FC-FLUSH-04 / CK-FL-04 (scenario S-FL-04): eviction threshold and force_write shift; counted from row-count model and observed x_replace writes/recovery.",
    goal=100.0,
)

FC_FWD_01 = CoverGroupDef(
    "FC-FWD-01",
    (
        CoverPointDef(
            "forward_hit",
            {
                "hit_active_row": Bin.values("hit_active_row"),
                "hit_inflight_row": Bin.values("hit_inflight_row"),
                "no_hit_mask_zero": Bin.values("no_hit_mask_zero"),
            },
            description="[CK-FWD-01] Forward s2 response hit kind: active row, inflight row, or no hit with mask=0; sampled from s0/s1 request history, s2Resp mask/data and row model.",
        ),
        CoverPointDef(
            "forward_lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            description="[CK-FWD-01] Forward lane selected by s1 paddr[5:4] and 16B lane mask/data; sampled from s1 paddr and s2Resp snapshot.",
        ),
        CoverPointDef(
            "forward_concurrency",
            {
                "all_three_lanes_active": Bin.values("all_three_lanes_active"),
            },
            description="[CK-FWD-01] Three independent forward lanes active concurrently in the s0/s1/s2 pipeline; sampled from per-lane s0Req/s2Resp timing snapshots.",
        ),
    ),
    description="FG-FWD / FC-FWD-01 / CK-FWD-01 (scenario S-FWD-01): three-lane forward timing, lane selection, active-over-inflight and no-hit behavior; counted from observed s0/s1/s2 snapshots and row model.",
    goal=100.0,
)

FC_FWD_02 = CoverGroupDef(
    "FC-FWD-02",
    (
        CoverPointDef(
            "match_invalid_condition",
            {
                "mismatch_vtag_only_kill0": Bin.values("mismatch_vtag_only_kill0"),
                "mismatch_ptag_only_kill0": Bin.values("mismatch_ptag_only_kill0"),
                "kill_suppresses_match_invalid": Bin.values("kill_suppresses_match_invalid"),
                "alert_keeps_vtag_data": Bin.values("alert_keeps_vtag_data"),
                "mismatch_triggers_drain": Bin.values("mismatch_triggers_drain"),
            },
            description="[CK-FWD-02] One-way vtag/ptag mismatch raises matchInvalid when kill=0, kill suppresses alert/drain, data still follows vtag match, and drain is triggered; sampled from s0/s1 request, s2Resp and observed drain behavior.",
        ),
    ),
    description="FG-FWD / FC-FWD-02 / CK-FWD-02 (scenario S-FWD-02): matchInvalid, kill suppression and drain trigger; counted from observed request/response and public drain behavior.",
    goal=100.0,
)

FC_RESET_01 = CoverGroupDef(
    "FC-RESET-01",
    (
        CoverPointDef(
            "async_reset_effect",
            {
                "reset_clears_outputs": Bin.values("reset_clears_outputs"),
                "release_first_edge_empty": Bin.values("release_first_edge_empty"),
                "stale_row_not_forwarded": Bin.values("stale_row_not_forwarded"),
                "new_store_after_reset": Bin.values("new_store_after_reset"),
            },
            description="[CK-RST-01] Async reset clears outputs immediately, release first edge updates empty flags, stale rows are not forwarded, and new store writes correctly; sampled from reset-period/release snapshots and independent model.",
        ),
    ),
    description="FG-RESET / FC-RESET-01 / CK-RST-01 (scenario S-RST-01): asynchronous reset state/output clear and recovery; counted from observed port behavior across reset assertion/release.",
    goal=100.0,
)

FC_RESET_02 = CoverGroupDef(
    "FC-RESET-02",
    (
        CoverPointDef(
            "reset_cancel_observable",
            {
                "inflight_row_cancelled": Bin.values("inflight_row_cancelled"),
                "inflight_write_cancelled": Bin.values("inflight_write_cancelled"),
                "old_mask_not_visible": Bin.values("old_mask_not_visible"),
            },
            description="[CK-RST-02] Local observable cancellation of in-flight rows/writes and old masks after reset; sampled from post-reset port snapshots (parent writeback obligation remains open).",
        ),
    ),
    description="FG-RESET / FC-RESET-02 / CK-RST-02 (scenarios S-RST-02-LOCAL, S-RST-02-OWNER): local observable reset cancellation; parent writeback obligation remains open and is not counted as proven.",
    goal=100.0,
)


FORMAL_COVERAGE_DEFINITIONS = (
    FC_ENQ_01,
    FC_ENQ_02,
    FC_ENQ_03,
    FC_ENQ_04,
    FC_ENQ_05,
    FC_ENQ_06,
    FC_ENQ_07,
    FC_WRITE_01,
    FC_WRITE_02,
    FC_WRITE_03,
    FC_WRITE_04,
    FC_RESP_01,
    FC_RESP_02,
    FC_FLUSH_01,
    FC_FLUSH_02,
    FC_FLUSH_03,
    FC_FLUSH_04,
    FC_FWD_01,
    FC_FWD_02,
    FC_RESET_01,
    FC_RESET_02,
)

# Traceability from design requirement to behavior group, checkpoint and scenarios.
COVERAGE_TRACEABILITY = {
    "FC-ENQ-01": {"fg": "FG-ENQ", "ck": "CK-ENQ-01", "scenarios": ("S-ENQ-01",)},
    "FC-ENQ-02": {"fg": "FG-ENQ", "ck": "CK-ENQ-02", "scenarios": ("S-ENQ-02",)},
    "FC-ENQ-03": {"fg": "FG-ENQ", "ck": "CK-ENQ-03", "scenarios": ("S-ENQ-03",)},
    "FC-ENQ-04": {"fg": "FG-ENQ", "ck": "CK-ENQ-04", "scenarios": ("S-ENQ-04", "S-ENQ-04-NZ")},
    "FC-ENQ-05": {"fg": "FG-ENQ", "ck": "CK-ENQ-05", "scenarios": ("S-ENQ-05",)},
    "FC-ENQ-06": {"fg": "FG-ENQ", "ck": "CK-ENQ-06", "scenarios": ("S-ENQ-06",)},
    "FC-ENQ-07": {"fg": "FG-ENQ", "ck": "CK-ENQ-07", "scenarios": ("S-ENQ-07",)},
    "FC-WRITE-01": {"fg": "FG-WRITE", "ck": "CK-WR-01", "scenarios": ("S-WR-01",)},
    "FC-WRITE-02": {"fg": "FG-WRITE", "ck": "CK-WR-02", "scenarios": ("S-WR-02",)},
    "FC-WRITE-03": {"fg": "FG-WRITE", "ck": "CK-WR-03", "scenarios": ("S-WR-03",)},
    "FC-WRITE-04": {"fg": "FG-WRITE", "ck": "CK-WR-04", "scenarios": ("S-WR-04",)},
    "FC-RESP-01": {"fg": "FG-RESP", "ck": "CK-RSP-01", "scenarios": ("S-RSP-01",)},
    "FC-RESP-02": {"fg": "FG-RESP", "ck": "CK-RSP-02", "scenarios": ("S-RSP-02",)},
    "FC-FLUSH-01": {"fg": "FG-FLUSH", "ck": "CK-FL-01", "scenarios": ("S-FL-01",)},
    "FC-FLUSH-02": {"fg": "FG-FLUSH", "ck": "CK-FL-02", "scenarios": ("S-FL-02",)},
    "FC-FLUSH-03": {"fg": "FG-FLUSH", "ck": "CK-FL-03", "scenarios": ("S-FL-03",)},
    "FC-FLUSH-04": {"fg": "FG-FLUSH", "ck": "CK-FL-04", "scenarios": ("S-FL-04",)},
    "FC-FWD-01": {"fg": "FG-FWD", "ck": "CK-FWD-01", "scenarios": ("S-FWD-01",)},
    "FC-FWD-02": {"fg": "FG-FWD", "ck": "CK-FWD-02", "scenarios": ("S-FWD-02",)},
    "FC-RESET-01": {"fg": "FG-RESET", "ck": "CK-RST-01", "scenarios": ("S-RST-01",)},
    "FC-RESET-02": {"fg": "FG-RESET", "ck": "CK-RST-02", "scenarios": ("S-RST-02-LOCAL", "S-RST-02-OWNER")},
}


def instantiate_coverage():
    """Create fresh formal covergroup instances (capture=True) for one run."""
    return {
        "FC-ENQ-01": FC_ENQ_01.instantiate("sbuffer.FC-ENQ-01"),
        "FC-ENQ-02": FC_ENQ_02.instantiate("sbuffer.FC-ENQ-02"),
        "FC-ENQ-03": FC_ENQ_03.instantiate("sbuffer.FC-ENQ-03"),
        "FC-ENQ-04": FC_ENQ_04.instantiate("sbuffer.FC-ENQ-04"),
        "FC-ENQ-05": FC_ENQ_05.instantiate("sbuffer.FC-ENQ-05"),
        "FC-ENQ-06": FC_ENQ_06.instantiate("sbuffer.FC-ENQ-06"),
        "FC-ENQ-07": FC_ENQ_07.instantiate("sbuffer.FC-ENQ-07"),
        "FC-WRITE-01": FC_WRITE_01.instantiate("sbuffer.FC-WRITE-01"),
        "FC-WRITE-02": FC_WRITE_02.instantiate("sbuffer.FC-WRITE-02"),
        "FC-WRITE-03": FC_WRITE_03.instantiate("sbuffer.FC-WRITE-03"),
        "FC-WRITE-04": FC_WRITE_04.instantiate("sbuffer.FC-WRITE-04"),
        "FC-RESP-01": FC_RESP_01.instantiate("sbuffer.FC-RESP-01"),
        "FC-RESP-02": FC_RESP_02.instantiate("sbuffer.FC-RESP-02"),
        "FC-FLUSH-01": FC_FLUSH_01.instantiate("sbuffer.FC-FLUSH-01"),
        "FC-FLUSH-02": FC_FLUSH_02.instantiate("sbuffer.FC-FLUSH-02"),
        "FC-FLUSH-03": FC_FLUSH_03.instantiate("sbuffer.FC-FLUSH-03"),
        "FC-FLUSH-04": FC_FLUSH_04.instantiate("sbuffer.FC-FLUSH-04"),
        "FC-FWD-01": FC_FWD_01.instantiate("sbuffer.FC-FWD-01"),
        "FC-FWD-02": FC_FWD_02.instantiate("sbuffer.FC-FWD-02"),
        "FC-RESET-01": FC_RESET_01.instantiate("sbuffer.FC-RESET-01"),
        "FC-RESET-02": FC_RESET_02.instantiate("sbuffer.FC-RESET-02"),
    }


# Formal run-time covergroup instances for manual transaction-field sampling.
# Each instance is directly assigned from CoverGroupDef.instantiate() and the
# manual sampling entry below calls CoverGroup.sample() on it, so the declared
# sampling path stays traceable to the formal FG/FC/CK definitions. Formal
# groups keep capture=True (the default) so same-round RunToffee functional
# coverage JSON can be checked by later runs.
FC_ENQ_01_GROUP = FC_ENQ_01.instantiate("sbuffer.FC-ENQ-01")
FC_ENQ_02_GROUP = FC_ENQ_02.instantiate("sbuffer.FC-ENQ-02")
FC_ENQ_03_GROUP = FC_ENQ_03.instantiate("sbuffer.FC-ENQ-03")
FC_ENQ_04_GROUP = FC_ENQ_04.instantiate("sbuffer.FC-ENQ-04")
FC_ENQ_05_GROUP = FC_ENQ_05.instantiate("sbuffer.FC-ENQ-05")
FC_ENQ_06_GROUP = FC_ENQ_06.instantiate("sbuffer.FC-ENQ-06")
FC_ENQ_07_GROUP = FC_ENQ_07.instantiate("sbuffer.FC-ENQ-07")
FC_WRITE_01_GROUP = FC_WRITE_01.instantiate("sbuffer.FC-WRITE-01")
FC_WRITE_02_GROUP = FC_WRITE_02.instantiate("sbuffer.FC-WRITE-02")
FC_WRITE_03_GROUP = FC_WRITE_03.instantiate("sbuffer.FC-WRITE-03")
FC_WRITE_04_GROUP = FC_WRITE_04.instantiate("sbuffer.FC-WRITE-04")
FC_RESP_01_GROUP = FC_RESP_01.instantiate("sbuffer.FC-RESP-01")
FC_RESP_02_GROUP = FC_RESP_02.instantiate("sbuffer.FC-RESP-02")
FC_FLUSH_01_GROUP = FC_FLUSH_01.instantiate("sbuffer.FC-FLUSH-01")
FC_FLUSH_02_GROUP = FC_FLUSH_02.instantiate("sbuffer.FC-FLUSH-02")
FC_FLUSH_03_GROUP = FC_FLUSH_03.instantiate("sbuffer.FC-FLUSH-03")
FC_FLUSH_04_GROUP = FC_FLUSH_04.instantiate("sbuffer.FC-FLUSH-04")
FC_FWD_01_GROUP = FC_FWD_01.instantiate("sbuffer.FC-FWD-01")
FC_FWD_02_GROUP = FC_FWD_02.instantiate("sbuffer.FC-FWD-02")
FC_RESET_01_GROUP = FC_RESET_01.instantiate("sbuffer.FC-RESET-01")
FC_RESET_02_GROUP = FC_RESET_02.instantiate("sbuffer.FC-RESET-02")

FORMAL_COVERAGE_GROUPS = {
    "FC-ENQ-01": FC_ENQ_01_GROUP,
    "FC-ENQ-02": FC_ENQ_02_GROUP,
    "FC-ENQ-03": FC_ENQ_03_GROUP,
    "FC-ENQ-04": FC_ENQ_04_GROUP,
    "FC-ENQ-05": FC_ENQ_05_GROUP,
    "FC-ENQ-06": FC_ENQ_06_GROUP,
    "FC-ENQ-07": FC_ENQ_07_GROUP,
    "FC-WRITE-01": FC_WRITE_01_GROUP,
    "FC-WRITE-02": FC_WRITE_02_GROUP,
    "FC-WRITE-03": FC_WRITE_03_GROUP,
    "FC-WRITE-04": FC_WRITE_04_GROUP,
    "FC-RESP-01": FC_RESP_01_GROUP,
    "FC-RESP-02": FC_RESP_02_GROUP,
    "FC-FLUSH-01": FC_FLUSH_01_GROUP,
    "FC-FLUSH-02": FC_FLUSH_02_GROUP,
    "FC-FLUSH-03": FC_FLUSH_03_GROUP,
    "FC-FLUSH-04": FC_FLUSH_04_GROUP,
    "FC-FWD-01": FC_FWD_01_GROUP,
    "FC-FWD-02": FC_FWD_02_GROUP,
    "FC-RESET-01": FC_RESET_01_GROUP,
    "FC-RESET-02": FC_RESET_02_GROUP,
}


# Point names required by each formal group sample() call. Missing fields are
# sampling errors, not silently skipped, so idle/irrelevant cycles cannot be
# counted as valid transactions by accident.
GROUP_SAMPLE_FIELDS = {
    "FC-ENQ-01": ("accept_pattern",),
    "FC-ENQ-02": ("row_action",),
    "FC-ENQ-03": ("dual_port_overlap",),
    "FC-ENQ-04": ("lane_selection", "write_shape", "wline_mode"),
    "FC-ENQ-05": ("capacity_event",),
    "FC-ENQ-06": ("cross_vtag_merge",),
    "FC-ENQ-07": ("ready_by_state",),
    "FC-WRITE-01": ("write_trigger", "write_priority"),
    "FC-WRITE-02": ("payload_shape", "block_relation"),
    "FC-WRITE-03": ("same_block_serial",),
    "FC-WRITE-04": ("backpressure_behavior",),
    "FC-RESP-01": ("hit_resp_effect",),
    "FC-RESP-02": ("replay_effect",),
    "FC-FLUSH-01": ("empty_flag_values", "empty_flag_gating"),
    "FC-FLUSH-02": ("flush_is_cmo", "flush_sqempty", "flush_completion"),
    "FC-FLUSH-03": ("uarch_drain_event",),
    "FC-FLUSH-04": ("eviction_trigger",),
    "FC-FWD-01": ("forward_hit", "forward_lane", "forward_concurrency"),
    "FC-FWD-02": ("match_invalid_condition",),
    "FC-RESET-01": ("async_reset_effect",),
    "FC-RESET-02": ("reset_cancel_observable",),
}

# Sampling validity conditions and independent comparison locations. The monitor
# or scoreboard consumer calls sample_group() only after the listed event has
# been captured on the DUT ports and the corresponding comparison point is
# evaluated; idle cycles without that event must not call sample_group().
COVERAGE_SAMPLING_CONTRACT = {
    "FC-ENQ-01": {
        "sample_when": "rising edge where in.req[0/1].valid is evaluated (accepted or blocked handshake)",
        "compare_at": "CK-ENQ-01: port1 ready dependency assertion and row-model byte comparison via forward/dcache.req",
    },
    "FC-ENQ-02": {
        "sample_when": "rising edge with at least one accepted enqueue and row-model action determined",
        "compare_at": "CK-ENQ-02: independent row-model merge/insert action and forward/dcache payload comparison",
    },
    "FC-ENQ-03": {
        "sample_when": "rising edge where both in.req[0] and in.req[1] are accepted",
        "compare_at": "CK-ENQ-03: independent byte model port0-then-port1 overlap comparison",
    },
    "FC-ENQ-04": {
        "sample_when": "rising edge with an accepted enqueue request (lane/mask/wline captured)",
        "compare_at": "CK-ENQ-04: independent lane/byte/full-row model comparison via forward and dcache.req",
    },
    "FC-ENQ-05": {
        "sample_when": "rising edge where capacity full/restore event or sbFull/ready transition is observed",
        "compare_at": "CK-ENQ-05: independent 16-row capacity model against sbFull and in.req ready",
    },
    "FC-ENQ-06": {
        "sample_when": "rising edge with cross-vtag merge or uarch drain transition/completion observed",
        "compare_at": "CK-ENQ-06: independent model checks original vtag, merged bytes, drain block and recovery",
    },
    "FC-ENQ-07": {
        "sample_when": "rising edge inside a publicly identifiable state interval (idle/replace/drain_all/drain_sbuffer)",
        "compare_at": "CK-ENQ-07: model checks ready = (canInsert||canMerge) and state!=x_drain_sbuffer, plus port1 dependency",
    },
    "FC-WRITE-01": {
        "sample_when": "dcache.req fire edge where trigger cause(s) and selected row are known from observed history",
        "compare_at": "CK-WR-01: independent trigger/priority model against fired row payload and observed conditions",
    },
    "FC-WRITE-02": {
        "sample_when": "dcache.req valid&&ready fire edge (payload captured at same edge)",
        "compare_at": "CK-WR-02: independent byte model compares 512b data/64b mask, aligned addr/vaddr and id invariants",
    },
    "FC-WRITE-03": {
        "sample_when": "rising edge with same-ptag new accept while old write inflight, blocked write, or post-hit_resp write",
        "compare_at": "CK-WR-03: independent per-ptag inflight model against dcache.req sequence",
    },
    "FC-WRITE-04": {
        "sample_when": "rising edge with dcache.req valid&&!ready hold, conflict-window fire, or conflict recovery payload",
        "compare_at": "CK-WR-04: stability assertion across held samples and independent byte-model comparison at fire",
    },
    "FC-RESP-01": {
        "sample_when": "rising edge with main_pipe_hit_resp.valid or subsequent release/mask/reallocation observation",
        "compare_at": "CK-RSP-01: independent row model removes row/clears mask and checks later forward/write behavior",
    },
    "FC-RESP-02": {
        "sample_when": "rising edge with replay_resp.valid, resend fire, replay count reset, or hit_resp release",
        "compare_at": "CK-RSP-02: independent model compares resend payload/timing and checks no resend after hit_resp",
    },
    "FC-FLUSH-01": {
        "sample_when": "rising edge sampling sbempty/flush.empty/sbFull with current row/input conditions",
        "compare_at": "CK-FL-01: independent row/condition model predicts one-cycle registered empty/full outputs",
    },
    "FC-FLUSH-02": {
        "sample_when": "flush.valid entry edge and completion-check edge with isCmo/sqempty captured",
        "compare_at": "CK-FL-02: independent model selects cmo_empty vs all_empty by isCmo and compares drain completion/payload",
    },
    "FC-FLUSH-03": {
        "sample_when": "rising edge with mismatch-triggered drain entry, MSHR/SQ-independent exit, or flush upgrade",
        "compare_at": "CK-FL-03: independent model checks drain exit after row set empty and payload/ready behavior",
    },
    "FC-FLUSH-04": {
        "sample_when": "rising edge at capacity threshold/force_write transition or x_replace write/recovery",
        "compare_at": "CK-FL-04: independent active/valid count and force_write model checks eviction trigger and payload",
    },
    "FC-FWD-01": {
        "sample_when": "rising edge with forward s0Req accepted and matching s1/s2 response window captured",
        "compare_at": "CK-FWD-01: independent row/lane model compares s2Resp timing, mask/data and no-hit mask=0",
    },
    "FC-FWD-02": {
        "sample_when": "rising edge with forward s1 mismatch condition and s2Resp/matchInvalid/drain observed",
        "compare_at": "CK-FWD-02: independent vtag_match!=ptag_match && live && !kill model compares alert/data/drain",
    },
    "FC-RESET-01": {
        "sample_when": "reset assertion period and rising edges after release while state/outputs are observed",
        "compare_at": "CK-RST-01: independent reset model checks immediate clear, first-edge empty, stale-row absence and new write",
    },
    "FC-RESET-02": {
        "sample_when": "post-reset rising edge after an in-flight row/write existed before reset",
        "compare_at": "CK-RST-02: independent model checks local observable cancellation only; parent writeback obligation stays open",
    },
}


def _validate_sample_values(group_id, values):
    """Reject unknown groups and incomplete samples before counting."""
    if group_id not in GROUP_SAMPLE_FIELDS:
        raise KeyError(f"unknown coverage group: {group_id}")
    missing = [name for name in GROUP_SAMPLE_FIELDS[group_id] if name not in values]
    if missing:
        raise ValueError(f"missing sample fields for {group_id}: {missing}")


def sample_group(group_id, values, *, metadata=None, details=False):
    """Declared manual transaction-field sampling entry for one formal group.

    Call only from the single monitor/scoreboard consumer path when the event
    described by COVERAGE_SAMPLING_CONTRACT[group_id] occurred and the
    comparison point has been captured. Every point field in
    GROUP_SAMPLE_FIELDS[group_id] must be present; missing fields raise a
    sampling error instead of silently skipping. Formal groups use manual
    sampling because their fields are transaction-level observations derived
    from port history, not raw pins.
    """
    _validate_sample_values(group_id, values)
    if group_id == "FC-ENQ-01":
        return FC_ENQ_01_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-ENQ-02":
        return FC_ENQ_02_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-ENQ-03":
        return FC_ENQ_03_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-ENQ-04":
        return FC_ENQ_04_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-ENQ-05":
        return FC_ENQ_05_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-ENQ-06":
        return FC_ENQ_06_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-ENQ-07":
        return FC_ENQ_07_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-WRITE-01":
        return FC_WRITE_01_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-WRITE-02":
        return FC_WRITE_02_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-WRITE-03":
        return FC_WRITE_03_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-WRITE-04":
        return FC_WRITE_04_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-RESP-01":
        return FC_RESP_01_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-RESP-02":
        return FC_RESP_02_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-FLUSH-01":
        return FC_FLUSH_01_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-FLUSH-02":
        return FC_FLUSH_02_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-FLUSH-03":
        return FC_FLUSH_03_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-FLUSH-04":
        return FC_FLUSH_04_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-FWD-01":
        return FC_FWD_01_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-FWD-02":
        return FC_FWD_02_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-RESET-01":
        return FC_RESET_01_GROUP.sample(values, metadata=metadata, details=details)
    if group_id == "FC-RESET-02":
        return FC_RESET_02_GROUP.sample(values, metadata=metadata, details=details)
    raise KeyError(f"unknown coverage group: {group_id}")
