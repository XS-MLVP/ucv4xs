"""Stable public transaction API for the ResponseUnit environment.

``ResponseUnitEnv.step`` drives one ``CycleInputs`` bundle through the
validated ``Bundle`` objects; this module adds the stable, test-facing API on
top of it.  Four distinct stages are represented by separate immutable
results:

``offer``
    The request was driven onto the DUT input channels on one rising edge.
    Offering is *not* acceptance: allocation has no ready/ack port
    (design P-09 / R-ALLOC-FULL) and stream inputs have no ready either.
``await_accept``
    The DUT consumed the request.  For an allocation a previously free slot
    now carries the request identity; for a stream input a previously valid
    slot matches ``reqID == txnID`` and the observable channel preconditions.
    Preconditions the DUT does not export (e.g. ``task_replSnp`` for
    ``rnRxdat`` or ``state_s_comp`` for ``rnRxrsp`` opcode 0x2) are reported as
    not observable instead of being assumed.
``await_response``
    The first ready/valid handshake on one output channel (``txrsp``,
    ``txdat`` or ``urgentRead``), captured at the contract edge together with
    the sampled width of every field in this build.  The first response is
    returned regardless of its value; there is no "wait until equal to
    expected" loop.
``await_completion``
    The accepted slot is observed released (``respInfo valid == 0``) for two
    consecutive snapshots after having been observed valid, within a bounded
    window.  Together with ``finish`` (obligation conservation) this closes
    the transaction.

Validation happens at request construction (``Request.build`` / ``env.request``):
unknown keys, missing required fields, wrong types and values outside the
specified bit width raise before any pin is touched.  Semantic opcode
encodings whose upstream contract is still OPEN (``chiOpcode``, ``opcode``,
``dataID[0]``, see design P-01 and FC-MATCH-UNIQUE) are validated for width
only and remain documented as open.

Independent expectations (``ExpectedRespInfo`` / ``ExpectedResponse``) are
derived from ``docs/spec/verification/response_unit.md`` and the request
payload only; they never read DUT outputs.  They keep specification precision
(e.g. the full 12-bit ``txnID``) while ``ResponseRecord`` records the width
actually sampled from the current build.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from .transactions import (
    DATA_WIDTH,
    TASK_WIDTHS,
    AllocS4,
    AllocS6,
    Bypass0,
    Bypass1,
    CycleInputs,
    OutputSnapshot,
    RnRxdat,
    RnRxrsp,
    SnRxdat,
    SnRxrsp,
    Task,
)

__all__ = [
    "Acceptance",
    "Completion",
    "CompletionTimeout",
    "ExpectedRespInfo",
    "ExpectedResponse",
    "IllegalValueError",
    "MissingFieldError",
    "OfferReceipt",
    "REQUEST_SCHEMAS",
    "RESPINFO_FIELD_SPECS",
    "RESPONSE_CHANNELS",
    "RESPONSE_FIELDS",
    "RESPONSE_FIELD_SPECS",
    "Request",
    "ResponseRecord",
    "ResponseTimeout",
    "TransactionValidationError",
    "UnknownFieldError",
    "classify_acceptance",
    "expected_respinfo_after_alloc",
    "expected_txdat",
    "expected_txrsp",
    "minimal_read_requests",
    "minimal_response_request",
    "txrsp_chi_opcode",
    "validate_request_fields",
]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


class TransactionValidationError(ValueError):
    """A transaction request is malformed (unknown/missing field or bad value)."""


class UnknownFieldError(TransactionValidationError):
    """A request, task or expected payload contains a key not in the schema."""


class MissingFieldError(TransactionValidationError):
    """A required request, task or expected field was not provided."""


class IllegalValueError(TransactionValidationError):
    """A provided value is not of the legal type/range for its field."""


def _validate_leaf(path: str, value: Any, width: int) -> int:
    if type(value) is not int:
        raise IllegalValueError(
            f"{path} must be int, got {type(value).__name__}"
        )
    if not 0 <= value < (1 << width):
        raise IllegalValueError(
            f"{path}={value!r} outside legal {width}-bit range "
            f"[0, {(1 << width) - 1}]"
        )
    return value


def _validate_group(
    path: str, value: Any, schema: Mapping[str, Any]
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise IllegalValueError(
            f"{path} must be a mapping, got {type(value).__name__}"
        )
    unknown = sorted(set(value) - set(schema))
    if unknown:
        raise UnknownFieldError(f"{path}: unknown field(s) {unknown}")
    missing = sorted(set(schema) - set(value))
    if missing:
        raise MissingFieldError(f"{path}: missing required field(s) {missing}")
    validated: dict[str, Any] = {}
    for name, spec in schema.items():
        child = f"{path}.{name}"
        if isinstance(spec, Mapping):
            validated[name] = _validate_group(child, value[name], spec)
        else:
            validated[name] = _validate_leaf(child, value[name], spec)
    return MappingProxyType(validated)


TASK_FIELDS: Mapping[str, int] = MappingProxyType(dict(TASK_WIDTHS))

REQUEST_SCHEMAS: Mapping[str, Mapping[str, Any]] = MappingProxyType(
    {
        "alloc_s4": MappingProxyType(
            {
                "state_w_datRsp": 1,
                "state_w_snpRsp": 1,
                "state_w_compack": 1,
                "state_w_comp": 1,
                "is_miss": 1,
                "task": TASK_FIELDS,
            }
        ),
        "alloc_s6": MappingProxyType(
            {
                "state_w_snpRsp": 1,
                "data_0": DATA_WIDTH,
                "data_1": DATA_WIDTH,
                "task": TASK_FIELDS,
            }
        ),
        "snRxdat": MappingProxyType(
            {"txnID": 12, "opcode": 7, "dataID": 2, "data": DATA_WIDTH}
        ),
        "snRxrsp": MappingProxyType({"txnID": 12, "opcode": 7}),
        "bypass0": MappingProxyType(
            {"txnID": 12, "opcode": 7, "data": DATA_WIDTH}
        ),
        "bypass1": MappingProxyType(
            {"txnID": 12, "opcode": 7, "dataID": 2, "data": DATA_WIDTH}
        ),
        "rnRxdat": MappingProxyType(
            {
                "txnID": 12,
                "opcode": 7,
                "resp": 3,
                "srcID": 11,
                "dataID": 2,
                "data": DATA_WIDTH,
            }
        ),
        "rnRxrsp": MappingProxyType(
            {"txnID": 12, "opcode": 7, "srcID": 11}
        ),
    }
)

RESPONSE_CHANNELS = ("txrsp", "txdat", "urgentRead")

RESPONSE_FIELD_SPECS: Mapping[str, Mapping[str, int]] = MappingProxyType(
    {
        "txrsp": MappingProxyType(
            {
                "valid": 1,
                "tgtID": 11,
                "srcID": 11,
                "txnID": 12,
                "dbID": 12,
                "chiOpcode": 7,
                "resp": 3,
                "fwdState": 3,
                "pCrdType": 4,
            }
        ),
        "txdat": MappingProxyType(
            {
                "valid": 1,
                "tgtID": 11,
                "srcID": 11,
                "txnID": 12,
                "homeNID": 11,
                "dbID": 12,
                "resp": 3,
                "fwdState": 3,
                "data_0": DATA_WIDTH,
                "data_1": DATA_WIDTH,
            }
        ),
        "urgentRead": MappingProxyType(
            {
                "valid": 1,
                "set": 13,
                "bank": 2,
                "tag": 27,
                "tgtID": 11,
                "srcID": 11,
                "txnID": 12,
                "pCrdType": 4,
            }
        ),
    }
)

RESPONSE_FIELDS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        channel: tuple(specs)
        for channel, specs in RESPONSE_FIELD_SPECS.items()
    }
)

RESPINFO_FIELD_SPECS: Mapping[str, int] = MappingProxyType(
    {
        "valid": 1,
        "set": 13,
        "tag": 27,
        "opcode": 7,
        "reqID": 12,
        "w_snpRsp": 1,
        "w_compdata": 1,
        "w_compack": 1,
        "is_miss": 1,
    }
)


def validate_request_fields(kind: str, fields: Mapping[str, Any]) -> Mapping[str, Any]:
    """Validate one request event against its schema.

    Rejects an unknown kind, unknown keys, missing required keys, non-integer
    values and values outside the specified bit width.  Returns an immutable
    copy of the validated fields.
    """
    if kind not in REQUEST_SCHEMAS:
        raise IllegalValueError(
            f"unknown request kind {kind!r}; expected one of "
            f"{sorted(REQUEST_SCHEMAS)}"
        )
    if not isinstance(fields, Mapping):
        raise IllegalValueError(
            f"request fields must be a mapping, got {type(fields).__name__}"
        )
    return _validate_group(kind, fields, REQUEST_SCHEMAS[kind])


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Request:
    """One strictly validated DUT input request event."""

    kind: str
    fields: Mapping[str, Any]

    @classmethod
    def build(cls, kind: str, **fields: Any) -> "Request":
        """Construct a request, raising on any unknown/missing/out-of-range field."""
        return cls(kind=kind, fields=validate_request_fields(kind, fields))

    @property
    def task(self) -> Mapping[str, int] | None:
        return self.fields.get("task")

    @property
    def identity(self) -> int:
        """Response-matching identity: ``reqID`` for alloc, ``txnID`` for streams."""
        if self.kind in ("alloc_s4", "alloc_s6"):
            return int(self.fields["task"]["reqID"])
        return int(self.fields["txnID"])

    def to_cycle_inputs(self) -> CycleInputs:
        """Translate the validated request into one cycle of input events."""
        fields = self.fields
        if self.kind == "alloc_s4":
            return CycleInputs(
                s4=AllocS4(
                    task=Task(**fields["task"]),
                    state_w_datRsp=fields["state_w_datRsp"],
                    state_w_snpRsp=fields["state_w_snpRsp"],
                    state_w_compack=fields["state_w_compack"],
                    state_w_comp=fields["state_w_comp"],
                    is_miss=fields["is_miss"],
                )
            )
        if self.kind == "alloc_s6":
            return CycleInputs(
                s6=AllocS6(
                    task=Task(**fields["task"]),
                    state_w_snpRsp=fields["state_w_snpRsp"],
                    data_0=fields["data_0"],
                    data_1=fields["data_1"],
                )
            )
        if self.kind == "snRxdat":
            return CycleInputs(
                snRxdat=SnRxdat(
                    txnID=fields["txnID"],
                    opcode=fields["opcode"],
                    dataID=fields["dataID"],
                    data=fields["data"],
                )
            )
        if self.kind == "snRxrsp":
            return CycleInputs(
                snRxrsp=SnRxrsp(
                    txnID=fields["txnID"],
                    opcode=fields["opcode"],
                )
            )
        if self.kind == "bypass0":
            return CycleInputs(
                bypass0=Bypass0(
                    txnID=fields["txnID"],
                    opcode=fields["opcode"],
                    data=fields["data"],
                )
            )
        if self.kind == "bypass1":
            return CycleInputs(
                bypass1=Bypass1(
                    txnID=fields["txnID"],
                    opcode=fields["opcode"],
                    dataID=fields["dataID"],
                    data=fields["data"],
                )
            )
        if self.kind == "rnRxdat":
            return CycleInputs(
                rnRxdat=RnRxdat(
                    txnID=fields["txnID"],
                    opcode=fields["opcode"],
                    resp=fields["resp"],
                    srcID=fields["srcID"],
                    dataID=fields["dataID"],
                    data=fields["data"],
                )
            )
        if self.kind == "rnRxrsp":
            return CycleInputs(
                rnRxrsp=RnRxrsp(
                    txnID=fields["txnID"],
                    opcode=fields["opcode"],
                    srcID=fields["srcID"],
                )
            )
        raise IllegalValueError(f"unsupported request kind {self.kind!r}")


# ---------------------------------------------------------------------------
# Stage results
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OfferReceipt:
    """Stage 1: the request inputs were driven for one rising edge."""

    request: Request
    cycle: int
    inputs: CycleInputs
    snapshot: OutputSnapshot


@dataclass(frozen=True)
class Acceptance:
    """Stage 2: observable evidence that the DUT consumed the offered request."""

    request: Request
    accepted: bool
    slot: int | None
    cycle: int
    snapshot: OutputSnapshot
    precondition_observable: bool
    reason: str


@dataclass(frozen=True)
class ResponseRecord:
    """Stage 3: the first handshake on one channel plus its sampled widths."""

    channel: str
    cycle: int
    payload: Any
    snapshot: OutputSnapshot
    sampled_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]
    width_gaps: tuple[tuple[str, int, int], ...]


@dataclass(frozen=True)
class Completion:
    """Stage 4: accepted slot(s) released and obligations settled."""

    completed: bool
    cycle: int
    snapshot: OutputSnapshot
    slots: tuple[int, ...]
    outstanding: tuple[str, ...]
    reason: str


class ResponseTimeout(AssertionError):
    """No ready/valid handshake on the requested channel within the bound."""


class CompletionTimeout(AssertionError):
    """An accepted slot was not observed released within the bound."""


# ---------------------------------------------------------------------------
# Acceptance classification
# ---------------------------------------------------------------------------


def _slot_matches_task(slot: Any, task: Mapping[str, int]) -> bool:
    return bool(
        slot.valid
        and slot.set == task["set"]
        and slot.tag == task["tag"]
        and slot.opcode == task["chiOpcode"]
        and slot.reqID == task["reqID"]
    )


def _lowest_valid_slot_by_reqid(snapshot: OutputSnapshot, txn_id: int) -> int | None:
    for index, slot in enumerate(snapshot.respinfo.slots):
        if slot.valid and slot.reqID == txn_id:
            return index
    return None


def classify_acceptance(
    request: Request, pre: OutputSnapshot, post: OutputSnapshot
) -> tuple[bool, int | None, bool, str]:
    """Classify whether ``request`` was observably consumed between two snapshots.

    Returns ``(accepted, slot, precondition_observable, reason)``.  ``pre`` is
    the snapshot captured on the offer edge (before its register effect) and
    ``post`` is the snapshot of the following edge.  The check uses only
    snapshot fields, never live pins.
    """
    kind = request.kind
    if kind in ("alloc_s4", "alloc_s6"):
        task = request.fields["task"]
        for index, slot in enumerate(post.respinfo.slots):
            if not slot.valid:
                continue
            if not _slot_matches_task(slot, task):
                continue
            pre_slot = pre.respinfo.slots[index]
            if pre_slot.valid:
                # an occupied slot cannot be overwritten by a new allocation
                continue
            return (
                True,
                index,
                True,
                f"slot {index} newly valid with task identity "
                f"{task['reqID']:#x}",
            )
        return (
            False,
            None,
            True,
            f"no previously free slot holds task identity "
            f"{task['reqID']:#x} after the offer",
        )

    txn_id = request.fields["txnID"]
    opcode = request.fields["opcode"]
    slot_index = _lowest_valid_slot_by_reqid(post, txn_id)
    if slot_index is None:
        return (
            False,
            None,
            True,
            f"no valid slot matches reqID==txnID {txn_id:#x}",
        )
    pre_slot = pre.respinfo.slots[slot_index]
    if not pre_slot.valid or pre_slot.reqID != txn_id:
        return (
            False,
            None,
            True,
            f"slot {slot_index} was not previously valid with reqID {txn_id:#x}",
        )

    if kind == "snRxdat":
        if opcode != 0x4:
            return (
                False,
                slot_index,
                True,
                f"snRxdat opcode {opcode:#x} is not 0x4; no spec-defined update",
            )
        return True, slot_index, True, "snRxdat matched a valid slot"
    if kind in ("bypass0", "bypass1"):
        if opcode != 0x4:
            return (
                False,
                slot_index,
                True,
                f"{kind} opcode {opcode:#x} is not 0x4; no spec-defined update",
            )
        return True, slot_index, True, f"{kind} matched a valid slot"
    if kind == "snRxrsp":
        if opcode not in (0x4, 0x5):
            return (
                False,
                slot_index,
                True,
                f"snRxrsp opcode {opcode:#x} is not 0x4/0x5; no spec-defined update",
            )
        return True, slot_index, True, "snRxrsp matched a valid slot"
    if kind == "rnRxdat":
        if opcode != 0x1:
            return (
                False,
                slot_index,
                True,
                f"rnRxdat opcode {opcode:#x} is not 0x1; no spec-defined update",
            )
        return (
            True,
            slot_index,
            False,
            "rnRxdat identity/opcode matched; precondition task_replSnp==0 "
            "is not exported by respInfo (design P-03)",
        )
    if kind == "rnRxrsp":
        if opcode == 0x1:
            if pre_slot.w_snpRsp != 0:
                return (
                    False,
                    slot_index,
                    True,
                    "rnRxrsp opcode 0x1 requires w_snpRsp==0 (observed 1)",
                )
            return (
                True,
                slot_index,
                True,
                "rnRxrsp opcode 0x1 matches slot with w_snpRsp==0",
            )
        if opcode == 0x2:
            if pre_slot.w_compdata != 1:
                return (
                    False,
                    slot_index,
                    True,
                    "rnRxrsp opcode 0x2 requires w_datRsp==1 (observed 0)",
                )
            if pre_slot.w_compack != 0:
                return (
                    False,
                    slot_index,
                    True,
                    "rnRxrsp opcode 0x2 requires w_compack==0 (observed 1)",
                )
            return (
                True,
                slot_index,
                False,
                "rnRxrsp opcode 0x2 observable preconditions matched; "
                "state_s_comp is not exported by respInfo (design P-02)",
            )
        return (
            False,
            slot_index,
            True,
            f"rnRxrsp opcode {opcode:#x} has no spec-defined update",
        )
    return False, slot_index, True, f"unsupported request kind {kind!r}"


# ---------------------------------------------------------------------------
# Independent expectations (spec precision, no DUT reads)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExpectedRespInfo:
    """Independent respInfo slot expectation at specification precision."""

    valid: int
    set: int
    tag: int
    opcode: int
    reqID: int
    w_snpRsp: int
    w_compdata: int
    w_compack: int
    is_miss: int
    source: str = (
        "verification spec FC-ALLOC-S4 / FC-ALLOC-S6 / FC-INFO-VIEW "
        "(inferred)"
    )

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in RESPINFO_FIELD_SPECS}


@dataclass(frozen=True)
class ExpectedResponse:
    """Independent output-channel expectation at specification precision."""

    channel: str
    fields: Mapping[str, int]
    source: str

    def __post_init__(self) -> None:
        if self.channel not in RESPONSE_FIELD_SPECS:
            raise IllegalValueError(
                f"unknown response channel {self.channel!r}"
            )
        schema = RESPONSE_FIELD_SPECS[self.channel]
        unknown = sorted(set(self.fields) - set(schema))
        if unknown:
            raise UnknownFieldError(
                f"expected.{self.channel}: unknown field(s) {unknown}"
            )
        missing = sorted(set(schema) - set(self.fields))
        if missing:
            raise MissingFieldError(
                f"expected.{self.channel}: missing field(s) {missing}"
            )
        validated = {
            name: _validate_leaf(
                f"expected.{self.channel}.{name}", self.fields[name], schema[name]
            )
            for name in schema
        }
        object.__setattr__(self, "fields", MappingProxyType(validated))


def expected_respinfo_after_alloc(request: Request) -> ExpectedRespInfo:
    """Derive the respInfo slot expectation of one allocation from the request.

    ``alloc_s4`` loads the four input state bits and ``is_miss`` verbatim
    (FC-ALLOC-S4).  ``alloc_s6`` forces ``w_datRsp=1``, ``w_compack=0`` and
    ``is_miss=0`` and keeps ``state_w_snpRsp`` from the input (FC-ALLOC-S6).
    Only the request fields are read; no DUT output is consulted.
    """
    if request.kind not in ("alloc_s4", "alloc_s6"):
        raise IllegalValueError(
            "expected_respinfo_after_alloc requires an alloc request, "
            f"got {request.kind!r}"
        )
    task = request.fields["task"]
    if request.kind == "alloc_s4":
        w_compdata = request.fields["state_w_datRsp"]
        w_compack = request.fields["state_w_compack"]
        is_miss = request.fields["is_miss"]
    else:
        w_compdata = 1
        w_compack = 0
        is_miss = 0
    return ExpectedRespInfo(
        valid=1,
        set=task["set"],
        tag=task["tag"],
        opcode=task["chiOpcode"],
        reqID=task["reqID"],
        w_snpRsp=request.fields["state_w_snpRsp"],
        w_compdata=w_compdata,
        w_compack=w_compack,
        is_miss=is_miss,
    )


def txrsp_chi_opcode(original_opcode: int, is_miss: int) -> int:
    """Evaluate the txrsp chiOpcode transform of the staged RTL.

    ``ResponseUnit.sv:8346-8349`` computes ``{6'h2, cond}`` where ``cond`` is
    ``orig in {0x1B, 0x17}`` or ``(orig == 0x42 and is_miss)``.  Since
    ``{6'h2, 1'b0}`` is ``7'h04`` and ``{6'h2, 1'b1}`` is ``7'h05``, the
    matching opcodes map to 7'h05 and every other non-read opcode to 7'h04.
    """
    cond = original_opcode in (0x1B, 0x17) or (
        original_opcode == 0x42 and int(is_miss) != 0
    )
    return 0x05 if cond else 0x04


def expected_txrsp(task: Mapping[str, int], *, is_miss: int = 0) -> ExpectedResponse:
    """Derive an independent txrsp expectation from the task fields.

    ``resp``/``fwdState``/``pCrdType``/identity fields are copied from the
    loaded task (FC-TX-RSP).  Error-response modification of ``task_resp`` is
    not modelled here; this builder covers transactions without an rnRxdat
    error response.
    """
    return ExpectedResponse(
        channel="txrsp",
        fields={
            "valid": 1,
            "tgtID": task["tgtID"],
            "srcID": task["srcID"],
            "txnID": task["txnID"],
            "dbID": task["dbID"],
            "chiOpcode": txrsp_chi_opcode(task["chiOpcode"], is_miss),
            "resp": task["resp"],
            "fwdState": task["fwdState"],
            "pCrdType": task["pCrdType"],
        },
        source=(
            "verification spec FC-TX-RSP / M-TXRSP-FIELDS / M-TXRSP-MAP "
            "(ResponseUnit.sv:7572-8136,8345-8349; inferred)"
        ),
    )


def expected_txdat(
    task: Mapping[str, int], *, data_0: int, data_1: int
) -> ExpectedResponse:
    """Derive an independent txdat expectation from the task and beat values."""
    return ExpectedResponse(
        channel="txdat",
        fields={
            "valid": 1,
            "tgtID": task["tgtID"],
            "srcID": task["srcID"],
            "txnID": task["txnID"],
            "homeNID": task["homeNID"],
            "dbID": task["dbID"],
            "resp": task["resp"],
            "fwdState": task["fwdState"],
            "data_0": data_0,
            "data_1": data_1,
        },
        source=(
            "verification spec FC-TX-DAT / M-TXDAT-FIELDS "
            "(ResponseUnit.sv:8137-8344,8350; inferred)"
        ),
    )


# ---------------------------------------------------------------------------
# Minimal legal transactions from the verification specification
# ---------------------------------------------------------------------------


def _minimal_task(
    txn_id: int,
    set_id: int,
    tag: int,
    chi_opcode: int,
    *,
    resp: int = 0b011,
    fwd_state: int = 0b101,
    pcrd_type: int = 0xA,
) -> dict[str, int]:
    """Complete, explicit 31-field task for the minimal API transactions.

    Every task field is specified; nothing is left to a silent default.  The
    non-exported fields carry small legal values so the request is a complete
    producer-shaped payload, while the independent expectations compare only
    fields the DUT actually exports (design P-03).
    """
    return {
        "set": set_id,
        "bank": 1,
        "tag": tag,
        "off": 0x12,
        "size": 3,
        "refillTask": 1,
        "bufID": 0xA,
        "reqID": txn_id,
        "replSnp": 0,
        "snpVec_0": 1,
        "tgtID": 0x111,
        "srcID": 0x222,
        "txnID": txn_id,
        "homeNID": 0x333,
        "dbID": 0x444,
        "fwdNID": 0x555,
        "fwdTxnID": 0x666,
        "chiOpcode": chi_opcode,
        "resp": resp,
        "fwdState": fwd_state,
        "pCrdType": pcrd_type,
        "retToSrc": 0,
        "doNotGoToSD": 0,
        "expCompAck": 1,
        "allowRetry": 0,
        "order": 2,
        "memAttr_allocate": 1,
        "memAttr_cacheable": 1,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
    }


def minimal_response_request(
    *,
    txn_id: int = 0x833,
    set_id: int = 0x123,
    tag: int = 0x456,
    chi_opcode: int = 0x00,
    is_miss: int = 0,
    resp: int = 0b011,
    fwd_state: int = 0b101,
    pcrd_type: int = 0xA,
) -> Request:
    """T-MIN-WRITE: the minimal legal complete txrsp transaction.

    One s4 allocation pre-sets the four input state bits so the non-read slot
    is txrsp eligible on the next snapshot; the ready handshake sets
    ``s_comp`` and the six state bits close ``will_free`` to release the slot.
    """
    if chi_opcode in (0x07, 0x26):
        raise IllegalValueError(
            f"chiOpcode {chi_opcode:#x} is a read opcode and is not txrsp "
            "eligible; use minimal_read_requests()"
        )
    return Request.build(
        "alloc_s4",
        state_w_datRsp=1,
        state_w_snpRsp=1,
        state_w_compack=1,
        state_w_comp=1,
        is_miss=is_miss,
        task=_minimal_task(
            txn_id,
            set_id,
            tag,
            chi_opcode,
            resp=resp,
            fwd_state=fwd_state,
            pcrd_type=pcrd_type,
        ),
    )


def minimal_read_requests(
    *,
    txn_id: int = 0x833,
    set_id: int = 0x123,
    tag: int = 0x456,
    data_0: int = 0xD00D,
    resp: int = 0b011,
    fwd_state: int = 0b101,
    pcrd_type: int = 0xA,
) -> tuple[Request, Request]:
    """T-MIN-READ: minimal legal complete txdat transaction.

    The s4 read allocation (chiOpcode 0x7) presets ``w_snpRsp``/``w_comp``/
    ``w_compack`` and keeps ``w_datRsp=0``; ``bypassData_0`` then writes
    ``data_0`` and sets ``w_datRsp=1``.  The txdat handshake sets ``s_comp``
    and all six state bits close ``will_free``.  ``data_1`` keeps the
    reset-cleared value 0 (FC-RESET; stale-data risk R-S4-STALE-DATA).
    """
    alloc = Request.build(
        "alloc_s4",
        state_w_datRsp=0,
        state_w_snpRsp=1,
        state_w_compack=1,
        state_w_comp=1,
        is_miss=0,
        task=_minimal_task(
            txn_id,
            set_id,
            tag,
            0x07,
            resp=resp,
            fwd_state=fwd_state,
            pcrd_type=pcrd_type,
        ),
    )
    data = Request.build("bypass0", txnID=txn_id, opcode=0x4, data=data_0)
    return alloc, data
