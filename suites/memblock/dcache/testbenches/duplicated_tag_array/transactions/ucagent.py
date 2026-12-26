from dataclasses import dataclass
from typing import Any, Optional, Tuple


MAX_TAG = (1 << 36) - 1
MAX_PAYLOAD = (1 << 86) - 1
LEGAL_ARRAY_IDS = tuple(range(0x20, 0x28))


def _require_int(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer in [{low}, {high}], got {value!r}")


@dataclass(frozen=True)
class ReadRequest:
    port: int
    idx: int

    def __post_init__(self):
        _require_int("port", self.port, 0, 3)
        _require_int("idx", self.idx, 0, 255)


@dataclass(frozen=True)
class WriteRequest:
    idx: int
    way_en: int
    tag: int

    def __post_init__(self):
        _require_int("idx", self.idx, 0, 255)
        _require_int("way_en", self.way_en, 0, 15)
        _require_int("tag", self.tag, 0, MAX_TAG)


@dataclass(frozen=True)
class MbistRequest:
    array_id: int
    op: str
    addr: int
    payload: int = 0
    wmask: int = 0
    addr_rd: Optional[int] = None
    all_mode: int = 0

    def __post_init__(self):
        if self.array_id not in LEGAL_ARRAY_IDS:
            raise ValueError(f"array_id must be in 0x20..0x27, got {self.array_id!r}")
        if self.op not in ("read", "write"):
            raise ValueError(f"op must be 'read' or 'write', got {self.op!r}")
        _require_int("addr", self.addr, 0, 255)
        if self.addr_rd is not None:
            _require_int("addr_rd", self.addr_rd, 0, 255)
        _require_int("payload", self.payload, 0, MAX_PAYLOAD)
        _require_int("wmask", self.wmask, 0, 3)
        _require_int("all_mode", self.all_mode, 0, 1)


@dataclass(frozen=True)
class ReadResult:
    request: ReadRequest
    offered: bool
    accepted: bool
    ready: Optional[int]
    words: Tuple[int, int, int, int]
    snapshot: Any
    completed: bool


@dataclass(frozen=True)
class WriteResult:
    request: WriteRequest
    offered: bool
    accepted: bool
    ready: int
    snapshot: Any
    completed: bool


@dataclass(frozen=True)
class ConflictResult:
    write_request: WriteRequest
    read_request: ReadRequest
    write_result: WriteResult
    read_result: ReadResult
    snapshot: Any


@dataclass(frozen=True)
class MbistResult:
    request: MbistRequest
    offered: bool
    ack: int
    outdata: int
    snapshots: Tuple[Any, ...]
    completed: bool
