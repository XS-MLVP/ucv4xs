"""Port mapping, direction/width checks and ownership claims for SelectOldest.

This module is the single place that maps the transaction-level lanes to the
real exported ports of the generated `SelectOldest` DUT.  The layout below was
derived from the actual generated port list (4 input lanes with valid + 151
exported payload bits and one output with valid + 151 exported payload bits;
no clock, reset or ready port).

Design rules enforced here:
  * every expected field must exist on the real DUT port list; a missing field
    is an error (never silently padded with zero);
  * every actual DUT port must be described by the layout; unexpected ports are
    reported instead of being ignored or silently expanded;
  * direction and bit width are checked against the real XData pin objects;
  * every input pin has at most one driving claim and every output pin has at
    most one observation claim; duplicate claims or driving an output raise
    `ClaimConflictError`;
  * payload encoding rejects unknown keys, missing keys and out-of-range
    values instead of filling defaults.

The module does not compare DUT outputs and does not read internal RTL nodes.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Dict, Iterable, Mapping, Optional, Tuple

try:
    from toffee import Bundle as ToffeeBundle
except Exception:  # pragma: no cover
    ToffeeBundle = object


# ---------------------------------------------------------------------------
# Exported interface layout (from SelectOldest/SelectOldest.sv L2-L98)
# ---------------------------------------------------------------------------

LANE_COUNT = 4

# (field name in generated port suffix, bit width) in canonical port order.
PAYLOAD_FIELD_SPECS: Tuple[Tuple[str, int], ...] = (
    ("robIdx_flag", 1),
    ("robIdx_value", 8),
    ("robIdx_isFormer", 1),
    ("exceptionVec_23", 1),
    ("exceptionVec_21", 1),
    ("exceptionVec_19", 1),
    ("exceptionVec_15", 1),
    ("exceptionVec_13", 1),
    ("exceptionVec_7", 1),
    ("exceptionVec_6", 1),
    ("exceptionVec_5", 1),
    ("exceptionVec_4", 1),
    ("exceptionVec_3", 1),
    ("vaddr", 64),
    ("vaNeedExt", 1),
    ("isHyper", 1),
    ("gpaddr", 64),
    ("isForVSnonLeafPTE", 1),
)

PAYLOAD_FIELDS: Tuple[str, ...] = tuple(name for name, _ in PAYLOAD_FIELD_SPECS)
PAYLOAD_WIDTH: int = sum(width for _, width in PAYLOAD_FIELD_SPECS)  # 151
LANE_WIDTH: int = PAYLOAD_WIDTH + 1  # valid + exported payload = 152

FIELD_WIDTHS: Mapping[str, int] = MappingProxyType(dict(PAYLOAD_FIELD_SPECS))

# Exported exceptionVec indices.  The other exceptionVec bits are not exported
# by this generated instance and remain an open observation gap (R-OBS-EXCEPTION);
# they are intentionally not invented here.
EXPORTED_EXCEPTION_VEC_BITS: Tuple[int, ...] = (
    23, 21, 19, 15, 13, 7, 6, 5, 4, 3,
)

assert PAYLOAD_WIDTH == 151, "SelectOldest exported payload must be 151 bits"
assert LANE_WIDTH == 152, "SelectOldest input lane must be 152 bits including valid"
assert len(PAYLOAD_FIELDS) == len(set(PAYLOAD_FIELDS)), "duplicate payload field"


@dataclass(frozen=True)
class PortSpec:
    """Static contract for one real DUT port."""

    name: str
    direction: str  # "in" or "out"
    width: int
    lane: Optional[int] = None
    field: Optional[str] = None
    idle: int = 0

    @property
    def is_input(self) -> bool:
        return self.direction == "in"

    @property
    def is_output(self) -> bool:
        return self.direction == "out"


def _build_port_specs() -> Tuple[PortSpec, ...]:
    specs = []
    for lane in range(LANE_COUNT):
        specs.append(
            PortSpec(
                name=f"io_in_{lane}_valid",
                direction="in",
                width=1,
                lane=lane,
                field="valid",
                idle=0,
            )
        )
        for field, width in PAYLOAD_FIELD_SPECS:
            specs.append(
                PortSpec(
                    name=f"io_in_{lane}_bits_{field}",
                    direction="in",
                    width=width,
                    lane=lane,
                    field=field,
                    idle=0,
                )
            )
    specs.append(
        PortSpec(name="io_out_valid", direction="out", width=1, field="valid", idle=0)
    )
    for field, width in PAYLOAD_FIELD_SPECS:
        specs.append(
            PortSpec(
                name=f"io_out_bits_{field}",
                direction="out",
                width=width,
                field=field,
                idle=0,
            )
        )
    return tuple(specs)


PORT_SPECS: Tuple[PortSpec, ...] = _build_port_specs()
PORT_BY_NAME: Mapping[str, PortSpec] = MappingProxyType({s.name: s for s in PORT_SPECS})
INPUT_PORT_NAMES: Tuple[str, ...] = tuple(s.name for s in PORT_SPECS if s.is_input)
OUTPUT_PORT_NAMES: Tuple[str, ...] = tuple(s.name for s in PORT_SPECS if s.is_output)
EXPECTED_PORT_NAMES: Tuple[str, ...] = tuple(s.name for s in PORT_SPECS)

assert len(EXPECTED_PORT_NAMES) == len(set(EXPECTED_PORT_NAMES)), "duplicate port spec"
assert sum(s.width for s in PORT_SPECS if s.is_input) == LANE_COUNT * LANE_WIDTH
assert sum(s.width for s in PORT_SPECS if s.is_output) == 1 + PAYLOAD_WIDTH


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

class BundleError(RuntimeError):
    """Base error for bundle mapping and ownership violations."""


class PortMappingError(BundleError):
    """The real DUT port list does not match the declared exported interface."""


class PortWidthError(BundleError):
    """A real DUT port has a different width than the declared field."""


class PortDirectionError(BundleError):
    """A real DUT port has a different direction than the declared field."""


class ClaimConflictError(BundleError):
    """A port was claimed twice or claimed by an incompatible role."""


class PayloadEncodingError(BundleError):
    """A lane payload has missing, unknown or out-of-range fields."""


class BundleNotBoundError(BundleError):
    """Access was attempted before bind() validated the real DUT ports."""


# ---------------------------------------------------------------------------
# Bundle implementation
# ---------------------------------------------------------------------------

class Bundle(ToffeeBundle):
    """Bound view of the real SelectOldest ports with unique ownership.

    Usage in the environment::

        bundle = SelectOldestBundle()
        bundle.bind(dut)                 # validates names/direction/width
        bundle.claim_inputs(driver_id)   # unique writer for all input pins
        bundle.claim_outputs(monitor_id) # unique observer for all output pins
    """

    def __init__(self, dut=None):
        self._dut = None
        self._pins: Dict[str, object] = {}
        self._claims: Dict[str, Tuple[str, str]] = {}  # port -> (owner, role)
        self._bound = False
        self._bind_metadata: Dict[str, object] = {}
        if dut is not None:
            self.bind(dut)

    # -- binding and static validation -------------------------------------

    @staticmethod
    def _actual_port_names(dut) -> Tuple[str, ...]:
        xport = getattr(dut, "xport", None)
        if xport is None:
            raise PortMappingError("DUT has no xport object to bind")
        get_keys = getattr(xport, "GetKeys", None)
        if not callable(get_keys):
            raise PortMappingError("DUT xport does not expose GetKeys()")
        keys = list(get_keys())
        return tuple(str(key) for key in keys)

    @staticmethod
    def _pin_width(pin) -> int:
        if hasattr(pin, "W"):
            try:
                width = int(pin.W())
                # xspcomm represents a 1-bit XData as width 0 (the minimum
                # addressable width is one bit, matching the generated ports).
                return 1 if width == 0 else width
            except Exception:
                pass
        if hasattr(pin, "mWidth"):
            width = int(pin.mWidth)
            return 1 if width == 0 else width
        raise PortMappingError("pin object does not expose its width")

    @staticmethod
    def _pin_direction(pin) -> str:
        is_in = getattr(pin, "IsInIO", None)
        is_out = getattr(pin, "IsOutIO", None)
        is_bi = getattr(pin, "IsBiIO", None)
        if not (callable(is_in) and callable(is_out)):
            raise PortMappingError("pin object does not expose IsInIO()/IsOutIO()")
        in_flag = bool(is_in())
        out_flag = bool(is_out())
        bi_flag = bool(is_bi()) if callable(is_bi) else False
        if bi_flag:
            return "inout"
        if in_flag and not out_flag:
            return "in"
        if out_flag and not in_flag:
            return "out"
        if not in_flag and not out_flag:
            return "unknown"
        return "inout"

    def bind(self, dut):
        """Bind to a real DUT and validate every exported port.

        Missing fields, unexpected extra ports, wrong widths or wrong
        directions raise a BundleError instead of being silently accepted.
        """
        if self._bound:
            if self._dut is dut:
                return self
            raise ClaimConflictError(
                "bundle is already bound to another DUT instance; create a new bundle"
            )
        actual = self._actual_port_names(dut)
        if len(actual) != len(set(actual)):
            duplicates = sorted({name for name in actual if actual.count(name) > 1})
            raise PortMappingError(f"duplicate real DUT port names: {duplicates}")
        actual_set = set(actual)
        expected_set = set(EXPECTED_PORT_NAMES)
        missing = sorted(expected_set - actual_set)
        unexpected = sorted(actual_set - expected_set)
        if missing:
            raise PortMappingError(
                "missing exported DUT ports (no silent zero padding): "
                + ", ".join(missing)
            )
        if unexpected:
            raise PortMappingError(
                "unexpected DUT ports not present in declared SelectOldest interface: "
                + ", ".join(unexpected)
            )

        xport = dut.xport
        pins: Dict[str, object] = {}
        for spec in PORT_SPECS:
            try:
                pin = xport[spec.name]
            except Exception as exc:
                raise PortMappingError(
                    f"cannot obtain real port {spec.name}: {exc}"
                ) from exc
            width = self._pin_width(pin)
            if width != spec.width:
                raise PortWidthError(
                    f"port {spec.name}: expected width {spec.width}, real width {width}"
                )
            direction = self._pin_direction(pin)
            if direction != spec.direction:
                raise PortDirectionError(
                    f"port {spec.name}: expected direction {spec.direction}, real {direction}"
                )
            if spec.is_input:
                as_imm = getattr(pin, "AsImmWrite", None)
                if callable(as_imm):
                    as_imm()
                is_imm = getattr(pin, "IsImmWrite", None)
                if callable(is_imm) and not bool(is_imm()):
                    raise PortMappingError(
                        f"input port {spec.name} is not in immediate write mode"
                    )
            pins[spec.name] = pin
        self._dut = dut
        self._pins = pins
        self._claims = {}
        self._bound = True
        self._bind_metadata = {
            "port_count": len(pins),
            "input_count": len(INPUT_PORT_NAMES),
            "output_count": len(OUTPUT_PORT_NAMES),
            "payload_width": PAYLOAD_WIDTH,
            "lane_width": LANE_WIDTH,
            "has_clock": "clock" in actual_set,
            "has_reset": "reset" in actual_set,
            "has_ready": any(name.endswith("_ready") for name in actual_set),
        }
        return self

    # -- ownership claims --------------------------------------------------

    def _require_bound(self):
        if not self._bound:
            raise BundleNotBoundError("bundle.bind(dut) must be called first")

    def _require_port(self, name: str) -> PortSpec:
        spec = PORT_BY_NAME.get(name)
        if spec is None:
            raise PortMappingError(f"unknown port {name!r} is not part of SelectOldest")
        return spec

    def claim(self, name: str, owner: str, role: str):
        """Claim one port for an exclusive driver/observer owner.

        role == "driver" is only valid for input ports; role == "monitor" is
        only valid for output ports.  A second claim (even by the same owner)
        is rejected so duplicate driving/observation cannot hide behind a
        no-op.
        """
        self._require_bound()
        spec = self._require_port(name)
        if role not in ("driver", "monitor"):
            raise ClaimConflictError(f"unknown claim role {role!r} for port {name}")
        if role == "driver" and not spec.is_input:
            raise ClaimConflictError(
                f"cannot drive output port {name} (direction={spec.direction})"
            )
        if role == "monitor" and not spec.is_output:
            raise ClaimConflictError(
                f"monitor claim must target output port {name} (direction={spec.direction})"
            )
        if name in self._claims:
            prev_owner, prev_role = self._claims[name]
            raise ClaimConflictError(
                f"port {name} already claimed by owner={prev_owner!r} role={prev_role!r}; "
                f"rejecting duplicate claim by owner={owner!r} role={role!r}"
            )
        self._claims[name] = (owner, role)

    def claim_ports(self, names: Iterable[str], owner: str, role: str):
        """Claim several ports atomically (rolls back on conflict)."""
        self._require_bound()
        names = list(names)
        seen = set()
        for name in names:
            if name in seen:
                raise ClaimConflictError(f"duplicate port {name} in claim batch")
            seen.add(name)
            spec = self._require_port(name)
            if role == "driver" and not spec.is_input:
                raise ClaimConflictError(f"cannot drive output port {name}")
            if role == "monitor" and not spec.is_output:
                raise ClaimConflictError(f"monitor claim must target output port {name}")
            if name in self._claims:
                prev_owner, prev_role = self._claims[name]
                raise ClaimConflictError(
                    f"port {name} already claimed by owner={prev_owner!r} role={prev_role!r}"
                )
        for name in names:
            self._claims[name] = (owner, role)

    def claim_inputs(self, owner: str):
        """Claim all input ports for the single driver owner."""
        self.claim_ports(INPUT_PORT_NAMES, owner, "driver")

    def claim_outputs(self, owner: str):
        """Claim all output ports for the single monitor owner."""
        self.claim_ports(OUTPUT_PORT_NAMES, owner, "monitor")

    def release(self, owner: str):
        """Release every claim held by owner (used on teardown)."""
        self._claims = {
            name: claim for name, claim in self._claims.items() if claim[0] != owner
        }

    def release_port(self, name: str, owner: str):
        """Release one port only if owned by the given owner."""
        claim = self._claims.get(name)
        if claim is None:
            raise ClaimConflictError(f"port {name} is not claimed")
        if claim[0] != owner:
            raise ClaimConflictError(
                f"port {name} is owned by {claim[0]!r}, not {owner!r}"
            )
        del self._claims[name]

    def owner_of(self, name: str) -> Optional[Tuple[str, str]]:
        self._require_port(name)
        return self._claims.get(name)

    def claims(self) -> Mapping[str, Tuple[str, str]]:
        return MappingProxyType(dict(self._claims))

    def has_complete_ownership(self) -> bool:
        """True only when all inputs have one driver and all outputs one monitor."""
        if not self._bound:
            return False
        for name in INPUT_PORT_NAMES:
            if self._claims.get(name, (None, None))[1] != "driver":
                return False
        for name in OUTPUT_PORT_NAMES:
            if self._claims.get(name, (None, None))[1] != "monitor":
                return False
        return True

    # -- payload validation and driving -----------------------------------

    def _owner_may_drive(self, name: str, owner: str):
        claim = self._claims.get(name)
        if claim is None:
            raise ClaimConflictError(
                f"port {name} has no driving claim; claim it before writing"
            )
        if claim[1] != "driver" or claim[0] != owner:
            raise ClaimConflictError(
                f"port {name} is claimed by {claim[0]!r} as {claim[1]!r}, "
                f"not by driver {owner!r}"
            )

    @staticmethod
    def validate_lane_payload(payload: Mapping[str, int]) -> Dict[str, int]:
        """Validate a payload mapping; reject missing/unknown/out-of-range fields."""
        if not isinstance(payload, Mapping):
            raise PayloadEncodingError("lane payload must be a mapping")
        keys = set(payload.keys())
        expected = set(PAYLOAD_FIELDS)
        missing = sorted(expected - keys)
        unknown = sorted(keys - expected)
        if missing:
            raise PayloadEncodingError(
                "lane payload is missing exported fields: " + ", ".join(missing)
            )
        if unknown:
            raise PayloadEncodingError(
                "lane payload contains unknown fields: " + ", ".join(unknown)
            )
        encoded: Dict[str, int] = {}
        for field in PAYLOAD_FIELDS:
            value = payload[field]
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise PayloadEncodingError(
                    f"field {field} must be an integer, got {type(value).__name__}"
                )
            width = FIELD_WIDTHS[field]
            if value < 0 or value >= (1 << width):
                raise PayloadEncodingError(
                    f"field {field} value {value} out of range for {width} bits"
                )
            encoded[field] = value
        return encoded

    @staticmethod
    def validate_valid(valid: int) -> int:
        if isinstance(valid, bool):
            valid = int(valid)
        if not isinstance(valid, int) or valid not in (0, 1):
            raise PayloadEncodingError(f"valid must be 0 or 1, got {valid!r}")
        return valid

    def write_port(self, name: str, value: int, owner: str):
        """Write one claimed input pin; values are range-checked."""
        self._require_bound()
        spec = self._require_port(name)
        if not spec.is_input:
            raise ClaimConflictError(f"cannot write output port {name}")
        self._owner_may_drive(name, owner)
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise PayloadEncodingError(
                f"port {name} value must be an integer, got {type(value).__name__}"
            )
        if value < 0 or value >= (1 << spec.width):
            raise PayloadEncodingError(
                f"port {name} value {value} out of range for {spec.width} bits"
            )
        self._pins[name].value = value

    def write_lane(self, lane: int, valid: int, payload: Mapping[str, int], owner: str):
        """Write one complete input lane atomically through the driver claim."""
        self._require_bound()
        if lane < 0 or lane >= LANE_COUNT:
            raise PayloadEncodingError(f"lane index {lane} out of range 0..{LANE_COUNT - 1}")
        valid = self.validate_valid(valid)
        encoded = self.validate_lane_payload(payload)
        valid_name = f"io_in_{lane}_valid"
        self._owner_may_drive(valid_name, owner)
        for field, value in encoded.items():
            self._owner_may_drive(f"io_in_{lane}_bits_{field}", owner)
        self._pins[valid_name].value = valid
        for field, value in encoded.items():
            self._pins[f"io_in_{lane}_bits_{field}"].value = value

    def drive_all_lanes(self, lanes: Iterable[Mapping[str, int]], owner: str):
        """Write all four lanes from complete lane mappings (valid included)."""
        self._require_bound()
        lanes = list(lanes)
        if len(lanes) != LANE_COUNT:
            raise PayloadEncodingError(
                f"expected exactly {LANE_COUNT} input lanes, got {len(lanes)}"
            )
        expected_keys = {"valid", *PAYLOAD_FIELDS}
        for index, lane in enumerate(lanes):
            if not isinstance(lane, Mapping):
                raise PayloadEncodingError(f"lane {index} must be a mapping")
            keys = set(lane.keys())
            missing = sorted(expected_keys - keys)
            unknown = sorted(keys - expected_keys)
            if missing:
                raise PayloadEncodingError(
                    f"lane {index} missing fields: " + ", ".join(missing)
                )
            if unknown:
                raise PayloadEncodingError(
                    f"lane {index} has unknown fields: " + ", ".join(unknown)
                )
            payload = {field: lane[field] for field in PAYLOAD_FIELDS}
            self.write_lane(index, lane["valid"], payload, owner)

    # -- observation snapshot ---------------------------------------------

    def read_port(self, name: str) -> int:
        self._require_bound()
        spec = self._require_port(name)
        pin = self._pins[name]
        value = int(pin.value)
        if value < 0 or value >= (1 << spec.width):
            raise BundleError(
                f"port {name} returned out-of-range value {value} for {spec.width} bits"
            )
        return value

    def snapshot(self) -> Dict[str, object]:
        """Capture an immutable snapshot of all lanes and outputs after settle.

        The snapshot shape matches `coverage.SelectOldestCoverage.sample` and
        the checker input: inputs[i] holds valid + all 151 payload fields,
        out_valid/out_bits hold the observed output.  Reading is passive and
        never writes any pin.
        """
        self._require_bound()
        inputs = []
        for lane in range(LANE_COUNT):
            lane_snapshot = {"valid": self.read_port(f"io_in_{lane}_valid")}
            for field in PAYLOAD_FIELDS:
                lane_snapshot[field] = self.read_port(f"io_in_{lane}_bits_{field}")
            inputs.append(lane_snapshot)
        out_bits = {
            field: self.read_port(f"io_out_bits_{field}") for field in PAYLOAD_FIELDS
        }
        return {
            "inputs": inputs,
            "out_valid": self.read_port("io_out_valid"),
            "out_bits": out_bits,
        }

    # -- convenience views -------------------------------------------------

    def input_port_name(self, lane: int, field: str) -> str:
        if lane < 0 or lane >= LANE_COUNT:
            raise PortMappingError(f"lane index {lane} out of range")
        if field == "valid":
            return f"io_in_{lane}_valid"
        if field in FIELD_WIDTHS:
            return f"io_in_{lane}_bits_{field}"
        raise PortMappingError(f"unknown lane field {field!r}")

    def output_port_name(self, field: str) -> str:
        if field == "valid":
            return "io_out_valid"
        if field in FIELD_WIDTHS:
            return f"io_out_bits_{field}"
        raise PortMappingError(f"unknown output field {field!r}")

    def pin(self, name: str):
        self._require_bound()
        self._require_port(name)
        return self._pins[name]

    def pins(self) -> Mapping[str, object]:
        self._require_bound()
        return MappingProxyType(dict(self._pins))

    @property
    def bound(self) -> bool:
        return self._bound

    @property
    def metadata(self) -> Mapping[str, object]:
        return MappingProxyType(dict(self._bind_metadata))

    def reset_idle(self, owner: str):
        """Drive every claimed input pin to its declared idle value (0)."""
        self._require_bound()
        for spec in PORT_SPECS:
            if spec.is_input:
                self._owner_may_drive(spec.name, owner)
        for spec in PORT_SPECS:
            if spec.is_input:
                self._pins[spec.name].value = spec.idle

    def unbound(self):
        """Drop local references on teardown (claims and pins)."""
        self._claims = {}
        self._pins = {}
        self._bound = False
        self._dut = None


SelectOldestBundle = Bundle

__all__ = [
    "Bundle",
    "BundleError",
    "BundleNotBoundError",
    "ClaimConflictError",
    "EXPECTED_PORT_NAMES",
    "EXPORTED_EXCEPTION_VEC_BITS",
    "FIELD_WIDTHS",
    "INPUT_PORT_NAMES",
    "LANE_COUNT",
    "LANE_WIDTH",
    "OUTPUT_PORT_NAMES",
    "PAYLOAD_FIELDS",
    "PAYLOAD_FIELD_SPECS",
    "PAYLOAD_WIDTH",
    "PORT_BY_NAME",
    "PORT_SPECS",
    "PayloadEncodingError",
    "PortDirectionError",
    "PortMappingError",
    "PortSpec",
    "PortWidthError",
    "SelectOldestBundle",
]
