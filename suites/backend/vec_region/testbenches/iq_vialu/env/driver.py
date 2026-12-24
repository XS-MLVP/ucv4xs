"""Single-cycle input driver for the IssueQueueVialu bundle.

``IssueQueueDriver`` is the only component that writes DUT input pins.  It owns
the claimed input fields through the bundle ownership registry, merges each
request over the protocol idle values, and advances the native clock through
the Toffee ``ClockCycles`` trigger.  The env never calls ``dut.Step`` once the
``Execution`` is active.

This Picker build samples Python writes at the DriveStable phase one clock
later than the write call, so the environment stages each request before the
matching ``ClockCycles`` wait and closes it with an idle request afterwards.
"""

from toffee import ClockCycles, SyncDriver


IDLE_OWNER = "io_driver"


class IssueQueueDriver(SyncDriver):
    def __init__(self, bundle, clock):
        self.bundle = bundle
        self.clock = clock
        self.input_names = tuple(
            name for name in bundle.input_names() if name != "clock"
        )
        signals = [bundle.bundle[name] for name in self.input_names]
        bundle.claims.claim(IDLE_OWNER, self.input_names)
        super().__init__(signals, name="issuequeuevialu.io")

    def apply(self, values):
        merged = {name: 0 for name in self.input_names}
        for name, value in values.items():
            if name not in merged:
                raise KeyError(f"{name} is not a declared DUT input")
            merged[name] = int(value)
        self.bundle.drive_inputs(IDLE_OWNER, merged)

    async def wait_cycles(self, cycles):
        return await ClockCycles(self.clock, cycles)

    async def _drive_one(self, request):
        self.apply(request)
        return await self.wait_cycles(1)


__all__ = ["IDLE_OWNER", "IssueQueueDriver"]
