"""Transaction and snapshot types for the DuplicatedTagArray environment.

All constructors reject out-of-domain encodings at the boundary instead of
silently masking or zero-filling missing fields.  The types describe the
exported DuplicatedTagArray ports only; fields that are absent from the
generated top-level interface (read way_en, write ready, vaddr, response
valid) are deliberately not invented here.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

SET_COUNT = 256
WAY_COUNT = 4
READ_PORTS = 4
CODEWORD_BITS = 43
TAG_BITS = 36
ECC_BITS = 7
ROW_BITS = 86
LEGAL_MBIST_ARRAYS = tuple(range(0x20, 0x28))
BANK_COUNT = 8


def _check_int(name: str, value: Any, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {value!r}")
    if not low <= value <= high:
        raise ValueError(
            f"{name}={value} is outside the legal range [{low}, {high}]"
        )
    return value


@dataclass(frozen=True, slots=True)
class ReadRequest:
    """One functional read request on exported port 0..3."""

    port: int
    idx: int

    def __post_init__(self) -> None:
        _check_int("read port", self.port, 0, READ_PORTS - 1)
        _check_int("read idx", self.idx, 0, SET_COUNT - 1)


@dataclass(frozen=True, slots=True)
class WriteRequest:
    """One functional write request on the shared write port."""

    idx: int
    way_en: int
    tag: int

    def __post_init__(self) -> None:
        _check_int("write idx", self.idx, 0, SET_COUNT - 1)
        _check_int("write way_en", self.way_en, 0, (1 << WAY_COUNT) - 1)
        _check_int("write tag", self.tag, 0, (1 << TAG_BITS) - 1)


@dataclass(frozen=True, slots=True)
class MbistRequest:
    """One MBIST/DFT request in the legal array domain or all-broadcast mode."""

    array: int
    all: bool
    writeen: bool
    readen: bool
    be: int
    addr: int
    addr_rd: int
    indata: int

    def __post_init__(self) -> None:
        _check_int("mbist array", self.array, 0, (1 << 6) - 1)
        if not isinstance(self.all, bool):
            raise TypeError("mbist all must be bool")
        if not isinstance(self.writeen, bool) or not isinstance(self.readen, bool):
            raise TypeError("mbist writeen/readen must be bool")
        _check_int("mbist be", self.be, 0, 3)
        _check_int("mbist addr", self.addr, 0, (1 << 9) - 1)
        _check_int("mbist addr_rd", self.addr_rd, 0, (1 << 9) - 1)
        _check_int("mbist indata", self.indata, 0, (1 << ROW_BITS) - 1)
        if not self.all and self.array not in LEGAL_MBIST_ARRAYS:
            raise ValueError(
                "mbist array must be one of 0x20..0x27 unless all=1; "
                f"got 0x{self.array:02x}"
            )


class TransactionError(RuntimeError):
    """Base error for transaction emission/acceptance/response failures."""


class ReadNotAcceptedError(TransactionError):
    """A read was emitted but rejected by the independent acceptance contract."""


@dataclass(frozen=True, slots=True)
class ReadAttempt:
    """Emission and independent acceptance result for one read request."""

    request: ReadRequest
    issue_cycle: int
    accepted: bool


@dataclass(frozen=True, slots=True)
class WriteReceipt:
    """Emission and independent commit result for one functional write."""

    request: WriteRequest
    issue_cycle: int
    committed: bool


@dataclass(frozen=True, slots=True)
class MbistReceipt:
    """Emission and independent capture result for one MBIST/DFT request."""

    request: MbistRequest
    issue_cycle: int
    captured: bool


@dataclass(frozen=True, slots=True)
class ReadResponse:
    """Observed response for one accepted functional read port."""

    port: int
    idx: int
    cycle: int
    codewords: tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """Immutable snapshot of all exported DUT fields at one rising edge.

    The snapshot is produced only by the monitor capture callback from a
    Toffee Bundle sample.  The raw field mapping preserves the full 98-port
    observation for checker and coverage use.
    """

    cycle: int
    raw: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(self, "raw", MappingProxyType(dict(self.raw)))

    def field(self, name: str) -> int:
        try:
            return int(self.raw[name])
        except KeyError as error:
            raise KeyError(f"snapshot missing real DUT field {name!r}") from error

    @property
    def reset(self) -> int:
        return self.field("reset")

    @property
    def ready(self) -> int:
        return self.field("io_read_3_ready")

    def read_valid(self, port: int) -> int:
        return self.field(f"io_read_{port}_valid")

    def read_idx(self, port: int) -> int:
        return self.field(f"io_read_{port}_bits_idx")

    def response(self, port: int) -> tuple[int, int, int, int]:
        return tuple(self.field(f"io_resp_{port}_{way}") for way in range(4))

    @property
    def write_valid(self) -> int:
        return self.field("io_write_valid")

    @property
    def write_idx(self) -> int:
        return self.field("io_write_bits_idx")

    @property
    def write_way_en(self) -> int:
        return self.field("io_write_bits_way_en")

    @property
    def write_tag(self) -> int:
        return self.field("io_write_bits_tag")

    @property
    def mbist_req(self) -> int:
        return self.field("boreChildrenBd_bore_req")

    @property
    def mbist_all(self) -> int:
        return self.field("boreChildrenBd_bore_all")

    @property
    def mbist_array(self) -> int:
        return self.field("boreChildrenBd_bore_array")

    @property
    def mbist_writeen(self) -> int:
        return self.field("boreChildrenBd_bore_writeen")

    @property
    def mbist_readen(self) -> int:
        return self.field("boreChildrenBd_bore_readen")

    @property
    def mbist_be(self) -> int:
        return self.field("boreChildrenBd_bore_be")

    @property
    def mbist_addr(self) -> int:
        return self.field("boreChildrenBd_bore_addr")

    @property
    def mbist_addr_rd(self) -> int:
        return self.field("boreChildrenBd_bore_addr_rd")

    @property
    def mbist_indata(self) -> int:
        return self.field("boreChildrenBd_bore_indata")

    @property
    def mbist_ack(self) -> int:
        return self.field("boreChildrenBd_bore_ack")

    @property
    def mbist_outdata(self) -> int:
        return self.field("boreChildrenBd_bore_outdata")


__all__ = [
    "BANK_COUNT",
    "CODEWORD_BITS",
    "CycleSnapshot",
    "ECC_BITS",
    "LEGAL_MBIST_ARRAYS",
    "MbistReceipt",
    "MbistRequest",
    "READ_PORTS",
    "ROW_BITS",
    "ReadAttempt",
    "ReadNotAcceptedError",
    "ReadRequest",
    "ReadResponse",
    "SET_COUNT",
    "TAG_BITS",
    "TransactionError",
    "WAY_COUNT",
    "WriteReceipt",
    "WriteRequest",
]
