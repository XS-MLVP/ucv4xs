from toffee import Bundle, Field

from suites.memblock.dcache.testbenches.dcache_ecc_detect.transactions.ucagent import (
    SPEC_INPUT_WIDTHS,
    SPEC_OUTPUT_WIDTHS,
    EccResponse,
)


INPUT_WIDTHS = dict(SPEC_INPUT_WIDTHS)
OUTPUT_WIDTHS = dict(SPEC_OUTPUT_WIDTHS)


class PortBundle:
    def __init__(self, dut):
        self.inputs = Bundle.bind(
            dut,
            {
                "encoded": Field("io_encoded", width=INPUT_WIDTHS["encoded"]),
                "valid": Field("io_valid", width=INPUT_WIDTHS["valid"]),
            },
        )
        self.outputs = Bundle.bind(
            dut,
            {
                "error_mask": Field("io_errorMask", width=OUTPUT_WIDTHS["error_mask"]),
                "correctable": Field("io_correctable", width=OUTPUT_WIDTHS["correctable"]),
                "uncorrectable": Field(
                    "io_uncorrectable", width=OUTPUT_WIDTHS["uncorrectable"]
                ),
            },
        )
        for pin in self.inputs.values():
            pin.AsImmWrite()

    def sample_outputs(self):
        snapshot = self.outputs.sample()
        widths = (
            snapshot["error_mask"].width,
            snapshot["correctable"].width,
            snapshot["uncorrectable"].width,
        )
        expected_widths = (
            OUTPUT_WIDTHS["error_mask"],
            OUTPUT_WIDTHS["correctable"],
            OUTPUT_WIDTHS["uncorrectable"],
        )
        if widths != expected_widths:
            raise AssertionError(
                f"output widths {widths} do not match specification {expected_widths}"
            )
        return EccResponse(
            error_mask=snapshot["error_mask"].as_int(),
            correctable=snapshot["correctable"].as_int(),
            uncorrectable=snapshot["uncorrectable"].as_int(),
            widths=widths,
        )
