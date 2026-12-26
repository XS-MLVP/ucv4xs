"""Transaction value objects for the HPTW test environment.

Legal field widths come from HPTW/component_spec.md appendix A.  Constructors
reject out-of-range values so tests cannot send accidental encodings that are
not part of the legal input domain.  Payload decoders reject unknown and
missing fields explicitly instead of zero-filling them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Tuple


CONFIG_FIELD_WIDTHS = {
    "hgatp_mode": 4,
    "hgatp_vmid": 16,
    "hgatp_ppn": 44,
    "mbmc_BME": 1,
    "mbmc_CMODE": 1,
    "mPBMTE": 1,
}

REQUEST_FIELD_WIDTHS = {
    "source": 2,
    "id": 3,
    "gvpn": 38,
    "ppn": 36,
    "l3Hit": 1,
    "l2Hit": 1,
    "l1Hit": 1,
    "bypassed": 1,
    "jump": 1,
    "pte": 64,
    "hitway": 4,
    "fromSP": 1,
    "SPlevel": 2,
}

PTE_COUNT = 8
PTE_WIDTH = 64

RESPONSE_FIELDS = (
    "tag",
    "vmid",
    "n",
    "pbmt",
    "ppn",
    "perm_d",
    "perm_a",
    "perm_x",
    "perm_w",
    "perm_r",
    "level",
    "gpf",
    "gaf",
    "id",
)

RESPONSE_SPEC_WIDTHS = {
    "valid": 1,
    "tag": 38,
    "vmid": 14,
    "n": 1,
    "pbmt": 2,
    "ppn": 38,
    "perm_d": 1,
    "perm_a": 1,
    "perm_x": 1,
    "perm_w": 1,
    "perm_r": 1,
    "level": 2,
    "gpf": 1,
    "gaf": 1,
    "id": 4,
}


def _check_uint(name: str, value: int, width: int) -> int:
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} must be an unsigned {width}-bit integer, got {value!r}")
    return value


def _require_exact_fields(data: dict, expected, label: str) -> None:
    supplied = set(data)
    wanted = set(expected)
    missing = sorted(wanted - supplied)
    extra = sorted(supplied - wanted)
    if missing or extra:
        raise ValueError(f"{label} has missing={missing} extra={extra}")


@dataclass(frozen=True)
class HptwConfig:
    """CFG pins that must stay stable while a request is alive."""

    hgatp_mode: int = 0
    hgatp_vmid: int = 0
    hgatp_ppn: int = 0
    mbmc_BME: int = 0
    mbmc_CMODE: int = 0
    mPBMTE: int = 0

    def __post_init__(self):
        for name, width in CONFIG_FIELD_WIDTHS.items():
            _check_uint(name, getattr(self, name), width)

    def fields(self) -> dict:
        return {name: getattr(self, name) for name in CONFIG_FIELD_WIDTHS}

    @classmethod
    def from_fields(cls, fields: dict) -> "HptwConfig":
        data = dict(fields)
        _require_exact_fields(data, CONFIG_FIELD_WIDTHS, "HptwConfig fields")
        return cls(**data)


@dataclass(frozen=True)
class HptwRequest:
    """One legal translation request on the Q channel."""

    source: int = 0
    id: int = 0
    gvpn: int = 0
    ppn: int = 0
    l3Hit: int = 0
    l2Hit: int = 0
    l1Hit: int = 0
    bypassed: int = 0
    jump: int = 0
    pte: int = 0
    ptes: Tuple[int, ...] = field(default_factory=lambda: (0,) * PTE_COUNT)
    hitway: int = 0
    fromSP: int = 0
    SPlevel: int = 0

    def __post_init__(self):
        for name, width in REQUEST_FIELD_WIDTHS.items():
            _check_uint(name, getattr(self, name), width)
        if not isinstance(self.ptes, tuple) or len(self.ptes) != PTE_COUNT:
            raise ValueError(
                f"ptes must be a tuple of exactly {PTE_COUNT} {PTE_WIDTH}-bit entries"
            )
        for index, value in enumerate(self.ptes):
            _check_uint(f"ptes_{index}", value, PTE_WIDTH)

    def fields(self, *, valid: int = 1) -> dict:
        _check_uint("valid", valid, 1)
        fields = {"valid": valid}
        fields.update((name, getattr(self, name)) for name in REQUEST_FIELD_WIDTHS)
        for index, value in enumerate(self.ptes):
            fields[f"ptes_{index}"] = value
        return fields

    @classmethod
    def from_payload(cls, payload: dict, *, include_valid: bool = False) -> "HptwRequest":
        data = dict(payload)
        pte_keys = [f"ptes_{index}" for index in range(PTE_COUNT)]
        expected = set(REQUEST_FIELD_WIDTHS) | set(pte_keys)
        if include_valid:
            _require_exact_fields(data, expected | {"valid"}, "HptwRequest payload")
            _check_uint("valid", data.pop("valid"), 1)
        else:
            _require_exact_fields(data, expected, "HptwRequest payload")
        ptes = tuple(data.pop(key) for key in pte_keys)
        return cls(ptes=ptes, **data)
