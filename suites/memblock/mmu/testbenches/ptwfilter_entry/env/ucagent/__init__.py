"""PTWFilterEntry_1 test environment: port bundles, driver, monitor and fixture API.

Specification widths and directions are taken from the confirmed
PTWFilterEntry_1/component_spec.md (appendix A) and the design spec.
"""

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import (
    Bundle,
    DriveStable,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    SyncDriver,
    XCommClockBackend,
)
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_execution


SPEC_INPUT_WIDTHS = {
    "clock": 1,
    "reset": 1,
    "io_csr_satp_asid": 16,
    "io_csr_vsatp_asid": 16,
    "io_csr_hgatp_vmid": 16,
    "io_tlb_req_0_valid": 1,
    "io_tlb_req_0_bits_vpn": 38,
    "io_tlb_req_0_bits_s2xlate": 2,
    "io_tlb_req_0_bits_getGpa": 1,
    "io_tlb_req_0_bits_fromHwPrefetch": 1,
    "io_tlb_req_1_valid": 1,
    "io_tlb_req_1_bits_vpn": 38,
    "io_tlb_req_1_bits_s2xlate": 2,
    "io_tlb_req_1_bits_getGpa": 1,
    "io_tlb_req_1_bits_fromHwPrefetch": 1,
    "io_tlb_req_2_valid": 1,
    "io_tlb_req_2_bits_vpn": 38,
    "io_tlb_req_2_bits_s2xlate": 2,
    "io_tlb_req_2_bits_getGpa": 1,
    "io_tlb_req_2_bits_fromHwPrefetch": 1,
    "io_tlb_req_3_valid": 1,
    "io_tlb_req_3_bits_vpn": 38,
    "io_tlb_req_3_bits_s2xlate": 2,
    "io_tlb_req_3_bits_getGpa": 1,
    "io_tlb_req_3_bits_fromHwPrefetch": 1,
    "io_ptw_req_0_ready": 1,
    "io_ptw_resp_valid": 1,
    "io_ptw_resp_bits_s2xlate": 2,
    "io_ptw_resp_bits_s1_entry_tag": 35,
    "io_ptw_resp_bits_s1_entry_asid": 16,
    "io_ptw_resp_bits_s1_entry_vmid": 14,
    "io_ptw_resp_bits_s1_entry_n": 1,
    "io_ptw_resp_bits_s1_entry_perm_g": 1,
    "io_ptw_resp_bits_s1_entry_level": 2,
    "io_ptw_resp_bits_s1_addr_low": 3,
    "io_ptw_resp_bits_s1_valididx_0": 1,
    "io_ptw_resp_bits_s1_valididx_1": 1,
    "io_ptw_resp_bits_s1_valididx_2": 1,
    "io_ptw_resp_bits_s1_valididx_3": 1,
    "io_ptw_resp_bits_s1_valididx_4": 1,
    "io_ptw_resp_bits_s1_valididx_5": 1,
    "io_ptw_resp_bits_s1_valididx_6": 1,
    "io_ptw_resp_bits_s1_valididx_7": 1,
    "io_ptw_resp_bits_s2_entry_tag": 38,
    "io_ptw_resp_bits_s2_entry_vmid": 14,
    "io_ptw_resp_bits_s2_entry_n": 1,
    "io_ptw_resp_bits_s2_entry_level": 2,
    "io_flush": 1,
    "io_fastResp_valid": 1,
    "io_fastResp_bits_s2xlate": 2,
    "io_fastResp_bits_s1_entry_tag": 35,
    "io_fastResp_bits_s1_addr_low": 3,
    "io_fastResp_bits_s2_entry_tag": 38,
}

SPEC_OUTPUT_WIDTHS = {
    "io_ptw_req_0_valid": 1,
    "io_ptw_req_0_bits_vpn": 38,
    "io_ptw_req_0_bits_s2xlate": 2,
    "io_hint_req_0_id": 4,
    "io_hint_req_0_full": 1,
    "io_hint_req_1_id": 4,
    "io_hint_req_1_full": 1,
    "io_hint_req_2_id": 4,
    "io_hint_req_2_full": 1,
    "io_hint_resp_valid": 1,
    "io_hint_resp_bits_id": 4,
    "io_hint_resp_bits_replay_all": 1,
    "io_fastHint_valid": 1,
    "io_fastHint_bits_id": 4,
    "io_refill": 1,
    "io_getGpa": 1,
    "io_fromHwPrefetch": 1,
}

SPEC_WIDTHS = {**SPEC_INPUT_WIDTHS, **SPEC_OUTPUT_WIDTHS}


class PTWFilterEntryPorts:
    """Bind all real DUT pins once with separate input and output ownership."""

    def __init__(self, dut):
        self.dut = dut
        self.inputs = Bundle.bind(dut, {
            "clock": "clock",
            "reset": "reset",
            "io_csr_satp_asid": "io_csr_satp_asid",
            "io_csr_vsatp_asid": "io_csr_vsatp_asid",
            "io_csr_hgatp_vmid": "io_csr_hgatp_vmid",
            "io_tlb_req_0_valid": "io_tlb_req_0_valid",
            "io_tlb_req_0_bits_vpn": "io_tlb_req_0_bits_vpn",
            "io_tlb_req_0_bits_s2xlate": "io_tlb_req_0_bits_s2xlate",
            "io_tlb_req_0_bits_getGpa": "io_tlb_req_0_bits_getGpa",
            "io_tlb_req_0_bits_fromHwPrefetch": "io_tlb_req_0_bits_fromHwPrefetch",
            "io_tlb_req_1_valid": "io_tlb_req_1_valid",
            "io_tlb_req_1_bits_vpn": "io_tlb_req_1_bits_vpn",
            "io_tlb_req_1_bits_s2xlate": "io_tlb_req_1_bits_s2xlate",
            "io_tlb_req_1_bits_getGpa": "io_tlb_req_1_bits_getGpa",
            "io_tlb_req_1_bits_fromHwPrefetch": "io_tlb_req_1_bits_fromHwPrefetch",
            "io_tlb_req_2_valid": "io_tlb_req_2_valid",
            "io_tlb_req_2_bits_vpn": "io_tlb_req_2_bits_vpn",
            "io_tlb_req_2_bits_s2xlate": "io_tlb_req_2_bits_s2xlate",
            "io_tlb_req_2_bits_getGpa": "io_tlb_req_2_bits_getGpa",
            "io_tlb_req_2_bits_fromHwPrefetch": "io_tlb_req_2_bits_fromHwPrefetch",
            "io_tlb_req_3_valid": "io_tlb_req_3_valid",
            "io_tlb_req_3_bits_vpn": "io_tlb_req_3_bits_vpn",
            "io_tlb_req_3_bits_s2xlate": "io_tlb_req_3_bits_s2xlate",
            "io_tlb_req_3_bits_getGpa": "io_tlb_req_3_bits_getGpa",
            "io_tlb_req_3_bits_fromHwPrefetch": "io_tlb_req_3_bits_fromHwPrefetch",
            "io_ptw_req_0_ready": "io_ptw_req_0_ready",
            "io_ptw_resp_valid": "io_ptw_resp_valid",
            "io_ptw_resp_bits_s2xlate": "io_ptw_resp_bits_s2xlate",
            "io_ptw_resp_bits_s1_entry_tag": "io_ptw_resp_bits_s1_entry_tag",
            "io_ptw_resp_bits_s1_entry_asid": "io_ptw_resp_bits_s1_entry_asid",
            "io_ptw_resp_bits_s1_entry_vmid": "io_ptw_resp_bits_s1_entry_vmid",
            "io_ptw_resp_bits_s1_entry_n": "io_ptw_resp_bits_s1_entry_n",
            "io_ptw_resp_bits_s1_entry_perm_g": "io_ptw_resp_bits_s1_entry_perm_g",
            "io_ptw_resp_bits_s1_entry_level": "io_ptw_resp_bits_s1_entry_level",
            "io_ptw_resp_bits_s1_addr_low": "io_ptw_resp_bits_s1_addr_low",
            "io_ptw_resp_bits_s1_valididx_0": "io_ptw_resp_bits_s1_valididx_0",
            "io_ptw_resp_bits_s1_valididx_1": "io_ptw_resp_bits_s1_valididx_1",
            "io_ptw_resp_bits_s1_valididx_2": "io_ptw_resp_bits_s1_valididx_2",
            "io_ptw_resp_bits_s1_valididx_3": "io_ptw_resp_bits_s1_valididx_3",
            "io_ptw_resp_bits_s1_valididx_4": "io_ptw_resp_bits_s1_valididx_4",
            "io_ptw_resp_bits_s1_valididx_5": "io_ptw_resp_bits_s1_valididx_5",
            "io_ptw_resp_bits_s1_valididx_6": "io_ptw_resp_bits_s1_valididx_6",
            "io_ptw_resp_bits_s1_valididx_7": "io_ptw_resp_bits_s1_valididx_7",
            "io_ptw_resp_bits_s2_entry_tag": "io_ptw_resp_bits_s2_entry_tag",
            "io_ptw_resp_bits_s2_entry_vmid": "io_ptw_resp_bits_s2_entry_vmid",
            "io_ptw_resp_bits_s2_entry_n": "io_ptw_resp_bits_s2_entry_n",
            "io_ptw_resp_bits_s2_entry_level": "io_ptw_resp_bits_s2_entry_level",
            "io_flush": "io_flush",
            "io_fastResp_valid": "io_fastResp_valid",
            "io_fastResp_bits_s2xlate": "io_fastResp_bits_s2xlate",
            "io_fastResp_bits_s1_entry_tag": "io_fastResp_bits_s1_entry_tag",
            "io_fastResp_bits_s1_addr_low": "io_fastResp_bits_s1_addr_low",
            "io_fastResp_bits_s2_entry_tag": "io_fastResp_bits_s2_entry_tag",
        })
        self.outputs = Bundle({
            "io_ptw_req_0_valid": dut.io_ptw_req_0_valid,
            "io_ptw_req_0_bits_vpn": dut.io_ptw_req_0_bits_vpn,
            "io_ptw_req_0_bits_s2xlate": dut.io_ptw_req_0_bits_s2xlate,
            "io_hint_req_0_id": dut.io_hint_req_0_id,
            "io_hint_req_0_full": dut.io_hint_req_0_full,
            "io_hint_req_1_id": dut.io_hint_req_1_id,
            "io_hint_req_1_full": dut.io_hint_req_1_full,
            "io_hint_req_2_id": dut.io_hint_req_2_id,
            "io_hint_req_2_full": dut.io_hint_req_2_full,
            "io_hint_resp_valid": dut.io_hint_resp_valid,
            "io_hint_resp_bits_id": dut.io_hint_resp_bits_id,
            "io_hint_resp_bits_replay_all": dut.io_hint_resp_bits_replay_all,
            "io_fastHint_valid": dut.io_fastHint_valid,
            "io_fastHint_bits_id": dut.io_fastHint_bits_id,
            "io_refill": dut.io_refill,
            "io_getGpa": dut.io_getGpa,
            "io_fromHwPrefetch": dut.io_fromHwPrefetch,
        })
        self._verify_binding()

    def _verify_binding(self):
        pin_type = type(self.dut.clock)
        seen = {}
        for name in SPEC_INPUT_WIDTHS:
            pin = getattr(self.dut, name)
            if not isinstance(pin, pin_type):
                raise TypeError(f"input port {name} is not an XData pin")
            if pin.mIOType != pin_type.In:
                raise ValueError(f"input port {name} has direction {pin.mIOType}, expected In")
            if getattr(self.inputs, name) is not pin:
                raise ValueError(f"input bundle does not own the live pin {name}")
            if id(pin) in seen:
                raise ValueError(f"port {name} duplicates pin already owned by {seen[id(pin)]}")
            seen[id(pin)] = name
        for name in SPEC_OUTPUT_WIDTHS:
            pin = getattr(self.dut, name)
            if not isinstance(pin, pin_type):
                raise TypeError(f"output port {name} is not an XData pin")
            if pin.mIOType != pin_type.Out:
                raise ValueError(f"output port {name} has direction {pin.mIOType}, expected Out")
            if getattr(self.outputs, name) is not pin:
                raise ValueError(f"output bundle does not own the live pin {name}")
            if id(pin) in seen:
                raise ValueError(f"port {name} duplicates pin already owned by {seen[id(pin)]}")
            seen[id(pin)] = name

    @property
    def input_widths(self):
        snapshot = self.inputs.sample()
        return {name: snapshot[name].width for name in SPEC_INPUT_WIDTHS}

    @property
    def output_widths(self):
        snapshot = self.outputs.sample()
        return {name: snapshot[name].width for name in SPEC_OUTPUT_WIDTHS}

    def width_differences(self):
        actual = {**self.input_widths, **self.output_widths}
        return {
            name: (SPEC_WIDTHS[name], actual[name])
            for name in SPEC_WIDTHS
            if actual[name] != SPEC_WIDTHS[name]
        }


DRIVEN_INPUT_NAMES = tuple(name for name in SPEC_INPUT_WIDTHS if name != "clock")


def cycle_inputs(**overrides):
    values = {name: 0 for name in DRIVEN_INPUT_NAMES}
    for name, value in overrides.items():
        if name not in values:
            raise KeyError(f"unknown cycle input {name!r}")
        if isinstance(value, bool):
            value = int(value)
        width = SPEC_INPUT_WIDTHS[name]
        if type(value) is not int or not 0 <= value < (1 << width):
            raise ValueError(f"{name} must be an unsigned {width}-bit int, got {value!r}")
        values[name] = value
    return values


def ingress_fields(lane, *, vpn, s2xlate=0, get_gpa=0, from_hw_prefetch=0, valid=1):
    if lane not in (0, 1, 2, 3):
        raise ValueError(f"invalid ingress lane {lane!r}")
    return {
        f"io_tlb_req_{lane}_valid": valid,
        f"io_tlb_req_{lane}_bits_vpn": vpn,
        f"io_tlb_req_{lane}_bits_s2xlate": s2xlate,
        f"io_tlb_req_{lane}_bits_getGpa": get_gpa,
        f"io_tlb_req_{lane}_bits_fromHwPrefetch": from_hw_prefetch,
    }


def reply_fields(
    *,
    valid=1,
    s2xlate=0,
    s1_entry_tag=0,
    s1_entry_asid=0,
    s1_entry_vmid=0,
    s1_entry_n=0,
    s1_entry_perm_g=0,
    s1_entry_level=0,
    s1_addr_low=0,
    valididx=0,
    s2_entry_tag=0,
    s2_entry_vmid=0,
    s2_entry_n=0,
    s2_entry_level=0,
):
    fields = {
        "io_ptw_resp_valid": valid,
        "io_ptw_resp_bits_s2xlate": s2xlate,
        "io_ptw_resp_bits_s1_entry_tag": s1_entry_tag,
        "io_ptw_resp_bits_s1_entry_asid": s1_entry_asid,
        "io_ptw_resp_bits_s1_entry_vmid": s1_entry_vmid,
        "io_ptw_resp_bits_s1_entry_n": s1_entry_n,
        "io_ptw_resp_bits_s1_entry_perm_g": s1_entry_perm_g,
        "io_ptw_resp_bits_s1_entry_level": s1_entry_level,
        "io_ptw_resp_bits_s1_addr_low": s1_addr_low,
        "io_ptw_resp_bits_s2_entry_tag": s2_entry_tag,
        "io_ptw_resp_bits_s2_entry_vmid": s2_entry_vmid,
        "io_ptw_resp_bits_s2_entry_n": s2_entry_n,
        "io_ptw_resp_bits_s2_entry_level": s2_entry_level,
    }
    for bit in range(8):
        fields[f"io_ptw_resp_bits_s1_valididx_{bit}"] = (valididx >> bit) & 1
    return fields


def early_fields(*, valid=1, s2xlate=0, s1_entry_tag=0, s1_addr_low=0, s2_entry_tag=0):
    return {
        "io_fastResp_valid": valid,
        "io_fastResp_bits_s2xlate": s2xlate,
        "io_fastResp_bits_s1_entry_tag": s1_entry_tag,
        "io_fastResp_bits_s1_addr_low": s1_addr_low,
        "io_fastResp_bits_s2_entry_tag": s2_entry_tag,
    }


def context_fields(*, satp_asid=0, vsatp_asid=0, hgatp_vmid=0):
    return {
        "io_csr_satp_asid": satp_asid,
        "io_csr_vsatp_asid": vsatp_asid,
        "io_csr_hgatp_vmid": hgatp_vmid,
    }


@dataclass(frozen=True)
class CycleSnapshot:
    inputs: Any
    outputs: Any


@dataclass(frozen=True)
class CycleObservation:
    cycle: int
    request: Mapping[str, int]
    inputs: Any
    outputs: Any

    def input_int(self, name):
        if name not in SPEC_INPUT_WIDTHS:
            raise KeyError(f"unknown input port {name!r}")
        return self.inputs[name].as_int()

    def output_int(self, name):
        if name not in SPEC_OUTPUT_WIDTHS:
            raise KeyError(f"unknown output port {name!r}")
        return self.outputs[name].as_int()

    def output_width(self, name):
        if name not in SPEC_OUTPUT_WIDTHS:
            raise KeyError(f"unknown output port {name!r}")
        return self.outputs[name].width


class PTWFilterEntryInputDriver(SyncDriver[dict]):
    def __init__(self, clock, bits):
        self.clock = clock
        self.bits = bits
        super().__init__(tuple(bits.values()), name="ptwfilter-entry-inputs")

    async def _drive_one(self, request):
        await FallingEdge(self.clock)
        self.bits.drive(request)
        await DriveStable(self.clock)
        return await RisingEdge(self.clock)


class PTWFilterEntryEnv:
    def __init__(self, dut, ut_check, coverage=None):
        self.dut = dut
        self.ut_check = ut_check
        self.coverage = coverage
        self.ports = PTWFilterEntryPorts(dut)
        self.inputs = self.ports.inputs
        self.outputs = self.ports.outputs
        self.drive_inputs = Bundle({
            name: getattr(self.inputs, name) for name in DRIVEN_INPUT_NAMES
        })
        for name in DRIVEN_INPUT_NAMES:
            pin = getattr(self.drive_inputs, name)
            pin.AsImmWrite()
            pin.Set(0)
        self.clock = dut.clock
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.driver = PTWFilterEntryInputDriver(self.clock, self.drive_inputs)
        self.monitor = SamplingMonitor(
            DriveStable(self.clock),
            capture=self._capture,
            delivery="lossless",
            capacity=512,
        )
        self._exec_cm = None
        self._execution = None
        self.cycle_count = 0
        self._transactions = None

    def _capture(self, event):
        return CycleSnapshot(inputs=self.inputs.sample(), outputs=self.outputs.sample())

    async def start(self):
        if self._exec_cm is not None:
            raise RuntimeError("environment already started")
        self._exec_cm = ucagent_execution(
            self.backend, drivers=[self.driver], monitors=[self.monitor]
        )
        self._execution = await self._exec_cm.__aenter__()
        return self

    async def close(self):
        try:
            if self._exec_cm is not None:
                cm = self._exec_cm
                self._exec_cm = None
                self._execution = None
                await cm.__aexit__(None, None, None)
        finally:
            self.backend.close()

    async def step(self, overrides=None, **kwargs):
        values = dict(overrides or {})
        values.update(kwargs)
        request = cycle_inputs(**values)
        await self.driver.send(request)
        transfer = await self.monitor.recv()
        self.cycle_count += 1
        snapshot = transfer.value
        return CycleObservation(
            cycle=self.cycle_count,
            request=request,
            inputs=snapshot.inputs,
            outputs=snapshot.outputs,
        )

    async def reset(self, cycles=1):
        for _ in range(cycles):
            await self.step({"reset": 1})
        return await self.step({})

    def check(self, matrix_id, *, expected, actual):
        return self.ut_check(matrix_id, expected=expected, actual=actual)

    @property
    def transactions(self):
        """Lazily created public transaction API bound to this environment."""
        if self._transactions is None:
            from suites.memblock.mmu.testbenches.ptwfilter_entry.env.ucagent.transactions import PTWFilterEntryTransactions

            self._transactions = PTWFilterEntryTransactions(self)
        return self._transactions

    api = transactions

    def width_differences(self):
        return self.ports.width_differences()
