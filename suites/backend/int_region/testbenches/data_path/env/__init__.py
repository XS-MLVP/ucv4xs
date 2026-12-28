"""Clocked transaction environment for the real DataPath top."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from toffee import Bundle, ClockCycles, Field, Scoreboard


UOP_ISSUED = "io_uopTopDown_uopsIssued"
UOP_ISSUED_CNT = "io_uopTopDown_uopsIssuedCnt"
NO_STORE_ISSUED = "io_uopTopDown_noStoreIssued"
FP_RF_RDATA_13 = "io_fpRfRdataIn_13"
WAKEUP_RC_IDX_0 = "io_toWakeupQueueRCIdx_0"
BYPASS_RC_DATA_0 = "io_toBypassNetworkRCData_0_0_0"
FLUSH_VALID = "io_flush_valid"
FLUSH_LEVEL = "io_flush_bits_level"
FLUSH_ROB_FLAG = "io_flush_bits_robIdx_flag"
FLUSH_ROB_VALUE = "io_flush_bits_robIdx_value"
FLUSH_ROB_FORMER = "io_flush_bits_robIdx_isFormer"
LD_CANCEL_0 = "io_ldCancel_0_ld2Cancel"
PC_DATA_1 = "io_fromPcTargetMem_toDataPathPC_1"
PC_TARGET_0 = "io_fromPcTargetMem_toDataPathTargetPC_0"
PC_REQ_VALID_1 = "io_fromPcTargetMem_fromDataPathValid_1"
PC_REQ_FTQ_1 = "io_fromPcTargetMem_fromDataPathFtqPtr_1_value"
INVALID_FU_TYPE = "io_fromIntIQ_9_0_bits_fuType"


def exu_ready(iq: int) -> str:
    """Return the semantic downstream-ready selector for one integer IQ."""
    return f"io_toIntExu_{iq}_0_ready"

_CHANNEL_RE = re.compile(r"^io_fromIntIQ_(\d+)_(\d+)_valid$")


@dataclass(frozen=True)
class Channel:
    """One integer issue channel (IQ index, issue-unit index)."""

    iq: int
    slot: int

    @property
    def tag(self) -> str:
        return f"{self.iq}_{self.slot}"

    @property
    def in_prefix(self) -> str:
        return f"io_fromIntIQ_{self.iq}_{self.slot}"

    @property
    def exu_prefix(self) -> str:
        return f"io_toIntExu_{self.iq}_{self.slot}"

    @property
    def iq_prefix(self) -> str:
        return f"io_toIntIQ_{self.iq}_{self.slot}"

    @property
    def payload_prefix(self) -> str:
        return f"io_fromIntIQDeqOg1Payload_{self.iq}_{self.slot}"


@dataclass
class Snapshot:
    """Immutable-per-call values captured at one stable point."""

    cycle: int
    values: dict[str, int] = field(default_factory=dict)

    def get(self, name: str, default: int | None = None) -> int | None:
        return self.values.get(name, default)

    def __getitem__(self, name: str) -> int:
        return self.values[name]


@dataclass
class ChannelSample:
    """One channel's observed issue/EXU outputs at a single stable point."""

    tag: str
    valid_offered: bool
    ready: int | None
    og0_failed: int | None
    og1_failed: int | None
    og1_final_success: int | None
    exu_valid: int
    exu: dict[str, int]
    iq: dict[str, int]

    @property
    def accepted(self) -> bool:
        if not self.valid_offered:
            return False
        if self.ready is not None:
            return self.ready == 1
        return self.og0_failed == 0


@dataclass
class CycleSnapshot:
    """All observations captured together after one rising edge."""

    cycle: int
    channels: dict[str, ChannelSample]
    globals: dict[str, int]
    inputs: dict[str, int] = field(default_factory=dict)

    def channel(self, iq: int, slot: int = 0) -> ChannelSample:
        return self.channels[f"{iq}_{slot}"]


@dataclass(frozen=True)
class IssueRequest:
    """Public OG0 issue request with explicit identity and payload fields."""

    channel: Channel
    fu_type: int
    rob_idx_value: int
    rob_idx_flag: int = 0
    rob_idx_is_former: int = 0
    data_sources: tuple[int, ...] = (0,)
    rc_idx: tuple[int, ...] = (0,)
    rf_bank_ren: tuple[tuple[int, ...], ...] = ()
    fp_ren: tuple[int, ...] = ()
    vl_ren: int = 0
    v0_ren: int = 0
    exu_sources: tuple[int, ...] = (0,)
    load_dependencies: tuple[int, ...] = (0, 0, 0)
    payload: dict[str, int] = field(default_factory=dict)
    globals: dict[str, int] = field(default_factory=dict)
    downstream_ready: dict[str, int] = field(default_factory=dict)


@dataclass
class IssueResult:
    """Public result of offering one OG0 issue request."""

    request: IssueRequest
    snapshot: CycleSnapshot

    @property
    def sample(self) -> ChannelSample:
        return self.snapshot.channels[self.request.channel.tag]

    @property
    def accepted(self) -> bool:
        return self.sample.accepted

    @property
    def exu_valid(self) -> int:
        return self.sample.exu_valid

    @property
    def exu(self) -> dict[str, int]:
        return self.sample.exu

    @property
    def globals(self) -> dict[str, int]:
        return self.snapshot.globals


class DataPathEnv:
    """Drive and observe the generated DataPath top through real pins."""

    def __init__(self, dut: Any, execution: Any = None):
        self.dut = dut
        self.execution = execution
        self.scoreboard = Scoreboard("DataPathEnv")
        self.cycle = 0
        self._pin_names = list(dut.xport.GetKeys())
        self._input_names = [
            name
            for name in self._pin_names
            if name != "clock" and getattr(dut, name).IsInIO()
        ]
        self._output_names = [
            name
            for name in self._pin_names
            if getattr(dut, name).IsOutIO()
        ]
        self._pin_cache = {
            name: getattr(dut, name)
            for name in self._input_names + self._output_names
        }
        self._pin_widths = {
            name: max(1, int(pin.mWidth))
            for name, pin in self._pin_cache.items()
        }
        overlap = set(self._input_names) & set(self._output_names)
        if overlap:
            raise RuntimeError(f"pins reported as both input and output: {sorted(overlap)[:8]}")
        self.input_bundle = Bundle.bind(
            dut,
            {
                name: Field(name, width=max(1, int(self._pin_cache[name].mWidth)))
                for name in self._input_names
            },
        )
        self.output_bundle = Bundle.bind(
            dut,
            {
                name: Field(name, width=max(1, int(self._pin_cache[name].mWidth)))
                for name in self._output_names
            },
        )
        for name in self._input_names:
            self._pin_cache[name].AsImmWrite()
        # Explicit field bundles preserve direction, ownership and width checks.
        self.core_inputs = Bundle(
            hartId=dut.io_hartId,
            flush_valid=dut.io_flush_valid,
            flush_bits_level=dut.io_flush_bits_level,
            flush_bits_robIdx_flag=dut.io_flush_bits_robIdx_flag,
            flush_bits_robIdx_value=dut.io_flush_bits_robIdx_value,
            flush_bits_robIdx_isFormer=dut.io_flush_bits_robIdx_isFormer,
            ldCancel_0_ld2Cancel=dut.io_ldCancel_0_ld2Cancel,
            ldCancel_1_ld2Cancel=dut.io_ldCancel_1_ld2Cancel,
            ldCancel_2_ld2Cancel=dut.io_ldCancel_2_ld2Cancel,
        )
        self.core_outputs = Bundle(
            uopsIssued=dut.io_uopTopDown_uopsIssued,
            uopsIssuedCnt=dut.io_uopTopDown_uopsIssuedCnt,
            noStoreIssued=dut.io_uopTopDown_noStoreIssued,
            wakeup_0=dut.io_toWakeupQueueRCIdx_0,
            wakeup_1=dut.io_toWakeupQueueRCIdx_1,
            wakeup_2=dut.io_toWakeupQueueRCIdx_2,
        )
        self.channel9_inputs = Bundle(
            valid=dut.io_fromIntIQ_9_0_valid,
            fuType=dut.io_fromIntIQ_9_0_bits_fuType,
            robIdx_flag=dut.io_fromIntIQ_9_0_bits_robIdx_flag,
            robIdx_value=dut.io_fromIntIQ_9_0_bits_robIdx_value,
            robIdx_isFormer=dut.io_fromIntIQ_9_0_bits_robIdx_isFormer,
            rcIdx_0=dut.io_fromIntIQ_9_0_bits_rcIdx_0,
            dataSources_0_value=dut.io_fromIntIQ_9_0_bits_dataSources_0_value,
            loadDependency_0=dut.io_fromIntIQ_9_0_bits_loadDependency_0,
            loadDependency_1=dut.io_fromIntIQ_9_0_bits_loadDependency_1,
            loadDependency_2=dut.io_fromIntIQ_9_0_bits_loadDependency_2,
        )
        self.channel9_outputs = Bundle(
            ready=dut.io_fromIntIQ_9_0_ready,
            og0resp_failed=dut.io_toIntIQ_9_0_og0resp_failed,
            exu_valid=dut.io_toIntExu_9_0_valid,
            exu_fuType=dut.io_toIntExu_9_0_bits_fuType,
            exu_robIdx_value=dut.io_toIntExu_9_0_bits_robIdx_value,
            exu_src_0=dut.io_toIntExu_9_0_bits_src_0,
        )
        self.channel6_inputs = Bundle(
            valid=dut.io_fromIntIQ_6_0_valid,
            fuType=dut.io_fromIntIQ_6_0_bits_fuType,
            robIdx_value=dut.io_fromIntIQ_6_0_bits_robIdx_value,
            dataSources_0_value=dut.io_fromIntIQ_6_0_bits_dataSources_0_value,
            loadDependency_0=dut.io_fromIntIQ_6_0_bits_loadDependency_0,
            loadDependency_1=dut.io_fromIntIQ_6_0_bits_loadDependency_1,
            loadDependency_2=dut.io_fromIntIQ_6_0_bits_loadDependency_2,
        )
        self.channel6_outputs = Bundle(
            og0resp_failed=dut.io_toIntIQ_6_0_og0resp_failed,
            og0resp_fuType=dut.io_toIntIQ_6_0_og0resp_fuType,
            og1resp_failed=dut.io_toIntIQ_6_0_og1resp_failed,
            og1resp_fuType=dut.io_toIntIQ_6_0_og1resp_fuType,
            exu_valid=dut.io_toIntExu_6_0_valid,
            exu_pc=dut.io_toIntExu_6_0_bits_pc,
        )
        self.register_inputs = Bundle(
            int_wb_wen=dut.io_fromIntWb_0_wen,
            int_wb_pdest=dut.io_fromIntWb_0_pdest,
            int_wb_data=dut.io_fromIntWb_0_data,
            vl_wb_wen=dut.io_fromVlWb_0_wen,
            vl_wb_pdest=dut.io_fromVlWb_0_pdest,
            vl_wb_data=dut.io_fromVlWb_0_data,
            bypass_wen=dut.io_fromBypassNetwork_0_wen,
            bypass_data=dut.io_fromBypassNetwork_0_data,
            pc_0=dut.io_fromPcTargetMem_toDataPathPC_0,
            target_pc_0=dut.io_fromPcTargetMem_toDataPathTargetPC_0,
            fp_rdata_12=dut.io_fpRfRdataIn_12,
            fp_rdata_13=dut.io_fpRfRdataIn_13,
        )
        self.register_outputs = Bundle(
            bypass_data_0=dut.io_toBypassNetworkRCData_0_0_0,
            wakeup_0=dut.io_toWakeupQueueRCIdx_0,
            vl_3_0=dut.io_toIntExu_3_0_bits_vl,
        )
        self.channels = self._discover_channels()
        self._channel_fields = {
            channel: sorted(
                name[len(channel.in_prefix) + len("_bits_"):]
                for name in self._input_names
                if name.startswith(channel.in_prefix + "_bits_")
            )
            for channel in self.channels
        }
        self._payload_fields = {
            channel: sorted(
                name[len(channel.payload_prefix) + 1:]
                for name in self._input_names
                if name.startswith(channel.payload_prefix + "_")
            )
            for channel in self.channels
        }
        self.clear_inputs()

    def _discover_channels(self) -> list[Channel]:
        found: set[tuple[int, int]] = set()
        for name in self._input_names:
            match = _CHANNEL_RE.match(name)
            if match:
                found.add((int(match.group(1)), int(match.group(2))))
        return [Channel(iq, slot) for iq, slot in sorted(found, reverse=True)]

    def source_indices(self, channel: Channel) -> list[int]:
        """Return source indexes that expose both dataSources and rcIdx fields."""
        fields = set(self._channel_fields[channel])
        return [
            index
            for index in range(2)
            if f"dataSources_{index}_value" in fields and f"rcIdx_{index}" in fields
        ]

    def channel_has_field(self, channel: Channel, field: str) -> bool:
        return field in self._channel_fields[channel]

    def bypass_data_name(self, channel: Channel, source: int) -> str:
        return f"io_toBypassNetworkRCData_{channel.iq}_{channel.slot}_{source}"

    def channel(self, iq: int, slot: int = 0) -> Channel:
        for candidate in self.channels:
            if candidate.iq == iq and candidate.slot == slot:
                return candidate
        raise KeyError(f"no integer issue channel {iq}_{slot}")

    def clear_inputs(self) -> None:
        """Return all non-clock input pins to zero before a fresh transaction."""
        for name in self._input_names:
            self._pin_cache[name].Set(0)

    def set(self, name: str, value: int) -> None:
        if name not in self._pin_cache:
            raise KeyError(f"unknown pin {name}")
        if name not in self._input_names:
            raise ValueError(f"pin {name} is not an input")
        width = self._pin_widths[name]
        value = int(value)
        if value < 0 or value >= (1 << width):
            raise ValueError(f"value {value} does not fit input {name} width {width}")
        self._pin_cache[name].Set(value)

    def set_channel(self, channel: Channel, values: dict[str, int], *, valid: bool = True) -> None:
        """Drive one issue channel, rejecting unknown fields."""
        if channel not in self._channel_fields:
            raise KeyError(f"unknown channel {channel.tag}")
        allowed = set(self._channel_fields[channel])
        unknown = set(values) - allowed
        if unknown:
            raise ValueError(f"unknown channel {channel.tag} fields: {sorted(unknown)}")
        prefix = channel.in_prefix
        self.set(f"{prefix}_valid", int(valid))
        for field_name in self._channel_fields[channel]:
            pin = f"{prefix}_bits_{field_name}"
            self.set(pin, values.get(field_name, 0))

    def set_payload(self, channel: Channel, values: dict[str, int]) -> None:
        """Drive the parallel OG1 payload inputs, rejecting unknown fields."""
        if channel not in self._payload_fields:
            raise KeyError(f"unknown channel {channel.tag}")
        allowed = set(self._payload_fields[channel])
        unknown = set(values) - allowed
        if unknown:
            raise ValueError(f"unknown payload fields for {channel.tag}: {sorted(unknown)}")
        prefix = channel.payload_prefix
        for field_name in self._payload_fields[channel]:
            pin = f"{prefix}_{field_name}"
            self.set(pin, values.get(field_name, 0))

    def clear_channel(self, channel: Channel) -> None:
        prefix = channel.in_prefix
        self.set(f"{prefix}_valid", 0)
        for field_name in self._channel_fields[channel]:
            self.set(f"{prefix}_bits_{field_name}", 0)
        self.clear_payload(channel)

    def clear_payload(self, channel: Channel) -> None:
        prefix = channel.payload_prefix
        for field_name in self._payload_fields[channel]:
            self.set(f"{prefix}_{field_name}", 0)

    def clear_all_channels(self) -> None:
        for channel in self.channels:
            self.clear_channel(channel)

    async def tick(self, cycles: int = 1) -> None:
        await ClockCycles(self.dut.clock, cycles)
        self.cycle += cycles

    async def reset(self, cycles: int = 3) -> None:
        """Apply a clean synchronous reset and leave the DUT idle."""
        self.clear_inputs()
        self.set("reset", 1)
        await self.tick(cycles)
        self.set("reset", 0)
        await self.tick(1)
        self.clear_inputs()

    def read(self, name: str) -> int:
        return int(self._pin_cache[name].U())

    def compare(self, expected: Any, actual: Any) -> None:
        """Compare an independently computed expectation against a real DUT snapshot."""
        self.scoreboard.check(expected=expected, actual=actual)

    def snapshot(self, names: list[str] | None = None) -> Snapshot:
        selected = names if names is not None else self._output_names
        return Snapshot(self.cycle, {name: self.read(name) for name in selected})

    def channel_output_names(self, channel: Channel) -> dict[str, dict[str, str]]:
        """Map available output field names to real pin names for a channel."""
        exu = {
            name[len(channel.exu_prefix) + len("_bits_"):]: name
            for name in self._output_names
            if name.startswith(channel.exu_prefix + "_bits_")
        }
        iq: dict[str, str] = {}
        for prefix, label in (
            (channel.iq_prefix + "_og0resp_", "og0_"),
            (channel.iq_prefix + "_og1resp_", "og1_"),
        ):
            for name in self._output_names:
                if name.startswith(prefix):
                    iq[label + name[len(prefix):]] = name
        return {"exu": exu, "iq": iq}

    def sample_channel(self, channel: Channel, *, valid_offered: bool = True) -> ChannelSample:
        """Capture the available issue and EXU outputs for one channel."""
        mapping = self.channel_output_names(channel)
        exu = {field: self.read(pin) for field, pin in mapping["exu"].items()}
        iq = {field: self.read(pin) for field, pin in mapping["iq"].items()}
        exu_valid_pin = f"{channel.exu_prefix}_valid"
        exu_valid = self.read(exu_valid_pin) if exu_valid_pin in self._pin_cache else 0
        ready = (
            self.read(f"{channel.in_prefix}_ready")
            if f"{channel.in_prefix}_ready" in self._pin_cache
            else None
        )
        return ChannelSample(
            tag=channel.tag,
            valid_offered=valid_offered,
            ready=ready,
            og0_failed=iq.get("og0_failed"),
            og1_failed=iq.get("og1_failed"),
            og1_final_success=iq.get("og1_final_success"),
            exu_valid=exu_valid,
            exu=exu,
            iq=iq,
        )

    def _default_global_names(self) -> list[str]:
        names = [
            "io_uopTopDown_uopsIssued",
            "io_uopTopDown_uopsIssuedCnt",
            "io_uopTopDown_noStoreIssued",
        ]
        names.extend(f"io_toWakeupQueueRCIdx_{index}" for index in range(9))
        names.extend(
            f"io_fromPcTargetMem_fromDataPathValid_{index}" for index in range(7)
        )
        names.extend(
            f"io_fromPcTargetMem_fromDataPathFtqPtr_{index}_value" for index in range(7)
        )
        return names

    def sample_globals(self, names: list[str] | None = None) -> dict[str, int]:
        return {name: self.read(name) for name in (names or self._default_global_names())}

    async def drive_cycle(
        self,
        offers: dict[Channel, dict[str, int]] | None = None,
        *,
        payloads: dict[Channel, dict[str, int]] | None = None,
        globals: dict[str, int] | None = None,
        downstream_ready: dict[str, int] | None = None,
        sample_channels: list[Channel] | None = None,
        sample_globals: list[str] | None = None,
        clear_after: bool = True,
    ) -> CycleSnapshot:
        """Drive one cycle of real inputs, advance one edge, then snapshot all observations."""
        offers = offers or {}
        payloads = payloads or {}
        self.clear_inputs()
        for name, value in (globals or {}).items():
            self.set(name, value)
        for name, value in (downstream_ready or {}).items():
            self.set(name, value)
        for channel, values in offers.items():
            self.set_channel(channel, values, valid=True)
            self.set_payload(channel, payloads.get(channel, {}))
        await self.tick(1)
        channels_to_sample = sample_channels or self.channels
        channel_samples = {
            channel.tag: self.sample_channel(channel, valid_offered=channel in offers)
            for channel in channels_to_sample
        }
        global_samples = self.sample_globals(sample_globals)
        snapshot = CycleSnapshot(self.cycle, channel_samples, global_samples)
        if clear_after:
            self.clear_inputs()
        return snapshot

    async def offer(
        self,
        channel: Channel,
        fields: dict[str, int] | None = None,
        payload: dict[str, int] | None = None,
        *,
        globals: dict[str, int] | None = None,
        downstream_ready: dict[str, int] | None = None,
        sample_channels: list[Channel] | None = None,
        sample_globals: list[str] | None = None,
    ) -> CycleSnapshot:
        """Offer one OG0 request for a single rising edge and return the snapshot."""
        return await self.drive_cycle(
            {channel: fields or {}},
            payloads={channel: payload} if payload else None,
            globals=globals,
            downstream_ready=downstream_ready,
            sample_channels=sample_channels,
            sample_globals=sample_globals,
        )

    async def issue(self, request: IssueRequest) -> IssueResult:
        """Public validated OG0 issue transaction: offer, accept, sample and return."""
        channel = request.channel
        if channel not in self._channel_fields:
            raise KeyError(f"unknown channel {channel.tag}")
        fields: dict[str, int] = {
            "fuType": request.fu_type,
            "robIdx_flag": request.rob_idx_flag,
            "robIdx_value": request.rob_idx_value,
            "robIdx_isFormer": request.rob_idx_is_former,
        }
        for index, value in enumerate(request.data_sources):
            fields[f"dataSources_{index}_value"] = value
        for index, value in enumerate(request.rc_idx):
            fields[f"rcIdx_{index}"] = value
        for source_index, banks in enumerate(request.rf_bank_ren):
            for bank_index, value in enumerate(banks):
                fields[f"rfBankRen_{source_index}_{bank_index}"] = value
        for index, value in enumerate(request.fp_ren):
            fields[f"fpRen_{index}"] = value
        if request.vl_ren:
            fields["vlRen"] = request.vl_ren
        if request.v0_ren:
            fields["v0Ren"] = request.v0_ren
        for index, value in enumerate(request.exu_sources):
            fields[f"exuSources_{index}_value"] = value
        for index, value in enumerate(request.load_dependencies):
            fields[f"loadDependency_{index}"] = value
        snapshot = await self.offer(
            channel,
            fields,
            request.payload,
            globals=request.globals,
            downstream_ready=request.downstream_ready,
            sample_channels=[channel],
        )
        return IssueResult(request, snapshot)

    async def finish(self, *, observe_cycles: int = 1) -> CycleSnapshot:
        """Observe the idle tail without resetting or fabricating responses."""
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        return await self.idle(observe_cycles or 1)

    async def idle(
        self,
        cycles: int = 1,
        *,
        sample_channels: list[Channel] | None = None,
        sample_globals: list[str] | None = None,
    ) -> CycleSnapshot:
        """Advance with all inputs cleared and return the final cycle snapshot."""
        self.clear_inputs()
        await self.tick(cycles)
        return CycleSnapshot(
            self.cycle,
            {
                channel.tag: self.sample_channel(channel, valid_offered=False)
                for channel in (sample_channels or self.channels)
            },
            self.sample_globals(sample_globals),
        )

    async def write_int(
        self,
        pdest: int,
        data: int,
        *,
        wen: bool = True,
        port: int = 0,
        settle_cycles: int = 2,
    ) -> CycleSnapshot:
        """Drive one integer register write-back port and wait for the write window."""
        self.clear_inputs()
        self.set(f"io_fromIntWb_{port}_wen", int(wen))
        self.set(f"io_fromIntWb_{port}_pdest", pdest)
        self.set(f"io_fromIntWb_{port}_data", data)
        await self.tick(1)
        self.clear_inputs()
        if settle_cycles:
            await self.tick(settle_cycles)
        return CycleSnapshot(
            self.cycle,
            {channel.tag: self.sample_channel(channel, valid_offered=False) for channel in self.channels},
            self.sample_globals(),
        )

    async def write_vl(
        self,
        pdest: int,
        data: int,
        *,
        wen: bool = True,
        settle_cycles: int = 2,
    ) -> CycleSnapshot:
        """Drive the VL register write-back port and wait for the write window."""
        self.clear_inputs()
        self.set("io_fromVlWb_0_wen", int(wen))
        self.set("io_fromVlWb_0_pdest", pdest)
        self.set("io_fromVlWb_0_data", data)
        await self.tick(1)
        self.clear_inputs()
        if settle_cycles:
            await self.tick(settle_cycles)
        return CycleSnapshot(
            self.cycle,
            {channel.tag: self.sample_channel(channel, valid_offered=False) for channel in self.channels},
            self.sample_globals(),
        )

    async def write_bypass(
        self,
        data: int,
        *,
        wen: bool = True,
        port: int = 0,
        settle_cycles: int = 2,
    ) -> tuple[dict[str, int], CycleSnapshot]:
        """Drive one bypass-network write port and return (write-edge wakeup, final snapshot)."""
        self.clear_inputs()
        self.set(f"io_fromBypassNetwork_{port}_wen", int(wen))
        self.set(f"io_fromBypassNetwork_{port}_data", data)
        await self.tick(1)
        wakeup = self.sample_globals(
            [f"io_toWakeupQueueRCIdx_{index}" for index in range(9)]
        )
        self.clear_inputs()
        if settle_cycles:
            await self.tick(settle_cycles)
        snapshot = CycleSnapshot(
            self.cycle,
            {channel.tag: self.sample_channel(channel, valid_offered=False) for channel in self.channels},
            self.sample_globals(),
        )
        return wakeup, snapshot

    async def burst_bypass(self, data_values: list[int], *, port: int = 0) -> list[int]:
        """Drive one bypass write per cycle and return the sampled wakeup index each cycle."""
        wakeup: list[int] = []
        for data in data_values:
            self.clear_inputs()
            self.set(f"io_fromBypassNetwork_{port}_wen", 1)
            self.set(f"io_fromBypassNetwork_{port}_data", data)
            await self.tick(1)
            wakeup.append(self.read(f"io_toWakeupQueueRCIdx_{port}"))
        self.clear_inputs()
        return wakeup

    async def pulse_flush(
        self,
        *,
        level: int = 1,
        rob_flag: int = 0,
        rob_value: int = 0,
        is_former: int = 0,
    ) -> CycleSnapshot:
        """Drive a flush for one edge; the next cycle sees it as previous-cycle flush."""
        return await self.drive_cycle(
            {},
            globals={
                "io_flush_valid": 1,
                "io_flush_bits_level": level,
                "io_flush_bits_robIdx_flag": rob_flag,
                "io_flush_bits_robIdx_value": rob_value,
                "io_flush_bits_robIdx_isFormer": is_former,
            },
            sample_globals=[
                "io_uopTopDown_uopsIssued",
                "io_uopTopDown_uopsIssuedCnt",
                "io_uopTopDown_noStoreIssued",
            ],
        )
