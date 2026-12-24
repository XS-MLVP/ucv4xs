"""Independent checker for the IssuePipeVialuVidivVfmacVfdiv environment.

The checker keeps a shadow of the four pipeline valid registers and the uop
payloads from the independent input history. It compares the exported
combinational responses, is1 read requests, ex0 identity/control fields and the
documented constant outputs against that shadow.

It deliberately does not compare numeric writeback data or the bypassed source
operands: those require an independent numeric oracle or an internal probe
(R-FU-NUMERIC / S-BYPASS-SELECT stay unproven). Flush semantics are not modelled
in this environment stage; a flush cycle is counted and the shadow is marked
stale instead of being silently accepted, and reset re-establishes the shadow.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dataclass_field
from typing import Any, Dict, List, Mapping, Tuple

from toffee import Scoreboard, ScoreboardMismatch

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import OutputSnapshot


class CheckerError(AssertionError):
    """An exported output disagreed with the independent shadow model."""


EX0_CTRL_MAP: Dict[str, str] = {
    "in_is0Next_bits_robIdx_flag": "out_ex0_bits_ctrl_robIdx_flag",
    "in_is0Next_bits_robIdx_value": "out_ex0_bits_ctrl_robIdx_value",
    "in_is0Next_bits_robIdx_isFormer": "out_ex0_bits_ctrl_robIdx_isFormer",
    "in_is0Next_bits_uopIdx": "out_ex0_bits_ctrl_uopIdx",
    "in_is0Next_bits_fuType": "out_ex0_bits_ctrl_fuType",
    "in_is0Next_bits_opcode": "out_ex0_bits_ctrl_opcode",
    "in_is0Next_bits_latency": "out_ex0_bits_ctrl_latency",
    "in_is0Next_bits_vpWen": "out_ex0_bits_ctrl_vpWen",
    "in_is0Next_bits_pdest": "out_ex0_bits_ctrl_pdest",
    "in_is0Next_bits_v0Wen": "out_ex0_bits_ctrl_v0Wen",
    "in_is0Next_bits_pdestV0": "out_ex0_bits_ctrl_pdestV0",
    "in_is0Next_bits_fflagsWen": "out_ex0_bits_ctrl_fflagsWen",
    "in_is0Next_bits_vxsatWen": "out_ex0_bits_ctrl_vxsatWen",
    "in_is0Next_bits_frm": "out_ex0_bits_ctrl_frm",
    "in_is0Next_bits_vm": "out_ex0_bits_ctrl_vm",
    "in_is0Next_bits_src12Rev": "out_ex0_bits_ctrl_src12Rev",
    "in_is0Next_bits_vtype_illegal": "out_ex0_bits_ctrl_vtype_illegal",
    "in_is0Next_bits_vtype_vma": "out_ex0_bits_ctrl_vtype_vma",
    "in_is0Next_bits_vtype_vta": "out_ex0_bits_ctrl_vtype_vta",
    "in_is0Next_bits_vtype_vsew": "out_ex0_bits_ctrl_vtype_vsew",
    "in_is0Next_bits_vtype_vlmul": "out_ex0_bits_ctrl_vtype_vlmul",
    "in_is0Next_bits_gpRen_0": "out_ex0_bits_bypassCtrl_gpRen_0",
    "in_is0Next_bits_gpRen_1": "out_ex0_bits_bypassCtrl_gpRen_1",
    "in_is0Next_bits_gpRen_2": "out_ex0_bits_bypassCtrl_gpRen_2",
    "in_is0Next_bits_fpRen_0": "out_ex0_bits_bypassCtrl_fpRen_0",
    "in_is0Next_bits_fpRen_1": "out_ex0_bits_bypassCtrl_fpRen_1",
    "in_is0Next_bits_fpRen_2": "out_ex0_bits_bypassCtrl_fpRen_2",
    "in_is0Next_bits_vpRen_0": "out_ex0_bits_bypassCtrl_vpRen_0",
    "in_is0Next_bits_vpRen_1": "out_ex0_bits_bypassCtrl_vpRen_1",
    "in_is0Next_bits_vpRen_2": "out_ex0_bits_bypassCtrl_vpRen_2",
    "in_is0Next_bits_bypassSource_0_idx":
        "out_ex0_bits_bypassCtrl_bypassSource_0_idx",
    "in_is0Next_bits_bypassSource_1_idx":
        "out_ex0_bits_bypassCtrl_bypassSource_1_idx",
    "in_is0Next_bits_bypassSource_2_idx":
        "out_ex0_bits_bypassCtrl_bypassSource_2_idx",
    "in_is0Next_bits_bypassDelay_0": "out_ex0_bits_bypassCtrl_bypassDelay_0",
    "in_is0Next_bits_bypassDelay_1": "out_ex0_bits_bypassCtrl_bypassDelay_1",
    "in_is0Next_bits_bypassDelay_2": "out_ex0_bits_bypassCtrl_bypassDelay_2",
}

# Read-request channels: output ren/addr plus the payload field that drives it.
READ_REQUESTS: Dict[str, Dict[str, str]] = {
    "fp": {
        "ren": "out_is1FpRdAddrNext_0_ren",
        "addr": "out_is1FpRdAddrNext_0_addr",
        "addr_mask": "0xFF",
        "source": "fpRen_0",
        "gate": "bypassDelay_0",
    },
    "vp0": {
        "ren": "out_is1VpRdAddrNext_0_ren",
        "addr": "out_is1VpRdAddrNext_0_addr",
        "addr_mask": "0x7F",
        "source": "vpRen_0",
    },
    "vp1": {
        "ren": "out_is1VpRdAddrNext_1_ren",
        "addr": "out_is1VpRdAddrNext_1_addr",
        "addr_mask": "0x7F",
        "source": "vpRen_1",
    },
    "vp2": {
        "ren": "out_is1VpRdAddrNext_2_ren",
        "addr": "out_is1VpRdAddrNext_2_addr",
        "addr_mask": "0x7F",
        "source": "vpRen_2",
    },
    "v0": {
        "ren": "out_is1V0RdAddrNext_0_ren",
        "addr": "out_is1V0RdAddrNext_0_addr",
        "addr_mask": "0x1F",
        "valid": "psrcV0_valid",
        "addr_source": "psrcV0_bits",
    },
    "vl": {
        "ren": "out_is1VlRdAddrNext_0_ren",
        "addr": "out_is1VlRdAddrNext_0_addr",
        "addr_mask": "0x1F",
        "valid": "psrcVl_valid",
        "addr_source": "psrcVl_bits",
    },
}

READ_IDENTITY_FIELDS: Tuple[str, ...] = (
    "out_is1FpRdAddrNext_0_robIdx_flag",
    "out_is1FpRdAddrNext_0_robIdx_value",
    "out_is1FpRdAddrNext_0_robIdx_isFormer",
    "out_is1VpRdAddrNext_0_robIdx_flag",
    "out_is1VpRdAddrNext_0_robIdx_value",
    "out_is1VpRdAddrNext_0_robIdx_isFormer",
    "out_is1VpRdAddrNext_1_robIdx_flag",
    "out_is1VpRdAddrNext_1_robIdx_value",
    "out_is1VpRdAddrNext_1_robIdx_isFormer",
    "out_is1VpRdAddrNext_2_robIdx_flag",
    "out_is1VpRdAddrNext_2_robIdx_value",
    "out_is1VpRdAddrNext_2_robIdx_isFormer",
    "out_is1V0RdAddrNext_0_robIdx_flag",
    "out_is1V0RdAddrNext_0_robIdx_value",
    "out_is1V0RdAddrNext_0_robIdx_isFormer",
    "out_is1VlRdAddrNext_0_robIdx_flag",
    "out_is1VlRdAddrNext_0_robIdx_value",
    "out_is1VlRdAddrNext_0_robIdx_isFormer",
)


def _bit(value: int, index: int) -> int:
    return (int(value) >> index) & 1


def _identity(fields: Mapping[str, int], prefix: str) -> Tuple[int, int, int]:
    return (
        int(fields.get(f"{prefix}_flag", 0)),
        int(fields.get(f"{prefix}_value", 0)),
        int(fields.get(f"{prefix}_isFormer", 0)),
    )


def flush_hit(stage_identity: Tuple[int, int, int], flush_values: Mapping[str, int]) -> bool:
    """Documented flush filter: hit or younger than the flush robIdx."""
    flag, value, is_former = stage_identity
    flush_flag = int(flush_values.get("in_flush_bits_robIdx_flag", 0))
    flush_value = int(flush_values.get("in_flush_bits_robIdx_value", 0))
    flush_former = int(flush_values.get("in_flush_bits_robIdx_isFormer", 0))
    level = int(flush_values.get("in_flush_bits_level", 0))
    same_entry = flag == flush_flag and value == flush_value
    if level and same_entry and is_former == flush_former:
        return True
    if flag != flush_flag or value > flush_value:
        return True
    if same_entry and not is_former and flush_former:
        return True
    return False


@dataclass
class PipelineChecker:
    """Shadow pipeline + independent comparison for the exported observations."""

    cycle: int = 0
    checks: int = 0
    errors: List[str] = dataclass_field(default_factory=list)
    flush_cycles: int = 0
    stale: bool = False
    is0_valid: int = 0
    is1_valid: int = 0
    is2_valid: int = 0
    ex0_valid: int = 0
    is0: Dict[str, int] = dataclass_field(default_factory=dict)
    is1: Dict[str, int] = dataclass_field(default_factory=dict)
    is2: Dict[str, int] = dataclass_field(default_factory=dict)
    ex0: Dict[str, int] = dataclass_field(default_factory=dict)
    offered: int = 0
    accepted: Dict[Tuple[int, int, int], int] = dataclass_field(default_factory=dict)
    completed: set = dataclass_field(default_factory=set)
    cancelled: set = dataclass_field(default_factory=set)
    writebacks: List[Tuple[int, Tuple[int, int, int]]] = dataclass_field(default_factory=list)
    scoreboard: Any = None

    def reset(self) -> None:
        self.is0_valid = self.is1_valid = self.is2_valid = self.ex0_valid = 0
        self.is0.clear()
        self.is1.clear()
        self.is2.clear()
        self.ex0.clear()
        self.cancelled.update(self.accepted)
        self.accepted.clear()
        self.stale = False

    def _check(self, cycle: int, name: str, expected: int, actual: int,
               errors: List[str]) -> None:
        self.checks += 1
        if self.scoreboard is None:
            self.scoreboard = Scoreboard("IssuePipeVialuVidivVfmacVfdiv.pipeline")
        try:
            self.scoreboard.check(expected=int(expected), actual=int(actual))
        except ScoreboardMismatch as error:
            errors.append(
                f"cycle {cycle}: {name} expected={expected} actual={actual} "
                f"({error})")

    def _uop_payload(self, inputs: Mapping[str, int]) -> Dict[str, int]:
        return {
            name: int(value) for name, value in inputs.items()
            if name.startswith("in_is0Next_bits_")
        }

    def observe(self, inputs: Mapping[str, int], outputs: OutputSnapshot) -> None:
        cycle = self.cycle
        self.cycle += 1
        errors: List[str] = []

        # Constant outputs hold regardless of pipeline state.
        self._check(cycle, "out_is0Resp_success", 0,
                    outputs.get("out_is0Resp_success"), errors)
        self._check(cycle, "out_outFuLat_1_bits", 0x1F,
                    outputs.get("out_outFuLat_1_bits"), errors)
        self._check(cycle, "out_v0WbNext_data", 0,
                    outputs.get("out_v0WbNext_data"), errors)
        self._check(cycle, "out_robWbNext_bits_exceptionVec_2", 0,
                    outputs.get("out_robWbNext_bits_exceptionVec_2"), errors)

        reset = int(inputs.get("reset", 0))
        flush_valid = int(inputs.get("in_flush_valid", 0))

        if reset:
            self.reset()
            self._finish_cycle(errors)
            return

        if flush_valid:
            self.flush_cycles += 1
            self.stale = True
            self._finish_cycle(errors)
            return

        if self.stale:
            self._finish_cycle(errors)
            return

        is0_failed = int(inputs.get("in_is0RdFail", 0)) & int(
            inputs.get("in_is0LdCancel", 0))
        fp_fail = int(inputs.get("in_is2FpRdFailNext_0", 0))
        is1_next_valid = self.is0_valid & (1 - is0_failed)

        # is0 / is1 responses.
        self._check(cycle, "out_is0Resp_fail", self.is0_valid & is0_failed,
                    outputs.get("out_is0Resp_fail"), errors)
        self._check(cycle, "out_is1Resp_fail", self.is1_valid & fp_fail,
                    outputs.get("out_is1Resp_fail"), errors)
        self._check(cycle, "out_is1Resp_success", self.is1_valid & (1 - fp_fail),
                    outputs.get("out_is1Resp_success"), errors)

        # is1 read requests derived from the is0 payload (is1Next payload).
        payload = self.is0
        for channel, spec in READ_REQUESTS.items():
            if "valid" in spec:
                ren = is1_next_valid & int(payload.get(
                    f"in_is0Next_bits_{spec['valid']}", 0))
                addr_source = f"in_is0Next_bits_{spec['addr_source']}"
            elif "gate" in spec:
                ren = (
                    is1_next_valid
                    & int(payload.get(f"in_is0Next_bits_{spec['source']}", 0))
                    & _bit(payload.get(f"in_is0Next_bits_{spec['gate']}", 0), 1)
                )
                addr_source = f"in_is0Next_bits_psrc_{channel[-1]}" if channel.startswith(
                    "vp") else "in_is0Next_bits_psrc_0"
            else:
                ren = is1_next_valid & int(payload.get(
                    f"in_is0Next_bits_{spec['source']}", 0))
                addr_source = f"in_is0Next_bits_psrc_{channel[-1]}" if channel.startswith(
                    "vp") else "in_is0Next_bits_psrc_0"
            self._check(cycle, spec["ren"], ren, outputs.get(spec["ren"]), errors)
            if is1_next_valid:
                addr = int(payload.get(addr_source, 0)) & int(spec["addr_mask"], 0)
                self._check(cycle, spec["addr"], addr,
                            outputs.get(spec["addr"]), errors)

        if is1_next_valid:
            expected_flag, expected_value, expected_former = _identity(
                payload, "in_is0Next_bits_robIdx")
            for name in READ_IDENTITY_FIELDS:
                if name.endswith("_flag"):
                    expected = expected_flag
                elif name.endswith("_value"):
                    expected = expected_value
                else:
                    expected = expected_former
                self._check(cycle, name, expected, outputs.get(name), errors)

        # ex0 register: registered valid plus identity/control payload.
        self._check(cycle, "out_ex0_valid", self.ex0_valid,
                    outputs.get("out_ex0_valid"), errors)
        if self.ex0_valid:
            for input_name, output_name in EX0_CTRL_MAP.items():
                self._check(cycle, output_name,
                            int(self.ex0.get(input_name, 0)),
                            outputs.get(output_name), errors)
            self._check(cycle, "out_ex0_bits_data_imm",
                        int(self.ex0.get("in_is0Next_bits_imm", 0)),
                        outputs.get("out_ex0_bits_data_imm"), errors)
            self._check(cycle, "out_ex0_bits_data_v0", 0,
                        outputs.get("out_ex0_bits_data_v0"), errors)

        # Identity ledger: offered/accepted/completed.
        in_valid = int(inputs.get("in_is0Next_valid", 0))
        if in_valid:
            self.offered += 1
            uid = _identity(inputs, "in_is0Next_bits_robIdx")
            if uid in self.accepted:
                errors.append(
                    f"cycle {cycle}: duplicate acceptance of robIdx {uid}")
            self.accepted[uid] = cycle
        if int(outputs.get("out_robWbNext_valid")):
            uid = (
                int(outputs.get("out_robWbNext_bits_robIdx_flag")),
                int(outputs.get("out_robWbNext_bits_robIdx_value")),
                int(outputs.get("out_robWbNext_bits_robIdx_isFormer")),
            )
            self.writebacks.append((cycle, uid))
            if uid in self.accepted:
                self.completed.add(uid)

        self._update_shadow(inputs, is0_failed, fp_fail)
        self._finish_cycle(errors)

    def _update_shadow(self, inputs: Mapping[str, int], is0_failed: int,
                       fp_fail: int) -> None:
        old_is0_valid, old_is1_valid, old_is2_valid = (
            self.is0_valid, self.is1_valid, self.is2_valid)
        old_is0 = dict(self.is0)
        old_is1 = dict(self.is1)
        old_is2 = dict(self.is2)

        new_is0_valid = int(inputs.get("in_is0Next_valid", 0))
        new_is1_valid = old_is0_valid & (1 - is0_failed)
        new_is2_valid = old_is1_valid & (1 - fp_fail)
        new_ex0_valid = old_is2_valid

        self.is0_valid = new_is0_valid
        if new_is0_valid:
            self.is0 = self._uop_payload(inputs)
        else:
            self.is0 = old_is0
        self.is1_valid = new_is1_valid
        self.is1 = old_is0
        self.is2_valid = new_is2_valid
        self.is2 = old_is1
        self.ex0_valid = new_ex0_valid
        self.ex0 = old_is2

    def _finish_cycle(self, errors: List[str]) -> None:
        if errors:
            self.errors.extend(errors)
            raise CheckerError("; ".join(errors))

    def outstanding(self) -> List[Tuple[int, int, int]]:
        return sorted(set(self.accepted) - self.completed - self.cancelled)

    def summary(self) -> Dict[str, object]:
        return {
            "cycles": self.cycle,
            "checks": self.checks,
            "errors": len(self.errors),
            "flush_cycles": self.flush_cycles,
            "stale": self.stale,
            "offered": self.offered,
            "accepted": len(self.accepted),
            "completed": len(self.completed),
            "cancelled": len(self.cancelled),
            "outstanding": self.outstanding(),
            "writebacks": list(self.writebacks),
        }

    def assert_no_errors(self) -> None:
        if self.errors:
            raise CheckerError("; ".join(self.errors))

    def assert_no_outstanding(self) -> None:
        remaining = self.outstanding()
        if remaining:
            raise CheckerError(
                "outstanding accepted uops without observed writeback: "
                f"{remaining}")
