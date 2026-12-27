"""Known binary RXDAT input vectors and immutable leaf observations."""

from dataclasses import dataclass, field
from enum import IntEnum


class LineHalf(IntEnum):
    """CHI E.b whole-line DataIDs for a 256-bit DAT interface."""

    LOW = 0b00
    HIGH = 0b10


class ResponseError(IntEnum):
    OK = 0b00
    EXOK = 0b01
    DERR = 0b10
    NDERR = 0b11


@dataclass(frozen=True, slots=True)
class DatBeat:
    """Complete binary leaf vector with no implicit payload defaults.

    Construction validates representation. The agent separately checks whether a
    valid vector fits the currently supported normal presentation.
    """

    valid: int = field(metadata={"bits": 1})
    txn_id: int = field(metadata={"bits": 12})
    home_nid: int = field(metadata={"bits": 11})
    opcode: int = field(metadata={"bits": 4})
    resp_err: int = field(metadata={"bits": 2})
    resp: int = field(metadata={"bits": 3})
    db_id: int = field(metadata={"bits": 12})
    data_id: int = field(metadata={"bits": 2})
    trace_tag: int = field(metadata={"bits": 1})
    data: int = field(metadata={"bits": 256})
    data_check: int = field(metadata={"bits": 32})
    poison: int = field(metadata={"bits": 4})

    def __post_init__(self):
        for name, spec in self.__dataclass_fields__.items():
            value = getattr(self, name)
            width = spec.metadata["bits"]
            if not isinstance(value, int) or not 0 <= value < (1 << width):
                raise ValueError(f"{name} must be an unsigned {width}-bit integer, got {value!r}")

    def require_normal_presentation(self) -> None:
        """Check the supported local subset without inferring producer history."""
        if not self.valid:
            return
        if self.data_id not in (LineHalf.LOW, LineHalf.HIGH):
            raise ValueError(
                f"data_id={self.data_id:02b} is outside the 256-bit whole-line positions (00, 10). "
                "Use structural=True for a leaf diagnostic."
            )
        if self.resp_err != ResponseError.OK:
            error = ResponseError(self.resp_err)
            raise ValueError(
                f"resp_err={error.name} ({error.value:02b}) needs endpoint history. "
                "Use structural=True for a leaf diagnostic."
            )

    @classmethod
    def idle(cls):
        """Known inactive vector for the initial and terminal leaf windows."""
        return cls(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class Response:
    valid: int
    mshr_id: int
    last: int
    corrupt: int
    opcode: int
    home_nid: int
    db_id: int
    resp: int
    resp_err: int
    trace_tag: int


@dataclass(frozen=True, slots=True)
class RefillWrite:
    valid: int
    mshr_id: int
    low_data: int
    high_data: int
    beat_mask: int


@dataclass(frozen=True, slots=True)
class WindowKey:
    """Input-side identity. The leaf exposes no full-ID output tag."""

    ordinal: int
    source_id: str
    txn_id: int


@dataclass(frozen=True, slots=True)
class WindowObservation:
    key: WindowKey
    input: DatBeat
    response: Response
    refill: RefillWrite


@dataclass(frozen=True, slots=True)
class FabricTransfer:
    """A or D observation on a rising edge of the recorded L2Top clock."""

    edge: int
    lane: int
    valid: int
    ready: int
    opcode: int
    source: int
    size: int


@dataclass(frozen=True, slots=True)
class FabricRequest(FabricTransfer):
    address: int
    corrupt: int


@dataclass(frozen=True, slots=True)
class FabricReturn(FabricTransfer):
    data: int
    denied: int
    corrupt: int


@dataclass(frozen=True, slots=True)
class RefillCommit:
    """One clocked parent write, including the complete storage before and after."""

    edge: int
    slot: int
    mask: int
    low_data: int
    high_data: int
    before: tuple[tuple[int, int], ...]
    after: tuple[tuple[int, int], ...]
    mshr: int
    position: int
    last: int
    corrupt: int


@dataclass(frozen=True, slots=True)
class RefillRead:
    edge: int
    slot: int
    data_edge: int
    data: int


@dataclass(frozen=True, slots=True)
class RefillStorageSample:
    """Storage immediately before and at a captured refill clock edge."""

    edge: int
    before: tuple[tuple[int, int], ...]
    after: tuple[tuple[int, int], ...]
