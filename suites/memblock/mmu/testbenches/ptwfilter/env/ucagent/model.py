"""Independent reference model for PTWFilter from the confirmed specification."""

from __future__ import annotations

from dataclasses import dataclass

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.transactions import CycleInput, Payload


SLOT_COUNT = 8
VPN_MASK = (1 << 38) - 1


def _s1_full_address(payload: Payload) -> int:
    return ((payload["s1_entry_tag"] & ((1 << 35) - 1)) << 3) | payload["s1_addr_low"]


def comparison_parameters(payload: Payload, ctx) -> tuple[int, bool, int, int, int, int, bool]:
    """Return (mode, ident_ok, level, n, address, shift, needs_valididx)."""
    mode = payload["s2xlate"]
    g = bool(payload["s1_entry_perm_g"])
    s1_level = payload["s1_entry_level"]
    s2_level = payload["s2_entry_level"]
    s1_n = bool(payload["s1_entry_n"])
    s2_n = bool(payload["s2_entry_n"])
    s1_addr = _s1_full_address(payload)
    s2_addr = payload["s2_entry_tag"] & VPN_MASK

    if mode == 0:
        ident = (payload["s1_entry_asid"] == ctx.satp_asid) or g
        level = s1_level
        n = s1_n
        addr = s1_addr
    elif mode == 1:
        ident = (payload["s1_entry_vmid"] == ctx.hgatp_vmid) and (
            (payload["s1_entry_asid"] == ctx.vsatp_asid) or g
        )
        level = s1_level
        n = s1_n
        addr = s1_addr
    elif mode == 2:
        ident = payload["s2_entry_vmid"] == ctx.hgatp_vmid
        level = s2_level
        n = s2_n
        addr = s2_addr
    else:
        ident = (payload["s1_entry_vmid"] == ctx.hgatp_vmid) and (
            (payload["s1_entry_asid"] == ctx.vsatp_asid) or g
        )
        level = min(s1_level, s2_level)
        n = (s1_n and s2_level != 0) or (s2_n and s1_level != 0) or (s1_n and s2_n)
        addr = s1_addr

    if level == 3:
        shift = 27
    elif level == 2:
        shift = 18
    elif level == 1:
        shift = 9
    elif n:
        shift = 4
    else:
        shift = 3 if mode == 0 else 0
    needs_valididx = mode == 0 and level == 0 and not n
    return mode, ident, level, int(n), addr, shift, needs_valididx


@dataclass
class Slot:
    valid: int = 0
    sent: int = 0
    vpn: int = 0
    s2xlate: int = 0
    get_gpa: int = 0

    def clone(self) -> "Slot":
        return Slot(self.valid, self.sent, self.vpn, self.s2xlate, self.get_gpa)


@dataclass(frozen=True)
class WalkExpectation:
    valid: int
    vpn: int
    s2xlate: int
    candidate_index: int | None


@dataclass(frozen=True)
class FillExpectation:
    valid: int
    payload: Payload
    get_gpa: int
    from_hw_prefetch: int
    matched_indices: tuple[int, ...]


@dataclass(frozen=True)
class CycleExpectation:
    walk: WalkExpectation
    fill: FillExpectation
    allocation_outcome: str
    duplicate_sent: int | None
    enq_valid: int
    enq_index: int | None
    flush_active: int
    flush_source_mask: int
    in_flight: int
    compare_valid: int
    hit_count: int
    exception_present: int
    mode: int
    effective_level: int
    effective_n: int
    ident_match: int
    index_applicable: int
    index_selected_true: int
    low_bits_differ: int


class PTWFilterReferenceModel:
    def __init__(self) -> None:
        self.slots = [Slot() for _ in range(SLOT_COUNT)]
        self.resp_valid = 0
        self.resp_payload = Payload()
        self.resp_payload_known = False
        self.delay0 = 0
        self.delay1 = 0
        self.delay_src0 = 0
        self.delay_src1 = 0
        self.delay_known = False

    def any_in_flight(self) -> bool:
        return any(bool(slot.valid) for slot in self.slots)

    def apply_async_reset(self) -> None:
        for slot in self.slots:
            slot.valid = 0
            slot.sent = 0
        self.resp_valid = 0

    def mark_chain_drained(self) -> None:
        self.delay0 = 0
        self.delay1 = 0
        self.delay_src0 = 0
        self.delay_src1 = 0
        self.delay_known = True

    def _key_matches(self, vpn: int, s2xlate: int, ctx, payload: Payload) -> bool:
        mode, ident, _level, _n, addr, shift, needs_valididx = comparison_parameters(payload, ctx)
        if s2xlate != mode or not ident:
            return False
        if (addr >> shift) != (vpn >> shift):
            return False
        if needs_valididx and payload[f"s1_valididx_{vpn & 7}"] != 1:
            return False
        return True

    def _matched_indices(self, ctx) -> list[int]:
        if not self.resp_valid:
            return []
        return [
            index
            for index, slot in enumerate(self.slots)
            if slot.valid and self._key_matches(slot.vpn, slot.s2xlate, ctx, self.resp_payload)
        ]

    def evaluate_cycle(self, cycle_input: CycleInput) -> CycleExpectation:
        ctx = cycle_input.ctx
        matches = self._matched_indices(ctx)
        fill_valid = int(bool(matches))
        if fill_valid:
            get_gpa = self.slots[matches[0]].get_gpa
        elif self.resp_valid:
            get_gpa = self.slots[0].get_gpa
        else:
            get_gpa = 0

        candidates = [index for index, slot in enumerate(self.slots) if slot.valid and not slot.sent]
        if candidates:
            candidate_index = candidates[0]
            walk_valid = 1
            walk_vpn = self.slots[candidate_index].vpn
            walk_s2xlate = self.slots[candidate_index].s2xlate
        else:
            candidate_index = None
            walk_valid = 0
            walk_vpn = self.slots[0].vpn
            walk_s2xlate = self.slots[0].s2xlate

        ask = cycle_input.ask
        if ask is None:
            outcome = "none"
            duplicate_sent = None
            enq_valid = 0
            enq_index = None
        else:
            duplicate = [
                index
                for index, slot in enumerate(self.slots)
                if slot.valid and slot.vpn == ask.vpn and slot.s2xlate == ask.s2xlate
            ]
            covered = bool(
                self.resp_valid and self._key_matches(ask.vpn, ask.s2xlate, ctx, self.resp_payload)
            )
            full = all(slot.valid for slot in self.slots)
            if duplicate:
                outcome = "duplicate"
                duplicate_sent = self.slots[duplicate[0]].sent
                enq_valid = 0
                enq_index = None
            elif covered:
                outcome = "covered"
                duplicate_sent = None
                enq_valid = 0
                enq_index = None
            elif full:
                outcome = "full"
                duplicate_sent = None
                enq_valid = 0
                enq_index = None
            else:
                outcome = "empty"
                duplicate_sent = None
                enq_valid = 1
                enq_index = next(index for index, slot in enumerate(self.slots) if not slot.valid)

        payload = self.resp_payload
        mode, ident, level, n, addr, shift, needs_valididx = comparison_parameters(payload, ctx)
        index_applicable = int(mode == 0 and level == 0 and n == 0)
        index_selected_true = 0
        low_bits_differ = 0
        mode_slots = [slot for slot in self.slots if slot.valid and slot.s2xlate == mode]
        if mode_slots:
            representative = mode_slots[0]
            if index_applicable:
                index_selected_true = int(
                    payload[f"s1_valididx_{representative.vpn & 7}"] == 1
                )
            if shift > 0 and ((addr ^ representative.vpn) & ((1 << shift) - 1)) != 0:
                low_bits_differ = 1

        exception_present = int(
            bool(
                payload["s1_pf"]
                or payload["s1_af"]
                or payload["s2_gpf"]
                or payload["s2_gaf"]
                or not payload["s1_entry_v"]
            )
        )

        return CycleExpectation(
            walk=WalkExpectation(
                valid=walk_valid,
                vpn=walk_vpn,
                s2xlate=walk_s2xlate,
                candidate_index=candidate_index,
            ),
            fill=FillExpectation(
                valid=fill_valid,
                payload=payload,
                get_gpa=get_gpa,
                from_hw_prefetch=0,
                matched_indices=tuple(matches),
            ),
            allocation_outcome=outcome,
            duplicate_sent=duplicate_sent,
            enq_valid=enq_valid,
            enq_index=enq_index,
            flush_active=int(self.delay1),
            flush_source_mask=int(self.delay_src1) if self.delay1 else 0,
            in_flight=int(self.any_in_flight()),
            compare_valid=int(self.resp_valid),
            hit_count=len(matches),
            exception_present=exception_present,
            mode=int(mode),
            effective_level=int(level),
            effective_n=int(n),
            ident_match=int(ident),
            index_applicable=index_applicable,
            index_selected_true=index_selected_true,
            low_bits_differ=low_bits_differ,
        )

    def commit_cycle(self, cycle_input: CycleInput, expectation: CycleExpectation) -> None:
        ask = cycle_input.ask
        old_slots = [slot.clone() for slot in self.slots]
        matched = set(expectation.fill.matched_indices)
        new_slots: list[Slot] = []
        for index, old in enumerate(old_slots):
            allocate = bool(expectation.enq_valid and expectation.enq_index == index)
            if allocate and ask is not None:
                vpn = ask.vpn
                s2xlate = ask.s2xlate
                get_gpa = ask.get_gpa
            else:
                vpn = old.vpn
                s2xlate = old.s2xlate
                get_gpa = old.get_gpa

            if cycle_input.reset:
                new_slots.append(Slot(0, 0, vpn, s2xlate, get_gpa))
                continue

            release = bool(expectation.compare_valid and index in matched)
            valid = 0 if (expectation.flush_active or release) else int(bool(allocate or old.valid))
            handshake = bool(
                expectation.walk.valid
                and cycle_input.walk_ready
                and expectation.walk.candidate_index == index
            )
            sent = int(bool(handshake or ((not allocate) and old.sent)))
            new_slots.append(Slot(valid, sent, vpn, s2xlate, get_gpa))

        self.slots = new_slots
        if cycle_input.reply_valid:
            self.resp_payload = cycle_input.reply
            self.resp_payload_known = True
        self.resp_valid = 0 if cycle_input.reset else int(cycle_input.reply_valid)

        old_delay0 = self.delay0
        old_src0 = self.delay_src0
        self.delay0 = int(cycle_input.events.any())
        self.delay1 = int(old_delay0)
        self.delay_src0 = int(cycle_input.events.as_mask())
        self.delay_src1 = int(old_src0)
