from dataclasses import dataclass


@dataclass(frozen=True)
class Element:
    index: int
    size_bytes: int

    def __post_init__(self):
        if type(self.index) is not int or not 0 <= self.index < 128:
            raise ValueError("element index must fit seven bits")
        if type(self.size_bytes) is not int or self.size_bytes not in (1, 2, 4, 8):
            raise ValueError("element size must be 1, 2, 4 or 8 bytes")
