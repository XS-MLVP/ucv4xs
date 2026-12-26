"""Independent executable reference model for TLBFA.

The model is derived from TLBFA/component_spec.md (P-FILL, P-READ, P-CLEAR)
and docs/spec/design/TLBFA.md.  It never reads DUT outputs or DUT internals:
only the accepted per-edge inputs update its per-way table and history
registers, and every expected response is computed from that independent
state.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from .transactions import (
    Context,
    CycleRequest,
    FillRequest,
    G_PERM_FIELDS,
    LookupRequest,
    PERM_FIELDS,
    SfenceRequest,
)

WAYS = 48
MASK48 = (1 << WAYS) - 1
TAG_MASK = (1 << 35) - 1
PPN33_MASK = (1 << 33) - 1


def _bit_count(mask: int) -> int:
    return int(mask).bit_count()


@dataclass
class Entry:
    """One stored translation entry (48 independent ways)."""

    valid: int = 0
    mode: int = 0
    tag: int = 0
    asid: int = 0
    vmid: int = 0
    level: int = 0
    n: int = 0
    ppn: int = 0
    ppn_low: tuple[int, ...] = (0, 0, 0, 0, 0, 0, 0, 0)
    pbmt: int = 0
    g_pbmt: int = 0
    perm_pf: int = 0
    perm_af: int = 0
    perm_v: int = 0
    perm_d: int = 0
    perm_a: int = 0
    perm_g: int = 0
    perm_u: int = 0
    perm_x: int = 0
    perm_w: int = 0
    perm_r: int = 0
    g_perm_pf: int = 0
    g_perm_af: int = 0
    g_perm_d: int = 0
    g_perm_a: int = 0
    g_perm_x: int = 0
    g_perm_w: int = 0
    g_perm_r: int = 0
    valididx: int = 0
    pteidx: int = 0
    from_hw_prefetch: int = 0


def transform_fill(fill: FillRequest) -> Entry:
    """Apply the documented write-time mode transform to a fill payload."""
    mode = fill.s2xlate
    s1_level = fill.s1_entry_level
    s2_level = fill.s2_entry_level
    s1_n = fill.s1_entry_n
    s2_n = fill.s2_entry_n

    if mode == 2:
        tag = (fill.s2_entry_tag >> 3) & TAG_MASK
        vmid = fill.s2_entry_vmid
    else:
        tag = fill.s1_entry_tag & TAG_MASK
        vmid = fill.s1_entry_vmid
    asid = fill.s1_entry_asid

    if mode == 3:
        s1_rwx_v = bool(fill.s1_entry_v and (
            fill.s1_entry_perm_r or fill.s1_entry_perm_x or fill.s1_entry_perm_w
        ))
        s2_fault = bool(fill.s2_gpf or fill.s2_gaf)
        if fill.s1_pf or fill.s1_af or (s2_fault and not s1_rwx_v):
            level = s1_level
        else:
            level = min(s1_level, s2_level)
        n = int(bool(
            (s1_n & s2_n)
            | (s1_n & int(s2_level != 0))
            | (s2_n & int(s1_level != 0))
        ))
    elif mode == 2:
        level = s2_level
        n = s2_n
    else:
        level = s1_level
        n = s1_n

    if mode in (0, 1):
        ppn_body = fill.s1_entry_ppn & PPN33_MASK
        ppn_low = tuple(fill.s1_ppn_low)
    else:
        base = fill.s2_entry_ppn & ((1 << 36) - 1)
        if s2_level == 1:
            transformed = (base & ~((1 << 9) - 1)) | (fill.s2_entry_tag & ((1 << 9) - 1))
        elif s2_level == 2:
            transformed = (base & ~((1 << 18) - 1)) | (fill.s2_entry_tag & ((1 << 18) - 1))
        elif s2_level == 3:
            transformed = (base & ~((1 << 27) - 1)) | (fill.s2_entry_tag & ((1 << 27) - 1))
        elif s2_n == 1:
            transformed = (base & ~0xF) | (fill.s2_entry_tag & 0xF)
        else:
            transformed = base
        ppn_body = transformed >> 3
        low3 = transformed & 0x7
        ppn_low = (low3,) * 8

    is_super = bool(level != 0 or n != 0)
    if mode == 2:
        oh = 1 << (fill.s2_entry_tag & 0x7)
        valididx_bitmap = (0xFF if is_super else 0) | oh
        pteidx_bitmap = oh
    else:
        valididx_bitmap = (0xFF if is_super else 0) | (fill.s1_valididx & 0xFF)
        pteidx_bitmap = fill.s1_pteidx & 0xFF

    return Entry(
        valid=0,
        mode=mode,
        tag=tag,
        asid=asid,
        vmid=vmid,
        level=level,
        n=n,
        ppn=ppn_body,
        ppn_low=ppn_low,
        pbmt=fill.s1_entry_pbmt,
        g_pbmt=fill.s2_entry_pbmt,
        perm_pf=fill.s1_pf,
        perm_af=fill.s1_af,
        perm_v=fill.s1_entry_v,
        perm_d=fill.s1_entry_perm_d,
        perm_a=fill.s1_entry_perm_a,
        perm_g=fill.s1_entry_perm_g,
        perm_u=fill.s1_entry_perm_u,
        perm_x=fill.s1_entry_perm_x,
        perm_w=fill.s1_entry_perm_w,
        perm_r=fill.s1_entry_perm_r,
        g_perm_pf=fill.s2_gpf,
        g_perm_af=fill.s2_gaf,
        g_perm_d=fill.s2_entry_perm_d,
        g_perm_a=fill.s2_entry_perm_a,
        g_perm_x=fill.s2_entry_perm_x,
        g_perm_w=fill.s2_entry_perm_w,
        g_perm_r=fill.s2_entry_perm_r,
        valididx=valididx_bitmap & 0xFF,
        pteidx=pteidx_bitmap & 0xFF,
        from_hw_prefetch=fill.fromHwPrefetch,
    )


def _tag_matches(tag: int, level: int, n: int, vpn: int) -> bool:
    """Graded tag/sub-entry compare from P-READ."""
    if ((tag >> 24) & 0x7FF) != ((vpn >> 27) & 0x7FF):
        return False
    if level != 3 and ((tag >> 15) & 0x1FF) != ((vpn >> 18) & 0x1FF):
        return False
    if level < 2 and ((tag >> 6) & 0x1FF) != ((vpn >> 9) & 0x1FF):
        return False
    if level == 0:
        if n:
            if ((tag >> 1) & 0x1F) != ((vpn >> 4) & 0x1F):
                return False
        elif (tag & 0x3F) != ((vpn >> 3) & 0x3F):
            return False
    return True


def _base_match(entry: Entry, way: int, req: LookupRequest, wmask: int) -> bool:
    """Mode/tag/level/sub-entry match, ignoring ASID and VMID (coverage)."""
    if not entry.valid or ((wmask >> way) & 1):
        return False
    if entry.mode != req.s2xlate:
        return False
    if not _tag_matches(entry.tag, entry.level, entry.n, req.vpn):
        return False
    sub = req.vpn & 0x7
    if not ((entry.valididx >> sub) & 1):
        return False
    if req.s2xlate in (2, 3) and entry.level == 0 and entry.n == 0:
        if not ((entry.pteidx >> sub) & 1):
            return False
    return True


def _full_match(entry: Entry, way: int, req: LookupRequest, ctx: Context, wmask: int) -> bool:
    """Complete P-READ candidate condition for one way."""
    if not _base_match(entry, way, req, wmask):
        return False
    mode = req.s2xlate
    has_s2 = mode != 0
    if not (mode == 2 or entry.perm_g):
        expected_asid = ctx.vsatp_asid if has_s2 else ctx.satp_asid
        if entry.asid != expected_asid:
            return False
    if has_s2 and entry.vmid != ctx.hgatp_vmid:
        return False
    return True


def read_ppn(entry: Entry, vpn: int) -> int:
    """Return the 36-bit translated PPN for one matched way."""
    base = (entry.ppn & PPN33_MASK) << 3
    level = entry.level
    if level == 0:
        if entry.n:
            return (base & ~0xF) | (vpn & 0xF)
        return base | (entry.ppn_low[vpn & 0x7] & 0x7)
    if level == 1:
        return (base & ~0x1FF) | (vpn & 0x1FF)
    if level == 2:
        return (base & ~0x3FFFF) | (vpn & 0x3FFFF)
    if level == 3:
        return (base & ~0x7FFFFFF) | (vpn & 0x7FFFFFF)
    return base


@dataclass(frozen=True)
class ExpectedOutputs:
    """Expected DUT outputs after one rising edge."""

    read_valid: int
    hit: int
    multi_hit: int
    ppn: int
    pbmt: int
    g_pbmt: int
    perm_pf: int
    perm_af: int
    perm_v: int
    perm_d: int
    perm_a: int
    perm_u: int
    perm_x: int
    perm_w: int
    perm_r: int
    g_perm_pf: int
    g_perm_af: int
    g_perm_d: int
    g_perm_a: int
    g_perm_x: int
    g_perm_w: int
    g_perm_r: int
    s2xlate: int
    touch_valid: int
    touch_bits: int

    def output_dict(self) -> dict[str, int]:
        return {
            "hit": self.hit,
            "multi_hit": self.multi_hit,
            "ppn": self.ppn,
            "pbmt": self.pbmt,
            "g_pbmt": self.g_pbmt,
            "perm_pf": self.perm_pf,
            "perm_af": self.perm_af,
            "perm_v": self.perm_v,
            "perm_d": self.perm_d,
            "perm_a": self.perm_a,
            "perm_u": self.perm_u,
            "perm_x": self.perm_x,
            "perm_w": self.perm_w,
            "perm_r": self.perm_r,
            "g_perm_pf": self.g_perm_pf,
            "g_perm_af": self.g_perm_af,
            "g_perm_d": self.g_perm_d,
            "g_perm_a": self.g_perm_a,
            "g_perm_x": self.g_perm_x,
            "g_perm_w": self.g_perm_w,
            "g_perm_r": self.g_perm_r,
            "s2xlate": self.s2xlate,
            "touch_valid": self.touch_valid,
            "touch_bits": self.touch_bits,
        }


@dataclass(frozen=True)
class StepInfo:
    """Independent classification details for coverage and diagnostics."""

    base_candidate_ways: tuple[int, ...]
    write_way_matches_read: bool
    matched_way: int | None
    hit_mask: int
    reject_mask: int
    multihit_mask_reg: int
    mh_clear_mask: int
    conflict_prev: bool
    d_mask: int
    d_s1_pf_mask: int
    d_s2_gpf_mask: int
    af_only_mask: int
    from_hw_mask: int
    redirect_clear_mask: int
    f_mask: int
    clear_mask: int
    fence_priority: str
    fence_selected_mask: int
    ordinary_cleared_mask: int
    multihit_cleared_mask: int
    fence_cleared_mask: int
    write_protected_mask: int
    fault_rejected: bool
    old_valid_mask: int
    new_valid_mask: int
    base_ways_ignoring_write: tuple[int, ...] = ()


def _fence_select(entries, sf: SfenceRequest, ctx: Context) -> tuple[str, int]:
    """Return (priority, selected_mask) for a valid sfence on old entries."""
    if not sf.valid:
        return "none", 0
    selected = 0
    if sf.hg:
        for i, e in enumerate(entries):
            if e.mode != 0 and (sf.rs2 == 1 or e.vmid == sf.id):
                selected |= 1 << i
        return "hg", selected
    if sf.hv:
        for i, e in enumerate(entries):
            if e.mode == 0 or e.vmid != ctx.hgatp_vmid:
                continue
            if sf.rs2 == 1 or ((not e.perm_g) and e.asid == sf.id):
                selected |= 1 << i
        return "hv", selected

    ignore_addr = bool(sf.rs1 or ctx.priv_fenceVirt or (ctx.mbmc_BME and not ctx.mbmc_CMODE))
    addr_vpn = (sf.addr >> 12) & ((1 << 38) - 1)
    for i, e in enumerate(entries):
        if ignore_addr:
            if ctx.priv_fenceVirt:
                hit = (e.mode != 0) and (e.vmid == ctx.hgatp_vmid)
            else:
                hit = (e.mode == 0)
        else:
            hit = _tag_matches(e.tag, e.level, e.n, addr_vpn)
            if hit and not ((e.valididx >> (addr_vpn & 0x7)) & 1):
                hit = False
        if not hit:
            continue
        if sf.rs2 == 0:
            if e.perm_g or e.asid != sf.id:
                continue
        selected |= 1 << i
    return "normal", selected


class TLBFAReferenceModel:
    """Per-way table plus one-cycle read/conflict history."""

    def __init__(self):
        self.entries: list[Entry] = [Entry() for _ in range(WAYS)]
        self.hit_vec_reg: int = 0
        self.multihit_mask_reg: int = 0
        self.pf_reject_vec_reg: int = 0
        self.resp_valid_reg: int = 0
        self.req_vpn: int = 0
        self.write_valid_reg: int = 0
        self.write_way_reg: int = 0

    def reset(self):
        """Asynchronous reset clears only the 48 valid bits.

        Cross-reset read/write history and residual touch/output windows are
        discarded by the environment (OPEN-ENV-01), so the model restarts its
        history registers cleanly while retaining entry payload storage.
        """
        for entry in self.entries:
            entry.valid = 0
        self.hit_vec_reg = 0
        self.multihit_mask_reg = 0
        self.pf_reject_vec_reg = 0
        self.resp_valid_reg = 0
        self.req_vpn = 0
        self.write_valid_reg = 0
        self.write_way_reg = 0

    def _payload(self, hmask: int, req_vpn: int) -> dict[str, int]:
        out = {
            "ppn": 0, "pbmt": 0, "g_pbmt": 0,
            **{f"perm_{name}": 0 for name in PERM_FIELDS},
            **{f"g_perm_{name}": 0 for name in G_PERM_FIELDS},
            "s2xlate": 0,
        }
        for way in range(WAYS):
            if not ((hmask >> way) & 1):
                continue
            e = self.entries[way]
            out["ppn"] |= read_ppn(e, req_vpn)
            out["pbmt"] |= e.pbmt
            out["g_pbmt"] |= e.g_pbmt
            for name in PERM_FIELDS:
                out[f"perm_{name}"] |= getattr(e, f"perm_{name}")
            for name in G_PERM_FIELDS:
                out[f"g_perm_{name}"] |= getattr(e, f"g_perm_{name}")
            out["s2xlate"] |= e.mode
        return out

    @staticmethod
    def _encode_ways(hmask: int) -> int:
        value = 0
        for way in range(WAYS):
            if (hmask >> way) & 1:
                value |= way
        return value

    def step(self, req: CycleRequest) -> tuple[ExpectedOutputs, StepInfo]:
        lookup = req.lookup
        fill = req.fill
        sfence = req.sfence
        ctx = req.context
        pf_clear = int(req.pf_clear)

        rv = bool(lookup.valid)
        wv = bool(fill.valid)
        wmask = (1 << fill.wayIdx) if (wv and fill.wayIdx < WAYS) else 0

        # --- pre-edge fault sets and fence selection from old entries ---
        d_mask = 0
        d_s1_pf_mask = 0
        d_s2_gpf_mask = 0
        af_only_mask = 0
        from_hw_mask = 0
        for i, e in enumerate(self.entries):
            d_i = ((e.mode != 2) and bool(e.perm_pf)) or (
                (e.mode in (2, 3)) and bool(e.g_perm_pf)
            )
            if d_i:
                d_mask |= 1 << i
                if e.perm_pf:
                    d_s1_pf_mask |= 1 << i
                if e.g_perm_pf:
                    d_s2_gpf_mask |= 1 << i
            elif e.perm_af or e.g_perm_af:
                af_only_mask |= 1 << i
            if e.from_hw_prefetch:
                from_hw_mask |= 1 << i

        redirect_clear_mask = d_mask & MASK48 if (ctx.pfRefresh_enable and pf_clear) else 0
        hw_prefetch_d_mask = d_mask & from_hw_mask
        f_mask = redirect_clear_mask | hw_prefetch_d_mask

        # --- candidate match (full and base classification) ---
        cand_mask = 0
        base_ways: list[int] = []
        for i, e in enumerate(self.entries):
            if _base_match(e, i, lookup, wmask):
                base_ways.append(i)
            if _full_match(e, i, lookup, ctx, wmask):
                cand_mask |= 1 << i

        write_way_matches_read = False
        if wv and fill.wayIdx < WAYS:
            old = self.entries[fill.wayIdx]
            write_way_matches_read = _full_match(old, fill.wayIdx, lookup, ctx, 0)

        # --- ordinary clear mask uses the current read candidates ---
        clear_mask = ((cand_mask & hw_prefetch_d_mask) if rv else 0) | redirect_clear_mask

        # --- previous conflict and the multi-hit clear set for this edge ---
        mhv_prev = self.hit_vec_reg & (~self.multihit_mask_reg & MASK48)
        conflict_prev = bool(self.resp_valid_reg) and (_bit_count(mhv_prev) > 1)
        mh_clear_mask = mhv_prev if conflict_prev else 0

        fence_priority, fence_selected = _fence_select(self.entries, sfence, ctx)
        fence_active = bool(sfence.valid)

        old_valid_mask = 0
        new_valid_mask = 0
        ordinary_cleared_mask = 0
        multihit_cleared_mask = 0
        fence_cleared_mask = 0
        write_protected_mask = 0

        new_valid = [0] * WAYS
        for i, e in enumerate(self.entries):
            old_v = bool(e.valid)
            if old_v:
                old_valid_mask |= 1 << i
            write_i = bool((wmask >> i) & 1)
            clear_i = bool((clear_mask >> i) & 1)
            if clear_i and write_i and old_v:
                write_protected_mask |= 1 << i
            if clear_i and not write_i and old_v:
                ordinary_cleared_mask |= 1 << i
            mh_i = bool((mh_clear_mask >> i) & 1)
            if mh_i and old_v:
                multihit_cleared_mask |= 1 << i
            if fence_active:
                base_v = old_v and not bool((fence_selected >> i) & 1)
                if old_v and not base_v:
                    fence_cleared_mask |= 1 << i
            else:
                base_v = old_v or write_i
            nv = base_v and not (clear_i and not write_i) and not mh_i
            new_valid[i] = int(bool(nv))
            if nv:
                new_valid_mask |= 1 << i
            e.valid = new_valid[i]

        # --- write data transform happens independently of validity ---
        if wv and fill.wayIdx < WAYS:
            transformed = transform_fill(fill)
            transformed.valid = new_valid[fill.wayIdx]
            self.entries[fill.wayIdx] = transformed

        # --- update history registers (same edge) ---
        hit_vec_next = cand_mask if rv else self.hit_vec_reg
        multihit_mask_next = mh_clear_mask
        pf_reject_next = f_mask
        resp_valid_next = int(rv)
        req_vpn_next = lookup.vpn
        write_valid_next = int(wv)
        write_way_next = fill.wayIdx if wv else self.write_way_reg

        self.hit_vec_reg = hit_vec_next
        self.multihit_mask_reg = multihit_mask_next
        self.pf_reject_vec_reg = pf_reject_next
        self.resp_valid_reg = resp_valid_next
        self.req_vpn = req_vpn_next
        self.write_valid_reg = write_valid_next
        self.write_way_reg = write_way_next

        # --- post-edge response outputs from updated state ---
        mhv = hit_vec_next & (~multihit_mask_next & MASK48)
        conflict_flag = _bit_count(mhv) > 1
        hit_flag = bool(
            mhv != 0
            and not conflict_flag
            and (hit_vec_next & (pf_reject_next | multihit_mask_next)) == 0
        )
        multi_hit = int(bool(resp_valid_next) and conflict_flag)
        payload = self._payload(hit_vec_next, req_vpn_next)

        matched_way = None
        if hit_flag and _bit_count(hit_vec_next) == 1:
            for i in range(WAYS):
                if (hit_vec_next >> i) & 1:
                    matched_way = i
                    break

        touch_valid = int(bool(write_valid_next) or (bool(resp_valid_next) and hit_flag))
        if write_valid_next:
            touch_bits = write_way_next
        else:
            touch_bits = self._encode_ways(hit_vec_next)

        expected = ExpectedOutputs(
            read_valid=resp_valid_next,
            hit=int(hit_flag),
            multi_hit=multi_hit,
            ppn=payload["ppn"],
            pbmt=payload["pbmt"],
            g_pbmt=payload["g_pbmt"],
            perm_pf=payload["perm_pf"],
            perm_af=payload["perm_af"],
            perm_v=payload["perm_v"],
            perm_d=payload["perm_d"],
            perm_a=payload["perm_a"],
            perm_u=payload["perm_u"],
            perm_x=payload["perm_x"],
            perm_w=payload["perm_w"],
            perm_r=payload["perm_r"],
            g_perm_pf=payload["g_perm_pf"],
            g_perm_af=payload["g_perm_af"],
            g_perm_d=payload["g_perm_d"],
            g_perm_a=payload["g_perm_a"],
            g_perm_x=payload["g_perm_x"],
            g_perm_w=payload["g_perm_w"],
            g_perm_r=payload["g_perm_r"],
            s2xlate=payload["s2xlate"],
            touch_valid=touch_valid,
            touch_bits=touch_bits,
        )

        rejected_mask = hit_vec_next & (pf_reject_next | multihit_mask_next)
        fault_rejected = bool(
            resp_valid_next and (not hit_flag) and (not conflict_flag) and rejected_mask != 0
        )
        info = StepInfo(
            base_candidate_ways=tuple(base_ways),
            write_way_matches_read=write_way_matches_read,
            matched_way=matched_way,
            hit_mask=hit_vec_next,
            reject_mask=rejected_mask,
            multihit_mask_reg=multihit_mask_next,
            mh_clear_mask=mh_clear_mask,
            conflict_prev=conflict_prev,
            d_mask=d_mask,
            d_s1_pf_mask=d_s1_pf_mask,
            d_s2_gpf_mask=d_s2_gpf_mask,
            af_only_mask=af_only_mask,
            from_hw_mask=from_hw_mask,
            redirect_clear_mask=redirect_clear_mask,
            f_mask=pf_reject_next,
            clear_mask=clear_mask,
            fence_priority=fence_priority,
            fence_selected_mask=fence_selected,
            ordinary_cleared_mask=ordinary_cleared_mask,
            multihit_cleared_mask=multihit_cleared_mask,
            fence_cleared_mask=fence_cleared_mask,
            write_protected_mask=write_protected_mask,
            fault_rejected=fault_rejected,
            old_valid_mask=old_valid_mask,
            new_valid_mask=new_valid_mask,
        )
        return expected, info

    def snapshot_entries(self) -> list[Entry]:
        return [replace(e) for e in self.entries]
