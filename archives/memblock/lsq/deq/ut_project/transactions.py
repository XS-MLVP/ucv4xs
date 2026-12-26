"""Transaction-level input state for the DeqModule environment.

All fields map one-to-one to real exported input pins through env.CHANNEL_PORTS.
The dataclass carries the complete input state so a driver can apply a validated
snapshot atomically; missing fields are impossible and out-of-width values are
rejected instead of being truncated or defaulted to zero.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
from typing import Any, Iterable, Mapping

__all__ = [
    "INPUT_WIDTHS",
    "DeqInputs",
    "LEGAL_MEMORY_TYPES",
    "UNCACHE_LEGAL_MEMORY_TYPES",
    "TRANSACTION_RDATA_FIELDS",
    "TRANSACTION_DEQ_FIELDS",
    "ENV_CONTROL_FIELDS",
    "EnvControls",
    "CacheableStoreTxn",
    "UncacheRequestTxn",
    "CboRequestTxn",
    "DeqLane",
    "DeqTransaction",
]

# Widths come from DeqModule/DeqModule.sv module header (L46-L168).
INPUT_WIDTHS: Mapping[str, int] = {
    "reset": 1,
    # rdata lane 0
    "rdata0_vaddr": 50,
    "rdata0_paddr_high": 36,
    "rdata0_byte_mask": 16,
    "rdata0_data": 128,
    "rdata0_memory_type": 3,
    "rdata0_cbo_type": 2,
    "rdata0_is_hyper": 1,
    "rdata0_data_valid": 1,
    "rdata0_addr_valid": 1,
    "rdata0_vec_inactive": 1,
    "rdata0_cross16_byte": 1,
    "rdata0_has_exception": 1,
    "rdata0_committed": 1,
    "rdata0_is_cbo": 1,
    # rdata lane 1 (no isHyper / dataValid / addrValid / hasException pins)
    "rdata1_vaddr": 50,
    "rdata1_paddr_high": 36,
    "rdata1_byte_mask": 16,
    "rdata1_data": 128,
    "rdata1_memory_type": 3,
    "rdata1_cbo_type": 2,
    "rdata1_vec_inactive": 1,
    "rdata1_cross16_byte": 1,
    "rdata1_committed": 1,
    "rdata1_is_cbo": 1,
    # deq side
    "deq0_vec_inactive": 1,
    "deq0_committed": 1,
    "deq0_handle_finish": 1,
    "deq0_is_cbo": 1,
    "deq0_memory_type": 3,
    "deq1_vec_inactive": 1,
    "deq1_committed": 1,
    "deq1_handle_finish": 1,
    "deq1_is_cbo": 1,
    "deq1_memory_type": 3,
    # UncacheBuffer / DCache handshake inputs
    "uncache_req_ready": 1,
    "uncache_id_resp_valid": 1,
    "uncache_id_resp_is2lq": 1,
    "uncache_resp_valid": 1,
    "dcache_req_ready": 1,
    "dcache_resp_valid": 1,
    "dcache_resp_denied": 1,
    "dcache_resp_corrupt": 1,
    # Sbuffer / writeBack / control inputs
    "sbuffer_req0_ready": 1,
    "sbuffer_req1_ready": 1,
    "writeback_ready": 1,
    "sbuffer_resp_empty": 1,
    # pointer extension inputs
    "rdata_ptr0_first_flag": 1,
    "rdata_ptr0_second_flag": 1,
    "rdata_ptr0_value": 6,
    "deq_ptr0_first_flag": 1,
    "deq_ptr0_second_flag": 1,
    "deq_ptr0_value": 6,
    "deq_ptr1_first_flag": 1,
    "deq_ptr1_second_flag": 1,
    "deq_ptr1_value": 6,
    "valid_cnt": 8,
    # VSQ headRobIdx
    "head_rob_flag": 1,
    "head_rob_value": 8,
    "head_rob_is_former": 1,
    # UnalignQueue
    "uq_valid": 1,
    "uq_paddr": 48,
    "uq_sq_idx_first_flag": 1,
    "uq_sq_idx_second_flag": 1,
    "uq_sq_idx_value": 6,
}

# Candidate legal memoryType encodings from design spec R-DOMAIN:
# 000 cacheable, 001/101 NC, 010 PBMT IO, 111 device IO.
# 011/110 are interface boundaries and are not part of the legal random domain.
LEGAL_MEMORY_TYPES = frozenset({0b000, 0b001, 0b010, 0b101, 0b111})


@dataclass(frozen=True)
class DeqInputs:
    """Complete validated input state for one DeqModule cycle."""

    reset: int = 0
    rdata0_vaddr: int = 0
    rdata0_paddr_high: int = 0
    rdata0_byte_mask: int = 0
    rdata0_data: int = 0
    rdata0_memory_type: int = 0
    rdata0_cbo_type: int = 0
    rdata0_is_hyper: int = 0
    rdata0_data_valid: int = 0
    rdata0_addr_valid: int = 0
    rdata0_vec_inactive: int = 0
    rdata0_cross16_byte: int = 0
    rdata0_has_exception: int = 0
    rdata0_committed: int = 0
    rdata0_is_cbo: int = 0
    rdata1_vaddr: int = 0
    rdata1_paddr_high: int = 0
    rdata1_byte_mask: int = 0
    rdata1_data: int = 0
    rdata1_memory_type: int = 0
    rdata1_cbo_type: int = 0
    rdata1_vec_inactive: int = 0
    rdata1_cross16_byte: int = 0
    rdata1_committed: int = 0
    rdata1_is_cbo: int = 0
    deq0_vec_inactive: int = 0
    deq0_committed: int = 0
    deq0_handle_finish: int = 0
    deq0_is_cbo: int = 0
    deq0_memory_type: int = 0
    deq1_vec_inactive: int = 0
    deq1_committed: int = 0
    deq1_handle_finish: int = 0
    deq1_is_cbo: int = 0
    deq1_memory_type: int = 0
    uncache_req_ready: int = 0
    uncache_id_resp_valid: int = 0
    uncache_id_resp_is2lq: int = 0
    uncache_resp_valid: int = 0
    dcache_req_ready: int = 0
    dcache_resp_valid: int = 0
    dcache_resp_denied: int = 0
    dcache_resp_corrupt: int = 0
    sbuffer_req0_ready: int = 0
    sbuffer_req1_ready: int = 0
    writeback_ready: int = 0
    sbuffer_resp_empty: int = 0
    rdata_ptr0_first_flag: int = 0
    rdata_ptr0_second_flag: int = 0
    rdata_ptr0_value: int = 0
    deq_ptr0_first_flag: int = 0
    deq_ptr0_second_flag: int = 0
    deq_ptr0_value: int = 0
    deq_ptr1_first_flag: int = 0
    deq_ptr1_second_flag: int = 0
    deq_ptr1_value: int = 0
    valid_cnt: int = 0
    head_rob_flag: int = 0
    head_rob_value: int = 0
    head_rob_is_former: int = 0
    uq_valid: int = 0
    uq_paddr: int = 0
    uq_sq_idx_first_flag: int = 0
    uq_sq_idx_second_flag: int = 0
    uq_sq_idx_value: int = 0

    def validate(self) -> None:
        """Reject missing/extra fields and out-of-width values explicitly."""
        expected = set(INPUT_WIDTHS)
        actual = {field.name for field in fields(self)}
        if actual != expected:
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            raise ValueError(
                f"DeqInputs field set mismatch: missing={missing}, extra={extra}"
            )
        for name, width in INPUT_WIDTHS.items():
            value = getattr(self, name)
            if type(value) is not int:
                raise TypeError(f"{name} must be an int, got {type(value).__name__}")
            if not 0 <= value < (1 << width):
                raise ValueError(
                    f"{name} value {value} does not fit {width} bits"
                )

    def validate_legal_domain(self) -> None:
        """Validate the candidate inferred legal domain (basis=inferred/open).

        Width checks are always applied by validate(); this stricter helper is
        opt-in for scenario tests that document the candidate legal domain.
        """
        self.validate()
        for name in ("rdata0_memory_type", "rdata1_memory_type",
                     "deq0_memory_type", "deq1_memory_type"):
            value = getattr(self, name)
            if value not in LEGAL_MEMORY_TYPES:
                raise ValueError(
                    f"{name}={value:#05b} is outside candidate legal memoryType "
                    f"domain {sorted(LEGAL_MEMORY_TYPES)}"
                )

    def updated(self, **changes: Any) -> "DeqInputs":
        """Return a validated copy with selected fields replaced."""
        unknown = sorted(set(changes) - set(INPUT_WIDTHS))
        if unknown:
            raise KeyError(f"unknown DeqInputs fields: {unknown}")
        result = replace(self, **changes)
        result.validate()
        return result

    def as_pin_values(self) -> dict[str, int]:
        """Return {input field name: value} without clock/reset pin strings."""
        self.validate()
        return {field.name: getattr(self, field.name) for field in fields(self)}

    @classmethod
    def from_mapping(cls, values: Mapping[str, int]) -> "DeqInputs":
        missing = sorted(set(INPUT_WIDTHS) - set(values))
        extra = sorted(set(values) - set(INPUT_WIDTHS))
        if missing or extra:
            raise ValueError(
                f"DeqInputs mapping mismatch: missing={missing}, extra={extra}"
            )
        result = cls(**{name: values[name] for name in INPUT_WIDTHS})
        result.validate()
        return result


# ---------------------------------------------------------------------------
# Candidate legal transaction set and environment controls
# ---------------------------------------------------------------------------
#
# Minimal legal transactions used by the basic transaction API (all basis
# inferred/open from docs/spec/verification/DeqModule.md until independent
# interface contracts are supplied):
#   * CacheableStoreTxn  -> R-CACHE lane0 store (S-CACHE-LANE0-ALIGN)
#   * UncacheRequestTxn  -> R-UNCACHE NC/MMIO request (S-UNCACHE-REQ-FIELDS,
#                           S-NC-IDRESP-COMPLETE, S-MMIO-RESP-WB)
#   * CboRequestTxn      -> R-CBO zero/non-zero flow (S-CBO-ZERO-FLOW,
#                           S-CBO-NONZERO-FLOW)
#   * DeqTransaction     -> deq-side credit entries (R-CREDIT boundary)
#
# Each request transaction maps only to its own upstream rdata lane fields.
# Unused lanes are emitted as zero so no stale upstream state is retained.
# Environment controls cover the downstream ready/response, VSQ headRobIdx,
# pointer and UnalignQueue context inputs; they are validated with the same
# width table and unknown/missing field checks as DeqInputs.

UNCACHE_LEGAL_MEMORY_TYPES = frozenset({0b001, 0b010, 0b101, 0b111})

TRANSACTION_RDATA_FIELDS = frozenset(
    name for name in INPUT_WIDTHS if name.startswith(("rdata0_", "rdata1_"))
)
TRANSACTION_DEQ_FIELDS = frozenset(
    name for name in INPUT_WIDTHS if name.startswith(("deq0_", "deq1_"))
)
ENV_CONTROL_FIELDS = frozenset(
    set(INPUT_WIDTHS)
    - {"reset"}
    - TRANSACTION_RDATA_FIELDS
    - TRANSACTION_DEQ_FIELDS
)


def _validate_int(
    name: str,
    value: Any,
    width: int,
    *,
    allowed: Iterable[int] | None = None,
) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name} value {value} does not fit {width} bits")
    if allowed is not None and value not in allowed:
        raise ValueError(
            f"{name}={value:#x} is outside candidate legal domain "
            f"{sorted(allowed)}"
        )


@dataclass(frozen=True)
class EnvControls:
    """Validated downstream/context input state owned by the environment.

    These fields are not part of an rdata request transaction: downstream
    ready/response inputs, VSQ headRobIdx, pointer extensions, UnalignQueue
    context and validCnt.  All fields default to 0; missing fields cannot
    occur because the object is complete and unknown update keys are rejected.
    """

    uncache_req_ready: int = 0
    uncache_id_resp_valid: int = 0
    uncache_id_resp_is2lq: int = 0
    uncache_resp_valid: int = 0
    dcache_req_ready: int = 0
    dcache_resp_valid: int = 0
    dcache_resp_denied: int = 0
    dcache_resp_corrupt: int = 0
    sbuffer_req0_ready: int = 0
    sbuffer_req1_ready: int = 0
    writeback_ready: int = 0
    sbuffer_resp_empty: int = 0
    valid_cnt: int = 0
    rdata_ptr0_first_flag: int = 0
    rdata_ptr0_second_flag: int = 0
    rdata_ptr0_value: int = 0
    deq_ptr0_first_flag: int = 0
    deq_ptr0_second_flag: int = 0
    deq_ptr0_value: int = 0
    deq_ptr1_first_flag: int = 0
    deq_ptr1_second_flag: int = 0
    deq_ptr1_value: int = 0
    uq_valid: int = 0
    uq_paddr: int = 0
    uq_sq_idx_first_flag: int = 0
    uq_sq_idx_second_flag: int = 0
    uq_sq_idx_value: int = 0
    head_rob_flag: int = 0
    head_rob_value: int = 0
    head_rob_is_former: int = 0

    def validate(self) -> None:
        expected = set(ENV_CONTROL_FIELDS)
        actual = {field.name for field in fields(self)}
        if actual != expected:
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            raise ValueError(
                f"EnvControls field set mismatch: missing={missing}, extra={extra}"
            )
        for name in sorted(ENV_CONTROL_FIELDS):
            _validate_int(name, getattr(self, name), INPUT_WIDTHS[name])

    def updated(self, **changes: Any) -> "EnvControls":
        unknown = sorted(set(changes) - set(ENV_CONTROL_FIELDS))
        if unknown:
            raise KeyError(f"unknown EnvControls fields: {unknown}")
        result = replace(self, **changes)
        result.validate()
        return result

    def as_dict(self) -> dict[str, int]:
        self.validate()
        return {
            field.name: getattr(self, field.name) for field in fields(self)
        }

    @classmethod
    def from_inputs(cls, inputs: DeqInputs) -> "EnvControls":
        return cls(**{name: getattr(inputs, name) for name in ENV_CONTROL_FIELDS})


def _empty_lane1_fields() -> dict[str, int]:
    return {
        "rdata1_vaddr": 0,
        "rdata1_paddr_high": 0,
        "rdata1_byte_mask": 0,
        "rdata1_data": 0,
        "rdata1_memory_type": 0,
        "rdata1_cbo_type": 0,
        "rdata1_vec_inactive": 0,
        "rdata1_cross16_byte": 0,
        "rdata1_committed": 0,
        "rdata1_is_cbo": 0,
    }


@dataclass(frozen=True)
class CacheableStoreTxn:
    """Minimal legal lane0 cacheable store request (candidate inferred domain).

    Basis: design spec R-CACHE/R-DOMAIN (inferred/open).  A legal producer
    store is committed, cacheable memoryType=0b000, non-CBO, active
    (vecInactive=0), not cross16, with dataValid/addrValid=1 and
    hasException=0.  Out-of-domain probes (gate-ignore, split, lane1) use
    explicit diagnostic construction rather than this minimal transaction.
    """

    vaddr: int
    paddr_high: int
    byte_mask: int
    data: int
    is_hyper: int = 0
    cbo_type: int = 0
    data_valid: int = 1
    addr_valid: int = 1
    vec_inactive: int = 0
    cross16_byte: int = 0
    has_exception: int = 0
    committed: int = 1
    is_cbo: int = 0
    memory_type: int = 0

    @property
    def kind(self) -> str:
        return "sbuffer_req"

    def validate(self) -> None:
        _validate_int("vaddr", self.vaddr, 50)
        _validate_int("paddr_high", self.paddr_high, 36)
        _validate_int("byte_mask", self.byte_mask, 16)
        _validate_int("data", self.data, 128)
        for name in (
            "is_hyper",
            "cbo_type",
            "data_valid",
            "addr_valid",
            "vec_inactive",
            "cross16_byte",
            "has_exception",
            "committed",
            "is_cbo",
        ):
            width = INPUT_WIDTHS[f"rdata0_{name}"]
            _validate_int(name, getattr(self, name), width)
        _validate_int(
            "memory_type", self.memory_type, 3, allowed=LEGAL_MEMORY_TYPES
        )
        if self.memory_type != 0:
            raise ValueError(
                "CacheableStoreTxn requires candidate cacheable "
                f"memory_type=0b000, got {self.memory_type:#05b}"
            )
        if self.committed != 1:
            raise ValueError("CacheableStoreTxn requires committed=1")
        if self.is_cbo != 0:
            raise ValueError("CacheableStoreTxn requires is_cbo=0")
        if self.vec_inactive != 0:
            raise ValueError("CacheableStoreTxn requires vec_inactive=0")
        if self.cross16_byte != 0:
            raise ValueError(
                "CacheableStoreTxn is the minimal single-lane store; "
                "cross16_byte must be 0"
            )
        if self.data_valid != 1 or self.addr_valid != 1:
            raise ValueError(
                "CacheableStoreTxn requires data_valid=1 and addr_valid=1 "
                "in the candidate legal producer domain"
            )
        if self.has_exception != 0:
            raise ValueError(
                "CacheableStoreTxn requires has_exception=0 in the candidate "
                "legal producer domain"
            )
        if self.cbo_type != 0:
            raise ValueError("CacheableStoreTxn requires cbo_type=0")

    def input_fields(self) -> dict[str, int]:
        self.validate()
        fields_map = {
            "rdata0_vaddr": self.vaddr,
            "rdata0_paddr_high": self.paddr_high,
            "rdata0_byte_mask": self.byte_mask,
            "rdata0_data": self.data,
            "rdata0_memory_type": self.memory_type,
            "rdata0_cbo_type": self.cbo_type,
            "rdata0_is_hyper": self.is_hyper,
            "rdata0_data_valid": self.data_valid,
            "rdata0_addr_valid": self.addr_valid,
            "rdata0_vec_inactive": self.vec_inactive,
            "rdata0_cross16_byte": self.cross16_byte,
            "rdata0_has_exception": self.has_exception,
            "rdata0_committed": self.committed,
            "rdata0_is_cbo": self.is_cbo,
        }
        fields_map.update(_empty_lane1_fields())
        return fields_map


@dataclass(frozen=True)
class UncacheRequestTxn:
    """Minimal legal lane0 non-cacheable non-CBO request (NC or MMIO)."""

    vaddr: int
    paddr_high: int
    byte_mask: int
    data: int
    memory_type: int
    is_hyper: int = 0
    cbo_type: int = 0
    data_valid: int = 1
    addr_valid: int = 1
    vec_inactive: int = 0
    cross16_byte: int = 0
    has_exception: int = 0
    committed: int = 1
    is_cbo: int = 0

    @property
    def kind(self) -> str:
        return "uncache"

    @property
    def is_nc(self) -> bool:
        return bool(self.memory_type & 1) and not bool(self.memory_type & 2)

    @property
    def is_mmio(self) -> bool:
        return not self.is_nc

    def validate(self) -> None:
        _validate_int("vaddr", self.vaddr, 50)
        _validate_int("paddr_high", self.paddr_high, 36)
        _validate_int("byte_mask", self.byte_mask, 16)
        _validate_int("data", self.data, 128)
        _validate_int(
            "memory_type",
            self.memory_type,
            3,
            allowed=UNCACHE_LEGAL_MEMORY_TYPES,
        )
        for name in (
            "is_hyper",
            "cbo_type",
            "data_valid",
            "addr_valid",
            "vec_inactive",
            "cross16_byte",
            "has_exception",
            "committed",
            "is_cbo",
        ):
            width = INPUT_WIDTHS[f"rdata0_{name}"]
            _validate_int(name, getattr(self, name), width)
        if self.committed != 1:
            raise ValueError("UncacheRequestTxn requires committed=1")
        if self.is_cbo != 0:
            raise ValueError("UncacheRequestTxn requires is_cbo=0")
        if self.vec_inactive != 0:
            raise ValueError(
                "UncacheRequestTxn uses vec_inactive=0; vecInactive/Uncache "
                "overlap is an unconfirmed boundary"
            )
        if self.cross16_byte != 0:
            raise ValueError("UncacheRequestTxn requires cross16_byte=0")
        if self.data_valid != 1 or self.addr_valid != 1:
            raise ValueError(
                "UncacheRequestTxn requires data_valid=1 and addr_valid=1"
            )
        if self.has_exception != 0:
            raise ValueError("UncacheRequestTxn requires has_exception=0")
        if self.cbo_type != 0:
            raise ValueError("UncacheRequestTxn requires cbo_type=0")

    def input_fields(self) -> dict[str, int]:
        self.validate()
        fields_map = {
            "rdata0_vaddr": self.vaddr,
            "rdata0_paddr_high": self.paddr_high,
            "rdata0_byte_mask": self.byte_mask,
            "rdata0_data": self.data,
            "rdata0_memory_type": self.memory_type,
            "rdata0_cbo_type": self.cbo_type,
            "rdata0_is_hyper": self.is_hyper,
            "rdata0_data_valid": self.data_valid,
            "rdata0_addr_valid": self.addr_valid,
            "rdata0_vec_inactive": self.vec_inactive,
            "rdata0_cross16_byte": self.cross16_byte,
            "rdata0_has_exception": self.has_exception,
            "rdata0_committed": self.committed,
            "rdata0_is_cbo": self.is_cbo,
        }
        fields_map.update(_empty_lane1_fields())
        return fields_map


@dataclass(frozen=True)
class CboRequestTxn:
    """Minimal legal lane0 CBO request (zero when cbo_type==2b11)."""

    vaddr: int
    paddr_high: int
    byte_mask: int
    data: int
    cbo_type: int
    memory_type: int = 0
    is_hyper: int = 0
    data_valid: int = 1
    addr_valid: int = 1
    vec_inactive: int = 0
    cross16_byte: int = 0
    has_exception: int = 0
    committed: int = 1
    is_cbo: int = 1

    @property
    def kind(self) -> str:
        return "cbo"

    @property
    def is_zero(self) -> bool:
        return (self.cbo_type & 0x3) == 0x3

    def validate(self) -> None:
        _validate_int("vaddr", self.vaddr, 50)
        _validate_int("paddr_high", self.paddr_high, 36)
        _validate_int("byte_mask", self.byte_mask, 16)
        _validate_int("data", self.data, 128)
        _validate_int("cbo_type", self.cbo_type, 2)
        _validate_int(
            "memory_type", self.memory_type, 3, allowed=LEGAL_MEMORY_TYPES
        )
        for name in (
            "is_hyper",
            "data_valid",
            "addr_valid",
            "vec_inactive",
            "cross16_byte",
            "has_exception",
            "committed",
            "is_cbo",
        ):
            width = INPUT_WIDTHS[f"rdata0_{name}"]
            _validate_int(name, getattr(self, name), width)
        if self.committed != 1:
            raise ValueError("CboRequestTxn requires committed=1")
        if self.is_cbo != 1:
            raise ValueError("CboRequestTxn requires is_cbo=1")
        if self.vec_inactive != 0:
            raise ValueError(
                "CboRequestTxn uses vec_inactive=0; vecInactive/CBO overlap "
                "is an unconfirmed boundary"
            )
        if self.cross16_byte != 0:
            raise ValueError(
                "CboRequestTxn requires cross16_byte=0; cross16+CBO zero is "
                "an unconfirmed boundary"
            )
        if self.data_valid != 1 or self.addr_valid != 1:
            raise ValueError(
                "CboRequestTxn requires data_valid=1 and addr_valid=1"
            )
        if self.has_exception != 0:
            raise ValueError("CboRequestTxn requires has_exception=0")
        if self.is_zero and self.memory_type != 0:
            raise ValueError(
                "CBO zero flow requires candidate cacheable memory_type=0b000"
            )

    def input_fields(self) -> dict[str, int]:
        self.validate()
        fields_map = {
            "rdata0_vaddr": self.vaddr,
            "rdata0_paddr_high": self.paddr_high,
            "rdata0_byte_mask": self.byte_mask,
            "rdata0_data": self.data,
            "rdata0_memory_type": self.memory_type,
            "rdata0_cbo_type": self.cbo_type,
            "rdata0_is_hyper": self.is_hyper,
            "rdata0_data_valid": self.data_valid,
            "rdata0_addr_valid": self.addr_valid,
            "rdata0_vec_inactive": self.vec_inactive,
            "rdata0_cross16_byte": self.cross16_byte,
            "rdata0_has_exception": self.has_exception,
            "rdata0_committed": self.committed,
            "rdata0_is_cbo": self.is_cbo,
        }
        fields_map.update(_empty_lane1_fields())
        return fields_map


@dataclass(frozen=True)
class DeqLane:
    """One deq-side credit entry (candidate legal memoryType domain)."""

    vec_inactive: int = 0
    committed: int = 0
    handle_finish: int = 0
    is_cbo: int = 0
    memory_type: int = 0

    def validate(self) -> None:
        for name in ("vec_inactive", "committed", "handle_finish", "is_cbo"):
            _validate_int(name, getattr(self, name), 1)
        _validate_int(
            "memory_type", self.memory_type, 3, allowed=LEGAL_MEMORY_TYPES
        )


@dataclass(frozen=True)
class DeqTransaction:
    """Deq-side lane inputs; combinational deqMask/credit observation."""

    lane0: DeqLane | None = None
    lane1: DeqLane | None = None

    @property
    def kind(self) -> str:
        return "deq"

    def validate(self) -> None:
        for name, lane in (("lane0", self.lane0), ("lane1", self.lane1)):
            if lane is not None and not isinstance(lane, DeqLane):
                raise TypeError(
                    f"DeqTransaction.{name} must be DeqLane or None, got "
                    f"{type(lane).__name__}"
                )
            if lane is not None:
                lane.validate()

    def input_fields(self) -> dict[str, int]:
        self.validate()
        l0 = self.lane0 if self.lane0 is not None else DeqLane()
        l1 = self.lane1 if self.lane1 is not None else DeqLane()
        return {
            "deq0_vec_inactive": l0.vec_inactive,
            "deq0_committed": l0.committed,
            "deq0_handle_finish": l0.handle_finish,
            "deq0_is_cbo": l0.is_cbo,
            "deq0_memory_type": l0.memory_type,
            "deq1_vec_inactive": l1.vec_inactive,
            "deq1_committed": l1.committed,
            "deq1_handle_finish": l1.handle_finish,
            "deq1_is_cbo": l1.is_cbo,
            "deq1_memory_type": l1.memory_type,
        }
