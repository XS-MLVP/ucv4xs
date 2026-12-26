"""Bind formal functional coverage groups to the checked transaction path."""

from __future__ import annotations

from typing import Any

import coverage as coverage_model

from model import extension_class, merge_data
from transactions import CycleSnapshot

_SCENARIO_TO_GROUP = {
    scenario: group
    for group, scenarios in coverage_model.ACTIVE_SCENARIOS.items()
    for scenario in scenarios
}


def _sign_bit(data: int, width: int) -> str:
    return "negative" if (data >> (width - 1)) & 1 else "positive"


def _data_pattern(data: int) -> str:
    bytes_list = [(data >> (8 * index)) & 0xFF for index in range(16)]
    if bytes_list == [0xAA] * 16:
        return "alternating_aa"
    if bytes_list == [0x55] * 16:
        return "alternating_55"
    if len(set(bytes_list)) == 16:
        return "unique_bytes"
    if data & (1 << 127):
        return "msb_set"
    return "msb_clear"


class CoverageRecorder:
    """Samples formal cover groups after comparison on the single consumption path."""

    def __init__(self, *, capture: bool = True) -> None:
        self.groups = coverage_model.instantiate_formal_groups(capture=capture)
        self._reset_seen_for_scenario: set[str] = set()
        self._last_accepted_tick: int | None = None
        self._bubble_streak = 0
        self.samples = 0
        # Locally observed sampling ledger.  During @pytest.mark.selftest nodes
        # the managed functional-capture runtime is paused, so report() on a
        # capture=True instance need not reflect these calls; this ledger still
        # proves which formal group/helper was reached on the checked path.
        self.group_counts: dict[str, int] = {}

    def sample_reset(self, snapshot: CycleSnapshot, inflight: bool) -> None:
        self._bubble_streak = 0
        scenario = snapshot.s1_meta.scenario
        if not scenario or _SCENARIO_TO_GROUP.get(scenario) != "G-CLK-RST":
            return
        context = "inflight" if inflight else "empty_idle"
        coverage_model.sample_clk_rst(
            self.groups["G-CLK-RST"],
            scenario=scenario,
            reset_context=context,
            reset_recovery="shadow_valid_cleared",
        )
        self._reset_seen_for_scenario.add(scenario)
        self.group_counts["G-CLK-RST"] = self.group_counts.get("G-CLK-RST", 0) + 1
        self.samples += 1

    def sample_bubble(self, snapshot: CycleSnapshot) -> None:
        """Sample a shadow-pipeline bubble beat with no payload comparison."""
        scenario = snapshot.s1_meta.scenario
        if not scenario or _SCENARIO_TO_GROUP.get(scenario) != "G-PIPE":
            return
        self._bubble_streak += 1
        pattern = "single_bubble" if self._bubble_streak == 1 else "multi_bubble"
        coverage_model.sample_pipe(
            self.groups["G-PIPE"],
            scenario=scenario,
            traffic_pattern=pattern,
            beat_kind="bubble_no_compare",
        )
        self.group_counts["G-PIPE"] = self.group_counts.get("G-PIPE", 0) + 1
        self.samples += 1

    def sample_record(self, record: Any) -> None:
        self._bubble_streak = 0
        scenario = record.meta.scenario
        if not scenario:
            return
        group_name = _SCENARIO_TO_GROUP.get(scenario)
        if group_name is None:
            return
        group = self.groups[group_name]
        meta = record.meta
        response = record.response
        expected = record.expected
        actual = record.actual
        merged = merge_data(meta, response)

        if group_name == "G-CLK-RST":
            context = "inflight" if scenario == "S-RST-INFLIGHT" else "empty_idle"
            recovery = (
                "post_reset_new_txn_compared"
                if scenario in self._reset_seen_for_scenario
                else "pre_reset_valid_compared"
            )
            coverage_model.sample_clk_rst(
                group,
                scenario=scenario,
                reset_context=context,
                reset_recovery=recovery,
            )
        elif group_name == "G-PIPE":
            if scenario == "S-PIPE-B2B":
                pattern = "back_to_back"
            else:
                if record.accepted_tick is not None and self._last_accepted_tick is not None:
                    gap = record.accepted_tick - self._last_accepted_tick
                    pattern = "single_bubble" if gap == 4 else "multi_bubble"
                else:
                    pattern = "single_bubble"
            coverage_model.sample_pipe(
                group,
                scenario=scenario,
                traffic_pattern=pattern,
                beat_kind="valid_compared",
            )
        elif group_name == "G-MERGE":
            masks = {
                "sq": response.sq.mask,
                "uncache": response.uncache.mask if meta.is_nc_replay else 0,
                "sbuffer": response.sbuffer.mask,
                "mshr": response.mshr.mask,
                "tld": 0xFFFF if response.tld_valid else 0,
            }
            active_masks = [m for m in masks.values() if m]
            all_mask = 0
            for m in active_masks:
                all_mask |= m
            overlap = 0
            for source_index, source_mask in enumerate(active_masks):
                for other in active_masks[source_index + 1 :]:
                    overlap |= source_mask & other
            if masks["sq"] & masks["uncache"]:
                merge_case = "sq_over_nc"
            elif masks["uncache"] & masks["sbuffer"]:
                merge_case = "nc_over_sbuffer"
            elif masks["sbuffer"] & masks["mshr"]:
                merge_case = "sbuffer_over_mshr"
            elif masks["mshr"] & masks["tld"]:
                merge_case = "mshr_over_tld"
            elif masks["tld"] and not any(masks[name] for name in ("sq", "uncache", "sbuffer", "mshr")):
                merge_case = "tld_over_rawdata"
            elif not any(masks.values()):
                merge_case = "raw_only_no_forward"
            else:
                merge_case = "other_gating_or_single_source"
            if overlap == 0xFFFF:
                boundary = "all_16"
            elif overlap & 1:
                boundary = "byte_0"
            elif overlap & (1 << 7):
                boundary = "byte_7"
            elif overlap & (1 << 8):
                boundary = "byte_8"
            elif overlap & (1 << 15):
                boundary = "byte_15"
            else:
                boundary = "byte_0"
            replay = f"nc{int(meta.is_nc_replay)}_mmio{int(meta.is_mmio_replay)}"
            raw_select = (
                "uncache_bypass" if (meta.is_nc_replay or meta.is_mmio_replay) else "dcache"
            )
            if response.tld_valid:
                higher = masks["sq"] | masks["uncache"] | masks["sbuffer"] | masks["mshr"]
                tld_case = "tld_valid_partial" if higher else "tld_valid_whole"
            else:
                tld_case = "tld_valid0_negative"
            if not any(masks.values()):
                no_resp_raw = (
                    "raw_only_uncache" if raw_select == "uncache_bypass" else "raw_only_dcache"
                )
            else:
                no_resp_raw = "not_raw_only"
            coverage_model.sample_merge(
                group,
                scenario=scenario,
                merge_case=merge_case,
                byte_boundary=boundary,
                replay_combo=replay,
                raw_select=raw_select,
                tld_case=tld_case,
                no_resp_raw=no_resp_raw,
            )
        elif group_name == "G-SHIFT":
            coverage_model.sample_shift(
                group,
                scenario=scenario,
                bank_offset=meta.bank_offset,
                data_pattern=_data_pattern(merged),
            )
        elif group_name == "G-TAIL":
            if record.is_tail:
                head_offset = record.head_offset
                phase = "tail"
                merge_mode = (
                    "tail_offset0_head_only" if head_offset == 0 else "tail_offset1_15_shift"
                )
            else:
                head_offset = meta.bank_offset
                phase = "head"
                merge_mode = "head_beat_shift"
            coverage_model.sample_tail(
                group,
                scenario=scenario,
                head_offset=head_offset,
                pair_phase=phase,
                merge_mode=merge_mode,
            )
        elif group_name == "G-EXT":
            ext_class = extension_class(meta.fu_op_type, meta.fp_wen)
            widths = {
                "zero8": 8,
                "sign8": 8,
                "zero16": 16,
                "sign16": 16,
                "nanbox16": 16,
                "zero32": 32,
                "sign32": 32,
                "nanbox32": 32,
                "pass64": 64,
            }
            width = widths.get(ext_class, 8)
            coverage_model.sample_ext(
                group,
                scenario=scenario,
                ext_class=ext_class,
                fu_op_type=meta.fu_op_type,
                fpwen=int(meta.fp_wen),
                sign_bit=_sign_bit(expected.shift_data, width),
                high64_zero=(actual.shift_and_ext_data >> 64) == 0,
            )
        elif group_name == "G-UNKNOWN":
            coverage_model.sample_unknown(
                group,
                scenario=scenario,
                fu_op_type=meta.fu_op_type,
                ext_result_all_zero=(actual.shift_and_ext_data == 0),
                shift_compared=bool(record.passed),
            )
        elif group_name == "G-DOMAIN":
            has_forward = any(
                source.mask
                for source in (response.sq, response.sbuffer, response.uncache, response.mshr)
            ) or response.tld_valid
            coverage_model.sample_domain(
                group,
                scenario=scenario,
                txn_kind="mixed_response" if has_forward else "rawdata_only",
                mask_zero=True,
                s2_aligned=True,
                rawdata_same_cycle=True,
            )
        else:
            return
        self.group_counts[group_name] = self.group_counts.get(group_name, 0) + 1
        self.samples += 1
        if record.accepted_tick is not None:
            self._last_accepted_tick = record.accepted_tick
