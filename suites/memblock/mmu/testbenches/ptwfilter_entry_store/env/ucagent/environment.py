"""Cycle-accurate transaction environment for PTWFilterEntry_2.

Architecture:
  * ``PTWFilterInputDriver`` is the single owner of every input pin (except
    the clock).  It drives the complete cycle payload in the falling-edge
    drive window and waits for the sampling rising edge.
  * ``SamplingMonitor`` captures immutable pre-edge output snapshots at
    ``DriveStable``; the environment is the only consumer of that response
    stream.
  * ``PTWFilterModel`` computes independent expected outputs from the input
    history, and ``OutputComparator`` compares snapshots through Toffee
    ``Scoreboard``.  The same snapshot is passed to formal functional coverage
    sampling after comparison, so a coverage classifier can never suppress or
    alter the full-value comparison.
"""

from dataclasses import dataclass

from toffee import DriveStable, FallingEdge, RisingEdge, SamplingMonitor

from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent.bundles import bind_inputs, bind_outputs, make_input_value, set_valididx
from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent.checker import OutputComparator
from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent.model import EdgeResult, ExpectedOutput, PTWFilterModel
from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent.transactions import (
    CycleInputs,
    OutputSnapshot,
    PTWResponse,
    RequestOutcome,
    ResponseOutcome,
    TLBRequest,
)


def _input_payload(resolved: CycleInputs):
    payload = make_input_value(
        reset=resolved.reset,
        csr_satp_asid=resolved.satp_asid,
        csr_vsatp_asid=resolved.vsatp_asid,
        csr_hgatp_vmid=resolved.hgatp_vmid,
        ptw_req_0_ready=resolved.ready,
        flush=resolved.flush,
    )
    if resolved.req0 is not None:
        req = resolved.req0
        payload.update(
            req0_valid=1,
            req0_vpn=req.vpn,
            req0_s2xlate=req.s2xlate,
            req0_getGpa=req.getGpa,
            req0_fromHwPrefetch=req.fromHwPrefetch,
        )
    if resolved.req1 is not None:
        req = resolved.req1
        payload.update(
            req1_valid=1,
            req1_vpn=req.vpn,
            req1_s2xlate=req.s2xlate,
            req1_getGpa=req.getGpa,
            req1_fromHwPrefetch=req.fromHwPrefetch,
        )
    if resolved.resp is not None:
        resp = resolved.resp
        payload.update(
            resp_valid=1,
            resp_s2xlate=resp.s2xlate,
            resp_s1_entry_tag=resp.s1_entry_tag,
            resp_s1_entry_asid=resp.s1_entry_asid,
            resp_s1_entry_vmid=resp.s1_entry_vmid,
            resp_s1_entry_n=resp.s1_entry_n,
            resp_s1_entry_perm_g=resp.s1_entry_perm_g,
            resp_s1_entry_level=resp.s1_entry_level,
            resp_s1_addr_low=resp.s1_addr_low,
            resp_s2_entry_tag=resp.s2_entry_tag,
            resp_s2_entry_vmid=resp.s2_entry_vmid,
            resp_s2_entry_n=resp.s2_entry_n,
            resp_s2_entry_level=resp.s2_entry_level,
        )
        set_valididx(payload, resp.s1_valididx)
    return payload


class PTWFilterInputDriver:
    """Single driver for the full input bundle of one sampling edge."""

    def __init__(self, clock, inputs):
        self.clock = clock
        self.inputs = inputs
        self._active = False

    async def __aenter__(self):
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc, tb):
        self._active = False
        return False

    async def drive_cycle(self, payload):
        """Drive the full payload in the drive window and settle comb logic."""
        if not self._active:
            raise RuntimeError("input driver is not active inside Execution")
        await FallingEdge(self.clock)
        self.inputs.drive(payload)
        return await DriveStable(self.clock)

    async def commit(self):
        """Advance to the sampling rising edge that commits this cycle."""
        return await RisingEdge(self.clock)


@dataclass(frozen=True)
class CycleObservation:
    index: int
    inputs: CycleInputs
    snapshot: OutputSnapshot
    expected: ExpectedOutput
    event: EdgeResult
    comparisons: tuple
    width_gaps: tuple


class PTWFilterEnv:
    """Public transaction environment for PTWFilterEntry_2.

    Tests call reset/cycle/finish and inspect immutable snapshots; they never
    touch physical pins or private DUT state.
    """

    def __init__(self, dut, *, coverage=None, check_fn=None):
        self.dut = dut
        self.clock = dut.clock
        self.inputs = bind_inputs(dut)
        self.outputs = bind_outputs(dut)
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.model = PTWFilterModel()
        self.comparator = OutputComparator(check_fn=check_fn)
        self.coverage = coverage
        self.csr = {"satp_asid": 0, "vsatp_asid": 0, "hgatp_vmid": 0}
        self.driver = PTWFilterInputDriver(self.clock, self.inputs)
        self._cycle_seq = 0
        self.monitor = SamplingMonitor(
            DriveStable(self.clock),
            capture=lambda event: (
                self._cycle_seq,
                OutputSnapshot.from_sample(self.outputs.sample()),
            ),
            capacity=256,
        )
        self.execution = None
        self.history = []
        self.observations = []
        self.offered_count = 0
        self.accepted_count = 0
        self.issued_count = 0
        self.released_count = 0
        self.cancelled_count = 0
        self._last_overflow_keys = set()
        self._released_slots_seen = set()
        self._last_wait_candidate = None
        self._last_alloc_slots = set()
        self._released_keys = set()
        self._released_multihit_keys = set()
        self._reissued_keys = set()
        self._clear_session = None
        self._flush_pending_post_clear = False
        self._after_reset = False

    def attach_execution(self, execution):
        self.execution = execution

    def set_csr(self, *, satp_asid=None, vsatp_asid=None, hgatp_vmid=None):
        for name, value in (
            ("satp_asid", satp_asid),
            ("vsatp_asid", vsatp_asid),
            ("hgatp_vmid", hgatp_vmid),
        ):
            if value is None:
                continue
            if type(value) is not int or not 0 <= value < (1 << 16):
                raise ValueError(f"invalid CSR {name}: {value!r}")
            self.csr[name] = value
        return dict(self.csr)

    def outstanding(self):
        return [entry for entry in self.model.slots if entry is not None]

    async def offer_request(
        self,
        request,
        *,
        lane=0,
        ready=0,
        resp=None,
        flush=0,
        reset=0,
        check=True,
    ):
        """Drive one upstream request and report offered vs accepted.

        The request is driven on the requested lane's real input pins through
        ``cycle``.  ``offered`` only records that ``req_valid=1`` was driven;
        ``accepted``/``slot`` come from the independent shadow model at the
        sampling edge, so a suppressed request is never reported as accepted.
        """
        if not isinstance(request, TLBRequest):
            raise TypeError(
                f"request must be TLBRequest, got {type(request).__name__}"
            )
        if lane not in (0, 1):
            raise ValueError(f"lane must be 0 or 1, got {lane!r}")
        if resp is not None and not isinstance(resp, PTWResponse):
            raise TypeError(
                f"resp must be PTWResponse or None, got {type(resp).__name__}"
            )
        inputs = CycleInputs(
            req0=request if lane == 0 else None,
            req1=request if lane == 1 else None,
            ready=ready,
            resp=resp,
            flush=flush,
            reset=reset,
        )
        obs = await self.cycle(inputs, check=check)
        event = obs.event
        if lane == 0:
            accepted, duplicate, overflow, slot = (
                event.accepted0,
                event.duplicate0,
                event.overflow0,
                event.slot0,
            )
        else:
            accepted, duplicate, overflow, slot = (
                event.accepted1,
                event.duplicate1,
                event.overflow1,
                event.slot1,
            )
        return RequestOutcome(
            lane=lane,
            request=request,
            offered=True,
            accepted=accepted,
            duplicate=duplicate,
            overflow=overflow,
            slot=slot,
            observation=obs,
        )

    async def send_response(
        self,
        response,
        *,
        ready=0,
        req0=None,
        req1=None,
        flush=0,
        reset=0,
        check=True,
    ):
        """Drive one parent response beat and report response vs completion.

        ``returned`` is the sampled pre-edge ``io_refill``; ``expected`` keeps
        the independent expectation at specification precision and ``widths``
        records this run's sampled output widths.  Releasing keys on the edge
        does not imply completion; call ``finish`` to verify obligations.
        """
        if not isinstance(response, PTWResponse):
            raise TypeError(
                f"response must be PTWResponse, got {type(response).__name__}"
            )
        for name, req in (("req0", req0), ("req1", req1)):
            if req is not None and not isinstance(req, TLBRequest):
                raise TypeError(
                    f"{name} must be TLBRequest or None, got {type(req).__name__}"
                )
        inputs = CycleInputs(
            req0=req0,
            req1=req1,
            ready=ready,
            resp=response,
            flush=flush,
            reset=reset,
        )
        obs = await self.cycle(inputs, check=check)
        event = obs.event
        released_keys = tuple(
            entry.key for entry in event.released_entries if entry is not None
        )
        return ResponseOutcome(
            response=response,
            returned=obs.snapshot.refill,
            released_keys=released_keys,
            released_slots=tuple(event.released_slots),
            widths=dict(obs.snapshot.widths),
            expected=obs.expected,
            observation=obs,
        )

    async def cycle(self, inputs=None, *, check=True):
        """Drive one complete cycle and return its immutable observation."""
        if inputs is None:
            inputs = CycleInputs()
        resolved = inputs.with_csr(self.csr)
        payload = _input_payload(resolved)

        pre_slots = tuple(self.model.slots)
        self.model.apply_async_reset(resolved)
        if resolved.reset:
            cleared = sum(1 for entry in pre_slots if entry is not None)
            self.cancelled_count += cleared
        expected = self.model.pre_outputs(resolved, self.csr)

        self._cycle_seq += 1
        seq = self._cycle_seq
        if resolved.req0 is not None:
            self.offered_count += 1
        if resolved.req1 is not None:
            self.offered_count += 1

        await self.driver.drive_cycle(payload)
        while True:
            transfer = await self.monitor.recv()
            sample_seq, snapshot = transfer.value
            if sample_seq == seq:
                break

        width_gaps = self.comparator.width_gaps(snapshot)
        comparisons = ()
        if check:
            comparisons = tuple(
                self.comparator.compare(expected, snapshot)
            )

        await self.driver.commit()
        event = self.model.edge_update(resolved, self.csr)
        if event.flush:
            self.cancelled_count += sum(
                1 for key in event.old_occupancy if key is not None
            )
        self.accepted_count += int(event.accepted0) + int(event.accepted1)
        self.issued_count += int(event.handshake)
        self.released_count += len(event.released_slots)

        observation = CycleObservation(
            index=seq,
            inputs=resolved,
            snapshot=snapshot,
            expected=expected,
            event=event,
            comparisons=comparisons,
            width_gaps=tuple(width_gaps),
        )
        self.history.append(observation)
        self.observations.append(observation)

        if check and self.coverage is not None:
            self._sample_coverage(resolved, expected, snapshot, event, pre_slots)
        self._update_tracking(resolved, event)
        return observation

    def _update_tracking(self, resolved, event):
        if event.overflow0 and resolved.req0 is not None:
            self._last_overflow_keys.add(resolved.req0.key)
        if event.overflow1 and resolved.req1 is not None:
            self._last_overflow_keys.add(resolved.req1.key)
        if event.accepted0 and resolved.req0 is not None:
            self._last_overflow_keys.discard(resolved.req0.key)
        if event.accepted1 and resolved.req1 is not None:
            self._last_overflow_keys.discard(resolved.req1.key)
        for slot in event.released_slots:
            self._released_slots_seen.add(slot)
        if event.reset or event.flush:
            self._released_slots_seen.clear()

    def _duplicate_lane(self, req: TLBRequest, pre_slots):
        for lane_start, lane in ((0, 0), (4, 1)):
            for slot in range(lane_start, lane_start + 4):
                entry = pre_slots[slot]
                if entry is not None and entry.key == req.key:
                    return lane
        return None

    def _sample_coverage(self, resolved, expected, snapshot, event, pre_slots):
        """Pass the compared snapshot and model event to formal coverage.

        Only events with a definite observed classification are sampled.
        The classifier never filters or alters the full-value comparison
        above and skips ambiguous events instead of fabricating a hit.
        """
        c = self.coverage
        if c is None:
            return
        if self._flush_pending_post_clear:
            self._flush_pending_post_clear = False
            if (
                not resolved.flush
                and not resolved.reset
                and expected.valid == 0
                and snapshot.valid == 0
            ):
                c.sample_clear(
                    kind="flush_pending_post_clear",
                    clear_source="flush",
                    entry_state="pending",
                )
        if self._after_reset:
            if not resolved.reset:
                self._after_reset = False
                if (
                    expected.valid == 0
                    and snapshot.valid == 0
                    and resolved.req0 is None
                    and resolved.req1 is None
                ):
                    c.sample_clear(
                        kind="reset_idle_no_req",
                        clear_source="reset",
                        entry_state="none",
                    )
        resp = resolved.resp
        released = bool(event.released_slots)
        hit_count = len(event.released_slots)
        if resp is not None:
            if released:
                for entry in event.released_entries:
                    if entry is not None:
                        self._released_keys.add(entry.key)
                if hit_count >= 2:
                    for entry in event.released_entries:
                        if entry is not None:
                            self._released_multihit_keys.add(entry.key)
                c.sample_alloc(
                    kind="resp",
                    resp_getGpa=snapshot.getGpa,
                    resp_prefetch=snapshot.fromHwPrefetch,
                )
            if resp.s2xlate == 0:
                if released:
                    sent_state = 1 if any(
                        entry is not None and entry.sent
                        for entry in event.released_entries
                    ) else 0
                    common = dict(
                        resp_mode=0,
                        released=True,
                        resp_getGpa=snapshot.getGpa,
                        resp_prefetch=snapshot.fromHwPrefetch,
                        item_sent=sent_state,
                    )
                    if resp.s1_entry_perm_g:
                        c.sample_return(kind="global_exempt", **common)
                    else:
                        c.sample_return(kind="asid_match", **common)
                    if sent_state == 0:
                        c.sample_return(kind="unsent_release", **common)
                    if any(
                        entry is not None
                        and self.model._no_s2_tag_ok(entry.vpn, resp)
                        for entry in event.released_entries
                    ):
                        c.sample_return(kind="tag_match", **common)
                    if any(
                        entry is not None
                        and (
                            resp.s1_entry_level != 0
                            or resp.s1_entry_n == 1
                            or ((resp.s1_valididx >> (entry.vpn & 7)) & 1) == 1
                        )
                        for entry in event.released_entries
                    ):
                        c.sample_return(kind="valididx_match", **common)
                    if any(
                        entry is not None and entry.key in self._reissued_keys
                        for entry in event.released_entries
                    ):
                        c.sample_return(kind="reissue_after_release", **common)
                        for entry in event.released_entries:
                            if entry is not None:
                                self._reissued_keys.discard(entry.key)
                else:
                    candidates = [
                        e for e in pre_slots
                        if e is not None and e.s2xlate == 0
                    ]
                    outcome = None
                    for entry in candidates:
                        if not (
                            resp.s1_entry_asid == self.csr["satp_asid"]
                            or resp.s1_entry_perm_g
                        ):
                            diff = (resp.s1_entry_asid ^ self.csr["satp_asid"]) & 0xFFFF
                            outcome = (
                                "asid_mismatch_high" if diff & 0x8000
                                else "asid_mismatch_low"
                            )
                            break
                        if not self.model._no_s2_tag_ok(entry.vpn, resp):
                            outcome = "tag_mismatch"
                            break
                        if not (
                            resp.s1_entry_level != 0
                            or resp.s1_entry_n == 1
                            or ((resp.s1_valididx >> (entry.vpn & 7)) & 1) == 1
                        ):
                            outcome = "valididx_neighbor_mismatch"
                            break
                    if outcome is not None:
                        c.sample_return(kind=outcome, resp_mode=0, released=False)
                    if any(
                        self.model._matches(k[0], k[1], resp, self.csr)
                        and all(e is None or e.key != k for e in pre_slots)
                        for k in self._released_keys
                    ):
                        c.sample_return(
                            kind="post_release_no_match",
                            resp_mode=0,
                            released=False,
                        )
            elif resp.s2xlate == 2:
                lowest_attr = snapshot.getGpa | (snapshot.fromHwPrefetch << 1)
                if released:
                    if hit_count >= 2:
                        c.sample_stage(
                            kind="multihit_lowest_attr",
                            resp_mode=2,
                            released=True,
                            hit_count=hit_count,
                            lowest_attr=lowest_attr,
                        )
                        c.sample_stage(
                            kind="multihit_release_all",
                            resp_mode=2,
                            released=True,
                            hit_count=hit_count,
                            lowest_attr=lowest_attr,
                        )
                    elif event.released_entries and event.released_entries[0] is not None:
                        entry = event.released_entries[0]
                        s1_would_match = (
                            (
                                resp.s1_entry_asid == self.csr["satp_asid"]
                                or resp.s1_entry_perm_g
                            )
                            and self.model._no_s2_tag_ok(entry.vpn, resp)
                            and (
                                resp.s1_entry_level != 0
                                or resp.s1_entry_n == 1
                                or ((resp.s1_valididx >> (entry.vpn & 7)) & 1) == 1
                            )
                        )
                        if not s1_would_match:
                            c.sample_stage(
                                kind="mode2_ignores_s1",
                                resp_mode=2,
                                released=True,
                                hit_count=hit_count,
                                lowest_attr=lowest_attr,
                            )
                        if self.model._only_s2_tag_ok(entry.vpn, resp):
                            c.sample_stage(
                                kind="s2_tag_match",
                                resp_mode=2,
                                released=True,
                                hit_count=hit_count,
                                lowest_attr=lowest_attr,
                            )
                        if resp.s2_entry_vmid == self.csr["hgatp_vmid"]:
                            c.sample_stage(
                                kind="vmid_match",
                                resp_mode=2,
                                released=True,
                                hit_count=hit_count,
                                lowest_attr=lowest_attr,
                            )
                else:
                    candidates = [
                        e for e in pre_slots
                        if e is not None and e.s2xlate == 2
                    ]
                    if candidates:
                        if resp.s2_entry_vmid != self.csr["hgatp_vmid"]:
                            outcome = "vmid_mismatch"
                        else:
                            outcome = "s2_tag_mismatch"
                        c.sample_stage(
                            kind=outcome,
                            resp_mode=2,
                            released=False,
                            hit_count=0,
                        )
                    if any(
                        self.model._matches(k[0], k[1], resp, self.csr)
                        and all(e is None or e.key != k for e in pre_slots)
                        for k in self._released_multihit_keys
                    ):
                        c.sample_stage(
                            kind="multihit_repeat_no_match",
                            resp_mode=2,
                            released=False,
                            hit_count=0,
                        )

        cand_slot = None
        if not resolved.reset:
            for slot_i, entry in enumerate(pre_slots):
                if entry is not None and not entry.sent:
                    cand_slot = slot_i
                    break
        if (
            self._last_wait_candidate is not None
            and expected.valid == 1
            and cand_slot is not None
            and cand_slot < self._last_wait_candidate
        ):
            c.sample_issue(kind="reselect_lower_slot")
        new_alloc_same_edge = False
        for req, accepted, slot, lane, dup, overflow in (
            (resolved.req0, event.accepted0, event.slot0, 0,
             event.duplicate0, event.overflow0),
            (resolved.req1, event.accepted1, event.slot1, 1,
             event.duplicate1, event.overflow1),
        ):
            if req is None:
                continue
            if accepted:
                if req.key in self._released_keys:
                    self._reissued_keys.add(req.key)
                if self._clear_session is not None:
                    source = self._clear_session["source"]
                    if req.key in self._clear_session["keys"]:
                        c.sample_clear(kind=f"{source}_reissue_accept")
                    else:
                        c.sample_clear(kind=f"{source}_new_key_accept")
                old_count = sum(
                    1
                    for i in range(lane * 4, lane * 4 + 4)
                    if pre_slots[i] is not None
                )
                same_vpn_diff_mode = any(
                    e is not None and e.vpn == req.vpn and e.s2xlate != req.s2xlate
                    for e in pre_slots
                )
                vpn_highbit = any(
                    e is not None
                    and e.s2xlate == req.s2xlate
                    and (e.vpn ^ req.vpn) == (1 << 37)
                    for e in pre_slots
                )
                if same_vpn_diff_mode:
                    alloc_kind = "same_page_diff_mode"
                elif vpn_highbit:
                    alloc_kind = "vpn_highbit"
                else:
                    alloc_kind = "first_accept"
                if old_count == 0:
                    cap_kind = "empty_accept"
                elif old_count == 3:
                    cap_kind = "last_slot_accept"
                else:
                    cap_kind = "fill_accept"
                if slot in self._released_slots_seen:
                    cap_kind = "lowest_free_reuse"
                if req.key in self._last_overflow_keys:
                    cap_kind = "next_cycle_retry_accept"
                other_full = not self.model._lane_has_free(1 - lane)
                if other_full:
                    cap_kind = "isolation_accept"
                c.sample_alloc(
                    kind=alloc_kind,
                    lane=lane,
                    s2xlate=req.s2xlate,
                    vpn_bit37=(req.vpn >> 37) & 1,
                    accepted=True,
                )
                c.sample_capacity(kind=cap_kind, lane=lane, accepted=True)
                if expected.valid == 0:
                    new_alloc_same_edge = True
            if dup:
                dup_lane = self._duplicate_lane(req, pre_slots)
                c.sample_alloc(
                    kind="same_lane_dup" if dup_lane == lane else "cross_lane_dup",
                    lane=lane,
                )
                if (
                    expected.valid == 0
                    and dup_lane is not None
                    and any(
                        e is not None and e.key == req.key and e.sent
                        for e in pre_slots
                    )
                ):
                    c.sample_issue(kind="dup_while_unreturned_no_valid")
            if overflow:
                c.sample_capacity(kind="overflow_suppress", lane=lane, accepted=False)
                if event.released_slots:
                    c.sample_capacity(
                        kind="same_cycle_retry_suppress", lane=lane, accepted=False
                    )
        if new_alloc_same_edge:
            c.sample_issue(kind="new_alloc_not_same_edge")
        if event.handshake:
            lane = 0 if (event.issue_slot or 0) < 4 else 1
            c.sample_issue(kind="handshake", lane=lane)
            if event.issue_slot in self._last_alloc_slots:
                c.sample_issue(kind="handshake_after_new_alloc", lane=lane)
        if expected.valid and resolved.ready == 0:
            c.sample_issue(kind="wait_ready0_valid1")
        if event.flush:
            cleared_keys = {e.key for e in pre_slots if e is not None}
            if cleared_keys or self._clear_session is None:
                self._clear_session = {
                    "source": "flush",
                    "keys": cleared_keys,
                }
            has_pending = any(
                e is not None and not e.sent for e in pre_slots
            )
            self._flush_pending_post_clear = has_pending
            if expected.valid:
                c.sample_clear(
                    kind="flush_pending_pre_visible",
                    clear_source="flush",
                    entry_state="pending",
                )
            for lane_start in (0, 4):
                present_pending = any(
                    pre_slots[i] is not None and not pre_slots[i].sent
                    for i in range(lane_start, lane_start + 4)
                )
                if present_pending:
                    c.sample_clear(
                        kind="flush_pending_cleared",
                        clear_source="flush",
                        entry_state="pending",
                    )
            for entry in pre_slots:
                if entry is not None and entry.sent:
                    c.sample_clear(
                        kind="flush_sent_cleared",
                        clear_source="flush",
                        entry_state="sent",
                    )
                    break
        if resolved.reset and event.reset:
            cleared_keys = {e.key for e in pre_slots if e is not None}
            if cleared_keys or self._clear_session is None:
                self._clear_session = {
                    "source": "reset",
                    "keys": cleared_keys,
                }
            self._after_reset = True
            if cleared_keys:
                sent_present = any(e is not None and e.sent for e in pre_slots)
                c.sample_clear(
                    kind=(
                        "reset_sent_cleared" if sent_present
                        else "reset_between_edges_clear"
                    ),
                    clear_source="reset",
                    entry_state="sent" if sent_present else "pending",
                )
        if resolved.reset:
            self._last_wait_candidate = None
        elif expected.valid and resolved.ready == 0:
            self._last_wait_candidate = cand_slot
        else:
            self._last_wait_candidate = None
        next_alloc_slots = set()
        if event.accepted0 and event.slot0 is not None:
            next_alloc_slots.add(event.slot0)
        if event.accepted1 and event.slot1 is not None:
            next_alloc_slots.add(event.slot1)
        self._last_alloc_slots = next_alloc_slots

    def compare(self, expected: ExpectedOutput, actual: OutputSnapshot, *, check_fn=None):
        return self.comparator.compare(expected, actual, check_fn=check_fn)

    def check_widths(self, snapshot=None, *, check_fn=None):
        if snapshot is None:
            if not self.observations:
                raise RuntimeError("no snapshot observed yet")
            snapshot = self.observations[-1].snapshot
        self.comparator.check_widths(snapshot, check_fn=check_fn)
        return snapshot.widths

    async def reset(self, *, hold_cycles=2):
        """Apply high-active async reset, release, and keep one empty cycle."""
        self.model.clear()
        self._last_wait_candidate = None
        self._last_alloc_slots = set()
        self._released_keys = set()
        self._released_multihit_keys = set()
        self._reissued_keys = set()
        self._clear_session = None
        self._flush_pending_post_clear = False
        self._after_reset = False
        for _ in range(hold_cycles):
            await self.cycle(CycleInputs(reset=1), check=False)
        await self.cycle(CycleInputs(reset=0), check=False)

    async def finish(self, *, expect_empty=True, observe_cycles=0, check=True):
        """Check remaining transaction obligations without clearing them."""
        for _ in range(observe_cycles):
            await self.cycle(CycleInputs(), check=check)
        outstanding = self.outstanding()
        if expect_empty and outstanding:
            keys = [entry.key for entry in outstanding]
            raise AssertionError(
                f"PTWFilterEntry_2 outstanding entries not settled: {keys}"
            )
        return {
            "outstanding": len(outstanding),
            "offered": self.offered_count,
            "accepted": self.accepted_count,
            "issued": self.issued_count,
            "released": self.released_count,
            "cancelled": self.cancelled_count,
        }
