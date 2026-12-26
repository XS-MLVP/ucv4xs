"""Independent input-history reference model for SbufferData.

The model is driven only by accepted port transactions and reset events; it
never reads DUT outputs or internal state.  It tracks the byte-level data
ledger, the known-byte ledger (dataOut has no reset), the 1024-bit mask, and the
fixed two-edge pipeline: a request captured at rising edge T commits at edge
T+1.  Semantics follow the inferred requirements in
ut_project/docs/spec/design/SbufferData.md (FC-BYTE-MASK-WRITE, FC-WLINE-BROADCAST,
FC-LANE-SELECT, FC-WVEC-MULTILINE, FC-INVALID-WRITE, FC-DUAL-PORT,
FC-WRITE-ACCUM, FC-FLUSH-LINE, FC-FLUSH-WVEC, FC-FLUSH-WRITE-CONCURRENT,
FC-FLUSH-INVALID, FC-RESET, FC-TIMING-LATENCY, FC-IDLE-STABLE, FC-DATA-UNINIT).
"""

from __future__ import annotations

from dataclasses import dataclass

from .transactions import BYTES, LANES, ROWS, CycleRequest

TOTAL_BYTES = ROWS * LANES * BYTES
ROW_BYTES = LANES * BYTES


def index_of(line: int, lane: int, byte: int) -> int:
    return (line * LANES + lane) * BYTES + byte


@dataclass(frozen=True)
class ModelSnapshot:
    """Expected post-edge state of the exported data/mask arrays."""

    data: tuple[int, ...]
    known: tuple[bool, ...]
    mask: tuple[int, ...]

    def data_at(self, line: int, lane: int, byte: int) -> tuple[int, bool]:
        idx = index_of(line, lane, byte)
        return self.data[idx], self.known[idx]

    def mask_at(self, line: int, lane: int, byte: int) -> int:
        return self.mask[index_of(line, lane, byte)]


class SbufferDataModel:
    """Byte-level data/mask/known ledger with the fixed two-edge pipeline."""

    def __init__(self) -> None:
        self.data: list[int] = [0] * TOTAL_BYTES
        self.known: list[bool] = [False] * TOTAL_BYTES
        self.mask: list[int] = [0] * TOTAL_BYTES
        # pending[line][port] holds the payload captured at the previous edge
        # and committed at the next edge, or None when that line was not selected.
        self.pending: list[list[tuple[int, int, int, int] | None]] = [
            [None, None] for _ in range(ROWS)
        ]
        # clean_pending[line] is the flush flag captured at the previous edge.
        self.clean_pending: list[bool] = [False] * ROWS

    def reset_now(self) -> None:
        """Apply asynchronous reset: clear masks and pipeline, invalidate data."""
        self.data = [0] * TOTAL_BYTES
        self.known = [False] * TOTAL_BYTES
        self.mask = [0] * TOTAL_BYTES
        self.pending = [[None, None] for _ in range(ROWS)]
        self.clean_pending = [False] * ROWS

    @property
    def pending_count(self) -> int:
        writes = sum(
            1 for line in self.pending for payload in line if payload is not None
        )
        flushes = sum(1 for flag in self.clean_pending if flag)
        return writes + flushes

    def _commit_previous(self) -> None:
        for line in range(ROWS):
            base = line * ROW_BYTES
            if self.clean_pending[line]:
                for offset in range(ROW_BYTES):
                    self.mask[base + offset] = 0
            for port in (0, 1):
                payload = self.pending[line][port]
                if payload is None:
                    continue
                data_value, wline, mask_value, lane_offset = payload
                for lane in range(LANES):
                    if wline:
                        for byte in range(BYTES):
                            idx = base + lane * BYTES + byte
                            self.data[idx] = (data_value >> (8 * byte)) & 0xFF
                            self.known[idx] = True
                            self.mask[idx] = 1
                    elif lane == lane_offset:
                        for byte in range(BYTES):
                            if (mask_value >> byte) & 1:
                                idx = base + lane * BYTES + byte
                                self.data[idx] = (data_value >> (8 * byte)) & 0xFF
                                self.known[idx] = True
                                self.mask[idx] = 1

    def _capture_current(self, request: CycleRequest) -> None:
        new_pending: list[list[tuple[int, int, int, int] | None]] = [
            [None, None] for _ in range(ROWS)
        ]
        for port, req in ((0, request.write0), (1, request.write1)):
            if req is None or not req.valid:
                continue
            lane_offset = req.vword_offset & 0x3
            payload = (req.data, req.wline, req.mask, lane_offset)
            for line in range(ROWS):
                if (req.wvec >> line) & 1:
                    new_pending[line][port] = payload
        new_clean = [False] * ROWS
        flush = request.flush
        if flush is not None and flush.valid:
            for line in range(ROWS):
                if (flush.wvec >> line) & 1:
                    new_clean[line] = True
        self.pending = new_pending
        self.clean_pending = new_clean

    def step(self, request: CycleRequest, *, reset: int = 0) -> ModelSnapshot:
        """Advance one rising edge and return the expected post-edge state."""
        if reset:
            self.reset_now()
            return self.snapshot()
        self._commit_previous()
        self._capture_current(request)
        return self.snapshot()

    def snapshot(self) -> ModelSnapshot:
        return ModelSnapshot(
            data=tuple(self.data),
            known=tuple(self.known),
            mask=tuple(self.mask),
        )

    def row_mask(self, line: int) -> int:
        """Return the 16-bit OR of all lane masks for one line."""
        base = line * ROW_BYTES
        result = 0
        for lane in range(LANES):
            for byte in range(BYTES):
                if self.mask[base + lane * BYTES + byte]:
                    result |= 1 << byte
        return result

    def lane_mask(self, line: int, lane: int) -> int:
        base = line * ROW_BYTES + lane * BYTES
        result = 0
        for byte in range(BYTES):
            if self.mask[base + byte]:
                result |= 1 << byte
        return result


__all__ = [
    "TOTAL_BYTES",
    "ROW_BYTES",
    "index_of",
    "ModelSnapshot",
    "SbufferDataModel",
]
