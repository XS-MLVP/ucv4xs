"""Cycle-aligned checker, independent comparison and obligation ledger.

The generic Toffee FIFO/Scoreboard pairing expects a request-response stream
with a response handshake. The generated LoadPipe has no exported response
valid/ready; responses are aligned by fixed S0->S1->S2/S3 pipeline windows and
several outputs are same-cycle combinational functions of producer inputs.
This checker therefore consumes the single immutable snapshot stream produced
by LoadPipeMonitor, computes expected values only through `model.py`, and
maintains per-UID offered/accepted/completed/cancelled/outstanding state.

No finish path resets the DUT, injects responses or clears debt.
"""

from dataclasses import dataclass, field
from typing import Dict, Mapping, Optional, Set

from model import (
    ModelError,
    ModelUnconfirmedError,
    expected_s0,
    expected_s1,
    expected_s2,
    expected_s3,
)
from transactions import LoadRequest, S1Response, TransactionError
from env.monitor import CycleSnapshot


class CheckError(AssertionError):
    """Observed DUT output differs from the independent model."""


class ScheduleError(RuntimeError):
    """Environment schedule/ownership conflict detected by the checker."""


S0_FIELD_MAP = {
    "s0_ready": ("s0_read", "req_ready"),
    "meta_read_valid": ("s0_read", "meta_read_valid"),
    "meta_read_idx": ("s0_read", "meta_read_idx"),
    "tag_read_valid": ("s0_read", "tag_read_valid"),
    "tag_read_idx": ("s0_read", "tag_read_idx"),
    "mtrack_s0_valid": ("mtrack", "s0_valid"),
    "mtrack_s0_vaddr": ("mtrack", "s0_vaddr"),
}

S1_FIELD_MAP = {
    "bank_read_valid": ("bank_read", "bank_read_valid"),
    "way_en": ("bank_read", "way_en"),
    "addr": ("bank_read", "addr"),
    "addr_dup": ("bank_read", "addr_dup"),
    "bankMask": ("bank_read", "bankMask"),
    "lqIdx_flag": ("bank_read", "lqIdx_flag"),
    "lqIdx_value": ("bank_read", "lqIdx_value"),
    "query_valid": ("spec", "query_valid"),
    "query_vaddr": ("spec", "query_vaddr"),
    "query_paddr": ("spec", "query_paddr"),
    "query_grow": ("spec", "query_grow"),
}

S2_FIELD_MAP = {
    "resp_data": ("response", "data"),
    "resp_miss": ("response", "miss"),
    "resp_mshr_id": ("response", "mshr_id"),
    "resp_meta_prefetch": ("response", "meta_prefetch"),
    "resp_handled": ("response", "handled"),
    "miss_req_valid": ("miss_channel", "miss_req_valid"),
    "miss_source": ("miss_channel", "miss_source"),
    "miss_cmd": ("miss_channel", "miss_cmd"),
    "miss_addr": ("miss_channel", "miss_addr"),
    "miss_vaddr": ("miss_channel", "miss_vaddr"),
    "miss_vaddrAlias": ("miss_channel", "miss_vaddrAlias"),
    "miss_vaddrSet": ("miss_channel", "miss_vaddrSet"),
    "miss_req_coh_state": ("miss_channel", "miss_req_coh_state"),
    "miss_id": ("miss_channel", "miss_id"),
    "miss_isBtoT": ("miss_channel", "miss_isBtoT"),
    "miss_occupy_way": ("miss_channel", "miss_occupy_way"),
    "miss_cancel": ("miss_channel", "miss_cancel"),
    "miss_isSpecMiss": ("miss_channel", "miss_isSpecMiss"),
    "s2_bank_conflict": ("conflict", "s2_bank_conflict"),
    "s2_rr_bank_conflict": ("conflict", "s2_rr_bank_conflict"),
    "s2_mq_nack": ("conflict", "s2_mq_nack"),
    "wbq_conflict_check_valid": ("miss_channel", "wbq_conflict_check_valid"),
    "wbq_conflict_check_bits": ("miss_channel", "wbq_conflict_check_bits"),
    "mtrack_s2_valid": ("mtrack", "s2_valid"),
    "mtrack_s2_vaddr": ("mtrack", "s2_vaddr"),
    "mtrack_s2_way": ("mtrack", "s2_way"),
    "tag_evict_valid": ("evict", "tag_evict_valid"),
}

S3_FIELD_MAP = {
    "error_delayed": ("response", "error_delayed"),
    "ecc_replay_delayed": ("response", "ecc_replay_delayed"),
    "tl_denied_delayed": ("response", "tl_denied_delayed"),
    "tl_corrupt_delayed": ("response", "tl_corrupt_delayed"),
    "data_evict_valid": ("evict", "data_evict_valid"),
}

REQUEST_PIN_FIELDS = (
    ("cmd", "req_cmd"),
    ("vaddr", "req_vaddr"),
    ("vaddr_dup", "req_vaddr_dup"),
    ("mask", "req_mask"),
    ("instrtype", "req_instrtype"),
    ("lqIdx_flag", "req_lqIdx_flag"),
    ("lqIdx_value", "req_lqIdx_value"),
    ("load128Req", "load128Req"),
)

S1_INPUT_FIELDS = (
    ("s1_kill", "s1_control", "s1_kill"),
    ("banked_data_read_ready", "s1_control", "banked_data_read_ready"),
    ("specmiss", "spec", "specmiss"),
    ("mshr_full", "spec", "mshr_full"),
)


@dataclass
class RequestRecord:
    uid: int
    req: LoadRequest
    accept_cycle: int
    s1_response: S1Response
    s1_paddr_lsu: int
    s1_paddr_dcache: int
    reached_s2: bool = False
    killed: bool = False
    completed: bool = False
    cancelled: bool = False
    s2_cycle: Optional[int] = None
    s3_cycle: Optional[int] = None
    saw_ready_low: bool = False
    accept_gap: int = 2
    observed_way_en: int = 0
    observed_bank_read_valid: int = 0
    observed_coh_state_nonzero: int = 0
    observed_spec_query_valid: int = 0


class LoadPipeChecker:
    """Single consumer of monitor snapshots with per-UID completion ledger."""

    def __init__(self, coverage_enabled: bool = False):
        self.coverage_enabled = coverage_enabled
        self._transaction_group = None
        self._miss_group = None
        self._conflict_group = None
        self._deferred_group = None
        self._coverage_sample_functions = None
        self._ready_low_uids: Set[int] = set()
        self._last_accept_cycle: Optional[int] = None
        if coverage_enabled:
            self._init_coverage()
        self.offered: Dict[int, LoadRequest] = {}
        self.accepted_uids: Set[int] = set()
        self.pending: Dict[int, RequestRecord] = {}
        self.by_cycle: Dict[int, RequestRecord] = {}
        self.completed_uids: Set[int] = set()
        self.cancelled_uids: Set[int] = set()
        self.snapshot_count = 0
        self.checked_fields: Set[str] = set()
        self.offered_count = 0
        self.accepted_count = 0
        self.completed_count = 0
        self.cancelled_count = 0

    def note_offer(self, req: LoadRequest):
        if not isinstance(req, LoadRequest):
            raise ScheduleError("offered transaction must be LoadRequest")
        existing = self.offered.get(req.uid)
        if existing is not None and existing != req:
            raise ScheduleError(
                f"uid {req.uid} re-offered with different fields"
            )
        if existing is None:
            self.offered[req.uid] = req
            self.offered_count += 1

    def _compare_phase(
        self,
        phase: str,
        rec: RequestRecord,
        expected: Mapping[str, int],
        snapshot: CycleSnapshot,
        skip=(),
    ):
        mapping = {
            "S0": S0_FIELD_MAP,
            "S1": S1_FIELD_MAP,
            "S2": S2_FIELD_MAP,
            "S3": S3_FIELD_MAP,
        }[phase]
        mismatches = []
        for key, exp in expected.items():
            if key in skip:
                continue
            if key not in mapping:
                raise CheckError(
                    f"{phase}: model field '{key}' has no observation map"
                )
            bundle, field = mapping[key]
            act = snapshot.out(bundle, field)
            self.checked_fields.add(f"{phase}.{key}")
            if act != exp:
                mismatches.append(
                    f"{phase}.{key} [{bundle}.{field}] expected "
                    f"0x{exp:x} ({exp}) actual 0x{act:x} ({act})"
                )
        if mismatches:
            raise CheckError(
                f"uid={rec.uid} cycle={snapshot.cycle} request "
                f"vaddr=0x{rec.req.vaddr:x} mask=0x{rec.req.mask:x} "
                f"instrtype={rec.req.instrtype} load128={rec.req.load128Req}: "
                + "; ".join(mismatches)
            )

    def _request_pin_values_match(self, snapshot: CycleSnapshot, req: LoadRequest):
        for attr, field in REQUEST_PIN_FIELDS:
            act = snapshot.inp("request", field)
            exp = getattr(req, attr)
            if act != exp:
                raise ScheduleError(
                    f"accepted request uid={req.uid} pin request.{field}="
                    f"{act} != offered {attr}={exp}"
                )
        lsu = snapshot.inp("s1_control", "s1_paddr_dup_lsu")
        dc = snapshot.inp("s1_control", "s1_paddr_dup_dcache")
        if lsu != req.paddr_dup_lsu or dc != req.paddr_dup_dcache:
            raise ScheduleError(
                f"uid={req.uid} duplicate paddr pins lsu=0x{lsu:x} "
                f"dcache=0x{dc:x} != offered lsu=0x{req.paddr_dup_lsu:x} "
                f"dcache=0x{req.paddr_dup_dcache:x}"
            )

    def _s1_inputs_match(self, snapshot: CycleSnapshot, rec: RequestRecord):
        cur = snapshot.s1_response()
        if cur != rec.s1_response:
            raise ScheduleError(
                f"uid={rec.uid} S1 response inputs changed between accept "
                f"cycle {rec.accept_cycle} and capture cycle {snapshot.cycle}"
            )
        lsu = snapshot.inp("s1_control", "s1_paddr_dup_lsu")
        dc = snapshot.inp("s1_control", "s1_paddr_dup_dcache")
        if lsu != rec.s1_paddr_lsu or dc != rec.s1_paddr_dcache:
            raise ScheduleError(
                f"uid={rec.uid} duplicate paddr pins changed during S1 cycle "
                f"({snapshot.cycle})"
            )

    def _check_always(self, snapshot: CycleSnapshot):
        ready_exp = snapshot.inp("request", "tag_read_ready")
        ready_act = snapshot.out("s0_read", "req_ready")
        if ready_act != ready_exp:
            raise CheckError(
                f"cycle={snapshot.cycle} s0_read.req_ready={ready_act} != "
                f"request.tag_read_ready={ready_exp}"
            )
        for out_field, in_field in (
            ("s2_bank_conflict", "bank_conflict_slow"),
            ("s2_rr_bank_conflict", "rr_bank_conflict_slow"),
        ):
            act = snapshot.out("conflict", out_field)
            exp = snapshot.inp("conflict", in_field)
            if act != exp:
                raise CheckError(
                    f"cycle={snapshot.cycle} conflict.{out_field}={act} != "
                    f"conflict.{in_field}={exp}"
                )
        packed = snapshot.bank_data().packed_128()
        data_act = snapshot.out("response", "data")
        if data_act != packed:
            raise CheckError(
                f"cycle={snapshot.cycle} response.data=0x{data_act:x} != "
                f"packed bank data 0x{packed:x}"
            )
        id_act = snapshot.out("response", "mshr_id")
        id_exp = snapshot.inp("miss_channel", "miss_resp_id")
        if id_act != id_exp:
            raise CheckError(
                f"cycle={snapshot.cycle} response.mshr_id={id_act} != "
                f"miss_channel.miss_resp_id={id_exp}"
            )

    def _check_no_s2_activity(
        self, snapshot: CycleSnapshot, reason: str
    ):
        valid_outputs = (
            ("miss_channel", "miss_req_valid"),
            ("mtrack", "s2_valid"),
            ("response", "handled"),
            ("miss_channel", "wbq_conflict_check_valid"),
            ("miss_channel", "miss_isSpecMiss"),
            ("evict", "tag_evict_valid"),
        )
        for bundle, field in valid_outputs:
            act = snapshot.out(bundle, field)
            if act != 0:
                raise CheckError(
                    f"cycle={snapshot.cycle} unexpected S2 activity "
                    f"{bundle}.{field}={act} ({reason})"
                )

    def _init_coverage(self):
        import importlib

        cov = importlib.import_module("coverage")
        self._transaction_group = cov.instantiate_transaction_group()
        self._miss_group = cov.instantiate_miss_group()
        self._conflict_group = cov.instantiate_conflict_group()
        self._deferred_group = cov.instantiate_deferred_group()
        self._coverage_sample_functions = (
            cov.sample_transaction,
            cov.sample_miss,
            cov.sample_conflict,
            cov.sample_deferred,
        )

    @staticmethod
    def _mask_kind(req: LoadRequest) -> int:
        if req.load128Req:
            return 4
        if req.mask == 0:
            return 0
        if req.mask == 0xFFFF:
            return 2
        if bin(req.mask).count("1") == 1:
            return 3
        return 1

    @staticmethod
    def _data_pattern(bank_data) -> int:
        packed = bank_data.packed_128()
        if packed == 0:
            return 0
        if packed == (1 << 128) - 1:
            return 1
        if bin(packed).count("1") == 1:
            return 2
        if all(
            word != 0 and (word & (word - 1)) == 0
            for word in bank_data.raw_data
        ):
            return 2
        return 3

    def _sample_conflict(self, snapshot: CycleSnapshot, cycle_kind: int):
        if not self.coverage_enabled:
            return
        sample_conflict = self._coverage_sample_functions[2]
        bank_in = snapshot.inp("conflict", "bank_conflict_slow")
        rr_in = snapshot.inp("conflict", "rr_bank_conflict_slow")
        bank_out = snapshot.out("conflict", "s2_bank_conflict")
        rr_out = snapshot.out("conflict", "s2_rr_bank_conflict")
        sample_conflict(
            self._conflict_group,
            {
                "bank_conflict_slow": bank_in,
                "rr_bank_conflict_slow": rr_in,
                "s2_bank_conflict": bank_out,
                "s2_rr_bank_conflict": rr_out,
                "conflict_input_combo": bank_in * 2 + rr_in,
                "conflict_output_combo": bank_out * 2 + rr_out,
                "conflict_cycle_kind": cycle_kind,
            },
        )

    def _sample_transaction_and_miss(self, rec: RequestRecord, snapshot: CycleSnapshot):
        if not self.coverage_enabled:
            return
        sample_transaction, sample_miss, _, _ = self._coverage_sample_functions
        req = rec.req
        hash_val = 0
        for shift in range(12, 48, 2):
            hash_val ^= (req.vaddr >> shift) & 0x3
        dcache_idx = (hash_val << 6) | ((req.vaddr >> 6) & 0x3F)
        offset_class = (req.vaddr >> 4) & 0x3
        mask_kind = self._mask_kind(req)
        resp_miss = snapshot.out("response", "miss")
        transaction_snapshot = {
            "accept_ready": 0 if rec.saw_ready_low else 1,
            "request_gap": rec.accept_gap,
            "addr_offset_class": offset_class,
            "set_index_boundary": dcache_idx,
            "load128": req.load128Req,
            "way_hit": rec.observed_way_en,
            "coh_state_valid": rec.observed_coh_state_nonzero,
            "resp_miss": resp_miss,
            "data_pattern": self._data_pattern(snapshot.bank_data()),
            "s1_kill": rec.s1_response.s1_kill,
            "instrtype_prefetch": 1 if req.instrtype == 3 else 0,
            "bank_read_valid": rec.observed_bank_read_valid,
            "mask_kind": mask_kind,
            "mask_offset_cross": (mask_kind * 4 + offset_class)
            if mask_kind < 4
            else 0x100,
            "lqidx_flag": req.lqIdx_flag,
        }
        sample_transaction(self._transaction_group, transaction_snapshot)

        miss_ready = snapshot.inp("miss_channel", "miss_req_ready")
        wbq_block = snapshot.inp("miss_channel", "wbq_block_miss_req")
        mshr_full = rec.s1_response.mshr_full
        specmiss = rec.s1_response.specmiss
        grant_valid = snapshot.inp("spec", "grant_valid")
        spec_query_valid = rec.observed_spec_query_valid
        if not specmiss:
            spec_cross = 0
        elif mshr_full:
            spec_cross = 2
        elif rec.s1_response.s1_kill:
            spec_cross = 3
        elif spec_query_valid and resp_miss == 0:
            spec_cross = 1
        elif spec_query_valid and grant_valid:
            spec_cross = 4
        elif spec_query_valid:
            spec_cross = 5
        else:
            spec_cross = 1
        miss_addr = snapshot.out("miss_channel", "miss_addr")
        miss_snapshot = {
            "miss_req_valid": snapshot.out("miss_channel", "miss_req_valid"),
            "miss_req_ready": miss_ready,
            "mshr_full": mshr_full,
            "wbq_block": wbq_block,
            "miss_resp_handled": snapshot.inp(
                "miss_channel", "miss_resp_handled"
            ),
            "resp_handled": snapshot.out("response", "handled"),
            "mq_nack": snapshot.out("conflict", "s2_mq_nack"),
            "miss_control_cross": miss_ready * 4 + wbq_block * 2 + mshr_full,
            "miss_addr_aligned": 1 if (miss_addr & 0x3F) == 0 else 0,
            "spec_query_valid": spec_query_valid,
            "specmiss_input": specmiss,
            "grant_valid": grant_valid,
            "isSpecMiss": snapshot.out("miss_channel", "miss_isSpecMiss"),
            "spec_control_cross": spec_cross,
        }
        sample_miss(self._miss_group, miss_snapshot)

    def process(self, snapshot: CycleSnapshot):
        self.snapshot_count += 1
        self._check_always(snapshot)
        cycle = snapshot.cycle
        req_valid = snapshot.inp("request", "req_valid")
        offered = snapshot.offered
        if req_valid:
            if offered is None:
                raise ScheduleError(
                    f"cycle={cycle} req_valid driven without offered transaction"
                )
            self.note_offer(offered)
            if not snapshot.out("s0_read", "req_ready"):
                self._ready_low_uids.add(offered.uid)
        elif offered is not None:
            raise ScheduleError(
                f"cycle={cycle} offered uid={offered.uid} passed while "
                "request.req_valid=0"
            )

        accepted_rec = None
        if req_valid and snapshot.out("s0_read", "req_ready"):
            if offered is None:
                raise ScheduleError(
                    f"cycle={cycle} accepted request has no offered identity"
                )
            self._request_pin_values_match(snapshot, offered)
            if offered.uid in self.accepted_uids:
                raise CheckError(
                    f"uid={offered.uid} accepted more than once"
                )
            if self._last_accept_cycle is None:
                accept_gap = 2
            else:
                accept_gap = min(max(cycle - self._last_accept_cycle - 1, 0), 2)
            tag_meta = snapshot.tag_meta()
            way_en = snapshot.out("bank_read", "way_en")
            coh_nonzero = 0
            if way_en and (way_en & (way_en - 1)) == 0:
                way_index = way_en.bit_length() - 1
                coh_nonzero = 1 if tag_meta.coh_state[way_index] != 0 else 0
            rec = RequestRecord(
                uid=offered.uid,
                req=offered,
                accept_cycle=cycle,
                s1_response=snapshot.s1_response(),
                s1_paddr_lsu=snapshot.inp("s1_control", "s1_paddr_dup_lsu"),
                s1_paddr_dcache=snapshot.inp(
                    "s1_control", "s1_paddr_dup_dcache"
                ),
                saw_ready_low=offered.uid in self._ready_low_uids,
                accept_gap=accept_gap,
                observed_way_en=way_en,
                observed_bank_read_valid=snapshot.out(
                    "bank_read", "bank_read_valid"
                ),
                observed_coh_state_nonzero=coh_nonzero,
                observed_spec_query_valid=snapshot.out("spec", "query_valid"),
            )
            self._last_accept_cycle = cycle
            self.accepted_uids.add(rec.uid)
            self.accepted_count += 1
            self.pending[rec.uid] = rec
            self.by_cycle[cycle] = rec
            accepted_rec = rec

        # S2 phase: request accepted one rising edge earlier.
        active_s2 = False
        prev = self.by_cycle.get(cycle - 1)
        if prev is not None:
            self._s1_inputs_match(snapshot, prev)
            if prev.s1_response.s1_kill:
                prev.killed = True
                prev.cancelled = True
                self.cancelled_count += 1
                self.cancelled_uids.add(prev.uid)
                self.pending.pop(prev.uid, None)
                self._sample_transaction_and_miss(prev, snapshot)
            else:
                try:
                    expected = expected_s2(
                        prev.req, prev.s1_response.tag_meta, snapshot.s2_response()
                    )
                except ModelError:
                    raise
                self._compare_phase("S2", prev, expected, snapshot)
                prev.reached_s2 = True
                prev.s2_cycle = cycle
                active_s2 = True
                self._sample_transaction_and_miss(prev, snapshot)

        if not active_s2:
            self._check_no_s2_activity(snapshot, "no active S2 request")
        self._sample_conflict(snapshot, 1 if active_s2 else 0)

        # S3 phase: request accepted two rising edges earlier that reached S2.
        active_s3 = False
        prev2 = self.by_cycle.get(cycle - 2)
        if prev2 is not None and prev2.reached_s2 and not prev2.completed:
            if snapshot.s2_response().s2_kill:
                raise ModelUnconfirmedError(
                    "s2_kill/cancel semantics are LP-REQ-010/OBS-008 open"
                )
            expected = expected_s3(prev2.req, snapshot.s3_delayed())
            self._compare_phase("S3", prev2, expected, snapshot)
            prev2.completed = True
            prev2.s3_cycle = cycle
            self.completed_count += 1
            self.completed_uids.add(prev2.uid)
            self.pending.pop(prev2.uid, None)
            active_s3 = True

        if not active_s3:
            for key, (bundle, field) in S3_FIELD_MAP.items():
                act = snapshot.out(bundle, field)
                if act != 0:
                    raise CheckError(
                        f"cycle={cycle} unexpected S3 output "
                        f"{bundle}.{field}={act} with no active S3 request"
                    )

        # S0/S1 phase for the request accepted at this rising edge.
        if accepted_rec is not None:
            s0_expected = expected_s0(
                accepted_rec.req,
                req_valid=1,
                tag_read_ready=snapshot.inp("request", "tag_read_ready"),
            )
            self._compare_phase("S0", accepted_rec, s0_expected, snapshot)
            s1_expected = expected_s1(
                accepted_rec.req, accepted_rec.s1_response
            )
            skip = ()
            if accepted_rec.s1_response.s1_kill:
                # OBS-007: same-cycle bank read valid under s1_kill is a
                # recorded gap, not a pass/fail criterion.
                skip = ("bank_read_valid",)
            self._compare_phase(
                "S1", accepted_rec, s1_expected, snapshot, skip=skip
            )
        else:
            if snapshot.out("s0_read", "meta_read_valid") or snapshot.out(
                "s0_read", "tag_read_valid"
            ):
                raise CheckError(
                    f"cycle={cycle} S0 read valid asserted without acceptance"
                )
            if snapshot.out("bank_read", "bank_read_valid"):
                raise CheckError(
                    f"cycle={cycle} bank_read_valid asserted without S1 request"
                )
            if snapshot.out("spec", "query_valid"):
                raise CheckError(
                    f"cycle={cycle} spec query valid asserted without S1 request"
                )
        return accepted_rec

    def status(self, uid: int) -> dict:
        """Return per-UID lifecycle state without mutating obligations."""
        return {
            "offered": uid in self.offered,
            "accepted": uid in self.accepted_uids,
            "completed": uid in self.completed_uids,
            "cancelled": uid in self.cancelled_uids,
            "outstanding": uid in self.pending,
        }

    def ledger(self) -> dict:
        outstanding = len(self.pending)
        unaccepted = len(set(self.offered) - self.accepted_uids)
        return {
            "offered": self.offered_count,
            "accepted": self.accepted_count,
            "completed": self.completed_count,
            "cancelled": self.cancelled_count,
            "outstanding": outstanding,
            "unaccepted_offers": unaccepted,
            "snapshots": self.snapshot_count,
            "checked_fields": len(self.checked_fields),
        }

    def finish(self, require_requests: bool = True):
        """Verify request conservation without resetting or injecting inputs."""
        ledger = self.ledger()
        if self.pending:
            raise CheckError(
                "outstanding accepted requests not completed: "
                + ", ".join(
                    f"uid={uid} accept_cycle={rec.accept_cycle}"
                    for uid, rec in sorted(self.pending.items())
                )
            )
        unaccepted = sorted(set(self.offered) - self.accepted_uids)
        if unaccepted:
            raise CheckError(
                "offered requests never accepted: "
                + ", ".join(str(uid) for uid in unaccepted)
            )
        if self.accepted_count != self.completed_count + self.cancelled_count:
            raise CheckError(
                f"ledger imbalance: accepted={self.accepted_count} "
                f"completed={self.completed_count} "
                f"cancelled={self.cancelled_count}"
            )
        if require_requests and self.accepted_count == 0:
            raise CheckError("zero accepted requests; no scenario completion")
        return ledger
