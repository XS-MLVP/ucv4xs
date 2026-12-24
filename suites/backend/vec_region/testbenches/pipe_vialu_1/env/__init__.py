"""Environment for IssuePipeVialu_1.

Binds the real native DUT and exposes transaction-level operations so tests
never touch raw pins:

* ``reset()``      - asynchronous-high reset, then release to a known state.
* ``offer()``      - emit one ``IssueUop`` at the ``dispatch.is0Next`` entry
                     (valid-only; there is no ready/back-pressure) and advance
                     its acceptance edge. Returns an ``OfferResult`` whose
                     ``expected_accepted`` comes from the input rules, not DUT
                     output; it is not a completion.
* ``read_request()`` - advance one cycle and sample the real is1 read-request
                     response, compared against the independent expected.
* ``dispatch()``   - convenience ``offer()`` + ``read_request()``.
* ``wait_completion()`` - bounded wait for the registered ex0 launch of a
                     given identity; a launch observation, not arithmetic.
* ``finish()``     - bounded drain plus the checker's outstanding/duplicate
                     obligation proof; never resets or fabricates responses.
* ``idle()``       - hold ``dispatch.is0Next.valid`` low for N cycles.
* ``snapshot()``   - sample all relevant output channels in the same cycle as
                     an immutable ``Observation``.

``IssueUop.validate``/``from_mapping`` and the per-channel driver reject
unknown keys, missing fields, non-integer values, out-of-width fields and
``latency`` outside the R-WAKEUP 0..3 domain before any clock edge; there is no
silent truncation. ``minimal_legal_uop()`` is the fixed legal transaction used
by basic API checks, and ``IssuePipeChecker.expected_read_request`` derives its
independent expected request from the input alone.

Port binding is done through Toffee :class:`Bundle` groups, one per channel.
``_bind_bundles`` validates every exported XData port for existence, direction,
bit width and single ownership: a missing field, a direction/width mismatch, a
duplicate claim, or an unclassified exported port raises
:class:`BundleContractError` instead of being silently zero-filled.  Trimmed
fields (``psrc[7]``/``pdest[7]``) are registered separately in
``TRIMMED_FIELDS`` and stay open under OPEN-OBS-01.

Timing is owned here: the environment is the single clock advancer (tests never
call ``dut.Step``).  The entry is valid-only and single-entry with no ready or
back-pressure, so a synchronous single-advancer environment is used rather than
an async Toffee ``Execution``/Driver; the Bundle owns unique driving and
``snapshot()`` is the single same-cycle monitor.  Expected values live in
``checker.py``: ``IssuePipeChecker`` derives read-address/response properties
from the input uop history and keeps a per-identity offered/accepted/completed/
cancelled ledger.  It is wired into ``dispatch`` and every sampled edge but
never reads DUT internals to form an answer.
"""

import importlib.util as _importlib_util
from dataclasses import dataclass, field
from pathlib import Path as _Path
from types import MappingProxyType
from typing import Mapping, Tuple

from toffee import Bundle

try:
    from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
    _xsp = _ucv_load_xspcomm('pipe_vialu_1')
except Exception:  # pragma: no cover - only hit when the native package is absent
    _xsp = None

CLOCK_PIN = "clock"
RESET_PIN = "reset"

_COVERAGE_FILE = _Path(__file__).resolve().parent.parent / "coverage.py"
_COVERAGE_SPEC = _importlib_util.spec_from_file_location(
    "issuepipevialu1_functional_coverage", _COVERAGE_FILE
)
_COVERAGE_MODULE = _importlib_util.module_from_spec(_COVERAGE_SPEC)
_COVERAGE_SPEC.loader.exec_module(_COVERAGE_MODULE)
FunctionalCoverage = _COVERAGE_MODULE.FunctionalCoverage

_CHECKER_FILE = _Path(__file__).resolve().parent.parent / "checker.py"
_CHECKER_SPEC = _importlib_util.spec_from_file_location(
    "issuepipevialu1_checker", _CHECKER_FILE
)
_CHECKER_MODULE = _importlib_util.module_from_spec(_CHECKER_SPEC)
_CHECKER_SPEC.loader.exec_module(_CHECKER_MODULE)
IssuePipeChecker = _CHECKER_MODULE.IssuePipeChecker
CheckViolation = _CHECKER_MODULE.CheckViolation


class BundleContractError(RuntimeError):
    """Raised when the exported DUT ports do not match the declared Bundle map."""


class CompletionTimeout(TimeoutError):
    """Raised when an accepted uop does not reach the ex0 launch in budget."""


@dataclass(frozen=True)
class PortSpec:
    """One field-to-port binding with its ownership, direction and width."""

    field: str
    port: str
    direction: str
    width: int


# Fields whose RTL semantic width exceeds the exported observation width.  They
# are kept out of pass/fail judgements (OPEN-OBS-01) and only recorded here.
TRIMMED_FIELDS: Mapping[str, Mapping[str, object]] = MappingProxyType(
    {
        "psrc_high_bit": {
            "source_field": "psrc_i[7:0]",
            "source_width": 8,
            "observed_port": "out_is1VpRdAddrNext_*_addr",
            "observed_width": 7,
            "requirement": "R-RDADDR",
            "status": "open",
            "next_action": "RF/rename physical register width contract (OPEN-OBS-01)",
        },
        "pdest_high_bit": {
            "source_field": "pdest[7:0]",
            "source_width": 8,
            "observed_port": "out_vpWbM3Wakeup_pdest / out_vpWbNext_pdest",
            "observed_width": 7,
            "requirement": "R-WAKEUP",
            "status": "open",
            "next_action": "vector RF/wakeup target width contract (OPEN-OBS-01)",
        },
    }
)

# clock is owned by XClock/InitClock; it is never driven through a transaction
# Bundle, so it is excluded from the ownership completeness check by name.
_CONTROL_CLOCK = CLOCK_PIN

_UOP_TUPLE_FIELDS = {
    "gpRen": ("gpRen_0", "gpRen_1", "gpRen_2"),
    "fpRen": ("fpRen_0", "fpRen_1", "fpRen_2"),
    "vpRen": ("vpRen_0", "vpRen_1", "vpRen_2"),
    "psrc": ("psrc_0", "psrc_1", "psrc_2"),
    "bypassDelay": ("bypassDelay_0", "bypassDelay_1", "bypassDelay_2"),
    "bypassSource": (
        "bypassSource_0_idx",
        "bypassSource_1_idx",
        "bypassSource_2_idx",
    ),
}

_UOP_SCALAR_FIELDS = (
    "fuType",
    "opcode",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "uopIdx",
    "psrcV0_valid",
    "psrcV0_bits",
    "psrcVl_valid",
    "psrcVl_bits",
    "imm",
    "immType",
    "gpWen",
    "fpWen",
    "vpWen",
    "pdest",
    "v0Wen",
    "vlWen",
    "pdestV0",
    "vxsatWen",
    "latency",
    "vm",
    "src12Rev",
    "vtype_illegal",
    "vtype_vma",
    "vtype_vta",
    "vtype_vsew",
    "vtype_vlmul",
)


def _dispatch_widths():
    widths = {
        "fuType": 32,
        "opcode": 12,
        "robIdx_flag": 1,
        "robIdx_value": 8,
        "robIdx_isFormer": 1,
        "chanelIdx": 3,
        "uopIdx": 3,
        "psrcV0_valid": 1,
        "psrcV0_bits": 5,
        "psrcVl_valid": 1,
        "psrcVl_bits": 5,
        "imm": 5,
        "immType": 4,
        "gpWen": 1,
        "fpWen": 1,
        "vpWen": 1,
        "pdest": 8,
        "v0Wen": 1,
        "vlWen": 1,
        "pdestV0": 5,
        "vxsatWen": 1,
        "latency": 3,
        "vm": 1,
        "src12Rev": 1,
        "vtype_illegal": 1,
        "vtype_vma": 1,
        "vtype_vta": 1,
        "vtype_vsew": 3,
        "vtype_vlmul": 3,
    }
    lane_widths = {
        "gpRen": 1,
        "fpRen": 1,
        "vpRen": 1,
        "psrc": 8,
        "bypassDelay": 2,
        "bypassSource": 4,
    }
    for group, suffixes in _UOP_TUPLE_FIELDS.items():
        for suffix in suffixes:
            widths[suffix] = lane_widths[group]
    return widths


_DISPATCH_WIDTHS = _dispatch_widths()

ISSUE_UOP_FIELDS = frozenset((*_UOP_SCALAR_FIELDS, *_UOP_TUPLE_FIELDS))
_LEGAL_LATENCY = frozenset((0, 1, 2, 3))


def _check_field_range(name: str, value, width: int) -> None:
    if not isinstance(value, int):
        raise TypeError(
            f"IssueUop field {name!r} must be an integer, got {type(value).__name__}"
        )
    maximum = (1 << width) - 1
    if value < 0 or value > maximum:
        raise ValueError(
            f"IssueUop field {name}={value!r} is outside the {width}-bit legal "
            f"range 0..{maximum} (no silent truncation)"
        )


def validate_uop(uop) -> "IssueUop":
    """Reject unknown, non-integer, out-of-width or out-of-domain uop fields.

    The dispatch entry is the real producer boundary: an unknown attribute, a
    field wider than its RTL port, or ``latency`` outside the R-WAKEUP 0..3
    domain raises before any clock edge. Missing values are not silently
    zero-filled here; callers either construct the typed defaults or use
    ``from_mapping(required=...)``.
    """
    extra = set(vars(uop)) - ISSUE_UOP_FIELDS
    if extra:
        raise ValueError(f"IssueUop has unknown field(s): {sorted(extra)}")
    for name in _UOP_SCALAR_FIELDS:
        _check_field_range(name, getattr(uop, name), _DISPATCH_WIDTHS[name])
    for group, suffixes in _UOP_TUPLE_FIELDS.items():
        lanes = getattr(uop, group)
        if not isinstance(lanes, (tuple, list)) or len(lanes) != 3:
            raise ValueError(
                f"IssueUop field {group!r} must be a 3-lane tuple/list, got {lanes!r}"
            )
        for suffix, value in zip(suffixes, lanes):
            _check_field_range(suffix, value, _DISPATCH_WIDTHS[suffix])
    latency = int(getattr(uop, "latency", 0))
    if latency not in _LEGAL_LATENCY:
        raise ValueError(
            f"IssueUop field 'latency'={latency!r} is outside the R-WAKEUP legal "
            f"domain {sorted(_LEGAL_LATENCY)}"
        )
    return uop


_FLUSH_WIDTHS = {
    "ftqIdx_flag": 1,
    "ftqIdx_value": 6,
    "canTrain": 1,
    "pc": 51,
    "taken": 1,
    "ftqOffset": 5,
    "isRVC": 1,
    "attribute_branchType": 2,
    "attribute_rasAction": 2,
    "target": 51,
    "level": 1,
    "backendIGPF": 1,
    "backendIPF": 1,
    "backendIAF": 1,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "interrupt": 1,
    "isMisPred": 1,
    "isFromLoad": 1,
    "fullTarget": 64,
    "satpFlush": 1,
    "stFtqIdx_flag": 1,
    "stFtqIdx_value": 6,
    "stFtqOffset": 5,
    "stIsRVC": 1,
    "debugIsCtrl": 1,
    "debugIsMemVio": 1,
}

_EX0_CTRL_WIDTHS = {
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "uopIdx": 3,
    "fuType": 32,
    "opcode": 12,
    "latency": 3,
    "vpWen": 1,
    "pdest": 8,
    "v0Wen": 1,
    "pdestV0": 5,
    "vxsatWen": 1,
    "vm": 1,
    "src12Rev": 1,
    "vtype_illegal": 1,
    "vtype_vma": 1,
    "vtype_vta": 1,
    "vtype_vsew": 3,
    "vtype_vlmul": 3,
}

_EX0_DATA_WIDTHS = {"src_0": 128, "src_1": 128, "src_2": 128, "v0": 128, "vl": 8, "imm": 5}


def _declare(group, direction, entries):
    specs = {}
    for field_name, port, width in entries:
        if field_name in specs:
            raise BundleContractError(
                f"Bundle group {group!r} declares field {field_name!r} twice"
            )
        specs[field_name] = PortSpec(field_name, port, direction, int(width))
    if not specs:
        raise BundleContractError(f"Bundle group {group!r} has no fields")
    return specs


def _rdaddr_entries():
    entries = []
    for lane in range(3):
        prefix = f"out_is1VpRdAddrNext_{lane}"
        entries.extend(
            [
                (f"vp{lane}_ren", prefix + "_ren", 1),
                (f"vp{lane}_addr", prefix + "_addr", 7),
                (f"vp{lane}_robIdx_flag", prefix + "_robIdx_flag", 1),
                (f"vp{lane}_robIdx_value", prefix + "_robIdx_value", 8),
                (f"vp{lane}_robIdx_isFormer", prefix + "_robIdx_isFormer", 1),
                (f"vp{lane}_chanelIdx", prefix + "_chanelIdx", 3),
            ]
        )
    for tag, prefix, addr_width in (
        ("v0", "out_is1V0RdAddrNext_0", 5),
        ("vl", "out_is1VlRdAddrNext_0", 5),
    ):
        entries.extend(
            [
                (f"{tag}_ren", prefix + "_ren", 1),
                (f"{tag}_addr", prefix + "_addr", addr_width),
                (f"{tag}_robIdx_flag", prefix + "_robIdx_flag", 1),
                (f"{tag}_robIdx_value", prefix + "_robIdx_value", 8),
                (f"{tag}_robIdx_isFormer", prefix + "_robIdx_isFormer", 1),
                (f"{tag}_chanelIdx", prefix + "_chanelIdx", 3),
            ]
        )
    return entries


def _ex0_entries():
    entries = [("valid", "out_ex0_valid", 1)]
    entries.extend(
        (f"{name}", f"out_ex0_bits_ctrl_{name}", width)
        for name, width in _EX0_CTRL_WIDTHS.items()
    )
    entries.extend(
        (f"{name}", f"out_ex0_bits_data_{name}", width)
        for name, width in _EX0_DATA_WIDTHS.items()
    )
    for suffix in ("gpRen_0", "gpRen_1", "gpRen_2", "fpRen_0", "fpRen_1", "fpRen_2",
                   "vpRen_0", "vpRen_1", "vpRen_2"):
        entries.append((f"bypass_{suffix}", f"out_ex0_bits_bypassCtrl_{suffix}", 1))
    for suffix in ("bypassSource_0_idx", "bypassSource_1_idx", "bypassSource_2_idx"):
        entries.append((f"bypass_{suffix}", f"out_ex0_bits_bypassCtrl_{suffix}", 4))
    for suffix in ("bypassDelay_0", "bypassDelay_1", "bypassDelay_2"):
        entries.append((f"bypass_{suffix}", f"out_ex0_bits_bypassCtrl_{suffix}", 2))
    return entries


def _wb_bypass_entries():
    entries = []
    for bank in ("vpWbM1", "vpWb0", "vpWb1"):
        for index in range(7):
            entries.append((f"{bank}_{index}", f"in_{bank}_{index}", 128))
    for index in range(9):
        entries.append((f"gpWb0_{index}", f"in_gpWb0_{index}", 64))
    for index in range(7):
        entries.append((f"fpWb0_{index}", f"in_fpWb0_{index}", 64))
    return entries


def _build_group_specs():
    groups = {}

    groups["control"] = _declare("control", "input", [("reset", RESET_PIN, 1)])

    groups["dispatch"] = _declare(
        "dispatch",
        "input",
        [("valid", "in_is0Next_valid", 1)]
        + [(f"bits_{name}", f"in_is0Next_bits_{name}", width)
           for name, width in _DISPATCH_WIDTHS.items()],
    )

    groups["flush"] = _declare(
        "flush",
        "input",
        [("valid", "in_flush_valid", 1)]
        + [(f"bits_{name}", f"in_flush_bits_{name}", width)
           for name, width in _FLUSH_WIDTHS.items()],
    )

    groups["rf_return"] = _declare(
        "rf_return",
        "input",
        [
            ("vp_rd_data_0", "in_is2VpRdDataNext_0_data", 128),
            ("vp_rd_data_1", "in_is2VpRdDataNext_1_data", 128),
            ("vp_rd_data_2", "in_is2VpRdDataNext_2_data", 128),
            ("vl_rd_data", "in_is2VlRdDataNext_0_data", 8),
        ],
    )

    groups["is0_status"] = _declare(
        "is0_status",
        "input",
        [
            ("rd_fail", "in_is0RdFail", 1),
            ("wt_fail", "in_is0WtFail", 1),
            ("ld_cancel", "in_is0LdCancel", 1),
        ],
    )

    groups["vxrm"] = _declare("vxrm", "input", [("value", "in_vxrm", 2)])
    groups["wb_bypass"] = _declare("wb_bypass", "input", _wb_bypass_entries())

    groups["out_resp"] = _declare(
        "out_resp",
        "output",
        [
            ("is0_success", "out_is0Resp_success", 1),
            ("is0_fail", "out_is0Resp_fail", 1),
            ("is1_success", "out_is1Resp_success", 1),
            ("is1_fail", "out_is1Resp_fail", 1),
        ],
    )
    groups["out_rdaddr"] = _declare("out_rdaddr", "output", _rdaddr_entries())
    groups["out_wakeup"] = _declare(
        "out_wakeup",
        "output",
        [
            ("wen", "out_vpWbM3Wakeup_wen", 1),
            ("pdest", "out_vpWbM3Wakeup_pdest", 7),
            ("delay", "out_vpWbM3Wakeup_delay", 2),
        ],
    )
    groups["out_ex0"] = _declare("out_ex0", "output", _ex0_entries())
    groups["out_wb"] = _declare(
        "out_wb",
        "output",
        [
            ("vp_wen", "out_vpWbNext_wen", 1),
            ("vp_pdest", "out_vpWbNext_pdest", 7),
            ("vp_data", "out_vpWbNext_data", 128),
            ("v0_wen", "out_v0WbNext_wen", 1),
            ("v0_pdest", "out_v0WbNext_pdest", 5),
            ("v0_data", "out_v0WbNext_data", 128),
            ("rob_valid", "out_robWbNext_valid", 1),
            ("rob_robIdx_flag", "out_robWbNext_bits_robIdx_flag", 1),
            ("rob_robIdx_value", "out_robWbNext_bits_robIdx_value", 8),
            ("rob_robIdx_isFormer", "out_robWbNext_bits_robIdx_isFormer", 1),
            ("rob_vxsat", "out_robWbNext_bits_vxsat", 1),
            ("rob_exceptionVec_2", "out_robWbNext_bits_exceptionVec_2", 1),
        ],
    )
    return groups


GROUP_SPECS: Mapping[str, Mapping[str, PortSpec]] = MappingProxyType(_build_group_specs())


def _validate_group_values(group: str, values: Mapping) -> None:
    """Reject unknown/missing/mis-width transaction fields before driving pins."""
    specs = GROUP_SPECS[group]
    if not isinstance(values, Mapping):
        raise TypeError(f"{group} transaction must be a mapping, got {type(values).__name__}")
    missing = set(specs) - set(values)
    if missing:
        raise ValueError(f"{group} transaction is missing field(s): {sorted(missing)}")
    unknown = set(values) - set(specs)
    if unknown:
        raise ValueError(f"{group} transaction has unknown field(s): {sorted(unknown)}")
    for name, spec in specs.items():
        value = values[name]
        if not isinstance(value, int):
            raise TypeError(
                f"{group}.{name} must be an integer, got {type(value).__name__}"
            )
        maximum = (1 << spec.width) - 1
        if value < 0 or value > maximum:
            raise ValueError(
                f"{group}.{name}={value!r} is outside the {spec.width}-bit legal "
                f"range 0..{maximum} (no silent truncation)"
            )


def _actual_width(pin) -> int:
    width = int(getattr(pin, "mWidth", 0))
    return width if width > 0 else 1


def _actual_direction(pin) -> str:
    if _xsp is not None and isinstance(pin, _xsp.XData):
        if pin.IsOutIO():
            return "output"
        if pin.IsInIO():
            return "input"
        return "inout"
    if hasattr(pin, "IsOutIO") and pin.IsOutIO():
        return "output"
    if hasattr(pin, "IsInIO") and pin.IsInIO():
        return "input"
    return "unknown"


def _exported_ports(dut) -> Mapping[str, object]:
    if _xsp is not None:
        return MappingProxyType(
            {
                name: getattr(dut, name)
                for name in dir(dut)
                if isinstance(getattr(dut, name, None), _xsp.XData)
            }
        )
    return MappingProxyType(
        {
            name: getattr(dut, name)
            for name in dir(dut)
            if type(getattr(dut, name, None)).__name__ == "XData"
        }
    )


def _bind_bundles(dut, *, group_specs=None):
    """Validate and bind every transaction channel, returning ``(bundles, owners)``."""
    ports = _exported_ports(dut)
    bundles = {}
    owners = {}
    for group, specs in (GROUP_SPECS if group_specs is None else group_specs).items():
        schema = {}
        for field_name, spec in specs.items():
            if spec.port not in ports:
                raise BundleContractError(
                    f"Bundle group {group!r} field {field_name!r} maps to missing "
                    f"DUT port {spec.port!r}"
                )
            pin = ports[spec.port]
            direction = _actual_direction(pin)
            if direction != spec.direction:
                raise BundleContractError(
                    f"Bundle group {group!r} field {field_name!r} expects a "
                    f"{spec.direction} port but {spec.port!r} is {direction}"
                )
            actual_width = _actual_width(pin)
            if actual_width != spec.width:
                raise BundleContractError(
                    f"Bundle group {group!r} field {field_name!r} expects "
                    f"{spec.width} bit(s) but port {spec.port!r} is {actual_width}"
                )
            owner = owners.get(spec.port)
            if owner is not None:
                raise BundleContractError(
                    f"DUT port {spec.port!r} is claimed by both {owner!r} and "
                    f"{group!r} (duplicate driver/claim conflict)"
                )
            owners[spec.port] = group
            schema[field_name] = spec.port
        bundles[group] = Bundle.bind(dut, schema, path=f"IssuePipeVialu_1.{group}")

    unclassified = sorted(set(ports) - set(owners) - {_CONTROL_CLOCK})
    if unclassified:
        raise BundleContractError(
            "Exported DUT port(s) have no Bundle ownership classification: "
            + ", ".join(unclassified)
        )
    return bundles, MappingProxyType(owners)


def _zero_values(group: str):
    return {name: 0 for name in GROUP_SPECS[group]}


def _plain_int(node) -> int:
    if hasattr(node, "as_int"):
        return int(node.as_int(strict=False))
    return int(node)


@dataclass
class IssueUop:
    """One vector uop presented at the dispatch.is0Next entry.

    Field names mirror the RTL entry bundle; defaults are the legal idle value
    ``0``. Callers must set every field whose scenario semantics matter; this
    container does not invent values for omitted fields beyond that legal zero.
    """

    fuType: int = 0
    opcode: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    chanelIdx: int = 0
    uopIdx: int = 0
    gpRen: Tuple[int, int, int] = (0, 0, 0)
    fpRen: Tuple[int, int, int] = (0, 0, 0)
    vpRen: Tuple[int, int, int] = (0, 0, 0)
    psrc: Tuple[int, int, int] = (0, 0, 0)
    psrcV0_valid: int = 0
    psrcV0_bits: int = 0
    psrcVl_valid: int = 0
    psrcVl_bits: int = 0
    imm: int = 0
    immType: int = 0
    bypassDelay: Tuple[int, int, int] = (0, 0, 0)
    bypassSource: Tuple[int, int, int] = (0, 0, 0)
    gpWen: int = 0
    fpWen: int = 0
    vpWen: int = 0
    pdest: int = 0
    v0Wen: int = 0
    vlWen: int = 0
    pdestV0: int = 0
    vxsatWen: int = 0
    latency: int = 0
    vm: int = 0
    src12Rev: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0

    @classmethod
    def from_mapping(cls, fields: Mapping, *, required=()) -> "IssueUop":
        """Build a uop from a mapping, rejecting unknown or required-missing keys."""
        unknown = set(fields) - ISSUE_UOP_FIELDS
        if unknown:
            raise ValueError(f"IssueUop mapping has unknown field(s): {sorted(unknown)}")
        missing = [name for name in required if name not in fields]
        if missing:
            raise ValueError(f"IssueUop mapping is missing required field(s): {missing}")
        return cls(**fields).validate()

    def validate(self) -> "IssueUop":
        """Validate this transaction at the dispatch producer boundary."""
        return validate_uop(self)


def minimal_legal_uop(**overrides) -> IssueUop:
    """Return the fixed minimal legal transaction used by basic API checks.

    The values are producer-legal (every field fits its RTL width, latency in
    R-WAKEUP 0..3) and give an independently checkable read request:
    vp ren=(1,0,1), vp addr=(0x01,0x02,0x03), v0 ren/addr=1/0x04,
    vl ren/addr=1/0x05, robIdx identity=(0,0x01,0), chanelIdx=0.
    """
    fields = {
        "robIdx_flag": 0,
        "robIdx_value": 0x01,
        "robIdx_isFormer": 0,
        "chanelIdx": 0,
        "uopIdx": 0,
        "psrc": (0x01, 0x02, 0x03),
        "vpRen": (1, 0, 1),
        "psrcV0_valid": 1,
        "psrcV0_bits": 0x04,
        "psrcVl_valid": 1,
        "psrcVl_bits": 0x05,
        "pdest": 0x05,
        "latency": 1,
        "vpWen": 1,
    }
    unknown = set(overrides) - ISSUE_UOP_FIELDS
    if unknown:
        raise ValueError(f"minimal_legal_uop got unknown field(s): {sorted(unknown)}")
    fields.update(overrides)
    return IssueUop.from_mapping(fields)


@dataclass(frozen=True)
class OfferResult:
    """Outcome of request emission; not a completion or arithmetic result."""

    uop: IssueUop
    presented: bool
    blocked_by_rdfail: bool
    expected_accepted: bool
    acceptance_cycles: int = 1

    @property
    def identity(self) -> Tuple[int, int]:
        return (int(self.uop.robIdx_flag) & 1, int(self.uop.robIdx_value) & 0xFF)


@dataclass(frozen=True)
class Observation:
    """Same-cycle immutable snapshot of the DUT output channels."""

    is0_success: int
    is0_fail: int
    is1_success: int
    is1_fail: int
    vp_rd_ren: Tuple[int, int, int]
    vp_rd_addr: Tuple[int, int, int]
    v0_rd_ren: int
    v0_rd_addr: int
    vl_rd_ren: int
    vl_rd_addr: int
    wakeup_wen: int
    wakeup_pdest: int
    wakeup_delay: int
    ex0_valid: int
    ex0_robIdx_flag: int
    ex0_robIdx_value: int
    ex0_robIdx_isFormer: int
    ex0_pdest: int
    ex0_vpWen: int
    wb_vp_wen: int
    wb_vp_pdest: int
    wb_v0_wen: int
    wb_rob_valid: int
    vp_rd_identity: Tuple[Tuple[int, int, int], ...] = ()
    vp_rd_chanel: Tuple[int, ...] = ()
    rd_expected_identity: Tuple[int, int, int] = (0, 0, 0)
    rd_expected_chanel: int = 0
    ex0_data_src: Tuple[int, int, int] = (0, 0, 0)
    ex0_data_v0: int = 0
    ex0_data_vl: int = 0
    ex0_data_imm: int = 0
    ex0_latency: int = 0
    ex0_vxsatWen: int = 0
    ex0_vtype_illegal: int = 0
    ex0_vtype_vlmul: int = 0
    raw: MappingProxyType = field(repr=False, compare=False, default=None)


class IssuePipeEnv:
    """Transaction-level environment bound to one real native DUT instance."""

    def __init__(self, dut):
        self.dut = dut
        self.coverage = FunctionalCoverage()
        self.checker = IssuePipeChecker()
        self.bundles, self.port_owners = _bind_bundles(dut)
        self._dispatch_values = _zero_values("dispatch")
        self._flush_values = _zero_values("flush")
        self._rf_values = _zero_values("rf_return")
        self._status_values = _zero_values("is0_status")
        self._vxrm_values = _zero_values("vxrm")
        self._wb_values = _zero_values("wb_bypass")
        self._last_uop = None
        self._rd_fail = 0
        self._ld_cancel = 0
        self._rf_lanewise = (0, 0, 0)
        self._psrc7_driven = 0
        self._pending_offer = None
        self._drive_transaction_idle()

    # -- lifecycle -------------------------------------------------------
    def __enter__(self):
        self.reset()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def close(self):
        """Return transaction inputs to idle; the DUT itself is owned by the fixture."""
        self._drive_transaction_idle()

    # -- driving helpers -------------------------------------------------
    def _step(self, count: int = 1):
        for _ in range(count):
            self.dut.Step(1)
            self._sample_coverage()

    def _drive_group(self, group: str, values: Mapping) -> None:
        """Validate one transaction channel, then drive it as a single owner."""
        _validate_group_values(group, values)
        self.bundles[group].drive(values)

    def _sample_coverage(self):
        observation = self.snapshot()
        self.checker.observe_cycle(observation)
        self.coverage.sample(
            observation,
            flush_valid=self._flush_values["valid"],
            flush_robIdx=(
                self._flush_values["bits_robIdx_flag"],
                self._flush_values["bits_robIdx_value"],
                self._flush_values["bits_robIdx_isFormer"],
            ),
            rd_fail=self._rd_fail,
            ld_cancel=self._ld_cancel,
            psrc7_driven=self._psrc7_driven,
            rf_lanewise=self._rf_lanewise,
            reset_level=int(self.dut.reset.value),
        )

    def cycle(self, count: int = 1):
        self._step(count)

    def _drive_transaction_idle(self):
        for group, values in (
            ("dispatch", self._dispatch_values),
            ("flush", self._flush_values),
            ("rf_return", self._rf_values),
            ("is0_status", self._status_values),
            ("vxrm", self._vxrm_values),
            ("wb_bypass", self._wb_values),
        ):
            for name in values:
                values[name] = 0
            self._drive_group(group, values)

    def reset(self, cycles: int = 2):
        """Apply an asynchronous-high reset and release it."""
        self._dispatch_values = _zero_values("dispatch")
        self._flush_values = _zero_values("flush")
        self._rf_values = _zero_values("rf_return")
        self._status_values = _zero_values("is0_status")
        self._wb_values = _zero_values("wb_bypass")
        self._last_uop = None
        self._pending_offer = None
        self._rd_fail = 0
        self._ld_cancel = 0
        self._psrc7_driven = 0
        self._drive_transaction_idle()
        self._drive_group("control", {"reset": 1})
        self._step(cycles)
        self._drive_group("control", {"reset": 0})
        self._step(1)

    def _write_uop(self, uop: IssueUop, *, valid: int):
        validate_uop(uop)
        values = _zero_values("dispatch")
        values["valid"] = int(valid)
        for name in _UOP_SCALAR_FIELDS:
            values[f"bits_{name}"] = int(getattr(uop, name))
        for group, suffixes in _UOP_TUPLE_FIELDS.items():
            lanes = getattr(uop, group)
            for suffix, value in zip(suffixes, lanes):
                values[f"bits_{suffix}"] = int(value)
        self._dispatch_values = values
        self._drive_group("dispatch", values)
        self._last_uop = uop
        self._psrc7_driven = int(any((int(value) >> 7) & 1 for value in uop.psrc))

    def offer(self, uop: IssueUop, *, rd_fail: int = 0, ld_cancel: int = 0) -> OfferResult:
        """Emit one request at is0Next and advance its acceptance edge.

        This is request emission plus the DUT's acceptance *opportunity* only:
        it does not sample the is1 read request or claim completion. The
        returned ``expected_accepted`` is derived from the legal input rules
        (R-ADMIT with the R-RDFAIL ``RdFail & LdCancel`` exception), never from
        DUT output. Call ``read_request()`` for the real read-request response.
        """
        validate_uop(uop)
        self._rd_fail = int(rd_fail)
        self._ld_cancel = int(ld_cancel)
        self._status_values = {
            "rd_fail": int(rd_fail),
            "wt_fail": 0,
            "ld_cancel": int(ld_cancel),
        }
        self._drive_group("is0_status", self._status_values)
        self._write_uop(uop, valid=1)
        self._step(1)  # rising edge: acceptance opportunity
        self._write_uop(uop, valid=0)  # deassert request; no extra edge
        blocked = self.checker.record_offer(
            uop, rd_fail=rd_fail, ld_cancel=ld_cancel
        )
        result = OfferResult(
            uop=uop,
            presented=True,
            blocked_by_rdfail=blocked,
            expected_accepted=not blocked,
        )
        self._pending_offer = result
        return result

    def read_request(self) -> Observation:
        """Advance one cycle and sample the is1 read-request response.

        The returned observation is a real output snapshot compared against the
        independent expected read request. It is not a completion or writeback.
        """
        if self._last_uop is None:
            raise RuntimeError("read_request() requires a preceding offer()")
        self._step(1)  # resident is0 uop drives the is1 read request
        observation = self.snapshot()
        self.checker.check_read_request(
            self._last_uop,
            observation,
            rd_fail=self._rd_fail,
            ld_cancel=self._ld_cancel,
        )
        self._pending_offer = None
        return observation

    def dispatch(self, uop: IssueUop, *, rd_fail: int = 0, ld_cancel: int = 0) -> Observation:
        """Convenience wrapper: ``offer()`` then ``read_request()``."""
        self.offer(uop, rd_fail=rd_fail, ld_cancel=ld_cancel)
        return self.read_request()

    def wait_completion(self, *, identity=None, timeout_cycles: int = 8) -> Observation:
        """Advance until the registered ex0 valid copy matches ``identity``.

        Completion here means the uop reached the ex0 launch observation, not
        that vector arithmetic or writeback data is correct. Raises
        :class:`CompletionTimeout` without inventing a response on timeout.
        """
        if identity is None and self._pending_offer is not None:
            identity = self._pending_offer.identity
        if identity is None and self._last_uop is not None:
            identity = (
                int(self._last_uop.robIdx_flag) & 1,
                int(self._last_uop.robIdx_value) & 0xFF,
            )
        for _ in range(int(timeout_cycles)):
            self._step(1)
            observation = self.snapshot()
            if not int(observation.ex0_valid):
                continue
            observed = (
                int(observation.ex0_robIdx_flag) & 1,
                int(observation.ex0_robIdx_value) & 0xFF,
            )
            if identity is None or observed == identity:
                return observation
        raise CompletionTimeout(
            f"no ex0 completion for identity {identity!r} within "
            f"{int(timeout_cycles)} cycles"
        )

    def outstanding(self):
        """Return accepted identities that have no recorded completion yet."""
        return self.checker.outstanding()

    def finish(self, *, timeout_cycles: int = 16, observe_cycles: int = 2):
        """Prove all accepted obligations settled; never issues new stimulus.

        Waits a bounded number of cycles for already-accepted uops to drain,
        then lets the checker fail on outstanding or duplicate completions. It
        does not reset, flush, or fabricate responses to clear debt.
        """
        waited = 0
        while self.checker.outstanding() and waited < int(timeout_cycles):
            self._step(1)
            waited += 1
        self._step(int(observe_cycles))
        return self.checker.finish()

    def checker_summary(self):
        """Return the independent checker ledger; does not auto-flush obligations."""
        summary = self.checker.summary()
        if summary["violations"]:
            raise CheckViolation("; ".join(summary["violations"]))
        return summary

    def set_read_data(self, lanewise_data, vl_data=0):
        """Provide the vector/VL read-return data for the is1->is2 assembly."""
        values = [int(value) for value in lanewise_data]
        if len(values) != 3:
            raise ValueError("lanewise_data must provide exactly 3 lanes")
        for index, value in enumerate(values):
            if value < 0 or value >= (1 << 128):
                raise ValueError(
                    f"vp read data lane {index}={value!r} is outside the 128-bit range"
                )
        vl_value = int(vl_data)
        if vl_value < 0 or vl_value > 0xFF:
            raise ValueError(f"vl read data={vl_value!r} is outside the 8-bit range")
        self._rf_lanewise = tuple(values)
        self._rf_values = {
            "vp_rd_data_0": values[0],
            "vp_rd_data_1": values[1],
            "vp_rd_data_2": values[2],
            "vl_rd_data": vl_value,
        }
        self._drive_group("rf_return", self._rf_values)

    def set_flush(self, *, valid=0, robIdx_flag=0, robIdx_value=0, robIdx_isFormer=0, level=0):
        self._flush_values = _zero_values("flush")
        self._flush_values.update(
            {
                "valid": int(valid),
                "bits_robIdx_flag": int(robIdx_flag),
                "bits_robIdx_value": int(robIdx_value),
                "bits_robIdx_isFormer": int(robIdx_isFormer),
                "bits_level": int(level),
            }
        )
        self._drive_group("flush", self._flush_values)

    def idle(self, cycles: int = 1):
        self._dispatch_values["valid"] = 0
        self._drive_group("dispatch", self._dispatch_values)
        self._step(cycles)

    # -- observation -----------------------------------------------------
    def internal(self, name: str):
        """Read a DUT internal signal for invariant/identity evidence."""
        return self.dut.GetInternalSignal(name).value

    def _group_ints(self, group: str):
        bundle_value = self.bundles[group].sample()
        return {name: _plain_int(node) for name, node in bundle_value.items()}

    def snapshot(self) -> Observation:
        # Re-evaluate combinational outputs from the just-updated registers.
        self.dut.RefreshComb()
        resp = self._group_ints("out_resp")
        rd = self._group_ints("out_rdaddr")
        wake = self._group_ints("out_wakeup")
        ex0 = self._group_ints("out_ex0")
        wb = self._group_ints("out_wb")

        expected_identity = (
            int(getattr(self._last_uop, "robIdx_flag", 0)),
            int(getattr(self._last_uop, "robIdx_value", 0)),
            int(getattr(self._last_uop, "robIdx_isFormer", 0)),
        )
        raw = MappingProxyType(
            {
                "resp": resp,
                "rdaddr": rd,
                "wakeup": wake,
                "ex0": ex0,
                "wb": wb,
            }
        )
        return Observation(
            is0_success=resp["is0_success"],
            is0_fail=resp["is0_fail"],
            is1_success=resp["is1_success"],
            is1_fail=resp["is1_fail"],
            vp_rd_ren=(rd["vp0_ren"], rd["vp1_ren"], rd["vp2_ren"]),
            vp_rd_addr=(rd["vp0_addr"], rd["vp1_addr"], rd["vp2_addr"]),
            v0_rd_ren=rd["v0_ren"],
            v0_rd_addr=rd["v0_addr"],
            vl_rd_ren=rd["vl_ren"],
            vl_rd_addr=rd["vl_addr"],
            wakeup_wen=wake["wen"],
            wakeup_pdest=wake["pdest"],
            wakeup_delay=wake["delay"],
            ex0_valid=ex0["valid"],
            ex0_robIdx_flag=ex0["robIdx_flag"],
            ex0_robIdx_value=ex0["robIdx_value"],
            ex0_robIdx_isFormer=ex0["robIdx_isFormer"],
            ex0_pdest=ex0["pdest"],
            ex0_vpWen=ex0["vpWen"],
            wb_vp_wen=wb["vp_wen"],
            wb_vp_pdest=wb["vp_pdest"],
            wb_v0_wen=wb["v0_wen"],
            wb_rob_valid=wb["rob_valid"],
            vp_rd_identity=tuple(
                (
                    rd[f"vp{lane}_robIdx_flag"],
                    rd[f"vp{lane}_robIdx_value"],
                    rd[f"vp{lane}_robIdx_isFormer"],
                )
                for lane in range(3)
            ),
            vp_rd_chanel=(rd["vp0_chanelIdx"], rd["vp1_chanelIdx"], rd["vp2_chanelIdx"]),
            rd_expected_identity=expected_identity,
            rd_expected_chanel=int(getattr(self._last_uop, "chanelIdx", 0)),
            ex0_data_src=(ex0["src_0"], ex0["src_1"], ex0["src_2"]),
            ex0_data_v0=ex0["v0"],
            ex0_data_vl=ex0["vl"],
            ex0_data_imm=ex0["imm"],
            ex0_latency=ex0["latency"],
            ex0_vxsatWen=ex0["vxsatWen"],
            ex0_vtype_illegal=ex0["vtype_illegal"],
            ex0_vtype_vlmul=ex0["vtype_vlmul"],
            raw=raw,
        )
