"""Same-edge checker, ledger consumer and coverage sampler for ProbeQueue.

Every DriveStable snapshot is processed in this single consumption path:

1. the independent model predicts the pre-edge outputs from the snapshot
   inputs and the previously committed state;
2. the checker compares all ready/valid controls, all io_pipe_req_bits_* fields
   only when io_pipe_req_valid==1 (OP-18) and all perf values after the initial
   reset warmup; the first mismatch raises CheckerMismatch immediately;
3. only after a successful comparison are functional-coverage samples emitted
   from public ports plus the independent model classification;
4. the model state is committed and the per-UID ledger is updated from the
   observed accept/retry/complete/cancel events of that same edge.

finish() never resets the DUT and never injects responses; unresolved
accepted obligations are reported as an error instead of being cleared.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from model import CycleResult, ReferenceModel
from transactions import (
    CycleSnapshot,
    LedgerStatus,
    PIPE_FIELDS,
    ProtocolError,
    TransactionLedger,
    block_of,
)


class CheckerError(AssertionError):
    """Base class for checker failures."""


class CheckerMismatch(CheckerError):
    """A public output differed from the independent model prediction."""


class CheckerIncomplete(CheckerError):
    """Accepted transactions remained outstanding at finish."""


class IllegalStimulusError(CheckerError):
    """A legal-domain precondition was violated by the offered stimulus."""


def _load_coverage_module():
    path = Path(__file__).with_name("coverage.py")
    name = "pq_coverage_model"
    existing = sys.modules.get(name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise CheckerError(f"cannot load local coverage model from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class CoverageSampler:
    """Transaction-level functional coverage sampled after each comparison."""

    def __init__(self) -> None:
        self.module = _load_coverage_module()
        self.groups = self.module.instantiate_groups()
        self._prev_selected_payload: tuple[int, ...] | None = None
        self._prev_update_resv_set = 0
        self._prev_lrsc_active = False
        self._prev_resvset_blocked = False
        self._lrsc_recovered = False
        self._resvset_recovered = False
        self._backpressure_run = 0
        self._after_reset = False
        self._first_grant_after_reset = False
        self._reset_pending = False
        self._resvset_cause = 0

    @property
    def group_list(self) -> list[Any]:
        return list(self.groups.values())

    def _payload(self, result: CycleResult) -> tuple[int, ...]:
        bits = result.expected_pipe_bits
        return (
            bits.local_evict,
            bits.local_evict_tag,
            bits.local_evict_clean_only,
            bits.local_evict_way_en,
            bits.probe_param,
            bits.probe_need_data,
            bits.cmd,
            bits.vaddr,
            bits.addr,
            bits.id,
        )

    def sample(self, result: CycleResult, ledger: TransactionLedger) -> None:
        m = self.module
        g = self.groups
        snap = result.snapshot
        events = result.events
        pre = result.pre_state
        work = result.work_state
        observed_pipe_valid = snap.pipe_valid
        pipe_bits = snap.pipe_bits() if observed_pipe_valid else None
        fire = bool(observed_pipe_valid and snap.pipe_ready)
        chosen_source = events.chosen

        # -- CP-ACCEPT-ALLOC ---------------------------------------------------
        accepted_probe = bool(events.accepted_probe)
        stalled_full = bool(snap.mem_probe_valid and not snap.mem_probe_ready)
        if accepted_probe or stalled_full:
            slot = events.accepted_probe[0][0] if accepted_probe else -1
            occupancy = sum(1 for e in pre.probes if e.state != 0)
            alloc_after = 0
            if accepted_probe:
                alloc_after = 2 if ledger.slot_was_released(slot) else 1
            m.sample_accept_alloc(
                g["probe_queue.accept_alloc"],
                ready=bool(snap.mem_probe_ready),
                accepted=accepted_probe,
                alloc_slot=slot,
                occupancy=occupancy,
                alloc_after_release=alloc_after,
                stalled_full=stalled_full,
            )

        # -- CP-VADDR / CP-FIELDS (only real probe handshake) ------------------
        if fire and pipe_bits is not None and not pipe_bits.local_evict:
            low12 = pipe_bits.addr & 0xFFF
            low12_class = 0 if low12 == 0 else (2 if low12 == 0xFFF else 1)
            high_class = 0 if (pipe_bits.addr >> 12) == 0 else 1
            m.sample_probe_vaddr(
                g["probe_queue.probe_vaddr"],
                alias_bits=(pipe_bits.vaddr >> 12) & 0x3,
                addr_low12_class=low12_class,
                addr_high_class=high_class,
                need_data=pipe_bits.probe_need_data,
                param=pipe_bits.probe_param,
                vaddr_high36_zero=((pipe_bits.vaddr >> 36) == 0),
            )
            fixed_zero = (
                pipe_bits.local_evict == 0
                and pipe_bits.local_evict_tag == 0
                and pipe_bits.local_evict_clean_only == 0
                and pipe_bits.local_evict_way_en == 0
                and pipe_bits.cmd == 0
            )
            m.sample_probe_fields(
                g["probe_queue.probe_fields"],
                param_need_data=pipe_bits.probe_param * 2 + pipe_bits.probe_need_data,
                fixed_fields_zero=fixed_zero,
                id_slot=pipe_bits.id & 0x7,
                id_high3_zero=((pipe_bits.id >> 3) == 0),
                request_kind=1,
            )

        # -- CP-LRSC -----------------------------------------------------------
        selected_valid = bool(pre.selected_req_valid)
        selected_addr = pre.selected_bits.addr
        selected_kind = 0 if pre.selected_bits.local_evict == 0 else 1
        lrsc_active = bool(snap.lrsc_valid)
        if lrsc_active or selected_valid or self._prev_lrsc_active:
            if not lrsc_active or not selected_valid:
                relation = 4
            else:
                lb = (snap.lrsc_bits >> 6) & ((1 << 42) - 1)
                rb = block_of(selected_addr)
                if lb == rb:
                    relation = 0 if ((snap.lrsc_bits & 0x3F) == (selected_addr & 0x3F)) else 1
                elif abs(lb - rb) == 1:
                    relation = 2
                else:
                    relation = 3
            request_kind = selected_kind if selected_valid else 2
            blocked_now = bool(
                lrsc_active
                and selected_valid
                and not observed_pipe_valid
                and ((snap.lrsc_bits >> 6) & ((1 << 42) - 1)) == block_of(selected_addr)
            )
            if blocked_now:
                outcome = 0
                blocked_kind = 0 if selected_kind == 0 else 1
                self._lrsc_recovered = True
            elif fire and self._lrsc_recovered:
                outcome = 2
                blocked_kind = 2
                self._lrsc_recovered = False
            elif fire:
                outcome = 1
                blocked_kind = 2
            else:
                outcome = 3
                blocked_kind = 2
            m.sample_lrsc_block(
                g["probe_queue.lrsc_block"],
                block_relation=relation,
                request_kind=request_kind,
                outcome=outcome,
                blocked_kind=blocked_kind,
                recovered_once=(outcome == 2),
            )
        self._prev_lrsc_active = lrsc_active

        # -- CP-RESVSET --------------------------------------------------------
        resvset_blocked = bool(
            selected_valid and not observed_pipe_valid and work.resvset_block
        )
        update = bool(snap.update_resv_set)
        if update or resvset_blocked or self._prev_resvset_blocked or fire:
            if not update:
                update_pattern = 2
            elif self._prev_update_resv_set:
                update_pattern = 1
            else:
                update_pattern = 0
            if update and not selected_valid:
                outcome = 1
                self._resvset_recovered = True
            elif resvset_blocked:
                outcome = 0
                self._resvset_recovered = True
            elif fire and self._resvset_recovered:
                outcome = 2
                self._resvset_recovered = False
            else:
                outcome = 3
            if resvset_blocked:
                backpressure = 0 if snap.pipe_ready else 1
            else:
                backpressure = 2
            m.sample_resvset_block(
                g["probe_queue.resvset_block"],
                update_pattern=update_pattern,
                pending_request=1 if selected_valid else 0,
                outcome=outcome,
                backpressure=backpressure,
                recovered_once=(outcome == 2),
            )
        self._prev_update_resv_set = 1 if update else 0
        self._prev_resvset_blocked = resvset_blocked

        # -- CP-RESP-REPLAY ----------------------------------------------------
        resp = events.resp_event
        resp_valid = bool(resp.get("valid", False))
        waiting_slots = [i for i, e in enumerate(pre.probes) if e.state == 2]
        if not snap.reset:
            if resp_valid:
                resp_id = int(resp["id"])
                replay = int(resp["replay"])
                match = (
                    pre.probes[resp_id]
                    if 0 <= resp_id < 8 and pre.probes[resp_id].state == 2
                    else None
                )
                if match is None:
                    resp_event = 2 if waiting_slots else 4
                    outcome = 3
                    retry_ready = 2
                    fields_preserved = 0
                else:
                    resp_event = 1 if replay else 0
                    retry_ready = 1 if result.retry_ready else 0
                    if replay:
                        outcome = 1 if result.retry_ready else 2
                    else:
                        outcome = 0
                    fields_preserved = 1
            elif waiting_slots:
                # A waiting entry observed on an edge with response valid=0
                # (and no merged evict done_resp): legal no-effect domain.
                resp_event = 3
                outcome = 3
                retry_ready = 2
                fields_preserved = 0
            else:
                # No waiting entry and no response event on this edge.
                resp_event = 5
                outcome = 4
                retry_ready = 2
                fields_preserved = 0
            m.sample_entry_life(
                g["probe_queue.entry_life"],
                resp_event=resp_event,
                retry_ready=retry_ready,
                outcome=outcome,
                fields_preserved=fields_preserved,
            )

        # -- CP-EVICT ----------------------------------------------------------
        if events.accepted_tag is not None or events.accepted_data is not None:
            req = events.accepted_tag or events.accepted_data
            kind = 0 if req.kind == "tag" else 1
            way_class = 0 if req.way_en == 0 else (1 if req.way_en == 0xF else 2)
            m.sample_evict(
                g["probe_queue.evict"],
                evict_kind=kind,
                probe_bit=req.probe,
                clean_only=req.clean_only,
                way_en_class=way_class,
                addr_low6_nonzero=1 if (req.addr & 0x3F) else 0,
                probe_id=req.probe_id,
                done_bits=2,
                done_outcome=4,
                forced_replay=0,
            )
        if fire and pipe_bits is not None and pipe_bits.local_evict:
            src = chosen_source if chosen_source is not None else -1
            if src == 8:
                req = pre.tag
                kind = 0
            elif src == 9:
                req = pre.data
                kind = 1
            else:
                req = None
                kind = 2
            way_class = 2
            if req is not None:
                way_class = 0 if req.req_way_en == 0 else (1 if req.req_way_en == 0xF else 2)
            m.sample_evict(
                g["probe_queue.evict"],
                evict_kind=kind,
                probe_bit=req.req_probe if req is not None else 2,
                clean_only=req.req_clean_only if req is not None else 2,
                way_en_class=way_class,
                addr_low6_nonzero=(
                    (1 if (req.req_addr & 0x3F) else 0) if req is not None else 2
                ),
                probe_id=(req.req_probe_id if req is not None else 8),
                done_bits=2,
                done_outcome=4,
                forced_replay=0,
            )
        done = events.evict_done_consumed
        if done:
            bits = int(done["bits"])
            tag_consumed = bool(done.get("tag_consumed"))
            data_consumed = bool(done.get("data_consumed"))
            entry = pre.tag if bits else pre.data
            if tag_consumed or data_consumed:
                done_outcome = 1 if entry.req_probe else 0
            elif int(done.get("tag_state", 0)) == 3 and int(done.get("data_state", 0)) == 3:
                done_outcome = 3
            elif snap.resp_valid and (
                int(done.get("tag_state", 0)) == 3 or int(done.get("data_state", 0)) == 3
            ):
                done_outcome = 2
            else:
                done_outcome = 4
            m.sample_evict(
                g["probe_queue.evict"],
                evict_kind=2,
                probe_bit=2,
                clean_only=2,
                way_en_class=3,
                addr_low6_nonzero=2,
                probe_id=8,
                done_bits=bits,
                done_outcome=done_outcome,
                forced_replay=0,
            )
        done_resp_pending = bool(pre.tag.state == 3 or pre.data.state == 3)
        if resp_valid and resp.get("merged"):
            merged_outcome = (
                3 if pre.tag.state == 3 and pre.data.state == 3 else 4
            )
            m.sample_evict(
                g["probe_queue.evict"],
                evict_kind=2,
                probe_bit=2,
                clean_only=2,
                way_en_class=3,
                addr_low6_nonzero=2,
                probe_id=8,
                done_bits=2,
                done_outcome=merged_outcome,
                forced_replay=1,
            )
        elif resp_valid and done_resp_pending:
            # External probe response is present while a probe=1 evict waits in
            # done_resp state; probe_resp has priority and done_resp waits.
            m.sample_evict(
                g["probe_queue.evict"],
                evict_kind=2,
                probe_bit=2,
                clean_only=2,
                way_en_class=3,
                addr_low6_nonzero=2,
                probe_id=8,
                done_bits=2,
                done_outcome=2,
                forced_replay=0,
            )

        # -- CP-ARB-HOLD -------------------------------------------------------
        if events.valid_sources or selected_valid or fire or self._backpressure_run:
            concurrency_count = len(events.valid_sources)
            if concurrency_count == 0:
                concurrency = 0
            elif concurrency_count == 1:
                concurrency = 1
            elif concurrency_count <= 4:
                concurrency = 2
            elif concurrency_count <= 8:
                concurrency = 3
            else:
                concurrency = 4
            if fire:
                backpressure = 0
                self._backpressure_run = 0
            elif selected_valid:
                self._backpressure_run += 1
                backpressure = 1 if self._backpressure_run == 1 else 2
            else:
                backpressure = 3
            resv_block = bool(work.selected_req_valid and work.resvset_block)
            block_during = self._resvset_cause if resv_block else 0
            payload = self._payload(result)
            hold_stable = 1 if (
                selected_valid
                and not fire
                and self._prev_selected_payload == payload
            ) else 0
            post_reset_start = 1 if self._first_grant_after_reset else 0
            m.sample_arb_hold(
                g["probe_queue.arb_hold"],
                source_index=chosen_source if chosen_source is not None else 10,
                concurrency=concurrency,
                backpressure=backpressure,
                block_during=block_during,
                same_cycle_switch=bool(fire and events.t_event),
                hold_stable=hold_stable,
                post_reset_start=post_reset_start,
            )
            self._prev_selected_payload = payload if selected_valid else None
        if events.t_event:
            self._first_grant_after_reset = False

        # -- CP-PERF -----------------------------------------------------------
        if result.tick >= 0 and (not snap.reset or result.tick > 1):
            p0 = snap.get("io_perf_0_value")
            p1 = snap.get("io_perf_1_value")
            p2 = snap.get("io_perf_2_value")
            p3 = snap.get("io_perf_3_value")
            p4 = snap.get("io_perf_4_value")
            count = pre.perf_valid_count
            if count <= 1:
                region = 0
            elif count == 2:
                region = 1
            elif count <= 4:
                region = 2
            elif count <= 6:
                region = 3
            else:
                region = 4
            if p0:
                perf_event = 1
            elif p1:
                perf_event = 2
            elif p2:
                perf_event = 3
            elif p3:
                perf_event = 4
            elif p4:
                perf_event = 5
            else:
                perf_event = 0
            latency_class = 1 if p0 else (2 if (p1 or p2 or p3 or p4) else 0)
            high5_zero = all(v < 2 for v in (p0, p1, p2, p3, p4))
            evict_excluded = 1 if (pre.tag.state != 0 or pre.data.state != 0) else 0
            m.sample_perf(
                g["probe_queue.perf"],
                probe_count_region=region,
                perf_event=perf_event,
                evict_excluded=evict_excluded,
                latency_class=latency_class,
                high5_zero=high5_zero,
            )

        # -- CP-RESET ----------------------------------------------------------
        if snap.reset:
            inflight = any(e.state != 0 for e in pre.probes) or pre.tag.state != 0 or pre.data.state != 0
            if pre.selected_req_valid:
                context = 2
            elif inflight:
                context = 1
            else:
                context = 0
            m.sample_reset(
                g["probe_queue.reset"],
                reset_context=context,
                probe_ready_after_reset=bool(snap.mem_probe_ready),
                tag_ready_after_reset=bool(snap.tag_ready),
                data_ready_after_reset=bool(snap.data_ready),
                post_reset_valid=1 if observed_pipe_valid else 0,
                bits_sampled_when_invalid=False,
            )
            self._reset_pending = True
            self._after_reset = True
        elif self._after_reset:
            m.sample_reset(
                g["probe_queue.reset"],
                reset_context=3,
                probe_ready_after_reset=bool(snap.mem_probe_ready),
                tag_ready_after_reset=bool(snap.tag_ready),
                data_ready_after_reset=bool(snap.data_ready),
                post_reset_valid=1 if observed_pipe_valid else 0,
                bits_sampled_when_invalid=False,
            )
            self._after_reset = False
            self._first_grant_after_reset = True

        # -- CP-LEGAL ----------------------------------------------------------
        if events.accepted_probe:
            m.sample_legal_domain(
                g["probe_queue.legal_domain"],
                request_domain=0,
                illegal_offered=False,
                same_block_inflight=False,
            )
        if events.accepted_tag is not None:
            m.sample_legal_domain(
                g["probe_queue.legal_domain"],
                request_domain=1,
                illegal_offered=False,
                same_block_inflight=False,
            )
        if events.accepted_data is not None:
            m.sample_legal_domain(
                g["probe_queue.legal_domain"],
                request_domain=2,
                illegal_offered=False,
                same_block_inflight=False,
            )
        if (
            not snap.reset
            and not events.accepted_probe
            and events.accepted_tag is None
            and events.accepted_data is None
        ):
            m.sample_legal_domain(
                g["probe_queue.legal_domain"],
                request_domain=3,
                illegal_offered=False,
                same_block_inflight=False,
            )

        # -- Resvset cause for the next edge ----------------------------------
        if events.t_event and result.chosen_bits is not None:
            match_addr = result.chosen_bits.addr
            match_valid = True
        elif work.selected_req_valid:
            match_addr = work.selected_bits.addr
            match_valid = True
        else:
            match_addr = 0
            match_valid = False
        lrsc_match_now = bool(
            match_valid
            and snap.lrsc_valid
            and ((snap.lrsc_bits >> 6) & ((1 << 42) - 1)) == block_of(match_addr)
        )
        cause = 0
        if lrsc_match_now:
            cause |= 1
        if snap.update_resv_set:
            cause |= 2
        self._resvset_cause = cause


class ProbeQueueChecker:
    """Cycle checker, ledger consumer and coverage driver."""

    def __init__(
        self,
        model: ReferenceModel | None = None,
        ledger: TransactionLedger | None = None,
        *,
        coverage_enabled: bool = True,
    ) -> None:
        self.model = model or ReferenceModel()
        self.ledger = ledger or TransactionLedger()
        self.coverage = CoverageSampler() if coverage_enabled else None
        self.processed = 0
        self.last_tick = -1
        self.mismatches = 0
        self._failed: BaseException | None = None

    @property
    def coverage_groups(self) -> list[Any]:
        return self.coverage.group_list if self.coverage is not None else []

    def note_offer(self, uid: Any, kind: str) -> None:
        self.ledger.note_offer(uid, kind)

    def _compare(self, result: CycleResult) -> None:
        snap = result.snapshot
        expected = result.expected_outputs
        # Initial reset warmup: skip comparison until the async reset has
        # settled the reset-affected and unreset performance registers.
        if self.model.edges < 6:
            return
        for name, exp in expected.items():
            act = snap.get(name)
            if act != exp:
                ws = result.work_state
                detail = (
                    f" sel_valid={ws.selected_req_valid} resv={ws.resvset_block}"
                    f" sel_addr={ws.selected_bits.addr:#x} sel_src={ws.selected_source}"
                    f" probe_states={[e.state for e in ws.probes]}"
                    f" probe_replay={[e.replaying for e in ws.probes]}"
                    f" probe_lrsc={[e.lrsc_reg for e in ws.probes]}"
                    f" last_grant={ws.last_grant} chosen={result.events.chosen}"
                )
                raise CheckerMismatch(
                    f"tick {snap.tick}: {name} expected {exp:#x} actual {act:#x}{detail}"
                )
        if snap.pipe_valid == 1:
            actual = snap.pipe_bits()
            expected_bits = result.expected_pipe_bits
            for field in PIPE_FIELDS:
                exp = getattr(expected_bits, field)
                act = getattr(actual, field)
                if act != exp:
                    raise CheckerMismatch(
                        f"tick {snap.tick}: io_pipe_req_bits_{field} "
                        f"expected {exp:#x} actual {act:#x} (valid=1)"
                    )

    def _legal_checks(self, result: CycleResult) -> None:
        snap = result.snapshot
        pre = result.work_state
        if snap.mem_probe_valid and snap.mem_probe_ready and not snap.reset:
            param = snap.get("io_mem_probe_bits_param")
            if param not in (0, 1, 2):
                raise IllegalStimulusError(
                    f"tick {snap.tick}: probe param {param} outside legal 0..2"
                )
            addr = snap.get("io_mem_probe_bits_address")
            blk = block_of(addr)
            for entry in pre.probes:
                if entry.state != 0 and block_of(entry.req_addr) == blk:
                    raise IllegalStimulusError(
                        f"tick {snap.tick}: duplicate same-block probe offered "
                        f"while block {blk:#x} is inflight"
                    )

    def _apply_events(self, result: CycleResult) -> None:
        events = result.events
        for slot in events.cancelled_probe:
            self.ledger.cancel("probe", slot)
        for kind in events.cancelled_evict:
            self.ledger.cancel(kind)
        for slot, _req in events.accepted_probe:
            self.ledger.accept("probe", slot)
        if events.accepted_tag is not None:
            self.ledger.accept("tag")
        if events.accepted_data is not None:
            self.ledger.accept("data")
        for slot in events.probe_retried:
            self.ledger.retry("probe", slot)
        for slot in events.probe_completed:
            self.ledger.complete("probe", slot)
        for kind in events.evict_completed:
            self.ledger.complete(kind)

    def on_snapshot(self, snapshot: CycleSnapshot) -> None:
        if self._failed is not None:
            raise self._failed
        try:
            result = self.model.step(snapshot)
            self._compare(result)
            self._legal_checks(result)
            if self.coverage is not None:
                self.coverage.sample(result, self.ledger)
            self.model.commit(result)
            self._apply_events(result)
        except BaseException as error:
            self._failed = error
            raise
        finally:
            self.processed += 1
            self.last_tick = snapshot.tick

    def finalize(self) -> LedgerStatus:
        if self._failed is not None:
            raise self._failed
        status = self.ledger.status()
        if not status.settled:
            raise CheckerIncomplete(
                "unresolved ProbeQueue obligations at finish: "
                f"outstanding={status.outstanding} "
                f"pending_offer={status.pending_offer} "
                f"uids={status.outstanding_uids} pending={status.pending_uids}"
            )
        return status
