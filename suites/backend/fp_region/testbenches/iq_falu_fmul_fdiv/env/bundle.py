"""Real DUT port map: directions, widths and single-owner claims.

The schema is the authoritative list of exported ports of the frozen
``IssueQueueFaluFmulFdiv`` build.  ``PortOwnership`` binds every input and
output through a Toffee ``Bundle`` (a real ``Field`` leaf per port, with an
explicit width), then:

* cross-checks the bound names against the generated ``*_top.v`` wire list so a
  missing or renamed port fails instead of being silently zero-filled;
* requires every input to be claimed by exactly one owner and every output by
  exactly one observer;
* rejects a port that is claimed as both input and output.

``Field`` width binding rejects a width mismatch, and Toffee's ``drive_data``
rejects driving a DUT output, so a direction error is also caught on the real
signal, not only in this table.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

from toffee import Bundle, Field

__all__ = [
    "ENQ_BIT_SUFFIXES",
    "ISSUE_BIT_SUFFIXES",
    "ISSUE_DIRECT_FIELDS",
    "INPUT_GROUPS",
    "OUTPUT_GROUPS",
    "PortMapError",
    "PortOwnership",
    "build_bundle",
    "expected_port_names",
]

ENQ_BIT_SUFFIXES: tuple[str, ...] = (
    "fuType", "opcode", "src12Rev", "srcType_0", "srcType_1", "srcType_2",
    "uopIdx", "lastUop", "fpWen", "frm", "fflagsWen", "latency",
    "robIdx_flag", "robIdx_value", "robIdx_isFormer", "chanelIdx",
    "psrc_0", "psrc_1", "psrc_2", "pdest",
    "srcState_0", "srcState_1", "srcState_2",
    "srcLoadDependency_0_0", "srcLoadDependency_0_1", "srcLoadDependency_0_2",
    "srcLoadDependency_1_0", "srcLoadDependency_1_1", "srcLoadDependency_1_2",
    "srcLoadDependency_2_0", "srcLoadDependency_2_1", "srcLoadDependency_2_2",
)

ISSUE_BIT_SUFFIXES: tuple[str, ...] = (
    "fuType", "opcode", "robIdx_flag", "robIdx_value", "robIdx_isFormer",
    "chanelIdx", "uopIdx",
    "gpRen_0", "gpRen_1", "gpRen_2",
    "fpRen_0", "fpRen_1", "fpRen_2",
    "vpRen_0", "vpRen_1", "vpRen_2",
    "psrc_0", "psrc_1", "psrc_2",
    "bypassDelay_0", "bypassDelay_1", "bypassDelay_2",
    "bypassSource_0_idx", "bypassSource_1_idx", "bypassSource_2_idx",
    "fmaSrc3Wait", "fmaSrc3LoadM4", "fpWen", "pdest", "fflagsWen",
    "latency", "src12Rev", "frm",
    "loadDependency_0_0", "loadDependency_0_1", "loadDependency_0_2",
    "loadDependency_1_0", "loadDependency_1_1", "loadDependency_1_2",
    "loadDependency_2_0", "loadDependency_2_1", "loadDependency_2_2",
)

# Direct input-to-egress fields whose meaning is confirmed by the design spec.
# Derived/bypass/lastUop fields are deliberately excluded (OPEN-OBS-01 /
# OPEN-BYPASS-01 stay unproven).
ISSUE_DIRECT_FIELDS: tuple[str, ...] = (
    "fuType", "opcode", "robIdx_flag", "robIdx_value", "robIdx_isFormer",
    "chanelIdx", "uopIdx", "psrc_0", "psrc_1", "psrc_2", "pdest",
    "fpWen", "fflagsWen", "frm", "latency", "src12Rev",
)

_WIDE: dict[str, int] = {
    "in_enq_0_bits_fuType": 32, "in_enq_1_bits_fuType": 32,
    "in_enq_0_bits_opcode": 12, "in_enq_1_bits_opcode": 12,
    "in_enq_0_bits_uopIdx": 3, "in_enq_1_bits_uopIdx": 3,
    "in_enq_0_bits_frm": 3, "in_enq_1_bits_frm": 3,
    "in_enq_0_bits_latency": 3, "in_enq_1_bits_latency": 3,
    "in_enq_0_bits_robIdx_value": 8, "in_enq_1_bits_robIdx_value": 8,
    "in_enq_0_bits_chanelIdx": 3, "in_enq_1_bits_chanelIdx": 3,
    "in_enq_0_bits_psrc_0": 8, "in_enq_0_bits_psrc_1": 8, "in_enq_0_bits_psrc_2": 8,
    "in_enq_1_bits_psrc_0": 8, "in_enq_1_bits_psrc_1": 8, "in_enq_1_bits_psrc_2": 8,
    "in_enq_0_bits_pdest": 8, "in_enq_1_bits_pdest": 8,
    "in_flush_bits_robIdx_value": 8,
    "in_fromWbFuBusyTable_fpWbFuBusyTableRead_0": 12,
    "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_bits": 4,
    "out_deq_0_bits_fuType": 32, "out_deq_0_bits_opcode": 12,
    "out_deq_0_bits_robIdx_value": 8, "out_deq_0_bits_chanelIdx": 3,
    "out_deq_0_bits_uopIdx": 3,
    "out_deq_0_bits_psrc_0": 8, "out_deq_0_bits_psrc_1": 8, "out_deq_0_bits_psrc_2": 8,
    "out_deq_0_bits_bypassDelay_0": 2, "out_deq_0_bits_bypassDelay_1": 2,
    "out_deq_0_bits_bypassDelay_2": 2,
    "out_deq_0_bits_bypassSource_0_idx": 4, "out_deq_0_bits_bypassSource_1_idx": 4,
    "out_deq_0_bits_bypassSource_2_idx": 4,
    "out_deq_0_bits_fmaSrc3Wait": 2, "out_deq_0_bits_pdest": 8,
    "out_deq_0_bits_latency": 3, "out_deq_0_bits_frm": 3,
    "out_validNum": 5,
}
for _n in (0, 1):
    for _src in range(3):
        for _dep in range(3):
            _WIDE[f"in_enq_{_n}_bits_srcLoadDependency_{_src}_{_dep}"] = 2
        _WIDE[f"in_enq_{_n}_bits_srcType_{_src}"] = 4
for _src in range(3):
    for _dep in range(3):
        _WIDE[f"out_deq_0_bits_loadDependency_{_src}_{_dep}"] = 2
for _grp in ("fpWbM4Vec", "fpWbM2Vec", "fpWbM2D1Vec"):
    for _idx in range(7):
        _WIDE[f"in_wakeup_{_grp}_{_idx}_pdest"] = 8
        if _grp != "fpWbM4Vec":
            for _dep in range(3):
                _WIDE[f"in_wakeup_{_grp}_{_idx}_loadDependency_{_dep}"] = 2

_PORT_WIDTHS: dict[str, int] = _WIDE


def port_width(name: str) -> int:
    return _PORT_WIDTHS.get(name, 1)


def _enq_ports(channel: int) -> tuple[str, ...]:
    prefix = f"in_enq_{channel}_"
    return (prefix + "valid",) + tuple(prefix + "bits_" + s for s in ENQ_BIT_SUFFIXES)


def _response_ports() -> tuple[str, ...]:
    names: list[str] = []
    for channel in ("is0", "is1", "ex0", "ex1"):
        names.append(f"in_resps_{channel}_0_fail")
        names.append(f"in_resps_{channel}_0_success")
        names.extend(f"in_resps_{channel}_0_srcCancel_{i}" for i in range(3))
    return tuple(names)


def _wakeup_ports() -> tuple[str, ...]:
    names: list[str] = []
    for index in range(7):
        names.extend((f"in_wakeup_fpWbM4Vec_{index}_wen",
                      f"in_wakeup_fpWbM4Vec_{index}_pdest",
                      f"in_wakeup_fpWbM4Vec_{index}_isLoad"))
    for group in ("fpWbM2Vec", "fpWbM2D1Vec"):
        for index in range(7):
            names.extend((f"in_wakeup_{group}_{index}_wen",
                          f"in_wakeup_{group}_{index}_pdest"))
            names.extend(f"in_wakeup_{group}_{index}_loadDependency_{d}" for d in range(3))
    return tuple(names)


def _issue_ports() -> tuple[str, ...]:
    return ("out_deq_0_valid",) + tuple("out_deq_0_bits_" + s for s in ISSUE_BIT_SUFFIXES)


INPUT_GROUPS: dict[str, tuple[str, ...]] = {
    "clock_reset": ("clock", "reset"),
    "flush": ("in_flush_valid", "in_flush_bits_level", "in_flush_bits_robIdx_flag",
              "in_flush_bits_robIdx_value", "in_flush_bits_robIdx_isFormer"),
    "enq_0": _enq_ports(0),
    "enq_1": _enq_ports(1),
    "response": _response_ports(),
    "ex0_fail_lat1": tuple(f"in_resps_ex0RespFailLat1_{i}" for i in range(4)),
    "busy_read": ("in_fromWbFuBusyTable_fpWbFuBusyTableRead_0",
                  "in_fromWbFuBusyTable_fpCtrlBlockRead_0_normalFuBlock",
                  "in_fromWbFuBusyTable_fpCtrlBlockRead_0_nonFixedLatFuBlock"),
    "wakeup": _wakeup_ports(),
    "ld_cancel": tuple(f"in_ldCancel_{i}_ld2Cancel" for i in range(3)),
}

OUTPUT_GROUPS: dict[str, tuple[str, ...]] = {
    "busy_write": ("out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid",
                   "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_bits",
                   "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueueNonFixedLatFu_0"),
    "issue": _issue_ports(),
    "capacity": ("out_canAccept", "out_validNum"),
}


class PortMapError(RuntimeError):
    """A real port is missing, duplicated, misdirected or multiply claimed."""


def _flatten(groups: Mapping[str, Iterable[str]]) -> list[str]:
    return [name for names in groups.values() for name in names]


def expected_port_names(input_groups=None, output_groups=None) -> tuple[set[str], set[str]]:
    inputs = _flatten(INPUT_GROUPS if input_groups is None else input_groups)
    outputs = _flatten(OUTPUT_GROUPS if output_groups is None else output_groups)
    return set(inputs), set(outputs)


def _generated_port_names(dut) -> set[str] | None:
    """Read the generated ``*_top.v`` wire list as an independent port census."""
    module = sys.modules.get(type(dut).__module__)
    source = getattr(module, "__file__", None)
    if not source:
        return None
    candidate = Path(source).resolve().parent / "IssueQueueFaluFmulFdiv_top.v"
    if not candidate.is_file():
        return None
    text = candidate.read_text(encoding="utf-8")
    return set(re.findall(r"^\s*wire\s+(?:\[[^\]]+\]\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*;", text,
                          re.MULTILINE))


def build_bundle(dut, names: Iterable[str], path: str) -> Bundle:
    """Bind real leaves with their declared widths; missing or wrong width raises."""
    schema = {}
    for name in names:
        if not hasattr(dut, name):
            raise PortMapError(f"missing real port {name!r} for bundle {path}")
        schema[name] = Field(getattr(dut, name), width=port_width(name))
    return Bundle.bind(dut, schema, path=path)


@dataclass
class PortOwnership:
    """Bind all ports and enforce exactly one driver/observer per direction."""

    dut: object
    input_groups: Mapping[str, Iterable[str]]
    output_groups: Mapping[str, Iterable[str]]

    def __post_init__(self) -> None:
        expected_in, expected_out = expected_port_names(self.input_groups, self.output_groups)
        overlap = expected_in & expected_out
        if overlap:
            raise PortMapError(f"port claimed as both input and output: {sorted(overlap)[:8]}")
        actual = _generated_port_names(self.dut)
        if actual is not None:
            declared = expected_in | expected_out
            missing = sorted(actual - declared)
            extra = sorted(declared - actual)
            if missing or extra:
                raise PortMapError(
                    "port map does not match generated export: "
                    f"missing={missing[:8]} extra={extra[:8]}")
        claims: dict[str, str] = {}
        for owner, names in self.input_groups.items():
            for name in names:
                if name in claims:
                    raise PortMapError(
                        f"input {name!r} has multiple owners: {claims[name]} and {owner}")
                claims[name] = owner
        observers: dict[str, str] = {}
        for owner, names in self.output_groups.items():
            for name in names:
                if name in observers:
                    raise PortMapError(
                        f"output {name!r} has multiple observers: {observers[name]} and {owner}")
                observers[name] = owner
        for owner, names in self.input_groups.items():
            for name in names:
                if not hasattr(self.dut, name):
                    raise PortMapError(f"input group {owner} references missing port {name!r}")
        for owner, names in self.output_groups.items():
            for name in names:
                if not hasattr(self.dut, name):
                    raise PortMapError(f"output group {owner} references missing port {name!r}")
        self.claims = claims
        self.observers = observers
        self.inputs = {owner: build_bundle(self.dut, names, f"inputs.{owner}")
                       for owner, names in self.input_groups.items()}
        self.outputs = {owner: build_bundle(self.dut, names, f"outputs.{owner}")
                        for owner, names in self.output_groups.items()}
        self.all_inputs = build_bundle(self.dut, [n for n in _flatten_inputs(self.input_groups)],
                                       "inputs")
        self.all_outputs = build_bundle(self.dut, [n for n in _flatten_inputs(self.output_groups)],
                                        "outputs")
        self.static_input_names = [
            name for owner, names in self.input_groups.items()
            if owner not in {"enq_0", "enq_1", "clock_reset"}
            for name in names
        ]
        self.validate_unique_writer()


def _flatten_inputs(groups: Mapping[str, Iterable[str]]) -> tuple[str, ...]:
    return tuple(name for names in groups.values() for name in names)


def validate_unique_writer(ownership: "PortOwnership") -> None:
    """Reject any duplicate owner; helper kept explicit for negative control tests."""
    seen: dict[str, str] = {}
    for owner, names in ownership.input_groups.items():
        for name in names:
            previous = seen.get(name)
            if previous is not None and previous != owner:
                raise PortMapError(f"input {name!r} driven by {previous} and {owner}")
            seen[name] = owner


PortOwnership.validate_unique_writer = lambda self: validate_unique_writer(self)
