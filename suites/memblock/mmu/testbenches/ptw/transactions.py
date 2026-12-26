"""Transaction objects, pin-level codecs and public API records for PTW.

The field names and widths follow the exported PTW RTL ports and the
independent contract in ``PTW/component_spec.md`` (appendix A).  Constructors
validate legal ranges, unknown fields and missing required fields instead of
silently zero-extending bad input.  Response objects record the width that was
actually sampled for every read port; independent expectations keep the
specification precision in ``ENTRY_WIDTHS``/``RESP_ENTRY_WIDTHS``/
``H_RESP_WIDTHS``/``RESP_PORT_SPEC_WIDTHS``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


# Widths below are per-interface contract widths from PTW/component_spec.md.
# Names such as ``tag`` and ``ppn`` appear in both the stage-1/resp-entry
# interface (35/41 bits) and the two-stage H response interface (38/38 bits);
# they are independent fields and intentionally differ.
ENTRY_FIELDS = (
    "tag",
    "asid",
    "vmid",
    "n",
    "pbmt",
    "perm_d",
    "perm_a",
    "perm_g",
    "perm_u",
    "perm_x",
    "perm_w",
    "perm_r",
    "level",
    "v",
    "ppn",
    "ppn_low",
    "pf",
    "cf",
)

ENTRY_WIDTHS = {
    "tag": 35,
    "asid": 16,
    "vmid": 14,
    "n": 1,
    "pbmt": 2,
    "perm_d": 1,
    "perm_a": 1,
    "perm_g": 1,
    "perm_u": 1,
    "perm_x": 1,
    "perm_w": 1,
    "perm_r": 1,
    "level": 2,
    "v": 1,
    "ppn": 41,
    "ppn_low": 3,
    "pf": 1,
    "cf": 1,
}

RESP_ENTRY_FIELDS = (
    "tag",
    "asid",
    "vmid",
    "n",
    "pbmt",
    "perm_d",
    "perm_a",
    "perm_g",
    "perm_u",
    "perm_x",
    "perm_w",
    "perm_r",
    "level",
    "v",
    "ppn",
    "ppn_low",
    "af",
    "pf",
    "cf",
)

RESP_ENTRY_WIDTHS = {
    **{k: ENTRY_WIDTHS[k] for k in ENTRY_FIELDS if k not in ("af",)},
    "af": 1,
}

H_RESP_FIELDS = (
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
)

H_RESP_WIDTHS = {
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
}


def _resp_port_spec_widths() -> dict[str, int]:
    widths = {
        "io_resp_bits_source": 2,
        "io_resp_bits_s2xlate": 2,
        "io_resp_bits_resp_not_super": 1,
        "io_resp_bits_h_resp_gpf": 1,
        "io_resp_bits_h_resp_gaf": 1,
    }
    for slot in range(8):
        for name in RESP_ENTRY_FIELDS:
            widths[f"io_resp_bits_resp_entry_{slot}_{name}"] = RESP_ENTRY_WIDTHS[name]
        widths[f"io_resp_bits_resp_pteidx_{slot}"] = 1
    for name in H_RESP_FIELDS:
        if name in ("gpf", "gaf"):
            continue
        widths[f"io_resp_bits_h_resp_entry_{name}"] = H_RESP_WIDTHS[name]
    return widths


RESP_PORT_SPEC_WIDTHS = _resp_port_spec_widths()


def _check_width(name: str, value: Any, width: int) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int) or value < 0 or value >= (1 << width):
        raise ValueError(f"{name} must fit in {width} bits, got {value!r}")
    return value


def _check_mapping(name: str, data: Any, allowed: tuple[str, ...], required: tuple[str, ...]) -> None:
    if not isinstance(data, Mapping):
        raise TypeError(f"{name} requires a mapping, got {type(data).__name__}")
    unknown = sorted(set(data) - set(allowed))
    if unknown:
        raise ValueError(f"unknown {name} field(s): {unknown}")
    missing = [field_name for field_name in required if field_name not in data]
    if missing:
        raise ValueError(f"missing required {name} field(s): {missing}")


@dataclass
class Stage1Entry:
    tag: int = 0
    asid: int = 0
    vmid: int = 0
    n: int = 0
    pbmt: int = 0
    perm_d: int = 0
    perm_a: int = 0
    perm_g: int = 0
    perm_u: int = 0
    perm_x: int = 0
    perm_w: int = 0
    perm_r: int = 0
    level: int = 0
    v: int = 0
    ppn: int = 0
    ppn_low: int = 0
    pf: int = 0
    cf: int = 0

    REQUIRED_FIELDS = ENTRY_FIELDS

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> "Stage1Entry":
        for name in ENTRY_FIELDS:
            setattr(self, name, _check_width(f"entry.{name}", getattr(self, name), ENTRY_WIDTHS[name]))
        return self

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Stage1Entry":
        _check_mapping("Stage1Entry", data, ENTRY_FIELDS, cls.REQUIRED_FIELDS)
        return cls(**{name: data[name] for name in ENTRY_FIELDS})

    def encode(self, slot: int) -> dict[str, int]:
        prefix = f"io_req_bits_stage1_entry_{slot}_"
        return {f"{prefix}{name}": getattr(self, name) for name in ENTRY_FIELDS}


@dataclass
class PtwRequest:
    vpn: int
    s2xlate: int
    source: int
    l3_hit: int = 0
    l2_hit: int = 0
    ppn: int = 0
    stage1_hit: int = 0
    entries: list[Stage1Entry] = field(default_factory=lambda: [Stage1Entry() for _ in range(8)])
    pteidx_slot: int = 0
    not_super: int = 0
    jmp_bitmap_check: int = 0
    bitmap_pte: int = 0
    sp_level: int = 0

    REQUIRED_FIELDS = ("vpn", "s2xlate", "source")
    FIELD_NAMES = (
        "vpn",
        "s2xlate",
        "source",
        "l3_hit",
        "l2_hit",
        "ppn",
        "stage1_hit",
        "entries",
        "pteidx_slot",
        "not_super",
        "jmp_bitmap_check",
        "bitmap_pte",
        "sp_level",
    )

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> "PtwRequest":
        _check_width("vpn", self.vpn, 38)
        _check_width("s2xlate", self.s2xlate, 2)
        _check_width("source", self.source, 2)
        _check_width("l3_hit", self.l3_hit, 1)
        _check_width("l2_hit", self.l2_hit, 1)
        _check_width("ppn", self.ppn, 44)
        _check_width("stage1_hit", self.stage1_hit, 1)
        _check_width("not_super", self.not_super, 1)
        _check_width("jmp_bitmap_check", self.jmp_bitmap_check, 1)
        _check_width("bitmap_pte", self.bitmap_pte, 64)
        _check_width("sp_level", self.sp_level, 2)
        if len(self.entries) != 8:
            raise ValueError(f"exactly 8 stage1 entries are required, got {len(self.entries)}")
        if not all(isinstance(entry, Stage1Entry) for entry in self.entries):
            raise TypeError("entries must be Stage1Entry instances")
        if isinstance(self.pteidx_slot, bool):
            self.pteidx_slot = int(self.pteidx_slot)
        if not isinstance(self.pteidx_slot, int) or not 0 <= self.pteidx_slot <= 7:
            raise ValueError(f"pteidx_slot must be 0..7, got {self.pteidx_slot!r}")
        return self

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PtwRequest":
        _check_mapping("PtwRequest", data, cls.FIELD_NAMES, cls.REQUIRED_FIELDS)
        payload = dict(data)
        if "entries" in payload:
            raw_entries = payload["entries"]
            if not isinstance(raw_entries, (list, tuple)):
                raise TypeError("entries must be a list of 8 Stage1Entry instances or mappings")
            entries: list[Stage1Entry] = []
            for index, item in enumerate(raw_entries):
                if isinstance(item, Stage1Entry):
                    entries.append(item)
                elif isinstance(item, Mapping):
                    entries.append(Stage1Entry.from_dict(item))
                else:
                    raise TypeError(f"entries[{index}] must be Stage1Entry or mapping")
            payload["entries"] = entries
        return cls(**payload)

    def encode(self) -> dict[str, int]:
        payload = {
            "io_req_bits_req_info_vpn": self.vpn,
            "io_req_bits_req_info_s2xlate": self.s2xlate,
            "io_req_bits_req_info_source": self.source,
            "io_req_bits_l3Hit": self.l3_hit,
            "io_req_bits_l2Hit": self.l2_hit,
            "io_req_bits_ppn": self.ppn,
            "io_req_bits_stage1Hit": self.stage1_hit,
            "io_req_bits_stage1_not_super": self.not_super,
            "io_req_bits_bitmapCheck_jmp_bitmap_check": self.jmp_bitmap_check,
            "io_req_bits_bitmapCheck_pte": self.bitmap_pte,
            "io_req_bits_bitmapCheck_SPlevel": self.sp_level,
        }
        for slot, entry in enumerate(self.entries):
            payload.update(entry.encode(slot))
        mask = 1 << self.pteidx_slot
        for slot in range(8):
            payload[f"io_req_bits_stage1_pteidx_{slot}"] = (mask >> slot) & 1
        return payload


def _snapshot_word(snapshot: Any, name: str) -> Any:
    try:
        return snapshot[name]
    except KeyError as exc:
        raise ValueError(f"sampled snapshot is missing required response port {name!r}") from exc


def _read_snapshot_int(snapshot: Any, name: str, widths: dict[str, int] | None = None) -> int:
    word = _snapshot_word(snapshot, name)
    if widths is not None:
        width = getattr(word, "width", None)
        if not isinstance(width, int) or width <= 0:
            raise ValueError(f"sampled response port {name!r} did not report a positive width")
        widths[name] = width
    return word.as_int()


def _decode_entries(
    snapshot: Any,
    prefix: str,
    fields: tuple[str, ...],
    widths: dict[str, int] | None = None,
) -> list[dict[str, int]]:
    entries = []
    for slot in range(8):
        base = f"{prefix}{slot}_"
        entries.append(
            {
                name: _read_snapshot_int(snapshot, f"{base}{name}", widths)
                for name in fields
            }
        )
    return entries


@dataclass
class PtwResponse:
    source: int
    s2xlate: int
    entries: list[dict[str, int]]
    pteidx: int
    not_super: int
    h_resp: dict[str, int]
    gpf: int
    gaf: int
    sampled_widths: dict[str, int] = field(default_factory=dict)
    sampled_edge: int | None = None

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> "PtwResponse":
        _check_width("resp.source", self.source, 2)
        _check_width("resp.s2xlate", self.s2xlate, 2)
        if len(self.entries) != 8:
            raise ValueError(f"response must contain exactly 8 entries, got {len(self.entries)}")
        expected = set(RESP_ENTRY_FIELDS)
        for index, entry in enumerate(self.entries):
            if not isinstance(entry, Mapping):
                raise TypeError(f"response entry {index} must be a mapping")
            missing = sorted(expected - set(entry))
            unknown = sorted(set(entry) - expected)
            if missing:
                raise ValueError(f"response entry {index} is missing field(s): {missing}")
            if unknown:
                raise ValueError(f"response entry {index} has unknown field(s): {unknown}")
            for name in RESP_ENTRY_FIELDS:
                _check_width(
                    f"resp.entry[{index}].{name}",
                    entry[name],
                    RESP_ENTRY_WIDTHS[name],
                )
        _check_width("resp.pteidx", self.pteidx, 8)
        _check_width("resp.not_super", self.not_super, 1)
        _check_width("resp.gpf", self.gpf, 1)
        _check_width("resp.gaf", self.gaf, 1)
        unknown_h = sorted(set(self.h_resp) - set(H_RESP_FIELDS))
        if unknown_h:
            raise ValueError(f"response h_resp has unknown field(s): {unknown_h}")
        for name, value in self.h_resp.items():
            _check_width(f"resp.h_resp.{name}", value, H_RESP_WIDTHS[name])
        for name, width in self.sampled_widths.items():
            if name not in RESP_PORT_SPEC_WIDTHS:
                raise ValueError(f"unknown sampled response port {name!r}")
            _check_width(f"resp.sampled_widths[{name!r}]", width, 16)
        return self

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "PtwResponse":
        widths: dict[str, int] = {}
        entries = _decode_entries(
            snapshot,
            "io_resp_bits_resp_entry_",
            RESP_ENTRY_FIELDS,
            widths,
        )
        pteidx = 0
        for slot in range(8):
            pteidx |= (
                _read_snapshot_int(snapshot, f"io_resp_bits_resp_pteidx_{slot}", widths) & 1
            ) << slot
        h_resp = {
            name: _read_snapshot_int(
                snapshot, f"io_resp_bits_h_resp_entry_{name}", widths
            )
            for name in H_RESP_FIELDS
            if name not in ("gpf", "gaf")
        }
        return cls(
            source=_read_snapshot_int(snapshot, "io_resp_bits_source", widths),
            s2xlate=_read_snapshot_int(snapshot, "io_resp_bits_s2xlate", widths),
            entries=entries,
            pteidx=pteidx,
            not_super=_read_snapshot_int(snapshot, "io_resp_bits_resp_not_super", widths),
            h_resp=h_resp,
            gpf=_read_snapshot_int(snapshot, "io_resp_bits_h_resp_gpf", widths),
            gaf=_read_snapshot_int(snapshot, "io_resp_bits_h_resp_gaf", widths),
            sampled_widths=widths,
        )

    def width_mismatches(self) -> dict[str, tuple[int, int]]:
        """Return sampled response ports whose width differs from spec precision."""
        return {
            name: (RESP_PORT_SPEC_WIDTHS[name], width)
            for name, width in self.sampled_widths.items()
            if name in RESP_PORT_SPEC_WIDTHS and width != RESP_PORT_SPEC_WIDTHS[name]
        }

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "s2xlate": self.s2xlate,
            "entries": [dict(entry) for entry in self.entries],
            "pteidx": self.pteidx,
            "not_super": self.not_super,
            "h_resp": dict(self.h_resp),
            "gpf": self.gpf,
            "gaf": self.gaf,
        }


@dataclass(frozen=True)
class RequestOffer:
    """A REQ handshake offer (valid/payload presented), not yet accepted."""

    uid: int
    request: PtwRequest
    offer_edge: int


@dataclass(frozen=True)
class RequestAcceptance:
    """A REQ handshake that the DUT accepted on ``accept_edge``."""

    uid: int
    request: PtwRequest
    offer_edge: int
    accept_edge: int

    @property
    def edge(self) -> int:
        return self.accept_edge

    def __getitem__(self, key: str) -> Any:
        if key == "edge":
            return self.accept_edge
        if key in ("uid", "request", "offer_edge", "accept_edge"):
            return getattr(self, key)
        raise KeyError(key)


@dataclass
class HResponse:
    tag: int = 0
    vmid: int = 0
    n: int = 0
    pbmt: int = 0
    ppn: int = 0
    perm_d: int = 0
    perm_a: int = 0
    perm_x: int = 0
    perm_w: int = 0
    perm_r: int = 0
    level: int = 0
    gpf: int = 0
    gaf: int = 0

    REQUIRED_FIELDS = H_RESP_FIELDS

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> "HResponse":
        for name in H_RESP_FIELDS:
            setattr(self, name, _check_width(f"h_resp.{name}", getattr(self, name), H_RESP_WIDTHS[name]))
        return self

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "HResponse":
        _check_mapping("HResponse", data, H_RESP_FIELDS, cls.REQUIRED_FIELDS)
        return cls(**{name: data[name] for name in H_RESP_FIELDS})

    def encode(self) -> dict[str, int]:
        payload = {
            f"io_hptw_resp_bits_h_resp_entry_{name}": getattr(self, name)
            for name in H_RESP_FIELDS
            if name not in ("gpf", "gaf")
        }
        payload["io_hptw_resp_bits_h_resp_gpf"] = self.gpf
        payload["io_hptw_resp_bits_h_resp_gaf"] = self.gaf
        return payload


@dataclass
class LlTransfer:
    vpn: int
    s2xlate: int
    source: int

    def __post_init__(self) -> None:
        _check_width("ll.vpn", self.vpn, 38)
        _check_width("ll.s2xlate", self.s2xlate, 2)
        _check_width("ll.source", self.source, 2)

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "LlTransfer":
        return cls(
            vpn=snapshot["io_llptw_bits_req_info_vpn"].as_int(),
            s2xlate=snapshot["io_llptw_bits_req_info_s2xlate"].as_int(),
            source=snapshot["io_llptw_bits_req_info_source"].as_int(),
        )


@dataclass
class MemRequest:
    addr: int

    def __post_init__(self) -> None:
        _check_width("mem.addr", self.addr, 48)

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "MemRequest":
        return cls(addr=snapshot["io_mem_req_bits_addr"].as_int())


@dataclass
class HRequest:
    source: int
    gvpn: int

    def __post_init__(self) -> None:
        _check_width("h.source", self.source, 2)
        _check_width("h.gvpn", self.gvpn, 44)

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "HRequest":
        return cls(
            source=snapshot["io_hptw_req_bits_source"].as_int(),
            gvpn=snapshot["io_hptw_req_bits_gvpn"].as_int(),
        )


@dataclass
class BitmapRequest:
    bmppn: int
    vpn: int
    level: int
    s2xlate: int
    n: int

    def __post_init__(self) -> None:
        _check_width("bitmap.bmppn", self.bmppn, 36)
        _check_width("bitmap.vpn", self.vpn, 38)
        _check_width("bitmap.level", self.level, 2)
        _check_width("bitmap.s2xlate", self.s2xlate, 2)
        _check_width("bitmap.n", self.n, 1)

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "BitmapRequest":
        return cls(
            bmppn=snapshot["io_bitmap_req_bits_bmppn"].as_int(),
            vpn=snapshot["io_bitmap_req_bits_vpn"].as_int(),
            level=snapshot["io_bitmap_req_bits_level"].as_int(),
            s2xlate=snapshot["io_bitmap_req_bits_s2xlate"].as_int(),
            n=snapshot["io_bitmap_req_bits_n"].as_int(),
        )


# -- minimal legal transaction and independent expectation -----------------
# Fixed-answer oracle for the first basic API test.  Every value below is
# derived from PTW/component_spec.md (P-ACCEPT/P-WALK/P-RESULT), not from the
# RTL: mode-0 non-hit walk starting at level 2 with a level-2 leaf PTE.
MINIMAL_MODE0_VPN = 0x00402010
MINIMAL_MODE0_SATP_PPN = 0x1000
MINIMAL_MODE0_SATP_ASID = 0x1234
MINIMAL_MODE0_PTE_PPN = 0x40000
MINIMAL_MODE0_SOURCE = 1
MINIMAL_MODE0_LEVEL = 2
MINIMAL_MODE0_PTE_FLAGS = 0xDF  # D/A/U/X/W/R/V set; G, PBMT and reserved clear


def minimal_mode0_leaf_pte() -> int:
    return (MINIMAL_MODE0_PTE_PPN << 10) | MINIMAL_MODE0_PTE_FLAGS


def minimal_mode0_leaf_request() -> PtwRequest:
    return PtwRequest(vpn=MINIMAL_MODE0_VPN, s2xlate=0, source=MINIMAL_MODE0_SOURCE)


def minimal_mode0_leaf_csr() -> dict[str, int]:
    return {
        "satp_mode": 0,
        "satp_ppn": MINIMAL_MODE0_SATP_PPN,
        "satp_asid": MINIMAL_MODE0_SATP_ASID,
    }


def minimal_mode0_leaf_mem_address() -> int:
    root_ppn = MINIMAL_MODE0_SATP_PPN & ((1 << 36) - 1)
    vpn_index = (MINIMAL_MODE0_VPN >> 18) & 0x1FF
    return ((root_ppn << 12) | (vpn_index << 3)) & ((1 << 48) - 1)


def minimal_mode0_leaf_expected_response() -> dict[str, Any]:
    vpn = MINIMAL_MODE0_VPN
    pte = minimal_mode0_leaf_pte()
    ppn_44 = (pte >> 10) & ((1 << 44) - 1)
    entry = {
        "tag": vpn >> 3,
        "asid": MINIMAL_MODE0_SATP_ASID,
        "vmid": 0,
        "n": (pte >> 63) & 1,
        "pbmt": (pte >> 61) & 0x3,
        "perm_d": (pte >> 7) & 1,
        "perm_a": (pte >> 6) & 1,
        "perm_g": (pte >> 5) & 1,
        "perm_u": (pte >> 4) & 1,
        "perm_x": (pte >> 3) & 1,
        "perm_w": (pte >> 2) & 1,
        "perm_r": (pte >> 1) & 1,
        "level": MINIMAL_MODE0_LEVEL,
        "v": pte & 1,
        "ppn": ppn_44 >> 3,
        "ppn_low": ppn_44 & 0x7,
        "af": 0,
        "pf": 0,
        "cf": 0,
    }
    return {
        "source": MINIMAL_MODE0_SOURCE,
        "s2xlate": 0,
        "entries": [dict(entry) for _ in range(8)],
        "pteidx": 1 << (vpn & 0x7),
        "not_super": 0,
    }


def minimal_mode0_leaf_expectation() -> dict[str, Any]:
    return {
        "request": minimal_mode0_leaf_request(),
        "csr": minimal_mode0_leaf_csr(),
        "pte": minimal_mode0_leaf_pte(),
        "mem_addr": minimal_mode0_leaf_mem_address(),
        "response": minimal_mode0_leaf_expected_response(),
        "spec_widths": dict(RESP_PORT_SPEC_WIDTHS),
    }
