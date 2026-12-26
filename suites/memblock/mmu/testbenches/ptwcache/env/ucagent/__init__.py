"""PtwCache test environment: port bindings, driving, monitoring and comparison."""

from toffee import Bundle, Field, Scoreboard, XCommClockBackend
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_execution

from suites.memblock.mmu.testbenches.ptwcache.transactions import Context, Refill, Request, Sfence, Wakeup

from .agent import PtwCacheAgent
from .bundle import (
    INPUT_CHANNELS,
    INPUT_PORTS,
    OUTPUT_CHANNELS,
    OUTPUT_PORTS,
    PORT_WIDTHS,
    TOTAL_PORTS,
    actual_port_widths,
    bind_channels,
    port_width_mismatches,
)


def _bind_inputs(dut, names):
    schema = {name: Field(name, width=PORT_WIDTHS[name]) for name in names}
    return Bundle.bind(dut, schema)


def _bind_outputs(dut, names):
    schema = {name: Field(name) for name in names}
    return Bundle.bind(dut, schema)


class PtwCacheEnv:
    """Own the port bindings for one registered PtwCache instance."""

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.check = ut_check
        self.inputs, self.outputs = bind_channels(dut)
        self.port_widths = self._sample_widths()
        self.width_mismatches = {
            name: (PORT_WIDTHS[name], self.port_widths[name])
            for name in sorted(PORT_WIDTHS)
            if self.port_widths[name] != PORT_WIDTHS[name]
        }
        self.scoreboard = Scoreboard("ptwcache-response")

        self.top = self.inputs["top"]
        self.req = self.inputs["req"]
        self.resp_ready = self.inputs["resp_ready"]
        self.refill = self.inputs["refill"]
        self.sfence = self.inputs["sfence"]
        self.csr = self.inputs["csr"]
        self.wakeup = self.inputs["wakeup"]
        self.d = self.inputs["d"]
        self.control = _bind_inputs(
            dut, ["reset", "io_csr_mPBMTE", "io_csr_hPBMTE"]
        )
        self.req_bits = _bind_inputs(
            dut, [name for name in INPUT_CHANNELS["req"] if name != "io_req_valid"]
        )
        self.wakeup_bits = _bind_inputs(
            dut,
            [
                name
                for name in INPUT_CHANNELS["wakeup"]
                if name != "io_bitmap_wakeup_valid"
            ],
        )
        self.resp_bits = _bind_outputs(
            dut,
            [name for name in OUTPUT_CHANNELS["resp"] if name != "io_resp_valid"],
        )
        self.idle_payloads = {
            channel: {name: 0 for name in names}
            for channel, names in INPUT_CHANNELS.items()
        }
        self.idle_payloads.pop("top")
        self.backend = None
        self.execution_cm = None
        self.execution = None
        self.agent = None

    def _sample_widths(self):
        widths = {}
        for bundle in self.inputs.values():
            snapshot = bundle.sample()
            for name in snapshot.keys():
                widths[name] = snapshot[name].width
        for bundle in self.outputs.values():
            snapshot = bundle.sample()
            for name in snapshot.keys():
                widths[name] = snapshot[name].width
        return widths

    def drive_idle(self):
        for channel, payload in self.idle_payloads.items():
            self.inputs[channel].drive(payload)

    def _prepare_pins(self):
        self.dut.InitClock("clock")
        for name in sorted(INPUT_PORTS):
            if name == "clock":
                continue
            getattr(self.dut, name).AsImmWrite()

    async def start(self):
        self._prepare_pins()
        self.agent = PtwCacheAgent(self)
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution_cm = ucagent_execution(
            self.backend,
            monitors=[self.agent.monitor.resp_monitor],
        )
        self.execution = await self.execution_cm.__aenter__()
        await self.agent.initialize()

    async def close(self):
        try:
            if self.execution is not None:
                await self.agent.driver.set_resp_ready(0)
                self.drive_idle()
        finally:
            if self.execution_cm is not None:
                await self.execution_cm.__aexit__(None, None, None)
                self.execution_cm = None
                self.execution = None
            if self.backend is not None:
                self.backend.close()
                self.backend = None

    async def reset(self, cycles=2):
        await self.agent.reset(cycles=cycles)

    async def issue_request(self, request):
        if not isinstance(request, Request):
            raise TypeError("issue_request expects a Request")
        return await self.agent.issue_request(request)

    async def wait_accepted(self, handle, timeout_cycles=50):
        return await self.agent.wait_accepted(
            handle, timeout_cycles=timeout_cycles
        )

    async def wait_response(self, handle, timeout_cycles=50):
        return await self.agent.wait_response(
            handle, timeout_cycles=timeout_cycles
        )

    async def send_request(self, request, timeout_cycles=50):
        if not isinstance(request, Request):
            raise TypeError("send_request expects a Request")
        return await self.agent.send_request(
            request, timeout_cycles=timeout_cycles
        )

    async def send_refill(self, refill):
        if not isinstance(refill, Refill):
            raise TypeError("send_refill expects a Refill")
        await self.agent.send_refill(refill)

    async def send_wakeup(self, wakeup):
        if not isinstance(wakeup, Wakeup):
            raise TypeError("send_wakeup expects a Wakeup")
        return await self.agent.send_wakeup(wakeup)

    async def apply_context(self, context):
        if not isinstance(context, Context):
            raise TypeError("apply_context expects a Context")
        await self.agent.apply_context(context)

    async def pulse_sfence(self, sfence):
        if not isinstance(sfence, Sfence):
            raise TypeError("pulse_sfence expects an Sfence")
        await self.agent.pulse_sfence(sfence)

    async def set_pbmt(self, machine_pbmte, hypervisor_pbmte):
        await self.agent.set_pbmt(machine_pbmte, hypervisor_pbmte)

    async def set_resp_ready(self, ready):
        await self.agent.set_resp_ready(ready)

    async def tick(self, cycles=1):
        await self.agent.tick(cycles=cycles)

    async def recv_response(self, timeout_cycles=50):
        return await self.agent.recv_response(timeout_cycles=timeout_cycles)

    async def finish(self, timeout_cycles=40, observe_cycles=2):
        return await self.agent.finish(
            timeout_cycles=timeout_cycles, observe_cycles=observe_cycles
        )

    @property
    def accepted_requests(self):
        return self.agent.accepted_requests

    @property
    def outstanding_count(self):
        return self.agent.outstanding_count if self.agent is not None else 0

    @property
    def completed_count(self):
        return self.agent.completed_count if self.agent is not None else 0

    @property
    def issued_count(self):
        return self.agent.issued_count if self.agent is not None else 0

    def spec_width(self, port_name):
        if port_name not in PORT_WIDTHS:
            raise KeyError(f"unknown port {port_name}")
        return PORT_WIDTHS[port_name]

    def compare_response(self, expected, actual):
        self.scoreboard.check(expected=expected, actual=actual)

    def check_response(self, check_id, expected, actual):
        if self.check is not None:
            self.check(check_id, expected=expected, actual=actual)
        else:
            self.compare_response(expected, actual)

    def input_channel(self, name):
        return self.inputs[name]

    def output_channel(self, name):
        return self.outputs[name]

    def sample_output(self, channel):
        return self.outputs[channel].sample()

    def check_port_widths(self, check_id="M-PORT-WIDTH"):
        expected = {name: PORT_WIDTHS[name] for name in sorted(PORT_WIDTHS)}
        actual = {name: self.port_widths[name] for name in sorted(PORT_WIDTHS)}
        if self.check is not None:
            self.check(check_id, expected=expected, actual=actual)
        else:
            self.scoreboard.check(expected=expected, actual=actual)
        return actual

    def port_inventory(self):
        return {
            "total": TOTAL_PORTS,
            "inputs": len(INPUT_PORTS),
            "outputs": len(OUTPUT_PORTS),
            "input_channels": {k: len(v) for k, v in INPUT_CHANNELS.items()},
            "output_channels": {k: len(v) for k, v in OUTPUT_CHANNELS.items()},
        }


__all__ = [
    "PtwCacheEnv",
    "INPUT_PORTS",
    "OUTPUT_PORTS",
    "PORT_WIDTHS",
    "TOTAL_PORTS",
]
