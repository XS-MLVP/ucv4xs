from dataclasses import dataclass


@dataclass(frozen=True)
class Access:
    data: int = 0
    write: bool = False
    reset: bool = False

    def __post_init__(self):
        if not 0 <= self.data < 1 << 64:
            raise ValueError("CSR write data must fit in 64 bits")


@dataclass(frozen=True)
class Readback:
    before: int
    after: int
