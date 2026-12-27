"""Lossless post-edge monitor for every exported reri_error_adapter channel."""

from __future__ import annotations

from typing import Any

from toffee.monitors import SamplingMonitor
from toffee.triggers import FallingEdge

from suites.cache.l2.testbenches.reri_error_adapter.env.bundle import ReriErrorAdapterBundle
from suites.cache.l2.testbenches.reri_error_adapter.transactions import CycleSnapshot, ErrorInputSnapshot, TlSnapshot


class ReriErrorAdapterMonitor(SamplingMonitor):
    """Capture one immutable all-channel snapshot after each rising-edge commit.

    The falling-edge phase observes the inputs that were held through the
    rising edge and the state/interrupt outputs after that edge.  The TL A/D
    combinational response for the accepted request remains valid because the
    environment holds the driven payload until this snapshot is consumed.
    """

    def __init__(self, bundle: ReriErrorAdapterBundle) -> None:
        self.bundle = bundle
        self._sequence = 0
        super().__init__(
            FallingEdge(bundle.ports["clock"]),
            capture=self._capture,
            delivery="lossless",
            capacity=256,
        )

    def _read(self, port: str) -> int:
        return int(self.bundle.ports[port].value)

    def _capture(self, event: Any) -> CycleSnapshot:
        tl = TlSnapshot(
            a_ready=self._read("auto_in_a_ready"),
            a_valid=self._read("auto_in_a_valid"),
            a_opcode=self._read("auto_in_a_bits_opcode"),
            a_size=self._read("auto_in_a_bits_size"),
            a_source=self._read("auto_in_a_bits_source"),
            a_address=self._read("auto_in_a_bits_address"),
            a_mask=self._read("auto_in_a_bits_mask"),
            a_data=self._read("auto_in_a_bits_data"),
            d_ready=self._read("auto_in_d_ready"),
            d_valid=self._read("auto_in_d_valid"),
            d_opcode=self._read("auto_in_d_bits_opcode"),
            d_size=self._read("auto_in_d_bits_size"),
            d_source=self._read("auto_in_d_bits_source"),
            d_data=self._read("auto_in_d_bits_data"),
        )
        errors = (
            ErrorInputSnapshot(
                source=0,
                valid=self._read("io_errors_source_0_valid"),
                paddr=self._read("io_errors_source_0_bits_errorPaddr"),
                severity=self._read("io_errors_source_0_bits_severity"),
                error_source=self._read("io_errors_source_0_bits_errorSource"),
            ),
            ErrorInputSnapshot(
                source=1,
                valid=self._read("io_errors_source_1_valid"),
                paddr=self._read("io_errors_source_1_bits_errorPaddr"),
                severity=self._read("io_errors_source_1_bits_severity"),
                error_source=self._read("io_errors_source_1_bits_errorSource"),
            ),
            ErrorInputSnapshot(
                source=2,
                valid=self._read("io_errors_source_2_valid"),
                paddr=self._read("io_errors_source_2_bits_errorPaddr"),
                severity=self._read("io_errors_source_2_bits_severity"),
                error_source=None,
            ),
            ErrorInputSnapshot(
                source=3,
                valid=self._read("io_errors_source_3_valid"),
                paddr=self._read("io_errors_source_3_bits_errorPaddr"),
                severity=self._read("io_errors_source_3_bits_severity"),
                error_source=self._read("io_errors_source_3_bits_errorSource"),
            ),
        )
        snapshot = CycleSnapshot(
            sequence=self._sequence,
            tick=getattr(event, "tick", None),
            tl=tl,
            errors=errors,
            nmi=self._read("io_nmi"),
            extern_interrupt=self._read("io_extern_interrupt"),
        )
        self._sequence += 1
        return snapshot

    def drain_pending(self) -> int:
        """Discard stale autonomous idle samples before the next driven cycle."""

        drained = 0
        while not self._queue.empty():
            self._queue.get_nowait()
            self._queue.task_done()
            drained += 1
        return drained


__all__ = ["ReriErrorAdapterMonitor"]
