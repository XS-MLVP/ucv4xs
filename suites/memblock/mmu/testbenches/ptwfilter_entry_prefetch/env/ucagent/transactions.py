"""Transaction and cycle-stimulus types for PTWFilterEntry_3.

Field widths follow the real port list and docs/spec/design/PTWFilterEntry_3.md.
Constructors reject out-of-range values at the transaction boundary so an
invalid vector cannot be mistaken for a legal DUT scenario.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field


class TransactionValidationError(ValueError):
    """Raised when a public transaction mapping has unknown or missing fields."""


TLB_REQUEST_FIELDS = (
    "valid",
    "vpn",
    "s2xlate",
    "getGpa",
    "fromHwPrefetch",
)
CSR_FIELDS = ("satp_asid", "vsatp_asid", "hgatp_vmid")
RESPONSE_FIELDS = (
    "valid",
    "s2xlate",
    "s1_entry_tag",
    "s1_entry_asid",
    "s1_entry_vmid",
    "s1_entry_n",
    "s1_entry_perm_g",
    "s1_entry_level",
    "s1_addr_low",
    "s1_valididx",
    "s2_entry_tag",
    "s2_entry_vmid",
    "s2_entry_n",
    "s2_entry_level",
)


def validate_transaction_fields(kind, values, required_fields):
    """Accept a complete mapping with exactly the declared fields.

    Unknown keys and missing keys are both rejected; absent fields are never
    filled with zero at the public transaction boundary.
    """
    if not isinstance(values, Mapping):
        raise TypeError(f"{kind} must be a mapping, got {type(values).__name__}")
    keys = set(values)
    required = set(required_fields)
    missing = sorted(required - keys)
    unknown = sorted(keys - required)
    if missing or unknown:
        raise TransactionValidationError(
            f"{kind} field mismatch: missing={missing}, unknown={unknown}"
        )
    return dict(values)


def _require_bit(name, value):
    if type(value) is not int or value not in (0, 1):
        raise ValueError(f"{name} must be 0 or 1, got {value!r}")


def _require_uint(name, value, width):
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} must be a {width}-bit unsigned int, got {value!r}")


@dataclass(frozen=True)
class TlbRequest:
    """One lane of the prefetch request input (no input ready)."""

    valid: int = 0
    vpn: int = 0
    s2xlate: int = 0
    getGpa: int = 0
    fromHwPrefetch: int = 0

    def __post_init__(self):
        _require_bit("tlb_req.valid", self.valid)
        _require_uint("tlb_req.vpn", self.vpn, 38)
        _require_uint("tlb_req.s2xlate", self.s2xlate, 2)
        _require_bit("tlb_req.getGpa", self.getGpa)
        _require_bit("tlb_req.fromHwPrefetch", self.fromHwPrefetch)

    @property
    def key(self):
        return (self.vpn, self.s2xlate)

    @classmethod
    def from_mapping(cls, values):
        fields = validate_transaction_fields("tlb_request", values, TLB_REQUEST_FIELDS)
        return cls(**fields)


@dataclass(frozen=True)
class Csr:
    satp_asid: int = 0
    vsatp_asid: int = 0
    hgatp_vmid: int = 0

    def __post_init__(self):
        _require_uint("csr.satp_asid", self.satp_asid, 16)
        _require_uint("csr.vsatp_asid", self.vsatp_asid, 16)
        _require_uint("csr.hgatp_vmid", self.hgatp_vmid, 16)

    @classmethod
    def from_mapping(cls, values):
        fields = validate_transaction_fields("csr", values, CSR_FIELDS)
        return cls(**fields)


@dataclass(frozen=True)
class Response:
    """One PTW response beat (input side, no response ready)."""

    valid: int = 0
    s2xlate: int = 0
    s1_entry_tag: int = 0
    s1_entry_asid: int = 0
    s1_entry_vmid: int = 0
    s1_entry_n: int = 0
    s1_entry_perm_g: int = 0
    s1_entry_level: int = 0
    s1_addr_low: int = 0
    s1_valididx: int = 0
    s2_entry_tag: int = 0
    s2_entry_vmid: int = 0
    s2_entry_n: int = 0
    s2_entry_level: int = 0

    def __post_init__(self):
        _require_bit("resp.valid", self.valid)
        _require_uint("resp.s2xlate", self.s2xlate, 2)
        _require_uint("resp.s1_entry_tag", self.s1_entry_tag, 35)
        _require_uint("resp.s1_entry_asid", self.s1_entry_asid, 16)
        _require_uint("resp.s1_entry_vmid", self.s1_entry_vmid, 14)
        _require_bit("resp.s1_entry_n", self.s1_entry_n)
        _require_bit("resp.s1_entry_perm_g", self.s1_entry_perm_g)
        _require_uint("resp.s1_entry_level", self.s1_entry_level, 2)
        _require_uint("resp.s1_addr_low", self.s1_addr_low, 3)
        _require_uint("resp.s1_valididx", self.s1_valididx, 8)
        _require_uint("resp.s2_entry_tag", self.s2_entry_tag, 38)
        _require_uint("resp.s2_entry_vmid", self.s2_entry_vmid, 14)
        _require_bit("resp.s2_entry_n", self.s2_entry_n)
        _require_uint("resp.s2_entry_level", self.s2_entry_level, 2)

    @classmethod
    def from_mapping(cls, values):
        fields = validate_transaction_fields("response", values, RESPONSE_FIELDS)
        return cls(**fields)


@dataclass(frozen=True)
class CycleInputs:
    """All input pins for one rising edge (unused fields default to zero)."""

    reset: int = 0
    flush: int = 0
    ready: int = 0
    csr: Csr = field(default_factory=Csr)
    tlb_req_0: TlbRequest = field(default_factory=TlbRequest)
    tlb_req_1: TlbRequest = field(default_factory=TlbRequest)
    tlb_req_2: TlbRequest = field(default_factory=TlbRequest)
    response: Response = field(default_factory=Response)

    def __post_init__(self):
        _require_bit("cycle.reset", self.reset)
        _require_bit("cycle.flush", self.flush)
        _require_bit("cycle.ready", self.ready)
        if not isinstance(self.csr, Csr):
            raise TypeError("cycle.csr must be a Csr")
        if not isinstance(self.response, Response):
            raise TypeError("cycle.response must be a Response")
        for lane, req in enumerate(self.tlb_requests()):
            if not isinstance(req, TlbRequest):
                raise TypeError(f"cycle.tlb_req_{lane} must be a TlbRequest")

    def tlb_requests(self):
        return (self.tlb_req_0, self.tlb_req_1, self.tlb_req_2)


@dataclass(frozen=True)
class CycleOutputs:
    """Decoded pre-edge output snapshot for one cycle."""

    ptw_req_valid: int
    ptw_req_vpn: int
    ptw_req_s2xlate: int
    refill: int
    getGpa: int
    fromHwPrefetch: int
    widths: dict = field(default_factory=dict, compare=False)

    def as_dict(self):
        return {
            "ptw_req_valid": self.ptw_req_valid,
            "ptw_req_vpn": self.ptw_req_vpn,
            "ptw_req_s2xlate": self.ptw_req_s2xlate,
            "refill": self.refill,
            "getGpa": self.getGpa,
            "fromHwPrefetch": self.fromHwPrefetch,
        }


@dataclass(frozen=True)
class RequestOffer:
    """Outcome of offering one TLB request beat.

    ``emitted`` records that a legal request was placed on the sampled edge;
    ``accepted`` is the independent model decision that the entry was actually
    allocated.  Acceptance is distinct from emission, from PTW consumption and
    from any later response completion.
    """

    lane: int
    request: TlbRequest
    cycle: int
    emitted: bool
    accepted: bool
    suppression: str | None
    result: object = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class IssueObservation:
    """Observed PTW request handshake (valid && ready on the rising edge)."""

    key: tuple
    cycle: int
    result: object = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class ResponseObservation:
    """One delivered PTW response beat with sampled widths and oracle result.

    ``sampled_widths`` records the widths actually returned by the snapshot.
    ``spec_widths`` keeps the independent specification widths used by the
    expected values; it is never replaced by the sampled widths.
    """

    response: Response
    cycle: int
    refill: int
    getGpa: int
    fromHwPrefetch: int
    sampled_widths: dict
    spec_widths: dict
    result: object = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class FinishReport:
    """Conservation summary produced by ``env.finish``."""

    accepted_total: int
    issued_total: int
    response_beats: int
    refill_total: int
    released_total: int
    cancelled_total: int
    outstanding: int
    outstanding_keys: tuple
    conserved: bool
