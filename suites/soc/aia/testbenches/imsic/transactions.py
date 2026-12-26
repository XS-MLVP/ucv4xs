from dataclasses import dataclass


@dataclass(frozen=True)
class Access:
    address: int | None = None
    privilege: int = 3
    virtual: bool = False
    guest: int = 0
    operation: int | None = None
    data: int = 0
    claims: int = 0
    message: int | None = None
    reset: bool = False

    def __post_init__(self):
        for field, width in (("address", 12), ("privilege", 2), ("guest", 6), ("operation", 2),
                             ("data", 64), ("claims", 3), ("message", 12)):
            value = getattr(self, field)
            if value is not None and not 0 <= value < 1 << width:
                raise ValueError(f"{field} must fit in {width} bits")
        if self.message is not None and (self.message >= 9 << 8 or not self.message & 255):
            raise ValueError("message requires a configured file and a nonzero identity")


@dataclass(frozen=True)
class Response:
    valid: int
    data: int
    illegal: int
    pending: int
    top: tuple[int, int, int]
    ack: int
