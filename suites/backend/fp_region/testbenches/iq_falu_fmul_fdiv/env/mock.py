"""Upstream dispatcher double for the IssueQueueFaluFmulFdiv UT.

The DUT has no enqueue ready; the legal dispatch contract is that a request
needing a slot is only offered while ``out_canAccept`` is high.  This mock
models that producer discipline on top of the public environment API and never
drives pins.  It is used only by ``@pytest.mark.mockcheck`` self-tests; it is
not a functional DUT test and not an external system integration.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .transactions import EnqRequest

__all__ = ["UpstreamDispatcherMock", "MockOffer"]


@dataclass
class MockOffer:
    slot: int
    request: EnqRequest
    status: str = "offered"
    entry: object = field(default=None, compare=False)


class UpstreamDispatcherMock:
    def __init__(self, env) -> None:
        self.env = env
        self.pending: deque[tuple[int, EnqRequest]] = deque()
        self.offered: list[MockOffer] = []
        self.blocked_cycles = 0
        self.illegal_offer_attempts = 0

    def submit(self, request: EnqRequest, slot: int = 0) -> None:
        if slot not in (0, 1):
            raise ValueError(f"enqueue slot must be 0 or 1, got {slot!r}")
        self.pending.append((slot, request))

    def reset(self) -> None:
        self.pending.clear()
        self.offered.clear()
        self.blocked_cycles = 0
        self.illegal_offer_attempts = 0

    def can_accept(self) -> bool:
        return int(self.env.dut.out_canAccept.value) == 1

    async def pump(self, max_cycles: int = 16) -> list[MockOffer]:
        """Offer pending requests only while the capacity contract allows it."""
        for _ in range(max_cycles):
            if not self.pending:
                break
            if not self.can_accept():
                self.blocked_cycles += 1
                await self.env.wait(1)
                continue
            slot, request = self.pending.popleft()
            entry = await self.env.offer(request, slot=slot)
            self.offered.append(MockOffer(slot=slot, request=request, entry=entry))
        return list(self.offered)
