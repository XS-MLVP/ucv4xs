"""Independent reference model for PMPChecker.

Derived only from ``PMPChecker/component_spec.md`` (P-MATCH, P-RESP, timing)
and ``docs/spec/design/PMPChecker.md``.  Each table is scanned linearly by
index from the actual input values; the model never reads DUT outputs or
internal signals.
"""

from __future__ import annotations

from collections.abc import Mapping

PMP_COUNT = 32
PMA_COUNT = 32
ADDR_WIDTH = 48
MASK48 = (1 << ADDR_WIDTH) - 1
ENTRY_ADDR_WIDTH = 46
DEBUG_WINDOW_LOW = 0x38020000
DEBUG_WINDOW_HIGH = 0x38021000

PMP_FIELDS = ("cfg_l", "cfg_a", "cfg_x", "cfg_w", "cfg_r", "addr", "mask")
PMA_FIELDS = (
    "cfg_c",
    "cfg_atomic",
    "cfg_a",
    "cfg_x",
    "cfg_w",
    "cfg_r",
    "addr",
    "mask",
)
RESPONSE_FIELDS = ("ld", "st", "instr", "mmio", "atomic")


def _field(entry, name):
    if isinstance(entry, Mapping):
        return int(entry[name])
    return int(getattr(entry, name))


def entry_base(addr_field):
    """Return the 48-bit comparison base B = {addr[45:10], 12'h0}."""
    value = int(addr_field) & ((1 << ENTRY_ADDR_WIDTH) - 1)
    return (value >> 10) << 12


def in_debug_window(addr):
    return DEBUG_WINDOW_LOW <= int(addr) < DEBUG_WINDOW_HIGH


def window_blocks(addr, debug):
    return int(debug) == 0 and in_debug_window(addr)


def entry_matches(addr, entries, index):
    addr = int(addr)
    entry = entries[index]
    cfg_a = _field(entry, "cfg_a") & 0x3
    if cfg_a == 0:
        return False
    base = entry_base(_field(entry, "addr"))
    if cfg_a == 1:
        lower = 0 if index == 0 else entry_base(_field(entries[index - 1], "addr"))
        return lower <= addr < base
    mask = _field(entry, "mask") & MASK48
    compared = MASK48 ^ mask
    return (addr & compared) == (base & compared)


def candidate_indices(addr, entries):
    return [i for i in range(len(entries)) if entry_matches(addr, entries, i)]


def select_index(addr, debug, entries):
    if window_blocks(addr, debug):
        return None
    for index in candidate_indices(addr, entries):
        return index
    return None


def compute_state(mode, debug, pmp_entries, pma_entries, addr, cmd):
    """Compute selection, effective permissions and response from inputs."""
    addr = int(addr)
    cmd = int(cmd) & 0x7
    mode = int(mode) & 0x3
    debug = int(debug) & 0x1
    H = (mode >> 1) & 1
    blocked = window_blocks(addr, debug)
    pmp_hits = [] if blocked else candidate_indices(addr, pmp_entries)
    pma_hits = [] if blocked else candidate_indices(addr, pma_entries)
    pmp_index = pmp_hits[0] if pmp_hits else None
    pma_index = pma_hits[0] if pma_hits else None

    if pmp_index is None:
        r_pmp = w_pmp = x_pmp = H
    else:
        entry = pmp_entries[pmp_index]
        bypass = H & (1 - (_field(entry, "cfg_l") & 1))
        r_pmp = (_field(entry, "cfg_r") & 1) | bypass
        w_pmp = (_field(entry, "cfg_w") & 1) | bypass
        x_pmp = (_field(entry, "cfg_x") & 1) | bypass

    if pma_index is None:
        pma_r = pma_w = pma_x = pma_c = pma_t = 0
    else:
        entry = pma_entries[pma_index]
        pma_r = _field(entry, "cfg_r") & 1
        pma_w = _field(entry, "cfg_w") & 1
        pma_x = _field(entry, "cfg_x") & 1
        pma_c = _field(entry, "cfg_c") & 1
        pma_t = _field(entry, "cfg_atomic") & 1

    R = r_pmp & pma_r
    W = w_pmp & pma_w
    X = x_pmp & pma_x
    C = pma_c
    T = pma_t

    ld = st = instr = 0
    if cmd == 0:
        ld = 1 - R
    elif cmd == 1:
        st = 1 - W
    elif cmd in (2, 6):
        instr = 1 - X
    elif cmd == 3:
        pass
    elif cmd == 4:
        ld = int((R == 0) or (T == 0))
    elif cmd == 5:
        st = int((W == 0) or (T == 0))
    elif cmd == 7:
        ld = 1 - R
        instr = 1 - X

    response = {
        "ld": ld,
        "st": st,
        "instr": instr,
        "mmio": 1 - C,
        "atomic": T,
    }
    return {
        "mode": mode,
        "debug": debug,
        "H": H,
        "window_blocked": blocked,
        "pmp_hits": pmp_hits,
        "pma_hits": pma_hits,
        "pmp_index": pmp_index,
        "pma_index": pma_index,
        "r_pmp": r_pmp,
        "w_pmp": w_pmp,
        "x_pmp": x_pmp,
        "pma_r": pma_r,
        "pma_w": pma_w,
        "pma_x": pma_x,
        "pma_c": pma_c,
        "pma_t": pma_t,
        "R": R,
        "W": W,
        "X": X,
        "C": C,
        "T": T,
        "response": response,
    }


def expected_response(mode, debug, pmp_entries, pma_entries, addr, cmd):
    """Return the five expected response bits for one stable input group."""
    return compute_state(
        mode, debug, pmp_entries, pma_entries, addr, cmd
    )["response"]
