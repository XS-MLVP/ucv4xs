"""Immutable transactions and legal-domain validation for BankedDataArray.

The field layout follows the real exported ports bound in `env/bundle.py` and
the candidate contracts in `ut_project/docs/spec/design/BankedDataArray.md`.
Illegal encodings (out-of-range width, multi-hot way_en, wrong tuple length)
are rejected at the constructor boundary instead of being truncated or padded.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

NUM_BANKS = 32
NUM_SETS = 256
NUM_WAYS = 4
NUM_READ_PORTS = 3
NUM_SLOTS = 8
ADDR_WIDTH = 48
DATA_WIDTH = 16
LQIDX_VALUE_WIDTH = 7
ADDR_MASK = (1 << ADDR_WIDTH) - 1
DATA_MASK = (1 << DATA_WIDTH) - 1
BANK_MASK_ALL = (1 << NUM_BANKS) - 1


def check_int(name: str, value: Any, low: int, high: int) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if value < low or value > high:
        raise ValueError(f"{name}={value} outside [{low}, {high}]")
    return value


def one_hot_way(way_en: int, *, allow_zero: bool = False) -> int | None:
    """Return way index for a single-hot 4-bit way_en, None for zero."""
    check_int("way_en", way_en, 0, (1 << NUM_WAYS) - 1)
    if way_en == 0:
        if allow_zero:
            return None
        raise ValueError("way_en must be single-hot non-zero for an active request")
    if way_en & (way_en - 1):
        raise ValueError(f"way_en={way_en:#x} is multi-hot; legal active domain is single-hot")
    return way_en.bit_length() - 1


def way_en_for(way: int) -> int:
    check_int("way", way, 0, NUM_WAYS - 1)
    return 1 << way


def low_addr(set_index: int, byte_sel: int = 0) -> int:
    """Low-address encoding: addr[47:12]=0, set=addr[11:6], byte=addr[0].

    The active low-address scope keeps addr_dup == addr so the inferred set
    hash on addr[47:12] is zero and the candidate set is addr[11:6].
    """
    check_int("set_index", set_index, 0, 0x3F)
    check_int("byte_sel", byte_sel, 0, 1)
    return ((set_index & 0x3F) << 6) | byte_sel


@dataclass(frozen=True)
class ReadRequest:
    """One load read-port request for port 0..2.

    Every protocol field is required: a missing or unknown keyword argument is
    rejected by the constructor boundary instead of being silently zero-filled.
    """

    port: int
    addr: int
    addr_dup: int
    way_en: int
    bank_mask: int
    lqidx_flag: int
    lqidx_value: int

    def __post_init__(self) -> None:
        check_int("port", self.port, 0, NUM_READ_PORTS - 1)
        check_int("addr", self.addr, 0, ADDR_MASK)
        check_int("addr_dup", self.addr_dup, 0, ADDR_MASK)
        one_hot_way(self.way_en)
        check_int("bank_mask", self.bank_mask, 0, BANK_MASK_ALL)
        check_int("lqidx_flag", self.lqidx_flag, 0, 1)
        check_int("lqidx_value", self.lqidx_value, 0, (1 << LQIDX_VALUE_WIDTH) - 1)

    @property
    def way(self) -> int:
        way = one_hot_way(self.way_en)
        assert way is not None
        return way

    @property
    def bank_base(self) -> int:
        return ((self.addr >> 4) & 0x3) * 8

    def window_banks(self) -> list[tuple[int, int, bool]]:
        """Return (slot, absolute bank, selected_by_mask) for the 8-slot window."""
        base = self.bank_base
        return [
            (slot, base + slot, bool(self.bank_mask & (1 << (base + slot))))
            for slot in range(NUM_SLOTS)
        ]


@dataclass(frozen=True)
class WriteRequest:
    """One main-write beat plus all 32 per-bank write_dup controls.

    `dup_valid` is a 32-bit mask where bit i is io_write_dup_i_valid.
    `way_en`, `addr` and `data` are length-32 tuples indexed by bank.
    `valid=False` models a main-write idle beat (the duplicate control inputs
    may still be present; the DUT captures dup regs but writes nothing).
    """

    wmask: int
    data: tuple[int, ...]
    dup_valid: int
    way_en: tuple[int, ...]
    addr: tuple[int, ...]
    valid: bool

    def __post_init__(self) -> None:
        if type(self.valid) is not bool:
            raise TypeError("valid must be bool")
        check_int("wmask", self.wmask, 0, BANK_MASK_ALL)
        check_int("dup_valid", self.dup_valid, 0, BANK_MASK_ALL)
        for name in ("data", "way_en", "addr"):
            value = getattr(self, name)
            if not isinstance(value, tuple) or len(value) != NUM_BANKS:
                raise ValueError(f"{name} must be a tuple of {NUM_BANKS} entries")
        for bank in range(NUM_BANKS):
            check_int(f"data[{bank}]", self.data[bank], 0, DATA_MASK)
            one_hot_way(self.way_en[bank], allow_zero=True)
            check_int(f"addr[{bank}]", self.addr[bank], 0, ADDR_MASK)

    def selected_banks(self) -> list[int]:
        """Banks that actually commit when valid=1 (wmask & dup_valid & way_en)."""
        if not self.valid:
            return []
        result = []
        for bank in range(NUM_BANKS):
            if not (self.wmask >> bank) & 1:
                continue
            if not (self.dup_valid >> bank) & 1:
                continue
            if self.way_en[bank] == 0:
                continue
            result.append(bank)
        return result

    @classmethod
    def single_bank(
        cls,
        bank: int,
        addr: int,
        way: int,
        data: int,
        *,
        valid: bool = True,
    ) -> "WriteRequest":
        """Convenience constructor for one (bank, way, addr) row write."""
        check_int("bank", bank, 0, NUM_BANKS - 1)
        check_int("addr", addr, 0, ADDR_MASK)
        check_int("data", data, 0, DATA_MASK)
        way_en = [0] * NUM_BANKS
        addr_vec = [0] * NUM_BANKS
        data_vec = [0] * NUM_BANKS
        way_en[bank] = way_en_for(way)
        addr_vec[bank] = addr
        data_vec[bank] = data
        return cls(
            wmask=1 << bank,
            data=tuple(data_vec),
            dup_valid=1 << bank,
            way_en=tuple(way_en),
            addr=tuple(addr_vec),
            valid=valid,
        )

    @classmethod
    def multi_bank(
        cls,
        entries: dict[int, tuple[int, int, int]],
        *,
        wmask: int | None = None,
        dup_valid: int | None = None,
        valid: bool = True,
    ) -> "WriteRequest":
        """Construct a write from {bank: (addr, way, data)} entries.

        `wmask` and `dup_valid` default to the bank set of entries; callers can
        override them to exercise gate combinations with unselected banks.
        """
        way_en = [0] * NUM_BANKS
        addr_vec = [0] * NUM_BANKS
        data_vec = [0] * NUM_BANKS
        entry_mask = 0
        for bank, (addr, way, data) in entries.items():
            check_int("bank", bank, 0, NUM_BANKS - 1)
            check_int("addr", addr, 0, ADDR_MASK)
            check_int("data", data, 0, DATA_MASK)
            way_en[bank] = way_en_for(way)
            addr_vec[bank] = addr
            data_vec[bank] = data
            entry_mask |= 1 << bank
        return cls(
            wmask=entry_mask if wmask is None else wmask,
            data=tuple(data_vec),
            dup_valid=entry_mask if dup_valid is None else dup_valid,
            way_en=tuple(way_en),
            addr=tuple(addr_vec),
            valid=valid,
        )


@dataclass(frozen=True)
class ReadlineRequest:
    """One whole-line read request (2-bit way index, absolute bank rmask)."""

    addr: int
    rmask: int
    way: int

    def __post_init__(self) -> None:
        check_int("addr", self.addr, 0, ADDR_MASK)
        check_int("rmask", self.rmask, 0, BANK_MASK_ALL)
        check_int("way", self.way, 0, NUM_WAYS - 1)


@dataclass(frozen=True)
class ReadlineControl:
    """Readline control beat (can_go/stall/can_resp) applied at one rising edge."""

    can_go: bool = False
    stall: bool = False
    can_resp: bool = False

    def __post_init__(self) -> None:
        for name in ("can_go", "stall", "can_resp"):
            if type(getattr(self, name)) is not bool:
                raise TypeError(f"{name} must be bool")


@dataclass(frozen=True)
class ReadResponse:
    """Observed 8-slot load response snapshot for one port."""

    port: int
    slots: tuple[int, ...]

    def __post_init__(self) -> None:
        check_int("port", self.port, 0, NUM_READ_PORTS - 1)
        if len(self.slots) != NUM_SLOTS:
            raise ValueError(f"slots must have {NUM_SLOTS} entries")
        for slot in range(NUM_SLOTS):
            check_int(f"slots[{slot}]", self.slots[slot], 0, DATA_MASK)


@dataclass(frozen=True)
class ReadlineResponse:
    """Observed whole-line response snapshot."""

    raw_data: tuple[int, ...]
    error_mask: tuple[int, ...]
    correctable: tuple[int, ...]
    uncorrectable: tuple[int, ...]

    def __post_init__(self) -> None:
        for name in ("raw_data", "error_mask", "correctable", "uncorrectable"):
            if len(getattr(self, name)) != NUM_BANKS:
                raise ValueError(f"{name} must have {NUM_BANKS} entries")
        for bank in range(NUM_BANKS):
            check_int(f"raw_data[{bank}]", self.raw_data[bank], 0, DATA_MASK)
            check_int(f"error_mask[{bank}]", self.error_mask[bank], 0, BANK_MASK_ALL)
            check_int(f"correctable[{bank}]", self.correctable[bank], 0, BANK_MASK_ALL)
            check_int(
                f"uncorrectable[{bank}]", self.uncorrectable[bank], 0, BANK_MASK_ALL
            )


@dataclass(frozen=True)
class WriteOutcome:
    """Result of one write API call.

    Separates the emitted valid beat ("valid") from commit settlement
    ("committed"): the DUT has no write-ready port, so emission is acceptance,
    while commit is observed on the following rising edge.
    """

    valid: bool
    committed: bool
    selected_banks: tuple[int, ...]

    def __post_init__(self) -> None:
        if type(self.valid) is not bool:
            raise TypeError("valid must be bool")
        if type(self.committed) is not bool:
            raise TypeError("committed must be bool")
        for bank in self.selected_banks:
            check_int("selected_banks", bank, 0, NUM_BANKS - 1)


@dataclass(frozen=True)
class ReadOutcome:
    """Result of a load read attempt/acceptance across the three ports.

    "accepted[i]" records only real valid&&ready acceptance for an active port;
    "response_waited" records whether the caller observation window advanced to
    the next beat (response comparison itself is performed by the checker from
    the immutable snapshot).
    """

    accepted: tuple[bool, ...]
    response_waited: bool

    def __post_init__(self) -> None:
        if len(self.accepted) != NUM_READ_PORTS:
            raise ValueError(f"accepted must have {NUM_READ_PORTS} entries")
        for index, item in enumerate(self.accepted):
            if type(item) is not bool:
                raise TypeError(f"accepted[{index}] must be bool")
        if type(self.response_waited) is not bool:
            raise TypeError("response_waited must be bool")
