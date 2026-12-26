"""Transaction types and port encodings for the PtwCache environment."""

from dataclasses import dataclass, field
from typing import Mapping


def _check_width(name, value, width):
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} out of range for {width} bits: {value!r}")


REQUEST_FIELD_PORTS = {
    "vpn": "io_req_bits_req_info_vpn",
    "s2xlate": "io_req_bits_req_info_s2xlate",
    "source": "io_req_bits_req_info_source",
    "is_first": "io_req_bits_isFirst",
    "is_hptw_req": "io_req_bits_isHptwReq",
    "hptw_id": "io_req_bits_hptwId",
}

WAKEUP_FIELD_PORTS = {
    "set_index": "io_bitmap_wakeup_bits_setIndex",
    "tag": "io_bitmap_wakeup_bits_tag",
    "way_info": "io_bitmap_wakeup_bits_way_info",
    "pte_index": "io_bitmap_wakeup_bits_pte_index",
    "check_success": "io_bitmap_wakeup_bits_check_success",
    "s2xlate": "io_bitmap_wakeup_bits_s2xlate",
}


def _check_mapping_fields(kind, values, fields):
    if not isinstance(values, Mapping):
        raise TypeError(f"{kind} mapping expected, got {type(values).__name__}")
    unknown = sorted(set(values) - set(fields))
    missing = sorted(set(fields) - set(values))
    if unknown:
        raise ValueError(f"{kind} unknown field(s): {', '.join(unknown)}")
    if missing:
        raise ValueError(f"{kind} missing field(s): {', '.join(missing)}")


@dataclass(frozen=True)
class Request:
    vpn: int
    s2xlate: int = 0
    source: int = 0
    is_first: bool = False
    is_hptw_req: bool = False
    hptw_id: int = 0

    def __post_init__(self):
        _check_width("vpn", self.vpn, 38)
        _check_width("s2xlate", self.s2xlate, 2)
        _check_width("source", self.source, 2)
        _check_width("hptw_id", self.hptw_id, 3)
        for name in ("is_first", "is_hptw_req"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be bool")

    @classmethod
    def from_mapping(cls, values):
        _check_mapping_fields("Request", values, REQUEST_FIELD_PORTS)
        return cls(**{name: values[name] for name in REQUEST_FIELD_PORTS})

    def bits_payload(self):
        return {
            "io_req_bits_req_info_vpn": self.vpn,
            "io_req_bits_req_info_s2xlate": self.s2xlate,
            "io_req_bits_req_info_source": self.source,
            "io_req_bits_isFirst": int(self.is_first),
            "io_req_bits_isHptwReq": int(self.is_hptw_req),
            "io_req_bits_hptwId": self.hptw_id,
        }

    def payload(self):
        payload = {"io_req_valid": 1}
        payload.update(self.bits_payload())
        return payload


@dataclass(frozen=True)
class RequestHandle:
    uid: int
    request: Request


@dataclass(frozen=True)
class AcceptedRequest:
    uid: int
    request: Request


@dataclass(frozen=True)
class ReqInfo:
    vpn: int = 0
    s2xlate: int = 0
    source: int = 0

    def __post_init__(self):
        _check_width("vpn", self.vpn, 38)
        _check_width("s2xlate", self.s2xlate, 2)
        _check_width("source", self.source, 2)


@dataclass(frozen=True)
class Refill:
    ptes: tuple = field(default_factory=lambda: (0,) * 8)
    level: str = "empty"
    req_info_dup: tuple = field(default_factory=lambda: (ReqInfo(),) * 3)
    level_dup: tuple = (0, 0, 0)
    sel_pte_dup: tuple = (0, 0, 0)

    def __post_init__(self):
        if len(self.ptes) != 8:
            raise ValueError("ptes must contain eight 64-bit entries")
        for idx, pte in enumerate(self.ptes):
            _check_width(f"ptes[{idx}]", pte, 64)
        if self.level not in {"empty", "l0", "l1", "l2", "l3", "sp"}:
            raise ValueError(f"invalid refill level: {self.level!r}")
        if len(self.req_info_dup) != 3 or any(
            not isinstance(item, ReqInfo) for item in self.req_info_dup
        ):
            raise ValueError("req_info_dup must contain three ReqInfo entries")
        if len(self.level_dup) != 3:
            raise ValueError("level_dup must contain three entries")
        if len(self.sel_pte_dup) != 3:
            raise ValueError("sel_pte_dup must contain three entries")
        for idx, value in enumerate(self.level_dup):
            _check_width(f"level_dup[{idx}]", value, 2)
        for idx, value in enumerate(self.sel_pte_dup):
            _check_width(f"sel_pte_dup[{idx}]", value, 64)

    @staticmethod
    def pack_ptes(ptes):
        if isinstance(ptes, int):
            _check_width("ptes", ptes, 512)
            return ptes
        if len(ptes) != 8:
            raise ValueError("packed ptes must have eight entries")
        value = 0
        for idx, pte in enumerate(ptes):
            _check_width(f"ptes[{idx}]", pte, 64)
            value |= pte << (64 * idx)
        return value

    def payload(self):
        levels = {
            "sp": 0,
            "l0": 0,
            "l1": 0,
            "l2": 0,
            "l3": 0,
        }
        if self.level != "empty":
            levels[self.level] = 1
        payload = {
            "io_refill_valid": 1,
            "io_refill_bits_ptes": self.pack_ptes(self.ptes),
        }
        for key, value in levels.items():
            payload[f"io_refill_bits_levelOH_{key}"] = value
        for dup, info in enumerate(self.req_info_dup):
            payload[f"io_refill_bits_req_info_dup_{dup}_vpn"] = info.vpn
            payload[f"io_refill_bits_req_info_dup_{dup}_s2xlate"] = info.s2xlate
            if dup < 2:
                payload[f"io_refill_bits_req_info_dup_{dup}_source"] = info.source
        for dup, value in enumerate(self.level_dup):
            payload[f"io_refill_bits_level_dup_{dup}"] = value
        for dup, value in enumerate(self.sel_pte_dup):
            payload[f"io_refill_bits_sel_pte_dup_{dup}"] = value
        return payload


@dataclass(frozen=True)
class Context:
    satp_asid: int = 0
    satp_changed: bool = False
    vsatp_asid: int = 0
    vsatp_changed: bool = False
    hgatp_mode: int = 0
    hgatp_vmid: int = 0
    hgatp_changed: bool = False
    mbmc_bme: bool = False
    mbmc_cmode: bool = False
    priv_virt_changed: bool = False
    priv_fence_virt: bool = False

    def __post_init__(self):
        _check_width("satp_asid", self.satp_asid, 16)
        _check_width("vsatp_asid", self.vsatp_asid, 16)
        _check_width("hgatp_mode", self.hgatp_mode, 4)
        _check_width("hgatp_vmid", self.hgatp_vmid, 16)

    def payload(self):
        payload = {}
        for dup in range(3):
            prefix = f"io_csr_dup_{dup}_"
            payload[prefix + "satp_asid"] = self.satp_asid
            payload[prefix + "satp_changed"] = int(self.satp_changed)
            payload[prefix + "vsatp_asid"] = self.vsatp_asid
            payload[prefix + "vsatp_changed"] = int(self.vsatp_changed)
            payload[prefix + "hgatp_mode"] = self.hgatp_mode
            payload[prefix + "hgatp_vmid"] = self.hgatp_vmid
            payload[prefix + "hgatp_changed"] = int(self.hgatp_changed)
            payload[prefix + "priv_virtChanged"] = int(self.priv_virt_changed)
            payload[prefix + "priv_fenceVirt"] = int(self.priv_fence_virt)
            if dup == 0:
                payload[prefix + "mbmc_BME"] = int(self.mbmc_bme)
                payload[prefix + "mbmc_CMODE"] = int(self.mbmc_cmode)
        return payload


@dataclass(frozen=True)
class Sfence:
    dup0_valid: bool = False
    dup0_rs1: bool = False
    dup0_rs2: bool = False
    dup0_addr: int = 0
    dup0_id: int = 0
    dup0_hv: bool = False
    dup0_hg: bool = False
    dup1_valid: bool = False
    dup1_id: int = 0
    dup2_valid: bool = False
    dup2_rs1: bool = False
    dup2_rs2: bool = False
    dup2_id: int = 0

    def __post_init__(self):
        _check_width("dup0_addr", self.dup0_addr, 50)
        _check_width("dup0_id", self.dup0_id, 16)
        _check_width("dup1_id", self.dup1_id, 16)
        _check_width("dup2_id", self.dup2_id, 16)

    def payload(self):
        return {
            "io_sfence_dup_0_valid": int(self.dup0_valid),
            "io_sfence_dup_0_bits_rs1": int(self.dup0_rs1),
            "io_sfence_dup_0_bits_rs2": int(self.dup0_rs2),
            "io_sfence_dup_0_bits_addr": self.dup0_addr,
            "io_sfence_dup_0_bits_id": self.dup0_id,
            "io_sfence_dup_0_bits_hv": int(self.dup0_hv),
            "io_sfence_dup_0_bits_hg": int(self.dup0_hg),
            "io_sfence_dup_1_valid": int(self.dup1_valid),
            "io_sfence_dup_1_bits_id": self.dup1_id,
            "io_sfence_dup_2_valid": int(self.dup2_valid),
            "io_sfence_dup_2_bits_rs1": int(self.dup2_rs1),
            "io_sfence_dup_2_bits_rs2": int(self.dup2_rs2),
            "io_sfence_dup_2_bits_id": self.dup2_id,
        }


@dataclass(frozen=True)
class Wakeup:
    set_index: int
    tag: int
    way_info: int
    pte_index: int
    check_success: bool
    s2xlate: int = 0

    def __post_init__(self):
        _check_width("set_index", self.set_index, 6)
        _check_width("tag", self.tag, 38)
        _check_width("way_info", self.way_info, 4)
        _check_width("pte_index", self.pte_index, 3)
        _check_width("s2xlate", self.s2xlate, 2)
        if type(self.check_success) is not bool:
            raise ValueError("check_success must be bool")

    @classmethod
    def from_mapping(cls, values):
        _check_mapping_fields("Wakeup", values, WAKEUP_FIELD_PORTS)
        return cls(**{name: values[name] for name in WAKEUP_FIELD_PORTS})

    def bits_payload(self):
        return {
            "io_bitmap_wakeup_bits_setIndex": self.set_index,
            "io_bitmap_wakeup_bits_tag": self.tag,
            "io_bitmap_wakeup_bits_way_info": self.way_info,
            "io_bitmap_wakeup_bits_pte_index": self.pte_index,
            "io_bitmap_wakeup_bits_check_success": int(self.check_success),
            "io_bitmap_wakeup_bits_s2xlate": self.s2xlate,
        }

    def payload(self):
        payload = {"io_bitmap_wakeup_valid": 1}
        payload.update(self.bits_payload())
        return payload


@dataclass(frozen=True)
class Response:
    vpn: int
    s2xlate: int
    source: int
    is_first: int
    hit: int
    prefetch: int
    bypassed: int
    toFsm_l3Hit: int
    toFsm_l2Hit: int
    toFsm_l1Hit: int
    toFsm_ppn: int
    toFsm_stage1Hit: int
    toFsm_bitmapCheck_jmp_bitmap_check: int
    toFsm_bitmapCheck_toLLPTW: int
    toFsm_bitmapCheck_hitway: int
    toFsm_bitmapCheck_pte: int
    toFsm_bitmapCheck_ptes: tuple
    toFsm_bitmapCheck_cfs: tuple
    toFsm_bitmapCheck_SPlevel: int
    stage1_entry: tuple
    stage1_pteidx: tuple
    stage1_not_super: int
    isHptwReq: int
    toHptw_l3Hit: int
    toHptw_l2Hit: int
    toHptw_l1Hit: int
    toHptw_ppn: int
    toHptw_id: int
    toHptw_resp_entry_tag: int
    toHptw_resp_entry_vmid: int
    toHptw_resp_entry_n: int
    toHptw_resp_entry_pbmt: int
    toHptw_resp_entry_ppn: int
    toHptw_resp_entry_perm_d: int
    toHptw_resp_entry_perm_a: int
    toHptw_resp_entry_perm_x: int
    toHptw_resp_entry_perm_w: int
    toHptw_resp_entry_perm_r: int
    toHptw_resp_entry_level: int
    toHptw_resp_gpf: int
    toHptw_bypassed: int
    toHptw_bitmapCheck_jmp_bitmap_check: int
    toHptw_bitmapCheck_hitway: int
    toHptw_bitmapCheck_pte: int
    toHptw_bitmapCheck_ptes: tuple
    toHptw_bitmapCheck_fromSP: int
    toHptw_bitmapCheck_SPlevel: int
    sampled_widths: dict = field(default_factory=dict, compare=False, repr=False)

    def to_dict(self):
        return {
            name: getattr(self, name)
            for name in self.__dataclass_fields__
            if name != "sampled_widths"
        }

    def sampled_width(self, port_name):
        if port_name not in self.sampled_widths:
            raise KeyError(f"response has no sampled width for {port_name}")
        return self.sampled_widths[port_name]

    @classmethod
    def from_snapshot(cls, snapshot):
        widths = {name: snapshot[name].width for name in snapshot.keys()}

        def val(name):
            return snapshot[name].as_int()

        entries = []
        for idx in range(8):
            prefix = f"io_resp_bits_stage1_entry_{idx}_"
            entry = {}
            for suffix in (
                "tag", "asid", "vmid", "n", "pbmt",
                "perm_d", "perm_a", "perm_g", "perm_u", "perm_x", "perm_w", "perm_r",
                "level", "v", "ppn", "ppn_low", "pf", "cf",
            ):
                entry[suffix] = val(prefix + suffix)
            entries.append(entry)

        return cls(
            vpn=val("io_resp_bits_req_info_vpn"),
            s2xlate=val("io_resp_bits_req_info_s2xlate"),
            source=val("io_resp_bits_req_info_source"),
            is_first=val("io_resp_bits_isFirst"),
            hit=val("io_resp_bits_hit"),
            prefetch=val("io_resp_bits_prefetch"),
            bypassed=val("io_resp_bits_bypassed"),
            toFsm_l3Hit=val("io_resp_bits_toFsm_l3Hit"),
            toFsm_l2Hit=val("io_resp_bits_toFsm_l2Hit"),
            toFsm_l1Hit=val("io_resp_bits_toFsm_l1Hit"),
            toFsm_ppn=val("io_resp_bits_toFsm_ppn"),
            toFsm_stage1Hit=val("io_resp_bits_toFsm_stage1Hit"),
            toFsm_bitmapCheck_jmp_bitmap_check=val(
                "io_resp_bits_toFsm_bitmapCheck_jmp_bitmap_check"
            ),
            toFsm_bitmapCheck_toLLPTW=val("io_resp_bits_toFsm_bitmapCheck_toLLPTW"),
            toFsm_bitmapCheck_hitway=val("io_resp_bits_toFsm_bitmapCheck_hitway"),
            toFsm_bitmapCheck_pte=val("io_resp_bits_toFsm_bitmapCheck_pte"),
            toFsm_bitmapCheck_ptes=tuple(
                val(f"io_resp_bits_toFsm_bitmapCheck_ptes_{idx}") for idx in range(8)
            ),
            toFsm_bitmapCheck_cfs=tuple(
                val(f"io_resp_bits_toFsm_bitmapCheck_cfs_{idx}") for idx in range(8)
            ),
            toFsm_bitmapCheck_SPlevel=val("io_resp_bits_toFsm_bitmapCheck_SPlevel"),
            stage1_entry=tuple(entries),
            stage1_pteidx=tuple(
                val(f"io_resp_bits_stage1_pteidx_{idx}") for idx in range(8)
            ),
            stage1_not_super=val("io_resp_bits_stage1_not_super"),
            isHptwReq=val("io_resp_bits_isHptwReq"),
            toHptw_l3Hit=val("io_resp_bits_toHptw_l3Hit"),
            toHptw_l2Hit=val("io_resp_bits_toHptw_l2Hit"),
            toHptw_l1Hit=val("io_resp_bits_toHptw_l1Hit"),
            toHptw_ppn=val("io_resp_bits_toHptw_ppn"),
            toHptw_id=val("io_resp_bits_toHptw_id"),
            toHptw_resp_entry_tag=val("io_resp_bits_toHptw_resp_entry_tag"),
            toHptw_resp_entry_vmid=val("io_resp_bits_toHptw_resp_entry_vmid"),
            toHptw_resp_entry_n=val("io_resp_bits_toHptw_resp_entry_n"),
            toHptw_resp_entry_pbmt=val("io_resp_bits_toHptw_resp_entry_pbmt"),
            toHptw_resp_entry_ppn=val("io_resp_bits_toHptw_resp_entry_ppn"),
            toHptw_resp_entry_perm_d=val("io_resp_bits_toHptw_resp_entry_perm_d"),
            toHptw_resp_entry_perm_a=val("io_resp_bits_toHptw_resp_entry_perm_a"),
            toHptw_resp_entry_perm_x=val("io_resp_bits_toHptw_resp_entry_perm_x"),
            toHptw_resp_entry_perm_w=val("io_resp_bits_toHptw_resp_entry_perm_w"),
            toHptw_resp_entry_perm_r=val("io_resp_bits_toHptw_resp_entry_perm_r"),
            toHptw_resp_entry_level=val("io_resp_bits_toHptw_resp_entry_level"),
            toHptw_resp_gpf=val("io_resp_bits_toHptw_resp_gpf"),
            toHptw_bypassed=val("io_resp_bits_toHptw_bypassed"),
            toHptw_bitmapCheck_jmp_bitmap_check=val(
                "io_resp_bits_toHptw_bitmapCheck_jmp_bitmap_check"
            ),
            toHptw_bitmapCheck_hitway=val("io_resp_bits_toHptw_bitmapCheck_hitway"),
            toHptw_bitmapCheck_pte=val("io_resp_bits_toHptw_bitmapCheck_pte"),
            toHptw_bitmapCheck_ptes=tuple(
                val(f"io_resp_bits_toHptw_bitmapCheck_ptes_{idx}") for idx in range(8)
            ),
            toHptw_bitmapCheck_fromSP=val("io_resp_bits_toHptw_bitmapCheck_fromSP"),
            toHptw_bitmapCheck_SPlevel=val("io_resp_bits_toHptw_bitmapCheck_SPlevel"),
            sampled_widths=widths,
        )
