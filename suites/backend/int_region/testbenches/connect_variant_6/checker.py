def compare(expected, observed, cycle):
    """Check occupancy and every meaningful bit at this precise phase."""
    assert observed == expected, (cycle, expected, observed)


class Ledger:
    def __init__(self):
        self.pending = {}
        self.retired = []
        self.cancelled = []

    def snapshot(self):
        return (1, next(iter(self.pending.values()))) if self.pending else (0, ())

    def apply(self, uid, beat):
        if beat.reset or beat.flush:
            self.cancelled.extend(self.pending)
            self.pending.clear()
            if beat.payload:
                self.cancelled.append(uid)
            return
        if beat.fire:
            if not self.pending:
                raise ValueError("empty consumption")
            self.retired.append(self.pending.popitem()[0])
        if beat.payload:
            if self.pending:
                raise ValueError("unlicensed overwrite")
            self.pending[uid] = beat.payload
