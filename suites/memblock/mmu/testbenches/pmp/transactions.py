from dataclasses import dataclass


@dataclass(frozen=True)
class CsrWrite:
    address: int
    data: int

    def __post_init__(self):
        for value, width in ((self.address, 12), (self.data, 64)):
            if type(value) is not int or not 0 <= value < 1 << width:
                raise ValueError(f"CSR value {value} does not fit {width} bits")
