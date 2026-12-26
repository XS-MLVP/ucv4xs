"""Stable transaction API types, legal-domain validation and minimal criteria.

Basis: this project runs in derive mode with no owner-signed independent
specification.  Every rule in this module is inferred/open from
ut_project/docs/spec/design/LoadUnitS3.md and
ut_project/docs/spec/verification/LoadUnitS3.md.  Nothing here reads a DUT
output to construct an expected value, and facility self-checks using this API
are never DUT functional credit.

Semantics exposed by the environment:
* request:   a complete, validated set of input transactions for one cycle;
* issue:     validate + drive inputs + capture/compare combinational snapshot;
* accept:    advance the one owned Execution to the rising edge, capture the
             edge snapshot and apply completion-obligation checks;
* response / complete: return the accepted transaction's typed response and
             resolve its API ledger entry;
* finish:    verify that no issued transaction is unresolved and that every
             registered completion obligation is settled (no auto-response).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

from .bundle import (
    ClockOwnershipError,
    IllegalDriveError,
    PortSpec,
    ValueRangeError,
)


class TransactionError(ValueError):
    """Base error for transaction API validation or protocol misuse."""


class UnknownTransactionFieldError(TransactionError):
    """A transaction referenced an unknown channel or field."""


class MissingTransactionFieldError(TransactionError):
    """A required transaction field was absent; never silently zero-filled."""


class IllegalInputDomainError(TransactionError):
    """Input violates the inferred producer legal-domain contract."""


class TransactionProtocolError(RuntimeError):
    """API protocol misuse (e.g. response before accept, unresolved finish)."""


LEGAL_DOMAIN_BASIS = (
    "inferred/open: derived from ut_project/docs/spec/design/LoadUnitS3.md and "
    "ut_project/docs/spec/verification/LoadUnitS3.md; no owner-signed independent "
    "specification is available in derive mode"
)

OPEN_LEGAL_DOMAIN_RESIDUALS: tuple[str, ...] = (
    "OBS-15: accessType_instrType prefetch encoding is unconfirmed; prefetch pipeIn "
    "transactions cannot be accepted or rejected as legal/illegal by this layer.",
    "OBS-13: unalignConcat exports no robIdx/lqIdx; head/tail identity consistency "
    "cannot be validated by this environment and remains inferred/open.",
    "OBS-12: rrBankConflictFastReplayGrant requires rrBankConflictFastReplay=1 only "
    "as an inferred producer rule (the DUT has no assertion); owner confirmation is open.",
    "OBS-14: pipeOutBits has no reset value; expected comparison before the first "
    "pipeIn_valid capture is intentionally undefined.",
    "CONFLICT-1: trigger==1 in s3Exception is an open doc/RTL conflict; trigger is "
    "not used to accept/reject transaction legality.",
    "CONFLICT-SPECIAL: specialModeRequest/specialModeEligible is an open doc/RTL "
    "conflict and is excluded from compared expectations.",
)


@dataclass(frozen=True, slots=True)
class TransactionIdentity:
    """Identity tuple bound to a pipeIn transaction (matches checker identity)."""

    rob_idx_flag: int
    rob_idx_value: int
    rob_idx_is_former: int
    entrance: int
    vaddr: int

    def as_tuple(self) -> tuple[int, int, int, int, int]:
        return (
            self.rob_idx_flag,
            self.rob_idx_value,
            self.rob_idx_is_former,
            self.entrance,
            self.vaddr,
        )

    @classmethod
    def from_port_values(cls, inputs: Mapping[str, int]) -> "TransactionIdentity":
        required = (
            "io_pipeIn_bits_uop_robIdx_flag",
            "io_pipeIn_bits_uop_robIdx_value",
            "io_pipeIn_bits_uop_robIdx_isFormer",
            "io_pipeIn_bits_entrance",
            "io_pipeIn_bits_vaddr",
        )
        missing = [name for name in required if name not in inputs]
        if missing:
            raise MissingTransactionFieldError(
                "identity fields missing from request: " + ", ".join(missing)
            )
        return cls(
            rob_idx_flag=int(inputs["io_pipeIn_bits_uop_robIdx_flag"]),
            rob_idx_value=int(inputs["io_pipeIn_bits_uop_robIdx_value"]),
            rob_idx_is_former=int(inputs["io_pipeIn_bits_uop_robIdx_isFormer"]),
            entrance=int(inputs["io_pipeIn_bits_entrance"]),
            vaddr=int(inputs["io_pipeIn_bits_vaddr"]),
        )

    @classmethod
    def coerce(cls, value: Any) -> "TransactionIdentity | None":
        if value is None or isinstance(value, cls):
            return value
        if isinstance(value, Mapping):
            keys = {
                "rob_idx_flag",
                "rob_idx_value",
                "rob_idx_is_former",
                "entrance",
                "vaddr",
            }
            unknown = set(value) - keys
            missing = keys - set(value)
            if unknown:
                raise UnknownTransactionFieldError(
                    "unknown identity fields: " + ", ".join(sorted(map(str, unknown)))
                )
            if missing:
                raise MissingTransactionFieldError(
                    "missing identity fields: " + ", ".join(sorted(missing))
                )
            return cls(
                rob_idx_flag=int(value["rob_idx_flag"]),
                rob_idx_value=int(value["rob_idx_value"]),
                rob_idx_is_former=int(value["rob_idx_is_former"]),
                entrance=int(value["entrance"]),
                vaddr=int(value["vaddr"]),
            )
        raise TransactionError(
            f"identity must be TransactionIdentity or mapping, got {type(value).__name__}"
        )


@dataclass(frozen=True)
class LoadUnitS3Request:
    """One complete validated input transaction (all drivable ports explicit)."""

    inputs: Mapping[str, int]
    source: str = "constructed"
    declared_identity: TransactionIdentity | None = None

    def identity(self) -> TransactionIdentity:
        return TransactionIdentity.from_port_values(self.inputs)

    @property
    def pipe_in_valid(self) -> int:
        return int(self.inputs["io_pipeIn_valid"])


@dataclass(frozen=True)
class IndependentExpectation:
    """Hand-derived fixed/property criteria independent of DUT outputs.

    comb       - fixed expected values for same-cycle outputs;
    pipe_out_valid - expected registered io_pipeOut_valid at the edge;
    pipe_out   - fixed expected payload fields for registered pipeOut (when valid).
    """

    name: str
    scenario: str
    basis: str
    comb: Mapping[str, int]
    pipe_out_valid: int
    pipe_out: Mapping[str, int]
    open_residuals: tuple[str, ...]


@dataclass(frozen=True)
class IssuedTransaction:
    uid: int
    request: LoadUnitS3Request
    identity: TransactionIdentity | None
    comb: Any
    offered: bool
    pipe_in_offered: bool
    fast_replay_offered: bool
    fast_replay_accepted: bool
    state: str = "issued"

    @property
    def comb_outputs(self) -> Mapping[str, Any]:
        return self.comb.outputs


@dataclass(frozen=True)
class AcceptedTransaction:
    uid: int
    request: LoadUnitS3Request
    identity: TransactionIdentity | None
    comb: Any
    edge: Any
    offered: bool
    pipe_in_offered: bool
    accepted: bool
    completed: bool
    cancelled: bool
    idle_cycle: bool
    expected_pipe_out_valid: int
    pipe_out_valid: int
    fast_replay_offered: bool
    fast_replay_accepted: bool
    derived: Mapping[str, int]
    state: str = "accepted"

    @property
    def comb_outputs(self) -> Mapping[str, Any]:
        return self.comb.outputs

    @property
    def edge_outputs(self) -> Mapping[str, Any]:
        return self.edge.outputs


@dataclass(frozen=True)
class TransactionResponse:
    uid: int
    request: LoadUnitS3Request
    identity: TransactionIdentity | None
    accepted: bool
    offered: bool
    pipe_in_offered: bool
    completed: bool
    cancelled: bool
    idle_cycle: bool
    pipe_out_valid: int
    pipe_out: Mapping[str, Any]
    comb_outputs: Mapping[str, Any]
    edge_outputs: Mapping[str, Any]
    comb: Any
    edge: Any
    fast_replay_offered: bool
    fast_replay_accepted: bool
    state: str

    def comb_output(self, name: str) -> Any:
        return self.comb_outputs[name]

    def pipe_out_field(self, name: str) -> Any:
        return self.pipe_out[name]


@dataclass
class ApiTransactionLedger:
    """API-level handle accounting (separate from checker pipeOut obligations)."""

    offered: int = 0
    accepted: int = 0
    completed: int = 0
    cancelled: int = 0
    idle: int = 0
    active: dict[int, str] = field(default_factory=dict)

    def record_issue(self, uid: int) -> None:
        self.offered += 1
        self.active[uid] = "issued"

    def record_accept(self, uid: int) -> None:
        if uid not in self.active:
            raise TransactionProtocolError(f"unknown or closed transaction uid {uid}")
        self.accepted += 1
        self.active[uid] = "accepted"

    def record_response(
        self,
        uid: int,
        *,
        completed: bool,
        cancelled: bool,
        idle_cycle: bool,
    ) -> None:
        if uid not in self.active:
            raise TransactionProtocolError(f"transaction uid {uid} was already resolved or unknown")
        self.active.pop(uid)
        if completed:
            self.completed += 1
        elif cancelled:
            self.cancelled += 1
        elif idle_cycle:
            self.idle += 1
        else:
            raise TransactionProtocolError(
                f"transaction uid {uid} has no terminal outcome"
            )

    def outstanding(self) -> int:
        return len(self.active)

    def finish(self) -> None:
        if self.active:
            detail = ", ".join(f"{uid}:{state}" for uid, state in sorted(self.active.items()))
            raise TransactionProtocolError(
                f"unresolved API transactions at finish (no auto-response): {detail}"
            )

    def counters(self) -> dict[str, int]:
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "completed": self.completed,
            "cancelled": self.cancelled,
            "idle": self.idle,
            "outstanding": self.outstanding(),
        }


_CHANNEL_ALIASES: Mapping[str, str] = {
    "pipe_in": "pipeIn",
    "pipeIn": "pipeIn",
    "redirect": "redirect",
    "unalign_concat": "unalignConcat",
    "unalignConcat": "unalignConcat",
    "dcache": "dcache",
    "csr_ctrl": "csrCtrl",
    "csrCtrl": "csrCtrl",
    "rar_nuke": "rarNukeQueryResp",
    "rar_nuke_query_resp": "rarNukeQueryResp",
    "rarNukeQueryResp": "rarNukeQueryResp",
    "fast_replay": "fastReplay",
    "fastReplay": "fastReplay",
}

_SCALAR_ALIASES: Mapping[str, str] = {
    "reset": "reset",
    "unalign_tail_valid": "io_unalignTailValid",
    "fast_replay_ready": "io_fastReplay_ready",
}

_PIPE_IN_IDENTITY_KEYS = (
    "entrance",
    "uop_robIdx_flag",
    "uop_robIdx_value",
    "uop_robIdx_isFormer",
    "vaddr",
)
_REDIRECT_IDENTITY_KEYS = ("level", "robIdx_flag", "robIdx_value", "robIdx_isFormer")
_RAR_NUKE_REQUIRED_KEYS = ("nuke",)


class RequestSchema:
    """Builds and validates complete LoadUnitS3Request instances from a bundle."""

    def __init__(self, bundle: Any) -> None:
        self.bundle = bundle
        self.specs: Mapping[str, PortSpec] = bundle.spec_by_name
        self.drivable_ports: tuple[str, ...] = tuple(bundle.drivable_input_ports)
        self.output_ports: tuple[str, ...] = tuple(bundle.output_ports)
        self.channel_fields: dict[str, dict[str, str]] = {}
        self.channel_aliases: dict[str, dict[str, str]] = {}
        covered: set[str] = set()
        for name in self.drivable_ports:
            spec = self.specs[name]
            if spec.channel == "clock_reset":
                continue
            key = spec.path[-1]
            fields = self.channel_fields.setdefault(spec.channel, {})
            if key in fields:
                raise TransactionError(
                    f"duplicate channel field key {spec.channel}.{key} for {name} and {fields[key]}"
                )
            fields[key] = name
            covered.add(name)
        for alias, channel in _CHANNEL_ALIASES.items():
            if channel not in self.channel_fields:
                continue
            lookup: dict[str, str] = {}
            for key in self.channel_fields[channel]:
                lookup[key] = key
                if key and key[0].isupper():
                    lowered = key[0].lower() + key[1:]
                    lookup.setdefault(lowered, key)
            self.channel_aliases[alias] = lookup
        for alias, port in _SCALAR_ALIASES.items():
            if port not in self.specs or port not in self.drivable_ports:
                raise TransactionError(f"scalar alias {alias!r} maps to unknown port {port!r}")
            covered.add(port)
        missing = [name for name in self.drivable_ports if name not in covered]
        if missing:
            raise TransactionError(
                "drivable input ports not covered by transaction channels: "
                + ", ".join(missing)
            )

    def zero_port_values(self) -> dict[str, int]:
        """Explicit complete zero template; all fields are present, none omitted."""
        return {name: 0 for name in self.drivable_ports}

    def validate_value(self, port: str, value: Any) -> int:
        spec = self.specs[port]
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise ValueRangeError(
                f"transaction value for {port} must be an integer, got {type(value).__name__}"
            )
        if value < 0 or value >= (1 << spec.width):
            raise ValueRangeError(
                f"transaction value {value} for {port} does not fit {spec.width} bits"
            )
        return value

    def resolve_channel_delta(
        self,
        channel_name: str,
        delta: Mapping[str, Any],
    ) -> dict[str, int]:
        if channel_name not in _CHANNEL_ALIASES:
            raise UnknownTransactionFieldError(
                f"unknown transaction channel {channel_name!r}; "
                f"known channels: {sorted(set(_CHANNEL_ALIASES.values()))}"
            )
        channel = _CHANNEL_ALIASES[channel_name]
        if not isinstance(delta, Mapping):
            raise TransactionError(
                f"channel {channel_name!r} requires a mapping of field names to values"
            )
        lookup = self.channel_aliases.get(channel_name) or self.channel_aliases.get(channel)
        if lookup is None:
            raise UnknownTransactionFieldError(f"channel {channel!r} has no input fields")
        assigned: dict[str, int] = {}
        seen_ports: set[str] = set()
        for key, raw_value in delta.items():
            if not isinstance(key, str) or key not in lookup:
                raise UnknownTransactionFieldError(
                    f"unknown field {key!r} in channel {channel_name!r}; "
                    f"known fields: {sorted(self.channel_fields[channel])}"
                )
            canonical = lookup[key]
            port = self.channel_fields[channel][canonical]
            if port in seen_ports:
                raise TransactionProtocolError(
                    f"field {channel_name}.{key} maps to port {port} specified more than once"
                )
            seen_ports.add(port)
            assigned[port] = self.validate_value(port, raw_value)
        return assigned

    def build_from_channels(
        self,
        base_values: Mapping[str, int] | None,
        channels: Mapping[str, Any],
        *,
        source: str = "env.request",
        declared_identity: TransactionIdentity | None = None,
        check_domain: bool = True,
        require_active_identity: bool = True,
    ) -> LoadUnitS3Request:
        if base_values is None:
            full = self.zero_port_values()
        else:
            if not isinstance(base_values, Mapping):
                raise TransactionError("base_values must be a mapping")
            missing_base = [p for p in self.drivable_ports if p not in base_values]
            if missing_base:
                raise MissingTransactionFieldError(
                    "base transaction is missing fields: " + ", ".join(missing_base)
                )
            full = {p: self.validate_value(p, base_values[p]) for p in self.drivable_ports}
        assigned: set[str] = set()
        for name, value in channels.items():
            if name in _SCALAR_ALIASES:
                port = _SCALAR_ALIASES[name]
                if port in assigned:
                    raise TransactionProtocolError(f"port {port} specified more than once")
                full[port] = self.validate_value(port, value)
                assigned.add(port)
                continue
            if name not in _CHANNEL_ALIASES:
                raise UnknownTransactionFieldError(
                    f"unknown transaction channel {name!r}; known channels: "
                    f"{sorted(set(_CHANNEL_ALIASES.values()))} + scalars "
                    f"{sorted(_SCALAR_ALIASES)}"
                )
            if not isinstance(value, Mapping):
                raise TransactionError(
                    f"channel {name!r} requires a mapping of field names to values"
                )
            delta = self.resolve_channel_delta(name, value)
            provided_keys = set(value.keys())
            channel = _CHANNEL_ALIASES[name]
            for port, val in delta.items():
                if port in assigned:
                    raise TransactionProtocolError(f"port {port} specified more than once")
                full[port] = val
                assigned.add(port)
            if require_active_identity:
                self._require_active_channel_identity(channel, full, provided_keys)
        return self.from_port_mapping(
            full,
            source=source,
            declared_identity=declared_identity,
            check_domain=check_domain,
        )

    def _require_active_channel_identity(
        self,
        channel: str,
        full: Mapping[str, int],
        provided_keys: set[str],
    ) -> None:
        if channel == "pipeIn" and full.get("io_pipeIn_valid", 0) == 1:
            missing = [k for k in _PIPE_IN_IDENTITY_KEYS if k not in provided_keys]
            if missing:
                raise MissingTransactionFieldError(
                    "pipe_in with valid=1 is missing identity fields: " + ", ".join(missing)
                )
        if channel == "redirect" and full.get("io_redirect_valid", 0) == 1:
            missing = [k for k in _REDIRECT_IDENTITY_KEYS if k not in provided_keys]
            if missing:
                raise MissingTransactionFieldError(
                    "redirect with valid=1 is missing identity fields: " + ", ".join(missing)
                )
        if channel == "rarNukeQueryResp" and full.get("io_rarNukeQueryResp_valid", 0) == 1:
            missing = [k for k in _RAR_NUKE_REQUIRED_KEYS if k not in provided_keys]
            if missing:
                raise MissingTransactionFieldError(
                    "rar_nuke with valid=1 is missing fields: " + ", ".join(missing)
                )

    def from_port_mapping(
        self,
        values: Mapping[str, Any],
        *,
        source: str = "from_port_mapping",
        declared_identity: TransactionIdentity | None = None,
        check_domain: bool = True,
    ) -> LoadUnitS3Request:
        if not isinstance(values, Mapping):
            raise TransactionError("complete input transaction must be a mapping")
        outputs = set(self.output_ports)
        unknown: list[str] = []
        for key in values:
            if key == "clock":
                raise ClockOwnershipError(
                    "clock is owned by XClock/Execution backend and cannot be in a request"
                )
            if key in outputs:
                raise IllegalDriveError(f"cannot drive DUT output port {key} in a request")
            if key not in self.drivable_ports:
                unknown.append(str(key))
        if unknown:
            raise UnknownTransactionFieldError(
                "unknown transaction fields: " + ", ".join(sorted(unknown))
            )
        missing = [port for port in self.drivable_ports if port not in values]
        if missing:
            raise MissingTransactionFieldError(
                "complete input transaction is missing fields: " + ", ".join(missing)
            )
        full = {port: self.validate_value(port, values[port]) for port in self.drivable_ports}
        if check_domain:
            validate_legal_domain(full)
        declared = TransactionIdentity.coerce(declared_identity)
        if declared is not None:
            computed = TransactionIdentity.from_port_values(full)
            if computed != declared:
                raise IllegalInputDomainError(
                    "declared transaction identity "
                    f"{declared} does not match input identity {computed}"
                )
        return LoadUnitS3Request(
            inputs=MappingProxyType(full),
            source=source,
            declared_identity=declared,
        )


def validate_legal_domain(inputs: Mapping[str, int]) -> None:
    """Validate the inferred/open producer legal-domain rules we can check.

    Unknown field values and width/range checks are handled by RequestSchema and
    LoadUnitS3Bundle.  This function checks only cross-field producer rules whose
    basis is recorded in LEGAL_DOMAIN_BASIS; unresolved rules stay in
    OPEN_LEGAL_DOMAIN_RESIDUALS and are not silently rejected or accepted.
    """
    grant = inputs.get("io_pipeIn_bits_rrBankConflictFastReplayGrant")
    marker = inputs.get("io_pipeIn_bits_rrBankConflictFastReplay")
    if grant is None or marker is None:
        raise MissingTransactionFieldError(
            "legal-domain check requires io_pipeIn_bits_rrBankConflictFastReplayGrant "
            "and io_pipeIn_bits_rrBankConflictFastReplay"
        )
    if int(grant) == 1 and int(marker) == 0:
        raise IllegalInputDomainError(
            "rrBankConflictFastReplayGrant=1 with rrBankConflictFastReplay=0 is outside "
            "the inferred producer legal domain (S3-LQ-VALID/S3-REPLAY-ACCEPT; OBS-12; "
            "basis=inferred/open; DUT exports no assertion)"
        )


# ---------------------------------------------------------------------------
# Minimal legal transactions and hand-derived independent criteria
# ---------------------------------------------------------------------------

MINIMAL_WRITEBACK_PIPE_IN: Mapping[str, int] = MappingProxyType(
    {
        "valid": 1,
        "entrance": 0x05,
        "accessType_instrType": 0b001,
        "uop_robIdx_flag": 1,
        "uop_robIdx_value": 0x34,
        "uop_robIdx_isFormer": 0,
        "vaddr": 0x1234,
        "fullva": 0x5678,
        "mask": 0x00F0,
        "paddr": 0x0020,
        "size": 0b010,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
        "uop_fpWen": 1,
        "uop_v0Wen": 1,
        "uop_pdest": 0xA5,
    }
)

_MINIMAL_WRITEBACK_COMB: Mapping[str, int] = MappingProxyType(
    {
        "io_ldout_toRob_valid": 1,
        "io_vldout_toRob_valid": 0,
        "io_ldout_toRob_bits_robIdx_flag": 1,
        "io_ldout_toRob_bits_robIdx_value": 0x34,
        "io_ldout_toRob_bits_robIdx_isFormer": 0,
        "io_ldout_toRob_bits_debugInfo_isMMIO": 0,
        "io_ldout_toRob_bits_debugInfo_isNCIO": 0,
        "io_ldout_toRob_bits_trigger": 0,
        "io_ldout_toRob_bits_exceptionVec_5": 0,
        "io_ldout_toRob_bits_exceptionVec_19": 0,
        "io_ldout_toIntRf_valid": 1,
        "io_ldout_toIntRf_bits_pdest": 0xA5,
        "io_ldout_toFpRf_valid": 1,
        "io_ldout_toFpRf_bits_pdest": 0xA5,
        "io_vldout_toVecRf_valid": 0,
        "io_vldout_toV0Rf_valid": 1,
        "io_vldS3WakeUp_wen": 0,
        "io_vldS3WakeUp_pdest": 0x25,
        "io_vldout_pdest": 0xA5,
        "io_lqWrite_valid": 1,
        "io_lqWrite_bits_vaddr": 0x1234,
        "io_lqWrite_bits_mask": 0x00F0,
        "io_lqWrite_bits_paddr": 0x0020,
        "io_lqWrite_bits_fullva": 0x5678,
        "io_lqWrite_bits_gpaddr": 0,
        "io_lqWrite_bits_isHyper": 0,
        "io_lqWrite_bits_isvec": 0,
        "io_lqWrite_bits_alignedType": 0b010,
        "io_lqWrite_bits_memBackTypeMM": 1,
        "io_lqWrite_bits_uop_pdest": 0xA5,
        "io_lqWrite_bits_uop_rfWen": 1,
        "io_lqWrite_bits_uop_fpWen": 1,
        "io_lqWrite_bits_uop_vecWen": 0,
        "io_lqWrite_bits_uop_v0Wen": 1,
        "io_lqWrite_bits_uop_robIdx_value": 0x34,
        "io_lqWrite_bits_updateAddrValid": 1,
        "io_lqWrite_bits_isLoadReplay": 0,
        "io_lqWrite_bits_rep_info_last_beat": 1,
        "io_lqWrite_bits_rep_info_need_rep": 0,
        "io_lqWrite_bits_rep_info_cause_0": 0,
        "io_lqWrite_bits_rep_info_cause_7": 0,
        "io_lqWrite_bits_rep_info_cause_12": 0,
        "io_lqWrite_bits_rep_info_rep_from_unalign_head": 0,
        "io_fastReplay_valid": 0,
        "io_revokeLastCycle": 0,
        "io_revokeLastLastCycle": 0,
        "io_rollback_valid": 0,
        "io_exceptionInfo_valid": 1,
        "io_exceptionInfo_bits_robIdx_flag": 1,
        "io_exceptionInfo_bits_robIdx_value": 0x34,
        "io_exceptionInfo_bits_robIdx_isFormer": 0,
        "io_exceptionInfo_bits_vaddr": 0x5678,
        "io_exceptionInfo_bits_vaNeedExt": 0,
        "io_exceptionInfo_bits_isHyper": 0,
        "io_exceptionInfo_bits_gpaddr": 0,
        "io_cancel": 0,
    }
)

_MINIMAL_PIPEOUT_COMB: Mapping[str, int] = MappingProxyType(
    {
        "io_ldout_toRob_valid": 0,
        "io_vldout_toRob_valid": 0,
        "io_ldout_toIntRf_valid": 0,
        "io_ldout_toFpRf_valid": 0,
        "io_vldout_toVecRf_valid": 0,
        "io_vldout_toV0Rf_valid": 0,
        "io_vldS3WakeUp_wen": 0,
        "io_lqWrite_valid": 0,
        "io_lqWrite_bits_updateAddrValid": 0,
        "io_fastReplay_valid": 0,
        "io_revokeLastCycle": 0,
        "io_revokeLastLastCycle": 0,
        "io_rollback_valid": 0,
        "io_exceptionInfo_valid": 0,
        "io_cancel": 1,
    }
)

_MINIMAL_PIPEOUT_PAYLOAD: Mapping[str, int] = MappingProxyType(
    {
        "io_pipeOut_bits_entrance": 0x05,
        "io_pipeOut_bits_uop_exceptionVec_5": 0,
        "io_pipeOut_bits_uop_exceptionVec_19": 0,
        "io_pipeOut_bits_uop_exceptionVec_23": 0,
        "io_pipeOut_bits_uop_trigger": 0,
        "io_pipeOut_bits_vaddr": 0x1234,
        "io_pipeOut_bits_fullva": 0x5678,
        "io_pipeOut_bits_mask": 0x00F0,
        "io_pipeOut_bits_paddr": 0x0020,
        "io_pipeOut_bits_gpaddr": 0,
        "io_pipeOut_bits_tlbException_vaNeedExt": 0,
        "io_pipeOut_bits_isForVSnonLeafPTE": 0,
        "io_pipeOut_bits_mshrId": 0,
        "io_pipeOut_bits_replayQueueIdx": 0,
        "io_pipeOut_bits_cause_0": 0,
        "io_pipeOut_bits_cause_5": 0,
        "io_pipeOut_bits_causeOrR": 0,
        "io_pipeOut_bits_specialModeReplay": 0,
        "io_pipeOut_bits_handledByMSHR": 0,
        "io_pipeOut_bits_tlbId": 0,
        "io_pipeOut_bits_tlbFull": 0,
        "io_pipeOut_bits_matchInvalid": 0,
        "io_pipeOut_bits_shouldWakeup": 1,
        "io_pipeOut_bits_hasException": 0,
        "io_pipeOut_bits_headAlwaysWriteback": 0,
        "io_pipeOut_bits_writebackDependOnTail": 1,
        "io_pipeOut_bits_shouldRarViolation": 0,
    }
)


def minimal_legal_request(schema: RequestSchema, kind: str = "writeback") -> LoadUnitS3Request:
    """Build the canonical minimal legal transaction for basic API tests."""
    if kind == "writeback":
        channels: dict[str, Any] = {"pipe_in": dict(MINIMAL_WRITEBACK_PIPE_IN)}
    elif kind == "pipe_out":
        pipe_in = dict(MINIMAL_WRITEBACK_PIPE_IN)
        pipe_in["unalignHead"] = 1
        channels = {"pipe_in": pipe_in, "unalign_tail_valid": 1}
    else:
        raise UnknownTransactionFieldError(
            f"unknown minimal transaction kind {kind!r}; expected 'writeback' or 'pipe_out'"
        )
    return schema.build_from_channels(
        None,
        channels,
        source=f"minimal_legal:{kind}",
        check_domain=True,
        require_active_identity=True,
    )


def minimal_legal_expectation(kind: str = "writeback") -> IndependentExpectation:
    """Hand-derived fixed criteria independent of DUT outputs and formulas."""
    if kind == "writeback":
        return IndependentExpectation(
            name="minimal_legal_writeback",
            scenario="S3-DOMAIN-IFACE/S3-WB-ARM/S3-RFW-ENABLE/S3-LQ-UOP-HEAD base",
            basis=LEGAL_DOMAIN_BASIS,
            comb=_MINIMAL_WRITEBACK_COMB,
            pipe_out_valid=0,
            pipe_out=MappingProxyType({}),
            open_residuals=OPEN_LEGAL_DOMAIN_RESIDUALS,
        )
    if kind == "pipe_out":
        return IndependentExpectation(
            name="minimal_legal_pipe_out",
            scenario="S3-REG-VALID/S3-CANCEL-WRITEBACK minimal head+tail completion",
            basis=LEGAL_DOMAIN_BASIS,
            comb=_MINIMAL_PIPEOUT_COMB,
            pipe_out_valid=1,
            pipe_out=_MINIMAL_PIPEOUT_PAYLOAD,
            open_residuals=OPEN_LEGAL_DOMAIN_RESIDUALS,
        )
    raise UnknownTransactionFieldError(
        f"unknown minimal transaction kind {kind!r}; expected 'writeback' or 'pipe_out'"
    )


__all__ = [
    "TransactionError",
    "UnknownTransactionFieldError",
    "MissingTransactionFieldError",
    "IllegalInputDomainError",
    "TransactionProtocolError",
    "LEGAL_DOMAIN_BASIS",
    "OPEN_LEGAL_DOMAIN_RESIDUALS",
    "TransactionIdentity",
    "LoadUnitS3Request",
    "IndependentExpectation",
    "IssuedTransaction",
    "AcceptedTransaction",
    "TransactionResponse",
    "ApiTransactionLedger",
    "RequestSchema",
    "validate_legal_domain",
    "minimal_legal_request",
    "minimal_legal_expectation",
    "MINIMAL_WRITEBACK_PIPE_IN",
];
