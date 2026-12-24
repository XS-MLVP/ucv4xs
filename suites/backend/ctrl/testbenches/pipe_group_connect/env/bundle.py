"""Real-port Bundle and unique ownership for the PipeGroupConnect environment.

This module is the single place that translates the exported
`PipeGroupConnect` pin list into a Toffee :class:`toffee.Bundle`.  Every
field below names a real RTL port from the signed native build; nothing is
invented, zero-filled or widened.  Binding is checked in both directions:

* :func:`verify_ports` compares the expected specification with the pins that
  actually exist on the DUT, including direction and width;
* :meth:`toffee.Bundle.bind` independently re-checks each declared width while
  it resolves the pin, so an exported-interface change cannot pass silently;
* :class:`PortOwnership` refuses a second claim on one physical pin and refuses
  to `drive` a pin that the DUT itself drives.

The obligation split comes from
`ut_project/docs/spec/design/PipeGroupConnect.md` (control/ingress/egress table
and the lane-0 snapshot asymmetry) and
`ut_project/docs/spec/verification/PipeGroupConnect.md` (ingress is driven by
the upstream producer, egress is consumed by the environment).
"""
from __future__ import annotations

from dataclasses import dataclass

from toffee import Bundle, Field, ReadyValid, Role
from toffee.signals import signal_width

__all__ = [
    "LANES",
    "CONTROL_FIELDS",
    "SHARED_FIELDS",
    "PortSpec",
    "PortClaim",
    "PortMapError",
    "PortClaimError",
    "expected_port_specs",
    "actual_port_specs",
    "verify_ports",
    "PortOwnership",
    "default_port_ownership",
    "PipeGroupConnectBundle",
    "build_bundle",
]

LANES = 8

# (bundle field, real RTL pin, width, DUT-relative direction).
# The control bundle has no valid/ready handshake and is entirely driven by the
# environment.  Source: design table control.* rows.
CONTROL_FIELDS = (
    ("clock", "clock", 1, "in"),
    ("reset", "reset", 1, "in"),
    ("flush", "io_flush", 1, "in"),
    ("out_all_fire", "io_outAllFire", 1, "in"),
)

# The 94 payload fields shared by every ingress and egress lane.  Lane 0 adds
# `snapshot`; lanes 1-7 do not have that logical field.  Source: the exported
# port list and design table ingress[1..7].bits 94 / ingress[0].bits 95.
SHARED_FIELDS = (
    ("blockBackward", 1),
    ("commitType", 2),
    ("complexSlotHasDest", 1),
    ("crossPageIPFFix", 1),
    ("debugSerial", 1),
    ("dirtyFs", 1),
    ("dirtyVs", 1),
    ("entryPairType", 2),
    ("exceptionVec_1", 1),
    ("exceptionVec_12", 1),
    ("exceptionVec_19", 1),
    ("exceptionVec_2", 1),
    ("exceptionVec_20", 1),
    ("exceptionVec_22", 1),
    ("exceptionVec_3", 1),
    ("fflagsWen", 1),
    ("firstUop", 1),
    ("flushPipe", 1),
    ("formerNumWb", 5),
    ("formerTraceIretire", 6),
    ("fpWen", 1),
    ("frm", 3),
    ("ftqOffset", 5),
    ("ftqPtr_flag", 1),
    ("ftqPtr_value", 6),
    ("fuOpType", 12),
    ("fuType", 32),
    ("hasException", 1),
    ("imm", 32),
    ("interruptSafe", 1),
    ("isFetchMalAddr", 1),
    ("isMove", 1),
    ("isRVC", 1),
    ("isVset", 1),
    ("lastIsRVC", 1),
    ("lastUop", 1),
    ("latency", 3),
    ("latterNumWb", 3),
    ("ldest", 6),
    ("loadWaitStrict", 1),
    ("lsqIdxEnd_lqIdx_flag", 1),
    ("lsqIdxEnd_lqIdx_value", 7),
    ("lsqIdxEnd_sqIdx_first_flag", 1),
    ("lsqIdxEnd_sqIdx_second_flag", 1),
    ("lsqIdxEnd_sqIdx_value", 6),
    ("lsqIdxStart_lqIdx_flag", 1),
    ("lsqIdxStart_lqIdx_value", 7),
    ("lsqIdxStart_sqIdx_first_flag", 1),
    ("lsqIdxStart_sqIdx_second_flag", 1),
    ("lsqIdxStart_sqIdx_value", 6),
    ("oldVType_illegal", 1),
    ("oldVType_vlmul", 3),
    ("oldVType_vma", 1),
    ("oldVType_vsew", 3),
    ("oldVType_vta", 1),
    ("pdest", 8),
    ("pdestVl", 5),
    ("predTaken", 1),
    ("psrcVl", 5),
    ("psrc_0", 8),
    ("psrc_1", 8),
    ("psrc_2", 8),
    ("rfWen", 1),
    ("robIdx_flag", 1),
    ("robIdx_isFormer", 1),
    ("robIdx_value", 8),
    ("satpFlushFirstFetchFault", 1),
    ("selImm", 4),
    ("slotHeadRvcMask", 2),
    ("slotNeedFlush", 2),
    ("src12Rev", 1),
    ("srcType_0", 4),
    ("srcType_1", 4),
    ("srcType_2", 4),
    ("ssid", 6),
    ("storeSetHit", 1),
    ("traceBlockInPipe_ilastsize", 1),
    ("traceBlockInPipe_iretire", 6),
    ("traceBlockInPipe_itype", 4),
    ("trigger", 4),
    ("uopIdx", 3),
    ("v0Ren", 1),
    ("v0Wen", 1),
    ("vecWen", 1),
    ("vlRen", 1),
    ("vlWen", 1),
    ("vm", 1),
    ("vtype_illegal", 1),
    ("vtype_vlmul", 3),
    ("vtype_vma", 1),
    ("vtype_vsew", 3),
    ("vtype_vta", 1),
    ("vxsatWen", 1),
    ("waitForward", 1),
)


class PortMapError(RuntimeError):
    """The declared Bundle does not match the exported DUT interface."""


class PortClaimError(RuntimeError):
    """A physical port was claimed twice or claimed with illegal access."""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One exported pin: real name, DUT-relative direction and bit width."""

    name: str
    direction: str
    width: int

    def __post_init__(self) -> None:
        if not self.name:
            raise PortMapError("port name cannot be empty")
        if self.direction not in ("in", "out"):
            raise PortMapError(f"{self.name}: unsupported direction {self.direction!r}")
        if self.width < 1:
            raise PortMapError(f"{self.name}: width must be positive")


@dataclass(frozen=True, slots=True)
class PortClaim:
    """One owner allowed to drive or observe one physical pin."""

    owner: str
    name: str
    access: str


def _pin(side: str, lane: int, suffix: str) -> str:
    return f"io_{side}_{lane}_{suffix}"


def _lane_fields(lane: int):
    if lane < 0 or lane >= LANES:
        raise PortMapError(f"lane {lane} is outside 0..{LANES - 1}")
    if lane == 0:
        return SHARED_FIELDS + (("snapshot", 1),)
    return SHARED_FIELDS


def expected_port_specs() -> dict[str, PortSpec]:
    """Return the complete expected pin map for this exact export.

    The map is derived from the design table, not from the object under test,
    so a removed or renamed RTL port appears as a hard mismatch.
    """

    specs: dict[str, PortSpec] = {}
    for _, pin, width, direction in CONTROL_FIELDS:
        specs[pin] = PortSpec(pin, direction, width)
    for lane in range(LANES):
        for side in ("in", "out"):
            valid_direction = "in" if side == "in" else "out"
            ready_direction = "out" if side == "in" else "in"
            specs[_pin(side, lane, "valid")] = PortSpec(
                _pin(side, lane, "valid"), valid_direction, 1
            )
            specs[_pin(side, lane, "ready")] = PortSpec(
                _pin(side, lane, "ready"), ready_direction, 1
            )
            for field, width in _lane_fields(lane):
                pin = _pin(side, lane, f"bits_{field}")
                specs[pin] = PortSpec(pin, valid_direction, width)
    return specs


def _signal_direction(signal) -> str | None:
    if callable(getattr(signal, "IsBiIO", None)) and signal.IsBiIO():
        return "inout"
    if callable(getattr(signal, "IsInIO", None)) and signal.IsInIO():
        return "in"
    if callable(getattr(signal, "IsOutIO", None)) and signal.IsOutIO():
        return "out"
    return None


def _is_data_signal(value) -> bool:
    # XData exposes W/IsInIO; unrelated DUT members (xclock, xport, dicts) do not.
    return callable(getattr(value, "W", None)) and callable(
        getattr(value, "IsInIO", None)
    )


def actual_port_specs(root) -> dict[str, PortSpec]:
    """Read the pins actually attached to `root`, without importing RTL."""

    specs: dict[str, PortSpec] = {}
    for name, value in vars(root).items():
        if not _is_data_signal(value):
            continue
        direction = _signal_direction(value)
        if direction not in ("in", "out"):
            continue
        specs[name] = PortSpec(name, direction, signal_width(value))
    return specs


def verify_ports(root, specs: dict[str, PortSpec] | None = None) -> dict[str, PortSpec]:
    """Validate presence, direction and width of every exported pin.

    A missing pin, an unexpected pin, a flipped direction or a changed width
    raises :class:`PortMapError`.  The function never fills defaults.
    """

    expected = dict(specs or expected_port_specs())
    actual = actual_port_specs(root)
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    if missing:
        raise PortMapError(
            f"exported interface is missing {len(missing)} declared port(s): {missing[:8]}"
        )
    if extra:
        raise PortMapError(
            f"exported interface exposes {len(extra)} undeclared port(s): {extra[:8]}"
        )
    for name, spec in expected.items():
        found = actual[name]
        if found.width != spec.width:
            raise PortMapError(
                f"{name}: declared width {spec.width}, exported width {found.width}"
            )
        if found.direction != spec.direction:
            raise PortMapError(
                f"{name}: declared direction {spec.direction}, exported {found.direction}"
            )
    return expected


_ACCESS_FOR_DIRECTION = {"in": "drive", "out": "observe"}


class PortOwnership:
    """Exclusive drive/observe claims for every physical port.

    Exactly one owner may claim a pin.  A DUT input may only be `drive` and a
    DUT output may only be `observe`; anything else (including a duplicate
    claim from a second driver) raises :class:`PortClaimError`.
    """

    def __init__(self, specs: dict[str, PortSpec] | None = None) -> None:
        self._specs = dict(specs or expected_port_specs())
        self._claims: dict[str, PortClaim] = {}

    @property
    def specs(self) -> dict[str, PortSpec]:
        return dict(self._specs)

    @property
    def claims(self) -> dict[str, PortClaim]:
        return dict(self._claims)

    def owner_of(self, name: str) -> str | None:
        claim = self._claims.get(name)
        return None if claim is None else claim.owner

    def claim(self, owner: str, names, access: str) -> None:
        if not owner:
            raise PortClaimError("claim owner cannot be empty")
        if access not in ("drive", "observe"):
            raise PortClaimError(f"{owner}: access must be drive or observe, got {access!r}")
        for name in names:
            spec = self._specs.get(name)
            if spec is None:
                raise PortClaimError(f"{owner} claims unknown port {name!r}")
            required = _ACCESS_FOR_DIRECTION[spec.direction]
            if access != required:
                raise PortClaimError(
                    f"{owner} cannot {access} {name}: it is a DUT {spec.direction} "
                    f"and must be {required} only"
                )
            previous = self._claims.get(name)
            if previous is not None:
                raise PortClaimError(
                    f"{name} already claimed by {previous.owner!r} for "
                    f"{previous.access}; {owner!r} requested {access}"
                )
            self._claims[name] = PortClaim(owner, name, access)

    def missing(self) -> tuple[str, ...]:
        return tuple(sorted(set(self._specs) - set(self._claims)))

    def assert_complete(self) -> "PortOwnership":
        missing = self.missing()
        if missing:
            raise PortClaimError(
                f"{len(missing)} exported port(s) have no owner: {list(missing[:8])}"
            )
        return self


def _drive_names(side: str, lane: int) -> list[str]:
    # Ingress: the upstream producer drives valid plus every payload field.
    # Egress: the environment only drives the reverse ready.
    if side == "in":
        return [_pin(side, lane, "valid")] + [
            _pin(side, lane, f"bits_{field}") for field, _ in _lane_fields(lane)
        ]
    return [_pin(side, lane, "ready")]


def _observe_names(side: str, lane: int) -> list[str]:
    if side == "in":
        return [_pin(side, lane, "ready")]
    return [_pin(side, lane, "valid")] + [
        _pin(side, lane, f"bits_{field}") for field, _ in _lane_fields(lane)
    ]


def default_port_ownership(
    specs: dict[str, PortSpec] | None = None,
) -> PortOwnership:
    """Claim every pin exactly once for the planned environment owners.

    The upstream mock drives ingress valid/bits; the environment observes the
    DUT-driven ingress ready.  For egress the environment drives ready and
    observes the DUT-driven valid/bits.  Control is environment-driven.
    """

    ownership = PortOwnership(specs)
    ownership.claim("env.control", [pin for _, pin, _, _ in CONTROL_FIELDS], "drive")
    for lane in range(LANES):
        ownership.claim(f"mock.ingress[{lane}]", _drive_names("in", lane), "drive")
        ownership.claim(f"env.ingress[{lane}]", _observe_names("in", lane), "observe")
        ownership.claim(f"env.egress[{lane}]", _drive_names("out", lane), "drive")
        ownership.claim(f"env.egress[{lane}]", _observe_names("out", lane), "observe")
    ownership.assert_complete()
    return ownership


def _bind_control(dut) -> Bundle:
    schema = {
        field: Field(pin, width) for field, pin, width, _ in CONTROL_FIELDS
    }
    return Bundle.bind(dut, schema, path="control")


def _bind_channel(dut, side: str, lane: int) -> Bundle:
    bits_schema = {
        field: Field(_pin(side, lane, f"bits_{field}"), width)
        for field, width in _lane_fields(lane)
    }
    bits = Bundle.bind(dut, bits_schema, path=f"{side}[{lane}].bits")
    schema = {
        "valid": Field(_pin(side, lane, "valid"), 1),
        "ready": Field(_pin(side, lane, "ready"), 1),
        "bits": bits,
    }
    return Bundle.bind(dut, schema, path=f"{side}[{lane}]")


class PipeGroupConnectBundle(Bundle):
    """Nested live view of the whole exported interface plus handshakes.

    ``bundle["control"]`` exposes the four control pins,
    ``bundle["ingress"][lane]`` and ``bundle["egress"][lane]`` expose
    ``valid/ready/bits``, and ``handshake_ingress/lane``/``handshake_egress``
    reuse Toffee :class:`toffee.ReadyValid` with the correct producer/consumer
    role.  Building the view fails if the export changed.
    """

    def __init__(self, dut, control, ingress, egress, ownership, specs) -> None:
        super().__init__(
            {
                "control": control,
                "ingress": tuple(ingress),
                "egress": tuple(egress),
            },
            path="PipeGroupConnect",
        )
        self.dut = dut
        self.ownership = ownership
        self.port_specs = specs
        self.handshake_ingress = tuple(
            ReadyValid(
                clock=dut.clock,
                valid=channel["valid"],
                ready=channel["ready"],
                bits=channel["bits"],
                role=Role.PRODUCER,
                name=f"ingress[{lane}]",
            )
            for lane, channel in enumerate(ingress)
        )
        self.handshake_egress = tuple(
            ReadyValid(
                clock=dut.clock,
                valid=channel["valid"],
                ready=channel["ready"],
                bits=channel["bits"],
                role=Role.CONSUMER,
                name=f"egress[{lane}]",
            )
            for lane, channel in enumerate(egress)
        )


def build_bundle(dut, *, ownership: PortOwnership | None = None) -> PipeGroupConnectBundle:
    """Verify the export, claim it uniquely and return the bound Bundle."""

    specs = verify_ports(dut)
    if ownership is None:
        ownership = default_port_ownership(specs)
    else:
        ownership.assert_complete()
    control = _bind_control(dut)
    ingress = tuple(_bind_channel(dut, "in", lane) for lane in range(LANES))
    egress = tuple(_bind_channel(dut, "out", lane) for lane in range(LANES))
    return PipeGroupConnectBundle(dut, control, ingress, egress, ownership, specs)
