"""Independent reference model for PMPChecker_9.

Source of truth: ``PMPChecker_9/component_spec.md`` (provided, SHA-256
35107764508be07d88ada1d34643508254fb10ccd1da4e06365ee07a52b306ec):
P-SAMPLE (sampling/hold), P-MATCH (matching/window/priority/defaults),
P-RESULT (decode/MMIO) and P-RESET (asynchronous hit clear, candidate/cmd
retention).  The model consumes only driven port inputs and maintained input
history; it never reads DUT internals or DUT outputs to form expected values.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

MASK48 = (1 << 48) - 1
ADDR46_MAX = (1 << 46) - 1
DEBUG_WINDOW_LO = 0x38020000
DEBUG_WINDOW_HI_EXCL = 0x38021000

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


def _validate_int(name: str, value: int, *, width: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value!r} does not fit in {width} bits")


validate_int = _validate_int


def _strict_entry_fields(kind: str, fields: tuple[str, ...], value) -> Mapping[str, int]:
    if not isinstance(value, Mapping):
        raise TypeError(
            f"{kind} table override must be {kind}Entry or mapping, "
            f"got {type(value).__name__}"
        )
    keys = set(value)
    unknown = sorted(keys - set(fields))
    missing = sorted(set(fields) - keys)
    if unknown or missing:
        raise ValueError(
            f"invalid {kind} entry fields: unknown={unknown}, missing={missing}"
        )
    return value


@dataclass(frozen=True)
class PMPEntry:
    cfg_l: int = 0
    cfg_a: int = 0
    cfg_x: int = 0
    cfg_w: int = 0
    cfg_r: int = 0
    addr: int = 0
    mask: int = 0

    def __post_init__(self) -> None:
        for name, width in (
            ("cfg_l", 1),
            ("cfg_a", 2),
            ("cfg_x", 1),
            ("cfg_w", 1),
            ("cfg_r", 1),
            ("addr", 46),
            ("mask", 48),
        ):
            _validate_int(f"PMPEntry.{name}", getattr(self, name), width=width)


@dataclass(frozen=True)
class PMAEntry:
    cfg_c: int = 0
    cfg_atomic: int = 0
    cfg_a: int = 0
    cfg_x: int = 0
    cfg_w: int = 0
    cfg_r: int = 0
    addr: int = 0
    mask: int = 0

    def __post_init__(self) -> None:
        for name, width in (
            ("cfg_c", 1),
            ("cfg_atomic", 1),
            ("cfg_a", 2),
            ("cfg_x", 1),
            ("cfg_w", 1),
            ("cfg_r", 1),
            ("addr", 46),
            ("mask", 48),
        ):
            _validate_int(f"PMAEntry.{name}", getattr(self, name), width=width)


def make_pmp_table(
    overrides: Mapping[int, PMPEntry | Mapping[str, int]] | None = None,
) -> tuple[PMPEntry, ...]:
    """Build an explicit 32-entry PMP table; unspecified entries are disabled."""
    if overrides is not None and not isinstance(overrides, Mapping):
        raise TypeError(f"PMP overrides must be a mapping, got {type(overrides).__name__}")
    table = [PMPEntry() for _ in range(32)]
    for index, value in (overrides or {}).items():
        if type(index) is not int or not 0 <= index < 32:
            raise ValueError(f"PMP index {index!r} out of range 0..31")
        if isinstance(value, PMPEntry):
            table[index] = value
        else:
            table[index] = PMPEntry(**_strict_entry_fields("PMP", PMP_FIELDS, value))
    return tuple(table)


def make_pma_table(
    overrides: Mapping[int, PMAEntry | Mapping[str, int]] | None = None,
) -> tuple[PMAEntry, ...]:
    """Build an explicit 32-entry PMA table; unspecified entries are disabled."""
    if overrides is not None and not isinstance(overrides, Mapping):
        raise TypeError(f"PMA overrides must be a mapping, got {type(overrides).__name__}")
    table = [PMAEntry() for _ in range(32)]
    for index, value in (overrides or {}).items():
        if type(index) is not int or not 0 <= index < 32:
            raise ValueError(f"PMA index {index!r} out of range 0..31")
        if isinstance(value, PMAEntry):
            table[index] = value
        else:
            table[index] = PMAEntry(**_strict_entry_fields("PMA", PMA_FIELDS, value))
    return tuple(table)


@dataclass(frozen=True)
class PMPCheckerQuery:
    addr: int
    cmd: int
    mode: int = 0
    debug: int = 0
    pmp: tuple[PMPEntry, ...] = tuple(PMPEntry() for _ in range(32))
    pma: tuple[PMAEntry, ...] = tuple(PMAEntry() for _ in range(32))

    def __post_init__(self) -> None:
        _validate_int("query.addr", self.addr, width=48)
        _validate_int("query.cmd", self.cmd, width=3)
        _validate_int("query.mode", self.mode, width=2)
        _validate_int("query.debug", self.debug, width=1)
        if len(self.pmp) != 32 or any(not isinstance(e, PMPEntry) for e in self.pmp):
            raise ValueError("query.pmp must contain exactly 32 PMPEntry values")
        if len(self.pma) != 32 or any(not isinstance(e, PMAEntry) for e in self.pma):
            raise ValueError("query.pma must contain exactly 32 PMAEntry values")


def boundary48(addr46: int) -> int:
    """Boundary B={addr[45:10],12'h0}; the low ten config address bits drop."""
    _validate_int("entry.addr", addr46, width=46)
    return ((addr46 >> 10) << 12) & MASK48


def _in_debug_window_block(addr: int, debug: int) -> bool:
    return DEBUG_WINDOW_LO <= addr < DEBUG_WINDOW_HI_EXCL and debug == 0


def _entry_matches(entries: tuple, index: int, addr: int) -> bool:
    entry = entries[index]
    mode = entry.cfg_a
    if mode == 0:
        return False
    if mode == 1:
        upper = boundary48(entry.addr)
        if index == 0:
            return addr < upper
        lower = boundary48(entries[index - 1].addr)
        return lower <= addr < upper
    if mode in (2, 3):
        bound = boundary48(entry.addr)
        compare_mask = (~entry.mask) & MASK48
        return (addr & compare_mask) == (bound & compare_mask)
    raise ValueError(f"invalid cfg_a={mode}")


def match_hits(entries: tuple, addr: int, debug: int) -> list[int]:
    """Return the 32 per-entry hit bits after window gating."""
    _validate_int("addr", addr, width=48)
    _validate_int("debug", debug, width=1)
    if _in_debug_window_block(addr, debug):
        return [0] * 32
    return [1 if _entry_matches(entries, i, addr) else 0 for i in range(32)]


def decode_permissions(
    *,
    cmd: int,
    R: int,
    W: int,
    X: int,
    T: int,
    C: int,
) -> dict[str, int]:
    """Decode the four response bits from merged permissions."""
    if cmd in (0, 7):
        ld = 1 - R
    elif cmd == 4:
        ld = (1 - R) | (1 - T)
    else:
        ld = 0
    if cmd == 1:
        st = 1 - W
    elif cmd == 5:
        st = (1 - W) | (1 - T)
    else:
        st = 0
    if cmd in (2, 6, 7):
        instr = 1 - X
    else:
        instr = 0
    return {
        "io_resp_ld": int(ld),
        "io_resp_st": int(st),
        "io_resp_instr": int(instr),
        "io_resp_mmio": int(1 - C),
    }


class PMPReferenceModel:
    """Stateful independent model of the sampled PMPChecker_9 snapshot."""

    def __init__(self) -> None:
        self.initialized = False
        self.pmp_hits = [0] * 32
        self.pma_hits = [0] * 32
        self.pmp_attrs = [(0, 0, 0)] * 32
        self.pma_attrs = [(0, 0, 0, 0, 0)] * 32
        self.pmp_default = (0, 0, 0)
        self.cmd = 0
        self.last_query: PMPCheckerQuery | None = None
        self.last_computed_pmp_hits = [0] * 32
        self.last_computed_pma_hits = [0] * 32

    def reset_async(self) -> None:
        """Clear both hit vectors; candidate attributes and cmd persist."""
        self.pmp_hits = [0] * 32
        self.pma_hits = [0] * 32

    def clock_edge(self, *, query: PMPCheckerQuery | None, reset: int) -> None:
        """Advance one rising edge with the inputs present at that edge."""
        _validate_int("reset", reset, width=1)
        if reset:
            self.reset_async()
        if query is None:
            return
        pmp_hits, pma_hits = self._compute_and_latch(query)
        self.initialized = True
        if not reset:
            self.pmp_hits = pmp_hits
            self.pma_hits = pma_hits
        else:
            self.pmp_hits = [0] * 32
            self.pma_hits = [0] * 32

    def _compute_and_latch(
        self, query: PMPCheckerQuery
    ) -> tuple[list[int], list[int]]:
        self.last_query = query
        pmp_hits = match_hits(query.pmp, query.addr, query.debug)
        pma_hits = match_hits(query.pma, query.addr, query.debug)
        self.last_computed_pmp_hits = pmp_hits
        self.last_computed_pma_hits = pma_hits

        mode_high = (query.mode >> 1) & 1
        pmp_attrs = []
        for entry in query.pmp:
            promote = 1 if (mode_high == 1 and entry.cfg_l == 0) else 0
            eff_x = entry.cfg_x | promote
            eff_w = entry.cfg_w | promote
            eff_r = entry.cfg_r | promote
            pmp_attrs.append((eff_x, eff_w, eff_r))
        self.pmp_attrs = pmp_attrs
        self.pmp_default = (mode_high, mode_high, mode_high)

        self.pma_attrs = [
            (e.cfg_c, e.cfg_atomic, e.cfg_x, e.cfg_w, e.cfg_r) for e in query.pma
        ]
        self.cmd = query.cmd
        return pmp_hits, pma_hits

    def _selected_indices(self) -> tuple[int | None, int | None]:
        pmp_index = next((i for i, hit in enumerate(self.pmp_hits) if hit), None)
        pma_index = next((i for i, hit in enumerate(self.pma_hits) if hit), None)
        return pmp_index, pma_index

    def expected_outputs(self) -> dict[str, int] | None:
        """Return the independent four-bit expectation, or None if cmd unknown."""
        if not self.initialized:
            return None
        pmp_index, pma_index = self._selected_indices()
        if pmp_index is None:
            pmp_x, pmp_w, pmp_r = self.pmp_default
        else:
            pmp_x, pmp_w, pmp_r = self.pmp_attrs[pmp_index]
        if pma_index is None:
            pma_c = pma_atomic = pma_x = pma_w = pma_r = 0
        else:
            pma_c, pma_atomic, pma_x, pma_w, pma_r = self.pma_attrs[pma_index]
        R = pmp_r & pma_r
        W = pmp_w & pma_w
        X = pmp_x & pma_x
        return decode_permissions(
            cmd=self.cmd, R=R, W=W, X=X, T=pma_atomic, C=pma_c
        )

    def last_match_classification(self) -> dict[str, int | str]:
        """Describe the last accepted query's persisted hit snapshot."""
        pmp_hit = 1 if any(self.pmp_hits) else 0
        pma_hit = 1 if any(self.pma_hits) else 0
        pmp_index, pma_index = self._selected_indices()
        if pmp_hit and pma_hit:
            table_hits = "both"
        elif pmp_hit:
            table_hits = "pmp_only"
        elif pma_hit:
            table_hits = "pma_only"
        else:
            table_hits = "none"
        pmp_lock = (
            self.last_query.pmp[pmp_index].cfg_l
            if pmp_hit and pmp_index is not None and self.last_query is not None
            else 0
        )
        pma_atomic = (
            self.last_query.pma[pma_index].cfg_atomic
            if pma_hit and pma_index is not None and self.last_query is not None
            else 0
        )
        return {
            "table_hits": table_hits,
            "pmp_hit": pmp_hit,
            "pmp_lock": pmp_lock,
            "pma_atomic": pma_atomic,
        }
