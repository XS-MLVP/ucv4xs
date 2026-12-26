"""Port bundles for the real LoadQueueRAW native DUT.

This module is the single place that binds the exported top-level pins of the
compiled `dut.LoadQueueRAW.DUTLoadQueueRAW` package to Toffee
`Bundle`/`Field` objects.  It records, for every port:

* the owner bundle (unique across the whole DUT),
* the port direction (input vs output),
* the exported width (logical width, 1 for scalar pins), and
* the exact physical port name exported by the generated wrapper.

Binding is intentionally strict:

* a port exported by the DUT but missing from the schema raises
  `BundleBindingError` (no silent zero-fill or partial binding);
* a schema port not exported by the DUT raises `BundleBindingError`;
* a port claimed by two owners raises `BundleBindingError`;
* a direction or width mismatch raises `BundleBindingError`;
* only input-only bundles may be claimed by a driver, and each bundle may be
  claimed by at most one driver.

The schema below is derived from the actual generated wrapper
(`ut_project/dut/LoadQueueRAW/__init__.py`, 119 ports) and the port table in
`docs/spec/design/LoadQueueRAW.md`.  It does not expand the exported
interface and does not copy any shared implementation.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterator, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_width

__all__ = [
    "BundleBindingError",
    "Port",
    "PortClaim",
    "BundleSet",
    "default_channel_specs",
    "bind_bundles",
    "iter_port_claims",
]


class BundleBindingError(ValueError):
    """Raised when actual DUT ports and Bundle ownership do not match."""


@dataclass(frozen=True)
class Port:
    """Declarative description of one exported DUT port leaf."""

    name: str
    width: int
    direction: str  # "in" or "out"

    def __post_init__(self) -> None:
        if self.direction not in ("in", "out"):
            raise ValueError(f"invalid port direction: {self.direction!r}")
        if type(self.width) is not int or self.width <= 0:
            raise ValueError(f"invalid port width for {self.name!r}: {self.width!r}")

    def field(self) -> Field:
        return Field(self.name, self.width)


@dataclass(frozen=True)
class PortClaim:
    """One leaf ownership record: bundle owner + field path -> actual port."""

    owner: str
    path: str
    port: Port


# ---------------------------------------------------------------------------
# Port schema helpers (exact exported names and widths)
# ---------------------------------------------------------------------------


def _rob_idx(prefix: str, direction: str) -> dict[str, Port]:
    return {
        "flag": Port(f"{prefix}_flag", 1, direction),
        "value": Port(f"{prefix}_value", 8, direction),
        "isFormer": Port(f"{prefix}_isFormer", 1, direction),
    }


def _ftq_ptr(prefix: str, direction: str) -> dict[str, Port]:
    return {
        "flag": Port(f"{prefix}_flag", 1, direction),
        "value": Port(f"{prefix}_value", 6, direction),
    }


def _sq_idx(prefix: str, direction: str) -> dict[str, Port]:
    return {
        "first_flag": Port(f"{prefix}_first_flag", 1, direction),
        "second_flag": Port(f"{prefix}_second_flag", 1, direction),
        "value": Port(f"{prefix}_value", 6, direction),
    }


def _query_req_bits(prefix: str) -> dict[str, Any]:
    return {
        "robIdx": _rob_idx(f"{prefix}_robIdx", "in"),
        "paddr": Port(f"{prefix}_paddr", 48, "in"),
        "sqIdx": _sq_idx(f"{prefix}_sqIdx", "in"),
        "dataValid": Port(f"{prefix}_dataValid", 1, "in"),
        "mask": Port(f"{prefix}_mask", 16, "in"),
        "isRVC": Port(f"{prefix}_isRVC", 1, "in"),
        "ftqPtr": _ftq_ptr(f"{prefix}_ftqPtr", "in"),
        "ftqOffset": Port(f"{prefix}_ftqOffset", 5, "in"),
    }


def _query_input_bundle(lane: int) -> dict[str, Any]:
    prefix = f"io_query_{lane}"
    return {
        "req_valid": Port(f"{prefix}_req_valid", 1, "in"),
        "req_bits": _query_req_bits(f"{prefix}_req_bits"),
        "revokeLastCycle": Port(f"{prefix}_revokeLastCycle", 1, "in"),
        "revokeLastLastCycle": Port(f"{prefix}_revokeLastLastCycle", 1, "in"),
    }


def _store_input_bundle(port: int) -> dict[str, Any]:
    prefix = f"io_storeIn_{port}"
    return {
        "valid": Port(f"{prefix}_valid", 1, "in"),
        "bits": {
            "uop": {
                "robIdx": _rob_idx(f"{prefix}_bits_uop_robIdx", "in"),
                "ftqPtr": _ftq_ptr(f"{prefix}_bits_uop_ftqPtr", "in"),
                "ftqOffset": Port(f"{prefix}_bits_uop_ftqOffset", 5, "in"),
                "isRVC": Port(f"{prefix}_bits_uop_isRVC", 1, "in"),
            },
            "tlbMiss": Port(f"{prefix}_bits_tlbMiss", 1, "in"),
            "paddr": Port(f"{prefix}_bits_paddr", 48, "in"),
            "mask": Port(f"{prefix}_bits_mask", 16, "in"),
            "wlineflag": Port(f"{prefix}_bits_wlineflag", 1, "in"),
        },
    }


def _rollback_output_bundle(port: int) -> dict[str, Any]:
    prefix = f"io_rollback_{port}"
    return {
        "valid": Port(f"{prefix}_valid", 1, "out"),
        "bits": {
            "ftqIdx": _ftq_ptr(f"{prefix}_bits_ftqIdx", "out"),
            "ftqOffset": Port(f"{prefix}_bits_ftqOffset", 5, "out"),
            "isRVC": Port(f"{prefix}_bits_isRVC", 1, "out"),
            "robIdx": _rob_idx(f"{prefix}_bits_robIdx", "out"),
            "stFtqIdx": _ftq_ptr(f"{prefix}_bits_stFtqIdx", "out"),
            "stFtqOffset": Port(f"{prefix}_bits_stFtqOffset", 5, "out"),
            "stIsRVC": Port(f"{prefix}_bits_stIsRVC", 1, "out"),
        },
    }


def default_channel_specs() -> dict[str, Mapping[str, Any]]:
    """Return fresh per-channel Bundle schemas for the 119 exported ports."""

    specs: dict[str, Mapping[str, Any]] = {
        # `clock` is owned by XCommClockBackend/XClock, not by a project
        # driver; it is kept as its own bundle so reset can be driven alone.
        "clock": {
            "clock": Port("clock", 1, "in"),
        },
        "reset": {
            "reset": Port("reset", 1, "in"),
        },
        "redirect": {
            "valid": Port("io_redirect_valid", 1, "in"),
            "bits": {
                "level": Port("io_redirect_bits_level", 1, "in"),
                "robIdx": _rob_idx("io_redirect_bits_robIdx", "in"),
            },
        },
        "stAddrReadySqPtr": {
            "first_flag": Port("io_stAddrReadySqPtr_first_flag", 1, "in"),
            "second_flag": Port("io_stAddrReadySqPtr_second_flag", 1, "in"),
            "value": Port("io_stAddrReadySqPtr_value", 6, "in"),
        },
        "lqFull": {
            "value": Port("io_lqFull", 1, "out"),
        },
        "perf": {
            "perf_0": Port("io_perf_0_value", 6, "out"),
            "perf_1": Port("io_perf_1_value", 6, "out"),
        },
        "mdpTrain": {
            "valid": Port("io_mdpTrain_valid", 1, "out"),
            "bits": {
                "ftqIdx_value": Port("io_mdpTrain_bits_ftqIdx_value", 6, "out"),
                "ftqOffset": Port("io_mdpTrain_bits_ftqOffset", 5, "out"),
                "isRVC": Port("io_mdpTrain_bits_isRVC", 1, "out"),
                "stFtqIdx_value": Port("io_mdpTrain_bits_stFtqIdx_value", 6, "out"),
                "stFtqOffset": Port("io_mdpTrain_bits_stFtqOffset", 5, "out"),
                "stIsRVC": Port("io_mdpTrain_bits_stIsRVC", 1, "out"),
            },
        },
    }
    for lane in range(3):
        specs[f"query_{lane}_in"] = _query_input_bundle(lane)
        specs[f"query_{lane}_out"] = {
            "req_ready": Port(f"io_query_{lane}_req_ready", 1, "out"),
        }
    for port in range(2):
        specs[f"storeIn_{port}"] = _store_input_bundle(port)
        specs[f"rollback_{port}"] = _rollback_output_bundle(port)
    return specs


# ---------------------------------------------------------------------------
# Claim / schema conversion and strict binding
# ---------------------------------------------------------------------------


def iter_port_claims(
    specs: Mapping[str, Mapping[str, Any]] | None = None,
) -> Iterator[PortClaim]:
    """Yield every leaf claim in the schema, validating duplicate owners."""

    active = default_channel_specs() if specs is None else specs
    seen_owners: set[str] = set()

    def walk(owner: str, node: Any, path: str) -> Iterator[PortClaim]:
        if isinstance(node, Port):
            yield PortClaim(owner=owner, path=path or node.name, port=node)
            return
        if isinstance(node, Mapping):
            if not node:
                raise BundleBindingError(f"empty Bundle schema node at {owner}.{path}")
            for name, child in node.items():
                if not isinstance(name, str) or not name.isidentifier():
                    raise BundleBindingError(
                        f"invalid Bundle field name at {owner}.{path}: {name!r}"
                    )
                child_path = f"{path}.{name}" if path else name
                yield from walk(owner, child, child_path)
            return
        raise BundleBindingError(
            f"unsupported Bundle schema node at {owner}.{path}: {type(node).__name__}"
        )

    for owner, node in active.items():
        if not isinstance(owner, str) or not owner.isidentifier():
            raise BundleBindingError(f"invalid Bundle owner name: {owner!r}")
        if owner in seen_owners:
            raise BundleBindingError(f"duplicate Bundle owner: {owner!r}")
        seen_owners.add(owner)
        if not isinstance(node, Mapping):
            raise BundleBindingError(f"Bundle owner {owner!r} must map to a schema mapping")
        yield from walk(owner, node, "")


def _to_field_schema(node: Any) -> Any:
    if isinstance(node, Port):
        return node.field()
    if isinstance(node, Mapping):
        return {name: _to_field_schema(child) for name, child in node.items()}
    raise BundleBindingError(f"unsupported Bundle schema node: {type(node).__name__}")


def _actual_exported_ports(dut: Any) -> tuple[str, ...]:
    get_xport = getattr(dut, "GetXPort", None)
    if not callable(get_xport):
        raise BundleBindingError("DUT does not expose GetXPort(); cannot verify port ownership")
    xport = get_xport()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        raise BundleBindingError("DUT XPort does not expose GetKeys(); cannot verify port ownership")
    keys = tuple(str(key) for key in get_keys())
    if not keys:
        raise BundleBindingError("DUT XPort reported no exported ports")
    if len(set(keys)) != len(keys):
        raise BundleBindingError("DUT XPort reported duplicate exported port names")
    return tuple(sorted(keys))


def _check_signal_direction(claim: PortClaim, signal: Any) -> None:
    is_in = getattr(signal, "IsInIO", None)
    is_out = getattr(signal, "IsOutIO", None)
    if not callable(is_in) or not callable(is_out):
        raise BundleBindingError(
            f"{claim.owner}.{claim.path} ({claim.port.name}) does not expose direction checks"
        )
    actual_in = bool(is_in())
    actual_out = bool(is_out())
    if actual_in == actual_out:
        raise BundleBindingError(
            f"{claim.owner}.{claim.path} ({claim.port.name}) has ambiguous direction: "
            f"in={actual_in}, out={actual_out}"
        )
    actual = "in" if actual_in else "out"
    if actual != claim.port.direction:
        raise BundleBindingError(
            f"direction mismatch for {claim.port.name!r} claimed by {claim.owner}.{claim.path}: "
            f"declared={claim.port.direction}, actual={actual}"
        )


def _validate_bundle_mapping(
    schema: Any, value: Any, *, owner: str, path: str
) -> None:
    """Strictly validate an input mapping against the Bundle schema.

    Missing keys, unknown keys, non-integer leaves and out-of-range values are
    rejected.  No missing field is silently zero-filled and no unknown field is
    ignored.
    """

    location = f"{owner}.{path}" if path else owner
    if isinstance(schema, Port):
        if type(value) is not int:
            raise BundleBindingError(
                f"{location}: expected int for {schema.width}-bit port "
                f"{schema.name!r}, got {type(value).__name__}"
            )
        if not 0 <= value < (1 << schema.width):
            raise BundleBindingError(
                f"{location}: value {value} out of range for {schema.width}-bit "
                f"port {schema.name!r}"
            )
        return
    if isinstance(schema, Mapping):
        if not isinstance(value, Mapping):
            raise BundleBindingError(
                f"{location}: expected mapping, got {type(value).__name__}"
            )
        missing = [name for name in schema if name not in value]
        unknown = [name for name in value if name not in schema]
        if missing or unknown:
            raise BundleBindingError(
                f"{location}: field set mismatch: missing={missing}, unknown={unknown}"
            )
        for name, child in schema.items():
            child_path = f"{path}.{name}" if path else name
            _validate_bundle_mapping(
                child, value[name], owner=owner, path=child_path
            )
        return
    raise BundleBindingError(
        f"{location}: unsupported schema node {type(schema).__name__}"
    )


class BundleSet:
    """Bound per-channel bundles plus their unique port/driver ownership."""

    def __init__(
        self,
        bundles: Mapping[str, Bundle],
        claims: tuple[PortClaim, ...],
        specs: Mapping[str, Mapping[str, Any]] | None = None,
    ):
        self._bundles = MappingProxyType(dict(bundles))
        self._claims = tuple(claims)
        self._by_port = MappingProxyType({claim.port.name: claim for claim in claims})
        self._specs = MappingProxyType(
            dict(default_channel_specs() if specs is None else specs)
        )
        self._driver_claims: dict[str, str] = {}

    @property
    def bundles(self) -> Mapping[str, Bundle]:
        return self._bundles

    @property
    def claims(self) -> tuple[PortClaim, ...]:
        return self._claims

    def __getitem__(self, owner: str) -> Bundle:
        return self._bundles[owner]

    def __getattr__(self, owner: str) -> Bundle:
        try:
            return self._bundles[owner]
        except KeyError as error:
            raise AttributeError(owner) from error

    def __iter__(self) -> Iterator[str]:
        return iter(self._bundles)

    def owners(self) -> tuple[str, ...]:
        return tuple(self._bundles)

    def port_owner(self, port_name: str) -> str:
        return self._by_port[port_name].owner

    def port_direction(self, port_name: str) -> str:
        return self._by_port[port_name].port.direction

    def port_width(self, port_name: str) -> int:
        return self._by_port[port_name].port.width

    def owner_directions(self, owner: str) -> frozenset[str]:
        return frozenset(
            claim.port.direction for claim in self._claims if claim.owner == owner
        )

    def claim_driver(self, owner: str) -> str:
        """Claim the single active driver for an input-only bundle owner."""

        if owner not in self._bundles:
            raise BundleBindingError(f"unknown bundle owner: {owner!r}")
        directions = self.owner_directions(owner)
        if directions != frozenset({"in"}):
            raise BundleBindingError(
                f"bundle owner {owner!r} is not input-only (directions={sorted(directions)}); "
                "it cannot be claimed by a driver"
            )
        if owner in self._driver_claims:
            raise BundleBindingError(
                f"bundle owner {owner!r} already claimed by driver {self._driver_claims[owner]!r}"
            )
        self._driver_claims[owner] = owner
        return owner

    def release_driver(self, owner: str) -> None:
        self._driver_claims.pop(owner, None)

    def driver_owners(self) -> tuple[str, ...]:
        return tuple(sorted(self._driver_claims))

    def validate_mapping(self, owner: str, value: Mapping[str, Any]) -> None:
        """Validate an input mapping's exact keys, types and field ranges."""

        if owner not in self._bundles:
            raise BundleBindingError(f"unknown bundle owner: {owner!r}")
        schema = self._specs.get(owner)
        if schema is None:
            raise BundleBindingError(f"no schema recorded for bundle owner: {owner!r}")
        _validate_bundle_mapping(schema, value, owner=owner, path="")

    def drive(self, owner: str, value: Mapping[str, Any]) -> None:
        """Drive one claimed input-only bundle; unclaimed or output owners fail."""

        if owner not in self._driver_claims:
            raise BundleBindingError(
                f"bundle owner {owner!r} has no driver claim; call claim_driver() first"
            )
        self.validate_mapping(owner, value)
        self._bundles[owner].drive(value)

    def sample(self) -> dict[str, Any]:
        return {owner: bundle.sample() for owner, bundle in self._bundles.items()}

    def summary(self) -> dict[str, Any]:
        return {
            "owners": len(self._bundles),
            "ports": len(self._claims),
            "inputs": sum(1 for claim in self._claims if claim.port.direction == "in"),
            "outputs": sum(1 for claim in self._claims if claim.port.direction == "out"),
            "owner_names": sorted(self._bundles),
            "port_owners": {claim.port.name: claim.owner for claim in self._claims},
        }


def bind_bundles(
    dut: Any,
    *,
    specs: Mapping[str, Mapping[str, Any]] | None = None,
    strict: bool = True,
) -> BundleSet:
    """Validate and bind all exported DUT ports through Toffee Bundle objects.

    `strict=True` requires the schema to cover exactly the exported port set.
    `strict=False` is only for negative-control self-checks that deliberately
    omit or alter a port; missing actual ports still never get silent zero-fill.
    """

    active = default_channel_specs() if specs is None else specs
    claims = tuple(iter_port_claims(active))

    by_port: dict[str, PortClaim] = {}
    for claim in claims:
        previous = by_port.get(claim.port.name)
        if previous is not None:
            raise BundleBindingError(
                f"duplicate port claim for {claim.port.name!r}: "
                f"{previous.owner}.{previous.path} and {claim.owner}.{claim.path}"
            )
        by_port[claim.port.name] = claim

    actual = set(_actual_exported_ports(dut))
    claimed = set(by_port)
    missing = sorted(actual - claimed)
    extra = sorted(claimed - actual)
    if strict and missing:
        raise BundleBindingError(
            "actual DUT port(s) missing from Bundle ownership: " + ", ".join(missing)
        )
    if extra:
        raise BundleBindingError(
            "Bundle schema claims non-exported DUT port(s): " + ", ".join(extra)
        )

    for claim in claims:
        try:
            signal = getattr(dut, claim.port.name)
        except AttributeError as error:
            raise BundleBindingError(
                f"{claim.owner}.{claim.path}: missing actual DUT port {claim.port.name!r}"
            ) from error
        _check_signal_direction(claim, signal)
        actual_width = signal_width(signal)
        if actual_width != claim.port.width:
            raise BundleBindingError(
                f"width mismatch for {claim.port.name!r} claimed by {claim.owner}.{claim.path}: "
                f"declared={claim.port.width}, actual={actual_width}"
            )

    bundles: dict[str, Bundle] = {}
    for owner, node in active.items():
        bundles[owner] = Bundle.bind(dut, _to_field_schema(node), path=owner)
    return BundleSet(bundles, claims, active)
