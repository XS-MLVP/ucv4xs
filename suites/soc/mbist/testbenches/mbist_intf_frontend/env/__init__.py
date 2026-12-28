"""Single owner for the MBIST controller and pipeline input pins."""
from toffee import Bundle, Execution, CombStable, XCommClockBackend

FORWARD = ("array", "all", "req", "writeen", "be", "addr", "indata", "readen", "addr_rd")
REVERSE = ("ack", "outdata")
INPUTS = {**{k: "mbist_" + k for k in FORWARD},
          **{k: "toPipeline_0_" + k for k in REVERSE}}
OUTPUTS = {**{k: "toPipeline_0_" + k for k in FORWARD},
           **{k: "mbist_" + k for k in REVERSE}}


class Ports:
    def __init__(self, dut):
        self.inputs = Bundle.bind(dut, INPUTS)
        self.outputs = Bundle.bind(dut, OUTPUTS)
        pins = [getattr(dut, p) for p in (*INPUTS.values(), *OUTPUTS.values())]
        if len(set(map(id, pins))) != 22:
            raise ValueError("duplicate MBIST port binding")
        self.widths = self.measure()
        for pin in self.inputs.values():
            pin.AsImmWrite()

    def measure(self):
        return tuple({k: sample[k].width for k in INPUTS}
                     for sample in (self.inputs.sample(), self.outputs.sample()))


class Frontend(Ports):
    def __init__(self, dut, check):
        from ..checker import Checker
        from ..coverage import OutputCoverage
        super().__init__(dut)
        self.dut = dut
        self.coverage = OutputCoverage()
        self.checker = Checker(check)
        self.offered = 0

    async def transfer(self, fields):
        """Drive one complete frame. No separate handshake exists here."""
        from ..transactions import transaction
        await self.exercise([transaction(fields)])
        return self.last_response

    @property
    def completed(self):
        """Return the number of completed frame comparisons."""
        return self.checker.completed

    async def exercise(self, vectors):
        from dataclasses import asdict
        from ..model import predict

        backend = XCommClockBackend(self.dut)
        start = self.offered
        try:
            async with Execution(backend):
                for vector in vectors:
                    expected = predict(vector)
                    drive = asdict(vector)
                    uid = self.offered
                    self.offered += 1
                    self.inputs.drive(drive)
                    await CombStable()
                    inputs, outputs = self.inputs.sample(), self.outputs.sample()
                    for snap, widths in zip((inputs, outputs), self.widths):
                        assert all(snap[k].width == widths[k] for k in widths)
                    assert {k: inputs[k].as_int() for k in INPUTS} == drive
                    actual = {k: outputs[k].as_int() for k in OUTPUTS}
                    self.last_response = (uid, actual.copy(), self.widths[1].copy())
                    self.coverage.sample(actual)
                    self.checker.compare(uid, expected, actual)
            assert self.offered > start
            assert self.checker.completed == self.offered
        finally:
            backend.close()
