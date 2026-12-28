from toffee import Execution, CombStable, XCommClockBackend
from ..transactions import Request, Snapshot
from ..coverage import MappingCoverage
from ..checker import compare
from ..model import predict
from toffee import Bundle

INPUTS = {"nf": "in_nf", "oh": "in_eewOH"}
OUTPUTS = {f"{edge}{i}": f"out_idxRangeVec_{i}_{edge}"
           for i in range(8) for edge in ("from", "until")}


class Ports:
    def __init__(self, dut):
        self.inputs = Bundle.bind(dut, INPUTS)
        self.outputs = Bundle.bind(dut, OUTPUTS)


class Environment:
    def __init__(self, dut, ut_check):
        self.check = ut_check
        self.dut = dut
        self.ports = Ports(dut)
        self.coverage = MappingCoverage()

    def sample(self):
        pins = self.ports.inputs.sample()
        out = self.ports.outputs.sample()
        ranges = tuple((out[f"from{i}"].as_int(), out[f"until{i}"].as_int())
                       for i in range(8))
        return Snapshot(pins["nf"].as_int(), pins["oh"].as_int(), ranges,
                        tuple(out[key].width for key in OUTPUTS))

    async def run(self, action):
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                for name in INPUTS.values():
                    getattr(self.dut, name).AsImmWrite()
                return await action(self)
        finally:
            backend.close()

    async def evaluate(self, nf, oh, *, pressure=False):
        req = Request(nf, oh)
        if pressure != (oh not in (1, 2, 4, 8)):
            raise ValueError(req)
        self.ports.inputs.drive({"nf": nf, "oh": oh})
        await CombStable()
        actual = self.sample()
        if pressure:
            assert (actual.nf, actual.oh) == (nf, oh)
        else:
            self.coverage.observe(actual)
            expected = predict(req)
            for j, cell in enumerate(("M-FROM", "M-UNTIL")):
                self.check(cell, expected=tuple(x[j] for x in expected),
                           actual=tuple(x[j] for x in actual.ranges))
            compare(req, actual, expected)
        return actual
