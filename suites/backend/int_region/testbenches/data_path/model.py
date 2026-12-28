"""Independent reference state used by DataPath scenario checks.

The model only consumes driven write-back transactions. It never reads DUT
internal state or mirrors RTL implementation details.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RegisterFileModel:
    """Sparse register file state for integer or VL write-then-read checks."""

    state: dict[int, int] = field(default_factory=dict)

    def write(self, pdest: int, data: int, *, wen: bool = True) -> None:
        if wen:
            self.state[pdest] = data

    def read(self, pdest: int) -> int:
        return self.state.get(pdest, 0)

    def clear(self) -> None:
        self.state.clear()


def shift_load_dependency(values: tuple[int, ...]) -> tuple[int, ...]:
    """The accepted OG0 load dependency is advanced one stage at stage-1."""
    return tuple((value << 1) & 0x3 for value in values)
