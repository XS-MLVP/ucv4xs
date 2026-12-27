"""Independent reference properties for TLRERIErrorAdapter.

The fixed workspace snapshot has no independent TileLink, RERI producer, or
register-manual documents.  This module therefore keeps three bases explicit:

* ``independent_arithmetic``: answers derived from the planned inputs and
  elementary math, such as valid/ready conservation and byte-mask merging;
* ``inferred_requirement``: candidate requirements recorded in the design and
  verification specifications but not confirmed by external documentation;
* ``open_candidate``: RTL-derived characterization that must not be reported as
  confirmed hardware correctness.

No method reads live DUT outputs to construct an expected value.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Iterable

from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    ErrorEvent,
    TlExpectedResponse,
    TlRequest,
    TransactionError,
)

DUT_NAME = "reri_error_adapter"
TOP_NAME = "TLRERIErrorAdapter"
CONFIG_NAME = "DefaultConfig"
BASELINE_COMMIT = "9b0eeb0a578200b0cff50e0f03f10d459adef1ab"
BASELINE_LABEL = "public-9b0eeb0a5"

MASK_64 = (1 << 64) - 1
RECORD_COUNT = 8
RECORD_BASES = tuple(0x40 + (0x40 * slot) for slot in range(RECORD_COUNT))
RECORD_OFFSETS = (0x00, 0x08, 0x10, 0x18, 0x20, 0x28)

# Candidate Control storage: CUSTOM[63:60], SRDP/SINV[49:48], and
# notification/control bits [7:0].  EID[47:32] is stored separately.
CONTROL_STATIC_MASK = 0xF003_0000_0000_00FF
CONTROL_READ_MASK = 0xF003_FFFF_0000_00FF
CONTROL_SINV = 1 << 48
CONTROL_SRDP = 1 << 49

# CEC[63:48], EC[31:24], RDIP[23], CECO[21], SCRUB[20], TSV[17],
# SIV[16], AIT[15:12], IV[11], TT[10:8], C[7], MO[6], PRI[5:4],
# UEC[3], UED[2], CE[1], V[0].
STATUS_STORAGE_MASK = 0xFFFF_0000_FFB3_FFFF

STATUS_V = 1 << 0
STATUS_CE = 1 << 1
STATUS_UED = 1 << 2
STATUS_UEC = 1 << 3
STATUS_PRI_MASK = 0x3 << 4
STATUS_MO = 1 << 6
STATUS_C = 1 << 7
STATUS_TT_MASK = 0x7 << 8
STATUS_IV = 1 << 11
STATUS_AIT_MASK = 0xF << 12
STATUS_SIV = 1 << 16
STATUS_TSV = 1 << 17
STATUS_SCRUB = 1 << 20
STATUS_CECO = 1 << 21
STATUS_RDIP = 1 << 23
STATUS_EC_MASK = 0xFF << 24
STATUS_CEC_SHIFT = 48
STATUS_CEC_MASK = 0xFFFF << STATUS_CEC_SHIFT
STATUS_FIELD_MASK = (
    STATUS_EC_MASK
    | STATUS_SCRUB
    | STATUS_TSV
    | STATUS_SIV
    | STATUS_AIT_MASK
    | STATUS_IV
    | STATUS_TT_MASK
    | STATUS_C
    | STATUS_PRI_MASK
    | STATUS_V
)
STATUS_SEVERITY_MASK = STATUS_CE | STATUS_UED | STATUS_UEC
STATUS_CLEARED_BY_CSR_WRITE = STATUS_SIV | STATUS_IV
CANDIDATE_OVERWRITE_STATUS_MASK = 0xFFFF_FFFF_00EC_004F
# Candidate EC/TSV/AIT reset-on-overwrite constants for the seven hardware-routed
# slots. Slot 5 has no hardware event channel in this snapshot.
RECORD_STATUS_CONSTANTS = (
    0x0302_1001,
    0x0502_1001,
    0x0302_1001,
    0x0502_1001,
    0x0302_1001,
    0x0000_0000,
    0x0F02_1001,
    0x0E02_1001,
)

CONTROL_CECE = 1 << 1
CONTROL_CES_SHIFT = 2
CONTROL_UEDS_SHIFT = 4
CONTROL_UECS_SHIFT = 6
CONTROL_ELSE = 1 << 0


class OracleBasis(str, Enum):
    """Evidence strength attached to every model rule."""

    CONFIRMED_SOURCE = "confirmed_source"
    INDEPENDENT_ARITHMETIC = "independent_arithmetic"
    INFERRED_REQUIREMENT = "inferred_requirement"
    OPEN_CANDIDATE = "open_candidate"


class ModelSemanticsOpen(ValueError):
    """The planned inputs enter a domain whose contract is still open."""


@dataclass(frozen=True, slots=True)
class OracleClaim:
    """One model rule with its requirement and evidence boundary."""

    claim_id: str
    requirement: str
    basis: OracleBasis
    statement: str


@dataclass(frozen=True, slots=True)
class ModelContract:
    """Applicability, identity, granularity, and observable scope of the model."""

    dut: str
    top: str
    configuration: str
    baseline: str
    baseline_label: str
    source_scope: str
    input_identity: str
    transaction_unit: str
    state_granularity: str
    observable_scope: str
    claims: tuple[OracleClaim, ...]


MODEL_CLAIMS: tuple[OracleClaim, ...] = (
    OracleClaim(
        claim_id="M-TL-CHANNEL",
        requirement="R-TL-CHANNEL",
        basis=OracleBasis.INFERRED_REQUIREMENT,
        statement=(
            "A request is accepted only when valid and D-ready coincide; D "
            "mirrors valid, size, and source, and maps read opcode 4 to 1."
        ),
    ),
    OracleClaim(
        claim_id="M-TL-WRITE",
        requirement="R-TL-WRITE",
        basis=OracleBasis.INDEPENDENT_ARITHMETIC,
        statement=(
            "Each asserted mask bit replaces its corresponding byte from the "
            "pre-write 64-bit value; unselected bytes remain unchanged."
        ),
    ),
    OracleClaim(
        claim_id="M-CSR-MAP",
        requirement="R-CSR-MAP",
        basis=OracleBasis.OPEN_CANDIDATE,
        statement=(
            "Head, eight record windows, six offsets, and the reset constants "
            "are candidate address-map semantics pending a register manual."
        ),
    ),
    OracleClaim(
        claim_id="M-CSR-FIELDS",
        requirement="R-CSR-FIELDS",
        basis=OracleBasis.OPEN_CANDIDATE,
        statement=(
            "Candidate Control storage includes CUSTOM, SRDP/SINV, EID and "
            "[7:0]; the command side effects on RDIP/V and exact field "
            "permissions remain pending an independent register contract."
        ),
    ),
    OracleClaim(
        claim_id="M-ERR-ROUTE",
        requirement="R-ERR-ROUTE",
        basis=OracleBasis.OPEN_CANDIDATE,
        statement=(
            "Candidate source0/1/3 routing selects slots 0/1, 2/3 and 6/7; "
            "source2 maps to slot 4 in the extracted topology while slot 5 "
            "remains an explicit OPEN-04 observation gap."
        ),
    ),
    OracleClaim(
        claim_id="M-ERR-FILTER",
        requirement="R-ERR-ENABLE",
        basis=OracleBasis.INFERRED_REQUIREMENT,
        statement=(
            "A source event requires nonzero severity and the target Control "
            "ELSE enable; severity zero and disabled slots have no effect."
        ),
    ),
    OracleClaim(
        claim_id="M-ERR-PRIORITY",
        requirement="R-ERR-PRIORITY",
        basis=OracleBasis.OPEN_CANDIDATE,
        statement=(
            "Candidate severity order is CE < UED < UEC; empty or upgraded "
            "records may replace address and timestamp history."
        ),
    ),
    OracleClaim(
        claim_id="M-ERR-COUNT",
        requirement="R-ERR-COUNT",
        basis=OracleBasis.INFERRED_REQUIREMENT,
        statement=(
            "Enabled CE events increment a 16-bit counter, saturate at 0xFFFF, "
            "and assert overflow after saturation; non-CE events and disabled "
            "counting do not increment it."
        ),
    ),
    OracleClaim(
        claim_id="M-NOTIFY",
        requirement="R-IRQ-OUTPUT",
        basis=OracleBasis.OPEN_CANDIDATE,
        statement=(
            "UEC records may aggregate onto NMI; CE or UED records may "
            "aggregate onto the external interrupt, gated by Control selects."
        ),
    ),
    OracleClaim(
        claim_id="M-RESET",
        requirement="R-RESET-STATE",
        basis=OracleBasis.INFERRED_REQUIREMENT,
        statement=(
            "Candidate reset clears timestamp, record fields, EID, and status, "
            "while Control ELSE resets to one."
        ),
    ),
)


MODEL_CONTRACT = ModelContract(
    dut=DUT_NAME,
    top=TOP_NAME,
    configuration=CONFIG_NAME,
    baseline=BASELINE_COMMIT,
    baseline_label=BASELINE_LABEL,
    source_scope=(
        "ut_project/docs/spec/design/reri_error_adapter.md; "
        "ut_project/docs/spec/verification/reri_error_adapter.md; "
        "ut_project/docs/reviews/reri_error_adapter-static-review.md; "
        "inputs/rtl/ (frozen public-9b0eeb0a5 closure, candidate "
        "characterization only)"
    ),
    input_identity=(
        "TL source/size/address are distinct from error source/errorSource; "
        "physical slot identity is derived only from the planned event route."
    ),
    transaction_unit=(
        "one rising edge: at most one complete TL A offer plus D-ready and at "
        "most one explicit error pulse per source; CSR operations are 64-bit "
        "words with byte-mask granularity"
    ),
    state_granularity=(
        "one free-running timestamp plus eight record slots, each with "
        "Control, Status, AddressInfo, Timestamp, and EID history"
    ),
    observable_scope=(
        "TL A/D handshake and D fields, two interrupt outputs, and CSR read "
        "data; internal hierarchy is never read to form expected values"
    ),
    claims=MODEL_CLAIMS,
)


def _require_unsigned(name: str, value: int, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    maximum = (1 << width) - 1
    if not 0 <= value <= maximum:
        raise ValueError(
            f"{name}={value} is outside unsigned {width}-bit range 0..{maximum}"
        )
    return value


def merge_bytes(old_value: int, mask: int, write_data: int) -> int:
    """Apply byte-mask write semantics without consulting a DUT."""

    _require_unsigned("old_value", old_value, 64)
    _require_unsigned("mask", mask, 8)
    _require_unsigned("write_data", write_data, 64)
    merged = old_value
    for byte_index in range(8):
        if mask & (1 << byte_index):
            shift = byte_index * 8
            merged &= ~(0xFF << shift)
            merged |= write_data & (0xFF << shift)
    return merged & MASK_64


def severity_rank(severity: int) -> int:
    """Return the candidate CE/UED/UEC rank; zero means no event."""

    _require_unsigned("severity", severity, 2)
    return severity


def routed_slot(event: ErrorEvent) -> int:
    """Derive the candidate DefaultConfig slot from the event identity.

    The extracted topology routes source0/1/3 by errorSource and exposes only
    the source2 slot-4 path.  Slot 5 remains a visible OPEN-04 coverage gap
    until an independent producer contract resolves the missing topology.
    """

    if not isinstance(event, ErrorEvent):
        raise TypeError(f"event must be ErrorEvent, got {type(event).__name__}")
    if event.source == 0:
        return 0 if event.error_source == 1 else 1
    if event.source == 1:
        return 2 if event.error_source == 1 else 3
    if event.source == 2:
        return 4
    return 6 if event.error_source == 0 else 7


def saturating_ce_count(current_count: int, enabled: bool) -> tuple[int, bool]:
    """Return the candidate 16-bit CE count and overflow event.

    The independent arithmetic requirement saturates at 0xFFFF and raises an
    overflow event only when an enabled CE arrives at the saturated value.
    """

    _require_unsigned("current_count", current_count, 16)
    if not enabled:
        return current_count, False
    if current_count == 0xFFFF:
        return 0xFFFF, True
    return current_count + 1, False


class AddressKind(str, Enum):
    """Candidate top-level address classes."""

    HEAD = "head"
    RECORD = "record"
    RESERVED = "reserved"
    UNMAPPED = "unmapped"
    OUTSIDE_WINDOW = "outside_window"


@dataclass(frozen=True, slots=True)
class DecodedAddress:
    """Candidate decode using only the documented window and word index bits."""

    address: int
    word_index: int
    window: int
    kind: AddressKind
    slot: int | None
    offset: int | None
    basis: OracleBasis = OracleBasis.OPEN_CANDIDATE


def decode_address(address: int) -> DecodedAddress:
    """Decode the candidate window while retaining the full-address input."""

    _require_unsigned("address", address, 30)
    window = (address >> 10) & 0x3
    word_index = (address >> 3) & 0x7F
    if window != 0:
        return DecodedAddress(
            address=address,
            word_index=word_index,
            window=window,
            kind=AddressKind.OUTSIDE_WINDOW,
            slot=None,
            offset=None,
        )
    if word_index in (0, 1, 2):
        return DecodedAddress(
            address=address,
            word_index=word_index,
            window=window,
            kind=AddressKind.HEAD,
            slot=None,
            offset=word_index * 8,
        )
    if 3 <= word_index <= 7:
        return DecodedAddress(
            address=address,
            word_index=word_index,
            window=window,
            kind=AddressKind.RESERVED,
            slot=None,
            offset=None,
        )
    for slot in range(RECORD_COUNT):
        first_word = 8 + (slot * 8)
        if first_word <= word_index < first_word + 6:
            return DecodedAddress(
                address=address,
                word_index=word_index,
                window=window,
                kind=AddressKind.RECORD,
                slot=slot,
                offset=(word_index - first_word) * 8,
            )
    return DecodedAddress(
        address=address,
        word_index=word_index,
        window=window,
        kind=AddressKind.UNMAPPED,
        slot=None,
        offset=None,
    )


@dataclass(frozen=True, slots=True)
class RecordState:
    """Immutable state for one candidate record slot."""

    control: int = CONTROL_ELSE
    status: int = 0
    address_info: int = 0
    timestamp: int = 0
    eid: int = 0

    def __post_init__(self) -> None:
        _require_unsigned("control", self.control, 64)
        _require_unsigned("status", self.status, 64)
        _require_unsigned("address_info", self.address_info, 64)
        _require_unsigned("timestamp", self.timestamp, 64)
        _require_unsigned("eid", self.eid, 16)
        if self.control & ~CONTROL_STATIC_MASK:
            raise ValueError(
                "control contains bits outside the candidate static field mask"
            )
        if self.status & ~STATUS_STORAGE_MASK:
            raise ValueError("status contains bits outside the candidate field mask")

    @property
    def valid(self) -> bool:
        return bool(self.status & STATUS_V)

    @property
    def control_read(self) -> int:
        return (self.control & CONTROL_STATIC_MASK) | (self.eid << 32)

    @property
    def severity(self) -> int:
        if self.status & STATUS_UEC:
            return 3
        if self.status & STATUS_UED:
            return 2
        if self.status & STATUS_CE:
            return 1
        return 0


def _new_records() -> tuple[RecordState, ...]:
    return tuple(RecordState() for _ in range(RECORD_COUNT))


@dataclass(frozen=True, slots=True)
class ModelState:
    """Immutable external-history state after one model step."""

    timestamp_counter: int = 0
    records: tuple[RecordState, ...] = field(default_factory=_new_records)

    def __post_init__(self) -> None:
        _require_unsigned("timestamp_counter", self.timestamp_counter, 64)
        if len(self.records) != RECORD_COUNT:
            raise ValueError(
                f"model state requires {RECORD_COUNT} records, got {len(self.records)}"
            )
        if any(not isinstance(record, RecordState) for record in self.records):
            raise ValueError("every model record must be RecordState")


@dataclass(frozen=True, slots=True)
class ModelPrediction:
    """Outputs and post-edge state derived only from planned model inputs."""

    state_before: ModelState
    state_after: ModelState
    request: TlRequest | None
    accepted: bool
    completed: bool
    a_ready: int
    d_valid: int
    response_opcode: int | None
    response_size: int | None
    response_source: int | None
    response_data: int | None
    nmi: int
    extern_interrupt: int
    routed_slots: tuple[tuple[int, int], ...]
    open_topics: tuple[str, ...]

    def expected_response(self) -> TlExpectedResponse | None:
        """Return a full response bound to request identity when offered."""

        if self.response_opcode is None:
            return None
        return TlExpectedResponse(
            opcode=self.response_opcode,
            size=self.response_size,
            source=self.response_source,
            data=self.response_data,
        )


def _status_severity(status: int) -> int:
    if status & STATUS_UEC:
        return 3
    if status & STATUS_UED:
        return 2
    if status & STATUS_CE:
        return 1
    return 0


def _interrupt_outputs(state: ModelState) -> tuple[int, int]:
    nmi = 0
    external = 0
    for record in state.records:
        status = record.status
        control = record.control
        valid = bool(status & STATUS_V)
        ce = bool(status & STATUS_CE)
        ued = bool(status & STATUS_UED)
        uec = bool(status & STATUS_UEC)
        ceco = bool(status & STATUS_CECO)

        uecs = (control >> CONTROL_UECS_SHIFT) & 0x3
        ueds = (control >> CONTROL_UEDS_SHIFT) & 0x3
        ces = (control >> CONTROL_CES_SHIFT) & 0x3
        cece = bool(control & CONTROL_CECE)

        ce_notify = valid and ces != 0 and (
            not (ce or ued or uec)
            or (ce and ((not cece) or ceco))
        )
        ued_notify = valid and ued and ueds != 0
        uec_notify = valid and uec and uecs != 0

        nmi |= int(uec_notify)
        external |= int(ce_notify or ued_notify)
    return nmi, external


class ReriErrorAdapterReferenceModel:
    """History model for one DefaultConfig TLRERIErrorAdapter instance."""

    def __init__(self) -> None:
        self._state = self.reset_state()

    @property
    def state(self) -> ModelState:
        return self._state

    @staticmethod
    def reset_state() -> ModelState:
        """Return the candidate reset state without reading the DUT."""

        return ModelState(timestamp_counter=0, records=_new_records())

    def reset(self) -> ModelState:
        """Set the model to the documented candidate reset state."""

        self._state = self.reset_state()
        return self._state

    def load_state(self, state: ModelState) -> None:
        """Install an already validated history for a targeted model check."""

        if not isinstance(state, ModelState):
            raise TypeError(f"state must be ModelState, got {type(state).__name__}")
        self._state = state

    def read(self, address: int, *, state: ModelState | None = None) -> int:
        """Compute candidate CSR read data from model history only."""

        selected = self._state if state is None else state
        decoded = decode_address(address)
        if decoded.kind is AddressKind.HEAD:
            if decoded.offset == 0:
                return 0x86F
            if decoded.offset == 8:
                return 0x100000000080000
            valid_bitmap = 1
            for slot, record in enumerate(selected.records):
                valid_bitmap |= int(record.valid) << (slot + 1)
            return valid_bitmap
        if decoded.kind is not AddressKind.RECORD:
            return 0

        record = selected.records[decoded.slot]
        if decoded.offset == 0:
            return record.control_read & CONTROL_READ_MASK
        if decoded.offset == 8:
            return record.status & STATUS_STORAGE_MASK
        if decoded.offset == 16:
            return record.address_info
        if decoded.offset in (24, 32):
            return 0
        if decoded.offset == 40:
            return record.timestamp
        return 0

    def _apply_write(
        self,
        state: ModelState,
        request: TlRequest,
    ) -> tuple[ModelState, int | None, set[int]]:
        decoded = decode_address(request.address)
        if decoded.kind is not AddressKind.RECORD:
            return state, None, set()

        records = list(state.records)
        slot = decoded.slot
        offset = decoded.offset
        old_record = records[slot]
        old_read = self.read(request.address, state=state)
        merged = merge_bytes(old_read, request.mask, request.data)

        control_write_slot: int | None = None
        blocked_injection_slots: set[int] = set()
        if offset == 0:
            control = merged & CONTROL_STATIC_MASK
            old_status = old_record.status
            merged_status = old_status
            bit48 = bool(merged & (1 << 48))
            bit49 = bool(merged & (1 << 49))
            status_write = False
            if bit48 and bit49:
                # Candidate Control side effect: SRDP+SINV sets RDIP and clears V.
                merged_status = (
                    old_status
                    & (
                        STATUS_CEC_MASK
                        | STATUS_EC_MASK
                        | STATUS_CECO
                        | STATUS_SCRUB
                        | STATUS_TSV
                        | STATUS_SIV
                        | STATUS_AIT_MASK
                        | STATUS_IV
                        | STATUS_TT_MASK
                        | STATUS_C
                        | STATUS_MO
                        | STATUS_PRI_MASK
                        | STATUS_SEVERITY_MASK
                    )
                ) | STATUS_RDIP
                status_write = True
            elif bit48 and (old_status & STATUS_RDIP):
                # SINV with an already-set RDIP clears V and preserves RDIP.
                merged_status = old_status & ~STATUS_V
                status_write = True
            elif bit49:
                # SRDP sets RDIP without changing V.
                merged_status = old_status | STATUS_RDIP
                status_write = True
            if status_write:
                merged_status &= ~STATUS_CLEARED_BY_CSR_WRITE
                merged_status &= STATUS_STORAGE_MASK
            records[slot] = replace(
                old_record,
                control=control,
                eid=(merged >> 32) & 0xFFFF,
                status=merged_status,
            )
            control_write_slot = slot
        elif offset == 8:
            if not old_record.valid:
                status = (
                    merged
                    & STATUS_STORAGE_MASK
                    & ~STATUS_CLEARED_BY_CSR_WRITE
                )
                records[slot] = replace(old_record, status=status)
                blocked_injection_slots.add(slot)
        elif offset == 16:
            if not old_record.valid:
                records[slot] = replace(old_record, address_info=merged)
                blocked_injection_slots.add(slot)
        elif offset == 40:
            if not old_record.valid:
                records[slot] = replace(old_record, timestamp=merged)
                blocked_injection_slots.add(slot)
        return replace(state, records=tuple(records)), control_write_slot, blocked_injection_slots

    @staticmethod
    def _advance_eids(
        old_state: ModelState,
        state: ModelState,
        *,
        control_write_slot: int | None,
        blocked_injection_slots: set[int],
    ) -> tuple[ModelState, tuple[int, ...]]:
        records = list(state.records)
        completed: list[int] = []
        for slot, old_record in enumerate(old_state.records):
            if slot == control_write_slot:
                continue
            current = records[slot]
            if old_record.eid == 0:
                continue
            updated = replace(current, eid=old_record.eid - 1)
            if (
                old_record.eid == 1
                and not old_record.valid
                and slot not in blocked_injection_slots
            ):
                updated = replace(
                    updated,
                    status=(
                        (updated.status | STATUS_RDIP | STATUS_V)
                        & ~STATUS_CLEARED_BY_CSR_WRITE
                    )
                    & STATUS_STORAGE_MASK,
                )
                completed.append(slot)
            records[slot] = updated
        return replace(state, records=tuple(records)), tuple(completed)

    @staticmethod
    def _apply_event(
        old_state: ModelState,
        state: ModelState,
        event: ErrorEvent,
    ) -> tuple[ModelState, bool]:
        if event.severity == 0:
            return state, False
        slot = routed_slot(event)
        old_record = old_state.records[slot]
        if not (old_record.control & CONTROL_ELSE):
            return state, False

        records = list(state.records)
        current = records[slot]
        old_status = old_record.status
        old_valid = bool(old_status & STATUS_V)
        old_rank = _status_severity(old_status)
        incoming_rank = severity_rank(event.severity)
        can_overwrite = (not old_valid) or incoming_rank > old_rank

        accumulated = old_status & STATUS_FIELD_MASK
        if old_valid:
            accumulated |= old_status & STATUS_SEVERITY_MASK
        accumulated |= 1 << incoming_rank
        if not old_valid:
            accumulated |= STATUS_RDIP
        if not can_overwrite and (
            incoming_rank == old_rank or bool(old_status & STATUS_MO)
        ):
            accumulated |= STATUS_MO

        count_ce = (
            incoming_rank == 1 and bool(old_record.control & CONTROL_CECE)
        )
        current_count = (old_status >> STATUS_CEC_SHIFT) & 0xFFFF
        next_count = current_count
        overflow_event = False
        if count_ce:
            next_count, overflow_event = saturating_ce_count(current_count, True)
        accumulated &= ~STATUS_CEC_MASK
        accumulated |= next_count << STATUS_CEC_SHIFT
        if overflow_event or (old_status & STATUS_CECO):
            accumulated |= STATUS_CECO

        if can_overwrite:
            status = (
                accumulated & CANDIDATE_OVERWRITE_STATUS_MASK
            ) | RECORD_STATUS_CONSTANTS[slot]
            address_info = event.paddr
            timestamp = old_state.timestamp_counter
        else:
            status = accumulated
            address_info = current.address_info
            timestamp = current.timestamp

        status &= ~STATUS_CLEARED_BY_CSR_WRITE
        records[slot] = replace(
            current,
            status=status & STATUS_STORAGE_MASK,
            address_info=address_info,
            timestamp=timestamp,
        )
        return replace(state, records=tuple(records)), True

    def step(
        self,
        request: TlRequest | None = None,
        *,
        error_events: Iterable[ErrorEvent] = (),
        reset: bool = False,
    ) -> ModelPrediction:
        """Advance one rising-edge unit from explicit planned inputs.

        The model intentionally rejects combinations whose priority/cancel
        contract is open instead of silently choosing an implementation answer.
        """

        if request is not None and not isinstance(request, TlRequest):
            raise TypeError(f"request must be TlRequest, got {type(request).__name__}")
        events = tuple(error_events)
        if any(not isinstance(event, ErrorEvent) for event in events):
            raise TypeError("error_events must contain only ErrorEvent instances")
        if len({event.source for event in events}) != len(events):
            raise TransactionError("at most one model error event per source is legal")

        if reset:
            if request is not None or events:
                raise ModelSemanticsOpen(
                    "OPEN-07: reset concurrent with an offered request or error "
                    "event has no confirmed cancel semantics"
                )
            before = self._state
            after = self.reset_state()
            self._state = after
            return ModelPrediction(
                state_before=before,
                state_after=after,
                request=None,
                accepted=False,
                completed=False,
                a_ready=0,
                d_valid=0,
                response_opcode=None,
                response_size=None,
                response_source=None,
                response_data=None,
                nmi=0,
                extern_interrupt=0,
                routed_slots=(),
                open_topics=("OPEN-07",),
            )

        before = self._state
        accepted = request is not None and bool(request.d_ready)
        if accepted and request.is_write and events:
            raise ModelSemanticsOpen(
                "OPEN-02/03/12: accepted software write and hardware error event "
                "on the same edge have no confirmed priority contract"
            )

        if request is not None:
            response_opcode = request.expected_response_opcode
            response_size = request.size
            response_source = request.source
            d_valid = 1
            a_ready = request.d_ready
        else:
            response_opcode = None
            response_size = None
            response_source = None
            d_valid = 0
            a_ready = 0

        after = before
        control_write_slot: int | None = None
        blocked_injection_slots: set[int] = set()
        if accepted and request is not None and request.is_write:
            after, control_write_slot, blocked_injection_slots = self._apply_write(
                after, request
            )

        after, injection_slots = self._advance_eids(
            before,
            after,
            control_write_slot=control_write_slot,
            blocked_injection_slots=blocked_injection_slots,
        )

        routed: list[tuple[int, int]] = []
        for event in events:
            if event.severity != 0:
                routed.append((event.source, routed_slot(event)))
            after, _ = self._apply_event(before, after, event)

        after = replace(
            after,
            timestamp_counter=(before.timestamp_counter + 1) & MASK_64,
        )
        self._state = after
        # The monitor captures the stable window after the rising-edge commit.
        # D data therefore reflects state_after, including an accepted write's
        # merged value and any coincident read-domain state update.
        response_data = (
            self.read(request.address, state=after)
            if request is not None
            else None
        )

        nmi, extern_interrupt = _interrupt_outputs(after)
        open_topics = tuple(
            ["OPEN-03"] if injection_slots else []
        )
        return ModelPrediction(
            state_before=before,
            state_after=after,
            request=request,
            accepted=accepted,
            completed=accepted and bool(d_valid),
            a_ready=a_ready,
            d_valid=d_valid,
            response_opcode=response_opcode,
            response_size=response_size,
            response_source=response_source,
            response_data=response_data,
            nmi=nmi,
            extern_interrupt=extern_interrupt,
            routed_slots=tuple(routed),
            open_topics=open_topics,
        )


__all__ = [
    "AddressKind",
    "BASELINE_COMMIT",
    "BASELINE_LABEL",
    "CONFIG_NAME",
    "CONTROL_CECE",
    "CONTROL_CES_SHIFT",
    "CONTROL_ELSE",
    "CONTROL_READ_MASK",
    "CONTROL_SINV",
    "CONTROL_SRDP",
    "CONTROL_STATIC_MASK",
    "CONTROL_UEDS_SHIFT",
    "CONTROL_UECS_SHIFT",
    "DUT_NAME",
    "DecodedAddress",
    "MODEL_CLAIMS",
    "MODEL_CONTRACT",
    "ModelContract",
    "ModelPrediction",
    "ModelSemanticsOpen",
    "ModelState",
    "OracleBasis",
    "OracleClaim",
    "RECORD_BASES",
    "RECORD_COUNT",
    "RECORD_OFFSETS",
    "ReriErrorAdapterReferenceModel",
    "RecordState",
    "STATUS_CECO",
    "STATUS_CEC_SHIFT",
    "STATUS_CE",
    "STATUS_MO",
    "STATUS_RDIP",
    "STATUS_STORAGE_MASK",
    "STATUS_UEC",
    "STATUS_UED",
    "STATUS_V",
    "TOP_NAME",
    "decode_address",
    "merge_bytes",
    "routed_slot",
    "saturating_ce_count",
    "severity_rank",
]
