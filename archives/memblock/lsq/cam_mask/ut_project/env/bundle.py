"""Port Bundle mapping, direction/width checks and ownership for LqMaskModule.

The bundle binds the *actual exported ports* of the native
``DUTLqMaskModule`` package (``ut_project/dut/LqMaskModule/__init__.py``)
through Toffee's ``Bundle.bind`` with explicit ``Field(source, width)``
entries.  Missing fields, unexpected exported fields, width mismatches and
direction mismatches are hard errors: nothing is synthesized or padded with a
default zero.

Ownership boundaries (unique driver model):

* ``clock`` is owned by ``XCommClockBackend`` / the execution timing backend.
* The 11 data inputs (``io_wen_0..2``, ``io_waddr_0..2``, ``io_wdata_0..2``,
  ``io_violationMdata_0..1``) are driven by the single transaction ``SignalDriver``
  through ``LqMaskPortBundle.input_signals()``.  Toffee's reactor rejects a
  second driver claiming any of those leaves.
* The 112 combinational outputs (``io_violationMmask_0_0..55``,
  ``io_violationMmask_1_0..55``) are read-only observations owned by the
  monitor.  ``SignalDriver`` rejects any attempt to drive them because their
  ``IsOutIO()`` is true.

The port inventory and widths follow ``ut_project/docs/spec/design/LqMaskModule.md``
(interface section) and the generated native package; the 112 output leaves
are kept exact (two query ports x 56 slots x 1 bit) and are not packed or
widened here.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import Bundle, Field

# ---------------------------------------------------------------------------
# Geometry and legal-domain constants (design spec interface section)
# ---------------------------------------------------------------------------

NUM_SLOTS = 56
NUM_BANKS = 8
SLOTS_PER_BANK = 7
NUM_WRITE_PORTS = 3
NUM_QUERY_PORTS = 2
ADDR_WIDTH = 6
MASK_WIDTH = 16
FULL_MASK = (1 << MASK_WIDTH) - 1
SLOT_MASK = (1 << NUM_SLOTS) - 1

CLOCK_PORT = "clock"

#: Legal write address range 0..55; 56..63 are out of domain and never driven
#: by legal tests (see verification spec X-OOB-WADDR).
MAX_LEGAL_SLOT = NUM_SLOTS - 1


def write_port_name(kind: str, port: int) -> str:
    """Return the real exported write-port pin name for ``kind`` in wen/waddr/wdata."""
    if kind not in {"wen", "waddr", "wdata"}:
        raise ValueError(f"unknown write pin kind: {kind!r}")
    if not 0 <= port < NUM_WRITE_PORTS:
        raise ValueError(f"write port must be in 0..{NUM_WRITE_PORTS - 1}, got {port!r}")
    return f"io_{kind}_{port}"


def query_data_port_name(port: int) -> str:
    """Return the real exported query-data pin name for query port ``port``."""
    if not 0 <= port < NUM_QUERY_PORTS:
        raise ValueError(f"query port must be in 0..{NUM_QUERY_PORTS - 1}, got {port!r}")
    return f"io_violationMdata_{port}"


def query_mask_port_name(port: int, slot: int) -> str:
    """Return the real exported 56-bit-comparison output pin name."""
    if not 0 <= port < NUM_QUERY_PORTS:
        raise ValueError(f"query port must be in 0..{NUM_QUERY_PORTS - 1}, got {port!r}")
    if not 0 <= slot < NUM_SLOTS:
        raise ValueError(f"slot must be in 0..{NUM_SLOTS - 1}, got {slot!r}")
    return f"io_violationMmask_{port}_{slot}"


@dataclass(frozen=True)
class PortSpec:
    """Expected exported port contract: width, direction and unique owner."""

    name: str
    width: int
    direction: str  # "input" or "output"
    owner: str  # "backend", "driver" or "monitor"


class PortBindingError(ValueError):
    """Raised when the exported DUT port surface does not match the Bundle contract."""


class BundleOwnershipError(RuntimeError):
    """Raised on duplicate/missing ownership claims for exported ports."""


def _build_port_specs() -> tuple[PortSpec, ...]:
    specs: list[PortSpec] = [
        PortSpec(CLOCK_PORT, 1, "input", "backend"),
    ]
    for port in range(NUM_WRITE_PORTS):
        specs.append(PortSpec(write_port_name("wen", port), 1, "input", "driver"))
        specs.append(PortSpec(write_port_name("waddr", port), ADDR_WIDTH, "input", "driver"))
        specs.append(PortSpec(write_port_name("wdata", port), MASK_WIDTH, "input", "driver"))
    for port in range(NUM_QUERY_PORTS):
        specs.append(PortSpec(query_data_port_name(port), MASK_WIDTH, "input", "driver"))
    for port in range(NUM_QUERY_PORTS):
        for slot in range(NUM_SLOTS):
            specs.append(PortSpec(query_mask_port_name(port, slot), 1, "output", "monitor"))
    return tuple(specs)


PORT_SPECS: tuple[PortSpec, ...] = _build_port_specs()
PORT_SPECS_BY_NAME: Mapping[str, PortSpec] = MappingProxyType(
    {spec.name: spec for spec in PORT_SPECS}
)
OWNERSHIP: Mapping[str, str] = MappingProxyType(
    {spec.name: spec.owner for spec in PORT_SPECS}
)

if len(PORT_SPECS_BY_NAME) != len(PORT_SPECS):
    raise BundleOwnershipError("duplicate exported port names in port specification")


def expected_port_names() -> tuple[str, ...]:
    """Return all 124 expected exported pin names in deterministic order."""
    return tuple(spec.name for spec in PORT_SPECS)


def port_schema() -> dict[str, Any]:
    """Return the Toffee Bundle schema for all actual exported ports.

    Field names group the physical pins by channel, but every leaf keeps its
    real exported pin name and width.  The callable returns fresh Field nodes
    so repeated binds do not share mutable state.
    """
    return {
        "clock": Field(CLOCK_PORT, 1),
        "write": {
            "wen": tuple(
                Field(write_port_name("wen", port), 1)
                for port in range(NUM_WRITE_PORTS)
            ),
            "waddr": tuple(
                Field(write_port_name("waddr", port), ADDR_WIDTH)
                for port in range(NUM_WRITE_PORTS)
            ),
            "wdata": tuple(
                Field(write_port_name("wdata", port), MASK_WIDTH)
                for port in range(NUM_WRITE_PORTS)
            ),
        },
        "query": {
            "data": tuple(
                Field(query_data_port_name(port), MASK_WIDTH)
                for port in range(NUM_QUERY_PORTS)
            ),
        },
        "result": {
            "mmask": tuple(
                tuple(
                    Field(query_mask_port_name(port, slot), 1)
                    for slot in range(NUM_SLOTS)
                )
                for port in range(NUM_QUERY_PORTS)
            ),
        },
    }


def _signal_width(signal: Any) -> int:
    """Return the real exported width, normalizing single-bit 0 width to 1."""
    getter = getattr(signal, "W", None)
    if not callable(getter):
        raise PortBindingError(f"bound port {signal!r} does not expose W()")
    raw = int(getter())
    if raw < 0:
        raise PortBindingError(f"bound port {signal!r} reports negative width {raw}")
    return 1 if raw == 0 else raw


def _signal_direction(signal: Any) -> str:
    """Return "input" or "output" from the real exported XData direction."""
    getter = getattr(signal, "IsOutIO", None)
    if not callable(getter):
        raise PortBindingError(f"bound port {signal!r} does not expose IsOutIO()")
    return "output" if bool(getter()) else "input"


def actual_port_names(dut: Any) -> tuple[str, ...]:
    """Enumerate the real exported port names from the native DUT XPort."""
    xport_getter = getattr(dut, "GetXPort", None)
    if not callable(xport_getter):
        raise PortBindingError("DUT does not expose GetXPort(); cannot verify port inventory")
    xport = xport_getter()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        raise PortBindingError("DUT XPort does not expose GetKeys(); cannot verify port inventory")
    names = tuple(str(name) for name in get_keys())
    if not names:
        raise PortBindingError("DUT XPort reported an empty port inventory")
    return names


def validate_port_surface(dut: Any) -> tuple[PortSpec, ...]:
    """Check the real exported port inventory, widths and directions.

    Raises:
        PortBindingError: on any missing/unexpected port, width mismatch or
            direction mismatch.  No default-zero substitution is performed.
    """
    actual = actual_port_names(dut)
    expected = expected_port_names()
    actual_set = set(actual)
    expected_set = set(expected)
    missing = sorted(expected_set - actual_set)
    unexpected = sorted(actual_set - expected_set)
    if missing or unexpected:
        parts = []
        if missing:
            parts.append(f"missing exported ports: {missing}")
        if unexpected:
            parts.append(f"unexpected exported ports: {unexpected}")
        raise PortBindingError("; ".join(parts))
    if len(actual) != len(expected):
        raise PortBindingError(
            f"exported port count mismatch: expected={len(expected)}, actual={len(actual)}"
        )
    for name in expected:
        spec = PORT_SPECS_BY_NAME[name]
        try:
            signal = getattr(dut, name)
        except AttributeError as error:
            raise PortBindingError(f"missing exported port attribute: {name}") from error
        width = _signal_width(signal)
        if width != spec.width:
            raise PortBindingError(
                f"{name} width mismatch: expected={spec.width}, actual={width}"
            )
        direction = _signal_direction(signal)
        if direction != spec.direction:
            raise PortBindingError(
                f"{name} direction mismatch: expected={spec.direction}, actual={direction}"
            )
    return PORT_SPECS


class LqMaskPortBundle:
    """Validated live Bundle over the real exported LqMaskModule ports."""

    def __init__(self, dut: Any, *, path: str = "lqmask") -> None:
        if dut is None:
            raise PortBindingError("LqMaskPortBundle requires a real native DUT")
        self.dut = dut
        self.specs = validate_port_surface(dut)
        try:
            self.bundle = Bundle.bind(dut, port_schema(), path=path)
        except Exception as error:  # re-raise as explicit binding error
            raise PortBindingError(f"failed to bind LqMaskModule port bundle: {error}") from error
        self.clock = self.bundle["clock"]
        self.write = self.bundle["write"]
        self.query = self.bundle["query"]
        self.result = self.bundle["result"]
        self._verify_leaves()

    def _verify_leaves(self) -> None:
        leaves = list(self.bundle.leaves())
        if len(leaves) != len(PORT_SPECS):
            raise PortBindingError(
                f"bundle leaf count mismatch: expected={len(PORT_SPECS)}, actual={len(leaves)}"
            )
        bound = {id(signal) for _, signal in leaves}
        actual = {id(getattr(self.dut, spec.name)) for spec in PORT_SPECS}
        if bound != actual:
            raise PortBindingError("bundle leaves do not cover the real exported port set exactly")

    def ownership(self) -> Mapping[str, str]:
        """Return the unique owner assignment for every exported port."""
        return OWNERSHIP

    def input_signals(self) -> tuple[Any, ...]:
        """Return the 11 data input signals owned by the single driver.

        The clock port is deliberately excluded: it is owned by the execution
        backend's ``XCommClockBackend``.
        """
        return tuple(
            getattr(self.dut, spec.name)
            for spec in self.specs
            if spec.owner == "driver"
        )

    def output_signals(self) -> tuple[Any, ...]:
        """Return the 112 read-only output leaves owned by the monitor."""
        return tuple(
            getattr(self.dut, spec.name)
            for spec in self.specs
            if spec.owner == "monitor"
        )

    def check_ownership(self, claims: Mapping[str, str]) -> None:
        """Verify an ownership claim table has exactly one owner per port.

        Args:
            claims: mapping of port name -> non-empty owner identifier.

        Raises:
            BundleOwnershipError: if any expected port is unclaimed, unknown
                ports are claimed, an owner is empty, or the claim conflicts
                with the declared unique ownership boundary.
        """
        expected = set(PORT_SPECS_BY_NAME)
        seen = set(claims)
        unknown = sorted(seen - expected)
        missing = sorted(expected - seen)
        if unknown:
            raise BundleOwnershipError(f"ownership claims reference unknown ports: {unknown}")
        if missing:
            raise BundleOwnershipError(f"ownership claims miss exported ports: {missing}")
        for name, owner in claims.items():
            if not isinstance(owner, str) or not owner.strip():
                raise BundleOwnershipError(f"port {name} has an empty owner claim")
            if owner != OWNERSHIP[name]:
                raise BundleOwnershipError(
                    f"port {name} ownership conflict: expected={OWNERSHIP[name]!r}, claimed={owner!r}"
                )

    def sample(self):
        """Return an immutable snapshot of all 124 bound ports."""
        return self.bundle.sample()
