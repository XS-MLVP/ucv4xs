"""Independent contract model and property checkers for slice2.

The model is derived from ``docs/spec/design/slice2.md`` and
``docs/spec/verification/slice2.md`` for the fixed ``Slice_2`` build.  It does
not import the generated DUT, environment drivers, monitors, or sampled actual
values.  Expected answers are computed from accepted input history, bit-field
geometry, and protocol invariants only.

Oracle scope
------------
* Configuration: fixed ``Slice_2``, 1024 sets x 8 ways x 64-byte lines,
  16 MSHRs, 4 C buffers with two 256-bit beat slots each, 10 Directory SRAM
  banks (0x35..0x3E), and 8 DataStorage SRAM banks (0x3F..0x46).
* Units and identity: byte-addressed 48-bit A/C addresses; cache line 64 B;
  data beat 32 B; ``source[7:0]`` is the A/C/D request identity; NoC
  ``txnID[11:0]`` is preserved but RXRSP/RXDAT match an MSHR with its low
  8 bits; MBIST ``array`` is a 7-bit bank selector.
* Basis: the workspace was started in ``derive`` mode with no independent
  protocol or microarchitecture document.  Every rule below is therefore
  ``inferred`` from staged RTL and specification text.  Rules explicitly
  called out as open in the specification are represented as ``OPEN`` rather
  than turned into a guessed PASS/FAIL answer.

The model deliberately separates exact arithmetic/invariants from unresolved
protocol choices.  For example, out-of-range bore pressure has an OPEN verdict
even when the observed RTL asserts ``ack``; that observation must not become a
reference expectation.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Final


MODEL_NAME: Final = "slice2-contract-model"
MODEL_VERSION: Final = "1.0"
ORACLE_BASIS: Final = "inferred"
ORACLE_SOURCES: Final = (
    "ut_project/docs/spec/design/slice2.md",
    "ut_project/docs/spec/verification/slice2.md",
)


class ContractBasis(str, Enum):
    """Evidence status of one model rule."""

    INFERRED = "inferred"
    OPEN = "open"


class Verdict(str, Enum):
    """Result of evaluating a contract property."""

    PASS = "PASS"
    FAIL = "FAIL"
    OPEN = "OPEN"


class ModelDomainError(ValueError):
    """Raised when a model input violates its declared bit-width domain."""


class IdentityObligationError(AssertionError):
    """Raised when D-response identity violates accepted-request history."""


@dataclass(frozen=True)
class Slice2Config:
    """Fixed configuration used by the slice2 contract model."""

    sets: int = 1024
    ways: int = 8
    line_bytes: int = 64
    beat_bytes: int = 32
    mshrs: int = 16
    c_buffers: int = 4
    c_beat_slots_per_buffer: int = 2
    directory_banks: int = 10
    data_storage_banks: int = 8
    first_bank: int = 0x35
    last_bank: int = 0x46


CONFIG: Final = Slice2Config()


@dataclass(frozen=True)
class AddressFields:
    """Task-visible fields and explicitly omitted address bits."""

    address: int
    tag: int
    set_index: int
    offset: int
    omitted_bits: int
    reconstructed_task_address: int


@dataclass(frozen=True)
class ATaskView:
    """Task fields implied by one accepted A-channel request."""

    task_tag: int
    task_set: int
    task_offset: int
    omitted_address_bits: int
    opcode: int
    param: int
    size: int
    source_id: int
    alias: int
    vaddr: int
    corrupt: int
    need_hint: int
    req_source: int
    cdp_pf_depth: int
    from_l2_pft: int
    basis: ContractBasis = ContractBasis.INFERRED
    open_scope: str = "CHI opcode/param/size legality and downstream encoding"


@dataclass(frozen=True)
class PrefetchTaskView:
    """Task fields implied by one accepted prefetch request."""

    task_tag: int
    task_set: int
    task_offset: int
    opcode: int
    param: int
    size: int
    source_id: int
    alias: int
    vaddr: int
    corrupt: int
    need_hint: int
    req_source: int
    cdp_pf_depth: int
    from_l2_pft: int
    basis: ContractBasis = ContractBasis.INFERRED
    open_scope: str = (
        "OP-02 tag/set folding and prefetch producer legality are not independently confirmed"
    )


@dataclass(frozen=True)
class CBeatPlan:
    """Candidate CHI C-channel beat count for one opcode/size pair."""

    beats: int
    opcode_bit0: bool
    opcode_bit1: bool
    requires_second_beat: bool
    basis: ContractBasis = ContractBasis.INFERRED
    open_scope: str = "C-channel CHI opcode/size beat-count encoding is not independently confirmed"


@dataclass(frozen=True)
class CErrorFlags:
    """Corrupt/denied propagation for a C-channel transaction."""

    corrupt: bool | None
    denied: bool | None
    basis: ContractBasis
    open_scope: str | None = None


@dataclass(frozen=True)
class HintIdentity:
    """Input-history-derived L1 hint identity fields."""

    source_id: int | None
    is_dcache: bool | None
    basis: ContractBasis
    open_scope: str | None = None


@dataclass(frozen=True)
class RxRspView:
    """RXRSP fields visible to the MSHR response path."""

    mshr_id: int
    chi_opcode: int
    high_txn_bits: int
    src_id: int
    db_id: int
    resp: int
    p_crd_type: int
    resp_err: int
    trace_tag: int
    basis: ContractBasis = ContractBasis.INFERRED
    open_scope: str = "OP-03 high txnID bits are not part of the candidate MSHR match"


@dataclass(frozen=True)
class RxDatView:
    """RXDAT decode, beat placement, and candidate integrity result."""

    mshr_id: int
    first: bool
    middle: bool
    last: bool
    id3_ignored: bool
    beat_mask: int
    replicated_data: int
    expected_data_check: int
    corrupt: bool
    emits_in_valid: bool
    basis: ContractBasis = ContractBasis.INFERRED
    open_scope: str = (
        "OP-04/OP-05 dataID and 256-to-512 replication semantics are not independently confirmed"
    )


class BoreDomain(str, Enum):
    """Candidate destination of a bore bank selector."""

    DIRECTORY = "directory"
    DATA_STORAGE = "data_storage"
    OPEN = "open"


@dataclass(frozen=True)
class BoreRoute:
    """Routing classification without inventing behavior for OPEN selectors."""

    domain: BoreDomain
    directory_selected: bool
    data_selected: bool
    all_broadcast: bool
    basis: ContractBasis
    open_scope: str | None = None


@dataclass(frozen=True)
class ModelVerdict:
    """Structured property-check outcome."""

    verdict: Verdict
    reason: str
    expected: object | None = None
    actual: object | None = None


def _require_uint(name: str, value: int, width: int) -> None:
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ModelDomainError(
            f"{name} must be an unsigned {width}-bit integer, got {value!r}"
        )


def split_address(address: int) -> AddressFields:
    """Split a 48-bit byte address using the inferred task geometry."""

    _require_uint("address", address, 48)
    tag = address >> 18
    set_index = (address >> 8) & ((1 << 10) - 1)
    offset = address & ((1 << 6) - 1)
    omitted_bits = (address >> 6) & 0x3
    reconstructed = (tag << 18) | (set_index << 8) | offset
    return AddressFields(
        address=address,
        tag=tag,
        set_index=set_index,
        offset=offset,
        omitted_bits=omitted_bits,
        reconstructed_task_address=reconstructed,
    )


def derive_a_task(
    *,
    opcode: int,
    param: int,
    size: int,
    source: int,
    address: int,
    user_reqSource: int = 0,
    user_alias: int = 0,
    user_vaddr: int = 0,
    user_needHint: int = 0,
    corrupt: int = 0,
) -> ATaskView:
    """Compute the task view from accepted A-channel input fields only."""

    _require_uint("opcode", opcode, 4)
    _require_uint("param", param, 3)
    _require_uint("size", size, 3)
    _require_uint("source", source, 8)
    _require_uint("user_reqSource", user_reqSource, 5)
    _require_uint("user_alias", user_alias, 2)
    _require_uint("user_vaddr", user_vaddr, 44)
    _require_uint("user_needHint", user_needHint, 1)
    _require_uint("corrupt", corrupt, 1)
    fields = split_address(address)
    return ATaskView(
        task_tag=fields.tag,
        task_set=fields.set_index,
        task_offset=fields.offset,
        omitted_address_bits=fields.omitted_bits,
        opcode=opcode,
        param=param,
        size=size,
        source_id=source,
        alias=user_alias,
        vaddr=user_vaddr,
        corrupt=corrupt,
        need_hint=user_needHint,
        req_source=user_reqSource,
        cdp_pf_depth=0,
        from_l2_pft=0,
    )


def derive_prefetch_task(
    *,
    tag: int,
    set_index: int,
    vaddr: int,
    need_t: int,
    source: int,
    pf_source: int,
    cdp_pf_depth: int,
) -> PrefetchTaskView:
    """Compute the inferred prefetch-to-task mapping from request fields."""

    _require_uint("tag", tag, 32)
    _require_uint("set_index", set_index, 10)
    _require_uint("vaddr", vaddr, 44)
    _require_uint("need_t", need_t, 1)
    _require_uint("source", source, 8)
    _require_uint("pf_source", pf_source, 5)
    _require_uint("cdp_pf_depth", cdp_pf_depth, 2)
    task_set = ((tag & 0x3) << 8) | (set_index >> 2)
    task_tag = (tag >> 2) & ((1 << 30) - 1)
    return PrefetchTaskView(
        task_tag=task_tag,
        task_set=task_set,
        task_offset=0,
        opcode=0x5,
        param=need_t,
        size=0x6,
        source_id=source,
        alias=0,
        vaddr=vaddr,
        corrupt=0,
        need_hint=0,
        req_source=pf_source,
        cdp_pf_depth=cdp_pf_depth,
        from_l2_pft=int(pf_source in (0x8, 0x9)),
    )


def c_beat_plan(opcode: int, size: int) -> CBeatPlan:
    """Return the candidate C beat count without treating it as confirmed CHI."""

    _require_uint("opcode", opcode, 3)
    _require_uint("size", size, 3)
    opcode_bit0 = bool(opcode & 0x1)
    opcode_bit1 = bool(opcode & 0x2)
    needs_second = opcode_bit0 and size >= 6
    return CBeatPlan(
        beats=2 if needs_second else 1,
        opcode_bit0=opcode_bit0,
        opcode_bit1=opcode_bit1,
        requires_second_beat=needs_second,
    )


def assemble_c_line(
    first_beat: int,
    second_beat: int | None,
    *,
    plan: CBeatPlan,
) -> int:
    """Assemble 256-bit C beats into the task-visible 512-bit line order."""

    _require_uint("first_beat", first_beat, 256)
    if plan.beats == 2:
        if second_beat is None:
            raise ModelDomainError("second_beat is required for a two-beat C plan")
        _require_uint("second_beat", second_beat, 256)
        return (second_beat << 256) | first_beat
    if second_beat is not None:
        raise ModelDomainError("second_beat must be absent for a one-beat C plan")
    return first_beat


def c_error_flags(opcode: int, corrupt: int) -> CErrorFlags:
    """Map clean/corrupt C inputs while preserving unknown opcode mappings as OPEN."""

    _require_uint("opcode", opcode, 3)
    _require_uint("corrupt", corrupt, 1)
    if corrupt == 0:
        return CErrorFlags(
            corrupt=False,
            denied=False,
            basis=ContractBasis.INFERRED,
        )
    if opcode in (0x5, 0x7):
        return CErrorFlags(
            corrupt=True,
            denied=False,
            basis=ContractBasis.INFERRED,
        )
    if opcode in (0x4, 0x6):
        return CErrorFlags(
            corrupt=False,
            denied=True,
            basis=ContractBasis.INFERRED,
        )
    return CErrorFlags(
        corrupt=None,
        denied=None,
        basis=ContractBasis.OPEN,
        open_scope=(
            "C corrupt-to-corrupt/denied mapping is only candidate-inferred for "
            "opcodes 4..7"
        ),
    )


def hint_identity(source: int) -> HintIdentity:
    """Derive sourceId/isDcache for legal candidate sources 0x40..0xFF."""

    _require_uint("source", source, 8)
    if source < 0x40:
        return HintIdentity(
            source_id=None,
            is_dcache=None,
            basis=ContractBasis.OPEN,
            open_scope="source < 0x40 is outside the inferred hint source domain",
        )
    source_id = source - 0x40
    is_dcache = ((source >> 6) & 0x3) == 0x1 and (source & 0x3F) < 0x24
    return HintIdentity(
        source_id=source_id,
        is_dcache=is_dcache,
        basis=ContractBasis.INFERRED,
        open_scope="hint event-to-isKeyword/hasData mapping is not independently confirmed",
    )


def decode_rx_rsp(
    *,
    txn_id: int,
    opcode: int,
    src_id: int = 0,
    db_id: int = 0,
    resp: int = 0,
    p_crd_type: int = 0,
    resp_err: int = 0,
    trace_tag: int = 0,
) -> RxRspView:
    """Decode RXRSP using the inferred low-8-bit MSHR identity."""

    _require_uint("txn_id", txn_id, 12)
    _require_uint("opcode", opcode, 5)
    _require_uint("src_id", src_id, 11)
    _require_uint("db_id", db_id, 12)
    _require_uint("resp", resp, 3)
    _require_uint("p_crd_type", p_crd_type, 4)
    _require_uint("resp_err", resp_err, 2)
    _require_uint("trace_tag", trace_tag, 1)
    return RxRspView(
        mshr_id=txn_id & 0xFF,
        chi_opcode=opcode,
        high_txn_bits=txn_id >> 8,
        src_id=src_id,
        db_id=db_id,
        resp=resp,
        p_crd_type=p_crd_type,
        resp_err=resp_err,
        trace_tag=trace_tag,
    )


def expected_rx_data_check(data: int) -> int:
    """Compute the inferred inverted-per-byte parity check bits."""

    _require_uint("data", data, 256)
    bits = 0
    for byte_index in range(32):
        byte = (data >> (byte_index * 8)) & 0xFF
        parity = byte.bit_count() & 1
        check_bit = 1 ^ parity
        bits |= check_bit << byte_index
    return bits


def decode_rx_dat(
    *,
    txn_id: int,
    data_id: int,
    data: int,
    data_check: int,
    poison: int,
    resp_err: int,
) -> RxDatView:
    """Decode one RXDAT beat and evaluate the inferred integrity predicate."""

    _require_uint("txn_id", txn_id, 12)
    _require_uint("data_id", data_id, 2)
    _require_uint("data", data, 256)
    _require_uint("data_check", data_check, 32)
    _require_uint("poison", poison, 4)
    _require_uint("resp_err", resp_err, 2)
    first = data_id == 0
    middle = data_id == 1
    last = data_id == 2
    expected_check = expected_rx_data_check(data)
    corrupt = (
        resp_err in (0x2, 0x3)
        or poison != 0
        or data_check != expected_check
    )
    return RxDatView(
        mshr_id=txn_id & 0xFF,
        first=first,
        middle=middle,
        last=last,
        id3_ignored=data_id == 3,
        beat_mask=(int(last) << 1) | int(first),
        replicated_data=(data << 256) | data,
        expected_data_check=expected_check,
        corrupt=corrupt,
        emits_in_valid=first or last,
    )


def classify_bore_route(array: int, *, all_broadcast: int = 0) -> BoreRoute:
    """Classify bore routing and keep broadcast/out-of-range semantics OPEN."""

    _require_uint("array", array, 7)
    _require_uint("all_broadcast", all_broadcast, 1)
    if all_broadcast:
        return BoreRoute(
            domain=BoreDomain.OPEN,
            directory_selected=True,
            data_selected=True,
            all_broadcast=True,
            basis=ContractBasis.OPEN,
            open_scope=(
                "all-broadcast and outdata selection semantics require an independent "
                "MBIST contract"
            ),
        )
    if 0x35 <= array <= 0x3E:
        return BoreRoute(
            domain=BoreDomain.DIRECTORY,
            directory_selected=True,
            data_selected=False,
            all_broadcast=False,
            basis=ContractBasis.INFERRED,
            open_scope="bore/normal-access mutual exclusion remains OPEN",
        )
    if 0x3F <= array <= 0x46:
        return BoreRoute(
            domain=BoreDomain.DATA_STORAGE,
            directory_selected=False,
            data_selected=True,
            all_broadcast=False,
            basis=ContractBasis.INFERRED,
            open_scope="bore/normal-access mutual exclusion remains OPEN",
        )
    return BoreRoute(
        domain=BoreDomain.OPEN,
        directory_selected=False,
        data_selected=False,
        all_broadcast=False,
        basis=ContractBasis.OPEN,
        open_scope=(
            "array outside 0x35..0x46 is pressure-only; historical ack remains OPEN"
        ),
    )


def combine_bore_ack(req_registered: int, ack_directory: int, ack_data: int) -> int:
    """Evaluate the inferred registered-request acknowledgement equation."""

    _require_uint("req_registered", req_registered, 1)
    _require_uint("ack_directory", ack_directory, 1)
    _require_uint("ack_data", ack_data, 1)
    return int(bool(req_registered) and bool(ack_directory or ack_data))


def bore_outdata_for_route(
    route: BoreRoute,
    *,
    directory_outdata: int = 0,
    data_outdata: int = 0,
) -> int | None:
    """Select read data for an inferred route, or None for OPEN semantics."""

    _require_uint("directory_outdata", directory_outdata, 148)
    _require_uint("data_outdata", data_outdata, 137)
    if route.domain is BoreDomain.OPEN:
        return None
    if route.domain is BoreDomain.DIRECTORY:
        return directory_outdata
    return data_outdata & ((1 << 137) - 1)


def assess_bore_ack(
    route: BoreRoute,
    *,
    declared_ack: int,
    observed_ack: int,
) -> ModelVerdict:
    """Assess an ack while preserving OPEN pressure as OPEN, never PASS."""

    _require_uint("declared_ack", declared_ack, 1)
    _require_uint("observed_ack", observed_ack, 1)
    if route.domain is BoreDomain.OPEN:
        return ModelVerdict(
            verdict=Verdict.OPEN,
            reason=route.open_scope or "bore selector is outside the inferred domain",
            expected=None,
            actual=observed_ack,
        )
    if declared_ack != observed_ack:
        return ModelVerdict(
            verdict=Verdict.FAIL,
            reason="bore ack differs from the explicit request obligation",
            expected=declared_ack,
            actual=observed_ack,
        )
    return ModelVerdict(
        verdict=Verdict.PASS,
        reason="bore ack matches the explicit request obligation",
        expected=declared_ack,
        actual=observed_ack,
    )


class Slice2RequestModel:
    """Track accepted A requests and enforce per-source D completion identity.

    This is a protocol checker, not a timing model.  It intentionally does not
    predict CHI response opcode/data or exact latency because those encodings
    and timing rules remain OPEN.
    """

    def __init__(self) -> None:
        self._pending: dict[int, ATaskView] = {}
        self._completed: set[int] = set()
        self._closed = False

    @property
    def closed(self) -> bool:
        """Whether fixture teardown has released this model instance."""
        return self._closed

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("slice2 reference model is closed")

    @property
    def pending_sources(self) -> tuple[int, ...]:
        return tuple(sorted(self._pending))

    def accept_a(
        self,
        *,
        opcode: int,
        param: int,
        size: int,
        source: int,
        address: int,
        user_reqSource: int = 0,
        user_alias: int = 0,
        user_vaddr: int = 0,
        user_needHint: int = 0,
        corrupt: int = 0,
    ) -> ATaskView:
        """Record one accepted request and reject duplicate live source IDs."""

        self._require_open()
        task = derive_a_task(
            opcode=opcode,
            param=param,
            size=size,
            source=source,
            address=address,
            user_reqSource=user_reqSource,
            user_alias=user_alias,
            user_vaddr=user_vaddr,
            user_needHint=user_needHint,
            corrupt=corrupt,
        )
        if source in self._pending:
            raise IdentityObligationError(
                f"source {source:#04x} already has an outstanding D obligation"
            )
        self._pending[source] = task
        return task

    def expect_d_source(self, expected_source: int) -> int:
        """Return the expected source identity or reject an absent obligation."""

        self._require_open()
        _require_uint("expected_source", expected_source, 8)
        if expected_source not in self._pending:
            if expected_source in self._completed:
                raise IdentityObligationError(
                    f"source {expected_source:#04x} was already completed; duplicate response"
                )
            raise IdentityObligationError(
                f"source {expected_source:#04x} has no accepted A obligation"
            )
        return expected_source

    def match_d_source(self, actual_source: int) -> ATaskView:
        """Match one D response by identity and settle only that obligation."""

        self._require_open()
        _require_uint("actual_source", actual_source, 8)
        task = self._pending.get(actual_source)
        if task is None:
            if actual_source in self._completed:
                raise IdentityObligationError(
                    f"unexpected duplicate D response for source {actual_source:#04x}"
                )
            raise IdentityObligationError(
                f"unexpected D response for source {actual_source:#04x}"
            )
        del self._pending[actual_source]
        self._completed.add(actual_source)
        return task

    def confirm_d_source(self, expected_source: int, actual_source: int) -> ATaskView:
        """Require a specific obligation to complete without consuming on mismatch."""

        expected = self.expect_d_source(expected_source)
        _require_uint("actual_source", actual_source, 8)
        if actual_source != expected:
            raise IdentityObligationError(
                f"D response source mismatch: expected {expected:#04x}, "
                f"actual {actual_source:#04x}"
            )
        return self.match_d_source(actual_source)

    def close(self) -> None:
        """Release pending and completed identity state at fixture teardown."""

        if self._closed:
            return
        self._pending.clear()
        self._completed.clear()
        self._closed = True

    def pending_count(self) -> int:
        return len(self._pending)
