"""Port bundle and ownership map for the WbDataPath two-stage write-back slice.

Frozen RTL baseline ``a0c2a26cb``.  The field names, directions and widths come
from the independent design document ``docs/spec/design/WbDataPath.md`` and the
real exported native pins:

* 7 request lanes, each ``wen`` (1 bit), ``pdest`` (7 bits), ``data`` (128 bits).
* 7 ``wb0`` lanes, each ``wen``/``pdest``/``data`` with the same widths.
* 7 ``wb1`` lanes with ``data`` only (no ``wen``/``pdest``; that is a design
  trim, not a port trim).
* one ``clock`` and one high-active asynchronous ``reset``.

The fixed lane map is part of the independent contract and is encoded here by
port name, not by RTL scan order::

    L0 <- in_fromExus_0_6_0   -> out_wb0_0 / out_wb1_0_data
    L1 <- in_fromExus_0_7_0   -> out_wb0_1 / out_wb1_1_data
    L2 <- in_fromExus_0_8_0   -> out_wb0_2 / out_wb1_2_data
    L3 <- in_fromExus_2_0_0   -> out_wb0_3 / out_wb1_3_data
    L4 <- in_fromExus_2_1_0   -> out_wb0_4 / out_wb1_4_data
    L5 <- in_fromExus_2_2_0   -> out_wb0_5 / out_wb1_5_data
    L6 <- in_fromExus_2_3_0   -> out_wb0_6 / out_wb1_6_data

Missing fields, unexpected fields, width mismatches and duplicate port claims
raise :class:`BundleSchemaError` / :class:`PortClaimError` rather than silently
filling zeros.  This module only binds and validates structure; driving and
sampling belong to the driver and monitor added in the environment stage.
"""

from dataclasses import dataclass

from toffee import Bundle, Field
from toffee.data import signal_width

LANES = ("L0", "L1", "L2", "L3", "L4", "L5", "L6")

INPUT_LANE_SUFFIX = {
    "L0": "0_6_0",
    "L1": "0_7_0",
    "L2": "0_8_0",
    "L3": "2_0_0",
    "L4": "2_1_0",
    "L5": "2_2_0",
    "L6": "2_3_0",
}

OUTPUT_LANE_INDEX = {lane: index for index, lane in enumerate(LANES)}

REQUEST_WIDTHS = {"wen": 1, "pdest": 7, "data": 128}
WB0_WIDTHS = {"wen": 1, "pdest": 7, "data": 128}
WB1_WIDTHS = {"data": 128}

INPUT_DIRECTION = "input"
OUTPUT_DIRECTION = "output"

ROLE_HARNESS = "harness"
ROLE_DRIVER = "driver"
ROLE_MONITOR = "monitor"


class BundleSchemaError(RuntimeError):
    """The bound native port bundle does not match the frozen contract."""


class PortClaimError(RuntimeError):
    """A physical port is claimed twice, or by an unexpected role."""


@dataclass(frozen=True)
class PortLeaf:
    """One exported physical leaf with its contract direction/width/owner."""

    name: str
    direction: str
    width: int
    group: str
    role: str
    lane: str = ""
    field: str = ""


def _wb0_leaf_name(lane: str, field: str) -> str:
    return f"out_wb0_{OUTPUT_LANE_INDEX[lane]}_{field}"


def _wb1_leaf_name(lane: str, field: str) -> str:
    return f"out_wb1_{OUTPUT_LANE_INDEX[lane]}_{field}"


def _request_leaf_name(lane: str, field: str) -> str:
    return f"in_fromExus_{INPUT_LANE_SUFFIX[lane]}_{field}"


def _build_io_leaves() -> tuple[PortLeaf, ...]:
    leaves = [
        PortLeaf("clock", INPUT_DIRECTION, 1, "clock", ROLE_HARNESS, field="clock"),
        PortLeaf("reset", INPUT_DIRECTION, 1, "reset", ROLE_HARNESS, field="reset"),
    ]
    for lane in LANES:
        for field, width in REQUEST_WIDTHS.items():
            leaves.append(
                PortLeaf(
                    _request_leaf_name(lane, field),
                    INPUT_DIRECTION,
                    width,
                    "wb_req",
                    ROLE_DRIVER,
                    lane,
                    field,
                )
            )
    for lane in LANES:
        for field, width in WB0_WIDTHS.items():
            leaves.append(
                PortLeaf(
                    _wb0_leaf_name(lane, field),
                    OUTPUT_DIRECTION,
                    width,
                    "wb0",
                    ROLE_MONITOR,
                    lane,
                    field,
                )
            )
        for field, width in WB1_WIDTHS.items():
            leaves.append(
                PortLeaf(
                    _wb1_leaf_name(lane, field),
                    OUTPUT_DIRECTION,
                    width,
                    "wb1",
                    ROLE_MONITOR,
                    lane,
                    field,
                )
            )
    return tuple(leaves)


IO_LEAVES = _build_io_leaves()
IO_BY_NAME = {leaf.name: leaf for leaf in IO_LEAVES}
IO_BY_GROUP = {
    group: tuple(leaf for leaf in IO_LEAVES if leaf.group == group)
    for group in ("clock", "reset", "wb_req", "wb0", "wb1")
}
ROLE_PATHS = {
    role: tuple(leaf.name for leaf in IO_LEAVES if leaf.role == role)
    for role in (ROLE_HARNESS, ROLE_DRIVER, ROLE_MONITOR)
}


def _bundle_schema() -> dict:
    """Nested ``Bundle.bind`` schema over real native pin names."""

    return {
        "clock": Field("clock", 1),
        "reset": Field("reset", 1),
        "wb_req": {
            lane: {
                field: Field(_request_leaf_name(lane, field), width)
                for field, width in REQUEST_WIDTHS.items()
            }
            for lane in LANES
        },
        "wb0": {
            lane: {
                field: Field(_wb0_leaf_name(lane, field), width)
                for field, width in WB0_WIDTHS.items()
            }
            for lane in LANES
        },
        "wb1": {
            lane: {
                field: Field(_wb1_leaf_name(lane, field), width)
                for field, width in WB1_WIDTHS.items()
            }
            for lane in LANES
        },
    }


def _expected_group_fields() -> dict:
    return {
        "wb_req": dict(REQUEST_WIDTHS),
        "wb0": dict(WB0_WIDTHS),
        "wb1": dict(WB1_WIDTHS),
    }


def _check_group(group_name: str, group, expected_fields: dict) -> None:
    if group_name not in group.fields:
        raise BundleSchemaError(f"missing bundle group {group_name!r}")
    actual_lanes = set(group[group_name].fields)
    if actual_lanes != set(LANES):
        raise BundleSchemaError(
            f"{group_name} lanes mismatch: missing={sorted(set(LANES) - actual_lanes)}, "
            f"unexpected={sorted(actual_lanes - set(LANES))}"
        )
    for lane in LANES:
        lane_bundle = group[group_name][lane]
        actual_fields = set(lane_bundle.fields)
        expected = set(expected_fields)
        if actual_fields != expected:
            raise BundleSchemaError(
                f"{group_name}.{lane} fields mismatch: missing={sorted(expected - actual_fields)}, "
                f"unexpected={sorted(actual_fields - expected)}"
            )
        for field, width in expected_fields.items():
            actual_width = signal_width(lane_bundle[field])
            if actual_width != width:
                raise BundleSchemaError(
                    f"{group_name}.{lane}.{field} width mismatch: "
                    f"expected={width}, actual={actual_width}"
                )


def assert_complete_io_bundle(bundle) -> None:
    """Fail when a leaf is missing or an unexpected leaf sneaks into a group."""

    top = set(bundle.fields)
    expected_top = {"clock", "reset", "wb_req", "wb0", "wb1"}
    if top != expected_top:
        raise BundleSchemaError(
            f"bundle groups mismatch: missing={sorted(expected_top - top)}, "
            f"unexpected={sorted(top - expected_top)}"
        )
    for name, width in (("clock", 1), ("reset", 1)):
        leaf = IO_BY_NAME[name]
        if leaf.direction != INPUT_DIRECTION or leaf.width != width:
            raise BundleSchemaError(f"{name} contract direction/width changed")
    for group_name, expected_fields in _expected_group_fields().items():
        _check_group(group_name, bundle, expected_fields)
    for leaf in IO_LEAVES:
        if leaf.group in ("wb_req", "wb0", "wb1"):
            if leaf.direction == INPUT_DIRECTION and not leaf.name.startswith("in_fromExus_"):
                raise BundleSchemaError(f"input leaf {leaf.name} has a non-request name")
            if leaf.direction == OUTPUT_DIRECTION and not leaf.name.startswith("out_wb"):
                raise BundleSchemaError(f"output leaf {leaf.name} has a non-output name")


def build_io_bundle(dut) -> Bundle:
    """Bind the frozen contract to the real exported native DUT leaves.

    ``Bundle.bind`` resolves every ``Field`` against the real DUT attribute and
    raises ``AttributeError`` for a missing pin and ``ValueError`` for a width
    mismatch, so missing fields never become an implicit zero.
    """

    bundle = Bundle.bind(dut, _bundle_schema(), path="WbDataPath")
    assert_complete_io_bundle(bundle)
    return bundle


class PortClaims:
    """Single-owner registry per physical port.

    ``declare`` records the intended ownership from the contract; ``claim`` is
    what a real component uses to take ownership of its leaves.  A second
    different owner, or a claim that disagrees with the declared role, is a
    duplicate-drive error and is rejected.
    """

    def __init__(self):
        self._declared: dict[str, str] = {}
        self._claimed: dict[str, str] = {}

    def declare(self, role: str, names) -> None:
        if role not in (ROLE_HARNESS, ROLE_DRIVER, ROLE_MONITOR):
            raise PortClaimError(f"unknown ownership role {role!r}")
        for name in names:
            if name not in IO_BY_NAME:
                raise PortClaimError(f"cannot declare unknown port {name!r}")
            previous = self._declared.get(name)
            if previous is not None and previous != role:
                raise PortClaimError(
                    f"port {name!r} declared for both {previous!r} and {role!r}"
                )
            self._declared[name] = role

    def declare_contract(self) -> None:
        for role, names in ROLE_PATHS.items():
            self.declare(role, names)

    def claim(self, role: str, names) -> None:
        if role not in (ROLE_HARNESS, ROLE_DRIVER, ROLE_MONITOR):
            raise PortClaimError(f"unknown ownership role {role!r}")
        if not self._declared:
            self.declare_contract()
        pending = tuple(names)
        for name in pending:
            leaf = IO_BY_NAME.get(name)
            if leaf is None:
                raise PortClaimError(f"cannot claim unknown port {name!r}")
            declared = self._declared[name]
            if declared != role:
                raise PortClaimError(
                    f"port {name!r} is a {declared!r} port, not {role!r}"
                )
            previous = self._claimed.get(name)
            if previous is not None and previous != role:
                raise PortClaimError(
                    f"duplicate drive: port {name!r} already claimed by {previous!r}"
                )
        for name in pending:
            self._claimed[name] = role

    def release(self, role: str) -> None:
        self._claimed = {
            name: owner for name, owner in self._claimed.items() if owner != role
        }

    def declared(self) -> dict[str, str]:
        return dict(self._declared)

    def claimed(self) -> dict[str, str]:
        return dict(self._claimed)


__all__ = [
    "Bundle",
    "BundleSchemaError",
    "IO_BY_GROUP",
    "IO_BY_NAME",
    "IO_LEAVES",
    "LANES",
    "OUTPUT_LANE_INDEX",
    "PortClaimError",
    "PortClaims",
    "PortLeaf",
    "ROLE_DRIVER",
    "ROLE_HARNESS",
    "ROLE_MONITOR",
    "ROLE_PATHS",
    "assert_complete_io_bundle",
    "build_io_bundle",
]
