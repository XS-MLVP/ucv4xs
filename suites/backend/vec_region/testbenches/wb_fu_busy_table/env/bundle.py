"""Port bundle and ownership contract for the real WbFuBusyTable DUT.

The bundle maps the eight exported ports to named fields and checks the contract
that the design specification requires (two independent channels, one clock,
one asynchronous reset, two 12-bit registered window outputs):

* ``missing``   - a required port is absent from the live DUT, or a bundle field
  was dropped from the schema; binding raises instead of zero-filling.
* ``direction`` - an input is observed as output (or the reverse); binding
  raises so a driver cannot accidentally write an output pin.
* ``width``     - the exported pin width disagrees with the confirmed contract.
* ``duplicate`` - two field names resolve to the same physical pin.
* ``claim``     - a port is claimed twice by different owners, or an unknown
  port is claimed.

Nothing here infers behaviour from the RTL.  The field set, directions and
widths come from ``docs/spec/design/WbFuBusyTable.md``; the live pins are the
actual ``dut/WbFuBusyTable`` export.
"""

from __future__ import annotations

from toffee import Bundle, Field
from toffee.data import signal_width


INPUT = "input"
OUTPUT = "output"

#: Confirmed bundle contract: field name -> (width, direction).
#: Source: docs/spec/design/WbFuBusyTable.md (OBS-BUSY3/4, OBS-INDEX3/4,
#: OBS-VALID, OBS-CTRL) and the provided I/O appendix.
PORT_SPEC = {
    "clock": (1, INPUT),
    "reset": (1, INPUT),
    "in_fromIssueQueue_3_valid": (1, INPUT),
    "in_fromIssueQueue_3_bits": (4, INPUT),
    "in_fromIssueQueue_4_valid": (1, INPUT),
    "in_fromIssueQueue_4_bits": (4, INPUT),
    "out_fuBusyTable_3": (12, OUTPUT),
    "out_fuBusyTable_4": (12, OUTPUT),
}

INPUT_PORTS = tuple(name for name, (_, direction) in PORT_SPEC.items() if direction == INPUT)
OUTPUT_PORTS = tuple(name for name, (_, direction) in PORT_SPEC.items() if direction == OUTPUT)


class PortContractError(AssertionError):
    """The live DUT ports do not satisfy the confirmed bundle contract."""


class PortClaimError(PortContractError):
    """A port was driven by more than one owner or claimed with a wrong role."""


def _direction_of(pin):
    """Return ``input``/``output`` for an XData-like pin, or raise."""
    is_in = getattr(pin, "IsInIO", None)
    is_out = getattr(pin, "IsOutIO", None)
    if callable(is_in) and callable(is_out):
        if is_in():
            return INPUT
        if is_out():
            return OUTPUT
    io_type = getattr(pin, "mIOType", None)
    if io_type is not None:
        try:
            io_type = int(io_type)
        except (TypeError, ValueError):
            io_type = None
        if io_type == 0:
            return INPUT
        if io_type == 1:
            return OUTPUT
    raise PortContractError(f"cannot determine direction of live pin {pin!r}")


def _width_of(pin):
    try:
        return signal_width(pin)
    except Exception as error:  # noqa: BLE001 - surface the original reason
        raise PortContractError(f"cannot determine width of live pin {pin!r}: {error}") from error


def _live_pins(dut):
    """Resolve every contracted pin from the live DUT, reporting all absences."""
    missing = []
    pins = {}
    for name in PORT_SPEC:
        try:
            pins[name] = getattr(dut, name)
        except AttributeError:
            missing.append(name)
    if missing:
        raise PortContractError(
            "missing DUT port(s) required by the bundle contract: "
            f"{missing}; contract ports are {sorted(PORT_SPEC)}"
        )
    return pins


def _extra_leaf_ports(dut):
    """Return exported leaf ports not present in the contract.

    Sub-port aliases created by the picker have ``GetKeys``; only real pin
    leaves (``IsInIO``/``IsOutIO``) are compared, so a wrong interface expansion
    cannot slip through unnoticed.
    """
    get_xport = getattr(dut, "GetXPort", None)
    if not callable(get_xport):
        return {}
    try:
        xport = get_xport()
        keys = list(xport.GetKeys())
    except Exception:  # noqa: BLE001 - a missing port map is not an interface pass
        return {}
    extra = {}
    for key in keys:
        if key in PORT_SPEC:
            continue
        try:
            node = xport.Get(key)
        except Exception:  # noqa: BLE001
            continue
        if hasattr(node, "GetKeys"):
            continue
        if callable(getattr(node, "IsInIO", None)) and callable(getattr(node, "IsOutIO", None)):
            extra[key] = node
    return extra


def validate_port_contract(dut):
    """Check completeness, direction, width and unique physical ownership."""
    pins = _live_pins(dut)

    aliases = {}
    for name, pin in pins.items():
        key = id(pin)
        if key in aliases:
            raise PortContractError(
                f"ports {aliases[key]!r} and {name!r} resolve to the same physical pin; "
                "duplicate driver/observation ownership is not allowed"
            )
        aliases[key] = name

    problems = []
    for name, (width, direction) in PORT_SPEC.items():
        pin = pins[name]
        actual_width = _width_of(pin)
        actual_direction = _direction_of(pin)
        if actual_width != width:
            problems.append(f"{name}: width {actual_width} != contract {width}")
        if actual_direction != direction:
            problems.append(f"{name}: direction {actual_direction} != contract {direction}")
    if problems:
        raise PortContractError("DUT port contract mismatch: " + "; ".join(problems))

    extra = _extra_leaf_ports(dut)
    if extra:
        raise PortContractError(
            "DUT exports port(s) outside the confirmed bundle contract: "
            f"{sorted(extra)}; refusing to silently widen the interface"
        )
    return pins


class PortOwnership:
    """Single-owner claim registry for the contracted ports.

    Drivers and samplers claim the ports they own.  Claiming an already claimed
    port, a wrong-direction role or an unknown port raises immediately, so a
    duplicate driver cannot silently overwrite another component's pin.
    """

    def __init__(self):
        self._claims = {}

    def claim(self, name, owner, *, direction=None):
        spec = PORT_SPEC.get(name)
        if spec is None:
            raise PortClaimError(f"unknown port {name!r}; contract ports are {sorted(PORT_SPEC)}")
        if direction is not None and spec[1] != direction:
            raise PortClaimError(
                f"port {name!r} has direction {spec[1]}, cannot claim it as {direction}"
            )
        previous = self._claims.get(name)
        if previous is not None:
            raise PortClaimError(
                f"port {name!r} already claimed by {previous!r}; "
                f"duplicate driver/claim by {owner!r} is rejected"
            )
        self._claims[name] = owner
        return name

    def claim_all(self, owner, names, *, direction=None):
        for name in names:
            self.claim(name, owner, direction=direction)
        return tuple(names)

    def release(self, name, *, owner=None):
        if name not in self._claims:
            raise PortClaimError(f"port {name!r} is not claimed")
        if owner is not None and self._claims[name] != owner:
            raise PortClaimError(
                f"port {name!r} is claimed by {self._claims[name]!r}, not {owner!r}"
            )
        return self._claims.pop(name)

    def owner(self, name):
        return self._claims.get(name)

    def claims(self):
        return dict(self._claims)

    def unclaimed(self):
        return tuple(name for name in PORT_SPEC if name not in self._claims)

    def require_complete(self, allowed=()):
        leftover = [name for name in self.unclaimed() if name not in set(allowed)]
        if leftover:
            raise PortClaimError(f"ports left without an owner: {leftover}")


class WbFuBusyTableBundle(Bundle):
    """Live view over exactly the contracted WbFuBusyTable ports."""

    @classmethod
    def bind_dut(cls, dut):
        """Bind to a live DUT after validating the full port contract."""
        validate_port_contract(dut)
        schema = {
            name: Field(name, width=width)
            for name, (width, _direction) in PORT_SPEC.items()
        }
        return cls.bind(dut, schema, path="wbfubusytable")

    def input_pins(self):
        return {name: self[name] for name in INPUT_PORTS}

    def output_pins(self):
        return {name: self[name] for name in OUTPUT_PORTS}

    def direction(self, name):
        return PORT_SPEC[name][1]

    def width(self, name):
        return PORT_SPEC[name][0]
