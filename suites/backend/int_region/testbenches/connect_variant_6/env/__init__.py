"""Pin ownership for the integer pipeline."""
from toffee import Bundle

WIDTHS = {
    "ctrl_fuType": 32,
    "ctrl_fuOpType": 12,
    "ctrl_rfWen": 1,
    "ctrl_vlWen": 1,
    "data_src_0": 64,
    "data_src_1": 64,
    "data_vl": 8,
    "data_imm": 64,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "toRF_pdest": 8,
    "toRF_pdestVl": 5,
}


class Ports:
    def __init__(self, dut):
        inputs = dict(reset="reset", valid="io_in_valid", fire="io_rightOutFire",
                      flush="io_isFlush")
        outputs = dict(valid="io_out_valid")
        for field in WIDTHS:
            inputs[field] = "io_in_bits_" + field
            outputs[field] = "io_out_bits_" + field
        self.inputs = Bundle.bind(dut, inputs)
        self.outputs = Bundle.bind(dut, outputs)
        pins = [dut.clock, *self.inputs.values(), *self.outputs.values()]
        if len(set(map(id, pins))) != len(pins):
            raise ValueError("aliased pins")
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.widths = {key: value.width for key, value in self.outputs.sample().items()}

    def snapshot(self):
        values = self.outputs.sample()
        assert self.widths == {k: v.width for k, v in values.items()}
        valid = values["valid"].as_int()
        return valid, tuple(values[k].as_int() for k in WIDTHS) if valid else ()


from toffee import Execution, XCommClockBackend, FallingEdge, RisingEdge, CombStable
from ..checker import Ledger, compare
from ..coverage import PipeCoverage
from ..transactions import Cycle


class PipeEnv:
    """Single owner of both phase snapshots for this ready-less interface."""
    def __init__(self, dut):
        self.dut = dut
        self.ports = Ports(dut)
        self.coverage = PipeCoverage()

    @property
    def data_widths(self):
        """Return output payload widths in contract order."""
        return tuple(value for key, value in self.ports.widths.items() if key != "valid")

    async def drive(self, beat):
        data = beat.payload or beat.noise or (0,) * len(WIDTHS)
        values = dict(zip(WIDTHS, data, strict=True))
        for key, value in values.items():
            if not 0 <= value < 2 ** WIDTHS[key]:
                raise ValueError(key)
        values.update(valid=int(bool(beat.payload)), reset=beat.reset,
                      fire=beat.fire, flush=beat.flush)
        self.ports.inputs.drive(values)
        await CombStable()
        actual = self.ports.inputs.sample()
        assert all(actual[k].as_int() == v for k, v in values.items())

    async def run(self, beats, *, cold_start=False):
        ledger = Ledger()
        history = []
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                if cold_start:
                    # No architectural observation before the first reset.
                    await self.drive(Cycle())
                await self.drive(Cycle(reset=1))
                await RisingEdge(self.dut.clock)
                compare((0, ()), self.ports.snapshot(), "init")
                for uid, beat in enumerate(beats):
                    await FallingEdge(self.dut.clock)
                    before = self.ports.snapshot()
                    compare(ledger.snapshot(), before, uid)
                    await self.drive(beat)
                    early = self.ports.snapshot()
                    compare((0, ()) if beat.reset else ledger.snapshot(), early, uid)
                    await RisingEdge(self.dut.clock)
                    after = self.ports.snapshot()
                    self.coverage.sample(before=before[0], incoming=int(bool(beat.payload)),
                                         fire=beat.fire, reset=beat.reset,
                                         flush=beat.flush, after=after[0])
                    ledger.apply(uid, beat)
                    compare(ledger.snapshot(), after, uid)
                    history.append((before, early, after))
                assert not ledger.pending, ledger.pending
                return history
        finally:
            backend.close()
