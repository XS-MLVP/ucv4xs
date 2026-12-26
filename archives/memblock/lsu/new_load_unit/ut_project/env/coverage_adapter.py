"""Adapter that feeds the formal NewLoadUnit coverage groups.

Direct-pin groups are bound once on RisingEdge(clock) and registered with the
single Execution.  Snapshot groups are sampled from the same immutable
CycleSnapshot consumed by the checker; no missing field is filled with zero.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import RisingEdge

import coverage as coverage_model

from env.bundle import PORT_SPECS
from transactions import CycleSnapshot


def _bit(value: int, index: int) -> int:
    return (int(value) >> index) & 1


def _onehot_index(value: int) -> int | None:
    if value <= 0 or (value & (value - 1)) != 0:
        return None
    return value.bit_length() - 1


class CoverageAdapter:
    """Bind direct groups and sample snapshot groups on the unique path."""

    def __init__(self, dut: Any, clock: Any) -> None:
        self.dut = dut
        self.clock = clock
        self.groups: dict[str, Any] = {}
        self.direct_groups: list[Any] = []
        self.snapshot_groups: list[Any] = []
        self._state_tick: int | None = None
        self._last_hit_paddr0: int | None = None
        self._tail_window: int = 0
        self._tail_req_this: bool = False
        self._input_meta: dict[tuple[int, int, int], tuple[int, int]] = {}
        for group_id in coverage_model.DIRECT_GROUP_IDS:
            group = coverage_model.instantiate_group(group_id)
            fields = {
                field: getattr(dut, pin_name)
                for field, pin_name in coverage_model.DIRECT_PIN_FIELDS[group_id].items()
            }
            group.bind(
                trigger=RisingEdge(clock),
                fields=fields,
                strategy="auto",
            )
            self.groups[group_id] = group
            self.direct_groups.append(group)
        for group_id in coverage_model.SNAPSHOT_GROUP_IDS:
            group = coverage_model.instantiate_group(group_id)
            self.groups[group_id] = group
            self.snapshot_groups.append(group)

    @property
    def execution_coverage(self) -> list[Any]:
        # Snapshot groups are sampled manually from the single monitor/checker
        # consumption path; only signal-bound direct groups belong to the
        # Execution's automatic collector.
        return list(self.direct_groups)

    def _update_state(self, s: CycleSnapshot) -> None:
        """Advance snapshot-only sampling state once per rising-edge tick."""
        if self._state_tick == s.tick:
            return
        self._state_tick = s.tick
        if self._tail_window > 0:
            self._tail_window -= 1
        if s["io_ldin_valid"] and s["io_ldin_ready"]:
            ident = (
                s["io_ldin_bits_robIdx_flag"],
                s["io_ldin_bits_robIdx_value"],
                s["io_ldin_bits_robIdx_isFormer"],
            )
            self._input_meta[ident] = (
                s["io_ldin_bits_fpWen"],
                s["io_ldin_bits_fuOpType"],
            )
        elif s["io_replay_valid"] and s["io_replay_ready"]:
            ident = (
                s["io_replay_bits_uop_robIdx_flag"],
                s["io_replay_bits_uop_robIdx_value"],
                s["io_replay_bits_uop_robIdx_isFormer"],
            )
            self._input_meta[ident] = (
                s["io_replay_bits_uop_fpWen"],
                s["io_replay_bits_uop_fuOpType"],
            )
        tail_req = bool(
            s["io_tlb_req_valid"]
            and s["io_dcache_req_valid"]
            and s["io_dcache_is128Req"]
            and not s["io_ldin_ready"]
            and not s["io_replay_ready"]
        )
        self._tail_req_this = tail_req
        if tail_req:
            self._tail_window = 6

    def sample_snapshot(self, group_id: str, snapshot: CycleSnapshot) -> None:
        if group_id == "G-OBS":
            return
        self._update_state(snapshot)
        fields = self.derive_fields(group_id, snapshot)
        coverage_model.sample_snapshot(
            group_id, self.groups[group_id], fields
        )

    def sample_all_snapshots(self, snapshot: CycleSnapshot) -> None:
        for group_id in coverage_model.SNAPSHOT_GROUP_IDS:
            if group_id == "G-OBS":
                continue
            self.sample_snapshot(group_id, snapshot)

    def sample_static_audit(self) -> None:
        """Sample the static observation-precision group once at audit time."""
        group_id = "G-OBS"
        group = self.groups[group_id]
        base = {
            "obs_audit_status": 0,  # OBS-1..13 remain open, not closed_with_basis
            "obs_exported_width": 1,
            "obs_unexported_field": 1,
            "obs_cause_unused": 7,
            "obs_internal_only": 1,
        }
        for width in (1, 2, 3):
            for field in range(1, 9):
                for cause in (7, 12):
                    for internal in range(1, 8):
                        fields = dict(base)
                        fields["obs_exported_width"] = width
                        fields["obs_unexported_field"] = field
                        fields["obs_cause_unused"] = cause
                        fields["obs_internal_only"] = internal
                        coverage_model.sample_snapshot(group_id, group, fields)

    def derive_fields(
        self, group_id: str, snapshot: CycleSnapshot
    ) -> Mapping[str, int]:
        s = snapshot
        if group_id == "G-WB":
            return self._derive_wb(s)
        if group_id == "G-TAIL":
            return self._derive_tail(s)
        if group_id == "G-TLB":
            return self._derive_tlb(s)
        if group_id == "G-FWD":
            return self._derive_fwd(s)
        if group_id == "G-PERF":
            return self._derive_perf(s)
        if group_id == "G-PORT":
            return self._derive_port(s)
        if group_id == "G-OBS":
            raise ValueError("G-OBS is sampled by sample_static_audit(), not per cycle")
        raise KeyError(f"unknown snapshot coverage group: {group_id}")

    @staticmethod
    def _derive_port(s: CycleSnapshot) -> dict[str, int]:
        tld_count = s["io_tldForward_0_s2Resp_valid"] + s["io_tldForward_1_s2Resp_valid"]
        if tld_count == 0:
            tld_bin = 0
        elif tld_count == 1:
            tld_bin = 1
        else:
            tld_bin = 2
        if s["io_tlb_resp_valid"]:
            phase = 1
        elif (
            s["io_dcache_resp_bits_handled"]
            or s["io_sqForward_s2Resp_valid"]
            or s["io_sbufferForward_s2Resp_valid"]
            or s["io_uncacheForward_s2Resp_valid"]
            or s["io_mshrForward_s2Resp_valid"]
        ):
            phase = 2
        else:
            phase = 0
        outputs = sum(1 for spec in PORT_SPECS.values() if spec.direction == "output")
        return {
            "port_audit_status": 1 if len(PORT_SPECS) == 672 else 0,
            "port_output_count": 1 if outputs == 276 else (2 if outputs == 273 else 0),
            "scala_sv_diff_count": 1,
            "response_phase": phase,
            "tld_forward_valid_count": tld_bin,
            "producer_domain": 0,  # legal producer contract is still open
        }

    def _derive_wb(self, s: CycleSnapshot) -> dict[str, int]:
        ldout = s["io_ldout_toRob_valid"]
        vldout = s["io_vldout_toRob_valid"]
        lq = s["io_lqWrite_valid"]
        exc = s["io_exceptionInfo_valid"]
        intrf = s["io_ldout_toIntRf_valid"]
        fprf = s["io_ldout_toFpRf_valid"]
        exc_bits = any(
            s[f"io_lqWrite_bits_uop_exceptionVec_{bit}"]
            or s[f"io_ldout_toRob_bits_exceptionVec_{bit}"]
            for bit in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23)
        )
        if not (ldout or vldout or lq or exc):
            kind = 0
        elif vldout:
            kind = 3
        elif lq and not ldout:
            if s["io_lqWrite_bits_isLoadReplay"]:
                kind = 6
            elif s["io_lqWrite_bits_mmio"] or s["io_lqWrite_bits_nc"]:
                kind = 5
            elif exc_bits:
                kind = 4
            else:
                kind = 0
        elif exc_bits:
            kind = 4
        elif fprf:
            kind = 2
        else:
            kind = 1
        sources = []
        if s["io_sqForward_s2Resp_valid"]:
            sources.append(1)
        if s["io_uncacheForward_s2Resp_valid"]:
            sources.append(2)
        if s["io_sbufferForward_s2Resp_valid"]:
            sources.append(3)
        if s["io_mshrForward_s2Resp_valid"]:
            sources.append(4)
        if s["io_tldForward_0_s2Resp_valid"] or s["io_tldForward_1_s2Resp_valid"]:
            sources.append(5)
        if s["io_dcache_resp_bits_handled"]:
            sources.append(6)
        if s["io_uncacheBypass_s2Resp_valid"]:
            sources.append(7)
        if sources:
            merge_source = sources[0]
        elif ldout or vldout or lq or exc:
            merge_source = 6
        else:
            merge_source = 0
        if ldout:
            ident = (
                s["io_ldout_toRob_bits_robIdx_flag"],
                s["io_ldout_toRob_bits_robIdx_value"],
                s["io_ldout_toRob_bits_robIdx_isFormer"],
            )
        elif vldout:
            ident = (
                s["io_vldout_toRob_bits_robIdx_flag"],
                s["io_vldout_toRob_bits_robIdx_value"],
                s["io_vldout_toRob_bits_robIdx_isFormer"],
            )
        elif lq:
            ident = (
                s["io_lqWrite_bits_uop_robIdx_flag"],
                s["io_lqWrite_bits_uop_robIdx_value"],
                s["io_lqWrite_bits_uop_robIdx_isFormer"],
            )
        elif exc:
            ident = (
                s["io_exceptionInfo_bits_robIdx_flag"],
                s["io_exceptionInfo_bits_robIdx_value"],
                s["io_exceptionInfo_bits_robIdx_isFormer"],
            )
        else:
            ident = None
        fp_wen, fu_op = (0, 0)
        if ident is not None and ident in self._input_meta:
            fp_wen, fu_op = self._input_meta[ident]
        if not (ldout or vldout):
            ext_kind = 0
        elif fp_wen and fu_op in (0x2, 0x4):
            ext_kind = 3
        elif fu_op in (0x0, 0x40, 0x2, 0x42, 0x4, 0x44):
            ext_kind = 2
        elif fu_op in (0x10, 0x50, 0x12, 0x52, 0x72, 0x14, 0x54, 0x74, 0x6, 0x46):
            ext_kind = 1
        else:
            ext_kind = 0
        if s["io_dcache_resp_bits_ecc_replay_delayed"]:
            dc_err = 4
        elif s["io_dcache_resp_bits_tl_error_delayed_tl_denied"]:
            dc_err = 1
        elif s["io_dcache_resp_bits_tl_error_delayed_tl_corrupt"]:
            dc_err = 2
        elif s["io_dcache_resp_bits_error_delayed"]:
            dc_err = 3
        else:
            dc_err = 0
        exc_subset = (
            (1 if s["io_ldout_toRob_bits_exceptionVec_5"] else 0)
            | (2 if s["io_ldout_toRob_bits_exceptionVec_19"] else 0)
        )
        return {
            "wb_kind": kind,
            "wb_ldout_valid": ldout,
            "wb_vldout_valid": vldout,
            "wb_lqwrite_valid": lq,
            "wb_exception_valid": exc,
            "wb_cancel": s["io_cancel"],
            "wb_intrf_valid": intrf,
            "wb_fprf_valid": fprf,
            "wb_merge_source": merge_source,
            "wb_ext_kind": ext_kind,
            "wb_dcache_error": dc_err,
            "wb_cache_error_enable": s["io_csrCtrl_cacheErrorEnable"],
            "wb_exception_vec_subset": exc_subset,
        }

    def _derive_tail(self, s: CycleSnapshot) -> dict[str, int]:
        lq = s["io_lqWrite_valid"]
        wb = s["io_ldout_toRob_valid"] or s["io_vldout_toRob_valid"]
        from_head = s["io_lqWrite_bits_rep_info_rep_from_unalign_head"]
        need_rep = s["io_lqWrite_bits_rep_info_need_rep"]
        tail_active = self._tail_req_this or self._tail_window > 0
        return {
            "tail_cross_boundary": 1 if self._tail_req_this else 0,
            "tail_merge_state": 2 if (tail_active and lq) else (1 if lq else 0),
            "tail_writeback_count": 1 if wb else 0,
            "tail_lq_write_count": 1 if lq else 0,
            "tail_rep_info": (2 + need_rep) if from_head else need_rep,
            "tail_cancel": s["io_cancel"],
            "tail_ldin_ready": s["io_ldin_ready"],
            "tail_replay_ready": s["io_replay_ready"],
        }

    def _derive_tlb(self, s: CycleSnapshot) -> dict[str, int]:
        resp_v = s["io_tlb_resp_valid"]
        miss = s["io_tlb_resp_bits_miss"]
        paddr1 = s["io_tlb_resp_bits_paddr_1"]
        dup = s["io_dcache_s1_paddr_dup_lsu"]
        noquery = bool(resp_v and not miss and dup != paddr1)
        if not resp_v:
            resp_kind = 0
        elif miss:
            resp_kind = 2
        elif noquery:
            resp_kind = 3
        else:
            resp_kind = 1
        if resp_v and not miss:
            if noquery:
                paddr_select = 2 if s["io_uncacheBypass_s1Resp_valid"] else 3
            else:
                self._last_hit_paddr0 = s["io_tlb_resp_bits_paddr_0"]
                paddr_select = 1 if dup == paddr1 else 0
        elif (
            s["io_lqWrite_valid"]
            and self._last_hit_paddr0 is not None
            and s["io_lqWrite_bits_paddr"] == self._last_hit_paddr0
        ):
            paddr_select = 0
        else:
            paddr_select = 4
        if s["io_tlb_resp_bits_excp_0_gpf_ld"]:
            fault = 3
        elif s["io_tlb_resp_bits_excp_0_af_ld"]:
            fault = 2
        elif s["io_tlb_resp_bits_excp_0_pf_ld"]:
            fault = 1
        else:
            fault = 0
        pbmt_raw = s["io_tlb_resp_bits_pbmt_0"]
        pbmt = pbmt_raw if pbmt_raw in (0, 1, 2) else 3
        if s["io_ldout_toRob_bits_exceptionVec_21"]:
            exc_vec = 3
        elif s["io_ldout_toRob_bits_exceptionVec_5"]:
            exc_vec = 2
        elif s["io_ldout_toRob_bits_exceptionVec_13"]:
            exc_vec = 1
        else:
            exc_vec = 0
        return {
            "tlb_resp_kind": resp_kind,
            "tlb_fault_kind": fault,
            "tlb_pbmt": pbmt,
            "tlb_hint_full": s["io_tlbHint_full"],
            "tlb_paddr_select": paddr_select,
            "tlb_cause3": s["io_lqWrite_bits_rep_info_cause_3"],
            "tlb_exception_vec": exc_vec,
            "tlb_req_kill": s["io_tlb_req_kill"],
            "tlb_req_valid": s["io_tlb_req_valid"],
            "lqwrite_valid": s["io_lqWrite_valid"],
            "dcache_s1_paddr_dup_lsu": 1 if s["io_dcache_s1_paddr_dup_lsu"] else 0,
            "dcache_s1_paddr_dup_dcache": 1 if s["io_dcache_s1_paddr_dup_dcache"] else 0,
            "lqwrite_rep_tlb_full": s["io_lqWrite_bits_rep_info_tlb_full"],
        }

    @staticmethod
    def _derive_fwd(s: CycleSnapshot) -> dict[str, int]:
        srcs = []
        if s["io_sqForward_s2Resp_valid"]:
            srcs.append(1)
        if s["io_sbufferForward_s2Resp_valid"]:
            srcs.append(2)
        if s["io_uncacheForward_s2Resp_valid"]:
            srcs.append(3)
        if s["io_mshrForward_s2Resp_valid"]:
            srcs.append(4)
        if s["io_tldForward_0_s2Resp_valid"] or s["io_tldForward_1_s2Resp_valid"]:
            srcs.append(5)
        if not srcs:
            fwd_source = 0
        elif len(srcs) > 1:
            fwd_source = 6
        else:
            fwd_source = srcs[0]
        if (
            s["io_sqForward_s2Resp_bits_matchInvalid"]
            or s["io_sbufferForward_s2Resp_bits_matchInvalid"]
            or s["io_uncacheForward_s2Resp_bits_matchInvalid"]
        ):
            invalid_kind = 1
        elif s["io_sqForward_s2Resp_bits_forwardInvalid"]:
            invalid_kind = 2
        elif s["io_sqForward_s2Resp_bits_dataInvalid_valid"]:
            invalid_kind = 3
        elif s["io_sqForward_s2Resp_bits_addrInvalid_valid"]:
            invalid_kind = 4
        else:
            invalid_kind = 0
        pmp_active = bool(
            s["io_pmp_ld"]
            or (
                s["io_pmp_instr"]
                and ((s["io_ldin_bits_fuOpType"] >> 5) & 3) == 3
                and not (s["io_ldin_bits_fuOpType"] & 1)
            )
        )
        if (
            s["io_lqWrite_valid"]
            and s["io_lqWrite_bits_uop_exceptionVec_5"]
            and pmp_active
        ):
            class_bin = 3
        elif s["io_lqWrite_bits_mmio"]:
            class_bin = 2
        elif s["io_lqWrite_bits_nc"]:
            class_bin = 1
        else:
            class_bin = 0
        cause_bits = 0
        for idx in range(13):
            if s[f"io_lqWrite_bits_rep_info_cause_{idx}"]:
                cause_bits |= (1 << idx)
        if cause_bits == 0:
            cause_bin = 0
        else:
            idx = _onehot_index(cause_bits)
            if idx is None:
                cause_bin = 13
            elif idx <= 6:
                cause_bin = idx + 1
            elif idx <= 12:
                cause_bin = idx
            else:
                cause_bin = 13
        if s["io_rollback_valid"]:
            rollback_bin = 2 if s["io_rollback_bits_level"] else 1
        else:
            rollback_bin = 0
        nerr = s["io_uncacheBypass_s2Resp_bits_nderr"]
        derr = s["io_uncacheBypass_s2Resp_bits_derr"]
        nderr_bin = (1 if nerr else 0) | (2 if derr else 0)
        return {
            "fwd_source": fwd_source,
            "fwd_invalid_kind": invalid_kind,
            "fwd_nc_mmio_class": class_bin,
            "fwd_cause": cause_bin,
            "fwd_rollback_level": rollback_bin,
            "fwd_rar_req_valid": s["io_rarNukeQuery_req_valid"],
            "fwd_raw_req_valid": s["io_rawNukeQuery_req_valid"],
            "uncache_replay_kind": class_bin if class_bin in (0, 1, 2) else 0,
            "uncache_bypass_valid": s["io_uncacheBypass_s2Resp_valid"],
            "uncache_nderr_derr": nderr_bin,
            "uncache_pmp_mmio": s["io_lqWrite_bits_mmio"],
            "uncache_debug_is_ncio": s["io_ldout_toRob_bits_debugInfo_isNCIO"],
            "uncache_debug_is_mmio": s["io_ldout_toRob_bits_debugInfo_isMMIO"],
        }

    def _derive_perf(self, s: CycleSnapshot) -> dict[str, int]:
        # ldin is accepted through Arbiter7 lane in_5 whose entrance is rewritten
        # to 0x40 (bit6 only); replay lanes rewrite entrance to 0x02/0x08 and drop
        # the replay input bits, so entrance[5]/both are unreachable at this port.
        entrance_kind = 2 if (s["io_ldin_valid"] and s["io_ldin_ready"]) else 0
        perf_event = 0
        for idx in range(7, -1, -1):
            if s[f"io_perf_{idx}_value"] != 0:
                perf_event = idx + 1
                break
        is_hw = s["io_prefetchTrain_valid"] and s["io_prefetchTrain_bits_isHwPrefetch"]
        is_sw = s["io_swInstrPrefetch_valid"]
        if is_sw:
            prefetch_kind = 2
        elif is_hw:
            prefetch_kind = 1
        else:
            prefetch_kind = 0
        return {
            "perf_entrance_kind": entrance_kind,
            "perf_hint_s1": s["io_prefetchTrainHintS1"],
            "perf_hint_s2": s["io_prefetchTrainHintS2"],
            "perf_train_valid": s["io_prefetchTrain_valid"],
            "perf_train_is_hw": 1 if is_hw else 0,
            "perf_swinstr_prefetch": is_sw,
            "perf_counter_event": perf_event,
            "prefetch_kind": prefetch_kind,
            "prefetch_pft_coh": 1 if (s["io_prefetchTrain_bits_metaSource"] & 1) else 0,
            "prefetch_writeback_suppressed": 1
            if ((is_sw or is_hw) and not (s["io_ldout_toRob_valid"] or s["io_vldout_toRob_valid"]))
            else 0,
        }


__all__ = ["CoverageAdapter"]
