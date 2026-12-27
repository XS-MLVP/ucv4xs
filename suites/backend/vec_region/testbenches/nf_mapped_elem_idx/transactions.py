from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    nf: int
    oh: int

    def __post_init__(self):
        if type(self.nf) is not int or type(self.oh) is not int:
            raise TypeError(self)
        if self.nf not in range(8) or self.oh not in range(16):
            raise ValueError(self)


@dataclass(frozen=True)
class Snapshot:
    nf: int
    oh: int
    ranges: tuple[tuple[int, int], ...]
    widths: tuple[int, ...] = ()
