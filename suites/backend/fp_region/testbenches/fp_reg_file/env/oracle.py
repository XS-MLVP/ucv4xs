"""Independent 256x64 storage oracle for FpRegFile.

Expected values are built only from the recorded input history and the
confirmed rules in ``FpRegFile_RTL/FpRegFile.md`` (``P-WRITE``,
``P-SAME-ADDR-MERGE``): a single write stores its data, several writes to the
same address in one cycle store the bitwise OR of the incoming data words, and
an address stays unknown until the first write.  The oracle never reads the DUT
memory or read outputs.
"""

from __future__ import annotations

from typing import Iterable, Optional, Tuple

from suites.backend.fp_region.testbenches.fp_reg_file.env.transactions import DATA_MASK, WRITE_PORT_COUNT, WriteRequest


class FpRegFileOracle:
    """256 x 64 storage with explicit unknown (never written) entries."""

    SIZE = 256
    MASK = DATA_MASK

    def __init__(self) -> None:
        self._memory: list[Optional[int]] = [None] * self.SIZE
        self._last_writer: list[Optional[int]] = [None] * self.SIZE
        self._last_data: list[Optional[int]] = [None] * self.SIZE

    def is_known(self, addr: int) -> bool:
        return self._memory[addr] is not None

    def value(self, addr: int) -> Optional[int]:
        return self._memory[addr]

    def last_writer(self, addr: int) -> Optional[int]:
        return self._last_writer[addr]

    def last_data(self, addr: int) -> Optional[int]:
        return self._last_data[addr]

    def known_addresses(self) -> Tuple[int, ...]:
        return tuple(index for index, item in enumerate(self._memory) if item is not None)

    def apply(self, writes: Iterable[WriteRequest]) -> Tuple[int, ...]:
        """Commit one cycle of writes and return newly determined addresses."""

        grouped: dict[int, list[WriteRequest]] = {}
        for item in writes:
            if not item.wen:
                continue
            grouped.setdefault(item.addr, []).append(item)
        newly: list[int] = []
        for addr, requests in grouped.items():
            merged = 0
            for request in requests:
                if not 0 <= request.port < WRITE_PORT_COUNT:
                    raise ValueError("oracle received an out-of-range write port")
                merged |= request.data & self.MASK
            if self._memory[addr] is None:
                newly.append(addr)
            self._memory[addr] = merged
            self._last_writer[addr] = requests[-1].port
            self._last_data[addr] = merged
        return tuple(newly)
