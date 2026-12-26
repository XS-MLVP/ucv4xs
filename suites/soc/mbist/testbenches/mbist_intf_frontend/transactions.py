from dataclasses import dataclass


WIDTHS = dict(array=8, broadcast=1, request=1, write=1, mask=76, write_address=10,
              write_data=192, read=1, read_address=10, acknowledge=1, read_data=192)


@dataclass(frozen=True)
class Transfer:
    array: int = 0
    broadcast: int = 0
    request: int = 0
    write: int = 0
    mask: int = 0
    write_address: int = 0
    write_data: int = 0
    read: int = 0
    read_address: int = 0
    acknowledge: int = 0
    read_data: int = 0

    def __post_init__(self):
        for name, width in WIDTHS.items():
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value < 1 << width:
                raise ValueError(f"{name} must be unsigned and fit {width} bits")
