"""Ownership model driven only by the source script."""


class Slot:
    def __init__(self):
        self.pending = []

    def accept(self, beat):
        if beat.reset or beat.flush:
            self.pending.clear()
            return
        if beat.fire:
            assert self.pending, "empty retirement"
            self.pending.pop()
        if beat.valid:
            assert not self.pending, "unauthorized overwrite"
            self.pending.append(beat.data)
