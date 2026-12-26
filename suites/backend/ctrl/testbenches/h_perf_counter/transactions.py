from dataclasses import dataclass


@dataclass(frozen=True)
class Events:
    values: tuple[int, ...] = (0,) * 26
    selectors: tuple[int, ...] = (0, 0, 0, 0)
    operators: tuple[int, ...] = (0, 0, 0)
    flags: int = 0

    def __post_init__(self):
        if len(self.values) != 26 or any(not 0 <= value < 64 for value in self.values):
            raise ValueError("expected 26 six-bit increments")
        if len(self.selectors) != 4 or any(index not in range(27) for index in self.selectors):
            raise ValueError("selector outside the frontend event set")
        if len(self.operators) != 3 or any(code not in (0, 1, 2, 4) for code in self.operators):
            raise ValueError("invalid WARL operator")
        if self.flags not in range(64):
            raise ValueError("expected OF and five inhibit bits")
