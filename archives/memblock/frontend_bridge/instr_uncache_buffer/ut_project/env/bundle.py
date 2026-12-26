"""Channel port bundles and ownership checks for InstrUncacheBuffer.

Every field maps to a real top-level port of the generated DUT
(`dut/InstrUncacheBuffer/__init__.py` / `InstrUncacheBuffer.sv`).  Binding
checks three things before any simulation runs:

* completeness: the declared channel bundles partition the exact set of real
  exported ports reported by `dut.GetXPort().GetKeys()`; a missing port, an
  unknown extra port or a duplicated port mapping raises
  `BundleBindingError` instead of silently zero-filling;
* direction and width: each field is verified against the live pin's
  `IsInIO()`/`IsOutIO()` direction and `signal_width()`; a mismatch raises
  `BundleBindingError`;
* ownership: `PortClaims` lets each component claim the pins it drives or
  observes exactly once.  Driving a DUT output, observing a DUT input or
  claiming a pin twice raises `PortOwnershipError`.

The D channel output has no ready port in this generated top level
(`auto_in_d_valid` is the implicit delivery strobe), so `d_out` has
`has_ready=False` and `as_ready_valid()` refuses to fabricate a ready pin.
Internal, unexported A/D fields stay observation gaps in the design spec and
are deliberately not added to any bundle.
"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field, ReadyValid, Role
from toffee.signals import signal_width


class BundleBindingError(ValueError):
    """Raised when the declared bundle contract does not match the real DUT."""


class PortOwnershipError(ValueError):
    """Raised for duplicate claims, wrong-direction claims or unclaimed pins."""


@dataclass(frozen=True)
class PortSpec:
    """Authoritative description of one real top-level DUT port."""

    port: str
    direction: str  # "in" (DUT input) or "out" (DUT output)
    width: int
    channel: str


@dataclass(frozen=True)
class BundleField:
    """One bundle leaf mapped to a real DUT port."""

    field: str  # dotted path inside the channel bundle, e.g. "bits.address"
    port: str
    direction: str
    width: int


@dataclass(frozen=True)
class ChannelSpec:
    """A directional channel view over real DUT ports."""

    name: str
    path: str
    role: str  # "producer", "consumer" or "global"
    has_ready: bool
    fields: tuple[BundleField, ...]


# ---------------------------------------------------------------------------
# Real exported port table (InstrUncacheBuffer.sv / design spec).
# ---------------------------------------------------------------------------

PORT_SPECS: dict[str, PortSpec] = {
    # Global
    "clock": PortSpec("clock", "in", 1, "global"),
    "reset": PortSpec("reset", "in", 1, "global"),
    # Upstream A request (auto_in_a): DUT consumes, testbench produces.
    "auto_in_a_ready": PortSpec("auto_in_a_ready", "out", 1, "a_in"),
    "auto_in_a_valid": PortSpec("auto_in_a_valid", "in", 1, "a_in"),
    "auto_in_a_bits_address": PortSpec("auto_in_a_bits_address", "in", 48, "a_in"),
    "auto_in_a_bits_user_memPageType_NC": PortSpec(
        "auto_in_a_bits_user_memPageType_NC", "in", 1, "a_in"
    ),
    "auto_in_a_bits_user_memBackType_MM": PortSpec(
        "auto_in_a_bits_user_memBackType_MM", "in", 1, "a_in"
    ),
    # Downstream A request (auto_out_a): DUT produces, testbench consumes.
    "auto_out_a_ready": PortSpec("auto_out_a_ready", "in", 1, "a_out"),
    "auto_out_a_valid": PortSpec("auto_out_a_valid", "out", 1, "a_out"),
    "auto_out_a_bits_param": PortSpec("auto_out_a_bits_param", "out", 3, "a_out"),
    "auto_out_a_bits_address": PortSpec("auto_out_a_bits_address", "out", 48, "a_out"),
    "auto_out_a_bits_user_memPageType_NC": PortSpec(
        "auto_out_a_bits_user_memPageType_NC", "out", 1, "a_out"
    ),
    "auto_out_a_bits_user_memBackType_MM": PortSpec(
        "auto_out_a_bits_user_memBackType_MM", "out", 1, "a_out"
    ),
    "auto_out_a_bits_corrupt": PortSpec("auto_out_a_bits_corrupt", "out", 1, "a_out"),
    # Downstream D response (auto_out_d): DUT consumes, testbench produces.
    "auto_out_d_ready": PortSpec("auto_out_d_ready", "out", 1, "d_in"),
    "auto_out_d_valid": PortSpec("auto_out_d_valid", "in", 1, "d_in"),
    "auto_out_d_bits_opcode": PortSpec("auto_out_d_bits_opcode", "in", 4, "d_in"),
    "auto_out_d_bits_param": PortSpec("auto_out_d_bits_param", "in", 2, "d_in"),
    "auto_out_d_bits_size": PortSpec("auto_out_d_bits_size", "in", 2, "d_in"),
    "auto_out_d_bits_source": PortSpec("auto_out_d_bits_source", "in", 1, "d_in"),
    "auto_out_d_bits_sink": PortSpec("auto_out_d_bits_sink", "in", 1, "d_in"),
    "auto_out_d_bits_denied": PortSpec("auto_out_d_bits_denied", "in", 1, "d_in"),
    "auto_out_d_bits_data": PortSpec("auto_out_d_bits_data", "in", 64, "d_in"),
    "auto_out_d_bits_corrupt": PortSpec("auto_out_d_bits_corrupt", "in", 1, "d_in"),
    # Upstream D response (auto_in_d): DUT produces, no ready port.
    "auto_in_d_valid": PortSpec("auto_in_d_valid", "out", 1, "d_out"),
    "auto_in_d_bits_source": PortSpec("auto_in_d_bits_source", "out", 1, "d_out"),
    "auto_in_d_bits_denied": PortSpec("auto_in_d_bits_denied", "out", 1, "d_out"),
    "auto_in_d_bits_data": PortSpec("auto_in_d_bits_data", "out", 64, "d_out"),
    "auto_in_d_bits_corrupt": PortSpec("auto_in_d_bits_corrupt", "out", 1, "d_out"),
}


def _field(field: str, port: str, direction: str, width: int) -> BundleField:
    return BundleField(field=field, port=port, direction=direction, width=width)


BUNDLE_SPECS: dict[str, ChannelSpec] = {
    "global": ChannelSpec(
        name="global",
        path="instr_uncache_buffer.global",
        role="global",
        has_ready=False,
        fields=(
            _field("clock", "clock", "in", 1),
            _field("reset", "reset", "in", 1),
        ),
    ),
    "a_in": ChannelSpec(
        name="a_in",
        path="instr_uncache_buffer.a_in",
        role="producer",
        has_ready=True,
        fields=(
            _field("valid", "auto_in_a_valid", "in", 1),
            _field("ready", "auto_in_a_ready", "out", 1),
            _field("bits.address", "auto_in_a_bits_address", "in", 48),
            _field(
                "bits.user_memPageType_NC",
                "auto_in_a_bits_user_memPageType_NC",
                "in",
                1,
            ),
            _field(
                "bits.user_memBackType_MM",
                "auto_in_a_bits_user_memBackType_MM",
                "in",
                1,
            ),
        ),
    ),
    "a_out": ChannelSpec(
        name="a_out",
        path="instr_uncache_buffer.a_out",
        role="consumer",
        has_ready=True,
        fields=(
            _field("valid", "auto_out_a_valid", "out", 1),
            _field("ready", "auto_out_a_ready", "in", 1),
            _field("bits.param", "auto_out_a_bits_param", "out", 3),
            _field("bits.address", "auto_out_a_bits_address", "out", 48),
            _field(
                "bits.user_memPageType_NC",
                "auto_out_a_bits_user_memPageType_NC",
                "out",
                1,
            ),
            _field(
                "bits.user_memBackType_MM",
                "auto_out_a_bits_user_memBackType_MM",
                "out",
                1,
            ),
            _field("bits.corrupt", "auto_out_a_bits_corrupt", "out", 1),
        ),
    ),
    "d_in": ChannelSpec(
        name="d_in",
        path="instr_uncache_buffer.d_in",
        role="producer",
        has_ready=True,
        fields=(
            _field("valid", "auto_out_d_valid", "in", 1),
            _field("ready", "auto_out_d_ready", "out", 1),
            _field("bits.opcode", "auto_out_d_bits_opcode", "in", 4),
            _field("bits.param", "auto_out_d_bits_param", "in", 2),
            _field("bits.size", "auto_out_d_bits_size", "in", 2),
            _field("bits.source", "auto_out_d_bits_source", "in", 1),
            _field("bits.sink", "auto_out_d_bits_sink", "in", 1),
            _field("bits.denied", "auto_out_d_bits_denied", "in", 1),
            _field("bits.data", "auto_out_d_bits_data", "in", 64),
            _field("bits.corrupt", "auto_out_d_bits_corrupt", "in", 1),
        ),
    ),
    "d_out": ChannelSpec(
        name="d_out",
        path="instr_uncache_buffer.d_out",
        role="consumer",
        has_ready=False,
        fields=(
            _field("valid", "auto_in_d_valid", "out", 1),
            _field("bits.source", "auto_in_d_bits_source", "out", 1),
            _field("bits.denied", "auto_in_d_bits_denied", "out", 1),
            _field("bits.data", "auto_in_d_bits_data", "out", 64),
            _field("bits.corrupt", "auto_in_d_bits_corrupt", "out", 1),
        ),
    ),
}


def validate_channel_specs(
    channel_specs: Mapping[str, ChannelSpec] | None = None,
    port_specs: Mapping[str, PortSpec] | None = None,
) -> None:
    """Verify that channel bundles partition every real port exactly once."""

    channel_specs = BUNDLE_SPECS if channel_specs is None else channel_specs
    port_specs = PORT_SPECS if port_specs is None else port_specs
    if not channel_specs:
        raise BundleBindingError("no channel bundle specs declared")
    if not port_specs:
        raise BundleBindingError("no DUT port specs declared")

    seen_ports: dict[str, str] = {}
    for channel_name, spec in channel_specs.items():
        if not spec.name or spec.name != channel_name:
            raise BundleBindingError(
                f"channel spec key {channel_name!r} must match name {spec.name!r}"
            )
        if not spec.fields:
            raise BundleBindingError(f"channel {channel_name!r} has no fields")
        seen_fields: set[str] = set()
        for field in spec.fields:
            if not field.field or field.field.startswith(".") or ".." in field.field:
                raise BundleBindingError(
                    f"channel {channel_name!r} has invalid field path {field.field!r}"
                )
            if field.field in seen_fields:
                raise BundleBindingError(
                    f"channel {channel_name!r} repeats field path {field.field!r}"
                )
            seen_fields.add(field.field)
            if field.port in seen_ports:
                raise BundleBindingError(
                    f"port {field.port!r} mapped twice: "
                    f"{seen_ports[field.port]!r} and {channel_name + '.' + field.field!r}"
                )
            seen_ports[field.port] = f"{channel_name}.{field.field}"
            port = port_specs.get(field.port)
            if port is None:
                raise BundleBindingError(
                    f"{channel_name}.{field.field} maps to undeclared DUT port {field.port!r}"
                )
            if port.channel != channel_name:
                raise BundleBindingError(
                    f"{channel_name}.{field.field} maps to port {field.port!r} "
                    f"declared in channel {port.channel!r}"
                )
            if field.direction != port.direction:
                raise BundleBindingError(
                    f"{channel_name}.{field.field} declares direction {field.direction!r} "
                    f"but port {field.port!r} is {port.direction!r}"
                )
            if field.width != port.width:
                raise BundleBindingError(
                    f"{channel_name}.{field.field} declares width {field.width} "
                    f"but port {field.port!r} is {port.width} bits"
                )

    missing = sorted(set(port_specs) - set(seen_ports))
    extra = sorted(set(seen_ports) - set(port_specs))
    if missing or extra:
        raise BundleBindingError(
            f"channel bundles must cover every real DUT port exactly once; "
            f"missing={missing}, extra={extra}"
        )


validate_channel_specs()


def signal_direction(signal: Any) -> str | None:
    """Return the DUT perspective direction of a live XData pin."""

    if callable(getattr(signal, "IsBiIO", None)) and signal.IsBiIO():
        return "inout"
    if callable(getattr(signal, "IsInIO", None)) and signal.IsInIO():
        return "in"
    if callable(getattr(signal, "IsOutIO", None)) and signal.IsOutIO():
        return "out"
    return None


def actual_dut_ports(dut: Any) -> tuple[str, ...]:
    """Enumerate the real top-level port names from the DUT XPort."""

    get_xport = getattr(dut, "GetXPort", None)
    if not callable(get_xport):
        raise BundleBindingError(
            "DUT does not expose GetXPort(); cannot enumerate real exported ports"
        )
    xport = get_xport()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        raise BundleBindingError(
            "DUT XPort does not expose GetKeys(); cannot enumerate real exported ports"
        )
    keys = tuple(str(key) for key in get_keys())
    if not keys:
        raise BundleBindingError("DUT XPort reported no exported ports")
    if len(set(keys)) != len(keys):
        raise BundleBindingError("DUT XPort reported duplicate port names")
    return tuple(sorted(keys))


def check_port_contract(dut: Any) -> tuple[str, ...]:
    """Raise unless the real DUT port set equals the declared port table."""

    actual = actual_dut_ports(dut)
    expected = set(PORT_SPECS)
    missing = sorted(expected - set(actual))
    extra = sorted(set(actual) - expected)
    if missing or extra:
        raise BundleBindingError(
            "real DUT ports do not match declared bundle contract; "
            f"missing_on_dut={missing}, unknown_extra_ports={extra}"
        )
    return actual


@dataclass(frozen=True)
class ClaimRecord:
    port: str
    owner: str
    kind: str  # "drive", "observe" or "clock"


class PortClaims:
    """Single-owner registry for every real DUT port."""

    def __init__(self, port_specs: Mapping[str, PortSpec] | None = None):
        self._specs = dict(PORT_SPECS if port_specs is None else port_specs)
        self._claimed: dict[str, ClaimRecord] = {}

    @property
    def specs(self) -> Mapping[str, PortSpec]:
        return MappingProxyType(self._specs)

    def _validate_claim(self, port: str, owner: str, kind: str) -> None:
        if not isinstance(owner, str) or not owner:
            raise PortOwnershipError(f"claim owner must be a nonempty string: {owner!r}")
        spec = self._specs.get(port)
        if spec is None:
            raise PortOwnershipError(f"cannot claim unknown DUT port {port!r}")
        if kind == "drive":
            if spec.direction != "in":
                raise PortOwnershipError(
                    f"cannot drive DUT output {port!r} "
                    f"(expected direction 'in', actual {spec.direction!r})"
                )
            if port == "clock":
                raise PortOwnershipError(
                    "clock must be claimed with kind='clock', not a data driver"
                )
        elif kind == "observe":
            if spec.direction != "out":
                raise PortOwnershipError(
                    f"cannot observe DUT input {port!r} as an output "
                    f"(expected direction 'out', actual {spec.direction!r})"
                )
        elif kind == "clock":
            if port != "clock":
                raise PortOwnershipError(
                    f"kind='clock' only applies to the clock pin, not {port!r}"
                )
        else:
            raise PortOwnershipError(
                f"unknown claim kind {kind!r} for port {port!r}; "
                "use 'drive', 'observe' or 'clock'"
            )
        previous = self._claimed.get(port)
        if previous is not None:
            raise PortOwnershipError(
                f"port {port!r} already claimed by owner={previous.owner!r} "
                f"kind={previous.kind!r}; duplicate claim by owner={owner!r} kind={kind!r}"
            )

    def claim_batch(self, owner: str, claims: Iterable[tuple[str, str]]) -> tuple[str, ...]:
        """Validate and commit a batch of (port, kind) claims atomically."""

        items = tuple(claims)
        if not items:
            return ()
        seen: set[str] = set()
        for port, kind in items:
            if port in seen:
                raise PortOwnershipError(
                    f"duplicate port {port!r} in one claim batch for owner={owner!r}"
                )
            seen.add(port)
            self._validate_claim(port, owner, kind)
        for port, kind in items:
            self._claimed[port] = ClaimRecord(port=port, owner=owner, kind=kind)
        return tuple(port for port, _ in items)

    def claim(self, port: str, owner: str, kind: str) -> ClaimRecord:
        self.claim_batch(owner, ((port, kind),))
        return self._claimed[port]

    def claim_many(self, owner: str, ports: Iterable[str], kind: str) -> tuple[str, ...]:
        return self.claim_batch(owner, ((port, kind) for port in ports))

    def release(self, owner: str) -> tuple[str, ...]:
        removed = tuple(
            port for port, record in self._claimed.items() if record.owner == owner
        )
        for port in removed:
            del self._claimed[port]
        return removed

    def owner_of(self, port: str) -> ClaimRecord | None:
        return self._claimed.get(port)

    def claimed_ports(self) -> tuple[str, ...]:
        return tuple(sorted(self._claimed))

    def missing_ports(self) -> tuple[str, ...]:
        return tuple(sorted(set(self._specs) - set(self._claimed)))

    def assert_all_claimed(self) -> None:
        missing = self.missing_ports()
        if missing:
            raise PortOwnershipError(f"unclaimed DUT ports: {list(missing)}")


def _nested_signal_mapping(
    fields: Iterable[BundleField], leaves: Mapping[str, Any]
) -> dict[str, Any]:
    nested: dict[str, Any] = {}
    for field in fields:
        parts = field.field.split(".")
        target = nested
        for part in parts[:-1]:
            target = target.setdefault(part, {})
        target[parts[-1]] = leaves[field.field]
    return nested


class ChannelBundle:
    """Typed view over one channel with drive/observe ownership helpers."""

    def __init__(self, spec: ChannelSpec, bundle: Bundle, *, clock: Any):
        self.spec = spec
        self.bundle = bundle
        self.clock = clock
        self._fields = {field.field: field for field in spec.fields}
        # Validate the bound leaf set against the declared field set now.
        self.leaves()

    def leaves(self) -> dict[str, Any]:
        prefix = self.spec.path + "."
        found: dict[str, Any] = {}
        for path, signal in self.bundle.leaves():
            if not path.startswith(prefix):
                raise BundleBindingError(
                    f"{self.spec.name}: bound leaf {path!r} is outside {self.spec.path!r}"
                )
            name = path[len(prefix):]
            if name in found:
                raise BundleBindingError(
                    f"{self.spec.name}: duplicate bound leaf {name!r}"
                )
            found[name] = signal
        if set(found) != set(self._fields):
            raise BundleBindingError(
                f"{self.spec.name}: bound leaves {sorted(found)} do not match "
                f"declared fields {sorted(self._fields)}"
            )
        return found

    def field_signals(self) -> dict[str, Any]:
        return self.leaves()

    def drive_inputs(self) -> dict[str, Any]:
        """Fields whose real port direction is a DUT input."""

        return {
            name: signal
            for name, signal in self.leaves().items()
            if self._fields[name].direction == "in"
        }

    def observe_outputs(self) -> dict[str, Any]:
        """Fields whose real port direction is a DUT output."""

        return {
            name: signal
            for name, signal in self.leaves().items()
            if self._fields[name].direction == "out"
        }

    def claim_drive(self, owner: str, claims: PortClaims) -> dict[str, Any]:
        fields = [
            field for field in self.spec.fields if field.direction == "in"
        ]
        batch = (
            (field.port, "clock" if field.port == "clock" else "drive")
            for field in fields
        )
        claims.claim_batch(owner, batch)
        return {
            name: signal
            for name, signal in self.leaves().items()
            if self._fields[name].direction == "in"
        }

    def claim_observe(self, owner: str, claims: PortClaims) -> dict[str, Any]:
        fields = [
            field for field in self.spec.fields if field.direction == "out"
        ]
        claims.claim_batch(owner, ((field.port, "observe") for field in fields))
        return {
            name: signal
            for name, signal in self.leaves().items()
            if self._fields[name].direction == "out"
        }

    def sample(self):
        """Return one immutable snapshot of all fields in this channel."""

        return self.bundle.sample()

    def drive(self, values: Mapping[str, Any]) -> None:
        """Write a field mapping to the bound real pins."""

        self.bundle.drive(values)

    def drive_view(self) -> Bundle | None:
        """Bundle containing only fields the DUT samples as inputs."""

        fields = [field for field in self.spec.fields if field.direction == "in"]
        if not fields:
            return None
        return Bundle(
            _nested_signal_mapping(fields, self.leaves()),
            path=f"{self.spec.path}.drive",
        )

    def observe_view(self) -> Bundle | None:
        """Bundle containing only fields the DUT drives as outputs."""

        fields = [field for field in self.spec.fields if field.direction == "out"]
        if not fields:
            return None
        return Bundle(
            _nested_signal_mapping(fields, self.leaves()),
            path=f"{self.spec.path}.observe",
        )

    def as_ready_valid(self, role: Role | str | None = None) -> ReadyValid:
        """Build a Toffee ReadyValid view without inventing missing pins."""

        if not self.spec.has_ready:
            raise BundleBindingError(
                f"{self.spec.name} has no ready port; do not fabricate "
                "auto_in_d_ready or a ReadyValid interface"
            )
        if role is None:
            role = {
                "producer": Role.PRODUCER,
                "consumer": Role.CONSUMER,
            }[self.spec.role]
        else:
            role = Role(role)
        return ReadyValid(
            clock=self.clock,
            valid=self.bundle.valid,
            ready=self.bundle.ready,
            bits=self.bundle.bits,
            role=role,
            name=f"instr_uncache_buffer.{self.spec.name}",
        )


def _build_schema(spec: ChannelSpec) -> dict[str, Any]:
    schema: dict[str, Any] = {}
    for field in spec.fields:
        parts = field.field.split(".")
        target = schema
        for part in parts[:-1]:
            child = target.get(part)
            if child is None:
                child = {}
                target[part] = child
            elif not isinstance(child, dict):
                raise BundleBindingError(
                    f"{spec.name}: field path {field.field!r} conflicts with scalar field"
                )
            target = child
        leaf = parts[-1]
        if leaf in target:
            raise BundleBindingError(
                f"{spec.name}: duplicate field path {field.field!r}"
            )
        target[leaf] = Field(field.port, field.width)
    return schema


def _bind_channel(root: Any, spec: ChannelSpec, *, clock: Any) -> ChannelBundle:
    for field in spec.fields:
        if not hasattr(root, field.port):
            raise BundleBindingError(
                f"{spec.name}.{field.field}: real DUT port {field.port!r} is missing"
            )
        signal = getattr(root, field.port)
        direction = signal_direction(signal)
        if direction != field.direction:
            raise BundleBindingError(
                f"{spec.name}.{field.field} -> {field.port!r}: "
                f"expected DUT direction {field.direction!r}, actual {direction!r}"
            )
        width = signal_width(signal)
        if width != field.width:
            raise BundleBindingError(
                f"{spec.name}.{field.field} -> {field.port!r}: "
                f"expected width {field.width}, actual {width}"
            )
    bundle = Bundle.bind(root, _build_schema(spec), path=spec.path)
    return ChannelBundle(spec, bundle, clock=clock)


@dataclass(frozen=True)
class DutPorts:
    """All bound channel bundles plus the shared port ownership registry."""

    dut: Any
    claims: PortClaims
    channels: Mapping[str, ChannelBundle]
    clock: Any
    reset: Any

    def __getitem__(self, name: str) -> ChannelBundle:
        return self.channels[name]

    @property
    def global_(self) -> ChannelBundle:
        return self.channels["global"]

    @property
    def a_in(self) -> ChannelBundle:
        return self.channels["a_in"]

    @property
    def a_out(self) -> ChannelBundle:
        return self.channels["a_out"]

    @property
    def d_in(self) -> ChannelBundle:
        return self.channels["d_in"]

    @property
    def d_out(self) -> ChannelBundle:
        return self.channels["d_out"]

    def claim_clock(self, owner: str) -> ClaimRecord:
        return self.claims.claim("clock", owner, "clock")

    def claim_reset(self, owner: str) -> ClaimRecord:
        return self.claims.claim("reset", owner, "drive")

    def assert_fully_owned(self) -> None:
        self.claims.assert_all_claimed()

    def validate(self) -> tuple[str, ...]:
        return check_port_contract(self.dut)


def bind_ports(dut: Any) -> DutPorts:
    """Validate the real port contract and bind all channel bundles."""

    validate_channel_specs()
    check_port_contract(dut)
    clock = getattr(dut, "clock")
    reset = getattr(dut, "reset")
    channels = {
        name: _bind_channel(dut, spec, clock=clock)
        for name, spec in BUNDLE_SPECS.items()
    }
    return DutPorts(
        dut=dut,
        claims=PortClaims(),
        channels=MappingProxyType(channels),
        clock=clock,
        reset=reset,
    )
