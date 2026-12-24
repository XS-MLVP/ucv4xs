"""Input-side driver helpers for ``IssuePipeFaluFmulFdiv``.

The DUT has no ready/valid handshake: ``issue0.req`` is latched on the clock
rising edge.  ``SyncSingleCycleDriver`` matches that contract - it drives the
encoded request, waits exactly one rising edge (``ClockCycles(clock, 1)``) and
then restores the documented idle value.  The environment owns the single
clock-advancing path; tests only call transaction methods.

The request payload is a nested mapping shaped exactly like the
``issue0_req`` bundle.  ``default_values`` builds that shape with explicit zero
values (a full payload, not a silent partial fill); callers override the fields
their transaction defines.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any, Mapping

from toffee import SyncSingleCycleDriver

from .bundle import ISSUE0_REQ, PortSpec


def default_values(schema: Mapping[str, Any]) -> dict[str, Any]:
    """Return a nested mapping with an explicit zero for every declared leaf."""

    values: dict[str, Any] = {}
    for key, value in schema.items():
        if isinstance(value, PortSpec):
            values[key] = 0
        elif isinstance(value, Mapping):
            values[key] = default_values(value)
        else:
            raise TypeError(f"{key} must be a PortSpec or nested mapping")
    return values


def set_path(tree: dict[str, Any], dotted: str, value: Any) -> None:
    """Set ``tree`` at a dotted logical path, raising on an unknown key."""

    parts = dotted.split(".")
    node: Any = tree
    for part in parts[:-1]:
        if part not in node or not isinstance(node[part], dict):
            raise KeyError(f"unknown request path segment {part!r} in {dotted!r}")
        node = node[part]
    if parts[-1] not in node:
        raise KeyError(f"unknown request leaf {parts[-1]!r} in {dotted!r}")
    node[parts[-1]] = value


class RequestContractError(ValueError):
    """Raised when an ``issue0.req`` uop violates its legal shape or domain."""


# Field widths come from the DUT I/O appendix, so they bound the legal domain.
# A value outside ``[0, 2**width - 1]`` is a caller error; it is never silently
# truncated into the pin.
_SCALAR_WIDTHS: Mapping[str, int] = {
    "valid": 1,
    "fuType": 32,
    "opcode": 12,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "chanelIdx": 3,
    "uopIdx": 3,
    "pdest": 8,
    "fpWen": 1,
    "gpWen": 1,
    "vpWen": 1,
    "v0Wen": 1,
    "vlWen": 1,
    "fflagsWen": 1,
    "latency": 3,
    "src12Rev": 1,
    "frm": 3,
    "fmaSrc3Wait": 2,
    "fmaSrc3LoadM4": 1,
}
_VECTOR_WIDTHS: Mapping[str, int] = {
    "psrc": 8,
    "fpRen": 1,
    "gpRen": 1,
    "vpRen": 1,
    "bypassDelay": 2,
    "bypassSource": 4,
}
_LOAD_DEPENDENCY_WIDTH = 2


def _check_scalar(name: str, value: Any, width: int) -> None:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise RequestContractError(
            f"{name} must be an integer, got {type(value).__name__}"
        )
    if value < 0 or value >= (1 << width):
        raise RequestContractError(
            f"{name}={value} is outside the legal {width}-bit range "
            f"[0, {(1 << width) - 1}]"
        )


@dataclass
class Issue0Request:
    """One floating-point uop offered on ``issue0.req``.

    Only the fields a scenario sets are non-default; ``to_values`` expands the
    whole nested payload (zero for unused fields) so the driver never relies on
    stale pin values between cycles.
    """

    valid: int = 1
    fuType: int = 0
    opcode: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    chanelIdx: int = 0
    uopIdx: int = 0
    pdest: int = 0
    fpWen: int = 0
    gpWen: int = 0
    vpWen: int = 0
    v0Wen: int = 0
    vlWen: int = 0
    fflagsWen: int = 0
    latency: int = 0
    src12Rev: int = 0
    frm: int = 0
    fmaSrc3Wait: int = 0
    fmaSrc3LoadM4: int = 0
    psrc: tuple[int, int, int] = (0, 0, 0)
    fpRen: tuple[int, int, int] = (0, 0, 0)
    gpRen: tuple[int, int, int] = (0, 0, 0)
    vpRen: tuple[int, int, int] = (0, 0, 0)
    bypassDelay: tuple[int, int, int] = (0, 0, 0)
    bypassSource: tuple[int, int, int] = (0, 0, 0)
    loadDependency: tuple[tuple[int, int, int], ...] = (
        (0, 0, 0),
        (0, 0, 0),
        (0, 0, 0),
    )
    extra: Mapping[str, Any] = field(default_factory=dict)

    def validate(self) -> "Issue0Request":
        """Raise :class:`RequestContractError` unless the uop is in its legal domain.

        Every scalar and vector field is checked against its declared pin width;
        no value is silently truncated.  ``extra`` must only hold dotted string
        paths (their existence is checked when :meth:`to_values` expands them).
        """

        for name, width in _SCALAR_WIDTHS.items():
            _check_scalar(name, getattr(self, name), width)
        for name, width in _VECTOR_WIDTHS.items():
            values = getattr(self, name)
            if not isinstance(values, (tuple, list)) or len(values) != 3:
                raise RequestContractError(
                    f"{name} must be a 3-element sequence, got {values!r}"
                )
            for lane, value in enumerate(values):
                _check_scalar(f"{name}[{lane}]", value, width)
        deps = self.loadDependency
        if (
            not isinstance(deps, (tuple, list))
            or len(deps) != 3
            or any(not isinstance(row, (tuple, list)) or len(row) != 3 for row in deps)
        ):
            raise RequestContractError(
                f"loadDependency must be a 3x3 sequence, got {deps!r}"
            )
        for i, row in enumerate(deps):
            for j, value in enumerate(row):
                _check_scalar(
                    f"loadDependency[{i}][{j}]", value, _LOAD_DEPENDENCY_WIDTH
                )
        for path in self.extra:
            if not isinstance(path, str) or not path:
                raise RequestContractError(
                    f"extra field path must be a non-empty string, got {path!r}"
                )
        return self

    def to_values(self) -> dict[str, Any]:
        self.validate()
        values = default_values(ISSUE0_REQ)
        scalar = {
            "valid": self.valid,
            "bits.fuType": self.fuType,
            "bits.opcode": self.opcode,
            "bits.robIdx_flag": self.robIdx_flag,
            "bits.robIdx_value": self.robIdx_value,
            "bits.robIdx_isFormer": self.robIdx_isFormer,
            "bits.chanelIdx": self.chanelIdx,
            "bits.uopIdx": self.uopIdx,
            "bits.pdest": self.pdest,
            "bits.fpWen": self.fpWen,
            "bits.gpWen": self.gpWen,
            "bits.vpWen": self.vpWen,
            "bits.v0Wen": self.v0Wen,
            "bits.vlWen": self.vlWen,
            "bits.fflagsWen": self.fflagsWen,
            "bits.latency": self.latency,
            "bits.src12Rev": self.src12Rev,
            "bits.frm": self.frm,
            "bits.fmaSrc3Wait": self.fmaSrc3Wait,
            "bits.fmaSrc3LoadM4": self.fmaSrc3LoadM4,
        }
        for path, value in scalar.items():
            set_path(values, path, value)
        for lane, value in enumerate(self.psrc):
            set_path(values, f"bits.psrc.src{lane}", value)
        for lane, value in enumerate(self.fpRen):
            set_path(values, f"bits.fpRen.ren{lane}", value)
        for lane, value in enumerate(self.gpRen):
            set_path(values, f"bits.gpRen.ren{lane}", value)
        for lane, value in enumerate(self.vpRen):
            set_path(values, f"bits.vpRen.ren{lane}", value)
        for lane, value in enumerate(self.bypassDelay):
            set_path(values, f"bits.bypassDelay.delay{lane}", value)
        for lane, value in enumerate(self.bypassSource):
            set_path(values, f"bits.bypassSource.source{lane}_idx", value)
        for i, row in enumerate(self.loadDependency):
            for j, value in enumerate(row):
                set_path(values, f"bits.loadDependency.dep{i}_{j}", value)
        for path, value in self.extra.items():
            set_path(values, path, value)
        return values


_REQUEST_FIELDS = frozenset(f.name for f in fields(Issue0Request)) - {"extra"}
DEFAULT_REQUIRED_FIELDS = ("fuType", "opcode", "robIdx_value")


def build_request(
    *,
    required: tuple[str, ...] = DEFAULT_REQUIRED_FIELDS,
    **fields: Any,
) -> Issue0Request:
    """Build a legal uop, rejecting unknown or missing field names explicitly.

    ``fields`` must use declared request field names; a misspelled or extra name
    raises instead of being silently dropped.  ``required`` names the fields the
    caller must supply so a transaction cannot silently inherit a zero identity.
    """

    unknown = sorted(set(fields) - _REQUEST_FIELDS)
    if unknown:
        raise RequestContractError(f"unknown request field(s): {unknown}")
    missing = [name for name in required if name not in fields]
    if missing:
        raise RequestContractError(f"missing required request field(s): {missing}")
    return Issue0Request(**fields).validate()


def build_issue_driver(clock: Any, bits: Any) -> SyncSingleCycleDriver:
    """Create the single-cycle driver for the ``issue0.req`` channel."""

    return SyncSingleCycleDriver(
        clock,
        bits,
        idle=default_values(ISSUE0_REQ),
        name="issue0_req",
        encoder=None,
    )


__all__ = [
    "DEFAULT_REQUIRED_FIELDS",
    "Issue0Request",
    "RequestContractError",
    "build_issue_driver",
    "build_request",
    "default_values",
    "set_path",
]
