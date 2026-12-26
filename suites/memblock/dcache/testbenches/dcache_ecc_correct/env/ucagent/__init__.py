
from toffee import Bundle, ClockCycles, CombStable

from suites.memblock.dcache.testbenches.dcache_ecc_correct.coverage.ucagent import (
    sample_data_xor,
    sample_tag_correct,
    sample_tag_hold,
    sample_tag_reset,
)
from suites.memblock.dcache.testbenches.dcache_ecc_correct.model.ucagent import DCacheEccCorrectModel


TAG_LANES = 4
DATA_LANES = 32
TAG_WIDTH = 36
DATA_WIDTH = 16


def _input_schema():
    schema = {
        "reset": "reset",
        "io_tagEnable": "io_tagEnable",
    }
    for i in range(TAG_LANES):
        schema[f"tag_{i}"] = f"io_tag_{i}"
        schema[f"tag_mask_{i}"] = f"io_tagErrorMask_{i}"
    for i in range(DATA_LANES):
        schema[f"data_{i}"] = f"io_data_{i}"
        schema[f"data_mask_{i}"] = f"io_dataErrorMask_{i}"
    return schema


def _output_schema():
    schema = {}
    for i in range(TAG_LANES):
        schema[f"corrected_tag_{i}"] = f"io_correctedTag_{i}"
    for i in range(DATA_LANES):
        schema[f"corrected_data_{i}"] = f"io_correctedData_{i}"
    return schema


def classify_mask(mask, width):
    full = (1 << width) - 1
    half = (1 << (width // 2)) - 1
    alt_even = int("01" * (width // 2), 2)
    alt_odd = full ^ alt_even
    if mask == 0:
        return "zero"
    if mask == full:
        return "all_ones"
    if mask == 1:
        return "single_bit_lsb"
    if mask == (1 << (width - 1)):
        return "single_bit_msb"
    if mask in (alt_even, alt_odd):
        return "alternating"
    if mask == half:
        return "half"
    return "random_other"


def _validate_lanes(values, width, name):
    if len(values) != (TAG_LANES if width == TAG_WIDTH else DATA_LANES):
        raise ValueError(f"{name} lane count mismatch")
    limit = 1 << width
    for value in values:
        if type(value) is not int or not 0 <= value < limit:
            raise ValueError(f"invalid {name} value: {value!r}")


class DCacheEccCorrectEnv:
    def __init__(self, dut, ut_check):
        self.dut = dut
        self.ut_check = ut_check
        self.model = DCacheEccCorrectModel()
        self.clock = dut.clock
        self.clock_bundle = Bundle.bind(dut, {"clock": "clock"})
        self.inputs = Bundle.bind(dut, _input_schema())
        self.outputs = Bundle.bind(dut, _output_schema())
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.dut.InitClock("clock")
        self._values = {key: 0 for key in _input_schema()}
        self._drive()

    def _drive(self):
        self.inputs.drive(self._values)

    def _set_data(self, data, data_masks):
        _validate_lanes(data, DATA_WIDTH, "data")
        _validate_lanes(data_masks, DATA_WIDTH, "data_mask")
        for i in range(DATA_LANES):
            self._values[f"data_{i}"] = data[i]
            self._values[f"data_mask_{i}"] = data_masks[i]

    def _set_tags(self, tags, tag_masks):
        _validate_lanes(tags, TAG_WIDTH, "tag")
        _validate_lanes(tag_masks, TAG_WIDTH, "tag_mask")
        for i in range(TAG_LANES):
            self._values[f"tag_{i}"] = tags[i]
            self._values[f"tag_mask_{i}"] = tag_masks[i]

    def _snapshot(self):
        return self.outputs.sample()

    def _actual_tags(self, snap=None):
        snap = snap or self._snapshot()
        return [snap[f"corrected_tag_{i}"].as_int() for i in range(TAG_LANES)]

    def _actual_data(self, snap=None):
        snap = snap or self._snapshot()
        return [snap[f"corrected_data_{i}"].as_int() for i in range(DATA_LANES)]

    def port_widths(self):
        snap = self._snapshot()
        tag_widths = tuple(
            snap[f"corrected_tag_{i}"].width for i in range(TAG_LANES)
        )
        data_widths = tuple(
            snap[f"corrected_data_{i}"].width for i in range(DATA_LANES)
        )
        return tag_widths, data_widths

    async def reset(self):
        self._values["reset"] = 1
        self._values["io_tagEnable"] = 0
        self._drive()
        self.model.reset()
        await CombStable()
        self._values["reset"] = 0
        self._drive()
        await CombStable()
        await ClockCycles(self.clock, 1)
        await CombStable()

    async def check_data_xor(
        self,
        matrix_id,
        data,
        data_masks,
        *,
        reset=0,
        tag_enable=0,
        tags=None,
        tag_masks=None,
    ):
        self._values["reset"] = reset
        self._values["io_tagEnable"] = tag_enable
        if reset:
            self.model.reset()
        self._set_data(data, data_masks)
        if tags is not None:
            self._set_tags(tags, tag_masks if tag_masks is not None else [0] * TAG_LANES)
        self._drive()
        await CombStable()
        snap = self._snapshot()
        actual = self._actual_data(snap)
        expected = self.model.expected_data(data, data_masks)
        control = (
            "reset_high"
            if reset
            else ("reset_low_tag_enabled" if tag_enable else "reset_low_tag_disabled")
        )
        for lane in range(DATA_LANES):
            sample_data_xor(classify_mask(data_masks[lane], DATA_WIDTH), control, lane)
        self.ut_check(matrix_id, expected=expected, actual=actual)
        return actual

    async def capture_only(self, tags, tag_masks):
        self._values["reset"] = 0
        self._values["io_tagEnable"] = 1
        self._set_tags(tags, tag_masks)
        self._drive()
        await ClockCycles(self.clock, 1)
        await CombStable()
        self.model.capture(tags, tag_masks)

    async def check_tag_capture(self, matrix_id, tags, tag_masks, *, phase):
        self._values["reset"] = 0
        self._values["io_tagEnable"] = 1
        self._set_tags(tags, tag_masks)
        self._drive()
        await ClockCycles(self.clock, 1)
        await CombStable()
        self.model.capture(tags, tag_masks)
        snap = self._snapshot()
        actual = self._actual_tags(snap)
        expected = self.model.expected_tags()
        for lane in range(TAG_LANES):
            sample_tag_correct(
                phase, classify_mask(tag_masks[lane], TAG_WIDTH), lane
            )
        self.ut_check(matrix_id, expected=expected, actual=actual)
        return actual

    async def check_tag_hold(
        self, matrix_id, new_tags, new_tag_masks, *, edges, input_changed
    ):
        self._values["reset"] = 0
        self._values["io_tagEnable"] = 0
        if input_changed:
            self._set_tags(new_tags, new_tag_masks)
        self._drive()
        await CombStable()
        before = self._actual_tags()
        await ClockCycles(self.clock, edges)
        await CombStable()
        after = self._actual_tags()
        expected = self.model.expected_tags()
        hold_key = "one_edge" if edges == 1 else "multi_edge"
        change_key = "changed" if input_changed else "unchanged"
        for lane in range(TAG_LANES):
            sample_tag_hold(hold_key, change_key, lane)
        self.ut_check(
            matrix_id,
            expected=(expected, expected),
            actual=(before, after),
        )
        return after

    async def check_tag_reset_sequence(
        self,
        matrix_id_async,
        matrix_id_deassert,
        matrix_id_recover,
        new_tags,
        new_tag_masks,
    ):
        self._values["reset"] = 1
        self._drive()
        self.model.reset()
        await CombStable()
        actual_async = self._actual_tags()
        expected_zero = self.model.expected_tags()
        for lane in range(TAG_LANES):
            sample_tag_reset("async_before_edge", lane)
        self.ut_check(matrix_id_async, expected=expected_zero, actual=actual_async)

        self._values["reset"] = 0
        self._values["io_tagEnable"] = 0
        self._drive()
        await ClockCycles(self.clock, 1)
        await CombStable()
        actual_deassert = self._actual_tags()
        for lane in range(TAG_LANES):
            sample_tag_reset("deassert_hold", lane)
        self.ut_check(
            matrix_id_deassert,
            expected=self.model.expected_tags(),
            actual=actual_deassert,
        )

        self._values["io_tagEnable"] = 1
        self._set_tags(new_tags, new_tag_masks)
        self._drive()
        await ClockCycles(self.clock, 1)
        await CombStable()
        self.model.capture(new_tags, new_tag_masks)
        actual_recover = self._actual_tags()
        for lane in range(TAG_LANES):
            sample_tag_reset("recover_capture", lane)
        self.ut_check(
            matrix_id_recover,
            expected=self.model.expected_tags(),
            actual=actual_recover,
        )
        return actual_async, actual_deassert, actual_recover


    async def read_data(self, data, data_masks, *, reset=0, tag_enable=0):
        self._values["reset"] = reset
        self._values["io_tagEnable"] = tag_enable
        if reset:
            self.model.reset()
        self._set_data(data, data_masks)
        self._drive()
        await CombStable()
        return self._actual_data()

    async def read_tag_capture(self, tags, tag_masks):
        self._values["reset"] = 0
        self._values["io_tagEnable"] = 1
        self._set_tags(tags, tag_masks)
        self._drive()
        await ClockCycles(self.clock, 1)
        await CombStable()
        self.model.capture(tags, tag_masks)
        return self._actual_tags()
