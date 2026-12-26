"""Independent reference model for TlbStorageWrapper.

Built from TlbStorageWrapper/component_spec.md (P-READ, P-FILL, P-REJECT,
P-FENCE, 事务模型) and the verification specification. It never reads DUT
internals; expected outputs are derived only from the input history driven by
the test environment.

The 48-leaf replacement tree is modelled as an abstract balanced binary tree
with root split 32/16 and per-level two-way selection. EXACT leaf-to-way bit
ordering is left inferred (OPEN-TREE-01); only observable page liveness and
write/touch selection are modelled.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


MASK48 = (1 << 48) - 1


def _val(obj: Any, name: str, default: int = 0) -> int:
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return int(obj.get(name, default))
    return int(getattr(obj, name, default))


def _mapping(obj: Any) -> dict[str, int]:
    if obj is None:
        return {}
    if isinstance(obj, Mapping):
        return {k: int(v) for k, v in obj.items()}
    if hasattr(obj, "as_dict"):
        return {k: int(v) for k, v in obj.as_dict().items()}
    return {}


class PLRUTree:
    """Abstract 48-leaf replacement tree with root split 32/16."""

    def __init__(self) -> None:
        self.bits: dict[tuple[int, int], int] = {}
        self._build((0, 48))

    @staticmethod
    def _children(lo: int, hi: int) -> tuple[tuple[int, int], tuple[int, int]]:
        if (lo, hi) == (0, 48):
            return (0, 32), (32, 48)
        mid = (lo + hi) // 2
        return (lo, mid), (mid, hi)

    def _build(self, node: tuple[int, int]) -> None:
        lo, hi = node
        if hi - lo == 1:
            return
        self.bits[node] = 0
        left, right = self._children(lo, hi)
        self._build(left)
        self._build(right)

    def reset(self) -> None:
        for key in self.bits:
            self.bits[key] = 0

    def select(self) -> int:
        node = (0, 48)
        while node[1] - node[0] > 1:
            left, right = self._children(*node)
            node = right if self.bits[node] else left
        return node[0]

    def touch(self, leaf: int) -> None:
        node = (0, 48)
        while node[1] - node[0] > 1:
            left, right = self._children(*node)
            if leaf < left[1]:
                self.bits[node] = 1
                node = left
            else:
                self.bits[node] = 0
                node = right

    def clone(self) -> "PLRUTree":
        out = PLRUTree()
        out.bits = dict(self.bits)
        return out


@dataclass
class Entry:
    tag: int = 0
    asid: int = 0
    vmid: int = 0
    level: int = 0
    ppn: int = 0
    n: int = 0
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
    valididx: list[int] = field(default_factory=lambda: [0] * 8)
    pteidx: list[int] = field(default_factory=lambda: [0] * 8)
    ppn_low: list[int] = field(default_factory=lambda: [0] * 8)
    prefetch: int = 0
    s2xlate: int = 0

    def fault(self) -> bool:
        s1_fault = self.s2xlate != 2 and bool(self.perm_pf)
        s2_fault = self.s2xlate in (2, 3) and bool(self.g_perm_pf)
        return s1_fault or s2_fault


def build_entry(w: Mapping[str, int]) -> Entry:
    mode = int(w["s2xlate"])
    s1_tag = int(w["s1_entry_tag"])
    s1_level = int(w["s1_entry_level"])
    s1_n = int(w["s1_entry_n"])
    s2_tag = int(w["s2_entry_tag"])
    s2_level = int(w["s2_entry_level"])
    s2_n = int(w["s2_entry_n"])
    s1_v = int(w["s1_entry_v"])
    s1_rwx = int(w["s1_entry_perm_r"]) | int(w["s1_entry_perm_x"]) | int(w["s1_entry_perm_w"])
    s1_pf = int(w["s1_pf"])
    s1_af = int(w["s1_af"])
    s2_exc = int(w["s2_gpf"]) | int(w["s2_gaf"])

    if mode == 3:
        cond1 = bool(s1_pf or s1_af) or (
            bool(s2_exc) and not (s1_v and s1_rwx)
        )
        level = s1_level if cond1 else min(s1_level, s2_level)
        n = int(
            (s1_n and s2_level != 0)
            or (s2_n and s1_level != 0)
            or (s1_n and s2_n)
        )
    elif mode == 2:
        level = s2_level
        n = s2_n
    else:
        level = s1_level
        n = s1_n

    tag = (s2_tag >> 3) if mode == 2 else s1_tag
    vmid = int(w["s2_entry_vmid"]) if mode == 2 else int(w["s1_entry_vmid"])
    asid = int(w["s1_entry_asid"])
    perm_g = int(w["s1_entry_perm_g"])

    if mode == 2:
        low3 = s2_tag & 7
        base_valid = [1 if i == low3 else 0 for i in range(8)]
        pteidx = [1 if i == low3 else 0 for i in range(8)]
    else:
        base_valid = [int(w[f"s1_valididx_{i}"]) for i in range(8)]
        pteidx = [int(w[f"s1_pteidx_{i}"]) for i in range(8)]

    if mode in (0, 1):
        ppn = int(w["s1_entry_ppn"]) & ((1 << 33) - 1)
        ppn_low = [int(w[f"s1_ppn_low_{i}"]) for i in range(8)]
    else:
        p36 = int(w["s2_entry_ppn"]) & ((1 << 36) - 1)
        if s2_level == 0:
            if s2_n:
                full = ((p36 >> 4) << 4) | (s2_tag & 0xF)
            else:
                full = p36
        elif s2_level == 1:
            full = ((p36 >> 9) << 9) | (s2_tag & 0x1FF)
        elif s2_level == 2:
            full = ((p36 >> 18) << 18) | (s2_tag & 0x3FFFF)
        else:
            full = ((p36 >> 27) << 27) | (s2_tag & 0x7FFFFFF)
        full &= (1 << 36) - 1
        ppn = full >> 3
        ppn_low = [full & 7] * 8

    if level != 0 or n:
        valididx = [1] * 8
    else:
        valididx = base_valid

    return Entry(
        tag=tag,
        asid=asid,
        vmid=vmid,
        level=level,
        ppn=ppn,
        n=n,
        pbmt=int(w["s1_entry_pbmt"]),
        g_pbmt=int(w["s2_entry_pbmt"]),
        perm_pf=s1_pf,
        perm_af=s1_af,
        perm_v=s1_v,
        perm_d=int(w["s1_entry_perm_d"]),
        perm_a=int(w["s1_entry_perm_a"]),
        perm_g=perm_g,
        perm_u=int(w["s1_entry_perm_u"]),
        perm_x=int(w["s1_entry_perm_x"]),
        perm_w=int(w["s1_entry_perm_w"]),
        perm_r=int(w["s1_entry_perm_r"]),
        g_perm_pf=int(w["s2_gpf"]),
        g_perm_af=int(w["s2_gaf"]),
        g_perm_d=int(w["s2_entry_perm_d"]),
        g_perm_a=int(w["s2_entry_perm_a"]),
        g_perm_x=int(w["s2_entry_perm_x"]),
        g_perm_w=int(w["s2_entry_perm_w"]),
        g_perm_r=int(w["s2_entry_perm_r"]),
        valididx=valididx,
        pteidx=pteidx,
        ppn_low=ppn_low,
        prefetch=int(w["fromHwPrefetch"]),
        s2xlate=mode,
    )


def _tag_sector_match(e: Entry, vpn: int, mode: int) -> bool:
    if e.s2xlate != mode:
        return False
    if ((e.tag >> 24) & 0x7FF) != ((vpn >> 27) & 0x7FF):
        return False
    if e.level != 3 and ((e.tag >> 15) & 0x1FF) != ((vpn >> 18) & 0x1FF):
        return False
    if (e.level & 2) == 0 and ((e.tag >> 6) & 0x1FF) != ((vpn >> 9) & 0x1FF):
        return False
    if e.level == 0:
        if e.n:
            if ((e.tag >> 1) & 0x1F) != ((vpn >> 4) & 0x1F):
                return False
        else:
            if (e.tag & 0x3F) != ((vpn >> 3) & 0x3F):
                return False
    sector = vpn & 7
    if not e.valididx[sector]:
        return False
    return True


def read_match(e: Entry, vpn: int, mode: int, ctx: Mapping[str, int]) -> bool:
    if not _tag_sector_match(e, vpn, mode):
        return False
    has2 = mode != 0
    asid_ctx = ctx["vsatp_asid"] if has2 else ctx["satp_asid"]
    if not (mode == 2 or e.asid == asid_ctx or e.perm_g):
        return False
    if has2 and e.vmid != ctx["hgatp_vmid"]:
        return False
    if has2 and e.level == 0 and not e.n and not e.pteidx[vpn & 7]:
        return False
    return True


def classify_context_outcome(
    entries: list[Entry | None],
    valid: list[int],
    refill_mask: int,
    vpn: int,
    mode: int,
    ctx: Mapping[str, int],
) -> int:
    has2 = mode != 0
    asid_ctx = ctx["vsatp_asid"] if has2 else ctx["satp_asid"]
    for i, e in enumerate(entries):
        if not valid[i] or e is None or ((refill_mask >> i) & 1):
            continue
        if not _tag_sector_match(e, vpn, mode):
            continue
        raw_asid = e.asid == asid_ctx
        vmid_ok = (not has2) or (e.vmid == ctx["hgatp_vmid"])
        if has2 and not vmid_ok:
            return 3
        if mode == 2:
            return 4
        if not raw_asid and e.perm_g:
            return 2
        if raw_asid:
            return 0
        return 1
    return 0


def classify_pteidx_gate(
    entries: list[Entry | None],
    valid: list[int],
    refill_mask: int,
    vpn: int,
    mode: int,
    expected_hit: bool,
    matched_entry: Entry | None,
) -> int:
    if mode not in (2, 3):
        return 0
    if (
        expected_hit
        and matched_entry is not None
        and matched_entry.level == 0
        and not matched_entry.n
    ):
        return 1
    sector = vpn & 7
    for i, e in enumerate(entries):
        if not valid[i] or e is None or ((refill_mask >> i) & 1):
            continue
        if not _tag_sector_match(e, vpn, mode):
            continue
        if e.level == 0 and not e.n and not e.pteidx[sector]:
            return 2
    return 0


def output_ppn(e: Entry, vpn: int) -> int:
    high9 = (e.ppn >> 24) & 0x1FF
    if e.level == 3:
        mid = (vpn >> 18) & 0x1FF
    else:
        mid = (e.ppn >> 15) & 0x1FF
    if e.level & 2:
        mid_low = (vpn >> 9) & 0x1FF
    else:
        mid_low = (e.ppn >> 6) & 0x1FF
    if e.level != 0:
        low = vpn & 0x1FF
    elif e.n:
        low = (((e.ppn >> 1) & 0x1F) << 4) | (vpn & 0xF)
    else:
        sector = vpn & 7
        low = ((e.ppn & 0x3F) << 3) | (e.ppn_low[sector] & 7)
    return ((high9 << 27) | (mid << 18) | (mid_low << 9) | low) & ((1 << 36) - 1)


def response_fields(e: Entry, vpn: int) -> dict[str, int]:
    return {
        "ppn": output_ppn(e, vpn),
        "pbmt": e.pbmt,
        "g_pbmt": e.g_pbmt,
        "perm_pf": e.perm_pf,
        "perm_af": e.perm_af,
        "perm_v": e.perm_v,
        "perm_d": e.perm_d,
        "perm_a": e.perm_a,
        "perm_u": e.perm_u,
        "perm_x": e.perm_x,
        "perm_w": e.perm_w,
        "perm_r": e.perm_r,
        "g_perm_pf": e.g_perm_pf,
        "g_perm_af": e.g_perm_af,
        "g_perm_d": e.g_perm_d,
        "g_perm_a": e.g_perm_a,
        "g_perm_x": e.g_perm_x,
        "g_perm_w": e.g_perm_w,
        "g_perm_r": e.g_perm_r,
        "s2xlate": e.s2xlate,
    }


ALL_RESPONSE_FIELDS = (
    "hit",
    "multiHit",
    "ppn",
    "pbmt",
    "g_pbmt",
    "perm_pf",
    "perm_af",
    "perm_v",
    "perm_d",
    "perm_a",
    "perm_u",
    "perm_x",
    "perm_w",
    "perm_r",
    "g_perm_pf",
    "g_perm_af",
    "g_perm_d",
    "g_perm_a",
    "g_perm_x",
    "g_perm_w",
    "g_perm_r",
    "s2xlate",
)


def fence_clears(e: Entry, f: Mapping[str, int], ctx: Mapping[str, int]) -> bool:
    if not f["valid"]:
        return False
    hg = f["hg"]
    hv = f["hv"]
    rs2 = f["rs2"]
    non_zero = e.s2xlate != 0
    vmid_cur = (e.vmid == ctx["hgatp_vmid"]) and ctx["hgatp_vmid"] < (1 << 14)
    if hg:
        if not non_zero:
            return False
        if rs2:
            return True
        return e.vmid == f["id"]
    if hv:
        if not non_zero or not vmid_cur:
            return False
        if rs2:
            return True
        return (not e.perm_g) and e.asid == f["id"]
    if hg or hv:
        return False
    ignore_addr = bool(
        f["rs1"]
        or ctx["priv_fenceVirt"]
        or (ctx["mbmc_BME"] and not ctx["mbmc_CMODE"])
    )
    if ignore_addr:
        if ctx["priv_fenceVirt"]:
            hit = non_zero and vmid_cur
        else:
            hit = not non_zero
        if rs2:
            return hit
        return (not e.perm_g) and (e.asid == f["id"]) and hit
    addr = f["addr"]
    avpn = addr >> 12
    match = ((e.tag >> 24) & 0x7FF) == ((avpn >> 27) & 0x7FF)
    if e.level != 3:
        match = match and (((e.tag >> 15) & 0x1FF) == ((avpn >> 18) & 0x1FF))
    if (e.level & 2) == 0:
        match = match and (((e.tag >> 6) & 0x1FF) == ((avpn >> 9) & 0x1FF))
    if e.level == 0:
        if e.n:
            match = match and (((e.tag >> 1) & 0x1F) == ((avpn >> 4) & 0x1F))
        else:
            match = match and ((e.tag & 0x3F) == ((avpn >> 3) & 0x3F))
    sector = addr & 7
    match = match and bool(e.valididx[sector])
    if rs2:
        return match
    return (not e.perm_g) and e.asid == f["id"] and match


class TlbReferenceModel:
    def __init__(self) -> None:
        self.entries: list[Entry | None] = [None] * 48
        self.valid: list[int] = [0] * 48
        self.tree = PLRUTree()
        self.valid_reg = 0
        self.hitvec_reg = 0
        self.mask_reg = 0
        self.pf_reject_reg = 0
        self.refill_way_reg = 0
        self.reg_write = 0
        self.pending_touch_valid = 0
        self.pending_touch_way = 0
        self.cycle_index = 0
        self.last_read_info: dict[str, Any] = {}
        self.last_write_info: dict[str, Any] = {}
        self.last_cycle_info: dict[str, Any] = {}
        self._hit_touch_since_write = False

    def _reset_state(self, read_valid: int, write_valid: int) -> None:
        self.valid = [0] * 48
        self.tree.reset()
        self.valid_reg = 0
        self.mask_reg = 0
        self.reg_write = 0
        self.pending_touch_valid = 0
        self.pending_touch_way = 0
        self.hitvec_reg = 0
        self.pf_reject_reg = 0
        self._hit_touch_since_write = False

    def step(
        self,
        *,
        read: Any = None,
        write: Any = None,
        fence: Any = None,
        context: Any = None,
        pf_clear: int = 0,
        reset: int = 0,
    ) -> dict[str, int]:
        """Advance one rising edge and return expected post-edge outputs."""
        self.cycle_index += 1
        self.last_read_info = {}
        self.last_write_info = {}
        self.last_cycle_info = {}
        r_valid = _val(read, "valid")
        r_vpn = _val(read, "vpn")
        r_mode = _val(read, "s2xlate")
        w = _mapping(write)
        w_valid = int(w.get("valid", 0))
        f = {
            "valid": _val(fence, "valid"),
            "rs1": _val(fence, "rs1"),
            "rs2": _val(fence, "rs2"),
            "addr": _val(fence, "addr"),
            "id": _val(fence, "id"),
            "hv": _val(fence, "hv"),
            "hg": _val(fence, "hg"),
        }
        ctx = {
            "satp_asid": _val(context, "satp_asid"),
            "vsatp_asid": _val(context, "vsatp_asid"),
            "hgatp_vmid": _val(context, "hgatp_vmid"),
            "mbmc_BME": _val(context, "mbmc_BME"),
            "mbmc_CMODE": _val(context, "mbmc_CMODE"),
            "priv_fenceVirt": _val(context, "priv_fenceVirt"),
            "pfRefresh_enable": _val(context, "pfRefresh_enable"),
        }
        pf_clear = int(pf_clear)

        if reset:
            self._reset_state(r_valid, w_valid)
            self.last_cycle_info = {"reset": 1}
            return {name: 0 for name in ALL_RESPONSE_FIELDS}

        pre_valid = list(self.valid)
        pre_entries = list(self.entries)
        prev_reg_write = self.reg_write
        prev_hit_touch = self._hit_touch_since_write

        write_way = self.tree.select() if w_valid else None
        tree_old = self.tree
        tree_after = tree_old.clone()
        if self.pending_touch_valid:
            tree_after.touch(self.pending_touch_way)

        write_entry_preview = (
            build_entry(w) if (w_valid and write_way is not None) else None
        )

        fault_mask = 0
        prefetch_mask = 0
        for i, e in enumerate(self.entries):
            if e is None:
                continue
            if e.fault():
                fault_mask |= 1 << i
                if e.prefetch:
                    prefetch_mask |= 1 << i
        hw_reject_vec = fault_mask & prefetch_mask
        redirect_mask = fault_mask if (ctx["pfRefresh_enable"] and pf_clear) else 0

        refill_mask = (1 << write_way) if (w_valid and write_way is not None) else 0
        read_target_mask = 0
        if r_valid:
            for i, e in enumerate(pre_entries):
                if not pre_valid[i] or e is None:
                    continue
                if read_match(e, r_vpn, r_mode, ctx):
                    read_target_mask |= 1 << i
        if r_valid:
            hv = 0
            for i, e in enumerate(self.entries):
                if not self.valid[i] or (refill_mask >> i) & 1:
                    continue
                if e is not None and read_match(e, r_vpn, r_mode, ctx):
                    hv |= 1 << i
        else:
            hv = self.hitvec_reg

        # Mask saved from previous response cycle (registered conflict mask).
        prev_multi_vec = self.hitvec_reg & ~self.mask_reg & MASK48
        mask_new = (
            prev_multi_vec
            if (self.valid_reg and prev_multi_vec.bit_count() >= 2)
            else 0
        )
        mask_new &= MASK48

        if r_valid:
            pf_reject_new = (redirect_mask | hw_reject_vec) & MASK48
        else:
            pf_reject_new = self.pf_reject_reg

        clear_mask = ((hv & hw_reject_vec) if r_valid else 0) | redirect_mask
        clear_mask &= MASK48

        normal_fence_active = bool(f["valid"])
        base_valid: list[int] = [0] * 48
        for i, e in enumerate(self.entries):
            if normal_fence_active:
                cleared = fence_clears(e, f, ctx) if e is not None else False
                base_valid[i] = 1 if (self.valid[i] and not cleared) else 0
            else:
                base_valid[i] = 1 if (self.valid[i] or ((refill_mask >> i) & 1)) else 0

        entries_after = list(self.entries)
        if write_entry_preview is not None and write_way is not None:
            entries_after[write_way] = write_entry_preview

        valid_after: list[int] = [0] * 48
        for i in range(48):
            same_way_write = bool((refill_mask >> i) & 1)
            ordinary_clear = ((clear_mask >> i) & 1) and not same_way_write
            dup_clear = (mask_new >> i) & 1
            if ordinary_clear or dup_clear:
                valid_after[i] = 0
            else:
                valid_after[i] = base_valid[i]

        # Registered history updates.
        hitvec_new = hv & MASK48
        multi_vec = hitvec_new & ~mask_new & MASK48
        multi_hit_any = multi_vec.bit_count() >= 2
        out_multi = 1 if (r_valid and multi_hit_any) else 0
        hit_intersect = hitvec_new & (pf_reject_new | mask_new) & MASK48
        hit_any = (multi_vec.bit_count() == 1) and (not multi_hit_any) and (hit_intersect == 0)

        hit_way = (multi_vec & -multi_vec).bit_length() - 1 if multi_vec else None
        resp = {name: 0 for name in ALL_RESPONSE_FIELDS}
        resp["multiHit"] = out_multi
        resp["hit"] = 1 if hit_any else 0
        matched_entry = None
        if hit_any and hit_way is not None:
            e = entries_after[hit_way]
            if e is None:
                e = self.entries[hit_way]
            if e is not None:
                matched_entry = e
                fields = response_fields(e, r_vpn)
                resp.update(fields)
                resp["hit"] = 1
                resp["multiHit"] = out_multi

        # Commit state.
        self.entries = entries_after
        self.valid = valid_after
        self.tree = tree_after
        self.hitvec_reg = hitvec_new
        self.mask_reg = mask_new
        self.pf_reject_reg = pf_reject_new
        self.valid_reg = r_valid
        self.reg_write = w_valid
        if w_valid and write_way is not None:
            self.refill_way_reg = write_way

        # Touch for the next edge: write touch has priority over hit touch.
        if w_valid and write_way is not None:
            self.pending_touch_valid = 1
            self.pending_touch_way = write_way
        elif r_valid and hit_any and hit_way is not None:
            self.pending_touch_valid = 1
            self.pending_touch_way = hit_way
        else:
            self.pending_touch_valid = 0
            self.pending_touch_way = 0

        if w_valid and write_way is not None:
            self._hit_touch_since_write = False
        elif r_valid and hit_any:
            self._hit_touch_since_write = True

        # Coverage instrumentation: independent-model event classifications.
        if w_valid and write_way is not None and write_entry_preview is not None:
            mode_w = int(w.get("s2xlate", 0))
            if mode_w != 2 and int(w.get("s1_pf", 0)):
                pf_source = 0
            elif mode_w in (2, 3) and int(w.get("s2_gpf", 0)):
                pf_source = 1
            elif int(w.get("s1_af", 0)) or int(w.get("s2_gaf", 0)):
                pf_source = 2
            else:
                pf_source = 3
            old_way_entry = pre_entries[write_way]
            old_way_valid = bool(pre_valid[write_way])
            if all(pre_valid):
                fill_pattern = 2
            elif prev_reg_write:
                fill_pattern = 0
            else:
                fill_pattern = 1
            if r_valid and w_valid:
                concurrent_read = 1 if ((read_target_mask >> write_way) & 1) else 2
            else:
                concurrent_read = 0
            if prev_hit_touch:
                tree_pattern = 2
            elif prev_reg_write:
                tree_pattern = 0
            else:
                tree_pattern = 1
            identity = (
                mode_w,
                (int(w.get("s2_entry_tag", 0)) >> 3)
                if mode_w == 2
                else int(w.get("s1_entry_tag", 0)),
            )
            self.last_write_info = {
                "way": write_way,
                "way_was_valid": old_way_valid,
                "mode": mode_w,
                "level": write_entry_preview.level,
                "n": write_entry_preview.n,
                "sector_force": 1
                if (write_entry_preview.level != 0 or write_entry_preview.n)
                else 0,
                "pf_source": pf_source,
                "prefetch_source": int(w.get("fromHwPrefetch", 0)),
                "refresh_switch": int(ctx["pfRefresh_enable"]),
                "fill_pattern": fill_pattern,
                "concurrent_read": concurrent_read,
                "touch_kind": 2 if (r_valid and hit_any) else 0,
                "tree_pattern": tree_pattern,
                "write_same_way_clear_exempt": bool(
                    pf_clear
                    and ctx["pfRefresh_enable"]
                    and old_way_entry is not None
                    and old_way_entry.fault()
                ),
                "identity": identity,
            }
        if r_valid:
            empty_table = not any(pre_valid)
            context_outcome = classify_context_outcome(
                pre_entries, pre_valid, refill_mask, r_vpn, r_mode, ctx
            )
            pteidx_gate = classify_pteidx_gate(
                pre_entries,
                pre_valid,
                refill_mask,
                r_vpn,
                r_mode,
                bool(hit_any),
                matched_entry,
            )
            if hit_any and matched_entry is not None:
                if matched_entry.level == 1:
                    ppn_splice = 0
                elif matched_entry.level == 2:
                    ppn_splice = 1
                elif matched_entry.level == 3:
                    ppn_splice = 2
                elif matched_entry.n:
                    ppn_splice = 3
                else:
                    ppn_splice = 4
            else:
                ppn_splice = 0
            self.last_read_info = {
                "empty_table": empty_table,
                "context_outcome": context_outcome,
                "pteidx_gate": pteidx_gate,
                "ppn_splice": ppn_splice,
                "level": matched_entry.level if (hit_any and matched_entry) else 0,
                "entry_n": matched_entry.n if (hit_any and matched_entry) else 0,
                "sector": r_vpn & 7,
                "prefetch_auto_reject": bool(r_valid and (hv & hw_reject_vec)),
                "fault_reject": bool(r_valid and (hv & (pf_reject_new | mask_new))),
                "matched_entry": matched_entry,
            }
        if f["valid"]:
            ftype = 2 if f["hg"] else (1 if f["hv"] else 0)
            if ftype == 0:
                if f["rs1"]:
                    address_mode = 1
                elif ctx["priv_fenceVirt"]:
                    address_mode = 2
                elif ctx["mbmc_BME"] and not ctx["mbmc_CMODE"]:
                    address_mode = 3
                else:
                    address_mode = 0
            else:
                address_mode = 0
            if not w_valid or write_way is None:
                concurrent_write = 0
            else:
                concurrent_write = 1 if pre_valid[write_way] else 2
            self.last_cycle_info = {
                "reset": 0,
                "fence_valid": 1,
                "fence_type": ftype,
                "address_mode": address_mode,
                "rs2_filter": 0 if f["rs2"] else 1,
                "concurrent_write": concurrent_write,
                "write_valid": w_valid,
            }
        else:
            self.last_cycle_info = {
                "reset": 0,
                "fence_valid": 0,
                "write_valid": w_valid,
            }

        return resp

    def live_pages(self) -> set[int]:
        """Return identities (entry tag-level key) of valid stored entries."""
        out = set()
        for i, e in enumerate(self.entries):
            if self.valid[i] and e is not None:
                out.add((e.s2xlate, e.tag))
        return out
