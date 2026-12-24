"""Port-channel bundle for ``IssuePipeFaluFmulFdiv``.

This module owns the mapping between the DUT's *real exported pins* and the
logical channels the environment drives / observes.  It is the single place
that knows the physical port names; tests and the transaction API operate on
the logical names exposed here.

Contract enforced for every channel against the live native ``DUT`` instance:

* **field presence** - a declared logical field must resolve to an existing
  pin on the DUT; a missing pin raises :class:`BundleContractError` instead of
  being silently created or zero-filled;
* **direction** - an input channel may only bind ``IsInIO()`` pins and an
  output channel only ``IsOutIO()`` pins; a swapped claim raises;
* **width** - each declared width is compared with the live pin width
  (``max(1, W())``); a mismatch raises instead of reinterpreting bits;
* **ownership** - every physical pin is claimed by exactly one logical field.
  A duplicate claim raises, and every discovered pin must be owned (the
  channel set below covers all 235 exported pins) so nothing is dropped
  silently.

The declared widths / directions come from the frozen design specification
(``docs/spec/design/IssuePipeFaluFmulFdiv.md``) and the DUT I/O appendix, not
from reading the live output.  The live DUT is only the structural oracle for
"does this pin exist, what direction, how wide".

This stage only builds and validates the port surface; it does not drive the
DUT, reset it, compare results, or claim any functional behavior.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator, Mapping

from toffee import Bundle, Field

DUT = "IssuePipeFaluFmulFdiv"

INPUT = "input"
OUTPUT = "output"


class BundleContractError(RuntimeError):
    """Raised when a declared channel disagrees with the real DUT port surface."""


@dataclass(frozen=True)
class PortSpec:
    """One physical DUT pin plus its declared direction and width."""

    name: str
    direction: str
    width: int

    def __post_init__(self) -> None:
        if self.direction not in (INPUT, OUTPUT):
            raise ValueError(f"invalid direction for {self.name}: {self.direction!r}")
        if self.width <= 0:
            raise ValueError(f"invalid width for {self.name}: {self.width}")


def _p(name: str, direction: str, width: int = 1) -> PortSpec:
    # ``xsp.XData(0, ...)`` encodes a 1-bit pin; normalise 0 to 1.
    return PortSpec(name, direction, max(1, int(width)))


def _vec7(physical_prefix: str, direction: str, width: int = 64) -> dict[str, PortSpec]:
    return {
        f"lane{i}": _p(f"{physical_prefix}_{i}", direction, width)
        for i in range(7)
    }


# ---------------------------------------------------------------------------
# Input channels (driven by the environment).
# ---------------------------------------------------------------------------

CLOCK_RESET: Mapping[str, PortSpec] = {
    "clock": _p("clock", INPUT, 1),
    "reset": _p("reset", INPUT, 1),
}

FLUSH: Mapping[str, Any] = {
    "valid": _p("in_flush_valid", INPUT, 1),
    "bits": {
        "ftqIdx_flag": _p("in_flush_bits_ftqIdx_flag", INPUT, 1),
        "ftqIdx_value": _p("in_flush_bits_ftqIdx_value", INPUT, 6),
        "canTrain": _p("in_flush_bits_canTrain", INPUT, 1),
        "pc": _p("in_flush_bits_pc", INPUT, 51),
        "taken": _p("in_flush_bits_taken", INPUT, 1),
        "ftqOffset": _p("in_flush_bits_ftqOffset", INPUT, 5),
        "isRVC": _p("in_flush_bits_isRVC", INPUT, 1),
        "attribute_branchType": _p("in_flush_bits_attribute_branchType", INPUT, 2),
        "attribute_rasAction": _p("in_flush_bits_attribute_rasAction", INPUT, 2),
        "target": _p("in_flush_bits_target", INPUT, 51),
        "level": _p("in_flush_bits_level", INPUT, 1),
        "backendIGPF": _p("in_flush_bits_backendIGPF", INPUT, 1),
        "backendIPF": _p("in_flush_bits_backendIPF", INPUT, 1),
        "backendIAF": _p("in_flush_bits_backendIAF", INPUT, 1),
        "robIdx_flag": _p("in_flush_bits_robIdx_flag", INPUT, 1),
        "robIdx_value": _p("in_flush_bits_robIdx_value", INPUT, 8),
        "robIdx_isFormer": _p("in_flush_bits_robIdx_isFormer", INPUT, 1),
        "interrupt": _p("in_flush_bits_interrupt", INPUT, 1),
        "isMisPred": _p("in_flush_bits_isMisPred", INPUT, 1),
        "isFromLoad": _p("in_flush_bits_isFromLoad", INPUT, 1),
        "fullTarget": _p("in_flush_bits_fullTarget", INPUT, 64),
        "satpFlush": _p("in_flush_bits_satpFlush", INPUT, 1),
        "stFtqIdx_flag": _p("in_flush_bits_stFtqIdx_flag", INPUT, 1),
        "stFtqIdx_value": _p("in_flush_bits_stFtqIdx_value", INPUT, 6),
        "stFtqOffset": _p("in_flush_bits_stFtqOffset", INPUT, 5),
        "stIsRVC": _p("in_flush_bits_stIsRVC", INPUT, 1),
        "debugIsCtrl": _p("in_flush_bits_debugIsCtrl", INPUT, 1),
        "debugIsMemVio": _p("in_flush_bits_debugIsMemVio", INPUT, 1),
    },
}

ISSUE0_REQ: Mapping[str, Any] = {
    "valid": _p("in_is0Next_valid", INPUT, 1),
    "bits": {
        "fuType": _p("in_is0Next_bits_fuType", INPUT, 32),
        "opcode": _p("in_is0Next_bits_opcode", INPUT, 12),
        "robIdx_flag": _p("in_is0Next_bits_robIdx_flag", INPUT, 1),
        "robIdx_value": _p("in_is0Next_bits_robIdx_value", INPUT, 8),
        "robIdx_isFormer": _p("in_is0Next_bits_robIdx_isFormer", INPUT, 1),
        "chanelIdx": _p("in_is0Next_bits_chanelIdx", INPUT, 3),
        "uopIdx": _p("in_is0Next_bits_uopIdx", INPUT, 3),
        "gpRen": {
            "ren0": _p("in_is0Next_bits_gpRen_0", INPUT, 1),
            "ren1": _p("in_is0Next_bits_gpRen_1", INPUT, 1),
            "ren2": _p("in_is0Next_bits_gpRen_2", INPUT, 1),
        },
        "fpRen": {
            "ren0": _p("in_is0Next_bits_fpRen_0", INPUT, 1),
            "ren1": _p("in_is0Next_bits_fpRen_1", INPUT, 1),
            "ren2": _p("in_is0Next_bits_fpRen_2", INPUT, 1),
        },
        "vpRen": {
            "ren0": _p("in_is0Next_bits_vpRen_0", INPUT, 1),
            "ren1": _p("in_is0Next_bits_vpRen_1", INPUT, 1),
            "ren2": _p("in_is0Next_bits_vpRen_2", INPUT, 1),
        },
        "psrc": {
            "src0": _p("in_is0Next_bits_psrc_0", INPUT, 8),
            "src1": _p("in_is0Next_bits_psrc_1", INPUT, 8),
            "src2": _p("in_is0Next_bits_psrc_2", INPUT, 8),
        },
        "bypassDelay": {
            "delay0": _p("in_is0Next_bits_bypassDelay_0", INPUT, 2),
            "delay1": _p("in_is0Next_bits_bypassDelay_1", INPUT, 2),
            "delay2": _p("in_is0Next_bits_bypassDelay_2", INPUT, 2),
        },
        "bypassSource": {
            "source0_idx": _p("in_is0Next_bits_bypassSource_0_idx", INPUT, 4),
            "source1_idx": _p("in_is0Next_bits_bypassSource_1_idx", INPUT, 4),
            "source2_idx": _p("in_is0Next_bits_bypassSource_2_idx", INPUT, 4),
        },
        "fmaSrc3Wait": _p("in_is0Next_bits_fmaSrc3Wait", INPUT, 2),
        "fmaSrc3LoadM4": _p("in_is0Next_bits_fmaSrc3LoadM4", INPUT, 1),
        "gpWen": _p("in_is0Next_bits_gpWen", INPUT, 1),
        "fpWen": _p("in_is0Next_bits_fpWen", INPUT, 1),
        "vpWen": _p("in_is0Next_bits_vpWen", INPUT, 1),
        "pdest": _p("in_is0Next_bits_pdest", INPUT, 8),
        "v0Wen": _p("in_is0Next_bits_v0Wen", INPUT, 1),
        "vlWen": _p("in_is0Next_bits_vlWen", INPUT, 1),
        "fflagsWen": _p("in_is0Next_bits_fflagsWen", INPUT, 1),
        "latency": _p("in_is0Next_bits_latency", INPUT, 3),
        "src12Rev": _p("in_is0Next_bits_src12Rev", INPUT, 1),
        "frm": _p("in_is0Next_bits_frm", INPUT, 3),
        "loadDependency": {
            f"dep{i}_{j}": _p(f"in_is0Next_bits_loadDependency_{i}_{j}", INPUT, 2)
            for i in range(3)
            for j in range(3)
        },
    },
}

ISSUE0_FAIL: Mapping[str, PortSpec] = {
    "in_is0RdFail": _p("in_is0RdFail", INPUT, 1),
}

LD_CANCEL: Mapping[str, PortSpec] = {
    f"lane{lane}_{kind}": _p(f"in_ldCancel_{lane}_{kind}", INPUT, 1)
    for lane in range(3)
    for kind in ("ld1Cancel", "ld2Cancel")
}

EX0_RESP_FAIL_LAT1: Mapping[str, PortSpec] = {
    f"lane{i}": _p(f"in_ex0RespFailLat1_{i}", INPUT, 1) for i in range(4)
}

FP_WB_M2_VEC: Mapping[str, Any] = {
    f"lane{i}": {
        "wen": _p(f"in_fpWbM2Vec_{i}_wen", INPUT, 1),
        "pdest": _p(f"in_fpWbM2Vec_{i}_pdest", INPUT, 8),
        "loadDependency_0": _p(f"in_fpWbM2Vec_{i}_loadDependency_0", INPUT, 2),
        "loadDependency_1": _p(f"in_fpWbM2Vec_{i}_loadDependency_1", INPUT, 2),
        "loadDependency_2": _p(f"in_fpWbM2Vec_{i}_loadDependency_2", INPUT, 2),
    }
    for i in range(7)
}

FP_RD_DATA: Mapping[str, PortSpec] = {
    f"lane{i}": _p(f"in_is1FpRdDataNext_{i}_data", INPUT, 64) for i in range(3)
}

FP_WB0_NEXT: Mapping[str, PortSpec] = _vec7("in_fpWb0Next", INPUT, 64)
FP_WB0: Mapping[str, PortSpec] = _vec7("in_fpWb0", INPUT, 64)

FRM: Mapping[str, PortSpec] = {"in_frm": _p("in_frm", INPUT, 3)}
BUSY_TABLE_EMPTY: Mapping[str, PortSpec] = {
    "in_busyTableEmpty": _p("in_busyTableEmpty", INPUT, 1)
}

# ---------------------------------------------------------------------------
# Output channels (observed by the environment).
# ---------------------------------------------------------------------------

RESPONSE: Mapping[str, Any] = {
    "is0": {
        "fail": _p("out_is0Resp_fail", OUTPUT, 1),
        "success": _p("out_is0Resp_success", OUTPUT, 1),
        "srcCancel_0": _p("out_is0Resp_srcCancel_0", OUTPUT, 1),
        "srcCancel_1": _p("out_is0Resp_srcCancel_1", OUTPUT, 1),
        "srcCancel_2": _p("out_is0Resp_srcCancel_2", OUTPUT, 1),
    },
    "is1": {
        "fail": _p("out_is1Resp_fail", OUTPUT, 1),
        "success": _p("out_is1Resp_success", OUTPUT, 1),
        "srcCancel_0": _p("out_is1Resp_srcCancel_0", OUTPUT, 1),
        "srcCancel_1": _p("out_is1Resp_srcCancel_1", OUTPUT, 1),
        "srcCancel_2": _p("out_is1Resp_srcCancel_2", OUTPUT, 1),
    },
    "ex0": {
        "fail": _p("out_ex0Resp_fail", OUTPUT, 1),
        "success": _p("out_ex0Resp_success", OUTPUT, 1),
        "srcCancel_0": _p("out_ex0Resp_srcCancel_0", OUTPUT, 1),
        "srcCancel_1": _p("out_ex0Resp_srcCancel_1", OUTPUT, 1),
        "srcCancel_2": _p("out_ex0Resp_srcCancel_2", OUTPUT, 1),
    },
    "ex1": {
        "fail": _p("out_ex1Resp_fail", OUTPUT, 1),
        "success": _p("out_ex1Resp_success", OUTPUT, 1),
        "srcCancel_0": _p("out_ex1Resp_srcCancel_0", OUTPUT, 1),
        "srcCancel_1": _p("out_ex1Resp_srcCancel_1", OUTPUT, 1),
        "srcCancel_2": _p("out_ex1Resp_srcCancel_2", OUTPUT, 1),
    },
    "failLat1Next": _p("out_ex0RespFailLat1Next", OUTPUT, 1),
}

RD_ADDR: Mapping[str, Any] = {
    f"ch{i}": {
        "ren": _p(f"out_is0FpRdAddr_{i}_ren", OUTPUT, 1),
        "addr": _p(f"out_is0FpRdAddr_{i}_addr", OUTPUT, 8),
        "robIdx_flag": _p(f"out_is0FpRdAddr_{i}_robIdx_flag", OUTPUT, 1),
        "robIdx_value": _p(f"out_is0FpRdAddr_{i}_robIdx_value", OUTPUT, 8),
        "robIdx_isFormer": _p(f"out_is0FpRdAddr_{i}_robIdx_isFormer", OUTPUT, 1),
        "chanelIdx": _p(f"out_is0FpRdAddr_{i}_chanelIdx", OUTPUT, 3),
    }
    for i in range(3)
}

WAKEUP: Mapping[str, Any] = {
    "m2": {
        "wen": _p("out_fpWbM2Wakeup_wen", OUTPUT, 1),
        "pdest": _p("out_fpWbM2Wakeup_pdest", OUTPUT, 8),
        "loadDependency_0": _p("out_fpWbM2Wakeup_loadDependency_0", OUTPUT, 2),
        "loadDependency_1": _p("out_fpWbM2Wakeup_loadDependency_1", OUTPUT, 2),
        "loadDependency_2": _p("out_fpWbM2Wakeup_loadDependency_2", OUTPUT, 2),
    },
    "m4": {
        "wen": _p("out_fpWbM4Wakeup_wen", OUTPUT, 1),
        "pdest": _p("out_fpWbM4Wakeup_pdest", OUTPUT, 8),
        "isLoad": _p("out_fpWbM4Wakeup_isLoad", OUTPUT, 1),
    },
    "is1Lat": _p("out_fpWbM2WakeupIs1Lat", OUTPUT, 1),
}

EX0_OBSERVE: Mapping[str, Any] = {
    "valid": _p("out_ex0_valid", OUTPUT, 1),
    "ctrl": {
        "robIdx_flag": _p("out_ex0_bits_ctrl_robIdx_flag", OUTPUT, 1),
        "robIdx_value": _p("out_ex0_bits_ctrl_robIdx_value", OUTPUT, 8),
        "robIdx_isFormer": _p("out_ex0_bits_ctrl_robIdx_isFormer", OUTPUT, 1),
        "uopIdx": _p("out_ex0_bits_ctrl_uopIdx", OUTPUT, 3),
        "fuType": _p("out_ex0_bits_ctrl_fuType", OUTPUT, 32),
        "opcode": _p("out_ex0_bits_ctrl_opcode", OUTPUT, 12),
        "latency": _p("out_ex0_bits_ctrl_latency", OUTPUT, 3),
        "fpWen": _p("out_ex0_bits_ctrl_fpWen", OUTPUT, 1),
        "pdest": _p("out_ex0_bits_ctrl_pdest", OUTPUT, 8),
        "fflagsWen": _p("out_ex0_bits_ctrl_fflagsWen", OUTPUT, 1),
        "frm": _p("out_ex0_bits_ctrl_frm", OUTPUT, 3),
        "src12Rev": _p("out_ex0_bits_ctrl_src12Rev", OUTPUT, 1),
    },
    "data": {
        "src_0": _p("out_ex0_bits_data_src_0", OUTPUT, 64),
        "src_1": _p("out_ex0_bits_data_src_1", OUTPUT, 64),
        "src_2": _p("out_ex0_bits_data_src_2", OUTPUT, 64),
    },
    "bypassCtrl": {
        "gpRen_0": _p("out_ex0_bits_bypassCtrl_gpRen_0", OUTPUT, 1),
        "gpRen_1": _p("out_ex0_bits_bypassCtrl_gpRen_1", OUTPUT, 1),
        "gpRen_2": _p("out_ex0_bits_bypassCtrl_gpRen_2", OUTPUT, 1),
        "fpRen_0": _p("out_ex0_bits_bypassCtrl_fpRen_0", OUTPUT, 1),
        "fpRen_1": _p("out_ex0_bits_bypassCtrl_fpRen_1", OUTPUT, 1),
        "fpRen_2": _p("out_ex0_bits_bypassCtrl_fpRen_2", OUTPUT, 1),
        "vpRen_0": _p("out_ex0_bits_bypassCtrl_vpRen_0", OUTPUT, 1),
        "vpRen_1": _p("out_ex0_bits_bypassCtrl_vpRen_1", OUTPUT, 1),
        "vpRen_2": _p("out_ex0_bits_bypassCtrl_vpRen_2", OUTPUT, 1),
        "bypassSource_0_idx": _p("out_ex0_bits_bypassCtrl_bypassSource_0_idx", OUTPUT, 4),
        "bypassSource_1_idx": _p("out_ex0_bits_bypassCtrl_bypassSource_1_idx", OUTPUT, 4),
        "bypassSource_2_idx": _p("out_ex0_bits_bypassCtrl_bypassSource_2_idx", OUTPUT, 4),
        "bypassDelay_0": _p("out_ex0_bits_bypassCtrl_bypassDelay_0", OUTPUT, 2),
        "bypassDelay_1": _p("out_ex0_bits_bypassCtrl_bypassDelay_1", OUTPUT, 2),
        "bypassDelay_2": _p("out_ex0_bits_bypassCtrl_bypassDelay_2", OUTPUT, 2),
        "fmaSrc3Wait": _p("out_ex0_bits_bypassCtrl_fmaSrc3Wait", OUTPUT, 2),
        "fmaSrc3LoadM4": _p("out_ex0_bits_bypassCtrl_fmaSrc3LoadM4", OUTPUT, 1),
    },
}

FU_LAT: Mapping[str, Any] = {
    "valid": _p("out_outFuLat_0_valid", OUTPUT, 1),
    "bits": _p("out_outFuLat_0_bits", OUTPUT, 5),
}

WB: Mapping[str, Any] = {
    "fp": {
        "wen": _p("out_fpWbNext_wen", OUTPUT, 1),
        "pdest": _p("out_fpWbNext_pdest", OUTPUT, 8),
        "data": _p("out_fpWbNext_data", OUTPUT, 64),
    },
    "rob": {
        "valid": _p("out_robWbNext_valid", OUTPUT, 1),
        "robIdx_flag": _p("out_robWbNext_bits_robIdx_flag", OUTPUT, 1),
        "robIdx_value": _p("out_robWbNext_bits_robIdx_value", OUTPUT, 8),
        "robIdx_isFormer": _p("out_robWbNext_bits_robIdx_isFormer", OUTPUT, 1),
        "fflags": _p("out_robWbNext_bits_fflags", OUTPUT, 5),
    },
}


PORT_CHANNELS: Mapping[str, Mapping[str, Any]] = {
    "clock_reset": CLOCK_RESET,
    "flush": FLUSH,
    "issue0_req": ISSUE0_REQ,
    "issue0_fail": ISSUE0_FAIL,
    "ld_cancel": LD_CANCEL,
    "ex0_resp_fail_lat1": EX0_RESP_FAIL_LAT1,
    "fp_wb_m2_vec": FP_WB_M2_VEC,
    "fp_rd_data": FP_RD_DATA,
    "fp_wb0_next": FP_WB0_NEXT,
    "fp_wb0": FP_WB0,
    "frm": FRM,
    "busy_table_empty": BUSY_TABLE_EMPTY,
    "response": RESPONSE,
    "rd_addr": RD_ADDR,
    "wakeup": WAKEUP,
    "ex0_observe": EX0_OBSERVE,
    "fu_lat": FU_LAT,
    "wb": WB,
}

EXPECTED_PORT_COUNT = 234


def iter_specs(schema: Mapping[str, Any], prefix: str = "") -> Iterator[tuple[str, PortSpec]]:
    """Yield ``(logical_path, PortSpec)`` for every leaf of a channel schema."""

    for key, value in schema.items():
        path = f"{prefix}{key}"
        if isinstance(value, PortSpec):
            yield path, value
        elif isinstance(value, Mapping):
            yield from iter_specs(value, f"{path}.")
        else:
            raise TypeError(f"{path} must be a PortSpec or nested mapping, got {value!r}")


def _to_fields(schema: Mapping[str, Any]) -> dict[str, Any]:
    return {
        key: (_to_fields(value) if isinstance(value, Mapping) else Field(value.name, width=value.width))
        for key, value in schema.items()
    }


def _is_live_pin(value: Any) -> bool:
    return all(callable(getattr(value, attr, None)) for attr in ("IsInIO", "IsOutIO", "W"))


def discover_ports(dut: Any) -> dict[str, Any]:
    """Return ``{pin_name: live_signal}`` for every exported pin of ``dut``."""

    pins: dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("__"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:  # noqa: BLE001 - introspection must not abort discovery
            continue
        if _is_live_pin(value):
            pins[name] = value
    return pins


def _live_pin(dut: Any, pin: str) -> Any:
    if not hasattr(dut, pin):
        raise BundleContractError(f"declared field {pin!r} is missing on the real DUT")
    signal = getattr(dut, pin)
    if not _is_live_pin(signal):
        raise BundleContractError(f"declared field {pin!r} is not a live DUT pin")
    return signal


def _live_width(signal: Any) -> int:
    return max(1, int(signal.W()))


def validate_channel(dut: Any, channel: str, schema: Mapping[str, Any]) -> None:
    """Validate one channel's fields, directions and widths against the DUT."""

    for logical_path, spec in iter_specs(schema):
        signal = _live_pin(dut, spec.name)
        is_input = bool(signal.IsInIO())
        is_output = bool(signal.IsOutIO())
        if spec.direction == INPUT and not is_input:
            raise BundleContractError(
                f"{channel}.{logical_path}: {spec.name} is declared input but the pin is not an input"
            )
        if spec.direction == OUTPUT and not is_output:
            raise BundleContractError(
                f"{channel}.{logical_path}: {spec.name} is declared output but the pin is not an output"
            )
        actual = _live_width(signal)
        if actual != spec.width:
            raise BundleContractError(
                f"{channel}.{logical_path}: {spec.name} width mismatch "
                f"declared={spec.width} actual={actual}"
            )


def collect_claims(channels: Mapping[str, Mapping[str, Any]]) -> dict[str, str]:
    """Return ``{physical_pin: owner}`` or raise on a duplicate claim."""

    claims: dict[str, str] = {}
    for channel, schema in channels.items():
        for logical_path, spec in iter_specs(schema):
            owner = f"{channel}.{logical_path}"
            previous = claims.get(spec.name)
            if previous is not None:
                raise BundleContractError(
                    f"claim conflict on {spec.name}: owned by {previous} and {owner}"
                )
            claims[spec.name] = owner
    return claims


def validate_port_surface(dut: Any, channels: Mapping[str, Mapping[str, Any]] = PORT_CHANNELS) -> dict[str, str]:
    """Validate the whole declared surface against the real DUT.

    Checks every channel, verifies exactly one owner per pin, confirms no
    phantom pins, and requires every discovered pin to be owned so nothing is
    dropped without a declaration.
    """

    live = discover_ports(dut)
    if len(live) != EXPECTED_PORT_COUNT:
        raise BundleContractError(
            f"expected {EXPECTED_PORT_COUNT} exported pins, discovered {len(live)}"
        )
    claims = collect_claims(channels)
    for channel, schema in channels.items():
        validate_channel(dut, channel, schema)

    phantom = sorted(set(claims) - set(live))
    if phantom:
        raise BundleContractError(f"declared pins not exported by the DUT: {phantom}")
    unowned = sorted(set(live) - set(claims))
    if unowned:
        raise BundleContractError(f"exported pins with no owning channel: {unowned}")
    return claims


class DutPorts:
    """Bound logical channels for one live DUT instance."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.claims = validate_port_surface(dut)
        self.root: Bundle = Bundle.bind(
            dut, _to_fields(PORT_CHANNELS), path=DUT
        )
        self.channels: dict[str, Bundle] = {
            name: self.root[name] for name in PORT_CHANNELS
        }

    def sample(self) -> Any:
        """Return one immutable snapshot of every owned channel at this instant."""

        return self.root.sample()

    def __getitem__(self, channel: str) -> Bundle:
        return self.channels[channel]

    def __getattr__(self, channel: str) -> Bundle:
        try:
            return self.__dict__["channels"][channel]
        except KeyError as error:
            raise AttributeError(channel) from error

    def logical(self, channel: str, logical_path: str) -> Any:
        """Return a bound leaf by ``channel`` and dotted ``logical_path``."""

        node: Any = self.channels[channel]
        for part in logical_path.split("."):
            node = node[part]
        return node


__all__ = [
    "BundleContractError",
    "DutPorts",
    "EXPECTED_PORT_COUNT",
    "INPUT",
    "OUTPUT",
    "PORT_CHANNELS",
    "PortSpec",
    "collect_claims",
    "discover_ports",
    "iter_specs",
    "validate_channel",
    "validate_port_surface",
]
