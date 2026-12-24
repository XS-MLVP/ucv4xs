"""Independent input-history model for the environment self-check.

The model is reconstructed only from the test driver's accepted request
history; it never reads DUT internal state or egress output to build an
expectation.  Its current scope is the confirmed obligations exercised by the
environment self-check:

* accepted enqueue history and live-entry occupancy;
* the oldest ready, not-yet-issued entry as the next issue candidate (a single
  issue port with sources already ready);

Fast-group arbitration, allocation order and responses are extended in the
dedicated reference-model stage; they are intentionally not claimed here.
"""

from __future__ import annotations

from dataclasses import dataclass

from .transactions import EnqRequest

__all__ = ["HistoryModel", "LiveEntry"]


@dataclass
class LiveEntry:
    seq: int
    request: EnqRequest
    issued: bool = False
    released: bool = False

    @property
    def ready(self) -> bool:
        return self.request.all_sources_ready()


class HistoryModel:
    def __init__(self) -> None:
        self.entries: list[LiveEntry] = []
        self._next_seq = 0
        self.accepted = 0
        self.dropped = 0

    def reset(self) -> None:
        self.entries.clear()
        self._next_seq = 0
        self.accepted = 0
        self.dropped = 0

    def enqueue(self, request: EnqRequest) -> LiveEntry:
        entry = LiveEntry(seq=self._next_seq, request=request)
        self._next_seq += 1
        self.entries.append(entry)
        self.accepted += 1
        return entry

    def drop(self) -> None:
        self.dropped += 1

    def live(self) -> list[LiveEntry]:
        return [entry for entry in self.entries if not entry.released]

    def occupancy(self) -> int:
        return len(self.live())

    def issue_candidate(self) -> LiveEntry | None:
        ready = [entry for entry in self.live() if not entry.issued and entry.ready]
        if not ready:
            return None
        return min(ready, key=lambda entry: entry.seq)

    def mark_issued(self, entry: LiveEntry) -> None:
        if entry not in self.entries:
            raise ValueError("issued entry does not belong to this history")
        entry.issued = True

    def release(self, entry: LiveEntry) -> None:
        if entry not in self.entries:
            raise ValueError("released entry does not belong to this history")
        entry.released = True

    def find_by_tag(self, tag: str) -> LiveEntry | None:
        for entry in self.live():
            if entry.request.tag == tag:
                return entry
        return None
