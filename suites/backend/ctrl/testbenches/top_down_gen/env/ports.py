"""The clock belongs to Execution. Only this input bundle drives data."""
from toffee import Bundle

INPUTS = {
    "int_valid": "io_intTopDown_uopsIssued",
    "integer": "io_intTopDown_uopsIssuedCnt",
    "no_store": "io_intTopDown_noStoreIssued",
    "fp_valid": "io_fpTopDown_uopsIssued",
    "floating": "io_fpTopDown_uopsIssuedCnt",
    "replay": "io_topDownInfo_replayAllocate",
    "sq": "io_topDownInfo_sqFull",
    "sb": "io_topDownInfo_sbFull",
    "l1": "io_topDownInfo_l1Miss",
    "l2": "io_topDownInfo_l2TopMiss_l2Miss",
    "l3": "io_topDownInfo_l2TopMiss_l3Miss",
}
OUTPUTS = {f"event{i}": f"io_perf_{i}_value" for i in range(6)}


class Ports:
    def __init__(self, dut):
        pins = [getattr(dut, name) for name in [*INPUTS.values(), *OUTPUTS.values(), "clock"]]
        if len(set(map(id, pins))) != len(pins):
            raise ValueError("Aliased DUT ports")
        self.inputs = Bundle.bind(dut, INPUTS)
        self.outputs = Bundle.bind(dut, OUTPUTS)
        self.widths = self.measure()
        for pin in self.inputs.values():
            pin.AsImmWrite()

    def measure(self):
        return tuple(bundle.sample()[key].width
                     for bundle in (self.inputs, self.outputs) for key in bundle.keys())

    def capture(self):
        snap = self.outputs.sample()
        assert tuple(snap[k].width for k in OUTPUTS) == self.widths[-6:]
        return tuple(snap[k].as_int() for k in OUTPUTS)
