"""Independent reference table and page-mask oracle for PTWFilterEntry.

The model is derived from ``PTWFilterEntry/component_spec.md`` P-ALLOC,
P-ISSUE, P-MATCH and P-CLEAR.  It is updated only from the driven port
history and never reads DUT state or actual outputs.
"""

from __future__ import annotations

from dataclasses import dataclass

from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent.transactions import (
    SLOT_COUNT,
    Context,
    LookupRequest,
    ReplyResponse,
)

VPN_MASK = (1 << 38) - 1
TAG35_MASK = (1 << 35) - 1
TAG38_MASK = (1 << 38) - 1


def _range_equal(left: int, right: int, high: int, low: int) -> bool:
    width = high - low + 1
    mask = (1 << width) - 1
    return ((left >> low) & mask) == ((right >> low) & mask)


def merged_level_and_n(reply: ReplyResponse) -> tuple[int, int]:
    """Return the effective (level, N) pair after mode-3 merging."""
    mode = reply.s2xlate
    if mode in (0, 1):
        return reply.s1_entry_level, reply.s1_entry_n
    if mode == 2:
        return reply.s2_entry_level, reply.s2_entry_n
    l1 = reply.s1_entry_level
    l2 = reply.s2_entry_level
    n1 = reply.s1_entry_n
    n2 = reply.s2_entry_n
    level = min(l1, l2)
    merged_n = int(
        (n1 and l2 != 0) or (n2 and l1 != 0) or (n1 and n2)
    )
    return level, merged_n


def comparison_word(reply: ReplyResponse) -> int:
    """Comparison word: S1 tag/addr_low for modes 0/1/3, S2 tag for mode 2."""
    if reply.s2xlate == 2:
        return reply.s2_entry_tag & TAG38_MASK
    s1_word = ((reply.s1_entry_tag & TAG35_MASK) << 3) | (reply.s1_addr_low & 0x7)
    return s1_word & VPN_MASK


def context_condition(mode: int, reply: ReplyResponse, ctx: Context) -> bool:
    """Apply the per-mode ASID/VMID/global context requirement."""
    hgatp = ctx.hgatp_vmid & 0xFFFF
    s1_vmid_match = (reply.s1_entry_vmid & 0x3FFF) == hgatp
    s2_vmid_match = (reply.s2_entry_vmid & 0x3FFF) == hgatp
    asid_satp = reply.s1_entry_asid == ctx.satp_asid
    asid_vsatp = reply.s1_entry_asid == ctx.vsatp_asid
    perm_g = bool(reply.s1_entry_perm_g)
    if mode == 0:
        return asid_satp or perm_g
    if mode in (1, 3):
        return s1_vmid_match and (asid_vsatp or perm_g)
    if mode == 2:
        return s2_vmid_match
    return False


def page_mask_match(mode: int, vpn: int, reply: ReplyResponse) -> bool:
    """Apply the level/range comparison mask for one key."""
    word = comparison_word(reply)
    level, n = merged_level_and_n(reply)
    if level == 3:
        return _range_equal(vpn, word, 37, 27)
    if level == 2:
        return _range_equal(vpn, word, 37, 18)
    if level == 1:
        return _range_equal(vpn, word, 37, 9)
    if level != 0:
        return False
    if n:
        return _range_equal(vpn, word, 37, 4)
    if mode == 0:
        if not _range_equal(vpn, word, 37, 3):
            return False
        return bool(reply.valididx_bit(vpn & 0x7))
    return (vpn & VPN_MASK) == word


def match_entry(mode: int, vpn: int, reply: ReplyResponse, ctx: Context) -> bool:
    """Return whether a reply covers the (mode, vpn) key."""
    if reply.s2xlate != mode:
        return False
    if not context_condition(mode, reply, ctx):
        return False
    return page_mask_match(mode, vpn, reply)


@dataclass
class Slot:
    """One physical request slot reconstructed from port history."""

    valid: bool = False
    sent: bool = False
    vpn: int = 0
    s2xlate: int = 0
    get_gpa: int = 0


class PTWFilterEntryModel:
    """Port-history reference model with explicit pre-edge/edge split."""

    def __init__(self) -> None:
        self.slots = [Slot() for _ in range(SLOT_COUNT)]
        self.slot0_getgpa_known = False
        self.slot0_getgpa = 0

    def occupancy(self) -> int:
        return sum(1 for slot in self.slots if slot.valid)

    def sent_count(self) -> int:
        return sum(1 for slot in self.slots if slot.valid and slot.sent)

    def has_sent_history(self) -> bool:
        return any(slot.sent for slot in self.slots)

    def async_reset(self) -> None:
        """Asynchronous reset clears validity and sent history only."""
        for slot in self.slots:
            slot.valid = False
            slot.sent = False

    def pending_indices(self) -> list[int]:
        return [
            index
            for index, slot in enumerate(self.slots)
            if slot.valid and not slot.sent
        ]

    def walk_output(self) -> dict[str, int]:
        pending = self.pending_indices()
        if pending:
            index = pending[0]
            slot = self.slots[index]
            return {
                "valid": 1,
                "vpn": slot.vpn,
                "s2xlate": slot.s2xlate,
                "selected_slot": index,
            }
        return {
            "valid": 0,
            "vpn": self.slots[0].vpn,
            "s2xlate": self.slots[0].s2xlate,
            "selected_slot": 0,
        }

    def old_hits(
        self, reply: ReplyResponse | None, ctx: Context
    ) -> list[bool]:
        if reply is None:
            return [False] * SLOT_COUNT
        return [
            slot.valid and match_entry(slot.s2xlate, slot.vpn, reply, ctx)
            for slot in self.slots
        ]

    def candidate_covered(
        self,
        lookup: LookupRequest | None,
        reply: ReplyResponse | None,
        ctx: Context,
    ) -> bool:
        if lookup is None or reply is None:
            return False
        return match_entry(lookup.s2xlate, lookup.vpn, reply, ctx)

    def duplicate_of(self, lookup: LookupRequest | None) -> bool:
        if lookup is None:
            return False
        return any(
            slot.valid
            and slot.vpn == lookup.vpn
            and slot.s2xlate == lookup.s2xlate
            for slot in self.slots
        )

    def allocation(
        self,
        lookup: LookupRequest | None,
        reply: ReplyResponse | None,
        ctx: Context,
    ) -> dict[str, object]:
        """Decide allocation enable and the lowest empty slot.

        ``write_valid`` mirrors the RTL payload write-enable (which is not
        gated by reset/flush); validity survival is applied separately.
        """
        duplicate = self.duplicate_of(lookup)
        full = all(slot.valid for slot in self.slots)
        covered = self.candidate_covered(lookup, reply, ctx)
        empty_slot = next(
            (index for index, slot in enumerate(self.slots) if not slot.valid),
            None,
        )
        write_valid = (
            lookup is not None
            and not duplicate
            and not full
            and not covered
        )
        write_slot = empty_slot if write_valid else None
        return {
            "duplicate": duplicate,
            "full": full,
            "covered": covered,
            "write_valid": write_valid,
            "write_slot": write_slot,
            "empty_slot": empty_slot,
        }

    def predict_notice(
        self, reply: ReplyResponse | None, ctx: Context
    ) -> dict[str, object]:
        if reply is None:
            return {
                "resp_valid": 0,
                "refill": 0,
                "get_gpa": 0,
                "get_gpa_judged": True,
                "hit_count": "zero",
                "hit_indices": [],
            }
        hits = self.old_hits(reply, ctx)
        hit_indices = [index for index, hit in enumerate(hits) if hit]
        if hit_indices:
            lowest = hit_indices[0]
            return {
                "resp_valid": 1,
                "refill": 1,
                "get_gpa": self.slots[lowest].get_gpa,
                "get_gpa_judged": True,
                "hit_count": "single" if len(hit_indices) == 1 else "multi",
                "hit_indices": hit_indices,
            }
        return {
            "resp_valid": 1,
            "refill": 0,
            "get_gpa": self.slot0_getgpa,
            "get_gpa_judged": self.slot0_getgpa_known,
            "hit_count": "zero",
            "hit_indices": [],
        }

    def apply_edge(
        self,
        lookup: LookupRequest | None,
        reply: ReplyResponse | None,
        ctx: Context,
        ready: int,
        flush: int,
        reset: bool = False,
    ) -> None:
        """Commit one rising edge using only the pre-edge state."""
        old_valid = [slot.valid for slot in self.slots]
        old_sent = [slot.sent for slot in self.slots]
        old_vpn = [slot.vpn for slot in self.slots]
        old_mode = [slot.s2xlate for slot in self.slots]

        pending = [
            index
            for index in range(SLOT_COUNT)
            if old_valid[index] and not old_sent[index]
        ]
        selected = pending[0] if pending else 0
        handshake = bool(pending) and bool(ready)
        hits = self.old_hits(reply, ctx)
        allocation = self.allocation(lookup, reply, ctx)
        write_valid = bool(allocation["write_valid"])
        write_slot = allocation["write_slot"]

        if write_valid and write_slot is not None:
            slot = self.slots[write_slot]
            slot.vpn = lookup.vpn
            slot.s2xlate = lookup.s2xlate
            slot.get_gpa = lookup.get_gpa
            if write_slot == 0:
                self.slot0_getgpa_known = True
                self.slot0_getgpa = lookup.get_gpa

        if reset:
            for slot in self.slots:
                slot.valid = False
                slot.sent = False
            return

        for index, slot in enumerate(self.slots):
            written = write_valid and write_slot == index
            hit = bool(reply is not None and hits[index])
            slot.valid = (
                (not flush)
                and (not hit)
                and (written or old_valid[index])
            )
            slot.sent = (handshake and selected == index) or (
                old_sent[index] and not written
            )


__all__ = [
    "Slot",
    "PTWFilterEntryModel",
    "match_entry",
    "page_mask_match",
    "context_condition",
    "comparison_word",
    "merged_level_and_n",
]
