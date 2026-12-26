"""PhysicalStoreQueue port manifest, Toffee Bundle binding and ownership.

The module binds the real exported PhysicalStoreQueue pins through Toffee
``Bundle`` views.  The manifest below is the single declarative source for
channel names, field names, physical pin names, directions and widths.  Binding
fails loudly when a declared port is missing, an actual exported port is not
mapped, a width or direction disagrees with the manifest, or two owners claim
the same pin.  No missing field is ever zero-filled.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee.data import Field, LogicValue
from toffee.interfaces import Bundle

INPUT = "input"
OUTPUT = "output"
CLOCK_OWNER = "execution.clock"


class BundlePortError(RuntimeError):
    """Raised when the manifest and real exported DUT ports disagree."""


class BundleDirectionError(BundlePortError):
    """Raised when an operation violates a port direction contract."""


class BundleOwnershipError(BundlePortError):
    """Raised on duplicate drivers or conflicting observation claims."""


class BundlePayloadError(BundlePortError):
    """Raised when a channel payload omits, adds or truncates fields."""


@dataclass(frozen=True)
class PortSpec:
    """One physical DUT pin exposed as a named field of a channel."""

    pin: str
    field: str
    width: int
    direction: str


@dataclass(frozen=True)
class ChannelSpec:
    """A logical interface channel grouping related physical pins."""

    name: str
    ports: tuple[PortSpec, ...]

    @property
    def input_ports(self) -> tuple[PortSpec, ...]:
        return tuple(port for port in self.ports if port.direction == INPUT)

    @property
    def output_ports(self) -> tuple[PortSpec, ...]:
        return tuple(port for port in self.ports if port.direction == OUTPUT)

    @property
    def input_fields(self) -> tuple[str, ...]:
        return tuple(port.field for port in self.input_ports)

    @property
    def output_fields(self) -> tuple[str, ...]:
        return tuple(port.field for port in self.output_ports)

    def field_spec(self, field: str) -> PortSpec:
        for port in self.ports:
            if port.field == field:
                return port
        raise BundlePayloadError(f"channel {self.name!r} has no field {field!r}")


@dataclass(frozen=True)
class ChannelSample:
    """Immutable per-channel input/output sample captured at one phase."""

    inputs: Mapping[str, LogicValue]
    outputs: Mapping[str, LogicValue]


@dataclass(frozen=True)
class BundleSample:
    """Immutable full-port snapshot used by monitor and independent checker."""

    channels: Mapping[str, ChannelSample]

    def channel(self, name: str) -> ChannelSample:
        try:
            return self.channels[name]
        except KeyError as exc:
            raise BundlePayloadError(f"unknown channel {name!r}") from exc

    def input(self, channel: str, field: str) -> LogicValue:
        values = self.channel(channel).inputs
        try:
            return values[field]
        except KeyError as exc:
            raise BundlePayloadError(
                f"channel {channel!r} has no input field {field!r}"
            ) from exc

    def output(self, channel: str, field: str) -> LogicValue:
        values = self.channel(channel).outputs
        try:
            return values[field]
        except KeyError as exc:
            raise BundlePayloadError(
                f"channel {channel!r} has no output field {field!r}"
            ) from exc

    def as_plain(self, *, strict: bool = True) -> dict[str, dict[str, dict[str, int]]]:
        """Return a fresh plain-integer dictionary for comparison/reporting."""
        result: dict[str, dict[str, dict[str, int]]] = {}
        for name, sample in self.channels.items():
            result[name] = {
                "inputs": {
                    field: value.as_int(strict=strict)
                    for field, value in sample.inputs.items()
                },
                "outputs": {
                    field: value.as_int(strict=strict)
                    for field, value in sample.outputs.items()
                },
            }
        return result


def _specs() -> tuple[ChannelSpec, ...]:
    """Build the complete channel manifest for the real exported DUT pins."""
    channels: dict[str, list[PortSpec]] = {}

    def add(channel: str, field: str, pin: str, width: int, direction: str) -> None:
        if direction not in (INPUT, OUTPUT):
            raise ValueError(f"invalid direction {direction!r}")
        if width <= 0:
            raise ValueError(f"invalid width {width} for {pin}")
        channels.setdefault(channel, []).append(
            PortSpec(pin=pin, field=field, width=width, direction=direction)
        )

    add("clock", "clock", "clock", 1, INPUT)
    add("reset", "reset", "reset", 1, INPUT)

    for lane in (0, 1):
        base = f"io_storeDataIn_{lane}"
        add(f"store_data_{lane}", "valid", f"{base}_valid", 1, INPUT)
        add(f"store_data_{lane}", "fuOpType", f"{base}_bits_fuOpType", 12, INPUT)
        add(f"store_data_{lane}", "data", f"{base}_bits_data", 128, INPUT)
        add(f"store_data_{lane}", "sqIdx_value", f"{base}_bits_sqIdx_value", 6, INPUT)

        base = f"io_fromStoreUnit_storeAddrIn_{lane}"
        ch = f"store_addr_{lane}"
        add(ch, "valid", f"{base}_valid", 1, INPUT)
        add(ch, "sqIdx_value", f"{base}_bits_uop_sqIdx_value", 6, INPUT)
        add(ch, "fuOpType", f"{base}_bits_uop_fuOpType", 12, INPUT)
        add(ch, "tlbMiss", f"{base}_bits_tlbMiss", 1, INPUT)
        add(ch, "vaddr", f"{base}_bits_vaddr", 50, INPUT)
        add(ch, "paddr", f"{base}_bits_paddr", 48, INPUT)
        add(ch, "size", f"{base}_bits_size", 3, INPUT)
        add(ch, "isHyper", f"{base}_bits_isHyper", 1, INPUT)
        add(ch, "isUnalign", f"{base}_bits_isUnalign", 1, INPUT)
        add(ch, "cross16Byte", f"{base}_bits_cross16Byte", 1, INPUT)
        add(ch, "isLastRequest", f"{base}_bits_isLastRequest", 1, INPUT)

        base = f"io_fromStoreUnit_storeAddrInRe_{lane}"
        ch = f"store_addr_re_{lane}"
        add(ch, "nc", f"{base}_nc", 1, INPUT)
        add(ch, "mmio", f"{base}_mmio", 1, INPUT)
        add(ch, "memBackTypeMM", f"{base}_memBackTypeMM", 1, INPUT)
        add(ch, "hasException", f"{base}_hasException", 1, INPUT)
        add(ch, "isLastRequest", f"{base}_isLastRequest", 1, INPUT)

        base = f"io_fromStoreUnit_unalignQueueReq_{lane}"
        ch = f"unalign_queue_req_{lane}"
        add(ch, "ready", f"{base}_ready", 1, OUTPUT)
        add(ch, "valid", f"{base}_valid", 1, INPUT)
        add(ch, "sqIdx_first_flag", f"{base}_bits_sqIdx_first_flag", 1, INPUT)
        add(ch, "sqIdx_second_flag", f"{base}_bits_sqIdx_second_flag", 1, INPUT)
        add(ch, "sqIdx_value", f"{base}_bits_sqIdx_value", 6, INPUT)
        add(ch, "paddr", f"{base}_bits_paddr", 48, INPUT)

        base = f"io_writeToSbuffer_req_{lane}"
        ch = f"sbuffer_req_{lane}"
        add(ch, "ready", f"{base}_ready", 1, INPUT)
        add(ch, "valid", f"{base}_valid", 1, OUTPUT)
        add(ch, "vaddr", f"{base}_bits_vaddr", 50, OUTPUT)
        add(ch, "data", f"{base}_bits_data", 128, OUTPUT)
        add(ch, "mask", f"{base}_bits_mask", 16, OUTPUT)
        add(ch, "addr", f"{base}_bits_addr", 48, OUTPUT)
        add(ch, "wline", f"{base}_bits_wline", 1, OUTPUT)

    add("sbuffer_ctrl", "req_flush", "io_sbufferCtrl_req_flush", 1, OUTPUT)
    add("sbuffer_ctrl", "req_forceWrite", "io_sbufferCtrl_req_forceWrite", 1, OUTPUT)
    add("sbuffer_ctrl", "resp_empty", "io_sbufferCtrl_resp_empty", 1, INPUT)

    add("dcache", "req_ready", "io_toDCache_req_ready", 1, INPUT)
    add("dcache", "req_valid", "io_toDCache_req_valid", 1, OUTPUT)
    add("dcache", "req_opcode", "io_toDCache_req_bits_opcode", 3, OUTPUT)
    add("dcache", "req_address", "io_toDCache_req_bits_address", 64, OUTPUT)
    add("dcache", "resp_ready", "io_toDCache_resp_ready", 1, OUTPUT)
    add("dcache", "resp_valid", "io_toDCache_resp_valid", 1, INPUT)
    add("dcache", "resp_denied", "io_toDCache_resp_bits_denied", 1, INPUT)
    add("dcache", "resp_corrupt", "io_toDCache_resp_bits_corrupt", 1, INPUT)

    for lane in (0, 1, 2):
        ch = f"forward_{lane}"
        base = f"io_forward_{lane}_s0Req"
        add(ch, "s0Req_valid", f"{base}_valid", 1, INPUT)
        add(ch, "s0Req_vaddr", f"{base}_bits_vaddr", 50, INPUT)
        add(ch, "s0Req_sqIdx_first_flag", f"{base}_bits_sqIdx_first_flag", 1, INPUT)
        add(ch, "s0Req_sqIdx_second_flag", f"{base}_bits_sqIdx_second_flag", 1, INPUT)
        add(ch, "s0Req_sqIdx_value", f"{base}_bits_sqIdx_value", 6, INPUT)
        add(ch, "s0Req_size", f"{base}_bits_size", 3, INPUT)
        add(ch, "s0Req_loadWaitBit", f"{base}_bits_loadWaitBit", 1, INPUT)
        add(ch, "s0Req_loadWaitStrict", f"{base}_bits_loadWaitStrict", 1, INPUT)
        add(ch, "s0Req_waitSqIdx_first_flag", f"{base}_bits_waitSqIdx_first_flag", 1, INPUT)
        add(ch, "s0Req_waitSqIdx_second_flag", f"{base}_bits_waitSqIdx_second_flag", 1, INPUT)
        add(ch, "s0Req_waitSqIdx_value", f"{base}_bits_waitSqIdx_value", 6, INPUT)
        add(ch, "s1Req_paddr", f"io_forward_{lane}_s1Req_paddr", 48, INPUT)
        add(ch, "s1Kill", f"io_forward_{lane}_s1Kill", 1, INPUT)

        base = f"io_forward_{lane}_s2Resp"
        add(ch, "s2Resp_valid", f"{base}_valid", 1, OUTPUT)
        for index in range(16):
            add(
                ch,
                f"s2Resp_forwardMask_{index}",
                f"{base}_bits_forwardMask_{index}",
                1,
                OUTPUT,
            )
        for index in range(16):
            add(
                ch,
                f"s2Resp_forwardData_{index}",
                f"{base}_bits_forwardData_{index}",
                8,
                OUTPUT,
            )
        add(ch, "s2Resp_forwardInvalid", f"{base}_bits_forwardInvalid", 1, OUTPUT)
        add(ch, "s2Resp_matchInvalid", f"{base}_bits_matchInvalid", 1, OUTPUT)
        add(ch, "s2Resp_addrInvalid_valid", f"{base}_bits_addrInvalid_valid", 1, OUTPUT)
        add(
            ch,
            "s2Resp_addrInvalid_first_flag",
            f"{base}_bits_addrInvalid_bits_first_flag",
            1,
            OUTPUT,
        )
        add(
            ch,
            "s2Resp_addrInvalid_second_flag",
            f"{base}_bits_addrInvalid_bits_second_flag",
            1,
            OUTPUT,
        )
        add(
            ch,
            "s2Resp_addrInvalid_value",
            f"{base}_bits_addrInvalid_bits_value",
            6,
            OUTPUT,
        )
        add(ch, "s2Resp_dataInvalid_valid", f"{base}_bits_dataInvalid_valid", 1, OUTPUT)
        add(
            ch,
            "s2Resp_dataInvalid_first_flag",
            f"{base}_bits_dataInvalid_bits_first_flag",
            1,
            OUTPUT,
        )
        add(
            ch,
            "s2Resp_dataInvalid_second_flag",
            f"{base}_bits_dataInvalid_bits_second_flag",
            1,
            OUTPUT,
        )
        add(
            ch,
            "s2Resp_dataInvalid_value",
            f"{base}_bits_dataInvalid_bits_value",
            6,
            OUTPUT,
        )

    ch = "virtual_store_queue"
    base = "io_fromVirtualStoreQueue"
    add(ch, "redirectPtr_valid", f"{base}_redirectPtr_valid", 1, INPUT)
    add(ch, "redirectPtr_first_flag", f"{base}_redirectPtr_bits_first_flag", 1, INPUT)
    add(ch, "redirectPtr_second_flag", f"{base}_redirectPtr_bits_second_flag", 1, INPUT)
    add(ch, "redirectPtr_value", f"{base}_redirectPtr_bits_value", 6, INPUT)
    add(ch, "preCommitPtr_valid", f"{base}_preCommitPtr_valid", 1, INPUT)
    add(ch, "preCommitPtr_first_flag", f"{base}_preCommitPtr_bits_first_flag", 1, INPUT)
    add(ch, "preCommitPtr_second_flag", f"{base}_preCommitPtr_bits_second_flag", 1, INPUT)
    add(ch, "preCommitPtr_value", f"{base}_preCommitPtr_bits_value", 6, INPUT)
    add(ch, "retiredPtr_first_flag", f"{base}_retiredPtr_first_flag", 1, INPUT)
    add(ch, "retiredPtr_second_flag", f"{base}_retiredPtr_second_flag", 1, INPUT)
    add(ch, "retiredPtr_value", f"{base}_retiredPtr_value", 6, INPUT)
    add(ch, "physicalQueueEnqPtr_first_flag", f"{base}_physicalQueueEnqPtr_first_flag", 1, INPUT)
    add(ch, "physicalQueueEnqPtr_second_flag", f"{base}_physicalQueueEnqPtr_second_flag", 1, INPUT)
    add(ch, "physicalQueueEnqPtr_value", f"{base}_physicalQueueEnqPtr_value", 6, INPUT)
    add(ch, "headRobIdx_flag", f"{base}_headRobIdx_flag", 1, INPUT)
    add(ch, "headRobIdx_value", f"{base}_headRobIdx_value", 8, INPUT)
    add(ch, "headRobIdx_isFormer", f"{base}_headRobIdx_isFormer", 1, INPUT)

    add("rob", "mmioBusy", "io_toRob_mmioBusy", 1, OUTPUT)

    ch = "uncache"
    base = "io_toUncacheBuffer"
    add(ch, "req_ready", f"{base}_req_ready", 1, INPUT)
    add(ch, "idResp_valid", f"{base}_idResp_valid", 1, INPUT)
    add(ch, "idResp_is2lq", f"{base}_idResp_bits_is2lq", 1, INPUT)
    add(ch, "resp_valid", f"{base}_resp_valid", 1, INPUT)
    add(ch, "req_valid", f"{base}_req_valid", 1, OUTPUT)
    add(ch, "req_robIdx_flag", f"{base}_req_bits_robIdx_flag", 1, OUTPUT)
    add(ch, "req_robIdx_value", f"{base}_req_bits_robIdx_value", 8, OUTPUT)
    add(ch, "req_robIdx_isFormer", f"{base}_req_bits_robIdx_isFormer", 1, OUTPUT)
    add(ch, "req_addr", f"{base}_req_bits_addr", 48, OUTPUT)
    add(ch, "req_vaddr", f"{base}_req_bits_vaddr", 50, OUTPUT)
    add(ch, "req_data", f"{base}_req_bits_data", 64, OUTPUT)
    add(ch, "req_mask", f"{base}_req_bits_mask", 8, OUTPUT)
    add(ch, "req_id", f"{base}_req_bits_id", 7, OUTPUT)
    add(ch, "req_nc", f"{base}_req_bits_nc", 1, OUTPUT)
    add(ch, "req_memBackTypeMM", f"{base}_req_bits_memBackTypeMM", 1, OUTPUT)

    ch = "writeback"
    add(ch, "ready", "io_writeBack_ready", 1, INPUT)
    add(ch, "valid", "io_writeBack_valid", 1, OUTPUT)
    add(ch, "robIdx_flag", "io_writeBack_bits_robIdx_flag", 1, OUTPUT)
    add(ch, "robIdx_value", "io_writeBack_bits_robIdx_value", 8, OUTPUT)
    add(ch, "robIdx_isFormer", "io_writeBack_bits_robIdx_isFormer", 1, OUTPUT)
    add(ch, "exceptionVec_19", "io_writeBack_bits_exceptionVec_19", 1, OUTPUT)
    add(ch, "exceptionVec_7", "io_writeBack_bits_exceptionVec_7", 1, OUTPUT)
    add(ch, "debugInfo_isMMIO", "io_writeBack_bits_debugInfo_isMMIO", 1, OUTPUT)
    add(ch, "debugInfo_isNCIO", "io_writeBack_bits_debugInfo_isNCIO", 1, OUTPUT)

    add("queue_status", "empty", "io_empty", 1, OUTPUT)
    add("queue_status", "full", "io_full", 1, OUTPUT)

    ch = "load_queue"
    base = "io_toLoadQueue"
    add(ch, "stAddrReadySqPtr_first_flag", f"{base}_stAddrReadySqPtr_first_flag", 1, OUTPUT)
    add(ch, "stAddrReadySqPtr_second_flag", f"{base}_stAddrReadySqPtr_second_flag", 1, OUTPUT)
    add(ch, "stAddrReadySqPtr_value", f"{base}_stAddrReadySqPtr_value", 6, OUTPUT)
    for index in range(64):
        add(ch, f"stAddrReadyVec_{index}", f"{base}_stAddrReadyVec_{index}", 1, OUTPUT)
    add(ch, "stDataReadySqPtr_first_flag", f"{base}_stDataReadySqPtr_first_flag", 1, OUTPUT)
    add(ch, "stDataReadySqPtr_second_flag", f"{base}_stDataReadySqPtr_second_flag", 1, OUTPUT)
    add(ch, "stDataReadySqPtr_value", f"{base}_stDataReadySqPtr_value", 6, OUTPUT)
    for index in range(64):
        add(ch, f"stDataReadyVec_{index}", f"{base}_stDataReadyVec_{index}", 1, OUTPUT)

    ch = "exception_info"
    base = "io_exceptionInfo"
    add(ch, "valid", f"{base}_valid", 1, OUTPUT)
    add(ch, "robIdx_flag", f"{base}_bits_robIdx_flag", 1, OUTPUT)
    add(ch, "robIdx_value", f"{base}_bits_robIdx_value", 8, OUTPUT)
    add(ch, "robIdx_isFormer", f"{base}_bits_robIdx_isFormer", 1, OUTPUT)
    add(ch, "exceptionVec_19", f"{base}_bits_exceptionVec_19", 1, OUTPUT)
    add(ch, "exceptionVec_7", f"{base}_bits_exceptionVec_7", 1, OUTPUT)
    add(ch, "vaddr", f"{base}_bits_vaddr", 64, OUTPUT)
    add(ch, "isHyper", f"{base}_bits_isHyper", 1, OUTPUT)

    ch = "sq_deq"
    add(ch, "valid", "io_sqDeq_valid", 1, OUTPUT)
    add(ch, "bits", "io_sqDeq_bits", 2, OUTPUT)
    add(ch, "ptr_first_flag", "io_sqDeqPtr_first_flag", 1, OUTPUT)
    add(ch, "ptr_second_flag", "io_sqDeqPtr_second_flag", 1, OUTPUT)
    add(ch, "ptr_value", "io_sqDeqPtr_value", 6, OUTPUT)

    ch = "physical_upper"
    add(ch, "first_flag", "io_physicalUpperSqIdx_first_flag", 1, OUTPUT)
    add(ch, "second_flag", "io_physicalUpperSqIdx_second_flag", 1, OUTPUT)
    add(ch, "value", "io_physicalUpperSqIdx_value", 6, OUTPUT)

    for index in range(12):
        add("perf", f"perf_{index}", f"io_perf_{index}_value", 6, OUTPUT)

    specs = []
    seen_pins: dict[str, str] = {}
    for name, ports in channels.items():
        seen_fields: set[str] = set()
        for port in ports:
            if port.pin in seen_pins:
                raise BundlePortError(
                    f"pin {port.pin!r} mapped twice: {seen_pins[port.pin]!r} and {name!r}"
                )
            if port.field in seen_fields:
                raise BundlePortError(
                    f"field {port.field!r} duplicated in channel {name!r}"
                )
            seen_fields.add(port.field)
            seen_pins[port.pin] = name
        specs.append(ChannelSpec(name=name, ports=tuple(ports)))
    return tuple(specs)


CHANNEL_SPECS: tuple[ChannelSpec, ...] = _specs()
CHANNEL_SPECS_BY_NAME: Mapping[str, ChannelSpec] = MappingProxyType(
    {spec.name: spec for spec in CHANNEL_SPECS}
)


def _is_pin(value: Any) -> bool:
    return all(
        callable(getattr(value, name, None))
        for name in ("IsInIO", "IsOutIO", "IsBiIO")
    ) and hasattr(value, "mWidth") and hasattr(value, "mIOType")


def _discover_dut_pins(dut: Any) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if _is_pin(value):
            found[name] = value
    return found


def _freeze_mapping(values: Mapping[str, LogicValue]) -> Mapping[str, LogicValue]:
    return MappingProxyType(dict(values))


class PhysicalStoreQueueBundle:
    """Bound Toffee Bundle view over all real PhysicalStoreQueue pins."""

    def __init__(self, dut: Any, specs: tuple[ChannelSpec, ...] = CHANNEL_SPECS):
        self.dut = dut
        self._specs = {spec.name: spec for spec in specs}
        self._ports: dict[str, PortSpec] = {}
        for spec in specs:
            for port in spec.ports:
                if port.pin in self._ports:
                    raise BundlePortError(f"pin {port.pin!r} declared more than once")
                self._ports[port.pin] = port
        self._validate_against_dut()
        self._channels: dict[str, tuple[Bundle | None, Bundle | None]] = {}
        all_schema: dict[str, Any] = {}
        for spec in specs:
            in_schema = {
                port.field: Field(port.pin, width=port.width)
                for port in spec.input_ports
            }
            out_schema = {
                port.field: Field(port.pin, width=port.width)
                for port in spec.output_ports
            }
            in_bundle = (
                Bundle.bind(dut, in_schema, path=f"psq.{spec.name}.inputs")
                if in_schema
                else None
            )
            out_bundle = (
                Bundle.bind(dut, out_schema, path=f"psq.{spec.name}.outputs")
                if out_schema
                else None
            )
            self._channels[spec.name] = (in_bundle, out_bundle)
            node: dict[str, Any] = {}
            if in_schema:
                node["inputs"] = in_schema
            if out_schema:
                node["outputs"] = out_schema
            all_schema[spec.name] = node
        self.root_bundle = Bundle.bind(dut, all_schema, path="psq")
        self._drive_owners: dict[str, object] = {}
        self._observe_owners: dict[str, object] = {}

    @classmethod
    def bind(cls, dut: Any) -> "PhysicalStoreQueueBundle":
        return cls(dut)

    def _validate_against_dut(self) -> None:
        actual = _discover_dut_pins(self.dut)
        expected = set(self._ports)
        found = set(actual)
        missing = sorted(expected - found)
        unexpected = sorted(found - expected)
        if missing or unexpected:
            parts = []
            if missing:
                parts.append(f"missing DUT pins: {missing}")
            if unexpected:
                parts.append(f"unmapped DUT pins: {unexpected}")
            raise BundlePortError("; ".join(parts))
        for pin, spec in self._ports.items():
            value = actual[pin]
            raw_width = int(getattr(value, "mWidth"))
            # Picker/xspcomm declares 1-bit signals with mWidth == 0.
            width = raw_width if raw_width > 0 else 1
            if width != spec.width:
                raise BundlePortError(
                    f"pin {pin!r} width mismatch: manifest={spec.width}, "
                    f"dut={width} (raw mWidth={raw_width})"
                )
            io_type = int(getattr(value, "mIOType"))
            in_io = bool(value.IsInIO())
            out_io = bool(value.IsOutIO())
            bi_io = bool(value.IsBiIO())
            if bi_io:
                raise BundlePortError(
                    f"pin {pin!r} is bidirectional; manifest requires {spec.direction}"
                )
            if spec.direction == INPUT:
                if io_type != 0 or not in_io or out_io:
                    raise BundlePortError(
                        f"pin {pin!r} direction mismatch: expected input, "
                        f"dut io_type={io_type} in={in_io} out={out_io}"
                    )
            else:
                if io_type != 1 or in_io or not out_io:
                    raise BundlePortError(
                        f"pin {pin!r} direction mismatch: expected output, "
                        f"dut io_type={io_type} in={in_io} out={out_io}"
                    )

    @property
    def specs(self) -> Mapping[str, ChannelSpec]:
        return MappingProxyType(self._specs)

    def channel_names(self) -> tuple[str, ...]:
        return tuple(self._specs)

    def channel_spec(self, name: str) -> ChannelSpec:
        try:
            return self._specs[name]
        except KeyError as exc:
            raise BundlePayloadError(f"unknown channel {name!r}") from exc

    def input_channels(self) -> tuple[str, ...]:
        return tuple(
            name for name, spec in self._specs.items() if spec.input_ports
        )

    def output_channels(self) -> tuple[str, ...]:
        return tuple(
            name for name, spec in self._specs.items() if spec.output_ports
        )

    def driver_channels(self) -> tuple[str, ...]:
        """Input channels driven by the transaction driver (clock excluded)."""
        return tuple(
            name for name in self.input_channels() if name != "clock"
        )

    def _ports_for_channels(
        self, channels: Iterable[str] | None, *, direction: str | None
    ) -> list[PortSpec]:
        names = list(self._specs) if channels is None else list(channels)
        ports: list[PortSpec] = []
        for name in names:
            spec = self.channel_spec(name)
            if direction is None:
                ports.extend(spec.ports)
            elif direction == INPUT:
                ports.extend(spec.input_ports)
            else:
                ports.extend(spec.output_ports)
        return ports

    def claim_drive(self, owner: object, channels: Iterable[str] | None = None) -> None:
        if channels is None:
            channels = self.driver_channels()
        ports = self._ports_for_channels(channels, direction=INPUT)
        conflicts = []
        for port in ports:
            if port.pin == "clock" and owner != CLOCK_OWNER:
                raise BundleOwnershipError(
                    f"clock pin is exclusively owned by {CLOCK_OWNER!r}, not {owner!r}"
                )
            previous = self._drive_owners.get(port.pin)
            if previous is not None and previous is not owner:
                conflicts.append((port.pin, previous))
        if conflicts:
            detail = ", ".join(f"{pin} owned by {prev!r}" for pin, prev in conflicts)
            raise BundleOwnershipError(
                f"drive claim conflict for owner {owner!r}: {detail}"
            )
        for port in ports:
            self._drive_owners[port.pin] = owner

    def release_drive(self, owner: object, channels: Iterable[str] | None = None) -> None:
        names = list(self._specs) if channels is None else list(channels)
        pins = {port.pin for port in self._ports_for_channels(names, direction=INPUT)}
        for pin in pins:
            if self._drive_owners.get(pin) is owner:
                del self._drive_owners[pin]

    def claim_observe(self, owner: object, channels: Iterable[str] | None = None) -> None:
        ports = self._ports_for_channels(channels, direction=None)
        conflicts = []
        for port in ports:
            previous = self._observe_owners.get(port.pin)
            if previous is not None and previous is not owner:
                conflicts.append((port.pin, previous))
        if conflicts:
            detail = ", ".join(f"{pin} observed by {prev!r}" for pin, prev in conflicts)
            raise BundleOwnershipError(
                f"observation claim conflict for owner {owner!r}: {detail}"
            )
        for port in ports:
            self._observe_owners[port.pin] = owner

    def release_observe(self, owner: object, channels: Iterable[str] | None = None) -> None:
        names = list(self._specs) if channels is None else list(channels)
        pins = {port.pin for port in self._ports_for_channels(names, direction=None)}
        for pin in pins:
            if self._observe_owners.get(pin) is owner:
                del self._observe_owners[pin]

    def drive_owner(self, pin: str) -> object | None:
        if pin not in self._ports:
            raise BundlePortError(f"unknown pin {pin!r}")
        return self._drive_owners.get(pin)

    def observe_owner(self, pin: str) -> object | None:
        if pin not in self._ports:
            raise BundlePortError(f"unknown pin {pin!r}")
        return self._observe_owners.get(pin)

    def unclaimed_drive_pins(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                port.pin
                for port in self._ports.values()
                if port.direction == INPUT and port.pin not in self._drive_owners
            )
        )

    def unclaimed_observe_pins(self) -> tuple[str, ...]:
        return tuple(
            sorted(pin for pin in self._ports if pin not in self._observe_owners)
        )

    def assert_all_owned(self) -> None:
        missing_drive = self.unclaimed_drive_pins()
        missing_observe = self.unclaimed_observe_pins()
        if missing_drive or missing_observe:
            raise BundleOwnershipError(
                "unowned pins: "
                f"drive={list(missing_drive)} observe={list(missing_observe)}"
            )

    def _validate_payload(
        self, spec: ChannelSpec, payload: Mapping[str, Any]
    ) -> dict[str, int]:
        if not isinstance(payload, Mapping):
            raise BundlePayloadError(
                f"channel {spec.name!r} payload must be a mapping"
            )
        expected = set(spec.input_fields)
        supplied = set(payload)
        missing = sorted(expected - supplied)
        extra = sorted(supplied - expected)
        if missing or extra:
            raise BundlePayloadError(
                f"channel {spec.name!r} payload mismatch: "
                f"missing={missing}, extra={extra}"
            )
        clean: dict[str, int] = {}
        for field in spec.input_fields:
            port = spec.field_spec(field)
            value = payload[field]
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise BundlePayloadError(
                    f"channel {spec.name!r} field {field!r} requires int, "
                    f"got {type(value).__name__}"
                )
            if value < 0 or value >= (1 << port.width):
                raise BundlePayloadError(
                    f"channel {spec.name!r} field {field!r} value {value} "
                    f"does not fit width {port.width}"
                )
            clean[field] = value
        return clean

    def drive_channel(
        self, owner: object, channel: str, payload: Mapping[str, Any]
    ) -> None:
        spec = self.channel_spec(channel)
        if not spec.input_ports:
            raise BundleDirectionError(
                f"channel {channel!r} has no drivable input fields"
            )
        if any(port.pin == "clock" for port in spec.input_ports):
            raise BundleOwnershipError(
                "clock pin is advanced only by the Execution clock backend"
            )
        missing_owner = [
            port.pin
            for port in spec.input_ports
            if self._drive_owners.get(port.pin) is not owner
        ]
        if missing_owner:
            raise BundleOwnershipError(
                f"owner {owner!r} does not own drive pins: {missing_owner}"
            )
        clean = self._validate_payload(spec, payload)
        input_bundle = self._channels[channel][0]
        if input_bundle is None:  # pragma: no cover - guarded above
            raise BundleDirectionError(f"channel {channel!r} has no input bundle")
        input_bundle.drive(clean)

    def withdraw_channel(self, owner: object, channel: str) -> None:
        spec = self.channel_spec(channel)
        idle = {field: 0 for field in spec.input_fields}
        self.drive_channel(owner, channel, idle)

    def sample_channel_inputs(self, channel: str) -> Mapping[str, LogicValue]:
        spec = self.channel_spec(channel)
        bundle = self._channels[channel][0]
        if bundle is None:
            return MappingProxyType({})
        sample = bundle.sample()
        return _freeze_mapping(
            {field: sample[field] for field in spec.input_fields}
        )

    def sample_channel_outputs(self, channel: str) -> Mapping[str, LogicValue]:
        spec = self.channel_spec(channel)
        bundle = self._channels[channel][1]
        if bundle is None:
            return MappingProxyType({})
        sample = bundle.sample()
        return _freeze_mapping(
            {field: sample[field] for field in spec.output_fields}
        )

    def sample_channel(self, channel: str) -> ChannelSample:
        return ChannelSample(
            inputs=self.sample_channel_inputs(channel),
            outputs=self.sample_channel_outputs(channel),
        )

    def sample_all(self) -> BundleSample:
        return BundleSample(
            channels=MappingProxyType(
                {name: self.sample_channel(name) for name in self._specs}
            )
        )
