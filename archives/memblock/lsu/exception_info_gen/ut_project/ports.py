"""Actual port schema, direction/ownership validation and Bundle binding.

Port facts are from the generated SV top (ExceptionInfoGen.sv:46-192) and the
compiled Picker wrapper.  No independent ExceptionInfoGen behavior document was
supplied at task start (derive mode), so the pruned-bit and constant-connection
facts remain structural observations (inferred/open).
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bundle

REQUEST_PORT_COUNT = 8

EXPORTED_EXCEPTION_VEC_BITS: dict[int, tuple[int, ...]] = {
    0: (23, 21, 19, 15, 13, 7, 6, 5, 4, 3),
    1: (23, 21, 19, 15, 13, 7, 6, 5, 4, 3),
    2: (23, 21, 19, 15, 13, 7, 6, 5, 4, 3),
    3: (23, 19, 15, 7, 6, 3),
    4: (23, 19, 15, 7, 6, 3),
    5: (19, 7),
    6: (23, 21, 19, 15, 13, 7, 6, 5, 4, 3),
    7: (23, 21, 19, 15, 13, 7, 6, 5, 4, 3),
}

PORT_CONSTANT_FIELDS: dict[int, dict[str, int]] = {
    0: {},
    1: {},
    2: {},
    3: {},
    4: {},
    5: {"vaNeedExt": 1, "gpaddr": 0, "isForVSnonLeafPTE": 0},
    6: {"vaNeedExt": 1},
    7: {"vaNeedExt": 0, "isHyper": 0},
}

OPTIONAL_REQUEST_FIELDS: dict[str, int] = {
    "vaNeedExt": 1,
    "isHyper": 1,
    "gpaddr": 64,
    "isForVSnonLeafPTE": 1,
}

OUTPUT_SPEC_WIDTHS: dict[str, int] = {
    "vaddr": 64,
    "gpaddr": 64,
    "isForVSnonLeafPTE": 1,
}

OUTPUT_PORT_NAMES: dict[str, str] = {
    "vaddr": "io_exceptionInfo_vaddr",
    "gpaddr": "io_exceptionInfo_gpaddr",
    "isForVSnonLeafPTE": "io_exceptionInfo_isForVSnonLeafPTE",
}

TOP_LEVEL_INPUT_NAMES: dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_redirect_valid": 1,
    "io_redirect_bits_level": 1,
    "io_redirect_bits_robIdx_flag": 1,
    "io_redirect_bits_robIdx_value": 8,
    "io_redirect_bits_robIdx_isFormer": 1,
    "io_fromCsr_satp_mode": 4,
    "io_fromCsr_vsatp_mode": 4,
    "io_fromCsr_hgatp_mode": 4,
    "io_fromCsr_priv_virt": 1,
    "io_fromCsr_priv_dmode": 2,
}


def pin_width(pin: Any) -> int:
    """Readable width of an XData pin (Picker encodes 1-bit scalar as width 0)."""
    width = None
    for attr in ("W", "mWidth"):
        value = getattr(pin, attr, None)
        if callable(value):
            try:
                value = value()
            except Exception:
                value = None
        if value is not None:
            try:
                width = int(value)
                break
            except Exception:
                continue
    if width is None:
        raise TypeError(f"cannot read width from pin {pin!r}")
    return 1 if width == 0 else width


def _is_xdata_pin(obj: Any) -> bool:
    return (
        hasattr(obj, "mIOType")
        and hasattr(obj, "IsInIO")
        and hasattr(obj, "IsOutIO")
        and hasattr(obj, "BindNativeData")
    )


def discover_actual_pins(dut: Any) -> dict[str, Any]:
    pins: dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        obj = getattr(dut, name, None)
        if _is_xdata_pin(obj):
            pins[name] = obj
    return pins


def _check_direction(name: str, pin: Any, expected: str) -> None:
    is_in = bool(pin.IsInIO())
    is_out = bool(pin.IsOutIO())
    is_bi = bool(pin.IsBiIO()) if hasattr(pin, "IsBiIO") else False
    if is_bi or (is_in and is_out):
        raise ValueError(f"port {name} has bidirectional ownership (drive conflict)")
    if expected == "in" and not is_in:
        raise ValueError(f"port {name} must be an input, got in={is_in} out={is_out}")
    if expected == "out" and not is_out:
        raise ValueError(f"port {name} must be an output, got in={is_in} out={is_out}")


def _require_pin(pins: Mapping[str, Any], name: str, direction: str, width: int | None = None) -> Any:
    if name not in pins:
        raise ValueError(f"required DUT port {name} is missing from the compiled wrapper")
    pin = pins[name]
    _check_direction(name, pin, direction)
    if width is not None:
        actual = pin_width(pin)
        if actual != width:
            raise ValueError(f"port {name} width {actual} != required {width}")
    return pin


def _request_port_actual_fields(port: int, pins: Mapping[str, Any]) -> dict[str, str]:
    prefix = f"io_req_{port}_"
    fields: dict[str, str] = {}
    for name in sorted(pins):
        if name.startswith(prefix):
            fields[name[len(prefix):]] = name
    return fields


def _build_request_schema(port: int, pins: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    actual = _request_port_actual_fields(port, pins)
    required = {
        "valid": 1,
        "bits_robIdx_flag": 1,
        "bits_robIdx_value": 8,
        "bits_robIdx_isFormer": 1,
        "bits_vaddr": 64,
    }
    for field_name, width in required.items():
        if field_name not in actual:
            raise ValueError(f"io_req_{port} missing required exported field {field_name}")
        _require_pin(pins, actual[field_name], "in", width)

    actual_exc_bits: dict[int, str] = {}
    for field_name, pin_name in actual.items():
        if field_name.startswith("bits_exceptionVec_"):
            bit_text = field_name[len("bits_exceptionVec_"):]
            if not bit_text.isdigit():
                raise ValueError(f"unexpected exceptionVec port name {pin_name}")
            bit = int(bit_text)
            if not 0 <= bit <= 23:
                raise ValueError(f"exceptionVec bit out of range in {pin_name}")
            _require_pin(pins, pin_name, "in", 1)
            actual_exc_bits[bit] = pin_name
    missing_documented = [b for b in EXPORTED_EXCEPTION_VEC_BITS[port] if b not in actual_exc_bits]
    if missing_documented:
        raise ValueError(
            f"io_req_{port} missing documented exported exceptionVec bits {missing_documented}"
        )

    bits_schema: dict[str, Any] = {
        "robIdx": {
            "flag": actual["bits_robIdx_flag"],
            "value": actual["bits_robIdx_value"],
            "isFormer": actual["bits_robIdx_isFormer"],
        },
        "exceptionVec": {f"b{b}": p for b, p in sorted(actual_exc_bits.items())},
        "vaddr": actual["bits_vaddr"],
    }
    exported_optional: dict[str, str] = {}
    for field_name, width in OPTIONAL_REQUEST_FIELDS.items():
        actual_field = f"bits_{field_name}"
        if actual_field in actual:
            pin_name = actual[actual_field]
            _require_pin(pins, pin_name, "in", width)
            bits_schema[field_name] = pin_name
            exported_optional[field_name] = pin_name
        elif field_name not in PORT_CONSTANT_FIELDS[port]:
            raise ValueError(
                f"io_req_{port} missing exported field {field_name} and no documented constant exists"
            )

    known = set(required) | {f"bits_exceptionVec_{b}" for b in actual_exc_bits} | {
        f"bits_{name}" for name in OPTIONAL_REQUEST_FIELDS
    }
    unknown = sorted(set(actual) - known)
    if unknown:
        raise ValueError(f"io_req_{port} has unexpected exported fields {unknown}")

    schema = {"valid": actual["valid"], "bits": bits_schema}
    meta = {
        "exceptionVec_bits": tuple(sorted(actual_exc_bits)),
        "exported_optional_fields": exported_optional,
        "constant_fields": dict(PORT_CONSTANT_FIELDS[port]),
    }
    return schema, meta


class ExceptionInfoGenPorts:
    """Validated actual-port binding for one DUT instance."""

    def __init__(self, dut: Any):
        self.dut = dut
        self.actual_pins = discover_actual_pins(dut)
        if not self.actual_pins:
            raise ValueError("no XData ports discovered on DUT wrapper")

        for name, width in TOP_LEVEL_INPUT_NAMES.items():
            _require_pin(self.actual_pins, name, "in", width)
        for name in OUTPUT_PORT_NAMES.values():
            _require_pin(self.actual_pins, name, "out")

        self.clock = self.actual_pins["clock"]

        input_schema: dict[str, Any] = {
            "reset": "reset",
            "redirect": {
                "valid": "io_redirect_valid",
                "level": "io_redirect_bits_level",
                "robIdx": {
                    "flag": "io_redirect_bits_robIdx_flag",
                    "value": "io_redirect_bits_robIdx_value",
                    "isFormer": "io_redirect_bits_robIdx_isFormer",
                },
            },
            "csr": {
                "satp_mode": "io_fromCsr_satp_mode",
                "vsatp_mode": "io_fromCsr_vsatp_mode",
                "hgatp_mode": "io_fromCsr_hgatp_mode",
                "priv_virt": "io_fromCsr_priv_virt",
                "priv_dmode": "io_fromCsr_priv_dmode",
            },
            "req": {},
        }
        self.request_meta: dict[int, dict[str, Any]] = {}
        for port in range(REQUEST_PORT_COUNT):
            schema, meta = _build_request_schema(port, self.actual_pins)
            input_schema["req"][f"req_{port}"] = schema
            self.request_meta[port] = meta

        self.output_schema: dict[str, str] = dict(OUTPUT_PORT_NAMES)

        bound_names: list[str] = []
        self._collect_schema_names(input_schema, bound_names)
        bound_names.extend(self.output_schema.values())
        bound_names.append("clock")
        if len(bound_names) != len(set(bound_names)):
            raise ValueError("duplicate port ownership detected in binding schema")
        missing = [name for name in bound_names if name not in self.actual_pins]
        if missing:
            raise ValueError(f"binding references missing DUT ports: {missing}")
        unbound = sorted(set(self.actual_pins) - set(bound_names))
        if unbound:
            raise ValueError(f"DUT has unbound ports not covered by the binding: {unbound}")

        self.input_pin_names = [n for n in bound_names if n not in self.output_schema.values()]
        self.drive_pin_names = [n for n in self.input_pin_names if n != "clock"]
        self.output_pin_names = list(self.output_schema.values())
        self.input_schema = input_schema
        self.output_schema = dict(self.output_schema)

        self.actual_output_widths = {
            field: pin_width(self.actual_pins[pin_name])
            for field, pin_name in self.output_schema.items()
        }

    @staticmethod
    def _collect_schema_names(schema: Any, out: list[str]) -> None:
        if isinstance(schema, Mapping):
            for value in schema.values():
                ExceptionInfoGenPorts._collect_schema_names(value, out)
        elif isinstance(schema, str):
            out.append(schema)
        else:
            raise TypeError(f"unsupported binding schema entry {schema!r}")

    def width_mismatches(self) -> dict[str, tuple[int, int]]:
        return {
            field: (OUTPUT_SPEC_WIDTHS[field], self.actual_output_widths[field])
            for field in OUTPUT_SPEC_WIDTHS
            if self.actual_output_widths[field] != OUTPUT_SPEC_WIDTHS[field]
        }

    def bind_info(self) -> dict[str, Any]:
        return {
            "input_pins": tuple(self.input_pin_names),
            "drive_pins": tuple(self.drive_pin_names),
            "output_pins": tuple(self.output_pin_names),
            "output_widths": dict(self.actual_output_widths),
            "output_spec_widths": dict(OUTPUT_SPEC_WIDTHS),
            "width_mismatches": self.width_mismatches(),
            "request_meta": self.request_meta,
        }


def build_bindings(dut: Any) -> ExceptionInfoGenPorts:
    return ExceptionInfoGenPorts(dut)


__all__ = [
    "REQUEST_PORT_COUNT",
    "EXPORTED_EXCEPTION_VEC_BITS",
    "PORT_CONSTANT_FIELDS",
    "OPTIONAL_REQUEST_FIELDS",
    "OUTPUT_SPEC_WIDTHS",
    "OUTPUT_PORT_NAMES",
    "TOP_LEVEL_INPUT_NAMES",
    "ExceptionInfoGenPorts",
    "build_bindings",
    "discover_actual_pins",
    "pin_width",
]
