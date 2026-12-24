"""Port bundle and ownership contract for ``DummyDPICWrapper_PhyFpRegState``.

The real exported interface has **259 pure inputs and no outputs**:

* ``clock``           1 bit  (xspcomm encodes a 1-bit pin with ``mWidth == 0``)
* ``reset``           1 bit, high active
* ``io_bits_value_0``..``io_bits_value_255``  64 bit each
* ``io_bits_coreid``  8 bit

This module is the single place that maps those physical ports to the logical
fields used by the transaction environment.  It refuses to invent ports or
values:

* a missing pin is an error (never defaulted to zero),
* a width or direction mismatch is an error,
* an unexpected exported pin is an error,
* a value payload must contain exactly 256 values (no zero fill),
* every pin has exactly one owner; a duplicate claim or a claim conflict is an
  error.

The bundle is intentionally free of drive/receive timing policy: the
``Execution`` owns the clock and the environment driver owns the data pins.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from toffee import Bundle, Field
from toffee.data import signal_width

VALUE_COUNT = 256
VALUE_WIDTH = 64
COREID_WIDTH = 8
CLOCK_WIDTH = 1
RESET_WIDTH = 1

CLOCK_PIN = "clock"
RESET_PIN = "reset"
COREID_PIN = "io_bits_coreid"


def value_pin(index: int) -> str:
    """Return the exported pin name of value channel ``index``."""

    if not 0 <= int(index) < VALUE_COUNT:
        raise ValueError(f"value channel {index!r} is outside 0..{VALUE_COUNT - 1}")
    return f"io_bits_value_{int(index)}"


VALUE_PINS: tuple[str, ...] = tuple(value_pin(index) for index in range(VALUE_COUNT))

#: Logical ownership roles and the physical pins each one covers.  Roles never
#: overlap, so two owners can never legitimately claim the same pin.
ROLE_PINS: Mapping[str, tuple[str, ...]] = {
    "clock": (CLOCK_PIN,),
    "reset": (RESET_PIN,),
    "values": VALUE_PINS,
    "coreid": (COREID_PIN,),
}

#: Every required exported input pin in a deterministic order.
REQUIRED_PINS: tuple[str, ...] = (
    (CLOCK_PIN, RESET_PIN) + VALUE_PINS + (COREID_PIN,)
)
EXPECTED_PIN_COUNT = len(REQUIRED_PINS)


class BundleContractError(RuntimeError):
    """Base class for bundle mapping / ownership contract violations."""


class MissingPortError(BundleContractError):
    """A required exported pin is absent from the native package."""


class UnexpectedPortError(BundleContractError):
    """The package exports a pin that the contract does not describe."""


class PortWidthError(BundleContractError):
    """An exported pin has a width other than the contracted width."""


class PortDirectionError(BundleContractError):
    """An exported pin is not an input as required by this DUT."""


class OwnershipError(BundleContractError):
    """Base class for pin ownership violations."""


class DuplicateClaimError(OwnershipError):
    """The same owner claimed the same pins twice."""


class ClaimConflictError(OwnershipError):
    """Two different owners claimed the same pin."""


class IncompleteOwnershipError(OwnershipError):
    """Not every contracted pin has an owner."""


class SampleShapeError(BundleContractError):
    """A value payload does not have exactly 256 values."""


class ValueRangeError(BundleContractError):
    """A payload value does not fit its contracted width."""


@dataclass(frozen=True)
class PortSpec:
    """Contracted view of one exported pin."""

    name: str
    width: int
    role: str
    index: int | None = None


def _specs() -> tuple[PortSpec, ...]:
    specs = [
        PortSpec(CLOCK_PIN, CLOCK_WIDTH, "clock"),
        PortSpec(RESET_PIN, RESET_WIDTH, "reset"),
    ]
    specs.extend(
        PortSpec(pin, VALUE_WIDTH, "values", index)
        for index, pin in enumerate(VALUE_PINS)
    )
    specs.append(PortSpec(COREID_PIN, COREID_WIDTH, "coreid"))
    return tuple(specs)


#: The single authoritative port contract for this DUT.
PORT_SPECS: tuple[PortSpec, ...] = _specs()
SPECS_BY_NAME: Mapping[str, PortSpec] = {spec.name: spec for spec in PORT_SPECS}


def _is_xdata(value: object) -> bool:
    """Duck-type an xspcomm ``XData`` pin without importing a concrete class."""

    return all(
        hasattr(value, attribute)
        for attribute in ("mWidth", "mIOType", "IsInIO", "IsOutIO", "value")
    )


def collect_pin_objects(dut: object) -> dict[str, object]:
    """Collect every exported ``XData`` pin of the native DUT by name."""

    pins: dict[str, object] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:  # pragma: no cover - defensive for swig descriptors
            continue
        if _is_xdata(value):
            pins[name] = value
    return pins


def probe_ports(pins: Mapping[str, object]) -> None:
    """Validate a pin dictionary against :data:`PORT_SPECS`.

    Missing pins, extra pins, width mismatches and wrong directions all raise a
    typed :class:`BundleContractError`; nothing is defaulted.
    """

    missing = [name for name in REQUIRED_PINS if name not in pins]
    if missing:
        raise MissingPortError(
            f"missing {len(missing)} required input pin(s): {missing[:8]}"
            + (" ..." if len(missing) > 8 else "")
        )
    unexpected = sorted(set(pins) - set(REQUIRED_PINS))
    if unexpected:
        raise UnexpectedPortError(
            f"unexpected exported pin(s) not in the {EXPECTED_PIN_COUNT}-pin "
            f"contract: {unexpected[:8]}"
            + (" ..." if len(unexpected) > 8 else "")
        )
    for spec in PORT_SPECS:
        pin = pins[spec.name]
        actual_width = signal_width(pin)
        if actual_width != spec.width:
            raise PortWidthError(
                f"{spec.name} width {actual_width} != contracted {spec.width}"
            )
        if not pin.IsInIO() or pin.IsOutIO():
            raise PortDirectionError(
                f"{spec.name} is not a pure input (IsInIO={pin.IsInIO()}, "
                f"IsOutIO={pin.IsOutIO()})"
            )


class PortOwnership:
    """Tracks exactly one owner per physical pin."""

    def __init__(self) -> None:
        self._owners: dict[str, str] = {}

    @staticmethod
    def pins_for(role: str) -> tuple[str, ...]:
        try:
            return ROLE_PINS[role]
        except KeyError as error:
            raise OwnershipError(f"unknown ownership role {role!r}") from error

    def claim(self, owner: str, roles: Iterable[str]) -> None:
        """Claim one or more roles for ``owner``.

        Claiming the same pins twice by the same owner is a duplicate claim;
        claiming any pin already held by another owner is a conflict.  Either
        way the request is rejected before any ownership state changes.
        """

        if not owner:
            raise OwnershipError("owner name must not be empty")
        requested: list[str] = []
        for role in roles:
            requested.extend(self.pins_for(role))
        if not requested:
            raise OwnershipError(f"owner {owner!r} requested no pins")
        duplicates = sorted({pin for pin in requested if self._owners.get(pin) == owner})
        if duplicates:
            raise DuplicateClaimError(
                f"owner {owner!r} already owns {len(duplicates)} pin(s): "
                f"{duplicates[:8]}"
            )
        conflicts = sorted(
            {
                pin: self._owners[pin]
                for pin in requested
                if pin in self._owners and self._owners[pin] != owner
            }.items()
        )
        if conflicts:
            sample = ", ".join(f"{pin}<-{holder}" for pin, holder in conflicts[:8])
            raise ClaimConflictError(
                f"owner {owner!r} conflicts on {len(conflicts)} pin(s): {sample}"
            )
        for pin in requested:
            self._owners[pin] = owner

    def release(self, owner: str) -> None:
        """Release every pin owned by ``owner`` (no-op for an unknown owner)."""

        for pin in [pin for pin, holder in self._owners.items() if holder == owner]:
            del self._owners[pin]

    def owner_of(self, pin: str) -> str | None:
        return self._owners.get(pin)

    def unclaimed_pins(self) -> tuple[str, ...]:
        return tuple(pin for pin in REQUIRED_PINS if pin not in self._owners)

    def assert_complete(self) -> None:
        unclaimed = self.unclaimed_pins()
        if unclaimed:
            raise IncompleteOwnershipError(
                f"{len(unclaimed)} of {EXPECTED_PIN_COUNT} pin(s) have no owner: "
                f"{unclaimed[:8]}"
                + (" ..." if len(unclaimed) > 8 else "")
            )


class PhyFpRegBundle:
    """Toffee bundle binding the contracted fields to the real native DUT.

    Field layout: ``clock``, ``reset``, ``bits`` (256 values) and ``coreid``.
    ``bits`` is exposed as a tuple because the generated package exposes the
    256 value ports as individual ``XData`` leaves, not a bounded array view.
    """

    def __init__(self, dut: object) -> None:
        self._pins = collect_pin_objects(dut)
        probe_ports(self._pins)
        schema = {
            CLOCK_PIN: Field(CLOCK_PIN, CLOCK_WIDTH),
            RESET_PIN: Field(RESET_PIN, RESET_WIDTH),
            "bits": tuple(Field(pin, VALUE_WIDTH) for pin in VALUE_PINS),
            "coreid": Field(COREID_PIN, COREID_WIDTH),
        }
        self._bundle = Bundle.bind(dut, schema, path="phyfpreg")

    @property
    def bundle(self) -> Bundle:
        return self._bundle

    @property
    def pins(self) -> Mapping[str, object]:
        return self._pins

    def _validate_values(self, values: Sequence[int]) -> tuple[int, ...]:
        if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
            raise SampleShapeError("values must be a sequence of 256 integers")
        if len(values) != VALUE_COUNT:
            raise SampleShapeError(
                f"values must contain exactly {VALUE_COUNT} entries, got {len(values)}; "
                "missing channels are never filled with zero"
            )
        normalized: list[int] = []
        for index, value in enumerate(values):
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueRangeError(f"values[{index}] is not an integer: {value!r}")
            if not 0 <= value < (1 << VALUE_WIDTH):
                raise ValueRangeError(
                    f"values[{index}]={value} does not fit {VALUE_WIDTH} bits"
                )
            normalized.append(value)
        return tuple(normalized)

    def write_inputs(
        self,
        *,
        values: Sequence[int],
        coreid: int,
        reset: int | None = None,
    ) -> None:
        """Drive the data payload; clock is owned by the execution backend.

        ``reset`` is optional so a caller who does not own reset cannot
        accidentally change it.  No field is defaulted: the 256-value payload
        is mandatory and coreid is mandatory.
        """

        normalized = self._validate_values(values)
        if isinstance(coreid, bool) or not isinstance(coreid, int):
            raise ValueRangeError(f"coreid is not an integer: {coreid!r}")
        if not 0 <= coreid < (1 << COREID_WIDTH):
            raise ValueRangeError(
                f"coreid={coreid} does not fit {COREID_WIDTH} bits"
            )
        if reset is not None:
            if reset not in (0, 1):
                raise ValueRangeError(f"reset must be 0 or 1, got {reset!r}")
            self._bundle["reset"].value = reset
        for pin, value in zip(self._bundle["bits"], normalized):
            pin.value = value
        self._bundle["coreid"].value = coreid

    def read_inputs(self) -> dict[str, object]:
        """Return an immutable snapshot of the currently visible pins."""

        snapshot = self._bundle.sample().as_dict()
        bits = tuple(int(value) for value in snapshot["bits"])
        return {
            "clock": int(snapshot["clock"]),
            "reset": int(snapshot["reset"]),
            "bits": bits,
            "coreid": int(snapshot["coreid"]),
        }


def build_bundle(dut: object) -> PhyFpRegBundle:
    """Bind the contracted bundle to a real native DUT instance."""

    return PhyFpRegBundle(dut)
