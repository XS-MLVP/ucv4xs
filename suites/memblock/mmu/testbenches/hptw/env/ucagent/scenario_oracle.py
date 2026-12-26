"""Independent reference models for HPTW scenario verification.

Every expected value here is derived from HPTW/component_spec.md (P-WALK,
P-BITMAP, P-RETURN and appendix B) and the configured legal inputs.  The
models never read DUT internal state or DUT outputs.
"""

from __future__ import annotations

PPN_MASK = (1 << 36) - 1
ADDR_MASK = (1 << 48) - 1

LEAF_PERM_BITS = 0xD3  # D=1, A=1, U=1, R=1, V=1


def pte_fields(pte: int) -> dict:
    return {
        "n": (pte >> 63) & 1,
        "pbmt": (pte >> 61) & 3,
        "reserved": (pte >> 54) & 0x7F,
        "ppn_high": (pte >> 46) & 0xFF,
        "ppn": (pte >> 10) & PPN_MASK,
        "d": (pte >> 7) & 1,
        "a": (pte >> 6) & 1,
        "u": (pte >> 4) & 1,
        "x": (pte >> 3) & 1,
        "w": (pte >> 2) & 1,
        "r": (pte >> 1) & 1,
        "v": pte & 1,
    }


def make_leaf_pte(ppn: int, perm_bits: int = LEAF_PERM_BITS) -> int:
    return ((ppn & PPN_MASK) << 10) | perm_bits


def make_pointer_pte(ppn: int) -> int:
    return ((ppn & PPN_MASK) << 10) | 1


def aligned_ppn(level: int, base: int) -> int:
    masks = {0: 0, 1: 0x1FF, 2: 0x3FFFF, 3: 0x7FFFFFF}
    return (base & PPN_MASK) & ~masks[level]


def mode9_root_address(cfg, gvpn: int) -> int:
    root_ppn = cfg.hgatp_ppn & PPN_MASK
    g_high = (gvpn >> 27) & 0x7FF
    return ((root_ppn << 12) | (g_high << 3)) & ADDR_MASK


def non9_root_address(cfg, gvpn: int) -> int:
    root_ppn = cfg.hgatp_ppn & PPN_MASK
    g_high = (gvpn >> 18) & 0x7FF
    return ((root_ppn << 12) | (g_high << 3)) & ADDR_MASK


def root_address(cfg, gvpn: int, mode9: bool) -> int:
    if mode9:
        return mode9_root_address(cfg, gvpn)
    return non9_root_address(cfg, gvpn)


def nonroot_address(base_ppn: int, gvpn: int, level: int) -> int:
    index = (gvpn >> (9 * level)) & 0x1FF
    return (((base_ppn & PPN_MASK) << 12) | (index << 3)) & ADDR_MASK


def start_level(cfg, request) -> int:
    if request.l1Hit:
        return 0
    if request.l2Hit:
        return 1
    if cfg.hgatp_mode == 9:
        return 2 if request.l3Hit else 3
    return 2


def hit_for_af_level(af_level: int, mode9: bool, request) -> int:
    if mode9:
        if af_level == 2:
            return request.l3Hit
        if af_level == 1:
            return request.l2Hit
        return request.l1Hit
    if af_level == 1:
        return request.l2Hit
    return request.l1Hit


def walk_address(cfg, request, af_level: int, query_level: int, pte_ppn: int) -> int:
    mode9 = cfg.hgatp_mode == 9
    if (mode9 and af_level == 3) or ((not mode9) and af_level == 2):
        return root_address(cfg, request.gvpn, mode9)
    hit = hit_for_af_level(af_level, mode9, request)
    base = request.ppn if hit else pte_ppn
    return nonroot_address(base, request.gvpn, query_level)


def classify_pte(cfg, pte: int, level: int, bitmap_failed: int = 0) -> dict:
    f = pte_fields(pte)
    v = bool(f["v"])
    rwx = bool(f["r"] or f["w"] or f["x"])
    is_leaf = bool(v and rwx)
    is_pointer = bool(v and not rwx)
    bitmap_enable = bool(cfg.mbmc_BME and not cfg.mbmc_CMODE)

    page_fault = bool(f["reserved"] != 0)
    page_fault |= f["pbmt"] == 3
    page_fault |= bool((not cfg.mPBMTE) and f["pbmt"] != 0)
    if is_pointer:
        page_fault |= bool(f["u"] or f["a"] or f["d"] or f["n"] or f["pbmt"] != 0)
    else:
        page_fault |= not v
        page_fault |= bool((not f["r"]) and f["w"])
        page_fault |= not bool(f["u"])
        page_fault |= bool(f["n"] and (f["ppn"] & 0xF) != 0x8)
        page_fault |= not bool(f["a"])
        if is_leaf:
            aligned = True
            if level == 1:
                aligned = (f["ppn"] & 0x1FF) == 0
            elif level == 2:
                aligned = (f["ppn"] & 0x3FFFF) == 0
            elif level == 3:
                aligned = (f["ppn"] & 0x7FFFFFF) == 0
            page_fault |= not aligned
    if (not is_leaf) and level == 0:
        page_fault = True

    ppn_af = bool(v and f["ppn_high"] != 0) or bool(bitmap_enable and bitmap_failed)
    find_pte = bool(is_leaf or ppn_af or page_fault)
    continue_walk = bool(is_pointer and not page_fault and not ppn_af)
    return {
        "fields": f,
        "is_leaf": is_leaf,
        "is_pointer": is_pointer,
        "page_fault": bool(page_fault),
        "ppn_af": bool(ppn_af),
        "find_pte": find_pte,
        "continue_walk": continue_walk,
    }


def expected_response(
    cfg,
    request,
    pte: int,
    level: int,
    af_level: int,
    *,
    pmp_denied: bool = False,
    bitmap_failed: int = 0,
) -> dict:
    f = pte_fields(pte)
    cls = classify_pte(cfg, pte, level, bitmap_failed)
    if pmp_denied:
        return {
            "tag": request.gvpn,
            "vmid": cfg.hgatp_vmid & 0x3FFF,
            "n": 0,
            "pbmt": 0,
            "ppn": 0,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": 0,
            "level": af_level,
            "gpf": 0,
            "gaf": 1,
            "id": request.id,
        }
    if cls["page_fault"]:
        gpf, gaf = 1, 0
        ppn = f["ppn"]
        pbmt = f["pbmt"]
        n = 1 if (f["n"] and (f["ppn"] & 0xF) == 0x8 and level == 0) else 0
        perms = (f["d"], f["a"], f["x"], f["w"], f["r"])
    elif cls["ppn_af"]:
        gpf, gaf = 0, 1
        ppn = pbmt = n = 0
        perms = (0, 0, 0, 0, 0)
    else:
        gpf, gaf = 0, 0
        ppn = f["ppn"]
        pbmt = f["pbmt"]
        n = 1 if (f["n"] and (f["ppn"] & 0xF) == 0x8 and level == 0) else 0
        perms = (f["d"], f["a"], f["x"], f["w"], f["r"])
    d, a, x, w, r = perms
    return {
        "tag": request.gvpn,
        "vmid": cfg.hgatp_vmid & 0x3FFF,
        "n": n,
        "pbmt": pbmt,
        "ppn": ppn,
        "perm_d": d,
        "perm_a": a,
        "perm_x": x,
        "perm_w": w,
        "perm_r": r,
        "level": level,
        "gpf": gpf,
        "gaf": gaf,
        "id": request.id,
    }


def expected_gaf_response(cfg, request, af_level: int) -> dict:
    return {
        "tag": request.gvpn,
        "vmid": cfg.hgatp_vmid & 0x3FFF,
        "n": 0,
        "pbmt": 0,
        "ppn": 0,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 0,
        "level": af_level,
        "gpf": 0,
        "gaf": 1,
        "id": request.id,
    }


def model_walk(cfg, request, ptes):
    """Model the normal walk for a given ordered list of D PTE values.

    Returns (start, steps).  Each step carries the protection-sample address
    (af_level decremented, old query level) and the M-handshake address
    (af_level decremented, new query level).
    """
    start = start_level(cfg, request)
    level = start
    af_level = start
    pte_ppn = 0
    prev_level = None
    steps = []
    for index, pte in enumerate(ptes):
        prot_level = level if index == 0 else prev_level
        prot_addr = walk_address(cfg, request, af_level, prot_level, pte_ppn)
        m_addr = walk_address(cfg, request, af_level, level, pte_ppn)
        cls = classify_pte(cfg, pte, level, bitmap_failed=0)
        steps.append(
            {
                "index": index,
                "af_level": af_level,
                "m_level": level,
                "prot_level": prot_level,
                "pte_ppn_base": pte_ppn,
                "prot_addr": prot_addr,
                "m_addr": m_addr,
                "pte": pte,
                "cls": cls,
            }
        )
        if not cls["continue_walk"]:
            if index != len(ptes) - 1:
                raise AssertionError("model walk terminated before the last PTE")
            break
        if index == len(ptes) - 1:
            raise AssertionError("model walk did not terminate")
        prev_level = level
        af_level = (af_level - 1) & 3
        level = (level - 1) & 3
        pte_ppn = (pte >> 10) & PPN_MASK
    return start, steps


def walk_read_map(steps, ptes) -> dict:
    read_map = {}
    for step, pte in zip(steps, ptes):
        addr = step["m_addr"]
        if addr in read_map and read_map[addr] != pte:
            raise AssertionError(f"duplicate walk address {addr:#x} with different PTE")
        read_map[addr] = pte
    return read_map
