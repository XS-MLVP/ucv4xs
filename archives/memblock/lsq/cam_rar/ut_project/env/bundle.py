"""Exported-port Bundle mapping and ownership for LqPAddrModule.

The real generated DUT (ut_project/dut/LqPAddrModule) exports exactly:

* one clock input (`clock`);
* three write ports (`io_wen_k`, `io_waddr_k`, `io_wdata_k`);
* three releaseViolationM query keys (`io_releaseViolationMdata_0..2`);
* one releaseM query key (`io_releaseMdata_2`, only port 2 is exported);
* per-slot 1-bit compare masks (`io_releaseViolationMmask_{0,1,2}_0..95`
  and `io_releaseMmask_2_0..95`).

This module binds every exported pin through a Toffee `Bundle` and checks the
declared field set, direction and width against the native XData pins.  Missing
fields, unexpected extra fields, width/direction mismatches and duplicate
ownership claims raise explicit errors.  No cropped/absent interface
(`releaseM` ports 0/1, `violationMmask`/`violationCheckLine`, reset or
synchronous read ports) is invented and missing fields are never zero-padded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field

DUT_NAME = "LqPAddrModule"

NUM_SLOTS = 96
WRITE_PORTS = 3
VIOLATION_QUERY_PORTS = 3
RELEASE_QUERY_PORT = 2
ADDR_WIDTH = 7
KEY_WIDTH = 16
MASK_BIT_WIDTH = 1

ROLE_EXECUTION_BACKEND = "execution_backend"
ROLE_WRITE_DRIVER = "write_driver"
ROLE_QUERY_DRIVER = "query_driver"
ROLE_MONITOR = "monitor"

QUERY_PORTS: tuple[str, ...] = (
    "io_releaseViolationMdata_0",
    "io_releaseViolationMdata_1",
    "io_releaseViolationMdata_2",
    "io_releaseMdata_2",
)

MASK_PREFIXES: dict[str, str] = {
    "viol0": "io_releaseViolationMmask_0_",
    "viol1": "io_releaseViolationMmask_1_",
    "viol2": "io_releaseViolationMmask_2_",
    "release2": "io_releaseMmask_2_",
}


class PortBindingError(ValueError):
    """Raised when the real exported interface differs from the declared map."""


class OwnershipError(RuntimeError):
    """Raised on unknown, duplicate, conflicting or missing port ownership."""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One exported pin with its direction, effective width and owner role."""

    name: str
    direction: str
    width: int
    group: str
    owner_role: str

    @property
    def is_input(self) -> bool:
        return self.direction == "input"

    @property
    def is_output(self) -> bool:
        return self.direction == "output"


def _build_port_specs() -> tuple[PortSpec, ...]:
    specs: list[PortSpec] = [
        PortSpec("clock", "input", 1, "clock", ROLE_EXECUTION_BACKEND),
    ]
    for port in range(WRITE_PORTS):
        specs.append(
            PortSpec(f"io_wen_{port}", "input", 1, f"write{port}", ROLE_WRITE_DRIVER)
        )
        specs.append(
            PortSpec(
                f"io_waddr_{port}", "input", ADDR_WIDTH, f"write{port}", ROLE_WRITE_DRIVER
            )
        )
        specs.append(
            PortSpec(
                f"io_wdata_{port}", "input", KEY_WIDTH, f"write{port}", ROLE_WRITE_DRIVER
            )
        )
    for port in range(VIOLATION_QUERY_PORTS):
        specs.append(
            PortSpec(
                f"io_releaseViolationMdata_{port}",
                "input",
                KEY_WIDTH,
                "query_violation",
                ROLE_QUERY_DRIVER,
            )
        )
    specs.append(
        PortSpec(
            f"io_releaseMdata_{RELEASE_QUERY_PORT}",
            "input",
            KEY_WIDTH,
            "query_release",
            ROLE_QUERY_DRIVER,
        )
    )
    for port in range(VIOLATION_QUERY_PORTS):
        for slot in range(NUM_SLOTS):
            specs.append(
                PortSpec(
                    f"io_releaseViolationMmask_{port}_{slot}",
                    "output",
                    MASK_BIT_WIDTH,
                    f"mask_violation_{port}",
                    ROLE_MONITOR,
                )
            )
    for slot in range(NUM_SLOTS):
        specs.append(
            PortSpec(
                f"io_releaseMmask_{RELEASE_QUERY_PORT}_{slot}",
                "output",
                MASK_BIT_WIDTH,
                f"mask_release_{RELEASE_QUERY_PORT}",
                ROLE_MONITOR,
            )
        )
    return tuple(specs)


PORT_SPECS: tuple[PortSpec, ...] = _build_port_specs()
PORT_SPEC_BY_NAME: dict[str, PortSpec] = {spec.name: spec for spec in PORT_SPECS}


def _check_spec_uniqueness() -> None:
    if len(PORT_SPEC_BY_NAME) != len(PORT_SPECS):
        raise PortBindingError("duplicate field name in LqPAddrModule Bundle schema")


_check_spec_uniqueness()

EXPECTED_PORT_NAMES: tuple[str, ...] = tuple(spec.name for spec in PORT_SPECS)


def ports_for_role(role: str) -> tuple[PortSpec, ...]:
    """Return every spec assigned to `role`."""
    return tuple(spec for spec in PORT_SPECS if spec.owner_role == role)


def bundle_schema() -> dict[str, Field]:
    """Return the Toffee Bundle schema in exported-port order.

    Field names are the real RTL pin names so samples, failures and ownership
    records map directly back to the DUT interface.
    """
    return {spec.name: Field(spec.name, spec.width) for spec in PORT_SPECS}


def _effective_width(signal: Any) -> int:
    """Return the effective bit width used by the generated XData wrappers.

    The generated 1-bit pins are constructed as `XData(0, ...)`; Toffee's
    `signal_width` reports that as width 1.  Mirror that convention here.
    """
    raw = int(signal.W())
    return 1 if raw <= 0 else raw


def validate_exported_ports(dut: Any) -> None:
    """Validate the real DUT pin set, direction and width against PORT_SPECS.

    Raises `PortBindingError` listing every discrepancy instead of silently
    dropping, adding or zero-padding fields.
    """
    issues: list[str] = []
    expected = set(EXPECTED_PORT_NAMES)

    get_xport = getattr(dut, "GetXPort", None)
    if not callable(get_xport):
        raise PortBindingError(
            "native DUT has no callable GetXPort(); cannot verify the exported interface"
        )
    xport = get_xport()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        raise PortBindingError(
            "native DUT XPort has no callable GetKeys(); cannot verify exported pins"
        )
    actual = {str(name) for name in get_keys()}
    missing_keys = sorted(expected - actual)
    extra_keys = sorted(actual - expected)
    if missing_keys:
        issues.append(f"missing exported ports ({len(missing_keys)}): {missing_keys[:8]}")
    if extra_keys:
        issues.append(f"unexpected exported ports ({len(extra_keys)}): {extra_keys[:8]}")

    for spec in PORT_SPECS:
        if not hasattr(dut, spec.name):
            issues.append(f"missing native attribute {spec.name!r}")
            continue
        signal = getattr(dut, spec.name)
        if not all(callable(getattr(signal, probe, None)) for probe in ("W", "IsOutIO")):
            issues.append(f"port {spec.name!r} is not an XData-like signal")
            continue
        is_output = bool(signal.IsOutIO())
        expected_output = spec.is_output
        if is_output != expected_output:
            issues.append(
                f"direction mismatch for {spec.name!r}: "
                f"expected={spec.direction} actual={'output' if is_output else 'input'}"
            )
        actual_width = _effective_width(signal)
        if actual_width != spec.width:
            issues.append(
                f"width mismatch for {spec.name!r}: "
                f"expected={spec.width} actual={actual_width}"
            )

    if issues:
        raise PortBindingError(
            f"{DUT_NAME} exported-port contract mismatch: " + "; ".join(issues)
        )


class LqPAddrBundle(Bundle):
    """Complete Bound view over all exported LqPAddrModule pins."""

    @classmethod
    def bind_dut(cls, dut: Any) -> "LqPAddrBundle":
        """Validate the exported pins and bind them through a Toffee Bundle."""
        validate_exported_ports(dut)
        schema = bundle_schema()
        try:
            bound = cls.bind(dut, schema, path="lq_paddr")
        except (AttributeError, KeyError, TypeError, ValueError) as error:
            raise PortBindingError(
                f"failed to bind {DUT_NAME} exported ports through Bundle: {error}"
            ) from error
        if not isinstance(bound, cls):  # defensive: cls.bind must preserve subclass
            raise PortBindingError("Bundle.bind did not return LqPAddrBundle")
        return bound


def decode_mask(sample: Mapping[str, Any], prefix_key: str) -> int:
    """Reconstruct the 96-bit per-slot mask from one Bundle sample.

    `prefix_key` is a key of `MASK_PREFIXES` (viol0/viol1/viol2/release2).
    The result has bit `slot` equal to the exported mask bit for that slot.
    """
    try:
        prefix = MASK_PREFIXES[prefix_key]
    except KeyError as error:
        raise KeyError(f"unknown mask prefix key: {prefix_key!r}") from error
    mask = 0
    for slot in range(NUM_SLOTS):
        name = f"{prefix}{slot}"
        if name not in sample:
            raise KeyError(f"Bundle sample is missing mask field {name!r}")
        if int(sample[name]) & 1:
            mask |= 1 << slot
    return mask


@dataclass(frozen=True, slots=True)
class OwnershipRecord:
    """Registered sole owner of one port."""

    owner_id: int
    label: str
    role: str


class PortOwnership:
    """Explicit uniqueness registry for driven and observed ports.

    Toffee Execution/Reactor additionally enforces signal-level driver claims;
    this table catches duplicate ownership at the environment boundary, before
    a second driver or monitor silently re-binds the same field.
    """

    def __init__(self) -> None:
        self._owners: dict[str, OwnershipRecord] = {}

    def claim_role(
        self,
        role: str,
        owner: object,
        *,
        label: str | None = None,
    ) -> tuple[str, ...]:
        """Claim every exported port assigned to `role` for `owner`."""
        specs = ports_for_role(role)
        if not specs:
            known = sorted({spec.owner_role for spec in PORT_SPECS})
            raise OwnershipError(f"unknown ownership role {role!r}; expected one of {known}")
        if role == ROLE_MONITOR:
            if any(spec.is_input for spec in specs):
                raise OwnershipError("monitor role must only cover output ports")
        else:
            if any(spec.is_output for spec in specs):
                raise OwnershipError(f"role {role!r} must only cover driven input ports")
        owner_id = id(owner)
        owner_label = label or f"{role}:{owner_id:x}"
        record = OwnershipRecord(owner_id=owner_id, label=owner_label, role=role)
        claimed: list[str] = []
        for spec in specs:
            previous = self._owners.get(spec.name)
            if previous is not None:
                if previous.owner_id != owner_id or previous.role != role:
                    raise OwnershipError(
                        f"claim conflict for {spec.name!r}: already owned by "
                        f"{previous.label!r} ({previous.role}), cannot claim for "
                        f"{owner_label!r} ({role})"
                    )
                claimed.append(spec.name)
                continue
            self._owners[spec.name] = record
            claimed.append(spec.name)
        return tuple(claimed)

    def claim_field(
        self,
        name: str,
        owner: object,
        *,
        role: str,
        label: str | None = None,
    ) -> None:
        """Claim one declared field for `owner` under `role` (for diagnostics)."""
        spec = PORT_SPEC_BY_NAME.get(name)
        if spec is None:
            raise OwnershipError(f"unknown port {name!r}; not an exported LqPAddrModule pin")
        if spec.owner_role != role:
            raise OwnershipError(
                f"role mismatch for {name!r}: expected {spec.owner_role!r}, got {role!r}"
            )
        owner_id = id(owner)
        owner_label = label or f"{role}:{owner_id:x}"
        previous = self._owners.get(name)
        if previous is not None:
            if previous.owner_id != owner_id or previous.role != role:
                raise OwnershipError(
                    f"claim conflict for {name!r}: already owned by {previous.label!r} "
                    f"({previous.role}), cannot claim for {owner_label!r} ({role})"
                )
            return
        self._owners[name] = OwnershipRecord(owner_id=owner_id, label=owner_label, role=role)

    def release(self, owner: object) -> None:
        """Release every field currently owned by `owner`."""
        owner_id = id(owner)
        for name in [name for name, rec in self._owners.items() if rec.owner_id == owner_id]:
            del self._owners[name]

    def owner_of(self, name: str) -> OwnershipRecord | None:
        return self._owners.get(name)

    def unclaimed(self) -> tuple[str, ...]:
        return tuple(name for name in EXPECTED_PORT_NAMES if name not in self._owners)

    def ensure_complete(self) -> None:
        missing = self.unclaimed()
        if missing:
            raise OwnershipError(
                f"{len(missing)} port(s) have no owner: {list(missing[:8])}"
            )

    def snapshot(self) -> dict[str, OwnershipRecord]:
        return dict(self._owners)
