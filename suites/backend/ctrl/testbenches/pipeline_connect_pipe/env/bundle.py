"""Port bundle and ownership checks for the real PipelineConnectPipe export.

The bundle maps logical channel names onto the actual generated DUT pins,
validates existence, direction and width, and refuses missing or duplicate
claims.  It does not provide default zeros for absent fields.
"""

from collections import OrderedDict
from collections.abc import Mapping
from types import MappingProxyType

from toffee import Bundle

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import PAYLOAD_NAMES, PAYLOAD_WIDTHS


class BundleContractError(RuntimeError):
    """Raised when the real export does not match the declared contract."""


class ClaimConflictError(BundleContractError):
    """Raised when two owners claim the same physical port."""


CONTROL_PORTS = OrderedDict(
    (
        ("clock", ("clock", "input", 1)),
        ("reset", ("reset", "input", 1)),
        ("in_ready", ("io_in_ready", "output", 1)),
        ("in_valid", ("io_in_valid", "input", 1)),
        ("out_ready", ("io_out_ready", "input", 1)),
        ("out_valid", ("io_out_valid", "output", 1)),
        ("right_out_fire", ("io_rightOutFire", "input", 1)),
        ("is_flush", ("io_isFlush", "input", 1)),
    )
)

SIGNAL_PIN_NAMES = ("clock", "reset", "in_ready", "in_valid", "out_ready", "out_valid", "right_out_fire", "is_flush")

AGGREGATE_PINS = (
    "exceptionVec",
    "ftqPtr",
    "lsrc",
    "oldVType",
    "srcType",
    "vtype",
)


def _pin_width(pin):
    raw = int(getattr(pin, "mWidth", 0))
    return 1 if raw == 0 else raw


def _pin_direction(pin):
    if pin.IsInIO():
        return "input"
    if pin.IsOutIO():
        return "output"
    if pin.IsBiIO():
        return "inout"
    return "unknown"


def _field_width(value):
    width = int(getattr(value, "width", 0))
    return 1 if width == 0 else width


class PortBundle:
    """Validated logical-to-physical bundle for one native DUT instance."""

    def __init__(self, dut):
        self.dut = dut
        self._claims = {}
        self._validate_export()
        self.control_pins = MappingProxyType(
            {name: getattr(dut, attr) for name, (attr, _, _) in CONTROL_PORTS.items()}
        )
        self.control_bundle = Bundle.bind(
            dut,
            {name: attr for name, (attr, _, _) in CONTROL_PORTS.items()},
            path="io_control",
        )
        self.input_bundle = Bundle.bind(
            dut,
            {"io_in_bits_" + name: "io_in_bits_" + name for name in PAYLOAD_NAMES},
            path="io_in_bits",
        )
        self.output_bundle = Bundle.bind(
            dut,
            {"io_out_bits_" + name: "io_out_bits_" + name for name in PAYLOAD_NAMES},
            path="io_out_bits",
        )

    def _validate_export(self):
        for logical, (attr, direction, width) in CONTROL_PORTS.items():
            if not hasattr(self.dut, attr):
                raise BundleContractError("missing control port %r for %r" % (attr, logical))
            pin = getattr(self.dut, attr)
            actual_direction = _pin_direction(pin)
            if actual_direction != direction:
                raise BundleContractError(
                    "direction mismatch on %r: expected %s, got %s"
                    % (attr, direction, actual_direction)
                )
            actual_width = _pin_width(pin)
            if actual_width != width:
                raise BundleContractError(
                    "width mismatch on %r: expected %d, got %d"
                    % (attr, width, actual_width)
                )

        expected_in = {"io_in_bits_" + name for name in PAYLOAD_NAMES}
        expected_out = {"io_out_bits_" + name for name in PAYLOAD_NAMES}
        aggregate_in = {"io_in_bits_" + name for name in AGGREGATE_PINS}
        aggregate_out = {"io_out_bits_" + name for name in AGGREGATE_PINS}
        actual_in = {
            name for name in dir(self.dut) if name.startswith("io_in_bits_")
        } - aggregate_in
        actual_out = {
            name for name in dir(self.dut) if name.startswith("io_out_bits_")
        } - aggregate_out
        if actual_in != expected_in:
            raise BundleContractError(
                "input payload export mismatch: missing=%s extra=%s"
                % (sorted(expected_in - actual_in), sorted(actual_in - expected_in))
            )
        if actual_out != expected_out:
            raise BundleContractError(
                "output payload export mismatch: missing=%s extra=%s"
                % (sorted(expected_out - actual_out), sorted(actual_out - expected_out))
            )
        for name in AGGREGATE_PINS:
            for prefix in ("io_in_bits_", "io_out_bits_"):
                attr = prefix + name
                if not hasattr(self.dut, attr):
                    raise BundleContractError(
                        "declared aggregate export %r is missing" % (attr,)
                    )

        for name in PAYLOAD_NAMES:
            width = PAYLOAD_WIDTHS[name]
            for prefix, direction in (("io_in_bits_", "input"), ("io_out_bits_", "output")):
                attr = prefix + name
                pin = getattr(self.dut, attr)
                actual_direction = _pin_direction(pin)
                if actual_direction != direction:
                    raise BundleContractError(
                        "direction mismatch on %r: expected %s, got %s"
                        % (attr, direction, actual_direction)
                    )
                actual_width = _pin_width(pin)
                if actual_width != width:
                    raise BundleContractError(
                        "width mismatch on %r: expected %d, got %d"
                        % (attr, width, actual_width)
                    )

    def claim(self, owner, names):
        """Claim the given physical pin names for exactly one owner."""
        if not names:
            raise BundleContractError("claim for %r must not be empty" % (owner,))
        seen = set()
        for name in names:
            if not hasattr(self.dut, name):
                raise BundleContractError("cannot claim missing pin %r" % (name,))
            if name in seen:
                raise BundleContractError("duplicate pin %r in one claim" % (name,))
            seen.add(name)
            existing = self._claims.get(name)
            if existing is not None and existing != owner:
                raise ClaimConflictError(
                    "pin %r already claimed by %r, cannot claim for %r"
                    % (name, existing, owner)
                )
            self._claims[name] = owner

    def owner_of(self, name):
        return self._claims.get(name)

    def ownership(self):
        grouped = OrderedDict()
        for name, owner in self._claims.items():
            grouped.setdefault(owner, []).append(name)
        return {owner: tuple(names) for owner, names in grouped.items()}

    def input_pin_names(self):
        return tuple(attr for name, (attr, _, _) in CONTROL_PORTS.items() if name in (
            "in_valid", "out_ready", "right_out_fire", "is_flush", "reset"
        )) + tuple("io_in_bits_" + name for name in PAYLOAD_NAMES)

    def output_pin_names(self):
        return tuple(attr for name, (attr, _, _) in CONTROL_PORTS.items() if name in (
            "in_ready", "out_valid"
        )) + tuple("io_out_bits_" + name for name in PAYLOAD_NAMES)

    def _sample_bits(self, bundle, prefix):
        snapshot = bundle.sample()
        values = {}
        xmask = {}
        widths = {}
        for name in PAYLOAD_NAMES:
            key = prefix + name
            try:
                value = snapshot[key]
            except (KeyError, TypeError) as exc:
                raise BundleContractError("bundle sample missing %r" % (key,)) from exc
            widths[name] = _field_width(value)
            values[name] = int(value.value)
            xmask[name] = int(getattr(value, "x_mask", 0))
        return MappingProxyType(values), MappingProxyType(xmask), MappingProxyType(widths)

    def sample_inputs(self):
        values, xmask, widths = self._sample_bits(self.input_bundle, "io_in_bits_")
        for name, width in widths.items():
            if width != PAYLOAD_WIDTHS[name]:
                raise BundleContractError(
                    "sampled width mismatch on input %r: expected %d, got %d"
                    % (name, PAYLOAD_WIDTHS[name], width)
                )
        return values, xmask

    def sample_outputs(self):
        values, xmask, widths = self._sample_bits(self.output_bundle, "io_out_bits_")
        for name, width in widths.items():
            if width != PAYLOAD_WIDTHS[name]:
                raise BundleContractError(
                    "sampled width mismatch on output %r: expected %d, got %d"
                    % (name, PAYLOAD_WIDTHS[name], width)
                )
        return values, xmask

    def sample_controls(self):
        snapshot = self.control_bundle.sample()
        values = {}
        for name in CONTROL_PORTS:
            try:
                value = snapshot[name]
            except (KeyError, TypeError) as exc:
                raise BundleContractError("control bundle missing %r" % (name,)) from exc
            width = _field_width(value)
            expected = CONTROL_PORTS[name][2]
            if width != expected:
                raise BundleContractError(
                    "sampled width mismatch on control %r: expected %d, got %d"
                    % (name, expected, width)
                )
            values[name] = int(value.value)
        return MappingProxyType(values)


__all__ = [
    "CONTROL_PORTS",
    "SIGNAL_PIN_NAMES",
    "BundleContractError",
    "ClaimConflictError",
    "PortBundle",
]
