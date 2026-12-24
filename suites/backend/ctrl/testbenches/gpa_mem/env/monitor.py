#coding=utf8
"""Single-edge, all-channel snapshot monitor for GPAMem.

GPAMem has no output valid/ready handshake.  The only way to relate an input
request to its T+1 response is to capture every real top-level pin at the same
rising edge.  This module owns that capture:

* one toffee.SamplingMonitor subscribed to RisingEdge(clock);
* every capture reads all 12 real pins into one frozen dataclass;
* the capture function is synchronous and returns an immutable snapshot, so a
  slow consumer can never see live mutable DUT state from an older edge;
* there is exactly one consumer of recv() in the environment.  That consumer
  feeds the checker and the coverage context from the same snapshot, so the two
  never compete for the monitor stream.

The monitor does not infer acceptance or completion.  It only records what was
on the pins at the edge; the environment's transaction ledger and model decide
what that snapshot obliges.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import RisingEdge, SamplingMonitor

from suites.backend.ctrl.testbenches.gpa_mem.coverage import PIN_NAMES


@dataclass(frozen=True)
class GPAMemRawSample:
    """One immutable snapshot of all 12 real GPAMem pins at one rising edge.

    cycle is a zero-based monitor capture index, not an RTL internal tick.  It
    is deliberately local to this environment so the checker never depends on
    simulator-private state.
    """

    cycle: int
    clock: int
    reset: int
    wen: int
    waddr: int
    wdata_gpaddr: int
    wdata_flag: int
    read_valid: int
    ftq_ptr: int
    ftq_offset: int
    is_rvc: int
    read_gpaddr: int
    read_flag: int

    def as_dict(self) -> dict[str, int]:
        return {
            "cycle": self.cycle,
            "clock": self.clock,
            "reset": self.reset,
            "wen": self.wen,
            "waddr": self.waddr,
            "wdata_gpaddr": self.wdata_gpaddr,
            "wdata_flag": self.wdata_flag,
            "read_valid": self.read_valid,
            "ftq_ptr": self.ftq_ptr,
            "ftq_offset": self.ftq_offset,
            "is_rvc": self.is_rvc,
            "read_gpaddr": self.read_gpaddr,
            "read_flag": self.read_flag,
        }


class GPAMemMonitor(SamplingMonitor):
    """Capture all 12 real pins synchronously at each rising edge."""

    def __init__(self, dut: Any, clock: Any, *, capacity: int = 256) -> None:
        self._dut = dut
        self._capture_count = 0
        super().__init__(
            RisingEdge(clock),
            capture=self._capture,
            capacity=capacity,
        )

    @property
    def capture_count(self) -> int:
        """Number of rising edges captured so far, including the current one."""

        return self._capture_count

    def sample_count(self) -> int:
        """Compatibility spelling for callers that prefer a method."""

        return self._capture_count

    def _read_pins(self) -> dict[str, int]:
        # Read every pin before incrementing the index.  A failed read must not
        # make a later sample look contiguous with an edge that was not fully
        # captured.
        return {
            "clock": int(self._dut.clock.value),
            "reset": int(self._dut.reset.value),
            "wen": int(self._dut.io_fromIFU_gpAddrMem_wen.value),
            "waddr": int(self._dut.io_fromIFU_gpAddrMem_waddr.value),
            "wdata_gpaddr": int(
                self._dut.io_fromIFU_gpAddrMem_wdata_gpaddr.value
            ),
            "wdata_flag": int(
                self._dut.io_fromIFU_gpAddrMem_wdata_isForVSnonLeafPTE.value
            ),
            "read_valid": int(self._dut.io_exceptionReadAddr_valid.value),
            "ftq_ptr": int(
                self._dut.io_exceptionReadAddr_bits_ftqPtr_value.value
            ),
            "ftq_offset": int(
                self._dut.io_exceptionReadAddr_bits_ftqOffset.value
            ),
            "is_rvc": int(self._dut.io_exceptionReadAddr_bits_isRVC.value),
            "read_gpaddr": int(self._dut.io_exceptionReadData_gpaddr.value),
            "read_flag": int(
                self._dut.io_exceptionReadData_isForVSnonLeafPTE.value
            ),
        }

    def _capture(self, event: Any) -> GPAMemRawSample:
        del event  # the trigger already identifies the edge; do not read it back
        values = self._read_pins()
        sample = GPAMemRawSample(cycle=self._capture_count, **values)
        self._capture_count += 1
        return sample


#: The monitor must cover exactly the canonical pin set.  This is a static
#: check on the field list, not on any sampled value.
_MONITOR_FIELDS = {
    "clock",
    "reset",
    "wen",
    "waddr",
    "wdata_gpaddr",
    "wdata_flag",
    "read_valid",
    "ftq_ptr",
    "ftq_offset",
    "is_rvc",
    "read_gpaddr",
    "read_flag",
}
if len(PIN_NAMES) != len(_MONITOR_FIELDS):
    raise AssertionError("monitor field count does not match the 12 real pins")


__all__ = ["GPAMemRawSample", "GPAMemMonitor"]
