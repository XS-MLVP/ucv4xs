"""Bundle port map and ownership for the IssuePipeVstd native DUT.

This module is the single source of truth that maps the DUT's logical channels
(``control``, ``control.flush``, ``issue.request``, ``issue.status``,
``vp.readData``, ``vp.wbM1``, ``vp.wb0``, ``vp.wb1``, ``gp.wb0``, ``fp.wb0`` and
the exported response/writeback channels) onto the *real* generated port names
of ``dut/IssuePipeVstd``.

Design rules (see ``guide_doc/ut_environment.md`` and the observation-precision
skill):

* A field is declared with an explicit width taken from
  ``docs/spec/design/IssuePipeVstd.md``; ``Field`` rejects any width drift.
* A field must resolve to a real ``XData`` leaf; a missing field raises instead
  of silently defaulting to zero.
* Every input channel leaf must be an input and every output channel leaf an
  output; direction mismatch raises.
* A physical leaf may be claimed by exactly one channel/field; a second claim
  (duplicate ownership) raises.
* Inputs with no reader in the RTL (``OPEN-UNUSED-01``: ``gp.wb0``/``fp.wb0``,
  ``is0WtFail``) are still mapped and explicitly driven; they are documented as
  out-of-domain instead of being dropped.

``Bundle.bind`` performs the width check; this module adds the direction and
cross-channel ownership checks that ``Bundle`` itself does not perform.
"""

from dataclasses import dataclass
from typing import Any, Dict, Iterator, Mapping, Tuple

import toffee.data as tdata
from toffee import Bundle, Field

__all__ = [
    "BundlePortError",
    "IN",
    "OUT",
    "INPUT_CHANNELS",
    "OUTPUT_CHANNELS",
    "CONTROL_CHANNELS",
    "OUT_OF_DOMAIN",
    "PORT_OWNERS",
    "IssuePipePortMap",
    "build_port_map",
]

IN = 0
OUT = 1

# Physical leaves whose direction is owned by infrastructure rather than a
# transaction driver.  ``clock`` is toggled by XCommClockBackend; ``reset`` is
# driven by the env reset API.
PORT_OWNERS = {
    "clock": "clock_backend",
    "reset": "reset_driver",
}

# Inputs mapped but with no RTL reader (source doc OPEN-UNUSED-01).  They are
# driven explicitly (documented constant) so the physical pin is never left at
# an unknown value; they are NOT functional-pass evidence.
OUT_OF_DOMAIN = {
    "in_is0WtFail": "OPEN-UNUSED-01: issue.status.is0WtFail has no RTL reader.",
    "in_gpWb0_0": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_gpWb0_1": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_gpWb0_2": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_gpWb0_3": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_gpWb0_4": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_gpWb0_5": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_gpWb0_6": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_gpWb0_7": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_gpWb0_8": "OPEN-UNUSED-01: gp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_fpWb0_0": "OPEN-UNUSED-01: fp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_fpWb0_1": "OPEN-UNUSED-01: fp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_fpWb0_2": "OPEN-UNUSED-01: fp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_fpWb0_3": "OPEN-UNUSED-01: fp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_fpWb0_4": "OPEN-UNUSED-01: fp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_fpWb0_5": "OPEN-UNUSED-01: fp.wb0 is not connected to VSTD0/BypassNetwork.",
    "in_fpWb0_6": "OPEN-UNUSED-01: fp.wb0 is not connected to VSTD0/BypassNetwork.",
}


class BundlePortError(ValueError):
    """Raised when the real exported ports and the declared schema disagree."""


def _f(source: str, width: int) -> Field:
    return Field(source, width)


CONTROL_CHANNELS: Dict[str, Dict[str, Field]] = {
    "control": {
        "clock": _f("clock", 1),
        "reset": _f("reset", 1),
    },
}

INPUT_CHANNELS: Dict[str, Dict[str, Any]] = {
    "flush": {
        "valid": _f("in_flush_valid", 1),
        "ftqIdx_flag": _f("in_flush_bits_ftqIdx_flag", 1),
        "ftqIdx_value": _f("in_flush_bits_ftqIdx_value", 6),
        "canTrain": _f("in_flush_bits_canTrain", 1),
        "pc": _f("in_flush_bits_pc", 51),
        "taken": _f("in_flush_bits_taken", 1),
        "ftqOffset": _f("in_flush_bits_ftqOffset", 5),
        "isRVC": _f("in_flush_bits_isRVC", 1),
        "attribute_branchType": _f("in_flush_bits_attribute_branchType", 2),
        "attribute_rasAction": _f("in_flush_bits_attribute_rasAction", 2),
        "target": _f("in_flush_bits_target", 51),
        "level": _f("in_flush_bits_level", 1),
        "backendIGPF": _f("in_flush_bits_backendIGPF", 1),
        "backendIPF": _f("in_flush_bits_backendIPF", 1),
        "backendIAF": _f("in_flush_bits_backendIAF", 1),
        "robIdx_flag": _f("in_flush_bits_robIdx_flag", 1),
        "robIdx_value": _f("in_flush_bits_robIdx_value", 8),
        "robIdx_isFormer": _f("in_flush_bits_robIdx_isFormer", 1),
        "interrupt": _f("in_flush_bits_interrupt", 1),
        "isMisPred": _f("in_flush_bits_isMisPred", 1),
        "isFromLoad": _f("in_flush_bits_isFromLoad", 1),
        "fullTarget": _f("in_flush_bits_fullTarget", 64),
        "satpFlush": _f("in_flush_bits_satpFlush", 1),
        "stFtqIdx_flag": _f("in_flush_bits_stFtqIdx_flag", 1),
        "stFtqIdx_value": _f("in_flush_bits_stFtqIdx_value", 6),
        "stFtqOffset": _f("in_flush_bits_stFtqOffset", 5),
        "stIsRVC": _f("in_flush_bits_stIsRVC", 1),
        "debugIsCtrl": _f("in_flush_bits_debugIsCtrl", 1),
        "debugIsMemVio": _f("in_flush_bits_debugIsMemVio", 1),
    },
    "issue_request": {
        "valid": _f("in_is0Next_valid", 1),
        "fuType": _f("in_is0Next_bits_fuType", 32),
        "opcode": _f("in_is0Next_bits_opcode", 12),
        "robIdx_flag": _f("in_is0Next_bits_robIdx_flag", 1),
        "robIdx_value": _f("in_is0Next_bits_robIdx_value", 8),
        "robIdx_isFormer": _f("in_is0Next_bits_robIdx_isFormer", 1),
        "chanelIdx": _f("in_is0Next_bits_chanelIdx", 3),
        "uopIdx": _f("in_is0Next_bits_uopIdx", 3),
        "gpRen": _f("in_is0Next_bits_gpRen_0", 1),
        "fpRen": _f("in_is0Next_bits_fpRen_0", 1),
        "vpRen": _f("in_is0Next_bits_vpRen_0", 1),
        "psrc": _f("in_is0Next_bits_psrc_0", 8),
        "bypassDelay": _f("in_is0Next_bits_bypassDelay_0", 2),
        "bypassSource_idx": _f("in_is0Next_bits_bypassSource_0_idx", 4),
        "gpWen": _f("in_is0Next_bits_gpWen", 1),
        "fpWen": _f("in_is0Next_bits_fpWen", 1),
        "vpWen": _f("in_is0Next_bits_vpWen", 1),
        "pdest": _f("in_is0Next_bits_pdest", 8),
        "v0Wen": _f("in_is0Next_bits_v0Wen", 1),
        "vlWen": _f("in_is0Next_bits_vlWen", 1),
        "latency": _f("in_is0Next_bits_latency", 3),
        "sqIdx_first_flag": _f("in_is0Next_bits_sqIdx_first_flag", 1),
        "sqIdx_second_flag": _f("in_is0Next_bits_sqIdx_second_flag", 1),
        "sqIdx_value": _f("in_is0Next_bits_sqIdx_value", 6),
        "src12Rev": _f("in_is0Next_bits_src12Rev", 1),
    },
    "issue_status": {
        "is0RdFail": _f("in_is0RdFail", 1),
        "is0WtFail": _f("in_is0WtFail", 1),
        "is0LdCancel": _f("in_is0LdCancel", 1),
    },
    "vp_read_data": {
        "data": _f("in_is2VpRdDataNext_0_data", 128),
    },
    "vp_wb_m1": {f"lane{i}": _f(f"in_vpWbM1_{i}", 128) for i in range(7)},
    "vp_wb0": {f"lane{i}": _f(f"in_vpWb0_{i}", 128) for i in range(7)},
    "vp_wb1": {f"lane{i}": _f(f"in_vpWb1_{i}", 128) for i in range(7)},
    "gp_wb0": {f"lane{i}": _f(f"in_gpWb0_{i}", 64) for i in range(9)},
    "fp_wb0": {f"lane{i}": _f(f"in_fpWb0_{i}", 64) for i in range(7)},
}

OUTPUT_CHANNELS: Dict[str, Dict[str, Any]] = {
    "resp_is0": {
        "fail": _f("out_is0Resp_fail", 1),
        "success": _f("out_is0Resp_success", 1),
    },
    "resp_is1": {
        "fail": _f("out_is1Resp_fail", 1),
        "success": _f("out_is1Resp_success", 1),
    },
    "vp_rd_addr": {
        "ren": _f("out_is1VpRdAddrNext_0_ren", 1),
        "addr": _f("out_is1VpRdAddrNext_0_addr", 7),
        "robIdx_flag": _f("out_is1VpRdAddrNext_0_robIdx_flag", 1),
        "robIdx_value": _f("out_is1VpRdAddrNext_0_robIdx_value", 8),
        "robIdx_isFormer": _f("out_is1VpRdAddrNext_0_robIdx_isFormer", 1),
        "chanelIdx": _f("out_is1VpRdAddrNext_0_chanelIdx", 3),
    },
    "vp_wakeup": {
        "wen": _f("out_vpWbM3Wakeup_wen", 1),
        "pdest": _f("out_vpWbM3Wakeup_pdest", 7),
        "delay": _f("out_vpWbM3Wakeup_delay", 2),
    },
    "ex0_uop": {
        "valid": _f("out_ex0_valid", 1),
        "ctrl_robIdx_flag": _f("out_ex0_bits_ctrl_robIdx_flag", 1),
        "ctrl_robIdx_value": _f("out_ex0_bits_ctrl_robIdx_value", 8),
        "ctrl_robIdx_isFormer": _f("out_ex0_bits_ctrl_robIdx_isFormer", 1),
        "ctrl_uopIdx": _f("out_ex0_bits_ctrl_uopIdx", 3),
        "ctrl_fuType": _f("out_ex0_bits_ctrl_fuType", 32),
        "ctrl_opcode": _f("out_ex0_bits_ctrl_opcode", 12),
        "ctrl_latency": _f("out_ex0_bits_ctrl_latency", 3),
        "ctrl_pdest": _f("out_ex0_bits_ctrl_pdest", 8),
        "ctrl_sqIdx_first_flag": _f("out_ex0_bits_ctrl_sqIdx_first_flag", 1),
        "ctrl_sqIdx_second_flag": _f("out_ex0_bits_ctrl_sqIdx_second_flag", 1),
        "ctrl_sqIdx_value": _f("out_ex0_bits_ctrl_sqIdx_value", 6),
        "ctrl_src12Rev": _f("out_ex0_bits_ctrl_src12Rev", 1),
        "data_src_0": _f("out_ex0_bits_data_src_0", 128),
        "bypassCtrl_gpRen_0": _f("out_ex0_bits_bypassCtrl_gpRen_0", 1),
        "bypassCtrl_fpRen_0": _f("out_ex0_bits_bypassCtrl_fpRen_0", 1),
        "bypassCtrl_vpRen_0": _f("out_ex0_bits_bypassCtrl_vpRen_0", 1),
        "bypassCtrl_bypassSource_0_idx": _f(
            "out_ex0_bits_bypassCtrl_bypassSource_0_idx", 4
        ),
        "bypassCtrl_bypassDelay_0": _f("out_ex0_bits_bypassCtrl_bypassDelay_0", 2),
    },
    "rob_wb": {
        "valid": _f("out_robWbNext_valid", 1),
        "robIdx_flag": _f("out_robWbNext_bits_robIdx_flag", 1),
        "robIdx_value": _f("out_robWbNext_bits_robIdx_value", 8),
        "robIdx_isFormer": _f("out_robWbNext_bits_robIdx_isFormer", 1),
    },
    "sq_wb": {
        "valid": _f("out_sqWbNext_valid", 1),
        "fuType": _f("out_sqWbNext_bits_fuType", 32),
        "fuOpType": _f("out_sqWbNext_bits_fuOpType", 12),
        "data": _f("out_sqWbNext_bits_data", 128),
        "sqIdx_first_flag": _f("out_sqWbNext_bits_sqIdx_first_flag", 1),
        "sqIdx_second_flag": _f("out_sqWbNext_bits_sqIdx_second_flag", 1),
        "sqIdx_value": _f("out_sqWbNext_bits_sqIdx_value", 6),
    },
}


def _flatten(schema: Mapping[str, Any], prefix: str = "") -> Iterator[Tuple[str, Field]]:
    for name, value in schema.items():
        path = f"{prefix}{name}"
        if isinstance(value, Mapping):
            yield from _flatten(value, f"{path}.")
        elif isinstance(value, Field):
            yield path, value
        else:  # pragma: no cover - schema programming error
            raise BundlePortError(f"invalid schema entry {path}: {value!r}")


def _is_xdata(value: Any) -> bool:
    return (
        type(value).__name__ == "XData"
        and hasattr(value, "mIOType")
        and callable(getattr(value, "W", None))
    )


def discover_leaf_attributes(dut: Any) -> Dict[str, Any]:
    """Return every real ``XData`` leaf exposed on the generated DUT."""
    found: Dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("__"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:  # noqa: BLE001 - generated properties may raise
            continue
        if _is_xdata(value):
            found[name] = value
    return found


@dataclass(frozen=True)
class _Claim:
    channel: str
    path: str
    direction: int
    width: int
    owner: str


class IssuePipePortMap:
    """Validated channel bundles plus the physical ownership registry."""

    def __init__(self, dut: Any, *, clock: Any = None, reset: Any = None):
        self.dut = dut
        self.claims: Dict[str, _Claim] = {}
        self.input_bundles: Dict[str, Bundle] = {}
        self.output_bundles: Dict[str, Bundle] = {}
        self.control_bundle: Bundle | None = None
        self.leaves: Dict[str, Any] = {}
        # channel -> {logical field path: physical attribute name}
        self.channel_fields: Dict[str, Dict[str, str]] = {}

        self._build("control", CONTROL_CHANNELS["control"], IN, target="control")
        for name, schema in INPUT_CHANNELS.items():
            self._build(name, schema, IN, target="input")
        for name, schema in OUTPUT_CHANNELS.items():
            self._build(name, schema, OUT, target="output")

        self._check_completeness()
        self.clock = self.leaves["clock"]
        self.reset = self.leaves["reset"]
        if clock is not None and clock is not self.clock:
            raise BundlePortError("clock leaf mismatch between schema and backend")
        if reset is not None and reset is not self.reset:
            raise BundlePortError("reset leaf mismatch between schema and backend")

    # -- construction ------------------------------------------------------
    def _resolve(self, field: Field, channel: str, path: str) -> Any:
        if not hasattr(self.dut, field.source):
            raise BundlePortError(
                f"{channel}.{path}: missing real port {field.source!r}"
            )
        leaf = getattr(self.dut, field.source)
        if not _is_xdata(leaf):
            raise BundlePortError(
                f"{channel}.{path}: {field.source!r} is not an XData leaf"
            )
        return leaf

    def _build(self, channel: str, schema: Mapping[str, Any], direction: int, *, target: str) -> None:
        for path, field in _flatten(schema):
            leaf = self._resolve(field, channel, path)
            actual_width = int(tdata.signal_width(leaf))
            expected_width = int(field.width) if field.width is not None else actual_width
            if expected_width != actual_width:
                raise BundlePortError(
                    f"{channel}.{path} ({field.source}) width mismatch: "
                    f"declared={expected_width}, actual={actual_width}"
                )
            actual_dir = int(leaf.mIOType)
            if actual_dir != direction:
                wanted = "input" if direction == IN else "output"
                raise BundlePortError(
                    f"{channel}.{path} ({field.source}) direction mismatch: "
                    f"expected {wanted}, actual mIOType={actual_dir}"
                )
            if field.source in self.claims:
                prior = self.claims[field.source]
                raise BundlePortError(
                    f"duplicate claim on {field.source!r}: "
                    f"{prior.channel}.{prior.path} and {channel}.{path}"
                )
            if id(leaf) in {id(v) for v in self.leaves.values()}:
                raise BundlePortError(
                    f"physical leaf identity re-used for {field.source!r} in "
                    f"{channel}.{path}"
                )
            owner = PORT_OWNERS.get(field.source, channel)
            self.claims[field.source] = _Claim(
                channel=channel,
                path=path,
                direction=direction,
                width=actual_width,
                owner=owner,
            )
            self.leaves[field.source] = leaf

        bundle = Bundle.bind(self.dut, schema, path=channel)
        self.channel_fields[channel] = {path: field.source for path, field in _flatten(schema)}
        if target == "control":
            self.control_bundle = bundle
        elif target == "input":
            self.input_bundles[channel] = bundle
        else:
            self.output_bundles[channel] = bundle

    # -- validation --------------------------------------------------------
    def _check_completeness(self) -> None:
        discovered = discover_leaf_attributes(self.dut)
        missing = set(discovered) - set(self.leaves)
        # Sub-port aliases (``in_``, ``in_flush`` ...) are XPort, not XData and
        # are therefore not discovered; any XData left unclaimed is a real gap.
        if missing:
            raise BundlePortError(
                "exported XData leaves not owned by the schema: "
                + ", ".join(sorted(missing))
            )
        phantom = set(self.leaves) - set(discovered)
        if phantom:
            raise BundlePortError(
                "schema references leaves not exported by the DUT: "
                + ", ".join(sorted(phantom))
            )

    # -- reporting ---------------------------------------------------------
    @property
    def input_leaves(self) -> Dict[str, Any]:
        return {
            name: leaf
            for name, leaf in self.leaves.items()
            if int(leaf.mIOType) == IN and name not in PORT_OWNERS
        }

    @property
    def output_leaves(self) -> Dict[str, Any]:
        return {
            name: leaf
            for name, leaf in self.leaves.items() if int(leaf.mIOType) == OUT
        }

    def channel_of(self, source: str) -> str:
        return self.claims[source].channel

    def out_of_domain(self, source: str) -> str | None:
        return OUT_OF_DOMAIN.get(source)

    def sample_outputs(self) -> Dict[str, Any]:
        return {name: bundle.sample() for name, bundle in self.output_bundles.items()}

    def summary(self) -> Dict[str, Any]:
        inputs = sum(1 for c in self.claims.values() if c.direction == IN)
        outputs = sum(1 for c in self.claims.values() if c.direction == OUT)
        return {
            "leaves": len(self.leaves),
            "inputs": inputs,
            "outputs": outputs,
            "control": sorted(CONTROL_CHANNELS),
            "channels": sorted(self.input_bundles) + sorted(self.output_bundles),
            "out_of_domain": sorted(map(str, OUT_OF_DOMAIN)),
        }


def build_port_map(dut: Any) -> IssuePipePortMap:
    """Build and validate the full port map for the real native DUT."""
    return IssuePipePortMap(dut)
