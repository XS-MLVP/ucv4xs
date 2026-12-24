"""Port contract, Bundle binding and unique ownership for the Rename environment.

The environment binds the *real* exported ports of `dut.Rename.DUTRename`
through Toffee `Bundle`, never through a private Python mirror of the pin list.
The declared contract is `env/ports.tsv`, derived one-for-one from appendix A of
the provided requirement document `inputs/docs/Rename.md` (1786 rows, sha256
`16fcb617...`) and cross-checked against `Rename_RTL/Rename.sv` ports
(`46d9693e...`, lines 47-1832).  Widths and directions therefore come from the
independent requirement source, not from the object under test.

What this module guarantees
---------------------------
* A port declared by the contract but absent from the DUT raises
  `MissingPortError`; a DUT export missing from the contract raises
  `UnexpectedPortError`.  Nothing is silently zero-filled or dropped.
* The declared bit width must equal the live XData width, otherwise
  `PortWidthError`; the declared direction must match `IsInIO()`/`IsOutIO()`,
  otherwise `PortDirectionError`.
* Each bound port is claimed by exactly one owner: inputs by a driver, outputs
  by a monitor.  A second, different claim raises `OwnershipError`, so two
  components can never drive one input or install competing monitors.

The contract is evaluated at fixture construction time, before any test body can
observe a partially bound environment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, Mapping, Optional

from toffee import Bundle, Field

INPUT = "I"
OUTPUT = "O"
ROLE_DRIVER = "driver"
ROLE_MONITOR = "monitor"

PORTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ports.tsv")

#: Input channel -> the single component allowed to drive it.
DEFAULT_DRIVERS = {
    "global": "clock_reset",
    "redirect": "redirect",
    "commits": "commit",
    "vl_commits": "vl_commit",
    "in_uops": "decode",
    "valid_vec": "decode",
    "fusion_mask": "decode",
    "fusion_info": "decode",
    "ssit": "decode",
    "lsq_enq": "lsq",
    "int_read": "rat_read",
    "fp_read": "rat_read",
    "vec_read": "rat_read",
    "snpt_ctrl": "snapshot",
    "snpt_last": "snapshot",
    "snpt_state": "snapshot",
    "diff_commit": "diff_rat",
    "diff_commit_vec": "diff_rat",
    "rat_snpt": "snapshot",
    # `out_uops` is bidirectional: the 8 `io_out_*_ready` inputs are driven by
    # the egress agent, which also monitors the 760 `io_out_*` payload outputs.
    "out_uops": "egress",
}

#: Output channel -> the single component allowed to observe it.
DEFAULT_MONITORS = {
    "in_uops": "ingress",
    "out_uops": "egress",
    "lsq_enq": "lsq",
    "vec_old_pdest": "vec_old",
    "diff_vl_rat": "diff_rat",
    "perf": "perf",
}


class PortContractError(RuntimeError):
    """Base class for a violated declared-port contract."""


class MissingPortError(PortContractError):
    """The contract or a caller declared a port the DUT does not export."""


class UnexpectedPortError(PortContractError):
    """The DUT exports a port that the declared contract does not cover."""


class PortWidthError(PortContractError):
    """The declared bit width differs from the live native pin width."""


class PortDirectionError(PortContractError):
    """The declared direction differs from the live native pin direction."""


class OwnershipError(PortContractError):
    """A port is claimed twice, by different owners or for the wrong role."""


@dataclass(frozen=True)
class PortSpec:
    """One row of the independent port contract."""

    name: str
    direction: str
    width: int
    channel: str

    @property
    def role(self) -> str:
        return ROLE_DRIVER if self.direction == INPUT else ROLE_MONITOR


def _parse_ports(path: str) -> Dict[str, PortSpec]:
    specs: Dict[str, PortSpec] = {}
    with open(path, "r", encoding="utf-8") as handle:
        for lineno, raw in enumerate(handle, 1):
            line = raw.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                raise PortContractError(f"{path}:{lineno}: expected 4 tab-separated columns, got {len(fields)}")
            name, direction, width, channel = fields
            if direction not in (INPUT, OUTPUT):
                raise PortContractError(f"{path}:{lineno}: invalid direction {direction!r}")
            try:
                width_bits = int(width)
            except ValueError as exc:
                raise PortContractError(f"{path}:{lineno}: invalid width {width!r}") from exc
            if width_bits < 1:
                raise PortContractError(f"{path}:{lineno}: width must be >= 1, got {width_bits}")
            if name in specs:
                raise PortContractError(f"{path}:{lineno}: duplicate port {name}")
            specs[name] = PortSpec(name, direction, width_bits, channel)
    if not specs:
        raise PortContractError(f"{path}: no port rows found")
    return specs


def load_port_specs(path: Optional[str] = None) -> Dict[str, PortSpec]:
    """Load the declared port contract (name -> direction/width/channel)."""
    return _parse_ports(path or PORTS_FILE)


def _exported_ports(dut) -> set:
    xport = getattr(dut, "xport", None)
    if xport is None:
        raise PortContractError("DUT object does not expose the native XPort (dut.xport)")
    try:
        keys = xport.GetKeys()
    except Exception as exc:  # pragma: no cover - defensive against SWIG drift
        raise PortContractError(f"cannot enumerate native DUT ports: {type(exc).__name__}: {exc}") from exc
    names = set(str(key) for key in keys)
    if not names:
        raise PortContractError("native DUT XPort exported no ports")
    return names


def _live_pin(dut, name: str):
    try:
        return dut.xport.Get(name)
    except Exception as exc:  # pragma: no cover - defensive against SWIG drift
        raise MissingPortError(f"declared port {name!r} is not exported by the DUT: {exc}") from exc


class ClaimRegistry:
    """Unique ownership table for every bound port.

    A port is keyed by its RTL name.  Its direction fixes the only legal role:
    inputs are claimed by drivers, outputs by monitors.  Re-claiming a port with
    the same (role, owner) is idempotent; any different claim is a conflict.
    """

    def __init__(self, specs: Mapping[str, PortSpec]):
        self._specs = dict(specs)
        self._claims: Dict[str, tuple] = {}

    def claim(self, port: str, *, role: str, owner: str) -> None:
        spec = self._specs.get(port)
        if spec is None:
            raise MissingPortError(f"cannot claim undeclared port {port!r}")
        if role != spec.role:
            raise OwnershipError(
                f"{port} is an {spec.direction} port and must be claimed as "
                f"{spec.role!r}, not {role!r} (owner={owner!r})"
            )
        if not owner:
            raise OwnershipError(f"{port} claim requires a non-empty owner")
        previous = self._claims.get(port)
        if previous is None:
            self._claims[port] = (role, owner)
            return
        if previous == (role, owner):
            return
        raise OwnershipError(
            f"{port} already claimed by {previous[1]!r} as {previous[0]!r}; "
            f"conflicting claim by {owner!r} as {role!r}"
        )

    def owner_of(self, port: str):
        return self._claims.get(port)

    def claims(self) -> Mapping[str, tuple]:
        return dict(self._claims)

    def assert_complete(self) -> None:
        missing_inputs = [name for name, spec in self._specs.items()
                          if spec.direction == INPUT and name not in self._claims]
        if missing_inputs:
            raise OwnershipError(
                "unclaimed input ports prevent a deterministic environment: "
                + ", ".join(sorted(missing_inputs)[:8])
            )
        unclaimed_outputs = [name for name, spec in self._specs.items()
                             if spec.direction == OUTPUT and name not in self._claims]
        if unclaimed_outputs:
            raise OwnershipError(
                "unclaimed output ports have no monitor: "
                + ", ".join(sorted(unclaimed_outputs)[:8])
            )


def _channel_schema(specs: Mapping[str, PortSpec], direction: str) -> Dict[str, Dict[str, Field]]:
    schema: Dict[str, Dict[str, Field]] = {}
    for name, spec in specs.items():
        if spec.direction != direction:
            continue
        schema.setdefault(spec.channel, {})[name] = Field(name, width=spec.width)
    return schema


def bind_dut(
    dut,
    *,
    specs: Optional[Mapping[str, PortSpec]] = None,
    drivers: Optional[Mapping[str, str]] = None,
    monitors: Optional[Mapping[str, str]] = None,
) -> "DUTPortBinding":
    """Validate the declared contract and bind every real DUT port once.

    Raises a `PortContractError` subclass on any mismatch; never falls back to a
    default value or a partial binding.
    """
    specs = dict(specs if specs is not None else load_port_specs())
    drivers = dict(drivers if drivers is not None else DEFAULT_DRIVERS)
    monitors = dict(monitors if monitors is not None else DEFAULT_MONITORS)

    exported = _exported_ports(dut)
    missing = sorted(set(specs) - exported)
    if missing:
        raise MissingPortError(
            f"{len(missing)} declared port(s) are not exported by the DUT, e.g. " + ", ".join(missing[:8])
        )
    unexpected = sorted(exported - set(specs))
    if unexpected:
        raise UnexpectedPortError(
            f"{len(unexpected)} exported DUT port(s) are absent from the declared contract, e.g. "
            + ", ".join(unexpected[:8])
        )

    for name, spec in specs.items():
        pin = _live_pin(dut, name)
        try:
            # The generated DUT constructs scalar (1-bit) pins as
            # ``XData(0, ...)``; ``W()`` mirrors that constructor width and so
            # reports 0 for a scalar.  Normalise 0 -> 1 bit and otherwise use the
            # native width, so a declared scalar and a true multi-bit vector are
            # both checked against the real pin.
            actual_width = int(pin.W()) or 1
        except Exception as exc:  # pragma: no cover - defensive against SWIG drift
            raise PortWidthError(f"{name}: cannot read native width: {exc}") from exc
        if actual_width != spec.width:
            raise PortWidthError(
                f"{name}: declared width {spec.width} != native width {actual_width}"
            )
        is_input = bool(pin.IsInIO())
        is_output = bool(pin.IsOutIO())
        expected_input = spec.direction == INPUT
        if expected_input != is_input or expected_input == is_output:
            raise PortDirectionError(
                f"{name}: declared {spec.direction}, native IsInIO={is_input}, IsOutIO={is_output}"
            )

    # `Bundle.bind` turns the top-level keys of its schema into *Bundle field
    # names*, so a nested {channel: {port: Field}} mapping cannot be bound as a
    # single Bundle (and channel keys such as `global` are Python keywords).
    # Bind one Toffee `Bundle` per channel instead: every real port still flows
    # through `Bundle.bind`, while the channel key stays a grouping label and
    # never becomes a field name.
    inputs: Dict[str, Bundle] = {}
    outputs: Dict[str, Bundle] = {}
    try:
        for channel, fields in _channel_schema(specs, INPUT).items():
            inputs[channel] = Bundle.bind(dut, fields, path=f"dut.inputs.{channel}")
        for channel, fields in _channel_schema(specs, OUTPUT).items():
            outputs[channel] = Bundle.bind(dut, fields, path=f"dut.outputs.{channel}")
    except (AttributeError, ValueError) as exc:
        raise PortContractError(f"Toffee Bundle could not bind the declared ports: {exc}") from exc

    registry = ClaimRegistry(specs)
    for name, spec in specs.items():
        owners = drivers if spec.direction == INPUT else monitors
        owner = owners.get(spec.channel)
        if not owner:
            raise OwnershipError(f"channel {spec.channel!r} ({spec.direction}) has no declared owner")
        registry.claim(name, role=spec.role, owner=owner)
    registry.assert_complete()
    return DUTPortBinding(inputs=inputs, outputs=outputs, registry=registry, specs=dict(specs))


@dataclass
class DUTPortBinding:
    """The bound live view plus its unique-ownership table."""

    inputs: Mapping[str, Bundle]
    outputs: Mapping[str, Bundle]
    registry: ClaimRegistry
    specs: Mapping[str, PortSpec]

    def input(self, channel: str, port: str):
        return self.inputs[channel][port]

    def output(self, channel: str, port: str):
        return self.outputs[channel][port]

    def sample(self) -> dict:
        return {
            "inputs": {channel: bundle.sample() for channel, bundle in self.inputs.items()},
            "outputs": {channel: bundle.sample() for channel, bundle in self.outputs.items()},
        }

    def counts(self) -> dict:
        inputs = sum(1 for spec in self.specs.values() if spec.direction == INPUT)
        outputs = sum(1 for spec in self.specs.values() if spec.direction == OUTPUT)
        return {"ports": len(self.specs), "inputs": inputs, "outputs": outputs}
