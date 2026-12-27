"""Bindings for the generated single-slot integer pipeline."""
from toffee import Bundle

WIDTHS = {
    "ctrl_fuType": 32, "ctrl_fuOpType": 12, "ctrl_rfWen": 1,
    "ctrl_fpWen": 1, "ctrl_fflagsWen": 1, "ctrl_frm": 3,
    "data_src_0": 64, "data_src_1": 64, "data_imm": 64,
    "robIdx_flag": 1, "robIdx_value": 8, "robIdx_isFormer": 1,
    "toRF_pdest": 8,
}


class Ports:
    def __init__(self, dut):
        self.inputs = Bundle.bind(dut, {
            "reset": "reset", "write": "io_in_valid", "pop": "io_rightOutFire",
            "flush": "io_isFlush", **{k: "io_in_bits_" + k for k in WIDTHS},
        })
        self.outputs = Bundle.bind(dut, {
            "valid": "io_out_valid", **{k: "io_out_bits_" + k for k in WIDTHS},
        })
        owned = {id(dut.clock)}
        for bundle, driving in ((self.inputs, True), (self.outputs, False)):
            for pin in bundle.values():
                if id(pin) in owned or not (pin.IsInIO() if driving else pin.IsOutIO()):
                    raise ValueError("duplicate binding or wrong direction")
                owned.add(id(pin))
                if driving:
                    pin.AsImmWrite()
        self.widths = tuple({k: v.width for k, v in b.sample().items()}
                            for b in (self.inputs, self.outputs))


from toffee import CombStable, Execution, FallingEdge, RisingEdge, XCommClockBackend
from suites.backend.int_region.testbenches.connect_variant_4.transactions import Beat, Response
from suites.backend.int_region.testbenches.connect_variant_4.model import Ledger
from suites.backend.int_region.testbenches.connect_variant_4.coverage import PipeCoverage
from suites.backend.int_region.testbenches.connect_variant_4.checker import compare


class PipeEnv:
    """Fixed latency, no ready pin. One coroutine drives and observes each beat."""

    def __init__(self, dut, check):
        self.dut = dut
        self.ports = Ports(dut)
        self.check = check
        self.coverage = PipeCoverage()

    @property
    def input_widths(self):
        """Return bound input widths for interface contract checks."""
        return tuple(self.ports.widths[0].values())

    def drive(self, beat):
        words = beat.payload or beat.noise or (0,) * len(WIDTHS)
        fields = dict(zip(WIDTHS, words, strict=True))
        for key, value in fields.items():
            if not 0 <= value < 1 << WIDTHS[key]:
                raise ValueError(key)
        fields.update(reset=int(beat.reset), write=int(bool(beat.payload)),
                      pop=int(beat.pop), flush=int(beat.flush))
        self.ports.inputs.drive(fields)
        return fields

    def observe(self):
        inputs = self.ports.inputs.sample()
        outputs = self.ports.outputs.sample()
        for sample, widths in zip((inputs, outputs), self.ports.widths):
            assert {k: v.width for k, v in sample.items()} == widths
        valid = outputs["valid"].as_int()
        data = tuple(outputs[k].as_int() for k in WIDTHS) if valid else ()
        return {k: v.as_int() for k, v in inputs.items()}, valid, data

    async def run(self, beats, *, delayed_reset=False):
        ledger = Ledger()
        backend = XCommClockBackend(self.dut.GetXClock())
        previous = None
        responses = []
        try:
            async with Execution(backend):
                if delayed_reset:
                    self.drive(Beat())
                    await CombStable()
                    assert self.ports.inputs.sample()["reset"].as_int() == 0
                for cycle, beat in enumerate((Beat(reset=True), *beats)):
                    if cycle:
                        await FallingEdge(self.dut.clock)
                    if beat.pop and not ledger.pending:
                        raise ValueError("empty consumption")
                    if ledger.pending and beat.payload and not (beat.pop or beat.flush or beat.reset):
                        raise ValueError("unconfirmed overwrite")
                    sent = self.drive(beat)
                    if beat.reset and cycle:
                        await CombStable()
                        seen, valid, _ = self.observe()
                        assert seen == sent
                        self.check("M-RESET-0", expected=0, actual=valid)
                    await RisingEdge(self.dut.clock)
                    seen, valid, data = self.observe()
                    assert seen == sent, (cycle, seen, sent)
                    occupied = bool(ledger.pending)
                    self.coverage.sample(occupied=occupied, valid=valid,
                                         **{k: seen[k] for k in ("reset", "flush", "pop", "write")})
                    expected = ledger.apply(beat)
                    event = ("RESET" if beat.reset else "FLUSH" if beat.flush else
                             "LOAD" if beat.payload else "POP" if beat.pop else "HOLD")
                    compare(self.check, event, expected, valid, data)
                    if event == "HOLD" and previous in ("POP", "RESET", "FLUSH"):
                        compare(self.check, previous, expected, valid, data, tail=True)
                    responses.append(Response(cycle, valid, data, tuple(
                        self.ports.widths[1][key] for key in WIDTHS)))
                    previous = event
                ledger.finish()
                assert previous == "HOLD", "provide a final idle observation"
                return responses
        finally:
            backend.close()
