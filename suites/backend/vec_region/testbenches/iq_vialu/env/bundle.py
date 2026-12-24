"""Port bundle and ownership contract for the real IssueQueueVialu DUT.

The bundle binds the actual generated ``DUTIssueQueueVialu`` pins through the
Toffee ``Bundle`` API.  Every field carries its real source name, direction,
width and the single component that owns it.  Binding fails loudly when a pin
is missing, a direction disagrees with the exported signal, a width differs, a
source is declared twice, or two components claim the same driven field.  It
never fills a missing port with a default value.

Port names, directions and widths follow ``docs/spec/design/IssueQueueVialu.md``
(the "interface, width and observation precision" section) and the generated
DUT package ``dut/IssueQueueVialu/__init__.py``.  The generated package is the
physical source of truth; this module only validates that the specification and
the exported ports still agree.
"""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle, Field
from toffee.data import write_signal

INPUT = "in"
OUTPUT = "out"


class BundleContractError(RuntimeError):
    """Raised when the bundle cannot bind the real DUT without ambiguity."""


class OwnershipError(BundleContractError):
    """Raised when two owners claim the same field or an unknown field."""


@dataclass(frozen=True, slots=True)
class PortField:
    """One logical field mapped to one real DUT pin.

    ``owner`` is the single component allowed to drive the field (inputs) or
    the component responsible for sampling it (outputs).  The static plan keeps
    exactly one owner per physical pin.
    """

    name: str
    source: str
    direction: str
    width: int
    owner: str
    group: str


def _enq_fields(port: int):
    prefix = f"enq{port}"
    source_prefix = f"in_enq_{port}"
    fields = [
        ("valid", 1),
        ("bits_fuType", 32),
        ("bits_opcode", 12),
        ("bits_vm", 1),
        ("bits_src12Rev", 1),
        ("bits_vtype_illegal", 1),
        ("bits_vtype_vma", 1),
        ("bits_vtype_vta", 1),
        ("bits_vtype_vsew", 3),
        ("bits_vtype_vlmul", 3),
        ("bits_srcType_0", 4),
        ("bits_srcType_1", 4),
        ("bits_srcType_2", 4),
        ("bits_v0Ren", 1),
        ("bits_vlRen", 1),
        ("bits_uopIdx", 3),
        ("bits_vpWen", 1),
        ("bits_v0Wen", 1),
        ("bits_selImm", 4),
        ("bits_imm", 32),
        ("bits_vxsatWen", 1),
        ("bits_latency", 3),
        ("bits_robIdx_flag", 1),
        ("bits_robIdx_value", 8),
        ("bits_robIdx_isFormer", 1),
        ("bits_chanelIdx", 3),
        ("bits_psrc_0", 8),
        ("bits_psrc_1", 8),
        ("bits_psrc_2", 8),
        ("bits_psrcV0", 5),
        ("bits_psrcVl", 5),
        ("bits_pdest", 8),
        ("bits_pdestV0", 5),
        ("bits_srcState_0", 1),
        ("bits_srcState_1", 1),
        ("bits_srcState_2", 1),
        ("bits_srcStateV0", 1),
        ("bits_srcStateVl", 1),
    ]
    return [
        PortField(
            f"{prefix}_{suffix}",
            f"{source_prefix}_{suffix}",
            INPUT,
            width,
            "enq_driver",
            "enq",
        )
        for suffix, width in fields
    ]


def _deq_fields():
    fields = [
        ("valid", 1),
        ("bits_fuType", 32),
        ("bits_opcode", 12),
        ("bits_robIdx_flag", 1),
        ("bits_robIdx_value", 8),
        ("bits_robIdx_isFormer", 1),
        ("bits_chanelIdx", 3),
        ("bits_uopIdx", 3),
        ("bits_gpRen_0", 1),
        ("bits_gpRen_1", 1),
        ("bits_gpRen_2", 1),
        ("bits_fpRen_0", 1),
        ("bits_fpRen_1", 1),
        ("bits_fpRen_2", 1),
        ("bits_vpRen_0", 1),
        ("bits_vpRen_1", 1),
        ("bits_vpRen_2", 1),
        ("bits_psrc_0", 8),
        ("bits_psrc_1", 8),
        ("bits_psrc_2", 8),
        ("bits_psrcV0_valid", 1),
        ("bits_psrcV0_bits", 5),
        ("bits_psrcVl_valid", 1),
        ("bits_psrcVl_bits", 5),
        ("bits_imm", 5),
        ("bits_immType", 4),
        ("bits_bypassDelay_0", 2),
        ("bits_bypassDelay_1", 2),
        ("bits_bypassDelay_2", 2),
        ("bits_bypassSource_0_idx", 4),
        ("bits_bypassSource_1_idx", 4),
        ("bits_bypassSource_2_idx", 4),
        ("bits_vpWen", 1),
        ("bits_pdest", 8),
        ("bits_v0Wen", 1),
        ("bits_pdestV0", 5),
        ("bits_vxsatWen", 1),
        ("bits_latency", 3),
        ("bits_vm", 1),
        ("bits_src12Rev", 1),
        ("bits_vtype_illegal", 1),
        ("bits_vtype_vma", 1),
        ("bits_vtype_vta", 1),
        ("bits_vtype_vsew", 3),
        ("bits_vtype_vlmul", 3),
    ]
    return [
        PortField(f"deq_{suffix}", f"out_deq_0_{suffix}", OUTPUT, width, "issue_monitor",
                  "issue")
        for suffix, width in fields
    ]


def _wakeup_fields():
    fields = []
    for index in range(9):
        fields.append(
            PortField(
                f"wakeup_gp_{index}_wen",
                f"in_wakeup_gpWbVec_{index}_wen",
                INPUT,
                1,
                "wakeup_driver",
                "wakeup",
            )
        )
        fields.append(
            PortField(
                f"wakeup_gp_{index}_pdest",
                f"in_wakeup_gpWbVec_{index}_pdest",
                INPUT,
                8,
                "wakeup_driver",
                "wakeup",
            )
        )
    for index in range(7):
        fields.append(
            PortField(
                f"wakeup_fp_{index}_wen",
                f"in_wakeup_fpWbVec_{index}_wen",
                INPUT,
                1,
                "wakeup_driver",
                "wakeup",
            )
        )
        fields.append(
            PortField(
                f"wakeup_fp_{index}_pdest",
                f"in_wakeup_fpWbVec_{index}_pdest",
                INPUT,
                8,
                "wakeup_driver",
                "wakeup",
            )
        )
        fields.append(
            PortField(
                f"wakeup_fp_{index}_delay",
                f"in_wakeup_fpWbVec_{index}_delay",
                INPUT,
                2,
                "wakeup_driver",
                "wakeup",
            )
        )
    for index in range(7):
        fields.append(
            PortField(
                f"wakeup_v0_{index}_wen",
                f"in_wakeup_v0WbVec_{index}_wen",
                INPUT,
                1,
                "wakeup_driver",
                "wakeup",
            )
        )
        fields.append(
            PortField(
                f"wakeup_v0_{index}_pdest",
                f"in_wakeup_v0WbVec_{index}_pdest",
                INPUT,
                5,
                "wakeup_driver",
                "wakeup",
            )
        )
    fields.append(
        PortField("wakeup_vl_wen", "in_wakeup_vlWb0Vec_0_wen", INPUT, 1,
                  "wakeup_driver", "wakeup")
    )
    fields.append(
        PortField("wakeup_vl_pdest", "in_wakeup_vlWb0Vec_0_pdest", INPUT, 5,
                  "wakeup_driver", "wakeup")
    )
    for index in range(7):
        fields.append(
            PortField(
                f"wakeup_vp_{index}_wen",
                f"in_wakeup_vpWbM3Vec_{index}_wen",
                INPUT,
                1,
                "wakeup_driver",
                "wakeup",
            )
        )
        fields.append(
            PortField(
                f"wakeup_vp_{index}_pdest",
                f"in_wakeup_vpWbM3Vec_{index}_pdest",
                INPUT,
                7,
                "wakeup_driver",
                "wakeup",
            )
        )
        fields.append(
            PortField(
                f"wakeup_vp_{index}_delay",
                f"in_wakeup_vpWbM3Vec_{index}_delay",
                INPUT,
                2,
                "wakeup_driver",
                "wakeup",
            )
        )
    return fields


def _static_port_fields():
    fields = [
        PortField("clock", "clock", INPUT, 1, "clock_driver", "control"),
        PortField("reset", "reset", INPUT, 1, "reset_driver", "control"),
        PortField("flush_valid", "in_flush_valid", INPUT, 1, "flush_driver", "flush"),
        PortField("flush_level", "in_flush_bits_level", INPUT, 1, "flush_driver",
                  "flush"),
        PortField("flush_robIdx_flag", "in_flush_bits_robIdx_flag", INPUT, 1,
                  "flush_driver", "flush"),
        PortField("flush_robIdx_value", "in_flush_bits_robIdx_value", INPUT, 8,
                  "flush_driver", "flush"),
        PortField("flush_robIdx_isFormer", "in_flush_bits_robIdx_isFormer", INPUT, 1,
                  "flush_driver", "flush"),
        PortField("resp_is0_fail", "in_resps_is0_0_fail", INPUT, 1, "resp_driver",
                  "resp"),
        PortField("resp_is0_success", "in_resps_is0_0_success", INPUT, 1,
                  "resp_driver", "resp"),
        PortField("resp_is1_fail", "in_resps_is1_0_fail", INPUT, 1, "resp_driver",
                  "resp"),
        PortField("resp_is1_success", "in_resps_is1_0_success", INPUT, 1,
                  "resp_driver", "resp"),
        PortField("busy_read_vp", "in_fromWbFuBusyTable_vpWbFuBusyTableRead_0",
                  INPUT, 12, "busy_driver", "busy"),
        PortField("busy_read_v0", "in_fromWbFuBusyTable_v0WbFuBusyTableRead_0",
                  INPUT, 12, "busy_driver", "busy"),
        PortField("busy_write_vp_valid",
                  "out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_valid",
                  OUTPUT, 1, "busy_monitor", "busy"),
        PortField("busy_write_vp_bits",
                  "out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_bits",
                  OUTPUT, 4, "busy_monitor", "busy"),
        PortField("busy_write_v0_valid",
                  "out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_valid",
                  OUTPUT, 1, "busy_monitor", "busy"),
        PortField("busy_write_v0_bits",
                  "out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_bits",
                  OUTPUT, 4, "busy_monitor", "busy"),
        PortField("valid_num", "out_validNum", OUTPUT, 5, "status_monitor", "status"),
        PortField("can_accept", "out_canAccept", OUTPUT, 1, "status_monitor",
                  "status"),
    ]
    fields.extend(_enq_fields(0))
    fields.extend(_enq_fields(1))
    fields.extend(_deq_fields())
    fields.extend(_wakeup_fields())
    return fields


PORT_FIELDS = tuple(_static_port_fields())

_FIELD_BY_NAME = {field.name: field for field in PORT_FIELDS}
_KNOWN_DIRECTIONS = (INPUT, OUTPUT)


def _validate_static_contract():
    names = set()
    sources = set()
    for field in PORT_FIELDS:
        if field.direction not in _KNOWN_DIRECTIONS:
            raise BundleContractError(f"{field.name}: unknown direction {field.direction!r}")
        if field.width <= 0:
            raise BundleContractError(f"{field.name}: non-positive width {field.width}")
        if not field.owner:
            raise BundleContractError(f"{field.name}: missing owner")
        if field.name in names:
            raise BundleContractError(f"duplicate logical field name: {field.name}")
        names.add(field.name)
        if field.source in sources:
            raise BundleContractError(
                f"physical pin bound twice (claim conflict): {field.source}"
            )
        sources.add(field.source)
    assert "wakeup_gp_0_wen" in _FIELD_BY_NAME


_validate_static_contract()


def _signal_direction(signal):
    checker = getattr(signal, "IsOutIO", None)
    if not callable(checker):
        raise BundleContractError(
            f"signal {signal!r} does not expose IsOutIO; cannot verify direction"
        )
    return OUTPUT if checker() else INPUT


class ClaimRegistry:
    """Single-driver ownership registry for one bound bundle."""

    def __init__(self):
        self._claims: dict[str, str] = {}

    def claim(self, owner: str, names):
        if not owner:
            raise OwnershipError("claim requires a non-empty owner")
        pending = []
        for name in names:
            field = _FIELD_BY_NAME.get(name)
            if field is None:
                raise OwnershipError(f"claim for unknown field: {name}")
            if field.direction != INPUT:
                raise OwnershipError(
                    f"{name} is a DUT output and cannot be driven by {owner}"
                )
            current = self._claims.get(name)
            if current is not None and current != owner:
                raise OwnershipError(
                    f"claim conflict on {name}: already owned by {current}, "
                    f"requested by {owner}"
                )
            pending.append(name)
        for name in pending:
            self._claims[name] = owner

    def release(self, owner: str, names=None):
        if names is None:
            names = [name for name, held in self._claims.items() if held == owner]
        for name in names:
            if self._claims.get(name) == owner:
                del self._claims[name]

    def owner_of(self, name: str):
        return self._claims.get(name)

    def snapshot(self):
        return dict(self._claims)


class IssueQueueVialuBundle:
    """Bound view over the real IssueQueueVialu pins with ownership checks."""

    def __init__(self, bundle: Bundle, dut):
        self.bundle = bundle
        self.dut = dut
        self.claims = ClaimRegistry()

    @classmethod
    def bind(cls, dut) -> "IssueQueueVialuBundle":
        schema = {}
        for field in PORT_FIELDS:
            signal = getattr(dut, field.source, None)
            if signal is None:
                raise BundleContractError(
                    f"missing DUT port {field.source!r} for field {field.name!r}"
                )
            actual_direction = _signal_direction(signal)
            if actual_direction != field.direction:
                raise BundleContractError(
                    f"{field.source}: declared {field.direction} but DUT pin is "
                    f"{actual_direction}"
                )
            schema[field.name] = Field(signal, field.width)
        bound = Bundle.bind(dut, schema, path="issuequeuevialu")
        return cls(bound, dut)

    def sample(self):
        return self.bundle.sample()

    def drive_inputs(self, owner: str, values):
        """Drive only inputs previously claimed by ``owner``.

        A field that is not a declared input or not claimed by this owner is an
        error; missing fields are never silently replaced with zero.
        """
        if not values:
            raise OwnershipError("drive requires at least one field")
        for name in values:
            field = _FIELD_BY_NAME.get(name)
            if field is None:
                raise OwnershipError(f"drive for unknown field: {name}")
            if field.direction != INPUT:
                raise OwnershipError(f"{name} is a DUT output and cannot be driven")
            if self.claims.owner_of(name) != owner:
                raise OwnershipError(f"{name} is not claimed by {owner}")
        for name, value in values.items():
            write_signal(self.bundle[name], int(value), name)

    def field_names(self):
        return tuple(field.name for field in PORT_FIELDS)

    def input_names(self):
        return tuple(field.name for field in PORT_FIELDS if field.direction == INPUT)

    def output_names(self):
        return tuple(field.name for field in PORT_FIELDS if field.direction == OUTPUT)

    def direction_map(self):
        return MappingProxyType(
            {field.name: field.direction for field in PORT_FIELDS}
        )

    def width_map(self):
        return MappingProxyType({field.name: field.width for field in PORT_FIELDS})

    def ownership_map(self):
        return MappingProxyType({field.name: field.owner for field in PORT_FIELDS})


__all__ = [
    "BundleContractError",
    "ClaimRegistry",
    "IssueQueueVialuBundle",
    "OwnershipError",
    "PORT_FIELDS",
    "PortField",
]
