"""LoadUnitS3 port bundle: real exported ports, direction, width and ownership.

The bundle is built from the exported RTL module port declarations
(ut_project/dut/LoadUnitS3/LoadUnitS3.sv) and binds every port on the live
native DUT through Toffee Bundle/Field.  Any mismatch between the expected
exported port contract and the real DUT fails loudly: missing fields, extra
fields, duplicate bindings, wrong direction, wrong width or an attempt to
drive an output/clock-owned pin never fall back to zero.

All requirements derived from RTL remain inferred/open in this derive-mode
project; this module only proves the binding/ownership layer, not DUT
functional correctness.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field
from toffee.data import signal_width


RTL_RELATIVE_PATH = Path("dut") / "LoadUnitS3" / "LoadUnitS3.sv"
_CLOCK_PIN = "clock"


class BundleContractError(ValueError):
    """Base error for a mismatch between exported port contract and bundle."""


class MissingPortError(BundleContractError):
    """An expected exported port is absent from the real DUT."""


class ExtraPortError(BundleContractError):
    """The real DUT exports a port that is missing from the contract manifest."""


class DuplicatePortError(BundleContractError):
    """The same physical port is bound more than once."""


class DirectionMismatchError(BundleContractError):
    """A port direction disagrees with the exported RTL declaration."""


class WidthMismatchError(BundleContractError):
    """A port width disagrees with the exported RTL declaration."""


class UnknownPortError(BundleContractError):
    """A value references a port that is not part of the bundle."""


class IllegalDriveError(BundleContractError):
    """An attempt was made to drive an output or an illegal target."""


class ClockOwnershipError(BundleContractError):
    """An attempt was made to drive the clock pin owned by XClock/backend."""


class ValueRangeError(BundleContractError):
    """A drive value does not fit the declared port width."""


class MissingFieldError(BundleContractError):
    """A complete input transaction omitted required input fields."""


class ClaimConflictError(BundleContractError):
    """Two owners claimed the same physical pin."""


class OwnershipError(BundleContractError):
    """A driver touched a pin it does not own."""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One real exported DUT port."""

    name: str
    direction: str  # "input" or "output"
    width: int
    channel: str
    path: tuple[str, ...]

    @property
    def is_input(self) -> bool:
        return self.direction == "input"

    @property
    def is_output(self) -> bool:
        return self.direction == "output"


_PORT_LINE = re.compile(
    r"^\s*(input|output)\s+(?:\[(\d+)\s*:\s*(\d+)\]\s+)?"
    r"([A-Za-z_][A-Za-z0-9_]*)\s*,?\s*$"
)
_MODULE_LINE = re.compile(r"^\s*module\s+LoadUnitS3\b")
_MODULE_END = re.compile(r"^\s*\);\s*$")


def parse_rtl_ports(rtl_path: str | Path) -> tuple[PortSpec, ...]:
    """Parse the exported LoadUnitS3 port list from the generated RTL.

    Returns one PortSpec per declared input/output.  The parser only reads the
    module header declarations; unclassified/duplicate declarations raise
    instead of being ignored.
    """
    path = Path(rtl_path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise BundleContractError(f"cannot read exported RTL ports: {path}: {error}") from error
    specs: list[PortSpec] = []
    seen: set[str] = set()
    in_header = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if not in_header:
            if _MODULE_LINE.match(line):
                in_header = True
            continue
        if _MODULE_END.match(line):
            break
        match = _PORT_LINE.match(line)
        if match is None:
            # Module parameter list / blank lines / comments are tolerated only
            # while they carry no port declaration; anything else is suspicious.
            stripped = line.strip()
            if stripped and not stripped.startswith("//"):
                raise BundleContractError(
                    f"unparsed module header line {lineno}: {line!r}"
                )
            continue
        direction = "input" if match.group(1) == "input" else "output"
        if match.group(2) is None:
            width = 1
        else:
            msb = int(match.group(2))
            lsb = int(match.group(3))
            width = msb - lsb + 1
            if width <= 0:
                raise BundleContractError(
                    f"invalid width [{msb}:{lsb}] for port {match.group(4)}"
                )
        name = match.group(4)
        if name in seen:
            raise DuplicatePortError(f"duplicate exported port declaration: {name}")
        seen.add(name)
        channel, port_path = classify_port(name)
        specs.append(PortSpec(name, direction, width, channel, port_path))
    if not in_header:
        raise BundleContractError(f"module LoadUnitS3 header not found in {path}")
    if not specs:
        raise BundleContractError(f"no exported ports parsed from {path}")
    return tuple(specs)


_CHANNEL_RULES: tuple[tuple[str, str, str], ...] = (
    # (raw prefix, channel, stripped prefix / subpath marker)
    ("io_pipeIn_bits_", "pipeIn", "bits"),
    ("io_pipeIn_", "pipeIn", ""),
    ("io_pipeOut_bits_", "pipeOut", "bits"),
    ("io_pipeOut_", "pipeOut", ""),
    ("io_redirect_bits_", "redirect", "bits"),
    ("io_redirect_", "redirect", ""),
    ("io_unalignConcat_bits_", "unalignConcat", "bits"),
    ("io_unalignConcat_", "unalignConcat", ""),
    ("io_unalignTailValid", "unalignTailValid", ""),
    ("io_dcache", "dcache", ""),
    ("io_fastReplay_bits_", "fastReplay", "bits"),
    ("io_fastReplay_", "fastReplay", ""),
    ("io_vldS3WakeUp_", "vldS3WakeUp", ""),
    ("io_ldout_toRob_bits_", "ldout_toRob", "bits"),
    ("io_ldout_toRob_", "ldout_toRob", ""),
    ("io_ldout_toIntRf_bits_", "ldout_toIntRf", "bits"),
    ("io_ldout_toIntRf_", "ldout_toIntRf", ""),
    ("io_ldout_toFpRf_bits_", "ldout_toFpRf", "bits"),
    ("io_ldout_toFpRf_", "ldout_toFpRf", ""),
    ("io_vldout_toRob_bits_", "vldout_toRob", "bits"),
    ("io_vldout_toRob_", "vldout_toRob", ""),
    ("io_vldout_toVecRf_", "vldout_toVecRf", ""),
    ("io_vldout_toV0Rf_", "vldout_toV0Rf", ""),
    ("io_vldout_pdest", "vldout", ""),
    ("io_lqWrite_bits_", "lqWrite", "bits"),
    ("io_lqWrite_", "lqWrite", ""),
    ("io_rarNukeQueryResp_bits_", "rarNukeQueryResp", "bits"),
    ("io_rarNukeQueryResp_", "rarNukeQueryResp", ""),
    ("io_revokeLastCycle", "revoke", ""),
    ("io_revokeLastLastCycle", "revoke", ""),
    ("io_rollback_bits_", "rollback", "bits"),
    ("io_rollback_", "rollback", ""),
    ("io_exceptionInfo_bits_", "exceptionInfo", "bits"),
    ("io_exceptionInfo_", "exceptionInfo", ""),
    ("io_cancel", "cancel", ""),
    ("io_csrCtrl_", "csrCtrl", ""),
)


def classify_port(name: str) -> tuple[str, tuple[str, ...]]:
    """Map a raw exported port name to a channel and nested field path."""
    if name in ("clock", "reset"):
        return "clock_reset", ("clock_reset", name)
    if name == "io_revokeLastCycle":
        return "revoke", ("revoke", "lastCycle")
    if name == "io_revokeLastLastCycle":
        return "revoke", ("revoke", "lastLastCycle")
    if name == "io_vldout_pdest":
        return "vldout", ("vldout", "pdest")
    if name == "io_unalignTailValid":
        return "unalignTailValid", ("unalignTailValid", "valid")
    if name == "io_cancel":
        return "cancel", ("cancel", "cancel")
    for prefix, channel, marker in _CHANNEL_RULES:
        if not name.startswith(prefix):
            continue
        rest = name[len(prefix):]
        if not rest:
            # exact-name rules handled above, keep defensive error
            break
        if marker == "bits":
            return channel, (channel, "bits", rest)
        return channel, (channel, rest)
    raise BundleContractError(
        f"unclassified exported port {name!r}; update the port contract and re-check"
    )


def build_channel_schema(specs: Iterable[PortSpec]) -> dict[str, Any]:
    """Build a nested Toffee Bundle schema with Field(source,width) leaves."""
    tree: dict[str, Any] = {}
    paths: dict[tuple[str, ...], str] = {}
    names: dict[str, tuple[str, ...]] = {}
    for spec in specs:
        if spec.name in names:
            raise DuplicatePortError(f"duplicate port spec: {spec.name}")
        if spec.path in paths:
            raise DuplicatePortError(
                f"port {spec.name} and {paths[spec.path]} both bind {spec.path}"
            )
        names[spec.name] = spec.path
        paths[spec.path] = spec.name
        node: dict[str, Any] = tree
        for key in spec.path[:-1]:
            child = node.setdefault(key, {})
            if not isinstance(child, dict):
                raise DuplicatePortError(
                    f"field path collision at {'.'.join(spec.path)}"
                )
            node = child
        leaf = spec.path[-1]
        if leaf in node:
            raise DuplicatePortError(
                f"duplicate leaf {'.'.join(spec.path)} for {spec.name}"
            )
        node[leaf] = Field(source=spec.name, width=spec.width)
    return tree


class OwnershipRegistry:
    """Explicit single-owner claim registry for physical pins."""

    def __init__(self) -> None:
        self._owners: dict[str, str] = {}

    def claim(self, owner: str, ports: Iterable[str]) -> None:
        ports = list(ports)
        conflicts = [
            (port, self._owners.get(port))
            for port in ports
            if port in self._owners and self._owners[port] != owner
        ]
        if conflicts:
            detail = ", ".join(f"{port} already owned by {other}" for port, other in conflicts)
            raise ClaimConflictError(f"claim conflict for owner {owner}: {detail}")
        for port in ports:
            self._owners[port] = owner

    def release(self, owner: str) -> None:
        for port in [p for p, o in self._owners.items() if o == owner]:
            del self._owners[port]

    def owner_of(self, port: str) -> str | None:
        return self._owners.get(port)

    def assert_owner(self, port: str, owner: str) -> None:
        actual = self._owners.get(port)
        if actual != owner:
            raise OwnershipError(
                f"pin {port} is owned by {actual!r}, not {owner!r}"
            )


def _plain_value(value: Any) -> Any:
    """Convert a sampled Toffee value into plain immutable data."""
    is_known = getattr(value, "is_known", None)
    if is_known is not None:
        if not is_known:
            return None
        return int(value.as_int())
    if isinstance(value, Mapping):
        return {key: _plain_value(child) for key, child in value.items()}
    if isinstance(value, (tuple, list)):
        return tuple(_plain_value(child) for child in value)
    return value


class LoadUnitS3Bundle:
    """Validated Toffee Bundle view over all real LoadUnitS3 ports."""

    def __init__(
        self,
        dut: Any,
        *,
        rtl_path: str | Path | None = None,
        strict: bool = True,
    ) -> None:
        self.dut = dut
        self.rtl_path = (
            Path(rtl_path)
            if rtl_path is not None
            else Path(__file__).resolve().parents[1] / RTL_RELATIVE_PATH
        )
        self.specs = parse_rtl_ports(self.rtl_path)
        self.spec_by_name: Mapping[str, PortSpec] = MappingProxyType(
            {spec.name: spec for spec in self.specs}
        )
        self.spec_by_path: Mapping[tuple[str, ...], PortSpec] = MappingProxyType(
            {spec.path: spec for spec in self.specs}
        )
        self.input_ports = tuple(s.name for s in self.specs if s.is_input)
        self.output_ports = tuple(s.name for s in self.specs if s.is_output)
        self.clock_ports = tuple(n for n in self.input_ports if n == _CLOCK_PIN)
        self.drivable_input_ports = tuple(
            n for n in self.input_ports if n != _CLOCK_PIN
        )
        self._signals: dict[str, Any] = {}
        self._validate_against_dut(strict=strict)
        schema = build_channel_schema(self.specs)
        self._schema = schema
        try:
            self.bundle = Bundle.bind(dut, schema, path="loadunits3")
        except Exception as error:
            raise BundleContractError(
                f"Toffee Bundle.bind rejected the LoadUnitS3 port contract: {error}"
            ) from error
        # Clock is owned by XClock; every other input is immediate-write driven.
        for name in self.drivable_input_ports:
            self._signals[name].AsImmWrite()

    def _validate_against_dut(self, *, strict: bool) -> None:
        actual: dict[str, Any] = {}
        for attr, value in vars(self.dut).items():
            if callable(getattr(value, "IsInIO", None)) and callable(
                getattr(value, "IsOutIO", None)
            ):
                actual[attr] = value
        if not actual:
            raise BundleContractError("real DUT exposes no XData ports to bind")
        missing = [spec.name for spec in self.specs if spec.name not in actual]
        if missing:
            raise MissingPortError(
                "real DUT is missing expected exported ports: " + ", ".join(missing)
            )
        if strict:
            extra = sorted(set(actual) - set(self.spec_by_name))
            if extra:
                raise ExtraPortError(
                    "real DUT exports ports absent from the contract manifest: "
                    + ", ".join(extra)
                )
        for spec in self.specs:
            signal = actual[spec.name]
            is_in = bool(signal.IsInIO())
            is_out = bool(signal.IsOutIO())
            if spec.is_input and not is_in:
                raise DirectionMismatchError(
                    f"port {spec.name} expected input direction, got in={is_in} out={is_out}"
                )
            if spec.is_output and not is_out:
                raise DirectionMismatchError(
                    f"port {spec.name} expected output direction, got in={is_in} out={is_out}"
                )
            actual_width = int(signal_width(signal))
            if actual_width != spec.width:
                raise WidthMismatchError(
                    f"port {spec.name} expected width {spec.width}, actual {actual_width}"
                )
            self._signals[spec.name] = signal

    def channels(self) -> Mapping[str, Any]:
        """Return top-level channel Bundle views (pipeIn, pipeOut, ...)."""
        return MappingProxyType(
            {name: getattr(self.bundle, name) for name in self.bundle.keys()}
        )

    def sample(self) -> dict[str, Any]:
        """Capture an immutable flat snapshot of every real port."""
        sampled = _plain_value(self.bundle.sample())
        flat: dict[str, Any] = {}
        for spec in self.specs:
            node: Any = sampled
            try:
                for key in spec.path:
                    node = node[key]
            except (KeyError, TypeError) as error:
                raise BundleContractError(
                    f"sampled snapshot missing field {spec.name} at {spec.path}"
                ) from error
            flat[spec.name] = _plain_value(node)
        if len(flat) != len(self.specs):
            raise BundleContractError("sampled snapshot field count mismatch")
        return flat

    def sample_inputs(self) -> dict[str, Any]:
        return {name: value for name, value in self.sample().items() if name in self.spec_by_name and self.spec_by_name[name].is_input}

    def sample_outputs(self) -> dict[str, Any]:
        return {name: value for name, value in self.sample().items() if self.spec_by_name[name].is_output}

    def idle_inputs(self) -> dict[str, int]:
        """Explicit complete idle input mapping (all drivable inputs = 0)."""
        return {name: 0 for name in self.drivable_input_ports}

    def normalize_drive(self, values: Any) -> list[tuple[str, int]]:
        """Validate a drive mapping/list without writing anything yet."""
        if isinstance(values, Mapping):
            items = list(values.items())
        else:
            items = list(values)
        seen: set[str] = set()
        normalized: list[tuple[str, int]] = []
        for item in items:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise IllegalDriveError(f"drive entry must be (port, value): {item!r}")
            name, value = item
            if name in seen:
                raise DuplicatePortError(f"duplicate drive for port {name}")
            seen.add(name)
            if name not in self.spec_by_name:
                raise UnknownPortError(f"unknown port in drive: {name}")
            spec = self.spec_by_name[name]
            if name == _CLOCK_PIN:
                raise ClockOwnershipError(
                    "clock is owned by XClock/Execution backend and cannot be driven as data"
                )
            if spec.is_output:
                raise IllegalDriveError(f"cannot drive DUT output port {name}")
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise ValueRangeError(
                    f"drive value for {name} must be an integer, got {type(value).__name__}"
                )
            if value < 0 or value >= (1 << spec.width):
                raise ValueRangeError(
                    f"drive value {value} for {name} does not fit {spec.width} bits"
                )
            normalized.append((name, value))
        return normalized

    def write_inputs(self, values: Any) -> dict[str, int]:
        """Validate atomically then write drivable input pins immediately."""
        normalized = self.normalize_drive(values)
        for name, value in normalized:
            self._signals[name].Set(value)
        return dict(normalized)

    def validate_inputs_complete(self, values: Mapping[str, Any]) -> dict[str, int]:
        """Require every drivable input field; never silently default missing ones."""
        if not isinstance(values, Mapping):
            raise MissingFieldError("complete input drive requires a mapping")
        missing = [name for name in self.drivable_input_ports if name not in values]
        if missing:
            raise MissingFieldError(
                "input transaction is missing fields: " + ", ".join(missing)
            )
        normalized = self.normalize_drive(values)
        if len(normalized) != len(self.drivable_input_ports):
            raise MissingFieldError(
                "input transaction does not cover all drivable input ports"
            )
        return dict(normalized)

    def drive_inputs(self, values: Mapping[str, Any]) -> dict[str, int]:
        """Drive a complete input transaction (missing fields raise)."""
        complete = self.validate_inputs_complete(values)
        for name, value in complete.items():
            self._signals[name].Set(value)
        return complete

    def summary(self) -> dict[str, Any]:
        return {
            "rtl_path": str(self.rtl_path),
            "total_ports": len(self.specs),
            "inputs": len(self.input_ports),
            "outputs": len(self.output_ports),
            "clock_ports": list(self.clock_ports),
            "channels": sorted({spec.channel for spec in self.specs}),
        }


__all__ = [
    "BundleContractError",
    "MissingPortError",
    "ExtraPortError",
    "DuplicatePortError",
    "DirectionMismatchError",
    "WidthMismatchError",
    "UnknownPortError",
    "IllegalDriveError",
    "ClockOwnershipError",
    "ValueRangeError",
    "MissingFieldError",
    "ClaimConflictError",
    "OwnershipError",
    "PortSpec",
    "OwnershipRegistry",
    "LoadUnitS3Bundle",
    "parse_rtl_ports",
    "classify_port",
    "build_channel_schema",
];
