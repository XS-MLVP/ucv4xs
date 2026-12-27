"""Physical bindings. Clock is exclusively owned by XClock."""
from toffee import Bundle


FIELDS = (
    "ctrl_fuType",
    "ctrl_fuOpType",
    "ctrl_rasAction",
    "ctrl_isRVC",
    "ctrl_ftqIdx_flag",
    "ctrl_ftqIdx_value",
    "ctrl_ftqOffset",
    "ctrl_predictInfo_target",
    "ctrl_predictInfo_predTaken",
    "data_src_0",
    "data_src_1",
    "data_imm",
    "data_pc",
    "data_nextPcOffset",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
)


class Ports:
    def __init__(self, dut):
        self.inputs = Bundle.bind(dut, {
            "valid": "io_in_valid", "reset": "reset",
            "flush": "io_isFlush", "fire": "io_rightOutFire",
            **{k: "io_in_bits_" + k for k in FIELDS},
        }, path="source")
        self.outputs = Bundle.bind(dut, {
            "valid": "io_out_valid",
            **{k: "io_out_bits_" + k for k in FIELDS},
        }, path="sink")


from toffee import Execution, XCommClockBackend, RisingEdge, FallingEdge, CombStable
from suites.backend.int_region.testbenches.connect_variant_1.transactions import Beat, Response
from suites.backend.int_region.testbenches.connect_variant_1.model import Slot
from suites.backend.int_region.testbenches.connect_variant_1.checker import compare
from suites.backend.int_region.testbenches.connect_variant_1.coverage import recorder


class Pipe:
    """One scripted driver and synchronous snapshot monitor for fixed latency."""

    def __init__(self, dut, check):
        self.dut = dut
        self.ports = Ports(dut)
        self.check = check
        self.record = recorder()
        self.slot = Slot()
        dut.InitClock("clock")
        for name in ("reset", "io_in_valid", "io_isFlush", "io_rightOutFire",
                     *("io_in_bits_" + k for k in FIELDS)):
            getattr(dut, name).AsImmWrite()

    def observe(self, key, event=None):
        snap = self.ports.outputs.sample()
        valid = snap["valid"].as_int()
        if event:
            self.record(*event, valid)
        data = tuple(snap[k].as_int() for k in FIELDS) if valid else ()
        response = Response(valid, data, tuple(snap[k].width for k in FIELDS))
        compare(self.check, key, self.slot.pending, valid, response.data)
        return response

    async def cycle(self, key, beat):
        occupied = bool(self.slot.pending)
        if beat.fire and not occupied:
            raise ValueError("retirement requires occupied slot")
        if occupied and beat.valid and not beat.fire and not beat.reset:
            raise ValueError("replacement requires retirement")
        values = dict(zip(FIELDS, beat.data, strict=True))
        values.update({k: int(getattr(beat, k)) for k in ("valid", "fire", "flush", "reset")})
        self.ports.inputs.drive(values)
        await CombStable()
        actual = self.ports.inputs.sample()
        assert {k: actual[k].as_int() for k in values} == values
        if beat.reset:
            self.slot.accept(beat)
        self.observe(key)
        await RisingEdge(self.dut.clock)
        if not beat.reset:
            self.slot.accept(beat)
        response = self.observe(key, (beat, occupied))
        await FallingEdge(self.dut.clock)
        return response

    async def run(self, key, script, *, start_low=False):
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                if start_low:
                    # Establish a low level before the first asynchronous assertion.
                    self.ports.inputs.drive(dict.fromkeys((*FIELDS, "reset", "valid", "fire", "flush"), 0))
                    await CombStable()
                    assert self.ports.inputs.sample()["reset"].as_int() == 0
                await self.cycle(key, Beat(reset=True))
                responses = [await self.cycle(key, beat) for beat in script]
                assert not self.slot.pending, "unretired item"
                for _ in range(2):
                    await self.cycle(key, Beat())
                return responses
        finally:
            backend.close()
