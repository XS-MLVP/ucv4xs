from toffee import ClockCycles, CombStable, SyncDriver
from toffee.signals import sample_signal, signal_width

from .checker import check_outputs
from .coverage import checked_routes
from .model import Distribution
from .transactions import Child, Command, Observation, Returns, TARGETS


def child_ports(dut, index, target):
    if target.direct:
        prefix = f"toSRAM_{index - 15}_"
        fields = ("array", "ack", "selectedOH", "re", "we", "addr", "addr_rd", "wmask", "wdata")
        response = getattr(dut, prefix + "rdata")
    else:
        prefix = f"toNextPipeline_{index}_"
        fields = ("array", "req", "all", "readen", "writeen", "addr", "addr_rd", "be", "indata")
        response = getattr(dut, prefix + "outdata")
    pins = tuple(getattr(dut, prefix + field) for field in fields)
    widths = (target.array_bits, 1, 1, 1, 1, target.address_bits, target.address_bits,
              target.mask_bits, target.data_bits, target.data_bits)
    if tuple(map(signal_width, (*pins, response))) != widths:
        raise ValueError(f"unexpected child widths: {prefix}")
    return pins, response


def sample(pin):
    return sample_signal(pin).as_int()


class Driver(SyncDriver):
    def __init__(self, dut):
        self.dut = dut
        self.bus = (dut.mbist_array, dut.mbist_req, dut.mbist_all, dut.mbist_readen, dut.mbist_writeen,
                    dut.mbist_addr, dut.mbist_addr_rd, dut.mbist_be, dut.mbist_indata)
        self.acks = tuple(getattr(dut, f"toNextPipeline_{index}_ack") for index in range(15))
        self.children, self.responses = zip(*(child_ports(dut, index, target) for index, target in enumerate(TARGETS)))
        inputs = (dut.reset, *self.bus, *self.acks, *self.responses)
        for pin in inputs:
            pin.AsImmWrite()
        super().__init__(inputs, name="mbist_pipe_frontend.bus")

    def read(self):
        children = tuple(Child(*map(sample, pins)) for pins in self.children)
        return Observation(sample(self.dut.mbist_ack), sample(self.dut.mbist_outdata), children)

    async def _drive_one(self, transaction):
        command, returns, reset = transaction
        self.dut.reset.value = int(reset)
        values = (command.array, command.request, command.broadcast, command.read, command.write,
                  command.address, command.read_address, command.mask, command.data)
        for pin, value in zip(self.bus, values, strict=True):
            pin.value = int(value)
        for index, pin in enumerate(self.acks):
            pin.value = (returns.acknowledgements >> index) & 1
        for pin, value in zip(self.responses, returns.data, strict=True):
            pin.value = value
        await CombStable()
        self.before = self.read()
        return await ClockCycles(self.dut.clock, 1)


class Environment:
    def __init__(self, driver: Driver):
        self._driver = driver
        self._model = Distribution()
        self._coverage = checked_routes()

    async def reset(self):
        self._model.reset_controls()
        await self._cycle(Command(), Returns(), True)

    async def cycle(self, command: Command, returns: Returns = Returns()):
        return await self._cycle(command, returns, False)

    async def _cycle(self, command, returns, reset):
        await self._driver.send((command, returns, reset))
        check_outputs(self._model.observe(returns), self._driver.before, "before")
        if not reset:
            self._model.advance(command, returns)
        result = self._driver.read()
        check_outputs(self._model.observe(returns), result, "after")
        if command.request and not command.broadcast and command.array < 246 and command.read != command.write:
            mode = "read" if command.read else "write"
            self._coverage.sample({"route": f"{mode}_{command.array}"})
        return result

    def require_all_routes(self):
        self._coverage.assert_coverage(100)
