"""Transaction-level inputs for IssueQueueStaMou_1."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

STU_FU_TYPE = 1 << 17
MOU_FU_TYPE = 1 << 18


def _validate_unsigned_fields(obj: object, widths: dict[str, int]) -> None:
    for name, width in widths.items():
        value = getattr(obj, name)
        if not isinstance(value, int) or isinstance(value, bool) and width != 1:
            raise TypeError(f"{type(obj).__name__}.{name} must be an integer")
        if not 0 <= value < (1 << width):
            raise ValueError(f"{type(obj).__name__}.{name}={value} does not fit {width} bits")


@dataclass(frozen=True)
class EnqueueTransaction:
    """One enqueue payload in the DUT's legal Stu/Mou domain."""

    channel: int
    rob_flag: int = 0
    rob_value: int = 0
    rob_is_former: int = 0
    chanel_idx: int = 0
    ftq_ptr_flag: int = 0
    ftq_ptr_value: int = 0
    ftq_offset: int = 0
    src_type: int = 1
    fu_type: int = STU_FU_TYPE
    fu_op_type: int = 0
    rf_wen: int = 1
    sel_imm: int = 0
    imm: int = 0
    is_rvc: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0
    psrc_0: int = 0
    psrc_vl: int = 0
    pdest: int = 0
    store_set_hit: int = 0
    ssid: int = 0
    src_state_0: int = 1
    src_load_dependency_0: int = 0
    src_load_dependency_1: int = 0
    src_load_dependency_2: int = 0
    use_reg_cache: int = 0
    reg_cache_idx: int = 0
    src_state_v0: int = 1
    src_state_vl: int = 1
    sq_idx_first_flag: int = 0
    sq_idx_second_flag: int = 0
    sq_idx_value: int = 0

    def __post_init__(self) -> None:
        if self.channel not in (0, 1):
            raise ValueError("enqueue channel must be 0 or 1")
        if self.fu_type not in (STU_FU_TYPE, MOU_FU_TYPE):
            raise ValueError("IssueQueueStaMou_1 accepts only Stu/Mou FuType")
        _validate_unsigned_fields(
            self,
            {
                "rob_flag": 1,
                "rob_value": 8,
                "rob_is_former": 1,
                "chanel_idx": 3,
                "ftq_ptr_flag": 1,
                "ftq_ptr_value": 6,
                "ftq_offset": 5,
                "src_type": 4,
                "fu_type": 32,
                "fu_op_type": 12,
                "rf_wen": 1,
                "sel_imm": 4,
                "imm": 32,
                "is_rvc": 1,
                "vtype_illegal": 1,
                "vtype_vma": 1,
                "vtype_vta": 1,
                "vtype_vsew": 3,
                "vtype_vlmul": 3,
                "psrc_0": 8,
                "psrc_vl": 5,
                "pdest": 8,
                "store_set_hit": 1,
                "ssid": 6,
                "src_state_0": 1,
                "src_load_dependency_0": 2,
                "src_load_dependency_1": 2,
                "src_load_dependency_2": 2,
                "use_reg_cache": 1,
                "reg_cache_idx": 6,
                "src_state_v0": 1,
                "src_state_vl": 1,
                "sq_idx_first_flag": 1,
                "sq_idx_second_flag": 1,
                "sq_idx_value": 6,
            },
        )

    @property
    def identity(self) -> tuple[int, ...]:
        return (
            self.rob_flag,
            self.rob_value,
            self.rob_is_former,
            self.chanel_idx,
            self.ftq_ptr_flag,
            self.ftq_ptr_value,
            self.ftq_offset,
            self.pdest,
            self.sq_idx_first_flag,
            self.sq_idx_second_flag,
            self.sq_idx_value,
        )

    def to_bundle(self) -> dict[str, Any]:
        return {
            "valid": 1,
            "bits": {
                "isRVC": self.is_rvc,
                "ftqPtr_flag": self.ftq_ptr_flag,
                "ftqPtr_value": self.ftq_ptr_value,
                "ftqOffset": self.ftq_offset,
                "srcType_0": self.src_type,
                "fuType": self.fu_type,
                "fuOpType": self.fu_op_type,
                "rfWen": self.rf_wen,
                "selImm": self.sel_imm,
                "imm": self.imm,
                "vtype_illegal": self.vtype_illegal,
                "vtype_vma": self.vtype_vma,
                "vtype_vta": self.vtype_vta,
                "vtype_vsew": self.vtype_vsew,
                "vtype_vlmul": self.vtype_vlmul,
                "robIdx_flag": self.rob_flag,
                "robIdx_value": self.rob_value,
                "robIdx_isFormer": self.rob_is_former,
                "chanelIdx": self.chanel_idx,
                "psrc_0": self.psrc_0,
                "psrcVl": self.psrc_vl,
                "pdest": self.pdest,
                "storeSetHit": self.store_set_hit,
                "ssid": self.ssid,
                "srcState_0": self.src_state_0,
                "srcLoadDependency_0_0": self.src_load_dependency_0,
                "srcLoadDependency_0_1": self.src_load_dependency_1,
                "srcLoadDependency_0_2": self.src_load_dependency_2,
                "useRegCache_0": self.use_reg_cache,
                "regCacheIdx_0": self.reg_cache_idx,
                "srcStateV0": self.src_state_v0,
                "srcStateVl": self.src_state_vl,
                "sqIdx_first_flag": self.sq_idx_first_flag,
                "sqIdx_second_flag": self.sq_idx_second_flag,
                "sqIdx_value": self.sq_idx_value,
            },
        }

    def expected_deq_bits(self) -> dict[str, int]:
        return {
            "rcIdx_0": self.reg_cache_idx,
            "fuType": self.fu_type,
            "robIdx_flag": self.rob_flag,
            "robIdx_value": self.rob_value,
            "robIdx_isFormer": self.rob_is_former,
            "chanelIdx": self.chanel_idx,
            "rfWen": self.rf_wen,
            "pdest": self.pdest,
            "ftqIdx_flag": self.ftq_ptr_flag,
            "ftqIdx_value": self.ftq_ptr_value,
            "ftqOffset": self.ftq_offset,
            "loadDependency_0": self.src_load_dependency_0,
            "loadDependency_1": self.src_load_dependency_1,
            "loadDependency_2": self.src_load_dependency_2,
        }

    def expected_og1_payload(self) -> dict[str, int]:
        return {
            "isRVC": self.is_rvc,
            "fuOpType": self.fu_op_type,
            "selImm": self.sel_imm,
            "imm": self.imm & 0xFFF,
            "vtype_illegal": self.vtype_illegal,
            "vtype_vma": self.vtype_vma,
            "vtype_vta": self.vtype_vta,
            "vtype_vsew": self.vtype_vsew,
            "vtype_vlmul": self.vtype_vlmul,
            "psrc_0": self.psrc_0,
            "psrcV0": 0,
            "psrcVl": self.psrc_vl,
            "storeSetHit": self.store_set_hit,
            "ssid": self.ssid,
            "sqIdx_first_flag": self.sq_idx_first_flag,
            "sqIdx_second_flag": self.sq_idx_second_flag,
            "sqIdx_value": self.sq_idx_value,
        }


@dataclass(frozen=True)
class WakeupTransaction:
    kind: str
    index: int = 0
    rf_wen: int = 1
    pdest: int = 0
    rc_dest: int = 0
    load_dependency: tuple[int, int, int] = (0, 0, 0)
    is0_lat: int = 0
    valid: int = 1

    def __post_init__(self) -> None:
        if self.kind not in {"wb", "iq", "wb_delayed", "iq_delayed"}:
            raise ValueError("unknown wakeup kind")
        if self.kind.startswith("wb"):
            if self.index != 1:
                raise ValueError("WB wakeup source is fixed to index 1")
        elif not 0 <= self.index <= 8:
            raise ValueError("IQ wakeup index must be in 0..8")
        _validate_unsigned_fields(
            self,
            {
                "rf_wen": 1,
                "pdest": 8,
                "rc_dest": 6,
                "is0_lat": 1,
                "valid": 1,
            },
        )
        if len(self.load_dependency) != 3:
            raise ValueError("load_dependency must contain three 2-bit lanes")
        for lane, value in enumerate(self.load_dependency):
            if not isinstance(value, int) or not 0 <= value < 4:
                raise ValueError(f"load_dependency[{lane}]={value} does not fit 2 bits")

    def to_bundle(self) -> dict[str, Any]:
        if self.kind == "wb":
            return {"wakeup_wb": {"valid": self.valid, "bits": {"rfWen": self.rf_wen, "pdest": self.pdest}}}
        if self.kind == "wb_delayed":
            return {
                "wakeup_wb_delayed": {
                    "valid": self.valid,
                    "bits": {"rfWen": self.rf_wen, "pdest": self.pdest},
                }
            }
        key = "wakeup_iq" if self.kind == "iq" else "wakeup_iq_delayed"
        bits: dict[str, int] = {
            "rfWen": self.rf_wen,
            "pdest": self.pdest,
            "rcDest": self.rc_dest,
        }
        if self.index <= 5:
            bits.update(
                {
                    "loadDependency_0": self.load_dependency[0],
                    "loadDependency_1": self.load_dependency[1],
                    "loadDependency_2": self.load_dependency[2],
                    "is0Lat": self.is0_lat,
                }
            )
        return {key: {f"iq_{self.index}": bits}}


@dataclass(frozen=True)
class ResponseTransaction:
    og0_failed: int = 0
    s0_failed: int = 0
    s2_failed: int = 0
    s2_final_success: int = 0

    def __post_init__(self) -> None:
        _validate_unsigned_fields(
            self,
            {
                "og0_failed": 1,
                "s0_failed": 1,
                "s2_failed": 1,
                "s2_final_success": 1,
            },
        )

    def to_bundle(self) -> dict[str, Any]:
        return {
            "resp": {
                "og0_failed": self.og0_failed,
                "s0_failed": self.s0_failed,
                "s2_failed": self.s2_failed,
                "s2_finalSuccess": self.s2_final_success,
            }
        }


@dataclass(frozen=True)
class FlushTransaction:
    valid: int = 1
    level: int = 1
    rob_flag: int = 0
    rob_value: int = 0
    rob_is_former: int = 0

    def __post_init__(self) -> None:
        _validate_unsigned_fields(
            self,
            {
                "valid": 1,
                "level": 1,
                "rob_flag": 1,
                "rob_value": 8,
                "rob_is_former": 1,
            },
        )

    def to_bundle(self) -> dict[str, Any]:
        return {
            "flush": {
                "valid": self.valid,
                "bits": {
                    "level": self.level,
                    "robIdx_flag": self.rob_flag,
                    "robIdx_value": self.rob_value,
                    "robIdx_isFormer": self.rob_is_former,
                },
            }
        }


def merge_bundle_patches(*patches: dict[str, Any]) -> dict[str, Any]:
    """Merge nested cycle patches without mutating the callers' dictionaries."""
    merged: dict[str, Any] = {}
    for patch in patches:
        _merge_into(merged, patch)
    return merged


def _merge_into(dst: dict[str, Any], src: dict[str, Any]) -> None:
    for key, value in src.items():
        if isinstance(value, dict):
            current = dst.get(key)
            if not isinstance(current, dict):
                current = {}
                dst[key] = current
            _merge_into(current, value)
        else:
            dst[key] = value


__all__ = [
    "EnqueueTransaction",
    "FlushTransaction",
    "MOU_FU_TYPE",
    "ResponseTransaction",
    "STU_FU_TYPE",
    "WakeupTransaction",
    "merge_bundle_patches",
]
