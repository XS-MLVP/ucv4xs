"""Toffee test environment for IssuePipeVialuVimacVmoveVfcvtVfmac.

The DUT has no ready/backpressure; the upstream producer (this environment's
offer/drive API) injects at most one uop per rising edge. All input fields are
driven as a complete validated Bundle mapping and all outputs are sampled into
an immutable snapshot on the stable rising-edge phase. Port schema is generated
from the frozen top-level RTL: 128 drive inputs (excluding clock, owned by the
execution backend) and 107 outputs.
"""

from dataclasses import dataclass
from typing import Any

from toffee import (
    Bundle,
    ClockCycles,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)

try:
    from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.coverage import FunctionalCoverage
except Exception:  # when pytest runs with ut_project on sys.path
    from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.coverage import FunctionalCoverage

INPUT_SCHEMA = {
    "reset": Field("reset", width=1),
    "in_flush_valid": Field("in_flush_valid", width=1),
    "in_flush_bits_ftqIdx_flag": Field("in_flush_bits_ftqIdx_flag", width=1),
    "in_flush_bits_ftqIdx_value": Field("in_flush_bits_ftqIdx_value", width=6),
    "in_flush_bits_canTrain": Field("in_flush_bits_canTrain", width=1),
    "in_flush_bits_pc": Field("in_flush_bits_pc", width=51),
    "in_flush_bits_taken": Field("in_flush_bits_taken", width=1),
    "in_flush_bits_isMisPred": Field("in_flush_bits_isMisPred", width=1),
    "in_flush_bits_ftqOffset": Field("in_flush_bits_ftqOffset", width=5),
    "in_flush_bits_isRVC": Field("in_flush_bits_isRVC", width=1),
    "in_flush_bits_attribute_branchType": Field("in_flush_bits_attribute_branchType", width=2),
    "in_flush_bits_attribute_rasAction": Field("in_flush_bits_attribute_rasAction", width=2),
    "in_flush_bits_target": Field("in_flush_bits_target", width=51),
    "in_flush_bits_level": Field("in_flush_bits_level", width=1),
    "in_flush_bits_backendIGPF": Field("in_flush_bits_backendIGPF", width=1),
    "in_flush_bits_backendIPF": Field("in_flush_bits_backendIPF", width=1),
    "in_flush_bits_backendIAF": Field("in_flush_bits_backendIAF", width=1),
    "in_flush_bits_robIdx_flag": Field("in_flush_bits_robIdx_flag", width=1),
    "in_flush_bits_robIdx_value": Field("in_flush_bits_robIdx_value", width=8),
    "in_flush_bits_robIdx_isFormer": Field("in_flush_bits_robIdx_isFormer", width=1),
    "in_flush_bits_interrupt": Field("in_flush_bits_interrupt", width=1),
    "in_flush_bits_isFromLoad": Field("in_flush_bits_isFromLoad", width=1),
    "in_flush_bits_fullTarget": Field("in_flush_bits_fullTarget", width=64),
    "in_flush_bits_satpFlush": Field("in_flush_bits_satpFlush", width=1),
    "in_flush_bits_stFtqIdx_flag": Field("in_flush_bits_stFtqIdx_flag", width=1),
    "in_flush_bits_stFtqIdx_value": Field("in_flush_bits_stFtqIdx_value", width=6),
    "in_flush_bits_stFtqOffset": Field("in_flush_bits_stFtqOffset", width=5),
    "in_flush_bits_stIsRVC": Field("in_flush_bits_stIsRVC", width=1),
    "in_flush_bits_debugIsCtrl": Field("in_flush_bits_debugIsCtrl", width=1),
    "in_flush_bits_debugIsMemVio": Field("in_flush_bits_debugIsMemVio", width=1),
    "in_is0Next_valid": Field("in_is0Next_valid", width=1),
    "in_is0Next_bits_fuType": Field("in_is0Next_bits_fuType", width=32),
    "in_is0Next_bits_opcode": Field("in_is0Next_bits_opcode", width=12),
    "in_is0Next_bits_robIdx_flag": Field("in_is0Next_bits_robIdx_flag", width=1),
    "in_is0Next_bits_robIdx_value": Field("in_is0Next_bits_robIdx_value", width=8),
    "in_is0Next_bits_robIdx_isFormer": Field("in_is0Next_bits_robIdx_isFormer", width=1),
    "in_is0Next_bits_chanelIdx": Field("in_is0Next_bits_chanelIdx", width=3),
    "in_is0Next_bits_uopIdx": Field("in_is0Next_bits_uopIdx", width=3),
    "in_is0Next_bits_gpRen_0": Field("in_is0Next_bits_gpRen_0", width=1),
    "in_is0Next_bits_gpRen_1": Field("in_is0Next_bits_gpRen_1", width=1),
    "in_is0Next_bits_gpRen_2": Field("in_is0Next_bits_gpRen_2", width=1),
    "in_is0Next_bits_fpRen_0": Field("in_is0Next_bits_fpRen_0", width=1),
    "in_is0Next_bits_fpRen_1": Field("in_is0Next_bits_fpRen_1", width=1),
    "in_is0Next_bits_fpRen_2": Field("in_is0Next_bits_fpRen_2", width=1),
    "in_is0Next_bits_vpRen_0": Field("in_is0Next_bits_vpRen_0", width=1),
    "in_is0Next_bits_vpRen_1": Field("in_is0Next_bits_vpRen_1", width=1),
    "in_is0Next_bits_vpRen_2": Field("in_is0Next_bits_vpRen_2", width=1),
    "in_is0Next_bits_psrc_0": Field("in_is0Next_bits_psrc_0", width=8),
    "in_is0Next_bits_psrc_1": Field("in_is0Next_bits_psrc_1", width=8),
    "in_is0Next_bits_psrc_2": Field("in_is0Next_bits_psrc_2", width=8),
    "in_is0Next_bits_psrcV0_valid": Field("in_is0Next_bits_psrcV0_valid", width=1),
    "in_is0Next_bits_psrcV0_bits": Field("in_is0Next_bits_psrcV0_bits", width=5),
    "in_is0Next_bits_psrcVl_valid": Field("in_is0Next_bits_psrcVl_valid", width=1),
    "in_is0Next_bits_psrcVl_bits": Field("in_is0Next_bits_psrcVl_bits", width=5),
    "in_is0Next_bits_imm": Field("in_is0Next_bits_imm", width=5),
    "in_is0Next_bits_immType": Field("in_is0Next_bits_immType", width=4),
    "in_is0Next_bits_bypassDelay_0": Field("in_is0Next_bits_bypassDelay_0", width=2),
    "in_is0Next_bits_bypassDelay_1": Field("in_is0Next_bits_bypassDelay_1", width=2),
    "in_is0Next_bits_bypassDelay_2": Field("in_is0Next_bits_bypassDelay_2", width=2),
    "in_is0Next_bits_bypassSource_0_idx": Field("in_is0Next_bits_bypassSource_0_idx", width=4),
    "in_is0Next_bits_bypassSource_1_idx": Field("in_is0Next_bits_bypassSource_1_idx", width=4),
    "in_is0Next_bits_bypassSource_2_idx": Field("in_is0Next_bits_bypassSource_2_idx", width=4),
    "in_is0Next_bits_gpWen": Field("in_is0Next_bits_gpWen", width=1),
    "in_is0Next_bits_fpWen": Field("in_is0Next_bits_fpWen", width=1),
    "in_is0Next_bits_vpWen": Field("in_is0Next_bits_vpWen", width=1),
    "in_is0Next_bits_pdest": Field("in_is0Next_bits_pdest", width=8),
    "in_is0Next_bits_v0Wen": Field("in_is0Next_bits_v0Wen", width=1),
    "in_is0Next_bits_vlWen": Field("in_is0Next_bits_vlWen", width=1),
    "in_is0Next_bits_pdestV0": Field("in_is0Next_bits_pdestV0", width=5),
    "in_is0Next_bits_fflagsWen": Field("in_is0Next_bits_fflagsWen", width=1),
    "in_is0Next_bits_vxsatWen": Field("in_is0Next_bits_vxsatWen", width=1),
    "in_is0Next_bits_latency": Field("in_is0Next_bits_latency", width=3),
    "in_is0Next_bits_vm": Field("in_is0Next_bits_vm", width=1),
    "in_is0Next_bits_src12Rev": Field("in_is0Next_bits_src12Rev", width=1),
    "in_is0Next_bits_frm": Field("in_is0Next_bits_frm", width=3),
    "in_is0Next_bits_vtype_illegal": Field("in_is0Next_bits_vtype_illegal", width=1),
    "in_is0Next_bits_vtype_vma": Field("in_is0Next_bits_vtype_vma", width=1),
    "in_is0Next_bits_vtype_vta": Field("in_is0Next_bits_vtype_vta", width=1),
    "in_is0Next_bits_vtype_vsew": Field("in_is0Next_bits_vtype_vsew", width=3),
    "in_is0Next_bits_vtype_vlmul": Field("in_is0Next_bits_vtype_vlmul", width=3),
    "in_is0RdFail": Field("in_is0RdFail", width=1),
    "in_is0WtFail": Field("in_is0WtFail", width=1),
    "in_is0LdCancel": Field("in_is0LdCancel", width=1),
    "in_is2VpRdDataNext_2_data": Field("in_is2VpRdDataNext_2_data", width=128),
    "in_is2VpRdDataNext_1_data": Field("in_is2VpRdDataNext_1_data", width=128),
    "in_is2VpRdDataNext_0_data": Field("in_is2VpRdDataNext_0_data", width=128),
    "in_is2VlRdDataNext_0_data": Field("in_is2VlRdDataNext_0_data", width=8),
    "in_ex0FpRdDataNext_0_data": Field("in_ex0FpRdDataNext_0_data", width=64),
    "in_is2FpRdFailNext_0": Field("in_is2FpRdFailNext_0", width=1),
    "in_vpWbM1_0": Field("in_vpWbM1_0", width=128),
    "in_vpWbM1_1": Field("in_vpWbM1_1", width=128),
    "in_vpWbM1_2": Field("in_vpWbM1_2", width=128),
    "in_vpWbM1_3": Field("in_vpWbM1_3", width=128),
    "in_vpWbM1_4": Field("in_vpWbM1_4", width=128),
    "in_vpWbM1_5": Field("in_vpWbM1_5", width=128),
    "in_vpWbM1_6": Field("in_vpWbM1_6", width=128),
    "in_vpWb0_0": Field("in_vpWb0_0", width=128),
    "in_vpWb0_1": Field("in_vpWb0_1", width=128),
    "in_vpWb0_2": Field("in_vpWb0_2", width=128),
    "in_vpWb0_3": Field("in_vpWb0_3", width=128),
    "in_vpWb0_4": Field("in_vpWb0_4", width=128),
    "in_vpWb0_5": Field("in_vpWb0_5", width=128),
    "in_vpWb0_6": Field("in_vpWb0_6", width=128),
    "in_vpWb1_0": Field("in_vpWb1_0", width=128),
    "in_vpWb1_1": Field("in_vpWb1_1", width=128),
    "in_vpWb1_2": Field("in_vpWb1_2", width=128),
    "in_vpWb1_3": Field("in_vpWb1_3", width=128),
    "in_vpWb1_4": Field("in_vpWb1_4", width=128),
    "in_vpWb1_5": Field("in_vpWb1_5", width=128),
    "in_vpWb1_6": Field("in_vpWb1_6", width=128),
    "in_gpWb0_0": Field("in_gpWb0_0", width=64),
    "in_gpWb0_1": Field("in_gpWb0_1", width=64),
    "in_gpWb0_2": Field("in_gpWb0_2", width=64),
    "in_gpWb0_3": Field("in_gpWb0_3", width=64),
    "in_gpWb0_4": Field("in_gpWb0_4", width=64),
    "in_gpWb0_5": Field("in_gpWb0_5", width=64),
    "in_gpWb0_6": Field("in_gpWb0_6", width=64),
    "in_gpWb0_7": Field("in_gpWb0_7", width=64),
    "in_gpWb0_8": Field("in_gpWb0_8", width=64),
    "in_fpWb0_0": Field("in_fpWb0_0", width=64),
    "in_fpWb0_1": Field("in_fpWb0_1", width=64),
    "in_fpWb0_2": Field("in_fpWb0_2", width=64),
    "in_fpWb0_3": Field("in_fpWb0_3", width=64),
    "in_fpWb0_4": Field("in_fpWb0_4", width=64),
    "in_fpWb0_5": Field("in_fpWb0_5", width=64),
    "in_fpWb0_6": Field("in_fpWb0_6", width=64),
    "in_frm": Field("in_frm", width=3),
    "in_vxrm": Field("in_vxrm", width=2),
}

OUTPUT_SCHEMA = {
    "out_is0Resp_fail": Field("out_is0Resp_fail", width=1),
    "out_is0Resp_success": Field("out_is0Resp_success", width=1),
    "out_is1Resp_fail": Field("out_is1Resp_fail", width=1),
    "out_is1Resp_success": Field("out_is1Resp_success", width=1),
    "out_is1FpRdAddrNext_0_ren": Field("out_is1FpRdAddrNext_0_ren", width=1),
    "out_is1FpRdAddrNext_0_addr": Field("out_is1FpRdAddrNext_0_addr", width=8),
    "out_is1FpRdAddrNext_0_robIdx_flag": Field("out_is1FpRdAddrNext_0_robIdx_flag", width=1),
    "out_is1FpRdAddrNext_0_robIdx_value": Field("out_is1FpRdAddrNext_0_robIdx_value", width=8),
    "out_is1FpRdAddrNext_0_robIdx_isFormer": Field("out_is1FpRdAddrNext_0_robIdx_isFormer", width=1),
    "out_is1FpRdAddrNext_0_chanelIdx": Field("out_is1FpRdAddrNext_0_chanelIdx", width=3),
    "out_is1VpRdAddrNext_2_ren": Field("out_is1VpRdAddrNext_2_ren", width=1),
    "out_is1VpRdAddrNext_2_addr": Field("out_is1VpRdAddrNext_2_addr", width=7),
    "out_is1VpRdAddrNext_2_robIdx_flag": Field("out_is1VpRdAddrNext_2_robIdx_flag", width=1),
    "out_is1VpRdAddrNext_2_robIdx_value": Field("out_is1VpRdAddrNext_2_robIdx_value", width=8),
    "out_is1VpRdAddrNext_2_robIdx_isFormer": Field("out_is1VpRdAddrNext_2_robIdx_isFormer", width=1),
    "out_is1VpRdAddrNext_2_chanelIdx": Field("out_is1VpRdAddrNext_2_chanelIdx", width=3),
    "out_is1VpRdAddrNext_1_ren": Field("out_is1VpRdAddrNext_1_ren", width=1),
    "out_is1VpRdAddrNext_1_addr": Field("out_is1VpRdAddrNext_1_addr", width=7),
    "out_is1VpRdAddrNext_1_robIdx_flag": Field("out_is1VpRdAddrNext_1_robIdx_flag", width=1),
    "out_is1VpRdAddrNext_1_robIdx_value": Field("out_is1VpRdAddrNext_1_robIdx_value", width=8),
    "out_is1VpRdAddrNext_1_robIdx_isFormer": Field("out_is1VpRdAddrNext_1_robIdx_isFormer", width=1),
    "out_is1VpRdAddrNext_1_chanelIdx": Field("out_is1VpRdAddrNext_1_chanelIdx", width=3),
    "out_is1VpRdAddrNext_0_ren": Field("out_is1VpRdAddrNext_0_ren", width=1),
    "out_is1VpRdAddrNext_0_addr": Field("out_is1VpRdAddrNext_0_addr", width=7),
    "out_is1VpRdAddrNext_0_robIdx_flag": Field("out_is1VpRdAddrNext_0_robIdx_flag", width=1),
    "out_is1VpRdAddrNext_0_robIdx_value": Field("out_is1VpRdAddrNext_0_robIdx_value", width=8),
    "out_is1VpRdAddrNext_0_robIdx_isFormer": Field("out_is1VpRdAddrNext_0_robIdx_isFormer", width=1),
    "out_is1VpRdAddrNext_0_chanelIdx": Field("out_is1VpRdAddrNext_0_chanelIdx", width=3),
    "out_is1V0RdAddrNext_0_ren": Field("out_is1V0RdAddrNext_0_ren", width=1),
    "out_is1V0RdAddrNext_0_addr": Field("out_is1V0RdAddrNext_0_addr", width=5),
    "out_is1V0RdAddrNext_0_robIdx_flag": Field("out_is1V0RdAddrNext_0_robIdx_flag", width=1),
    "out_is1V0RdAddrNext_0_robIdx_value": Field("out_is1V0RdAddrNext_0_robIdx_value", width=8),
    "out_is1V0RdAddrNext_0_robIdx_isFormer": Field("out_is1V0RdAddrNext_0_robIdx_isFormer", width=1),
    "out_is1V0RdAddrNext_0_chanelIdx": Field("out_is1V0RdAddrNext_0_chanelIdx", width=3),
    "out_is1VlRdAddrNext_0_ren": Field("out_is1VlRdAddrNext_0_ren", width=1),
    "out_is1VlRdAddrNext_0_addr": Field("out_is1VlRdAddrNext_0_addr", width=5),
    "out_is1VlRdAddrNext_0_robIdx_flag": Field("out_is1VlRdAddrNext_0_robIdx_flag", width=1),
    "out_is1VlRdAddrNext_0_robIdx_value": Field("out_is1VlRdAddrNext_0_robIdx_value", width=8),
    "out_is1VlRdAddrNext_0_robIdx_isFormer": Field("out_is1VlRdAddrNext_0_robIdx_isFormer", width=1),
    "out_is1VlRdAddrNext_0_chanelIdx": Field("out_is1VlRdAddrNext_0_chanelIdx", width=3),
    "out_vpWbM3Wakeup_wen": Field("out_vpWbM3Wakeup_wen", width=1),
    "out_vpWbM3Wakeup_pdest": Field("out_vpWbM3Wakeup_pdest", width=7),
    "out_vpWbM3Wakeup_delay": Field("out_vpWbM3Wakeup_delay", width=2),
    "out_ex0_valid": Field("out_ex0_valid", width=1),
    "out_ex0_bits_ctrl_robIdx_flag": Field("out_ex0_bits_ctrl_robIdx_flag", width=1),
    "out_ex0_bits_ctrl_robIdx_value": Field("out_ex0_bits_ctrl_robIdx_value", width=8),
    "out_ex0_bits_ctrl_robIdx_isFormer": Field("out_ex0_bits_ctrl_robIdx_isFormer", width=1),
    "out_ex0_bits_ctrl_uopIdx": Field("out_ex0_bits_ctrl_uopIdx", width=3),
    "out_ex0_bits_ctrl_fuType": Field("out_ex0_bits_ctrl_fuType", width=32),
    "out_ex0_bits_ctrl_opcode": Field("out_ex0_bits_ctrl_opcode", width=12),
    "out_ex0_bits_ctrl_latency": Field("out_ex0_bits_ctrl_latency", width=3),
    "out_ex0_bits_ctrl_gpWen": Field("out_ex0_bits_ctrl_gpWen", width=1),
    "out_ex0_bits_ctrl_fpWen": Field("out_ex0_bits_ctrl_fpWen", width=1),
    "out_ex0_bits_ctrl_vpWen": Field("out_ex0_bits_ctrl_vpWen", width=1),
    "out_ex0_bits_ctrl_pdest": Field("out_ex0_bits_ctrl_pdest", width=8),
    "out_ex0_bits_ctrl_v0Wen": Field("out_ex0_bits_ctrl_v0Wen", width=1),
    "out_ex0_bits_ctrl_pdestV0": Field("out_ex0_bits_ctrl_pdestV0", width=5),
    "out_ex0_bits_ctrl_fflagsWen": Field("out_ex0_bits_ctrl_fflagsWen", width=1),
    "out_ex0_bits_ctrl_vxsatWen": Field("out_ex0_bits_ctrl_vxsatWen", width=1),
    "out_ex0_bits_ctrl_frm": Field("out_ex0_bits_ctrl_frm", width=3),
    "out_ex0_bits_ctrl_vm": Field("out_ex0_bits_ctrl_vm", width=1),
    "out_ex0_bits_ctrl_src12Rev": Field("out_ex0_bits_ctrl_src12Rev", width=1),
    "out_ex0_bits_ctrl_vtype_illegal": Field("out_ex0_bits_ctrl_vtype_illegal", width=1),
    "out_ex0_bits_ctrl_vtype_vma": Field("out_ex0_bits_ctrl_vtype_vma", width=1),
    "out_ex0_bits_ctrl_vtype_vta": Field("out_ex0_bits_ctrl_vtype_vta", width=1),
    "out_ex0_bits_ctrl_vtype_vsew": Field("out_ex0_bits_ctrl_vtype_vsew", width=3),
    "out_ex0_bits_ctrl_vtype_vlmul": Field("out_ex0_bits_ctrl_vtype_vlmul", width=3),
    "out_ex0_bits_data_src_0": Field("out_ex0_bits_data_src_0", width=128),
    "out_ex0_bits_data_src_1": Field("out_ex0_bits_data_src_1", width=128),
    "out_ex0_bits_data_src_2": Field("out_ex0_bits_data_src_2", width=128),
    "out_ex0_bits_data_v0": Field("out_ex0_bits_data_v0", width=128),
    "out_ex0_bits_data_vl": Field("out_ex0_bits_data_vl", width=8),
    "out_ex0_bits_data_imm": Field("out_ex0_bits_data_imm", width=5),
    "out_ex0_bits_bypassCtrl_gpRen_0": Field("out_ex0_bits_bypassCtrl_gpRen_0", width=1),
    "out_ex0_bits_bypassCtrl_gpRen_1": Field("out_ex0_bits_bypassCtrl_gpRen_1", width=1),
    "out_ex0_bits_bypassCtrl_gpRen_2": Field("out_ex0_bits_bypassCtrl_gpRen_2", width=1),
    "out_ex0_bits_bypassCtrl_fpRen_0": Field("out_ex0_bits_bypassCtrl_fpRen_0", width=1),
    "out_ex0_bits_bypassCtrl_fpRen_1": Field("out_ex0_bits_bypassCtrl_fpRen_1", width=1),
    "out_ex0_bits_bypassCtrl_fpRen_2": Field("out_ex0_bits_bypassCtrl_fpRen_2", width=1),
    "out_ex0_bits_bypassCtrl_vpRen_0": Field("out_ex0_bits_bypassCtrl_vpRen_0", width=1),
    "out_ex0_bits_bypassCtrl_vpRen_1": Field("out_ex0_bits_bypassCtrl_vpRen_1", width=1),
    "out_ex0_bits_bypassCtrl_vpRen_2": Field("out_ex0_bits_bypassCtrl_vpRen_2", width=1),
    "out_ex0_bits_bypassCtrl_bypassSource_0_idx": Field("out_ex0_bits_bypassCtrl_bypassSource_0_idx", width=4),
    "out_ex0_bits_bypassCtrl_bypassSource_1_idx": Field("out_ex0_bits_bypassCtrl_bypassSource_1_idx", width=4),
    "out_ex0_bits_bypassCtrl_bypassSource_2_idx": Field("out_ex0_bits_bypassCtrl_bypassSource_2_idx", width=4),
    "out_ex0_bits_bypassCtrl_bypassDelay_0": Field("out_ex0_bits_bypassCtrl_bypassDelay_0", width=2),
    "out_ex0_bits_bypassCtrl_bypassDelay_1": Field("out_ex0_bits_bypassCtrl_bypassDelay_1", width=2),
    "out_ex0_bits_bypassCtrl_bypassDelay_2": Field("out_ex0_bits_bypassCtrl_bypassDelay_2", width=2),
    "out_gpWbNext_wen": Field("out_gpWbNext_wen", width=1),
    "out_gpWbNext_pdest": Field("out_gpWbNext_pdest", width=8),
    "out_gpWbNext_data": Field("out_gpWbNext_data", width=64),
    "out_fpWbNext_wen": Field("out_fpWbNext_wen", width=1),
    "out_fpWbNext_pdest": Field("out_fpWbNext_pdest", width=8),
    "out_fpWbNext_data": Field("out_fpWbNext_data", width=64),
    "out_vpWbNext_wen": Field("out_vpWbNext_wen", width=1),
    "out_vpWbNext_pdest": Field("out_vpWbNext_pdest", width=7),
    "out_vpWbNext_data": Field("out_vpWbNext_data", width=128),
    "out_v0WbNext_wen": Field("out_v0WbNext_wen", width=1),
    "out_v0WbNext_pdest": Field("out_v0WbNext_pdest", width=5),
    "out_v0WbNext_data": Field("out_v0WbNext_data", width=128),
    "out_robWbNext_valid": Field("out_robWbNext_valid", width=1),
    "out_robWbNext_bits_robIdx_flag": Field("out_robWbNext_bits_robIdx_flag", width=1),
    "out_robWbNext_bits_robIdx_value": Field("out_robWbNext_bits_robIdx_value", width=8),
    "out_robWbNext_bits_robIdx_isFormer": Field("out_robWbNext_bits_robIdx_isFormer", width=1),
    "out_robWbNext_bits_fflags": Field("out_robWbNext_bits_fflags", width=5),
    "out_robWbNext_bits_vxsat": Field("out_robWbNext_bits_vxsat", width=1),
    "out_robWbNext_bits_exceptionVec_2": Field("out_robWbNext_bits_exceptionVec_2", width=1),
}

DRIVE_INPUT_NAMES = tuple(INPUT_SCHEMA)
OUTPUT_NAMES = tuple(OUTPUT_SCHEMA)


def make_inputs(**overrides):
    """Return a complete low-default input mapping with named overrides."""
    values = {name: 0 for name in DRIVE_INPUT_NAMES}
    for key, value in overrides.items():
        if key not in values:
            raise KeyError(f"unknown input field {key!r}")
        values[key] = int(value)
    return values


def field_int(snapshot, name):
    """Read a sampled output field as an unsigned integer (X/Z raises)."""
    return int(snapshot[name].as_int())


@dataclass
class CycleRecord:
    cycle: int
    inputs: dict[str, int]
    outputs: Any


class IssuePipeEnv:
    """DUT environment: reset, single-cycle injection, output snapshots, coverage."""

    def __init__(self, dut, execution=None):
        self.dut = dut
        self.clock = dut.clock
        self.execution = execution
        self.inputs = Bundle.bind(dut, INPUT_SCHEMA, path="issuepipe.inputs")
        self.outputs = Bundle.bind(dut, OUTPUT_SCHEMA, path="issuepipe.outputs")
        self.cycle_count = 0
        self.records: list[CycleRecord] = []
        self.coverage_enabled = True
        self.coverage = FunctionalCoverage()
        self.monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=lambda event: self.sample(),
            delivery="latest",
            capacity=1,
        )
        # Inputs are combinational writes; the execution backend owns clock edges.
        for name in DRIVE_INPUT_NAMES:
            getattr(dut, name).AsImmWrite()

    # ---- driving / sampling primitives -------------------------------------
    def drive(self, **overrides):
        self.inputs.drive(make_inputs(**overrides))

    def sample(self):
        return self.outputs.sample()

    async def step(self, **overrides):
        """Drive one complete input beat at the falling edge, sample at rising edge."""
        values = make_inputs(**overrides)
        await FallingEdge(self.clock)
        self.inputs.drive(values)
        await RisingEdge(self.clock)
        self.cycle_count += 1
        snapshot = self.outputs.sample()
        self.records.append(CycleRecord(self.cycle_count, values, snapshot))
        if self.coverage_enabled:
            self.coverage.observe(values, snapshot, self.cycle_count)
        return snapshot

    async def steps(self, cycles, **overrides):
        out = []
        for _ in range(cycles):
            out.append(await self.step(**overrides))
        return out

    async def reset(self, assert_cycles=2, idle_cycles=1):
        """Assert async reset across rising edges, then release and idle."""
        await self.steps(assert_cycles, reset=1)
        await self.steps(idle_cycles, reset=0)

    async def wait_cycles(self, cycles):
        """Advance clocks with all inputs idle (reset=0)."""
        return await self.steps(cycles)

    async def offer(self, **uop_fields):
        """Inject one legal uop beat (reset=0, flush=0 unless overridden)."""
        return await self.step(**uop_fields)

    async def send_uop(self, uop, **extra):
        """Validate and inject one IssueUop transaction on in_is0Next_*.

        Returns the post-edge immutable snapshot; acceptance is the same beat
        (no ready), response/completion is observed on later sampled cycles.
        """
        payload = uop.to_inputs()
        payload.update(extra)
        return await self.offer(**payload)

    def clear_records(self):
        self.records.clear()


__all__ = [
    "CycleRecord",
    "DRIVE_INPUT_NAMES",
    "IssuePipeEnv",
    "OUTPUT_NAMES",
    "field_int",
    "make_inputs",
]
