"""Environment package for IssueQueueAluI2fBrhNjmp."""

from toffee import Execution, XCommClockBackend

from .bundle import DutBundles, PORT_SCHEMAS, bind_dut
from .env import IssueQueueEnv

__all__ = [
    "DutBundles",
    "IssueQueueEnv",
    "OpenIssueQueueEnv",
    "PORT_SCHEMAS",
    "bind_dut",
]


class OpenIssueQueueEnv:
    """Own the Toffee backend/Execution and expose the real-DUT environment."""

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        if hasattr(dut, "InitClock"):
            dut.InitClock("clock")
        self.clock = dut.GetXClock()
        self.backend = XCommClockBackend(self.clock)
        self.execution = Execution(self.backend)
        self.env = IssueQueueEnv(dut, self.execution, ut_check)

    async def __aenter__(self):
        await self.execution.__aenter__()
        return self.env

    async def __aexit__(self, exc_type, exc, tb):
        try:
            return await self.execution.__aexit__(exc_type, exc, tb)
        finally:
            self.backend.close()
