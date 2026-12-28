from dataclasses import dataclass

WIDTHS = dict(array=8, all=1, req=1, writeen=1, be=76, addr=10,
              indata=192, readen=1, addr_rd=10, ack=1, outdata=192)


@dataclass(frozen=True)
class Vector:
    array: int = 0
    all: int = 0
    req: int = 0
    writeen: int = 0
    be: int = 0
    addr: int = 0
    indata: int = 0
    readen: int = 0
    addr_rd: int = 0
    ack: int = 0
    outdata: int = 0

    def __post_init__(self):
        for field, width in WIDTHS.items():
            value = getattr(self, field)
            if type(value) is not int or not 0 <= value < 1 << width:
                raise ValueError((field, value))


def transaction(fields):
    """Require a complete two-state port frame for raw callers."""
    if fields.keys() != WIDTHS.keys():
        raise ValueError(fields.keys() ^ WIDTHS.keys())
    return Vector(**fields)
