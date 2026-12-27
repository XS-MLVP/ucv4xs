"""ResetGen pin ownership and stable-phase observation."""
from toffee import Bundle


class ResetPins:
    def __init__(self, dut):
        dut.InitClock("clock")
        self.clock = dut.clock
        self.inputs = Bundle.bind(dut, {
            "reset": "reset", "dft_mode": "dft_mode",
            "dft_lgc_rst_n": "dft_lgc_rst_n", "dft_scan_mode": "dft_scan_mode",
        })
        self.outputs = Bundle.bind(dut, {"o_reset": "o_reset"})
        pins = [self.clock, *self.inputs.values(), *self.outputs.values()]
        if len(set(map(id, pins))) != 6:
            raise ValueError("overlapping pin ownership")
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.width = self.outputs.sample()["o_reset"].width

    def read(self):
        value = self.outputs.sample()["o_reset"]
        assert value.width == self.width
        return value.as_int()


from toffee import CombStable, Execution, RisingEdge, XCommClockBackend
from ..model import ResetModel
from ..checker import compare, complete
from ..coverage import ResetCoverage


class ResetEnv:
    def __init__(self, dut, check):
        self.dut = dut
        self.pins = ResetPins(dut)
        self.check = check
        self.coverage = ResetCoverage()

    async def run(self, family, sequence):
        """Drive levels between edges. No handshake or queued responses."""
        from ..transactions import Levels
        if not sequence or family not in ("SELECT", "RELEASE", "SCAN"):
            raise ValueError("invalid reset transaction")
        for levels, before, after in sequence:
            if not isinstance(levels, Levels):
                raise TypeError("expected Levels")
        model = ResetModel()
        backend = XCommClockBackend(self.dut.GetXClock())
        samples = []
        try:
            async with Execution(backend):
                for cycle, (levels, before, after) in enumerate(sequence):
                    self.pins.inputs.drive(vars(levels))
                    await CombStable()
                    for edge, cell in enumerate((before, after)):
                        if edge:
                            await RisingEdge(self.pins.clock)
                        actual = self.pins.read()
                        expected = model.predict(levels, edge)
                        samples.append((cycle, edge, actual, self.pins.width))
                        if cell:
                            self.coverage.observe(family, actual)
                            compare(self.check, cell, expected, actual)
                        else:
                            assert actual == expected, samples[-1]
            complete(len(samples), len(sequence))
            return samples
        finally:
            backend.close()
