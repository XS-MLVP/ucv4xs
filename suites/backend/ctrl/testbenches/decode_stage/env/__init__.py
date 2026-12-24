"""Environment binding for the real CtrlBlock/DecodeStage DUT.

The environment owns one Toffee ``Execution`` with a single clock backend, the
unique interface drivers, the per-edge monitor and the independent protocol
checker.  Tests interact only through the transaction API exposed here.
"""

from toffee import XCommClockBackend

from .agent import AgentError, DecodeResponse, DecodeStageAgent, MopAcceptance
from .checker import CheckerMismatch, CheckerReport, DecodeChecker
from .monitor import DecodeSnapshot
from .transactions import (
    SCALAR_NOP_INSTR,
    ControlState,
    CsrConfig,
    MopIdentity,
    MopRequest,
    StallReasons,
    make_csr_config,
    make_mop_request,
)


class DecodeStageEnv:
    """Transaction-level facade around one real DecodeStage DUT instance."""

    def __init__(self, dut, *, coverage: bool = True) -> None:
        self.dut = dut
        self.agent = DecodeStageAgent(dut)
        self.backend = XCommClockBackend(dut.GetXClock())
        self.execution = self.agent.build_execution(self.backend, coverage=coverage)

    async def __aenter__(self) -> "DecodeStageEnv":
        await self.execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.execution.__aexit__(exc_type, exc, traceback)

    @property
    def checker(self) -> DecodeChecker:
        return self.agent.checker

    @property
    def bundles(self):
        return self.agent.bundles

    async def reset(self, cycles: int = 2):
        return await self.agent.reset(cycles)

    async def offer(self, channel: int, request: MopRequest, *, timeout_cycles: int = 64):
        return await self.agent.offer(channel, request, timeout_cycles=timeout_cycles)

    async def cycle(self, cycles: int = 1):
        return await self.agent.cycle(cycles)

    async def receive_uop(self, slot: int, *, timeout_cycles: int = 32):
        return await self.agent.receive_uop(slot, timeout_cycles=timeout_cycles)

    async def receive_response(self, slot: int, *, timeout_cycles: int = 32):
        return await self.agent.receive_response(slot, timeout_cycles=timeout_cycles)

    async def set_control(self, state: ControlState):
        return await self.agent.set_control(state)

    async def set_csr(self, config: CsrConfig):
        return await self.agent.set_csr(config)

    async def set_stall(self, reasons: StallReasons):
        return await self.agent.set_stall(reasons)

    async def set_rename_ready(self, mask: int):
        return await self.agent.set_rename_ready(mask)

    async def set_rename_ready_bit(self, slot: int, value: int):
        return await self.agent.set_rename_ready_bit(slot, value)

    async def finish(self, *, observe_cycles: int = 0) -> CheckerReport:
        return await self.agent.finish(observe_cycles=observe_cycles)
