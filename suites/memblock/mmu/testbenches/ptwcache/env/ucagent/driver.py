"""Clock-phase input driver for PtwCache."""

from toffee import FallingEdge, RisingEdge, drive_ready_valid


class PtwCacheDriver:
    """Single owner of the PtwCache input channels."""

    def __init__(self, env):
        self.env = env
        self.dut = env.dut
        self.clock = env.dut.clock
        self.control_state = {
            "reset": 0,
            "io_csr_mPBMTE": 0,
            "io_csr_hPBMTE": 0,
        }

    async def initialize(self):
        await FallingEdge(self.clock)
        self.env.drive_idle()
        self.env.control.drive(self.control_state)

    async def reset(self, cycles=2):
        await FallingEdge(self.clock)
        self.env.drive_idle()
        self.control_state["reset"] = 1
        self.env.control.drive(self.control_state)
        for _ in range(cycles):
            await RisingEdge(self.clock)
        await FallingEdge(self.clock)
        self.control_state["reset"] = 0
        self.env.control.drive(self.control_state)
        await RisingEdge(self.clock)

    async def set_pbmt(self, machine_pbmte, hypervisor_pbmte):
        self.control_state["io_csr_mPBMTE"] = int(bool(machine_pbmte))
        self.control_state["io_csr_hPBMTE"] = int(bool(hypervisor_pbmte))
        await FallingEdge(self.clock)
        self.env.control.drive(self.control_state)

    async def set_resp_ready(self, ready):
        await FallingEdge(self.clock)
        self.env.resp_ready.drive({"io_resp_ready": int(bool(ready))})

    async def send_request(self, request):
        payload = request.bits_payload()
        return await drive_ready_valid(
            self.clock,
            self.dut.io_req_valid,
            self.dut.io_req_ready,
            lambda: self.env.req_bits.drive(payload),
            bits=self.env.req_bits,
        )

    async def abort_request(self):
        await FallingEdge(self.clock)
        self.env.req.drive(self.env.idle_payloads["req"])

    async def send_wakeup(self, wakeup):
        payload = wakeup.bits_payload()
        return await drive_ready_valid(
            self.clock,
            self.dut.io_bitmap_wakeup_valid,
            self.dut.io_bitmap_wakeup_ready,
            lambda: self.env.wakeup_bits.drive(payload),
            bits=self.env.wakeup_bits,
        )

    async def send_refill(self, refill):
        await FallingEdge(self.clock)
        self.env.refill.drive(refill.payload())
        await RisingEdge(self.clock)
        await FallingEdge(self.clock)
        self.env.refill.drive(self.env.idle_payloads["refill"])

    async def apply_context(self, context):
        await FallingEdge(self.clock)
        self.env.csr.drive(context.payload())

    async def pulse_sfence(self, sfence):
        await FallingEdge(self.clock)
        self.env.sfence.drive(sfence.payload())
        await RisingEdge(self.clock)
        await FallingEdge(self.clock)
        self.env.sfence.drive(self.env.idle_payloads["sfence"])

    async def tick(self, cycles=1):
        for _ in range(cycles):
            await RisingEdge(self.clock)
