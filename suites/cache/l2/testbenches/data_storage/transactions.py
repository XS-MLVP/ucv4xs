"""Public transaction and observation records for the DataStorage leaf interface."""

from dataclasses import dataclass, field


def require_uid(uid: str) -> None:
    if type(uid) is not str:
        raise TypeError("transaction uid must be a string")
    if not uid.strip():
        raise ValueError("transaction uid must be non-empty")


def require_bool(field: str, value: bool) -> None:
    if type(value) is not bool:
        raise TypeError(f"{field} must be a bool")


def require_uint(field: str, value: int, width: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{field} must be an int")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{field} does not fit its {width}-bit unsigned field")


@dataclass(frozen=True, slots=True)
class MainRequest:
    """One ordinary MainPipe-style request presented at the exported input."""

    uid: str
    enable: bool
    valid: bool
    write: bool
    way: int
    set_index: int
    payload: int


@dataclass(frozen=True, slots=True)
class MbistCommand:
    """One controller-side command level, kept separate from its response."""

    uid: str
    request: bool
    all_slices: bool
    array: int
    read: bool
    write: bool
    address: int
    read_address: int
    byte_enable: bool
    data: int


@dataclass(frozen=True, slots=True)
class SliceControls:
    """DFT controls for one exported memory slice."""

    slice_index: int
    hold: bool = False
    bypass: bool = False
    bypass_clock_enable: bool = False
    auxiliary_clock: bool = False
    auxiliary_clock_bypass: bool = False
    memory_clock_hold: bool = False
    clock_generate_enable: bool = False


@dataclass(frozen=True, slots=True)
class PublicOutputs:
    """Simultaneous settled outputs. Data by itself carries no validity."""

    payload: int
    error: bool
    mbist_ack: bool
    mbist_data: int


@dataclass(frozen=True, slots=True)
class SliceState:
    """Read-only settled state at the physical SRAM target and wrapper."""

    clock: bool
    enabled: bool
    write: bool
    address: int
    wdata: int
    latched_address: int
    latched_word: int
    acknowledge: bool
    selected: bool
    dispatch_array: int
    dispatch_address: int
    dispatch_read_address: int
    dispatch_data: int
    dispatch_mask: bool
    dispatch_read: bool
    dispatch_write: bool
    read_qualified: bool
    write_qualified: bool
    read_start: bool
    write_start: bool
    capture_pipe: int
    captured: int
    bypass: bool
    bypass_clock_enable: bool


@dataclass(frozen=True, slots=True)
class BankState:
    accepting: bool
    holding: bool
    read: bool
    write: bool
    address: int
    wdata: int


@dataclass(frozen=True, slots=True)
class FabricState:
    main_clock: bool
    pending_read_mask: int
    response_mask: int
    banks: tuple[BankState, ...]
    slices: tuple[SliceState, ...]
    selected_array: int
    read_stretch: int
    write_stretch: int


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Immutable, same-phase copy of all exported pin values."""

    epoch: int
    cycle: int
    tick: int
    phase: str
    values: tuple[tuple[str, int], ...]
    fabric: FabricState | None = None
    substep: int = 0

    def __getitem__(self, name: str) -> int:
        return dict(self.values)[name]

    @property
    def outputs(self) -> PublicOutputs:
        return PublicOutputs(
            payload=self["io_rdata_data"],
            error=bool(self["io_error"]),
            mbist_ack=bool(self["boreChildrenBd_bore_ack"]),
            mbist_data=self["boreChildrenBd_bore_outdata"],
        )


@dataclass(frozen=True, slots=True)
class CycleResult:
    """The related rising- and falling-edge samples for one clock interval."""

    rising: Snapshot
    falling: Snapshot
    before: Snapshot | None = field(default=None, kw_only=True)


@dataclass(frozen=True, slots=True)
class RequestResult(CycleResult):
    """Input-side result of one MainRequest and its captured phase snapshots."""

    uid: str
    accepted: bool
    accepted_bank: int | None = None
    diagnostic: bool = False


@dataclass(frozen=True, slots=True)
class MbistResult(CycleResult):
    """One sampled command level with its first settled leaf ACK."""

    uid: str

    @property
    def ack(self) -> bool:
        return self.rising.outputs.mbist_ack


@dataclass(frozen=True, slots=True)
class ResetResult:
    """The asserted and released main-clock intervals of a quiet reset."""

    asserted: CycleResult
    released: CycleResult
    cancelled_uids: frozenset[str]
    before_assertion: Snapshot | None = None
    assertion: Snapshot | None = None
    prior_rising: Snapshot | None = None
    auxiliary: CycleResult | None = None


@dataclass(frozen=True, slots=True)
class ReadResponse:
    """Data and error at the first qualified read window.

    UID is attached by the environment from the isolated accepted request.
    DataStorage exports neither a response tag nor a response-valid signal.
    """

    uid: str
    epoch: int
    cycle: int
    tick: int
    payload: int
    error: bool
