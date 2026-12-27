from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    mask: int
    index: int

    def __post_init__(self):
        if not (0 <= self.mask < 16 and 0 <= self.index < 128):
            raise ValueError(self)


class OffsetAPI:
    """A clockless request is accepted and answered in one evaluation."""

    def __init__(self, env):
        self.env = env

    def send(self, mask, index, expected):
        if type(mask) is not int or type(index) is not int:
            raise TypeError("integer mask and index required")
        return self.env.evaluate(Request(mask, index), expected)

    def finish(self, total):
        self.env.checker.finish(total)
