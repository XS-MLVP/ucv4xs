"""Transaction and request types for the TLBFA interface contract.

The field names and widths follow TLBFA/component_spec.md appendix A and the
registered design/verification specifications.  Nothing here knows about the
DUT signals, the driver, the monitor or the reference model; constructors
reject illegal field widths so a malformed request cannot silently become a
zero-extended hardware stimulus.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


def _to_int(value, width: int, name: str) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer, got {value!r}")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name} out of {width}-bit range: {value!r}")
    return value


PERM_FIELDS = ("pf", "af", "v", "d", "a", "u", "x", "w", "r")
G_PERM_FIELDS = ("pf", "af", "d", "a", "x", "w", "r")

PAYLOAD_FIELDS = (
    "ppn",
    "pbmt",
    "g_pbmt",
    *(f"perm_{name}" for name in PERM_FIELDS),
    *(f"g_perm_{name}" for name in G_PERM_FIELDS),
    "s2xlate",
)

OUTPUT_FIELDS = ("hit", "multi_hit", *PAYLOAD_FIELDS, "touch_valid", "touch_bits")

# Specification widths from TLBFA/component_spec.md appendix A.  These stay
# fixed at the specification precision even when a sampled port is narrower.
OUTPUT_WIDTHS = {
    "hit": 1,
    "multi_hit": 1,
    "ppn": 36,
    "pbmt": 2,
    "g_pbmt": 2,
    **{f"perm_{name}": 1 for name in PERM_FIELDS},
    **{f"g_perm_{name}": 1 for name in G_PERM_FIELDS},
    "s2xlate": 2,
    "touch_valid": 1,
    "touch_bits": 6,
}

LEGAL_WAY_COUNT = 48


def _strict_field_mapping(cls_name: str, values, fields, *, optional=()) -> dict:
    """Require exactly the declared fields; reject unknown and missing keys."""
    if not isinstance(values, Mapping):
        raise TypeError(
            f"{cls_name} fields must be a mapping, got {type(values).__name__}"
        )
    keys = set(values)
    declared = set(fields)
    optional_set = set(optional)
    unknown = sorted(keys - declared)
    if unknown:
        raise ValueError(f"{cls_name} has unknown field(s): {unknown}")
    missing = sorted(declared - keys - optional_set)
    if missing:
        raise ValueError(f"{cls_name} is missing required field(s): {missing}")
    return dict(values)


@dataclass(frozen=True)
class Context:
    """Realtime CSR context inputs sampled on every rising edge."""

    satp_asid: int = 0
    vsatp_asid: int = 0
    hgatp_vmid: int = 0
    mbmc_BME: int = 0
    mbmc_CMODE: int = 0
    priv_fenceVirt: int = 0
    pfRefresh_enable: int = 0

    _WIDTHS = {
        "satp_asid": 16,
        "vsatp_asid": 16,
        "hgatp_vmid": 16,
        "mbmc_BME": 1,
        "mbmc_CMODE": 1,
        "priv_fenceVirt": 1,
        "pfRefresh_enable": 1,
    }

    def __post_init__(self):
        for name, width in self._WIDTHS.items():
            object.__setattr__(self, name, _to_int(getattr(self, name), width, name))

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in self._WIDTHS}

    @classmethod
    def from_mapping(cls, values) -> "Context":
        data = _strict_field_mapping(
            "Context", values, tuple(cls.__dataclass_fields__)
        )
        return cls(**data)

    def replace(self, **changes) -> "Context":
        values = self.as_dict()
        values.update(changes)
        return Context(**values)


@dataclass(frozen=True)
class LookupRequest:
    """One lookup request sampled on a rising edge (valid=1 by default)."""

    vpn: int = 0
    s2xlate: int = 0
    valid: int = 1

    def __post_init__(self):
        object.__setattr__(self, "vpn", _to_int(self.vpn, 38, "vpn"))
        object.__setattr__(self, "s2xlate", _to_int(self.s2xlate, 2, "s2xlate"))
        object.__setattr__(self, "valid", _to_int(self.valid, 1, "valid"))

    @classmethod
    def from_mapping(cls, values) -> "LookupRequest":
        data = _strict_field_mapping(
            "LookupRequest", values, tuple(cls.__dataclass_fields__)
        )
        return cls(**data)


@dataclass(frozen=True)
class SfenceRequest:
    """One sfence maintenance request; invalid requests keep payload fields."""

    valid: int = 1
    rs1: int = 0
    rs2: int = 0
    addr: int = 0
    id: int = 0
    hv: int = 0
    hg: int = 0

    _WIDTHS = {
        "valid": 1,
        "rs1": 1,
        "rs2": 1,
        "addr": 50,
        "id": 16,
        "hv": 1,
        "hg": 1,
    }

    def __post_init__(self):
        for name, width in self._WIDTHS.items():
            object.__setattr__(self, name, _to_int(getattr(self, name), width, name))

    @classmethod
    def from_mapping(cls, values) -> "SfenceRequest":
        data = _strict_field_mapping(
            "SfenceRequest", values, tuple(cls.__dataclass_fields__)
        )
        return cls(**data)

    def flat_port_values(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in self._WIDTHS}


FILL_SCALAR_WIDTHS = {
    "s1_entry_tag": 35,
    "s1_entry_asid": 16,
    "s1_entry_vmid": 14,
    "s1_entry_n": 1,
    "s1_entry_pbmt": 2,
    "s1_entry_perm_d": 1,
    "s1_entry_perm_a": 1,
    "s1_entry_perm_g": 1,
    "s1_entry_perm_u": 1,
    "s1_entry_perm_x": 1,
    "s1_entry_perm_w": 1,
    "s1_entry_perm_r": 1,
    "s1_entry_level": 2,
    "s1_entry_v": 1,
    "s1_entry_ppn": 41,
    "s1_pf": 1,
    "s1_af": 1,
    "s2_entry_tag": 38,
    "s2_entry_vmid": 14,
    "s2_entry_n": 1,
    "s2_entry_pbmt": 2,
    "s2_entry_ppn": 38,
    "s2_entry_perm_d": 1,
    "s2_entry_perm_a": 1,
    "s2_entry_perm_x": 1,
    "s2_entry_perm_w": 1,
    "s2_entry_perm_r": 1,
    "s2_entry_level": 2,
    "s2_gpf": 1,
    "s2_gaf": 1,
    "fromHwPrefetch": 1,
}

FILL_SCALAR_FIELDS = tuple(FILL_SCALAR_WIDTHS)


@dataclass(frozen=True)
class FillRequest:
    """One fill request (valid=1 by default) carrying the two-stage data.

    ``s1_ppn_low`` holds the eight 3-bit sub-entry low PPN values and
    ``s1_valididx`` / ``s1_pteidx`` hold the two 8-bit per-sub-entry bitmaps.
    """

    wayIdx: int = 0
    s2xlate: int = 0
    valid: int = 1
    s1_entry_tag: int = 0
    s1_entry_asid: int = 0
    s1_entry_vmid: int = 0
    s1_entry_n: int = 0
    s1_entry_pbmt: int = 0
    s1_entry_perm_d: int = 0
    s1_entry_perm_a: int = 0
    s1_entry_perm_g: int = 0
    s1_entry_perm_u: int = 0
    s1_entry_perm_x: int = 0
    s1_entry_perm_w: int = 0
    s1_entry_perm_r: int = 0
    s1_entry_level: int = 0
    s1_entry_v: int = 0
    s1_entry_ppn: int = 0
    s1_ppn_low: tuple[int, ...] = (0, 0, 0, 0, 0, 0, 0, 0)
    s1_valididx: int = 0
    s1_pteidx: int = 0
    s1_pf: int = 0
    s1_af: int = 0
    s2_entry_tag: int = 0
    s2_entry_vmid: int = 0
    s2_entry_n: int = 0
    s2_entry_pbmt: int = 0
    s2_entry_ppn: int = 0
    s2_entry_perm_d: int = 0
    s2_entry_perm_a: int = 0
    s2_entry_perm_x: int = 0
    s2_entry_perm_w: int = 0
    s2_entry_perm_r: int = 0
    s2_entry_level: int = 0
    s2_gpf: int = 0
    s2_gaf: int = 0
    fromHwPrefetch: int = 0
    allow_oob_way: bool = False

    def __post_init__(self):
        if not isinstance(self.allow_oob_way, bool):
            raise TypeError(
                f"allow_oob_way must be a bool, got {self.allow_oob_way!r}"
            )
        way = _to_int(self.wayIdx, 6, "wayIdx")
        if way >= LEGAL_WAY_COUNT and not self.allow_oob_way:
            raise ValueError(
                f"wayIdx {way} is outside the legal 0..{LEGAL_WAY_COUNT - 1} "
                "way range; pass allow_oob_way=True only for explicit "
                "out-of-domain negative stimulus"
            )
        object.__setattr__(self, "wayIdx", way)
        object.__setattr__(self, "s2xlate", _to_int(self.s2xlate, 2, "s2xlate"))
        object.__setattr__(self, "valid", _to_int(self.valid, 1, "valid"))
        for name, width in FILL_SCALAR_WIDTHS.items():
            object.__setattr__(self, name, _to_int(getattr(self, name), width, name))
        object.__setattr__(self, "s1_valididx", _to_int(self.s1_valididx, 8, "s1_valididx"))
        object.__setattr__(self, "s1_pteidx", _to_int(self.s1_pteidx, 8, "s1_pteidx"))
        low = tuple(self.s1_ppn_low)
        if len(low) != 8:
            raise ValueError(f"s1_ppn_low must have 8 entries, got {len(low)}")
        low = tuple(_to_int(v, 3, f"s1_ppn_low[{i}]") for i, v in enumerate(low))
        object.__setattr__(self, "s1_ppn_low", low)

    @classmethod
    def from_mapping(cls, values) -> "FillRequest":
        data = _strict_field_mapping(
            "FillRequest",
            values,
            tuple(cls.__dataclass_fields__),
            optional=("allow_oob_way",),
        )
        return cls(**data)

    def replace(self, **changes) -> "FillRequest":
        values = {name: getattr(self, name) for name in self.__dataclass_fields__}
        values.update(changes)
        return FillRequest(**values)

    def flat_port_values(self) -> dict[str, int]:
        values = {
            "wayIdx": self.wayIdx,
            "s2xlate": self.s2xlate,
            "valid": self.valid,
        }
        for name in FILL_SCALAR_FIELDS:
            values[name] = getattr(self, name)
        for i in range(8):
            values[f"s1_ppn_low_{i}"] = self.s1_ppn_low[i]
            values[f"s1_valididx_{i}"] = (self.s1_valididx >> i) & 1
            values[f"s1_pteidx_{i}"] = (self.s1_pteidx >> i) & 1
        return values


@dataclass(frozen=True)
class CycleRequest:
    """All channel inputs presented to one rising clock edge."""

    lookup: LookupRequest = field(default_factory=lambda: LookupRequest(valid=0))
    fill: FillRequest = field(default_factory=lambda: FillRequest(valid=0))
    sfence: SfenceRequest = field(default_factory=lambda: SfenceRequest(valid=0))
    context: Context = field(default_factory=Context)
    pf_clear: int = 0

    def __post_init__(self):
        object.__setattr__(self, "pf_clear", _to_int(self.pf_clear, 1, "pf_clear"))

    @classmethod
    def idle(cls, context: Context | None = None, pf_clear: int = 0) -> "CycleRequest":
        return cls(context=context or Context(), pf_clear=pf_clear)

    @classmethod
    def from_mapping(cls, values) -> "CycleRequest":
        data = _strict_field_mapping(
            "CycleRequest", values, tuple(cls.__dataclass_fields__)
        )
        for key, request_type in (
            ("lookup", LookupRequest),
            ("fill", FillRequest),
            ("sfence", SfenceRequest),
            ("context", Context),
        ):
            if isinstance(data[key], Mapping):
                data[key] = request_type.from_mapping(data[key])
        return cls(**data)


@dataclass(frozen=True)
class MinimalMode0Transaction:
    """Minimal legal level-0/N=0 mode-0 fill plus matching lookup.

    The transaction follows TLBFA/component_spec.md P-FILL/P-READ and the
    verification specification's S-FILL-MODE0/S-PPN-ATTR minimal sample.  Its
    expected values are fixed answers computed by the dedicated independent
    formula below, not from the DUT or the reference model.
    """

    way: int
    vpn: int
    subentry: int
    context: Context
    fill: FillRequest
    lookup: LookupRequest
    expected_hit: int
    expected_ppn: int
    expected_fill_touch_bits: int
    expected_read_touch_bits: int


def mode0_tag_from_vpn(vpn: int) -> int:
    """Level-0 N=0 35-bit tag: the specification compares VPN[37:3]."""
    return _to_int(vpn, 38, "vpn") >> 3


def independent_mode0_expected_ppn(s1_entry_ppn: int, s1_ppn_low, vpn: int) -> int:
    """Fixed-answer P-READ rule for a mode-0 level-0 N=0 entry.

    P-FILL keeps s1_entry_ppn[32:0] as the PPN body and each 3-bit sub-entry
    low value; P-READ concatenates body<<3 with the low value selected by
    VPN[2:0].  s1_entry_ppn[40:33] must not influence the result.
    """
    body = _to_int(s1_entry_ppn, 41, "s1_entry_ppn") & ((1 << 33) - 1)
    low = tuple(s1_ppn_low)
    if len(low) != 8:
        raise ValueError(f"s1_ppn_low must have 8 entries, got {len(low)}")
    low = tuple(_to_int(v, 3, f"s1_ppn_low[{i}]") for i, v in enumerate(low))
    sub = _to_int(vpn, 38, "vpn") & 0x7
    return (body << 3) | low[sub]


def build_minimal_mode0_transaction(
    *,
    way: int = 0,
    vpn: int = 0x00040,
    asid: int = 0x1,
    ppn: int = 0x1234,
    ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
    ppn_high_bits: int = 0,
) -> MinimalMode0Transaction:
    """Build one minimal legal mode-0 transaction with independent expected."""
    vpn_int = _to_int(vpn, 38, "vpn")
    way_int = _to_int(way, 6, "wayIdx")
    if way_int >= LEGAL_WAY_COUNT:
        raise ValueError(
            f"minimal legal transaction requires wayIdx 0..{LEGAL_WAY_COUNT - 1}, "
            f"got {way_int}"
        )
    sub = vpn_int & 0x7
    tag = mode0_tag_from_vpn(vpn_int)
    low = tuple(_to_int(v, 3, f"ppn_low[{i}]") for i, v in enumerate(ppn_low))
    if len(low) != 8:
        raise ValueError(f"ppn_low must have 8 entries, got {len(low)}")
    s1_ppn = (_to_int(ppn_high_bits, 8, "ppn_high_bits") << 33) | _to_int(
        ppn, 33, "ppn"
    )
    context = Context(satp_asid=asid)
    fill = FillRequest(
        wayIdx=way_int,
        s2xlate=0,
        valid=1,
        s1_entry_tag=tag,
        s1_entry_asid=asid,
        s1_entry_level=0,
        s1_entry_n=0,
        s1_entry_ppn=s1_ppn,
        s1_ppn_low=low,
        s1_valididx=1 << sub,
        s1_pteidx=0,
        s1_entry_v=1,
        s1_entry_perm_r=1,
        s1_entry_perm_w=1,
        s1_entry_perm_x=1,
        s1_entry_pbmt=1,
        s2_entry_pbmt=2,
    )
    lookup = LookupRequest(vpn=vpn_int, s2xlate=0, valid=1)
    expected_ppn = independent_mode0_expected_ppn(s1_ppn, low, vpn_int)
    return MinimalMode0Transaction(
        way=way_int,
        vpn=vpn_int,
        subentry=sub,
        context=context,
        fill=fill,
        lookup=lookup,
        expected_hit=1,
        expected_ppn=expected_ppn,
        expected_fill_touch_bits=way_int,
        expected_read_touch_bits=way_int,
    )


def idle_context_mapping(context: Context) -> Mapping[str, int]:
    return context.as_dict()
