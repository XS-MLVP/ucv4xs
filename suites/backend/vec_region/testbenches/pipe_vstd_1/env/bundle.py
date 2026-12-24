"""Port-to-field Bundles for the IssuePipeVstd_1 native DUT.

This module maps every interface channel of ``IssuePipeVstd_1`` onto the *real*
exported native ``XData`` pins and enforces four contracts before any stimulus
is applied:

* presence    - a referenced port must exist on the compiled DUT;
* width       - the bound width must equal the exported signal width;
* direction   - an input channel only binds ``In`` pins, an output channel only
                binds ``Out`` pins;
* ownership   - each physical port is claimed by exactly one channel (unique
                ownership).  Duplicate claims, missing fields and direction or
                width conflicts raise instead of silently zero-filling.

The channel split follows ``ut_project/docs/spec/design/IssuePipeVstd_1.md``
("端口、时钟与上下游责任"): timing, flush, issue0, is0_ctrl, vp_rd_data,
vp_wb, gp_wb, fp_wb, is0_resp, is1_resp, is1_vp_rd, vp_wakeup, ex0, rob_wb,
sq_wb.  The 141 exported ports (98 inputs + 43 outputs) are each owned once.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from toffee import Bundle
from toffee.data import Field

from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('pipe_vstd_1')


IN = "in"
OUT = "out"

_TIMING = "harness"
_FLUSH = "flush_driver"
_ISSUE = "issue_driver"
_VREG = "vregfile_driver"
_WB = "writeback_driver"
_RESP = "response_monitor"
_VPRD = "vp_rd_monitor"
_WAKE = "wakeup_monitor"
_EX0 = "ex0_monitor"
_WB_MON = "writeback_monitor"


class BundleContractError(ValueError):
    """Base class for DUT-port bundle contract violations."""


class MissingPortError(BundleContractError):
    """A declared field references a port that the DUT does not export."""


class UnboundPortError(BundleContractError):
    """The DUT exports a port that no channel owns."""


class DuplicateClaimError(BundleContractError):
    """Two fields (possibly in the same channel) claim one physical port."""


class DirectionMismatchError(BundleContractError):
    """A channel binds a port whose exported direction is the opposite one."""


class WidthMismatchError(BundleContractError):
    """A channel declares a width that differs from the exported signal width."""


class ClaimConflictError(BundleContractError):
    """A runtime driver/monitor claims a port already owned by another owner."""


@dataclass(frozen=True)
class PortField:
    """One logical field bound to one exported port with an explicit width."""

    field: str
    port: str
    width: int


@dataclass(frozen=True)
class ChannelSpec:
    """A transaction channel and the single owner of its physical pins."""

    name: str
    direction: str
    owner: str
    fields: Mapping[str, PortField]

    @property
    def ports(self) -> tuple[str, ...]:
        return tuple(field.port for field in self.fields.values())


def _field(name, port, width):
    return PortField(name, port, width)


def _channel(name, direction, owner, fields):
    return ChannelSpec(name, direction, owner, MappingProxyType(dict(fields)))


def _indexed(prefix, count, width):
    return {
        f"{prefix}_{index}": _field(f"{prefix}_{index}", f"in_{prefix}_{index}", width)
        for index in range(count)
    }


def _build_channels():
    channels = []

    channels.append(_channel(
        "timing", IN, _TIMING, {
            "clock": _field("clock", "clock", 1),
            "reset": _field("reset", "reset", 1),
        },
    ))

    channels.append(_channel(
        "flush", IN, _FLUSH, {
            "valid": _field("valid", "in_flush_valid", 1),
            "ftqIdx_flag": _field("ftqIdx_flag", "in_flush_bits_ftqIdx_flag", 1),
            "ftqIdx_value": _field("ftqIdx_value", "in_flush_bits_ftqIdx_value", 6),
            "canTrain": _field("canTrain", "in_flush_bits_canTrain", 1),
            "pc": _field("pc", "in_flush_bits_pc", 51),
            "taken": _field("taken", "in_flush_bits_taken", 1),
            "ftqOffset": _field("ftqOffset", "in_flush_bits_ftqOffset", 5),
            "isRVC": _field("isRVC", "in_flush_bits_isRVC", 1),
            "attribute_branchType": _field("attribute_branchType", "in_flush_bits_attribute_branchType", 2),
            "attribute_rasAction": _field("attribute_rasAction", "in_flush_bits_attribute_rasAction", 2),
            "target": _field("target", "in_flush_bits_target", 51),
            "level": _field("level", "in_flush_bits_level", 1),
            "backendIGPF": _field("backendIGPF", "in_flush_bits_backendIGPF", 1),
            "backendIPF": _field("backendIPF", "in_flush_bits_backendIPF", 1),
            "backendIAF": _field("backendIAF", "in_flush_bits_backendIAF", 1),
            "robIdx_flag": _field("robIdx_flag", "in_flush_bits_robIdx_flag", 1),
            "robIdx_value": _field("robIdx_value", "in_flush_bits_robIdx_value", 8),
            "robIdx_isFormer": _field("robIdx_isFormer", "in_flush_bits_robIdx_isFormer", 1),
            "interrupt": _field("interrupt", "in_flush_bits_interrupt", 1),
            "isMisPred": _field("isMisPred", "in_flush_bits_isMisPred", 1),
            "isFromLoad": _field("isFromLoad", "in_flush_bits_isFromLoad", 1),
            "fullTarget": _field("fullTarget", "in_flush_bits_fullTarget", 64),
            "satpFlush": _field("satpFlush", "in_flush_bits_satpFlush", 1),
            "stFtqIdx_flag": _field("stFtqIdx_flag", "in_flush_bits_stFtqIdx_flag", 1),
            "stFtqIdx_value": _field("stFtqIdx_value", "in_flush_bits_stFtqIdx_value", 6),
            "stFtqOffset": _field("stFtqOffset", "in_flush_bits_stFtqOffset", 5),
            "stIsRVC": _field("stIsRVC", "in_flush_bits_stIsRVC", 1),
            "debugIsCtrl": _field("debugIsCtrl", "in_flush_bits_debugIsCtrl", 1),
            "debugIsMemVio": _field("debugIsMemVio", "in_flush_bits_debugIsMemVio", 1),
        },
    ))

    channels.append(_channel(
        "issue0", IN, _ISSUE, {
            "valid": _field("valid", "in_is0Next_valid", 1),
            "fuType": _field("fuType", "in_is0Next_bits_fuType", 32),
            "opcode": _field("opcode", "in_is0Next_bits_opcode", 12),
            "robIdx_flag": _field("robIdx_flag", "in_is0Next_bits_robIdx_flag", 1),
            "robIdx_value": _field("robIdx_value", "in_is0Next_bits_robIdx_value", 8),
            "robIdx_isFormer": _field("robIdx_isFormer", "in_is0Next_bits_robIdx_isFormer", 1),
            "chanelIdx": _field("chanelIdx", "in_is0Next_bits_chanelIdx", 3),
            "uopIdx": _field("uopIdx", "in_is0Next_bits_uopIdx", 3),
            "gpRen_0": _field("gpRen_0", "in_is0Next_bits_gpRen_0", 1),
            "fpRen_0": _field("fpRen_0", "in_is0Next_bits_fpRen_0", 1),
            "vpRen_0": _field("vpRen_0", "in_is0Next_bits_vpRen_0", 1),
            "psrc_0": _field("psrc_0", "in_is0Next_bits_psrc_0", 8),
            "bypassDelay_0": _field("bypassDelay_0", "in_is0Next_bits_bypassDelay_0", 2),
            "bypassSource_0_idx": _field("bypassSource_0_idx", "in_is0Next_bits_bypassSource_0_idx", 4),
            "gpWen": _field("gpWen", "in_is0Next_bits_gpWen", 1),
            "fpWen": _field("fpWen", "in_is0Next_bits_fpWen", 1),
            "vpWen": _field("vpWen", "in_is0Next_bits_vpWen", 1),
            "pdest": _field("pdest", "in_is0Next_bits_pdest", 8),
            "v0Wen": _field("v0Wen", "in_is0Next_bits_v0Wen", 1),
            "vlWen": _field("vlWen", "in_is0Next_bits_vlWen", 1),
            "latency": _field("latency", "in_is0Next_bits_latency", 3),
            "sqIdx_first_flag": _field("sqIdx_first_flag", "in_is0Next_bits_sqIdx_first_flag", 1),
            "sqIdx_second_flag": _field("sqIdx_second_flag", "in_is0Next_bits_sqIdx_second_flag", 1),
            "sqIdx_value": _field("sqIdx_value", "in_is0Next_bits_sqIdx_value", 6),
            "src12Rev": _field("src12Rev", "in_is0Next_bits_src12Rev", 1),
        },
    ))

    channels.append(_channel(
        "is0_ctrl", IN, _ISSUE, {
            "rdFail": _field("rdFail", "in_is0RdFail", 1),
            "wtFail": _field("wtFail", "in_is0WtFail", 1),
            "ldCancel": _field("ldCancel", "in_is0LdCancel", 1),
        },
    ))

    channels.append(_channel(
        "vp_rd_data", IN, _VREG, {
            "data": _field("data", "in_is2VpRdDataNext_0_data", 128),
        },
    ))

    vp_wb = {}
    for group in ("vpWbM1", "vpWb0", "vpWb1"):
        for index in range(7):
            port = f"in_{group}_{index}"
            vp_wb[f"{group}_{index}"] = _field(f"{group}_{index}", port, 128)
    channels.append(_channel("vp_wb", IN, _WB, vp_wb))

    channels.append(_channel("gp_wb", IN, _WB, _indexed("gpWb0", 9, 64)))
    channels.append(_channel("fp_wb", IN, _WB, _indexed("fpWb0", 7, 64)))

    channels.append(_channel(
        "is0_resp", OUT, _RESP, {
            "fail": _field("fail", "out_is0Resp_fail", 1),
            "success": _field("success", "out_is0Resp_success", 1),
        },
    ))
    channels.append(_channel(
        "is1_resp", OUT, _RESP, {
            "fail": _field("fail", "out_is1Resp_fail", 1),
            "success": _field("success", "out_is1Resp_success", 1),
        },
    ))

    channels.append(_channel(
        "is1_vp_rd", OUT, _VPRD, {
            "ren": _field("ren", "out_is1VpRdAddrNext_0_ren", 1),
            "addr": _field("addr", "out_is1VpRdAddrNext_0_addr", 7),
            "robIdx_flag": _field("robIdx_flag", "out_is1VpRdAddrNext_0_robIdx_flag", 1),
            "robIdx_value": _field("robIdx_value", "out_is1VpRdAddrNext_0_robIdx_value", 8),
            "robIdx_isFormer": _field("robIdx_isFormer", "out_is1VpRdAddrNext_0_robIdx_isFormer", 1),
            "chanelIdx": _field("chanelIdx", "out_is1VpRdAddrNext_0_chanelIdx", 3),
        },
    ))

    channels.append(_channel(
        "vp_wakeup", OUT, _WAKE, {
            "wen": _field("wen", "out_vpWbM3Wakeup_wen", 1),
            "pdest": _field("pdest", "out_vpWbM3Wakeup_pdest", 7),
            "delay": _field("delay", "out_vpWbM3Wakeup_delay", 2),
        },
    ))

    channels.append(_channel(
        "ex0", OUT, _EX0, {
            "valid": _field("valid", "out_ex0_valid", 1),
            "ctrl_robIdx_flag": _field("ctrl_robIdx_flag", "out_ex0_bits_ctrl_robIdx_flag", 1),
            "ctrl_robIdx_value": _field("ctrl_robIdx_value", "out_ex0_bits_ctrl_robIdx_value", 8),
            "ctrl_robIdx_isFormer": _field("ctrl_robIdx_isFormer", "out_ex0_bits_ctrl_robIdx_isFormer", 1),
            "ctrl_uopIdx": _field("ctrl_uopIdx", "out_ex0_bits_ctrl_uopIdx", 3),
            "ctrl_fuType": _field("ctrl_fuType", "out_ex0_bits_ctrl_fuType", 32),
            "ctrl_opcode": _field("ctrl_opcode", "out_ex0_bits_ctrl_opcode", 12),
            "ctrl_latency": _field("ctrl_latency", "out_ex0_bits_ctrl_latency", 3),
            "ctrl_pdest": _field("ctrl_pdest", "out_ex0_bits_ctrl_pdest", 8),
            "ctrl_sqIdx_first_flag": _field("ctrl_sqIdx_first_flag", "out_ex0_bits_ctrl_sqIdx_first_flag", 1),
            "ctrl_sqIdx_second_flag": _field("ctrl_sqIdx_second_flag", "out_ex0_bits_ctrl_sqIdx_second_flag", 1),
            "ctrl_sqIdx_value": _field("ctrl_sqIdx_value", "out_ex0_bits_ctrl_sqIdx_value", 6),
            "ctrl_src12Rev": _field("ctrl_src12Rev", "out_ex0_bits_ctrl_src12Rev", 1),
            "data_src_0": _field("data_src_0", "out_ex0_bits_data_src_0", 128),
            "bypassCtrl_gpRen_0": _field("bypassCtrl_gpRen_0", "out_ex0_bits_bypassCtrl_gpRen_0", 1),
            "bypassCtrl_fpRen_0": _field("bypassCtrl_fpRen_0", "out_ex0_bits_bypassCtrl_fpRen_0", 1),
            "bypassCtrl_vpRen_0": _field("bypassCtrl_vpRen_0", "out_ex0_bits_bypassCtrl_vpRen_0", 1),
            "bypassCtrl_bypassSource_0_idx": _field(
                "bypassCtrl_bypassSource_0_idx", "out_ex0_bits_bypassCtrl_bypassSource_0_idx", 4),
            "bypassCtrl_bypassDelay_0": _field(
                "bypassCtrl_bypassDelay_0", "out_ex0_bits_bypassCtrl_bypassDelay_0", 2),
        },
    ))

    channels.append(_channel(
        "rob_wb", OUT, _WB_MON, {
            "valid": _field("valid", "out_robWbNext_valid", 1),
            "robIdx_flag": _field("robIdx_flag", "out_robWbNext_bits_robIdx_flag", 1),
            "robIdx_value": _field("robIdx_value", "out_robWbNext_bits_robIdx_value", 8),
            "robIdx_isFormer": _field("robIdx_isFormer", "out_robWbNext_bits_robIdx_isFormer", 1),
        },
    ))
    channels.append(_channel(
        "sq_wb", OUT, _WB_MON, {
            "valid": _field("valid", "out_sqWbNext_valid", 1),
            "fuType": _field("fuType", "out_sqWbNext_bits_fuType", 32),
            "fuOpType": _field("fuOpType", "out_sqWbNext_bits_fuOpType", 12),
            "data": _field("data", "out_sqWbNext_bits_data", 128),
            "sqIdx_first_flag": _field("sqIdx_first_flag", "out_sqWbNext_bits_sqIdx_first_flag", 1),
            "sqIdx_second_flag": _field("sqIdx_second_flag", "out_sqWbNext_bits_sqIdx_second_flag", 1),
            "sqIdx_value": _field("sqIdx_value", "out_sqWbNext_bits_sqIdx_value", 6),
        },
    ))

    return tuple(channels)


CHANNELS = _build_channels()
CHANNELS_BY_NAME = MappingProxyType({channel.name: channel for channel in CHANNELS})
INPUT_CHANNELS = tuple(channel for channel in CHANNELS if channel.direction == IN)
OUTPUT_CHANNELS = tuple(channel for channel in CHANNELS if channel.direction == OUT)


def _signal_width(pin) -> int:
    """Exported width with the native convention that a single bit reports 0."""

    width = int(pin.W())
    return 1 if width == 0 else width


def _actual_ports(dut) -> dict[str, tuple[str, int]]:
    """Return ``port -> (direction, width)`` for every exported native pin."""

    ports: dict[str, tuple[str, int]] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        value = getattr(dut, name, None)
        if not isinstance(value, xsp.XData):
            continue
        direction = OUT if value.IsOutIO() else IN
        ports[name] = (direction, _signal_width(value))
    return ports


def claimed_ports() -> dict[str, tuple[ChannelSpec, PortField]]:
    """Static map ``port -> (channel, field)`` from the channel declarations."""

    claimed: dict[str, tuple[ChannelSpec, PortField]] = {}
    for channel in CHANNELS:
        for field in channel.fields.values():
            if field.port in claimed:
                previous = claimed[field.port][0].name
                raise DuplicateClaimError(
                    f"port {field.port!r} is claimed twice (channel {previous!r} and {channel.name!r}); "
                    "each DUT port must have exactly one owner"
                )
            claimed[field.port] = (channel, field)
    return claimed


def validate_channel(dut, channel: ChannelSpec, actual=None) -> None:
    """Validate presence, direction and width for one channel on a real DUT."""

    if actual is None:
        actual = _actual_ports(dut)
    for field in channel.fields.values():
        if field.port not in actual:
            raise MissingPortError(
                f"channel {channel.name!r} field {field.field!r} references missing "
                f"port {field.port!r}"
            )
        actual_direction, actual_width = actual[field.port]
        if actual_direction != channel.direction:
            raise DirectionMismatchError(
                f"channel {channel.name!r} declares {field.port!r} as {channel.direction!r} "
                f"but the DUT exports it as {actual_direction!r}"
            )
        if field.width != actual_width:
            raise WidthMismatchError(
                f"channel {channel.name!r} field {field.field!r} ({field.port!r}) declares "
                f"width {field.width} but the DUT exports width {actual_width}"
            )


def validate_port_contract(dut) -> dict[str, tuple[ChannelSpec, PortField]]:
    """Validate presence, width, direction and unique ownership on a real DUT.

    Raises a :class:`BundleContractError` subclass on the first violation.  A
    missing field is never zero-extended; an unowned exported port is not
    silently ignored.
    """

    claimed = claimed_ports()
    actual = _actual_ports(dut)

    missing = sorted(set(claimed) - set(actual))
    if missing:
        raise MissingPortError(
            f"declared ports are absent from the exported DUT: {missing}"
        )

    unbound = sorted(set(actual) - set(claimed))
    if unbound:
        raise UnboundPortError(
            f"exported DUT ports without a single owning channel: {unbound}"
        )

    for channel in CHANNELS:
        validate_channel(dut, channel, actual=actual)
    return claimed


def bind_channel(dut, channel: ChannelSpec) -> Bundle:
    """Bind one channel to the real DUT as a Toffee :class:`Bundle`."""

    schema = {field.field: Field(field.port, field.width) for field in channel.fields.values()}
    return Bundle.bind(dut, schema, path=f"issuepipevstd1.{channel.name}")


class PortOwnership:
    """Runtime ownership ledger that rejects conflicting driver/monitor claims."""

    def __init__(self) -> None:
        self._owners: dict[str, str] = {}

    def claim(self, owner: str, ports) -> None:
        conflicts = sorted(port for port in ports if port in self._owners and self._owners[port] != owner)
        if conflicts:
            raise ClaimConflictError(
                f"owner {owner!r} requested ports already owned elsewhere: {conflicts}"
            )
        for port in ports:
            self._owners[port] = owner

    def owner_of(self, port: str):
        return self._owners.get(port)


class IssuePipeVstd_1Bundles:
    """Validated input/output bundles for one real IssuePipeVstd_1 instance."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.contract = validate_port_contract(dut)
        self.ownership = PortOwnership()
        for channel in CHANNELS:
            self.ownership.claim(f"{channel.owner}:{channel.name}", channel.ports)
        self.inputs = MappingProxyType({
            channel.name: bind_channel(dut, channel) for channel in INPUT_CHANNELS
        })
        self.outputs = MappingProxyType({
            channel.name: bind_channel(dut, channel) for channel in OUTPUT_CHANNELS
        })

    def __getitem__(self, name: str) -> Bundle:
        if name in self.inputs:
            return self.inputs[name]
        return self.outputs[name]

    @property
    def input_names(self):
        return tuple(self.inputs)

    @property
    def output_names(self):
        return tuple(self.outputs)
