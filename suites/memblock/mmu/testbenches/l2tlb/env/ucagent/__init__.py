"""L2TLB 测试环境端口绑定层。

依据 `L2TLB/component_spec.md` 附录 A（端口方向/位宽）与
`ut_project/docs/spec/design/L2TLB.md` 的端口核对结果，把 L2TLB 的每个真实端口
按通道绑定到 Toffee `Bundle`。本模块只负责绑定与所有权/方向核对；时序推进、
事务驱动、采样和独立比较由后续环境组件实现。

约定：
- 输入与输出分开绑定，物理端口名只在对应通道出现一次；
- 缺少端口由 `Bundle.bind` 报错；方向不符或重复绑定在本模块初始化时报错；
- 不把当前构建的输出宽度写成初始化前提，宽度核对由独立端口用例进行。
"""

import asyncio
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from toffee import (
    AsyncDriver,
    Bundle,
    ClockCycles,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
    drive_ready_valid,
)
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_execution


INACTIVE = "inactive"


# ---------------------------------------------------------------------------
# 输入通道（由测试环境驱动；端口必须实际为 input）
# ---------------------------------------------------------------------------

SYS_IN = {
    "clock": "clock",
    "reset": "reset",
}

Q0_REQ_IN = {
    "valid": "io_tlb_0_req_0_valid",
    "vpn": "io_tlb_0_req_0_bits_vpn",
    "s2xlate": "io_tlb_0_req_0_bits_s2xlate",
}

Q1_REQ_IN = {
    "valid": "io_tlb_1_req_0_valid",
    "vpn": "io_tlb_1_req_0_bits_vpn",
    "s2xlate": "io_tlb_1_req_0_bits_s2xlate",
}

R0_RESP_IN = {
    "ready": "io_tlb_0_resp_ready",
}

A_IN = {
    "ready": "auto_out_a_ready",
}

D_IN = {
    "valid": "auto_out_d_valid",
    "opcode": "auto_out_d_bits_opcode",
    "size": "auto_out_d_bits_size",
    "source": "auto_out_d_bits_source",
    "data": "auto_out_d_bits_data",
}

CTL_IN = {
    "sfence_valid": "io_sfence_valid",
    "sfence_rs1": "io_sfence_bits_rs1",
    "sfence_rs2": "io_sfence_bits_rs2",
    "sfence_addr": "io_sfence_bits_addr",
    "sfence_id": "io_sfence_bits_id",
    "sfence_hv": "io_sfence_bits_hv",
    "sfence_hg": "io_sfence_bits_hg",
    "satp_mode": "io_csr_tlb_satp_mode",
    "satp_asid": "io_csr_tlb_satp_asid",
    "satp_ppn": "io_csr_tlb_satp_ppn",
    "satp_changed": "io_csr_tlb_satp_changed",
    "vsatp_mode": "io_csr_tlb_vsatp_mode",
    "vsatp_asid": "io_csr_tlb_vsatp_asid",
    "vsatp_ppn": "io_csr_tlb_vsatp_ppn",
    "vsatp_changed": "io_csr_tlb_vsatp_changed",
    "hgatp_mode": "io_csr_tlb_hgatp_mode",
    "hgatp_vmid": "io_csr_tlb_hgatp_vmid",
    "hgatp_ppn": "io_csr_tlb_hgatp_ppn",
    "hgatp_changed": "io_csr_tlb_hgatp_changed",
    "mbmc_BME": "io_csr_tlb_mbmc_BME",
    "mbmc_CMODE": "io_csr_tlb_mbmc_CMODE",
    "mbmc_BCLEAR": "io_csr_tlb_mbmc_BCLEAR",
    "mbmc_BMA": "io_csr_tlb_mbmc_BMA",
    "priv_mxr": "io_csr_tlb_priv_mxr",
    "priv_sum": "io_csr_tlb_priv_sum",
    "priv_vmxr": "io_csr_tlb_priv_vmxr",
    "priv_vsum": "io_csr_tlb_priv_vsum",
    "priv_virt": "io_csr_tlb_priv_virt",
    "priv_virtChanged": "io_csr_tlb_priv_virtChanged",
    "priv_fenceVirt": "io_csr_tlb_priv_fenceVirt",
    "priv_spvp": "io_csr_tlb_priv_spvp",
    "priv_imode": "io_csr_tlb_priv_imode",
    "priv_dmode": "io_csr_tlb_priv_dmode",
    "priv_debug": "io_csr_tlb_priv_debug",
    "mPBMTE": "io_csr_tlb_mPBMTE",
    "hPBMTE": "io_csr_tlb_hPBMTE",
    "pfRefresh_enable": "io_csr_tlb_pfRefresh_enable",
    "pmm_mseccfg": "io_csr_tlb_pmm_mseccfg",
    "pmm_menvcfg": "io_csr_tlb_pmm_menvcfg",
    "pmm_henvcfg": "io_csr_tlb_pmm_henvcfg",
    "pmm_hstatus": "io_csr_tlb_pmm_hstatus",
    "pmm_senvcfg": "io_csr_tlb_pmm_senvcfg",
    "distributeCsr_valid": "io_csr_distributeCsr_w_valid",
    "distributeCsr_addr": "io_csr_distributeCsr_w_bits_addr",
    "distributeCsr_data": "io_csr_distributeCsr_w_bits_data",
}

WFI_IN = {
    "req": "io_wfi_wfiReq",
}


# ---------------------------------------------------------------------------
# 输出通道（由测试环境采样；端口必须实际为 output）
# ---------------------------------------------------------------------------

Q0_REQ_OUT = {
    "ready": "io_tlb_0_req_0_ready",
}

Q1_REQ_OUT = {
    "ready": "io_tlb_1_req_0_ready",
}

A_OUT = {
    "valid": "auto_out_a_valid",
    "source": "auto_out_a_bits_source",
    "address": "auto_out_a_bits_address",
}

R0_RESP_OUT = {
    "valid": "io_tlb_0_resp_valid",
    "s2xlate": "io_tlb_0_resp_bits_s2xlate",
    "s1_entry_tag": "io_tlb_0_resp_bits_s1_entry_tag",
    "s1_entry_asid": "io_tlb_0_resp_bits_s1_entry_asid",
    "s1_entry_vmid": "io_tlb_0_resp_bits_s1_entry_vmid",
    "s1_entry_n": "io_tlb_0_resp_bits_s1_entry_n",
    "s1_entry_pbmt": "io_tlb_0_resp_bits_s1_entry_pbmt",
    "s1_entry_perm_d": "io_tlb_0_resp_bits_s1_entry_perm_d",
    "s1_entry_perm_a": "io_tlb_0_resp_bits_s1_entry_perm_a",
    "s1_entry_perm_g": "io_tlb_0_resp_bits_s1_entry_perm_g",
    "s1_entry_perm_u": "io_tlb_0_resp_bits_s1_entry_perm_u",
    "s1_entry_perm_x": "io_tlb_0_resp_bits_s1_entry_perm_x",
    "s1_entry_perm_w": "io_tlb_0_resp_bits_s1_entry_perm_w",
    "s1_entry_perm_r": "io_tlb_0_resp_bits_s1_entry_perm_r",
    "s1_entry_level": "io_tlb_0_resp_bits_s1_entry_level",
    "s1_entry_v": "io_tlb_0_resp_bits_s1_entry_v",
    "s1_entry_ppn": "io_tlb_0_resp_bits_s1_entry_ppn",
    "s1_addr_low": "io_tlb_0_resp_bits_s1_addr_low",
    "s1_ppn_low_0": "io_tlb_0_resp_bits_s1_ppn_low_0",
    "s1_ppn_low_1": "io_tlb_0_resp_bits_s1_ppn_low_1",
    "s1_ppn_low_2": "io_tlb_0_resp_bits_s1_ppn_low_2",
    "s1_ppn_low_3": "io_tlb_0_resp_bits_s1_ppn_low_3",
    "s1_ppn_low_4": "io_tlb_0_resp_bits_s1_ppn_low_4",
    "s1_ppn_low_5": "io_tlb_0_resp_bits_s1_ppn_low_5",
    "s1_ppn_low_6": "io_tlb_0_resp_bits_s1_ppn_low_6",
    "s1_ppn_low_7": "io_tlb_0_resp_bits_s1_ppn_low_7",
    "s1_valididx_0": "io_tlb_0_resp_bits_s1_valididx_0",
    "s1_valididx_1": "io_tlb_0_resp_bits_s1_valididx_1",
    "s1_valididx_2": "io_tlb_0_resp_bits_s1_valididx_2",
    "s1_valididx_3": "io_tlb_0_resp_bits_s1_valididx_3",
    "s1_valididx_4": "io_tlb_0_resp_bits_s1_valididx_4",
    "s1_valididx_5": "io_tlb_0_resp_bits_s1_valididx_5",
    "s1_valididx_6": "io_tlb_0_resp_bits_s1_valididx_6",
    "s1_valididx_7": "io_tlb_0_resp_bits_s1_valididx_7",
    "s1_pteidx_0": "io_tlb_0_resp_bits_s1_pteidx_0",
    "s1_pteidx_1": "io_tlb_0_resp_bits_s1_pteidx_1",
    "s1_pteidx_2": "io_tlb_0_resp_bits_s1_pteidx_2",
    "s1_pteidx_3": "io_tlb_0_resp_bits_s1_pteidx_3",
    "s1_pteidx_4": "io_tlb_0_resp_bits_s1_pteidx_4",
    "s1_pteidx_5": "io_tlb_0_resp_bits_s1_pteidx_5",
    "s1_pteidx_6": "io_tlb_0_resp_bits_s1_pteidx_6",
    "s1_pteidx_7": "io_tlb_0_resp_bits_s1_pteidx_7",
    "s1_pf": "io_tlb_0_resp_bits_s1_pf",
    "s1_af": "io_tlb_0_resp_bits_s1_af",
    "s2_entry_tag": "io_tlb_0_resp_bits_s2_entry_tag",
    "s2_entry_vmid": "io_tlb_0_resp_bits_s2_entry_vmid",
    "s2_entry_n": "io_tlb_0_resp_bits_s2_entry_n",
    "s2_entry_pbmt": "io_tlb_0_resp_bits_s2_entry_pbmt",
    "s2_entry_ppn": "io_tlb_0_resp_bits_s2_entry_ppn",
    "s2_entry_perm_d": "io_tlb_0_resp_bits_s2_entry_perm_d",
    "s2_entry_perm_a": "io_tlb_0_resp_bits_s2_entry_perm_a",
    "s2_entry_perm_x": "io_tlb_0_resp_bits_s2_entry_perm_x",
    "s2_entry_perm_w": "io_tlb_0_resp_bits_s2_entry_perm_w",
    "s2_entry_perm_r": "io_tlb_0_resp_bits_s2_entry_perm_r",
    "s2_entry_level": "io_tlb_0_resp_bits_s2_entry_level",
    "s2_gpf": "io_tlb_0_resp_bits_s2_gpf",
    "s2_gaf": "io_tlb_0_resp_bits_s2_gaf",
}

R1_RESP_OUT = {
    "valid": "io_tlb_1_resp_valid",
    "s2xlate": "io_tlb_1_resp_bits_s2xlate",
    "s1_entry_tag": "io_tlb_1_resp_bits_s1_entry_tag",
    "s1_entry_asid": "io_tlb_1_resp_bits_s1_entry_asid",
    "s1_entry_vmid": "io_tlb_1_resp_bits_s1_entry_vmid",
    "s1_entry_n": "io_tlb_1_resp_bits_s1_entry_n",
    "s1_entry_pbmt": "io_tlb_1_resp_bits_s1_entry_pbmt",
    "s1_entry_perm_d": "io_tlb_1_resp_bits_s1_entry_perm_d",
    "s1_entry_perm_a": "io_tlb_1_resp_bits_s1_entry_perm_a",
    "s1_entry_perm_g": "io_tlb_1_resp_bits_s1_entry_perm_g",
    "s1_entry_perm_u": "io_tlb_1_resp_bits_s1_entry_perm_u",
    "s1_entry_perm_x": "io_tlb_1_resp_bits_s1_entry_perm_x",
    "s1_entry_perm_w": "io_tlb_1_resp_bits_s1_entry_perm_w",
    "s1_entry_perm_r": "io_tlb_1_resp_bits_s1_entry_perm_r",
    "s1_entry_level": "io_tlb_1_resp_bits_s1_entry_level",
    "s1_entry_v": "io_tlb_1_resp_bits_s1_entry_v",
    "s1_entry_ppn": "io_tlb_1_resp_bits_s1_entry_ppn",
    "s1_addr_low": "io_tlb_1_resp_bits_s1_addr_low",
    "s1_ppn_low_0": "io_tlb_1_resp_bits_s1_ppn_low_0",
    "s1_ppn_low_1": "io_tlb_1_resp_bits_s1_ppn_low_1",
    "s1_ppn_low_2": "io_tlb_1_resp_bits_s1_ppn_low_2",
    "s1_ppn_low_3": "io_tlb_1_resp_bits_s1_ppn_low_3",
    "s1_ppn_low_4": "io_tlb_1_resp_bits_s1_ppn_low_4",
    "s1_ppn_low_5": "io_tlb_1_resp_bits_s1_ppn_low_5",
    "s1_ppn_low_6": "io_tlb_1_resp_bits_s1_ppn_low_6",
    "s1_ppn_low_7": "io_tlb_1_resp_bits_s1_ppn_low_7",
    "s1_valididx_0": "io_tlb_1_resp_bits_s1_valididx_0",
    "s1_valididx_1": "io_tlb_1_resp_bits_s1_valididx_1",
    "s1_valididx_2": "io_tlb_1_resp_bits_s1_valididx_2",
    "s1_valididx_3": "io_tlb_1_resp_bits_s1_valididx_3",
    "s1_valididx_4": "io_tlb_1_resp_bits_s1_valididx_4",
    "s1_valididx_5": "io_tlb_1_resp_bits_s1_valididx_5",
    "s1_valididx_6": "io_tlb_1_resp_bits_s1_valididx_6",
    "s1_valididx_7": "io_tlb_1_resp_bits_s1_valididx_7",
    "s1_pteidx_0": "io_tlb_1_resp_bits_s1_pteidx_0",
    "s1_pteidx_1": "io_tlb_1_resp_bits_s1_pteidx_1",
    "s1_pteidx_2": "io_tlb_1_resp_bits_s1_pteidx_2",
    "s1_pteidx_3": "io_tlb_1_resp_bits_s1_pteidx_3",
    "s1_pteidx_4": "io_tlb_1_resp_bits_s1_pteidx_4",
    "s1_pteidx_5": "io_tlb_1_resp_bits_s1_pteidx_5",
    "s1_pteidx_6": "io_tlb_1_resp_bits_s1_pteidx_6",
    "s1_pteidx_7": "io_tlb_1_resp_bits_s1_pteidx_7",
    "s1_pf": "io_tlb_1_resp_bits_s1_pf",
    "s1_af": "io_tlb_1_resp_bits_s1_af",
    "s2_entry_tag": "io_tlb_1_resp_bits_s2_entry_tag",
    "s2_entry_vmid": "io_tlb_1_resp_bits_s2_entry_vmid",
    "s2_entry_n": "io_tlb_1_resp_bits_s2_entry_n",
    "s2_entry_pbmt": "io_tlb_1_resp_bits_s2_entry_pbmt",
    "s2_entry_ppn": "io_tlb_1_resp_bits_s2_entry_ppn",
    "s2_entry_perm_d": "io_tlb_1_resp_bits_s2_entry_perm_d",
    "s2_entry_perm_a": "io_tlb_1_resp_bits_s2_entry_perm_a",
    "s2_entry_perm_x": "io_tlb_1_resp_bits_s2_entry_perm_x",
    "s2_entry_perm_w": "io_tlb_1_resp_bits_s2_entry_perm_w",
    "s2_entry_perm_r": "io_tlb_1_resp_bits_s2_entry_perm_r",
    "s2_entry_level": "io_tlb_1_resp_bits_s2_entry_level",
    "s2_gpf": "io_tlb_1_resp_bits_s2_gpf",
    "s2_gaf": "io_tlb_1_resp_bits_s2_gaf",
}

WFI_OUT = {
    "safe": "io_wfi_wfiSafe",
}


def _perf_outputs():
    return {f"perf_{i}_value": f"io_perf_{i}_value" for i in range(19)}


def _dft_inputs():
    mapping = {}
    for block in ("bore", "bore_1", "bore_2"):
        prefix = f"boreChildrenBd_{block}_"
        for field in (
            "array",
            "all",
            "req",
            "writeen",
            "be",
            "addr",
            "indata",
            "readen",
            "addr_rd",
        ):
            mapping[f"{block}_{field}"] = prefix + field
    for index in range(21):
        prefix = (
            "sigFromSrams_bore_"
            if index == 0
            else f"sigFromSrams_bore_{index}_"
        )
        for field in (
            "ram_hold",
            "ram_bypass",
            "ram_bp_clken",
            "ram_aux_clk",
            "ram_aux_ckbp",
            "ram_mcp_hold",
            "cgen",
        ):
            mapping[f"sig_{index}_{field}"] = prefix + field
    mapping["cg_bore_cgen"] = "cg_bore_cgen"
    mapping["cg_bore_1_cgen"] = "cg_bore_1_cgen"
    return mapping


def _dft_outputs():
    mapping = {}
    for block in ("bore", "bore_1", "bore_2"):
        prefix = f"boreChildrenBd_{block}_"
        for field in ("ack", "outdata"):
            mapping[f"{block}_{field}"] = prefix + field
    return mapping


INPUT_CHANNELS = {
    "sys": SYS_IN,
    "q0_req": Q0_REQ_IN,
    "q1_req": Q1_REQ_IN,
    "r0_resp": R0_RESP_IN,
    "a": A_IN,
    "d": D_IN,
    "ctl": CTL_IN,
    "wfi": WFI_IN,
    "dft": _dft_inputs(),
}

OUTPUT_CHANNELS = {
    "q0_req": Q0_REQ_OUT,
    "q1_req": Q1_REQ_OUT,
    "r0_resp": R0_RESP_OUT,
    "r1_resp": R1_RESP_OUT,
    "a": A_OUT,
    "wfi": WFI_OUT,
    "perf": _perf_outputs(),
    "dft": _dft_outputs(),
}

_PORT_PREFIXES = (
    "auto_out_",
    "io_",
    "boreChildrenBd_",
    "sigFromSrams_",
    "cg_",
)


def _bound_ports():
    """Return (input_ports, output_ports) as sets of physical port names."""
    inputs = set()
    outputs = set()
    for mapping in INPUT_CHANNELS.values():
        inputs.update(mapping.values())
    for mapping in OUTPUT_CHANNELS.values():
        outputs.update(mapping.values())
    return inputs, outputs


def _dut_pin_names(dut):
    names = set()
    for name in dir(dut):
        if name.startswith("_"):
            continue
        if not (name in ("clock", "reset") or name.startswith(_PORT_PREFIXES)):
            continue
        pin = getattr(dut, name, None)
        if pin is not None and hasattr(pin, "IsInIO") and hasattr(pin, "IsOutIO"):
            names.add(name)
    return names


class L2TLBPorts:
    """Bind every L2TLB port once and validate direction and ownership.

    ``inputs`` and ``outputs`` map channel name to a Toffee ``Bundle`` built
    from the real generated DUT pins. Inputs are driven by the environment;
    outputs are sampled by monitors. A port appearing in both directions or
    missing from the binding raises at construction time.
    """

    def __init__(self, dut):
        self.dut = dut
        input_ports, output_ports = _bound_ports()

        overlap = input_ports & output_ports
        if overlap:
            raise ValueError(f"ports bound as both input and output: {sorted(overlap)}")

        declared = input_ports | output_ports
        actual = _dut_pin_names(dut)
        missing = actual - declared
        if missing:
            raise ValueError(f"DUT ports missing from Bundle binding: {sorted(missing)}")
        unknown = declared - actual
        if unknown:
            raise ValueError(f"Bundle references unknown DUT ports: {sorted(unknown)}")

        self.input_ports = frozenset(input_ports)
        self.output_ports = frozenset(output_ports)
        self.port_owner = {}
        for channel, mapping in INPUT_CHANNELS.items():
            for port in mapping.values():
                self.port_owner[port] = ("input", channel)
        for channel, mapping in OUTPUT_CHANNELS.items():
            for port in mapping.values():
                self.port_owner[port] = ("output", channel)

        self.inputs = {}
        for channel, mapping in INPUT_CHANNELS.items():
            self.inputs[channel] = self._bind(channel, mapping, expect_input=True)
        self.outputs = {}
        for channel, mapping in OUTPUT_CHANNELS.items():
            self.outputs[channel] = self._bind(channel, mapping, expect_input=False)

    def _bind(self, channel, mapping, *, expect_input):
        for field, port in mapping.items():
            pin = getattr(self.dut, port)
            is_in = bool(pin.IsInIO())
            is_out = bool(pin.IsOutIO())
            if expect_input and not is_in:
                raise ValueError(
                    f"input channel {channel}.{field} maps to non-input port {port} "
                    f"(in={is_in}, out={is_out})"
                )
            if not expect_input and not is_out:
                raise ValueError(
                    f"output channel {channel}.{field} maps to non-output port {port} "
                    f"(in={is_in}, out={is_out})"
                )
        return Bundle.bind(self.dut, mapping)


__all__ = [
    "L2TLBPorts",
    "INPUT_CHANNELS",
    "OUTPUT_CHANNELS",
]


# ---------------------------------------------------------------------------
# 通道驱动
# ---------------------------------------------------------------------------

class RequestDriver(AsyncDriver):
    """Drive one L2TLB request channel with a rising-edge valid/ready handshake."""

    def __init__(self, clock, valid, ready, payload, *, name):
        self.clock = clock
        self.valid = valid
        self.ready = ready
        self.payload = payload
        super().__init__((valid, *payload.values()), name=name)

    async def _drive_one(self, request):
        def drive():
            self.payload.drive(request)

        return await drive_ready_valid(
            self.clock,
            self.valid,
            self.ready,
            drive,
            bits=self.payload,
        )


class DReturnDriver(AsyncDriver):
    """Drive one D response beat; D has no ready and is sampled on the next rising edge."""

    def __init__(self, clock, valid, payload, *, name="d_return"):
        self.clock = clock
        self.valid = valid
        self.payload = payload
        pins = (valid, *payload.values())
        super().__init__(pins, name=name)

    async def _drive_one(self, beat):
        await FallingEdge(self.clock)
        self.payload.drive(beat)
        self.valid.Set(1)
        try:
            return await RisingEdge(self.clock)
        finally:
            self.valid.Set(0)

    async def drive_beats(self, beats, *, gap_cycles=0):
        """Drive an ordered list of D beats with an exact inter-beat gap.

        ``gap_cycles=0`` drives consecutive beats (one sampled rising edge
        apart); a positive value leaves that many idle sampled cycles between
        the first and tail beat.
        """
        beats = list(beats)
        if not beats:
            return []
        edges = []
        for index, beat in enumerate(beats):
            if index and gap_cycles:
                self.valid.Set(0)
                await ClockCycles(self.clock, gap_cycles)
            await FallingEdge(self.clock)
            self.payload.drive(beat)
            self.valid.Set(1)
            edges.append(await RisingEdge(self.clock))
        self.valid.Set(0)
        return edges


# ---------------------------------------------------------------------------
# 独立模型与比较器
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable observation of all functional channels at one rising edge."""

    tick: int
    q0: Any
    q1: Any
    r0: Any
    r1: Any
    a: Any
    d: Any
    wfi: Any
    ctl: Any
    sys: Any


@dataclass(frozen=True)
class Violation:
    checkpoint: str
    message: str
    expected: Any
    actual: Any


def _val(snapshot, field):
    return snapshot[field].as_int()


class L2TLBModel:
    """Independent port-visible checker for L2TLB protocol obligations.

    The model uses only observed pins and spec rules (not RTL internals):
    - request wait stability and Q0 priority;
    - A address low 6 bits zero and read source tracking;
    - D beat count, source registration, double-beat low-then-high order;
    - entry credit bound (ready only while credit < 40);
    - R0/R1 consumption semantics and response balance;
    - WFI history after reset.

    Checks whose exact latency/configuration window is still open in the
    specification are intentionally not asserted here.
    """

    def __init__(self):
        self.reset_state()

    def reset_state(self):
        self.waiting = {source: False for source in range(8)}
        self.beat_state = {}
        self.credit = 0
        self.pending_accepts = 0
        self.prev_q = {"q0": None, "q1": None}
        self.wfi_low_cycles = 0
        self.assembled = {}

    def observe(self, snapshot: CycleSnapshot):
        violations = []

        reset = _val(snapshot.sys, "reset")
        if reset:
            self.reset_state()
            return violations

        # --- Q0/Q1 admission and hold -------------------------------------
        q0v = _val(snapshot.q0, "valid")
        q0r = _val(snapshot.q0, "ready")
        q1v = _val(snapshot.q1, "valid")
        q1r = _val(snapshot.q1, "ready")

        if q0v and q1v and q0r and q1r:
            violations.append(
                Violation("CK-HOLD", "Q0 and Q1 both accepted in the same cycle",
                          "at most one", (q0r, q1r))
            )

        for name, snap in (("q0", snapshot.q0), ("q1", snapshot.q1)):
            v = _val(snap, "valid")
            r = _val(snap, "ready")
            payload = (_val(snap, "vpn"), _val(snap, "s2xlate"))
            prev = self.prev_q[name]
            if prev is not None and prev[0] and not prev[1]:
                if not v or payload != prev[2]:
                    violations.append(
                        Violation(
                            "CK-HOLD",
                            f"{name} did not hold valid/payload while waiting for ready",
                            prev[2],
                            payload if v else "valid=0",
                        )
                    )
            self.prev_q[name] = (v, r, payload)

        # --- A read request -----------------------------------------------
        a_valid = _val(snapshot.a, "valid")
        a_ready = _val(snapshot.a, "ready")
        a_source = _val(snapshot.a, "source")
        a_address = _val(snapshot.a, "address")
        if a_valid and (a_address & 0x3F) != 0:
            violations.append(
                Violation("CK-READ", "A address low 6 bits are not zero",
                          0, a_address & 0x3F)
            )
        if a_valid and a_ready and a_source > 7:
            violations.append(
                Violation("CK-READ", "A read source outside registered range 0..7",
                          "0..7", a_source)
            )

        # --- Credit accounting --------------------------------------------
        q_accept = (1 if (q0v and q0r) else 0) + (1 if (q1v and q1r) else 0)
        r0v = _val(snapshot.r0, "valid")
        r0r = _val(snapshot.r0, "ready")
        r1v = _val(snapshot.r1, "valid")
        r0_consume = 1 if (r0v and r0r) else 0
        r1_consume = 1 if r1v else 0
        r_consume = r0_consume + r1_consume

        flush_raw = any(
            _val(snapshot.ctl, key)
            for key in (
                "sfence_valid",
                "satp_changed",
                "vsatp_changed",
                "hgatp_changed",
                "priv_virtChanged",
            )
        )
        if flush_raw:
            self.credit = 0
        else:
            if self.credit >= 40 and (q0r or q1r):
                violations.append(
                    Violation("CK-COUNT", "request ready high while credit >= 40",
                              0, (q0r, q1r))
                )
            self.credit = (self.credit + q_accept - r_consume) & 0x3F

        # --- Outstanding response balance ---------------------------------
        if (r0v and self.pending_accepts + q_accept <= 0) or (
            r1v and self.pending_accepts + q_accept <= 0
        ):
            violations.append(
                Violation("CK-RETIRE", "response valid without an accepted request",
                          "outstanding request", "none")
            )
        self.pending_accepts = max(0, self.pending_accepts + q_accept - r_consume)

        # --- Read source tracking and D beats ------------------------------
        old_waiting = dict(self.waiting)
        if a_valid and a_ready:
            if old_waiting.get(a_source, False):
                violations.append(
                    Violation("CK-TRACK", "read source reused before D tail release",
                              "released", f"source={a_source}")
                )
            self.waiting[a_source] = True
            self.beat_state.pop(a_source, None)

        d_valid = _val(snapshot.d, "valid")
        if d_valid:
            d_source = _val(snapshot.d, "source")
            d_opcode = _val(snapshot.d, "opcode")
            d_size = _val(snapshot.d, "size")
            d_data = _val(snapshot.d, "data")
            double = ((d_opcode & 1) == 1) and (d_size >= 6)
            same_cycle_a = a_valid and a_ready and a_source == d_source
            if not old_waiting.get(d_source, False) and not same_cycle_a:
                violations.append(
                    Violation("CK-TRACK", "D returned for an unregistered source",
                              "registered source", d_source)
                )
            state = self.beat_state.get(d_source)
            if state is None:
                state = {"double": double, "count": 0, "lo": None}
            elif state["double"] != double:
                violations.append(
                    Violation("CK-READ", "D beat format changed within one transaction",
                              state["double"], double)
                )
            if double and state["count"] == 0:
                state["lo"] = d_data
                state["count"] = 1
                self.beat_state[d_source] = state
                self.waiting[d_source] = True
            else:
                if double:
                    self.assembled[d_source] = (state["lo"] & ((1 << 128) - 1)) | (
                        (d_data & ((1 << 128) - 1)) << 128
                    )
                else:
                    self.assembled[d_source] = d_data
                self.beat_state.pop(d_source, None)
                self.waiting[d_source] = False

        # --- WFI history after reset --------------------------------------
        wfi_req = _val(snapshot.wfi, "req")
        wfi_safe = _val(snapshot.wfi, "safe")
        if wfi_req == 0:
            self.wfi_low_cycles += 1
        else:
            self.wfi_low_cycles = 0
        if self.wfi_low_cycles >= 3 and wfi_safe != 0:
            violations.append(
                Violation("CK-WFI", "wfiSafe must be low after wfiReq low for two clocks",
                          0, wfi_safe)
            )

        return violations


class L2TLBScoreboard:
    """Small wrapper around Toffee Scoreboard for environment-level comparisons."""

    def __init__(self, name="l2tlb-env"):
        self._scoreboard = Scoreboard(name)

    def check(self, *, expected, actual):
        self._scoreboard.check(expected=expected, actual=actual)

    def check_no_violations(self, violations):
        self.check(
            expected=[],
            actual=[(item.checkpoint, item.message) for item in violations],
        )


# ---------------------------------------------------------------------------
# 事务字段校验、响应采样与独立预期
# ---------------------------------------------------------------------------

REQUEST_FIELDS = ("channel", "vpn", "s2xlate")
D_FIELDS = ("opcode", "size", "source", "data")
MAX_VPN = (1 << 38) - 1
MAX_S2XLATE = 3
MAX_OPCODE = 15
MAX_SIZE = 7
MAX_SOURCE = 15
MAX_DATA = (1 << 256) - 1
DEFAULT_TIMEOUT_CYCLES = 256

CONTROL_WIDTHS = {
    "sfence_valid": 1,
    "sfence_rs1": 1,
    "sfence_rs2": 1,
    "sfence_addr": 50,
    "sfence_id": 16,
    "sfence_hv": 1,
    "sfence_hg": 1,
    "satp_mode": 4,
    "satp_asid": 16,
    "satp_ppn": 44,
    "satp_changed": 1,
    "vsatp_mode": 4,
    "vsatp_asid": 16,
    "vsatp_ppn": 44,
    "vsatp_changed": 1,
    "hgatp_mode": 4,
    "hgatp_vmid": 16,
    "hgatp_ppn": 44,
    "hgatp_changed": 1,
    "mbmc_BME": 1,
    "mbmc_CMODE": 1,
    "mbmc_BCLEAR": 1,
    "mbmc_BMA": 58,
    "priv_mxr": 1,
    "priv_sum": 1,
    "priv_vmxr": 1,
    "priv_vsum": 1,
    "priv_virt": 1,
    "priv_virtChanged": 1,
    "priv_fenceVirt": 1,
    "priv_spvp": 1,
    "priv_imode": 2,
    "priv_dmode": 2,
    "priv_debug": 1,
    "mPBMTE": 1,
    "hPBMTE": 1,
    "pfRefresh_enable": 1,
    "pmm_mseccfg": 2,
    "pmm_menvcfg": 2,
    "pmm_henvcfg": 2,
    "pmm_hstatus": 2,
    "pmm_senvcfg": 2,
    "distributeCsr_valid": 1,
    "distributeCsr_addr": 12,
    "distributeCsr_data": 64,
}


def _spec_response_widths():
    widths = {
        "s2xlate": 2,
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
        "s1_addr_low": 3,
    }
    for index in range(8):
        widths[f"s1_ppn_low_{index}"] = 3
    for index in range(8):
        widths[f"s1_valididx_{index}"] = 1
    for index in range(8):
        widths[f"s1_pteidx_{index}"] = 1
    widths.update(
        {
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
        }
    )
    return widths


SPEC_RESPONSE_WIDTHS = _spec_response_widths()
RESPONSE_FIELDS = tuple(SPEC_RESPONSE_WIDTHS)


def _check_binding_consistency():
    for label, mapping in (("r0", R0_RESP_OUT), ("r1", R1_RESP_OUT)):
        fields = set(mapping) - {"valid"}
        if fields != set(SPEC_RESPONSE_WIDTHS):
            missing = sorted(set(SPEC_RESPONSE_WIDTHS) - fields)
            extra = sorted(fields - set(SPEC_RESPONSE_WIDTHS))
            raise RuntimeError(
                f"{label} response binding/spec mismatch: missing={missing}, extra={extra}"
            )
    if set(CTL_IN) != set(CONTROL_WIDTHS):
        missing = sorted(set(CTL_IN) - set(CONTROL_WIDTHS))
        extra = sorted(set(CONTROL_WIDTHS) - set(CTL_IN))
        raise RuntimeError(
            f"control binding/spec mismatch: missing={missing}, extra={extra}"
        )


_check_binding_consistency()


def _require_mapping(fields, what):
    if not isinstance(fields, Mapping):
        raise TypeError(f"{what} fields must be a mapping, got {type(fields).__name__}")
    return fields


def _validate_int_range(name, value, max_value):
    if type(value) is not int or not 0 <= value <= max_value:
        raise ValueError(f"invalid {name}: {value!r} (expected int in [0, {max_value}])")
    return value


def validate_request_values(channel, vpn, s2xlate):
    if channel not in ("q0", "q1"):
        raise ValueError(f"invalid request channel: {channel!r}")
    _validate_int_range("vpn", vpn, MAX_VPN)
    _validate_int_range("s2xlate", s2xlate, MAX_S2XLATE)
    return channel, vpn, s2xlate


def validate_request_fields(fields):
    fields = _require_mapping(fields, "request")
    required = set(REQUEST_FIELDS)
    keys = set(fields)
    missing = sorted(required - keys)
    unknown = sorted(keys - required)
    if missing or unknown:
        parts = []
        if missing:
            parts.append(f"missing={missing}")
        if unknown:
            parts.append(f"unknown={unknown}")
        raise ValueError("invalid request fields: " + ", ".join(parts))
    return validate_request_values(fields["channel"], fields["vpn"], fields["s2xlate"])


def validate_d_fields(fields):
    fields = _require_mapping(fields, "d beat")
    required = set(D_FIELDS)
    keys = set(fields)
    missing = sorted(required - keys)
    unknown = sorted(keys - required)
    if missing or unknown:
        parts = []
        if missing:
            parts.append(f"missing={missing}")
        if unknown:
            parts.append(f"unknown={unknown}")
        raise ValueError("invalid d fields: " + ", ".join(parts))
    return {
        "opcode": _validate_int_range("opcode", fields["opcode"], MAX_OPCODE),
        "size": _validate_int_range("size", fields["size"], MAX_SIZE),
        "source": _validate_int_range("source", fields["source"], MAX_SOURCE),
        "data": _validate_int_range("data", fields["data"], MAX_DATA),
    }


def validate_control_fields(fields, *, required=None):
    fields = _require_mapping(fields, "control")
    keys = set(fields)
    unknown = sorted(keys - set(CONTROL_WIDTHS))
    if unknown:
        raise ValueError(f"unknown control fields: {unknown}")
    if required is not None:
        required_keys = set(required)
        unknown_required = sorted(required_keys - set(CONTROL_WIDTHS))
        if unknown_required:
            raise ValueError(f"unknown required control fields: {unknown_required}")
        missing = sorted(required_keys - keys)
        if missing:
            raise ValueError(f"missing control fields: {missing}")
    validated = {}
    for field, value in fields.items():
        width = CONTROL_WIDTHS[field]
        if type(value) is not int or not 0 <= value < (1 << width):
            raise ValueError(
                f"control field {field!r} value {value!r} out of {width}-bit range"
            )
        validated[field] = value
    return validated


def validate_expected_response(fields, *, require_all=False):
    fields = _require_mapping(fields, "expected response")
    keys = set(fields)
    unknown = sorted(keys - set(SPEC_RESPONSE_WIDTHS))
    if unknown:
        raise ValueError(f"unknown response fields: {unknown}")
    missing = sorted(set(SPEC_RESPONSE_WIDTHS) - keys)
    if require_all and missing:
        raise ValueError(f"missing response fields: {missing}")
    if not fields:
        raise ValueError("expected response must specify at least one field")
    validated = {}
    for field, value in fields.items():
        width = SPEC_RESPONSE_WIDTHS[field]
        if type(value) is not int or not 0 <= value < (1 << width):
            raise ValueError(
                f"response field {field!r} value {value!r} out of spec {width}-bit range"
            )
        validated[field] = value
    return validated


def make_expected_response(fields=None, *, require_all=False, **overrides):
    merged = {}
    if fields is not None:
        merged.update(_require_mapping(fields, "expected response"))
    duplicate = sorted(set(merged) & set(overrides))
    if duplicate:
        raise ValueError(f"duplicate response fields: {duplicate}")
    merged.update(overrides)
    return validate_expected_response(merged, require_all=require_all)


@dataclass(frozen=True)
class RequestRecord:
    channel: str
    vpn: int
    s2xlate: int
    issued: bool
    accepted: bool
    issued_tick: int
    accept_tick: Any


class RequestOffer:
    """A request submitted to the driver before its acceptance is known."""

    def __init__(self, *, channel, vpn, s2xlate, handle, issued_tick):
        self.channel = channel
        self.vpn = vpn
        self.s2xlate = s2xlate
        self.handle = handle
        self.issued = True
        self.accepted = False
        self.issued_tick = issued_tick
        self.accept_tick = None

    def record(self):
        return RequestRecord(
            channel=self.channel,
            vpn=self.vpn,
            s2xlate=self.s2xlate,
            issued=self.issued,
            accepted=self.accepted,
            issued_tick=self.issued_tick,
            accept_tick=self.accept_tick,
        )


@dataclass(frozen=True)
class ResponseRecord:
    channel: str
    tick: int
    values: Mapping
    widths: Mapping

    def __post_init__(self):
        if self.channel not in ("r0", "r1"):
            raise ValueError(f"invalid response channel: {self.channel!r}")
        expected_fields = set(SPEC_RESPONSE_WIDTHS)
        for label, items in (("values", self.values), ("widths", self.widths)):
            keys = set(items)
            missing = sorted(expected_fields - keys)
            unknown = sorted(keys - expected_fields)
            if missing or unknown:
                raise ValueError(
                    f"response {label} fields mismatch: missing={missing}, unknown={unknown}"
                )
        for field, width in self.widths.items():
            if type(width) is not int or width <= 0:
                raise ValueError(f"invalid sampled width for {field!r}: {width!r}")
        for field, value in self.values.items():
            if type(value) is not int or value < 0:
                raise ValueError(f"invalid sampled value for {field!r}: {value!r}")


@dataclass(frozen=True)
class ReadRecord:
    tick: int
    source: int
    address: int
    widths: Mapping


def evaluate_response(expected, actual, *, require_all=False):
    """Return (value_diffs, width_diffs) for one independent expected."""
    if not isinstance(actual, ResponseRecord):
        raise TypeError(f"actual must be a ResponseRecord, got {type(actual).__name__}")
    normalized = validate_expected_response(expected, require_all=require_all)
    fields = [field for field in RESPONSE_FIELDS if field in normalized]
    value_diffs = []
    width_diffs = []
    for field in fields:
        if actual.values[field] != normalized[field]:
            value_diffs.append((field, normalized[field], actual.values[field]))
        spec_width = SPEC_RESPONSE_WIDTHS[field]
        if actual.widths[field] != spec_width:
            width_diffs.append((field, spec_width, actual.widths[field]))
    return value_diffs, width_diffs


# ---------------------------------------------------------------------------
# 测试环境
# ---------------------------------------------------------------------------

def _make_sample_bundles(dut):
    def build(*mappings):
        fields = {}
        for mapping in mappings:
            for field, port in mapping.items():
                fields[field] = getattr(dut, port)
        return Bundle(**fields)

    return {
        "q0": build(INPUT_CHANNELS["q0_req"], OUTPUT_CHANNELS["q0_req"]),
        "q1": build(INPUT_CHANNELS["q1_req"], OUTPUT_CHANNELS["q1_req"]),
        "r0": build(INPUT_CHANNELS["r0_resp"], OUTPUT_CHANNELS["r0_resp"]),
        "r1": build(OUTPUT_CHANNELS["r1_resp"]),
        "a": build(INPUT_CHANNELS["a"], OUTPUT_CHANNELS["a"]),
        "d": build(INPUT_CHANNELS["d"]),
        "wfi": build(INPUT_CHANNELS["wfi"], OUTPUT_CHANNELS["wfi"]),
        "ctl": build(INPUT_CHANNELS["ctl"]),
        "sys": build(INPUT_CHANNELS["sys"]),
    }


_SAMPLE_KEYS = {
    "q0": ("valid", "vpn", "s2xlate", "ready"),
    "q1": ("valid", "vpn", "s2xlate", "ready"),
    "r0": ("ready", *R0_RESP_OUT.keys()),
    "r1": tuple(R1_RESP_OUT.keys()),
    "a": ("ready", *A_OUT.keys()),
    "d": tuple(D_IN.keys()),
    "wfi": ("req", *WFI_OUT.keys()),
    "ctl": tuple(CTL_IN.keys()),
    "sys": ("clock", "reset"),
}

# DUT outputs change at the rising edge; the values sampled at the preceding
# falling edge are the pre-edge values the DUT and environment consume at the
# next rising edge (handshake valid/payload). Inputs are taken from the rising
# edge snapshot where drivers submit them.
_PRE_OUTPUT_FIELDS = {
    "r0": tuple(R0_RESP_OUT.keys()),
    "r1": tuple(R1_RESP_OUT.keys()),
    "a": tuple(A_OUT.keys()),
    "wfi": tuple(WFI_OUT.keys()),
    "q0": ("ready",),
    "q1": ("ready",),
}


class L2TLBCoverageObserver:
    """Sample the port-observable functional coverage groups from real snapshots."""

    CONFIG_FIELDS = {
        "satp": ("satp_mode", "satp_asid", "satp_ppn"),
        "vsatp": ("vsatp_mode", "vsatp_asid", "vsatp_ppn"),
        "hgatp": ("hgatp_mode", "hgatp_vmid", "hgatp_ppn"),
        "priv": (
            "priv_mxr",
            "priv_sum",
            "priv_vmxr",
            "priv_vsum",
            "priv_virt",
            "priv_fenceVirt",
            "priv_spvp",
            "priv_imode",
            "priv_dmode",
            "priv_debug",
        ),
        "mpbmte": ("mPBMTE",),
        "hpbmt": ("hPBMTE",),
        "pmm": (
            "pmm_mseccfg",
            "pmm_menvcfg",
            "pmm_henvcfg",
            "pmm_hstatus",
            "pmm_senvcfg",
        ),
        "mbmc": ("mbmc_BME", "mbmc_CMODE", "mbmc_BCLEAR", "mbmc_BMA"),
        "pfrefresh": ("pfRefresh_enable",),
    }
    FLUSH_SOURCES = {
        "sfence_valid": "sfence",
        "satp_changed": "satp_changed",
        "vsatp_changed": "vsatp_changed",
        "hgatp_changed": "hgatp_changed",
        "priv_virtChanged": "priv_virtChanged",
    }

    def __init__(self, groups, model):
        self.groups = groups
        self.model = model
        self.prev_ctl = {key: 0 for key in CTL_IN}
        self._reset_dynamic()

    def _reset_dynamic(self):
        self.credit = 0
        self.pending = 0
        self.waiting = set()
        self.beat_state = {}
        self.cancel_pending = set()
        self.cancelled_tail_seen = False
        self.last_flush_tick = None
        self.prev_a_valid = 0
        self.pending_read_seen = False
        self.q1_wait_run = 0
        self.requeue_enqueues = 0
        self.wrap_sampled = False
        self.a_seen_since_resp = False
        self.last_a_class = None
        self.prev_wfi_req = 0
        self.prev_wfi_safe = 0
        self.wfi_deassert_pending = False
        self.wfi_tail_busy_pending = False
        self.cycles_since_reset = 0
        self.after_reset = True

    @staticmethod
    def _source_class(src):
        if src < 6:
            return "last_level"
        if src == 6:
            return "normal_ptw_6"
        if src == 7:
            return "stage2_ptw_7"
        return INACTIVE

    @staticmethod
    def _retire_source_class(src):
        if src < 6:
            return "last_level"
        if src == 6:
            return "normal_ptw"
        if src == 7:
            return "stage2_ptw"
        return INACTIVE

    @staticmethod
    def _tail_source_class(src):
        if src < 6:
            return "tail_last_level"
        if src == 6:
            return "tail_source_6"
        if src == 7:
            return "tail_source_7"
        return INACTIVE

    def _response_outcome(self, item):
        fault = any(
            _val(item, key)
            for key in ("s1_pf", "s1_af", "s2_gpf", "s2_gaf")
        )
        return "fault" if fault else "ok"

    def _response_ranges(self, item):
        s2xlate = _val(item, "s2xlate")
        return "hPBMTE" if s2xlate in (1, 3) else "mPBMTE"

    def observe(self, snapshot):
        from . import coverage as cov

        g = self.groups
        tick = snapshot.tick
        q0, q1 = snapshot.q0, snapshot.q1
        r0, r1 = snapshot.r0, snapshot.r1
        a, d, wfi, ctl, sys = (
            snapshot.a,
            snapshot.d,
            snapshot.wfi,
            snapshot.ctl,
            snapshot.sys,
        )
        reset = _val(sys, "reset")
        q0v, q0r = _val(q0, "valid"), _val(q0, "ready")
        q1v, q1r = _val(q1, "valid"), _val(q1, "ready")
        q0_fire = bool(q0v and q0r)
        q1_fire = bool(q1v and q1r)
        accept = int(q0_fire) + int(q1_fire)
        a_valid = _val(a, "valid")
        a_ready = _val(a, "ready")
        a_fire = bool(a_valid and a_ready)
        a_source = _val(a, "source")
        a_address = _val(a, "address")
        d_valid = _val(d, "valid")
        wfi_req = _val(wfi, "req")
        wfi_safe = _val(wfi, "safe")
        ctl_now = {key: _val(ctl, key) for key in CTL_IN}
        flush_raw = any(ctl_now[key] for key in self.FLUSH_SOURCES)

        if reset:
            had_count = self.credit > 0 or self.pending > 0
            had_queue = self.pending > 0
            had_waiting = bool(self.waiting)
            had_cancel = bool(self.cancel_pending)
            if had_count:
                cov.sample_reset(g["reset"], reset_clear="count_cleared")
                cov.sample_credit(g["credit"], credit_event="reset_clear")
            if had_queue:
                cov.sample_reset(g["reset"], reset_clear="queue_cleared")
            if had_waiting:
                cov.sample_reset(g["reset"], reset_clear="waiting_cleared")
            if had_cancel:
                cov.sample_reset(g["reset"], reset_clear="cancel_cleared")
            if wfi_safe == 1:
                cov.sample_reset(g["reset"], reset_wfi="wfi_delay_no_reset")
            if q0r == 1 or q1r == 1:
                cov.sample_reset(g["reset"], reset_comb_ready="comb_ready_not_txn")
            self._reset_dynamic()
            self.prev_ctl = ctl_now
            self.prev_a_valid = a_valid
            self.prev_wfi_req = wfi_req
            self.prev_wfi_safe = wfi_safe
            return

        self.cycles_since_reset += 1
        pending_before = self.pending
        credit_before = self.credit
        last_tick = self.last_flush_tick
        flush_recent = flush_raw or (
            last_tick is not None and tick - last_tick <= 6
        )
        if flush_raw:
            self.last_flush_tick = tick

        # --- ADMIT --------------------------------------------------------
        q0_accept = (1 if q0r else 0) if q0v else INACTIVE
        q1_accept = (1 if q1r else 0) if q1v else INACTIVE
        priority = INACTIVE
        if q0_fire and q1v:
            priority = "both_q0_wins"
        elif q0_fire:
            priority = "q0_only"
        elif q1_fire and not q0v:
            priority = "q1_only"
        q1_waiting = bool(q1v and not q1r)
        if q1_waiting:
            self.q1_wait_run += 1
            wait_len = self.q1_wait_run
            occupancy = max(0, pending_before - 1)
            wait_state = "empty" if occupancy == 0 else "mid"
            wait_compete = "with_q0" if q0v else "without_q0"
        else:
            self.q1_wait_run = 0
            wait_len = 0
            wait_state = INACTIVE
            wait_compete = INACTIVE
        cov.sample_admit(
            g["admit"],
            q0_accept=q0_accept,
            q1_accept=q1_accept,
            priority=priority,
            wait_len=wait_len,
            wait_state=wait_state,
            wait_compete=wait_compete,
        )

        # --- LOOKUP / events classification ------------------------------
        r0v, r0r = _val(r0, "valid"), _val(r0, "ready")
        r1v = _val(r1, "valid")
        r0_consume = bool(r0v and r0r)
        r1_consume = bool(r1v)
        consume = int(r0_consume) + int(r1_consume)

        a_class = self._source_class(a_source)
        a_retire_class = self._retire_source_class(a_source)
        a_tail_class = self._tail_source_class(a_source)
        old_a_seen = self.a_seen_since_resp
        old_last_a_class = self.last_a_class

        for channel, fired, s2xlate in (
            ("q0", q0_fire, _val(q0, "s2xlate")),
            ("q1", q1_fire, _val(q1, "s2xlate")),
        ):
            if not fired:
                continue
            route = "demand" if pending_before == 0 else "queue_head"
            outcome = "requeue" if pending_before > 0 else INACTIVE
            cov.sample_lookup(
                g["lookup"], source=channel, route=route, outcome=outcome
            )
        if a_fire:
            route = INACTIVE
            outcome = INACTIVE
            if a_source < 6:
                route = "ptw_handover"
                outcome = "miss_last"
            elif a_source == 6:
                outcome = "miss_normal"
            elif a_source == 7:
                route = "stage2_ptw"
                outcome = "miss_stage2"
            cov.sample_lookup(g["lookup"], route=route, outcome=outcome)
        if consume and not old_a_seen:
            cov.sample_lookup(g["lookup"], outcome="hit")

        # --- CREDIT events and counters -----------------------------------
        if credit_before == 40 and consume and q0r == 0:
            cov.sample_credit(g["credit"], credit_old40="old40_blocked")
        if flush_raw and credit_before > 0:
            cov.sample_credit(g["credit"], credit_event="flush_clear")
            if self.pending > 0 or self.waiting:
                pass
        if consume == 0 and r0v == 0 and r0r == 1:
            cov.sample_credit(g["credit"], credit_event="no_consume")
        if not flush_raw and reset == 0:
            if accept > 0 and consume == 0:
                cov.sample_credit(g["credit"], credit_event="inc")
            elif consume == 1 and accept == 0:
                cov.sample_credit(g["credit"], credit_event="dec")
            if consume == 2:
                cov.sample_credit(g["credit"], credit_event="dual_dec")
        if consume > 0:
            cov.sample_credit(
                g["credit"],
                consume_width="dual" if consume == 2 else "single",
            )
        if flush_raw:
            self.credit = 0
        else:
            self.credit = (credit_before + accept - consume) & 0x3F

        # --- RETIRE status/port and per-response samples ------------------
        if r0v and r0r:
            r0_status = "consumed"
        elif r0v:
            r0_status = "wait"
        elif r0r:
            r0_status = "ready_only"
        else:
            r0_status = "invalid"
        r1_status = "valid" if r1v else "invalid"
        port_bin = INACTIVE
        if r0_consume and r1_consume:
            port_bin = "both"
        elif r0_consume:
            port_bin = "r0"
        elif r1_consume:
            port_bin = "r1"
        cov.sample_retire(
            g["retire"],
            r0_handshake=r0_status,
            r1_valid=r1_status,
            retire_port=port_bin,
        )
        a_seen_local = old_a_seen
        last_class_local = old_last_a_class
        for consumed, item in ((r0_consume, r0), (r1_consume, r1)):
            if not consumed:
                continue
            outcome = self._response_outcome(item)
            pbmte = self._response_ranges(item)
            src_bin = last_class_local if a_seen_local else "cache_hit"
            a_seen_local = False
            cov.sample_retire(
                g["retire"],
                retire_source=src_bin,
                retire_fields="fault_fields" if outcome == "fault" else "fields_ok",
                retire_pbmte=pbmte,
            )
            cov.sample_config(g["config"], config_pbmte=pbmte)
            cov.sample_credit(
                g["credit"],
                consume_width="dual" if consume == 2 else "single",
                credit_outcome=outcome,
                credit_source=src_bin,
            )
        if a_fire:
            a_seen_local = True
            last_class_local = a_retire_class
        self.a_seen_since_resp = a_seen_local
        self.last_a_class = last_class_local

        # --- QUEUE --------------------------------------------------------
        if q0_fire or q1_fire:
            qstate = "empty" if pending_before == 0 else "mid"
            op = "enqueue" if pending_before > 0 else INACTIVE
            boundary = "fields_saved" if pending_before > 0 else INACTIVE
            cov.sample_queue(
                g["queue"], state=qstate, op=op, boundary=boundary
            )
            if pending_before > 0:
                self.requeue_enqueues += 1
                if self.requeue_enqueues >= 40 and not self.wrap_sampled:
                    cov.sample_queue(g["queue"], boundary="wrap_39_to_0")
                    self.wrap_sampled = True
            for channel, fired, s2xlate in (
                ("q0", q0_fire, _val(q0, "s2xlate")),
                ("q1", q1_fire, _val(q1, "s2xlate")),
            ):
                if fired and pending_before > 0:
                    cov.sample_config(g["config"], config_s2x_save="saved_source")
                    if s2xlate != 0:
                        cov.sample_config(
                            g["config"], config_s2x_save="saved_s2xlate"
                        )
        if a_fire:
            if pending_before == 1:
                cov.sample_queue(g["queue"], boundary="empty_no_pass")
            elif pending_before >= 2:
                cov.sample_queue(
                    g["queue"],
                    op="dequeue",
                    boundary="fifo_head_match",
                )
                if accept == 0 and consume == 0:
                    cov.sample_queue(
                        g["queue"], boundary="no_credit_recheck"
                    )
        if (q0_fire or q1_fire) and a_fire:
            cov.sample_queue(g["queue"], op="simultaneous")
        if flush_raw and pending_before > 0:
            cov.sample_queue(g["queue"], op="flush")

        # --- READ ---------------------------------------------------------
        if a_fire:
            cov.sample_read(
                g["read"],
                a_align="aligned" if (a_address & 0x3F) == 0 else INACTIVE,
                read_source=a_class,
                read_arb=(
                    "atomic" if False else
                    ("normal_ptw" if a_source == 6 else
                     "stage2_ptw" if a_source == 7 else
                     "last_level" if a_source < 6 else INACTIVE)
                ),
            )
        double_tail = False
        d_source = None
        if d_valid:
            d_source = _val(d, "source")
            d_opcode = _val(d, "opcode")
            d_size = _val(d, "size")
            double = ((d_opcode & 1) == 1) and (d_size >= 6)
            cov.sample_read(
                g["read"], d_beats="double" if double else "single"
            )
            if double:
                state = self.beat_state.get(d_source)
                if state is None:
                    self.beat_state[d_source] = {"first_tick": tick}
                else:
                    double_tail = True
                    gap = "no_gap" if tick - state["first_tick"] == 1 else "gap"
                    self.beat_state.pop(d_source, None)
                    cov.sample_read(
                        g["read"],
                        d_tail_source=self._tail_source_class(d_source),
                        d_tail_gap=gap,
                    )
            else:
                double_tail = True
                cov.sample_read(
                    g["read"],
                    d_tail_source=self._tail_source_class(d_source),
                    d_tail_gap=INACTIVE,
                )
        if a_valid == 0 and self.prev_a_valid == 1 and flush_recent:
            cov.sample_read(g["read"], read_gate="flush_gate")
        elif (
            a_valid == 0
            and self.prev_a_valid == 1
            and (self.prev_wfi_req == 1 or wfi_req == 1)
        ):
            cov.sample_read(g["read"], read_gate="wfi_gate")
        elif a_valid == 1 and not flush_recent and wfi_req == 0 and self.prev_wfi_req == 0:
            cov.sample_read(g["read"], read_gate="open")

        # --- TRACK --------------------------------------------------------
        if a_fire:
            source_was_waiting = a_source in self.waiting
            cov.sample_track(
                g["track"], track_event="set", track_source=a_class
            )
            if not source_was_waiting:
                cov.sample_track(
                    g["track"], track_event="no_unreleased_reuse"
                )
        if a_fire and self.cancelled_tail_seen:
            cov.sample_track(g["track"], cancel_state="late_no_refill")
            cov.sample_flush(g["flush"], flush_drain="late_no_refill")

        # --- FLUSH / CONFIG events ---------------------------------------
        if flush_raw:
            if pending_before > 0:
                cov.sample_flush(g["flush"], flush_clear="queue_clear")
                cov.sample_config(g["config"], flush_effect="clear_queue")
            if credit_before > 0:
                cov.sample_flush(g["flush"], flush_clear="count_clear")
                cov.sample_config(g["config"], flush_effect="clear_count")
            if pending_before > 0 or self.waiting or self.pending_read_seen:
                cov.sample_config(g["config"], flush_effect="gate_a")
                cov.sample_flush(g["flush"], safe_phase="flush_with_request")
            if self.waiting:
                cov.sample_flush(g["flush"], flush_drain="cancel_kept")
                cov.sample_track(g["track"], cancel_state="cancel_until_tail")
            for src in self.waiting:
                self.cancel_pending.add(src)
        if flush_recent and self.prev_a_valid == 1 and a_valid == 0:
            cov.sample_flush(g["flush"], flush_gate="flush_gate_a")
        if (
            not flush_recent
            and wfi_req == 0
            and self.prev_wfi_req == 0
            and a_valid == 1
        ):
            cov.sample_flush(g["flush"], flush_gate="no_flush")
        if d_valid and double_tail and flush_recent:
            cov.sample_flush(g["flush"], flush_drain="tail_accepted")
            cov.sample_flush(g["flush"], safe_phase="flush_on_tail")

        # --- TRACK D tail clear -------------------------------------------
        if d_valid and double_tail and d_source is not None:
            cov.sample_track(
                g["track"],
                track_event="clear",
                track_source=self._source_class(d_source),
            )
            if d_source in self.cancel_pending:
                self.cancelled_tail_seen = True
                self.cancel_pending.discard(d_source)
            self.waiting.discard(d_source)

        # --- WFI ----------------------------------------------------------
        if self.cycles_since_reset >= 2:
            cov.sample_wfi(
                g["wfi"],
                wfi_req="asserted" if wfi_req == 1 else "deasserted",
            )
        if wfi_safe == 1:
            cov.sample_wfi(g["wfi"], wfi_delay="delay2_safe")
        if (
            (self.prev_wfi_req == 1 or wfi_req == 1)
            and self.pending_read_seen
            and a_valid == 0
        ):
            cov.sample_wfi(
                g["wfi"], wfi_delay="delay1_gate_a", wfi_gate="gate_a"
            )
        if (
            wfi_req == 0
            and self.prev_wfi_req == 0
            and a_valid == 1
        ):
            cov.sample_wfi(g["wfi"], wfi_gate="no_gate")
        if (
            d_valid
            and double_tail
            and (wfi_req == 1 or self.prev_wfi_req == 1)
            and wfi_safe == 0
        ):
            cov.sample_wfi(g["wfi"], wfi_last_tail="last_tail_busy")
            self.wfi_tail_busy_pending = True
        if self.wfi_tail_busy_pending and wfi_safe == 1 and wfi_req == 1:
            cov.sample_wfi(g["wfi"], wfi_last_tail="next_edge_safe")
            self.wfi_tail_busy_pending = False
        if self.prev_wfi_req == 1 and wfi_req == 0 and self.prev_wfi_safe == 1:
            self.wfi_deassert_pending = True
        if self.wfi_deassert_pending and wfi_req == 0 and wfi_safe == 0:
            cov.sample_wfi(g["wfi"], wfi_deassert="deassert_two_stage")
            self.wfi_deassert_pending = False

        # --- CONFIG field / flush-source sampling -------------------------
        for name, keys in self.CONFIG_FIELDS.items():
            current = tuple(ctl_now[key] for key in keys)
            previous = tuple(self.prev_ctl[key] for key in keys)
            if current != previous and any(current):
                cov.sample_config(g["config"], config_field=name)
        for key, bin_name in self.FLUSH_SOURCES.items():
            if ctl_now[key] == 1 and self.prev_ctl[key] == 0:
                cov.sample_config(g["config"], flush_source=bin_name)
        self.prev_ctl = ctl_now

        # --- FLUSH safe state samples -------------------------------------
        if self.waiting & self.cancel_pending:
            cov.sample_flush(g["flush"], safe_state="cancelled")
        if self.waiting:
            cov.sample_flush(g["flush"], safe_state="wait_nonempty")
        else:
            cov.sample_flush(g["flush"], safe_state="wait_empty")

        # --- RESET release samples ----------------------------------------
        if self.after_reset and r0v == 0 and r1v == 0:
            cov.sample_reset(g["reset"], reset_release="no_residual_resp")
        if self.after_reset and a_valid == 0:
            cov.sample_reset(g["reset"], reset_release="no_residual_a")
        if self.after_reset and accept > 0:
            cov.sample_reset(g["reset"], reset_release="new_request_ok")
            self.after_reset = False

        # --- Waiting set / pending updates --------------------------------
        if a_fire:
            self.waiting.add(a_source)
        self.pending = max(0, pending_before + accept - consume)
        self.prev_a_valid = a_valid
        self.prev_wfi_req = wfi_req
        self.prev_wfi_safe = wfi_safe
        if a_valid == 1:
            self.pending_read_seen = True


class L2TLBEnv:
    """L2TLB transaction environment owning one Execution, drivers and monitor.

    Public methods drive requests, return D beats, set level controls and read
    immutable per-cycle snapshots. Tests never touch raw pins.
    """

    def __init__(self, dut, ut_check=None, *, coverage_enabled=True):
        self.dut = dut
        self.ut_check = ut_check
        self.coverage_enabled = coverage_enabled
        self.coverage = None
        if coverage_enabled:
            from . import coverage as _coverage_model

            self._coverage_model = _coverage_model
            self.coverage = _coverage_model.instantiate_formal_groups()
            self._coverage_observer = L2TLBCoverageObserver(
                self.coverage, _coverage_model
            )
        else:
            self._coverage_model = None
            self._coverage_observer = None
        self.ports = L2TLBPorts(dut)
        self.clock = dut.clock
        self.cycles = deque(maxlen=8192)
        self._cycle_index = 0
        self._sample = _make_sample_bundles(dut)

        q0_payload = Bundle(
            vpn=dut.io_tlb_0_req_0_bits_vpn,
            s2xlate=dut.io_tlb_0_req_0_bits_s2xlate,
        )
        q1_payload = Bundle(
            vpn=dut.io_tlb_1_req_0_bits_vpn,
            s2xlate=dut.io_tlb_1_req_0_bits_s2xlate,
        )
        self.q0_driver = RequestDriver(
            self.clock,
            dut.io_tlb_0_req_0_valid,
            dut.io_tlb_0_req_0_ready,
            q0_payload,
            name="q0_req",
        )
        self.q1_driver = RequestDriver(
            self.clock,
            dut.io_tlb_1_req_0_valid,
            dut.io_tlb_1_req_0_ready,
            q1_payload,
            name="q1_req",
        )
        d_payload = Bundle(
            opcode=dut.auto_out_d_bits_opcode,
            size=dut.auto_out_d_bits_size,
            source=dut.auto_out_d_bits_source,
            data=dut.auto_out_d_bits_data,
        )
        self.d_driver = DReturnDriver(
            self.clock,
            dut.auto_out_d_valid,
            d_payload,
            name="d_return",
        )
        self.monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=self._capture_cycle,
            capacity=8192,
        )
        self._pre_outputs = None
        self._pre_monitor = SamplingMonitor(
            FallingEdge(self.clock),
            capture=self._capture_pre_outputs,
            delivery="latest",
            capacity=1,
        )
        self.model = L2TLBModel()
        self.scoreboard = L2TLBScoreboard("l2tlb-env")
        self._active_offer = {"q0": None, "q1": None}
        self._manual_offer = {"q0": None, "q1": None}
        self._req_pins = {
            "q0": {
                "valid": dut.io_tlb_0_req_0_valid,
                "vpn": dut.io_tlb_0_req_0_bits_vpn,
                "s2xlate": dut.io_tlb_0_req_0_bits_s2xlate,
            },
            "q1": {
                "valid": dut.io_tlb_1_req_0_valid,
                "vpn": dut.io_tlb_1_req_0_bits_vpn,
                "s2xlate": dut.io_tlb_1_req_0_bits_s2xlate,
            },
        }
        self._read_cursor = 0
        self._response_cursor = {"r0": 0, "r1": 0}
        self._backend = None
        self._exec_cm = None
        self._execution = None

    def _capture_pre_outputs(self, event):
        self._pre_outputs = {
            name: self._sample[name].sample()
            for name in _PRE_OUTPUT_FIELDS
        }

    def _capture_cycle(self, event):
        current = {
            name: self._sample[name].sample()
            for name in _SAMPLE_KEYS
        }
        pre = self._pre_outputs

        def merged(name):
            cur = current[name]
            fields = _PRE_OUTPUT_FIELDS.get(name)
            if pre is None or not fields:
                return cur
            previous = pre[name]
            return {
                key: (previous[key] if key in fields else cur[key])
                for key in _SAMPLE_KEYS[name]
            }

        snapshot = CycleSnapshot(
            tick=self._cycle_index,
            q0=merged("q0"),
            q1=merged("q1"),
            r0=merged("r0"),
            r1=merged("r1"),
            a=merged("a"),
            d=merged("d"),
            wfi=merged("wfi"),
            ctl=merged("ctl"),
            sys=merged("sys"),
        )
        self._cycle_index += 1
        self.cycles.append(snapshot)
        if self.coverage is not None:
            self._sample_coverage(snapshot)
        return snapshot

    def _sample_coverage(self, snapshot):
        if self._coverage_observer is not None:
            self._coverage_observer.observe(snapshot)

    async def start(self):
        if self._execution is not None:
            return self
        self.dut.InitClock("clock")
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._exec_cm = ucagent_execution(
            self._backend,
            drivers=[self.q0_driver, self.q1_driver, self.d_driver],
            monitors=[self.monitor, self._pre_monitor],
        )
        self._execution = await self._exec_cm.__aenter__()
        self._init_level_inputs()
        return self

    async def close(self):
        try:
            if self._exec_cm is not None:
                await self._exec_cm.__aexit__(None, None, None)
        finally:
            self._exec_cm = None
            self._execution = None
            if self._backend is not None:
                self._backend.close()
                self._backend = None

    def _init_level_inputs(self):
        level_pins = {
            "reset": self.dut.reset,
            "auto_out_a_ready": self.dut.auto_out_a_ready,
            "io_tlb_0_resp_ready": self.dut.io_tlb_0_resp_ready,
            "io_wfi_wfiReq": self.dut.io_wfi_wfiReq,
        }
        for port in CTL_IN.values():
            level_pins[port] = getattr(self.dut, port)
        for port in INPUT_CHANNELS["dft"].values():
            level_pins[port] = getattr(self.dut, port)
        for pin in level_pins.values():
            pin.AsImmWrite()
            pin.Set(0)
        for pins in self._req_pins.values():
            for pin in pins.values():
                pin.AsImmWrite()
                pin.Set(0)

    # -- reset and level controls ------------------------------------------

    def set_reset(self, value):
        self.dut.reset.Set(1 if value else 0)

    async def reset(self, *, assert_cycles=2, history_cycles=2):
        """Assert async reset, release it, then provide WFI history clocks."""
        self.set_reset(1)
        await ClockCycles(self.clock, assert_cycles)
        self.set_reset(0)
        await ClockCycles(self.clock, history_cycles)
        self._read_cursor = self._cycle_index
        self._response_cursor = {"r0": self._cycle_index, "r1": self._cycle_index}

    def set_a_ready(self, value):
        self.dut.auto_out_a_ready.Set(1 if value else 0)

    def set_r0_ready(self, value):
        self.dut.io_tlb_0_resp_ready.Set(1 if value else 0)

    def set_wfi_req(self, value):
        self.dut.io_wfi_wfiReq.Set(1 if value else 0)

    def drive_ctl(self, values, *, required=None):
        """Drive named control inputs; unknown or missing required names are rejected."""
        validated = validate_control_fields(values, required=required)
        for field, value in validated.items():
            getattr(self.dut, CTL_IN[field]).Set(value)

    async def write_distribute_csr(self, addr, data):
        """Write one internal CSR (e.g. PMP cfg/addr) through distributeCsr valid."""
        if type(addr) is not int or not 0 <= addr < (1 << 12):
            raise ValueError(f"invalid distributeCsr address: {addr!r}")
        if type(data) is not int or not 0 <= data < (1 << 64):
            raise ValueError(f"invalid distributeCsr data: {data!r}")
        self.drive_ctl(
            {
                "distributeCsr_valid": 1,
                "distributeCsr_addr": addr,
                "distributeCsr_data": data,
            }
        )
        await self.wait_cycles(1)
        self.drive_ctl({"distributeCsr_valid": 0})
        await self.wait_cycles(2)

    async def configure_pmp_allow_all(self):
        """Program PMP entry 0 (TOR, R/W/X) to allow page-table accesses.

        The DUT resets PMP to default-deny for S-mode; the parent system
        configures PMP through distributeCsr before issuing translations.
        Standard RISC-V CSR addresses: pmpaddr0=0x3B0, pmpcfg0=0x3A0.
        """
        await self.write_distribute_csr(0x3B0, (1 << 46) - 1)
        await self.write_distribute_csr(0x3A0, 0x0F)

    async def configure_translation(
        self, *, satp_mode=8, satp_ppn=0x80000, settle_cycles=3
    ):
        """Program a stable Sv39 satp root in the DUT's cacheable DRAM PMA window.

        The reset PMA map marks low addresses as non-cacheable, so a page-table
        walk starting at PPN 0 is rejected as an MMIO access. A legal system
        root table lives in the cacheable region (default PMA entry 30 covers
        [0x8000_0000, 2^43)); root PPN 0x80000 gives root address 0x8000_0000.
        """
        self.drive_ctl({"satp_mode": satp_mode, "satp_ppn": satp_ppn})
        await self.wait_cycles(settle_cycles)

    async def wait_cycles(self, cycles=1):
        return await ClockCycles(self.clock, cycles)

    # -- transactions ------------------------------------------------------

    def offer_request(self, channel, vpn, s2xlate):
        """Submit one Q request; acceptance is resolved separately by wait_accepted."""
        return self.offer_request_manual(channel, vpn, s2xlate)

    def offer_request_fields(self, fields):
        """Submit a request from an exact field mapping (unknown/missing rejected)."""
        channel, vpn, s2xlate = validate_request_fields(fields)
        return self.offer_request(channel, vpn, s2xlate)

    async def _first_snapshot(self, predicate, since_tick):
        for _ in range(32):
            for snapshot in self.cycles:
                if snapshot.tick >= since_tick and predicate(snapshot):
                    return snapshot
            await asyncio.sleep(0)
        return None

    async def wait_accepted(self, offer, *, timeout_cycles=DEFAULT_TIMEOUT_CYCLES):
        """Wait until the offer is accepted (valid && ready on a rising edge)."""
        if not isinstance(offer, RequestOffer):
            raise TypeError(f"offer must be a RequestOffer, got {type(offer).__name__}")
        if offer.handle is None:
            return await self.wait_accepted_manual(
                offer, timeout_cycles=timeout_cycles
            )
        if offer.accepted:
            return offer.record()
        if self._active_offer.get(offer.channel) is not offer:
            raise RuntimeError(f"{offer.channel} offer is not active")
        if timeout_cycles is not None and (
            type(timeout_cycles) is not int or timeout_cycles < 1
        ):
            raise ValueError(f"invalid timeout_cycles: {timeout_cycles!r}")

        async def _await_handle():
            return await offer.handle

        accept_task = asyncio.ensure_future(_await_handle())
        try:
            if timeout_cycles is None:
                await accept_task
            else:
                clock_task = asyncio.ensure_future(self.wait_cycles(timeout_cycles))
                done, pending = await asyncio.wait(
                    {accept_task, clock_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if accept_task not in done:
                    cancel = getattr(offer.handle, "cancel", None)
                    if callable(cancel):
                        cancel()
                    accept_task.cancel()
                    await asyncio.gather(accept_task, return_exceptions=True)
                    self._active_offer[offer.channel] = None
                    raise TimeoutError(
                        f"{offer.channel} request not accepted within {timeout_cycles} cycles"
                    )
                for task in pending:
                    task.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)
        except BaseException:
            if self._active_offer.get(offer.channel) is offer and not offer.accepted:
                self._active_offer[offer.channel] = None
            raise

        def accepted_edge(snapshot):
            item = snapshot.q0 if offer.channel == "q0" else snapshot.q1
            return item["valid"].as_int() == 1 and item["ready"].as_int() == 1

        snapshot = await self._first_snapshot(accepted_edge, offer.issued_tick)
        if snapshot is None:
            self._active_offer[offer.channel] = None
            raise RuntimeError(
                f"{offer.channel} driver accepted but no sampled valid/ready edge was found"
            )
        offer.accepted = True
        offer.accept_tick = snapshot.tick
        self._active_offer[offer.channel] = None
        return offer.record()

    async def request(
        self,
        channel,
        vpn,
        s2xlate,
        *,
        timeout_cycles=DEFAULT_TIMEOUT_CYCLES,
    ):
        """Issue one Q request and wait until it is actually accepted."""
        offer = self.offer_request(channel, vpn, s2xlate)
        return await self.wait_accepted(offer, timeout_cycles=timeout_cycles)

    async def request_fields(self, fields, *, timeout_cycles=DEFAULT_TIMEOUT_CYCLES):
        """Issue a request from an exact field mapping and wait for acceptance."""
        offer = self.offer_request_fields(fields)
        return await self.wait_accepted(offer, timeout_cycles=timeout_cycles)

    # -- snapshot-confirmed request handshake ------------------------------

    def offer_request_manual(self, channel, vpn, s2xlate):
        """Hold valid/payload on the pins until a sampled edge confirms acceptance."""
        channel, vpn, s2xlate = validate_request_values(channel, vpn, s2xlate)
        if self._manual_offer[channel] is not None:
            raise RuntimeError(f"{channel} already has an active manual request")
        pins = self._req_pins[channel]
        pins["vpn"].Set(vpn)
        pins["s2xlate"].Set(s2xlate)
        pins["valid"].Set(1)
        offer = RequestOffer(
            channel=channel,
            vpn=vpn,
            s2xlate=s2xlate,
            handle=None,
            issued_tick=self._cycle_index,
        )
        self._manual_offer[channel] = offer
        return offer

    def cancel_manual_offer(self, offer):
        """Drop a manual offer after protocol state was reset (cleanup only)."""
        if not isinstance(offer, RequestOffer):
            raise TypeError(f"offer must be a RequestOffer, got {type(offer).__name__}")
        if self._manual_offer.get(offer.channel) is offer:
            self._req_pins[offer.channel]["valid"].Set(0)
            self._manual_offer[offer.channel] = None
            return True
        return False

    async def wait_accepted_manual(self, offer, *, timeout_cycles=DEFAULT_TIMEOUT_CYCLES):
        if offer.accepted:
            return offer.record()
        if self._manual_offer.get(offer.channel) is not offer:
            raise RuntimeError(f"{offer.channel} manual offer is not active")
        channel = offer.channel
        pins = self._req_pins[channel]
        since = offer.issued_tick

        def handshake(snapshot):
            item = snapshot.q0 if channel == "q0" else snapshot.q1
            return (
                item["valid"].as_int() == 1 and item["ready"].as_int() == 1
            )

        for _ in range(timeout_cycles):
            for _ in range(8):
                for snapshot in self.cycles:
                    if snapshot.tick >= since and handshake(snapshot):
                        pins["valid"].Set(0)
                        offer.accepted = True
                        offer.accept_tick = snapshot.tick
                        self._manual_offer[channel] = None
                        return offer.record()
                await asyncio.sleep(0)
            await self.wait_cycles(1)
        pins["valid"].Set(0)
        self._manual_offer[channel] = None
        raise TimeoutError(
            f"{channel} manual request not accepted within {timeout_cycles} cycles"
        )

    async def request_manual(
        self, channel, vpn, s2xlate, *, timeout_cycles=DEFAULT_TIMEOUT_CYCLES
    ):
        offer = self.offer_request_manual(channel, vpn, s2xlate)
        return await self.wait_accepted_manual(offer, timeout_cycles=timeout_cycles)

    async def request_many(self, items, *, timeout_cycles=DEFAULT_TIMEOUT_CYCLES):
        """Send requests concurrently; items are (channel, vpn, s2xlate)."""
        return await asyncio.gather(
            *(
                self.request(channel, vpn, s2xlate, timeout_cycles=timeout_cycles)
                for channel, vpn, s2xlate in items
            )
        )

    async def send_d(self, *, opcode, size, source, data):
        """Send one D response beat; caller controls beat sequence and gaps."""
        beat = validate_d_fields(
            {"opcode": opcode, "size": size, "source": source, "data": data}
        )
        return await self.d_driver.send(beat)

    async def send_d_fields(self, fields):
        """Send one D response beat from an exact field mapping."""
        beat = validate_d_fields(fields)
        return await self.d_driver.send(beat)

    async def send_d_beats(self, beats, *, gap_cycles=0):
        """Drive ordered D beats with explicit inter-beat gap (0 = consecutive)."""
        validated = [validate_d_fields(beat) for beat in beats]
        return await self.d_driver.drive_beats(validated, gap_cycles=gap_cycles)

    # -- observation and comparison ---------------------------------------

    async def next_cycle(self):
        """Consume the next immutable rising-edge snapshot from the monitor."""
        transfer = await self.monitor.recv()
        return transfer.value

    def last_cycle(self):
        if not self.cycles:
            raise RuntimeError("no cycle has been observed yet")
        return self.cycles[-1]

    def check(self, cell_id, *, expected, actual):
        """Compare expected/actual via the framework ut_check fixture."""
        if self.ut_check is None:
            self.scoreboard.check(expected=expected, actual=actual)
            return
        self.ut_check(cell_id, expected=expected, actual=actual)

    def check_response(self, cell_id, expected, actual, *, require_all=False):
        """Compare independent expected fields and spec widths with a ResponseRecord."""
        if not isinstance(actual, ResponseRecord):
            raise TypeError(f"actual must be a ResponseRecord, got {type(actual).__name__}")
        normalized = validate_expected_response(expected, require_all=require_all)
        fields = [field for field in RESPONSE_FIELDS if field in normalized]
        expected_vector = tuple(
            (field, normalized[field], SPEC_RESPONSE_WIDTHS[field]) for field in fields
        )
        actual_vector = tuple(
            (field, actual.values[field], actual.widths[field]) for field in fields
        )
        self.check(cell_id, expected=expected_vector, actual=actual_vector)

    async def receive_response(self, channel, *, timeout_cycles=DEFAULT_TIMEOUT_CYCLES):
        """Return the first consumed r0/r1 response with its sampled widths."""
        if channel not in ("r0", "r1"):
            raise ValueError(f"invalid response channel: {channel!r}")
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError(f"invalid timeout_cycles: {timeout_cycles!r}")

        def consumed(snapshot):
            item = snapshot.r0 if channel == "r0" else snapshot.r1
            if item["valid"].as_int() != 1:
                return False
            if channel == "r0":
                return item["ready"].as_int() == 1
            return True

        since = self._response_cursor[channel]
        waited = 0
        while True:
            for snapshot in self.cycles:
                if snapshot.tick < since:
                    continue
                if consumed(snapshot):
                    record = self._response_record(channel, snapshot)
                    self._response_cursor[channel] = snapshot.tick + 1
                    return record
            if waited >= timeout_cycles:
                raise TimeoutError(
                    f"no {channel} response consumed within {timeout_cycles} cycles "
                    f"since tick {since}"
                )
            await self.wait_cycles(1)
            waited += 1

    def _response_record(self, channel, snapshot):
        item = snapshot.r0 if channel == "r0" else snapshot.r1
        values = {}
        widths = {}
        for field in RESPONSE_FIELDS:
            word = item[field]
            width = getattr(word, "width", None)
            if width is None:
                raise RuntimeError(f"sampled {channel}.{field} exposes no width")
            try:
                value = word.as_int()
            except Exception as exc:
                raise ValueError(
                    f"sampled {channel}.{field} is not numeric: {exc}"
                ) from exc
            values[field] = value
            widths[field] = int(width)
        return ResponseRecord(
            channel=channel,
            tick=snapshot.tick,
            values=values,
            widths=widths,
        )

    async def receive_read_request(self, *, timeout_cycles=DEFAULT_TIMEOUT_CYCLES):
        """Return the first A handshake (valid && ready) on a rising edge."""
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError(f"invalid timeout_cycles: {timeout_cycles!r}")
        since = self._read_cursor
        waited = 0
        while True:
            for snapshot in self.cycles:
                if snapshot.tick < since:
                    continue
                if (
                    snapshot.a["valid"].as_int() == 1
                    and snapshot.a["ready"].as_int() == 1
                ):
                    source_word = snapshot.a["source"]
                    address_word = snapshot.a["address"]
                    source_width = getattr(source_word, "width", None)
                    address_width = getattr(address_word, "width", None)
                    if source_width is None or address_width is None:
                        raise RuntimeError("sampled A read exposes no width")
                    record = ReadRecord(
                        tick=snapshot.tick,
                        source=source_word.as_int(),
                        address=address_word.as_int(),
                        widths={
                            "source": int(source_width),
                            "address": int(address_width),
                        },
                    )
                    self._read_cursor = snapshot.tick + 1
                    return record
            if waited >= timeout_cycles:
                raise TimeoutError(
                    f"no A read handshake within {timeout_cycles} cycles since tick {since}"
                )
            await self.wait_cycles(1)
            waited += 1

    def _replay_model(self):
        model = L2TLBModel()
        violations = []
        for snapshot in self.cycles:
            violations.extend(model.observe(snapshot))
        return model, violations

    def observe_model(self, snapshot=None):
        """Run the independent model on one snapshot or replay all buffered snapshots."""
        if snapshot is not None:
            return self.model.observe(snapshot)
        _, violations = self._replay_model()
        return violations

    def end_check(self):
        """Replay all cycles independently and require no open obligations."""
        model, violations = self._replay_model()
        self.scoreboard.check_no_violations(violations)
        self.scoreboard.check(
            expected=(0, False),
            actual=(model.pending_accepts, any(model.waiting.values())),
        )

    async def finish(self, *, observe_cycles=0):
        """Observe optional settle cycles, then verify obligations are settled."""
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError(f"invalid observe_cycles: {observe_cycles!r}")
        if observe_cycles:
            await self.wait_cycles(observe_cycles)
        self.end_check()


__all__ = [
    "L2TLBPorts",
    "L2TLBEnv",
    "L2TLBModel",
    "L2TLBScoreboard",
    "L2TLBChecker",
    "CycleSnapshot",
    "Violation",
    "RequestDriver",
    "DReturnDriver",
    "RequestRecord",
    "RequestOffer",
    "ResponseRecord",
    "ReadRecord",
    "SPEC_RESPONSE_WIDTHS",
    "RESPONSE_FIELDS",
    "CONTROL_WIDTHS",
    "validate_request_values",
    "validate_request_fields",
    "validate_d_fields",
    "validate_control_fields",
    "validate_expected_response",
    "make_expected_response",
    "evaluate_response",
    "INPUT_CHANNELS",
    "OUTPUT_CHANNELS",
]


class L2TLBChecker:
    """Collect independent-model violations and route matrix comparisons."""

    def __init__(self, model=None, scoreboard=None, ut_check=None):
        self.model = model if model is not None else L2TLBModel()
        self.scoreboard = (
            scoreboard if scoreboard is not None else L2TLBScoreboard("l2tlb-checker")
        )
        self.ut_check = ut_check
        self.violations = []

    def observe(self, snapshot):
        items = self.model.observe(snapshot)
        self.violations.extend(items)
        return items

    def check_clean(self):
        self.scoreboard.check_no_violations(self.violations)

    def check_complete(self):
        """Require no outstanding accepted requests and no waiting read sources."""
        self.scoreboard.check(
            expected=(0, False),
            actual=(self.model.pending_accepts, any(self.model.waiting.values())),
        )

    def check_matrix(self, cell_id, *, expected, actual):
        if self.ut_check is None:
            self.scoreboard.check(expected=expected, actual=actual)
            return
        self.ut_check(cell_id, expected=expected, actual=actual)
