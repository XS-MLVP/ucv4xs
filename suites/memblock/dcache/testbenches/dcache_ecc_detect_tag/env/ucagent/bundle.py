"""Port binding for DCacheEccDetect_160.

The DUT is combinational and exposes every semantic field directly on its
top-level ports.  Spec widths are kept separate from the observed widths so a
truncated build cannot silently shrink the verification contract.
"""

from toffee import Bundle

SPEC_INPUT_WIDTHS = {
    "io_encoded": 43,
    "io_valid": 1,
}

SPEC_OUTPUT_WIDTHS = {
    "io_errorMask": 36,
    "io_correctable": 1,
    "io_uncorrectable": 1,
}

SPEC_WIDTHS = {**SPEC_INPUT_WIDTHS, **SPEC_OUTPUT_WIDTHS}


class EccDetectBundle:
    """Bind the input and output channels of the registered DUT once."""

    def __init__(self, dut):
        self.dut = dut
        self.inputs = Bundle.bind(
            dut,
            {
                "io_encoded": "io_encoded",
                "io_valid": "io_valid",
            },
        )
        self.outputs = Bundle(
            io_errorMask=dut.io_errorMask,
            io_correctable=dut.io_correctable,
            io_uncorrectable=dut.io_uncorrectable,
        )
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.observed_widths = self._read_widths()

    def _read_widths(self):
        input_snapshot = self.inputs.sample()
        output_snapshot = self.outputs.sample()
        return {
            "io_encoded": input_snapshot["io_encoded"].width,
            "io_valid": input_snapshot["io_valid"].width,
            "io_errorMask": output_snapshot["io_errorMask"].width,
            "io_correctable": output_snapshot["io_correctable"].width,
            "io_uncorrectable": output_snapshot["io_uncorrectable"].width,
        }

    def width_mismatches(self):
        return {
            name: (self.observed_widths[name], width)
            for name, width in SPEC_WIDTHS.items()
            if self.observed_widths.get(name) != width
        }

    def assert_spec_widths(self):
        mismatches = self.width_mismatches()
        if mismatches:
            raise AssertionError(
                "DUT port width mismatch (actual, spec): "
                + ", ".join(
                    f"{name}={actual}/{expected}"
                    for name, (actual, expected) in sorted(mismatches.items())
                )
            )

    def drive(self, encoded, valid):
        if type(encoded) is not int or not 0 <= encoded < (1 << SPEC_WIDTHS["io_encoded"]):
            raise ValueError(f"invalid io_encoded: {encoded!r}")
        if type(valid) is not int or not 0 <= valid < (1 << SPEC_WIDTHS["io_valid"]):
            raise ValueError(f"invalid io_valid: {valid!r}")
        self.inputs.drive({"io_encoded": encoded, "io_valid": valid})

    def sample(self):
        snapshot = self.outputs.sample()
        return {
            "io_errorMask": snapshot["io_errorMask"].as_int(),
            "io_correctable": snapshot["io_correctable"].as_int(),
            "io_uncorrectable": snapshot["io_uncorrectable"].as_int(),
        }
