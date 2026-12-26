"""Immutable transactions for the ForwardModule Toffee UT environment.

All field widths, legal ranges and identities follow
ut_project/docs/spec/design/ForwardModule.md (inferred contract):
- 3 load query lanes with S0 request, S1 paddr/s1Kill and S2 response.
- 64 store slots with data entries and control entries.
- 2 UnalignQueue entries with per-entry valid.
- Public ctrlInfo SqPtr boundaries (deqPtr, physicalQueueUpper).
- No reset/ready/s1Resp/perf ports exist on this top.

Constructors reject illegal encodings and missing/out-of-range fields instead
of silently truncating or defaulting identity fields. Expected values are never
derived from observed DUT outputs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

LANE_COUNT = 3
STORE_SLOT_COUNT = 64
UNALIGN_ENTRY_COUNT = 2
FORWARD_BYTES = 16

# MemorySize 0..3 -> 1/2/4/8 bytes; 4..7 -> 16 bytes is inferred from the
# delivered design notes (FWD-ENCODING-OPEN, MemCommon.scala not provided) and
# is deliberately excluded from the minimal independent oracle below.
SIZE_BYTES = {0: 1, 1: 2, 2: 4, 3: 8, 4: 16, 5: 16, 6: 16, 7: 16}


def _check_bits(name: str, value: Any, bits: int) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if value < 0 or value >= (1 << bits):
        raise ValueError(f"{name}={value} out of {bits}-bit legal range [0, {(1 << bits) - 1}]")
    return value


def _check_bool(name: str, value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if value in (0, 1):
        return int(value)
    raise ValueError(f"{name} must be 0/1, got {value!r}")


@dataclass(frozen=True)
class SqPtr:
    """Full three-flag store-queue pointer identity (8 bits: 1 + 1 + 6)."""

    first_flag: int = 0
    second_flag: int = 0
    value: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "first_flag", _check_bool("sqptr.first_flag", self.first_flag))
        object.__setattr__(self, "second_flag", _check_bool("sqptr.second_flag", self.second_flag))
        object.__setattr__(self, "value", _check_bits("sqptr.value", self.value, 6))

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.first_flag, self.second_flag, self.value)

    def as_mapping(self) -> dict[str, int]:
        return {
            "first_flag": self.first_flag,
            "second_flag": self.second_flag,
            "value": self.value,
        }

    def __str__(self) -> str:
        return f"SqPtr(first={self.first_flag},second={self.second_flag},value={self.value})"


@dataclass(frozen=True)
class LoadQuery:
    """One legal load query for a lane: S0 request plus S1 paddr/s1Kill."""

    lane: int
    vaddr: int = 0
    sq_idx: SqPtr = SqPtr()
    size: int = 0
    load_wait_bit: int = 0
    load_wait_strict: int = 0
    wait_sq_idx: SqPtr = SqPtr()
    s1_paddr: int = 0
    s1_kill: int = 0

    def __post_init__(self) -> None:
        lane = _check_bits("lane", self.lane, 2)
        if lane >= LANE_COUNT:
            raise ValueError(f"lane={lane} out of range 0..{LANE_COUNT - 1}")
        object.__setattr__(self, "lane", lane)
        object.__setattr__(self, "vaddr", _check_bits("vaddr", self.vaddr, 50))
        object.__setattr__(self, "size", _check_bits("size", self.size, 3))
        object.__setattr__(self, "load_wait_bit", _check_bool("load_wait_bit", self.load_wait_bit))
        object.__setattr__(
            self, "load_wait_strict", _check_bool("load_wait_strict", self.load_wait_strict)
        )
        object.__setattr__(self, "s1_paddr", _check_bits("s1_paddr", self.s1_paddr, 48))
        object.__setattr__(self, "s1_kill", _check_bool("s1_kill", self.s1_kill))
        if not isinstance(self.sq_idx, SqPtr):
            raise TypeError("sq_idx must be an SqPtr")
        if not isinstance(self.wait_sq_idx, SqPtr):
            raise TypeError("wait_sq_idx must be an SqPtr")

    def s0_mapping(self) -> dict[str, Any]:
        return {
            "valid": 1,
            "vaddr": self.vaddr,
            "sq_idx": self.sq_idx.as_mapping(),
            "size": self.size,
            "load_wait_bit": self.load_wait_bit,
            "load_wait_strict": self.load_wait_strict,
            "wait_sq_idx": self.wait_sq_idx.as_mapping(),
        }


@dataclass(frozen=True)
class StoreEntry:
    """One store-bank slot: data entry fields plus control fields."""

    slot: int
    size: int = 0
    vaddr: int = 0
    paddr_high: int = 0
    byte_mask: int = 0
    data: int = 0
    cbo_type: int = 0
    data_valid: int = 0
    addr_valid: int = 0
    cross_16_byte: int = 0
    is_cbo: int = 0

    def __post_init__(self) -> None:
        slot = _check_bits("slot", self.slot, 7)
        if slot >= STORE_SLOT_COUNT:
            raise ValueError(f"slot={slot} out of range 0..{STORE_SLOT_COUNT - 1}")
        object.__setattr__(self, "slot", slot)
        object.__setattr__(self, "size", _check_bits("size", self.size, 3))
        object.__setattr__(self, "vaddr", _check_bits("vaddr", self.vaddr, 50))
        object.__setattr__(self, "paddr_high", _check_bits("paddr_high", self.paddr_high, 36))
        object.__setattr__(self, "byte_mask", _check_bits("byte_mask", self.byte_mask, 16))
        object.__setattr__(self, "data", _check_bits("data", self.data, 128))
        object.__setattr__(self, "cbo_type", _check_bits("cbo_type", self.cbo_type, 2))
        object.__setattr__(self, "data_valid", _check_bool("data_valid", self.data_valid))
        object.__setattr__(self, "addr_valid", _check_bool("addr_valid", self.addr_valid))
        object.__setattr__(
            self, "cross_16_byte", _check_bool("cross_16_byte", self.cross_16_byte)
        )
        object.__setattr__(self, "is_cbo", _check_bool("is_cbo", self.is_cbo))

    def data_mapping(self) -> dict[str, int]:
        return {
            "size": self.size,
            "vaddr": self.vaddr,
            "paddr_high": self.paddr_high,
            "byte_mask": self.byte_mask,
            "data": self.data,
            "cbo_type": self.cbo_type,
        }

    def ctrl_mapping(self) -> dict[str, int]:
        return {
            "data_valid": self.data_valid,
            "addr_valid": self.addr_valid,
            "cross_16_byte": self.cross_16_byte,
            "is_cbo": self.is_cbo,
        }

    @classmethod
    def idle(cls, slot: int) -> "StoreEntry":
        return cls(slot=slot)


@dataclass(frozen=True)
class UnalignEntry:
    """One UnalignQueue second-page input entry plus its valid gate."""

    index: int
    paddr: int = 0
    sq_idx: SqPtr = SqPtr()
    valid: int = 0

    def __post_init__(self) -> None:
        index = _check_bits("index", self.index, 2)
        if index >= UNALIGN_ENTRY_COUNT:
            raise ValueError(f"index={index} out of range 0..{UNALIGN_ENTRY_COUNT - 1}")
        object.__setattr__(self, "index", index)
        object.__setattr__(self, "paddr", _check_bits("paddr", self.paddr, 48))
        object.__setattr__(self, "valid", _check_bool("valid", self.valid))
        if not isinstance(self.sq_idx, SqPtr):
            raise TypeError("sq_idx must be an SqPtr")

    def entry_mapping(self) -> dict[str, Any]:
        return {"paddr": self.paddr, "sq_idx": self.sq_idx.as_mapping()}


@dataclass(frozen=True)
class CtrlInfo:
    """Published queue boundary pointers (no private recomputation)."""

    deq_ptr: SqPtr = SqPtr()
    physical_queue_upper: SqPtr = SqPtr()

    def __post_init__(self) -> None:
        if not isinstance(self.deq_ptr, SqPtr):
            raise TypeError("deq_ptr must be an SqPtr")
        if not isinstance(self.physical_queue_upper, SqPtr):
            raise TypeError("physical_queue_upper must be an SqPtr")

    def mapping(self) -> dict[str, Any]:
        return {
            "deq_ptr": self.deq_ptr.as_mapping(),
            "physical_queue_upper": self.physical_queue_upper.as_mapping(),
        }


@dataclass(frozen=True)
class ExpectedResponse:
    """Independent expected S2 response fields for one accepted query.

    ``source`` records the oracle provenance label and is never compared.
    Invalid payload fields are compared only per contract: full response fields
    when s2Resp.valid=1; addrInvalid/dataInvalid bits only when their valid=1.
    """

    forward_mask: int = 0
    forward_data: tuple[int, ...] = (0,) * FORWARD_BYTES
    forward_invalid: int = 0
    match_invalid: int = 0
    addr_invalid_valid: int = 0
    addr_invalid: SqPtr = SqPtr()
    data_invalid_valid: int = 0
    data_invalid: SqPtr = SqPtr()
    valid: int = 1
    source: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid", _check_bool("expected.valid", self.valid))
        object.__setattr__(
            self, "forward_mask", _check_bits("forward_mask", self.forward_mask, 16)
        )
        data = self.forward_data
        if isinstance(data, (bytes, bytearray, list)):
            data = tuple(int(b) for b in data)
        if not isinstance(data, tuple) or len(data) != FORWARD_BYTES:
            raise ValueError(f"forward_data must be {FORWARD_BYTES} bytes")
        data = tuple(_check_bits(f"forward_data[{i}]", b, 8) for i, b in enumerate(data))
        object.__setattr__(self, "forward_data", data)
        object.__setattr__(
            self, "forward_invalid", _check_bool("forward_invalid", self.forward_invalid)
        )
        object.__setattr__(self, "match_invalid", _check_bool("match_invalid", self.match_invalid))
        object.__setattr__(
            self,
            "addr_invalid_valid",
            _check_bool("addr_invalid_valid", self.addr_invalid_valid),
        )
        object.__setattr__(
            self,
            "data_invalid_valid",
            _check_bool("data_invalid_valid", self.data_invalid_valid),
        )
        if not isinstance(self.addr_invalid, SqPtr):
            raise TypeError("addr_invalid must be an SqPtr")
        if not isinstance(self.data_invalid, SqPtr):
            raise TypeError("data_invalid must be an SqPtr")
        if not isinstance(self.source, str):
            raise TypeError("expected source label must be a string")
        if not self.source.strip():
            raise ValueError(
                "expected source label is required: identify the independent "
                "oracle provenance; an empty label is rejected instead of defaulting"
            )


@dataclass(frozen=True)
class LaneResponse:
    """Immutable decoded S2 response snapshot for one lane."""

    lane: int
    valid: int
    forward_mask: int
    forward_data: tuple[int, ...]
    forward_invalid: int
    match_invalid: int
    addr_invalid_valid: int
    addr_invalid: SqPtr
    data_invalid_valid: int
    data_invalid: SqPtr

    def as_dict(self) -> dict[str, Any]:
        return {
            "lane": self.lane,
            "valid": self.valid,
            "forward_mask": self.forward_mask,
            "forward_data": list(self.forward_data),
            "forward_invalid": self.forward_invalid,
            "match_invalid": self.match_invalid,
            "addr_invalid_valid": self.addr_invalid_valid,
            "addr_invalid": self.addr_invalid.as_tuple(),
            "data_invalid_valid": self.data_invalid_valid,
            "data_invalid": self.data_invalid.as_tuple(),
        }


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable all-channel snapshot captured on one rising clock edge."""

    tick: int
    responses: tuple[LaneResponse, ...]
    s0_valid: tuple[int, ...]
    s1_kill: tuple[int, ...]
    unalign_valid: tuple[int, ...]
    raw: Any  # immutable toffee BundleValue of all 825 leaves

    def response(self, lane: int) -> LaneResponse:
        if not isinstance(lane, int) or lane < 0 or lane >= LANE_COUNT:
            raise ValueError(f"lane={lane!r} out of range")
        return self.responses[lane]


def _decode_response(lane: int, lane_data: Mapping[str, Any]) -> LaneResponse:
    resp = lane_data["s2_resp"]
    mask = 0
    data = []
    for index in range(FORWARD_BYTES):
        mask |= (int(resp[f"forward_mask_{index}"]) & 1) << index
        data.append(int(resp[f"forward_data_{index}"]) & 0xFF)
    addr_inv = resp["addr_invalid"]
    data_inv = resp["data_invalid"]
    return LaneResponse(
        lane=lane,
        valid=int(resp["valid"]) & 1,
        forward_mask=mask,
        forward_data=tuple(data),
        forward_invalid=int(resp["forward_invalid"]) & 1,
        match_invalid=int(resp["match_invalid"]) & 1,
        addr_invalid_valid=int(addr_inv["valid"]) & 1,
        addr_invalid=SqPtr(
            addr_inv["bits"]["first_flag"],
            addr_inv["bits"]["second_flag"],
            addr_inv["bits"]["value"],
        ),
        data_invalid_valid=int(data_inv["valid"]) & 1,
        data_invalid=SqPtr(
            data_inv["bits"]["first_flag"],
            data_inv["bits"]["second_flag"],
            data_inv["bits"]["value"],
        ),
    )


def build_cycle_snapshot(bundle_value: Any, *, tick: int) -> CycleSnapshot:
    """Decode one immutable all-leaf BundleValue into a CycleSnapshot."""
    raw = bundle_value.as_dict()
    responses = tuple(
        _decode_response(lane, raw["query"][f"lane_{lane}"])
        for lane in range(LANE_COUNT)
    )
    s0_valid = tuple(
        int(raw["query"][f"lane_{lane}"]["s0_req"]["valid"]) & 1
        for lane in range(LANE_COUNT)
    )
    s1_kill = tuple(
        int(raw["query"][f"lane_{lane}"]["s1_kill"]) & 1
        for lane in range(LANE_COUNT)
    )
    unalign_valid = (
        int(raw["unalign_valid"]["valid_0"]) & 1,
        int(raw["unalign_valid"]["valid_1"]) & 1,
    )
    return CycleSnapshot(
        tick=tick,
        responses=responses,
        s0_valid=s0_valid,
        s1_kill=s1_kill,
        unalign_valid=unalign_valid,
        raw=bundle_value,
    )


# ----------------------------------------------------------------------
# Transaction lifecycle handles and explicit load requests
# ----------------------------------------------------------------------
# Emission ("offered") is distinct from S0 pipeline acceptance, S2 response
# delivery and S1-kill cancellation. Handles never clear or fabricate
# obligations; the environment/checker own the authoritative state.
TRANSACTION_OFFERED = "offered"
TRANSACTION_ACCEPTED = "accepted"
TRANSACTION_COMPLETED = "completed"
TRANSACTION_CANCELLED = "cancelled"
TRANSACTION_STATES = (
    TRANSACTION_OFFERED,
    TRANSACTION_ACCEPTED,
    TRANSACTION_COMPLETED,
    TRANSACTION_CANCELLED,
)


@dataclass
class TransactionHandle:
    """Mutable lifecycle record for one emitted load query.

    ``uid`` is the environment-assigned identity used by the checker. The
    handle records offered -> accepted -> completed/cancelled transitions and
    the actual response delivered at the S2 edge (or the S2 due edge with
    valid=0 for a cancelled UID).
    """

    uid: int
    lane: int
    query: LoadQuery
    expected: ExpectedResponse | None
    state: str = TRANSACTION_OFFERED
    offered_cycle: int | None = None
    accepted_cycle: int | None = None
    completed_cycle: int | None = None
    cancelled_cycle: int | None = None
    response_cycle: int | None = None
    response: LaneResponse | None = None

    def __post_init__(self) -> None:
        if isinstance(self.uid, bool) or not isinstance(self.uid, int) or self.uid < 0:
            raise ValueError(f"uid={self.uid!r} must be a non-negative integer")
        if not isinstance(self.query, LoadQuery):
            raise TypeError("handle query must be a LoadQuery")
        if self.lane != self.query.lane:
            raise ValueError(
                f"handle lane {self.lane} does not match query lane {self.query.lane}"
            )
        if self.expected is not None and not isinstance(self.expected, ExpectedResponse):
            raise TypeError("handle expected must be an ExpectedResponse or None")
        if self.state not in TRANSACTION_STATES:
            raise ValueError(f"unknown transaction state {self.state!r}")

    @property
    def settled(self) -> bool:
        return self.state in (TRANSACTION_COMPLETED, TRANSACTION_CANCELLED)


@dataclass(frozen=True)
class LoadRequest:
    """A load query paired with its explicit independent expected response.

    ``expected`` has no default: a non-killed query must carry an explicit
    ``ExpectedResponse``; only an S1-killed query may pass ``expected=None``
    (its cancellation is checked by the pipeline model, not a response).
    """

    query: LoadQuery
    expected: ExpectedResponse | None

    def __post_init__(self) -> None:
        if not isinstance(self.query, LoadQuery):
            raise TypeError("request query must be a LoadQuery")
        if self.expected is None:
            if not self.query.s1_kill:
                raise ValueError(
                    "missing independent ExpectedResponse for non-killed query "
                    f"(lane={self.query.lane})"
                )
        elif not isinstance(self.expected, ExpectedResponse):
            raise TypeError("request expected must be an ExpectedResponse or None")


# ----------------------------------------------------------------------
# Minimal legal transaction and independent fixed-rule oracle (stage 9)
# ----------------------------------------------------------------------
# Traceability (ut_project/docs/spec/verification/ForwardModule.md):
# - normal forward: C-PIPE-ORDER/FWD-PIPE-ORDER/S-PIPE-ORDER,
#   C-BYTE-RANGE/FWD-BYTE-RANGE/S-BYTE-RANGE
# - S1 kill: C-KILL/FWD-KILL/S-KILL
# - selected dataValid=0: C-SELECT-NODATA/FWD-SELECT-NODATA/S-SELECT-NODATA,
#   C-WAIT-IDENTITY/FWD-WAIT-IDENTITY
# This is a deliberately narrow independent rule over the driven inputs
# (canonical single aligned 4-byte store/load, no wait/CBO/UQ/cross-16B); it
# never reads DUT outputs and excludes size 4..7/CBO (FWD-ENCODING-OPEN).

MINIMAL_VADDR = 0x1000
MINIMAL_PADDR_HIGH = 1
MINIMAL_PADDR = (MINIMAL_PADDR_HIGH << 12) | (MINIMAL_VADDR & 0xFFF)
MINIMAL_SIZE = 2  # MemorySize 2 -> 4 bytes (inferred 0..3 encoding)
MINIMAL_SLOT = 0
MINIMAL_BYTE_MASK = 0x000F
MINIMAL_DATA = sum((0x20 + index) << (8 * index) for index in range(FORWARD_BYTES))
MINIMAL_DEQ_PTR = SqPtr(first_flag=0, second_flag=0, value=0)
MINIMAL_PHYSICAL_QUEUE_UPPER = SqPtr(first_flag=0, second_flag=1, value=0)  # deq + 64
MINIMAL_LOAD_SQ_IDX = SqPtr(first_flag=0, second_flag=0, value=1)


@dataclass(frozen=True)
class MinimalLegalCase:
    """Minimal legal store-bank + load-query case with independent expected."""

    store: StoreEntry
    query: LoadQuery
    ctrl_info: CtrlInfo
    unalign_entries: tuple[UnalignEntry, ...]
    expected: ExpectedResponse


def minimal_store_identity(store: StoreEntry, ctrl_info: CtrlInfo) -> SqPtr:
    """Return the slot's full SqPtr identity in the canonical minimal generation."""
    if not isinstance(store, StoreEntry):
        raise TypeError("minimal_store_identity requires a StoreEntry")
    if not isinstance(ctrl_info, CtrlInfo):
        raise TypeError("minimal_store_identity requires a CtrlInfo")
    if ctrl_info.deq_ptr != MINIMAL_DEQ_PTR:
        raise ValueError("minimal identity rule only covers deq_ptr=(0,0,0)")
    return SqPtr(
        first_flag=ctrl_info.deq_ptr.first_flag,
        second_flag=ctrl_info.deq_ptr.second_flag,
        value=store.slot,
    )


def independent_minimal_expected(
    store: StoreEntry,
    query: LoadQuery,
    ctrl_info: CtrlInfo,
    *,
    source: str = "independent-minimal-rule",
) -> ExpectedResponse:
    """Compute the minimal aligned single-store forward expectation from inputs.

    Independent fixed rule over the driven store/query/boundary fields (not a
    read of DUT outputs and not a copy of RTL selection masks):
    - only the canonical 4-byte aligned same-16B store (slot 0, vaddr 0x1000,
      byteMask 0x000F, no CBO/cross16B) and load (vaddr 0x1000, size 2,
      sq_idx=(0,0,1), s1_paddr 0x1000, no wait/kill) are supported;
    - byte range [0,3] for both, same page tag/16B offset, unique candidate;
    - expected forwardMask = store.byteMask & 0xF; valid bytes 0..3 carry
      store data bytes 0..3; other forwardData bytes follow the same aligned
      store data (not compared when mask=0);
    - when store.data_valid=0 the selected candidate still produces
      dataInvalid.valid=1 with the selected store's full SqPtr identity.
    """
    if not isinstance(store, StoreEntry):
        raise TypeError("independent_minimal_expected requires a StoreEntry")
    if not isinstance(query, LoadQuery):
        raise TypeError("independent_minimal_expected requires a LoadQuery")
    if not isinstance(ctrl_info, CtrlInfo):
        raise TypeError("independent_minimal_expected requires a CtrlInfo")
    if store.slot != MINIMAL_SLOT:
        raise ValueError("minimal rule only covers store slot 0")
    if store.vaddr != MINIMAL_VADDR or query.vaddr != MINIMAL_VADDR:
        raise ValueError(f"minimal rule only covers vaddr=0x{MINIMAL_VADDR:x}")
    if store.size != MINIMAL_SIZE or query.size != MINIMAL_SIZE:
        raise ValueError("minimal rule only covers size=2 (4 bytes, inferred encoding)")
    if store.paddr_high != MINIMAL_PADDR_HIGH:
        raise ValueError("minimal rule only covers paddr_high=1")
    if store.byte_mask != MINIMAL_BYTE_MASK:
        raise ValueError("minimal rule only covers byte_mask=0x000F")
    if store.is_cbo or store.cross_16_byte or store.cbo_type != 0:
        raise ValueError("minimal rule excludes CBO and cross-16B stores")
    if not store.addr_valid:
        raise ValueError("minimal legal store requires addr_valid=1")
    if query.sq_idx != MINIMAL_LOAD_SQ_IDX:
        raise ValueError("minimal rule only covers load sq_idx=(0,0,1)")
    if query.s1_paddr != MINIMAL_PADDR:
        raise ValueError(f"minimal rule only covers s1_paddr=0x{MINIMAL_PADDR:x}")
    if query.load_wait_bit or query.load_wait_strict or query.s1_kill:
        raise ValueError("minimal forward rule excludes wait/kill flags")
    if ctrl_info.deq_ptr != MINIMAL_DEQ_PTR:
        raise ValueError("minimal rule only covers deq_ptr=(0,0,0)")
    if ctrl_info.physical_queue_upper != MINIMAL_PHYSICAL_QUEUE_UPPER:
        raise ValueError("minimal rule only covers physical_queue_upper=(0,1,0)")
    nbytes = SIZE_BYTES[query.size]
    if nbytes != 4:
        raise ValueError("minimal rule only covers 4-byte accesses")
    load_start = query.vaddr & 0xF
    store_start = store.vaddr & 0xF
    if load_start != store_start:
        raise ValueError("minimal rule only covers aligned same-start store/load")
    if load_start + nbytes > FORWARD_BYTES:
        raise ValueError("minimal rule excludes cross-16B ranges")
    # Independent byte-range/rotation rule (same start => identity rotation).
    mask = 0
    for offset in range(nbytes):
        position = load_start + offset
        store_byte = store_start + offset
        if (store.byte_mask >> store_byte) & 1:
            mask |= 1 << position
    data = [0] * FORWARD_BYTES
    for position in range(FORWARD_BYTES):
        store_byte = position - load_start + store_start
        if 0 <= store_byte < FORWARD_BYTES:
            data[position] = (store.data >> (8 * store_byte)) & 0xFF
    data_invalid_valid = 0 if store.data_valid else 1
    data_invalid = (
        minimal_store_identity(store, ctrl_info) if data_invalid_valid else SqPtr()
    )
    return ExpectedResponse(
        forward_mask=mask,
        forward_data=tuple(data),
        forward_invalid=0,
        match_invalid=0,
        addr_invalid_valid=0,
        addr_invalid=SqPtr(),
        data_invalid_valid=data_invalid_valid,
        data_invalid=data_invalid,
        valid=1,
        source=source,
    )


def minimal_legal_forward_case(
    *,
    lane: int = 0,
    data_valid: int = 1,
    source: str = "independent-minimal-rule",
) -> MinimalLegalCase:
    """Build the canonical minimal legal store + load query transaction case."""
    store = StoreEntry(
        slot=MINIMAL_SLOT,
        size=MINIMAL_SIZE,
        vaddr=MINIMAL_VADDR,
        paddr_high=MINIMAL_PADDR_HIGH,
        byte_mask=MINIMAL_BYTE_MASK,
        data=MINIMAL_DATA,
        cbo_type=0,
        data_valid=data_valid,
        addr_valid=1,
        cross_16_byte=0,
        is_cbo=0,
    )
    query = LoadQuery(
        lane=lane,
        vaddr=MINIMAL_VADDR,
        sq_idx=MINIMAL_LOAD_SQ_IDX,
        size=MINIMAL_SIZE,
        load_wait_bit=0,
        load_wait_strict=0,
        wait_sq_idx=SqPtr(),
        s1_paddr=MINIMAL_PADDR,
        s1_kill=0,
    )
    ctrl_info = CtrlInfo(
        deq_ptr=MINIMAL_DEQ_PTR,
        physical_queue_upper=MINIMAL_PHYSICAL_QUEUE_UPPER,
    )
    unalign_entries = (
        UnalignEntry(index=0, valid=0),
        UnalignEntry(index=1, valid=0),
    )
    expected = independent_minimal_expected(store, query, ctrl_info, source=source)
    return MinimalLegalCase(
        store=store,
        query=query,
        ctrl_info=ctrl_info,
        unalign_entries=unalign_entries,
        expected=expected,
    )


def minimal_legal_kill_query(case: MinimalLegalCase) -> LoadQuery:
    """Return the same minimal query with s1_kill=1 for the kill contract case."""
    if not isinstance(case, MinimalLegalCase):
        raise TypeError("minimal_legal_kill_query requires a MinimalLegalCase")
    return LoadQuery(
        lane=case.query.lane,
        vaddr=case.query.vaddr,
        sq_idx=case.query.sq_idx,
        size=case.query.size,
        load_wait_bit=case.query.load_wait_bit,
        load_wait_strict=case.query.load_wait_strict,
        wait_sq_idx=case.query.wait_sq_idx,
        s1_paddr=case.query.s1_paddr,
        s1_kill=1,
    )


def zero_tree(node: Any) -> Any:
    """Return a zero-filled copy of a nested mapping/sample tree."""
    if isinstance(node, Mapping):
        return {key: zero_tree(value) for key, value in node.items()}
    return 0


# ----------------------------------------------------------------------
# Independent forward reference model (stage 14 scenario implementation)
# ----------------------------------------------------------------------
# This model is computed only from the driven public inputs (query, store
# bank snapshots at S1/S2, UQ inputs, public ctrlInfo boundaries and S1 paddr).
# It never reads DUT outputs or internal select/age/overlap nets. The CBO zero
# encoding (cboType==3) and MemorySize 4..7=16B remain inferred under
# FWD-ENCODING-OPEN; tests using those mark the gap explicitly.

ALL_SLOTS_MASK = (1 << STORE_SLOT_COUNT) - 1


def sq_ptr_from_int(value: int) -> SqPtr:
    value &= 0xFF
    return SqPtr(first_flag=(value >> 7) & 1, second_flag=(value >> 6) & 1, value=value & 0x3F)


def sq_ptr_to_int(ptr: SqPtr) -> int:
    if not isinstance(ptr, SqPtr):
        raise TypeError("sq_ptr_to_int requires an SqPtr")
    return (ptr.first_flag << 7) | (ptr.second_flag << 6) | ptr.value


def sq_ptr_dec(ptr: SqPtr) -> SqPtr:
    """Full SqPtr identity minus one (value borrows through second/first flag)."""
    return sq_ptr_from_int(sq_ptr_to_int(ptr) - 1)


def sq_ptr_op_value(ptr: SqPtr) -> int:
    return (ptr.second_flag << 6) | ptr.value


def sq_ptr_is_before(left: SqPtr, right: SqPtr) -> bool:
    """Circular 128-entry age order: left strictly before right."""
    return bool((left.first_flag ^ right.first_flag) ^ (sq_ptr_op_value(left) < sq_ptr_op_value(right)))


def sq_ptr_is_after(left: SqPtr, right: SqPtr) -> bool:
    return bool((left.first_flag ^ right.first_flag) ^ (sq_ptr_op_value(left) > sq_ptr_op_value(right)))


def sq_ptr_is_not_before(left: SqPtr, right: SqPtr) -> bool:
    return not sq_ptr_is_before(left, right)


def ring_distance(origin: SqPtr, target: SqPtr) -> int:
    """Forward ring distance origin->target in [0,256); legal order needs <128."""
    return (sq_ptr_to_int(target) - sq_ptr_to_int(origin)) & 0xFF


def slot_identity(deq_ptr: SqPtr, slot: int) -> SqPtr:
    """Full SqPtr identity of a physical slot in the current 64-slot window."""
    if isinstance(slot, bool) or not isinstance(slot, int) or slot < 0 or slot >= STORE_SLOT_COUNT:
        raise ValueError(f"slot={slot!r} out of range")
    key = (slot - deq_ptr.value) & 0x3F
    return sq_ptr_from_int(sq_ptr_to_int(deq_ptr) + key)


def _normalize_bank(bank):
    if bank is None:
        return {}
    if isinstance(bank, Mapping):
        return {int(k): v for k, v in bank.items()}
    return {entry.slot: entry for entry in bank}


def _bank_store(bank: Mapping[int, StoreEntry], slot: int) -> StoreEntry:
    entry = bank.get(slot)
    return entry if entry is not None else StoreEntry.idle(slot)


def forward_model_expected(
    query: LoadQuery,
    *,
    s0_ctrl: CtrlInfo,
    s1_ctrl: CtrlInfo | None = None,
    s1_stores: Mapping[int, StoreEntry] | None = None,
    s1_unalign: tuple[UnalignEntry, ...] = (),
    s1_paddr: int | None = None,
    s2_ctrl: CtrlInfo | None = None,
    s2_stores: Mapping[int, StoreEntry] | None = None,
    source: str = "independent-forward-model",
) -> ExpectedResponse:
    """Compute the independent S2 response from public input histories.

    S0 captures the public age domain and load byte range; S1 selects the
    youngest older matching store using the S1 store/UQ inputs; S2 combines
    the S1 snapshot data/mask/control with the S2 live physical CAM and
    precise-MDP inputs. See docs/spec/design/ForwardModule.md#3-4.
    """
    if not isinstance(query, LoadQuery):
        raise TypeError("query must be a LoadQuery")
    if query.s1_kill:
        raise ValueError("forward_model_expected models non-killed queries only")
    if not isinstance(s0_ctrl, CtrlInfo):
        raise TypeError("s0_ctrl must be CtrlInfo")
    s1_ctrl = s0_ctrl if s1_ctrl is None else s1_ctrl
    s2_ctrl = s1_ctrl if s2_ctrl is None else s2_ctrl
    s1_bank = _normalize_bank(s1_stores)
    s2_bank = s1_bank if s2_stores is None else _normalize_bank(s2_stores)
    if s1_paddr is None:
        s1_paddr = query.s1_paddr

    deq0 = s0_ctrl.deq_ptr
    upper0 = s0_ctrl.physical_queue_upper
    key_load = ring_distance(deq0, query.sq_idx)
    key_upper = ring_distance(deq0, upper0)
    if key_load > 128 or key_upper > 128:
        raise ValueError(
            "illegal ring order: deqPtr/physicalQueueUpper/load sqIdx must be within 128 entries"
        )
    load_out_of_range = sq_ptr_is_after(query.sq_idx, upper0)
    domain_limit = key_upper if load_out_of_range else key_load
    domain_slots = [
        slot for slot in range(STORE_SLOT_COUNT) if ((slot - deq0.value) & 0x3F) < domain_limit
    ]
    forward_limit_value = upper0.value if load_out_of_range else query.sq_idx.value
    different_flag0 = (
        (deq0.first_flag, deq0.second_flag)
        != (query.sq_idx.first_flag, query.sq_idx.second_flag)
    )

    def _low_segment(slot: int) -> bool:
        return (
            different_flag0
            and slot < deq0.value
            and slot < forward_limit_value
        )

    # ---- S0/S1 load geometry ----
    load_start = query.vaddr & 0xF
    load_bytes = SIZE_BYTES[query.size]
    load_end = load_start + load_bytes - 1
    load_page_tag = query.vaddr >> 12
    load_page_offset = (query.vaddr >> 4) & 0xFF

    def _store_page_tag(store: StoreEntry) -> int:
        return store.vaddr >> 12

    def _store_page_offset(store: StoreEntry) -> int:
        return (store.vaddr >> 4) & 0xFF

    def _is_next16b(store: StoreEntry) -> bool:
        return (
            store.cross_16_byte == 1
            and _store_page_offset(store) + 1 == load_page_offset
            and _store_page_tag(store) == load_page_tag
        )

    def _is_same16b(store: StoreEntry) -> bool:
        return (
            _store_page_offset(store) == load_page_offset
            and _store_page_tag(store) == load_page_tag
        )

    def _same_line_vaddr(store: StoreEntry) -> bool:
        return (store.vaddr >> 6) == (query.vaddr >> 6)

    def _overlap(store: StoreEntry) -> bool:
        store_start = store.vaddr & 0xF
        store_end = store_start + SIZE_BYTES[store.size] - 1
        if _is_next16b(store):
            load_range_start = load_start + 16
            load_range_end = load_end + 16
        else:
            load_range_start = load_start
            load_range_end = load_end
        return store_start <= load_range_end and store_end >= load_range_start

    # ---- S1 virtual matching and youngest selection ----
    candidates = []
    overlap_candidates = []
    for slot in domain_slots:
        store = _bank_store(s1_bank, slot)
        if not store.addr_valid:
            continue
        next16b = _is_next16b(store)
        vaddr_match = (
            (_is_same16b(store) or next16b) or (store.is_cbo and _same_line_vaddr(store))
        ) and store.addr_valid
        overlap = _overlap(store)
        if overlap:
            overlap_candidates.append(slot)
            if vaddr_match:
                candidates.append((slot, (slot - deq0.value) & 0x3F))
    selected_slot = None
    if candidates:
        selected_slot = max(candidates, key=lambda item: item[1])[0]
    multi_match = len(candidates) >= 2
    selected_store = _bank_store(s1_bank, selected_slot) if selected_slot is not None else None
    selected_next16b = bool(selected_store is not None and _is_next16b(selected_store))

    data_valid_vec = bool(
        selected_store is not None
        and selected_store.data_valid
        and (selected_store.cbo_type == 3 or not selected_store.is_cbo)
    )
    data_invalid_valid_base = selected_store is not None and not data_valid_vec
    if selected_slot is None:
        data_invalid_bits = SqPtr()
    else:
        if _low_segment(selected_slot):
            flags = (upper0.first_flag, upper0.second_flag)
        else:
            flags = (s1_ctrl.deq_ptr.first_flag, s1_ctrl.deq_ptr.second_flag)
        data_invalid_bits = SqPtr(
            first_flag=flags[0], second_flag=flags[1], value=selected_slot
        )

    strict_wait_s1 = bool(query.load_wait_strict) and (
        load_out_of_range
        or any(not _bank_store(s1_bank, slot).addr_valid for slot in domain_slots)
    )
    unalign_match = any(
        entry.valid
        and sq_ptr_is_before(entry.sq_idx, query.sq_idx)
        and (entry.paddr >> 4) == (s1_paddr >> 4)
        for entry in s1_unalign
    )

    # ---- S2 live physical CAM, safe-forward and precise MDP ----
    def _physical_match(store: StoreEntry) -> bool:
        store_paddr = (store.paddr_high << 12) | (store.vaddr & 0xFFF)
        store_hi = store_paddr >> 4
        load_hi = s1_paddr >> 4
        same16b_pa = store_hi == load_hi
        # Independent page-local next-16B compare: no carry across 4KB page tag.
        next16b_pa = (
            store.cross_16_byte == 1
            and (store_paddr >> 12) == (s1_paddr >> 12)
            and ((store_paddr >> 4) & 0xFF) + 1 == ((s1_paddr >> 4) & 0xFF)
        )
        same_line_pa = (store_paddr >> 6) == (s1_paddr >> 6)
        return same16b_pa or next16b_pa or (store.is_cbo == 1 and same_line_pa)

    paddr_match_slots = {
        slot
        for slot in overlap_candidates
        if _physical_match(_bank_store(s2_bank, slot))
    }
    vaddr_forward_slots = {slot for slot, _ in candidates}
    paddr_no_match = paddr_match_slots != vaddr_forward_slots

    if selected_store is None:
        full_overlap = False
    else:
        store_start_s1 = selected_store.vaddr & 0xF
        store_end_s1 = store_start_s1 + SIZE_BYTES[selected_store.size] - 1
        if selected_next16b:
            load_range_start = load_start + 16
            load_range_end = load_end + 16
        else:
            load_range_start = load_start
            load_range_end = load_end
        full_overlap = (
            store_start_s1 <= load_range_start and store_end_s1 >= load_range_end
        )
    safe_forward = (not multi_match) or full_overlap
    cbo_fail = bool(
        selected_store is not None
        and selected_store.is_cbo
        and selected_store.cbo_type != 3
    )
    forward_invalid = (not safe_forward) or cbo_fail or unalign_match
    match_invalid = paddr_no_match and safe_forward
    forward_valid = selected_store is not None

    out_mask = 0
    out_data = [0] * FORWARD_BYTES
    if selected_store is not None:
        store_start_s1 = selected_store.vaddr & 0xF
        byte_mask = selected_store.byte_mask
        store_data = selected_store.data
        for q in range(FORWARD_BYTES):
            if q < load_start or q > load_end:
                continue
            pos = q + (16 if selected_next16b else 0)
            index = pos - store_start_s1
            if 0 <= index < FORWARD_BYTES and ((byte_mask >> index) & 1):
                out_mask |= 1 << q
                out_data[q] = (store_data >> (8 * index)) & 0xFF
    forward_mask = out_mask if forward_valid else 0

    if query.load_wait_strict:
        addr_invalid_valid = strict_wait_s1
        addr_invalid_bits = sq_ptr_dec(query.sq_idx)
    elif query.load_wait_bit:
        deq2 = s2_ctrl.deq_ptr
        upper2 = s2_ctrl.physical_queue_upper
        wait = query.wait_sq_idx
        retired = sq_ptr_is_before(wait, deq2)
        hit_out_of_range = sq_ptr_is_not_before(wait, upper2) and not retired
        hit_in_physical = sq_ptr_is_not_before(wait, deq2) and sq_ptr_is_before(wait, upper2)
        precise_wait = hit_in_physical and not _bank_store(s2_bank, wait.value).addr_valid
        addr_invalid_valid = precise_wait or hit_out_of_range
        addr_invalid_bits = wait
    else:
        addr_invalid_valid = False
        addr_invalid_bits = query.wait_sq_idx

    data_invalid_valid = data_invalid_valid_base and forward_valid
    return ExpectedResponse(
        forward_mask=forward_mask,
        forward_data=tuple(out_data),
        forward_invalid=int(bool(forward_invalid)),
        match_invalid=int(bool(match_invalid)),
        addr_invalid_valid=int(bool(addr_invalid_valid)),
        addr_invalid=addr_invalid_bits,
        data_invalid_valid=int(bool(data_invalid_valid)),
        data_invalid=data_invalid_bits,
        valid=1,
        source=source,
    )


__all__ = [
    "LANE_COUNT",
    "STORE_SLOT_COUNT",
    "UNALIGN_ENTRY_COUNT",
    "FORWARD_BYTES",
    "SIZE_BYTES",
    "SqPtr",
    "LoadQuery",
    "StoreEntry",
    "UnalignEntry",
    "CtrlInfo",
    "ExpectedResponse",
    "LaneResponse",
    "CycleSnapshot",
    "build_cycle_snapshot",
    "zero_tree",
    "TRANSACTION_OFFERED",
    "TRANSACTION_ACCEPTED",
    "TRANSACTION_COMPLETED",
    "TRANSACTION_CANCELLED",
    "TRANSACTION_STATES",
    "TransactionHandle",
    "LoadRequest",
    "MinimalLegalCase",
    "MINIMAL_VADDR",
    "MINIMAL_PADDR_HIGH",
    "MINIMAL_PADDR",
    "MINIMAL_SIZE",
    "MINIMAL_SLOT",
    "MINIMAL_BYTE_MASK",
    "MINIMAL_DATA",
    "MINIMAL_DEQ_PTR",
    "MINIMAL_PHYSICAL_QUEUE_UPPER",
    "MINIMAL_LOAD_SQ_IDX",
    "minimal_store_identity",
    "independent_minimal_expected",
    "minimal_legal_forward_case",
    "minimal_legal_kill_query",
]
