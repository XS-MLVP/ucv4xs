"""Independent inferred reference model and property checker for ``Slice_3``.

This module is deliberately free of Picker, Toffee, and DUT references.  Every
answer is computed from a validated input transaction, input history, or an
explicit protocol property.  It never consumes an actual output to manufacture
an expectation.

The workspace was launched in ``derive`` mode and contains no independent L2 or
CHI specification.  Accordingly, the rules implemented here are marked
``inferred`` in :data:`MODEL_RULES`; they are useful for discriminating gross
mapping or protocol errors, but they are not evidence that the hardware passed
acceptance.  Contracts that remain open raise :class:`ModelGapError` instead of
silently inventing an expected value.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping


class Basis(str, Enum):
    """Evidence status of one model rule."""

    INFERRED = "inferred"
    OPEN = "open"


class ModelValidationError(ValueError):
    """An input or model-state value is outside its declared contract."""


class ModelProtocolViolation(AssertionError):
    """An observed protocol transition violates an independent invariant."""


class ModelStateError(RuntimeError):
    """The model was asked to complete or read an unknown obligation."""


class ModelGapError(NotImplementedError):
    """The available evidence does not define an unambiguous expected value."""


@dataclass(frozen=True)
class ModelRule:
    """Traceable scope and limitation of one independent model rule."""

    rule_id: str
    design_reference: str
    basis: Basis
    scope: str
    limitation: str


MODEL_RULES: tuple[ModelRule, ...] = (
    ModelRule(
        rule_id="RM-A-ADDRESS",
        design_reference="FC-A-ACCEPT; FC-E-ERROR; FC-T-REQ",
        basis=Basis.INFERRED,
        scope=(
            "TileLink A address fields, canonical 46-bit task address, "
            "46-bit error address, and CHI REQ address with slice id"
        ),
        limitation=(
            "Derived from the staged interface mapping; an independent L2 bus "
            "contract is still required to confirm address coordinates."
        ),
    ),
    ModelRule(
        rule_id="RM-P-ADDRESS",
        design_reference="FC-P-REQ",
        basis=Basis.INFERRED,
        scope="Prefetch tag/set rearrangement and fixed task fields",
        limitation="The fate of prefetch set[1:0] remains inferred pending OP-02.",
    ),
    ModelRule(
        rule_id="RM-R-DAT",
        design_reference="FC-M-REFILL; FC-R-RSP-DAT",
        basis=Basis.INFERRED,
        scope=(
            "RXDAT first/last beat semantics, low-byte MSHR identity, refill "
            "line assembly, and byte-parity corrupt propagation"
        ),
        limitation=(
            "High txnID nibble behavior, late/duplicate beats, and full CHI "
            "error semantics remain inferred or open."
        ),
    ),
    ModelRule(
        rule_id="RM-R-SNP-ADDRESS",
        design_reference="FC-R-SNP; OP-04",
        basis=Basis.INFERRED,
        scope="Snoop address coordinate mapping",
        limitation="Independent CHI snoop encoding is required before confirmation.",
    ),
    ModelRule(
        rule_id="RM-R-CRED",
        design_reference="FC-R-CRED",
        basis=Basis.INFERRED,
        scope="Per-MSHR credit query identity and grant consumption",
        limitation="Timeout and release policy are not specified.",
    ),
    ModelRule(
        rule_id="RM-T-TXNID",
        design_reference="FC-M-ALLOC; FC-T-REQ; OP-05",
        basis=Basis.INFERRED,
        scope="Outgoing txnID high nibble and occupied-slot property",
        limitation="Independent CHI txnID allocation contract is unavailable.",
    ),
    ModelRule(
        rule_id="RM-E-L2MISS",
        design_reference="FC-E-ERROR",
        basis=Basis.INFERRED,
        scope="L2 miss property from modeled MSHR state",
        limitation="Internal MSHR state is not directly observable at the top port.",
    ),
    ModelRule(
        rule_id="RM-P-HINT-CLASS",
        design_reference="FC-P-HINT",
        basis=Basis.INFERRED,
        scope="D-cache source classification for an L1 hint",
        limitation="Hint queue priority and suppression timing remain inferred.",
    ),
    ModelRule(
        rule_id="RM-M-LINE-HISTORY",
        design_reference="FC-M-REFILL; FC-M-EVICT",
        basis=Basis.INFERRED,
        scope="Tag-indexed resident line data computed from inject history",
        limitation=(
            "Physical way and replacement victim are implementation freedom; "
            "no exact way is predicted without an explicit independent policy."
        ),
    ),
    ModelRule(
        rule_id="RM-E-PERF-OPEN",
        design_reference="FC-E-PERF; OP-07",
        basis=Basis.OPEN,
        scope="Performance counters",
        limitation="No independent counter event map, initialization, or clear contract.",
    ),
    ModelRule(
        rule_id="RM-E-ERROR-TIMING-OPEN",
        design_reference="FC-E-ERROR; OP-06",
        basis=Basis.OPEN,
        scope="Error pulse persistence and refill-latency timing",
        limitation="No independent error or latency sampling contract.",
    ),
)


def _uint(value: Any, width: int, name: str) -> int:
    if type(value) is not int:
        raise ModelValidationError(
            f"{name} must be an int, got {type(value).__name__}"
        )
    maximum = (1 << width) - 1
    if not 0 <= value <= maximum:
        raise ModelValidationError(
            f"{name}={value!r} is outside the {width}-bit unsigned range "
            f"0..{maximum}"
        )
    return value


def _bool01(value: Any, name: str) -> int:
    if type(value) is bool:
        return int(value)
    if type(value) is int and value in (0, 1):
        return value
    raise ModelValidationError(f"{name} must be 0, 1, or bool")


@dataclass(frozen=True)
class CacheAddress:
    """Canonical identity of one 64-byte line in the 1024-set slice."""

    tag: int
    set_index: int
    offset: int

    def __post_init__(self) -> None:
        _uint(self.tag, 30, "tag")
        _uint(self.set_index, 10, "set_index")
        _uint(self.offset, 6, "offset")

    @classmethod
    def from_a_address(cls, address: int) -> "CacheAddress":
        """Split a 48-bit A address into architectural cache coordinates."""

        _uint(address, 48, "A address")
        return cls(
            tag=(address >> 18) & ((1 << 30) - 1),
            set_index=(address >> 8) & ((1 << 10) - 1),
            offset=address & 0x3F,
        )

    @property
    def task_address(self) -> int:
        """Pack tag/set/offset into the 46-bit internal coordinate."""

        return (self.tag << 16) | (self.set_index << 6) | self.offset

    @property
    def error_address(self) -> int:
        """Error diagnostics use the same 46-bit tag/set/offset tuple."""

        return self.task_address

    def chi_request_address(self, slice_id: int = 3) -> int:
        """Place a slice id into bits [7:6] of an outgoing 48-bit address."""

        _uint(slice_id, 2, "slice_id")
        return (
            (self.tag << 18)
            | (self.set_index << 8)
            | (slice_id << 6)
            | self.offset
        )


@dataclass(frozen=True)
class SnoopAddress:
    """Canonical cache coordinates derived from a 45-bit CHI snoop address."""

    tag: int
    set_index: int
    offset: int
    ignored_bits: int

    def __post_init__(self) -> None:
        _uint(self.tag, 30, "snoop tag")
        _uint(self.set_index, 10, "snoop set_index")
        _uint(self.offset, 6, "snoop offset")
        _uint(self.ignored_bits, 2, "snoop ignored_bits")
        if self.offset & 0x7:
            raise ModelValidationError("snoop offset must be aligned to 8 bytes")

    @classmethod
    def from_address(cls, address: int) -> "SnoopAddress":
        _uint(address, 45, "snoop address")
        return cls(
            tag=(address >> 15) & ((1 << 30) - 1),
            set_index=(address >> 5) & ((1 << 10) - 1),
            offset=((address & 0x7) << 3),
            ignored_bits=(address >> 3) & 0x3,
        )

    @property
    def task_address(self) -> int:
        return (self.tag << 16) | (self.set_index << 6) | self.offset


@dataclass(frozen=True)
class MappedARequest:
    """Validated A request plus the coordinates consumed by lower layers."""

    opcode: int
    param: int
    size: int
    source: int
    address: int
    coordinates: CacheAddress
    user_req_source: int
    user_alias: int
    user_vaddr: int
    user_need_hint: int
    corrupt: int
    keyword: int = 0

    @classmethod
    def from_mapping(cls, request: Mapping[str, Any]) -> "MappedARequest":
        if not isinstance(request, Mapping):
            raise TypeError("A request must be a mapping")
        required = (
            "opcode",
            "param",
            "size",
            "source",
            "address",
            "user_reqSource",
            "user_alias",
            "user_vaddr",
            "user_needHint",
            "echo_isKeyword",
            "corrupt",
        )
        request = {"echo_isKeyword": 0, **request}
        missing = sorted(set(required) - set(request))
        extra = sorted(set(request) - set(required))
        if missing or extra:
            raise ModelValidationError(
                f"invalid A fields: missing={missing}, extra={extra}"
            )

        opcode = _uint(request["opcode"], 4, "opcode")
        param = _uint(request["param"], 3, "param")
        size = _uint(request["size"], 3, "size")
        source = _uint(request["source"], 8, "source")
        address = _uint(request["address"], 48, "address")
        user_req_source = _uint(
            request["user_reqSource"], 5, "user_reqSource"
        )
        user_alias = _uint(request["user_alias"], 2, "user_alias")
        user_vaddr = _uint(request["user_vaddr"], 44, "user_vaddr")
        user_need_hint = _bool01(
            request["user_needHint"], "user_needHint"
        )
        corrupt = _bool01(request["corrupt"], "corrupt")

        if opcode > 7:
            raise ModelValidationError("A opcode must be in 0..7")
        if size > 6:
            raise ModelValidationError("A size must be in 0..6")
        if address & ((1 << size) - 1):
            raise ModelValidationError("A address is not aligned to 1 << size")

        return cls(
            opcode=opcode,
            param=param,
            size=size,
            source=source,
            address=address,
            coordinates=CacheAddress.from_a_address(address),
            user_req_source=user_req_source,
            user_alias=user_alias,
            user_vaddr=user_vaddr,
            user_need_hint=user_need_hint,
            keyword=_bool01(request["echo_isKeyword"], "echo_isKeyword"),
            corrupt=corrupt,
        )


@dataclass(frozen=True)
class MappedPrefetchRequest:
    """Inferred reordering of a prefetch request into a task coordinate."""

    need_t: int
    source: int
    vaddr: int
    pf_source: int
    cdp_pf_depth: int
    tag: int
    set_index: int
    offset: int
    dropped_set_bits: int
    from_l2pft: int

    @property
    def coordinates(self) -> CacheAddress:
        return CacheAddress(self.tag, self.set_index, self.offset)

    @property
    def opcode(self) -> int:
        return 5

    @property
    def param(self) -> int:
        return self.need_t

    @property
    def size(self) -> int:
        return 6


def map_prefetch_request(
    *,
    tag: int,
    set_index: int,
    vaddr: int,
    need_t: int,
    source: int,
    pf_source: int,
    cdp_pf_depth: int,
) -> MappedPrefetchRequest:
    """Map prefetch fields according to the inferred FC-P-REQ contract."""

    tag = _uint(tag, 32, "prefetch tag")
    set_index = _uint(set_index, 10, "prefetch set")
    vaddr = _uint(vaddr, 44, "prefetch vaddr")
    need_t = _bool01(need_t, "prefetch needT")
    source = _uint(source, 8, "prefetch source")
    pf_source = _uint(pf_source, 5, "prefetch pfSource")
    cdp_pf_depth = _uint(cdp_pf_depth, 2, "prefetch cdpPfDepth")

    mapped_tag = (tag >> 2) & ((1 << 30) - 1)
    dropped_set_bits = set_index & 0x3
    mapped_set = ((tag & 0x3) << 8) | (set_index >> 2)
    return MappedPrefetchRequest(
        need_t=need_t,
        source=source,
        vaddr=vaddr,
        pf_source=pf_source,
        cdp_pf_depth=cdp_pf_depth,
        tag=mapped_tag,
        set_index=mapped_set,
        offset=0,
        dropped_set_bits=dropped_set_bits,
        from_l2pft=int(pf_source in (8, 9)),
    )


def prefetch_request_ready(*, task_ready: int | bool, a_valid: int | bool) -> int:
    """A valid A request has priority over the shared prefetch input."""

    return int(bool(task_ready) and not bool(a_valid))


def compute_chi_data_check(data: int) -> int:
    """Compute one odd-parity check bit per byte of a 256-bit CHI beat."""

    data = _uint(data, 256, "CHI data")
    result = 0
    for byte_index in range(32):
        byte = (data >> (8 * byte_index)) & 0xFF
        parity_bit = 1 if byte.bit_count() % 2 == 0 else 0
        result |= parity_bit << byte_index
    return result


@dataclass(frozen=True)
class RxDatEffect:
    """Independent decode of one observed-valid CHI DAT beat."""

    valid: int
    txn_id: int
    low_txn_id: int
    mshr_slot: int | None
    data_id: int
    first: int
    last: int
    refill_write: int
    beat_mask: int
    notifies_mshr: int
    completes_mshr: int
    corrupt: int
    resp_err_corrupt: int
    poison_present: int
    parity_mismatch_mask: int


def decode_rx_dat_beat(
    *,
    valid: int | bool,
    txn_id: int,
    data_id: int,
    data: int,
    data_check: int,
    resp_err: int,
    poison: int,
) -> RxDatEffect:
    """Decode beat role, MSHR identity, refill mask, and corrupt causes.

    The low eight txnID bits identify slots 0..15.  A non-zero high nibble is
    retained in ``txn_id`` but does not create a model expectation because that
    aspect is explicitly open at the independent CHI contract boundary.
    """

    valid = _bool01(valid, "RXDAT valid")
    txn_id = _uint(txn_id, 12, "RXDAT txnID")
    data_id = _uint(data_id, 2, "RXDAT dataID")
    data = _uint(data, 256, "RXDAT data")
    data_check = _uint(data_check, 32, "RXDAT dataCheck")
    resp_err = _uint(resp_err, 2, "RXDAT respErr")
    poison = _uint(poison, 4, "RXDAT poison")

    low_txn_id = txn_id & 0xFF
    mshr_slot = low_txn_id if valid and low_txn_id < 16 else None

    first = int(valid and data_id == 0)
    last = int(valid and data_id == 2)
    beat_mask = first | (last << 1)
    refill_write = valid
    notifies_mshr = int(bool(first or last))
    completes_mshr = int(bool(last))

    parity_mismatch_mask = data_check ^ compute_chi_data_check(data)
    resp_err_corrupt = int(resp_err in (2, 3))
    poison_present = int(poison != 0)
    corrupt = int(
        bool(resp_err_corrupt or poison_present or parity_mismatch_mask)
    )

    if not valid:
        beat_mask = 0
        refill_write = 0
        notifies_mshr = 0
        completes_mshr = 0
        corrupt = 0
        resp_err_corrupt = 0
        poison_present = 0
        parity_mismatch_mask = 0

    return RxDatEffect(
        valid=valid,
        txn_id=txn_id,
        low_txn_id=low_txn_id,
        mshr_slot=mshr_slot,
        data_id=data_id,
        first=first,
        last=last,
        refill_write=refill_write,
        beat_mask=beat_mask,
        notifies_mshr=notifies_mshr,
        completes_mshr=completes_mshr,
        corrupt=corrupt,
        resp_err_corrupt=resp_err_corrupt,
        poison_present=poison_present,
        parity_mismatch_mask=parity_mismatch_mask,
    )


@dataclass(frozen=True)
class RefillAssembly:
    """Line data accumulated only from matched, valid RXDAT beats."""

    mshr_slot: int
    low_half: int | None = None
    high_half: int | None = None
    corrupt: bool = False
    notifications: int = 0
    first_seen: bool = False
    last_seen: bool = False

    @property
    def complete(self) -> bool:
        return self.last_seen

    def expected_line(self) -> int:
        if self.low_half is None or self.high_half is None:
            raise ModelStateError(
                f"MSHR slot {self.mshr_slot} does not yet have a complete line"
            )
        return (self.high_half << 256) | self.low_half


@dataclass(frozen=True)
class RefillUpdate:
    """One state transition of the independent refill assembly model."""

    matched: bool
    slot: int | None
    line_before: RefillAssembly | None
    line_after: RefillAssembly | None
    effect: RxDatEffect


class RefillLineModel:
    """Model refill bytes for up to 16 MSHR identities from input beats."""

    def __init__(self) -> None:
        self._assemblies: dict[int, RefillAssembly] = {}
        self._completed: set[int] = set()

    def ingest(
        self,
        *,
        valid: int | bool,
        txn_id: int,
        data_id: int,
        data: int,
        data_check: int,
        resp_err: int,
        poison: int,
    ) -> RefillUpdate:
        effect = decode_rx_dat_beat(
            valid=valid,
            txn_id=txn_id,
            data_id=data_id,
            data=data,
            data_check=data_check,
            resp_err=resp_err,
            poison=poison,
        )
        if effect.mshr_slot is None:
            return RefillUpdate(
                matched=False,
                slot=None,
                line_before=None,
                line_after=None,
                effect=effect,
            )

        slot = effect.mshr_slot
        before = self._assemblies.get(slot)
        if before is None:
            before = RefillAssembly(mshr_slot=slot)

        low_half = before.low_half
        high_half = before.high_half
        if effect.first:
            low_half = data
        if effect.last:
            high_half = data

        after = RefillAssembly(
            mshr_slot=slot,
            low_half=low_half,
            high_half=high_half,
            corrupt=bool(before.corrupt or effect.corrupt),
            notifications=before.notifications + effect.notifies_mshr,
            first_seen=bool(before.first_seen or effect.first),
            last_seen=bool(before.last_seen or effect.last),
        )
        self._assemblies[slot] = after
        if effect.completes_mshr:
            self._completed.add(slot)
        return RefillUpdate(
            matched=True,
            slot=slot,
            line_before=before,
            line_after=after,
            effect=effect,
        )

    def assembly(self, mshr_slot: int) -> RefillAssembly | None:
        _uint(mshr_slot, 4, "MSHR slot")
        return self._assemblies.get(mshr_slot)

    def expected_line(self, mshr_slot: int) -> int:
        assembly = self.assembly(mshr_slot)
        if assembly is None:
            raise ModelStateError(f"MSHR slot {mshr_slot} has no refill history")
        return assembly.expected_line()

    @property
    def completed_slots(self) -> frozenset[int]:
        return frozenset(self._completed)


@dataclass(frozen=True)
class CacheLine:
    """One resident line; physical way placement is intentionally excluded."""

    data: int
    dirty: bool = False

    def __post_init__(self) -> None:
        _uint(self.data, 512, "cache line data")


class TaggedSetCacheModel:
    """Independent line history for a 1024-set, 8-resident-line cache.

    The model keys lines by architectural tag and set.  It does not predict a
    physical way or replacement victim when a set is full, because those are
    implementation choices not fixed by the available specification.
    """

    SET_COUNT = 1024
    MAX_RESIDENT_PER_SET = 8

    def __init__(self) -> None:
        self._sets: dict[int, dict[int, CacheLine]] = {}

    @staticmethod
    def _coordinates(address: int | CacheAddress) -> CacheAddress:
        if isinstance(address, CacheAddress):
            return address
        return CacheAddress.from_a_address(address)

    def fill(
        self,
        address: int | CacheAddress,
        data: int,
        *,
        dirty: bool = False,
    ) -> CacheLine:
        coordinates = self._coordinates(address)
        _uint(data, 512, "cache line data")
        lines = self._sets.setdefault(coordinates.set_index, {})
        if (
            coordinates.tag not in lines
            and len(lines) >= self.MAX_RESIDENT_PER_SET
        ):
            raise ModelGapError(
                "the available specification does not define a replacement "
                "victim; evict an independently selected tag before fill"
            )
        line = CacheLine(data=data, dirty=bool(dirty))
        lines[coordinates.tag] = line
        return line

    def write_full_line(
        self, address: int | CacheAddress, data: int
    ) -> CacheLine:
        coordinates = self._coordinates(address)
        _uint(data, 512, "cache line data")
        lines = self._sets.get(coordinates.set_index, {})
        if coordinates.tag not in lines:
            raise ModelStateError(
                f"cannot write non-resident tag {coordinates.tag:#x} "
                f"in set {coordinates.set_index:#x}"
            )
        line = CacheLine(data=data, dirty=True)
        lines[coordinates.tag] = line
        return line

    def evict(self, address: int | CacheAddress) -> CacheLine | None:
        coordinates = self._coordinates(address)
        lines = self._sets.get(coordinates.set_index)
        if not lines:
            return None
        victim = lines.pop(coordinates.tag, None)
        if not lines:
            self._sets.pop(coordinates.set_index, None)
        return victim

    def invalidate(self, address: int | CacheAddress) -> CacheLine | None:
        return self.evict(address)

    def lookup(self, address: int | CacheAddress) -> CacheLine | None:
        coordinates = self._coordinates(address)
        return self._sets.get(coordinates.set_index, {}).get(coordinates.tag)

    def expected_read_line(self, address: int | CacheAddress) -> int | None:
        line = self.lookup(address)
        return None if line is None else line.data

    def resident_count(self, set_index: int) -> int:
        _uint(set_index, 10, "set_index")
        return len(self._sets.get(set_index, {}))

    def snapshot(self) -> Mapping[int, Mapping[int, CacheLine]]:
        return MappingProxyType(
            {
                set_index: MappingProxyType(dict(lines))
                for set_index, lines in sorted(self._sets.items())
            }
        )


class MshrObligationChecker:
    """Protocol property tracker for the 16 available outgoing MSHR ids."""

    SLOT_COUNT = 16

    def __init__(self) -> None:
        self._outstanding: dict[int, str] = {}

    def issue(self, txn_id: int, request_id: str) -> int:
        txn_id = _uint(txn_id, 12, "CHI txnID")
        if not isinstance(request_id, str) or not request_id:
            raise ModelValidationError("request_id must be a non-empty string")
        if txn_id >> 8:
            raise ModelProtocolViolation(
                f"outgoing MSHR txnID {txn_id:#x} has a non-zero high nibble"
            )
        slot = txn_id
        if slot not in range(self.SLOT_COUNT):
            raise ModelProtocolViolation(
                f"outgoing MSHR txnID {txn_id:#x} is outside slots 0..15"
            )
        if slot in self._outstanding:
            raise ModelProtocolViolation(
                f"MSHR slot {slot} is already owned by "
                f"{self._outstanding[slot]!r}"
            )
        self._outstanding[slot] = request_id
        return slot

    def complete(self, txn_id: int) -> str:
        txn_id = _uint(txn_id, 12, "CHI txnID")
        low = txn_id & 0xFF
        if low not in self._outstanding:
            raise ModelProtocolViolation(
                f"cannot complete unknown MSHR txnID {txn_id:#x}"
            )
        return self._outstanding.pop(low)

    def complete_slot(self, slot: int) -> str:
        _uint(slot, 4, "MSHR slot")
        if slot not in self._outstanding:
            raise ModelProtocolViolation(
                f"cannot complete unknown MSHR slot {slot}"
            )
        return self._outstanding.pop(slot)

    @property
    def outstanding(self) -> Mapping[int, str]:
        return MappingProxyType(dict(self._outstanding))

    def finish(self) -> None:
        if self._outstanding:
            detail = ", ".join(
                f"{slot}:{request_id}"
                for slot, request_id in sorted(self._outstanding.items())
            )
            raise ModelProtocolViolation(
                f"outstanding MSHR obligations remain: {detail}"
            )


@dataclass(frozen=True)
class CreditObligation:
    slot: int
    src_id: int
    pcredit_type: int
    pending_query: bool = True


class CreditQueryModel:
    """History-derived query/grant expectations for each MSHR credit slot."""

    def __init__(self) -> None:
        self._obligations: dict[int, CreditObligation] = {}

    def on_retry_ack(
        self, slot: int, *, src_id: int, pcredit_type: int
    ) -> CreditObligation:
        _uint(slot, 4, "credit slot")
        src_id = _uint(src_id, 11, "credit srcID")
        pcredit_type = _uint(pcredit_type, 4, "credit pCrdType")
        previous = self._obligations.get(slot)
        if previous is not None and previous.pending_query:
            raise ModelProtocolViolation(
                f"credit slot {slot} received a second RetryAck before grant"
            )
        obligation = CreditObligation(
            slot=slot,
            src_id=src_id,
            pcredit_type=pcredit_type,
            pending_query=True,
        )
        self._obligations[slot] = obligation
        return obligation

    def expected_query(self, slot: int) -> CreditObligation | None:
        _uint(slot, 4, "credit slot")
        obligation = self._obligations.get(slot)
        if obligation is None or not obligation.pending_query:
            return None
        return obligation

    def on_grant(self, slot: int) -> CreditObligation:
        _uint(slot, 4, "credit slot")
        obligation = self._obligations.get(slot)
        if obligation is None or not obligation.pending_query:
            raise ModelProtocolViolation(
                f"credit grant for slot {slot} has no pending RetryAck query"
            )
        self._obligations.pop(slot)
        return obligation

    @property
    def pending_slots(self) -> tuple[int, ...]:
        return tuple(sorted(self._obligations))


@dataclass(frozen=True)
class MshrMissActivity:
    """The three model inputs that define the inferred l2Miss property."""

    valid: int
    channel: int
    request_source: int

    def __post_init__(self) -> None:
        _bool01(self.valid, "MSHR valid")
        _uint(self.channel, 8, "MSHR channel")
        _uint(self.request_source, 5, "MSHR request_source")


def predict_l2_miss(activities: tuple[MshrMissActivity, ...]) -> bool:
    """Predict the level-sensitive miss indication from modeled MSHR state."""

    if len(activities) > MshrObligationChecker.SLOT_COUNT:
        raise ModelValidationError("at most 16 MSHR activities are valid")
    return any(
        activity.valid
        and activity.channel == 0
        and activity.request_source in (2, 3)
        for activity in activities
    )


def is_dcache_hint_source(source: int) -> bool:
    """Classify the inferred D-cache source-id range for an L1 hint."""

    source = _uint(source, 8, "hint sourceId")
    return (source >> 6) == 0 and (source & 0x3F) < 0x24


def format_error_address(address: int | CacheAddress) -> int:
    """Return the 46-bit error diagnostic address for an A address."""

    coordinates = (
        address if isinstance(address, CacheAddress) else CacheAddress.from_a_address(address)
    )
    return coordinates.error_address


class Slice3ReferenceModel:
    """Facade tying together deterministic Slice_3 reference calculations."""

    def __init__(self) -> None:
        self._closed = False
        self._reset_state()

    def _reset_state(self) -> None:
        """Replace every stateful component with a fresh, empty instance."""

        self.cache = TaggedSetCacheModel()
        self.refills = RefillLineModel()
        self.mshrs = MshrObligationChecker()
        self.credits = CreditQueryModel()
        self._accepted: dict[int, MappedARequest] = {}

    @property
    def closed(self) -> bool:
        """Whether this facade has been explicitly cleaned up."""

        return self._closed

    @property
    def accepted_sources(self) -> tuple[int, ...]:
        """Return accepted A-source identities tracked by this model."""

        return tuple(sorted(self._accepted))

    def reset(self) -> None:
        """Discard all modeled history while keeping the facade reusable."""

        self._closed = False
        self._reset_state()

    def close(self) -> None:
        """Idempotently release all per-test model state."""

        self._reset_state()
        self._closed = True

    def map_a_request(self, request: Mapping[str, Any]) -> MappedARequest:
        return MappedARequest.from_mapping(request)

    def accept_a(self, request: Mapping[str, Any]) -> MappedARequest:
        """Register one accepted request by source without reading DUT data."""

        mapped = self.map_a_request(request)
        if mapped.source in self._accepted:
            raise ModelProtocolViolation(
                f"A source {mapped.source:#x} is already outstanding"
            )
        self._accepted[mapped.source] = mapped
        return mapped

    def expected_d_identity(self, request: MappedARequest) -> dict[str, int]:
        """The D response must carry the accepted request's source exactly."""

        return {"source": request.source}

    def complete_d_source(self, source: int) -> MappedARequest:
        source = _uint(source, 8, "D source")
        request = self._accepted.pop(source, None)
        if request is None:
            raise ModelProtocolViolation(
                f"D response source {source:#x} has no accepted request"
            )
        return request

    def ingest_refill_beat(self, **beat: Any) -> RefillUpdate:
        return self.refills.ingest(**beat)

    def expected_refill_line(self, mshr_slot: int) -> int:
        return self.refills.expected_line(mshr_slot)

    def expected_credit_query(self, slot: int) -> CreditObligation | None:
        return self.credits.expected_query(slot)

    @staticmethod
    def expected_prefetch_ready(
        *, task_ready: int | bool, a_valid: int | bool
    ) -> int:
        return prefetch_request_ready(task_ready=task_ready, a_valid=a_valid)

    @staticmethod
    def predict_replacement_victim(*_: Any, **__: Any) -> None:
        raise ModelGapError(
            "replacement victim is implementation freedom in the available "
            "specification; select a victim from an independent scenario plan"
        )

    @staticmethod
    def predict_performance_counters(*_: Any, **__: Any) -> None:
        raise ModelGapError(
            "FC-E-PERF is open: no independent counter event map is available"
        )

    @staticmethod
    def predict_error_timing(*_: Any, **__: Any) -> None:
        raise ModelGapError(
            "OP-06 is open: error pulse and refill-latency timing are unspecified"
        )


__all__ = [
    "Basis",
    "CacheAddress",
    "CacheLine",
    "CreditObligation",
    "CreditQueryModel",
    "MODEL_RULES",
    "MappedARequest",
    "MappedPrefetchRequest",
    "ModelGapError",
    "ModelProtocolViolation",
    "ModelRule",
    "ModelStateError",
    "ModelValidationError",
    "MshrMissActivity",
    "MshrObligationChecker",
    "RefillAssembly",
    "RefillLineModel",
    "RefillUpdate",
    "RxDatEffect",
    "Slice3ReferenceModel",
    "SnoopAddress",
    "TaggedSetCacheModel",
    "compute_chi_data_check",
    "decode_rx_dat_beat",
    "format_error_address",
    "is_dcache_hint_source",
    "map_prefetch_request",
    "prefetch_request_ready",
    "predict_l2_miss",
]
