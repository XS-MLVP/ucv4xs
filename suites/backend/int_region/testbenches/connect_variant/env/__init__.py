from toffee import Bundle, Execution, RisingEdge, XCommClockBackend


class Ports:
    def __init__(self, dut):
        fields = (
            "ctrl_fuType",
            "ctrl_fuOpType",
            "ctrl_rfWen",
            "ctrl_ftqIdx_flag",
            "ctrl_ftqIdx_value",
            "ctrl_ftqOffset",
            "data_src_0",
            "data_src_1",
            "data_imm",
            "data_pc",
            "data_nextPcOffset",
            "robIdx_flag",
            "robIdx_value",
            "robIdx_isFormer",
            "toRF_pdest",
        )
        inputs = dict(reset="reset", valid="io_in_valid", pop="io_rightOutFire",
                      flush="io_isFlush")
        outputs = dict(valid="io_out_valid")
        for field in fields:
            inputs[field] = "io_in_bits_" + field
            outputs[field] = "io_out_bits_" + field
        if set(inputs.values()) & set(outputs.values()):
            raise ValueError("multiple owners")
        for name in inputs.values():
            getattr(dut, name).AsImmWrite()
        self.inputs = Bundle.bind(dut, inputs)
        self.outputs = Bundle.bind(dut, outputs)
        self.fields = fields


from ..checker import compare
from ..coverage import PipeCoverage
from ..model import Slot
from ..transactions import Cycle, pattern


class Pipe:
    def __init__(self, dut):
        self.ports = Ports(dut)
        self.dut = dut
        self.model = Slot()
        self.cover = PipeCoverage()
        self.trace = []

    def snapshot(self):
        sample = self.ports.outputs.sample()
        if sample["valid"].as_int():
            return tuple(sample[key].as_int() for key in self.ports.fields)
        return None

    async def run(self, requests):
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                for request in requests:
                    await self.tick(request)
                self.finish()
                return tuple(self.trace)
        finally:
            backend.close()

    async def tick(self, request):
        before = self.snapshot()
        compare(self.model.head, before, self.model.cycle)
        bits = request.word if request.word is not None else pattern(request.noise)
        values = dict(zip(self.ports.fields, bits, strict=True))
        values.update(valid=int(request.word is not None), pop=int(request.pop),
                      reset=int(request.reset), flush=int(request.flush))
        self.ports.inputs.drive(values)
        await RisingEdge(self.dut.clock)
        driven = self.ports.inputs.sample()
        for key, value in values.items():
            assert driven[key].as_int() == value, key
        after = self.snapshot()
        self.cover.observe(request, before, after)
        self.model.advance(request)
        self.trace.append((self.model.head, after))
        compare(self.model.head, after, self.model.cycle)

    def finish(self):
        assert not self.model.queue, self.model.queue
        compare(None, self.snapshot(), self.model.cycle)
