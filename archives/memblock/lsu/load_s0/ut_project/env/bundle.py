"""Port mapping, direction/width checks and unique ownership for LoadUnitS0.

The Bundle schema below mirrors the actual ports exported by the generated
DUTLoadUnitS0 wrapper and the port table in
docs/spec/design/LoadUnitS0.md (sections 3.1 and 3.3).  Every exported
pin is bound exactly once to a Toffee Bundle leaf; missing pins, unknown
pins, width mismatches and direction mismatches raise errors instead of
substituting zero or silently dropping a field.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any

from toffee import Bundle
from toffee.data import Field
from toffee.signals import signal_width


class BundleContractError(ValueError):
    """Base error for Bundle schema and ownership contract violations."""


class MissingPortError(BundleContractError):
    """A schema field is absent from the DUT or a DUT port is unmapped."""


class DuplicatePortError(BundleContractError):
    """The same physical DUT port was mapped more than once."""


class WidthMismatchError(BundleContractError):
    """A Bundle field width differs from the actual exported signal width."""


class DirectionMismatchError(BundleContractError):
    """A Bundle field direction differs from the actual exported pin direction."""


class DuplicateDriverError(BundleContractError):
    """One claim request names the same signal more than once."""


class ClaimConflictError(BundleContractError):
    """Two different owners try to claim the same driven signal."""


class PortDirection(str, Enum):
    INPUT = "input"
    OUTPUT = "output"


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One actual DUT pin mapped to a dotted Bundle path."""

    path: tuple[str, ...]
    source: str
    width: int
    direction: PortDirection

    @property
    def dotted_path(self) -> str:
        return ".".join(self.path)


def _bits(prefix: str, *groups: tuple[tuple[str, int], ...]) -> dict[str, Field]:
    """Build one channel's bits mapping, rejecting duplicate field names."""
    fields: dict[str, Field] = {}
    for group in groups:
        for name, width in group:
            if name in fields:
                raise BundleContractError(
                    f"duplicate Bundle field {name!r} under {prefix!r}"
                )
            fields[name] = Field(f"{prefix}_{name}", width)
    return fields


# Common uop field subset present in the four input lanes and pipeOut.
_COMMON_UOP: tuple[tuple[str, int], ...] = (
    ("uop_exceptionVec_23", 1),
    ("uop_exceptionVec_19", 1),
    ("uop_exceptionVec_15", 1),
    ("uop_exceptionVec_7", 1),
    ("uop_exceptionVec_6", 1),
    ("uop_isRVC", 1),
    ("uop_ftqPtr_flag", 1),
    ("uop_ftqPtr_value", 6),
    ("uop_ftqOffset", 5),
    ("uop_fuOpType", 12),
    ("uop_rfWen", 1),
    ("uop_fpWen", 1),
    ("uop_vecWen", 1),
    ("uop_v0Wen", 1),
    ("uop_pdest", 8),
    ("uop_robIdx_flag", 1),
    ("uop_robIdx_value", 8),
    ("uop_robIdx_isFormer", 1),
    ("uop_storeSetHit", 1),
    ("uop_waitSqIdx_first_flag", 1),
    ("uop_waitSqIdx_second_flag", 1),
    ("uop_waitSqIdx_value", 6),
    ("uop_loadWaitBit", 1),
    ("uop_loadWaitStrict", 1),
    ("uop_lqIdx_flag", 1),
    ("uop_lqIdx_value", 7),
    ("uop_sqIdx_first_flag", 1),
    ("uop_sqIdx_second_flag", 1),
    ("uop_sqIdx_value", 6),
)

_ACCESS_TAIL: tuple[tuple[str, int], ...] = (
    ("accessType_instrType", 3),
    ("accessType_pftType", 2),
    ("accessType_pftCoh", 1),
)

_ACCESS_INSTR_ONLY: tuple[tuple[str, int], ...] = (
    ("accessType_instrType", 3),
)

_TAIL_MEMORY: tuple[tuple[str, int], ...] = (
    ("vaddr", 50),
    ("fullva", 64),
    ("mask", 16),
    ("paddr", 48),
    ("mshrId", 4),
    ("replayQueueIdx", 6),
    ("uncacheReplay", 1),
    ("ncReplay", 1),
)

_REPLAY_MEMORY: tuple[tuple[str, int], ...] = (
    ("vaddr", 50),
    ("fullva", 64),
    ("size", 3),
    ("mask", 16),
    ("mshrId", 4),
    ("replayQueueIdx", 6),
    ("forwardDChannel", 1),
    ("uncacheReplay", 1),
    ("ncReplay", 1),
)

_FAST_REPLAY_MEMORY: tuple[tuple[str, int], ...] = (
    ("vaddr", 50),
    ("fullva", 64),
    ("size", 3),
    ("mask", 16),
    ("paddr", 48),
    ("mshrId", 4),
    ("replayQueueIdx", 6),
    ("uncacheReplay", 1),
    ("ncReplay", 1),
)

_LDIN_BITS: tuple[tuple[str, int], ...] = (
    ("fuOpType", 12),
    ("src_0", 64),
    ("imm", 64),
    ("robIdx_flag", 1),
    ("robIdx_value", 8),
    ("robIdx_isFormer", 1),
    ("pdest", 8),
    ("rfWen", 1),
    ("fpWen", 1),
    ("vecWen", 1),
    ("v0Wen", 1),
    ("isRVC", 1),
    ("ftqIdx_flag", 1),
    ("ftqIdx_value", 6),
    ("ftqOffset", 5),
    ("loadWaitBit", 1),
    ("waitSqIdx_first_flag", 1),
    ("waitSqIdx_second_flag", 1),
    ("waitSqIdx_value", 6),
    ("storeSetHit", 1),
    ("loadWaitStrict", 1),
    ("lqIdx_flag", 1),
    ("lqIdx_value", 7),
    ("sqIdx_first_flag", 1),
    ("sqIdx_second_flag", 1),
    ("sqIdx_value", 6),
)

_PIPE_OUT_EXTRA: tuple[tuple[str, int], ...] = (
    ("entrance", 8),
    ("vaddr", 50),
    ("fullva", 64),
    ("size", 3),
    ("mask", 16),
    ("paddr", 48),
    ("noQuery", 1),
    ("align", 1),
    ("unalignHead", 1),
    ("mshrId", 4),
    ("replayQueueIdx", 6),
    ("uncacheReplay", 1),
    ("ncReplay", 1),
)


def _input_schema() -> dict[str, Any]:
    return {
        "clock": Field("clock", 1),
        "reset": Field("reset", 1),
        "unalign_tail": {
            "valid": Field("io_unalignTail_valid", 1),
            "bits": _bits(
                "io_unalignTail_bits",
                _ACCESS_TAIL,
                _COMMON_UOP,
                _TAIL_MEMORY,
            ),
        },
        "replay": {
            "valid": Field("io_replay_valid", 1),
            "bits": _bits(
                "io_replay_bits",
                (("entrance", 8),),
                _ACCESS_INSTR_ONLY,
                _COMMON_UOP,
                _REPLAY_MEMORY,
            ),
        },
        "fast_replay": {
            "valid": Field("io_fastReplay_valid", 1),
            "bits": _bits(
                "io_fastReplay_bits",
                (("entrance", 8),),
                _ACCESS_TAIL,
                _COMMON_UOP,
                _FAST_REPLAY_MEMORY,
            ),
        },
        "ldin": {
            "valid": Field("io_ldin_valid", 1),
            "bits": _bits("io_ldin_bits", _LDIN_BITS),
        },
        "lrq_alloc_index": Field("io_lrqAllocIndex", 6),
        "dcache_req_ready": Field("io_dcacheReq_ready", 1),
    }


def _output_schema() -> dict[str, Any]:
    return {
        "ready": {
            "unalign_tail": Field("io_unalignTail_ready", 1),
            "replay": Field("io_replay_ready", 1),
            "fast_replay": Field("io_fastReplay_ready", 1),
            "ldin": Field("io_ldin_ready", 1),
        },
        "pipe_out": {
            "valid": Field("io_pipeOut_valid", 1),
            "bits": _bits(
                "io_pipeOut_bits",
                _ACCESS_TAIL,
                _COMMON_UOP,
                _PIPE_OUT_EXTRA,
            ),
        },
        "lrq_alloc": {
            "valid": Field("io_lrqAlloc_valid", 1),
            "bits": _bits(
                "io_lrqAlloc_bits",
                (
                    ("robIdx_flag", 1),
                    ("robIdx_value", 8),
                    ("robIdx_isFormer", 1),
                    ("lqIdx_flag", 1),
                    ("lqIdx_value", 7),
                ),
            ),
        },
        "tlb_req": {
            "valid": Field("io_tlbReq_valid", 1),
            "bits": _bits(
                "io_tlbReq_bits",
                (
                    ("vaddr", 50),
                    ("fullva", 64),
                    ("checkfullva", 1),
                    ("cmd", 3),
                    ("hyperinst", 1),
                    ("hlvx", 1),
                    ("kill", 1),
                    ("fromHwPrefetch", 1),
                    ("no_translate", 1),
                    ("debug_robIdx_flag", 1),
                    ("debug_robIdx_value", 8),
                    ("debug_robIdx_isFormer", 1),
                ),
            ),
        },
        "dcache_req": {
            "valid": Field("io_dcacheReq_valid", 1),
            "bits": _bits(
                "io_dcacheReq_bits",
                (
                    ("cmd", 5),
                    ("vaddr", 50),
                    ("vaddr_dup", 50),
                    ("mask", 16),
                    ("instrtype", 4),
                    ("lqIdx_flag", 1),
                    ("lqIdx_value", 7),
                ),
            ),
        },
        "is128_req": Field("io_is128Req", 1),
        "sq_sb_forward_req": {
            "valid": Field("io_sqSbForwardReq_valid", 1),
            "bits": _bits(
                "io_sqSbForwardReq_bits",
                (
                    ("vaddr", 50),
                    ("sqIdx_first_flag", 1),
                    ("sqIdx_second_flag", 1),
                    ("sqIdx_value", 6),
                    ("size", 3),
                    ("loadWaitBit", 1),
                    ("loadWaitStrict", 1),
                    ("waitSqIdx_first_flag", 1),
                    ("waitSqIdx_second_flag", 1),
                    ("waitSqIdx_value", 6),
                ),
            ),
        },
        "uncache_forward_req": {
            "valid": Field("io_uncacheForwardReq_valid", 1),
            "bits": _bits(
                "io_uncacheForwardReq_bits",
                (("vaddr", 50),),
            ),
        },
        "mshr_forward_req": {
            "valid": Field("io_mshrForwardReq_valid", 1),
            "bits": _bits(
                "io_mshrForwardReq_bits",
                (("mshrId", 4),),
            ),
        },
        "tld_forward_req": {
            "valid": Field("io_tldForwardReq_valid", 1),
            "bits": _bits(
                "io_tldForwardReq_bits",
                (("mshrId", 4),),
            ),
        },
        "uncache_bypass_req": {
            "valid": Field("io_uncacheBypassReq_valid", 1),
            "bits": _bits(
                "io_uncacheBypassReq_bits",
                (
                    ("lqIdx_flag", 1),
                    ("lqIdx_value", 7),
                    ("isNCReplay", 1),
                    ("isMMIOReplay", 1),
                ),
            ),
        },
        "wakeup": {
            "valid": Field("io_wakeup_valid", 1),
            "bits": _bits(
                "io_wakeup_bits",
                (
                    ("rfWen", 1),
                    ("fpWen", 1),
                    ("pdest", 8),
                ),
            ),
        },
        "perf": {
            "perf_0": Field("io_perf_0_value", 6),
            "perf_1": Field("io_perf_1_value", 6),
        },
    }


INPUT_SCHEMA = _input_schema()
OUTPUT_SCHEMA = _output_schema()


def _iter_schema_fields(
    schema: Mapping[str, Any],
    prefix: tuple[str, ...] = (),
):
    for name, spec in schema.items():
        path = prefix + (name,)
        if isinstance(spec, Field):
            yield path, spec
        elif isinstance(spec, Mapping):
            yield from _iter_schema_fields(spec, path)
        else:
            raise BundleContractError(
                f"unsupported schema node at {'.'.join(path)}: {spec!r}"
            )


def _collect_specs(
    schema: Mapping[str, Any],
    direction: PortDirection,
    root_name: str,
) -> tuple[PortSpec, ...]:
    specs: list[PortSpec] = []
    for relative_path, field in _iter_schema_fields(schema):
        path = (root_name,) + relative_path
        specs.append(
            PortSpec(
                path=path,
                source=field.source,
                width=field.width if field.width is not None else 1,
                direction=direction,
            )
        )
    return tuple(specs)


INPUT_SPECS = _collect_specs(INPUT_SCHEMA, PortDirection.INPUT, "inputs")
OUTPUT_SPECS = _collect_specs(OUTPUT_SCHEMA, PortDirection.OUTPUT, "outputs")

ALL_SPECS: tuple[PortSpec, ...] = INPUT_SPECS + OUTPUT_SPECS
SPECS_BY_PATH: Mapping[str, PortSpec] = MappingProxyType(
    {spec.dotted_path: spec for spec in ALL_SPECS}
)
if len(SPECS_BY_PATH) != len(ALL_SPECS):
    raise BundleContractError("Bundle schema contains duplicate logical paths")
_SPECS_BY_SOURCE: dict[str, PortSpec] = {}
for _spec in ALL_SPECS:
    if _spec.source in _SPECS_BY_SOURCE:
        raise DuplicatePortError(
            f"DUT port {_spec.source!r} is bound more than once: "
            f"{_SPECS_BY_SOURCE[_spec.source].dotted_path} and {_spec.dotted_path}"
        )
    _SPECS_BY_SOURCE[_spec.source] = _spec
SPECS_BY_SOURCE: Mapping[str, PortSpec] = MappingProxyType(_SPECS_BY_SOURCE)


def _actual_xdata_ports(dut: Any) -> dict[str, Any]:
    ports: dict[str, Any] = {}
    for name, value in vars(dut).items():
        if callable(getattr(value, "IsOutIO", None)):
            ports[name] = value
    return ports


def validate_schema_against_dut(
    dut: Any,
    *,
    input_schema: Mapping[str, Any] = INPUT_SCHEMA,
    output_schema: Mapping[str, Any] = OUTPUT_SCHEMA,
) -> dict[str, Any]:
    """Verify that schema covers every exported DUT pin exactly once."""
    actual = _actual_xdata_ports(dut)
    if not actual:
        raise MissingPortError(
            "cannot discover any exported XData pins on the DUT instance"
        )
    expected: dict[str, PortSpec] = {}
    for direction, schema, root_name in (
        (PortDirection.INPUT, input_schema, "inputs"),
        (PortDirection.OUTPUT, output_schema, "outputs"),
    ):
        for spec in _collect_specs(schema, direction, root_name):
            if spec.source in expected:
                previous = expected[spec.source]
                raise DuplicatePortError(
                    f"DUT port {spec.source!r} mapped at both "
                    f"{previous.dotted_path} and {spec.dotted_path}"
                )
            expected[spec.source] = spec
    unmapped = sorted(set(actual) - set(expected))
    absent = sorted(set(expected) - set(actual))
    if unmapped:
        raise MissingPortError(
            "DUT ports missing from Bundle schema: " + ", ".join(unmapped)
        )
    if absent:
        raise MissingPortError(
            "Bundle schema references DUT ports that do not exist: "
            + ", ".join(absent)
        )
    return actual


def _lookup_bundle_node(bundle: Bundle, path: tuple[str, ...]) -> Any:
    node: Any = bundle
    for part in path:
        if isinstance(node, Bundle):
            if part not in node:
                raise MissingPortError(
                    f"Bundle path {'.'.join(path)} missing component {part!r}"
                )
            node = node[part]
        elif isinstance(node, Mapping):
            if part not in node:
                raise MissingPortError(
                    f"Bundle path {'.'.join(path)} missing component {part!r}"
                )
            node = node[part]
        else:
            raise MissingPortError(
                f"Bundle path {'.'.join(path)} traverses scalar before {part!r}"
            )
    return node


def bind_checked_bundle(
    dut: Any,
    schema: Mapping[str, Any],
    direction: PortDirection,
    *,
    path: str,
) -> Bundle:
    """Bind one Toffee Bundle with strict missing/width/direction checks."""
    try:
        bound = Bundle.bind(dut, schema, path=path)
    except ValueError as exc:
        text = str(exc)
        if "width mismatch" in text:
            raise WidthMismatchError(f"{path}: {text}") from exc
        raise MissingPortError(f"{path}: cannot bind schema: {text}") from exc
    except (AttributeError, KeyError) as exc:
        raise MissingPortError(f"{path}: cannot resolve DUT port: {exc}") from exc

    for relative_path, field in _iter_schema_fields(schema):
        node = _lookup_bundle_node(bound, relative_path)
        if not callable(getattr(node, "IsInIO", None)):
            raise MissingPortError(
                f"{path}.{'.'.join(relative_path)} did not bind to an XData pin"
            )
        expected_width = field.width if field.width is not None else 1
        actual_width = signal_width(node)
        if actual_width != expected_width:
            raise WidthMismatchError(
                f"{path}.{'.'.join(relative_path)} (source {field.source}): "
                f"expected width {expected_width}, actual {actual_width}"
            )
        is_in = bool(node.IsInIO())
        is_out = bool(node.IsOutIO())
        is_bi = bool(getattr(node, "IsBiIO", lambda: False)())
        if is_bi:
            raise DirectionMismatchError(
                f"{path}.{'.'.join(relative_path)} (source {field.source}): "
                f"bidirectional pin is not supported by this Bundle"
            )
        if direction is PortDirection.INPUT and not (is_in and not is_out):
            raise DirectionMismatchError(
                f"{path}.{'.'.join(relative_path)} (source {field.source}): "
                f"expected DUT input, actual IsInIO={is_in}, IsOutIO={is_out}"
            )
        if direction is PortDirection.OUTPUT and not (is_out and not is_in):
            raise DirectionMismatchError(
                f"{path}.{'.'.join(relative_path)} (source {field.source}): "
                f"expected DUT output, actual IsInIO={is_in}, IsOutIO={is_out}"
            )
    return bound


class PortOwnership:
    """Unique driver ownership registry for the mapped DUT input pins."""

    def __init__(self, *, auto_claim_plan: bool = False) -> None:
        self._owners: dict[str, str] = {}
        if auto_claim_plan:
            self.claim_all_planned()

    @staticmethod
    def _resolve(paths: tuple[str, ...]) -> list[PortSpec]:
        resolved: list[PortSpec] = []
        for raw in paths:
            if not isinstance(raw, str) or not raw:
                raise BundleContractError(
                    f"claim path must be a non-empty dotted string, got {raw!r}"
                )
            parts = tuple(raw.split("."))
            if parts[0] not in ("inputs", "outputs"):
                raise BundleContractError(
                    f"claim path {raw!r} must start with 'inputs.' or 'outputs.'"
                )
            matches = [
                spec
                for spec in ALL_SPECS
                if spec.path[: len(parts)] == parts
            ]
            if not matches:
                raise MissingPortError(f"unknown Bundle claim path: {raw!r}")
            resolved.extend(matches)
        return resolved

    def claim(self, owner: str, *paths: str) -> None:
        if not isinstance(owner, str) or not owner.strip():
            raise BundleContractError("owner must be a non-empty string")
        specs = self._resolve(paths)
        if not specs:
            raise BundleContractError("claim requires at least one path")
        seen: set[str] = set()
        for spec in specs:
            if spec.direction is PortDirection.OUTPUT:
                raise DirectionMismatchError(
                    f"cannot claim DUT output {spec.dotted_path} "
                    f"(source {spec.source}) for driving"
                )
            if spec.dotted_path in seen:
                raise DuplicateDriverError(
                    f"claim by {owner!r} names {spec.dotted_path} more than once"
                )
            seen.add(spec.dotted_path)
        for spec in specs:
            existing = self._owners.get(spec.dotted_path)
            if existing is not None and existing != owner:
                raise ClaimConflictError(
                    f"{spec.dotted_path} ({spec.source}) is already claimed by "
                    f"{existing!r}; cannot also be claimed by {owner!r}"
                )
        for spec in specs:
            self._owners[spec.dotted_path] = owner

    def claim_all_planned(self) -> None:
        for owner, paths in OWNERSHIP_PLAN.items():
            self.claim(owner, *paths)

    def owner_of(self, path: str) -> str | None:
        if path not in SPECS_BY_PATH:
            raise MissingPortError(f"unknown exact Bundle path: {path!r}")
        return self._owners.get(path)

    def claimed_paths(self) -> tuple[str, ...]:
        return tuple(sorted(self._owners))

    def owner_paths(self, owner: str) -> tuple[str, ...]:
        return tuple(
            sorted(path for path, current in self._owners.items() if current == owner)
        )

    def release(self, owner: str) -> tuple[str, ...]:
        freed = tuple(
            sorted(path for path, current in self._owners.items() if current == owner)
        )
        for path in freed:
            del self._owners[path]
        return freed

    def assert_complete(self) -> None:
        missing = [
            spec.dotted_path
            for spec in INPUT_SPECS
            if spec.dotted_path not in self._owners
        ]
        if missing:
            raise ClaimConflictError(
                "driven DUT inputs without an owner: " + ", ".join(missing)
            )


OWNERSHIP_PLAN: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "clock_backend": ("inputs.clock",),
        "lane_driver_unalign_tail": ("inputs.unalign_tail",),
        "lane_driver_replay": ("inputs.replay",),
        "lane_driver_fast_replay": ("inputs.fast_replay",),
        "lane_driver_ldin": ("inputs.ldin",),
        "control_driver": (
            "inputs.reset",
            "inputs.lrq_alloc_index",
            "inputs.dcache_req_ready",
        ),
    }
)


def _validate_ownership_plan() -> None:
    registry = PortOwnership(auto_claim_plan=True)
    registry.assert_complete()


_validate_ownership_plan()


class LoadUnitS0Bundle:
    """Validated input/output Toffee Bundles plus unique driver ownership."""

    def __init__(
        self,
        dut: Any,
        *,
        path: str = "LoadUnitS0",
        auto_claim_plan: bool = True,
    ) -> None:
        self.dut = dut
        self.path = path
        validate_schema_against_dut(dut)
        self.inputs = bind_checked_bundle(
            dut, INPUT_SCHEMA, PortDirection.INPUT, path=f"{path}.inputs"
        )
        self.outputs = bind_checked_bundle(
            dut, OUTPUT_SCHEMA, PortDirection.OUTPUT, path=f"{path}.outputs"
        )
        self.ownership = PortOwnership(auto_claim_plan=auto_claim_plan)

    def claim(self, owner: str, *paths: str) -> None:
        self.ownership.claim(owner, *paths)

    def claim_planned(self, owner: str) -> None:
        if owner not in OWNERSHIP_PLAN:
            raise BundleContractError(f"unknown ownership plan entry: {owner!r}")
        self.ownership.claim(owner, *OWNERSHIP_PLAN[owner])

    def sample_inputs(self):
        return self.inputs.sample()

    def sample_outputs(self):
        return self.outputs.sample()


def zero_bundle_payload(bundle: Bundle) -> dict[str, Any]:
    """Build a complete idle payload tree (all leaves zero) for a Bundle."""

    def build(node: Any) -> Any:
        if isinstance(node, Bundle):
            return {name: build(child) for name, child in node.fields.items()}
        if isinstance(node, Mapping):
            return {name: build(child) for name, child in node.items()}
        if isinstance(node, tuple):
            return tuple(build(child) for child in node)
        return 0

    return build(bundle)
