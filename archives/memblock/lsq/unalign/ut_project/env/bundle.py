"""Port mapping, contract checks, and ownership for the real UnalignQueue DUT.

This module is the single place that maps the real generated Picker ports to
Toffee Bundle fields.  It intentionally binds the actual exported port names
from `ut_project/dut/UnalignQueue/__init__.py` instead of constructing an
alias layer or silently filling missing fields with zero.

Contract checked here (from `docs/spec/design/UnalignQueue.md` section 2):

* every exported DUT port is bound exactly once (no missing or extra fields);
* every field has the exact width of the real exported port;
* every field has the expected direction (input / output);
* every leaf has one owner, inputs may be claimed by one producer only, and
  outputs are observation-only and can never be driven.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_width


class BundleContractError(ValueError):
    """The real DUT ports and the Bundle contract disagree."""


class PortOwnershipError(RuntimeError):
    """A port was claimed by the wrong owner or claimed more than once."""


@dataclass(frozen=True, slots=True)
class LeafSpec:
    """Expected metadata for one physical DUT signal leaf."""

    attr: str
    width: int
    direction: str  # "in" or "out"
    owner: str
    protocol: str


# Dotted Bundle leaf path -> expected real port contract.
# Paths use tuples for lane/slot indexes (rendered with [i] by Bundle.leaves).
LEAF_SPECS: dict[str, LeafSpec] = {
    "clock": LeafSpec("clock", 1, "in", "harness", "clock"),
    "reset": LeafSpec("reset", 1, "in", "harness", "reset"),
    "redirect.valid": LeafSpec("io_redirect_valid", 1, "in", "redirect", "redirect"),
    "redirect.bits.first_flag": LeafSpec(
        "io_redirect_bits_first_flag", 1, "in", "redirect", "redirect"
    ),
    "redirect.bits.second_flag": LeafSpec(
        "io_redirect_bits_second_flag", 1, "in", "redirect", "redirect"
    ),
    "redirect.bits.value": LeafSpec(
        "io_redirect_bits_value", 6, "in", "redirect", "redirect"
    ),
    "fromStaS1[0].valid": LeafSpec(
        "io_fromStaS1_0_valid", 1, "in", "sta_lane0", "fromStaS1"
    ),
    "fromStaS1[0].ready": LeafSpec(
        "io_fromStaS1_0_ready", 1, "out", "monitor", "fromStaS1"
    ),
    "fromStaS1[0].bits.sqIdx.first_flag": LeafSpec(
        "io_fromStaS1_0_bits_sqIdx_first_flag", 1, "in", "sta_lane0", "fromStaS1"
    ),
    "fromStaS1[0].bits.sqIdx.second_flag": LeafSpec(
        "io_fromStaS1_0_bits_sqIdx_second_flag", 1, "in", "sta_lane0", "fromStaS1"
    ),
    "fromStaS1[0].bits.sqIdx.value": LeafSpec(
        "io_fromStaS1_0_bits_sqIdx_value", 6, "in", "sta_lane0", "fromStaS1"
    ),
    "fromStaS1[0].bits.paddr": LeafSpec(
        "io_fromStaS1_0_bits_paddr", 48, "in", "sta_lane0", "fromStaS1"
    ),
    "fromStaS1[1].valid": LeafSpec(
        "io_fromStaS1_1_valid", 1, "in", "sta_lane1", "fromStaS1"
    ),
    "fromStaS1[1].ready": LeafSpec(
        "io_fromStaS1_1_ready", 1, "out", "monitor", "fromStaS1"
    ),
    "fromStaS1[1].bits.sqIdx.first_flag": LeafSpec(
        "io_fromStaS1_1_bits_sqIdx_first_flag", 1, "in", "sta_lane1", "fromStaS1"
    ),
    "fromStaS1[1].bits.sqIdx.second_flag": LeafSpec(
        "io_fromStaS1_1_bits_sqIdx_second_flag", 1, "in", "sta_lane1", "fromStaS1"
    ),
    "fromStaS1[1].bits.sqIdx.value": LeafSpec(
        "io_fromStaS1_1_bits_sqIdx_value", 6, "in", "sta_lane1", "fromStaS1"
    ),
    "fromStaS1[1].bits.paddr": LeafSpec(
        "io_fromStaS1_1_bits_paddr", 48, "in", "sta_lane1", "fromStaS1"
    ),
    "fromSQ.addrReadyPtr.first_flag": LeafSpec(
        "io_fromSQ_addrReadyPtr_first_flag", 1, "in", "sq", "fromSQ"
    ),
    "fromSQ.addrReadyPtr.second_flag": LeafSpec(
        "io_fromSQ_addrReadyPtr_second_flag", 1, "in", "sq", "fromSQ"
    ),
    "fromSQ.addrReadyPtr.value": LeafSpec(
        "io_fromSQ_addrReadyPtr_value", 6, "in", "sq", "fromSQ"
    ),
    "toDeqModule.valid": LeafSpec(
        "io_toDeqModule_valid", 1, "out", "monitor", "toDeqModule"
    ),
    "toDeqModule.ready": LeafSpec(
        "io_toDeqModule_ready", 1, "in", "deq_consumer", "toDeqModule"
    ),
    "toDeqModule.bits.paddr": LeafSpec(
        "io_toDeqModule_bits_paddr", 48, "out", "monitor", "toDeqModule"
    ),
    "toDeqModule.bits.sqIdx.first_flag": LeafSpec(
        "io_toDeqModule_bits_sqIdx_first_flag", 1, "out", "monitor", "toDeqModule"
    ),
    "toDeqModule.bits.sqIdx.second_flag": LeafSpec(
        "io_toDeqModule_bits_sqIdx_second_flag", 1, "out", "monitor", "toDeqModule"
    ),
    "toDeqModule.bits.sqIdx.value": LeafSpec(
        "io_toDeqModule_bits_sqIdx_value", 6, "out", "monitor", "toDeqModule"
    ),
    "forwardEntries[0].paddr": LeafSpec(
        "io_forwardEntries_0_paddr", 48, "out", "monitor", "forwardEntries"
    ),
    "forwardEntries[0].sqIdx.first_flag": LeafSpec(
        "io_forwardEntries_0_sqIdx_first_flag", 1, "out", "monitor", "forwardEntries"
    ),
    "forwardEntries[0].sqIdx.second_flag": LeafSpec(
        "io_forwardEntries_0_sqIdx_second_flag", 1, "out", "monitor", "forwardEntries"
    ),
    "forwardEntries[0].sqIdx.value": LeafSpec(
        "io_forwardEntries_0_sqIdx_value", 6, "out", "monitor", "forwardEntries"
    ),
    "forwardEntries[1].paddr": LeafSpec(
        "io_forwardEntries_1_paddr", 48, "out", "monitor", "forwardEntries"
    ),
    "forwardEntries[1].sqIdx.first_flag": LeafSpec(
        "io_forwardEntries_1_sqIdx_first_flag", 1, "out", "monitor", "forwardEntries"
    ),
    "forwardEntries[1].sqIdx.second_flag": LeafSpec(
        "io_forwardEntries_1_sqIdx_second_flag", 1, "out", "monitor", "forwardEntries"
    ),
    "forwardEntries[1].sqIdx.value": LeafSpec(
        "io_forwardEntries_1_sqIdx_value", 6, "out", "monitor", "forwardEntries"
    ),
    "forwardValid[0]": LeafSpec(
        "io_forwardValid_0", 1, "out", "monitor", "forwardValid"
    ),
    "forwardValid[1]": LeafSpec(
        "io_forwardValid_1", 1, "out", "monitor", "forwardValid"
    ),
}


# Bundle.bind schema: nested mappings/tuples mirror the design hierarchy while
# every leaf uses Field(<actual dut attribute>, <exact width>).
def _sq_schema(prefix: str) -> dict[str, Any]:
    return {
        "first_flag": Field(f"{prefix}_first_flag", 1),
        "second_flag": Field(f"{prefix}_second_flag", 1),
        "value": Field(f"{prefix}_value", 6),
    }


def _sta_lane_schema(lane: int) -> dict[str, Any]:
    prefix = f"io_fromStaS1_{lane}"
    return {
        "valid": Field(f"{prefix}_valid", 1),
        "ready": Field(f"{prefix}_ready", 1),
        "bits": {
            "sqIdx": _sq_schema(f"{prefix}_bits_sqIdx"),
            "paddr": Field(f"{prefix}_bits_paddr", 48),
        },
    }


def _forward_slot_schema(slot: int) -> dict[str, Any]:
    prefix = f"io_forwardEntries_{slot}"
    return {
        "paddr": Field(f"{prefix}_paddr", 48),
        "sqIdx": _sq_schema(f"{prefix}_sqIdx"),
    }


BUNDLE_SCHEMA: dict[str, Any] = {
    "clock": Field("clock", 1),
    "reset": Field("reset", 1),
    "redirect": {
        "valid": Field("io_redirect_valid", 1),
        "bits": _sq_schema("io_redirect_bits"),
    },
    "fromStaS1": (
        _sta_lane_schema(0),
        _sta_lane_schema(1),
    ),
    "fromSQ": {
        "addrReadyPtr": _sq_schema("io_fromSQ_addrReadyPtr"),
    },
    "toDeqModule": {
        "valid": Field("io_toDeqModule_valid", 1),
        "ready": Field("io_toDeqModule_ready", 1),
        "bits": {
            "paddr": Field("io_toDeqModule_bits_paddr", 48),
            "sqIdx": _sq_schema("io_toDeqModule_bits_sqIdx"),
        },
    },
    "forwardEntries": (
        _forward_slot_schema(0),
        _forward_slot_schema(1),
    ),
    "forwardValid": (
        Field("io_forwardValid_0", 1),
        Field("io_forwardValid_1", 1),
    ),
}


def _signal_direction(signal: Any) -> str | None:
    """Read the real direction metadata exported by the native wrapper."""

    if callable(getattr(signal, "IsBiIO", None)) and signal.IsBiIO():
        return "inout"
    if callable(getattr(signal, "IsInIO", None)) and signal.IsInIO():
        return "in"
    if callable(getattr(signal, "IsOutIO", None)) and signal.IsOutIO():
        return "out"
    return None


def _leaf_path(bundle_path: str, raw_path: str) -> str:
    prefix = f"{bundle_path}."
    if not raw_path.startswith(prefix):
        raise BundleContractError(
            f"leaf path {raw_path!r} does not belong to bundle {bundle_path!r}"
        )
    return raw_path[len(prefix):]


def _actual_ports(dut: Any) -> dict[str, Any]:
    """Return every exported DUT signal attribute keyed by attribute name."""

    ports: dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("__"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if callable(getattr(value, "IsOutIO", None)) or callable(
            getattr(value, "W", None)
        ):
            ports[name] = value
    return ports


def validate_bundle_contract(bundle: Bundle, dut: Any, *, path: str = "unalignqueue") -> None:
    """Cross-check a bound Bundle against the real DUT port contract.

    Missing/extra fields, width mismatches, direction mismatches, duplicate
    bindings and ownership conflicts raise instead of being zero-filled.
    """

    actual_ports = _actual_ports(dut)
    expected_attrs = {spec.attr for spec in LEAF_SPECS.values()}

    missing_ports = sorted(expected_attrs - set(actual_ports))
    if missing_ports:
        raise BundleContractError(
            f"real DUT is missing expected exported port(s): {missing_ports}"
        )
    extra_ports = sorted(set(actual_ports) - expected_attrs)
    if extra_ports:
        raise BundleContractError(
            f"real DUT exports unbound port(s) not in Bundle contract: {extra_ports}"
        )

    bound: dict[str, Any] = {}
    identities: dict[tuple[str, int], str] = {}
    for raw_path, signal in bundle.leaves():
        leaf_path = _leaf_path(path, raw_path)
        if leaf_path in bound:
            raise BundleContractError(f"duplicate Bundle leaf: {leaf_path}")
        if leaf_path not in LEAF_SPECS:
            raise BundleContractError(f"unexpected Bundle field: {leaf_path}")
        bound[leaf_path] = signal

        identity = _signal_identity(signal)
        if identity in identities:
            raise BundleContractError(
                f"signal {leaf_path} is bound twice (also as {identities[identity]})"
            )
        identities[identity] = leaf_path

        spec = LEAF_SPECS[leaf_path]
        actual_width = signal_width(signal)
        if actual_width != spec.width:
            raise BundleContractError(
                f"{leaf_path} width mismatch: expected={spec.width}, actual={actual_width}"
            )
        actual_direction = _signal_direction(signal)
        if actual_direction is None:
            raise BundleContractError(f"{leaf_path} has no readable direction metadata")
        if actual_direction != spec.direction:
            raise BundleContractError(
                f"{leaf_path} direction mismatch: expected={spec.direction}, "
                f"actual={actual_direction}"
            )
        actual_attr = _attr_for_signal(dut, signal)
        if actual_attr != spec.attr:
            raise BundleContractError(
                f"{leaf_path} is bound to {actual_attr!r}, expected {spec.attr!r}"
            )

    missing_leaves = sorted(set(LEAF_SPECS) - set(bound))
    if missing_leaves:
        raise BundleContractError(
            f"Bundle is missing expected field(s): {missing_leaves}"
        )


def _signal_identity(signal: Any) -> tuple[str, int]:
    native_self = getattr(signal, "CSelf", None)
    if callable(native_self):
        return ("native", int(native_self()))
    return ("python", id(signal))


def _attr_for_signal(dut: Any, signal: Any) -> str | None:
    for name in dir(dut):
        if name.startswith("__"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if value is signal:
            return name
    return None


class PortClaimRegistry:
    """Enforce unique input ownership for one Bundle binding.

    A claim on an output, a duplicate claim of the same leaf, or a conflicting
    claim by another owner is an error.  The registry records declared input
    ownership before drivers are attached; Toffee SignalDriver also enforces
    single-driver claims on the live Execution reactor.
    """

    def __init__(self, bundle: Bundle, *, path: str = "unalignqueue") -> None:
        self._path = path
        self._leaves = {
            _leaf_path(path, raw_path): signal
            for raw_path, signal in bundle.leaves()
        }
        self._claims: dict[str, str] = {}

    def claim(self, owner: str, paths: Iterable[str]) -> None:
        if not owner:
            raise PortOwnershipError("claim owner must be a non-empty string")
        for leaf_path in paths:
            if leaf_path not in self._leaves:
                raise BundleContractError(f"cannot claim unknown port {leaf_path!r}")
            spec = LEAF_SPECS.get(leaf_path)
            if spec is None:
                raise BundleContractError(f"port {leaf_path!r} has no contract entry")
            if spec.direction != "in":
                raise PortOwnershipError(
                    f"cannot claim {leaf_path!r} for {owner!r}: it is an output"
                )
            previous = self._claims.get(leaf_path)
            if previous is not None:
                raise PortOwnershipError(
                    f"duplicate claim on {leaf_path!r}: already owned by "
                    f"{previous!r}, cannot also be claimed by {owner!r}"
                )
            self._claims[leaf_path] = owner

    def claims(self) -> Mapping[str, str]:
        return dict(self._claims)

    def missing_inputs(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                leaf_path
                for leaf_path, spec in LEAF_SPECS.items()
                if spec.direction == "in" and leaf_path not in self._claims
            )
        )

    def require_all_inputs_claimed(self) -> None:
        missing = self.missing_inputs()
        if missing:
            raise PortOwnershipError(
                f"input port(s) without an owner: {list(missing)}"
            )


def bind_unalignqueue_bundle(dut: Any) -> Bundle:
    """Bind all real UnalignQueue ports and validate the full contract."""

    bundle = Bundle.bind(dut, BUNDLE_SCHEMA, path="unalignqueue")
    validate_bundle_contract(bundle, dut, path="unalignqueue")
    return bundle


def bundle_leaf_map(bundle: Bundle, *, path: str = "unalignqueue") -> dict[str, Any]:
    """Return a dotted-leaf-path -> live signal mapping for a validated bundle."""

    leaves: dict[str, Any] = {}
    for raw_path, signal in bundle.leaves():
        leaf_path = _leaf_path(path, raw_path)
        if leaf_path in leaves:
            raise BundleContractError(f"duplicate Bundle leaf: {leaf_path}")
        leaves[leaf_path] = signal
    return leaves
