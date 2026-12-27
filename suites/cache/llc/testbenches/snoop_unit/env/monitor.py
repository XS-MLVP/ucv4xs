"""Immutable all-channel snapshot monitor for SnoopUnit.

One cycle sample must contain every input and output pin captured at the same
pre-rising-edge point.  ``SnoopUnitMonitor.capture()`` is synchronous so the
single environment consumer can read the snapshot once and feed both coverage
and the comparator without a second queue consumer.
"""

from __future__ import annotations

from .bundle import INPUT_WIDTHS, OUTPUT_WIDTHS, SnoopUnitBundles
from .transactions import CycleSnapshot, OutputSnapshot, SnoopUnitEnvironmentError


class SnoopUnitMonitor:
    """Capture every visible SnoopUnit channel into one immutable cycle snapshot."""

    def __init__(self, bundles: SnoopUnitBundles):
        self.bundles = bundles

    def capture(self) -> CycleSnapshot:
        input_value = self.bundles.inputs.sample()
        output_value = self.bundles.outputs.sample()

        inputs: dict[str, int] = {}
        input_widths: dict[str, int] = {}
        for name in INPUT_WIDTHS:
            if name == "clock":
                continue
            word = input_value[name]
            actual_width = word.width
            if actual_width != INPUT_WIDTHS[name]:
                raise SnoopUnitEnvironmentError(
                    f"input pin {name!r} sampled width {actual_width}, "
                    f"spec expects {INPUT_WIDTHS[name]}"
                )
            input_widths[name] = actual_width
            inputs[name] = word.as_int()

        output_widths: dict[str, int] = {}
        for name in OUTPUT_WIDTHS:
            word = output_value[name]
            actual_width = word.width
            if actual_width != OUTPUT_WIDTHS[name]:
                raise SnoopUnitEnvironmentError(
                    f"output pin {name!r} sampled width {actual_width}, "
                    f"spec expects {OUTPUT_WIDTHS[name]}"
                )
            output_widths[name] = actual_width

        outputs = OutputSnapshot.from_bundle_value(
            output_value, expected_widths=OUTPUT_WIDTHS
        )
        clock_word = input_value["clock"]
        return CycleSnapshot(
            inputs=inputs,
            outputs=outputs,
            input_widths=input_widths,
            output_widths=output_widths,
            clock=clock_word.as_int(),
            clock_width=clock_word.width,
        )


__all__ = ["SnoopUnitMonitor"]
