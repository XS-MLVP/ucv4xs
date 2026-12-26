from dataclasses import dataclass


@dataclass(frozen=True)
class PayloadFlags:
    dirty: int
    guest_dirty: int
    guest_write: int
    guest_read: int
