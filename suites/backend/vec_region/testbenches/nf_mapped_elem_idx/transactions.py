from dataclasses import dataclass


@dataclass(frozen=True)
class Segment:
    fields: int
    element_bytes: int

    def __post_init__(self):
        if type(self.fields) is not int or not 1 <= self.fields <= 8:
            raise ValueError("a segment must have 1 to 8 fields")
        if type(self.element_bytes) is not int or self.element_bytes not in (1, 2, 4, 8):
            raise ValueError("expected 1, 2, 4 or 8 bytes per element")


@dataclass(frozen=True)
class Interval:
    start: int
    stop: int
