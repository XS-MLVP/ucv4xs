"""Whole-channel output snapshot monitor for IssueQueueAluMul."""

from dataclasses import dataclass

from toffee import RisingEdge


@dataclass(frozen=True)
class IssueQueueMonitor:
    """Capture all output channels at the same stable phase."""

    dut: object
    outputs: object

    def sample(self) -> dict[str, int]:
        snapshot = self.outputs.sample()
        return {name: value.as_int(strict=True) for name, value in snapshot.items()}

    async def wait_rising(self) -> None:
        await RisingEdge(self.dut.clock)
