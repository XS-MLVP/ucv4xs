"""Port-bound transaction environment for the staged slice1 DUT.

The native DUT and clock remain owned by the root fixtures.  This module owns
only the functional input pins and observes outputs through immutable Bundle
snapshots.  Port names, directions, and readable widths come from the current
native export; specification widths are checked separately by port tests.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
import sys
from typing import Any

from toffee import (
    AnyOf,
    Bundle,
    ClockCycles,
    Execution,
    FallingEdge,
    ReadyValid,
    ReadyValidMonitor,
    RisingEdge,
    Role,
    Scoreboard,
    ScoreboardMismatch,
    SignalDriver,
    SimTimeout,
    SyncDriver,
    TaskComplete,
    XCommClockBackend,
    XEventKind,
    drive_ready_valid,
)


INPUT_PORTS: dict[str, str] = {
    "reset": "reset",
    "a_valid": "io_in_a_valid",
    "a_opcode": "io_in_a_bits_opcode",
    "a_param": "io_in_a_bits_param",
    "a_size": "io_in_a_bits_size",
    "a_source": "io_in_a_bits_source",
    "a_address": "io_in_a_bits_address",
    "a_req_source": "io_in_a_bits_user_reqSource",
    "a_alias": "io_in_a_bits_user_alias",
    "a_vaddr": "io_in_a_bits_user_vaddr",
    "a_keyword": "io_in_a_bits_echo_isKeyword",
    "a_need_hint": "io_in_a_bits_user_needHint",
    "a_corrupt": "io_in_a_bits_corrupt",
    "b_ready": "io_in_b_ready",
    "c_valid": "io_in_c_valid",
    "c_opcode": "io_in_c_bits_opcode",
    "c_param": "io_in_c_bits_param",
    "c_size": "io_in_c_bits_size",
    "c_source": "io_in_c_bits_source",
    "c_address": "io_in_c_bits_address",
    "c_data": "io_in_c_bits_data",
    "c_corrupt": "io_in_c_bits_corrupt",
    "d_ready": "io_in_d_ready",
    "e_valid": "io_in_e_valid",
    "e_sink": "io_in_e_bits_sink",
    "hint_ready": "io_l1Hint_ready",
    "prefetch_req_valid": "io_prefetch_req_valid",
    "prefetch_req_tag": "io_prefetch_req_bits_tag",
    "prefetch_req_set": "io_prefetch_req_bits_set",
    "prefetch_req_vaddr": "io_prefetch_req_bits_vaddr",
    "prefetch_req_need_t": "io_prefetch_req_bits_needT",
    "prefetch_req_source": "io_prefetch_req_bits_source",
    "prefetch_req_pf_source": "io_prefetch_req_bits_pfSource",
    "prefetch_req_cdp_depth": "io_prefetch_req_bits_cdpPfDepth",
    "prefetch_resp_ready": "io_prefetch_resp_ready",
    "tx_req_ready": "io_out_tx_req_ready",
    "tx_rsp_ready": "io_out_tx_rsp_ready",
    "tx_dat_ready": "io_out_tx_dat_ready",
    "rx_rsp_valid": "io_out_rx_rsp_valid",
    "rx_rsp_src_id": "io_out_rx_rsp_bits_srcID",
    "rx_rsp_txn_id": "io_out_rx_rsp_bits_txnID",
    "rx_rsp_opcode": "io_out_rx_rsp_bits_opcode",
    "rx_rsp_resp_err": "io_out_rx_rsp_bits_respErr",
    "rx_rsp_resp": "io_out_rx_rsp_bits_resp",
    "rx_rsp_db_id": "io_out_rx_rsp_bits_dbID",
    "rx_rsp_credit_type": "io_out_rx_rsp_bits_pCrdType",
    "rx_rsp_trace_tag": "io_out_rx_rsp_bits_traceTag",
    "rx_dat_valid": "io_out_rx_dat_valid",
    "rx_dat_txn_id": "io_out_rx_dat_bits_txnID",
    "rx_dat_home_nid": "io_out_rx_dat_bits_homeNID",
    "rx_dat_opcode": "io_out_rx_dat_bits_opcode",
    "rx_dat_resp_err": "io_out_rx_dat_bits_respErr",
    "rx_dat_resp": "io_out_rx_dat_bits_resp",
    "rx_dat_db_id": "io_out_rx_dat_bits_dbID",
    "rx_dat_data_id": "io_out_rx_dat_bits_dataID",
    "rx_dat_trace_tag": "io_out_rx_dat_bits_traceTag",
    "rx_dat_data": "io_out_rx_dat_bits_data",
    "rx_dat_data_check": "io_out_rx_dat_bits_dataCheck",
    "rx_dat_poison": "io_out_rx_dat_bits_poison",
    "rx_snp_valid": "io_out_rx_snp_valid",
    "rx_snp_qos": "io_out_rx_snp_bits_qos",
    "rx_snp_src_id": "io_out_rx_snp_bits_srcID",
    "rx_snp_txn_id": "io_out_rx_snp_bits_txnID",
    "rx_snp_fwd_nid": "io_out_rx_snp_bits_fwdNID",
    "rx_snp_fwd_txn_id": "io_out_rx_snp_bits_fwdTxnID",
    "rx_snp_opcode": "io_out_rx_snp_bits_opcode",
    "rx_snp_addr": "io_out_rx_snp_bits_addr",
    "rx_snp_ns": "io_out_rx_snp_bits_ns",
    "rx_snp_do_not_go_to_sd": "io_out_rx_snp_bits_doNotGoToSD",
    "rx_snp_ret_to_src": "io_out_rx_snp_bits_retToSrc",
    "rx_snp_trace_tag": "io_out_rx_snp_bits_traceTag",
    "rx_snp_mpam_perf_group": "io_out_rx_snp_bits_mpam_perfMonGroup",
    "rx_snp_mpam_part_id": "io_out_rx_snp_bits_mpam_partID",
    "rx_snp_mpam_ns": "io_out_rx_snp_bits_mpam_mpamNS",
    "bore_array": "boreChildrenBd_bore_array",
    "bore_all": "boreChildrenBd_bore_all",
    "bore_req": "boreChildrenBd_bore_req",
    "bore_write_en": "boreChildrenBd_bore_writeen",
    "bore_be": "boreChildrenBd_bore_be",
    "bore_addr": "boreChildrenBd_bore_addr",
    "bore_in_data": "boreChildrenBd_bore_indata",
    "bore_read_en": "boreChildrenBd_bore_readen",
    "bore_addr_read": "boreChildrenBd_bore_addr_rd",
}


OUTPUT_PORTS: dict[str, str] = {
    "a_ready": "io_in_a_ready",
    "b_valid": "io_in_b_valid",
    "b_opcode": "io_in_b_bits_opcode",
    "b_param": "io_in_b_bits_param",
    "b_address": "io_in_b_bits_address",
    "b_data": "io_in_b_bits_data",
    "c_ready": "io_in_c_ready",
    "d_valid": "io_in_d_valid",
    "d_opcode": "io_in_d_bits_opcode",
    "d_param": "io_in_d_bits_param",
    "d_source": "io_in_d_bits_source",
    "d_sink": "io_in_d_bits_sink",
    "d_denied": "io_in_d_bits_denied",
    "d_echo_is_keyword": "io_in_d_bits_echo_isKeyword",
    "d_data": "io_in_d_bits_data",
    "d_corrupt": "io_in_d_bits_corrupt",
    "hint_valid": "io_l1Hint_valid",
    "hint_source_id": "io_l1Hint_bits_sourceId",
    "hint_is_keyword": "io_l1Hint_bits_isKeyword",
    "hint_has_data": "io_l1Hint_bits_hasData",
    "hint_is_dcache": "io_l1Hint_bits_isDcache",
    "prefetch_train_valid": "io_prefetch_train_valid",
    "prefetch_train_tag": "io_prefetch_train_bits_tag",
    "prefetch_train_set": "io_prefetch_train_bits_set",
    "prefetch_train_need_t": "io_prefetch_train_bits_needT",
    "prefetch_train_source": "io_prefetch_train_bits_source",
    "prefetch_train_vaddr": "io_prefetch_train_bits_vaddr",
    "prefetch_train_hit": "io_prefetch_train_bits_hit",
    "prefetch_train_prefetched": "io_prefetch_train_bits_prefetched",
    "prefetch_train_pf_source": "io_prefetch_train_bits_pfsource",
    "prefetch_train_req_source": "io_prefetch_train_bits_reqsource",
    "prefetch_train_evict_tag": "io_prefetch_train_bits_evict_tag",
    "prefetch_train_evict_set": "io_prefetch_train_bits_evict_set",
    "prefetch_train_cdp_vpn_valid": "io_prefetch_train_bits_cdp_vpn_train_valid",
    "prefetch_train_cdp_filter_hit": "io_prefetch_train_bits_cdp_filter_train_hit",
    "prefetch_train_cdp_filter_evict": "io_prefetch_train_bits_cdp_filter_train_evict",
    "prefetch_train_is_cdp": "io_prefetch_train_bits_is_cdp_train",
    "prefetch_train_is_other": "io_prefetch_train_bits_is_other_train",
    "prefetch_req_ready": "io_prefetch_req_ready",
    "prefetch_resp_valid": "io_prefetch_resp_valid",
    "data_refill_valid": "io_dataRefill_valid",
    "data_refill_latency": "io_dataRefill_bits_latency",
    "error_valid": "io_error_valid",
    "error_bits_valid": "io_error_bits_valid",
    "error_address": "io_error_bits_address",
    "l2_miss": "io_l2Miss",
    "tx_req_valid": "io_out_tx_req_valid",
    "tx_req_qos": "io_out_tx_req_bits_qos",
    "tx_req_txn_id": "io_out_tx_req_bits_txnID",
    "tx_req_return_nid": "io_out_tx_req_bits_returnNID",
    "tx_req_stash_nid_valid": "io_out_tx_req_bits_stashNIDValid",
    "tx_req_return_txn_id": "io_out_tx_req_bits_returnTxnID",
    "tx_req_opcode": "io_out_tx_req_bits_opcode",
    "tx_req_addr": "io_out_tx_req_bits_addr",
    "tx_req_ns": "io_out_tx_req_bits_ns",
    "tx_req_likely_shared": "io_out_tx_req_bits_likelyshared",
    "tx_req_allow_retry": "io_out_tx_req_bits_allowRetry",
    "tx_req_order": "io_out_tx_req_bits_order",
    "tx_req_credit_type": "io_out_tx_req_bits_pCrdType",
    "tx_req_mem_allocate": "io_out_tx_req_bits_memAttr_allocate",
    "tx_req_mem_cacheable": "io_out_tx_req_bits_memAttr_cacheable",
    "tx_req_mem_device": "io_out_tx_req_bits_memAttr_device",
    "tx_req_mem_ewa": "io_out_tx_req_bits_memAttr_ewa",
    "tx_req_snp_attr": "io_out_tx_req_bits_snpAttr",
    "tx_req_lp_id": "io_out_tx_req_bits_lpIDWithPadding",
    "tx_req_snoop_me": "io_out_tx_req_bits_snoopMe",
    "tx_req_exp_comp_ack": "io_out_tx_req_bits_expCompAck",
    "tx_req_tag_op": "io_out_tx_req_bits_tagOp",
    "tx_req_trace_tag": "io_out_tx_req_bits_traceTag",
    "tx_req_mpam_perf_group": "io_out_tx_req_bits_mpam_perfMonGroup",
    "tx_req_mpam_part_id": "io_out_tx_req_bits_mpam_partID",
    "tx_req_mpam_ns": "io_out_tx_req_bits_mpam_mpamNS",
    "tx_req_reserved": "io_out_tx_req_bits_rsvdc",
    "tx_rsp_valid": "io_out_tx_rsp_valid",
    "tx_rsp_qos": "io_out_tx_rsp_bits_qos",
    "tx_rsp_target_nid": "io_out_tx_rsp_bits_tgtID",
    "tx_rsp_txn_id": "io_out_tx_rsp_bits_txnID",
    "tx_rsp_opcode": "io_out_tx_rsp_bits_opcode",
    "tx_rsp_resp_err": "io_out_tx_rsp_bits_respErr",
    "tx_rsp_resp": "io_out_tx_rsp_bits_resp",
    "tx_rsp_fwd_state": "io_out_tx_rsp_bits_fwdState",
    "tx_rsp_c_busy": "io_out_tx_rsp_bits_cBusy",
    "tx_rsp_db_id": "io_out_tx_rsp_bits_dbID",
    "tx_rsp_credit_type": "io_out_tx_rsp_bits_pCrdType",
    "tx_rsp_tag_op": "io_out_tx_rsp_bits_tagOp",
    "tx_rsp_trace_tag": "io_out_tx_rsp_bits_traceTag",
    "tx_dat_valid": "io_out_tx_dat_valid",
    "tx_dat_target_nid": "io_out_tx_dat_bits_tgtID",
    "tx_dat_txn_id": "io_out_tx_dat_bits_txnID",
    "tx_dat_home_nid": "io_out_tx_dat_bits_homeNID",
    "tx_dat_opcode": "io_out_tx_dat_bits_opcode",
    "tx_dat_resp_err": "io_out_tx_dat_bits_respErr",
    "tx_dat_resp": "io_out_tx_dat_bits_resp",
    "tx_dat_data_source": "io_out_tx_dat_bits_dataSource",
    "tx_dat_db_id": "io_out_tx_dat_bits_dbID",
    "tx_dat_cc_id": "io_out_tx_dat_bits_ccID",
    "tx_dat_data_id": "io_out_tx_dat_bits_dataID",
    "tx_dat_trace_tag": "io_out_tx_dat_bits_traceTag",
    "tx_dat_be": "io_out_tx_dat_bits_be",
    "tx_dat_data": "io_out_tx_dat_bits_data",
    "tx_dat_data_check": "io_out_tx_dat_bits_dataCheck",
    "tx_dat_poison": "io_out_tx_dat_bits_poison",
    "rx_snp_ready": "io_out_rx_snp_ready",
    "cdp_valid": "io_cdp_triggers_valid",
    "cdp_data": "io_cdp_triggers_bits_data",
    "cdp_pf_depth": "io_cdp_triggers_bits_pfDepth",
    "cdp_pf_source": "io_cdp_triggers_bits_pfSource",
    "cdp_is_hit": "io_cdp_triggers_bits_isHit",
    "bore_ack": "boreChildrenBd_bore_ack",
    "bore_out_data": "boreChildrenBd_bore_outdata",
}


def _add_repeated_ports() -> None:
    """Add indexed credit, perf, and SRAM-control ports without aliases."""
    for index in range(16):
        INPUT_PORTS[f"credit_{index}_grant"] = f"io_pCrd_{index}_grant"
        OUTPUT_PORTS[f"credit_{index}_query_valid"] = (
            f"io_pCrd_{index}_query_valid"
        )
        OUTPUT_PORTS[f"credit_{index}_query_type"] = (
            f"io_pCrd_{index}_query_bits_pCrdType"
        )
        OUTPUT_PORTS[f"credit_{index}_query_src_id"] = (
            f"io_pCrd_{index}_query_bits_srcID"
        )

    for index in (0, 1, *range(3, 17)):
        OUTPUT_PORTS[f"perf_{index}"] = f"io_perf_{index}_value"

    for index in range(18):
        prefix = "sigFromSrams_bore" if index == 0 else f"sigFromSrams_bore_{index}"
        for signal in (
            "ram_hold",
            "ram_bypass",
            "ram_bp_clken",
            "ram_aux_clk",
            "ram_aux_ckbp",
            "ram_mcp_hold",
            "cgen",
        ):
            INPUT_PORTS[f"bore_control_{index}_{signal}"] = f"{prefix}_{signal}"


_add_repeated_ports()


def _native_xdata_kind(dut: Any) -> tuple[Any, Any]:
    module = sys.modules[type(dut).__module__]
    return module.xsp.XData.In, module.xsp.XData.Out


def _validate_schema(
    dut: Any,
    schema: Mapping[str, str],
    expected_direction: Any,
    *,
    label: str,
) -> dict[str, int]:
    widths: dict[str, int] = {}
    for logical_name, port_name in schema.items():
        if not hasattr(dut, port_name):
            raise AttributeError(
                f"{label} bundle references missing DUT port {port_name!r} "
                f"for field {logical_name!r}"
            )
        pin = getattr(dut, port_name)
        if getattr(pin, "mIOType", None) != expected_direction:
            raise ValueError(
                f"{label} bundle field {logical_name!r} maps to {port_name!r} "
                "with the wrong DUT direction"
            )
        widths[logical_name] = int(pin.mWidth)
    return widths


A_BITS_PORTS: dict[str, str] = {
    "opcode": "io_in_a_bits_opcode",
    "param": "io_in_a_bits_param",
    "size": "io_in_a_bits_size",
    "source": "io_in_a_bits_source",
    "address": "io_in_a_bits_address",
    "req_source": "io_in_a_bits_user_reqSource",
    "alias": "io_in_a_bits_user_alias",
    "vaddr": "io_in_a_bits_user_vaddr",
    "need_hint": "io_in_a_bits_user_needHint",
    "keyword": "io_in_a_bits_echo_isKeyword",
    "corrupt": "io_in_a_bits_corrupt",
}

_A_BITS_WIDTHS: dict[str, int] = {
    "opcode": 4,
    "param": 3,
    "size": 3,
    "source": 8,
    "address": 48,
    "req_source": 5,
    "alias": 2,
    "vaddr": 44,
    "need_hint": 1,
    "keyword": 1,
    "corrupt": 1,
}


class RequestValidationError(ValueError):
    """A request payload does not satisfy the staged slice1 port contract."""


class UnknownRequestFieldError(RequestValidationError):
    """The request payload contains a field that has no bound DUT port."""


class MissingRequestFieldError(RequestValidationError):
    """The request payload omits a required DUT input field."""


class UnknownResponseFieldError(ValueError):
    """An expectation names a D response field that the DUT does not export."""


class MissingResponseFieldError(ValueError):
    """An exact D response expectation omits one or more required fields."""


class ResponseWidthMismatchError(ValueError):
    """The actual response snapshot width differs from the specification width."""


@dataclass(frozen=True)
class ARequest:
    """Complete validated logical A-channel request.

    Every exported A payload field is required.  Missing fields are never
    replaced by zero, and values are checked against the specification widths
    rather than being truncated to the native binding.  Exact L1 opcode/param
    encodings remain open in the derived specification.
    """

    opcode: int
    param: int
    size: int
    source: int
    address: int
    req_source: int
    alias: int
    vaddr: int
    need_hint: int
    corrupt: int
    keyword: int = 0

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "ARequest":
        """Construct a request while reporting unknown and missing keys."""
        if not isinstance(payload, Mapping):
            raise TypeError("slice1 A request payload must be a mapping")
        payload = {"keyword": 0, **payload}
        keys = set(payload)
        expected = set(_A_BITS_WIDTHS)
        unknown = sorted(keys - expected)
        if unknown:
            raise UnknownRequestFieldError(
                f"unknown slice1 A request fields: {unknown!r}"
            )
        missing = sorted(expected - keys)
        if missing:
            raise MissingRequestFieldError(
                f"missing slice1 A request fields: {missing!r}"
            )
        return cls(**{name: payload[name] for name in _A_BITS_WIDTHS})

    def __post_init__(self) -> None:
        for name, width in _A_BITS_WIDTHS.items():
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value < (1 << width):
                raise RequestValidationError(
                    f"invalid {name} for {width}-bit port: {value!r}"
                )

    def to_drive(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in A_BITS_PORTS}


D_RESPONSE_SPEC_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "opcode": 4,
        "param": 2,
        "source": 8,
        "sink": 8,
        "denied": 1,
        "echo_is_keyword": 1,
        "data": 256,
        "corrupt": 1,
    }
)
D_RESPONSE_FIELDS = tuple(D_RESPONSE_SPEC_WIDTHS)


@dataclass(frozen=True)
class DResponse:
    """Immutable D-channel response decoded from one monitor snapshot.

    ``sampled_widths`` records the actual binding widths captured with this
    response.  They are intentionally separate from the specification widths
    in ``D_RESPONSE_SPEC_WIDTHS`` so a clipped port cannot silently redefine
    the independent expectation.
    """

    opcode: int
    param: int
    source: int
    sink: int
    denied: int
    echo_is_keyword: int
    data: int
    corrupt: int
    sampled_widths: Mapping[str, int] = field(
        default_factory=dict, compare=False, repr=False
    )

    def __post_init__(self) -> None:
        widths = dict(self.sampled_widths)
        unknown = sorted(set(widths) - set(D_RESPONSE_FIELDS))
        if unknown:
            raise ValueError(f"unknown sampled D response fields: {unknown!r}")
        for name, width in widths.items():
            if type(width) is not int or width < 1:
                raise ValueError(
                    f"invalid sampled width for D.{name}: {width!r}"
                )
        object.__setattr__(self, "sampled_widths", MappingProxyType(widths))

    def width_of(self, field_name: str) -> int:
        if field_name not in D_RESPONSE_SPEC_WIDTHS:
            raise KeyError(f"unknown D response field: {field_name!r}")
        try:
            return self.sampled_widths[field_name]
        except KeyError as error:
            raise ValueError(
                f"D response has no recorded sampled width for {field_name!r}"
            ) from error

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "DResponse":
        widths = {
            name: int(snapshot[f"d_{name}"].width) for name in D_RESPONSE_FIELDS
        }
        return cls(
            opcode=snapshot["d_opcode"].as_int(),
            param=snapshot["d_param"].as_int(),
            source=snapshot["d_source"].as_int(),
            sink=snapshot["d_sink"].as_int(),
            denied=snapshot["d_denied"].as_int(),
            echo_is_keyword=snapshot["d_echo_is_keyword"].as_int(),
            data=snapshot["d_data"].as_int(),
            corrupt=snapshot["d_corrupt"].as_int(),
            sampled_widths=widths,
        )


@dataclass(frozen=True)
class DResponseExpectation:
    """Independent D response oracle using specification precision.

    ``full`` requires every exported D field.  ``predicate`` intentionally
    supports a smaller property oracle (for example response identity) while
    exact protocol encodings remain open.  Both forms validate expected values
    against the fixed specification widths.
    """

    fields: Mapping[str, int]
    exact: bool = True

    def __post_init__(self) -> None:
        payload = dict(self.fields)
        unknown = sorted(set(payload) - set(D_RESPONSE_FIELDS))
        if unknown:
            raise UnknownResponseFieldError(
                f"unknown D response expectation fields: {unknown!r}"
            )
        if self.exact:
            missing = sorted(set(D_RESPONSE_FIELDS) - set(payload))
            if missing:
                raise MissingResponseFieldError(
                    f"exact D response expectation is missing: {missing!r}"
                )
        elif not payload:
            raise ValueError("a D response predicate needs at least one field")
        for name, value in payload.items():
            width = D_RESPONSE_SPEC_WIDTHS[name]
            if type(value) is not int or not 0 <= value < (1 << width):
                raise ValueError(
                    f"invalid expected D.{name} for specification width "
                    f"{width}: {value!r}"
                )
        object.__setattr__(self, "fields", MappingProxyType(payload))

    @property
    def spec_widths(self) -> Mapping[str, int]:
        return D_RESPONSE_SPEC_WIDTHS

    @classmethod
    def full(cls, **fields: int) -> "DResponseExpectation":
        return cls(fields=fields, exact=True)

    @classmethod
    def predicate(cls, **fields: int) -> "DResponseExpectation":
        return cls(fields=fields, exact=False)


class TransactionState(str, Enum):
    """Lifecycle phases for one public A/D transaction."""

    CREATED = "created"
    OFFERED = "offered"
    ACCEPTED = "accepted"
    RESPONDED = "responded"
    FINISHED = "finished"
    FAILED = "failed"


class TransactionStateError(RuntimeError):
    """A public transaction method was called outside its legal phase."""


class IncompleteTransactionError(RuntimeError):
    """A transaction reached finish without the required terminal response."""


class MissingOracleError(ValueError):
    """A transaction cannot be marked finished without an independent oracle."""


class UnexpectedResponseError(RuntimeError):
    """A quiet completion window observed an additional D response."""


class ResponseIdentityMismatchError(AssertionError):
    """The observed D response identity differs from the accepted request."""


class Slice1Transaction:
    """Public four-phase A-to-D transaction handle.

    ``send`` offers the request through ``SyncDriver`` without advancing the
    clock itself, ``accepted`` waits for the real valid/ready edge,
    ``wait_response`` consumes the first monitored D handshake, and ``finish``
    applies an independent expectation plus an optional bounded silence check.
    """

    def __init__(self, environment: "Slice1Env", request: ARequest):
        self._env = environment
        self.request = request
        self._state = TransactionState.CREATED
        self._history: list[tuple[TransactionState, str]] = [
            (TransactionState.CREATED, "validated at the API boundary")
        ]
        self._accept_task: asyncio.Task[Any] | None = None
        self._accepted_event: Any = None
        self._response: DResponse | None = None

    @property
    def state(self) -> TransactionState:
        return self._state

    @property
    def history(self) -> tuple[tuple[TransactionState, str], ...]:
        return tuple(self._history)

    @property
    def accepted_event(self) -> Any:
        if self._accepted_event is None:
            raise TransactionStateError("transaction has not been accepted")
        return self._accepted_event

    @property
    def response(self) -> DResponse | None:
        return self._response

    def _transition(self, state: TransactionState, reason: str) -> None:
        self._state = state
        self._history.append((state, reason))

    async def send(self) -> "Slice1Transaction":
        """Present the request to the driver until it reaches its first await.

        This method does not advance simulation time.  Returning from
        ``send`` only means the request has been offered; it is not proof of
        acceptance at a ``valid && ready`` rising edge.
        """
        if self._state is not TransactionState.CREATED:
            raise TransactionStateError(
                f"cannot send transaction from state {self._state.value}"
            )
        self._accept_task = asyncio.create_task(
            self._env._accept_a_raw(self.request)
        )
        self._transition(
            TransactionState.OFFERED,
            "request scheduled through the sole Toffee A driver",
        )
        await asyncio.sleep(0)
        if self._accept_task.done():
            await self.accepted()
        return self

    async def accepted(self) -> Any:
        """Wait for and record the real A-channel acceptance edge."""
        if self._state is TransactionState.ACCEPTED:
            return self.accepted_event
        if self._state is not TransactionState.OFFERED:
            raise TransactionStateError(
                f"cannot await acceptance from state {self._state.value}"
            )
        if self._accept_task is None:
            raise TransactionStateError("transaction has no offered driver task")
        try:
            event = await self._accept_task
        except asyncio.CancelledError:
            raise
        except Exception as error:
            self._transition(
                TransactionState.FAILED,
                f"A driver failed before acceptance: {error}",
            )
            raise
        self._accepted_event = event
        self._transition(
            TransactionState.ACCEPTED,
            "real A valid&&ready acceptance edge observed",
        )
        return event

    async def wait_response(self, *, timeout_cycles: int = 40) -> DResponse:
        """Consume the first D handshake within an explicit cycle budget."""
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        if self._state in (
            TransactionState.RESPONDED,
            TransactionState.FINISHED,
        ):
            if self._response is None:
                raise TransactionStateError(
                    f"state {self._state.value} has no recorded response"
                )
            return self._response
        if self._state is not TransactionState.ACCEPTED:
            raise TransactionStateError(
                "response can only be awaited after acceptance; "
                f"current state is {self._state.value}"
            )
        try:
            response = await self._env._receive_d_raw(
                timeout_cycles=timeout_cycles
            )
        except TimeoutError:
            # The request remains outstanding and can still be observed later.
            raise
        except Exception as error:
            self._transition(
                TransactionState.FAILED,
                f"D monitor failed before response: {error}",
            )
            raise
        if response.source != self.request.source:
            self._transition(
                TransactionState.FAILED,
                "D response source does not match the accepted A request",
            )
            raise ResponseIdentityMismatchError(
                f"D response source {response.source:#x} does not match "
                f"accepted A source {self.request.source:#x}"
            )
        self._response = response
        self._transition(
            TransactionState.RESPONDED,
            "first monitored D handshake captured with sampled widths",
        )
        return response

    async def finish(
        self,
        *,
        expected: DResponseExpectation | None = None,
        timeout_cycles: int = 40,
        quiet_cycles: int = 0,
    ) -> DResponse:
        """Compare an independent oracle and settle the transaction.

        If the response has not yet been consumed, ``finish`` waits within
        ``timeout_cycles``.  Optional ``quiet_cycles`` requires that no extra
        D response appears during that bounded completion window.
        """
        if expected is None:
            raise MissingOracleError(
                "finish requires a fixed or property DResponseExpectation"
            )
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        if quiet_cycles < 0:
            raise ValueError("quiet_cycles cannot be negative")
        if self._state is TransactionState.ACCEPTED:
            await self.wait_response(timeout_cycles=timeout_cycles)
        elif self._state is TransactionState.OFFERED:
            raise TransactionStateError(
                "transaction must be accepted before it can finish"
            )
        elif self._state is TransactionState.CREATED:
            raise TransactionStateError(
                "transaction must be sent and accepted before it can finish"
            )
        elif self._state is TransactionState.FINISHED:
            raise TransactionStateError("transaction is already finished")
        elif self._state is TransactionState.FAILED:
            raise TransactionStateError(
                "cannot finish a transaction already marked failed"
            )
        response = self._response
        if response is None:
            raise IncompleteTransactionError(
                "transaction has no D response to check at finish"
            )
        try:
            self._env.compare_response(expected, response)
        except Exception:
            self._transition(
                TransactionState.FAILED,
                "independent D response comparison failed",
            )
            raise
        if quiet_cycles:
            try:
                extra = await self._env.receive_d(
                    timeout_cycles=quiet_cycles
                )
            except TimeoutError:
                pass
            else:
                self._transition(
                    TransactionState.FAILED,
                    "additional D response observed in completion window",
                )
                raise UnexpectedResponseError(
                    "additional D response observed after completed transaction: "
                    f"source={extra.source:#x}"
                )
        self._transition(
            TransactionState.FINISHED,
            "independent response oracle passed and completion settled",
        )
        return response


class Slice1ADriver(SyncDriver[ARequest]):
    """Drive one A request until the real valid/ready handshake accepts it."""

    def __init__(self, port: ReadyValid):
        self.port = port
        super().__init__(
            (port.valid, *port.bits.values()),
            name="slice1-a-request",
        )

    async def _drive_one(self, request: ARequest):
        return await drive_ready_valid(
            self.port.clock,
            self.port.valid,
            self.port.ready,
            lambda: self.port.bits.drive(request.to_drive()),
            bits=self.port.bits,
        )


IDLE_INPUTS: dict[str, int] = {
    name: 0 for name in INPUT_PORTS
}
IDLE_INPUTS.update(
    {
        "b_ready": 1,
        "d_ready": 1,
        "hint_ready": 1,
        "prefetch_resp_ready": 1,
        "tx_req_ready": 1,
        "tx_rsp_ready": 1,
        "tx_dat_ready": 1,
    }
)


@dataclass(frozen=True)
class ChannelOffer:
    """Result of one bounded valid/ready offer made through the env."""

    accepted: bool
    cycles: int
    stalled_cycles: int
    ready_trace: tuple[int, ...]
    observed: tuple[dict[str, int], ...] = ()
    payload_trace: tuple[dict[str, int], ...] = ()


class Slice1Env:
    """One test's bound slice1 interface.

    ``inputs`` is the sole functional input owner.  ``outputs`` is read only.
    The clock pin is deliberately excluded: the root Execution/Backend owns it.
    """

    def __init__(self, dut: Any, coverage: Any = None, ut_check: Any = None):
        self.dut = dut
        self.coverage = coverage
        self.check = ut_check
        input_direction, output_direction = _native_xdata_kind(dut)
        self.input_widths = _validate_schema(
            dut, INPUT_PORTS, input_direction, label="input"
        )
        self.output_widths = _validate_schema(
            dut, OUTPUT_PORTS, output_direction, label="output"
        )
        self.inputs = Bundle.bind(dut, INPUT_PORTS, path="slice1.inputs")
        self.outputs = Bundle.bind(dut, OUTPUT_PORTS, path="slice1.outputs")
        self.clock = dut.clock
        self.clock_owner = "Execution"
        for pin in self.inputs.values():
            pin.AsImmWrite()

        self.a_bits = Bundle.bind(dut, A_BITS_PORTS, path="slice1.a_bits")
        self.a_port = ReadyValid(
            clock=self.clock,
            valid=dut.io_in_a_valid,
            ready=dut.io_in_a_ready,
            bits=self.a_bits,
            role=Role.PRODUCER,
            name="slice1-a",
        )
        self.a_driver = Slice1ADriver(self.a_port)
        self.d_port = ReadyValid(
            clock=self.clock,
            valid=dut.io_in_d_valid,
            ready=dut.io_in_d_ready,
            bits=self.outputs,
            role=Role.MONITOR,
            name="slice1-d",
        )
        self.d_monitor = ReadyValidMonitor(
            self.d_port,
            decoder=DResponse.from_snapshot,
            delivery="lossless",
            capacity=64,
        )
        self.scoreboard = Scoreboard("slice1")
        self.execution: Execution | None = None
        self.accepted_requests: list[ARequest] = []
        self._input_values = dict(IDLE_INPUTS)
        self.drive_idle()

    @property
    def input_port_names(self) -> dict[str, str]:
        return dict(INPUT_PORTS)

    @property
    def output_port_names(self) -> dict[str, str]:
        return dict(OUTPUT_PORTS)

    def attach_execution(self, execution: Execution) -> None:
        """Attach the single active Execution that owns all advancing."""
        if self.execution is not None:
            raise RuntimeError("slice1 env is already attached to an Execution")
        self.execution = execution

    def sample_outputs(self):
        """Capture every exported output at one contract-selected phase."""
        return self.outputs.sample()

    def sample_coverage(self, group: str, **payload: Any) -> Any:
        """Record one formal sample after the caller has captured real DUT facts."""
        if self.coverage is None:
            raise RuntimeError("slice1 env has no functional coverage owner")
        sampler = getattr(self.coverage, f"sample_{group}", None)
        if sampler is not None:
            return sampler(**payload)
        return self.coverage.sample(group, payload)

    def drive_inputs(self, values: Mapping[str, int]) -> None:
        """Update an explicit subset while always driving the complete Bundle."""
        unknown = set(values) - set(INPUT_PORTS)
        if unknown:
            raise KeyError(f"unknown slice1 input fields: {sorted(unknown)!r}")
        pending = dict(self._input_values)
        pending.update(values)
        self.inputs.drive(pending)
        self._input_values = pending

    def drive_idle(self) -> None:
        """Apply the protocol idle values; no response or reset is fabricated."""
        self._input_values = dict(IDLE_INPUTS)
        self.inputs.drive(self._input_values)

    async def reset(self, cycles: int = 2) -> None:
        """Assert asynchronous reset between edges, then release it cleanly."""
        if cycles < 1:
            raise ValueError("reset duration must be at least one cycle")
        await FallingEdge(self.clock)
        self.drive_inputs({"reset": 1})
        await ClockCycles(self.clock, cycles)
        await FallingEdge(self.clock)
        self.drive_inputs({"reset": 0})
        await RisingEdge(self.clock)

    def create_transaction(
        self, request: ARequest | Mapping[str, Any]
    ) -> Slice1Transaction:
        """Validate a payload and create a public transaction without stepping."""
        if self.execution is None:
            raise RuntimeError("slice1 env requires an active Execution")
        if isinstance(request, Mapping):
            validated = ARequest.from_mapping(request)
        elif isinstance(request, ARequest):
            validated = request
        else:
            raise TypeError(
                "slice1 transaction request must be ARequest or a mapping"
            )
        return Slice1Transaction(self, validated)

    async def send_request(
        self, request: ARequest | Mapping[str, Any]
    ) -> Slice1Transaction:
        """Offer one request and return after its acceptance phase."""
        transaction = self.create_transaction(request)
        await transaction.send()
        await transaction.accepted()
        return transaction

    async def _accept_a_raw(self, request: ARequest):
        if self.execution is None:
            raise RuntimeError("slice1 env requires an active Execution")
        event = await self.a_driver.send(request)
        self.accepted_requests.append(request)
        return event

    async def send_a(self, request: ARequest):
        """Offer one A request and return only after its real acceptance edge."""
        return await self._accept_a_raw(request)

    async def _receive_d_raw(self, *, timeout_cycles: int = 40) -> DResponse:
        """Return the first D handshake or fail at the explicit cycle budget."""
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        receive_task = asyncio.create_task(self.d_monitor.recv())
        try:
            event = await AnyOf(
                TaskComplete(receive_task),
                SimTimeout(timeout_cycles, clock=self.clock),
            )
            if event.kind is XEventKind.TIMEOUT:
                raise TimeoutError(
                    f"no D-channel response within {timeout_cycles} cycles"
                )
            transfer = event.value
            return transfer.value
        finally:
            if not receive_task.done():
                receive_task.cancel()
                await asyncio.gather(receive_task, return_exceptions=True)

    async def receive_d(self, *, timeout_cycles: int = 40) -> DResponse:
        """Return the first D handshake through the single response monitor."""
        return await self._receive_d_raw(timeout_cycles=timeout_cycles)

    def compare(self, expected: Any, actual: Any) -> None:
        """Compare full values with Toffee Scoreboard and keep its first error."""
        self.scoreboard.check(expected=expected, actual=actual)

    def compare_response(
        self,
        expected: DResponseExpectation,
        actual: DResponse,
    ) -> None:
        """Compare a D response without adapting the oracle to sampled widths."""
        if not isinstance(expected, DResponseExpectation):
            raise TypeError("expected must be a DResponseExpectation")
        if not isinstance(actual, DResponse):
            raise TypeError("actual must be a DResponse")
        missing_widths = [
            name for name in D_RESPONSE_FIELDS if name not in actual.sampled_widths
        ]
        if missing_widths:
            raise ResponseWidthMismatchError(
                "actual D response did not record sampled widths for "
                f"{missing_widths!r}"
            )
        actual_widths = {
            name: actual.width_of(name) for name in D_RESPONSE_FIELDS
        }
        expected_widths = dict(D_RESPONSE_SPEC_WIDTHS)
        mismatched_widths = {
            name: {
                "specification": expected_widths[name],
                "sampled": actual_widths[name],
            }
            for name in D_RESPONSE_FIELDS
            if actual_widths[name] != expected_widths[name]
        }
        if mismatched_widths:
            raise ResponseWidthMismatchError(
                "D response sampled widths differ from specification: "
                f"{mismatched_widths!r}"
            )
        expected_fields = dict(expected.fields)
        actual_fields = {
            name: getattr(actual, name) for name in expected_fields
        }
        self.compare(expected_fields, actual_fields)

    async def observe_cycles(self, cycles: int = 1) -> None:
        """Advance only through Execution and return the final output snapshot."""
        if cycles < 1:
            raise ValueError("cycles must be positive")
        await ClockCycles(self.clock, cycles)
        return self.sample_outputs()

    def output_values(self, names: tuple[str, ...]) -> dict[str, int]:
        """Capture selected outputs from one immutable snapshot."""
        snapshot = self.sample_outputs()
        return {name: snapshot[name].as_int() for name in names}

    async def drive_at_falling(self, values: Mapping[str, int]) -> None:
        """Change functional inputs only at the falling edge."""
        await FallingEdge(self.clock)
        self.drive_inputs(values)

    async def advance_rising(self, cycles: int = 1):
        """Advance to a rising edge and return the post-edge output snapshot."""
        if cycles < 1:
            raise ValueError("cycles must be positive")
        await ClockCycles(self.clock, cycles)
        return self.sample_outputs()

    async def offer_channel(
        self,
        *,
        valid_input: str,
        ready_output: str,
        payload: Mapping[str, int],
        timeout_cycles: int = 40,
        sample_fields: tuple[str, ...] = (),
        release_after_stalls: int | None = None,
        release_values: Mapping[str, int] | None = None,
    ) -> ChannelOffer:
        """Offer one payload until valid/ready acceptance or a bounded timeout.

        Inputs change only at falling edges.  ``ready_output`` is sampled before
        each rising edge, so acceptance is the real pre-edge handshake rather
        than a post-edge level change.
        """
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        if release_after_stalls is not None and release_after_stalls < 1:
            raise ValueError("release_after_stalls must be positive")
        await FallingEdge(self.clock)
        self.drive_inputs({**payload, valid_input: 1})
        ready_trace: list[int] = []
        observed: list[dict[str, int]] = []
        payload_trace: list[dict[str, int]] = []
        stalled_cycles = 0
        trace_fields = (valid_input, *payload)
        for cycle in range(1, timeout_cycles + 1):
            before_edge = self.sample_outputs()
            input_snapshot = self.inputs.sample()
            ready = before_edge[ready_output].as_int()
            ready_trace.append(ready)
            payload_trace.append(
                {
                    name: input_snapshot[name].as_int()
                    for name in trace_fields
                }
            )
            if sample_fields:
                observed.append(
                    {name: before_edge[name].as_int() for name in sample_fields}
                )
            await RisingEdge(self.clock)
            if ready:
                await FallingEdge(self.clock)
                self.drive_inputs({valid_input: 0})
                return ChannelOffer(
                    accepted=True,
                    cycles=cycle,
                    stalled_cycles=stalled_cycles,
                    ready_trace=tuple(ready_trace),
                    observed=tuple(observed),
                    payload_trace=tuple(payload_trace),
                )
            stalled_cycles += 1
            await FallingEdge(self.clock)
            if (
                release_after_stalls is not None
                and stalled_cycles == release_after_stalls
                and release_values
            ):
                self.drive_inputs(release_values)
        self.drive_inputs({valid_input: 0})
        return ChannelOffer(
            accepted=False,
            cycles=timeout_cycles,
            stalled_cycles=stalled_cycles,
            ready_trace=tuple(ready_trace),
            observed=tuple(observed),
            payload_trace=tuple(payload_trace),
        )

    async def offer_a(
        self,
        request: ARequest,
        *,
        timeout_cycles: int = 40,
        sample_fields: tuple[str, ...] = (),
        release_after_stalls: int | None = None,
        release_values: Mapping[str, int] | None = None,
    ) -> ChannelOffer:
        """Offer a validated A request without bypassing the real ready edge."""
        return await self.offer_channel(
            valid_input="a_valid",
            ready_output="a_ready",
            payload={f"a_{name}": value for name, value in request.to_drive().items()},
            timeout_cycles=timeout_cycles,
            sample_fields=sample_fields,
            release_after_stalls=release_after_stalls,
            release_values=release_values,
        )

    async def offer_c(
        self,
        payload: Mapping[str, int],
        *,
        timeout_cycles: int = 40,
        sample_fields: tuple[str, ...] = (),
        release_after_stalls: int | None = None,
        release_values: Mapping[str, int] | None = None,
    ) -> ChannelOffer:
        """Offer one complete C-channel payload."""
        required = {
            "c_opcode",
            "c_param",
            "c_size",
            "c_source",
            "c_address",
            "c_data",
            "c_corrupt",
        }
        missing = sorted(required - set(payload))
        if missing:
            raise ValueError(f"C offer is missing fields: {missing!r}")
        return await self.offer_channel(
            valid_input="c_valid",
            ready_output="c_ready",
            payload=payload,
            timeout_cycles=timeout_cycles,
            sample_fields=sample_fields,
            release_after_stalls=release_after_stalls,
            release_values=release_values,
        )

    async def offer_prefetch(
        self,
        payload: Mapping[str, int],
        *,
        timeout_cycles: int = 40,
        sample_fields: tuple[str, ...] = (),
    ) -> ChannelOffer:
        """Offer one complete prefetch request payload."""
        required = {
            "prefetch_req_tag",
            "prefetch_req_set",
            "prefetch_req_vaddr",
            "prefetch_req_need_t",
            "prefetch_req_source",
            "prefetch_req_pf_source",
            "prefetch_req_cdp_depth",
        }
        missing = sorted(required - set(payload))
        if missing:
            raise ValueError(f"prefetch offer is missing fields: {missing!r}")
        return await self.offer_channel(
            valid_input="prefetch_req_valid",
            ready_output="prefetch_req_ready",
            payload=payload,
            timeout_cycles=timeout_cycles,
            sample_fields=sample_fields,
        )

    async def wait_for_output(
        self,
        valid_field: str,
        *,
        timeout_cycles: int = 40,
        fields: tuple[str, ...] = (),
    ) -> tuple[int, dict[str, int]]:
        """Wait for a selected output valid to be high after a rising edge."""
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        for cycle in range(1, timeout_cycles + 1):
            snapshot = await self.advance_rising()
            if snapshot[valid_field].as_int():
                values = {name: snapshot[name].as_int() for name in fields}
                return cycle, values
        raise TimeoutError(
            f"{valid_field} did not assert within {timeout_cycles} cycles"
        )

    async def wait_for_output_counting(
        self,
        valid_field: str,
        *,
        count_fields: tuple[str, ...],
        timeout_cycles: int = 40,
        fields: tuple[str, ...] = (),
        watch_fields: tuple[str, ...] = (),
    ) -> tuple[int, dict[str, int], dict[str, int], tuple[dict[str, int], ...]]:
        """Wait for valid while accumulating events and watched outputs."""
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        counts = {name: 0 for name in count_fields}
        watch: list[dict[str, int]] = []
        for cycle in range(1, timeout_cycles + 1):
            snapshot = await self.advance_rising()
            for name in count_fields:
                counts[name] += snapshot[name].as_int()
            if watch_fields:
                watch.append(
                    {name: snapshot[name].as_int() for name in watch_fields}
                )
            if snapshot[valid_field].as_int():
                values = {name: snapshot[name].as_int() for name in fields}
                return cycle, values, counts, tuple(watch)
        raise TimeoutError(
            f"{valid_field} did not assert within {timeout_cycles} cycles"
        )

    async def pulse_inputs(
        self,
        valid_input: str,
        payload: Mapping[str, int],
        *,
        cycles: int = 1,
    ):
        """Drive one valid pulse across one or more rising edges."""
        if cycles < 1:
            raise ValueError("cycles must be positive")
        await FallingEdge(self.clock)
        self.drive_inputs({**payload, valid_input: 1})
        snapshot = await self.advance_rising(cycles)
        await FallingEdge(self.clock)
        self.drive_inputs({valid_input: 0})
        return snapshot

    async def pulse_ready(self, ready_input: str, *, cycles: int = 1):
        """Assert a ready input across a bounded number of rising edges."""
        if cycles < 1:
            raise ValueError("cycles must be positive")
        await FallingEdge(self.clock)
        self.drive_inputs({ready_input: 1})
        snapshot = await self.advance_rising(cycles)
        await FallingEdge(self.clock)
        self.drive_inputs({ready_input: 0})
        return snapshot

    async def pulse_rx_response(
        self,
        *,
        txn_id: int,
        opcode: int,
        resp: int = 0,
        resp_err: int = 0,
        src_id: int = 0,
        db_id: int = 0,
        credit_type: int = 0,
        trace_tag: int = 0,
    ):
        """Deliver one matching RX response pulse."""
        return await self.pulse_inputs(
            "rx_rsp_valid",
            {
                "rx_rsp_src_id": src_id,
                "rx_rsp_txn_id": txn_id,
                "rx_rsp_opcode": opcode,
                "rx_rsp_resp_err": resp_err,
                "rx_rsp_resp": resp,
                "rx_rsp_db_id": db_id,
                "rx_rsp_credit_type": credit_type,
                "rx_rsp_trace_tag": trace_tag,
            },
        )

    async def pulse_rx_data(
        self,
        *,
        txn_id: int,
        data: int,
        data_id: int,
        opcode: int = 4,
        resp: int = 0,
        resp_err: int = 0,
        home_nid: int = 0,
        db_id: int = 0,
        trace_tag: int = 0,
        poison: int = 0,
    ):
        """Deliver one matching RX data beat with an independent parity check."""
        check = 0
        for index in range(32):
            byte = (data >> (8 * index)) & 0xFF
            check |= (1 ^ (byte.bit_count() & 1)) << index
        return await self.pulse_inputs(
            "rx_dat_valid",
            {
                "rx_dat_txn_id": txn_id,
                "rx_dat_home_nid": home_nid,
                "rx_dat_opcode": opcode,
                "rx_dat_resp_err": resp_err,
                "rx_dat_resp": resp,
                "rx_dat_db_id": db_id,
                "rx_dat_data_id": data_id,
                "rx_dat_trace_tag": trace_tag,
                "rx_dat_data": data,
                "rx_dat_data_check": check,
                "rx_dat_poison": poison,
            },
        )

    async def pulse_rx_compdata(
        self,
        *,
        txn_id: int,
        data: int,
        beats: int = 1,
        opcode: int | None = None,
        resp: int = 0,
        resp_err: int = 0,
        src_id: int = 0,
        home_nid: int = 0,
        db_id: int = 0,
        credit_type: int = 0,
        trace_tag: int = 0,
        poison: int = 0,
    ):
        """Deliver a one-beat or two-beat CompData response."""
        if beats not in (1, 2):
            raise ValueError("beats must be 1 or 2")
        opcode = (4 if beats == 1 else 0xB) if opcode is None else opcode
        check = 0
        for index in range(32):
            byte = (data >> (8 * index)) & 0xFF
            check |= (1 ^ (byte.bit_count() & 1)) << index
        if beats == 1:
            snapshot = await self.pulse_inputs(
                "rx_rsp_valid",
                {
                    "rx_rsp_src_id": src_id,
                    "rx_rsp_txn_id": txn_id,
                    "rx_rsp_opcode": opcode,
                    "rx_rsp_resp_err": resp_err,
                    "rx_rsp_resp": resp,
                    "rx_rsp_db_id": db_id,
                    "rx_rsp_credit_type": credit_type,
                    "rx_rsp_trace_tag": trace_tag,
                    "rx_dat_valid": 1,
                    "rx_dat_txn_id": txn_id,
                    "rx_dat_home_nid": home_nid,
                    "rx_dat_opcode": opcode,
                    "rx_dat_resp_err": resp_err,
                    "rx_dat_resp": resp,
                    "rx_dat_db_id": db_id,
                    "rx_dat_data_id": 0,
                    "rx_dat_trace_tag": trace_tag,
                    "rx_dat_data": data,
                    "rx_dat_data_check": check,
                    "rx_dat_poison": poison,
                },
            )
            return (snapshot,)
        first_snapshot = await self.pulse_rx_data(
            txn_id=txn_id,
            data=data,
            data_id=0,
            opcode=opcode,
            resp=resp,
            resp_err=resp_err,
            home_nid=home_nid,
            db_id=db_id,
            trace_tag=trace_tag,
            poison=poison,
        )
        last_snapshot = await self.pulse_rx_data(
            txn_id=txn_id,
            data=data,
            data_id=2,
            opcode=opcode,
            resp=resp,
            resp_err=resp_err,
            home_nid=home_nid,
            db_id=db_id,
            trace_tag=trace_tag,
            poison=poison,
        )
        rsp_snapshot = await self.pulse_rx_response(
            txn_id=txn_id,
            opcode=opcode,
            resp=resp,
            resp_err=resp_err,
            src_id=src_id,
            db_id=db_id,
            credit_type=credit_type,
            trace_tag=trace_tag,
        )
        return first_snapshot, last_snapshot, rsp_snapshot

    async def pulse_rx_snoop(
        self,
        *,
        opcode: int,
        address: int,
        txn_id: int,
        src_id: int = 0,
        qos: int = 0,
        fwd_nid: int = 0,
        fwd_txn_id: int = 0,
        ns: int = 0,
        do_not_go_to_sd: int = 0,
        ret_to_src: int = 0,
        trace_tag: int = 0,
        mpam_perf_group: int = 0,
        mpam_part_id: int = 0,
        mpam_ns: int = 0,
    ) -> None:
        """Deliver one RX snoop pulse and leave ready control to the caller."""
        await self.pulse_inputs(
            "rx_snp_valid",
            {
                "rx_snp_qos": qos,
                "rx_snp_src_id": src_id,
                "rx_snp_txn_id": txn_id,
                "rx_snp_fwd_nid": fwd_nid,
                "rx_snp_fwd_txn_id": fwd_txn_id,
                "rx_snp_opcode": opcode,
                "rx_snp_addr": address,
                "rx_snp_ns": ns,
                "rx_snp_do_not_go_to_sd": do_not_go_to_sd,
                "rx_snp_ret_to_src": ret_to_src,
                "rx_snp_trace_tag": trace_tag,
                "rx_snp_mpam_perf_group": mpam_perf_group,
                "rx_snp_mpam_part_id": mpam_part_id,
                "rx_snp_mpam_ns": mpam_ns,
            },
        )

    async def offer_rx_snoop(
        self,
        *,
        opcode: int,
        address: int,
        txn_id: int,
        timeout_cycles: int = 40,
        src_id: int = 0,
        qos: int = 0,
        fwd_nid: int = 0,
        fwd_txn_id: int = 0,
        ns: int = 0,
        do_not_go_to_sd: int = 0,
        ret_to_src: int = 0,
        trace_tag: int = 0,
        mpam_perf_group: int = 0,
        mpam_part_id: int = 0,
        mpam_ns: int = 0,
        sample_fields: tuple[str, ...] = (),
    ) -> ChannelOffer:
        """Offer one RX snoop and wait for its real ready handshake."""
        return await self.offer_channel(
            valid_input="rx_snp_valid",
            ready_output="rx_snp_ready",
            payload={
                "rx_snp_qos": qos,
                "rx_snp_src_id": src_id,
                "rx_snp_txn_id": txn_id,
                "rx_snp_fwd_nid": fwd_nid,
                "rx_snp_fwd_txn_id": fwd_txn_id,
                "rx_snp_opcode": opcode,
                "rx_snp_addr": address,
                "rx_snp_ns": ns,
                "rx_snp_do_not_go_to_sd": do_not_go_to_sd,
                "rx_snp_ret_to_src": ret_to_src,
                "rx_snp_trace_tag": trace_tag,
                "rx_snp_mpam_perf_group": mpam_perf_group,
                "rx_snp_mpam_part_id": mpam_part_id,
                "rx_snp_mpam_ns": mpam_ns,
            },
            timeout_cycles=timeout_cycles,
            sample_fields=sample_fields,
        )

    def check_widths(
        self,
        expected_inputs: Mapping[str, int],
        expected_outputs: Mapping[str, int],
    ) -> None:
        """Compare specification widths independently from the active binding."""
        if self.check is None:
            raise RuntimeError("width checking requires the ut_check fixture")
        actual_inputs = {name: self.input_widths[name] for name in expected_inputs}
        actual_outputs = {name: self.output_widths[name] for name in expected_outputs}
        self.check(
            "M-PORT-WIDTH",
            expected=(dict(expected_inputs), dict(expected_outputs)),
            actual=(actual_inputs, actual_outputs),
        )
