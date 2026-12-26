"""Validated MissQueue transaction types (testbench input domain).

Constructors enforce field names, bit widths and the legal input domain from
`ut_project/docs/spec/design/MissQueue.md`.  They never read DUT outputs to
derive a transaction.  Port-specific fields that do not exist on the selected
query port are rejected instead of silently ignored.
"""

from __future__ import annotations

from dataclasses import MISSING, dataclass, fields
from typing import Any, Mapping


class TransactionValidationError(ValueError):
    """An input transaction is outside its declared legal domain."""


QUERY_COMMON_FIELDS = (
    "port",
    "source",
    "cmd",
    "addr",
    "vaddr",
    "vaddr_alias",
    "vaddr_set",
    "coh_state",
    "request_id",
    "is_btot",
    "occupy_way",
    "cancel",
)
QUERY_PORT0_FIELDS = (
    "pf_source",
    "full_overwrite",
    "word_idx",
    "amo_data",
    "amo_mask",
    "amo_cmp",
    "store_data",
    "store_mask",
)
QUERY_OTHER_FIELDS = ("is_spec_miss",)
QUERY_REQUIRED_FIELDS = ("port", "source", "cmd", "addr", "vaddr")


def _strict_from_mapping(cls: type, values: Mapping[str, Any]) -> Any:
    """Build a transaction from a mapping while rejecting unknown/missing keys.

    Missing required fields are never filled with a default zero.  Optional
    fields keep their dataclass defaults only when explicitly omitted from the
    mapping; unknown keys are always rejected.
    """
    if not isinstance(values, Mapping):
        raise TransactionValidationError(
            f"{cls.__name__} requires a mapping, got {type(values).__name__}"
        )
    declared = {field.name for field in fields(cls)}
    required = {
        field.name
        for field in fields(cls)
        if field.default is MISSING and field.default_factory is MISSING
    }
    keys = set(values)
    unknown = sorted(str(key) for key in keys - declared)
    missing = sorted(required - keys)
    if unknown:
        raise TransactionValidationError(f"{cls.__name__} unknown field(s): {unknown}")
    if missing:
        raise TransactionValidationError(f"{cls.__name__} missing required field(s): {missing}")
    return cls(**dict(values))


def _check_width(name: str, value: Any, width: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionValidationError(f"{name} must be an integer, got {value!r}")
    if value < 0 or value >= (1 << width):
        raise TransactionValidationError(
            f"{name}={value} does not fit in {width} bits"
        )
    if not isinstance(value, int):
        raise TransactionValidationError(f"{name} must be an integer")


SOURCE_LOAD = 0
SOURCE_STORE = 1
SOURCE_AMO = 2
SOURCE_PREFETCH_FIRST = 3

# TileLink D-channel Grant / GrantData opcodes (inferred protocol encoding).
GRANT_OPCODE = 4
GRANT_DATA_OPCODE = 5
CBO_ACK_OPCODE = 8

# TileLink A-channel opcodes relevant to MissQueue (inferred encoding).
ACQUIRE_BLOCK_OPCODE = 6
ACQUIRE_PERM_OPCODE = 7

CMO_OPCODE_CLEAN = 0
CMO_OPCODE_FLUSH = 1
CMO_OPCODE_INVAL = 2


@dataclass(frozen=True)
class QueryRequest:
    """One queryMQ port transaction, driver-side view."""

    port: int
    source: int
    cmd: int
    addr: int
    vaddr: int
    vaddr_alias: int = 0
    vaddr_set: int = 0
    coh_state: int = 0
    request_id: int = 0
    is_btot: int = 0
    occupy_way: int = 0
    cancel: int = 0
    pf_source: int = 0
    full_overwrite: int = 0
    word_idx: int = 0
    amo_data: int = 0
    amo_mask: int = 0
    amo_cmp: int = 0
    store_data: int = 0
    store_mask: int = 0
    is_spec_miss: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.port, bool) or not isinstance(self.port, int) or not 0 <= self.port <= 3:
            raise TransactionValidationError(f"port must be 0..3, got {self.port!r}")
        _check_width("source", self.source, 4)
        if self.source not in (SOURCE_LOAD, SOURCE_STORE, SOURCE_AMO):
            raise TransactionValidationError(
                f"source={self.source} is outside the main-path legal domain {{0,1,2}}; "
                "prefetch sources are out of scope"
            )
        _check_width("cmd", self.cmd, 5)
        _check_width("addr", self.addr, 48)
        if self.addr & 0x3F:
            raise TransactionValidationError(
                f"addr=0x{self.addr:x} is not a legal block-aligned (64B) address"
            )
        _check_width("vaddr", self.vaddr, 50)
        _check_width("vaddr_alias", self.vaddr_alias, 2)
        _check_width("vaddr_set", self.vaddr_set, 8)
        _check_width("coh_state", self.coh_state, 2)
        _check_width("request_id", self.request_id, 6)
        _check_width("is_btot", self.is_btot, 1)
        _check_width("occupy_way", self.occupy_way, 4)
        _check_width("cancel", self.cancel, 1)
        _check_width("pf_source", self.pf_source, 3)
        _check_width("full_overwrite", self.full_overwrite, 1)
        _check_width("word_idx", self.word_idx, 3)
        _check_width("amo_data", self.amo_data, 128)
        _check_width("amo_mask", self.amo_mask, 16)
        _check_width("amo_cmp", self.amo_cmp, 128)
        _check_width("store_data", self.store_data, 512)
        _check_width("store_mask", self.store_mask, 64)
        _check_width("is_spec_miss", self.is_spec_miss, 1)

        port0_only = {
            "pf_source": self.pf_source,
            "full_overwrite": self.full_overwrite,
            "word_idx": self.word_idx,
            "amo_data": self.amo_data,
            "amo_mask": self.amo_mask,
            "amo_cmp": self.amo_cmp,
            "store_data": self.store_data,
            "store_mask": self.store_mask,
        }
        if self.port != 0:
            used = [name for name, value in port0_only.items() if value != 0]
            if used:
                raise TransactionValidationError(
                    f"query port {self.port} has no fields {used}; only port 0 carries store/AMO payload"
                )
            if self.is_btot or self.occupy_way:
                # BtoT occupy_way/isBtoT exist on all ports; keep legal on any port.
                pass
        else:
            if self.is_spec_miss != 0:
                raise TransactionValidationError(
                    "query port 0 has no req_bits_isSpecMiss field; value must remain 0"
                )

    @classmethod
    def allowed_fields_for_port(cls, port: int) -> tuple[str, ...]:
        if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 3:
            raise TransactionValidationError(f"port must be 0..3, got {port!r}")
        if port == 0:
            return QUERY_COMMON_FIELDS + QUERY_PORT0_FIELDS
        return QUERY_COMMON_FIELDS + QUERY_OTHER_FIELDS

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "QueryRequest":
        """Construct from a producer mapping with strict port-specific fields.

        Required fields are port/source/cmd/addr/vaddr.  Unknown keys and
        fields that do not exist on the selected port are rejected even when
        their value would be zero; no missing field is silently defaulted.
        """
        if not isinstance(values, Mapping):
            raise TransactionValidationError(
                f"QueryRequest requires a mapping, got {type(values).__name__}"
            )
        keys = set(values)
        missing = sorted(set(QUERY_REQUIRED_FIELDS) - keys)
        if "port" in values:
            port = values["port"]
            if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 3:
                raise TransactionValidationError(f"port must be 0..3, got {port!r}")
            allowed = set(cls.allowed_fields_for_port(port))
        else:
            allowed = set(QUERY_COMMON_FIELDS + QUERY_PORT0_FIELDS + QUERY_OTHER_FIELDS)
        unknown = sorted(str(key) for key in keys - allowed)
        if unknown:
            raise TransactionValidationError(f"QueryRequest unknown field(s): {unknown}")
        if missing:
            raise TransactionValidationError(
                f"QueryRequest missing required field(s): {missing}"
            )
        return cls(**dict(values))

    def bundle_values(self, port: int | None = None) -> dict[str, int]:
        """Complete field mapping for the selected query_req bundle."""
        selected = self.port if port is None else port
        if selected != self.port:
            raise TransactionValidationError(
                f"request was built for port {self.port}, cannot bind to port {selected}"
            )
        values = {
            "valid": 0,
            "source": self.source,
            "cmd": self.cmd,
            "addr": self.addr,
            "vaddr": self.vaddr,
            "vaddr_alias": self.vaddr_alias,
            "vaddr_set": self.vaddr_set,
            "coh_state": self.coh_state,
            "request_id": self.request_id,
            "is_btot": self.is_btot,
            "occupy_way": self.occupy_way,
            "cancel": self.cancel,
        }
        if selected == 0:
            values.update(
                {
                    "pf_source": self.pf_source,
                    "full_overwrite": self.full_overwrite,
                    "word_idx": self.word_idx,
                    "amo_data": self.amo_data,
                    "amo_mask": self.amo_mask,
                    "amo_cmp": self.amo_cmp,
                    "store_data": self.store_data,
                    "store_mask": self.store_mask,
                }
            )
        else:
            values["is_spec_miss"] = self.is_spec_miss
        return values

    def payload_keys(self) -> tuple[str, ...]:
        return tuple(name for name in self.bundle_values() if name != "valid")


@dataclass(frozen=True)
class QueryAccept:
    """Accepted query snapshot captured on the accepting edge."""

    uid: int
    request: QueryRequest
    ready: int
    resp_id: int | None
    resp_handled: int | None
    tick: int
    snapshot: Mapping[str, int]

    @property
    def port(self) -> int:
        return self.request.port

    @property
    def resp_observable(self) -> bool:
        return self.resp_id is not None


@dataclass(frozen=True)
class QuerySnapshot:
    """Raw same-cycle snapshot from the query acceptance monitor."""

    port: int
    values: Mapping[str, int]


@dataclass(frozen=True)
class GrantBeat:
    """One L2 D-channel Grant/GrantData beat driven by the responder."""

    channel: int
    opcode: int
    param: int
    size: int
    source: int
    sink: int
    denied: int = 0
    data: int = 0
    corrupt: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.channel, bool) or self.channel not in (0, 1):
            raise TransactionValidationError(f"grant channel must be 0 or 1, got {self.channel!r}")
        _check_width("grant.opcode", self.opcode, 4)
        if self.opcode not in (GRANT_OPCODE, GRANT_DATA_OPCODE, CBO_ACK_OPCODE):
            raise TransactionValidationError(
                f"grant.opcode={self.opcode} is not Grant(4)/GrantData(5)/CBOAck(8)"
            )
        _check_width("grant.param", self.param, 2)
        _check_width("grant.size", self.size, 3)
        if self.size != 6:
            raise TransactionValidationError(
                f"grant.size={self.size}, expected 6 for a 64B line response"
            )
        _check_width("grant.source", self.source, 6)
        _check_width("grant.sink", self.sink, 10)
        _check_width("grant.denied", self.denied, 1)
        _check_width("grant.data", self.data, 256)
        _check_width("grant.corrupt", self.corrupt, 1)
        if self.opcode != GRANT_DATA_OPCODE and self.data != 0:
            raise TransactionValidationError(
                "Grant without data (opcode=4) and CBOAck (opcode=8) must carry data=0; "
                "use GrantData(5) for a data beat"
            )

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "GrantBeat":
        return _strict_from_mapping(cls, values)

    @property
    def has_data(self) -> bool:
        return self.opcode == GRANT_DATA_OPCODE

    def bundle_values(self) -> dict[str, int]:
        return {
            "valid": 0,
            "opcode": self.opcode,
            "param": self.param,
            "size": self.size,
            "source": self.source,
            "sink": self.sink,
            "denied": self.denied,
            "data": self.data,
            "corrupt": self.corrupt,
        }


@dataclass(frozen=True)
class MainPipeResponse:
    """MainPipe -> MissQueue release acknowledgement input."""

    miss_id: int
    ack_miss_queue: int = 1
    valid: int = 1

    def __post_init__(self) -> None:
        _check_width("miss_id", self.miss_id, 4)
        _check_width("ack_miss_queue", self.ack_miss_queue, 1)
        _check_width("valid", self.valid, 1)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "MainPipeResponse":
        return _strict_from_mapping(cls, values)

    def bundle_values(self) -> dict[str, int]:
        return {
            "valid": self.valid,
            "miss_id": self.miss_id,
            "ack_miss_queue": self.ack_miss_queue,
        }


@dataclass(frozen=True)
class S2Info:
    """MainPipe stage-2 info pulse input."""

    miss_id: int
    replay_to_mq: int = 0
    evict_btot_way: int = 0
    next_evict_way: int = 0

    def __post_init__(self) -> None:
        _check_width("miss_id", self.miss_id, 4)
        _check_width("replay_to_mq", self.replay_to_mq, 1)
        _check_width("evict_btot_way", self.evict_btot_way, 1)
        _check_width("next_evict_way", self.next_evict_way, 4)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "S2Info":
        return _strict_from_mapping(cls, values)

    def bundle_values(self) -> dict[str, int]:
        return {
            "valid": 1,
            "miss_id": self.miss_id,
            "replay_to_mq": self.replay_to_mq,
            "evict_btot_way": self.evict_btot_way,
            "next_evict_way": self.next_evict_way,
        }


@dataclass(frozen=True)
class S3Info:
    """MainPipe stage-3 info pulse input."""

    miss_id: int
    refill_resp: int = 1
    replay_to_mq: int = 0

    def __post_init__(self) -> None:
        _check_width("miss_id", self.miss_id, 4)
        _check_width("refill_resp", self.refill_resp, 1)
        _check_width("replay_to_mq", self.replay_to_mq, 1)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "S3Info":
        return _strict_from_mapping(cls, values)

    def bundle_values(self) -> dict[str, int]:
        return {
            "valid": 1,
            "miss_id": self.miss_id,
            "refill_resp": self.refill_resp,
            "replay_to_mq": self.replay_to_mq,
        }


@dataclass(frozen=True)
class CmoRequest:
    """CMO request transaction."""

    opcode: int
    address: int

    def __post_init__(self) -> None:
        _check_width("cmo.opcode", self.opcode, 3)
        if self.opcode not in (CMO_OPCODE_CLEAN, CMO_OPCODE_FLUSH, CMO_OPCODE_INVAL):
            raise TransactionValidationError(f"cmo.opcode must be clean/flush/inval (0..2), got {self.opcode}")
        _check_width("cmo.address", self.address, 64)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "CmoRequest":
        return _strict_from_mapping(cls, values)

    def bundle_values(self) -> dict[str, int]:
        return {"valid": 0, "opcode": self.opcode, "address": self.address}


@dataclass(frozen=True)
class ProbeRequest:
    """probe/replace block-address input pair."""

    kind: str
    addr: int
    vaddr: int

    def __post_init__(self) -> None:
        if self.kind not in ("probe", "replace"):
            raise TransactionValidationError(f"probe kind must be 'probe' or 'replace', got {self.kind!r}")
        _check_width("addr", self.addr, 48)
        _check_width("vaddr", self.vaddr, 50)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "ProbeRequest":
        return _strict_from_mapping(cls, values)

    def bundle_values(self) -> dict[str, int]:
        return {"addr": self.addr, "vaddr": self.vaddr}


@dataclass(frozen=True)
class StoreBlockRequest:
    """store_block_req input pair."""

    valid: int
    addr: int

    def __post_init__(self) -> None:
        _check_width("valid", self.valid, 1)
        _check_width("addr", self.addr, 48)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "StoreBlockRequest":
        return _strict_from_mapping(cls, values)

    def bundle_values(self) -> dict[str, int]:
        return {"valid": self.valid, "addr": self.addr}


MINIMAL_LEGAL_LOAD_ADDR = 0x1000
MINIMAL_LEGAL_LOAD_VADDR = 0x1000
MINIMAL_LEGAL_LOAD_REQUEST_ID = 7
MINIMAL_LEGAL_GRANT_SINK = 5


def make_minimal_load_request(
    *,
    port: int = 1,
    addr: int = MINIMAL_LEGAL_LOAD_ADDR,
    vaddr: int = MINIMAL_LEGAL_LOAD_VADDR,
    request_id: int = MINIMAL_LEGAL_LOAD_REQUEST_ID,
    cmd: int = 0,
    coh_state: int = 0,
    vaddr_alias: int = 0,
    vaddr_set: int = 0,
) -> QueryRequest:
    """Construct the minimal legal load miss used by basic API checks."""
    return QueryRequest(
        port=port,
        source=SOURCE_LOAD,
        cmd=cmd,
        addr=addr,
        vaddr=vaddr,
        vaddr_alias=vaddr_alias,
        vaddr_set=vaddr_set,
        coh_state=coh_state,
        request_id=request_id,
    )


def expected_acquire_fields(request: QueryRequest, *, expected_source: int) -> dict[str, int]:
    """Independent fixed/property expected Acquire fields for a non-AMO miss.

    Derived only from the accepted input request history and documented
    MissQueue/TileLink field rules; it never reads DUT outputs or copies RTL.
    Exact grow-permission `param` and `user_reqSource` encodings are not
    independently confirmed (inferred/open), so they are intentionally omitted
    here rather than guessed from DUT behavior.
    """
    _check_width("expected_source", expected_source, 4)
    if request.source == SOURCE_AMO:
        raise TransactionValidationError(
            "AMO Acquire opcode mapping is open/inferred; no independent fixed expectation"
        )
    opcode = (
        ACQUIRE_PERM_OPCODE
        if request.source == SOURCE_STORE and request.full_overwrite
        else ACQUIRE_BLOCK_OPCODE
    )
    return {
        "channel": (request.addr >> 6) & 1,
        "opcode": opcode,
        "size": 6,
        "address": request.addr,
        "source": expected_source,
        "user_alias": request.vaddr_alias,
        "user_vaddr": request.vaddr >> 6,
    }


def expected_install_fields(request: QueryRequest, *, miss_id: int) -> dict[str, int]:
    """Independent expected MainPipe install fields from the input request."""
    _check_width("miss_id", miss_id, 4)
    return {
        "miss_id": miss_id,
        "occupy_way": request.occupy_way,
        "source": request.source,
        "cmd": request.cmd,
        "vaddr": request.vaddr,
        "addr": request.addr,
        "word_idx": request.word_idx,
        "amo_data": request.amo_data,
        "amo_mask": request.amo_mask,
        "amo_cmp": request.amo_cmp,
        "pf_source": request.pf_source,
        "request_id": request.request_id,
    }


def expected_finish_fields(beat: GrantBeat) -> dict[str, int]:
    """Independent expected Finish channel/sink for one accepted grant beat."""
    return {"channel": beat.channel, "sink": beat.sink}


def snapshot_to_ints(sample: Any) -> dict[str, int]:
    """Convert a Toffee BundleValue/LogicValue sample to plain Python ints."""
    result: dict[str, int] = {}
    items = sample.items() if hasattr(sample, "items") else sample
    for name, value in items:
        if hasattr(value, "value"):
            result[name] = int(value.value)
        else:
            result[name] = int(value)
    return result
