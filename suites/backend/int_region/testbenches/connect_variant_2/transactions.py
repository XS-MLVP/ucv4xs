from dataclasses import dataclass


@dataclass(frozen=True)
class Beat:
    data: tuple | None = None
    fire: bool = False
    flush: bool = False
    reset: bool = False
    noise: tuple | None = None

    def __post_init__(self):
        for bit in (self.fire, self.flush, self.reset):
            if type(bit) is not bool:
                raise ValueError("controls must be boolean")
        if self.data is not None and self.noise is not None:
            raise ValueError("noise only during idle")
        for word in (self.data, self.noise):
            if word is not None and (len(word) != 9 or any(type(x) is not int for x in word)):
                raise ValueError("nine integer fields required")
