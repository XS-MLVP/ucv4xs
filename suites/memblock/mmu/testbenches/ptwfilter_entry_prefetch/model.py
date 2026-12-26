"""Independent behavioral model for PTWFilterEntry_3.

Basis and scope
---------------
Confirmed rules come from ``PTWFilterEntry_3/component_spec.md`` lines 12, 14
and 24-29 (CK-ALLOC, CK-CAP, CK-ISSUE, CK-RETURN, CK-CLEAR):

* three input lanes own slot groups 0-4 (lane 0), 5-9 (lane 1) and 10-15
  (lane 2) with capacities 5, 5 and 6;
* dedup identity is ``(vpn[37:0], s2xlate[1:0])`` across all 16 slots and
  first-request ``getGpa``/``fromHwPrefetch`` attributes are retained;
* the lowest free slot in the lane's own group is allocated and a full group
  suppresses new keys without borrowing another group;
* only the lowest unsent slot candidate can transact and only when
  ``valid && ready`` at the rising edge;
* mode 0 responses match by ASID (or global), tag/level and valididx subpage;
  matching entries (including unsent ones) are released;
* flush clears every occupied slot at the sampling edge;
* reset is asynchronous and clears valid state.

Mode 1/2/3 and level-1/2/3 response matching follow
``docs/spec/design/PTWFilterEntry_3.md#REQ-RESP-MODES`` which is marked
``inferred`` (the parent design documents are not provided).  They are
implemented for diagnostic continuity but must not be reported as confirmed
oracle until those documents are supplied.

The model never reads DUT outputs.  It is evaluated from the pre-edge stimulus
and pre-edge occupancy, then committed once per rising edge.
"""

from dataclasses import dataclass

from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent.transactions import CycleInputs, Response, TlbRequest


SLOT_COUNT = 16
LANE_GROUPS = {
    0: (0, 1, 2, 3, 4),
    1: (5, 6, 7, 8, 9),
    2: (10, 11, 12, 13, 14, 15),
}


def _bits(value, hi, lo):
    return (value >> lo) & ((1 << (hi - lo + 1)) - 1)


@dataclass(frozen=True)
class Allocation:
    slot: int
    lane: int
    request: TlbRequest


@dataclass(frozen=True)
class ExpectedCycle:
    """Expected pre-edge outputs and edge decisions for one cycle."""

    ptw_req_valid: int
    ptw_req_vpn: int | None
    ptw_req_s2xlate: int | None
    refill: int
    getGpa: int | None
    fromHwPrefetch: int | None
    issue_slot: int | None
    issue_vpn: int | None
    issue_s2xlate: int | None
    matched_slots: tuple
    allocations: tuple


class PTWFilterEntry3Model:
    """Executable specification for the confirmed PTWFilterEntry_3 contract."""

    def __init__(self):
        self.valid = [False] * SLOT_COUNT
        self.sent = [False] * SLOT_COUNT
        self.vpn = [0] * SLOT_COUNT
        self.s2xlate = [0] * SLOT_COUNT
        self.getGpa = [0] * SLOT_COUNT
        self.fromHwPrefetch = [0] * SLOT_COUNT

    def reset(self):
        for i in range(SLOT_COUNT):
            self.valid[i] = False
            self.sent[i] = False

    def candidate_slot(self):
        """Lowest valid unsent slot; None when no candidate exists."""
        for i in range(SLOT_COUNT):
            if self.valid[i] and not self.sent[i]:
                return i
        return None

    # ------------------------------------------------------------------
    # Response matching
    # ------------------------------------------------------------------
    def _match_mode0(self, vpn, resp, csr):
        if not (resp.s1_entry_asid == csr.satp_asid or resp.s1_entry_perm_g):
            return False
        tag = resp.s1_entry_tag
        level = resp.s1_entry_level
        if level == 0:
            if _bits(tag, 34, 6) != _bits(vpn, 37, 9):
                return False
            if resp.s1_entry_n:
                if _bits(tag, 5, 1) != _bits(vpn, 8, 4):
                    return False
            else:
                if _bits(tag, 5, 0) != _bits(vpn, 8, 3):
                    return False
                if not ((resp.s1_valididx >> (vpn & 0x7)) & 1):
                    return False
        elif level == 1:
            if _bits(tag, 34, 6) != _bits(vpn, 37, 9):
                return False
        elif level == 2:
            if _bits(tag, 34, 15) != _bits(vpn, 37, 18):
                return False
        else:
            if _bits(tag, 34, 24) != _bits(vpn, 37, 27):
                return False
        return True

    def _match_mode2(self, vpn, resp, csr):
        # Inferred from the design spec / RTL; no independent parent document.
        if resp.s2_entry_vmid != csr.hgatp_vmid:
            return False
        tag = resp.s2_entry_tag
        level = resp.s2_entry_level
        if level == 0:
            if _bits(tag, 37, 9) != _bits(vpn, 37, 9):
                return False
            if resp.s2_entry_n:
                return _bits(tag, 8, 4) == _bits(vpn, 8, 4)
            return _bits(tag, 8, 0) == _bits(vpn, 8, 0)
        if level == 1:
            return _bits(tag, 37, 9) == _bits(vpn, 37, 9)
        if level == 2:
            return _bits(tag, 37, 18) == _bits(vpn, 37, 18)
        return _bits(tag, 37, 27) == _bits(vpn, 37, 27)

    def _match_mode13(self, vpn, mode, resp, csr):
        # Inferred from the design spec / RTL; no independent parent document.
        if not (resp.s1_entry_vmid == csr.hgatp_vmid):
            return False
        if not (resp.s1_entry_asid == csr.vsatp_asid or resp.s1_entry_perm_g):
            return False
        level = resp.s1_entry_level if mode == 1 else min(
            resp.s1_entry_level, resp.s2_entry_level
        )
        tag = resp.s1_entry_tag
        if level == 0:
            if _bits(tag, 34, 6) != _bits(vpn, 37, 9):
                return False
            if mode == 1:
                subpage = bool(resp.s1_entry_n)
            else:
                subpage = bool(
                    (resp.s1_entry_n and resp.s2_entry_level != 0)
                    or (resp.s2_entry_n and resp.s1_entry_level != 0)
                    or (resp.s1_entry_n and resp.s2_entry_n)
                )
            if subpage:
                return _bits(tag, 5, 1) == _bits(vpn, 8, 4)
            return _bits(vpn, 8, 0) == ((_bits(tag, 5, 0) << 3) | resp.s1_addr_low)
        if level == 1:
            return _bits(tag, 34, 6) == _bits(vpn, 37, 9)
        if level == 2:
            return _bits(tag, 34, 15) == _bits(vpn, 37, 18)
        return _bits(tag, 34, 24) == _bits(vpn, 37, 27)

    def _entry_matches_response(self, vpn, mode, resp, csr):
        if mode != resp.s2xlate:
            return False
        if mode == 0:
            return self._match_mode0(vpn, resp, csr)
        if mode == 2:
            return self._match_mode2(vpn, resp, csr)
        if mode in (1, 3):
            return self._match_mode13(vpn, mode, resp, csr)
        return False

    def match_response(self, resp, csr):
        """Return ascending slot indices matching the response (pre-edge)."""
        matched = []
        if not resp.valid:
            return matched
        for i in range(SLOT_COUNT):
            if self.valid[i] and self._entry_matches_response(
                self.vpn[i], self.s2xlate[i], resp, csr
            ):
                matched.append(i)
        return matched

    def input_matches_response(self, req, resp, csr):
        """Whether an input request key would match the same-cycle response."""
        if not resp.valid or not req.valid:
            return False
        return self._entry_matches_response(req.vpn, req.s2xlate, resp, csr)

    # ------------------------------------------------------------------
    # Allocation planning and edge update
    # ------------------------------------------------------------------
    def plan_allocations(self, stim):
        """Plan lane allocations from pre-edge occupancy (no state mutation)."""
        occupied = {
            (self.vpn[i], self.s2xlate[i])
            for i in range(SLOT_COUNT)
            if self.valid[i]
        }
        allocated_slots = set()
        allocations = []
        for lane, req in enumerate(stim.tlb_requests()):
            if not req.valid:
                continue
            key = (req.vpn, req.s2xlate)
            if key in occupied:
                # Dedup keeps the first request and its attributes.
                continue
            if stim.response.valid and self.input_matches_response(
                req, stim.response, stim.csr
            ):
                # REQ-ENQ-SUPPRESS (inferred): same-cycle matching response
                # suppresses the input request.
                continue
            group = LANE_GROUPS[lane]
            slot = None
            for candidate in group:
                if not self.valid[candidate] and candidate not in allocated_slots:
                    slot = candidate
                    break
            if slot is None:
                # Group full: suppress without borrowing another group.
                continue
            allocations.append(Allocation(slot=slot, lane=lane, request=req))
            allocated_slots.add(slot)
            occupied.add(key)
        return tuple(allocations)

    def predict(self, stim):
        """Compute expected pre-edge outputs and edge decisions."""
        if stim.reset:
            # Asynchronous reset has already cleared valid state before the
            # combinational outputs are observed.
            self.reset()
        cand = self.candidate_slot()
        valid = 1 if cand is not None else 0
        vpn = self.vpn[cand] if cand is not None else None
        mode = self.s2xlate[cand] if cand is not None else None
        matched = tuple(self.match_response(stim.response, stim.csr))
        refill = 1 if matched else 0
        if matched:
            first = matched[0]
            getGpa = self.getGpa[first]
            fromHwPrefetch = self.fromHwPrefetch[first]
        else:
            getGpa = None
            fromHwPrefetch = None
        issue_slot = cand if (cand is not None and stim.ready == 1) else None
        allocations = () if stim.reset else self.plan_allocations(stim)
        return ExpectedCycle(
            ptw_req_valid=valid,
            ptw_req_vpn=vpn,
            ptw_req_s2xlate=mode,
            refill=refill,
            getGpa=getGpa,
            fromHwPrefetch=fromHwPrefetch,
            issue_slot=issue_slot,
            issue_vpn=vpn if issue_slot is not None else None,
            issue_s2xlate=mode if issue_slot is not None else None,
            matched_slots=matched,
            allocations=allocations,
        )

    def commit(self, stim, expected):
        """Apply the rising-edge state update from pre-edge decisions."""
        if stim.reset:
            self.reset()
            return
        if expected.issue_slot is not None:
            self.sent[expected.issue_slot] = True
        for slot in expected.matched_slots:
            self.valid[slot] = False
        if stim.flush:
            for i in range(SLOT_COUNT):
                self.valid[i] = False
                self.sent[i] = False
            return
        for allocation in expected.allocations:
            slot = allocation.slot
            req = allocation.request
            self.valid[slot] = True
            self.sent[slot] = False
            self.vpn[slot] = req.vpn
            self.s2xlate[slot] = req.s2xlate
            self.getGpa[slot] = req.getGpa
            self.fromHwPrefetch[slot] = req.fromHwPrefetch
