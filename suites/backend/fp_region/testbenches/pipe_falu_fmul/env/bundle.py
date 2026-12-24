"""Port bundles for the IssuePipeFaluFmul native DUT.

This module binds the *actual exported ports* of the DUT (see
``dut/IssuePipeFaluFmul/IssuePipeFaluFmul_top.v``) into Toffee ``Bundle``
objects, one per channel, and enforces:

* every expected port exists on the native DUT (missing field -> error),
* every expected width matches the exported signal (no silent zero-pad),
* every port direction matches its real RTL direction, and
* each port has exactly one owner and is never bound into two channels
  (duplicate drive / claim conflict -> error).

The width/table below mirrors the RTL top-level declaration.  Port names that
exist in the RTL but are not part of a transactional channel (for example the
integer/vector passthrough fields carried inside the uop) are still bound in
the uop channel; nothing is merged away.

Only the ports actually exported by this build are mapped; there is no attempt
to add a synthetic interface or copy a shared DUT package.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Dict, Iterable, Mapping, Tuple

from toffee import Bundle
from toffee.data import Field, signal_width


class PortMappingError(RuntimeError):
    """Raised when the native port surface does not match the spec table."""


class PortOwnershipError(RuntimeError):
    """Raised on duplicate channel bindings or conflicting driver/monitor claims."""


def _build_input_widths() -> Dict[str, int]:
    widths: Dict[str, int] = {
        "clock": 1,
        "reset": 1,
        "in_flush_valid": 1,
        "in_flush_bits_ftqIdx_flag": 1,
        "in_flush_bits_ftqIdx_value": 6,
        "in_flush_bits_canTrain": 1,
        "in_flush_bits_pc": 51,
        "in_flush_bits_taken": 1,
        "in_flush_bits_ftqOffset": 5,
        "in_flush_bits_isRVC": 1,
        "in_flush_bits_attribute_branchType": 2,
        "in_flush_bits_attribute_rasAction": 2,
        "in_flush_bits_target": 51,
        "in_flush_bits_level": 1,
        "in_flush_bits_backendIGPF": 1,
        "in_flush_bits_backendIPF": 1,
        "in_flush_bits_backendIAF": 1,
        "in_flush_bits_robIdx_flag": 1,
        "in_flush_bits_robIdx_value": 8,
        "in_flush_bits_robIdx_isFormer": 1,
        "in_flush_bits_interrupt": 1,
        "in_flush_bits_isMisPred": 1,
        "in_flush_bits_isFromLoad": 1,
        "in_flush_bits_fullTarget": 64,
        "in_flush_bits_satpFlush": 1,
        "in_flush_bits_stFtqIdx_flag": 1,
        "in_flush_bits_stFtqIdx_value": 6,
        "in_flush_bits_stFtqOffset": 5,
        "in_flush_bits_stIsRVC": 1,
        "in_flush_bits_debugIsCtrl": 1,
        "in_flush_bits_debugIsMemVio": 1,
        "in_is0Next_valid": 1,
        "in_is0Next_bits_fuType": 32,
        "in_is0Next_bits_opcode": 12,
        "in_is0Next_bits_robIdx_flag": 1,
        "in_is0Next_bits_robIdx_value": 8,
        "in_is0Next_bits_robIdx_isFormer": 1,
        "in_is0Next_bits_chanelIdx": 3,
        "in_is0Next_bits_uopIdx": 3,
        "in_is0Next_bits_fmaSrc3Wait": 2,
        "in_is0Next_bits_fmaSrc3LoadM4": 1,
        "in_is0Next_bits_gpWen": 1,
        "in_is0Next_bits_fpWen": 1,
        "in_is0Next_bits_vpWen": 1,
        "in_is0Next_bits_pdest": 8,
        "in_is0Next_bits_v0Wen": 1,
        "in_is0Next_bits_vlWen": 1,
        "in_is0Next_bits_fflagsWen": 1,
        "in_is0Next_bits_latency": 3,
        "in_is0Next_bits_src12Rev": 1,
        "in_is0Next_bits_frm": 3,
        "in_is0RdFail": 1,
        "in_frm": 3,
    }
    for source in range(3):
        widths["in_is0Next_bits_gpRen_%d" % source] = 1
        widths["in_is0Next_bits_fpRen_%d" % source] = 1
        widths["in_is0Next_bits_vpRen_%d" % source] = 1
        widths["in_is0Next_bits_psrc_%d" % source] = 8
        widths["in_is0Next_bits_bypassDelay_%d" % source] = 2
        widths["in_is0Next_bits_bypassSource_%d_idx" % source] = 4
        widths["in_is1FpRdDataNext_%d_data" % source] = 64
    for slot in range(7):
        widths["in_fpWbM2Vec_%d_wen" % slot] = 1
        widths["in_fpWbM2Vec_%d_pdest" % slot] = 8
        widths["in_fpWb0Next_%d" % slot] = 64
        widths["in_fpWb0_%d" % slot] = 64
        for dependency in range(3):
            widths["in_fpWbM2Vec_%d_loadDependency_%d" % (slot, dependency)] = 2
    for branch in range(3):
        widths["in_ldCancel_%d_ld1Cancel" % branch] = 1
        widths["in_ldCancel_%d_ld2Cancel" % branch] = 1
        for dependency in range(3):
            widths["in_is0Next_bits_loadDependency_%d_%d" % (branch, dependency)] = 2
    for index in range(4):
        widths["in_ex0RespFailLat1_%d" % index] = 1
    return widths


def _build_output_widths() -> Dict[str, int]:
    widths: Dict[str, int] = {
        "out_ex0RespFailLat1Next": 1,
        "out_fpWbM2Wakeup_wen": 1,
        "out_fpWbM2Wakeup_pdest": 8,
        "out_fpWbM4Wakeup_wen": 1,
        "out_fpWbM4Wakeup_pdest": 8,
        "out_fpWbM4Wakeup_isLoad": 1,
        "out_fpWbM2WakeupIs1Lat": 1,
        "out_ex0_valid": 1,
        "out_ex0_bits_ctrl_robIdx_flag": 1,
        "out_ex0_bits_ctrl_robIdx_value": 8,
        "out_ex0_bits_ctrl_robIdx_isFormer": 1,
        "out_ex0_bits_ctrl_uopIdx": 3,
        "out_ex0_bits_ctrl_fuType": 32,
        "out_ex0_bits_ctrl_opcode": 12,
        "out_ex0_bits_ctrl_latency": 3,
        "out_ex0_bits_ctrl_fpWen": 1,
        "out_ex0_bits_ctrl_pdest": 8,
        "out_ex0_bits_ctrl_fflagsWen": 1,
        "out_ex0_bits_ctrl_frm": 3,
        "out_ex0_bits_ctrl_src12Rev": 1,
        "out_fpWbNext_wen": 1,
        "out_fpWbNext_pdest": 8,
        "out_fpWbNext_data": 64,
        "out_robWbNext_valid": 1,
        "out_robWbNext_bits_robIdx_flag": 1,
        "out_robWbNext_bits_robIdx_value": 8,
        "out_robWbNext_bits_robIdx_isFormer": 1,
        "out_robWbNext_bits_fflags": 5,
    }
    for stage in ("is0", "is1", "ex0", "ex1"):
        widths["out_%sResp_fail" % stage] = 1
        widths["out_%sResp_success" % stage] = 1
        for source in range(3):
            widths["out_%sResp_srcCancel_%d" % (stage, source)] = 1
    for source in range(3):
        widths["out_is0FpRdAddr_%d_ren" % source] = 1
        widths["out_is0FpRdAddr_%d_addr" % source] = 8
        widths["out_is0FpRdAddr_%d_robIdx_flag" % source] = 1
        widths["out_is0FpRdAddr_%d_robIdx_value" % source] = 8
        widths["out_is0FpRdAddr_%d_robIdx_isFormer" % source] = 1
        widths["out_is0FpRdAddr_%d_chanelIdx" % source] = 3
        widths["out_ex0_bits_data_src_%d" % source] = 64
        widths["out_ex0_bits_bypassCtrl_gpRen_%d" % source] = 1
        widths["out_ex0_bits_bypassCtrl_fpRen_%d" % source] = 1
        widths["out_ex0_bits_bypassCtrl_vpRen_%d" % source] = 1
        widths["out_ex0_bits_bypassCtrl_bypassSource_%d_idx" % source] = 4
        widths["out_ex0_bits_bypassCtrl_bypassDelay_%d" % source] = 2
    widths["out_ex0_bits_bypassCtrl_fmaSrc3Wait"] = 2
    widths["out_ex0_bits_bypassCtrl_fmaSrc3LoadM4"] = 1
    for dependency in range(3):
        widths["out_fpWbM2Wakeup_loadDependency_%d" % dependency] = 2
    return widths


INPUT_WIDTHS: Mapping[str, int] = MappingProxyType(_build_input_widths())
OUTPUT_WIDTHS: Mapping[str, int] = MappingProxyType(_build_output_widths())


def _channel_of_input(name: str) -> str:
    if name in ("clock", "reset"):
        return "control"
    if name.startswith("in_flush_"):
        return "flush"
    if name.startswith("in_is0Next_"):
        return "issue"
    return "side"


INPUT_CHANNELS: Mapping[str, Tuple[str, ...]] = MappingProxyType({
    channel: tuple(name for name in INPUT_WIDTHS if _channel_of_input(name) == channel)
    for channel in ("control", "flush", "issue", "side")
})


def _output_channel(name: str) -> str:
    if name.startswith("out_is0FpRdAddr_"):
        return "fpread"
    if name.startswith("out_fpWbM2Wakeup_") or name.startswith("out_fpWbM4Wakeup_") \
            or name == "out_fpWbM2WakeupIs1Lat":
        return "wakeup"
    if name.startswith("out_ex0_"):
        return "ex0"
    if name.startswith("out_fpWbNext_") or name.startswith("out_robWbNext_"):
        return "writeback"
    return "response"


OUTPUT_CHANNELS: Mapping[str, Tuple[str, ...]] = MappingProxyType({
    channel: tuple(name for name in OUTPUT_WIDTHS if _output_channel(name) == channel)
    for channel in ("response", "fpread", "wakeup", "ex0", "writeback")
})


class PortOwnership:
    """Track a single owner per physical port and reject duplicate claims."""

    def __init__(self, inputs: Iterable[str], outputs: Iterable[str]):
        self._inputs = set(inputs)
        self._outputs = set(outputs)
        self._owners: Dict[str, str] = {}

    def claim(self, owner: str, ports: Iterable[str]) -> None:
        for port in ports:
            previous = self._owners.get(port)
            if previous is not None:
                raise PortOwnershipError(
                    "port %r already owned by %r (duplicate claim by %r)"
                    % (port, previous, owner)
                )
            if port not in self._inputs and port not in self._outputs:
                raise PortOwnershipError("unknown port claimed: %r" % (port,))
            self._owners[port] = owner

    def owner(self, port: str):
        return self._owners.get(port)

    def unclaimed_inputs(self) -> Tuple[str, ...]:
        return tuple(p for p in self._inputs if p not in self._owners)

    def unclaimed_outputs(self) -> Tuple[str, ...]:
        return tuple(p for p in self._outputs if p not in self._owners)


def _direction(signal) -> str:
    io_type = getattr(signal, "mIOType", None)
    out_constant = getattr(signal, "Out", None)
    in_constant = getattr(signal, "In", None)
    if io_type is not None and out_constant is not None and io_type == out_constant:
        return "out"
    if io_type is not None and in_constant is not None and io_type == in_constant:
        return "in"
    return "unknown"


class BundleSet:
    """Named channel bundles plus their validated ownership registry."""

    def __init__(self, dut):
        self.dut = dut
        self.widths: Dict[str, int] = {**INPUT_WIDTHS, **OUTPUT_WIDTHS}
        self._validate_surface()
        self.channels: Dict[str, Bundle] = {}
        for channel, ports in INPUT_CHANNELS.items():
            self.channels[channel] = Bundle.bind(
                dut,
                {port: Field(port, self.widths[port]) for port in ports},
                path="inputs.%s" % channel,
            )
        for channel, ports in OUTPUT_CHANNELS.items():
            self.channels[channel] = Bundle.bind(
                dut,
                {port: Field(port, self.widths[port]) for port in ports},
                path="outputs.%s" % channel,
            )
        self.ownership = PortOwnership(INPUT_WIDTHS, OUTPUT_WIDTHS)
        self.ownership.claim("execution.clock", ["clock"])
        self.ownership.claim("env.reset", ["reset"])

    def _validate_surface(self) -> None:
        seen: Dict[str, str] = {}
        for channel, ports in list(INPUT_CHANNELS.items()) + list(OUTPUT_CHANNELS.items()):
            for port in ports:
                previous = seen.get(port)
                if previous is not None:
                    raise PortOwnershipError(
                        "port %r bound into both %r and %r" % (port, previous, channel)
                    )
                seen[port] = channel
                if not hasattr(self.dut, port):
                    raise PortMappingError(
                        "missing DUT port %r required by channel %r" % (port, channel)
                    )
                signal = getattr(self.dut, port)
                expected = "out" if port.startswith("out_") else "in"
                actual = _direction(signal)
                if actual != expected:
                    raise PortMappingError(
                        "direction mismatch for %r: expected %s, dut reports %s"
                        % (port, expected, actual)
                    )
                width = self.widths[port]
                actual_width = signal_width(signal)
                if actual_width != width:
                    raise PortMappingError(
                        "width mismatch for %r: spec=%d, dut=%d"
                        % (port, width, actual_width)
                    )

    def inputs(self, channel: str) -> Bundle:
        if channel not in INPUT_CHANNELS:
            raise PortMappingError("unknown input channel: %r" % (channel,))
        return self.channels[channel]

    def outputs(self, channel: str) -> Bundle:
        if channel not in OUTPUT_CHANNELS:
            raise PortMappingError("unknown output channel: %r" % (channel,))
        return self.channels[channel]

    def claim_driver(self, owner: str, channel: str) -> Bundle:
        self.ownership.claim(owner, INPUT_CHANNELS[channel])
        return self.inputs(channel)

    def claim_monitor(self, owner: str, channel: str) -> Bundle:
        self.ownership.claim(owner, OUTPUT_CHANNELS[channel])
        return self.outputs(channel)


def build_bundles(dut) -> BundleSet:
    """Bind and validate every transactional channel of the supplied DUT."""
    return BundleSet(dut)


__all__ = [
    "BundleSet",
    "INPUT_CHANNELS",
    "INPUT_WIDTHS",
    "OUTPUT_CHANNELS",
    "OUTPUT_WIDTHS",
    "PortMappingError",
    "PortOwnership",
    "PortOwnershipError",
    "build_bundles",
]
