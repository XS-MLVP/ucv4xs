from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    slot: int = 0
    select: int | None = None
    write: int | None = None
    opcode: int = 1
    identity: int | None = None
    claim: bool = False
    reset: bool = False

    def __post_init__(self):
        if self.slot not in range(9):
            raise ValueError("invalid interrupt file")
        if self.identity is not None and self.identity not in range(1, 256):
            raise ValueError("invalid message identity")
        if self.write is not None and (self.select is None or not 0 <= self.write < 1 << 64):
            raise ValueError("expected indirect address and 64-bit data")
        if self.select is not None and self.select not in range(4096):
            raise ValueError("expected 12-bit indirect address")
        if self.opcode not in range(4):
            raise ValueError("expected two-bit operation")


@dataclass(frozen=True)
class Snapshot:
    read_valid: int = 0
    data: int = 0
    illegal: int = 0
    ack: int = 0
    pending: int = 0
    machine: int = 0
    supervisor: int = 0
    guest: int = 0
