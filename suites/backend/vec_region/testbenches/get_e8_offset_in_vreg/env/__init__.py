from toffee import Bundle, Scoreboard


class Ports:
    def __init__(self, dut):
        self.dut = dut
        self.inputs = Bundle.bind(dut, {"mask": "in_eewOH", "index": "in_idx"})
        self.outputs = Bundle.bind(dut, {"offset": "out_offset"})


from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.coverage import Coverage
from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.checker import Checker


class Environment:
    def __init__(self, dut):
        self.ports = Ports(dut)
        self.coverage = Coverage()
        self.checker = Checker(Scoreboard("offset"))

    def evaluate(self, request, expected=None):
        ports = self.ports
        ports.inputs.drive(dict(mask=request.mask, index=request.index))
        ports.dut.Step(1)
        inputs = ports.inputs.sample()
        output = ports.outputs.sample()["offset"]
        self.output_width = output.width
        observed = (inputs["mask"].as_int(), inputs["index"].as_int(), output.as_int())
        self.coverage.observe(*observed)
        self.checker.compare(request, observed, expected)
        return observed[2]
