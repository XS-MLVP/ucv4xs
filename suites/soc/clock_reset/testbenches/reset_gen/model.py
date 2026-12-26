from .transactions import ResetLevels, ResetObservation


class ReleaseTimer:
    def __init__(self):
        self.remaining = None

    def settle(self, levels: ResetLevels) -> int:
        asserted = levels.logic if levels.use_logic else levels.system
        if asserted:
            self.remaining = 3
        if self.remaining is None:
            raise ValueError("assert the selected reset before observing release")
        return int(levels.logic if levels.scan else self.remaining > 0)

    def cycle(self, levels: ResetLevels) -> ResetObservation:
        before = self.settle(levels)
        asserted = levels.logic if levels.use_logic else levels.system
        if self.remaining and not asserted:
            self.remaining -= 1
        after = int(levels.logic if levels.scan else self.remaining > 0)
        return ResetObservation(before, after)
