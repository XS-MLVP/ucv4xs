"""Validated public transaction API for ExuBlock scenarios."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from suites.backend.int_region.testbenches.exu_block.env.bundle import CHANNELS, _INPUT_FIELDS


FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "bits_ctrl_fuType": 32,
    "bits_ctrl_fuOpType": 12,
    "bits_ctrl_rfWen": 1,
    "bits_ctrl_fpWen": 1,
    "bits_ctrl_fflagsWen": 1,
    "bits_ctrl_vlWen": 1,
    "bits_ctrl_flushPipe": 1,
    "bits_ctrl_frm": 3,
    "bits_ctrl_rasAction": 2,
    "bits_ctrl_isRVC": 1,
    "bits_ctrl_ftqIdx_flag": 1,
    "bits_ctrl_ftqIdx_value": 6,
    "bits_ctrl_ftqOffset": 5,
    "bits_ctrl_predictInfo_target": 50,
    "bits_ctrl_predictInfo_predTaken": 1,
    "bits_data_src_0": 64,
    "bits_data_src_1": 64,
    "bits_data_imm": 64,
    "bits_data_pc": 50,
    "bits_data_nextPcOffset": 7,
    "bits_data_vl": 8,
    "bits_robIdx_flag": 1,
    "bits_robIdx_value": 8,
    "bits_robIdx_isFormer": 1,
    "bits_toRF_pdest": 8,
    "bits_toRF_pdestVl": 5,
}


def _validate_value(name: str, value: int) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    width = FIELD_WIDTHS[name]
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} does not fit in {width} bits")
    return value


@dataclass(frozen=True)
class ChannelRequest:
    """One legal request for a fixed ExuBlock input slot."""

    channel: str
    fu_type: int
    op_type: int
    src0: int = 0
    src1: int = 0
    rob_flag: int = 0
    rob_value: int = 0
    rob_is_former: int = 0
    pdest: int = 0
    rf_wen: int = 1
    extra: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.channel not in CHANNELS:
            raise ValueError(f"unknown ExuBlock channel: {self.channel!r}")
        allowed = set(_INPUT_FIELDS[self.channel])
        extra = dict(self.extra)
        unknown = sorted(set(extra) - allowed)
        if unknown:
            raise ValueError(f"unknown fields for channel {self.channel}: {unknown}")
        core = {
            "bits_ctrl_fuType": self.fu_type,
            "bits_ctrl_fuOpType": self.op_type,
            "bits_data_src_0": self.src0,
            "bits_data_src_1": self.src1,
            "bits_robIdx_flag": self.rob_flag,
            "bits_robIdx_value": self.rob_value,
            "bits_robIdx_isFormer": self.rob_is_former,
        }
        if "bits_ctrl_rfWen" in allowed:
            core["bits_ctrl_rfWen"] = self.rf_wen
        if "bits_toRF_pdest" in allowed:
            core["bits_toRF_pdest"] = self.pdest
        overlap = sorted(set(extra) & set(core))
        if overlap:
            raise ValueError(f"extra overrides core fields: {overlap}")
        merged = {**core, **extra}
        for name, value in merged.items():
            _validate_value(name, value)

    def to_fields(self) -> dict[str, int]:
        """Return the validated channel-local field mapping for ExuBlockEnv."""
        result = {
            "bits_ctrl_fuType": self.fu_type,
            "bits_ctrl_fuOpType": self.op_type,
            "bits_data_src_0": self.src0,
            "bits_data_src_1": self.src1,
            "bits_robIdx_flag": self.rob_flag,
            "bits_robIdx_value": self.rob_value,
            "bits_robIdx_isFormer": self.rob_is_former,
        }
        allowed = set(_INPUT_FIELDS[self.channel])
        if "bits_ctrl_rfWen" in allowed:
            result["bits_ctrl_rfWen"] = self.rf_wen
        if "bits_toRF_pdest" in allowed:
            result["bits_toRF_pdest"] = self.pdest
        result.update(self.extra)
        return result


@dataclass(frozen=True)
class ChannelResponse:
    """Immutable response snapshot plus widths actually observed in this run."""

    channel: str
    cycle: int
    values: Mapping[str, int]
    widths: Mapping[str, int]

    def get(self, key: str) -> int:
        return self.values[key]

    def width(self, key: str) -> int:
        return self.widths[key]

    def _output(self, suffix: str) -> int:
        return self.values[f"out_{self.channel}_{suffix}"]

    @property
    def valid(self) -> int:
        for suffix in ("valid", "bits_toRob_valid", "bits_redirect_valid"):
            key = f"out_{self.channel}_{suffix}"
            if key in self.values:
                return self.values[key]
        return 0

    @property
    def to_rob_valid(self) -> int:
        return self._output("bits_toRob_valid")

    @property
    def redirect_valid(self) -> int:
        return self._output("bits_redirect_valid")

    @property
    def redirect_taken(self) -> int:
        return self._output("bits_redirect_bits_taken")

    @property
    def redirect_mispredict(self) -> int:
        return self._output("bits_redirect_bits_isMisPred")

    @property
    def redirect_target(self) -> int:
        return self._output("bits_redirect_bits_target")

    @property
    def resolve_valid(self) -> int:
        return self.values["io_toFrontendBJUResolve_0_valid"]

    @property
    def resolve_taken(self) -> int:
        return self.values["io_toFrontendBJUResolve_0_bits_taken"]

    @property
    def resolve_mispredict(self) -> int:
        return self.values["io_toFrontendBJUResolve_0_bits_mispredict"]

    @property
    def resolve_target(self) -> int:
        return self.values["io_toFrontendBJUResolve_0_bits_target_addr"]

    @property
    def to_int_rf_valid(self) -> int:
        return self._output("bits_toIntRf_valid")

    @property
    def result(self) -> int:
        return self._output("bits_toIntRf_bits")

    @property
    def pdest(self) -> int:
        return self._output("bits_pdest")

    @property
    def rob_value(self) -> int:
        return self._output("bits_toRob_bits_robIdx_value")

    @property
    def rob_flag(self) -> int:
        return self._output("bits_toRob_bits_robIdx_flag")

    @property
    def rob_is_former(self) -> int:
        return self._output("bits_toRob_bits_robIdx_isFormer")

    @property
    def redirect_full_target(self) -> int:
        return self._output("bits_redirect_bits_fullTarget")

    @property
    def redirect_ftq_flag(self) -> int:
        return self._output("bits_redirect_bits_ftqIdx_flag")

    @property
    def redirect_ftq_value(self) -> int:
        return self._output("bits_redirect_bits_ftqIdx_value")

    @property
    def redirect_ftq_offset(self) -> int:
        return self._output("bits_redirect_bits_ftqOffset")

    @property
    def redirect_rob_flag(self) -> int:
        return self._output("bits_redirect_bits_robIdx_flag")

    @property
    def redirect_rob_value(self) -> int:
        return self._output("bits_redirect_bits_robIdx_value")

    @property
    def redirect_rob_former(self) -> int:
        return self._output("bits_redirect_bits_robIdx_isFormer")

    @property
    def resolve_pc(self) -> int:
        return self.values["io_toFrontendBJUResolve_0_bits_pc_addr"]

    @property
    def resolve_ftq_flag(self) -> int:
        return self.values["io_toFrontendBJUResolve_0_bits_ftqIdx_flag"]

    @property
    def resolve_ftq_value(self) -> int:
        return self.values["io_toFrontendBJUResolve_0_bits_ftqIdx_value"]

    @property
    def resolve_ftq_offset(self) -> int:
        return self.values["io_toFrontendBJUResolve_0_bits_ftqOffset"]

    @property
    def to_fp_rf_valid(self) -> int:
        return self._output("bits_toFpRf_valid")

    @property
    def to_fp_rf_bits(self) -> int:
        return self._output("bits_toFpRf_bits")

    @property
    def fflags(self) -> int:
        return self._output("bits_toRob_bits_fflags")

    @property
    def fflags_wen(self) -> int:
        return self._output("bits_toRob_bits_fflagsWen")

    @property
    def vl_rf(self) -> int:
        return self._output("bits_toVlRf_bits")

    @property
    def vl_rf_valid(self) -> int:
        return self._output("bits_toVlRf_valid")

    @property
    def pdest_vl(self) -> int:
        return self._output("bits_pdestVl")

    @property
    def vtype_valid(self) -> int:
        return self.values["io_vtype_valid"]

    @property
    def illegal(self) -> int:
        return self.values["io_vtype_bits_illegal"]

    @property
    def vma(self) -> int:
        return self.values["io_vtype_bits_vma"]

    @property
    def vta(self) -> int:
        return self.values["io_vtype_bits_vta"]

    @property
    def vsew(self) -> int:
        return self.values["io_vtype_bits_vsew"]

    @property
    def vlmul(self) -> int:
        return self.values["io_vtype_bits_vlmul"]
