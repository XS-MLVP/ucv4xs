"""Declared physical-port bundle for IssueQueueVialuVimacVmoveVfcvtVfmac.

Every exported DUT signal is declared exactly once with its physical name,
direction and width.  Binding refuses a missing field, an unclaimed extra
port, a duplicated source claim, a direction mismatch or a width mismatch; it
never fills absent ports with zero or guesses the schema from the RTL.
"""

from dataclasses import dataclass
from typing import Dict, Mapping, Tuple

from toffee import Bundle
from toffee.data import Field, signal_width


class BundleOwnershipError(RuntimeError):
    """Base error for an invalid or conflicting port claim."""


class MissingPortError(BundleOwnershipError):
    """A declared logical field has no matching exported DUT signal."""


class UnclaimedPortError(BundleOwnershipError):
    """An exported DUT signal is absent from the declared ownership table."""


class DuplicateClaimError(BundleOwnershipError):
    """One physical signal is claimed more than once."""


class DirectionMismatchError(BundleOwnershipError):
    """The declared field direction disagrees with the exported DUT signal."""


class WidthMismatchError(BundleOwnershipError):
    """The declared field width disagrees with the exported DUT signal."""


@dataclass(frozen=True)
class PortSpec:
    """One logical field mapped onto exactly one physical DUT signal."""

    group: str
    name: str
    source: str
    direction: str
    width: int


def _enq_ports(index: int) -> Tuple[PortSpec, ...]:
    prefix = f"in_enq_{index}_"
    entries = (
        ("valid", "valid", 1),
        ("fuType", "bits_fuType", 32),
        ("opcode", "bits_opcode", 12),
        ("vm", "bits_vm", 1),
        ("src12Rev", "bits_src12Rev", 1),
        ("vtype_illegal", "bits_vtype_illegal", 1),
        ("vtype_vma", "bits_vtype_vma", 1),
        ("vtype_vta", "bits_vtype_vta", 1),
        ("vtype_vsew", "bits_vtype_vsew", 3),
        ("vtype_vlmul", "bits_vtype_vlmul", 3),
        ("srcType_0", "bits_srcType_0", 4),
        ("srcType_1", "bits_srcType_1", 4),
        ("srcType_2", "bits_srcType_2", 4),
        ("v0Ren", "bits_v0Ren", 1),
        ("vlRen", "bits_vlRen", 1),
        ("uopIdx", "bits_uopIdx", 3),
        ("gpWen", "bits_gpWen", 1),
        ("fpWen", "bits_fpWen", 1),
        ("vpWen", "bits_vpWen", 1),
        ("v0Wen", "bits_v0Wen", 1),
        ("selImm", "bits_selImm", 4),
        ("imm", "bits_imm", 32),
        ("frm", "bits_frm", 3),
        ("fflagsWen", "bits_fflagsWen", 1),
        ("vxsatWen", "bits_vxsatWen", 1),
        ("latency", "bits_latency", 3),
        ("robIdx_flag", "bits_robIdx_flag", 1),
        ("robIdx_value", "bits_robIdx_value", 8),
        ("robIdx_isFormer", "bits_robIdx_isFormer", 1),
        ("chanelIdx", "bits_chanelIdx", 3),
        ("psrc_0", "bits_psrc_0", 8),
        ("psrc_1", "bits_psrc_1", 8),
        ("psrc_2", "bits_psrc_2", 8),
        ("psrcV0", "bits_psrcV0", 5),
        ("psrcVl", "bits_psrcVl", 5),
        ("pdest", "bits_pdest", 8),
        ("pdestV0", "bits_pdestV0", 5),
        ("srcState_0", "bits_srcState_0", 1),
        ("srcState_1", "bits_srcState_1", 1),
        ("srcState_2", "bits_srcState_2", 1),
        ("srcStateV0", "bits_srcStateV0", 1),
        ("srcStateVl", "bits_srcStateVl", 1),
    )
    return tuple(
        PortSpec(f"enq_{index}", name, f"{prefix}{suffix}", "in", width)
        for name, suffix, width in entries
    )


def _deq_ports() -> Tuple[PortSpec, ...]:
    prefix = "out_deq_0_"
    entries = (
        ("valid", "valid", 1),
        ("fuType", "bits_fuType", 32),
        ("opcode", "bits_opcode", 12),
        ("robIdx_flag", "bits_robIdx_flag", 1),
        ("robIdx_value", "bits_robIdx_value", 8),
        ("robIdx_isFormer", "bits_robIdx_isFormer", 1),
        ("chanelIdx", "bits_chanelIdx", 3),
        ("uopIdx", "bits_uopIdx", 3),
        ("gpRen_0", "bits_gpRen_0", 1),
        ("gpRen_1", "bits_gpRen_1", 1),
        ("gpRen_2", "bits_gpRen_2", 1),
        ("fpRen_0", "bits_fpRen_0", 1),
        ("fpRen_1", "bits_fpRen_1", 1),
        ("fpRen_2", "bits_fpRen_2", 1),
        ("vpRen_0", "bits_vpRen_0", 1),
        ("vpRen_1", "bits_vpRen_1", 1),
        ("vpRen_2", "bits_vpRen_2", 1),
        ("psrc_0", "bits_psrc_0", 8),
        ("psrc_1", "bits_psrc_1", 8),
        ("psrc_2", "bits_psrc_2", 8),
        ("psrcV0_valid", "bits_psrcV0_valid", 1),
        ("psrcV0_bits", "bits_psrcV0_bits", 5),
        ("psrcVl_valid", "bits_psrcVl_valid", 1),
        ("psrcVl_bits", "bits_psrcVl_bits", 5),
        ("imm", "bits_imm", 5),
        ("immType", "bits_immType", 4),
        ("bypassDelay_0", "bits_bypassDelay_0", 2),
        ("bypassDelay_1", "bits_bypassDelay_1", 2),
        ("bypassDelay_2", "bits_bypassDelay_2", 2),
        ("bypassSource_0_idx", "bits_bypassSource_0_idx", 4),
        ("bypassSource_1_idx", "bits_bypassSource_1_idx", 4),
        ("bypassSource_2_idx", "bits_bypassSource_2_idx", 4),
        ("gpWen", "bits_gpWen", 1),
        ("fpWen", "bits_fpWen", 1),
        ("vpWen", "bits_vpWen", 1),
        ("pdest", "bits_pdest", 8),
        ("v0Wen", "bits_v0Wen", 1),
        ("pdestV0", "bits_pdestV0", 5),
        ("fflagsWen", "bits_fflagsWen", 1),
        ("vxsatWen", "bits_vxsatWen", 1),
        ("latency", "bits_latency", 3),
        ("vm", "bits_vm", 1),
        ("src12Rev", "bits_src12Rev", 1),
        ("frm", "bits_frm", 3),
        ("vtype_illegal", "bits_vtype_illegal", 1),
        ("vtype_vma", "bits_vtype_vma", 1),
        ("vtype_vta", "bits_vtype_vta", 1),
        ("vtype_vsew", "bits_vtype_vsew", 3),
        ("vtype_vlmul", "bits_vtype_vlmul", 3),
    )
    return tuple(
        PortSpec("deq_0", name, f"{prefix}{suffix}", "out", width)
        for name, suffix, width in entries
    )


def _wakeup_ports() -> Tuple[PortSpec, ...]:
    specs = []
    for index in range(9):
        group = f"wakeup_gp_{index}"
        prefix = f"in_wakeup_gpWbVec_{index}_"
        specs.append(PortSpec(group, "wen", f"{prefix}wen", "in", 1))
        specs.append(PortSpec(group, "pdest", f"{prefix}pdest", "in", 8))
    for index in range(7):
        group = f"wakeup_fp_{index}"
        prefix = f"in_wakeup_fpWbVec_{index}_"
        specs.append(PortSpec(group, "wen", f"{prefix}wen", "in", 1))
        specs.append(PortSpec(group, "pdest", f"{prefix}pdest", "in", 8))
        specs.append(PortSpec(group, "delay", f"{prefix}delay", "in", 2))
    for index in range(7):
        group = f"wakeup_v0_{index}"
        prefix = f"in_wakeup_v0WbVec_{index}_"
        specs.append(PortSpec(group, "wen", f"{prefix}wen", "in", 1))
        specs.append(PortSpec(group, "pdest", f"{prefix}pdest", "in", 5))
    group = "wakeup_vl_0"
    prefix = "in_wakeup_vlWb0Vec_0_"
    specs.append(PortSpec(group, "wen", f"{prefix}wen", "in", 1))
    specs.append(PortSpec(group, "pdest", f"{prefix}pdest", "in", 5))
    for index in range(7):
        group = f"wakeup_vp_{index}"
        prefix = f"in_wakeup_vpWbM3Vec_{index}_"
        specs.append(PortSpec(group, "wen", f"{prefix}wen", "in", 1))
        specs.append(PortSpec(group, "pdest", f"{prefix}pdest", "in", 7))
        specs.append(PortSpec(group, "delay", f"{prefix}delay", "in", 2))
    return tuple(specs)


def _wbtable_ports() -> Tuple[PortSpec, ...]:
    specs = []
    for group in ("int", "fp", "vp", "v0"):
        prefix = f"out_toWbFuBusyTable_{group}WbFuBusyTableIn_fromIssueQueue_0_"
        specs.append(PortSpec(f"wbtable_{group}", "valid", f"{prefix}valid", "out", 1))
        specs.append(PortSpec(f"wbtable_{group}", "bits", f"{prefix}bits", "out", 4))
    return tuple(specs)


def _build_port_specs() -> Tuple[PortSpec, ...]:
    specs = [
        PortSpec("control", "clock", "clock", "in", 1),
        PortSpec("control", "reset", "reset", "in", 1),
        PortSpec("flush", "valid", "in_flush_valid", "in", 1),
        PortSpec("flush", "level", "in_flush_bits_level", "in", 1),
        PortSpec("flush", "robIdx_flag", "in_flush_bits_robIdx_flag", "in", 1),
        PortSpec("flush", "robIdx_value", "in_flush_bits_robIdx_value", "in", 8),
        PortSpec(
            "flush",
            "robIdx_isFormer",
            "in_flush_bits_robIdx_isFormer",
            "in",
            1,
        ),
        PortSpec("resp", "is0_fail", "in_resps_is0_0_fail", "in", 1),
        PortSpec("resp", "is0_success", "in_resps_is0_0_success", "in", 1),
        PortSpec("resp", "is1_fail", "in_resps_is1_0_fail", "in", 1),
        PortSpec("resp", "is1_success", "in_resps_is1_0_success", "in", 1),
        PortSpec(
            "busy",
            "int",
            "in_fromWbFuBusyTable_intWbFuBusyTableRead_0",
            "in",
            12,
        ),
        PortSpec(
            "busy",
            "fp",
            "in_fromWbFuBusyTable_fpWbFuBusyTableRead_0",
            "in",
            12,
        ),
        PortSpec(
            "busy",
            "vp",
            "in_fromWbFuBusyTable_vpWbFuBusyTableRead_0",
            "in",
            12,
        ),
        PortSpec(
            "busy",
            "v0",
            "in_fromWbFuBusyTable_v0WbFuBusyTableRead_0",
            "in",
            12,
        ),
        PortSpec("status", "canAccept", "out_canAccept", "out", 1),
        PortSpec("status", "validNum", "out_validNum", "out", 5),
    ]
    specs.extend(_enq_ports(0))
    specs.extend(_enq_ports(1))
    specs.extend(_wakeup_ports())
    specs.extend(_wbtable_ports())
    specs.extend(_deq_ports())
    return tuple(specs)


PORT_SPECS: Tuple[PortSpec, ...] = _build_port_specs()


def _signal_direction(signal) -> str:
    if signal.IsBiIO():
        return "inout"
    if signal.IsInIO():
        return "in"
    if signal.IsOutIO():
        return "out"
    raise DirectionMismatchError(f"{signal!r} does not expose a DUT direction")


def _actual_port_inventory(dut) -> Dict[str, Tuple[str, int]]:
    inventory: Dict[str, Tuple[str, int]] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            signal = getattr(dut, name)
        except Exception:
            continue
        if not all(
            callable(getattr(signal, method, None))
            for method in ("IsInIO", "IsOutIO", "IsBiIO")
        ):
            continue
        if signal.IsBiIO():
            inventory[name] = ("inout", signal_width(signal))
        elif signal.IsInIO():
            inventory[name] = ("in", signal_width(signal))
        elif signal.IsOutIO():
            inventory[name] = ("out", signal_width(signal))
    return inventory


def _declared_index() -> Dict[str, PortSpec]:
    by_source: Dict[str, PortSpec] = {}
    for spec in PORT_SPECS:
        if spec.source in by_source:
            previous = by_source[spec.source]
            raise DuplicateClaimError(
                f"{spec.source} is claimed by both "
                f"{previous.group}.{previous.name} and {spec.group}.{spec.name}"
            )
        by_source[spec.source] = spec
    return by_source


def _group_directions() -> Dict[str, str]:
    directions: Dict[str, str] = {}
    for spec in PORT_SPECS:
        previous = directions.setdefault(spec.group, spec.direction)
        if previous != spec.direction:
            raise DirectionMismatchError(
                f"group {spec.group} mixes {previous} and {spec.direction}"
            )
    return directions


GROUP_DIRECTIONS: Mapping[str, str] = _group_directions()
DECLARED_SOURCES: Mapping[str, PortSpec] = _declared_index()


def validate_port_inventory(dut) -> Dict[str, PortSpec]:
    """Check the declared table against all exported DUT ports."""

    actual = _actual_port_inventory(dut)
    declared = dict(DECLARED_SOURCES)
    missing = sorted(set(declared) - set(actual))
    unclaimed = sorted(set(actual) - set(declared))
    if missing:
        raise MissingPortError(
            "declared fields have no exported DUT signal: " + ", ".join(missing)
        )
    if unclaimed:
        raise UnclaimedPortError(
            "exported DUT signals have no owner: " + ", ".join(unclaimed)
        )
    for source, spec in declared.items():
        direction, width = actual[source]
        if direction != spec.direction:
            raise DirectionMismatchError(
                f"{spec.group}.{spec.name} ({source}) expected "
                f"{spec.direction}, got {direction}"
            )
        if width != spec.width:
            raise WidthMismatchError(
                f"{spec.group}.{spec.name} ({source}) expected width "
                f"{spec.width}, got {width}"
            )
    return declared


def _schema() -> Dict[str, Dict[str, Field]]:
    schema: Dict[str, Dict[str, Field]] = {}
    for spec in PORT_SPECS:
        group = schema.setdefault(spec.group, {})
        if spec.name in group:
            raise DuplicateClaimError(
                f"{spec.group}.{spec.name} is declared more than once"
            )
        group[spec.name] = Field(spec.source, spec.width)
    return schema


def bind_ports(dut) -> Bundle:
    """Validate ownership and bind every exported port into one Bundle tree."""

    validate_port_inventory(dut)
    return Bundle.bind(dut, _schema(), path="issue_queue")


__all__ = [
    "BundleOwnershipError",
    "DECLARED_SOURCES",
    "DirectionMismatchError",
    "DuplicateClaimError",
    "GROUP_DIRECTIONS",
    "MissingPortError",
    "PORT_SPECS",
    "PortSpec",
    "UnclaimedPortError",
    "WidthMismatchError",
    "bind_ports",
    "validate_port_inventory",
]
