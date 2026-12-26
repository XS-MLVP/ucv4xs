"""ForwardModule port bundle, direction/width checks and unique ownership.

This module binds the real exported ports of the picker-generated
``DUTForwardModule`` into a Toffee ``Bundle`` tree and enforces strict
port mapping at bind time:

- Every declared logical field maps to one real exported RTL port name and
  carries its expected direction, width and unique owner.
- The declared port list is checked against the live exported DUT interface:
  missing ports, unknown/extra ports, wrong direction and wrong width all raise
  explicit errors; nothing is silently zero-filled, clipped or renamed.
- Ownership is unique: duplicate claims for the same port (including claims
  from two owners) raise ``BundleClaimError``.
- Driving DUT outputs is rejected; Toffee ``Bundle.drive`` also rejects missing
  or extra fields rather than filling defaults.

Port structure and widths follow ut_project/docs/spec/design/ForwardModule.md
(3 query lanes, 64 store slots, 2 UnalignQueue entries, published ctrlInfo
pointers, clock; no reset/ready/s1Resp/perf ports). The exported interface is
the source of truth for the exact port list; the declared structure is an
independent expectation that fails loudly when the exported interface changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bundle
from toffee.data import Field, BundleValue

# Contract constants from ut_project/docs/spec/design/ForwardModule.md.
LANE_COUNT = 3
STORE_SLOT_COUNT = 64
UNALIGN_ENTRY_COUNT = 2
FORWARD_BYTES = 16

# Reserved names used by toffee.data.Bundle.
_BUNDLE_RESERVED = frozenset(
    {"drive", "fields", "items", "keys", "leaves", "sample", "values", "compile_sampler"}
)


class BundlePortError(ValueError):
    """Base class for strict ForwardModule bundle port-mapping failures."""


class BundleMissingPortError(BundlePortError):
    """A declared port is absent from the live exported DUT interface."""


class BundleUnknownPortError(BundlePortError):
    """The live exported DUT interface exposes a port not declared/claimed."""


class BundleWidthError(BundlePortError):
    """A port width differs from the declared contract width."""


class BundleDirectionError(BundlePortError):
    """A port direction differs from the declared contract direction."""


class BundleClaimError(BundlePortError):
    """Duplicate or conflicting ownership claim for a port."""


@dataclass(frozen=True)
class PortSpec:
    """Declared contract for one exported RTL port."""

    rtl_name: str
    path: tuple[str, ...]
    direction: str  # "input" | "output"
    width: int
    owner: str


def effective_width(signal: Any) -> int:
    """Return the logical bit width of a picker XData leaf (0 means 1 bit)."""
    getter = getattr(signal, "W", None)
    if not callable(getter):
        raise BundleWidthError(f"port-like object has no W() width accessor: {signal!r}")
    width = int(getter())
    return 1 if width == 0 else width


def port_direction(signal: Any) -> str:
    """Return the exported direction of a picker XData leaf."""
    is_in = getattr(signal, "IsInIO", None)
    is_out = getattr(signal, "IsOutIO", None)
    if not callable(is_in) or not callable(is_out):
        raise BundleDirectionError(f"port-like object has no direction accessor: {signal!r}")
    in_io = bool(is_in())
    out_io = bool(is_out())
    if in_io and not out_io:
        return "input"
    if out_io and not in_io:
        return "output"
    raise BundleDirectionError(
        f"unsupported port direction (input={in_io}, output={out_io}) on {signal!r}"
    )


def discover_dut_ports(dut: Any) -> dict[str, Any]:
    """Return the live exported XData leaf ports of a DUT instance.

    Only attributes exposing the picker/XData leaf protocol are collected;
    picker struct/array helper views and simulator handles are not leaves.
    """
    ports: dict[str, Any] = {}
    for name, value in vars(dut).items():
        if name.startswith("_"):
            continue
        if not all(
            callable(getattr(value, method, None))
            for method in ("W", "IsInIO", "IsOutIO", "Set")
        ):
            continue
        ports[name] = value
    return ports


def _check_field_name(name: str, where: str) -> None:
    if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
        raise BundleClaimError(f"invalid bundle field name {name!r} at {where}")
    import keyword as _keyword

    if _keyword.iskeyword(name):
        raise BundleClaimError(f"bundle field name {name!r} is a Python keyword at {where}")
    if name in _BUNDLE_RESERVED:
        raise BundleClaimError(f"bundle field name {name!r} is reserved at {where}")


def _declared_port_specs() -> tuple[PortSpec, ...]:
    """Build the declared port map and reject duplicate claims/paths."""
    specs: list[PortSpec] = []
    by_port: dict[str, str] = {}
    by_path: dict[tuple[str, ...], str] = {}

    def add(
        rtl_name: str,
        path: tuple[str, ...],
        direction: str,
        width: int,
        owner: str,
    ) -> None:
        if direction not in ("input", "output"):
            raise BundleDirectionError(f"invalid declared direction {direction!r} for {rtl_name}")
        if not isinstance(width, int) or width <= 0:
            raise BundleWidthError(f"invalid declared width {width!r} for {rtl_name}")
        if not isinstance(owner, str) or not owner:
            raise BundleClaimError(f"missing owner for port {rtl_name}")
        for part in path:
            _check_field_name(part, f"{rtl_name} path {'/'.join(path)}")
        if rtl_name in by_port:
            raise BundleClaimError(
                f"duplicate claim for port {rtl_name}: owners {by_port[rtl_name]!r} and {owner!r}"
            )
        if path in by_path:
            raise BundleClaimError(
                f"duplicate bundle path {'/'.join(path)} for ports {by_path[path]} and {rtl_name}"
            )
        by_port[rtl_name] = owner
        by_path[path] = rtl_name
        specs.append(PortSpec(rtl_name, path, direction, width, owner))

    add("clock", ("clock",), "input", 1, "backend.clock")

    sq_ptr_fields = (("first_flag", 1), ("second_flag", 1), ("value", 6))

    for lane in range(LANE_COUNT):
        prefix = f"io_query_{lane}_"
        lane_path = ("query", f"lane_{lane}")
        s0_owner = f"driver.query.lane_{lane}.s0"
        s1_owner = f"driver.query.lane_{lane}.s1"
        s2_owner = f"monitor.query.lane_{lane}.s2"

        add(prefix + "s0Req_valid", lane_path + ("s0_req", "valid"), "input", 1, s0_owner)
        add(prefix + "s0Req_bits_vaddr", lane_path + ("s0_req", "vaddr"), "input", 50, s0_owner)
        for field, width in sq_ptr_fields:
            add(
                prefix + f"s0Req_bits_sqIdx_{field}",
                lane_path + ("s0_req", "sq_idx", field),
                "input",
                width,
                s0_owner,
            )
        add(prefix + "s0Req_bits_size", lane_path + ("s0_req", "size"), "input", 3, s0_owner)
        add(
            prefix + "s0Req_bits_loadWaitBit",
            lane_path + ("s0_req", "load_wait_bit"),
            "input",
            1,
            s0_owner,
        )
        add(
            prefix + "s0Req_bits_loadWaitStrict",
            lane_path + ("s0_req", "load_wait_strict"),
            "input",
            1,
            s0_owner,
        )
        for field, width in sq_ptr_fields:
            add(
                prefix + f"s0Req_bits_waitSqIdx_{field}",
                lane_path + ("s0_req", "wait_sq_idx", field),
                "input",
                width,
                s0_owner,
            )

        add(prefix + "s1Req_paddr", lane_path + ("s1_req", "paddr"), "input", 48, s1_owner)
        add(prefix + "s1Kill", lane_path + ("s1_kill",), "input", 1, s1_owner)

        resp_path = lane_path + ("s2_resp",)
        add(prefix + "s2Resp_valid", resp_path + ("valid",), "output", 1, s2_owner)
        for index in range(FORWARD_BYTES):
            add(
                prefix + f"s2Resp_bits_forwardMask_{index}",
                resp_path + (f"forward_mask_{index}",),
                "output",
                1,
                s2_owner,
            )
        for index in range(FORWARD_BYTES):
            add(
                prefix + f"s2Resp_bits_forwardData_{index}",
                resp_path + (f"forward_data_{index}",),
                "output",
                8,
                s2_owner,
            )
        add(
            prefix + "s2Resp_bits_forwardInvalid",
            resp_path + ("forward_invalid",),
            "output",
            1,
            s2_owner,
        )
        add(
            prefix + "s2Resp_bits_matchInvalid",
            resp_path + ("match_invalid",),
            "output",
            1,
            s2_owner,
        )
        add(
            prefix + "s2Resp_bits_addrInvalid_valid",
            resp_path + ("addr_invalid", "valid"),
            "output",
            1,
            s2_owner,
        )
        for field, width in sq_ptr_fields:
            add(
                prefix + f"s2Resp_bits_addrInvalid_bits_{field}",
                resp_path + ("addr_invalid", "bits", field),
                "output",
                width,
                s2_owner,
            )
        add(
            prefix + "s2Resp_bits_dataInvalid_valid",
            resp_path + ("data_invalid", "valid"),
            "output",
            1,
            s2_owner,
        )
        for field, width in sq_ptr_fields:
            add(
                prefix + f"s2Resp_bits_dataInvalid_bits_{field}",
                resp_path + ("data_invalid", "bits", field),
                "output",
                width,
                s2_owner,
            )

    for slot in range(STORE_SLOT_COUNT):
        data_owner = f"driver.store_bank.slot_{slot}.data"
        data_path = ("store_bank", f"slot_{slot}", "data")
        add(f"io_dataEntriesIn_{slot}_size", data_path + ("size",), "input", 3, data_owner)
        add(f"io_dataEntriesIn_{slot}_vaddr", data_path + ("vaddr",), "input", 50, data_owner)
        add(
            f"io_dataEntriesIn_{slot}_paddrHigh",
            data_path + ("paddr_high",),
            "input",
            36,
            data_owner,
        )
        add(
            f"io_dataEntriesIn_{slot}_byteMask",
            data_path + ("byte_mask",),
            "input",
            16,
            data_owner,
        )
        add(f"io_dataEntriesIn_{slot}_data", data_path + ("data",), "input", 128, data_owner)
        add(
            f"io_dataEntriesIn_{slot}_cboType",
            data_path + ("cbo_type",),
            "input",
            2,
            data_owner,
        )

        ctrl_owner = f"driver.store_bank.slot_{slot}.ctrl"
        ctrl_path = ("store_bank", f"slot_{slot}", "ctrl")
        add(
            f"io_ctrlEntriesIn_{slot}_dataValid",
            ctrl_path + ("data_valid",),
            "input",
            1,
            ctrl_owner,
        )
        add(
            f"io_ctrlEntriesIn_{slot}_addrValid",
            ctrl_path + ("addr_valid",),
            "input",
            1,
            ctrl_owner,
        )
        add(
            f"io_ctrlEntriesIn_{slot}_cross16Byte",
            ctrl_path + ("cross_16_byte",),
            "input",
            1,
            ctrl_owner,
        )
        add(
            f"io_ctrlEntriesIn_{slot}_isCbo",
            ctrl_path + ("is_cbo",),
            "input",
            1,
            ctrl_owner,
        )

    for index in range(UNALIGN_ENTRY_COUNT):
        entry_owner = f"driver.unalign.entry_{index}"
        entry_path = ("unalign", f"entry_{index}")
        add(
            f"io_unalignEntriesIn_{index}_paddr",
            entry_path + ("paddr",),
            "input",
            48,
            entry_owner,
        )
        for field, width in sq_ptr_fields:
            add(
                f"io_unalignEntriesIn_{index}_sqIdx_{field}",
                entry_path + ("sq_idx", field),
                "input",
                width,
                entry_owner,
            )
        add(
            f"io_unalignValidIn_{index}",
            ("unalign_valid", f"valid_{index}"),
            "input",
            1,
            f"driver.unalign.valid_{index}",
        )

    ctrl_owner = "driver.ctrl_info"
    for pub_name, path_name in (("deqPtr", "deq_ptr"), ("physicalQueueUpper", "physical_queue_upper")):
        for field, width in sq_ptr_fields:
            add(
                f"io_ctrlInfo_{pub_name}_{field}",
                ("ctrl_info", path_name, field),
                "input",
                width,
                ctrl_owner,
            )

    return tuple(specs)


def _build_schema(specs: tuple[PortSpec, ...]) -> dict[str, Any]:
    """Build the nested Toffee Bundle schema with width-checked Field leaves."""
    schema: dict[str, Any] = {}
    for spec in specs:
        node = schema
        for part in spec.path[:-1]:
            child = node.get(part)
            if child is None:
                child = {}
                node[part] = child
            elif not isinstance(child, dict):
                raise BundleClaimError(
                    f"bundle path conflict at {'/'.join(spec.path)} for {spec.rtl_name}"
                )
            node = child
        leaf = spec.path[-1]
        if leaf in node:
            raise BundleClaimError(
                f"bundle field collision at {'/'.join(spec.path)} for {spec.rtl_name}"
            )
        node[leaf] = Field(spec.rtl_name, width=spec.width)
    return schema


class PortOwnership:
    """Unique port ownership registry for one bound DUT instance."""

    def __init__(self, specs: tuple[PortSpec, ...]) -> None:
        self._specs = {spec.rtl_name: spec for spec in specs}
        self._by_owner: dict[str, tuple[str, ...]] = {}
        owner_ports: dict[str, list[str]] = {}
        for spec in specs:
            if spec.rtl_name in owner_ports.get(spec.owner, []):
                raise BundleClaimError(
                    f"duplicate claim for {spec.rtl_name} by {spec.owner!r}"
                )
            owner_ports.setdefault(spec.owner, []).append(spec.rtl_name)
        for owner, ports in owner_ports.items():
            self._by_owner[owner] = tuple(ports)
        self._runtime_claims: dict[str, str] = {}

    def owner_of(self, rtl_name: str) -> str:
        try:
            return self._specs[rtl_name].owner
        except KeyError as error:
            raise BundleUnknownPortError(f"unknown port {rtl_name!r}") from error

    def ports_of(self, owner: str) -> tuple[str, ...]:
        try:
            return self._by_owner[owner]
        except KeyError as error:
            raise BundleUnknownPortError(f"unknown owner {owner!r}") from error

    def owners(self) -> tuple[str, ...]:
        return tuple(sorted(self._by_owner))

    def claim(self, owner: str, rtl_names: tuple[str, ...] | list[str]) -> tuple[str, ...]:
        """Claim runtime drive/monitor ownership for ports of one owner.

        Any unknown port, foreign owner, duplicate port or repeat claim raises
        BundleClaimError/BundleUnknownPortError instead of being ignored.
        """
        names = tuple(rtl_names)
        if len(set(names)) != len(names):
            raise BundleClaimError(f"owner {owner!r} lists duplicate ports")
        if not names:
            raise BundleClaimError(f"owner {owner!r} claim is empty")
        claimed: list[str] = []
        for name in names:
            spec = self._specs.get(name)
            if spec is None:
                raise BundleUnknownPortError(f"owner {owner!r} claims unknown port {name!r}")
            if spec.owner != owner:
                raise BundleClaimError(
                    f"claim conflict for {name}: declared owner {spec.owner!r}, "
                    f"attempted owner {owner!r}"
                )
            previous = self._runtime_claims.get(name)
            if previous is not None:
                raise BundleClaimError(
                    f"duplicate runtime claim for {name}: already claimed by {previous!r}"
                )
            self._runtime_claims[name] = owner
            claimed.append(name)
        return tuple(claimed)

    def runtime_owner_of(self, rtl_name: str) -> str | None:
        if rtl_name not in self._specs:
            raise BundleUnknownPortError(f"unknown port {rtl_name!r}")
        return self._runtime_claims.get(rtl_name)


class ForwardModuleBundle:
    """Bound, ownership-checked ForwardModule port bundle over a real DUT."""

    def __init__(
        self,
        dut: Any,
        specs: tuple[PortSpec, ...],
        bundle: Bundle,
        ownership: PortOwnership,
        path: str,
    ) -> None:
        self._dut = dut
        self._specs = specs
        self._by_port = {spec.rtl_name: spec for spec in specs}
        self._bundle = bundle
        self._ownership = ownership
        self.path = path
        # Clock is driven by the XClock backend, not by the input driver path.
        self._input_specs = tuple(
            spec
            for spec in specs
            if spec.direction == "input" and spec.rtl_name != "clock"
        )
        self._input_bundle = Bundle.bind(
            dut, _build_schema(self._input_specs), path=f"{path}_inputs"
        )

    @classmethod
    def bind(cls, dut: Any, *, path: str = "forward") -> "ForwardModuleBundle":
        """Bind the live DUT ports after strict interface validation."""
        specs = _declared_port_specs()
        cls._validate_against_dut(dut, specs)
        schema = _build_schema(specs)
        ownership = PortOwnership(specs)
        bundle = Bundle.bind(dut, schema, path=path)
        instance = cls(dut, specs, bundle, ownership, path)
        instance._verify_bound_leaves()
        return instance

    @staticmethod
    def _validate_against_dut(dut: Any, specs: tuple[PortSpec, ...]) -> None:
        actual = discover_dut_ports(dut)
        declared = {spec.rtl_name: spec for spec in specs}
        missing = sorted(set(declared) - set(actual))
        if missing:
            raise BundleMissingPortError(
                f"declared ports missing from exported DUT interface ({len(missing)}): {missing[:8]}"
            )
        unknown = sorted(set(actual) - set(declared))
        if unknown:
            raise BundleUnknownPortError(
                f"exported DUT ports not declared/claimed ({len(unknown)}): {unknown[:8]}"
            )
        for name in sorted(declared):
            spec = declared[name]
            signal = actual[name]
            direction = port_direction(signal)
            if direction != spec.direction:
                raise BundleDirectionError(
                    f"port {name}: expected direction {spec.direction}, actual {direction}"
                )
            width = effective_width(signal)
            if width != spec.width:
                raise BundleWidthError(
                    f"port {name}: expected width {spec.width}, actual {width}"
                )

    def _verify_bound_leaves(self) -> None:
        leaves = list(self._bundle.leaves())
        if len(leaves) != len(self._specs):
            raise BundlePortError(
                f"bound bundle has {len(leaves)} leaves but expected {len(self._specs)}"
            )
        bound_names = {leaf_path.lstrip(".") for leaf_path, _ in leaves}
        expected_paths = {".".join((self.path, *spec.path)) for spec in self._specs}
        if bound_names != expected_paths:
            raise BundlePortError("bound bundle leaf paths do not match declared field paths")

    @property
    def bundle(self) -> Bundle:
        return self._bundle

    @property
    def specs(self) -> tuple[PortSpec, ...]:
        return self._specs

    @property
    def ownership(self) -> PortOwnership:
        return self._ownership

    def spec_for(self, rtl_name: str) -> PortSpec:
        try:
            return self._by_port[rtl_name]
        except KeyError as error:
            raise BundleUnknownPortError(f"unknown port {rtl_name!r}") from error

    def owner_of(self, rtl_name: str) -> str:
        return self._ownership.owner_of(rtl_name)

    def ports_of(self, owner: str) -> tuple[str, ...]:
        return self._ownership.ports_of(owner)

    def owners(self) -> tuple[str, ...]:
        return self._ownership.owners()

    def signal(self, rtl_name: str) -> Any:
        self.spec_for(rtl_name)
        target = self._dut
        for part in rtl_name.split("."):
            target = getattr(target, part)
        return target

    def signals(self, owner: str) -> tuple[Any, ...]:
        return tuple(self.signal(name) for name in self.ports_of(owner))

    def claim(self, owner: str, rtl_names: tuple[str, ...] | list[str] | None = None) -> tuple[str, ...]:
        if rtl_names is None:
            rtl_names = self.ports_of(owner)
        for name in rtl_names:
            spec = self.spec_for(name)
            if spec.direction != "input" and spec.owner == owner and owner.startswith("driver."):
                raise BundleDirectionError(
                    f"driver owner {owner!r} cannot claim DUT output {name!r}"
                )
        return self._ownership.claim(owner, rtl_names)

    def sub_bundle(self, *path: str) -> Any:
        node: Any = self._bundle
        for part in path:
            try:
                node = node[part]
            except KeyError as error:
                raise BundleUnknownPortError(
                    f"unknown bundle group path {'/'.join(path)}"
                ) from error
        if not isinstance(node, Bundle):
            raise BundleUnknownPortError(
                f"bundle path {'/'.join(path)} is a leaf, not a group"
            )
        return node

    @property
    def input_bundle(self) -> Bundle:
        """Bundle view over input leaves only (strict full-tree drive)."""
        return self._input_bundle

    @property
    def input_specs(self) -> tuple[PortSpec, ...]:
        return self._input_specs

    def sample(self) -> BundleValue:
        """Return one immutable snapshot of all bound leaves."""
        return self._bundle.sample()

    def drive(self, value: Mapping[str, Any]) -> None:
        """Drive the full bundle tree (inputs and outputs); outputs reject."""
        self._bundle.drive(value)

    def drive_inputs(self, value: Mapping[str, Any]) -> None:
        """Drive the complete input tree; missing/extra fields reject first."""
        self._input_bundle.drive(value)

    def validate(self) -> None:
        """Re-check the live DUT interface against the declared port map."""
        self._verify_bound_leaves()
        self._validate_against_dut(self._dut, self._specs)


def bind_forward_bundle(dut: Any, *, path: str = "forward") -> ForwardModuleBundle:
    """Convenience entry point for binding ForwardModule ports."""
    return ForwardModuleBundle.bind(dut, path=path)


__all__ = [
    "LANE_COUNT",
    "STORE_SLOT_COUNT",
    "UNALIGN_ENTRY_COUNT",
    "FORWARD_BYTES",
    "PortSpec",
    "PortOwnership",
    "ForwardModuleBundle",
    "BundlePortError",
    "BundleMissingPortError",
    "BundleUnknownPortError",
    "BundleWidthError",
    "BundleDirectionError",
    "BundleClaimError",
    "bind_forward_bundle",
    "discover_dut_ports",
    "effective_width",
    "port_direction",
]
