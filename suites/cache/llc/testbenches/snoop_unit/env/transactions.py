"""Immutable transactions and snapshots for the SnoopUnit environment."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from .bundle import INPUT_WIDTHS, OUTPUT_WIDTHS


class SnoopUnitEnvironmentError(RuntimeError):
    """Raised when the test environment wiring cannot be trusted."""


class IncompleteTransactionError(RuntimeError):
    """Raised when accepted SnoopUnit obligations remain at finish."""


def _check_bits(name: str, value: int, width: int) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} does not fit in {width} bits")
    return value


REQUEST_FIELDS = (
    "set",
    "bank",
    "tag",
    "repl_snp",
    "snp_vec_0",
    "txn_id",
    "chi_opcode",
    "ret_to_src",
)
RESP_INFO_FIELDS = ("valid", "set", "tag", "opcode", "req_id", "w_compack")
ACK_FIELDS = ("valid", "txn_id", "opcode")


def _require_fields(
    name: str, data: Mapping[str, object], fields: tuple[str, ...]
) -> None:
    """Reject unknown or missing field names before value validation."""
    if not isinstance(data, Mapping):
        raise TypeError(f"{name} must be a mapping, got {type(data).__name__}")
    unknown = sorted(set(data) - set(fields))
    if unknown:
        raise ValueError(f"{name}: unknown fields {unknown}")
    missing = sorted(set(fields) - set(data))
    if missing:
        raise ValueError(f"{name}: missing fields {missing}")


@dataclass(frozen=True)
class Request:
    """The request payload carried by ``io_in_bits_*``."""

    set: int = 0
    bank: int = 0
    tag: int = 0
    repl_snp: int = 0
    snp_vec_0: int = 0
    txn_id: int = 0
    chi_opcode: int = 0
    ret_to_src: int = 0

    def __post_init__(self) -> None:
        _check_bits("request.set", self.set, 13)
        _check_bits("request.bank", self.bank, 2)
        _check_bits("request.tag", self.tag, 27)
        _check_bits("request.repl_snp", self.repl_snp, 1)
        _check_bits("request.snp_vec_0", self.snp_vec_0, 1)
        _check_bits("request.txn_id", self.txn_id, 12)
        _check_bits("request.chi_opcode", self.chi_opcode, 7)
        _check_bits("request.ret_to_src", self.ret_to_src, 1)

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> "Request":
        """Build a request from a full mapping; unknown/missing fields error."""
        _require_fields("request", data, REQUEST_FIELDS)
        return cls(**{name: data[name] for name in REQUEST_FIELDS})

    def as_dict(self) -> dict[str, int]:
        """Return all request payload fields needed for identity comparison."""
        return {
            "set": self.set,
            "bank": self.bank,
            "tag": self.tag,
            "repl_snp": self.repl_snp,
            "snp_vec_0": self.snp_vec_0,
            "txn_id": self.txn_id,
            "chi_opcode": self.chi_opcode,
            "ret_to_src": self.ret_to_src,
        }


@dataclass(frozen=True)
class RespInfo:
    """One entry of the 16-slot respInfo dependency table."""

    valid: int = 0
    set: int = 0
    tag: int = 0
    opcode: int = 0
    req_id: int = 0
    w_compack: int = 0

    def __post_init__(self) -> None:
        _check_bits("resp_info.valid", self.valid, 1)
        _check_bits("resp_info.set", self.set, 13)
        _check_bits("resp_info.tag", self.tag, 27)
        _check_bits("resp_info.opcode", self.opcode, 7)
        _check_bits("resp_info.req_id", self.req_id, 12)
        _check_bits("resp_info.w_compack", self.w_compack, 1)

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> "RespInfo":
        """Build one respInfo entry from a full mapping with strict keys."""
        _require_fields("resp_info", data, RESP_INFO_FIELDS)
        return cls(**{name: data[name] for name in RESP_INFO_FIELDS})


@dataclass(frozen=True)
class Ack:
    """Acknowledge channel used to unlock dependency-waiting entries."""

    valid: int = 0
    txn_id: int = 0
    opcode: int = 0

    def __post_init__(self) -> None:
        _check_bits("ack.valid", self.valid, 1)
        _check_bits("ack.txn_id", self.txn_id, 12)
        _check_bits("ack.opcode", self.opcode, 7)

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> "Ack":
        """Build an ack from a full mapping with strict keys."""
        _require_fields("ack", data, ACK_FIELDS)
        return cls(**{name: data[name] for name in ACK_FIELDS})


def zero_resp_info() -> tuple[RespInfo, ...]:
    """Return an all-invalid 16-entry respInfo table."""
    return tuple(RespInfo() for _ in range(16))


_zero_resp_info = zero_resp_info


def resp_info_table(entries: Mapping[int, RespInfo] | None = None) -> tuple[RespInfo, ...]:
    """Build a 16-entry table from explicit ``{index: RespInfo}`` overrides."""
    table = [RespInfo() for _ in range(16)]
    if entries:
        for index, entry in entries.items():
            if not isinstance(index, int) or not 0 <= index < 16:
                raise ValueError(f"respInfo index out of range: {index!r}")
            if not isinstance(entry, RespInfo):
                raise TypeError(f"respInfo[{index}] must be RespInfo, got {type(entry).__name__}")
            table[index] = entry
    return tuple(table)


@dataclass(frozen=True)
class CycleFrame:
    """One complete, explicit drive frame for a SnoopUnit clock cycle.

    Every non-clock input pin is represented here.  The driver expands this
    object into the full pin mapping, so tests never rely on default-zero pin
    fill and never touch the physical clock pin.
    """

    reset: int = 0
    valid: int = 0
    request: Request = field(default_factory=Request)
    out_ready: int = 0
    resp_info: tuple[RespInfo, ...] = field(default_factory=_zero_resp_info)
    ack: Ack = field(default_factory=Ack)

    def __post_init__(self) -> None:
        _check_bits("frame.reset", self.reset, 1)
        _check_bits("frame.valid", self.valid, 1)
        _check_bits("frame.out_ready", self.out_ready, 1)
        if len(self.resp_info) != 16:
            raise ValueError(f"resp_info must have 16 entries, got {len(self.resp_info)}")

    def to_input_values(self) -> dict[str, int]:
        """Expand this frame to every non-clock input pin exactly once."""
        values: dict[str, int] = {
            "reset": self.reset,
            "io_in_valid": self.valid,
            "io_in_bits_set": self.request.set,
            "io_in_bits_bank": self.request.bank,
            "io_in_bits_tag": self.request.tag,
            "io_in_bits_replSnp": self.request.repl_snp,
            "io_in_bits_snpVec_0": self.request.snp_vec_0,
            "io_in_bits_txnID": self.request.txn_id,
            "io_in_bits_chiOpcode": self.request.chi_opcode,
            "io_in_bits_retToSrc": self.request.ret_to_src,
            "io_out_ready": self.out_ready,
            "io_ack_valid": self.ack.valid,
            "io_ack_bits_txnID": self.ack.txn_id,
            "io_ack_bits_opcode": self.ack.opcode,
        }
        for index, entry in enumerate(self.resp_info):
            prefix = f"io_respInfo_{index}_"
            values[prefix + "valid"] = entry.valid
            values[prefix + "bits_set"] = entry.set
            values[prefix + "bits_tag"] = entry.tag
            values[prefix + "bits_opcode"] = entry.opcode
            values[prefix + "bits_reqID"] = entry.req_id
            values[prefix + "bits_w_compack"] = entry.w_compack
        expected = set(INPUT_WIDTHS) - {"clock"}
        if set(values) != expected:
            missing = sorted(expected - set(values))
            extra = sorted(set(values) - expected)
            raise SnoopUnitEnvironmentError(
                f"CycleFrame pin expansion mismatch: missing={missing}, extra={extra}"
            )
        return values

    @classmethod
    def from_input_values(cls, values: Mapping[str, int]) -> "CycleFrame":
        """Decode a captured raw input snapshot back into a frame."""
        requests = Request(
            set=values["io_in_bits_set"],
            bank=values["io_in_bits_bank"],
            tag=values["io_in_bits_tag"],
            repl_snp=values["io_in_bits_replSnp"],
            snp_vec_0=values["io_in_bits_snpVec_0"],
            txn_id=values["io_in_bits_txnID"],
            chi_opcode=values["io_in_bits_chiOpcode"],
            ret_to_src=values["io_in_bits_retToSrc"],
        )
        resp_info = tuple(
            RespInfo(
                valid=values[f"io_respInfo_{index}_valid"],
                set=values[f"io_respInfo_{index}_bits_set"],
                tag=values[f"io_respInfo_{index}_bits_tag"],
                opcode=values[f"io_respInfo_{index}_bits_opcode"],
                req_id=values[f"io_respInfo_{index}_bits_reqID"],
                w_compack=values[f"io_respInfo_{index}_bits_w_compack"],
            )
            for index in range(16)
        )
        return cls(
            reset=values["reset"],
            valid=values["io_in_valid"],
            request=requests,
            out_ready=values["io_out_ready"],
            resp_info=resp_info,
            ack=Ack(
                valid=values["io_ack_valid"],
                txn_id=values["io_ack_bits_txnID"],
                opcode=values["io_ack_bits_opcode"],
            ),
        )


@dataclass(frozen=True)
class OutputSnapshot:
    """All visible SnoopUnit output pins in one immutable value."""

    valid: int
    set: int
    bank: int
    tag: int
    snp_vec_0: int
    txn_id: int
    fwd_nid: int
    fwd_txn_id: int
    chi_opcode: int
    ret_to_src: int
    do_not_go_to_sd: int

    def as_tuple(self) -> tuple[int, ...]:
        """Return the complete visible output vector for exact comparison."""
        return (
            self.valid,
            self.set,
            self.bank,
            self.tag,
            self.snp_vec_0,
            self.txn_id,
            self.fwd_nid,
            self.fwd_txn_id,
            self.chi_opcode,
            self.ret_to_src,
            self.do_not_go_to_sd,
        )

    def payload_tuple(self) -> tuple[int, ...]:
        """Return the request payload plus constant output fields."""
        return self.as_tuple()[1:]

    @classmethod
    def from_bundle_value(
        cls,
        value,
        *,
        expected_widths: Mapping[str, int] = OUTPUT_WIDTHS,
    ) -> "OutputSnapshot":
        """Decode a Toffee BundleValue with strict width and X/Z checks."""
        fields = {
            "valid": "io_out_valid",
            "set": "io_out_bits_set",
            "bank": "io_out_bits_bank",
            "tag": "io_out_bits_tag",
            "snp_vec_0": "io_out_bits_snpVec_0",
            "txn_id": "io_out_bits_txnID",
            "fwd_nid": "io_out_bits_fwdNID",
            "fwd_txn_id": "io_out_bits_fwdTxnID",
            "chi_opcode": "io_out_bits_chiOpcode",
            "ret_to_src": "io_out_bits_retToSrc",
            "do_not_go_to_sd": "io_out_bits_doNotGoToSD",
        }
        decoded: dict[str, int] = {}
        for local_name, pin_name in fields.items():
            word = value[pin_name]
            actual_width = word.width
            expected_width = expected_widths[pin_name]
            if actual_width != expected_width:
                raise SnoopUnitEnvironmentError(
                    f"output pin {pin_name!r} sampled width {actual_width}, "
                    f"spec expects {expected_width}"
                )
            decoded[local_name] = word.as_int()
        return cls(**decoded)


@dataclass(frozen=True)
class CycleSnapshot:
    """One immutable all-channel snapshot captured before the rising edge."""

    inputs: Mapping[str, int]
    outputs: OutputSnapshot
    input_widths: Mapping[str, int]
    output_widths: Mapping[str, int]
    clock: int = 0
    clock_width: int = 1

    def __post_init__(self) -> None:
        object.__setattr__(self, "inputs", MappingProxyType(dict(self.inputs)))
        object.__setattr__(self, "input_widths", MappingProxyType(dict(self.input_widths)))
        object.__setattr__(self, "output_widths", MappingProxyType(dict(self.output_widths)))

    @property
    def frame(self) -> CycleFrame:
        """Decode the actually observed inputs for model/checker use."""
        return CycleFrame.from_input_values(self.inputs)


@dataclass(frozen=True)
class HandshakeEvent:
    """One physical output fire (`io_out_valid & io_out_ready`)."""

    cycle_index: int
    uid: int | None
    source: str
    payload: Request
    slot_index: int | None
    accepted_cycle: int | None


@dataclass(frozen=True)
class Response:
    """One returned response (real output handshake) with sampled widths.

    ``sampled_widths`` records the actual readable width of every output pin
    for this observation.  Independent expectations keep specification widths
    (``OUTPUT_WIDTHS``), so a narrowed pin is a width error and is never
    silently accepted.
    """

    cycle_index: int
    uid: int | None
    source: str
    payload: Request
    output: OutputSnapshot
    sampled_widths: Mapping[str, int]
    accepted_cycle: int | None = None
    slot_index: int | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "sampled_widths", MappingProxyType(dict(self.sampled_widths))
        )


@dataclass(frozen=True)
class CyclePrediction:
    """Combinational expectation and coverage classifications for one cycle."""

    cycle_index: int
    frame: CycleFrame
    output: OutputSnapshot
    dep_match: bool
    match_indices: tuple[int, ...]
    wait_id: int
    can_flow: bool
    arb_valid: bool
    chosen_index: int | None
    occupancy_before: int
    ready_count: int
    alloc: bool
    insert_index: int | None
    bypass_handshake: bool
    arb_grant: bool
    release_index: int | None
    ack_unlock_index: int | None
    ack_waiter_count: int
    offer_uid: int | None
    output_uid: int | None
    output_source: str | None
    stalled_uid: int | None
    event: HandshakeEvent | None
    reset_asserted: bool
    cancelled_uids: tuple[int, ...] = ()
    ack_matching_waiters: int = 0
    previous_out_ready: int | None = None
    previous_buffer_stall: bool = False
    previous_release_index: int | None = None

    @property
    def input_accepted(self) -> bool:
        """Whether the offered input was retained by hardware this cycle."""
        return self.bypass_handshake or self.alloc


@dataclass(frozen=True)
class CycleResult:
    """Environment result combining the snapshot, oracle prediction and fire."""

    cycle_index: int
    frame: CycleFrame
    snapshot: CycleSnapshot
    prediction: CyclePrediction
    actual_output: OutputSnapshot
    handshake: HandshakeEvent | None

    @property
    def expected_output(self) -> OutputSnapshot:
        return self.prediction.output

    @property
    def accepted(self) -> bool:
        """Whether hardware retained the offered request (bypass or buffer)."""
        return self.prediction.input_accepted

    @property
    def response(self) -> Response | None:
        """Return the response produced on this cycle, if a handshake fired."""
        if self.handshake is None:
            return None
        return Response(
            cycle_index=self.handshake.cycle_index,
            uid=self.handshake.uid,
            source=self.handshake.source,
            payload=self.handshake.payload,
            output=self.actual_output,
            sampled_widths=self.snapshot.output_widths,
            accepted_cycle=self.handshake.accepted_cycle,
            slot_index=self.handshake.slot_index,
        )


def request_from_output(output: OutputSnapshot) -> Request:
    """Decode the visible payload fields carried by a real output snapshot."""
    return Request(
        set=output.set,
        bank=output.bank,
        tag=output.tag,
        repl_snp=0,
        snp_vec_0=output.snp_vec_0,
        txn_id=output.txn_id,
        chi_opcode=output.chi_opcode,
        ret_to_src=output.ret_to_src,
    )


@dataclass
class LedgerEntry:
    """Per-UID offer/accept/complete/cancel accounting for one input request."""

    uid: int
    payload: Request
    offered_cycle: int
    accepted_cycle: int | None = None
    completed_cycle: int | None = None
    cancelled_cycle: int | None = None
    source: str | None = None
    wait_id: int | None = None
    unlocked_cycle: int | None = None

    @property
    def outstanding(self) -> bool:
        return (
            self.accepted_cycle is not None
            and self.completed_cycle is None
            and self.cancelled_cycle is None
        )

    @property
    def status(self) -> str:
        if self.cancelled_cycle is not None:
            return "cancelled"
        if self.completed_cycle is not None:
            return "completed"
        if self.accepted_cycle is not None:
            return "outstanding"
        return "unaccepted"


@dataclass(frozen=True)
class LedgerSummary:
    """Counts and still-unresolved UIDs for finish/checker diagnostics."""

    offered: int
    accepted: int
    completed: int
    cancelled: int
    unaccepted: int
    outstanding: int
    outstanding_uids: tuple[int, ...]
