"""Transaction types and legal-domain validation for PTWFilterEntry_2.

Sources: PTWFilterEntry_2/component_spec.md port table and contract, plus the
specified fixed structure in docs/spec/design/PTWFilterEntry_2.md (8 slots,
vpn 38 bit, s2xlate 2 bit, asid 16 bit, vmid 14 bit).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Optional


def _check_int(name, value, width):
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} out of {width}-bit range")
    return value


def _from_mapping(cls, mapping, *, required, optional=()):
    """Build a transaction from a mapping, rejecting unknown/missing fields."""
    if not isinstance(mapping, Mapping):
        raise TypeError(
            f"{cls.__name__} fields must be a mapping, got {type(mapping).__name__}"
        )
    keys = set(mapping)
    allowed = set(required) | set(optional)
    unknown = keys - allowed
    if unknown:
        raise ValueError(f"{cls.__name__} has unknown fields: {sorted(unknown)}")
    missing = set(required) - keys
    if missing:
        raise ValueError(f"{cls.__name__} missing required fields: {sorted(missing)}")
    return cls(**dict(mapping))


@dataclass(frozen=True)
class TLBRequest:
    """One upstream TLB request driven on io_tlb_req_{0,1}."""

    vpn: int
    s2xlate: int = 0
    getGpa: int = 0
    fromHwPrefetch: int = 0

    def __post_init__(self):
        _check_int("vpn", self.vpn, 38)
        _check_int("s2xlate", self.s2xlate, 2)
        _check_int("getGpa", self.getGpa, 1)
        _check_int("fromHwPrefetch", self.fromHwPrefetch, 1)

    @property
    def key(self):
        return (self.vpn, self.s2xlate)

    @classmethod
    def from_mapping(cls, mapping):
        return _from_mapping(
            cls,
            mapping,
            required=("vpn",),
            optional=("s2xlate", "getGpa", "fromHwPrefetch"),
        )


@dataclass(frozen=True)
class PTWResponse:
    """One parent PTW response driven on io_ptw_resp_* when present."""

    s2xlate: int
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
        for name, width in (
            ("s2xlate", 2),
            ("s1_entry_tag", 35),
            ("s1_entry_asid", 16),
            ("s1_entry_vmid", 14),
            ("s1_entry_n", 1),
            ("s1_entry_perm_g", 1),
            ("s1_entry_level", 2),
            ("s1_addr_low", 3),
            ("s1_valididx", 8),
            ("s2_entry_tag", 38),
            ("s2_entry_vmid", 14),
            ("s2_entry_n", 1),
            ("s2_entry_level", 2),
        ):
            _check_int(name, getattr(self, name), width)

    @classmethod
    def from_mapping(cls, mapping):
        return _from_mapping(
            cls,
            mapping,
            required=("s2xlate",),
            optional=(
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
            ),
        )


@dataclass(frozen=True)
class CycleInputs:
    """Complete input set for one sampling edge.

    CSR fields left as None resolve to the environment's stable CSR context.
    Presence of req0/req1/resp sets the corresponding valid pin to 1.
    """

    req0: Optional[TLBRequest] = None
    req1: Optional[TLBRequest] = None
    ready: int = 0
    resp: Optional[PTWResponse] = None
    flush: int = 0
    reset: int = 0
    satp_asid: Optional[int] = None
    vsatp_asid: Optional[int] = None
    hgatp_vmid: Optional[int] = None

    def __post_init__(self):
        _check_int("ready", self.ready, 1)
        _check_int("flush", self.flush, 1)
        _check_int("reset", self.reset, 1)
        for name in ("req0", "req1", "resp"):
            value = getattr(self, name)
            if value is not None and not isinstance(
                value, TLBRequest if name != "resp" else PTWResponse
            ):
                raise TypeError(f"{name} has wrong transaction type: {type(value).__name__}")
        for name in ("satp_asid", "vsatp_asid", "hgatp_vmid"):
            value = getattr(self, name)
            if value is not None:
                _check_int(name, value, 16)

    @classmethod
    def from_mapping(cls, mapping):
        return _from_mapping(
            cls,
            mapping,
            required=(),
            optional=(
                "req0",
                "req1",
                "ready",
                "resp",
                "flush",
                "reset",
                "satp_asid",
                "vsatp_asid",
                "hgatp_vmid",
            ),
        )

    def with_csr(self, csr):
        """Return a copy with unset CSR fields filled from ``csr``."""
        return CycleInputs(
            req0=self.req0,
            req1=self.req1,
            ready=self.ready,
            resp=self.resp,
            flush=self.flush,
            reset=self.reset,
            satp_asid=csr["satp_asid"] if self.satp_asid is None else self.satp_asid,
            vsatp_asid=csr["vsatp_asid"] if self.vsatp_asid is None else self.vsatp_asid,
            hgatp_vmid=csr["hgatp_vmid"] if self.hgatp_vmid is None else self.hgatp_vmid,
        )


@dataclass(frozen=True)
class OutputSnapshot:
    """Immutable pre-edge sampling of all DUT output ports."""

    valid: int
    vpn: int
    s2xlate: int
    refill: int
    getGpa: int
    fromHwPrefetch: int
    widths: dict = field(compare=False)

    @classmethod
    def from_sample(cls, bundle_value):
        values = {}
        widths = {}
        for name in ("ptw_req_0_valid", "ptw_req_0_vpn", "ptw_req_0_s2xlate",
                     "refill", "getGpa", "fromHwPrefetch"):
            word = bundle_value[name]
            widths[name] = word.width
            values[name] = word.as_int()
        return cls(
            valid=values["ptw_req_0_valid"],
            vpn=values["ptw_req_0_vpn"],
            s2xlate=values["ptw_req_0_s2xlate"],
            refill=values["refill"],
            getGpa=values["getGpa"],
            fromHwPrefetch=values["fromHwPrefetch"],
            widths=widths,
        )

    def as_dict(self):
        return {
            "valid": self.valid,
            "vpn": self.vpn,
            "s2xlate": self.s2xlate,
            "refill": self.refill,
            "getGpa": self.getGpa,
            "fromHwPrefetch": self.fromHwPrefetch,
        }

    def with_field(self, name, value):
        """Derive a single-field variant for comparator self-checks."""
        values = self.as_dict()
        if name not in values:
            raise KeyError(f"unknown output field: {name}")
        values[name] = value
        return OutputSnapshot(
            valid=values["valid"],
            vpn=values["vpn"],
            s2xlate=values["s2xlate"],
            refill=values["refill"],
            getGpa=values["getGpa"],
            fromHwPrefetch=values["fromHwPrefetch"],
            widths=dict(self.widths),
        )


@dataclass(frozen=True)
class RequestOutcome:
    """One upstream request cycle, separating offered from accepted.

    ``offered`` means the environment drove ``req_valid=1`` on the requested
    lane.  ``accepted`` means the independent model observed the entry enter a
    slot at the sampling edge; ``duplicate``/``overflow`` explain suppression.
    """

    lane: int
    request: TLBRequest
    offered: bool
    accepted: bool
    duplicate: bool
    overflow: bool
    slot: Optional[int]
    observation: object = field(repr=False, compare=False)


@dataclass(frozen=True)
class ResponseOutcome:
    """One parent response cycle, separating response return from completion.

    ``returned`` is the DUT's sampled pre-edge ``io_refill`` (1 when a stored
    entry matched this response); ``expected`` is the independent expectation
    at specification precision and ``widths`` is the sampled output width of
    this run.  ``released_keys``/``released_slots`` record what the edge freed;
    completion is only established by a subsequent ``finish`` check.
    """

    response: PTWResponse
    returned: int
    released_keys: tuple
    released_slots: tuple
    widths: dict = field(compare=False)
    expected: object = field(repr=False, compare=False)
    observation: object = field(repr=False, compare=False)
