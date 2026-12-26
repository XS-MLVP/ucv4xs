"""Port bundle, direction/width checks and unique ownership for BitMapFreeList.

Actual exported ports are taken from the real DUT wrapper
`ut_project/dut/BitMapFreeList/__init__.py` and the design specification
`ut_project/docs/spec/design/BitMapFreeList.md` §3.1:

    clock                input   1   rising-edge update clock
    reset                input   1   active-high asynchronous reset
    io_freeBitmap        input  96   caller-owned free-slot bitmap
    io_allocateCount     input   2   confirmed prefix count (0..3)
    io_allocateSlot_0..2 output  7   window head candidate slot ids
    io_canAllocate_0..2  output  1   candidate valid flags

Every port has exactly one declared logical owner.  ``OwnershipLedger``
records runtime claims and rejects unknown ports, wrong roles, and duplicate
or conflicting claims.  A missing DUT port, an undeclared extra DUT port, a
direction mismatch, or a width mismatch raises ``PortContractError``; fields
are never silently filled with zero.

Runtime signal claims are additionally enforced by Toffee's reactor when
drivers built on ``SignalDriver`` are bound to an ``Execution``; this module
owns the static port contract and the ownership ledger used before that
binding.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field

__all__ = [
    "PortSpec",
    "PORT_SPECS",
    "PORT_SPEC_BY_NAME",
    "PortContractError",
    "OwnershipConflictError",
    "OwnershipLedger",
    "BitMapFreeListBundle",
    "bind_bitmapfreelist_bundle",
]


class PortContractError(ValueError):
    """Actual DUT ports do not match the declared bundle contract."""


class OwnershipConflictError(ValueError):
    """A port is claimed twice or by the wrong logical owner."""


@dataclass(frozen=True)
class PortSpec:
    """Declared direction, width, channel and unique owner of one real port."""

    name: str
    direction: str
    width: int
    owner: str
    channel: str
    description: str


PORT_SPECS: tuple[PortSpec, ...] = (
    PortSpec(
        "clock",
        "input",
        1,
        "execution_clock",
        "clock",
        "rising-edge update clock owned by the single Execution clock backend",
    ),
    PortSpec(
        "reset",
        "input",
        1,
        "reset_driver",
        "control",
        "active-high asynchronous reset; release into a legal idle bitmap",
    ),
    PortSpec(
        "io_freeBitmap",
        "input",
        96,
        "caller_driver",
        "request",
        "caller-owned free-slot bitmap (1 = free for refill)",
    ),
    PortSpec(
        "io_allocateCount",
        "input",
        2,
        "caller_driver",
        "request",
        "confirmed prefix count 0..3 consumed at the rising edge",
    ),
    PortSpec(
        "io_allocateSlot_0",
        "output",
        7,
        "output_monitor",
        "candidate",
        "window head candidate slot 0",
    ),
    PortSpec(
        "io_allocateSlot_1",
        "output",
        7,
        "output_monitor",
        "candidate",
        "window head candidate slot 1",
    ),
    PortSpec(
        "io_allocateSlot_2",
        "output",
        7,
        "output_monitor",
        "candidate",
        "window head candidate slot 2",
    ),
    PortSpec(
        "io_canAllocate_0",
        "output",
        1,
        "output_monitor",
        "candidate",
        "candidate valid flag for prefix position 0",
    ),
    PortSpec(
        "io_canAllocate_1",
        "output",
        1,
        "output_monitor",
        "candidate",
        "candidate valid flag for prefix position 1",
    ),
    PortSpec(
        "io_canAllocate_2",
        "output",
        1,
        "output_monitor",
        "candidate",
        "candidate valid flag for prefix position 2",
    ),
)

PORT_SPEC_BY_NAME: Mapping[str, PortSpec] = MappingProxyType(
    {spec.name: spec for spec in PORT_SPECS}
)


def _validated_specs(
    specs: Iterable[PortSpec] = PORT_SPECS,
) -> Mapping[str, PortSpec]:
    validated: dict[str, PortSpec] = {}
    for spec in specs:
        if not isinstance(spec, PortSpec):
            raise PortContractError(f"invalid port specification: {spec!r}")
        if not spec.name or not spec.name.isidentifier():
            raise PortContractError(f"invalid port name: {spec.name!r}")
        if spec.name in validated:
            raise PortContractError(f"duplicate port specification: {spec.name!r}")
        if spec.direction not in ("input", "output"):
            raise PortContractError(
                f"{spec.name}: direction must be 'input' or 'output', got {spec.direction!r}"
            )
        if not isinstance(spec.width, int) or spec.width <= 0:
            raise PortContractError(f"{spec.name}: width must be positive, got {spec.width!r}")
        if not spec.owner or not spec.owner.strip():
            raise PortContractError(f"{spec.name}: owner must be non-empty")
        if not spec.channel or not spec.channel.strip():
            raise PortContractError(f"{spec.name}: channel must be non-empty")
        validated[spec.name] = spec
    if not validated:
        raise PortContractError("bundle requires at least one port specification")
    return MappingProxyType(validated)


def _effective_width(signal: Any) -> tuple[int, int]:
    """Return (effective_width, raw_width) for a real DUT XData leaf.

    The generated BitMapFreeList wrapper creates scalar 1-bit outputs
    (``io_canAllocate_0..2``) and ``clock``/``reset`` with XData width 0.
    Toffee's own ``signal_width`` treats width 0 as a 1-bit scalar.  Record
    the raw width for audit but do not treat 0 as a missing field or zero pad.
    """

    raw = int(signal.W())
    if raw < 0:
        raise PortContractError(f"negative signal width reported: {raw}")
    return (1 if raw == 0 else raw, raw)


def _read_actual_ports(dut: Any) -> Mapping[str, Mapping[str, Any]]:
    xport = dut.GetXPort()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        raise PortContractError(
            "DUT XPort does not expose GetKeys(); cannot verify exported port list"
        )
    names = tuple(get_keys())
    if not names:
        raise PortContractError("DUT XPort reports no exported ports")
    actual: dict[str, Mapping[str, Any]] = {}
    for name in names:
        signal = getattr(dut, name, None)
        if signal is None:
            getter = getattr(xport, "Get", None)
            signal = getter(name) if callable(getter) else None
        if signal is None:
            raise PortContractError(f"XPort lists port {name!r} but DUT exposes no such signal")
        is_out = bool(signal.IsOutIO())
        is_in = bool(signal.IsInIO())
        if is_out == is_in:
            raise PortContractError(
                f"{name}: ambiguous direction (IsOutIO={is_out}, IsInIO={is_in})"
            )
        width, raw_width = _effective_width(signal)
        actual[name] = {
            "direction": "output" if is_out else "input",
            "width": width,
            "raw_width": raw_width,
            "signal": signal,
        }
    return MappingProxyType(actual)


def _validate_actual_ports(
    specs: Mapping[str, PortSpec],
    actual: Mapping[str, Mapping[str, Any]],
) -> None:
    expected_names = set(specs)
    actual_names = set(actual)
    problems: list[str] = []
    missing = sorted(expected_names - actual_names)
    if missing:
        problems.append(f"missing actual DUT ports: {missing}")
    extra = sorted(actual_names - expected_names)
    if extra:
        problems.append(f"undeclared actual DUT ports: {extra}")
    for name in sorted(expected_names & actual_names):
        spec = specs[name]
        info = actual[name]
        if info["direction"] != spec.direction:
            problems.append(
                f"{name}: direction mismatch expected={spec.direction} actual={info['direction']}"
            )
        if info["width"] != spec.width:
            problems.append(
                f"{name}: width mismatch expected={spec.width} "
                f"actual={info['width']} (raw_w={info['raw_width']})"
            )
    if problems:
        raise PortContractError("; ".join(problems))


class OwnershipLedger:
    """Single-owner claim ledger for the declared real DUT ports."""

    def __init__(self, specs: Iterable[PortSpec] = PORT_SPECS) -> None:
        self._specs = _validated_specs(specs)
        self._claims: dict[str, tuple[str, str]] = {}

    @property
    def specs(self) -> Mapping[str, PortSpec]:
        return self._specs

    @property
    def claims(self) -> Mapping[str, tuple[str, str]]:
        return MappingProxyType(self._claims)

    def _validate_claim(self, port: str, owner: str, role: str) -> PortSpec:
        if not isinstance(owner, str) or not owner.strip():
            raise OwnershipConflictError(f"port {port!r} requires a non-empty owner")
        if not isinstance(role, str) or not role.strip():
            raise OwnershipConflictError(f"port {port!r} requires a non-empty role")
        spec = self._specs.get(port)
        if spec is None:
            raise OwnershipConflictError(
                f"unknown port {port!r}; declared ports are {sorted(self._specs)}"
            )
        if role != spec.owner:
            raise OwnershipConflictError(
                f"{port}: role {role!r} conflicts with declared owner {spec.owner!r}"
            )
        existing = self._claims.get(port)
        if existing is not None:
            raise OwnershipConflictError(
                f"{port}: claim conflict; already owned by {existing[0]!r} "
                f"({existing[1]!r}), conflicting claim by {owner!r} ({role!r})"
            )
        return spec

    def claim(self, port: str, *, owner: str, role: str) -> None:
        """Claim one port; duplicate or conflicting claims raise."""

        self._validate_claim(port, owner, role)
        self._claims[port] = (owner, role)

    def claim_many(self, ports: Iterable[str], *, owner: str, role: str) -> None:
        """Atomically claim a group of ports for one owner and role."""

        names = tuple(ports)
        if not names:
            raise OwnershipConflictError("claim_many requires at least one port")
        if len(set(names)) != len(names):
            raise OwnershipConflictError(f"duplicate port in claim request: {names}")
        # Validate the whole request before mutating the ledger.
        for name in names:
            self._validate_claim(name, owner, role)
        for name in names:
            self._claims[name] = (owner, role)

    def release(self, port: str, *, owner: str) -> None:
        existing = self._claims.get(port)
        if existing is None:
            raise OwnershipConflictError(f"{port}: cannot release unclaimed port")
        if existing[0] != owner:
            raise OwnershipConflictError(
                f"{port}: release conflict; owned by {existing[0]!r}, release by {owner!r}"
            )
        del self._claims[port]

    def owner_of(self, port: str) -> tuple[str, str]:
        existing = self._claims.get(port)
        if existing is None:
            raise OwnershipConflictError(f"{port}: port has no owner")
        return existing

    def unclaimed_ports(self) -> tuple[str, ...]:
        return tuple(
            sorted(name for name in self._specs if name not in self._claims)
        )

    def assert_complete(self) -> None:
        missing = self.unclaimed_ports()
        if missing:
            raise OwnershipConflictError(
                f"ports without a unique owner: {list(missing)}"
            )


class BitMapFreeListBundle:
    """Validated Toffee Bundle plus the static unique-ownership ledger."""

    def __init__(self, dut: Any) -> None:
        self._dut = dut
        self._specs = _validated_specs(PORT_SPECS)
        self._actual = _read_actual_ports(dut)
        _validate_actual_ports(self._specs, self._actual)
        schema = {
            name: Field(name, width=spec.width)
            for name, spec in self._specs.items()
        }
        try:
            self._bundle = Bundle.bind(dut, schema, path="bitmapfreelist")
        except Exception as exc:
            raise PortContractError(
                f"Bundle.bind failed for BitMapFreeList ports: {exc}"
            ) from exc
        self._verify_bound_bundle()
        self._ledger = OwnershipLedger(self._specs.values())

    @classmethod
    def bind(cls, dut: Any) -> "BitMapFreeListBundle":
        return cls(dut)

    def _verify_bound_bundle(self) -> None:
        fields = set(self._bundle.fields)
        expected = set(self._specs)
        if fields != expected:
            missing = sorted(expected - fields)
            extra = sorted(fields - expected)
            raise PortContractError(
                f"bound bundle fields mismatch: missing={missing} extra={extra}"
            )
        for name in sorted(expected):
            value = self._bundle[name]
            if value is None:
                raise PortContractError(f"bound bundle field {name!r} resolved to None")

    @property
    def bundle(self) -> Bundle:
        return self._bundle

    @property
    def ledger(self) -> OwnershipLedger:
        return self._ledger

    @property
    def specs(self) -> Mapping[str, PortSpec]:
        return self._specs

    @property
    def actual_ports(self) -> Mapping[str, Mapping[str, Any]]:
        return self._actual

    def _subset(self, names: Iterable[str], path: str) -> Bundle:
        selected = tuple(names)
        for name in selected:
            if name not in self._bundle.fields:
                raise PortContractError(f"unknown bundle field in view: {name!r}")
        return Bundle(
            {name: self._bundle[name] for name in selected},
            path=path,
        )

    @property
    def control_inputs(self) -> Bundle:
        return self._subset(("clock", "reset"), "bitmapfreelist.control")

    @property
    def request_inputs(self) -> Bundle:
        return self._subset(
            ("io_freeBitmap", "io_allocateCount"),
            "bitmapfreelist.request",
        )

    @property
    def candidate_outputs(self) -> Bundle:
        return self._subset(
            (
                "io_allocateSlot_0",
                "io_allocateSlot_1",
                "io_allocateSlot_2",
                "io_canAllocate_0",
                "io_canAllocate_1",
                "io_canAllocate_2",
            ),
            "bitmapfreelist.candidate",
        )

    def claim(self, port: str, *, owner: str, role: str) -> None:
        self._ledger.claim(port, owner=owner, role=role)

    def claim_many(self, ports: Iterable[str], *, owner: str, role: str) -> None:
        self._ledger.claim_many(ports, owner=owner, role=role)

    def claim_channel(self, channel: str, *, owner: str, role: str) -> None:
        ports = tuple(
            spec.name for spec in self._specs.values() if spec.channel == channel
        )
        if not ports:
            raise OwnershipConflictError(f"unknown port channel: {channel!r}")
        self._ledger.claim_many(ports, owner=owner, role=role)

    def assert_ownership_complete(self) -> None:
        self._ledger.assert_complete()

    def sample(self):
        return self._bundle.sample()

    def __getitem__(self, name: str):
        return self._bundle[name]

    def __iter__(self):
        return iter(self._bundle)

    def __len__(self) -> int:
        return len(self._bundle)

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)
        bundle = self.__dict__.get("_bundle")
        if bundle is None:
            raise AttributeError(name)
        try:
            return getattr(bundle, name)
        except AttributeError:
            raise AttributeError(name) from None


def bind_bitmapfreelist_bundle(dut: Any) -> BitMapFreeListBundle:
    """Bind the real BitMapFreeList DUT through a validated Toffee Bundle."""

    return BitMapFreeListBundle(dut)
