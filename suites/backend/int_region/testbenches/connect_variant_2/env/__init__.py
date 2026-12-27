"""Physical bindings for the integer pipe."""
from toffee import Bundle

WIDTHS = dict(ctrl_fuType=32, ctrl_fuOpType=12, ctrl_rfWen=1,
              data_src_0=64, data_src_1=64, robIdx_flag=1,
              robIdx_value=8, robIdx_isFormer=1, toRF_pdest=8)


class PipePorts:
    def __init__(self, dut):
        self.inputs = Bundle.bind(dut, {
            "reset": "reset", "fire": "io_rightOutFire", "flush": "io_isFlush",
            "valid": "io_in_valid", **{k: "io_in_bits_" + k for k in WIDTHS}})
        self.outputs = Bundle.bind(dut, {
            "valid": "io_out_valid", **{k: "io_out_bits_" + k for k in WIDTHS}})
        pins = [*self.inputs.values(), *self.outputs.values(), dut.clock]
        if len(set(map(id, pins))) != len(pins):
            raise ValueError("aliased pipe pins")
        for pin in self.inputs.values():
            pin.AsImmWrite()

    def widths(self):
        return tuple({k: value.width for k, value in bus.sample().items()}
                     for bus in (self.inputs, self.outputs))


from toffee import CombStable, Execution, ClockCycles, XCommClockBackend
from ..checker import Ledger


class PipeEnv(PipePorts):
    """Single fixed-latency driver and snapshot monitor, including async reset."""

    def __init__(self, dut, coverage, check):
        super().__init__(dut)
        self.dut = dut
        self.coverage = coverage
        self.check = check
        self.bound = self.widths()

    def observe(self):
        snap = self.outputs.sample()
        assert {k: v.width for k, v in snap.items()} == self.bound[1]
        valid = snap["valid"].as_int()
        return (valid,) + (tuple(snap[k].as_int() for k in WIDTHS) if valid else ())

    async def run(self, beats, target):
        ledger = Ledger()
        seen = set()
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                for uid, beat in enumerate(beats):
                    prior = self.observe()
                    data = beat.data or beat.noise or (0,) * len(WIDTHS)
                    pins = dict(zip(WIDTHS, data, strict=True))
                    if any(not 0 <= pins[k] < 1 << n for k, n in WIDTHS.items()):
                        raise ValueError("payload overflow")
                    pins.update(reset=int(beat.reset), fire=int(beat.fire),
                                flush=int(beat.flush), valid=int(beat.data is not None))
                    self.inputs.drive(pins)
                    await CombStable()
                    sent = self.inputs.sample()
                    assert {k: v.as_int() for k, v in sent.items()} == pins, uid
                    if beat.reset:
                        assert self.observe() == (0,), uid
                    else:
                        assert self.observe() == prior, uid
                    event = ledger.advance(uid, beat)
                    seen.add(event)
                    await ClockCycles(self.dut.clock, 1)
                    await CombStable()
                    actual = self.observe()
                    self.coverage.sample(prior=prior[0], reset=beat.reset,
                                         flush=beat.flush, fire=beat.fire,
                                         offered=pins["valid"], valid=actual[0])

                    def compare(field, **values):
                        if event == target:
                            self.check(f"M-{event}-{field}", **values)
                        else:
                            assert values["expected"] == values["actual"], (uid, event, field, values)

                    ledger.compare(actual, compare)
                assert target in seen and not ledger.pending, (target, ledger.pending)
                self.check(f"M-{target}-E", expected=0, actual=self.observe()[0])
                return ledger.closed
        finally:
            backend.close()

    async def transfer(self, payload):
        """Offer once, verify registered response, consume and check silence."""
        from ..transactions import Beat
        return await self.run([Beat(payload), Beat(fire=True), Beat()], "LOAD")
