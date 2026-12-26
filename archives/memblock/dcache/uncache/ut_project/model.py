"""Independent entry/transaction model for Uncache.

The model is driven only by accepted inputs and observed port snapshots.  It
never reads DUT internal arrays.  It predicts TL A fields, LSQ response fields,
idResp identity/merge obligations, error propagation and completion balance,
and emits coverage classifications for the single observation path.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

from transactions import (
    ForwardResp,
    LsqIdResp,
    LsqReq,
    LsqResp,
    ReriError,
    TlAReq,
    TlDResp,
    XRD,
    XWR,
    CycleSnapshot,
    is_legal_mask,
    mask_lowest_bit,
    mask_size_code,
    merge_data,
    same_block,
)

# Candidate TL-UL opcode encodings from the design specification/port
# observation: load uses Get(4), store uses Put(1).
TL_OPCODE_GET = 4
TL_OPCODE_STORE = 1

# Coverage enum values kept local to avoid importing the coverage facade into
# the model (the checker feeds coverage from these classifications).
ORIGIN_ALLOC = 0
ORIGIN_MERGE = 1
DECISION_MERGED = 0
DECISION_ALLOC_NEW = 1
DECISION_ALLOC_WAITSAME = 2
DECISION_REJECTED = 3
REL_NO_SAME_BLOCK = 0
REL_MERGEABLE = 1
REL_BUSY_INFLIGHT = 2
REL_BUSY_WAIT_RETURN = 3
REL_SAME_TICK = 4
REL_INCOMPATIBLE = 5
OPCODE_KIND_GET = 0
OPCODE_KIND_PUT = 1
SAME_BLOCK_NONE = 0
SAME_BLOCK_CLEARED = 1
MODE_SERIAL = 0
MODE_CONCURRENT = 1
ORDER_IN = 0
ORDER_OUT = 1
STATE_VALID = "valid"
STATE_INFLIGHT = "inflight"
STATE_WAIT_SAME = "wait_same"
STATE_WAIT_RETURN = "wait_return"


@dataclass(frozen=True)
class CheckItem:
    """One expected/actual pair compared by the checker scoreboard."""

    label: str
    expected: Any
    actual: Any


@dataclass
class StepReport:
    """All checks, events and coverage calls produced by one snapshot."""

    snapshot: CycleSnapshot
    checks: list[CheckItem] = field(default_factory=list)
    events: dict[str, list[Any]] = field(default_factory=dict)
    coverage: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def check(self, label: str, expected: Any, actual: Any) -> None:
        self.checks.append(CheckItem(label, expected, actual))

    def event(self, key: str, value: Any) -> None:
        self.events.setdefault(key, []).append(value)

    def cover(self, method: str, **kwargs: Any) -> None:
        self.coverage.append((method, kwargs))


@dataclass
class Entry:
    sid: int
    cmd: int
    addr: int
    vaddr: int
    data: int
    mask: int
    nc: int
    mm: int
    state: str = STATE_VALID
    no_pending: bool = True
    nderr: int = 0
    derr: int = 0
    request_ids: list[int] = field(default_factory=list)
    merged: bool = False
    issued: bool = False
    d_seen: bool = False
    resp_sent: bool = False


def aligned_address(addr: int, mask: int) -> int:
    """Return the 8-byte block address plus the lowest set mask bit offset."""

    lowbit = mask_lowest_bit(mask)
    offset = lowbit.bit_length() - 1 if lowbit else 0
    return (addr & ~0x7) | offset


def _merge_decision(
    entries: dict[int, Entry],
    req: LsqReq,
    *,
    d_source: int | None,
    tl_a_source: int | None,
) -> tuple[int, Entry | None, int, int]:
    same = sorted(
        (entry for entry in entries.values() if same_block(entry.addr, req.addr)),
        key=lambda entry: entry.sid,
    )
    if not same:
        if len(entries) >= 16:
            return DECISION_REJECTED, None, req.mask, REL_NO_SAME_BLOCK
        return DECISION_ALLOC_NEW, None, req.mask, REL_NO_SAME_BLOCK

    def compatible_with(old: Entry) -> tuple[bool, int]:
        union = old.mask | req.mask
        ok = (
            same_block(old.vaddr, req.vaddr)
            and old.cmd == req.cmd
            and old.nc == 1
            and req.nc == 1
            and old.mm == req.memBackTypeMM
            and is_legal_mask(union)
        )
        return ok, union

    rejected: list[tuple[Entry, int, int]] = []
    mergeable: list[tuple[Entry, int]] = []
    wait_same: list[tuple[Entry, int, int]] = []
    for old in same:
        ok, union = compatible_with(old)
        if old.sid == d_source:
            rejected.append((old, union, REL_SAME_TICK))
            continue
        if old.state == STATE_WAIT_RETURN:
            rejected.append((old, union, REL_BUSY_WAIT_RETURN))
            continue
        if not ok:
            rejected.append((old, union, REL_INCOMPATIBLE))
            continue
        if old.sid == tl_a_source:
            wait_same.append((old, union, REL_SAME_TICK))
            continue
        if old.state == STATE_INFLIGHT:
            wait_same.append((old, union, REL_BUSY_INFLIGHT))
            continue
        mergeable.append((old, union))
    if rejected:
        old, union, relation = rejected[0]
        return DECISION_REJECTED, old, union, relation
    if mergeable:
        old, union = mergeable[0]
        return DECISION_MERGED, old, union, REL_MERGEABLE
    if wait_same:
        old, union, relation = wait_same[0]
        if len(entries) >= 16:
            return DECISION_REJECTED, old, union, relation
        return DECISION_ALLOC_WAITSAME, old, union, relation
    return DECISION_REJECTED, same[0], same[0].mask | req.mask, REL_INCOMPATIBLE


class UncacheModel:
    """Independent Uncache entry and response-obligation model."""

    def __init__(self) -> None:
        self.entries: dict[int, Entry] = {}
        self.pending: deque[LsqReq] = deque()
        self.inflight_order: list[int] = []
        self.expected_wfi_safe = 0
        self.stalled_tl_a = False
        self.stalled_resp = False
        self.flush_seen = False
        self.started = False
        self.reset_active = False
        self.forward_s1_kill: dict[int, deque[int]] = {
            port: deque(maxlen=4) for port in range(3)
        }
        self.forward_history: dict[int, deque[dict[str, int]]] = {
            port: deque(maxlen=8) for port in range(3)
        }
        self.forward_s0_pending: dict[int, int] = {0: 0, 1: 0, 2: 0}
        self.pending_eval: deque[Any] = deque()
        self.accepted_count = 0
        self.idresp_count = 0
        self.alloc_count = 0
        self.merge_count = 0
        self.resp_count = 0
        self.tl_a_count = 0
        self.d_count = 0
        self.max_inflight = 0
        self.forward_resp_count = 0
        self.reni_event_count = 0

    # ------------------------------------------------------------------
    # reset / wfi helpers
    # ------------------------------------------------------------------
    def _clear_state(self) -> None:
        self.entries.clear()
        self.pending.clear()
        self.inflight_order.clear()
        self.expected_wfi_safe = 0
        self.stalled_tl_a = False
        self.stalled_resp = False
        self.flush_seen = False
        for history in self.forward_s1_kill.values():
            history.clear()
        for history in self.forward_history.values():
            history.clear()
        self.pending_eval.clear()
        for port in self.forward_s0_pending:
            self.forward_s0_pending[port] = 0

    def _pending_state(self) -> int:
        for entry in self.entries.values():
            if not entry.no_pending:
                return 1
        return 1 if self.pending else 0

    # ------------------------------------------------------------------
    # main snapshot processing
    # ------------------------------------------------------------------
    def step(self, snapshot: CycleSnapshot) -> StepReport:
        report = StepReport(snapshot=snapshot)
        if snapshot.reset:
            self._clear_state()
            self.reset_active = True
            self.started = False
            report.check("wfi_safe_during_reset", 0, snapshot.wfi_safe)
            return report
        if not self.started:
            if self.reset_active:
                self.started = True
                self.reset_active = False
            else:
                # Ignore uninitialized power-on observations until the first
                # reset has been applied; non-reset payload registers may be
                # arbitrary before that (Q-RESET/OBS-RESET-PAYLOAD).
                return report

        occupancy_before = len(self.entries)
        head_before = self.pending[0] if self.pending else None
        report.check("wfi_safe_registered", self.expected_wfi_safe, snapshot.wfi_safe)

        # Keep a short history of the forward pipeline for coverage attribution.
        for port in range(3):
            sample = snapshot.forward[port]
            self.forward_s1_kill[port].append(sample.s1_kill)
            self.forward_history[port].append(
                {
                    "s0_valid": sample.s0_valid,
                    "s0_vaddr": sample.s0_vaddr,
                    "s1_paddr": sample.s1_paddr,
                    "s1_kill": sample.s1_kill,
                }
            )

        # 1) idResp (e0_fire registered from the previous edge) creates or
        #    merges the entry before combinational TL A/resp of the same cycle.
        if snapshot.idresp_valid:
            self._process_idresp(snapshot, report)
        # io_flush_empty is combinational over current valid entries and skid
        # occupancy; at this point idResp allocation of the current cycle has
        # been applied while response deletion has not.
        report.check(
            "flush_empty_value",
            1 if (not self.entries and not self.pending) else 0,
            snapshot.flush_empty,
        )
        if snapshot.flush_valid:
            report.check("flush_req_gate", 0, snapshot.lsq_req_ready)

        d_source = snapshot.tl_d_source if snapshot.tl_d_valid else None
        tl_a_source = snapshot.tl_a_source if snapshot.tl_a_fire else None
        new_eval = None

        def _eval_and_cover(req):
            decision, target, union, relation = _merge_decision(
                self.entries, req, d_source=d_source, tl_a_source=tl_a_source
            )
            report.cover(
                "sample_buffer_merge",
                decision=decision,
                cmd=req.cmd,
                union_mask=union,
                relation=relation,
            )
            return (
                decision,
                target.sid if target is not None else None,
                union,
                relation,
            )

        # Evaluate the request offered to e0 at this edge using the pre-edge
        # independent entry state and same-cycle A/D sources.  The skid is
        # transparent when empty, so a newly handshaken request is evaluated in
        # its acceptance cycle; a held request (rejected earlier) is evaluated
        # every cycle until it enters e0.
        if (
            head_before is not None
            and self.pending
            and self.pending[0] is head_before
        ):
            result = _eval_and_cover(head_before)
            if self.pending_eval:
                self.pending_eval[0] = result
        elif snapshot.lsq_req_fire:
            try:
                new_req = snapshot.lsq_req_transaction()
            except (TypeError, ValueError):
                new_req = None
            if new_req is not None:
                new_eval = _eval_and_cover(new_req)

        # 2) TL A issue handshake.
        if snapshot.tl_a_valid:
            if snapshot.tl_a_ready:
                self._process_tl_a_fire(snapshot, report)
            else:
                self.stalled_tl_a = True
        else:
            self.stalled_tl_a = False

        # 3) TL D response (d_ready is fixed to 1).
        if snapshot.tl_d_valid:
            self._process_tl_d(snapshot, report)
        else:
            report.check("reri_without_d_valid", 0, snapshot.reri_valid)

        # 4) LSQ response channel (valid may be held under backpressure).
        if snapshot.resp_valid:
            if snapshot.resp_ready:
                self._process_resp_fire(snapshot, report)
            else:
                self.stalled_resp = True
                self._check_resp_fields(snapshot, report)
                self._sample_resp_coverage(snapshot, report, consumed=False)
        else:
            self.stalled_resp = False

        # 5) LSQ request input (skid acceptance); pending request is added after
        #    the idResp of this snapshot has consumed an earlier request.
        if snapshot.lsq_req_valid:
            self._process_lsq_req(
                snapshot, report, occupancy_before, eval_result=new_eval
            )
        if snapshot.lsq_req_fire:
            report.event("lsq_req", snapshot.lsq_req_transaction())

        # 6) Forward s2 responses and flush/wfi coverage observations.
        for port in range(3):
            sample = snapshot.forward[port]
            if sample.s0_valid:
                self.forward_s0_pending[port] += 1
            if sample.s2_valid and self.forward_s0_pending[port] > 0:
                self.forward_s0_pending[port] -= 1
                resp = ForwardResp(
                    port=port,
                    forward_mask=sample.forward_mask,
                    forward_data=sample.forward_data,
                    match_invalid=sample.match_invalid,
                )
                report.event("forward", resp)
                self.forward_resp_count += 1
                hist = self.forward_history[port]
                s0_info = hist[-3] if len(hist) >= 3 else None
                s1_info = hist[-2] if len(hist) >= 2 else None
                req_vaddr = (
                    s0_info["s0_vaddr"] if s0_info is not None else sample.s0_vaddr
                )
                req_paddr = (
                    s1_info["s1_paddr"] if s1_info is not None else sample.s1_paddr
                )
                s1_kill = s1_info["s1_kill"] if s1_info is not None else 0
                old_inflight = False
                old_wait_return = False
                new_wait_same = False
                for entry in self.entries.values():
                    if entry.cmd != XWR:
                        continue
                    if not same_block(entry.vaddr, req_vaddr):
                        continue
                    if not same_block(entry.addr, req_paddr):
                        continue
                    if entry.state == STATE_INFLIGHT:
                        old_inflight = True
                    elif entry.state == STATE_WAIT_RETURN:
                        old_wait_return = True
                    elif entry.state == STATE_WAIT_SAME:
                        new_wait_same = True
                if new_wait_same:
                    # waitSame new entries are allocated only alongside a
                    # same-block inflight old entry; both match this request.
                    match_kind = 4  # HIT_MIXED
                elif old_inflight:
                    match_kind = 1  # HIT_INFLIGHT
                elif old_wait_return:
                    match_kind = 2  # HIT_WAIT_RETURN
                else:
                    match_kind = 0  # MISS
                if sample.forward_mask == 0:
                    span = 0  # NONE
                elif sample.forward_mask & 0xFF00:
                    span = 2  # CROSSES_BOUNDARY (high half of 16B window)
                else:
                    span = 1  # WITHIN_8B_BLOCK (low half)
                tag_result = 0 if same_block(req_vaddr, req_paddr) else 1
                report.cover(
                    "sample_forward",
                    port=port,
                    match_kind=match_kind,
                    mask_span=span,
                    tag_result=tag_result,
                    s1kill=1 if s1_kill else 0,
                    match_invalid=sample.match_invalid,
                )
                if not s1_kill and tag_result == 1:
                    store_vaddr_match = any(
                        entry.cmd == XWR
                        and same_block(entry.vaddr, req_vaddr)
                        for entry in self.entries.values()
                    )
                    if not self.entries and not self.pending:
                        report.cover(
                            "sample_flush_trigger",
                            trigger=1,
                            outcome=1,
                            content=2,
                        )
                    elif store_vaddr_match:
                        content = 1 if self.pending else 0
                        report.cover(
                            "sample_flush_trigger",
                            trigger=1,
                            outcome=0,
                            content=content,
                        )

        if snapshot.flush_valid:
            self.flush_seen = True
            phase = 1 if snapshot.flush_empty else 0
            gate = 1 if (snapshot.lsq_req_valid and not snapshot.lsq_req_ready) else 0
            report.cover(
                "sample_flush_lifecycle",
                phase=phase,
                req_gate=gate,
                flush_empty=snapshot.flush_empty,
            )
            if not snapshot.flush_empty:
                content = 1 if self.pending else 0
                report.cover(
                    "sample_flush_trigger",
                    trigger=0,
                    outcome=0,
                    content=content,
                )
        elif self.flush_seen and snapshot.lsq_req_fire:
            report.cover(
                "sample_flush_lifecycle",
                phase=2,
                req_gate=0,
                flush_empty=snapshot.flush_empty,
            )

        report.cover(
            "sample_wfi",
            wfi_req=snapshot.wfi_req,
            wfi_safe=snapshot.wfi_safe,
            pending=self._pending_state(),
        )

        # wfiSafe is registered from the current cycle's noPending state and
        # wfiReq, so compute it after all channel state updates.
        self.expected_wfi_safe = (
            1
            if snapshot.wfi_req
            and all(entry.no_pending for entry in self.entries.values())
            else 0
        )
        return report

    # ------------------------------------------------------------------
    # individual channels
    # ------------------------------------------------------------------
    def _process_lsq_req(
        self,
        snapshot: CycleSnapshot,
        report: StepReport,
        occupancy: int,
        *,
        eval_result: Any = None,
    ) -> None:
        cmd = snapshot.lsq_req_cmd
        accepted = snapshot.lsq_req_fire
        if cmd in (XRD, XWR):
            report.cover(
                "sample_buffer_accept",
                cmd=cmd,
                accepted=accepted,
                occupancy=occupancy,
            )
        if not accepted:
            return
        try:
            req = snapshot.lsq_req_transaction()
        except (TypeError, ValueError) as error:
            report.check("lsq_req_legal_domain", "legal", str(error))
            return
        self.pending.append(req)
        self.pending_eval.append(eval_result)
        self.accepted_count += 1

    def _process_idresp(self, snapshot: CycleSnapshot, report: StepReport) -> None:
        if not self.pending:
            report.check("unexpected_idresp", 0, 1)
            return
        req = self.pending.popleft()
        stored = self.pending_eval.popleft() if self.pending_eval else None
        self.idresp_count += 1
        report.event("idresp", snapshot.idresp_transaction())
        report.check("idresp_mid", req.id, snapshot.idresp_mid)
        report.check("idresp_is2lq", 1 if req.cmd != XWR else 0, snapshot.idresp_is2lq)
        if stored is not None:
            decision, target_sid, union, relation = stored
            target = (
                self.entries.get(target_sid) if target_sid is not None else None
            )
        else:
            d_source = snapshot.tl_d_source if snapshot.tl_d_valid else None
            tl_a_source = snapshot.tl_a_source if snapshot.tl_a_fire else None
            decision, target, union, relation = _merge_decision(
                self.entries, req, d_source=d_source, tl_a_source=tl_a_source
            )
        sid = snapshot.idresp_sid
        report.check("idresp_sid_range", True, 0 <= sid <= 15)
        origin = ORIGIN_ALLOC
        if decision == DECISION_REJECTED:
            report.check("idresp_for_rejected_request", False, True)
            return
        if decision == DECISION_MERGED:
            report.check("merge_sid_matches", target.sid if target else None, sid)
            if target is not None and target.sid == sid:
                target.data = merge_data(
                    target.data, target.mask, req.data, req.mask
                )
                target.mask = union
                target.addr = aligned_address(target.addr, union)
                target.vaddr = aligned_address(target.vaddr, union)
                target.request_ids.append(req.id)
                target.merged = True
                self.merge_count += 1
                origin = ORIGIN_MERGE
        else:
            report.check("alloc_sid_free", True, sid not in self.entries)
            if sid not in self.entries:
                state = (
                    STATE_WAIT_SAME
                    if decision == DECISION_ALLOC_WAITSAME
                    else STATE_VALID
                )
                self.entries[sid] = Entry(
                    sid=sid,
                    cmd=req.cmd,
                    addr=req.addr,
                    vaddr=req.vaddr,
                    data=req.data,
                    mask=req.mask,
                    nc=req.nc,
                    mm=req.memBackTypeMM,
                    state=state,
                    request_ids=[req.id],
                )
                self.alloc_count += 1
                origin = ORIGIN_ALLOC
        report.cover(
            "sample_buffer_idresp",
            origin=origin,
            cmd=req.cmd,
            sid=sid,
            mid=snapshot.idresp_mid,
            is2lq=snapshot.idresp_is2lq,
        )

    def _process_tl_a_fire(
        self, snapshot: CycleSnapshot, report: StepReport
    ) -> None:
        actual = snapshot.tl_a_transaction()
        source = actual.source
        entry = self.entries.get(source)
        if entry is None:
            report.check("tl_a_source_exists", True, False)
            return
        report.check("tl_a_entry_state", STATE_VALID, entry.state)
        expected_opcode = TL_OPCODE_GET if entry.cmd == XRD else TL_OPCODE_STORE
        report.check("tl_a_opcode", expected_opcode, actual.opcode)
        report.check("tl_a_size", mask_size_code(entry.mask), actual.size)
        report.check(
            "tl_a_address", aligned_address(entry.addr, entry.mask), actual.address
        )
        report.check("tl_a_mask", entry.mask, actual.mask)
        report.check("tl_a_nc", entry.nc, actual.nc)
        report.check("tl_a_mm", entry.mm, actual.mm)
        if entry.cmd == XWR:
            report.check("tl_a_store_data", entry.data, actual.data)
        if snapshot.enable_outstanding == 0:
            report.check("serial_inflight_before_issue", 0, len(self.inflight_order))
        entry.state = STATE_INFLIGHT
        entry.no_pending = False
        entry.issued = True
        self.inflight_order.append(source)
        self.tl_a_count += 1
        self.max_inflight = max(self.max_inflight, len(self.inflight_order))
        report.event("tl_a", actual)
        for other in self.entries.values():
            if other.sid == source:
                continue
            if same_block(other.addr, entry.addr) and other.state in (
                STATE_VALID,
                STATE_WAIT_SAME,
            ):
                other.state = STATE_WAIT_SAME
        report.cover(
            "sample_tl_issue",
            cmd=entry.cmd,
            opcode_kind=OPCODE_KIND_GET
            if actual.opcode == TL_OPCODE_GET
            else OPCODE_KIND_PUT,
            size_code=actual.size,
            nc=actual.nc,
            mm=actual.mm,
            stalled_before_issue=self.stalled_tl_a,
            source=actual.source,
        )
        self.stalled_tl_a = False

    def _process_tl_d(self, snapshot: CycleSnapshot, report: StepReport) -> None:
        actual = snapshot.tl_d_transaction()
        source = actual.source
        entry = self.entries.get(source)
        inflight_before = len(self.inflight_order)
        ordering = (
            ORDER_IN
            if self.inflight_order and source == self.inflight_order[0]
            else ORDER_OUT
        )
        if entry is None:
            report.check("tl_d_source_exists", True, False)
            report.check("reri_without_known_store", 0, snapshot.reri_valid)
            return
        report.check("tl_d_entry_state", STATE_INFLIGHT, entry.state)
        expected_reri_valid = 0
        if entry.cmd == XWR and (actual.denied or actual.corrupt):
            expected_reri_valid = 1
            report.check("reri_valid", 1, snapshot.reri_valid)
            report.check(
                "reri_error_paddr", entry.addr & ~0x3F, snapshot.reri_error_paddr
            )
            report.check("reri_severity", 3, snapshot.reri_severity)
            report.check(
                "reri_error_source",
                0 if actual.denied else 1,
                snapshot.reri_error_source,
            )
            self.reni_event_count += 1
        else:
            report.check("reri_valid", 0, snapshot.reri_valid)

        same_waiters = 0
        for other in self.entries.values():
            if other.sid == source:
                continue
            if same_block(other.addr, entry.addr) and other.state == STATE_WAIT_SAME:
                same_waiters = SAME_BLOCK_CLEARED
        if entry.cmd == XRD:
            entry.data = actual.data
        if actual.denied:
            entry.nderr = 1
            entry.derr = 0
        elif actual.corrupt:
            entry.derr = 1
            entry.nderr = 0
        entry.state = STATE_WAIT_RETURN
        entry.no_pending = True
        entry.d_seen = True
        if source in self.inflight_order:
            self.inflight_order.remove(source)
        for other in self.entries.values():
            if other.sid == source:
                continue
            if same_block(other.addr, entry.addr) and other.state == STATE_WAIT_SAME:
                other.state = STATE_VALID
        self.d_count += 1
        report.event("tl_d", actual)
        report.cover(
            "sample_tl_resp",
            cmd=entry.cmd,
            denied=actual.denied,
            corrupt=actual.corrupt,
            same_block_waiters=same_waiters,
        )
        if inflight_before >= 1:
            report.cover(
                "sample_outstanding",
                mode=MODE_CONCURRENT
                if snapshot.enable_outstanding
                else MODE_SERIAL,
                inflight_count=inflight_before,
                d_ordering=ordering,
            )
        report.cover(
            "sample_reri",
            cmd=entry.cmd,
            denied=actual.denied,
            corrupt=actual.corrupt,
            reri_valid=snapshot.reri_valid,
            error_source_bit=snapshot.reri_error_source,
            error_paddr=snapshot.reri_error_paddr,
        )

    def _check_resp_fields(
        self, snapshot: CycleSnapshot, report: StepReport
    ) -> Entry | None:
        entry = self.entries.get(snapshot.resp_id)
        if entry is None:
            report.check("resp_entry_exists", True, False)
            return None
        report.check("resp_entry_state", STATE_WAIT_RETURN, entry.state)
        report.check("resp_data", entry.data, snapshot.resp_data)
        report.check("resp_is2lq", 1 if entry.cmd == XRD else 0, snapshot.resp_is2lq)
        report.check("resp_error", entry.derr, snapshot.resp_error)
        report.check("resp_nderr", entry.nderr, snapshot.resp_nderr)
        return entry

    def _sample_resp_coverage(
        self, snapshot: CycleSnapshot, report: StepReport, *, consumed: bool
    ) -> None:
        entry = self.entries.get(snapshot.resp_id)
        if entry is None:
            return
        waitreturn = sum(
            1 for item in self.entries.values() if item.state == STATE_WAIT_RETURN
        )
        report.cover(
            "sample_lsq_resp",
            cmd=entry.cmd,
            error=snapshot.resp_error,
            nderr=snapshot.resp_nderr,
            consumed=consumed,
            waitreturn_count=waitreturn,
        )

    def _process_resp_fire(
        self, snapshot: CycleSnapshot, report: StepReport
    ) -> None:
        entry = self._check_resp_fields(snapshot, report)
        if entry is None:
            return
        self._sample_resp_coverage(snapshot, report, consumed=True)
        report.event("resp", snapshot.resp_transaction())
        if entry.state == STATE_WAIT_RETURN:
            self.resp_count += 1
            entry.resp_sent = True
            del self.entries[snapshot.resp_id]

    # ------------------------------------------------------------------
    # completion / balance obligations
    # ------------------------------------------------------------------
    def finish_checks(self) -> list[CheckItem]:
        checks = [
            CheckItem("pending_idresp_empty", 0, len(self.pending)),
            CheckItem("entries_empty", 0, len(self.entries)),
            CheckItem("inflight_empty", 0, len(self.inflight_order)),
            CheckItem(
                "accepted_equals_idresp", self.accepted_count, self.idresp_count
            ),
            CheckItem(
                "idresp_equals_alloc_plus_merge",
                self.idresp_count,
                self.alloc_count + self.merge_count,
            ),
            CheckItem("entries_equals_resp", self.alloc_count, self.resp_count),
        ]
        return checks
