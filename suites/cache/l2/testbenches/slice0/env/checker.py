"""Independent comparison helpers used by Slice environment scenarios."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Scoreboard


@dataclass(frozen=True)
class ResponseIdentity:
    """Identity carried by an accepted request and its observed D response."""

    uid: str
    source: int


def expected_response_identity(record: Any) -> ResponseIdentity:
    """Derive expected identity from the accepted input record, not DUT state."""
    if record.source is None:
        raise ValueError(f"request {record.uid!r} has no observable source identity")
    return ResponseIdentity(uid=record.uid, source=int(record.source))


def observed_response_identity(uid: str, response: Any) -> ResponseIdentity:
    """Build the observed identity from the immutable D monitor snapshot."""
    return ResponseIdentity(uid=str(uid), source=int(response.source))


class SliceChecker:
    """Apply Toffee's exact comparison semantics at meaningful boundaries."""

    def __init__(self, check_id: str = "M-ENV-COMPARE") -> None:
        self.check_id = check_id
        self._scoreboard = Scoreboard(check_id)

    def check(self, *, expected: Any, actual: Any) -> None:
        self._scoreboard.check(expected=expected, actual=actual)

    def check_response(
        self,
        *,
        expected: ResponseIdentity,
        actual: ResponseIdentity,
    ) -> None:
        self._scoreboard.check(expected=expected, actual=actual)

    def check_snapshot_fields(
        self,
        *,
        snapshot: Mapping[str, Any],
        expected: Mapping[str, int],
    ) -> None:
        """Compare all named fields only after strict integer conversion."""
        actual = {name: snapshot[name].as_int() for name in expected}
        self._scoreboard.check(expected=dict(expected), actual=actual)


__all__ = [
    "ResponseIdentity",
    "SliceChecker",
    "expected_response_identity",
    "observed_response_identity",
]
