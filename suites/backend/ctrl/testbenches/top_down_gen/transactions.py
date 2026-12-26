from dataclasses import dataclass


@dataclass(frozen=True)
class Memory:
    replay: bool = False
    sq_full: bool = False
    sb_full: bool = False
    l1_miss: bool = False
    l2_miss: bool = False
    l3_miss: bool = False


@dataclass(frozen=True)
class Cycle:
    integer: int = 0
    floating: int = 0
    store_now: bool = False
    memory: Memory = Memory()

    def __post_init__(self):
        if self.integer not in range(32) or self.floating not in range(32):
            raise ValueError("issue counts are unsigned five-bit values")

    @property
    def count(self):
        return self.integer + self.floating
