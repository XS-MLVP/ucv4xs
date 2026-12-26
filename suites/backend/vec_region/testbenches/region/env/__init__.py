"""VecRegionModule Toffee environment: explicit port bindings and transaction API.

The bindings below map logical transaction fields to the real flattened ports of
the generated VecRegionModule.  Bundle.bind() validates that every referenced
port exists and is accessible with the required direction/ownership.
"""

from __future__ import annotations

from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from toffee import (
    Bundle,
    ClockCycles,
    Execution,
    RisingEdge,
    SamplingMonitor,
    XCommClockBackend,
)

from suites.backend.vec_region.testbenches.region.checker import (
    idle_signals,
    rob_events,
    summarize_window,
    vpwb_events,
    vstd_events,
)


DISPATCH_FIELDS = (
    "valid", "bits_fuType", "bits_opcode", "bits_vm", "bits_src12Rev",
    "bits_vtype_illegal", "bits_vtype_vma", "bits_vtype_vta",
    "bits_vtype_vsew", "bits_vtype_vlmul", "bits_oldVType_illegal",
    "bits_oldVType_vma", "bits_oldVType_vta", "bits_oldVType_vsew",
    "bits_oldVType_vlmul", "bits_srcType_0", "bits_srcType_1",
    "bits_srcType_2", "bits_v0Ren", "bits_vlRen", "bits_uopIdx",
    "bits_lastUop", "bits_gpWen", "bits_fpWen", "bits_vpWen",
    "bits_v0Wen", "bits_vlWen", "bits_selImm", "bits_imm", "bits_frm",
    "bits_fflagsWen", "bits_vxsatWen", "bits_flushPipe", "bits_latency",
    "bits_robIdx_flag", "bits_robIdx_value", "bits_robIdx_isFormer",
    "bits_chanelIdx", "bits_psrc_0", "bits_psrc_1", "bits_psrc_2",
    "bits_psrcV0", "bits_psrcVl", "bits_pdest", "bits_pdestV0",
    "bits_pdestVl", "bits_srcState_0", "bits_srcState_1",
    "bits_srcState_2", "bits_srcStateV0", "bits_srcStateVl",
    "bits_sqIdx_first_flag", "bits_sqIdx_second_flag", "bits_sqIdx_value",
)

VSTD_FIELDS = (
    "valid", "bits_fuType", "bits_opcode", "bits_vm", "bits_src12Rev",
    "bits_vtype_illegal", "bits_vtype_vma", "bits_vtype_vta",
    "bits_vtype_vsew", "bits_vtype_vlmul", "bits_oldVType_illegal",
    "bits_oldVType_vma", "bits_oldVType_vta", "bits_oldVType_vsew",
    "bits_oldVType_vlmul", "bits_srcType_0", "bits_v0Ren", "bits_vlRen",
    "bits_uopIdx", "bits_lastUop", "bits_gpWen", "bits_fpWen",
    "bits_vpWen", "bits_v0Wen", "bits_vlWen", "bits_selImm", "bits_imm",
    "bits_fflagsWen", "bits_vxsatWen", "bits_flushPipe", "bits_latency",
    "bits_robIdx_flag", "bits_robIdx_value", "bits_robIdx_isFormer",
    "bits_chanelIdx", "bits_psrc_0", "bits_psrcV0", "bits_psrcVl",
    "bits_pdest", "bits_pdestV0", "bits_pdestVl", "bits_srcState_0",
    "bits_srcStateV0", "bits_srcStateVl", "bits_sqIdx_first_flag",
    "bits_sqIdx_second_flag", "bits_sqIdx_value",
)

FLUSH_FIELDS = (
    "in_flush_valid", "in_flush_bits_ftqIdx_flag",
    "in_flush_bits_ftqIdx_value", "in_flush_bits_canTrain",
    "in_flush_bits_pc", "in_flush_bits_taken", "in_flush_bits_isMisPred",
    "in_flush_bits_ftqOffset", "in_flush_bits_isRVC",
    "in_flush_bits_attribute_branchType",
    "in_flush_bits_attribute_rasAction", "in_flush_bits_target",
    "in_flush_bits_level", "in_flush_bits_backendIGPF",
    "in_flush_bits_backendIPF", "in_flush_bits_backendIAF",
    "in_flush_bits_robIdx_flag", "in_flush_bits_robIdx_value",
    "in_flush_bits_robIdx_isFormer", "in_flush_bits_interrupt",
    "in_flush_bits_isFromLoad", "in_flush_bits_fullTarget",
    "in_flush_bits_satpFlush", "in_flush_bits_stFtqIdx_flag",
    "in_flush_bits_stFtqIdx_value", "in_flush_bits_stFtqOffset",
    "in_flush_bits_stIsRVC", "in_flush_bits_debugIsCtrl",
    "in_flush_bits_debugIsMemVio",
)


def _dispatch_schema():
    schema = {}
    for ch in range(4):
        for slot in range(2):
            prefix = f"in_fromDispatch_uops_{ch}_{slot}"
            for field in DISPATCH_FIELDS:
                if field == "bits_frm" and ch >= 2:
                    continue
                schema[f"uop_{ch}_{slot}_{field}"] = f"{prefix}_{field}"
    return schema


def _vstd_schema():
    schema = {}
    for q in range(2):
        for slot in range(2):
            prefix = f"in_fromIntRegion_vstdUops_{q}_{slot}"
            for field in VSTD_FIELDS:
                schema[f"vstd_{q}_{slot}_{field}"] = f"{prefix}_{field}"
    return schema


def _wakeup_schema():
    schema = {}
    for i in range(9):
        for suffix in ("wen", "pdest", "delay"):
            schema[f"gp_wakeup_{i}_{suffix}"] = f"in_fromIntRegion_gpWbWakeUp_{i}_{suffix}"
    for i in range(7):
        for suffix in ("wen", "pdest", "delay"):
            schema[f"fp_wakeup_{i}_{suffix}"] = f"in_fromFltRegion_wbWakeUp_{i}_{suffix}"
    for i in range(3):
        for suffix in ("wen", "pdest", "delay"):
            schema[f"mem_wakeup_{i}_{suffix}"] = f"in_fromMem_vldS3WakeUp_{i}_{suffix}"
    for suffix in ("wen", "pdest", "delay"):
        schema[f"vl_wakeup_{suffix}"] = f"in_vlWb0WakeUp_0_{suffix}"
    return schema


def _mem_wb_schema():
    schema = {}
    for i in (6, 7, 8):
        for suffix in ("wen", "pdest", "data"):
            schema[f"vld_vpwb_{i}_{suffix}"] = f"in_fromMem_vldS3VpWbNext_{i}_0_{suffix}"
            schema[f"vld_v0wb_{i}_{suffix}"] = f"in_fromMem_v0Wb_{i}_0_{suffix}"
    for suffix in ("wen", "pdest", "data"):
        schema[f"int_vlwb_{suffix}"] = f"in_fromIntRegion_vlWb0Next_0_{suffix}"
    for i in range(7):
        schema[f"fp_wb_{i}"] = f"in_fromFltRegion_wb0_{i}"
    schema["fp_is2rd_data_0"] = "in_fromFltRegion_is2RdDataNext_0_0_0_data"
    schema["fp_is2rd_data_1"] = "in_fromFltRegion_is2RdDataNext_1_0_0_data"
    schema["fp_is1rd_fail_0"] = "in_fromFltRegion_is1RdDataFailNext_0_0_0"
    schema["fp_is1rd_fail_1"] = "in_fromFltRegion_is1RdDataFailNext_1_0_0"
    robwb_fields = (
        "valid", "bits_robIdx_flag", "bits_robIdx_value", "bits_robIdx_isFormer",
        "bits_exceptionVec_23", "bits_exceptionVec_21", "bits_exceptionVec_19",
        "bits_exceptionVec_15", "bits_exceptionVec_13", "bits_exceptionVec_7",
        "bits_exceptionVec_6", "bits_exceptionVec_5", "bits_exceptionVec_4",
        "bits_exceptionVec_3", "bits_trigger",
    )
    for i in (6, 7, 8):
        for suffix in robwb_fields:
            schema[f"vld_robwb_{i}_{suffix}"] = f"in_fromMem_vldS3RobWb_{i}_0_{suffix}"
    return schema


def _input_schema():
    schema = {
        "reset": "reset",
        "hart_id": "in_fromTop_hartId",
        "csr_vxrm": "in_fromCSR_vxrm",
        "csr_frm": "in_fromCSR_frm",
        "diff_vl_rat": "in_diff_diffVlRat_0",
    }
    for name in FLUSH_FIELDS:
        schema[name.replace("in_flush_", "flush_")] = name
    schema.update(_dispatch_schema())
    schema.update(_vstd_schema())
    schema.update(_wakeup_schema())
    schema.update(_mem_wb_schema())
    return schema


def _output_schema():
    schema = {}
    for ch in range(4):
        schema[f"iq_valid_num_{ch}"] = f"out_toDispatch_IQValidNumVec_{ch}"
        for slot in range(2):
            schema[f"can_accept_{ch}_{slot}"] = f"out_toDispatch_canAccept_{ch}_{slot}"
    for ch in range(2):
        for slot in range(2):
            schema[f"vstd_can_accept_{ch}_{slot}"] = f"out_toIntRegion_vstdCanAccept_{ch}_{slot}"
    for i in range(7):
        for suffix in ("wen", "pdest", "delay"):
            schema[f"wakeup_{i}_{suffix}"] = f"out_toDispatch_wakeUpVec_{i}_{suffix}"
    for q in (4, 5):
        prefix = f"out_toMem_vstd_{q}_0"
        schema[f"vstd_out_{q}_valid"] = f"{prefix}_valid"
        schema[f"vstd_out_{q}_fuType"] = f"{prefix}_bits_fuType"
        schema[f"vstd_out_{q}_fuOpType"] = f"{prefix}_bits_fuOpType"
        schema[f"vstd_out_{q}_data"] = f"{prefix}_bits_data"
        schema[f"vstd_out_{q}_sq_first"] = f"{prefix}_bits_sqIdx_first_flag"
        schema[f"vstd_out_{q}_sq_second"] = f"{prefix}_bits_sqIdx_second_flag"
        schema[f"vstd_out_{q}_sq_value"] = f"{prefix}_bits_sqIdx_value"
    for i in range(6):
        prefix = f"out_toRob_writeback_{i}_0"
        schema[f"rob_wb_{i}_valid"] = f"{prefix}_valid"
        schema[f"rob_wb_{i}_flag"] = f"{prefix}_bits_robIdx_flag"
        schema[f"rob_wb_{i}_value"] = f"{prefix}_bits_robIdx_value"
        schema[f"rob_wb_{i}_isFormer"] = f"{prefix}_bits_robIdx_isFormer"
        if i < 2:
            schema[f"rob_wb_{i}_fflags"] = f"{prefix}_bits_fflags"
        if i < 4:
            schema[f"rob_wb_{i}_vxsat"] = f"{prefix}_bits_vxsat"
            schema[f"rob_wb_{i}_exc2"] = f"{prefix}_bits_exceptionVec_2"
    for i in (6, 7, 8):
        prefix = f"out_toRob_vldWriteback_{i}_0"
        schema[f"rob_vld_{i}_valid"] = f"{prefix}_valid"
        schema[f"rob_vld_{i}_flag"] = f"{prefix}_bits_robIdx_flag"
        schema[f"rob_vld_{i}_value"] = f"{prefix}_bits_robIdx_value"
        schema[f"rob_vld_{i}_isFormer"] = f"{prefix}_bits_robIdx_isFormer"
        schema[f"rob_vld_{i}_trigger"] = f"{prefix}_bits_trigger"
    for i in range(7):
        for suffix in ("wen", "pdest", "data"):
            schema[f"vpwb_{i}_{suffix}"] = f"out_vpWb_{i}_{suffix}"
            schema[f"v0wb_{i}_{suffix}"] = f"out_v0Wb_{i}_{suffix}"
    for suffix in ("wen", "pdest", "data"):
        schema[f"vlwb_{suffix}"] = f"out_vlWb_0_{suffix}"
    for suffix in ("wen", "pdest", "delay"):
        schema[f"vlwakeup_{suffix}"] = f"out_vlWb0WakeUp_0_{suffix}"
    for i in range(4):
        for suffix in ("wen", "pdest", "data"):
            schema[f"vpwb_next_{i}_{suffix}"] = f"out_vpWbNext_{i}_0_{suffix}"
            schema[f"v0wb_next_{i}_{suffix}"] = f"out_v0WbNext_{i}_0_{suffix}"
    for suffix in ("wen", "pdest", "data"):
        schema[f"gpwb_next_{suffix}"] = f"out_gpWbNext_0_0_{suffix}"
        schema[f"fpwb_next_{suffix}"] = f"out_fpWbNext_0_0_{suffix}"
    for i in (0, 1):
        prefix = f"out_toFltRegion_is1RdAddrNext_{i}_0_0"
        schema[f"fp_rd_addr_{i}_ren"] = f"{prefix}_ren"
        schema[f"fp_rd_addr_{i}_addr"] = f"{prefix}_addr"
        schema[f"fp_rd_addr_{i}_rob_flag"] = f"{prefix}_robIdx_flag"
        schema[f"fp_rd_addr_{i}_rob_value"] = f"{prefix}_robIdx_value"
        schema[f"fp_rd_addr_{i}_rob_isFormer"] = f"{prefix}_robIdx_isFormer"
        schema[f"fp_rd_addr_{i}_chanel"] = f"{prefix}_chanelIdx"
    for suffix in ("wen", "pdest", "data"):
        schema[f"flt_wbnext_{suffix}"] = f"out_toFltRegion_wbNext_0_0_{suffix}"
    for suffix in ("wen", "pdest", "loadDependency_0", "loadDependency_1", "loadDependency_2"):
        schema[f"flt_wbm3_{suffix}"] = f"out_toFltRegion_wbM3Wakeup_0_{suffix}"
    for i in range(8):
        schema[f"excp_rdata_{i}_valid"] = f"out_toVecExcpMod_rdata_{i}_valid"
        schema[f"excp_rdata_{i}_bits"] = f"out_toVecExcpMod_rdata_{i}_bits"
    schema["diff_vl"] = "out_diff_diffVl"
    return schema


INPUT_PORTS = _input_schema()
OUTPUT_PORTS = _output_schema()


@dataclass
class AcceptedRequest:
    """A request that has actually been accepted by the DUT on a clock edge."""

    kind: str
    channel: int
    slot: int
    uop: object


@dataclass
class CompletionResult:
    """Observed first completion for one accepted request."""

    snapshots: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    rob_event: dict | None = None
    vpwb_event: dict | None = None
    vstd_event: dict | None = None


class VecRegionEnv:
    """Own the DUT port bundles for one test and expose transaction helpers."""

    def __init__(self, dut, coverage=None, check=None):
        self.dut = dut
        self.coverage = coverage
        self.check = check
        self.inputs = Bundle.bind(dut, INPUT_PORTS)
        self.outputs = Bundle.bind(dut, OUTPUT_PORTS)
        self.clock = dut.clock
        self.reset_pin = dut.reset
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut)
        self._input_values = {name: 0 for name in INPUT_PORTS}
        self._monitor_history = deque(maxlen=512)
        self.monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=self._capture_snapshot,
            delivery="latest",
            capacity=1,
        )
        self.offered = []
        self.accepted = []
        self._completed = []

    def _capture_snapshot(self, event):
        snapshot = self.outputs.sample()
        self._monitor_history.append((event.tick, snapshot))
        return snapshot

    def close(self):
        """Release the clock backend owned by this environment."""
        self.backend.close()

    @asynccontextmanager
    async def execution(self, **kwargs):
        """Run one test inside a single Execution that owns timing progress."""
        async with Execution(self.backend, **kwargs) as execution:
            async with self.monitor.start(execution):
                yield self

    def snapshot(self):
        """Return one immutable snapshot of all bound output ports."""
        return self.outputs.sample()

    def drive(self, values):
        """Update selected input fields and write the complete input bundle."""
        for name, value in values.items():
            if name not in self._input_values:
                raise KeyError(f"unknown input field: {name}")
            self._input_values[name] = value
        self.inputs.drive(self._input_values)

    async def reset_dut(self, cycles=4):
        """Assert reset, clear all other inputs, then release and settle."""
        for name in self._input_values:
            self._input_values[name] = 0
        self.drive({"reset": 1})
        await ClockCycles(self.clock, cycles)
        self.drive({"reset": 0})
        await RisingEdge(self.clock)

    async def step(self, values=None):
        """Drive optional inputs, advance one rising edge, and sample outputs."""
        if values:
            self.drive(values)
        await RisingEdge(self.clock)
        return self.snapshot()

    async def collect(self, cycles):
        """Sample the current cycle, then advance, for a fixed observation window."""
        snapshots = []
        for _ in range(cycles):
            snapshots.append(self.snapshot())
            await RisingEdge(self.clock)
        return snapshots

    async def set_vl(self, value=16, addr=0):
        """Write the vl register used by MergeUnit active-lane masking."""
        self.drive({"int_vlwb_wen": 1, "int_vlwb_pdest": addr, "int_vlwb_data": value})
        await RisingEdge(self.clock)
        self.drive({"int_vlwb_wen": 0})

    async def preload_vreg(self, reg, value, port=6):
        """Write a known 128-bit value into the vector register file via a load writeback."""
        if port not in (6, 7, 8):
            raise ValueError("port must be 6, 7 or 8")
        if not 0 <= value < (1 << 128):
            raise ValueError("value must be a 128-bit unsigned integer")
        self.drive({
            f"vld_vpwb_{port}_wen": 1,
            f"vld_vpwb_{port}_pdest": reg,
            f"vld_vpwb_{port}_data": value,
        })
        await RisingEdge(self.clock)
        self.drive({f"vld_vpwb_{port}_wen": 0})
        snapshots = await self.collect(5)
        observed = [
            (i, s[f"vpwb_{i}_pdest"].as_int(), s[f"vpwb_{i}_data"].as_int())
            for s in snapshots for i in range(7)
            if s[f"vpwb_{i}_wen"].as_int() and s[f"vpwb_{i}_pdest"].as_int() == reg
            and s[f"vpwb_{i}_data"].as_int() == value
        ]
        if not observed:
            raise RuntimeError(f"preload writeback for vreg {reg} was not observed")
        return observed

    async def send_dispatch(self, channel, slot, uop, timeout_cycles=20):
        """Offer one uop on a dispatch channel, waiting for canAccept first."""
        for _ in range(timeout_cycles + 1):
            snap = self.snapshot()
            if snap[f"can_accept_{channel}_{slot}"].as_int():
                break
            await RisingEdge(self.clock)
        else:
            raise TimeoutError(
                f"canAccept did not rise for dispatch channel {channel} slot {slot} "
                f"within {timeout_cycles} cycles"
            )
        self.offered.append(AcceptedRequest("dispatch", channel, slot, uop))
        self.drive(uop.to_bundle(channel, slot))
        await RisingEdge(self.clock)
        accepted = AcceptedRequest("dispatch", channel, slot, uop)
        self.accepted.append(accepted)
        self.drive({f"uop_{channel}_{slot}_valid": 0})
        return accepted

    async def send_vstd(self, queue, slot, uop, timeout_cycles=20):
        """Offer one vstd uop on a vstd queue, waiting for canAccept first."""
        for _ in range(timeout_cycles + 1):
            snap = self.snapshot()
            if snap[f"vstd_can_accept_{queue}_{slot}"].as_int():
                break
            await RisingEdge(self.clock)
        else:
            raise TimeoutError(
                f"vstdCanAccept did not rise for vstd queue {queue} slot {slot} "
                f"within {timeout_cycles} cycles"
            )
        self.offered.append(AcceptedRequest("vstd", queue, slot, uop))
        self.drive(uop.to_bundle(queue, slot))
        await RisingEdge(self.clock)
        accepted = AcceptedRequest("vstd", queue, slot, uop)
        self.accepted.append(accepted)
        self.drive({f"vstd_{queue}_{slot}_valid": 0})
        return accepted

    async def wait_completion(self, accepted, timeout_cycles=40):
        """Wait for the first matching completion of one accepted request.

        Matching uses only transaction identity (robIdx, destination/sqIdx), not
        the expected data value, so the first response is sampled as-is.
        """
        if not isinstance(accepted, AcceptedRequest):
            raise TypeError("accepted must be returned by send_dispatch/send_vstd")
        uop = accepted.uop
        expected_rob_channel = accepted.channel if accepted.kind == "dispatch" else accepted.channel + 4
        snapshots = []
        rob_match = None
        vpwb_match = None
        vstd_match = None
        for _ in range(timeout_cycles):
            snap = self.snapshot()
            snapshots.append(snap)
            for event in rob_events(snap):
                if event["channel"] == expected_rob_channel and event["robIdx"] == uop.robIdx_value:
                    rob_match = event
            if accepted.kind == "dispatch" and uop.vpWen:
                for event in vpwb_events(snap):
                    if event["channel"] == accepted.channel and event["pdest"] == uop.pdest:
                        vpwb_match = event
            if accepted.kind == "vstd":
                for event in vstd_events(snap):
                    if event["queue"] == accepted.channel + 4 and event["sq_value"] == uop.sqIdx_value:
                        vstd_match = event
            data_done = True
            if accepted.kind == "dispatch" and uop.vpWen:
                data_done = vpwb_match is not None
            elif accepted.kind == "vstd":
                data_done = vstd_match is not None
            if rob_match is not None and data_done:
                await RisingEdge(self.clock)
                self._completed.append(accepted)
                return CompletionResult(
                    snapshots=snapshots,
                    summary=summarize_window(snapshots),
                    rob_event=rob_match,
                    vpwb_event=vpwb_match,
                    vstd_event=vstd_match,
                )
            await RisingEdge(self.clock)
        raise TimeoutError(
            f"no completion for {accepted.kind} channel/queue {accepted.channel} "
            f"robIdx {uop.robIdx_value} within {timeout_cycles} cycles"
        )

    async def finish(self, observe_cycles=4):
        """Verify all accepted requests completed and outputs remain quiet."""
        completed_keys = {
            (item.kind, item.channel, item.slot, item.uop.robIdx_value)
            for item in self._completed
        }
        outstanding = [
            (item.kind, item.channel, item.slot, item.uop.robIdx_value)
            for item in self.accepted
            if (item.kind, item.channel, item.slot, item.uop.robIdx_value) not in completed_keys
        ]
        if outstanding:
            raise AssertionError(f"outstanding accepted requests were not completed: {outstanding}")
        snapshots = await self.collect(observe_cycles)
        active = [cycle for cycle, snap in enumerate(snapshots, start=1) if any(idle_signals(snap))]
        if active:
            raise AssertionError(f"unexpected output activity in idle finish window: cycles {active}")
        return {
            "accepted": len(self.accepted),
            "completed": len(self._completed),
            "idle_cycles": observe_cycles,
        }
