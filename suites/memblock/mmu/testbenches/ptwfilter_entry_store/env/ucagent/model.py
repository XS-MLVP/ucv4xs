"""Independent reference model for PTWFilterEntry_2.

Oracle basis:
  * PTWFilterEntry_2/component_spec.md (provided, SHA-256 unchanged) for the
    confirmed requirements R-ALLOC, R-CAP, R-ISSUE, R-RETURN (mode 0), R-STAGE
    (mode 2) and R-CLEAR.
  * Fixed structure from docs/spec/design/PTWFilterEntry_2.md: two lanes with
    four slots each (lane 0 -> slots 0..3, lane 1 -> slots 4..7), key
    (vpn[37:0], s2xlate[1:0]), all 8 slots searched for dedup, lowest free
    slot in the requesting lane allocated, lowest unsent slot issued.

The formulas for mode 1/mode 3 matching, level/n details beyond the confirmed
level=0 n=0 cases, same-cycle duplicate lane priority and same-cycle
flush/new-key priority are RTL characterisation only (R-MATCH-FORMULA,
R-DUP-SAME-CYCLE, deferred flush case).  They are implemented so the harness
can exercise them for characterisation, but they are NOT an independent oracle
for those deferred requirements.

This model never reads DUT internals or DUT outputs.
"""

from dataclasses import dataclass, field
from typing import Optional

from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent.transactions import CycleInputs, PTWResponse, TLBRequest


@dataclass
class ModelEntry:
    vpn: int
    s2xlate: int
    getGpa: int
    fromHwPrefetch: int
    sent: bool = False
    source_lane: int = 0

    @property
    def key(self):
        return (self.vpn, self.s2xlate)


@dataclass(frozen=True)
class ExpectedOutput:
    valid: int
    vpn: int
    s2xlate: int
    refill: int
    getGpa: int
    fromHwPrefetch: int
    compare_vpn: bool
    compare_attr: bool
    match_slots: tuple = ()


@dataclass(frozen=True)
class EdgeResult:
    accepted0: bool = False
    accepted1: bool = False
    slot0: Optional[int] = None
    slot1: Optional[int] = None
    duplicate0: bool = False
    duplicate1: bool = False
    overflow0: bool = False
    overflow1: bool = False
    resp_suppressed0: bool = False
    resp_suppressed1: bool = False
    same_cycle_dup_suppressed: bool = False
    flush: bool = False
    reset: bool = False
    handshake: bool = False
    issue_slot: Optional[int] = None
    issue_vpn: Optional[int] = None
    issue_s2xlate: Optional[int] = None
    match_slots: tuple = ()
    released_slots: tuple = ()
    released_entries: tuple = ()
    hit_count: int = 0
    valid_before_edge: bool = False
    waiting_ready0: bool = False
    old_occupancy: tuple = ()
    new_occupancy: tuple = ()


class PTWFilterModel:
    """Spec-level shadow state for PTWFilterEntry_2."""

    def __init__(self):
        self.slots = [None] * 8
        self.accepted_history = []
        self.released_history = []
        self.issued_history = []

    def clear(self):
        self.slots = [None] * 8

    def apply_async_reset(self, inputs: CycleInputs):
        if inputs.reset:
            self.clear()

    def occupancy(self):
        return tuple(
            None if entry is None else entry.key for entry in self.slots
        )

    def _lane_has_free(self, lane):
        start = 0 if lane == 0 else 4
        return any(self.slots[i] is None for i in range(start, start + 4))

    def _lowest_free(self, lane):
        start = 0 if lane == 0 else 4
        for slot in range(start, start + 4):
            if self.slots[slot] is None:
                return slot
        raise RuntimeError(f"lane {lane} is full")

    def _duplicate(self, req: TLBRequest):
        return any(entry is not None and entry.key == req.key for entry in self.slots)

    @staticmethod
    def _no_s2_tag_ok(vpn, resp: PTWResponse):
        tag = resp.s1_entry_tag
        t1 = ((tag >> 6) & 0x1FF) == ((vpn >> 9) & 0x1FF)
        t2 = ((tag >> 15) & 0x1FF) == ((vpn >> 18) & 0x1FF)
        t3 = ((tag >> 24) & 0x7FF) == ((vpn >> 27) & 0x7FF)
        level = resp.s1_entry_level
        if level == 0:
            if resp.s1_entry_n:
                low = ((tag >> 1) & 0x1F) == ((vpn >> 4) & 0x1F)
            else:
                low = (tag & 0x3F) == ((vpn >> 3) & 0x3F)
            return t1 and t2 and t3 and low
        if level == 1:
            return t1 and t2 and t3
        if level == 2:
            return t2 and t3
        return t3

    @staticmethod
    def _only_s2_tag_ok(vpn, resp: PTWResponse):
        tag = resp.s2_entry_tag
        t1 = ((tag >> 9) & 0x1FF) == ((vpn >> 9) & 0x1FF)
        t2 = ((tag >> 18) & 0x1FF) == ((vpn >> 18) & 0x1FF)
        t3 = ((tag >> 27) & 0x7FF) == ((vpn >> 27) & 0x7FF)
        level = resp.s2_entry_level
        if level == 0:
            if resp.s2_entry_n:
                low = ((tag >> 4) & 0x1F) == ((vpn >> 4) & 0x1F)
            else:
                low = (tag & 0x1FF) == (vpn & 0x1FF)
            return t1 and t2 and t3 and low
        if level == 1:
            return t1 and t2 and t3
        if level == 2:
            return t2 and t3
        return t3

    @staticmethod
    def _mixed_tag_ok(vpn, resp: PTWResponse):
        tag = resp.s1_entry_tag
        t1 = ((tag >> 6) & 0x1FF) == ((vpn >> 9) & 0x1FF)
        t2 = ((tag >> 15) & 0x1FF) == ((vpn >> 18) & 0x1FF)
        t3 = ((tag >> 24) & 0x7FF) == ((vpn >> 27) & 0x7FF)
        if resp.s2xlate == 1 or resp.s1_entry_level < resp.s2_entry_level:
            level = resp.s1_entry_level
        else:
            level = resp.s2_entry_level
        if level == 0:
            if resp.s2xlate == 1:
                n_cond = resp.s1_entry_n
            else:
                n_cond = (
                    (resp.s1_entry_n and resp.s2_entry_level != 0)
                    or (resp.s2_entry_n and resp.s1_entry_level != 0)
                    or (resp.s1_entry_n and resp.s2_entry_n)
                )
            if n_cond:
                low = ((tag >> 1) & 0x1F) == ((vpn >> 4) & 0x1F)
            else:
                low = (vpn & 0x1FF) == (((tag & 0x3F) << 3) | resp.s1_addr_low)
            return t1 and t2 and t3 and low
        if level == 1:
            return t1 and t2 and t3
        if level == 2:
            return t2 and t3
        return t3

    def _matches(self, vpn: int, s2xlate: int, resp: PTWResponse, csr):
        if s2xlate != resp.s2xlate:
            return False
        mode = resp.s2xlate
        if mode == 0:
            asid_ok = (
                resp.s1_entry_asid == csr["satp_asid"] or resp.s1_entry_perm_g == 1
            )
            if not asid_ok:
                return False
            if not self._no_s2_tag_ok(vpn, resp):
                return False
            valididx_ok = (
                resp.s1_entry_level != 0
                or resp.s1_entry_n == 1
                or ((resp.s1_valididx >> (vpn & 7)) & 1) == 1
            )
            return valididx_ok
        if mode == 2:
            if resp.s2_entry_vmid != csr["hgatp_vmid"]:
                return False
            return self._only_s2_tag_ok(vpn, resp)
        # Mode 1 / 3: R-MATCH-FORMULA inferred characterisation, not oracle.
        vmid_ok = resp.s1_entry_vmid == csr["hgatp_vmid"]
        asid_ok = resp.s1_entry_asid == csr["vsatp_asid"] or resp.s1_entry_perm_g == 1
        return vmid_ok and asid_ok and self._mixed_tag_ok(vpn, resp)

    def _match_slots(self, inputs: CycleInputs, csr):
        if inputs.resp is None:
            return []
        return [
            slot
            for slot, entry in enumerate(self.slots)
            if entry is not None
            and self._matches(entry.vpn, entry.s2xlate, inputs.resp, csr)
        ]

    def pre_outputs(self, inputs: CycleInputs, csr) -> ExpectedOutput:
        """Expected combinational outputs before the sampling rising edge."""
        candidate = None
        for slot, entry in enumerate(self.slots):
            if entry is not None and not entry.sent:
                candidate = (slot, entry)
                break
        if candidate is None:
            valid, vpn, s2xlate = 0, 0, 0
        else:
            valid = 1
            vpn, s2xlate = candidate[1].vpn, candidate[1].s2xlate

        match_slots = self._match_slots(inputs, csr)
        if match_slots:
            lowest = self.slots[match_slots[0]]
            refill = 1
            get_gpa = lowest.getGpa
            prefetch = lowest.fromHwPrefetch
        else:
            refill = 0
            get_gpa = 0
            prefetch = 0
        return ExpectedOutput(
            valid=valid,
            vpn=vpn,
            s2xlate=s2xlate,
            refill=refill,
            getGpa=get_gpa,
            fromHwPrefetch=prefetch,
            compare_vpn=(valid == 1),
            compare_attr=(refill == 1),
            match_slots=tuple(match_slots),
        )

    def edge_update(self, inputs: CycleInputs, csr) -> EdgeResult:
        """Apply one rising edge and return the independent event record."""
        old_valid = any(e is not None and not e.sent for e in self.slots)
        candidate_slot = next(
            (i for i, e in enumerate(self.slots) if e is not None and not e.sent),
            None,
        )
        old_occupancy = self.occupancy()

        if inputs.reset:
            self.clear()
            return EdgeResult(
                reset=True,
                old_occupancy=old_occupancy,
                new_occupancy=self.occupancy(),
            )

        handshake = candidate_slot is not None and inputs.ready == 1
        if handshake:
            entry = self.slots[candidate_slot]
            self.issued_history.append(
                (candidate_slot, entry.vpn, entry.s2xlate)
            )
        issue_vpn = None if candidate_slot is None else self.slots[candidate_slot].vpn
        issue_s2 = None if candidate_slot is None else self.slots[candidate_slot].s2xlate
        waiting_ready0 = old_valid and inputs.ready == 0

        match_slots = self._match_slots(inputs, csr)
        released_entries = tuple(self.slots[s] for s in match_slots)
        if inputs.flush:
            # RTL characterisation for the deferred same-cycle flush/new-key
            # case: flush masks all occupancy updates at this edge.
            self.clear()
            return EdgeResult(
                flush=True,
                match_slots=tuple(match_slots),
                released_slots=tuple(match_slots),
                released_entries=released_entries,
                hit_count=len(match_slots),
                valid_before_edge=old_valid,
                waiting_ready0=waiting_ready0,
                old_occupancy=old_occupancy,
                new_occupancy=self.occupancy(),
            )

        duplicate0 = inputs.req0 is not None and self._duplicate(inputs.req0)
        duplicate1 = inputs.req1 is not None and self._duplicate(inputs.req1)
        resp_suppressed0 = (
            inputs.req0 is not None
            and inputs.resp is not None
            and self._matches(inputs.req0.vpn, inputs.req0.s2xlate, inputs.resp, csr)
        )
        resp_suppressed1 = (
            inputs.req1 is not None
            and inputs.resp is not None
            and self._matches(inputs.req1.vpn, inputs.req1.s2xlate, inputs.resp, csr)
        )
        same_cycle_dup = (
            inputs.req0 is not None
            and inputs.req1 is not None
            and inputs.req1.key == inputs.req0.key
        )

        lane0_free = self._lane_has_free(0)
        lane1_free = self._lane_has_free(1)
        accepted0 = (
            inputs.req0 is not None
            and not duplicate0
            and not resp_suppressed0
            and lane0_free
        )
        accepted1 = (
            inputs.req1 is not None
            and not same_cycle_dup
            and not duplicate1
            and not resp_suppressed1
            and lane1_free
        )
        overflow0 = (
            inputs.req0 is not None
            and not duplicate0
            and not resp_suppressed0
            and not lane0_free
        )
        overflow1 = (
            inputs.req1 is not None
            and not same_cycle_dup
            and not duplicate1
            and not resp_suppressed1
            and not lane1_free
        )

        slot0 = self._lowest_free(0) if accepted0 else None
        slot1 = self._lowest_free(1) if accepted1 else None

        # Response release uses pre-edge matching; allocation uses pre-edge occupancy.
        for slot in match_slots:
            self.released_history.append((slot, self.slots[slot].key))
            self.slots[slot] = None

        if handshake:
            entry = self.slots[candidate_slot]
            if entry is not None:
                entry.sent = True

        if accepted0:
            req = inputs.req0
            self.slots[slot0] = ModelEntry(
                req.vpn, req.s2xlate, req.getGpa, req.fromHwPrefetch, False, 0
            )
            self.accepted_history.append((0, slot0, req))
        if accepted1:
            req = inputs.req1
            self.slots[slot1] = ModelEntry(
                req.vpn, req.s2xlate, req.getGpa, req.fromHwPrefetch, False, 1
            )
            self.accepted_history.append((1, slot1, req))

        return EdgeResult(
            accepted0=accepted0,
            accepted1=accepted1,
            slot0=slot0,
            slot1=slot1,
            duplicate0=duplicate0,
            duplicate1=duplicate1,
            overflow0=overflow0,
            overflow1=overflow1,
            resp_suppressed0=resp_suppressed0,
            resp_suppressed1=resp_suppressed1,
            same_cycle_dup_suppressed=same_cycle_dup and inputs.req1 is not None,
            handshake=handshake,
            issue_slot=candidate_slot if handshake else None,
            issue_vpn=issue_vpn if handshake else None,
            issue_s2xlate=issue_s2 if handshake else None,
            match_slots=tuple(match_slots),
            released_slots=tuple(match_slots),
            released_entries=released_entries,
            hit_count=len(match_slots),
            valid_before_edge=old_valid,
            waiting_ready0=waiting_ready0,
            old_occupancy=old_occupancy,
            new_occupancy=self.occupancy(),
        )
