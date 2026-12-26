"""Transaction definitions and legal-domain validation for TLBFA_1."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields as dataclass_fields
from typing import Any

LANE_COUNT = 4
WAY_COUNT = 48

CSR_FIELD_WIDTHS: dict[str, int] = {
    "satp_asid": 16,
    "vsatp_asid": 16,
    "hgatp_vmid": 16,
    "mbmc_BME": 1,
    "mbmc_CMODE": 1,
    "priv_fenceVirt": 1,
    "pfRefresh_enable": 1,
    "pf_clear": 1,
}


def validate_uint(name: str, value: int, width: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value:#x} does not fit in {width} bits")


def _int_in_range(name: str, value: int, low: int, high_exclusive: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if not low <= value < high_exclusive:
        raise ValueError(
            f"{name}={value!r} outside {low}..{high_exclusive - 1}"
        )


def validate_csr_fields(fields: Mapping[str, Any]) -> dict[str, int]:
    unknown = sorted(set(fields) - set(CSR_FIELD_WIDTHS))
    if unknown:
        raise KeyError(f"unknown CSR field(s): {unknown}")
    validated: dict[str, int] = {}
    for name, value in fields.items():
        validate_uint(name, value, CSR_FIELD_WIDTHS[name])
        validated[name] = value
    return validated


def _from_mapping(cls, mapping: Mapping[str, Any], required: tuple[str, ...]):
    if not isinstance(mapping, Mapping):
        raise TypeError(
            f"{cls.__name__} mapping must be a mapping, "
            f"got {type(mapping).__name__}"
        )
    allowed = {field.name for field in dataclass_fields(cls)}
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        raise KeyError(f"{cls.__name__} has unknown field(s): {unknown}")
    missing = sorted(set(required) - set(mapping))
    if missing:
        raise KeyError(f"{cls.__name__} missing required field(s): {missing}")
    return cls(**dict(mapping))


@dataclass(frozen=True)
class ReadRequest:
    """One valid read-lane request sampled on a rising clock edge."""

    lane: int
    vpn: int
    s2xlate: int = 0
    from_hw_prefetch: int = 0

    def __post_init__(self) -> None:
        _int_in_range("lane", self.lane, 0, LANE_COUNT)
        validate_uint("vpn", self.vpn, 38)
        validate_uint("s2xlate", self.s2xlate, 2)
        validate_uint("from_hw_prefetch", self.from_hw_prefetch, 1)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "ReadRequest":
        return _from_mapping(cls, mapping, ("lane", "vpn"))

    def signals(self) -> dict[str, int]:
        return {
            "valid": 1,
            "vpn": self.vpn,
            "s2xlate": self.s2xlate,
            "from_hw_prefetch": self.from_hw_prefetch,
        }


@dataclass(frozen=True)
class WriteRequest:
    """One legal write-port request (wayIdx 0..47)."""

    way_idx: int
    s2xlate: int = 0
    from_hw_prefetch: int = 0
    s1_tag: int = 0
    s1_asid: int = 0
    s1_vmid: int = 0
    s1_n: int = 0
    s1_pbmt: int = 0
    s1_perm_d: int = 0
    s1_perm_a: int = 0
    s1_perm_g: int = 0
    s1_perm_u: int = 0
    s1_perm_x: int = 0
    s1_perm_w: int = 0
    s1_perm_r: int = 0
    s1_level: int = 0
    s1_v: int = 0
    s1_ppn: int = 0
    s1_pf: int = 0
    s1_af: int = 0
    s1_ppn_low: tuple[int, ...] = (0, 0, 0, 0, 0, 0, 0, 0)
    s1_valididx: int = 0
    s1_pteidx: int = 0
    s2_tag: int = 0
    s2_vmid: int = 0
    s2_n: int = 0
    s2_pbmt: int = 0
    s2_ppn: int = 0
    s2_perm_d: int = 0
    s2_perm_a: int = 0
    s2_perm_x: int = 0
    s2_perm_w: int = 0
    s2_perm_r: int = 0
    s2_level: int = 0
    s2_gpf: int = 0
    s2_gaf: int = 0

    def __post_init__(self) -> None:
        _int_in_range("way_idx", self.way_idx, 0, WAY_COUNT)
        validate_uint("s2xlate", self.s2xlate, 2)
        validate_uint("from_hw_prefetch", self.from_hw_prefetch, 1)
        for name, width in (
            ("s1_tag", 35),
            ("s1_asid", 16),
            ("s1_vmid", 14),
            ("s1_n", 1),
            ("s1_pbmt", 2),
            ("s1_perm_d", 1),
            ("s1_perm_a", 1),
            ("s1_perm_g", 1),
            ("s1_perm_u", 1),
            ("s1_perm_x", 1),
            ("s1_perm_w", 1),
            ("s1_perm_r", 1),
            ("s1_level", 2),
            ("s1_v", 1),
            ("s1_ppn", 41),
            ("s1_pf", 1),
            ("s1_af", 1),
            ("s1_valididx", 8),
            ("s1_pteidx", 8),
            ("s2_tag", 38),
            ("s2_vmid", 14),
            ("s2_n", 1),
            ("s2_pbmt", 2),
            ("s2_ppn", 38),
            ("s2_perm_d", 1),
            ("s2_perm_a", 1),
            ("s2_perm_x", 1),
            ("s2_perm_w", 1),
            ("s2_perm_r", 1),
            ("s2_level", 2),
            ("s2_gpf", 1),
            ("s2_gaf", 1),
        ):
            validate_uint(name, getattr(self, name), width)
        if len(self.s1_ppn_low) != 8:
            raise ValueError("s1_ppn_low must contain 8 entries")
        for index, value in enumerate(self.s1_ppn_low):
            validate_uint(f"s1_ppn_low[{index}]", value, 3)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "WriteRequest":
        return _from_mapping(cls, mapping, ("way_idx",))

    def signals(self) -> dict[str, int]:
        result: dict[str, int] = {
            "way_idx": self.way_idx,
            "data_s2xlate": self.s2xlate,
            "from_hw_prefetch": self.from_hw_prefetch,
            "s1_entry_tag": self.s1_tag,
            "s1_entry_asid": self.s1_asid,
            "s1_entry_vmid": self.s1_vmid,
            "s1_entry_n": self.s1_n,
            "s1_entry_pbmt": self.s1_pbmt,
            "s1_entry_perm_d": self.s1_perm_d,
            "s1_entry_perm_a": self.s1_perm_a,
            "s1_entry_perm_g": self.s1_perm_g,
            "s1_entry_perm_u": self.s1_perm_u,
            "s1_entry_perm_x": self.s1_perm_x,
            "s1_entry_perm_w": self.s1_perm_w,
            "s1_entry_perm_r": self.s1_perm_r,
            "s1_entry_level": self.s1_level,
            "s1_entry_v": self.s1_v,
            "s1_entry_ppn": self.s1_ppn,
            "s1_pf": self.s1_pf,
            "s1_af": self.s1_af,
            "s2_entry_tag": self.s2_tag,
            "s2_entry_vmid": self.s2_vmid,
            "s2_entry_n": self.s2_n,
            "s2_entry_pbmt": self.s2_pbmt,
            "s2_entry_ppn": self.s2_ppn,
            "s2_entry_perm_d": self.s2_perm_d,
            "s2_entry_perm_a": self.s2_perm_a,
            "s2_entry_perm_x": self.s2_perm_x,
            "s2_entry_perm_w": self.s2_perm_w,
            "s2_entry_perm_r": self.s2_perm_r,
            "s2_entry_level": self.s2_level,
            "s2_gpf": self.s2_gpf,
            "s2_gaf": self.s2_gaf,
        }
        for index, value in enumerate(self.s1_ppn_low):
            result[f"s1_ppn_low_{index}"] = value
        for index in range(8):
            result[f"s1_valididx_{index}"] = (self.s1_valididx >> index) & 1
            result[f"s1_pteidx_{index}"] = (self.s1_pteidx >> index) & 1
        return result


@dataclass(frozen=True)
class SfenceRequest:
    """One sfence request; normal global sfence uses rs1=rs2=1, hv=hg=0."""

    rs1: int = 1
    rs2: int = 1
    addr: int = 0
    id: int = 0
    hv: int = 0
    hg: int = 0
    valid: int = 1

    def __post_init__(self) -> None:
        for name, width in (
            ("rs1", 1),
            ("rs2", 1),
            ("addr", 50),
            ("id", 16),
            ("hv", 1),
            ("hg", 1),
            ("valid", 1),
        ):
            validate_uint(name, getattr(self, name), width)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "SfenceRequest":
        return _from_mapping(cls, mapping, ())

    def signals(self) -> dict[str, int]:
        return {
            "valid": self.valid,
            "rs1": self.rs1,
            "rs2": self.rs2,
            "addr": self.addr,
            "id": self.id,
            "hv": self.hv,
            "hg": self.hg,
        }


@dataclass(frozen=True)
class SampledResponse(Mapping[str, int]):
    """Response values and actual bound widths captured on one response beat."""

    lane: int
    cycle: int
    samples: tuple[tuple[str, int, int], ...]

    @classmethod
    def from_samples(
        cls, *, lane: int, cycle: int, samples: Mapping[str, tuple[int, int]]
    ) -> "SampledResponse":
        items = tuple(
            (name, value, width) for name, (value, width) in samples.items()
        )
        return cls(lane=lane, cycle=cycle, samples=items)

    def __getitem__(self, name: str) -> int:
        for key, value, _ in self.samples:
            if key == name:
                return value
        raise KeyError(name)

    def __iter__(self):
        return (key for key, _, _ in self.samples)

    def __len__(self) -> int:
        return len(self.samples)

    def width(self, name: str) -> int:
        for key, _, width in self.samples:
            if key == name:
                return width
        raise KeyError(name)

    def widths(self) -> dict[str, int]:
        return {key: width for key, _, width in self.samples}

    def values(self) -> dict[str, int]:
        return {key: value for key, value, _ in self.samples}

    def width_items(self) -> tuple[tuple[str, int], ...]:
        return tuple((key, width) for key, _, width in self.samples)

    def value_items(self) -> tuple[tuple[str, int], ...]:
        return tuple((key, value) for key, value, _ in self.samples)


@dataclass
class ReadTransaction:
    """One read offer progressing through issue, accept and response."""

    transaction_id: int
    request: ReadRequest
    offered_cycle: int | None = None
    accepted_cycle: int | None = None
    response_cycle: int | None = None
    response: SampledResponse | None = None
    state: str = "offered"

    @property
    def issued(self) -> bool:
        return self.offered_cycle is not None

    @property
    def accepted(self) -> bool:
        return self.accepted_cycle is not None

    @property
    def completed(self) -> bool:
        return self.state == "completed"


@dataclass
class WriteTransaction:
    """One write offer progressing from issue to edge acceptance."""

    transaction_id: int
    request: WriteRequest
    offered_cycle: int | None = None
    accepted_cycle: int | None = None
    state: str = "offered"

    @property
    def accepted(self) -> bool:
        return self.accepted_cycle is not None


@dataclass
class SfenceTransaction:
    """One sfence offer progressing from issue to edge acceptance."""

    transaction_id: int
    request: SfenceRequest
    offered_cycle: int | None = None
    accepted_cycle: int | None = None
    state: str = "offered"

    @property
    def accepted(self) -> bool:
        return self.accepted_cycle is not None


@dataclass(frozen=True)
class AcceptanceBatch:
    """Acceptance outcome for all offers driven at one rising clock edge."""

    cycle: int
    read_lanes: tuple[int, ...]
    write_accepted: bool
    sfence_accepted: bool
    observation: "CycleObservation"


@dataclass(frozen=True)
class CycleObservation:
    """Immutable same-edge snapshot of all relevant TLBFA_1 outputs."""

    cycle: int
    request_lanes: tuple[int, ...]
    read_responses: dict[int, SampledResponse]
    multi_hit: int
    touch: dict[int, dict[str, int]]

    @property
    def response_obligations(self) -> tuple[int, ...]:
        return self.request_lanes

    @property
    def accepted_lanes(self) -> tuple[int, ...]:
        return self.request_lanes

    def response(self, lane: int) -> SampledResponse:
        if lane not in self.request_lanes:
            raise KeyError(
                f"lane {lane} had no valid request on cycle {self.cycle}"
            )
        return self.read_responses[lane]
