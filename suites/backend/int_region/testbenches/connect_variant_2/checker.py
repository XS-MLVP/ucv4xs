"""One outstanding transaction. No output feeds prediction."""


class Ledger:
    def __init__(self):
        self.pending = {}
        self.closed = {}

    def advance(self, uid, beat):
        full = bool(self.pending)
        if beat.fire and not full:
            raise ValueError("consume on empty")
        if beat.reset or beat.flush:
            event = "RESET" if beat.reset else "FLUSH"
            for key in self.pending:
                self.closed[key] = "cancelled"
            self.pending.clear()
            return event
        if beat.fire:
            key, _ = self.pending.popitem()
            self.closed[key] = "consumed"
        if beat.data is None:
            return "POP" if beat.fire else "HOLD"
        if self.pending:
            key, _ = self.pending.popitem()
            self.closed[key] = "overwritten"
        self.pending[uid] = beat.data
        return "SWAP" if beat.fire else "OVER" if full else "LOAD"

    def compare(self, actual, check):
        expected = next(iter(self.pending.values()), None)
        check("V", expected=int(expected is not None), actual=actual[0])
        if expected is not None:
            check("D", expected=expected, actual=actual[1:])
