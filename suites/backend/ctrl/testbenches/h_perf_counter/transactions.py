from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    word: int = 0
    values: tuple[int, ...] = (0,) * 26

    def __post_init__(self):
        if type(self.word) is not int or any(type(v) is not int for v in self.values):
            raise TypeError("Integer inputs required")
        if not 0 <= self.word < 2**64 or len(self.values) != 26:
            raise ValueError("Invalid configuration or event count")
        if any(not 0 <= v < 64 for v in self.values):
            raise ValueError("Expected unsigned six-bit increments")
        if any(i > 26 for i in self.indices):
            raise ValueError("Reserved index")

    @property
    def indices(self):
        return tuple((self.word >> shift) % 32 for shift in (0, 10, 20, 30))

    def pins(self):
        return {"word": self.word, **{
            f"event{i}": v for i, v in enumerate(self.values, 1)
        }}


def configure(indices, operations, values):
    """Encode the candidate base domain. Raw pressure uses Event explicitly."""
    if len(indices) != 4 or len(operations) != 3:
        raise ValueError("Expected four selectors and three operations")
    if any(type(i) is not int or not 0 <= i <= 26 for i in indices):
        raise ValueError("Bad selector")
    if any(type(c) is not int or c not in (0, 1, 2, 4) for c in operations):
        raise ValueError("Bad operation")
    word = sum(idx << (10 * i) for i, idx in enumerate(indices))
    word |= sum(code << (40 + 5 * i) for i, code in enumerate(operations))
    return Event(word, tuple(values))


@dataclass(frozen=True)
class Response:
    accepted_edge: int
    observed_edge: int
    value: int
    width: int
