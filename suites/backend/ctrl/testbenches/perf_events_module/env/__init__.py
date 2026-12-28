from toffee import Bundle


class Ports:
    """Picker owns clock. Only the CSR driver writes inputs."""

    def __init__(self, dut):
        names = ("clock", "reset", "w_wen", "w_wdata", "rdata")
        pins = [getattr(dut, name) for name in names]
        if len(set(map(id, pins))) != len(names):
            raise ValueError("CSR port alias")
        for pin, name in zip(pins, names):
            if (pin.mIOType == pin.Out) != (name == "rdata"):
                raise ValueError(f"Wrong direction for {name}")
        self.inputs = Bundle.bind(dut, {"reset": "reset", "wen": "w_wen", "data": "w_wdata"})
        self.outputs = Bundle.bind(dut, {"value": "rdata"})
        dut.InitClock("clock")


from toffee import CombStable, RisingEdge, Scoreboard
from suites.backend.ctrl.testbenches.perf_events_module.coverage import BusCoverage


class Environment:
    """One blocking transaction per edge with an extra asynchronous reset sample."""

    def __init__(self, dut):
        self.dut = dut
        self.bus = Ports(dut)
        self.coverage = BusCoverage()
        self.board = Scoreboard("csr")
        self.count = 0
        for pin in (dut.reset, dut.w_wen, dut.w_wdata):
            pin.AsImmWrite()

    def observe(self):
        snapshot = self.bus.outputs.sample()["value"]
        self.width = snapshot.width
        return snapshot.as_int()

    async def cycle(self, reset, wen, data, expected):
        from suites.backend.ctrl.testbenches.perf_events_module.transactions import Write
        Write(reset, wen, data)
        if type(expected) is not int or not 0 <= expected < 2**64:
            raise ValueError(expected)
        request = dict(reset=reset, wen=wen, data=data)
        self.bus.inputs.drive(request)
        if reset:
            await CombStable()
            self.board.check(expected=0, actual=self.observe())
        await RisingEdge(self.dut.clock)
        pins = self.bus.inputs.sample()
        actual = self.observe()
        seen = {key: pins[key].as_int() for key in request}
        self.board.check(expected=request, actual=seen)
        self.board.check(expected=expected, actual=actual)
        self.coverage.sample(**seen)
        self.count += 1
        return actual

    def finish(self, transactions):
        assert self.count == transactions + 1  # include fixture reset
        assert self.width == 64
