"""Port binding, direction/width validation and ownership for LoadUnitDataPath.

The real generated DUT exports 158 physical pins (156 inputs and 2 outputs).
This module maps every exported pin exactly once into logical transaction
channels and rejects any missing, extra, mis-sized, mis-directed or
conflicting binding.  No field is ever filled with a default zero when the
caller omits it: Toffee's Bundle.drive performs strict recursive shape
validation and this wrapper surfaces failures as BundleFieldError.

Channels:
  - clock       : the single DUT clock pin (owned by the Toffee clock backend)
  - reset       : the asynchronous active-high reset input
  - s1_meta     : S1 metadata request fields (valid + bits)
  - s2_response : S2 forward/TLD/rawData response fields aligned to the S2 beat
  - s3_output   : the two 128-bit S3 outputs (shift data and shift+ext data)

Ownership:
  PortOwnership records one exclusive claim per physical pin.  A second driver
  or monitor claim on the same pin raises PortClaimError.  Driver claims are
  only legal on input channels and monitor claims only on the output channel.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from toffee import Bundle, Field


class BundleContractError(ValueError):
    """Base error for Bundle mapping/contract violations."""


class BundleFieldError(BundleContractError):
    """A declared field is missing, unexpected, or drive shape is incomplete."""


class BundleWidthError(BundleContractError):
    """A bound signal width does not match the declared contract."""


class BundleDirectionError(BundleContractError):
    """A signal direction does not match the declared channel direction."""


class PortClaimError(BundleContractError):
    """A physical port was claimed twice or by an incompatible role."""


class UndeclaredPortError(BundleContractError):
    """The DUT exports a pin that is not declared in any channel spec."""


@dataclass(frozen=True, slots=True)
class PortField:
    """One physical DUT pin in a logical channel tree."""

    rtl_name: str
    width: int
    direction: str

    def __post_init__(self) -> None:
        if not self.rtl_name or not self.rtl_name.isidentifier():
            raise BundleFieldError(f"invalid RTL port name: {self.rtl_name!r}")
        if self.width <= 0:
            raise BundleWidthError(f"{self.rtl_name}: width must be positive")
        if self.direction not in ("in", "out"):
            raise BundleDirectionError(
                f"{self.rtl_name}: direction must be 'in' or 'out', got {self.direction!r}"
            )


@dataclass(frozen=True, slots=True)
class ChannelSpec:
    """Logical channel and its nested field tree."""

    name: str
    direction: str
    fields: Mapping[str, Any]

    def __post_init__(self) -> None:
        if self.direction not in ("in", "out"):
            raise BundleDirectionError(
                f"{self.name}: channel direction must be 'in' or 'out'"
            )


def _forward_fields(prefix: str) -> Mapping[str, Any]:
    return {
        "mask": tuple(
            PortField(f"{prefix}_forwardMask_{index}", 1, "in")
            for index in range(16)
        ),
        "data": tuple(
            PortField(f"{prefix}_forwardData_{index}", 8, "in")
            for index in range(16)
        ),
    }


CLOCK_SPEC = ChannelSpec(
    name="clock",
    direction="in",
    fields={"clock": PortField("clock", 1, "in")},
)

RESET_SPEC = ChannelSpec(
    name="reset",
    direction="in",
    fields={"reset": PortField("reset", 1, "in")},
)

S1_META_SPEC = ChannelSpec(
    name="s1_meta",
    direction="in",
    fields={
        "valid": PortField("io_s1Meta_valid", 1, "in"),
        "bits": {
            "bank_offset": PortField("io_s1Meta_bits_bankOffset", 4, "in"),
            "fu_op_type": PortField("io_s1Meta_bits_fuOpType", 12, "in"),
            "fp_wen": PortField("io_s1Meta_bits_fpWen", 1, "in"),
            "is_nc_replay": PortField("io_s1Meta_bits_isNCReplay", 1, "in"),
            "is_mmio_replay": PortField("io_s1Meta_bits_isMMIOReplay", 1, "in"),
            "is_unalign_head": PortField("io_s1Meta_bits_isUnalignHead", 1, "in"),
        },
    },
)

S2_RESPONSE_SPEC = ChannelSpec(
    name="s2_response",
    direction="in",
    fields={
        "forward": {
            "sq": _forward_fields("io_s2SqForwardResp_bits"),
            "sbuffer": _forward_fields("io_s2SbufferForwardResp_bits"),
            "uncache": _forward_fields("io_s2UncacheForwardResp_bits"),
            "mshr": _forward_fields("io_s2MSHRForwardResp_bits"),
        },
        "tld": {
            "valid": PortField("io_s2TLDForwardResp_valid", 1, "in"),
            "data": tuple(
                PortField(f"io_s2TLDForwardResp_bits_forwardData_{index}", 8, "in")
                for index in range(16)
            ),
        },
        "raw_data": {
            "uncache_bypass": PortField("io_s2UncacheBypassResp_bits_data", 128, "in"),
            "dcache": PortField("io_s2DCacheResp_bits_data", 128, "in"),
        },
    },
)

S3_OUTPUT_SPEC = ChannelSpec(
    name="s3_output",
    direction="out",
    fields={
        "shift_data": PortField("io_s3ShiftData", 128, "out"),
        "shift_and_ext_data": PortField("io_s3ShiftAndExtData", 128, "out"),
    },
)

CHANNEL_SPECS: dict[str, ChannelSpec] = {
    spec.name: spec
    for spec in (
        CLOCK_SPEC,
        RESET_SPEC,
        S1_META_SPEC,
        S2_RESPONSE_SPEC,
        S3_OUTPUT_SPEC,
    )
}


def _iter_fields(tree: Any, path: str = ""):
    if isinstance(tree, PortField):
        yield path, tree
        return
    if isinstance(tree, Mapping):
        for name, child in tree.items():
            if not isinstance(name, str) or not name:
                raise BundleFieldError(f"invalid logical field name: {name!r}")
            child_path = f"{path}.{name}" if path else name
            yield from _iter_fields(child, child_path)
        return
    if isinstance(tree, (tuple, list)):
        for index, child in enumerate(tree):
            yield from _iter_fields(child, f"{path}[{index}]")
        return
    raise BundleFieldError(f"unsupported field tree node at {path!r}: {type(tree).__name__}")


def _schema_from_tree(tree: Any) -> Any:
    if isinstance(tree, PortField):
        return Field(tree.rtl_name, tree.width)
    if isinstance(tree, Mapping):
        return {name: _schema_from_tree(child) for name, child in tree.items()}
    if isinstance(tree, (tuple, list)):
        return tuple(_schema_from_tree(child) for child in tree)
    raise BundleFieldError(f"unsupported field tree node: {type(tree).__name__}")


def _signal_width(signal: Any) -> int:
    width_getter = getattr(signal, "W", None)
    if callable(width_getter):
        width = int(width_getter())
        return 1 if width == 0 else width
    width = getattr(signal, "width", None)
    if width is not None:
        width = int(width)
        if width > 0:
            return width
    raise BundleWidthError("cannot determine signal width")


def _signal_direction(signal: Any) -> str:
    is_in = getattr(signal, "IsInIO", None)
    is_out = getattr(signal, "IsOutIO", None)
    if not callable(is_in) or not callable(is_out):
        raise BundleDirectionError("signal does not expose IsInIO/IsOutIO")
    in_io = bool(is_in())
    out_io = bool(is_out())
    is_bi = getattr(signal, "IsBiIO", None)
    if callable(is_bi) and bool(is_bi()):
        return "inout"
    if in_io and out_io:
        return "inout"
    if in_io:
        return "in"
    if out_io:
        return "out"
    return "unknown"


def exported_pins(dut: Any) -> dict[str, tuple[int, str]]:
    """Discover every physical DUT pin exposed by the generated wrapper."""
    pins: dict[str, tuple[int, str]] = {}
    for name in dir(dut):
        if name.startswith("__"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if not (
            callable(getattr(value, "IsInIO", None))
            and callable(getattr(value, "IsOutIO", None))
            and callable(getattr(value, "W", None))
        ):
            continue
        pins[name] = (_signal_width(value), _signal_direction(value))
    return pins


def declared_fields(
    channel_specs: Mapping[str, ChannelSpec] | None = None,
) -> dict[str, tuple[str, str, PortField]]:
    """Return rtl_name -> (channel, logical_path, PortField), rejecting duplicates."""
    specs = CHANNEL_SPECS if channel_specs is None else channel_specs
    declared: dict[str, tuple[str, str, PortField]] = {}
    for channel in specs.values():
        for path, field in _iter_fields(channel.fields):
            if field.direction != channel.direction:
                raise BundleDirectionError(
                    f"{channel.name}.{path} ({field.rtl_name}) has direction "
                    f"{field.direction!r}, but channel is {channel.direction!r}"
                )
            previous = declared.get(field.rtl_name)
            if previous is not None:
                raise BundleFieldError(
                    f"duplicate declaration for {field.rtl_name!r}: "
                    f"{previous[0]}.{previous[1]} and {channel.name}.{path}"
                )
            declared[field.rtl_name] = (channel.name, path, field)
    return declared


def validate_exported_port_set(
    dut: Any,
    channel_specs: Mapping[str, ChannelSpec] | None = None,
) -> dict[str, tuple[int, str]]:
    """Validate that the declaration covers the real exported pins one-to-one.

    Any declared-but-missing pin, extra exported pin, width mismatch or
    direction mismatch is an error; nothing is silently defaulted.
    """
    declared = declared_fields(channel_specs)
    actual = exported_pins(dut)
    if not actual:
        raise BundleContractError("no exported pins discovered on DUT")

    missing = sorted(set(declared) - set(actual))
    if missing:
        details = ", ".join(
            f"{name} ({declared[name][0]}.{declared[name][1]})" for name in missing
        )
        raise BundleFieldError(f"declared DUT port(s) missing on wrapper: {details}")

    undeclared = sorted(set(actual) - set(declared))
    if undeclared:
        details = ", ".join(
            f"{name}(width={actual[name][0]},dir={actual[name][1]})"
            for name in undeclared
        )
        raise UndeclaredPortError(
            f"exported DUT port(s) not declared in any channel: {details}"
        )

    width_errors = []
    direction_errors = []
    for name in sorted(declared):
        channel, path, field = declared[name]
        actual_width, actual_direction = actual[name]
        if actual_width != field.width:
            width_errors.append(
                f"{channel}.{path} {name}: expected width {field.width}, actual {actual_width}"
            )
        if actual_direction != field.direction:
            direction_errors.append(
                f"{channel}.{path} {name}: expected direction {field.direction!r}, "
                f"actual {actual_direction!r}"
            )
    if width_errors:
        raise BundleWidthError("; ".join(width_errors))
    if direction_errors:
        raise BundleDirectionError("; ".join(direction_errors))
    return actual


@dataclass(frozen=True, slots=True)
class Claim:
    channel: str
    owner: str
    role: str
    port_names: tuple[str, ...]


class PortOwnership:
    """Exclusive per-pin claim ledger for drivers and monitors."""

    def __init__(self) -> None:
        self._claims: dict[str, Claim] = {}

    @property
    def claims(self) -> dict[str, Claim]:
        return dict(self._claims)

    def owner_of(self, port_name: str) -> Claim | None:
        return self._claims.get(port_name)

    def claim(self, channel: "BoundChannel", owner: str, *, role: str) -> Claim:
        if not isinstance(owner, str) or not owner.strip():
            raise ValueError("claim owner must be a non-empty string")
        if role not in ("driver", "monitor", "clock"):
            raise ValueError("role must be 'driver', 'monitor' or 'clock'")
        if role == "clock" and channel.name != "clock":
            raise BundleDirectionError(
                f"clock role is only valid on the clock channel, got {channel.name!r}"
            )
        required_direction = "out" if role == "monitor" else "in"
        if channel.direction != required_direction:
            raise BundleDirectionError(
                f"{role} claim on channel {channel.name!r} requires direction "
                f"{required_direction!r}, got {channel.direction!r}"
            )
        conflicts = [
            (port, self._claims[port])
            for port in channel.port_names
            if port in self._claims
        ]
        if conflicts:
            details = "; ".join(
                f"{port} already claimed by owner={existing.owner!r} "
                f"channel={existing.channel!r} role={existing.role!r}"
                for port, existing in conflicts[:8]
            )
            if len(conflicts) > 8:
                details += f"; ... and {len(conflicts) - 8} more"
            raise PortClaimError(
                f"{role} {owner!r} cannot claim channel {channel.name!r}: {details}"
            )
        record = Claim(
            channel=channel.name,
            owner=owner,
            role=role,
            port_names=channel.port_names,
        )
        for port in channel.port_names:
            self._claims[port] = record
        return record

    def release(self, channel: "BoundChannel", owner: str) -> None:
        for port in channel.port_names:
            record = self._claims.get(port)
            if record is not None and record.owner == owner and record.channel == channel.name:
                del self._claims[port]

    def release_owner(self, owner: str) -> None:
        for port in [
            port
            for port, record in self._claims.items()
            if record.owner == owner
        ]:
            del self._claims[port]


class BoundChannel:
    """A validated Bundle for one logical channel plus its physical leaf map."""

    def __init__(
        self,
        spec: ChannelSpec,
        bundle: Bundle,
        leaves: Mapping[str, Any],
    ) -> None:
        self.spec = spec
        self.name = spec.name
        self.direction = spec.direction
        self.bundle = bundle
        self.leaves = dict(leaves)
        self.port_names = tuple(
            field.rtl_name for _, field in _iter_fields(spec.fields)
        )

    @property
    def fields(self) -> Mapping[str, Any]:
        return self.bundle.fields

    def __getitem__(self, name: str) -> Any:
        return self.bundle[name]

    def drive(self, values: Mapping[str, Any]) -> None:
        if self.direction != "in":
            raise BundleDirectionError(
                f"channel {self.name!r} is an output channel and cannot be driven"
            )
        if not isinstance(values, Mapping):
            raise BundleFieldError(
                f"channel {self.name!r} drive requires a mapping, got {type(values).__name__}"
            )
        try:
            self.bundle.drive(values)
        except (ValueError, TypeError) as error:
            raise BundleFieldError(
                f"channel {self.name!r} drive rejected: {error}"
            ) from error

    def sample(self):
        return self.bundle.sample()

    def __repr__(self) -> str:
        return (
            f"BoundChannel(name={self.name!r}, direction={self.direction!r}, "
            f"ports={len(self.port_names)})"
        )


def bind_channel(
    dut: Any,
    channel_name: str,
    *,
    ownership: PortOwnership | None = None,
    owner: str | None = None,
    role: str | None = None,
    validate_exported: bool = True,
) -> BoundChannel:
    """Bind one logical channel against the real DUT wrapper."""
    if channel_name not in CHANNEL_SPECS:
        raise BundleFieldError(
            f"unknown channel {channel_name!r}; expected one of {sorted(CHANNEL_SPECS)}"
        )
    if validate_exported:
        validate_exported_port_set(dut)
    spec = CHANNEL_SPECS[channel_name]
    leaves: dict[str, Any] = {}
    for path, field in _iter_fields(spec.fields):
        if not hasattr(dut, field.rtl_name):
            raise BundleFieldError(
                f"{spec.name}.{path}: declared port {field.rtl_name!r} missing on DUT"
            )
        signal = getattr(dut, field.rtl_name)
        actual_width = _signal_width(signal)
        if actual_width != field.width:
            raise BundleWidthError(
                f"{spec.name}.{path} {field.rtl_name}: expected width {field.width}, "
                f"actual {actual_width}"
            )
        actual_direction = _signal_direction(signal)
        if actual_direction != field.direction:
            raise BundleDirectionError(
                f"{spec.name}.{path} {field.rtl_name}: expected direction "
                f"{field.direction!r}, actual {actual_direction!r}"
            )
        leaves[path] = signal
    schema = _schema_from_tree(spec.fields)
    bundle = Bundle.bind(dut, schema, path=f"LoadUnitDataPath.{spec.name}")
    channel = BoundChannel(spec, bundle, leaves)
    if ownership is not None or owner is not None or role is not None:
        if ownership is None or owner is None or role is None:
            raise BundleContractError(
                "ownership, owner and role must be supplied together"
            )
        ownership.claim(channel, owner, role=role)
    return channel


@dataclass(frozen=True, slots=True)
class DutChannels:
    """All logical channels bound to one DUT wrapper."""

    channels: Mapping[str, BoundChannel]

    def __getitem__(self, name: str) -> BoundChannel:
        return self.channels[name]

    def __getattr__(self, name: str) -> BoundChannel:
        try:
            return self.channels[name]
        except KeyError as error:
            raise AttributeError(name) from error

    def __iter__(self):
        return iter(self.channels)

    def claim_driver(self, ownership: PortOwnership, owner: str, *names: str) -> tuple[Claim, ...]:
        selected = names or tuple(
            name
            for name, channel in self.channels.items()
            if channel.direction == "in" and name != "clock"
        )
        return tuple(
            ownership.claim(self.channels[name], owner, role="driver") for name in selected
        )

    def claim_clock(self, ownership: PortOwnership, owner: str) -> Claim:
        return ownership.claim(self.channels["clock"], owner, role="clock")

    def claim_monitor(self, ownership: PortOwnership, owner: str, *names: str) -> tuple[Claim, ...]:
        selected = names or tuple(
            name for name, channel in self.channels.items() if channel.direction == "out"
        )
        return tuple(
            ownership.claim(self.channels[name], owner, role="monitor") for name in selected
        )


def bind_dut_channels(dut: Any) -> DutChannels:
    """Validate the full exported port set and bind every logical channel."""
    validate_exported_port_set(dut)
    return DutChannels(
        {
            name: bind_channel(dut, name, validate_exported=False)
            for name in CHANNEL_SPECS
        }
    )
