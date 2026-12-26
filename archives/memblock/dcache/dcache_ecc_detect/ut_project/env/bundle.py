"""Toffee Bundle wrapper for the real exported DCacheEccDetect ports.

This module maps the five physical pins exported by the generated native DUT
(dut.DCacheEccDetect.DUTDCacheEccDetect) to a Toffee Bundle and owns the
field/direction/width/ownership checks required by the environment stage.

Real exported interface (see ut_project/docs/spec/design/DCacheEccDetect.md):

    input  [21:0] io_encoded
    input         io_valid
    output [15:0] io_errorMask
    output        io_correctable
    output        io_uncorrectable

Contract enforced by bind() and claim():

* A missing physical port raises MissingPortError; it is never silently
  replaced with a zero-filled local placeholder.
* A port whose actual XData width or direction disagrees with the design spec
  raises WidthMismatchError / DirectionMismatchError.
* An unexpected extra XData port on the exported DUT interface raises
  UnexpectedPortError so unobserved interface growth cannot pass silently.
* Each input port has exactly one driving owner and each output port has
  exactly one observing owner. A duplicate drive or conflicting claim raises
  OwnershipConflictError; ownership is checked before every pin write and
  every claimed output read.
* Pin values are written/read through the actual bound XData objects with
  explicit range checks; values are never truncated or padded with zeros.
"""

from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Tuple

try:
    from toffee import Bundle
except ImportError:  # pragma: no cover - keeps static tools importable
    try:
        from toffee.bundle import Bundle
    except ImportError:
        class Bundle:  # type: ignore[no-redef]
            """Minimal stand-in only used when the Toffee runtime is absent."""


class BundleContractError(ValueError):
    """Base error for Bundle port-map and ownership violations."""


class BundleNotBoundError(BundleContractError):
    """Raised when the Bundle is used before binding to a real DUT."""


class UnknownPortError(BundleContractError):
    """Raised when a caller names a port that is not part of this contract."""


class MissingPortError(BundleContractError):
    """Raised when a required physical DUT port is absent (no zero fill)."""


class UnexpectedPortError(BundleContractError):
    """Raised when the DUT exports an unexpected extra XData port."""


class WidthMismatchError(BundleContractError):
    """Raised when an exported port width differs from the design contract."""


class DirectionMismatchError(BundleContractError):
    """Raised when a port direction differs from the design contract."""


class OwnershipConflictError(BundleContractError):
    """Raised on duplicate drive claims or conflicting port ownership."""


@dataclass(frozen=True)
class PortSpec:
    """Static contract for one physical DUT port."""

    name: str
    direction: str  # "input" or "output"
    width: int
    description: str


@dataclass(frozen=True)
class PortClaim:
    """Unique ownership record for a bound port."""

    port: str
    owner: str
    mode: str  # "drive" for inputs, "observe" for outputs


@dataclass(frozen=True)
class DutSnapshot:
    """Immutable snapshot read from the real bound DUT pins."""

    io_encoded: int
    io_valid: int
    io_errorMask: int
    io_correctable: int
    io_uncorrectable: int


# Authoritative port map for the generated DCacheEccDetect top.
PORT_SPECS: Tuple[PortSpec, ...] = (
    PortSpec(
        name="io_encoded",
        direction="input",
        width=22,
        description=(
            "Encoded ECC word: data[15:0], Hamming parity[20:16], "
            "overall parity[21] (inferred layout from design spec)."
        ),
    ),
    PortSpec(
        name="io_valid",
        direction="input",
        width=1,
        description="Combinational output enable level; 0 forces all outputs clear.",
    ),
    PortSpec(
        name="io_errorMask",
        direction="output",
        width=16,
        description="16-bit data-bit error mask; one-hot for single data-bit errors, else 0.",
    ),
    PortSpec(
        name="io_correctable",
        direction="output",
        width=1,
        description="Valid correctable single-bit error classification.",
    ),
    PortSpec(
        name="io_uncorrectable",
        direction="output",
        width=1,
        description="Valid uncorrectable double-bit error classification.",
    ),
)

PORT_MAP: Mapping[str, PortSpec] = {spec.name: spec for spec in PORT_SPECS}
INPUT_PORTS: Tuple[str, ...] = tuple(
    spec.name for spec in PORT_SPECS if spec.direction == "input"
)
OUTPUT_PORTS: Tuple[str, ...] = tuple(
    spec.name for spec in PORT_SPECS if spec.direction == "output"
)
ALL_PORTS: Tuple[str, ...] = tuple(spec.name for spec in PORT_SPECS)


def _name_list(raw) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    try:
        return [str(item) for item in raw]
    except TypeError:
        return []


def _port_width(port) -> int:
    raw_width = None
    width_fn = getattr(port, "W", None)
    if callable(width_fn):
        raw_width = int(width_fn())
    else:
        for attr in ("mWidth", "width"):
            if hasattr(port, attr):
                raw_width = int(getattr(port, attr))
                break
    if raw_width is None:
        raise WidthMismatchError(
            f"bound port {port!r} exposes no readable width (W()/mWidth); refusing zero fill"
        )
    # The generated wrapper creates scalar 1-bit XData pins with width 0
    # (xspcomm scalar convention); a zero width here means one bit, not a
    # missing field.
    return 1 if raw_width == 0 else raw_width


def _port_direction(port) -> str:
    actual = getattr(port, "mIOType", None)
    port_type = type(port)
    in_value = getattr(port_type, "In", None)
    out_value = getattr(port_type, "Out", None)
    if actual is None:
        raise DirectionMismatchError(
            f"bound port {port!r} exposes no mIOType; cannot establish direction"
        )
    if in_value is not None and actual == in_value:
        return "input"
    if out_value is not None and actual == out_value:
        return "output"
    try:
        if int(actual) == int(in_value):
            return "input"
        if int(actual) == int(out_value):
            return "output"
    except (TypeError, ValueError):
        pass
    raise DirectionMismatchError(
        f"bound port {port!r} has unsupported mIOType={actual!r}"
    )


def _is_xdata_like(obj) -> bool:
    return hasattr(obj, "mWidth") or callable(getattr(obj, "W", None))


def _resolve_xport(dut):
    getter = getattr(dut, "GetXPort", None)
    if callable(getter):
        try:
            port = getter()
        except TypeError:
            port = None
        if port is not None:
            return port
    for attr in ("xport", "io"):
        port = getattr(dut, attr, None)
        if port is not None and hasattr(port, "Get"):
            return port
    return None


class DCacheEccDetectBundle(Bundle):
    """Bundle binding the real DCacheEccDetect ports with unique ownership.

    bind(dut) verifies the complete exported interface against PORT_SPECS and
    stores the real XData handles as attributes (for example
    bundle.io_encoded). No missing field is ever substituted with a zero value
    or a synthetic signal.
    """

    def __init__(self, dut=None):
        # Installed Toffee Bundle is a structured-field container; this class
        # uses explicit validated XData handles instead, so it initializes its
        # own state and does not request fields before bind() has verified the
        # real exported ports.
        object.__setattr__(self, "_bound", False)
        object.__setattr__(self, "_dut", None)
        object.__setattr__(self, "_ports", {})
        object.__setattr__(self, "_claims", {})

    # ------------------------------------------------------------------
    # Binding and structural validation
    # ------------------------------------------------------------------
    def bind(self, dut):
        """Bind and validate every real exported port with no zero fill."""
        if dut is None:
            raise MissingPortError("cannot bind Bundle to None DUT")
        xport = _resolve_xport(dut)
        if xport is None:
            raise MissingPortError(
                "DUT exposes no XPort (GetXPort()/xport); cannot bind actual ports"
            )
        # Combinational DUT: configure immediate pin writes so an input vector
        # is visible to evaluation without waiting for a clock edge.
        as_imm = getattr(xport, "AsImmWrite", None)
        if callable(as_imm):
            as_imm()

        exported_names: List[str] = []
        get_keys = getattr(xport, "GetKeys", None)
        if callable(get_keys):
            try:
                exported_names = _name_list(get_keys())
            except Exception:
                exported_names = []

        # Normalize exported names; some wrappers expose an io_ subport or
        # dotted names, so accept only names that resolve to the real pins.
        normalized_exported: Dict[str, object] = {}
        for raw_name in exported_names:
            candidate = raw_name
            if candidate not in PORT_MAP:
                tail = candidate.rsplit(".", 1)[-1]
                if tail in PORT_MAP:
                    candidate = tail
                elif "io_" + candidate in PORT_MAP:
                    candidate = "io_" + candidate
            try:
                xport_port = xport.Get(raw_name)
            except Exception:
                xport_port = None
            if xport_port is not None and not _is_xdata_like(xport_port):
                xport_port = None
            if candidate in PORT_MAP:
                normalized_exported[candidate] = xport_port
            elif xport_port is not None and _is_xdata_like(xport_port):
                raise UnexpectedPortError(
                    f"unexpected exported DUT port {raw_name!r}; update the "
                    f"verified Bundle map before using it"
                )

        resolved: Dict[str, object] = {}
        missing = []
        for spec in PORT_SPECS:
            port = normalized_exported.get(spec.name)
            if port is None:
                direct = getattr(dut, spec.name, None)
                if direct is not None and _is_xdata_like(direct):
                    port = direct
            if port is None:
                missing.append(spec.name)
                continue
            actual_width = _port_width(port)
            if actual_width != spec.width:
                raise WidthMismatchError(
                    f"port {spec.name!r} width mismatch: bundle expects "
                    f"{spec.width}, actual exported XData has {actual_width}"
                )
            actual_direction = _port_direction(port)
            if actual_direction != spec.direction:
                raise DirectionMismatchError(
                    f"port {spec.name!r} direction mismatch: bundle expects "
                    f"{spec.direction}, actual exported XData is {actual_direction}"
                )
            resolved[spec.name] = port

        if missing:
            raise MissingPortError(
                "missing required exported DUT port(s): " + ", ".join(sorted(missing))
                + "; refusing to fill with zeros"
            )

        ports = dict(resolved)
        object.__setattr__(self, "_dut", dut)
        object.__setattr__(self, "_ports", ports)
        object.__setattr__(self, "_claims", {})
        object.__setattr__(self, "_bound", True)
        for name, port in ports.items():
            object.__setattr__(self, name, port)
        return self

    @property
    def bound(self) -> bool:
        return bool(self._bound)

    @property
    def ports(self) -> Mapping[str, object]:
        """Read-only mapping of verified port name to actual XData handle."""
        return dict(self._ports)

    def spec(self, port_name: str) -> PortSpec:
        try:
            return PORT_MAP[port_name]
        except KeyError as exc:
            raise UnknownPortError(f"unknown DUT port {port_name!r}") from exc

    # ------------------------------------------------------------------
    # Unique ownership / claims
    # ------------------------------------------------------------------
    def claim(self, port_name: str, owner: str, mode: str = "drive") -> PortClaim:
        """Claim a port for exclusive driving or observation.

        Inputs are claimed with mode='drive'; outputs with mode='observe'.
        A second claim on the same port (even by the same owner) is rejected
        as a duplicate drive or conflicting claim.
        """
        if not self._bound:
            raise BundleNotBoundError("bind(dut) must run before claim()")
        spec = self.spec(port_name)
        if not isinstance(owner, str) or not owner.strip():
            raise OwnershipConflictError(
                f"port {port_name!r} claim requires a non-empty owner name"
            )
        if mode not in ("drive", "observe"):
            raise OwnershipConflictError(
                f"port {port_name!r} unsupported claim mode {mode!r}; "
                f"expected 'drive' or 'observe'"
            )
        expected_mode = "drive" if spec.direction == "input" else "observe"
        if mode != expected_mode:
            raise DirectionMismatchError(
                f"port {port_name!r} is {spec.direction} and must be claimed "
                f"with mode={expected_mode!r}, got {mode!r}"
            )
        existing = self._claims.get(port_name)
        if existing is not None:
            raise OwnershipConflictError(
                f"port {port_name!r} already claimed by {existing.owner!r} "
                f"({existing.mode}); duplicate claim by {owner!r} rejected"
            )
        claim = PortClaim(port=port_name, owner=owner, mode=mode)
        self._claims[port_name] = claim
        return claim

    def claim_inputs(self, owner: str) -> Tuple[PortClaim, ...]:
        return tuple(self.claim(name, owner, "drive") for name in INPUT_PORTS)

    def claim_outputs(self, owner: str) -> Tuple[PortClaim, ...]:
        return tuple(self.claim(name, owner, "observe") for name in OUTPUT_PORTS)

    def owner_of(self, port_name: str) -> Optional[PortClaim]:
        return self._claims.get(port_name)

    @property
    def claims(self) -> Mapping[str, PortClaim]:
        return dict(self._claims)

    # ------------------------------------------------------------------
    # Explicit pin access through real bound XData handles
    # ------------------------------------------------------------------
    def _require_bound(self):
        if not self._bound:
            raise BundleNotBoundError("Bundle is not bound to a real DUT")

    def _require_claim(self, port_name: str, owner: Optional[str], mode: str):
        claim = self._claims.get(port_name)
        if claim is None:
            raise OwnershipConflictError(
                f"port {port_name!r} has no {mode} owner; claim it before access"
            )
        if claim.mode != mode:
            raise OwnershipConflictError(
                f"port {port_name!r} is claimed for {claim.mode}, not {mode}"
            )
        if owner is not None and claim.owner != owner:
            raise OwnershipConflictError(
                f"port {port_name!r} is owned by {claim.owner!r}; "
                f"{owner!r} cannot {mode} it"
            )
        return claim

    @staticmethod
    def _read_port_value(port) -> int:
        value = getattr(port, "value", None)
        if value is None:
            value = port.U()
        return int(value)

    def write(self, port_name: str, value: int, owner: Optional[str] = None) -> int:
        """Drive one claimed input pin with an in-range raw integer value."""
        self._require_bound()
        spec = self.spec(port_name)
        if spec.direction != "input":
            raise DirectionMismatchError(
                f"cannot write output port {port_name!r} through Bundle.write"
            )
        self._require_claim(port_name, owner, "drive")
        if not isinstance(value, int):
            raise ValueError(
                f"port {port_name!r} requires an int value, got {type(value).__name__}"
            )
        if value < 0 or value >= (1 << spec.width):
            raise ValueError(
                f"port {port_name!r} value {value} out of range for "
                f"{spec.width}-bit unsigned field; refusing truncation"
            )
        self._ports[port_name].value = value
        return value

    def read(self, port_name: str, owner: Optional[str] = None) -> int:
        """Read one claimed output pin without masking or zero fill."""
        self._require_bound()
        spec = self.spec(port_name)
        if spec.direction != "output":
            raise DirectionMismatchError(
                f"Bundle.read is for output ports; {port_name!r} is {spec.direction}"
            )
        self._require_claim(port_name, owner, "observe")
        raw = self._read_port_value(self._ports[port_name])
        if raw < 0 or raw >= (1 << spec.width):
            raise WidthMismatchError(
                f"observed {port_name!r} value {raw} exceeds {spec.width} bits"
            )
        return raw

    def read_input(self, port_name: str) -> int:
        """Read back the present value of a bound input pin (snapshot helper)."""
        self._require_bound()
        spec = self.spec(port_name)
        if spec.direction != "input":
            raise DirectionMismatchError(
                f"{port_name!r} is not an input port"
            )
        return self._read_port_value(self._ports[port_name])

    def snapshot(self, owner: Optional[str] = None, require_claim: bool = True) -> DutSnapshot:
        """Capture one consistent snapshot of all real exported pin values."""
        values = {}
        for spec in PORT_SPECS:
            if spec.direction == "input":
                values[spec.name] = self.read_input(spec.name)
            else:
                if require_claim:
                    values[spec.name] = self.read(spec.name, owner=owner)
                else:
                    raw = self._read_port_value(self._ports[spec.name])
                    if raw < 0 or raw >= (1 << spec.width):
                        raise WidthMismatchError(
                            f"observed {spec.name!r} value {raw} exceeds {spec.width} bits"
                        )
                    values[spec.name] = raw
        return DutSnapshot(**values)

    def output_snapshot(self, owner: Optional[str] = None, require_claim: bool = True) -> Dict[str, int]:
        """Capture the three real output pins as a fresh dict."""
        snapshot = self.snapshot(owner=owner, require_claim=require_claim)
        return {
            "io_errorMask": snapshot.io_errorMask,
            "io_correctable": snapshot.io_correctable,
            "io_uncorrectable": snapshot.io_uncorrectable,
        }

    def read_outputs(self, owner: Optional[str] = None, require_claim: bool = True) -> Dict[str, int]:
        return self.output_snapshot(owner=owner, require_claim=require_claim)

    def binding_report(self) -> List[Dict[str, object]]:
        """Return the verified mapping of fields, widths, directions and owners."""
        rows: List[Dict[str, object]] = []
        for spec in PORT_SPECS:
            port = self._ports.get(spec.name)
            claim = self._claims.get(spec.name)
            rows.append(
                {
                    "port": spec.name,
                    "direction": spec.direction,
                    "width": spec.width,
                    "bound": port is not None,
                    "actual_width": _port_width(port) if port is not None else None,
                    "actual_direction": _port_direction(port) if port is not None else None,
                    "owner": claim.owner if claim is not None else None,
                    "mode": claim.mode if claim is not None else None,
                }
            )
        return rows

    def unbind(self) -> None:
        """Drop claims and bound handles without touching the native DUT."""
        object.__setattr__(self, "_ports", {})
        object.__setattr__(self, "_claims", {})
        object.__setattr__(self, "_bound", False)
        for name in ALL_PORTS:
            if name in self.__dict__:
                object.__delattr__(self, name)

    def __getitem__(self, key: str):
        if key not in self._ports:
            raise UnknownPortError(f"unknown DUT port {key!r}")
        return self._ports[key]

    def __contains__(self, key) -> bool:
        return key in self._ports


__all__ = [
    "ALL_PORTS",
    "Bundle",
    "BundleContractError",
    "BundleNotBoundError",
    "DCacheEccDetectBundle",
    "DirectionMismatchError",
    "DutSnapshot",
    "INPUT_PORTS",
    "MissingPortError",
    "OUTPUT_PORTS",
    "OwnershipConflictError",
    "PORT_MAP",
    "PORT_SPECS",
    "PortClaim",
    "PortSpec",
    "UnexpectedPortError",
    "UnknownPortError",
    "WidthMismatchError",
]
