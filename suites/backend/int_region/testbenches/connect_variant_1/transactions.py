from dataclasses import dataclass


@dataclass(frozen=True)
class Beat:
    data: tuple = (0,) * 17
    valid: bool = False
    fire: bool = False
    flush: bool = False
    reset: bool = False

    def __post_init__(self):
        if not isinstance(self.data, tuple) or len(self.data) != len(WIDTHS):
            raise ValueError("expected 17 immutable fields")
        for value, width in zip(self.data, WIDTHS):
            if type(value) is not int or not 0 <= value < 1 << width:
                raise ValueError((value, width))
        if any(type(x) is not bool for x in (self.valid, self.fire, self.flush, self.reset)):
            raise ValueError("controls must be boolean")

    @classmethod
    def offer(cls, data, *, retire=False, cancel=False):
        return cls(data, valid=True, fire=retire, flush=cancel)


WIDTHS = (32, 12, 2, 1, 1, 6, 5, 50, 1, 64, 64, 64, 50, 7, 1, 8, 1)


@dataclass(frozen=True)
class Response:
    valid: int
    data: tuple
    widths: tuple
