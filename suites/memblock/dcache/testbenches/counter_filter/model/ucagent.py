from __future__ import annotations

from dataclasses import dataclass

SIZE = 15
MAX_INFLIGHT = 12


@dataclass
class Entry:
    idx: int
    way: int
    age: int


class CounterFilterModel:
    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self.enq_ptr = 0
        self.total_enqueued = 0

    def query(self, idx: int, way: int, valid: bool) -> bool:
        if not valid:
            return False
        return any(entry.idx == idx and entry.way == way for entry in self.entries)

    def matching_age(self, idx: int, way: int) -> int | None:
        ages = [entry.age for entry in self.entries if entry.idx == idx and entry.way == way]
        return max(ages) if ages else None

    @property
    def occupancy(self) -> int:
        return len(self.entries)

    def step(self, loads: list[tuple[int, int]] | tuple[tuple[int, int], ...]) -> dict:
        before = self.occupancy
        survivors = [Entry(entry.idx, entry.way, entry.age + 1)
                     for entry in self.entries if entry.age < 3]
        for idx, way in loads:
            survivors.append(Entry(idx, way, 0))
        if len(survivors) > MAX_INFLIGHT:
            raise AssertionError(
                f"counter filter legal occupancy exceeded: {len(survivors)} > {MAX_INFLIGHT}")
        wrapped = self.enq_ptr + len(loads) >= SIZE
        self.enq_ptr = (self.enq_ptr + len(loads)) % SIZE
        self.total_enqueued += len(loads)
        self.entries = survivors
        return {
            "alloc_ports": len(loads),
            "occupancy": self.occupancy,
            "occupancy_before": before,
            "wrapped": wrapped,
        }
