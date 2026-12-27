from dataclasses import dataclass


@dataclass(frozen=True)
class Levels:
    reset: int = 0
    dft_mode: int = 0
    dft_lgc_rst_n: int = 1
    dft_scan_mode: int = 0

    def __post_init__(self):
        if any(type(v) is not int or v not in (0, 1) for v in vars(self).values()):
            raise ValueError(self)
