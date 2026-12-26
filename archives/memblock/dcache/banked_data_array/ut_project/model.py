"""Independent candidate model and properties for BankedDataArray.

Basis for every rule below is inferred/open from
`ut_project/docs/spec/design/BankedDataArray.md` and
`ut_project/docs/spec/verification/BankedDataArray.md` (derive mode: no
independently signed contract exists yet).  The model never reads DUT
internals or DUT outputs to build expected values: it is updated only from
accepted input transactions decoded from the immutable per-edge port snapshot.

O-ROW: 256 set x 4 way x 32 bank x 16-bit row storage.
O-TIMING: write sampled at valid beat, committed at the next rising edge;
          read accepted at valid&&ready with response visible next beat.
O-CONFLICT: read-read overlap/set-different slow, read-line overlap/set-diff,
          previous-beat write mask blocking current read/readline ready.
O-ECC: clean rows written through the encoded write path have zero error
       flags; an independent extended-Hamming SECDED encoder/decoder is kept
       for algorithm self-check and future error-injection work.  The exact
       DUT bit ordering of its hidden 22-bit code is not observable without an
       injection port (OBS-RAW-DATA/OBS-LOAD-ECC/OBS-READLINE-ECC open), so
       active clean-row checks only assert the observable zero-flag contract.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from transactions import (
    ADDR_MASK,
    BANK_MASK_ALL,
    DATA_MASK,
    NUM_BANKS,
    NUM_SETS,
    NUM_WAYS,
    ReadRequest,
    ReadlineRequest,
    WriteRequest,
    one_hot_way,
)

# ---------------------------------------------------------------------------
# O-ROW address/window helpers (candidate formulas, basis inferred/open)
# ---------------------------------------------------------------------------

def set_index(addr: int) -> int:
    """Candidate 8-bit set formula: {XOR(addr[47:12] pairs), addr[11:6]}."""
    addr &= ADDR_MASK
    xor_pair = 0
    for high in range(13, 48, 2):
        xor_pair ^= (addr >> high) & 0x3
    return ((xor_pair & 0x3) << 6) | ((addr >> 6) & 0x3F)


def bank_base(addr: int) -> int:
    return ((addr >> 4) & 0x3) * 8


def bank_of(addr: int) -> int:
    """Candidate bank index addr[5:1] (byte select addr[0] ignored)."""
    return (addr >> 1) & 0x1F


# ---------------------------------------------------------------------------
# Independent extended-Hamming (22,16) SECDED model for algorithm self-check.
# The observable DUT contract for clean rows only depends on encode/decode
# consistency; exact hidden parity positions are open (see module docstring).
# ---------------------------------------------------------------------------

_HAMMING_POSITIONS = tuple(
    pos for pos in range(1, 22) if pos not in (1, 2, 4, 8, 16)
)  # 16 data positions
_PARITY_POSITIONS = (1, 2, 4, 8, 16)


def secded_encode(data: int) -> int:
    """Encode 16-bit data into a 6-bit parity vector (5 Hamming + overall)."""
    data &= DATA_MASK
    bits = [0] * 23  # positions 1..22
    for index, pos in enumerate(_HAMMING_POSITIONS):
        bits[pos] = (data >> index) & 1
    for pos in _PARITY_POSITIONS:
        parity = 0
        for check in range(1, 22):
            if check & pos:
                parity ^= bits[check]
        bits[pos] = parity
    overall = 0
    for pos in range(1, 22):
        overall ^= bits[pos]
    bits[22] = overall
    parity_vector = 0
    for bit_index, pos in enumerate(_PARITY_POSITIONS):
        parity_vector |= bits[pos] << bit_index
    parity_vector |= bits[22] << 5
    return parity_vector & 0x3F


def secded_decode(data: int, parity: int) -> tuple[int, str, int]:
    """Decode one 16-bit data word plus 6-bit parity.

    Returns (corrected_data, status, syndrome) where status is one of
    'clean', 'correctable', 'uncorrectable'.  Independent standard SECDED
    behavior, not a copy of the DUT implementation.
    """
    data &= DATA_MASK
    parity &= 0x3F
    bits = [0] * 23
    for index, pos in enumerate(_HAMMING_POSITIONS):
        bits[pos] = (data >> index) & 1
    for bit_index, pos in enumerate(_PARITY_POSITIONS):
        bits[pos] = (parity >> bit_index) & 1
    bits[22] = (parity >> 5) & 1
    syndrome = 0
    for bit_index, pos in enumerate(_PARITY_POSITIONS):
        parity_check = 0
        for check in range(1, 22):
            if check & pos:
                parity_check ^= bits[check]
        if parity_check:
            syndrome |= 1 << bit_index
    overall = 0
    for pos in range(1, 23):
        overall ^= bits[pos]
    if syndrome == 0 and overall == 0:
        status = "clean"
    elif syndrome != 0 and overall == 1:
        status = "correctable"
        if 1 <= syndrome <= 21:
            bits[syndrome] ^= 1
    elif syndrome == 0 and overall == 1:
        status = "correctable"
    else:
        status = "uncorrectable"
    corrected = 0
    for index, pos in enumerate(_HAMMING_POSITIONS):
        corrected |= bits[pos] << index
    return corrected, status, syndrome


# ---------------------------------------------------------------------------
# O-ROW storage model
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SlotExpectation:
    slot: int
    bank: int
    selected: bool
    expected: Optional[int]
    primed: bool


@dataclass(frozen=True)
class LineExpectation:
    bank: int
    selected: bool
    expected: Optional[int]
    primed: bool


class BankedDataArrayModel:
    """Independent row storage plus transaction-derived expected values."""

    def __init__(self) -> None:
        # (set, way, bank) -> 16-bit data; absence means unprimed/unknown.
        self._rows: dict[tuple[int, int, int], int] = {}

    def clear(self) -> None:
        self._rows.clear()

    def rows(self) -> dict[tuple[int, int, int], int]:
        return dict(self._rows)

    def write_row(self, set_i: int, way: int, bank: int, data: int) -> None:
        self._rows[(set_i & 0xFF, way & 0x3, bank & 0x1F)] = data & DATA_MASK

    def read_row(self, set_i: int, way: int, bank: int) -> Optional[int]:
        return self._rows.get((set_i & 0xFF, way & 0x3, bank & 0x1F))

    def is_primed(self, set_i: int, way: int, bank: int) -> bool:
        return (set_i & 0xFF, way & 0x3, bank & 0x1F) in self._rows

    # -- write expected update ------------------------------------------------
    def write_updates(self, request: WriteRequest) -> list[tuple[int, int, int, int]]:
        """Return (bank, set, way, data) entries that commit for this request."""
        updates: list[tuple[int, int, int, int]] = []
        if not request.valid:
            return updates
        for bank in range(NUM_BANKS):
            if not (request.wmask >> bank) & 1:
                continue
            if not (request.dup_valid >> bank) & 1:
                continue
            way = one_hot_way(request.way_en[bank], allow_zero=True)
            if way is None:
                continue
            set_i = set_index(request.addr[bank])
            updates.append((bank, set_i, way, request.data[bank] & DATA_MASK))
        return updates

    def apply_write(self, request: WriteRequest) -> list[tuple[int, int, int, int]]:
        updates = self.write_updates(request)
        for bank, set_i, way, data in updates:
            self.write_row(set_i, way, bank, data)
        return updates

    # -- read expected window -------------------------------------------------
    def read_window(self, request: ReadRequest) -> list[SlotExpectation]:
        base = bank_base(request.addr)
        way = request.way
        result: list[SlotExpectation] = []
        for slot in range(8):
            bank = base + slot
            selected = bool(request.bank_mask & (1 << bank))
            if not selected:
                result.append(SlotExpectation(slot, bank, False, None, False))
                continue
            # bank 0..15 use addr_dup set; bank 16..31 use addr set.
            effective_addr = request.addr_dup if bank < 16 else request.addr
            set_i = set_index(effective_addr)
            expected = self.read_row(set_i, way, bank)
            result.append(
                SlotExpectation(
                    slot, bank, True, expected, expected is not None
                )
            )
        return result

    def readline(self, request: ReadlineRequest) -> list[LineExpectation]:
        set_i = set_index(request.addr)
        result: list[LineExpectation] = []
        for bank in range(NUM_BANKS):
            selected = bool(request.rmask & (1 << bank))
            if not selected:
                result.append(LineExpectation(bank, False, None, False))
                continue
            expected = self.read_row(set_i, request.way, bank)
            result.append(
                LineExpectation(bank, True, expected, expected is not None)
            )
        return result


# ---------------------------------------------------------------------------
# O-TIMING / O-CONFLICT properties (candidate rules from the design spec)
# ---------------------------------------------------------------------------

def read_ready_expected(
    prev_write_valid: bool, prev_write_mask: int, bank_mask: int, valid: bool
) -> bool:
    if not valid:
        return True
    conflict = bool(prev_write_valid) and bool(prev_write_mask & bank_mask & BANK_MASK_ALL)
    return not conflict


def readline_ready_expected(
    prev_write_valid: bool, prev_write_mask: int, rmask: int, valid: bool
) -> bool:
    if not valid:
        return True
    conflict = bool(prev_write_valid) and bool(prev_write_mask & rmask & BANK_MASK_ALL)
    return not conflict


class OpenSemanticsError(RuntimeError):
    """Raised when a candidate rule is not independently defined (deferred/open)."""


@dataclass(frozen=True)
class ConflictResult:
    pattern: str
    rr_conflict_ports: tuple[bool, bool, bool]
    rr_loser_ports: tuple[bool, bool, bool]
    line_conflict_ports: tuple[bool, bool, bool]


def conflict_expectation(
    read_requests: list[Optional[ReadRequest]],
    readline_request: Optional[ReadlineRequest],
    *,
    allow_open: bool = True,
) -> ConflictResult:
    """Compute candidate same-cycle conflict outcomes from request inputs.

    Read-read conflict: two valid ports, intersecting bankMask, different
    set_addrs(addr).  Winner follows the documented smallest-lqIdx rule only
    when lqIdx flags agree and values are distinct; otherwise the ordering is
    open (S-CONFLICT-RR-TIE) and an OpenSemanticsError is raised (or open
    ports are left unclassified when allow_open=True).
    """
    active = [
        req for req in read_requests if req is not None
    ]
    valid_ports = [req for req in active]
    conflict_ports = [False, False, False]
    # Determine raw pairwise conflicts using valid + bankMask overlap + set diff.
    pair_conflict: list[tuple[int, int]] = []
    for i in range(3):
        for j in range(i + 1, 3):
            a = read_requests[i]
            b = read_requests[j]
            if a is None or b is None:
                continue
            overlap = a.bank_mask & b.bank_mask
            if overlap and set_index(a.addr) != set_index(b.addr):
                pair_conflict.append((i, j))
                conflict_ports[i] = True
                conflict_ports[j] = True
    # Winner/loser among conflicting ports per documented order.
    loser_ports = [False, False, False]
    if conflict_ports[0] or conflict_ports[1] or conflict_ports[2]:
        conflicting = [read_requests[i] for i in range(3) if conflict_ports[i] and read_requests[i] is not None]
        flags = {req.lqidx_flag for req in conflicting}
        values = [req.lqidx_value for req in conflicting]
        if len(flags) > 1 or len(set(values)) != len(values):
            # flag XOR/value comparison vs smallest-value rule is open
            if not allow_open:
                raise OpenSemanticsError(
                    "read-read lqIdx ordering is open for differing flags or tied values"
                )
            # classify conflict existence but not loser identity
        else:
            winner = min(
                (read_requests[i] for i in range(3) if conflict_ports[i] and read_requests[i] is not None),
                key=lambda req: (req.lqidx_value, req.port),
            )
            for i in range(3):
                if conflict_ports[i] and read_requests[i] is not winner:
                    loser_ports[i] = True
    # Read-line conflict per port: readline valid, rmask&bankMask overlap,
    # set_addrs(read.addr) != line_set_addr(readline.addr).
    line_ports = [False, False, False]
    if readline_request is not None and readline_request.rmask:
        line_set = set_index(readline_request.addr)
        for i in range(3):
            req = read_requests[i]
            if req is None:
                continue
            if (req.bank_mask & readline_request.rmask) and set_index(req.addr) != line_set:
                line_ports[i] = True
    # Classify rr pattern for coverage (no_overlap/same_set/single_port/conflict).
    active_count = sum(1 for req in read_requests if req is not None)
    any_overlap = False
    any_same_set = False
    for i in range(3):
        for j in range(i + 1, 3):
            a = read_requests[i]
            b = read_requests[j]
            if a is None or b is None:
                continue
            if a.bank_mask & b.bank_mask:
                any_overlap = True
                if set_index(a.addr) == set_index(b.addr):
                    any_same_set = True
    if any(conflict_ports):
        pattern = "conflict_two_port" if sum(conflict_ports) == 2 else "conflict_three_port"
    elif active_count <= 1:
        pattern = "single_port"
    elif any_same_set and any_overlap:
        pattern = "same_set"
    else:
        pattern = "no_overlap"
    return ConflictResult(
        pattern=pattern,
        rr_conflict_ports=(conflict_ports[0], conflict_ports[1], conflict_ports[2]),
        rr_loser_ports=(loser_ports[0], loser_ports[1], loser_ports[2]),
        line_conflict_ports=(line_ports[0], line_ports[1], line_ports[2]),
    )
