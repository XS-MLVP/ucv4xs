"""One outstanding ticket, identified by issue order, independent of ROB tag."""
from collections import deque


class Ledger:
    def __init__(self):
        self.pending = deque()
        self.offered = set()
        self.retired = set()
        self.cancelled = set()

    def apply(self, beat):
        uid = len(self.offered)
        if beat.payload:
            self.offered.add(uid)
        if beat.reset or beat.flush:
            while self.pending:
                self.cancelled.add(self.pending.popleft()[0])
            if beat.payload:
                self.cancelled.add(uid)
        else:
            if beat.pop:
                if not self.pending:
                    raise ValueError("empty consumption")
                self.retired.add(self.pending.popleft()[0])
            if beat.payload:
                if self.pending:
                    raise ValueError("overwrite not authorized")
                self.pending.append((uid, beat.payload))
        return self.pending[0][1] if self.pending else ()

    def finish(self):
        assert not self.pending, self.pending
        assert not self.retired.intersection(self.cancelled)
        assert self.offered == self.retired | self.cancelled
