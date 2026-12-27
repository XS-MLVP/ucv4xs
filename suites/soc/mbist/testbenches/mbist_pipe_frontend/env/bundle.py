"""Pin bindings and immutable snapshots for the generated MbistPipeFrontend DUT."""

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bundle

PIPELINE_COUNT = 15
SRAM_COUNT = 16
CLOCK_FIELD = "clock"


class PortBindingError(RuntimeError):
    """Raised when the generated DUT no longer has the required port surface."""


RESET_SCHEMA = {"reset": "reset"}
REQUEST_SCHEMA = {
    "mbist_array": "mbist_array",
    "mbist_all": "mbist_all",
    "mbist_req": "mbist_req",
    "mbist_writeen": "mbist_writeen",
    "mbist_be": "mbist_be",
    "mbist_addr": "mbist_addr",
    "mbist_indata": "mbist_indata",
    "mbist_readen": "mbist_readen",
    "mbist_addr_rd": "mbist_addr_rd",
}


def _make_downstream_input_schema() -> dict[str, str]:
    schema: dict[str, str] = {}
    for index in range(PIPELINE_COUNT):
        prefix = f"toNextPipeline_{index}"
        schema[f"pipeline_{index}_ack"] = f"{prefix}_ack"
        schema[f"pipeline_{index}_outdata"] = f"{prefix}_outdata"
    for index in range(SRAM_COUNT):
        prefix = f"toSRAM_{index}"
        schema[f"sram_{index}_rdata"] = f"{prefix}_rdata"
    return schema


DOWNSTREAM_INPUT_SCHEMA = _make_downstream_input_schema()
INPUT_SCHEMA = RESET_SCHEMA | REQUEST_SCHEMA | DOWNSTREAM_INPUT_SCHEMA


def _make_output_schema() -> dict[str, str]:
    schema = {
        "mbist_ack": "mbist_ack",
        "mbist_outdata": "mbist_outdata",
    }
    pipeline_fields = (
        "array",
        "all",
        "req",
        "writeen",
        "be",
        "addr",
        "indata",
        "readen",
        "addr_rd",
    )
    for index in range(PIPELINE_COUNT):
        prefix = f"toNextPipeline_{index}"
        for field in pipeline_fields:
            schema[f"pipeline_{index}_{field}"] = f"{prefix}_{field}"
    sram_fields = (
        "addr",
        "addr_rd",
        "wdata",
        "wmask",
        "re",
        "we",
        "ack",
        "selectedOH",
        "array",
    )
    for index in range(SRAM_COUNT):
        prefix = f"toSRAM_{index}"
        for field in sram_fields:
            schema[f"sram_{index}_{field}"] = f"{prefix}_{field}"
    return schema


OUTPUT_SCHEMA = _make_output_schema()


@dataclass(frozen=True)
class PinSnapshot:
    """One immutable rising-edge snapshot of all driven and observed pins."""

    cycle: int
    inputs: Mapping[str, int]
    outputs: Mapping[str, int]


def _read_pin(dut: Any, field: str, physical_name: str):
    try:
        return getattr(dut, physical_name)
    except AttributeError as exc:
        raise PortBindingError(
            f"generated DUT is missing required port {physical_name!r} for field {field!r}"
        ) from exc


def _validate_direction(field: str, physical_name: str, pin: Any, expected_input: bool) -> None:
    if not hasattr(pin, "IsInIO") or not hasattr(pin, "IsOutIO"):
        raise PortBindingError(
            f"port {physical_name!r} for {field!r} does not expose XData direction metadata"
        )
    actual_input = bool(pin.IsInIO())
    actual_output = bool(pin.IsOutIO())
    if expected_input and not actual_input:
        raise PortBindingError(
            f"port {physical_name!r} for input field {field!r} is not an input"
        )
    if not expected_input and not actual_output:
        raise PortBindingError(
            f"port {physical_name!r} for output field {field!r} is not an output"
        )


@dataclass(frozen=True)
class PortBinding:
    """Bundles plus measured port metadata for one native DUT instance."""

    inputs: Bundle
    reset_inputs: Bundle
    request_inputs: Bundle
    downstream_inputs: Bundle
    outputs: Bundle
    input_widths: Mapping[str, int]
    output_widths: Mapping[str, int]
    clock_pin: Any
    clock_width: int

    @classmethod
    def from_dut(cls, dut: Any) -> "PortBinding":
        clock_pin = _read_pin(dut, CLOCK_FIELD, CLOCK_FIELD)
        _validate_direction(CLOCK_FIELD, CLOCK_FIELD, clock_pin, expected_input=True)
        measured_clock_width = int(clock_pin.W())
        if measured_clock_width not in (0, 1):
            raise PortBindingError(
                f"clock {CLOCK_FIELD!r} reports {measured_clock_width} bits; "
                "expected Picker's clock handle or a one-bit input"
            )
        # Picker's generated wrapper attaches clock(0) to XClock, which owns
        # the actual one-bit pulse train. Keep the physical measurement out of
        # the transaction contract while rejecting any real multi-bit clock.
        clock_width = 1

        input_widths: dict[str, int] = {}
        output_widths: dict[str, int] = {}
        for field, physical_name in INPUT_SCHEMA.items():
            pin = _read_pin(dut, field, physical_name)
            _validate_direction(field, physical_name, pin, expected_input=True)
            # Picker represents scalar XData as W()==0 rather than W()==1.
            input_widths[field] = max(1, int(pin.W()))
        for field, physical_name in OUTPUT_SCHEMA.items():
            pin = _read_pin(dut, field, physical_name)
            _validate_direction(field, physical_name, pin, expected_input=False)
            output_widths[field] = max(1, int(pin.W()))

        inputs = Bundle.bind(dut, INPUT_SCHEMA, path="mbistpipefrontend.inputs")
        reset_inputs = Bundle.bind(
            dut, RESET_SCHEMA, path="mbistpipefrontend.reset_inputs"
        )
        request_inputs = Bundle.bind(
            dut, REQUEST_SCHEMA, path="mbistpipefrontend.request_inputs"
        )
        downstream_inputs = Bundle.bind(
            dut,
            DOWNSTREAM_INPUT_SCHEMA,
            path="mbistpipefrontend.downstream_inputs",
        )
        outputs = Bundle.bind(dut, OUTPUT_SCHEMA, path="mbistpipefrontend.outputs")
        return cls(
            inputs=inputs,
            reset_inputs=reset_inputs,
            request_inputs=request_inputs,
            downstream_inputs=downstream_inputs,
            outputs=outputs,
            input_widths=input_widths,
            output_widths=output_widths,
            clock_pin=clock_pin,
            clock_width=clock_width,
        )

    def sample(self, cycle: int) -> PinSnapshot:
        """Capture all bundles together and reject any X/Z output silently read as an int."""
        input_snapshot = self.inputs.sample()
        output_snapshot = self.outputs.sample()
        inputs = {
            key: int(input_snapshot[key].as_int(strict=True))
            for key in INPUT_SCHEMA
        }
        outputs = {
            key: int(output_snapshot[key].as_int(strict=True))
            for key in OUTPUT_SCHEMA
        }
        return PinSnapshot(cycle=cycle, inputs=inputs, outputs=outputs)

    def width_metadata(self) -> dict[str, dict[str, int]]:
        """Return measured widths separately from contract-level semantic widths."""
        return {
            "clock": {CLOCK_FIELD: self.clock_width},
            "inputs": dict(self.input_widths),
            "outputs": dict(self.output_widths),
        }
