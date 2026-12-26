from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    arrays: range
    address_bits: int
    mask_bits: int
    data_bits: int

    @property
    def direct(self):
        return self.arrays.start >= 230

    @property
    def array_bits(self):
        return (self.arrays.stop - 1).bit_length()


TARGETS = (
    Target(range(2), 8, 2, 138), Target(range(2, 4), 8, 2, 138),
    *(Target(range(base, base + 4), 9, 1, 66) for base in range(4, 36, 4)),
    Target(range(36, 222), 10, 38, 112), Target(range(222, 224), 8, 38, 38),
    *(Target(range(base, base + 2), 8, 76, 76) for base in range(224, 230, 2)),
    *(Target(range(base, base + 1), 8, 8, 48) for base in range(230, 244)),
    *(Target(range(base, base + 1), 8, 32, 192) for base in range(244, 246)),
)


@dataclass(frozen=True)
class Command:
    array: int = 0
    request: bool = False
    broadcast: bool = False
    read: bool = False
    write: bool = False
    address: int = 0
    read_address: int = 0
    mask: int = 0
    data: int = 0

    def __post_init__(self):
        for name, width in (("array", 8), ("address", 10), ("read_address", 10), ("mask", 76), ("data", 192)):
            if not 0 <= getattr(self, name) < 1 << width:
                raise ValueError(f"{name} outside {width}-bit bus")


@dataclass(frozen=True)
class Returns:
    acknowledgements: int = 0
    data: tuple[int, ...] = (0,) * len(TARGETS)

    def __post_init__(self):
        if not 0 <= self.acknowledgements < 1 << 15:
            raise ValueError("only pipeline children can acknowledge")
        for value, target in zip(self.data, TARGETS, strict=True):
            if not 0 <= value < 1 << target.data_bits:
                raise ValueError(f"invalid response for {target}")


@dataclass(frozen=True)
class Child:
    array: int
    request: int
    select: int
    read: int
    write: int
    address: int
    read_address: int
    mask: int
    data: int


@dataclass(frozen=True)
class Observation:
    ack: int
    data: int | None
    children: tuple[Child, ...]
