"""Transaction objects and legal-domain validation for the TLB_3 testbench.

Every field is checked against the width declared in the DUT specification
before it can be driven.  The objects are deliberately independent of Toffee
and of the DUT implementation so that the environment, the reference model and
the tests share one legal-input definition.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Mapping, Optional, Tuple

VA_WIDTH = 50
PA_WIDTH = 48
VPN_WIDTH = 38
PBMT_WIDTH = 2
PROTECT_MODE_WIDTH = 2
LANES = (0, 1, 2)


class TransactionValidationError(ValueError):
    """Raised when a transaction has unknown, missing or illegal fields."""


def _uint(name: str, value: Any, width: int) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise TransactionValidationError(
            f"{name}={value!r} is outside unsigned {width}-bit range"
        )
    return value


def _require_mapping(mapping: Any, kind: str) -> Mapping[str, Any]:
    if not isinstance(mapping, Mapping):
        raise TransactionValidationError(
            f"{kind} must be a mapping, got {type(mapping).__name__}"
        )
    return mapping


def _exact_fields(
    mapping: Any,
    fields: Mapping[str, int],
    kind: str,
) -> Dict[str, int]:
    """Validate a mapping has exactly ``fields`` and each value fits its width."""
    data = _require_mapping(mapping, kind)
    allowed = set(fields)
    supplied = set(data)
    unknown = sorted(str(name) for name in supplied - allowed)
    if unknown:
        raise TransactionValidationError(
            f"{kind} has unknown field(s): {', '.join(unknown)}"
        )
    missing = sorted(name for name in allowed if name not in data)
    if missing:
        raise TransactionValidationError(
            f"{kind} is missing required field(s): {', '.join(missing)}"
        )
    return {name: _uint(name, data[name], width) for name, width in fields.items()}


def _bit(name: str, value: Any) -> int:
    return _uint(name, value, 1)


CONFIG_WIDTHS: Dict[str, int] = {
    "io_csr_satp_mode": 4,
    "io_csr_satp_asid": 16,
    "io_csr_satp_changed": 1,
    "io_csr_vsatp_mode": 4,
    "io_csr_vsatp_asid": 16,
    "io_csr_vsatp_changed": 1,
    "io_csr_hgatp_mode": 4,
    "io_csr_hgatp_vmid": 16,
    "io_csr_hgatp_changed": 1,
    "io_csr_mbmc_BME": 1,
    "io_csr_mbmc_CMODE": 1,
    "io_csr_priv_mxr": 1,
    "io_csr_priv_sum": 1,
    "io_csr_priv_vmxr": 1,
    "io_csr_priv_vsum": 1,
    "io_csr_priv_virt": 1,
    "io_csr_priv_virtChanged": 1,
    "io_csr_priv_fenceVirt": 1,
    "io_csr_priv_spvp": 1,
    "io_csr_priv_imode": 2,
    "io_csr_priv_dmode": 2,
    "io_csr_pfRefresh_enable": 1,
    "io_csr_pmm_mseccfg": 2,
    "io_csr_pmm_menvcfg": 2,
    "io_csr_pmm_henvcfg": 2,
    "io_csr_pmm_hstatus": 2,
    "io_csr_pmm_senvcfg": 2,
}

FENCE_WIDTHS: Dict[str, int] = {
    "io_sfence_valid": 1,
    "io_sfence_bits_rs1": 1,
    "io_sfence_bits_rs2": 1,
    "io_sfence_bits_addr": 50,
    "io_sfence_bits_id": 16,
    "io_sfence_bits_hv": 1,
    "io_sfence_bits_hg": 1,
}

FILL_WIDTHS: Dict[str, int] = {
    "io_ptw_resp_valid": 1,
    "io_ptw_resp_bits_s2xlate": 2,
    "io_ptw_resp_bits_s1_entry_tag": 35,
    "io_ptw_resp_bits_s1_entry_asid": 16,
    "io_ptw_resp_bits_s1_entry_vmid": 14,
    "io_ptw_resp_bits_s1_entry_n": 1,
    "io_ptw_resp_bits_s1_entry_pbmt": 2,
    "io_ptw_resp_bits_s1_entry_perm_d": 1,
    "io_ptw_resp_bits_s1_entry_perm_a": 1,
    "io_ptw_resp_bits_s1_entry_perm_g": 1,
    "io_ptw_resp_bits_s1_entry_perm_u": 1,
    "io_ptw_resp_bits_s1_entry_perm_x": 1,
    "io_ptw_resp_bits_s1_entry_perm_w": 1,
    "io_ptw_resp_bits_s1_entry_perm_r": 1,
    "io_ptw_resp_bits_s1_entry_level": 2,
    "io_ptw_resp_bits_s1_entry_v": 1,
    "io_ptw_resp_bits_s1_entry_ppn": 41,
    "io_ptw_resp_bits_s1_addr_low": 3,
    **{f"io_ptw_resp_bits_s1_ppn_low_{i}": 3 for i in range(8)},
    **{f"io_ptw_resp_bits_s1_valididx_{i}": 1 for i in range(8)},
    **{f"io_ptw_resp_bits_s1_pteidx_{i}": 1 for i in range(8)},
    "io_ptw_resp_bits_s1_pf": 1,
    "io_ptw_resp_bits_s1_af": 1,
    "io_ptw_resp_bits_s2_entry_tag": 38,
    "io_ptw_resp_bits_s2_entry_vmid": 14,
    "io_ptw_resp_bits_s2_entry_n": 1,
    "io_ptw_resp_bits_s2_entry_pbmt": 2,
    "io_ptw_resp_bits_s2_entry_ppn": 38,
    "io_ptw_resp_bits_s2_entry_perm_d": 1,
    "io_ptw_resp_bits_s2_entry_perm_a": 1,
    "io_ptw_resp_bits_s2_entry_perm_x": 1,
    "io_ptw_resp_bits_s2_entry_perm_w": 1,
    "io_ptw_resp_bits_s2_entry_perm_r": 1,
    "io_ptw_resp_bits_s2_entry_level": 2,
    "io_ptw_resp_bits_s2_gpf": 1,
    "io_ptw_resp_bits_s2_gaf": 1,
    "io_ptw_resp_bits_getGpa": 1,
    "io_ptw_resp_bits_fromHwPrefetch": 1,
}

REDIRECT_WIDTHS: Dict[str, int] = {
    "io_redirect_valid": 1,
    "io_redirect_bits_level": 1,
    "io_redirect_bits_robIdx_flag": 1,
    "io_redirect_bits_robIdx_value": 8,
    "io_redirect_bits_robIdx_isFormer": 1,
}

PENDING_WIDTHS: Dict[str, int] = {
    "io_robPendingPtr_flag": 1,
    "io_robPendingPtr_value": 8,
    "io_robPendingPtr_isFormer": 1,
}


def query_widths(lane: int) -> Dict[str, int]:
    _check_lane(lane)
    return {
        f"io_requestor_{lane}_req_valid": 1,
        f"io_requestor_{lane}_req_bits_vaddr": VA_WIDTH,
        f"io_requestor_{lane}_req_bits_fromHwPrefetch": 1,
    }


def _check_lane(lane: int) -> int:
    if lane not in LANES:
        raise ValueError(f"lane must be one of {LANES}, got {lane!r}")
    return lane


class _FieldDictMixin:
    """Shared width-checked mapping conversion for flat register transactions."""

    WIDTHS: Dict[str, int] = {}

    def as_port_values(self) -> Dict[str, int]:
        values: Dict[str, int] = {}
        for name, width in self.WIDTHS.items():
            value = getattr(self, name)
            values[name] = _uint(name, value, width)
        return values

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]):
        """Build from a mapping that supplies every field and no unknown key."""
        fields = _exact_fields(mapping, cls.WIDTHS, cls.__name__)
        return cls(**fields)

    def validate(self):
        """Validate every field range and return ``self`` for chaining."""
        self.as_port_values()
        return self


@dataclass(frozen=True)
class Config(_FieldDictMixin):
    """Two-stage registered CSR configuration (all 27 ``io_csr_*`` inputs)."""

    WIDTHS = CONFIG_WIDTHS

    io_csr_satp_mode: int = 0
    io_csr_satp_asid: int = 0
    io_csr_satp_changed: int = 0
    io_csr_vsatp_mode: int = 0
    io_csr_vsatp_asid: int = 0
    io_csr_vsatp_changed: int = 0
    io_csr_hgatp_mode: int = 0
    io_csr_hgatp_vmid: int = 0
    io_csr_hgatp_changed: int = 0
    io_csr_mbmc_BME: int = 0
    io_csr_mbmc_CMODE: int = 0
    io_csr_priv_mxr: int = 0
    io_csr_priv_sum: int = 0
    io_csr_priv_vmxr: int = 0
    io_csr_priv_vsum: int = 0
    io_csr_priv_virt: int = 0
    io_csr_priv_virtChanged: int = 0
    io_csr_priv_fenceVirt: int = 0
    io_csr_priv_spvp: int = 0
    io_csr_priv_imode: int = 0
    io_csr_priv_dmode: int = 0
    io_csr_pfRefresh_enable: int = 0
    io_csr_pmm_mseccfg: int = 0
    io_csr_pmm_menvcfg: int = 0
    io_csr_pmm_henvcfg: int = 0
    io_csr_pmm_hstatus: int = 0
    io_csr_pmm_senvcfg: int = 0

    def as_port_values(self) -> Dict[str, int]:
        values = super().as_port_values()
        if self.io_csr_priv_dmode not in (0, 1, 3):
            raise TransactionValidationError(
                f"io_csr_priv_dmode={self.io_csr_priv_dmode!r} is not a legal privilege mode"
            )
        return values

    @property
    def supervisor_asid(self) -> int:
        return self.io_csr_satp_asid

    @property
    def guest_asid(self) -> int:
        return self.io_csr_vsatp_asid

    @property
    def vmid(self) -> int:
        return self.io_csr_hgatp_vmid

    def replace(self, **changes: int) -> "Config":
        data = {name: getattr(self, name) for name in CONFIG_WIDTHS}
        data.update(changes)
        return Config(**data)


@dataclass(frozen=True)
class Fence(_FieldDictMixin):
    """Single-cycle sfence request; fields are carried with ``valid``."""

    WIDTHS = FENCE_WIDTHS

    io_sfence_valid: int = 0
    io_sfence_bits_rs1: int = 0
    io_sfence_bits_rs2: int = 0
    io_sfence_bits_addr: int = 0
    io_sfence_bits_id: int = 0
    io_sfence_bits_hv: int = 0
    io_sfence_bits_hg: int = 0

    def as_port_values(self) -> Dict[str, int]:
        values = super().as_port_values()
        if values["io_sfence_bits_hv"] and values["io_sfence_bits_hg"]:
            raise TransactionValidationError(
                "io_sfence_bits_hv and io_sfence_bits_hg are mutually exclusive"
            )
        return values

    def replace(self, **changes: int) -> "Fence":
        data = {name: getattr(self, name) for name in FENCE_WIDTHS}
        data.update(changes)
        return Fence(**data)


@dataclass(frozen=True)
class Query:
    """One lane's query transaction accepted on a single rising edge."""

    lane: int
    vaddr: int
    from_hw_prefetch: int = 0

    def __post_init__(self) -> None:
        _check_lane(self.lane)
        _uint("vaddr", self.vaddr, VA_WIDTH)
        _bit("from_hw_prefetch", self.from_hw_prefetch)

    def as_port_values(self) -> Dict[str, int]:
        lane = self.lane
        return {
            f"io_requestor_{lane}_req_valid": 1,
            f"io_requestor_{lane}_req_bits_vaddr": self.vaddr,
            f"io_requestor_{lane}_req_bits_fromHwPrefetch": self.from_hw_prefetch,
        }

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "Query":
        """Build from an exact request mapping; missing or unknown keys fail."""
        data = _require_mapping(mapping, "Query")
        allowed = ("lane", "vaddr", "from_hw_prefetch")
        unknown = sorted(str(name) for name in set(data) - set(allowed))
        if unknown:
            raise TransactionValidationError(
                f"Query has unknown field(s): {', '.join(unknown)}"
            )
        missing = sorted(name for name in allowed if name not in data)
        if missing:
            raise TransactionValidationError(
                f"Query is missing required field(s): {', '.join(missing)}"
            )
        return cls(
            lane=data["lane"],
            vaddr=data["vaddr"],
            from_hw_prefetch=data["from_hw_prefetch"],
        )

    def to_mapping(self) -> Dict[str, int]:
        return {
            "lane": self.lane,
            "vaddr": self.vaddr,
            "from_hw_prefetch": self.from_hw_prefetch,
        }

    def validate(self) -> "Query":
        _check_lane(self.lane)
        _uint("vaddr", self.vaddr, VA_WIDTH)
        _bit("from_hw_prefetch", self.from_hw_prefetch)
        return self


@dataclass(frozen=True)
class Fill(_FieldDictMixin):
    """PTW translation return (``io_ptw_resp_*``); all fields default zero."""

    WIDTHS = FILL_WIDTHS

    io_ptw_resp_valid: int = 0
    io_ptw_resp_bits_s2xlate: int = 0
    io_ptw_resp_bits_s1_entry_tag: int = 0
    io_ptw_resp_bits_s1_entry_asid: int = 0
    io_ptw_resp_bits_s1_entry_vmid: int = 0
    io_ptw_resp_bits_s1_entry_n: int = 0
    io_ptw_resp_bits_s1_entry_pbmt: int = 0
    io_ptw_resp_bits_s1_entry_perm_d: int = 0
    io_ptw_resp_bits_s1_entry_perm_a: int = 0
    io_ptw_resp_bits_s1_entry_perm_g: int = 0
    io_ptw_resp_bits_s1_entry_perm_u: int = 0
    io_ptw_resp_bits_s1_entry_perm_x: int = 0
    io_ptw_resp_bits_s1_entry_perm_w: int = 0
    io_ptw_resp_bits_s1_entry_perm_r: int = 0
    io_ptw_resp_bits_s1_entry_level: int = 0
    io_ptw_resp_bits_s1_entry_v: int = 0
    io_ptw_resp_bits_s1_entry_ppn: int = 0
    io_ptw_resp_bits_s1_addr_low: int = 0
    io_ptw_resp_bits_s1_ppn_low_0: int = 0
    io_ptw_resp_bits_s1_ppn_low_1: int = 0
    io_ptw_resp_bits_s1_ppn_low_2: int = 0
    io_ptw_resp_bits_s1_ppn_low_3: int = 0
    io_ptw_resp_bits_s1_ppn_low_4: int = 0
    io_ptw_resp_bits_s1_ppn_low_5: int = 0
    io_ptw_resp_bits_s1_ppn_low_6: int = 0
    io_ptw_resp_bits_s1_ppn_low_7: int = 0
    io_ptw_resp_bits_s1_valididx_0: int = 0
    io_ptw_resp_bits_s1_valididx_1: int = 0
    io_ptw_resp_bits_s1_valididx_2: int = 0
    io_ptw_resp_bits_s1_valididx_3: int = 0
    io_ptw_resp_bits_s1_valididx_4: int = 0
    io_ptw_resp_bits_s1_valididx_5: int = 0
    io_ptw_resp_bits_s1_valididx_6: int = 0
    io_ptw_resp_bits_s1_valididx_7: int = 0
    io_ptw_resp_bits_s1_pteidx_0: int = 0
    io_ptw_resp_bits_s1_pteidx_1: int = 0
    io_ptw_resp_bits_s1_pteidx_2: int = 0
    io_ptw_resp_bits_s1_pteidx_3: int = 0
    io_ptw_resp_bits_s1_pteidx_4: int = 0
    io_ptw_resp_bits_s1_pteidx_5: int = 0
    io_ptw_resp_bits_s1_pteidx_6: int = 0
    io_ptw_resp_bits_s1_pteidx_7: int = 0
    io_ptw_resp_bits_s1_pf: int = 0
    io_ptw_resp_bits_s1_af: int = 0
    io_ptw_resp_bits_s2_entry_tag: int = 0
    io_ptw_resp_bits_s2_entry_vmid: int = 0
    io_ptw_resp_bits_s2_entry_n: int = 0
    io_ptw_resp_bits_s2_entry_pbmt: int = 0
    io_ptw_resp_bits_s2_entry_ppn: int = 0
    io_ptw_resp_bits_s2_entry_perm_d: int = 0
    io_ptw_resp_bits_s2_entry_perm_a: int = 0
    io_ptw_resp_bits_s2_entry_perm_x: int = 0
    io_ptw_resp_bits_s2_entry_perm_w: int = 0
    io_ptw_resp_bits_s2_entry_perm_r: int = 0
    io_ptw_resp_bits_s2_entry_level: int = 0
    io_ptw_resp_bits_s2_gpf: int = 0
    io_ptw_resp_bits_s2_gaf: int = 0
    io_ptw_resp_bits_getGpa: int = 0
    io_ptw_resp_bits_fromHwPrefetch: int = 0

    @property
    def stage_pbmt(self) -> tuple[int, int]:
        """Return the stage-one and stage-two PBMT values."""
        return self.io_ptw_resp_bits_s1_entry_pbmt, self.io_ptw_resp_bits_s2_entry_pbmt

    def as_port_values(self) -> Dict[str, int]:
        values = super().as_port_values()
        if values["io_ptw_resp_bits_s1_entry_vmid"] >> 14:
            raise ValueError("s1_entry_vmid must fit 14 bits")
        return values

    def replace(self, **changes: int) -> "Fill":
        data = {name: getattr(self, name) for name in FILL_WIDTHS}
        data.update(changes)
        return Fill(**data)


@dataclass(frozen=True)
class Redirect(_FieldDictMixin):
    """Single-cycle commit redirect event."""

    WIDTHS = REDIRECT_WIDTHS

    io_redirect_valid: int = 0
    io_redirect_bits_level: int = 0
    io_redirect_bits_robIdx_flag: int = 0
    io_redirect_bits_robIdx_value: int = 0
    io_redirect_bits_robIdx_isFormer: int = 0

    def replace(self, **changes: int) -> "Redirect":
        data = {name: getattr(self, name) for name in REDIRECT_WIDTHS}
        data.update(changes)
        return Redirect(**data)


@dataclass(frozen=True)
class Pending(_FieldDictMixin):
    """ROB pending-pointer level; all-zero encodes no pending item."""

    WIDTHS = PENDING_WIDTHS

    io_robPendingPtr_flag: int = 0
    io_robPendingPtr_value: int = 0
    io_robPendingPtr_isFormer: int = 0

    @property
    def is_none(self) -> bool:
        return (
            self.io_robPendingPtr_flag == 0
            and self.io_robPendingPtr_value == 0
            and self.io_robPendingPtr_isFormer == 0
        )

    def replace(self, **changes: int) -> "Pending":
        data = {name: getattr(self, name) for name in PENDING_WIDTHS}
        data.update(changes)
        return Pending(**data)


@dataclass(frozen=True)
class ResultLane:
    """Observed result channel of one requestor lane in a response cycle."""

    lane: int
    valid: int
    paddr: int
    pbmt: int
    miss: int
    gpf_ld: int
    pf_ld: int
    af_ld: int


@dataclass(frozen=True)
class WalkLane:
    """Observed walk request of one lane in a response cycle."""

    lane: int
    valid: int
    vpn: int
    s2xlate: int
    get_gpa: int
    from_hw_prefetch: int


@dataclass(frozen=True)
class ProtectLane:
    """Observed protect channel of one lane in a response cycle."""

    lane: int
    valid: int
    addr: int
    mode: int


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable outputs sampled after one rising clock edge.

    ``sampled_widths`` records the width actually readable from each output at
    this sampling point.  Expected values stay at specification precision; the
    sampled width is compared separately and never used to mask an expectation.
    """

    cycle: int
    results: Tuple[ResultLane, ResultLane, ResultLane]
    walks: Tuple[WalkLane, WalkLane, WalkLane]
    protects: Tuple[ProtectLane, ProtectLane, ProtectLane]
    raw: Mapping[str, int] = field(default_factory=dict)
    sampled_widths: Mapping[str, int] = field(default_factory=dict)

    def result(self, lane: int) -> ResultLane:
        _check_lane(lane)
        return self.results[lane]

    def walk(self, lane: int) -> WalkLane:
        _check_lane(lane)
        return self.walks[lane]

    def protect(self, lane: int) -> ProtectLane:
        _check_lane(lane)
        return self.protects[lane]

    def sampled_width(self, port: str) -> int:
        try:
            return self.sampled_widths[port]
        except KeyError as exc:
            raise TransactionValidationError(
                f"no sampled width recorded for output '{port}'"
            ) from exc

    def width_mismatches(self, spec_widths: Mapping[str, int]) -> Dict[str, Dict[str, int]]:
        mismatches: Dict[str, Dict[str, int]] = {}
        for port, spec_width in spec_widths.items():
            if port not in self.sampled_widths:
                continue
            actual = self.sampled_widths[port]
            if actual != spec_width:
                mismatches[port] = {"spec_width": spec_width, "sampled_width": actual}
        return mismatches


@dataclass(frozen=True)
class OfferedQuery:
    """A validated query offered to the agent but not yet accepted by the DUT."""

    sequence: int
    query: Query


@dataclass(frozen=True)
class AcceptedQuery:
    """A query accepted on an edge, identified for later response delivery."""

    sequence: int
    query: Query
    accepted_cycle: int


@dataclass(frozen=True)
class ProcessedQuery:
    """Response for one accepted query; sampled widths are preserved per port."""

    accepted: AcceptedQuery
    snapshot: CycleSnapshot
    sampled_widths: Mapping[str, int] = field(default_factory=dict)

    @property
    def query(self) -> Query:
        return self.accepted.query

    @property
    def lane(self) -> int:
        return self.accepted.query.lane

    @property
    def result(self) -> ResultLane:
        return self.snapshot.result(self.lane)

    @property
    def protect(self) -> ProtectLane:
        return self.snapshot.protect(self.lane)

    @property
    def walk(self) -> WalkLane:
        return self.snapshot.walk(self.lane)

    def sampled_width(self, port: str) -> int:
        try:
            return self.sampled_widths[port]
        except KeyError as exc:
            raise TransactionValidationError(
                f"no sampled width recorded for output '{port}'"
            ) from exc


@dataclass(frozen=True)
class ExpectedLaneResult:
    """Independent expected result for one lane held at specification precision."""

    lane: int
    valid: int
    paddr: Optional[int]
    pbmt: Optional[int]
    miss: int
    gpf_ld: int
    pf_ld: int
    af_ld: int
    protect_valid: int
    protect_paddr: Optional[int]
    protect_mode: int
    walk_valid: int = 0
    spec_widths: Mapping[str, int] = field(default_factory=dict)


def expected_direct_result(
    query: Optional[Query],
    *,
    protect_mode: int = 0,
) -> ExpectedLaneResult:
    """Independent specification-precision expectation for a direct-access cycle.

    With all-zero configuration (translation disabled), a valid query returns
    the low 48 address bits as ``paddr`` with zero PBMT, no miss, no read
    exception and protect valid/address aligned.  The expectation is computed
    from the specification width and is never derived from sampled DUT output.
    """
    mode = _uint("protect_mode", protect_mode, PROTECT_MODE_WIDTH)
    spec_widths = {
        "valid": 1,
        "paddr": PA_WIDTH,
        "pbmt": PBMT_WIDTH,
        "miss": 1,
        "gpf_ld": 1,
        "pf_ld": 1,
        "af_ld": 1,
        "protect_valid": 1,
        "protect_paddr": PA_WIDTH,
        "protect_mode": PROTECT_MODE_WIDTH,
        "walk_valid": 1,
    }
    if query is None:
        return ExpectedLaneResult(
            lane=0,
            valid=0,
            paddr=None,
            pbmt=None,
            miss=0,
            gpf_ld=0,
            pf_ld=0,
            af_ld=0,
            protect_valid=0,
            protect_paddr=None,
            protect_mode=mode,
            walk_valid=0,
            spec_widths=spec_widths,
        )
    query.validate()
    paddr = query.vaddr & ((1 << PA_WIDTH) - 1)
    return ExpectedLaneResult(
        lane=query.lane,
        valid=1,
        paddr=paddr,
        pbmt=0,
        miss=0,
        gpf_ld=0,
        pf_ld=0,
        af_ld=0,
        protect_valid=1,
        protect_paddr=paddr,
        protect_mode=mode,
        walk_valid=0,
        spec_widths=spec_widths,
    )


def normalize_queries(queries: Iterable[Query]) -> Tuple[Query, ...]:
    """Validate query objects and reject duplicate lanes on one edge."""
    out = []
    seen = set()
    for query in queries:
        if not isinstance(query, Query):
            raise TypeError(f"queries must be Query objects, got {type(query).__name__}")
        if query.lane in seen:
            raise TransactionValidationError(
                f"duplicate query for lane {query.lane} on the same edge"
            )
        seen.add(query.lane)
        out.append(query)
    return tuple(out)


def queries_from_mapping(mapping: Mapping[int, Any]) -> Tuple[Query, ...]:
    """Build validated queries from ``{lane: (vaddr, prefetch)}`` or Query values."""
    if not isinstance(mapping, Mapping):
        raise TransactionValidationError(
            f"queries mapping must be a mapping, got {type(mapping).__name__}"
        )
    out = []
    for lane in sorted(mapping):
        item = mapping[lane]
        if isinstance(item, Query):
            if item.lane != lane:
                raise TransactionValidationError(f"Query lane {item.lane} placed under key {lane}")
            out.append(item)
        elif isinstance(item, Mapping):
            data = dict(item)
            data["lane"] = lane
            out.append(Query.from_mapping(data))
        elif isinstance(item, Iterable) and not isinstance(item, (str, bytes)):
            values = tuple(item)
            if len(values) == 1:
                out.append(Query(lane=lane, vaddr=values[0]))
            elif len(values) == 2:
                out.append(Query(lane=lane, vaddr=values[0], from_hw_prefetch=values[1]))
            else:
                raise TransactionValidationError(
                    f"query for lane {lane} must be (vaddr,) or (vaddr, prefetch)"
                )
        else:
            out.append(Query(lane=lane, vaddr=item))
    return normalize_queries(out)
