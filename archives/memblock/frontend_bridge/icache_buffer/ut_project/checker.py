"""Independent input-history checker for the real ICacheBuffer DUT.

The checker owns two independent FIFO ledgers populated only from accepted
port handshakes:

* A channel: `auto_in_a_valid && auto_in_a_ready` appends the accepted
  `(source, address, user_alias)` identity; `auto_out_a_valid &&
  auto_out_a_ready` removes the head and compares the complete exported output
  against the constant answer table plus that identity.
* D channel: `auto_out_d_valid && auto_out_d_ready` appends the accepted
  response; every `auto_in_d_valid` rising-edge beat (there is no ready on
  in.d) removes the head and compares the five exported fields.

Comparisons use Toffee's `Scoreboard.check(expected=..., actual=...)` in direct
mode.  The single snapshot consumer calls it synchronously on each rising edge;
binding the asynchronous driver/monitor mode would create a second consumer of
the same observation stream and is unnecessary here.  No DUT internal state is
ever read.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from toffee import Scoreboard

from transactions import (
    ARequest,
    ADelivery,
    DDelivery,
    DResponse,
    expected_a_output,
)


class CheckerError(AssertionError):
    """Protocol/order/completion failure detected by the independent ledger."""


@dataclass
class _AEntry:
    request: ARequest
    backpressured: bool = False


class ICacheBufferChecker:
    """Independent accepted/delivered ledgers and field comparison."""

    def __init__(self, scoreboard: Scoreboard | None = None) -> None:
        self.scoreboard = scoreboard or Scoreboard("icachebuffer")
        self._a_pending: deque[_AEntry] = deque()
        self._d_pending: deque[DResponse] = deque()
        self.a_accepted = 0
        self.a_delivered = 0
        self.d_accepted = 0
        self.d_delivered = 0

    @property
    def a_outstanding(self) -> int:
        return len(self._a_pending)

    @property
    def d_outstanding(self) -> int:
        return len(self._d_pending)

    @property
    def outstanding(self) -> int:
        return self.a_outstanding + self.d_outstanding

    @property
    def a_pending(self) -> tuple[ARequest, ...]:
        return tuple(entry.request for entry in self._a_pending)

    @property
    def d_pending(self) -> tuple[DResponse, ...]:
        return tuple(self._d_pending)

    def record_a_accept(self, request: ARequest) -> None:
        """Record one request accepted at an auto_in_a handshake edge."""
        if not isinstance(request, ARequest):
            raise TypeError(f"expected ARequest, got {type(request).__name__}")
        self._a_pending.append(_AEntry(request))
        self.a_accepted += 1

    def mark_a_head_backpressured(self) -> None:
        """Note that the current A head observed auto_out_a_ready=0."""
        if self._a_pending:
            self._a_pending[0].backpressured = True

    def check_a_delivery(self, actual: ADelivery) -> tuple[int, bool]:
        """Compare one auto_out_a delivery with the oldest accepted request.

        Returns `(inflight_before, was_backpressured)` for coverage sampling.
        The head is consumed even when the comparison fails so a single wrong
        field does not masquerade as an unfinished transaction.
        """
        if not isinstance(actual, ADelivery):
            raise TypeError(f"expected ADelivery, got {type(actual).__name__}")
        if not self._a_pending:
            raise CheckerError(
                "unexpected A delivery: no accepted auto_in_a request is pending; "
                f"observed={actual.as_dict()}"
            )
        inflight_before = len(self._a_pending)
        entry = self._a_pending.popleft()
        self.a_delivered += 1
        expected = expected_a_output(entry.request)
        self.scoreboard.check(expected=expected, actual=actual.as_dict())
        return inflight_before, entry.backpressured

    def record_d_accept(self, response: DResponse) -> None:
        """Record one response accepted at an auto_out_d handshake edge."""
        if not isinstance(response, DResponse):
            raise TypeError(f"expected DResponse, got {type(response).__name__}")
        self._d_pending.append(response)
        self.d_accepted += 1

    def check_d_output(self, actual: DDelivery) -> None:
        """Compare one auto_in_d valid beat with the oldest accepted response."""
        if not isinstance(actual, DDelivery):
            raise TypeError(f"expected DDelivery, got {type(actual).__name__}")
        if not self._d_pending:
            raise CheckerError(
                "unexpected D output beat: no accepted auto_out_d response is "
                f"pending; observed={actual.as_dict()}"
            )
        response = self._d_pending.popleft()
        self.d_delivered += 1
        self.scoreboard.check(
            expected=response.expected_output(), actual=actual.as_dict()
        )

    def assert_balanced(self) -> None:
        """Fail when accepted transactions have not been delivered/output."""
        problems: list[str] = []
        if self._a_pending:
            pending = ", ".join(
                f"(source={entry.request.source:#x}, address={entry.request.address:#x}, "
                f"user_alias={entry.request.user_alias:#x})"
                for entry in self._a_pending
            )
            problems.append(
                f"A channel accepted={self.a_accepted} delivered={self.a_delivered} "
                f"outstanding={len(self._a_pending)} [{pending}]"
            )
        if self._d_pending:
            problems.append(
                f"D channel accepted={self.d_accepted} delivered={self.d_delivered} "
                f"outstanding={len(self._d_pending)}"
            )
        if problems:
            raise CheckerError(
                "incomplete transaction obligations: " + "; ".join(problems)
            )

    def snapshot_counts(self) -> dict[str, int]:
        return {
            "a_accepted": self.a_accepted,
            "a_delivered": self.a_delivered,
            "a_outstanding": self.a_outstanding,
            "d_accepted": self.d_accepted,
            "d_delivered": self.d_delivered,
            "d_outstanding": self.d_outstanding,
        }
