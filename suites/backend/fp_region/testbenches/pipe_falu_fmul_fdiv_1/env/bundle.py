"""Port bundles for ``IssuePipeFaluFmulFdiv_1`` (RTL baseline a0c2a26cb).

Each channel is described once as ``PortSpec`` declarations that carry the real
top-level pin name, the driver/observer direction and the declared bit width.
``PortBundle`` binds those specs to the live native DUT and refuses to proceed
when a pin is missing, has the wrong direction or has a different width. Missing
fields are never silently filled with zero: every consumed channel is enumerated
here and validated against the compiled package before any transaction is driven.

The width of a native ``XData`` scalar is exported as ``mWidth == 0`` while a
vector ``[N-1:0]`` is exported as ``mWidth == N`` (see the generated wrapper
``dut/IssuePipeFaluFmulFdiv_1/__init__.py``). ``PortSpec.mwidth`` encodes that
convention so the check compares against the actual exported package rather than
against a re-derived number.
"""

from __future__ import annotations

from dataclasses import dataclass

from toffee import Bundle, Field

__all__ = [
    "BundleError",
    "PortSpec",
    "PortBundle",
    "PinOwnership",
    "IssuePipeBundle",
    "ENTRY_PORTS",
    "FLUSH_PORTS",
    "CANCEL_PORTS",
    "BYPASS_PORTS",
    "CONTROL_PORTS",
    "RESPONSE_PORTS",
    "READADDR_PORTS",
    "WAKEUP_PORTS",
    "EX0_PORTS",
    "WRITEBACK_PORTS",
    "UNUSED_PORTS",
    "CLOCK_RESET_PORTS",
]

DIR_IN = "in"
DIR_OUT = "out"


class BundleError(RuntimeError):
    """Raised when a bundle cannot be bound to the real exported ports."""


@dataclass(frozen=True)
class PortSpec:
    """One real DUT pin with direction and bit width."""

    name: str
    direction: str
    bits: int

    @property
    def mwidth(self) -> int:
        """Expected ``XData.mWidth`` for this pin (0 for a scalar)."""
        return 0 if self.bits == 1 else self.bits


def _s(name: str, direction: str, bits: int) -> PortSpec:
    return PortSpec(name, direction, bits)


def _ins(prefix: str, bits: int, count: int) -> list[PortSpec]:
    return [_s(f"{prefix}{i}", DIR_IN, bits) for i in range(count)]


def _outs(prefix: str, bits: int, count: int) -> list[PortSpec]:
    return [_s(f"{prefix}{i}", DIR_OUT, bits) for i in range(count)]


# ---------------------------------------------------------------------------
# Clock / reset (owned by the harness)
# ---------------------------------------------------------------------------

CLOCK_RESET_PORTS: tuple[PortSpec, ...] = (
    _s("clock", DIR_IN, 1),
    _s("reset", DIR_IN, 1),
)


# ---------------------------------------------------------------------------
# Entry request channel: input is0Next payload (no ready)
# ---------------------------------------------------------------------------

ENTRY_PORTS: tuple[PortSpec, ...] = tuple(
    [
        _s("in_is0Next_valid", DIR_IN, 1),
        _s("in_is0Next_bits_fuType", DIR_IN, 32),
        _s("in_is0Next_bits_opcode", DIR_IN, 12),
        _s("in_is0Next_bits_robIdx_flag", DIR_IN, 1),
        _s("in_is0Next_bits_robIdx_value", DIR_IN, 8),
        _s("in_is0Next_bits_robIdx_isFormer", DIR_IN, 1),
        _s("in_is0Next_bits_chanelIdx", DIR_IN, 3),
        _s("in_is0Next_bits_uopIdx", DIR_IN, 3),
    ]
    + _ins("in_is0Next_bits_gpRen_", 1, 3)
    + _ins("in_is0Next_bits_fpRen_", 1, 3)
    + _ins("in_is0Next_bits_vpRen_", 1, 3)
    + _ins("in_is0Next_bits_psrc_", 8, 3)
    + _ins("in_is0Next_bits_bypassDelay_", 2, 3)
    + [_s("in_is0Next_bits_bypassSource_%d_idx" % i, DIR_IN, 4) for i in range(3)]
    + [
        _s("in_is0Next_bits_fmaSrc3Wait", DIR_IN, 2),
        _s("in_is0Next_bits_fmaSrc3LoadM4", DIR_IN, 1),
        _s("in_is0Next_bits_gpWen", DIR_IN, 1),
        _s("in_is0Next_bits_fpWen", DIR_IN, 1),
        _s("in_is0Next_bits_vpWen", DIR_IN, 1),
        _s("in_is0Next_bits_pdest", DIR_IN, 8),
        _s("in_is0Next_bits_v0Wen", DIR_IN, 1),
        _s("in_is0Next_bits_vlWen", DIR_IN, 1),
        _s("in_is0Next_bits_fflagsWen", DIR_IN, 1),
        _s("in_is0Next_bits_latency", DIR_IN, 3),
        _s("in_is0Next_bits_src12Rev", DIR_IN, 1),
        _s("in_is0Next_bits_frm", DIR_IN, 3),
    ]
    + [
        _s(f"in_is0Next_bits_loadDependency_{s}_{c}", DIR_IN, 2)
        for s in range(3)
        for c in range(3)
    ]
)


# ---------------------------------------------------------------------------
# Flush channel (only the fields this DUT actually consumes)
# ---------------------------------------------------------------------------

FLUSH_PORTS: tuple[PortSpec, ...] = (
    _s("in_flush_valid", DIR_IN, 1),
    _s("in_flush_bits_level", DIR_IN, 1),
    _s("in_flush_bits_robIdx_flag", DIR_IN, 1),
    _s("in_flush_bits_robIdx_value", DIR_IN, 8),
    _s("in_flush_bits_robIdx_isFormer", DIR_IN, 1),
)


# ---------------------------------------------------------------------------
# Cancel / feedback channels
# ---------------------------------------------------------------------------

CANCEL_PORTS: tuple[PortSpec, ...] = tuple(
    [
        _s(f"in_ldCancel_{ch}_{lane}Cancel", DIR_IN, 1)
        for ch in range(3)
        for lane in ("ld1", "ld2")
    ]
    + _ins("in_ex0RespFailLat1_", 1, 4)
    + [_s("in_is0RdFail", DIR_IN, 1)]
)


# ---------------------------------------------------------------------------
# Bypass / read-return / control inputs
# ---------------------------------------------------------------------------

BYPASS_PORTS: tuple[PortSpec, ...] = tuple(
    [
        field
        for i in range(7)
        for field in (
            _s(f"in_fpWbM2Vec_{i}_wen", DIR_IN, 1),
            _s(f"in_fpWbM2Vec_{i}_pdest", DIR_IN, 8),
            _s(f"in_fpWbM2Vec_{i}_loadDependency_0", DIR_IN, 2),
            _s(f"in_fpWbM2Vec_{i}_loadDependency_1", DIR_IN, 2),
            _s(f"in_fpWbM2Vec_{i}_loadDependency_2", DIR_IN, 2),
        )
    ]
    + _ins("in_fpWb0Next_", 64, 7)
    + _ins("in_fpWb0_", 64, 7)
    + [_s(f"in_is1FpRdDataNext_{i}_data", DIR_IN, 64) for i in range(3)]
)


CONTROL_PORTS: tuple[PortSpec, ...] = (
    _s("in_frm", DIR_IN, 3),
    _s("in_busyTableEmpty", DIR_IN, 1),
)


# ---------------------------------------------------------------------------
# Response channels
# ---------------------------------------------------------------------------

def _resp(prefix: str) -> list[PortSpec]:
    return [
        _s(f"{prefix}_fail", DIR_OUT, 1),
        _s(f"{prefix}_success", DIR_OUT, 1),
        _s(f"{prefix}_srcCancel_0", DIR_OUT, 1),
        _s(f"{prefix}_srcCancel_1", DIR_OUT, 1),
        _s(f"{prefix}_srcCancel_2", DIR_OUT, 1),
    ]


RESPONSE_PORTS: tuple[PortSpec, ...] = tuple(
    _resp("out_is0Resp")
    + _resp("out_is1Resp")
    + _resp("out_ex0Resp")
    + _resp("out_ex1Resp")
    + [_s("out_ex0RespFailLat1Next", DIR_OUT, 1)]
)


# ---------------------------------------------------------------------------
# Read address request channel
# ---------------------------------------------------------------------------

READADDR_PORTS: tuple[PortSpec, ...] = tuple(
    field
    for i in range(3)
    for field in (
        _s(f"out_is0FpRdAddr_{i}_ren", DIR_OUT, 1),
        _s(f"out_is0FpRdAddr_{i}_addr", DIR_OUT, 8),
        _s(f"out_is0FpRdAddr_{i}_robIdx_flag", DIR_OUT, 1),
        _s(f"out_is0FpRdAddr_{i}_robIdx_value", DIR_OUT, 8),
        _s(f"out_is0FpRdAddr_{i}_robIdx_isFormer", DIR_OUT, 1),
        _s(f"out_is0FpRdAddr_{i}_chanelIdx", DIR_OUT, 3),
    )
)


# ---------------------------------------------------------------------------
# Wakeup channel
# ---------------------------------------------------------------------------

WAKEUP_PORTS: tuple[PortSpec, ...] = (
    _s("out_fpWbM2Wakeup_wen", DIR_OUT, 1),
    _s("out_fpWbM2Wakeup_pdest", DIR_OUT, 8),
    _s("out_fpWbM2Wakeup_loadDependency_0", DIR_OUT, 2),
    _s("out_fpWbM2Wakeup_loadDependency_1", DIR_OUT, 2),
    _s("out_fpWbM2Wakeup_loadDependency_2", DIR_OUT, 2),
    _s("out_fpWbM4Wakeup_wen", DIR_OUT, 1),
    _s("out_fpWbM4Wakeup_pdest", DIR_OUT, 8),
    _s("out_fpWbM4Wakeup_isLoad", DIR_OUT, 1),
    _s("out_fpWbM2WakeupIs1Lat", DIR_OUT, 1),
)


# ---------------------------------------------------------------------------
# ex0 execute-entry mirror
# ---------------------------------------------------------------------------

EX0_PORTS: tuple[PortSpec, ...] = tuple(
    [
        _s("out_ex0_valid", DIR_OUT, 1),
        _s("out_ex0_bits_ctrl_robIdx_flag", DIR_OUT, 1),
        _s("out_ex0_bits_ctrl_robIdx_value", DIR_OUT, 8),
        _s("out_ex0_bits_ctrl_robIdx_isFormer", DIR_OUT, 1),
        _s("out_ex0_bits_ctrl_uopIdx", DIR_OUT, 3),
        _s("out_ex0_bits_ctrl_fuType", DIR_OUT, 32),
        _s("out_ex0_bits_ctrl_opcode", DIR_OUT, 12),
        _s("out_ex0_bits_ctrl_latency", DIR_OUT, 3),
        _s("out_ex0_bits_ctrl_fpWen", DIR_OUT, 1),
        _s("out_ex0_bits_ctrl_pdest", DIR_OUT, 8),
        _s("out_ex0_bits_ctrl_fflagsWen", DIR_OUT, 1),
        _s("out_ex0_bits_ctrl_frm", DIR_OUT, 3),
        _s("out_ex0_bits_ctrl_src12Rev", DIR_OUT, 1),
    ]
    + _outs("out_ex0_bits_data_src_", 64, 3)
    + _outs("out_ex0_bits_bypassCtrl_gpRen_", 1, 3)
    + _outs("out_ex0_bits_bypassCtrl_fpRen_", 1, 3)
    + _outs("out_ex0_bits_bypassCtrl_vpRen_", 1, 3)
    + [
        _s("out_ex0_bits_bypassCtrl_bypassSource_%d_idx" % i, DIR_OUT, 4)
        for i in range(3)
    ]
    + _outs("out_ex0_bits_bypassCtrl_bypassDelay_", 2, 3)
    + [
        _s("out_ex0_bits_bypassCtrl_fmaSrc3Wait", DIR_OUT, 2),
        _s("out_ex0_bits_bypassCtrl_fmaSrc3LoadM4", DIR_OUT, 1),
    ]
)


# ---------------------------------------------------------------------------
# Write-back channel
# ---------------------------------------------------------------------------

WRITEBACK_PORTS: tuple[PortSpec, ...] = (
    _s("out_fpWbNext_wen", DIR_OUT, 1),
    _s("out_fpWbNext_pdest", DIR_OUT, 8),
    _s("out_fpWbNext_data", DIR_OUT, 64),
    _s("out_robWbNext_valid", DIR_OUT, 1),
    _s("out_robWbNext_bits_robIdx_flag", DIR_OUT, 1),
    _s("out_robWbNext_bits_robIdx_value", DIR_OUT, 8),
    _s("out_robWbNext_bits_robIdx_isFormer", DIR_OUT, 1),
    _s("out_robWbNext_bits_fflags", DIR_OUT, 5),
)


# ---------------------------------------------------------------------------
# R-UNUSED / open observation-only ports
# ---------------------------------------------------------------------------

UNUSED_PORTS: tuple[PortSpec, ...] = (
    _s("out_outFuLat_0_valid", DIR_OUT, 1),
    _s("out_outFuLat_0_bits", DIR_OUT, 5),
)


# ---------------------------------------------------------------------------
# Binding and ownership
# ---------------------------------------------------------------------------

class PinOwnership:
    """Track who drives each real pin so a pin has exactly one driver."""

    def __init__(self) -> None:
        # pin name -> (role, owner)
        self._claims: dict[str, tuple[str, str]] = {}

    def claim(self, specs, role: str, owner: str) -> None:
        for spec in specs:
            previous = self._claims.get(spec.name)
            if previous is not None:
                prev_role, prev_owner = previous
                # Multiple passive observers are fine; two drivers are not.
                if role == "drive" or prev_role == "drive":
                    raise BundleError(
                        "pin %r already claimed by %s(%s); cannot also claim as "
                        "%s(%s)" % (spec.name, prev_owner, prev_role, owner, role)
                    )
            self._claims[spec.name] = (role, owner)

    def owner_of(self, pin: str):
        return self._claims.get(pin)

    def drivers(self) -> dict[str, str]:
        return {p: o for p, (r, o) in self._claims.items() if r == "drive"}




class PortBundle:
    """A Toffee ``Bundle`` bound to one channel of real DUT pins.

    ``Bundle.bind`` resolves every declared pin on the live native package and
    ``Field(pin, bits)`` makes Toffee re-check the exported width, so a missing
    field or a width drift fails at bind time. Direction is checked explicitly:
    every input channel refuses an output pin and vice versa. The bundle is also
    registered with ``PinOwnership`` so each real pin has exactly one owning
    channel and a duplicate driver is rejected instead of silently fighting.
    """

    def __init__(self, dut, specs, name: str, ownership: "PinOwnership",
                 role: str = "observe") -> None:
        self.name = name
        self.dut = dut
        self.specs = tuple(specs)
        self.role = role
        schema: dict[str, Field] = {}
        for spec in self.specs:
            signal = getattr(dut, spec.name, None)
            if signal is None:
                raise BundleError(
                    "bundle %r: real port %r is missing from the compiled package"
                    % (self.name, spec.name)
                )
            if spec.direction == DIR_IN and not bool(signal.IsInIO()):
                raise BundleError(
                    "bundle %r: port %r is not an input pin"
                    % (self.name, spec.name)
                )
            if spec.direction == DIR_OUT and not bool(signal.IsOutIO()):
                raise BundleError(
                    "bundle %r: port %r is not an output pin"
                    % (self.name, spec.name)
                )
            schema[spec.name] = Field(signal, spec.bits)
        # ``Bundle.bind`` validates the declared width through ``signal_width``.
        self.bundle = Bundle.bind(dut, schema, path=name)
        ownership.claim(self.specs, role, name)

    # -- value access -------------------------------------------------------
    def read(self, name: str) -> int:
        return int(self.bundle[name].value)

    def write(self, name: str, value: int) -> None:
        if self.role != "drive":
            raise BundleError(
                "bundle %r is an observer and must not drive %r" % (self.name, name)
            )
        self.bundle.drive({name: value})

    def snapshot(self) -> dict[str, int]:
        """Return an immutable scalar snapshot of the whole channel."""
        sampled = self.bundle.sample().as_dict()
        return {name: int(value) for name, value in sampled.items()}

    def pin_names(self) -> tuple[str, ...]:
        return tuple(spec.name for spec in self.specs)

    def fields(self):
        return self.bundle.fields


CHANNEL_SPECS = {
    "clock_reset": CLOCK_RESET_PORTS,
    "entry": ENTRY_PORTS,
    "flush": FLUSH_PORTS,
    "cancel": CANCEL_PORTS,
    "bypass": BYPASS_PORTS,
    "control": CONTROL_PORTS,
    "response": RESPONSE_PORTS,
    "readaddr": READADDR_PORTS,
    "wakeup": WAKEUP_PORTS,
    "ex0": EX0_PORTS,
    "writeback": WRITEBACK_PORTS,
    "unused": UNUSED_PORTS,
}

DRIVE_CHANNELS = ("clock_reset", "entry", "flush", "cancel", "bypass", "control")
OBSERVE_CHANNELS = ("response", "readaddr", "wakeup", "ex0", "writeback", "unused")


class IssuePipeBundle:
    """All real channels of ``IssuePipeFaluFmulFdiv_1`` as Toffee Bundles.

    The constructor binds every declared pin against the live native package
    before any test drives a value, so a missing field, wrong width, wrong
    direction or a second driver fails at the boundary instead of being masked
    by a silent zero. Input pins are exclusively owned by the drive channels and
    output pins by the observe channels.
    """

    def __init__(self, dut, ownership: PinOwnership | None = None) -> None:
        self.dut = dut
        self.ownership = ownership or PinOwnership()
        self.by_name: dict[str, PortBundle] = {}
        for channel, specs in CHANNEL_SPECS.items():
            role = "drive" if channel in DRIVE_CHANNELS else "observe"
            bundle = PortBundle(dut, specs, channel, self.ownership, role=role)
            self.by_name[channel] = bundle
            setattr(self, channel, bundle)
        self._assert_disjoint_ownership()

    def _assert_disjoint_ownership(self) -> None:
        """Fail if the channel declarations accidentally alias one real pin."""
        seen: dict[str, str] = {}
        for channel, bundle in self.by_name.items():
            for pin in bundle.pin_names():
                if pin in seen:
                    raise BundleError(
                        "pin %r is declared by both %r and %r"
                        % (pin, seen[pin], channel)
                    )
                seen[pin] = channel

    @property
    def entry_bundle(self):
        return self.by_name["entry"].bundle

    @property
    def observe(self) -> dict[str, "PortBundle"]:
        return {name: self.by_name[name] for name in OBSERVE_CHANNELS}

    @property
    def drive(self) -> dict[str, "PortBundle"]:
        return {name: self.by_name[name] for name in DRIVE_CHANNELS}

    def validate(self) -> tuple[str, ...]:
        """Return the declared pin names; binding already enforced validity."""
        names = []
        for bundle in self.by_name.values():
            names.extend(bundle.pin_names())
        return tuple(names)
