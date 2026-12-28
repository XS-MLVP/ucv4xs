from dataclasses import dataclass

WIDTHS = (32, 12, 1, 1, 6, 5, 64, 64, 64, 50, 7, 1, 8, 1, 8)


def pattern(value):
    return tuple(value & ((1 << width) - 1) for width in WIDTHS)


@dataclass(frozen=True)
class Cycle:
    word: tuple | None = None
    pop: bool = False
    flush: bool = False
    reset: bool = False
    noise: int = 0

    def __post_init__(self):
        if any(type(flag) is not bool for flag in (self.pop, self.flush, self.reset)):
            raise ValueError("control must be boolean")
        if type(self.noise) is not int:
            raise ValueError("noise pattern")
        if self.word is not None:
            if type(self.word) is not tuple or len(self.word) != len(WIDTHS):
                raise ValueError("payload shape")
            for value, width in zip(self.word, WIDTHS):
                if type(value) is not int or not 0 <= value < 1 << width:
                    raise ValueError("payload range")
