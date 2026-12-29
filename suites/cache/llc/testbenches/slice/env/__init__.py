"""Transaction environment for dut:slice (top Slice_4).

The environment binds the real Picker ports through Toffee Bundle views,
checks direction/ownership with ReadyValid/AsyncDriver, captures immutable
snapshots in the single consumer path, and keeps independent expected values
separate from observed DUT snapshots.

Public transaction API (see docs/spec/verification/slice.md section 2.3):
  * ``submit_request(request)`` validates the request at the transaction
    boundary and starts driving it without waiting for acceptance;
  * ``wait_accept(handle)`` waits until the DUT accepts the submitted request;
  * ``wait_response(channel)`` / ``receive_*`` return a ``ChannelSample`` that
    records the values and the widths actually sampled this time;
  * ``settle_request(req_id)`` records that the caller checked the response
    obligation, and ``finish()`` rejects pending or unsettled obligations.

Input validation covers only what is established by the staged RTL: exact
field set (missing/unknown), integer type, field width, classified opcode set,
channel roles and state preconditions.  CHI alignment/size/mutual-exclusion
semantics remain open (O-1) and are not invented here.  Basis: derive -- no
independent CHI/OpenLLC/Slice contract was provided, so inferred field
semantics remain documented as inferred/open in the specifications.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Iterable, Iterator
from collections.abc import Mapping as MappingABC
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from .backend import IndexedClockBackend as XCommClockBackend
from toffee import (Agent,
    AsyncDriver,
    Bundle,
    ClockCycles,
    CombStable,
    Execution,
    FallingEdge,
    ReadyValid,
    RisingEdge,
    Scoreboard,
    drive_ready_valid,
)


__all__ = [
    "Acceptance",
    "ChannelDef",
    "ChannelSample",
    "LEGAL_OPCODES",
    "OPCODE_FAMILY",
    "ORACLE_CONFIG",
    "ORACLE_OPEN_BOUNDARIES",
    "ORACLE_RULES",
    "OracleRule",
    "REQUEST_FIELDS",
    "REQUEST_WIDTHS",
    "RequestHandle",
    "RESPONSE_CHANNEL_ALIASES",
    "SPEC_WIDTHS",
    "SliceEnv",
    "SliceOracle",
    "SliceOracleConfig",
    "SliceRequest",
    "decode_bundle",
    "make_request",
    "validate_channel_mapping",
    "validate_request_mapping",
]

# ---------------------------------------------------------------------------
# Port contract: generated Slice_4 ports, separated into channels.
# ---------------------------------------------------------------------------

REQUEST_FIELDS = (
    "tgtID",
    "srcID",
    "txnID",
    "opcode",
    "size",
    "addr",
    "allowRetry",
    "order",
    "pCrdType",
    "memAttr_allocate",
    "memAttr_cacheable",
    "memAttr_device",
    "memAttr_ewa",
    "snpAttr",
    "expCompAck",
)

REQUEST_WIDTHS = {
    "tgtID": 11,
    "srcID": 11,
    "txnID": 12,
    "opcode": 7,
    "size": 3,
    "addr": 48,
    "allowRetry": 1,
    "order": 2,
    "pCrdType": 4,
    "memAttr_allocate": 1,
    "memAttr_cacheable": 1,
    "memAttr_device": 1,
    "memAttr_ewa": 1,
    "snpAttr": 1,
    "expCompAck": 1,
}

UP_RSP_IN_FIELDS = ("srcID", "txnID", "opcode", "dbID")
UP_DAT_IN_FIELDS = ("srcID", "txnID", "opcode", "resp", "dataID", "data")
UP_RSP_OUT_FIELDS = (
    "tgtID",
    "srcID",
    "txnID",
    "opcode",
    "resp",
    "fwdState",
    "dbID",
    "pCrdType",
)
UP_DAT_OUT_FIELDS = (
    "tgtID",
    "srcID",
    "txnID",
    "homeNID",
    "opcode",
    "resp",
    "dataSource",
    "dbID",
    "dataID",
    "be",
    "data",
    "dataCheck",
)
UP_SNP_OUT_FIELDS = (
    "txnID",
    "fwdNID",
    "fwdTxnID",
    "opcode",
    "addr",
    "doNotGoToSD",
    "retToSrc",
)
DOWN_REQ_OUT_FIELDS = REQUEST_FIELDS
DOWN_DAT_OUT_FIELDS = UP_DAT_OUT_FIELDS
DOWN_RSP_IN_FIELDS = UP_RSP_IN_FIELDS
DOWN_DAT_IN_FIELDS = UP_DAT_IN_FIELDS

LEGAL_OPCODES = frozenset(
    {0x7, 0x26, 0xC, 0x1B, 0xA, 0x9, 0x8, 0x17, 0x42, 0x22, 0xD}
)

# Candidate action families inferred from MainPipe_5.sv.  Exact opcode/response
# semantics remain open in the specifications and are not promoted here.
OPCODE_FAMILY = {
    0x7: "read",
    0x26: "read",
    0x8: "clean",
    0x9: "clean",
    0xA: "clean",
    0xC: "write",
    0x17: "write",
    0x1B: "write",
    0x42: "write",
    0x22: "stash_release",
    0xD: "stash_release",
}

_BEHAVIOR_FAMILY = {
    "FG-REQ-INGRESS": "fg_req_ingress",
    "FG-CACHE-LOOKUP": "fg_cache_lookup",
    "FG-REFILL": "fg_refill",
    "FG-MEM-DOWN": "fg_mem_down",
    "FG-RSP-UP": "fg_rsp_up",
    "FG-SIDEBAND": "fg_sideband",
    "FG-RESET": "fg_reset",
    "fg_req_ingress": "fg_req_ingress",
    "fg_cache_lookup": "fg_cache_lookup",
    "fg_refill": "fg_refill",
    "fg_mem_down": "fg_mem_down",
    "fg_rsp_up": "fg_rsp_up",
    "fg_sideband": "fg_sideband",
    "fg_reset": "fg_reset",
}

_BEHAVIOR_DOMAIN = {
    "R1": "r1_normal_identity",
    "R2": "r2_backpressure_settle",
    "R3": "r3_boundary_wrap_capacity_replace",
    "R4": "r4_history_concurrency",
    "r1_normal_identity": "r1_normal_identity",
    "r2_backpressure_settle": "r2_backpressure_settle",
    "r3_boundary_wrap_capacity_replace": "r3_boundary_wrap_capacity_replace",
    "r4_history_concurrency": "r4_history_concurrency",
}


@dataclass(frozen=True)
class ChannelDef:
    """One physical channel: payload fields and handshake ownership."""

    name: str
    prefix: str
    valid: str
    ready: str | None
    role: str | None
    fields: Mapping[str, int]


CHANNEL_DEFS: dict[str, ChannelDef] = {
    "in_tx_req": ChannelDef(
        name="in_tx_req",
        prefix="io_in_tx_req_bits",
        valid="io_in_tx_req_valid",
        ready="io_in_tx_req_ready",
        role="producer",
        fields=REQUEST_WIDTHS,
    ),
    "in_tx_rsp": ChannelDef(
        name="in_tx_rsp",
        prefix="io_in_tx_rsp_bits",
        valid="io_in_tx_rsp_valid",
        ready=None,
        role=None,
        fields={
            "srcID": 11,
            "txnID": 12,
            "opcode": 5,
            "dbID": 12,
        },
    ),
    "in_tx_dat": ChannelDef(
        name="in_tx_dat",
        prefix="io_in_tx_dat_bits",
        valid="io_in_tx_dat_valid",
        ready=None,
        role=None,
        fields={
            "srcID": 11,
            "txnID": 12,
            "opcode": 4,
            "resp": 3,
            "dataID": 2,
            "data": 256,
        },
    ),
    "in_rx_rsp": ChannelDef(
        name="in_rx_rsp",
        prefix="io_in_rx_rsp_bits",
        valid="io_in_rx_rsp_valid",
        ready="io_in_rx_rsp_ready",
        role="consumer",
        fields={
            "tgtID": 11,
            "srcID": 11,
            "txnID": 12,
            "opcode": 5,
            "resp": 3,
            "fwdState": 3,
            "dbID": 12,
            "pCrdType": 4,
        },
    ),
    "in_rx_dat": ChannelDef(
        name="in_rx_dat",
        prefix="io_in_rx_dat_bits",
        valid="io_in_rx_dat_valid",
        ready="io_in_rx_dat_ready",
        role="consumer",
        fields={
            "tgtID": 11,
            "srcID": 11,
            "txnID": 12,
            "homeNID": 11,
            "opcode": 4,
            "resp": 3,
            "dataSource": 4,
            "dbID": 12,
            "dataID": 2,
            "be": 32,
            "data": 256,
            "dataCheck": 32,
        },
    ),
    "in_rx_snp": ChannelDef(
        name="in_rx_snp",
        prefix="io_in_rx_snp_bits",
        valid="io_in_rx_snp_valid",
        ready="io_in_rx_snp_ready",
        role="consumer",
        fields={
            "txnID": 12,
            "fwdNID": 11,
            "fwdTxnID": 12,
            "opcode": 5,
            "addr": 45,
            "doNotGoToSD": 1,
            "retToSrc": 1,
        },
    ),
    "out_tx_req": ChannelDef(
        name="out_tx_req",
        prefix="io_out_tx_req_bits",
        valid="io_out_tx_req_valid",
        ready="io_out_tx_req_ready",
        role="consumer",
        fields=REQUEST_WIDTHS,
    ),
    "out_tx_dat": ChannelDef(
        name="out_tx_dat",
        prefix="io_out_tx_dat_bits",
        valid="io_out_tx_dat_valid",
        ready="io_out_tx_dat_ready",
        role="consumer",
        fields={
            "tgtID": 11,
            "srcID": 11,
            "txnID": 12,
            "homeNID": 11,
            "opcode": 4,
            "resp": 3,
            "dataSource": 4,
            "dbID": 12,
            "dataID": 2,
            "be": 32,
            "data": 256,
            "dataCheck": 32,
        },
    ),
    "out_rx_rsp": ChannelDef(
        name="out_rx_rsp",
        prefix="io_out_rx_rsp_bits",
        valid="io_out_rx_rsp_valid",
        ready=None,
        role=None,
        fields={
            "srcID": 11,
            "txnID": 12,
            "opcode": 5,
            "dbID": 12,
        },
    ),
    "out_rx_dat": ChannelDef(
        name="out_rx_dat",
        prefix="io_out_rx_dat_bits",
        valid="io_out_rx_dat_valid",
        ready=None,
        role=None,
        fields={
            "srcID": 11,
            "txnID": 12,
            "opcode": 4,
            "resp": 3,
            "dataID": 2,
            "data": 256,
        },
    ),
}

# Specification widths from inputs/rtl/Slice_4.sv.  These are deliberately kept
# separate from the widths read back from the current Picker package.
SPEC_WIDTHS: dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_in_tx_req_ready": 1,
    "io_in_tx_req_valid": 1,
    "io_in_tx_req_bits_tgtID": 11,
    "io_in_tx_req_bits_srcID": 11,
    "io_in_tx_req_bits_txnID": 12,
    "io_in_tx_req_bits_opcode": 7,
    "io_in_tx_req_bits_size": 3,
    "io_in_tx_req_bits_addr": 48,
    "io_in_tx_req_bits_allowRetry": 1,
    "io_in_tx_req_bits_order": 2,
    "io_in_tx_req_bits_pCrdType": 4,
    "io_in_tx_req_bits_memAttr_allocate": 1,
    "io_in_tx_req_bits_memAttr_cacheable": 1,
    "io_in_tx_req_bits_memAttr_device": 1,
    "io_in_tx_req_bits_memAttr_ewa": 1,
    "io_in_tx_req_bits_snpAttr": 1,
    "io_in_tx_req_bits_expCompAck": 1,
    "io_in_tx_rsp_valid": 1,
    "io_in_tx_rsp_bits_srcID": 11,
    "io_in_tx_rsp_bits_txnID": 12,
    "io_in_tx_rsp_bits_opcode": 5,
    "io_in_tx_rsp_bits_dbID": 12,
    "io_in_tx_dat_valid": 1,
    "io_in_tx_dat_bits_srcID": 11,
    "io_in_tx_dat_bits_txnID": 12,
    "io_in_tx_dat_bits_opcode": 4,
    "io_in_tx_dat_bits_resp": 3,
    "io_in_tx_dat_bits_dataID": 2,
    "io_in_tx_dat_bits_data": 256,
    "io_in_rx_rsp_ready": 1,
    "io_in_rx_rsp_valid": 1,
    "io_in_rx_rsp_bits_tgtID": 11,
    "io_in_rx_rsp_bits_srcID": 11,
    "io_in_rx_rsp_bits_txnID": 12,
    "io_in_rx_rsp_bits_opcode": 5,
    "io_in_rx_rsp_bits_resp": 3,
    "io_in_rx_rsp_bits_fwdState": 3,
    "io_in_rx_rsp_bits_dbID": 12,
    "io_in_rx_rsp_bits_pCrdType": 4,
    "io_in_rx_dat_ready": 1,
    "io_in_rx_dat_valid": 1,
    "io_in_rx_dat_bits_tgtID": 11,
    "io_in_rx_dat_bits_srcID": 11,
    "io_in_rx_dat_bits_txnID": 12,
    "io_in_rx_dat_bits_homeNID": 11,
    "io_in_rx_dat_bits_opcode": 4,
    "io_in_rx_dat_bits_resp": 3,
    "io_in_rx_dat_bits_dataSource": 4,
    "io_in_rx_dat_bits_dbID": 12,
    "io_in_rx_dat_bits_dataID": 2,
    "io_in_rx_dat_bits_be": 32,
    "io_in_rx_dat_bits_data": 256,
    "io_in_rx_dat_bits_dataCheck": 32,
    "io_in_rx_snp_ready": 1,
    "io_in_rx_snp_valid": 1,
    "io_in_rx_snp_bits_txnID": 12,
    "io_in_rx_snp_bits_fwdNID": 11,
    "io_in_rx_snp_bits_fwdTxnID": 12,
    "io_in_rx_snp_bits_opcode": 5,
    "io_in_rx_snp_bits_addr": 45,
    "io_in_rx_snp_bits_doNotGoToSD": 1,
    "io_in_rx_snp_bits_retToSrc": 1,
    "io_out_tx_req_ready": 1,
    "io_out_tx_req_valid": 1,
    "io_out_tx_req_bits_tgtID": 11,
    "io_out_tx_req_bits_srcID": 11,
    "io_out_tx_req_bits_txnID": 12,
    "io_out_tx_req_bits_opcode": 7,
    "io_out_tx_req_bits_size": 3,
    "io_out_tx_req_bits_addr": 48,
    "io_out_tx_req_bits_allowRetry": 1,
    "io_out_tx_req_bits_order": 2,
    "io_out_tx_req_bits_pCrdType": 4,
    "io_out_tx_req_bits_memAttr_allocate": 1,
    "io_out_tx_req_bits_memAttr_cacheable": 1,
    "io_out_tx_req_bits_memAttr_device": 1,
    "io_out_tx_req_bits_memAttr_ewa": 1,
    "io_out_tx_req_bits_snpAttr": 1,
    "io_out_tx_req_bits_expCompAck": 1,
    "io_out_tx_dat_ready": 1,
    "io_out_tx_dat_valid": 1,
    "io_out_tx_dat_bits_tgtID": 11,
    "io_out_tx_dat_bits_srcID": 11,
    "io_out_tx_dat_bits_txnID": 12,
    "io_out_tx_dat_bits_homeNID": 11,
    "io_out_tx_dat_bits_opcode": 4,
    "io_out_tx_dat_bits_resp": 3,
    "io_out_tx_dat_bits_dataSource": 4,
    "io_out_tx_dat_bits_dbID": 12,
    "io_out_tx_dat_bits_dataID": 2,
    "io_out_tx_dat_bits_be": 32,
    "io_out_tx_dat_bits_data": 256,
    "io_out_tx_dat_bits_dataCheck": 32,
    "io_out_rx_rsp_valid": 1,
    "io_out_rx_rsp_bits_srcID": 11,
    "io_out_rx_rsp_bits_txnID": 12,
    "io_out_rx_rsp_bits_opcode": 5,
    "io_out_rx_rsp_bits_dbID": 12,
    "io_out_rx_dat_valid": 1,
    "io_out_rx_dat_bits_srcID": 11,
    "io_out_rx_dat_bits_txnID": 12,
    "io_out_rx_dat_bits_opcode": 4,
    "io_out_rx_dat_bits_resp": 3,
    "io_out_rx_dat_bits_dataID": 2,
    "io_out_rx_dat_bits_data": 256,
    "io_snpMask_0": 1,
    "io_l3Miss": 1,
}

OUTPUT_VALID_PORTS = {
    "in_rx_rsp_valid": "io_in_rx_rsp_valid",
    "in_rx_dat_valid": "io_in_rx_dat_valid",
    "in_rx_snp_valid": "io_in_rx_snp_valid",
    "out_tx_req_valid": "io_out_tx_req_valid",
    "out_tx_dat_valid": "io_out_tx_dat_valid",
}

#: Output channels whose transfers are sampled with their actual widths.
SAMPLE_SCHEMAS: dict[str, dict[str, int]] = {
    name: dict(definition.fields)
    for name, definition in CHANNEL_DEFS.items()
    if name in ("in_rx_rsp", "in_rx_dat", "in_rx_snp", "out_tx_req", "out_tx_dat")
}
SAMPLE_SCHEMAS["sideband"] = {"l3Miss": 1, "snpMask_0": 1}
OUTPUT_CHANNELS = tuple(SAMPLE_SCHEMAS)

#: Friendly response names accepted by ``wait_response()``.
RESPONSE_CHANNEL_ALIASES: dict[str, str] = {
    "rsp": "in_rx_rsp",
    "dat": "in_rx_dat",
    "snp": "in_rx_snp",
    "down_req": "out_tx_req",
    "down_dat": "out_tx_dat",
    "in_rx_rsp": "in_rx_rsp",
    "in_rx_dat": "in_rx_dat",
    "in_rx_snp": "in_rx_snp",
    "out_tx_req": "out_tx_req",
    "out_tx_dat": "out_tx_dat",
}


class ChannelSample(MappingABC):
    """One channel snapshot plus the widths actually sampled this time.

    ``values`` holds the observed bits, ``widths`` the actual readable width
    of each field at sampling time and ``spec_widths`` the specification
    width.  Expected values are never truncated to the observed width: fields
    whose sampled width is narrower than spec are listed by
    ``unverified_fields()`` instead of being counted as verified.  The class
    is a ``Mapping`` of field to value so snapshot-based callers keep working.
    """

    __slots__ = ("channel", "values", "widths", "spec_widths", "source_env")

    def __init__(
        self,
        channel: str,
        values: Mapping[str, int],
        widths: Mapping[str, int],
        spec_widths: Mapping[str, int],
        *,
        source_env: Any | None = None,
    ) -> None:
        if channel not in SAMPLE_SCHEMAS:
            raise ValueError(f"unknown sample channel {channel!r}")
        expected_schema = SAMPLE_SCHEMAS[channel]
        expected_values = dict(spec_widths)
        if set(values) != set(expected_schema) or expected_values != expected_schema:
            raise ValueError(
                f"sample schema for channel {channel!r} does not match expected fields"
            )
        if not set(widths) <= set(expected_schema):
            raise ValueError(
                f"sample widths for channel {channel!r} contain unknown fields"
            )
        object.__setattr__(self, "channel", channel)
        object.__setattr__(self, "values", dict(values))
        object.__setattr__(self, "widths", dict(widths))
        object.__setattr__(self, "spec_widths", expected_values)
        object.__setattr__(self, "source_env", source_env)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("ChannelSample is immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("ChannelSample is immutable")

    def __repr__(self) -> str:
        return (
            "ChannelSample("
            f"channel={self.channel!r}, values={self.values!r}, "
            f"widths={self.widths!r}, spec_widths={self.spec_widths!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ChannelSample):
            return NotImplemented
        return (
            self.channel == other.channel
            and self.values == other.values
            and self.widths == other.widths
            and self.spec_widths == other.spec_widths
        )

    def __getitem__(self, key: str) -> int:
        return self.values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self.values)

    def __len__(self) -> int:
        return len(self.values)

    def width_gaps(self) -> dict[str, tuple[int, int]]:
        """Return {field: (spec_width, sampled_width)} for every width gap."""
        return {
            name: (int(self.spec_widths[name]), int(self.widths.get(name, 0)))
            for name in self.values
            if int(self.widths.get(name, 0)) != int(self.spec_widths[name])
        }

    def unverified_fields(self) -> dict[str, tuple[int, int]]:
        """Return {field: (sampled_width, spec_width)} below spec width."""
        return {
            name: (int(self.widths.get(name, 0)), int(self.spec_widths[name]))
            for name in self.values
            if int(self.widths.get(name, 0)) < int(self.spec_widths[name])
        }


# ---------------------------------------------------------------------------
# Request transaction and independent oracle
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SliceRequest:
    """Complete upstream request payload; every field is explicit."""

    tgtID: int
    srcID: int
    txnID: int
    opcode: int
    size: int
    addr: int
    allowRetry: int
    order: int
    pCrdType: int
    memAttr_allocate: int
    memAttr_cacheable: int
    memAttr_device: int
    memAttr_ewa: int
    snpAttr: int
    expCompAck: int

    def as_dict(self) -> dict[str, int]:
        return {field: int(getattr(self, field)) for field in REQUEST_FIELDS}

    def __post_init__(self) -> None:
        validate_request_mapping(self.as_dict())


def make_request(**overrides: Any) -> SliceRequest:
    """Build a complete legal-domain request with explicit defaults."""

    values: dict[str, Any] = {
        "tgtID": 0x21,
        "srcID": 0x01,
        "txnID": 0x101,
        "opcode": 0x7,
        "size": 6,
        "addr": 0x0000_1234_5600,
        "allowRetry": 0,
        "order": 0,
        "pCrdType": 0,
        "memAttr_allocate": 0,
        "memAttr_cacheable": 0,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
        "expCompAck": 0,
    }
    values.update(overrides)
    return SliceRequest(**validate_request_mapping(values))


def validate_request_mapping(values: Mapping[str, Any]) -> dict[str, int]:
    """Reject missing, extra, out-of-width, or unclassified request fields.

    Only the domain determinable from the staged RTL is checked: exact field
    set, integer type, field width and membership in the classified opcode
    set.  CHI alignment/size/mutual-exclusion semantics remain open (O-1) and
    are deliberately not invented here.
    """

    if not isinstance(values, MappingABC):
        raise TypeError(
            f"request payload must be a mapping, got {type(values).__name__}"
        )
    keys = set(values)
    expected = set(REQUEST_FIELDS)
    if keys != expected:
        missing = sorted(expected - keys)
        extra = sorted(keys - expected)
        raise ValueError(f"request fields mismatch: missing={missing}, extra={extra}")
    result: dict[str, int] = {}
    for field in REQUEST_FIELDS:
        raw = values[field]
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise TypeError(f"request field {field} must be an int, got {type(raw).__name__}")
        width = REQUEST_WIDTHS[field]
        if not 0 <= raw < (1 << width):
            raise ValueError(f"request field {field}={raw} does not fit {width} bits")
        result[field] = raw
    if result["opcode"] not in LEGAL_OPCODES:
        raise ValueError(
            f"opcode 0x{result['opcode']:X} is unclassified; legal domain remains open"
        )
    return result


def validate_channel_mapping(channel: str, values: Mapping[str, Any]) -> dict[str, int]:
    """Reject missing, extra, wrong-type or out-of-width channel fields."""

    if channel not in CHANNEL_DEFS:
        raise KeyError(f"unknown channel {channel!r}")
    definition = CHANNEL_DEFS[channel]
    if not isinstance(values, MappingABC):
        raise TypeError(
            f"{channel} payload must be a mapping, got {type(values).__name__}"
        )
    fields = tuple(definition.fields)
    keys = set(values)
    expected = set(fields)
    if keys != expected:
        missing = sorted(expected - keys)
        extra = sorted(keys - expected)
        raise ValueError(f"{channel} fields mismatch: missing={missing}, extra={extra}")
    result: dict[str, int] = {}
    for name in fields:
        raw = values[name]
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise TypeError(
                f"{channel} field {name} must be an int, got {type(raw).__name__}"
            )
        width = definition.fields[name]
        if not 0 <= raw < (1 << width):
            raise ValueError(f"{channel} field {name}={raw} does not fit {width} bits")
        result[name] = raw
    return result


def _validate_timeout(timeout_seconds: float | None) -> float | None:
    if timeout_seconds is None:
        return None
    if isinstance(timeout_seconds, bool) or not isinstance(
        timeout_seconds, (int, float)
    ):
        raise TypeError(
            "timeout_seconds must be a positive number or None, "
            f"got {type(timeout_seconds).__name__}"
        )
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError(
            f"timeout_seconds must be a finite number > 0, got {timeout_seconds!r}"
        )
    return float(timeout_seconds)


def _validate_cycle_count(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0:
        raise ValueError(f"{name} must be >= 0, got {value}")
    return value


@dataclass(frozen=True)
class SliceOracleConfig:
    """Fixed configuration inferred from the generated Slice_4 RTL."""

    self_ways: int = 16
    self_sets: int = 8192
    self_tag_bits: int = 27
    client_ways: int = 10
    client_sets: int = 2048
    client_tag_bits: int = 29
    line_bits: int = 512
    beat_bits: int = 256
    line_bytes: int = 64
    beat_bytes: int = 32
    request_pool_bits: int = 9
    request_id_bits: int = 12
    response_slots: int = 16


@dataclass(frozen=True)
class OracleRule:
    """Applicability and source boundary for one callable oracle rule."""

    rule_id: str
    configuration: str
    input_identity: str
    units: str
    state_semantics: str
    basis: str
    not_proven: str


ORACLE_CONFIG = SliceOracleConfig()

ORACLE_OPEN_BOUNDARIES = (
    "O-1: no independent CHI E.b/OpenLLC contract for opcode, response, "
    "alignment, or attribute semantics",
    "O-2: directory/coherence transition semantics are not independently specified",
    "O-6: sideband consumer sampling phase is not independently specified",
    "OBS-08: legality of forcing snoop address bits [5:3] to zero is not proven",
    "OBS-10: dataCheck algorithm is inferred from generated RTL, not an external contract",
)

ORACLE_RULES = MappingProxyType(
    {
        "OR-2-ADDR-PROJECTION": OracleRule(
            rule_id="OR-2-ADDR-PROJECTION",
            configuration="fixed generated Slice_4 (16/8192 self, 10/2048 client)",
            input_identity="48-bit request address; not a transaction ID",
            units="bits: tag[26:0], set[12:0], bank[1:0], off[5:0]; client tag 29b/set 11b",
            state_semantics="stateless address projection; downstream aligned address and 45-bit snoop address",
            basis="inferred",
            not_proven="O-1 alignment/aliasing semantics and OBS-08 forced snoop low bits",
        ),
        "OR-3-REQ-ID": OracleRule(
            rule_id="OR-3-REQ-ID",
            configuration="fixed generated Slice_4 with 9-bit id_pool and 2-bit bank",
            input_identity="accepted-request ordinal-derived pool index plus address bits [7:6]",
            units="12-bit reqID = {1'b0, bank[1:0], pool[8:0]}",
            state_semantics="id_pool resets to 0 and increments modulo 512 after each accepted request",
            basis="inferred",
            not_proven="O-1 in-flight collision/Wrap policy and OBS-03 full internal observation",
        ),
        "OR-5-DATA-BEAT-CHECK": OracleRule(
            rule_id="OR-5-DATA-BEAT-CHECK",
            configuration="fixed generated Slice_4 and TXDAT_4 512-bit line split",
            input_identity="independent 256-bit beat payload and dataID 0 (first) or 2 (second)",
            units="256-bit beat, 32 bits of byte enable, dataCheck bit i for data byte i",
            state_semantics="stateless first/second beat projection with fixed be and per-byte XNOR parity",
            basis="inferred",
            not_proven="O-1 DATA CHECK/fwdState semantics and OBS-10 external checksum contract",
        ),
        "OR-6-DOWNSTREAM-REQUEST": OracleRule(
            rule_id="OR-6-DOWNSTREAM-REQUEST",
            configuration="fixed generated Slice_4 MainPipe_5/MemUnit urgent-read common paths",
            input_identity="validated upstream SliceRequest plus accepted reqID and path flags",
            units="48-bit 64B-aligned address, 7-bit opcode, 12-bit transaction identity",
            state_semantics=(
                "normal path uses reqID/opcode 0x4 or 0x1D; data_unready hit path "
                "uses original txnID, source as tgtID/srcID, opcode 0x4 and fixed rewrite fields"
            ),
            basis="inferred",
            not_proven="O-1/O-2 action-table and attribute rewrite semantics; valid path preconditions",
        ),
        "OR-10-SNPMASK": OracleRule(
            rule_id="OR-10-SNPMASK",
            configuration="fixed generated Slice_4 single-peer snpVec_0/snpMask_0",
            input_identity="current internal snoop task snpVec_0; distinct from handshake valid",
            units="one 1-bit mask",
            state_semantics="combinational passthrough with no valid gating",
            basis="inferred",
            not_proven="O-6/OBS-06 sampling phase and multi-peer semantics",
        ),
        "OR-11-L3MISS": OracleRule(
            rule_id="OR-11-L3MISS",
            configuration="fixed generated Slice_4 16-entry response table",
            input_identity="per-entry valid and is_miss state, not a single request label",
            units="one 1-bit OR reduction",
            state_semantics="1 iff at least one valid response entry has is_miss set; recompute after releases",
            basis="inferred",
            not_proven="O-6/OBS-07 consumer sampling semantics and per-entry visibility",
        ),
    }
)


class SliceOracle:
    """Pure, callable formulas and properties for the fixed Slice_4 configuration.

    The oracle never reads an actual DUT snapshot.  Its input is a valid upstream
    request, an independent beat value, or abstract model state supplied by the
    caller.  All implemented rules remain ``inferred`` because this derive-only
    task has no independent CHI/OpenLLC/Slice contract; see ``ORACLE_RULES`` and
    ``ORACLE_OPEN_BOUNDARIES`` before using a prediction for hardware sign-off.
    """

    def __init__(self) -> None:
        self._closed = False

    @property
    def closed(self) -> bool:
        """Whether this fixture-owned oracle has reached its cleanup point."""

        return self._closed

    def close(self) -> None:
        """Mark this per-case oracle instance closed after its consumers exit."""

        self._closed = True

    @staticmethod
    def _uint(name: str, value: int, width: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an int, got {type(value).__name__}")
        if not 0 <= value < (1 << width):
            raise ValueError(f"{name}={value} must fit in {width} unsigned bits")
        return value

    @staticmethod
    def data_check(data: int) -> int:
        """Return per-byte XNOR parity; bit i corresponds to data byte i."""

        SliceOracle._uint("data", data, 256)
        result = 0
        for byte_index in range(32):
            byte = (data >> (8 * byte_index)) & 0xFF
            bit = 1 - (byte.bit_count() & 1)
            result |= bit << byte_index
        return result

    @staticmethod
    def split_addr(addr: int) -> dict[str, int]:
        """Split a 48-bit request address into the self/client directory views."""

        SliceOracle._uint("addr", addr, 48)
        return {
            "tag": (addr >> 21) & ((1 << 27) - 1),
            "set": (addr >> 8) & ((1 << 13) - 1),
            "bank": (addr >> 6) & 0x3,
            "off": addr & 0x3F,
            "clients_tag": (addr >> 19) & ((1 << 29) - 1),
            "clients_set": (addr >> 8) & ((1 << 11) - 1),
        }

    @staticmethod
    def align_addr(addr: int) -> int:
        """Project an address onto a 64-byte line."""

        SliceOracle._uint("addr", addr, 48)
        return addr & ~0x3F

    @staticmethod
    def snoop_addr(addr: int) -> int:
        """Project an address to 45 bits with the low three snoop bits cleared."""

        SliceOracle._uint("addr", addr, 48)
        return (addr >> 6) << 3

    @staticmethod
    def alloc_req_id(addr: int, pool_index: int) -> int:
        """Return {1'b0, addr[7:6], id_pool[8:0]}."""

        SliceOracle._uint("addr", addr, 48)
        SliceOracle._uint("pool_index", pool_index, 9)
        bank = (addr >> 6) & 0x3
        return (bank << 9) | pool_index

    @staticmethod
    def next_pool_index(pool_index: int) -> int:
        """Advance the independent 9-bit accepted-request counter modulo 512."""

        SliceOracle._uint("pool_index", pool_index, 9)
        return (pool_index + 1) & 0x1FF

    @staticmethod
    def expected_data_beat(
        *, data_id: int, data: int, chi_opcode: int, fwd_state: int
    ) -> dict[str, int]:
        """Project one 256-bit output beat and its inferred protocol fields."""

        data_id = SliceOracle._uint("data_id", data_id, 2)
        if data_id not in (0, 2):
            raise ValueError(f"data_id must be 0 or 2, got {data_id}")
        SliceOracle._uint("chi_opcode", chi_opcode, 7)
        SliceOracle._uint("fwd_state", fwd_state, 3)
        return {
            "dataID": data_id,
            "be": 0xFFFFFFFF,
            "data": data,
            "dataCheck": SliceOracle.data_check(data),
            "opcode": chi_opcode & 0xF,
            "dataSource": fwd_state,
        }

    @staticmethod
    def opcode_family(opcode: int) -> str:
        SliceOracle._uint("opcode", opcode, 7)
        try:
            return OPCODE_FAMILY[opcode]
        except KeyError as exc:
            raise ValueError(f"unclassified opcode 0x{opcode:X}") from exc

    @staticmethod
    def downstream_opcode(opcode: int, *, refill: bool = False) -> int:
        """Candidate downstream opcode projection (7'h1D vs 7'h4)."""

        SliceOracle._uint("opcode", opcode, 7)
        if opcode not in LEGAL_OPCODES:
            raise ValueError(f"unclassified opcode 0x{opcode:X}")
        if refill or opcode in (0x8, 0x9, 0x17):
            return 0x1D
        return 0x4

    @staticmethod
    def expected_downstream_request(
        request: SliceRequest,
        *,
        req_id: int,
        refill: bool = False,
        data_unready: bool = False,
    ) -> dict[str, int]:
        """Project the two documented common downstream request paths.

        ``data_unready=True`` models an urgent read for a self-hit readUnique
        or readNotSharedDirty task.  That path rewrites the outgoing request
        instead of forwarding the input request fields unchanged.
        """

        SliceOracle._uint("req_id", req_id, 12)
        if not isinstance(request, SliceRequest):
            raise TypeError("request must be a SliceRequest")
        if refill and data_unready:
            raise ValueError("refill and data_unready paths are mutually exclusive")
        if data_unready:
            if request.opcode not in (0x7, 0x26):
                raise ValueError(
                    "data_unready applies only to readUnique/readNotSharedDirty"
                )
            return {
                "tgtID": request.srcID,
                "srcID": request.srcID,
                "txnID": request.txnID,
                "opcode": 0x4,
                "size": 6,
                "addr": SliceOracle.align_addr(request.addr),
                "allowRetry": 1,
                "order": 0,
                "pCrdType": request.pCrdType,
                "memAttr_allocate": 0,
                "memAttr_cacheable": 0,
                "memAttr_device": 0,
                "memAttr_ewa": 0,
                "snpAttr": 0,
                "expCompAck": 0,
            }

        return {
            "tgtID": request.tgtID,
            "srcID": request.srcID,
            "txnID": req_id,
            "opcode": SliceOracle.downstream_opcode(
                request.opcode, refill=refill
            ),
            "size": 6,
            "addr": SliceOracle.align_addr(request.addr),
            "allowRetry": 1,
            "order": 0,
            "pCrdType": request.pCrdType,
            "memAttr_allocate": 0,
            "memAttr_cacheable": 0,
            "memAttr_device": 0,
            "memAttr_ewa": 0,
            "snpAttr": 0,
            "expCompAck": 0,
        }

    @staticmethod
    def l3_miss(resp_entries: Iterable[tuple[int, int]]) -> int:
        """Return the OR of ``(valid, is_miss)`` response-table state pairs."""

        active_miss = False
        for index, entry in enumerate(resp_entries):
            if not isinstance(entry, tuple) or len(entry) != 2:
                raise TypeError(
                    f"resp_entries[{index}] must be a (valid, is_miss) tuple"
                )
            valid = SliceOracle._uint(f"resp_entries[{index}].valid", entry[0], 1)
            is_miss = SliceOracle._uint(
                f"resp_entries[{index}].is_miss", entry[1], 1
            )
            active_miss = active_miss or bool(valid and is_miss)
        return int(active_miss)

    @staticmethod
    def snp_mask(snp_vec_0: int) -> int:
        """Return the single-peer combinational mask without valid gating."""

        return SliceOracle._uint("snp_vec_0", snp_vec_0, 1)

    @staticmethod
    def mismatches(
        expected: Mapping[str, Any],
        actual: Mapping[str, Any],
        *,
        fields: Iterable[str] | None = None,
    ) -> dict[str, tuple[Any, Any]]:
        """Return ``field -> (expected, actual)`` for pure property checks."""

        if not isinstance(expected, MappingABC) or not isinstance(actual, MappingABC):
            raise TypeError("expected and actual must be mappings")
        selected = tuple(expected) if fields is None else tuple(fields)
        if len(selected) != len(set(selected)):
            raise ValueError("fields must not contain duplicates")
        missing_expected = [name for name in selected if name not in expected]
        missing_actual = [name for name in selected if name not in actual]
        if missing_expected or missing_actual:
            raise KeyError(
                "comparison fields missing: "
                f"expected={missing_expected}, actual={missing_actual}"
            )
        return {
            name: (expected[name], actual[name])
            for name in selected
            if expected[name] != actual[name]
        }


# ---------------------------------------------------------------------------
# Snapshot helpers
# ---------------------------------------------------------------------------


def decode_bundle(snapshot: Any, fields: tuple[str, ...] | Mapping[str, Any]) -> dict[str, int]:
    """Decode immutable BundleValue leaves without converting X/Z to zero."""

    result: dict[str, int] = {}
    for name in fields:
        value = snapshot[name]
        if hasattr(value, "as_int"):
            result[name] = int(value.as_int())
        else:
            result[name] = int(value)
    return result


def _split_sample(
    snapshot: Any,
    fields: tuple[str, ...],
    *,
    schema: str,
) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    """Return (values, sampled_widths, spec_widths) for one channel sample.

    A plain mapping is a controlled spec-width snapshot (self-tests), a
    ``ChannelSample`` carries its own sampled widths and a live BundleValue is
    read field by field so the width actually sampled this time is recorded.
    """

    spec_widths = SAMPLE_SCHEMAS[schema]
    if set(spec_widths) != set(fields):
        raise ValueError(
            f"schema {schema!r} does not match fields {sorted(fields)}"
        )
    if isinstance(snapshot, ChannelSample):
        if snapshot.channel != schema:
            raise ValueError(
                f"sample channel {snapshot.channel!r} does not match {schema!r}"
            )
        if set(snapshot.values) != set(fields):
            raise ValueError(
                f"sample fields mismatch: missing="
                f"{sorted(set(fields) - set(snapshot.values))}, "
                f"extra={sorted(set(snapshot.values) - set(fields))}"
            )
        values = {name: int(snapshot.values[name]) for name in fields}
        widths = {
            name: int(snapshot.widths.get(name, spec_widths[name])) for name in fields
        }
        return values, widths, dict(spec_widths)

    if isinstance(snapshot, MappingABC):
        keys = set(snapshot)
        expected = set(fields)
        if keys != expected:
            raise ValueError(
                f"snapshot fields mismatch: missing={sorted(expected - keys)}, "
                f"extra={sorted(keys - expected)}"
            )
        values: dict[str, int] = {}
        widths: dict[str, int] = {}
        for name in fields:
            entry = snapshot[name]
            values[name] = (
                int(entry.as_int()) if hasattr(entry, "as_int") else int(entry)
            )
            # Controlled snapshots supplied as plain ints are taken at spec
            # width; immutable live values carry their own sampled width.
            widths[name] = int(getattr(entry, "width", spec_widths[name]))
        return values, widths, dict(spec_widths)

    values = decode_bundle(snapshot, fields)
    widths = {
        name: int(getattr(snapshot[name], "width", spec_widths[name]))
        for name in fields
    }
    return values, widths, dict(spec_widths)


def _normalize_snapshot(
    snapshot: Any, fields: tuple[str, ...] | Mapping[str, Any]
) -> dict[str, int]:
    """Decode a snapshot to values only (kept for plain-dict callers)."""

    field_tuple = tuple(fields)
    if isinstance(snapshot, ChannelSample):
        return {name: int(snapshot.values[name]) for name in field_tuple}
    if isinstance(snapshot, MappingABC):
        return {
            name: int(snapshot[name].as_int())
            if hasattr(snapshot[name], "as_int")
            else int(snapshot[name])
            for name in field_tuple
        }
    return decode_bundle(snapshot, field_tuple)


def _observable_mask(spec_width: int, sampled_width: int) -> int:
    """Mask of bits that are both within spec and actually readable."""

    readable = min(max(int(sampled_width), 0), int(spec_width))
    return (1 << readable) - 1


def _masked_values(
    values: Mapping[str, int],
    widths: Mapping[str, int],
    spec_widths: Mapping[str, int],
) -> dict[str, int]:
    """Keep only bits that are in spec and readable in this sample."""

    return {
        name: int(values[name])
        & _observable_mask(spec_widths[name], widths.get(name, spec_widths[name]))
        for name in values
    }


# ---------------------------------------------------------------------------
# Drivers (single owner for every input pin)
# ---------------------------------------------------------------------------


class RequestDriver(AsyncDriver):
    """Drive one ready/valid upstream request and wait for acceptance."""

    def __init__(self, clock: Any, valid: Any, ready: Any, bits: Bundle, name: str):
        self.clock = clock
        self.valid = valid
        self.ready = ready
        self.bits = bits
        super().__init__((valid, *bits.values()), name=name)

    async def _drive_one(self, request: Mapping[str, Any]):
        payload = dict(request)
        return await drive_ready_valid(
            self.clock,
            self.valid,
            self.ready,
            lambda: self.bits.drive(payload),
            bits=self.bits,
        )


class LevelDriver(AsyncDriver):
    """Own a persistent level input (ready/reset) and keep it until changed."""

    def __init__(self, clock: Any, signal: Any, name: str):
        self.clock = clock
        self.signal = signal
        super().__init__((signal,), name=name)

    def drive_now(self, value: int) -> None:
        self.signal.Set(int(value) & 1)

    async def _drive_one(self, value: int):
        self.drive_now(int(value))
        return await ClockCycles(self.clock, 1)


class PulseDriver(AsyncDriver):
    """Drive a one-cycle valid pulse on a channel with no ready input."""

    def __init__(self, clock: Any, valid: Any, bits: Bundle, name: str):
        self.clock = clock
        self.valid = valid
        self.bits = bits
        super().__init__((valid, *bits.values()), name=name)

    async def _drive_one(self, payload: Mapping[str, Any]):
        await FallingEdge(self.clock)
        self.valid.Set(1)
        self.bits.drive(dict(payload))
        try:
            return await RisingEdge(self.clock)
        finally:
            self.valid.Set(0)


class ChannelMonitor:
    """Capture one handshake per rising edge.

    ReadyValidMonitor's persistent ``fire`` trigger emits an extra candidate
    when ready changes from 0 to 1 while valid is already high.  This monitor
    samples exactly once on each rising edge and records the payload only when
    both handshake inputs are asserted at that edge.
    """

    def __init__(
        self,
        clock: Any,
        valid: Any,
        ready: Any,
        bits: Bundle,
        name: str,
        *,
        capacity: int = 8192,
    ):
        self.clock = clock
        self.valid = valid
        self.ready = ready
        self.bits = bits
        self.name = name
        self.queue: asyncio.Queue[Any] = asyncio.Queue(maxsize=capacity)
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        while True:
            await RisingEdge(self.clock)
            valid = int(self.valid.U())
            ready = int(self.ready.U())
            if not (valid and ready):
                continue
            snapshot = self.bits.sample()
            await FallingEdge(self.clock)
            self.queue.put_nowait(snapshot)

    async def recv(self, *, timeout_seconds: float | None = None) -> Any:
        if timeout_seconds is not None:
            return await asyncio.wait_for(
                self.queue.get(), timeout=timeout_seconds
            )
        return await self.queue.get()

    async def aclose(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass


# ---------------------------------------------------------------------------
# Public transaction records
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RequestHandle:
    """Handle returned by submit_request(); acceptance is awaited separately."""

    sequence: int
    request: SliceRequest
    pool_index: int
    predicted_req_id: int
    phase: str


@dataclass(frozen=True)
class Acceptance:
    """Result of wait_accept(): the request was accepted on a rising edge."""

    sequence: int
    request: SliceRequest
    req_id: int
    pool_index: int
    phase: str
    accepted: bool = True


@dataclass
class _PendingRequest:
    handle: RequestHandle
    transfer: Any
    timed_out: bool = False


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


class SliceEnv:
    """Public transaction interface for one real Slice_4 instance."""

    def __init__(
        self,
        dut: Any,
        ut_check: Any,
        coverage: Any | None = None,
        *,
        oracle: SliceOracle | None = None,
    ):
        self.dut = dut
        self.check = ut_check
        self.coverage = coverage
        self.oracle = oracle if oracle is not None else SliceOracle()
        if not isinstance(self.oracle, SliceOracle):
            raise TypeError("oracle must be a SliceOracle instance")
        if self.oracle.closed:
            raise RuntimeError("oracle fixture is already closed")
        self.clock = dut.clock
        self._backend: XCommClockBackend | None = None
        self._execution_cm: Any | None = None
        self._execution: Any | None = None
        self._cycle_task: asyncio.Task[None] | None = None
        self._cycle = 0
        self._stall_cycles = {
            "out_tx_req": 0,
            "out_tx_dat": 0,
            "in_rx_rsp": 0,
            "in_rx_dat": 0,
            "in_rx_snp": 0,
        }
        self._stall_gap = {channel: False for channel in self._stall_cycles}
        self._data_handshakes = {channel: 0 for channel in self._stall_cycles}
        self._request_accept_cycles: dict[int, int] = {}
        self._write_last_beat_cycles: dict[int, int] = {}
        self._output_handshake_cycles: dict[str, list[int]] = {
            channel: [] for channel in self._stall_cycles
        }
        self._opened = False
        self._closed = False

        self._validate_metadata()
        self._bind_ports()
        self._build_components()

        self._next_pool_index = 0
        self._pool_wrapped = False
        self._accepted: dict[int, SliceRequest] = {}
        self._inflight: dict[int, SliceRequest] = {}
        self._pending: dict[int, _PendingRequest] = {}
        self._next_sequence = 0
        self._reset_done = False
        self._last_reset_assert_cycles = 0
        self._last_width_gaps: dict[str, tuple[int, int]] = {}

    # -- construction -----------------------------------------------------

    def _validate_metadata(self) -> None:
        """Require every declared spec port to exist before binding anything."""

        missing = [name for name in SPEC_WIDTHS if not hasattr(self.dut, name)]
        if missing:
            raise AttributeError(f"Slice_4 port metadata is missing ports: {missing}")

    def _bind_ports(self) -> None:
        # Bind all spec ports once; this also checks every field name against
        # the current Picker package.
        self._all_ports = Bundle.bind(
            self.dut, {port: port for port in SPEC_WIDTHS}
        )

        self._channels: dict[str, Bundle] = {}
        self._valid: dict[str, Any] = {}
        self._ready: dict[str, Any] = {}
        self._ready_valid: dict[str, ReadyValid] = {}
        for name, definition in CHANNEL_DEFS.items():
            schema = {
                field: f"{definition.prefix}_{field}" for field in definition.fields
            }
            self._channels[name] = Bundle.bind(self.dut, schema)
            self._valid[name] = getattr(self.dut, definition.valid)
            if definition.ready is not None:
                self._ready[name] = getattr(self.dut, definition.ready)

        self._sideband = Bundle.bind(
            self.dut,
            {"l3Miss": "io_l3Miss", "snpMask_0": "io_snpMask_0"},
        )
        self._output_valids = Bundle.bind(self.dut, OUTPUT_VALID_PORTS)

    def _build_components(self) -> None:
        self._reset_driver = LevelDriver(self.clock, self.dut.reset, "slice-reset")
        self._drivers: list[Any] = [self._reset_driver]
        self._monitors: dict[str, ChannelMonitor] = {}

        for name, definition in CHANNEL_DEFS.items():
            bits = self._channels[name]
            valid = self._valid[name]
            if definition.ready is not None:
                ready = self._ready[name]
                if definition.role == "producer":
                    interface = ReadyValid(
                        self.clock,
                        valid,
                        ready,
                        bits=bits,
                        role=definition.role,
                        name=name,
                        validate_directions=True,
                    )
                    self._ready_valid[name] = interface
                    self._drivers.append(
                        RequestDriver(
                            self.clock, valid, ready, bits, f"slice-{name}-driver"
                        )
                    )
                else:
                    # Consumer view validates the TB-driven ready direction.
                    consumer_view = ReadyValid(
                        self.clock,
                        valid,
                        ready,
                        bits=bits,
                        role="consumer",
                        name=f"{name}-consumer",
                        validate_directions=True,
                    )
                    self._ready_valid[name] = consumer_view
                    # Ready is sampled by the DUT on posedge; commit TB writes
                    # in the falling phase so monitor and DUT see the same level.
                    ready.AsFallWrite()
                    self._drivers.append(
                        LevelDriver(self.clock, ready, f"slice-{name}-ready")
                    )
                    # ReadyValidMonitor requires a MONITOR-role view.
                    monitor_view = ReadyValid(
                        self.clock,
                        valid,
                        ready,
                        bits=bits,
                        role="monitor",
                        name=name,
                        validate_directions=False,
                    )
                    self._monitors[name] = ChannelMonitor(
                        self.clock,
                        valid,
                        ready,
                        bits,
                        name,
                        capacity=8192,
                    )
            else:
                self._drivers.append(
                    PulseDriver(
                        self.clock, valid, bits, f"slice-{name}-pulse-driver"
                    )
                )

        self._request_driver: RequestDriver = next(
            driver
            for driver in self._drivers
            if isinstance(driver, RequestDriver)
        )
        self._ready_drivers: dict[str, LevelDriver] = {
            name: driver
            for name, driver in zip(
                (
                    name
                    for name, definition in CHANNEL_DEFS.items()
                    if definition.ready is not None and definition.role == "consumer"
                ),
                (d for d in self._drivers if isinstance(d, LevelDriver) and d is not self._reset_driver),
            )
        }

    # -- lifecycle --------------------------------------------------------

    async def __aenter__(self) -> "SliceEnv":
        if self._opened:
            return self
        if self._closed:
            raise RuntimeError("SliceEnv cannot be reopened after close")
        # The generated DUT exposes InitClock(); register the real clock pin
        # before the backend arms edge triggers on it.
        self.dut.InitClock("clock")
        self._backend = XCommClockBackend(self.dut)
        self._execution_cm = Execution(
            self._backend,
            agents=[Agent(f"driver{i}", driver=drv) for i, drv in enumerate(self._drivers)],
        )
        self._execution = await self._execution_cm.__aenter__()
        for monitor in self._monitors.values():
            monitor.start()
        self._cycle_task = asyncio.create_task(self._track_cycles())
        self._opened = True
        return self

    async def _track_cycles(self) -> None:
        while True:
            await RisingEdge(self.clock)
            self._cycle += 1
            for channel, stalled in tuple(self._stall_cycles.items()):
                valid = int(self._valid[channel].U())
                ready = int(self._ready[channel].U())
                if valid and not ready:
                    self._stall_cycles[channel] = stalled + 1
                    continue
                if valid and ready:
                    hold = stalled
                    gap_stall = self._stall_gap[channel]
                    self._output_handshake_cycles[channel].append(self._cycle)
                    self._stall_cycles[channel] = 0
                    self._stall_gap[channel] = False
                    if channel == "out_tx_req":
                        self.record(
                            "down_req",
                            backpressure_len=hold,
                            mem_req_inflight=len(self._inflight),
                            mem_req_hold=hold,
                        )
                    elif channel == "in_rx_rsp":
                        self.record(
                            "rsp_chan",
                            rsp_chan_hold=hold,
                        )
                    elif channel == "in_rx_snp":
                        self.record(
                            "snp_chan",
                            snp_chan_hold=hold,
                        )
                    elif channel in ("out_tx_dat", "in_rx_dat"):
                        fields = self._all_ports.sample()
                        prefix = CHANNEL_DEFS[channel].prefix
                        data_id = int(
                            fields[f"{prefix}_dataID"].as_int()
                        )
                        self._data_handshakes[channel] += 1
                        if channel == "out_tx_dat" and data_id == 2:
                            txn_id = int(
                                fields[f"{prefix}_txnID"].as_int()
                            )
                            self._write_last_beat_cycles[txn_id] = self._cycle
                        if hold or gap_stall:
                            if gap_stall:
                                position = "between"
                            elif data_id == 0:
                                position = "beat0"
                            elif data_id == 2:
                                position = "beat1"
                            else:
                                position = None
                            if position is not None:
                                if channel == "out_tx_dat":
                                    self.record(
                                        "mem_dat_hold",
                                        out_dat_hold=position,
                                    )
                                else:
                                    self.record(
                                        "dat_chan_hold",
                                        in_dat_hold=position,
                                    )
                else:
                    self._stall_cycles[channel] = 0
                    if (
                        channel in ("out_tx_dat", "in_rx_dat")
                        and not ready
                        and self._data_handshakes[channel] > 0
                    ):
                        self._stall_gap[channel] = True

    @property
    def cycle(self) -> int:
        """Number of rising edges observed since this environment opened."""
        return self._cycle

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        await self.aclose()
        return False

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._cancel_pending(suppress=True)
            if self._opened:
                for monitor in self._monitors.values():
                    await monitor.aclose()
                if self._cycle_task is not None:
                    self._cycle_task.cancel()
                    try:
                        await self._cycle_task
                    except asyncio.CancelledError:
                        pass
                    self._cycle_task = None
                await self._execution_cm.__aexit__(None, None, None)
                self._opened = False
        finally:
            if self._backend is not None:
                self._backend.close()
                self._backend = None

    def _require_open(self) -> None:
        if not self._opened:
            raise RuntimeError("enter the environment with 'async with env:' first")

    def _require_reset(self, action: str) -> None:
        if not self._reset_done:
            raise RuntimeError(f"reset() must be called before {action}")

    def _cancel_pending(self, *, suppress: bool = False) -> None:
        for pending in list(self._pending.values()):
            cancel = getattr(pending.transfer, "cancel", None)
            if callable(cancel):
                if suppress:
                    try:
                        cancel()
                    except Exception:
                        pass
                else:
                    cancel()

    # -- width and ownership checks --------------------------------------

    def width_report(self) -> dict[str, tuple[int, int]]:
        """Return {port: (spec_width, actual_width)} from the bound DUT."""

        snapshot = self._all_ports.sample()
        report: dict[str, tuple[int, int]] = {}
        for port, expected in SPEC_WIDTHS.items():
            actual = int(snapshot[port].width)
            report[port] = (expected, actual)
        return report

    def check_widths(self) -> dict[str, tuple[int, int]]:
        """Raise with exact missing/extra-bit details when widths differ."""

        report = self.width_report()
        mismatches = {
            port: widths
            for port, widths in report.items()
            if widths[0] != widths[1]
        }
        if mismatches:
            details = ", ".join(
                f"{port}: spec={spec} actual={actual}"
                for port, (spec, actual) in mismatches.items()
            )
            raise AssertionError(f"Slice port width mismatch: {details}")
        return report

    # -- coverage and comparison helpers ---------------------------------

    def _sample(self, method: str, **kwargs: Any) -> None:
        if self.coverage is None:
            return
        sampler = getattr(self.coverage, method, None)
        if sampler is not None:
            sampler(**kwargs)

    def record(self, group: str, **facts: Any) -> None:
        """Record observed facts for one formal covergroup.

        Tests call this after obtaining real DUT snapshots and independently
        checking the relevant value.  The coverage layer intentionally accepts
        a partial point projection, so separate observations need not invent
        values for facts that did not occur in that event.
        """
        if self.coverage is None:
            return
        drawer = getattr(self.coverage, "record", None)
        if drawer is not None:
            drawer(group, **facts)

    def _behavior_cell(self, fg_family: str, result_domain: str) -> None:
        family = _BEHAVIOR_FAMILY.get(fg_family)
        domain = _BEHAVIOR_DOMAIN.get(result_domain)
        if family is None or domain is None:
            raise ValueError(
                f"unknown behavior cell ({fg_family!r}, {result_domain!r})"
            )
        self._sample(
            "sample_behavior_cell",
            fg_family=family,
            result_domain=domain,
        )

    def _check(
        self,
        matrix_id: str,
        *,
        expected: Any,
        actual: Any,
        record_matrix: bool = True,
    ) -> None:
        if not record_matrix:
            Scoreboard(matrix_id).check(expected=expected, actual=actual)
            return
        if self.check is None:
            raise RuntimeError("ut_check is required for independent comparisons")
        self.check(matrix_id, expected=expected, actual=actual)

    def _record_width_gaps(
        self, widths: Mapping[str, int], spec_widths: Mapping[str, int]
    ) -> None:
        """Record fields whose sampled width was narrower than the spec width."""

        self._last_width_gaps = {
            name: (int(spec_widths[name]), int(widths.get(name, 0)))
            for name in spec_widths
            if int(widths.get(name, 0)) != int(spec_widths[name])
        }

    def last_width_gaps(self) -> dict[str, tuple[int, int]]:
        """Return {field: (spec_width, sampled_width)} from the latest check."""

        return dict(self._last_width_gaps)

    # -- reset and input driving -----------------------------------------

    async def reset(
        self,
        *,
        assert_cycles: int = 2,
        release_cycles: int = 2,
        wait_sweep: bool = False,
        check_reset: bool = False,
        assert_reset: bool = True,
    ) -> None:
        """Assert asynchronous active-high reset and release it cleanly.

        Pending (submitted but not yet accepted) drives are cancelled and the
        obligation ledger is cleared: reset is the explicit cancellation path.
        The exact DUT behaviour for resetting in-flight transactions remains
        open (O-4).
        """

        self._require_open()
        _validate_cycle_count("assert_cycles", assert_cycles)
        _validate_cycle_count("release_cycles", release_cycles)
        if assert_cycles < 1 or release_cycles < 1:
            raise ValueError("assert_cycles and release_cycles must be >= 1")
        if not isinstance(wait_sweep, bool):
            raise TypeError("wait_sweep must be a bool")
        if not isinstance(check_reset, bool):
            raise TypeError("check_reset must be a bool")
        if not isinstance(assert_reset, bool):
            raise TypeError("assert_reset must be a bool")
        self._last_reset_assert_cycles = assert_cycles
        inflight = bool(self._inflight or self._pending)
        self._cancel_pending()
        self._pending.clear()

        await FallingEdge(self.clock)
        self._reset_driver.signal.ImmSet(1)  # asynchronous, before the next rising edge
        await CombStable()
        if check_reset:
            self._check_reset_outputs(
                "M-CLK-RST-VALID-ASYNC" if inflight else "M-CLK-RST-VALID-IDLE"
            )
        elif assert_reset:
            self._assert_reset_outputs()
        self._sample(
            "sample_reset",
            reset="inflight" if inflight else "idle",
        )
        self._sample("sample_reset", reset="async_assert_between_edges")
        if assert_cycles >= 2:
            self._sample("sample_reset", reset="hold_ge2")
        self._behavior_cell("FG-RESET", "R1")

        for _ in range(assert_cycles):
            await RisingEdge(self.clock)

        await FallingEdge(self.clock)
        self._reset_driver.signal.ImmSet(0)
        for _ in range(release_cycles):
            await RisingEdge(self.clock)

        self._accepted.clear()
        self._inflight.clear()
        self._next_pool_index = 0
        self._pool_wrapped = False
        self._reset_done = True

        if wait_sweep:
            # Documented upper bound: client 2048 + self 8192 cycles.
            await ClockCycles(self.clock, 8194)

    def _assert_reset_outputs(self) -> None:
        snapshot = self._output_valids.sample()
        actual = {
            name: int(snapshot[name].as_int()) for name in OUTPUT_VALID_PORTS
        }
        nonzero = {name: value for name, value in actual.items() if value != 0}
        if nonzero:
            raise AssertionError(f"output valid bits remained high in reset: {nonzero}")

    def _check_reset_outputs(self, matrix_id: str) -> None:
        snapshot = self._output_valids.sample()
        actual = {
            name: int(snapshot[name].as_int()) for name in OUTPUT_VALID_PORTS
        }
        expected = {name: 0 for name in OUTPUT_VALID_PORTS}
        self._check(matrix_id, expected=expected, actual=actual)

    def sample_output_valids(self) -> dict[str, int]:
        """Sample every top-level output valid level without advancing the clock."""
        self._require_open()
        snapshot = self._output_valids.sample()
        return {
            name: int(snapshot[name].as_int()) for name in OUTPUT_VALID_PORTS
        }

    def pending_requests(self) -> tuple[RequestHandle, ...]:
        """Return handles submitted but not yet accepted, in submission order."""
        return tuple(pending.handle for pending in self._pending.values())

    def outstanding_requests(self) -> dict[int, SliceRequest]:
        """Return accepted requests whose response obligation is still open."""
        return dict(self._inflight)

    def request_accept_cycle(self, req_id: int) -> int | None:
        """Return the observed rising-edge cycle for an accepted reqID."""
        return self._request_accept_cycles.get(int(req_id))

    def write_last_beat_cycle(self, txn_id: int) -> int | None:
        """Return the observed out_tx_dat last-beat cycle for a downstream txnID."""
        return self._write_last_beat_cycles.get(int(txn_id))

    def output_handshake_cycles(self, channel: str) -> tuple[int, ...]:
        """Return observed valid/ready handshake cycles for an output channel."""
        if channel not in self._output_handshake_cycles:
            raise KeyError(f"unknown output channel {channel!r}")
        return tuple(self._output_handshake_cycles[channel])

    def _coerce_request(self, request: SliceRequest | Mapping[str, Any]) -> SliceRequest:
        if isinstance(request, SliceRequest):
            payload = validate_request_mapping(request.as_dict())
        else:
            payload = validate_request_mapping(request)
        return SliceRequest(**payload)

    def submit_request(self, request: SliceRequest | Mapping[str, Any]) -> RequestHandle:
        """Validate and submit one request; acceptance is awaited separately.

        This call starts driving the request and returns a handle immediately.
        It never waits for the DUT to accept the request; use
        ``wait_accept(handle)`` for that.  Unknown, missing, wrong-type or
        out-of-width fields and unclassified opcodes are rejected here, before
        any pin is driven.
        """

        coerced = self._coerce_request(request)
        payload = coerced.as_dict()
        self._require_open()
        self._require_reset("submit_request")
        pool_index = self._next_pool_index
        req_id = self.oracle.alloc_req_id(payload["addr"], pool_index)
        if req_id in self._inflight or any(
            pending.handle.predicted_req_id == req_id
            for pending in self._pending.values()
        ):
            raise RuntimeError(f"duplicate in-flight reqID 0x{req_id:03X}")
        if pool_index == 511:
            phase = "wrap_511"
        elif pool_index == 0 and self._pool_wrapped:
            phase = "wrap_0"
        elif self._pool_wrapped:
            phase = "post_wrap"
        else:
            phase = "pre_wrap"
        handle = RequestHandle(
            sequence=self._next_sequence,
            request=coerced,
            pool_index=pool_index,
            predicted_req_id=req_id,
            phase=phase,
        )
        transfer = self._request_driver.send(payload)
        self._next_sequence += 1
        self._pending[handle.sequence] = _PendingRequest(
            handle=handle, transfer=transfer
        )
        self._next_pool_index = (pool_index + 1) & 0x1FF
        if self._next_pool_index == 0:
            self._pool_wrapped = True
        return handle

    async def wait_accept(
        self,
        handle: RequestHandle,
        *,
        timeout_seconds: float | None = None,
    ) -> Acceptance:
        """Wait until the DUT accepts the submitted request (valid && ready).

        Acceptance is separate from submission and from response delivery:
        this method returns only after the rising edge on which the request
        handshake completed.  A timeout leaves the obligation unresolved and
        requires reset() to clear it.
        """

        timeout = _validate_timeout(timeout_seconds)
        self._require_open()
        if not isinstance(handle, RequestHandle):
            raise TypeError(
                f"handle must be a RequestHandle, got {type(handle).__name__}"
            )
        pending = self._pending.get(handle.sequence)
        if pending is None:
            raise RuntimeError(
                f"request handle {handle.sequence} is unknown or already accepted"
            )
        if pending.handle != handle:
            raise ValueError("request handle does not match the pending submission")
        if pending.timed_out:
            raise RuntimeError(
                f"request handle {handle.sequence} timed out earlier; "
                "reset() to clear it"
            )

        async def _await_accept() -> Any:
            return await pending.transfer

        try:
            if timeout is not None:
                await asyncio.wait_for(_await_accept(), timeout=timeout)
            else:
                await _await_accept()
        except (asyncio.TimeoutError, TimeoutError):
            pending.timed_out = True
            raise

        del self._pending[handle.sequence]
        req_id = handle.predicted_req_id
        if req_id in self._inflight:
            raise RuntimeError(f"duplicate in-flight reqID 0x{req_id:03X}")
        accepted = handle.request
        self._accepted[req_id] = accepted
        self._inflight[req_id] = accepted
        self._request_accept_cycles[req_id] = self._cycle
        payload = accepted.as_dict()

        self._sample(
            "sample_req_hs",
            req_hs_occ=(
                "empty_accepted" if len(self._accepted) == 1 else "partial_accepted"
            ),
            req_hs_hold=0,
        )
        self._sample(
            "sample_req_addr_accept",
            addr_bank=(payload["addr"] >> 6) & 0x3,
            addr_set=(payload["addr"] >> 8) & 0x1FFF,
        )
        self._sample(
            "sample_req_id_alloc",
            req_id_bank=(payload["addr"] >> 6) & 0x3,
            req_id_pool=handle.pool_index,
            req_id_phase=handle.phase,
        )
        self._sample(
            "sample_opcode_class",
            opcode=payload["opcode"],
            opcode_family=self.oracle.opcode_family(payload["opcode"]),
        )
        return Acceptance(
            sequence=handle.sequence,
            request=accepted,
            req_id=req_id,
            pool_index=handle.pool_index,
            phase=handle.phase,
        )

    async def offer(
        self,
        request: SliceRequest | Mapping[str, Any],
        *,
        timeout_seconds: float | None = None,
    ) -> int:
        """Submit one legal request, wait for acceptance and return its reqID.

        Convenience wrapper around ``submit_request`` + ``wait_accept``; it
        does not wait for the DUT response.
        """

        handle = self.submit_request(request)
        acceptance = await self.wait_accept(handle, timeout_seconds=timeout_seconds)
        return acceptance.req_id

    def settle_request(self, req_id: int) -> SliceRequest:
        """Mark one accepted request's response obligation as reconciled.

        The caller asserts that it observed and checked the response for this
        reqID.  The exact opcode-to-response obligation mapping remains open
        (FC-COMPLETE), so the environment never infers settlement on its own.
        """

        self._require_open()
        if isinstance(req_id, bool) or not isinstance(req_id, int):
            raise TypeError(f"req_id must be an int, got {type(req_id).__name__}")
        if any(
            pending.handle.predicted_req_id == req_id
            for pending in self._pending.values()
        ):
            raise KeyError(
                f"reqID 0x{req_id:03X} was submitted but is not accepted yet"
            )
        try:
            return self._inflight.pop(req_id)
        except KeyError as exc:
            raise KeyError(
                f"reqID 0x{req_id:03X} has no outstanding response obligation"
            ) from exc

    async def set_ready(self, channel: str, value: int) -> None:
        """Set a DUT-input ready level in the falling drive phase."""

        self._require_open()
        if channel not in self._ready_drivers:
            raise KeyError(f"channel {channel!r} has no ready input")
        if isinstance(value, bool) or not isinstance(value, int) or value not in (0, 1):
            raise ValueError(f"ready value must be 0 or 1, got {value!r}")
        await FallingEdge(self.clock)
        self._ready_drivers[channel].drive_now(value)
        await RisingEdge(self.clock)

    async def pulse(
        self,
        channel: str,
        payload: Mapping[str, Any],
        *,
        timeout_seconds: float | None = None,
    ) -> None:
        """Drive one no-ready input channel pulse (response/data input)."""

        timeout = _validate_timeout(timeout_seconds)
        self._require_open()
        if channel not in CHANNEL_DEFS or CHANNEL_DEFS[channel].ready is not None:
            raise KeyError(f"channel {channel!r} is not a no-ready input channel")
        normalized = validate_channel_mapping(channel, payload)
        driver = next(
            driver
            for driver in self._drivers
            if isinstance(driver, PulseDriver)
            and driver.valid is self._valid[channel]
        )
        coro = driver.send(normalized)
        if timeout is not None:
            await asyncio.wait_for(coro, timeout=timeout)
        else:
            await coro

    async def drive_upstream_rsp(self, **fields: Any) -> None:
        await self.pulse("in_tx_rsp", fields)

    async def drive_upstream_dat(self, **fields: Any) -> None:
        await self.pulse("in_tx_dat", fields)

    async def drive_downstream_rsp(self, **fields: Any) -> None:
        await self.pulse("out_rx_rsp", fields)

    async def drive_downstream_dat(self, **fields: Any) -> None:
        await self.pulse("out_rx_dat", fields)

    # -- output observation (single consumer path) -----------------------

    async def _recv_channel(
        self, channel: str, *, timeout_seconds: float | None = None
    ) -> ChannelSample:
        timeout = _validate_timeout(timeout_seconds)
        self._require_open()
        if channel not in self._monitors:
            raise KeyError(f"channel {channel!r} has no output monitor")
        snapshot = await self._monitors[channel].recv(
            timeout_seconds=timeout
        )
        values, widths, spec_widths = _split_sample(
            snapshot, tuple(CHANNEL_DEFS[channel].fields), schema=channel
        )
        sample = ChannelSample(
            channel=channel,
            values=values,
            widths=widths,
            spec_widths=spec_widths,
            source_env=self,
        )
        self._observe_output(channel, sample)
        return sample

    def _observe_output(self, channel: str, sample: ChannelSample) -> None:
        """Record structural facts seen at a real output handshake.

        Identity-dependent bins are recorded only when the accepted-request
        ledger independently identifies the same transaction.  Contextual
        outcomes (backpressure location, arbitration history, completion) are
        recorded by the scenario that established and checked that history.
        """
        if channel == "out_tx_req":
            self.record(
                "down_req",
                down_addr_low6=sample["addr"] & 0x3F,
                down_size=sample["size"],
                down_order=sample["order"],
                down_req_opcode=sample["opcode"],
            )
            request = self._accepted.get(sample["txnID"])
            if request is not None:
                self.record(
                    "req_id_projection",
                    req_id_projection="down_txnid",
                )
            else:
                request = next(
                    (
                        accepted
                        for accepted in self._accepted.values()
                        if accepted.txnID == sample["txnID"]
                        and sample["opcode"] == 0x4
                        and accepted.opcode in (0x7, 0x26)
                    ),
                    None,
                )
                if request is not None:
                    self.record(
                        "req_id_projection",
                        req_id_projection="down_data_read_txnid_preserved",
                    )
        elif channel == "out_tx_dat":
            if sample["dataID"] in (0, 2):
                self.record("mem_dat_beats", out_dat_beats=sample["dataID"])
        elif channel == "in_rx_rsp":
            request = self._accepted.get(sample["dbID"])
            if request is not None:
                actual_identity = (
                    sample["tgtID"],
                    sample["srcID"],
                    sample["txnID"],
                )
                expected_identity = (
                    request.srcID,
                    request.tgtID,
                    request.txnID,
                )
                if actual_identity == expected_identity:
                    self.record(
                        "rsp_chan",
                        rsp_chan=1,
                    )
                    self.record("up_identity", up_identity_match=1)
        elif channel == "in_rx_dat":
            if sample["dataID"] in (0, 2):
                self.record(
                    "dat_chan_beats",
                    in_dat_beats=sample["dataID"],
                )
            request = self._accepted.get(sample["dbID"])
            if request is not None:
                self.record(
                    "req_id_projection",
                    req_id_projection="dat_dbid",
                )
                actual_identity = (
                    sample["tgtID"],
                    sample["srcID"],
                    sample["txnID"],
                )
                expected_identity = (
                    request.srcID,
                    request.tgtID,
                    request.txnID,
                )
                if actual_identity == expected_identity:
                    self.record("up_identity", up_identity_match=1)
            if (
                sample["be"] == 0xFFFFFFFF
                and sample["dataCheck"]
                == self.oracle.data_check(sample["data"])
                and (
                    request is None
                    or sample["opcode"] == (request.opcode & 0xF)
                )
                and (sample["dataSource"] >> 3) == 0
            ):
                self.record(
                    "dat_chan_beats",
                    in_dat_check=sample["dataID"],
                )
        elif channel == "in_rx_snp":
            self.record(
                "snp_chan",
                snoop_addr_low3=sample["addr"] & 0x7,
            )
            if sample["txnID"] in self._accepted:
                self.record(
                    "req_id_projection",
                    req_id_projection="snoop_txnid",
                )

    async def wait_response(
        self, channel: str, *, timeout_seconds: float | None = None
    ) -> ChannelSample:
        """Wait for one output-channel transfer, returning values and sampled widths.

        ``channel`` accepts ``rsp``/``dat``/``snp``/``down_req``/``down_dat``
        or the canonical channel name.  The expected value keeps the spec
        width; ``ChannelSample.unverified_fields()`` reports any bits that
        could not be sampled this time instead of silently truncating them.
        """

        if not isinstance(channel, str):
            raise TypeError(f"channel must be a str, got {type(channel).__name__}")
        try:
            canonical = RESPONSE_CHANNEL_ALIASES[channel]
        except KeyError as exc:
            raise KeyError(
                f"unknown response channel {channel!r}; "
                f"expected one of {sorted(RESPONSE_CHANNEL_ALIASES)}"
            ) from exc
        return await self._recv_channel(canonical, timeout_seconds=timeout_seconds)

    async def receive_rsp(self, *, timeout_seconds: float | None = None) -> ChannelSample:
        return await self._recv_channel("in_rx_rsp", timeout_seconds=timeout_seconds)

    async def receive_dat(self, *, timeout_seconds: float | None = None) -> ChannelSample:
        return await self._recv_channel("in_rx_dat", timeout_seconds=timeout_seconds)

    async def receive_snp(self, *, timeout_seconds: float | None = None) -> ChannelSample:
        return await self._recv_channel("in_rx_snp", timeout_seconds=timeout_seconds)

    async def receive_downstream_req(
        self, *, timeout_seconds: float | None = None
    ) -> ChannelSample:
        return await self._recv_channel("out_tx_req", timeout_seconds=timeout_seconds)

    async def receive_downstream_dat(
        self, *, timeout_seconds: float | None = None
    ) -> ChannelSample:
        return await self._recv_channel("out_tx_dat", timeout_seconds=timeout_seconds)

    def sample_sideband(self) -> ChannelSample:
        """Sample the combinational sideband pins and record actual widths."""
        values, widths, spec_widths = _split_sample(
            self._sideband.sample(),
            ("l3Miss", "snpMask_0"),
            schema="sideband",
        )
        return ChannelSample(
            channel="sideband",
            values=values,
            widths=widths,
            spec_widths=spec_widths,
            source_env=self,
        )

    def sample_output(self, channel: str) -> ChannelSample:
        """Sample an output payload at the current stable phase without handshake.

        This is the observation primitive for hold/backpressure checks.  It
        records the actual readable widths and does not consume the monitor's
        handshake stream.
        """
        self._require_open()
        try:
            canonical = RESPONSE_CHANNEL_ALIASES[channel]
        except KeyError as exc:
            raise KeyError(f"unknown output channel {channel!r}") from exc
        if canonical not in SAMPLE_SCHEMAS or canonical == "sideband":
            raise KeyError(f"channel {channel!r} is not a payload output channel")
        definition = CHANNEL_DEFS[canonical]
        snapshot = self._all_ports.sample()
        fields = tuple(definition.fields)
        payload = {
            name: snapshot[f"{definition.prefix}_{name}"] for name in fields
        }
        values, widths, spec_widths = _split_sample(
            payload, fields, schema=canonical
        )
        return ChannelSample(
            channel=canonical,
            values=values,
            widths=widths,
            spec_widths=spec_widths,
            source_env=self,
        )

    def output_valid(self, channel: str) -> int:
        """Read one output channel's valid level without advancing the clock."""
        self._require_open()
        if channel not in CHANNEL_DEFS:
            raise KeyError(f"unknown channel {channel!r}")
        definition = CHANNEL_DEFS[channel]
        if definition.valid not in OUTPUT_VALID_PORTS.values():
            raise KeyError(f"channel {channel!r} is not a DUT output")
        snapshot = self._all_ports.sample()
        return int(snapshot[definition.valid].as_int())

    # -- independent comparisons -----------------------------------------

    def check_response(
        self,
        expected: Mapping[str, Any],
        snapshot: Any,
        *,
        hold_cycles: int = 0,
        agg_count: int = 1,
        record_matrix: bool = True,
    ) -> dict[str, int]:
        """Compare response identity and sample the response coverage path."""

        values, widths, spec_widths = _split_sample(
            snapshot, UP_RSP_OUT_FIELDS, schema="in_rx_rsp"
        )
        self._record_width_gaps(widths, spec_widths)
        actual = _masked_values(values, widths, spec_widths)
        identity_fields = ("tgtID", "srcID", "txnID")
        expected_identity = tuple(int(expected[field]) for field in identity_fields)
        actual_identity = tuple(actual[field] for field in identity_fields)
        match = int(actual_identity == expected_identity)
        self._sample(
            "sample_rsp_chan",
            rsp_chan=match,
            rsp_chan_hold=hold_cycles,
            rsp_chan_agg=agg_count if 1 <= agg_count <= 16 else -1,
        )
        if match:
            self._sample("sample_up_identity", up_identity_match=1)
        self._behavior_cell("FG-RSP-UP", "R1")
        self._check(
            "M-RSP-CHAN-IDENT",
            expected=expected_identity,
            actual=actual_identity,
            record_matrix=record_matrix,
        )
        return actual

    def check_data_beat(
        self,
        expected: Mapping[str, Any],
        snapshot: Any,
        *,
        channel: str = "upstream",
        record_matrix: bool = True,
    ) -> dict[str, int]:
        """Compare one data beat using the independent two-beat/check formulas."""

        if channel not in ("upstream", "downstream"):
            raise ValueError("channel must be 'upstream' or 'downstream'")
        values, widths, spec_widths = _split_sample(
            snapshot, UP_DAT_OUT_FIELDS, schema="in_rx_dat"
        )
        self._record_width_gaps(widths, spec_widths)
        actual = _masked_values(values, widths, spec_widths)
        expected_beat = self.oracle.expected_data_beat(
            data_id=int(expected["data_id"]),
            data=int(expected["data"]),
            chi_opcode=int(expected["chi_opcode"]),
            fwd_state=int(expected["fwd_state"]),
        )

        expected_beats = (
            expected_beat["dataID"],
            expected_beat["data"],
            expected_beat["be"],
        )
        actual_beats = (actual["dataID"], actual["data"], actual["be"])
        expected_check = (
            expected_beat["dataCheck"],
            expected_beat["opcode"],
            expected_beat["dataSource"],
        )
        actual_check = (
            actual["dataCheck"],
            actual["opcode"],
            actual["dataSource"],
        )
        beat_ok = actual_beats == expected_beats
        check_ok = actual_check == expected_check
        data_id = actual["dataID"] if actual["dataID"] in (0, 2) else -1

        if channel == "upstream":
            self._sample(
                "sample_dat_chan_beats",
                in_dat_beats=data_id,
                in_dat_check=data_id if (beat_ok and check_ok) else -1,
            )
            if beat_ok and check_ok:
                self.record("data_array_beats", data_readback_beat=data_id)
            self._behavior_cell("FG-RSP-UP", "R1")
            beats_id = "M-DAT-CHAN-BEATS"
            check_id = "M-DAT-CHAN-CHECK"
        else:
            self._sample(
                "sample_mem_dat_beats",
                out_dat_beats=data_id,
                out_dat_check=data_id if (beat_ok and check_ok) else -1,
            )
            if beat_ok and check_ok:
                self.record("dir_writeback_data", down_dat_bytes=data_id)
            self._behavior_cell("FG-MEM-DOWN", "R1")
            beats_id = "M-MEM-DAT-BEATS"
            check_id = "M-MEM-DAT-CHECK"

        self._check(
            beats_id,
            expected=expected_beats,
            actual=actual_beats,
            record_matrix=record_matrix,
        )
        self._check(
            check_id,
            expected=expected_check,
            actual=actual_check,
            record_matrix=record_matrix,
        )
        return actual

    def check_downstream_request(
        self,
        expected: Mapping[str, Any],
        snapshot: Any,
        *,
        hold_cycles: int | None = None,
        inflight_count: int | None = None,
        record_matrix: bool = True,
    ) -> dict[str, int]:
        """Compare downstream request projection and sample DOWN_REQ coverage.

        Structural fields are sampled from this snapshot.  Backpressure and
        in-flight counts are optional because they must come from an actual
        edge-level observation or independent ledger, never from a default.
        """

        values, widths, spec_widths = _split_sample(
            snapshot, DOWN_REQ_OUT_FIELDS, schema="out_tx_req"
        )
        self._record_width_gaps(widths, spec_widths)
        actual = _masked_values(values, widths, spec_widths)
        addr_low6 = actual["addr"] & 0x3F
        mem_attrs = (
            actual["memAttr_allocate"],
            actual["memAttr_cacheable"],
            actual["memAttr_device"],
            actual["memAttr_ewa"],
            actual["snpAttr"],
        )
        mem_attr_zero = int(all(bit == 0 for bit in mem_attrs))

        facts: dict[str, Any] = {
            "down_addr_low6": addr_low6,
            "down_size": actual["size"],
            "down_order": actual["order"],
            "down_req_opcode": actual["opcode"],
        }
        if hold_cycles is not None:
            facts["backpressure_len"] = hold_cycles
            facts["mem_req_hold"] = hold_cycles
        if inflight_count is not None:
            facts["mem_req_inflight"] = inflight_count
        self.record("down_req", **facts)
        if actual["txnID"] == int(expected["txnID"]):
            self.record(
                "req_id_projection",
                req_id_projection="down_txnid",
            )
        self._behavior_cell("FG-REQ-INGRESS", "R1")

        expected_fields = (
            int(expected["addr_low6"]),
            int(expected["size"]),
            int(expected["order"]),
            int(expected["txnID"]),
            int(expected["mem_attr_zero"]),
        )
        actual_fields = (
            addr_low6,
            actual["size"],
            actual["order"],
            actual["txnID"],
            mem_attr_zero,
        )
        self._check(
            "M-REQ-PASS-DOWN-FIELDS",
            expected=expected_fields,
            actual=actual_fields,
            record_matrix=record_matrix,
        )
        self._check(
            "M-REQ-PASS-DOWN-OPCODE",
            expected=int(expected["opcode"]),
            actual=actual["opcode"],
            record_matrix=record_matrix,
        )
        return actual

    def check_snoop(
        self,
        expected: Mapping[str, Any],
        snapshot: Any,
        *,
        source: str = "peer_hit",
        hold_cycles: int = 0,
        burst: int = 1,
        record_matrix: bool = True,
    ) -> dict[str, int]:
        """Compare snoop address/identity and sample snoop coverage."""

        values, widths, spec_widths = _split_sample(
            snapshot, UP_SNP_OUT_FIELDS, schema="in_rx_snp"
        )
        self._record_width_gaps(widths, spec_widths)
        actual = _masked_values(values, widths, spec_widths)
        expected_addr = self.oracle.snoop_addr(int(expected["request_addr"]))
        self._sample(
            "sample_snp_chan",
            snoop_addr_low3=actual["addr"] & 0x7,
            snp_chan=source,
            snp_chan_hold=hold_cycles,
            snp_chan_burst=burst if 1 <= burst <= 16 else -1,
        )
        if actual["txnID"] == int(expected["txnID"]):
            self.record(
                "req_id_projection",
                req_id_projection="snoop_txnid",
            )
        self._behavior_cell("FG-RSP-UP", "R1")
        self._check(
            "M-SNP-CHAN-ADDR",
            expected=expected_addr,
            actual=actual["addr"],
            record_matrix=record_matrix,
        )
        expected_identity = (
            int(expected["txnID"]),
            int(expected["fwdNID"]),
            int(expected["fwdTxnID"]),
        )
        actual_identity = (
            actual["txnID"],
            actual["fwdNID"],
            actual["fwdTxnID"],
        )
        self._check(
            "M-SNP-CHAN-IDENT",
            expected=expected_identity,
            actual=actual_identity,
            record_matrix=record_matrix,
        )
        return actual

    def check_sideband(
        self,
        expected: Mapping[str, int],
        snapshot: Mapping[str, int] | ChannelSample | None = None,
        *,
        record_matrix: bool = True,
    ) -> dict[str, int]:
        if snapshot is None:
            sample = self.sample_sideband()
            values, widths, spec_widths = (
                dict(sample.values),
                dict(sample.widths),
                dict(sample.spec_widths),
            )
        else:
            values, widths, spec_widths = _split_sample(
                snapshot, ("l3Miss", "snpMask_0"), schema="sideband"
            )
        self._record_width_gaps(widths, spec_widths)
        actual = _masked_values(values, widths, spec_widths)
        self._behavior_cell("FG-SIDEBAND", "R1")
        self._check(
            "M-L3MISS-RELATION",
            expected=int(expected["l3Miss"]),
            actual=actual["l3Miss"],
            record_matrix=record_matrix,
        )
        self._check(
            "M-SNPMASK-FORMULA",
            expected=int(expected["snpMask_0"]),
            actual=actual["snpMask_0"],
            record_matrix=record_matrix,
        )
        return actual

    # -- completion ------------------------------------------------------

    async def finish(
        self,
        *,
        timeout_seconds: float | None = None,
        observe_cycles: int = 0,
    ) -> None:
        """Reject unresolved obligations; never fabricate missing responses.

        Settlement stays an explicit caller obligation (``settle_request``)
        because the exact opcode-to-response mapping is still open
        (FC-COMPLETE); ``timeout_seconds`` is validated for API consistency but
        never extends waiting on the caller's behalf.
        """

        _validate_timeout(timeout_seconds)
        self._require_open()
        _validate_cycle_count("observe_cycles", observe_cycles)
        if self._pending:
            raise AssertionError(
                f"unaccepted pending requests: {sorted(self._pending)}"
            )
        if observe_cycles:
            await ClockCycles(self.clock, observe_cycles)
        if self._inflight:
            raise AssertionError(
                f"unfinished accepted transactions: {sorted(self._inflight)}"
            )
