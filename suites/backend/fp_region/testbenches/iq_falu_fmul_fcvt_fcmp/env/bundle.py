"""Bundle and port-ownership layer for the IssueQueueFaluFmulFcvtFcmp DUT.

The module binds channel-shaped :class:`toffee.Bundle` views to the *actual*
exported pins of the generated Picker package
(``dut/IssueQueueFaluFmulFcvtFcmp/__init__.py``). It is deliberately strict:

* every exported leaf must belong to exactly one declared group, so a pin that
  appears in the package but is not accounted for is an error (``Missing``),
  not silently zero-filled;
* every declared group leaf must exist with the expected direction and the
  expected width taken from the accepted design spec
  (``docs/spec/design/IssueQueueFaluFmulFcvtFcmp.md``);
* a second driver may not claim an input pin already owned by another driver
  (``ClaimConflict``).

Port names and widths were cross-checked against the generated package and the
accepted design spec's "时钟、复位与端口核对" / "观察点精度与残余" tables. Where
the spec keeps an observation residual (``OBS-SRCTYPE`` bit3, ``OBS-LASTUOP``,
``OBS-SRCSTATE``, slot/age, response phase mapping, busy-mask threshold,
fuType classification, ldCancel channel mapping) this layer only exposes the
real exported leaves; it does not invent narrower demands or hidden fields.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field as dataclass_field
from typing import Any, Mapping

from toffee import Bundle, Field

DIRECTION_IN = "in"
DIRECTION_OUT = "out"


class BundleError(RuntimeError):
    """Base error for a bundle / port-inventory violation."""


class MissingPortError(BundleError):
    """A declared field or a whole exported port is not available."""


class DuplicateFieldError(BundleError):
    """The same exported pin is assigned to more than one bundle group."""


class WidthMismatchError(BundleError):
    """An exported pin width differs from the accepted design contract."""


class DirectionMismatchError(BundleError):
    """An exported pin direction differs from the accepted design contract."""


class ClaimConflict(BundleError):
    """Two drivers attempted to own the same input pin."""


# ---------------------------------------------------------------------------
# Declared channel leaves (relative names within a group prefix).
# ---------------------------------------------------------------------------

ENQ_LEAVES = (
    "valid",
    "bits_fuType",
    "bits_opcode",
    "bits_src12Rev",
    "bits_srcType_0",
    "bits_srcType_1",
    "bits_srcType_2",
    "bits_uopIdx",
    "bits_lastUop",
    "bits_gpWen",
    "bits_fpWen",
    "bits_frm",
    "bits_fflagsWen",
    "bits_latency",
    "bits_robIdx_flag",
    "bits_robIdx_value",
    "bits_robIdx_isFormer",
    "bits_chanelIdx",
    "bits_psrc_0",
    "bits_psrc_1",
    "bits_psrc_2",
    "bits_pdest",
    "bits_srcState_0",
    "bits_srcState_1",
    "bits_srcState_2",
    "bits_srcLoadDependency_0_0",
    "bits_srcLoadDependency_0_1",
    "bits_srcLoadDependency_0_2",
    "bits_srcLoadDependency_1_0",
    "bits_srcLoadDependency_1_1",
    "bits_srcLoadDependency_1_2",
    "bits_srcLoadDependency_2_0",
    "bits_srcLoadDependency_2_1",
    "bits_srcLoadDependency_2_2",
)

DEQ_LEAVES = (
    "valid",
    "bits_fuType",
    "bits_opcode",
    "bits_robIdx_flag",
    "bits_robIdx_value",
    "bits_robIdx_isFormer",
    "bits_chanelIdx",
    "bits_uopIdx",
    "bits_gpRen_0",
    "bits_gpRen_1",
    "bits_gpRen_2",
    "bits_fpRen_0",
    "bits_fpRen_1",
    "bits_fpRen_2",
    "bits_vpRen_0",
    "bits_vpRen_1",
    "bits_vpRen_2",
    "bits_psrc_0",
    "bits_psrc_1",
    "bits_psrc_2",
    "bits_bypassDelay_0",
    "bits_bypassDelay_1",
    "bits_bypassDelay_2",
    "bits_bypassSource_0_idx",
    "bits_bypassSource_1_idx",
    "bits_bypassSource_2_idx",
    "bits_fmaSrc3Wait",
    "bits_fmaSrc3LoadM4",
    "bits_gpWen",
    "bits_fpWen",
    "bits_pdest",
    "bits_fflagsWen",
    "bits_latency",
    "bits_src12Rev",
    "bits_frm",
    "bits_loadDependency_0_0",
    "bits_loadDependency_0_1",
    "bits_loadDependency_0_2",
    "bits_loadDependency_1_0",
    "bits_loadDependency_1_1",
    "bits_loadDependency_1_2",
    "bits_loadDependency_2_0",
    "bits_loadDependency_2_1",
    "bits_loadDependency_2_2",
)

FLUSH_LEAVES = (
    "valid",
    "bits_level",
    "bits_robIdx_flag",
    "bits_robIdx_value",
    "bits_robIdx_isFormer",
)

RESP_LEAVES = ("fail", "success", "srcCancel_0", "srcCancel_1", "srcCancel_2")
M4_LEAVES = ("wen", "pdest", "isLoad")
M2_LEAVES = ("wen", "pdest", "loadDependency_0", "loadDependency_1", "loadDependency_2")


def _alias(leaf: str) -> str:
    return leaf[len("bits_"):] if leaf.startswith("bits_") else leaf


def _channel(prefix: str, leaves) -> dict[str, str]:
    return {_alias(leaf): prefix + leaf for leaf in leaves}


def _build_groups() -> dict[str, dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}

    def add(name: str, direction: str, fields: Mapping[str, str]) -> None:
        groups[name] = {"direction": direction, "fields": dict(fields)}

    add("clock_reset", DIRECTION_IN, {"clock": "clock", "reset": "reset"})
    add("flush", DIRECTION_IN, _channel("in_flush_", FLUSH_LEAVES))
    add("enq0", DIRECTION_IN, _channel("in_enq_0_", ENQ_LEAVES))
    add("enq1", DIRECTION_IN, _channel("in_enq_1_", ENQ_LEAVES))

    for phase in ("is0", "is1", "ex0", "ex1"):
        add("resp_" + phase, DIRECTION_IN, _channel(f"in_resps_{phase}_0_", RESP_LEAVES))
    add(
        "resp_ex0_fail_lat1",
        DIRECTION_IN,
        {f"lat1_{index}": f"in_resps_ex0RespFailLat1_{index}" for index in range(4)},
    )

    add(
        "busy_read",
        DIRECTION_IN,
        {
            "intWbFuBusyTableRead_0": "in_fromWbFuBusyTable_intWbFuBusyTableRead_0",
            "fpWbFuBusyTableRead_0": "in_fromWbFuBusyTable_fpWbFuBusyTableRead_0",
        },
    )

    for lane in range(7):
        add(f"wakeup_m4_{lane}", DIRECTION_IN, _channel(f"in_wakeup_fpWbM4Vec_{lane}_", M4_LEAVES))
        add(f"wakeup_m2_{lane}", DIRECTION_IN, _channel(f"in_wakeup_fpWbM2Vec_{lane}_", M2_LEAVES))
        add(
            f"wakeup_m2d1_{lane}",
            DIRECTION_IN,
            _channel(f"in_wakeup_fpWbM2D1Vec_{lane}_", M2_LEAVES),
        )

    add(
        "ldcancel",
        DIRECTION_IN,
        {f"ld2Cancel_{index}": f"in_ldCancel_{index}_ld2Cancel" for index in range(3)},
    )

    add(
        "wb_busy_int",
        DIRECTION_OUT,
        {
            "valid": "out_toWbFuBusyTable_intWbFuBusyTableIn_fromIssueQueue_0_valid",
            "bits": "out_toWbFuBusyTable_intWbFuBusyTableIn_fromIssueQueue_0_bits",
        },
    )
    add(
        "wb_busy_fp",
        DIRECTION_OUT,
        {
            "valid": "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid",
            "bits": "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_bits",
        },
    )
    add("deq0", DIRECTION_OUT, _channel("out_deq_0_", DEQ_LEAVES))
    add(
        "status",
        DIRECTION_OUT,
        {"canAccept": "out_canAccept", "validNum": "out_validNum"},
    )
    return groups


#: group name -> {"direction": in/out, "fields": {alias: exported_pin_name}}
ALL_GROUPS: dict[str, dict[str, Any]] = _build_groups()

INPUT_GROUPS = tuple(name for name, spec in ALL_GROUPS.items() if spec["direction"] == DIRECTION_IN)
OUTPUT_GROUPS = tuple(name for name, spec in ALL_GROUPS.items() if spec["direction"] == DIRECTION_OUT)


# ---------------------------------------------------------------------------
# Width contract (accepted design spec "时钟、复位与端口核对").
# ---------------------------------------------------------------------------

FIXED_WIDTH: dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "valid": 1,
    "fuType": 32,
    "opcode": 12,
    "src12Rev": 1,
    "uopIdx": 3,
    "lastUop": 1,
    "gpWen": 1,
    "fpWen": 1,
    "frm": 3,
    "fflagsWen": 1,
    "latency": 3,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "chanelIdx": 3,
    "pdest": 8,
    "fmaSrc3Wait": 2,
    "fmaSrc3LoadM4": 1,
    "level": 1,
    "fail": 1,
    "success": 1,
    "isLoad": 1,
    "wen": 1,
    "bits": 4,
    "canAccept": 1,
    "validNum": 5,
    "intWbFuBusyTableRead_0": 12,
    "fpWbFuBusyTableRead_0": 12,
}

_PATTERN_WIDTH = (
    (re.compile(r"srcType_\d+$"), 4),
    (re.compile(r"srcState_\d+$"), 1),
    (re.compile(r"srcCancel_\d+$"), 1),
    (re.compile(r"srcLoadDependency_\d+_\d+$"), 2),
    (re.compile(r"loadDependency_\d+_\d+$"), 2),
    (re.compile(r"loadDependency_\d+$"), 2),
    (re.compile(r"psrc_\d+$"), 8),
    (re.compile(r"(?:gpRen|fpRen|vpRen)_\d+$"), 1),
    (re.compile(r"bypassDelay_\d+$"), 2),
    (re.compile(r"bypassSource_\d+_idx$"), 4),
    (re.compile(r"ld2Cancel_\d+$"), 1),
    (re.compile(r"lat1_\d+$"), 1),
)


def expected_width(alias: str) -> int:
    """Return the accepted-spec width for a bundle leaf alias.

    A missing contract is an error: the bundle must not silently accept an
    unknown-width field.
    """
    if alias in FIXED_WIDTH:
        return FIXED_WIDTH[alias]
    for pattern, width in _PATTERN_WIDTH:
        if pattern.search(alias):
            return width
    raise WidthMismatchError(f"no accepted width contract for bundle leaf {alias!r}")


# ---------------------------------------------------------------------------
# Port inventory.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PortSpec:
    name: str
    direction: str
    width: int


def _is_xdata(value: Any) -> bool:
    return all(callable(getattr(value, method, None)) for method in ("IsInIO", "IsOutIO", "W", "U"))


def discover_ports(dut: Any) -> dict[str, PortSpec]:
    """Return the real exported XData pins of the generated package."""
    ports: dict[str, PortSpec] = {}
    for name, value in vars(dut).items():
        if name.startswith("_"):
            continue
        if not _is_xdata(value):
            continue
        if value.IsInIO():
            direction = DIRECTION_IN
        elif value.IsOutIO():
            direction = DIRECTION_OUT
        else:
            direction = "inout"
        width = int(value.W())
        ports[name] = PortSpec(name=name, direction=direction, width=1 if width == 0 else width)
    return ports


@dataclass
class BundleInventory:
    port_count: int
    group_count: int
    input_group_count: int
    output_group_count: int
    groups: Mapping[str, Any]
    ports: Mapping[str, PortSpec]
    pin_group: Mapping[str, str] = dataclass_field(default_factory=dict)


def verify_inventory(dut: Any) -> BundleInventory:
    """Validate every exported pin against the declared bundle groups.

    Raises ``MissingPortError`` / ``DuplicateFieldError`` /
    ``DirectionMismatchError`` / ``WidthMismatchError`` on any mismatch. No
    field is zero-filled and no undeclared export is ignored.
    """
    ports = discover_ports(dut)
    if not ports:
        raise MissingPortError("no XData pins discovered on the native DUT")

    pin_group: dict[str, str] = {}
    for group_name, spec in ALL_GROUPS.items():
        direction = spec["direction"]
        for alias, full_name in spec["fields"].items():
            if full_name in pin_group:
                raise DuplicateFieldError(
                    f"exported pin {full_name!r} is assigned to both "
                    f"{pin_group[full_name]!r} and {group_name!r}"
                )
            pin_group[full_name] = group_name
            spec_port = ports.get(full_name)
            if spec_port is None:
                raise MissingPortError(
                    f"declared group {group_name!r} leaf {alias!r} -> "
                    f"exported pin {full_name!r} is missing from the native DUT"
                )
            if spec_port.direction != direction:
                raise DirectionMismatchError(
                    f"exported pin {full_name!r} direction {spec_port.direction!r} "
                    f"!= declared {direction!r} in group {group_name!r}"
                )
            width = expected_width(alias)
            if spec_port.width != width:
                raise WidthMismatchError(
                    f"exported pin {full_name!r} width {spec_port.width} "
                    f"!= accepted {width} for leaf {alias!r} in group {group_name!r}"
                )

    unregistered = sorted(set(ports) - set(pin_group))
    if unregistered:
        raise MissingPortError(
            "exported pins are not covered by any declared bundle group: "
            + ", ".join(unregistered)
        )

    return BundleInventory(
        port_count=len(ports),
        group_count=len(ALL_GROUPS),
        input_group_count=len(INPUT_GROUPS),
        output_group_count=len(OUTPUT_GROUPS),
        groups={name: tuple(spec["fields"]) for name, spec in ALL_GROUPS.items()},
        ports=ports,
        pin_group=pin_group,
    )


def build_group_bundles(dut: Any, ports: Mapping[str, PortSpec] | None = None) -> dict[str, Bundle]:
    """Bind one Toffee ``Bundle`` per declared group to the live DUT pins."""
    ports = discover_ports(dut) if ports is None else ports
    bundles: dict[str, Bundle] = {}
    for group_name, spec in ALL_GROUPS.items():
        direction = spec["direction"]
        schema: dict[str, Any] = {}
        for alias, full_name in spec["fields"].items():
            spec_port = ports.get(full_name)
            if spec_port is None:
                raise MissingPortError(
                    f"cannot bind group {group_name!r}: missing exported pin {full_name!r}"
                )
            if spec_port.direction != direction:
                raise DirectionMismatchError(
                    f"cannot bind group {group_name!r}: {full_name!r} is "
                    f"{spec_port.direction!r}, expected {direction!r}"
                )
            width = expected_width(alias)
            if spec_port.width != width:
                raise WidthMismatchError(
                    f"cannot bind group {group_name!r}: {full_name!r} width "
                    f"{spec_port.width} != accepted {width}"
                )
            schema[alias] = Field(getattr(dut, full_name), width)
        bundles[group_name] = Bundle.bind(dut, schema, path=group_name)
    return bundles


# ---------------------------------------------------------------------------
# Driver ownership.
# ---------------------------------------------------------------------------


class ClaimRegistry:
    """Track which driver owns each driven input pin.

    Input pins are single-driver by contract. Claiming a pin already owned by a
    different driver raises :class:`ClaimConflict`; release is per owner so
    teardown cannot accidentally free another component's pins.
    """

    def __init__(self) -> None:
        self._owner: dict[str, str] = {}

    def claim(self, owner: str, pins) -> None:
        if not owner:
            raise ClaimConflict("claim owner name cannot be empty")
        conflicts = []
        for pin in pins:
            current = self._owner.get(pin)
            if current is not None and current != owner:
                conflicts.append((pin, current))
        if conflicts:
            detail = ", ".join(f"{pin!r} owned by {holder!r}" for pin, holder in conflicts)
            raise ClaimConflict(f"driver {owner!r} claim conflict: {detail}")
        for pin in pins:
            self._owner[pin] = owner

    def release(self, owner: str) -> None:
        self._owner = {pin: holder for pin, holder in self._owner.items() if holder != owner}

    def owner_of(self, pin: str) -> str | None:
        return self._owner.get(pin)

    def snapshot(self) -> Mapping[str, str]:
        return dict(self._owner)


# ---------------------------------------------------------------------------
# Aggregated view used by the environment.
# ---------------------------------------------------------------------------


class IssueQueueBundles:
    """Validated bundle view over the real IssueQueue exported ports."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.inventory = verify_inventory(dut)
        self.bundles = build_group_bundles(dut, self.inventory.ports)
        self.claims = ClaimRegistry()

    def bundle(self, group_name: str) -> Bundle:
        try:
            return self.bundles[group_name]
        except KeyError as error:
            raise BundleError(f"unknown bundle group {group_name!r}") from error

    def input_pins(self, group_name: str) -> tuple[str, ...]:
        spec = ALL_GROUPS.get(group_name)
        if spec is None:
            raise BundleError(f"unknown bundle group {group_name!r}")
        if spec["direction"] != DIRECTION_IN:
            raise BundleError(f"group {group_name!r} is not an input group")
        return tuple(spec["fields"].values())

    def output_pins(self, group_name: str) -> tuple[str, ...]:
        spec = ALL_GROUPS.get(group_name)
        if spec is None:
            raise BundleError(f"unknown bundle group {group_name!r}")
        if spec["direction"] != DIRECTION_OUT:
            raise BundleError(f"group {group_name!r} is not an output group")
        return tuple(spec["fields"].values())

    def claim_driver(self, owner: str, group_name: str) -> None:
        self.claims.claim(owner, self.input_pins(group_name))

    def release_driver(self, owner: str) -> None:
        self.claims.release(owner)


__all__ = [
    "DIRECTION_IN",
    "DIRECTION_OUT",
    "BundleError",
    "MissingPortError",
    "DuplicateFieldError",
    "WidthMismatchError",
    "DirectionMismatchError",
    "ClaimConflict",
    "ALL_GROUPS",
    "INPUT_GROUPS",
    "OUTPUT_GROUPS",
    "ENQ_LEAVES",
    "DEQ_LEAVES",
    "FLUSH_LEAVES",
    "RESP_LEAVES",
    "M4_LEAVES",
    "M2_LEAVES",
    "FIXED_WIDTH",
    "expected_width",
    "PortSpec",
    "BundleInventory",
    "discover_ports",
    "verify_inventory",
    "build_group_bundles",
    "ClaimRegistry",
    "IssueQueueBundles",
]
