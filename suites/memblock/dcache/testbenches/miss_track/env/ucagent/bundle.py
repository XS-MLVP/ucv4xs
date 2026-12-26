"""Port binding for the real MissTrack native DUT.

All public input/output pins are mapped once through Toffee Bundle.bind and the
actual readable widths are checked against the registered specification widths.
"""
from __future__ import annotations

from toffee import Bundle

from suites.memblock.dcache.testbenches.miss_track.transactions.ucagent import CycleRequest, CycleOutput, LaneOutput


INPUT_PINS = {
    "reset": "reset",
    "io_loads_0_s0_valid": "io_loads_0_s0_valid",
    "io_loads_0_s0_vaddr": "io_loads_0_s0_vaddr",
    "io_loads_0_s2_valid": "io_loads_0_s2_valid",
    "io_loads_0_s2_bits_vaddr": "io_loads_0_s2_bits_vaddr",
    "io_loads_0_s2_bits_way": "io_loads_0_s2_bits_way",
    "io_loads_1_s0_valid": "io_loads_1_s0_valid",
    "io_loads_1_s0_vaddr": "io_loads_1_s0_vaddr",
    "io_loads_1_s2_valid": "io_loads_1_s2_valid",
    "io_loads_1_s2_bits_vaddr": "io_loads_1_s2_bits_vaddr",
    "io_loads_1_s2_bits_way": "io_loads_1_s2_bits_way",
    "io_loads_2_s0_valid": "io_loads_2_s0_valid",
    "io_loads_2_s0_vaddr": "io_loads_2_s0_vaddr",
    "io_loads_2_s2_valid": "io_loads_2_s2_valid",
    "io_loads_2_s2_bits_vaddr": "io_loads_2_s2_bits_vaddr",
    "io_loads_2_s2_bits_way": "io_loads_2_s2_bits_way",
    "io_install_valid": "io_install_valid",
    "io_install_bits_vaddr": "io_install_bits_vaddr",
    "io_install_bits_way": "io_install_bits_way",
    "io_invalidate_valid": "io_invalidate_valid",
    "io_invalidate_bits_idx": "io_invalidate_bits_idx",
    "io_invalidate_bits_way": "io_invalidate_bits_way",
    "io_clear": "io_clear",
}

OUTPUT_PINS = {
    "io_spec_0": "io_spec_0",
    "io_spec_1": "io_spec_1",
    "io_spec_2": "io_spec_2",
}

INPUT_WIDTHS = {
    "reset": 1,
    **{f"io_loads_{lane}_s0_valid": 1 for lane in range(3)},
    **{f"io_loads_{lane}_s0_vaddr": 50 for lane in range(3)},
    **{f"io_loads_{lane}_s2_valid": 1 for lane in range(3)},
    **{f"io_loads_{lane}_s2_bits_vaddr": 50 for lane in range(3)},
    **{f"io_loads_{lane}_s2_bits_way": 4 for lane in range(3)},
    "io_install_valid": 1,
    "io_install_bits_vaddr": 50,
    "io_install_bits_way": 4,
    "io_invalidate_valid": 1,
    "io_invalidate_bits_idx": 8,
    "io_invalidate_bits_way": 4,
    "io_clear": 1,
}

OUTPUT_WIDTHS = {"io_spec_0": 1, "io_spec_1": 1, "io_spec_2": 1}


class MissTrackBundle:
    """Bind and validate all public MissTrack ports once per DUT instance."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.inputs = Bundle.bind(dut, INPUT_PINS)
        self.outputs = Bundle.bind(dut, OUTPUT_PINS)
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.input_widths = {}
        input_snap = self.inputs.sample()
        for name, expected in INPUT_WIDTHS.items():
            actual = input_snap[name].width
            if actual != expected:
                raise ValueError(f"input {name} width {actual} != spec width {expected}")
            self.input_widths[name] = actual
        self.output_widths = {}
        output_snap = self.outputs.sample()
        for name, expected in OUTPUT_WIDTHS.items():
            actual = output_snap[name].width
            if actual != expected:
                raise ValueError(f"output {name} width {actual} != spec width {expected}")
            self.output_widths[name] = actual

    @staticmethod
    def request_values(request: CycleRequest) -> dict:
        values = {
            "reset": 0,
            "io_install_valid": int(request.install.valid),
            "io_install_bits_vaddr": request.install.vaddr,
            "io_install_bits_way": request.install.way,
            "io_invalidate_valid": int(request.invalidate.valid),
            "io_invalidate_bits_idx": request.invalidate.idx,
            "io_invalidate_bits_way": request.invalidate.way,
            "io_clear": int(request.clear),
        }
        for lane, lane_input in enumerate(request.lanes):
            values[f"io_loads_{lane}_s0_valid"] = int(lane_input.s0_valid)
            values[f"io_loads_{lane}_s0_vaddr"] = lane_input.s0_vaddr
            values[f"io_loads_{lane}_s2_valid"] = int(lane_input.s2_valid)
            values[f"io_loads_{lane}_s2_bits_vaddr"] = lane_input.s2_vaddr
            values[f"io_loads_{lane}_s2_bits_way"] = lane_input.s2_way
        return values

    def drive(self, request: CycleRequest, *, reset: bool = False) -> None:
        values = self.request_values(request)
        values["reset"] = int(reset)
        self.inputs.drive(values)

    def sample(self, cycle: int = 0) -> CycleOutput:
        snap = self.outputs.sample()
        lanes = tuple(
            LaneOutput(lane=lane, io_spec=snap[f"io_spec_{lane}"].as_int())
            for lane in range(3)
        )
        return CycleOutput(lanes=lanes, cycle=cycle)
