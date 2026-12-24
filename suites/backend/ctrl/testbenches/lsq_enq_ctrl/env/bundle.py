"""Bundle, direction, width and ownership contract for the LsqEnqCtrl DUT.

Frozen source of truth
----------------------
* RTL: LsqEnqCtrl_RTL/LsqEnqCtrl.sv (commit a0c2a26cb,
  sha256 ef73343c4758f0b3328583aa90aae4e8f279f16f2ee967212bd26858ea1ff221).
* Port interface: ut_project/docs/spec/design/LsqEnqCtrl.md.
  There are 288 real exported scalar leaves: 120 inputs + 168 outputs.

The frozen table below declares every real exported leaf exactly once with
its direction, width and owning producer/consumer role. Binding validates
the live native DUT against it:

* a declared leaf missing from the DUT raises BundlePortError, never a
  silent zero-filled substitute;
* an undeclared live leaf raises BundlePortError instead of being ignored;
* a live width that differs from the frozen width raises BundleWidthError,
  so a port is never silently truncated or widened;
* a second owner claiming an already claimed leaf, or a duplicate claim,
  raises BundleOwnershipError;
* driving an output leaf, an undeclared leaf, a leaf owned by another role,
  or the same leaf twice raises BundleDirectionError / BundleOwnershipError.

Only Toffee supplies the live view (toffee.data.Bundle / Field). The
direction, width, identity and ownership checks are this module s own
contract and do not read any DUT internal or rewrite an observation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from toffee.data import Bundle, Field


DUT_NAME = "LsqEnqCtrl"
RTL_SHA256 = "ef73343c4758f0b3328583aa90aae4e8f279f16f2ee967212bd26858ea1ff221"

INPUT = "input"
OUTPUT = "output"


class BundleContractError(RuntimeError):
    """Base class for a violated DUT-port bundle contract."""


class BundlePortError(BundleContractError):
    """A declared leaf is absent, or an undeclared live leaf appears."""


class BundleWidthError(BundleContractError):
    """The live width disagrees with the frozen interface width."""


class BundleDirectionError(BundleContractError):
    """A caller drives or samples a leaf against its declared direction."""


class BundleOwnershipError(BundleContractError):
    """Two owners claim one leaf, or a drive touches a foreign leaf."""


@dataclass(frozen=True)
class PortSpec:
    """One real exported leaf and its frozen interface contract."""

    name: str
    direction: str
    width: int
    owner: str

    def __post_init__(self) -> None:
        if self.direction not in (INPUT, OUTPUT):
            raise BundleDirectionError(
                "unknown direction for %s: %r" % (self.name, self.direction))
        if not isinstance(self.width, int) or self.width < 1:
            raise BundleWidthError(
                "invalid width for %s: %r" % (self.name, self.width))
        if not self.owner:
            raise BundleOwnershipError("leaf %s needs an owning role" % self.name)


def _i(name: str, width: int, owner: str) -> PortSpec:
    return PortSpec(name, INPUT, width, owner)


def _o(name: str, width: int, owner: str) -> PortSpec:
    return PortSpec(name, OUTPUT, width, owner)


def _lanes(make, prefix: str, fields, owner: str):
    """Expand a per-lane channel into its eight real exported leaves."""
    specs = []
    for lane in range(8):
        for suffix, width in fields:
            specs.append(make(prefix + "_" + str(lane) + "_" + suffix, width, owner))
    return specs


_DISPATCH_REQ_FIELDS = (
    ("valid", 1),
    ("bits_uop_robIdx_flag", 1),
    ("bits_uop_robIdx_value", 8),
    ("bits_uop_robIdx_isFormer", 1),
    ("bits_reqEndPtr_sqIdx_first_flag", 1),
    ("bits_reqEndPtr_sqIdx_second_flag", 1),
    ("bits_reqEndPtr_sqIdx_value", 6),
    ("bits_reqStartPtr_lqIdx_flag", 1),
    ("bits_reqStartPtr_lqIdx_value", 7),
)

_RENAME_PTR_FIELDS = (
    ("lqIdx_flag", 1),
    ("lqIdx_value", 7),
    ("sqIdx_first_flag", 1),
    ("sqIdx_second_flag", 1),
    ("sqIdx_value", 6),
)


def _build_specs():
    specs = [
        _i("clock", 1, "clock_reset"),
        _i("reset", 1, "clock_reset"),
        _i("io_redirect_valid", 1, "redirect"),
    ]
    specs.extend(_lanes(
        _i, "io_fromRename_req",
        (("valid", 1), ("bits_fuType", 32)),
        "rename.req",
    ))
    for lane in range(8):
        specs.append(_i(
            "io_fromDispatch_needAlloc_" + str(lane), 2, "dispatch.needAlloc"))
    specs.extend(_lanes(_i, "io_fromDispatch_req", _DISPATCH_REQ_FIELDS, "dispatch.req"))
    for lane in range(8):
        specs.append(_i(
            "io_fromDispatch_iqAccept_" + str(lane), 1, "dispatch.iqAccept"))
    specs.extend([
        _i("io_lqDeq_valid", 1, "lq.deq"),
        _i("io_lqDeq_bits", 4, "lq.deq"),
        _i("io_sqDeq_valid", 1, "sq.deq"),
        _i("io_sqDeq_bits", 2, "sq.deq"),
        _i("io_lqRedirectPtr_valid", 1, "lq.redirect"),
        _i("io_lqRedirectPtr_bits_flag", 1, "lq.redirect"),
        _i("io_lqRedirectPtr_bits_value", 7, "lq.redirect"),
        _i("io_sqRedirectPtr_valid", 1, "sq.redirect"),
        _i("io_sqRedirectPtr_bits_first_flag", 1, "sq.redirect"),
        _i("io_sqRedirectPtr_bits_second_flag", 1, "sq.redirect"),
        _i("io_sqRedirectPtr_bits_value", 6, "sq.redirect"),
        _i("io_lqRecoverStall", 1, "recover.stall"),
        _i("io_sqRecoverStall", 1, "recover.stall"),
    ])
    specs.extend(_lanes(
        _o, "io_fromRename_respStartPtr", _RENAME_PTR_FIELDS, "rename.respStartPtr"))
    specs.extend(_lanes(
        _o, "io_fromRename_respEndPtr", _RENAME_PTR_FIELDS, "rename.respEndPtr"))
    specs.extend([
        _o("io_fromRename_canAccept", 1, "rename.canAccept"),
        _o("io_fromDispatch_canAccept", 1, "dispatch.status"),
        _o("io_fromDispatch_recoverStall", 1, "dispatch.status"),
        _o("io_toDispatch_lqIdx_flag", 1, "toDispatch"),
        _o("io_toDispatch_lqIdx_value", 7, "toDispatch"),
        _o("io_toDispatch_sqIdx_first_flag", 1, "toDispatch"),
        _o("io_toDispatch_sqIdx_second_flag", 1, "toDispatch"),
        _o("io_toDispatch_sqIdx_value", 6, "toDispatch"),
    ])
    for lane in range(8):
        specs.append(_o(
            "io_enqLsq_needAlloc_" + str(lane), 2, "enqLsq.needAlloc"))
    specs.extend(_lanes(_o, "io_enqLsq_req", _DISPATCH_REQ_FIELDS, "enqLsq.req"))
    return tuple(specs)


SIGNAL_SPECS = _build_specs()
SPEC_BY_NAME = {spec.name: spec for spec in SIGNAL_SPECS}

if len(SIGNAL_SPECS) != len(SPEC_BY_NAME):
    raise BundleOwnershipError("the frozen port table declares a leaf twice")

INPUT_NAMES = tuple(
    spec.name for spec in SIGNAL_SPECS if spec.direction == INPUT)
OUTPUT_NAMES = tuple(
    spec.name for spec in SIGNAL_SPECS if spec.direction == OUTPUT)
EXPECTED_WIDTHS = {spec.name: spec.width for spec in SIGNAL_SPECS}
LEAF_OWNER = {spec.name: spec.owner for spec in SIGNAL_SPECS}

if (len(INPUT_NAMES), len(OUTPUT_NAMES)) != (120, 168):
    raise BundlePortError(
        "frozen port table drifted: inputs=%d outputs=%d (expected 120/168)"
        % (len(INPUT_NAMES), len(OUTPUT_NAMES)))

_owner_ports = {}
for _spec in SIGNAL_SPECS:
    _owner_ports.setdefault(_spec.owner, []).append(_spec.name)
OWNER_PORTS = {owner: tuple(names) for owner, names in _owner_ports.items()}


def live_width(signal: Any) -> int:
    """Return the real bit width of an exported scalar leaf.

    The native wrapper reports W() as the declared width parameter, which is
    0 for a one-bit scalar and the real width otherwise. Normalising with
    max(1, W()) therefore yields the physical bit count without asking any
    DUT internal or generated parser for a second opinion.
    """
    width_fn = getattr(signal, "W", None)
    if not callable(width_fn):
        raise BundleWidthError("port has no inspectable width: %r" % (signal,))
    try:
        declared = int(width_fn())
    except (TypeError, ValueError) as error:
        raise BundleWidthError(
            "port width is not an integer: %r" % (signal,)) from error
    return max(1, declared)


def _is_exported_name(name: str) -> bool:
    return name in ("clock", "reset") or name.startswith("io_")


def live_leaf_signals(dut: Any):
    """Return the real exported scalar leaves exposed by the native DUT.

    Aggregate namespace attributes such as io_enqLsq_req_0_bits have no
    width and are not leaves; exactly the scalar XData leaves survive.
    """
    leaves = {}
    for name in dir(dut):
        if not _is_exported_name(name):
            continue
        signal = getattr(dut, name)
        if callable(getattr(signal, "W", None)):
            leaves[name] = signal
    return leaves


def validate_ports(dut: Any):
    """Check identity, direction-table membership and width on the live DUT."""
    live = live_leaf_signals(dut)
    live_names = set(live)
    declared = set(SPEC_BY_NAME)
    missing = sorted(declared - live_names)
    if missing:
        raise BundlePortError(
            "declared DUT leaves absent from the live native DUT "
            "(refusing to zero-fill): " + ", ".join(missing[:12]))
    undeclared = sorted(live_names - declared)
    if undeclared:
        raise BundlePortError(
            "live native DUT exposes undeclared leaves "
            "(refusing to ignore): " + ", ".join(undeclared[:12]))
    for name in sorted(live):
        actual = live_width(live[name])
        expected = EXPECTED_WIDTHS[name]
        if actual != expected:
            raise BundleWidthError(
                "%s width mismatch: frozen=%d live=%d"
                % (name, expected, actual))
    return live


class OwnershipRegistry:
    """One-owner-per-leaf claims over the frozen port table."""

    def __init__(self, specs=SIGNAL_SPECS) -> None:
        self._specs = {spec.name: spec for spec in specs}
        self._claimed = {}

    def claim(self, owner: str, names):
        """Claim every leaf for one role; reject duplicates and conflicts."""
        names = tuple(names)
        if not owner:
            raise BundleOwnershipError("a claim needs a non-empty owner role")
        if not names:
            raise BundleOwnershipError(
                "owner %r tried to claim no leaves" % owner)
        for name in names:
            if name not in self._specs:
                raise BundlePortError(
                    "claim references an undeclared leaf: %r" % name)
            current = self._claimed.get(name)
            if current == owner:
                raise BundleOwnershipError(
                    "duplicate claim: %s already belongs to %r" % (name, owner))
            if current is not None:
                raise BundleOwnershipError(
                    "claim conflict: %s claimed by %r and %r"
                    % (name, current, owner))
        for name in names:
            self._claimed[name] = owner
        return names

    def owner_of(self, name: str):
        return self._claimed.get(name)

    def claimed(self):
        return dict(self._claimed)

    def direction_of(self, name: str) -> str:
        spec = self._specs.get(name)
        if spec is None:
            raise BundlePortError("undeclared leaf: %r" % name)
        return spec.direction


def _drive_items(values):
    """Normalise a drive payload and reject a leaf named twice."""
    if isinstance(values, Mapping):
        items = list(values.items())
    else:
        try:
            items = list(values)
        except TypeError as error:
            raise BundlePortError(
                "drive payload must be a mapping of leaf to value") from error
    seen = set()
    for name, _value in items:
        if not isinstance(name, str):
            raise BundlePortError("drive leaf name must be a string: %r" % (name,))
        if name in seen:
            raise BundleOwnershipError(
                "duplicate drive for leaf %s" % name)
        seen.add(name)
    return items


@dataclass(frozen=True)
class EnvBundle:
    """Live input/output Bundle views plus their unique ownership registry."""

    dut: Any
    inputs: Bundle
    outputs: Bundle
    registry: OwnershipRegistry

    @classmethod
    def bind(cls, dut: Any) -> EnvBundle:
        """Validate the live DUT and build direction-split Bundle views."""
        live = validate_ports(dut)
        registry = OwnershipRegistry()
        for owner, names in OWNER_PORTS.items():
            registry.claim(owner, names)
        input_fields = {
            name: Field(live[name], width=EXPECTED_WIDTHS[name])
            for name in INPUT_NAMES
        }
        output_fields = {
            name: Field(live[name], width=EXPECTED_WIDTHS[name])
            for name in OUTPUT_NAMES
        }
        return cls(
            dut=dut,
            inputs=Bundle.bind(dut, input_fields, path="env.inputs"),
            outputs=Bundle.bind(dut, output_fields, path="env.outputs"),
            registry=registry,
        )

    def owner_view(self, owner: str) -> Bundle:
        """Return only the leaves claimed by one role, re-checking its claim."""
        names = OWNER_PORTS.get(owner)
        if names is None:
            raise BundleOwnershipError("unknown owner role: %r" % owner)
        for name in names:
            if self.registry.owner_of(name) != owner:
                raise BundleOwnershipError(
                    "owner %r no longer owns %s" % (owner, name))
        fields = {
            name: Field(getattr(self.dut, name), width=EXPECTED_WIDTHS[name])
            for name in names
        }
        return Bundle.bind(
            self.dut, fields, path="env.owner." + owner.replace(".", "_"))

    def drive(self, owner: str, values) -> None:
        """Drive only leaves claimed by owner, with direction/size checks.

        Partial drive is intentional: one channel driver writes its own
        leaves and leaves every other input untouched. Unknown, duplicated,
        output-direction, foreign-owner or out-of-range writes raise instead
        of being ignored, zero-filled or silently truncated.
        """
        items = _drive_items(values)
        if not items:
            raise BundleOwnershipError(
                "owner %r attempted an empty drive" % owner)
        for name, value in items:
            spec = SPEC_BY_NAME.get(name)
            if spec is None:
                raise BundlePortError(
                    "drive references an undeclared leaf: %r" % name)
            if spec.direction != INPUT:
                raise BundleDirectionError(
                    "cannot drive declared %s leaf %s"
                    % (spec.direction, name))
            actual_owner = self.registry.owner_of(name)
            if actual_owner != owner:
                raise BundleOwnershipError(
                    "owner %r cannot drive %s owned by %r"
                    % (owner, name, actual_owner))
            try:
                numeric = int(value)
            except (TypeError, ValueError) as error:
                raise BundleWidthError(
                    "%s needs an integer value: %r" % (name, value)) from error
            maximum = (1 << spec.width) - 1
            if numeric < 0 or numeric > maximum:
                raise BundleWidthError(
                    "%s value %d does not fit frozen width %d"
                    % (name, numeric, spec.width))
            live_width(getattr(self.dut, name))
            getattr(self.dut, name).value = numeric

    def sample(self):
        """Sample only the real output leaves on the observation path."""
        return self.outputs.sample()

    def describe(self):
        return {
            "dut": DUT_NAME,
            "rtl_sha256": RTL_SHA256,
            "leaves": len(SIGNAL_SPECS),
            "inputs": len(INPUT_NAMES),
            "outputs": len(OUTPUT_NAMES),
            "owners": {owner: len(names) for owner, names in OWNER_PORTS.items()},
        }


def bind(dut: Any) -> EnvBundle:
    """Project entry point: bind and validate the live native DUT."""
    return EnvBundle.bind(dut)


__all__ = [
    "BundleContractError",
    "BundleDirectionError",
    "BundleOwnershipError",
    "BundlePortError",
    "BundleWidthError",
    "DUT_NAME",
    "EXPECTED_WIDTHS",
    "EnvBundle",
    "INPUT",
    "INPUT_NAMES",
    "LEAF_OWNER",
    "OUTPUT",
    "OUTPUT_NAMES",
    "OWNER_PORTS",
    "OwnershipRegistry",
    "PortSpec",
    "RTL_SHA256",
    "SIGNAL_SPECS",
    "SPEC_BY_NAME",
    "bind",
    "live_leaf_signals",
    "live_width",
    "validate_ports",
]
