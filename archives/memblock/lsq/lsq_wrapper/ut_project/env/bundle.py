"""Port binding and ownership validation for the LsqWrapper environment.

Only this module talks to the native DUT pins. Every actual port of the
compiled LsqWrapper class is represented exactly once, grouped by channel and
direction in :mod:`ut_project.env.ports`. Binding checks:

* the set of native ``XData`` pins matches the explicit schema exactly
  (missing or unmapped ports raise during environment construction);
* each input field resolves to an ``XData.In`` pin and each output field to
  an ``XData.Out`` pin;
* no native pin is claimed by two fields/channels;
* bound fields reference the same native XData objects as the DUT itself.

Widths are read from the bound ``XData.mWidth`` rather than frozen in the
binding, so the same path accepts a compliant width restoration.  An
independent port-width check remains a separate obligation.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bundle, Field

from .ports import (
    ALL_PORT_ATTRS,
    CHANNEL_DESCRIPTIONS,
    CHANNEL_INDEX,
    CHANNEL_PORTS,
    INPUT_PORTS,
    OUTPUT_PORTS,
)


class PortBindingError(RuntimeError):
    """Raised when the native DUT ports do not match the declared binding."""


def _xdata_type(dut: Any):
    pin = dut.clock
    return type(pin)


def _xdata_direction_constants(dut: Any):
    # XData.In / XData.Out are class-level enum-like attributes on the native
    # SWIG class; taking them from the bound pin's class avoids importing the
    # generated xspcomm module through an uncertain import path.
    cls = _xdata_type(dut)
    return cls.In, cls.Out


class LsqWrapperPorts:
    """Single owner of LsqWrapper input/output port bundles.

    Construction fails fast if the compiled DUT differs from the declared
    schema, if a port has the wrong direction, or if ownership is ambiguous.
    """

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.channels = CHANNEL_PORTS
        self.channel_descriptions = CHANNEL_DESCRIPTIONS
        self.channel_index = CHANNEL_INDEX

        self._validate_native_pin_ownership()

        # The clock pin is owned by the single XCommClockBackend (via the
        # DUT's XClock).  It is still checked here for direction/identity and
        # remains part of the channel schema, but the input driver bundle
        # excludes it so full-shape writes never fight the clock backend.
        self.clock_pin = getattr(dut, INPUT_PORTS["clock"])
        self.drive_fields = {
            field: attr for field, attr in INPUT_PORTS.items() if field != "clock"
        }
        input_schema = {
            field: Field(attr) for field, attr in self.drive_fields.items()
        }
        output_schema = {
            field: Field(attr) for field, attr in OUTPUT_PORTS.items()
        }
        self.inputs = Bundle.bind(dut, input_schema, path="inputs")
        self.outputs = Bundle.bind(dut, output_schema, path="outputs")

        self._validate_bound_objects()
        self._validate_directions()
        self._validate_field_uniqueness()

        # Observed widths come from the bound native pins, never from a
        # hard-coded initialization premise.
        self.input_widths: dict[str, int] = {
            field: self._pin_width(getattr(dut, attr))
            for field, attr in INPUT_PORTS.items()
        }
        self.output_widths: dict[str, int] = {
            field: self._pin_width(getattr(dut, attr))
            for field, attr in OUTPUT_PORTS.items()
        }

        # Shadow of every driven input pin for deterministic full-shape writes.
        self._input_state: dict[str, int] = {field: 0 for field in self.drive_fields}
        self._initialise_inputs()

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def _validate_native_pin_ownership(self) -> None:
        xdata_cls = _xdata_type(self.dut)
        actual = {
            name: value
            for name, value in vars(self.dut).items()
            if isinstance(value, xdata_cls)
        }
        declared = set(ALL_PORT_ATTRS)
        actual_names = set(actual)
        missing_declared = sorted(declared - actual_names)
        unmapped_actual = sorted(actual_names - declared)
        if missing_declared:
            raise PortBindingError(
                f"DUT is missing {len(missing_declared)} declared port(s): "
                + ", ".join(missing_declared[:12])
            )
        if unmapped_actual:
            raise PortBindingError(
                f"Binding does not cover {len(unmapped_actual)} native port(s): "
                + ", ".join(unmapped_actual[:12])
            )
        if len(declared) != len(INPUT_PORTS) + len(OUTPUT_PORTS):
            raise PortBindingError(
                "Declared port count does not equal input + output schema size"
            )

    def _validate_bound_objects(self) -> None:
        if self.clock_pin is not getattr(self.dut, INPUT_PORTS["clock"]):
            raise PortBindingError("clock pin is not bound to the native clock pin")
        for field, attr in self.drive_fields.items():
            bound = getattr(self.inputs, field)
            native = getattr(self.dut, attr)
            if bound is not native:
                raise PortBindingError(
                    f"input field {field!r} is not bound to native pin {attr!r}"
                )
        for field, attr in OUTPUT_PORTS.items():
            bound = getattr(self.outputs, field)
            native = getattr(self.dut, attr)
            if bound is not native:
                raise PortBindingError(
                    f"output field {field!r} is not bound to native pin {attr!r}"
                )

    def _validate_directions(self) -> None:
        in_const, out_const = _xdata_direction_constants(self.dut)
        for field, attr in INPUT_PORTS.items():
            pin = getattr(self.dut, attr)
            if pin.mIOType != in_const:
                raise PortBindingError(
                    f"input field {field!r} resolves to non-input pin {attr!r} "
                    f"(mIOType={pin.mIOType!r}, expected {in_const!r})"
                )
        for field, attr in OUTPUT_PORTS.items():
            pin = getattr(self.dut, attr)
            if pin.mIOType != out_const:
                raise PortBindingError(
                    f"output field {field!r} resolves to non-output pin {attr!r} "
                    f"(mIOType={pin.mIOType!r}, expected {out_const!r})"
                )

    def _validate_field_uniqueness(self) -> None:
        overlap = set(INPUT_PORTS) & set(OUTPUT_PORTS)
        if overlap:
            raise PortBindingError(
                "field names overlap between inputs and outputs: "
                + ", ".join(sorted(overlap)[:12])
            )
        attr_owners: dict[str, str] = {}
        for field, attr in INPUT_PORTS.items():
            attr_owners[attr] = f"in:{field}"
        for field, attr in OUTPUT_PORTS.items():
            if attr in attr_owners:
                raise PortBindingError(
                    f"native pin {attr!r} owned by both {attr_owners[attr]} "
                    f"and out:{field}"
                )
            attr_owners[attr] = f"out:{field}"

    @staticmethod
    def _pin_width(pin: Any) -> int:
        """Actual bit width of a Picker XData port.

        Picker encodes 1-bit scalar ports as XData(0, ...) so mWidth is 0 for
        scalars while the sampled LogicValue has width 1.  Multi-bit ports
        record their bit count directly.
        """
        m_width = int(pin.mWidth)
        return m_width if m_width > 0 else 1

    def _initialise_inputs(self) -> None:
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.inputs.drive(self._input_state)

    # ------------------------------------------------------------------
    # Driving and sampling API
    # ------------------------------------------------------------------

    def drive_inputs(self, values: Mapping[str, int]) -> None:
        """Update named input fields and write the complete input bundle.

        Rejects unknown fields and output fields (no silent zero-fill and no
        driving of an output pin).
        """
        if not isinstance(values, Mapping):
            raise TypeError("drive_inputs expects a mapping of field -> int")
        if "clock" in values:
            raise PortBindingError(
                "clock pin is owned by the Execution clock backend; "
                "do not drive 'clock' through drive_inputs"
            )
        unknown = [key for key in values if key not in self.drive_fields]
        if unknown:
            out_fields = [key for key in unknown if key in OUTPUT_PORTS]
            if out_fields:
                raise PortBindingError(
                    "refusing to drive output field(s): " + ", ".join(out_fields[:12])
                )
            raise PortBindingError(
                "unknown input field(s): " + ", ".join(sorted(unknown)[:12])
            )
        for key, value in values.items():
            if not isinstance(value, int):
                raise TypeError(f"input {key!r} expects int value, got {type(value).__name__}")
            width = self.input_widths[key]
            limit = 1 << max(width, 1)
            if value < 0 or value >= limit:
                raise ValueError(
                    f"input {key!r} value {value!r} out of range for width {width}"
                )
            self._input_state[key] = value
        self.inputs.drive(self._input_state)

    def drive_channel(self, channel: str, values: Mapping[str, int]) -> None:
        """Drive only fields belonging to one named input channel."""
        if channel not in CHANNEL_INDEX:
            raise PortBindingError(f"unknown channel {channel!r}")
        allowed = set(CHANNEL_INDEX[channel][0])
        bad = [key for key in values if key not in allowed]
        if bad:
            raise PortBindingError(
                f"field(s) {bad[:8]} do not belong to input channel {channel!r}"
            )
        self.drive_inputs(values)

    def clear_channel(self, channel: str) -> None:
        """Drive every driver-owned input field of a channel back to zero."""
        if channel not in CHANNEL_INDEX:
            raise PortBindingError(f"unknown channel {channel!r}")
        fields = CHANNEL_INDEX[channel][0]
        self.drive_inputs({field: 0 for field in fields if field != "clock"})

    def input_value(self, field: str) -> int:
        """Return the current value last driven for an input field."""
        if field == "clock":
            raise PortBindingError(
                "clock pin is owned by the Execution clock backend"
            )
        if field not in self.drive_fields:
            raise PortBindingError(f"unknown input field {field!r}")
        return self._input_state[field]

    def sample_outputs(self):
        """Return one immutable snapshot of all output ports."""
        return self.outputs.sample()

    def sample_output_ints(self) -> dict[str, int]:
        """Return integer values for every output field in one snapshot."""
        snapshot = self.sample_outputs()
        return {
            field: snapshot[field].as_int()
            for field in OUTPUT_PORTS
        }

    def sample_channel_outputs(self, channel: str):
        """Return a snapshot restricted to one channel's output fields."""
        if channel not in CHANNEL_INDEX:
            raise PortBindingError(f"unknown channel {channel!r}")
        snapshot = self.sample_outputs()
        fields = CHANNEL_INDEX[channel][1]
        return {field: snapshot[field] for field in fields}

    def schema_summary(self) -> dict[str, Any]:
        """Small diagnostic summary used by environment self-checks."""
        return {
            "channels": len(CHANNEL_PORTS),
            "input_fields": len(INPUT_PORTS),
            "output_fields": len(OUTPUT_PORTS),
            "total_ports": len(ALL_PORT_ATTRS),
        }
