"""Sampling monitors for LqPAddrModule outputs and accepted write inputs.

The output monitor captures an immutable decoded snapshot at an explicit
CombStable evaluation.  The write-input monitor captures the three write port
commands and the four query keys at each rising clock edge, so the environment
can update its independent model from the actually accepted input history.
"""

from __future__ import annotations

from typing import Any, Callable

from toffee import CombStable, RisingEdge, SamplingMonitor

from env.bundle import decode_mask
from transactions import (
    AcceptedWriteSnapshot,
    MaskSnapshot,
    OutputSnapshot,
    ProtocolError,
    QueryKeys,
    WriteCycle,
)


def _capture_output(bundle: Any):
    def capture(event: Any) -> OutputSnapshot:
        sample = bundle.sample().as_dict()
        try:
            # The full Bundle sample contains every exported pin; require the
            # four query-key fields explicitly instead of ignoring unknown pins.
            keys = QueryKeys.from_field_values(sample, allow_extra=True)
            masks = MaskSnapshot(
                viol0=decode_mask(sample, "viol0"),
                viol1=decode_mask(sample, "viol1"),
                viol2=decode_mask(sample, "viol2"),
                release2=decode_mask(sample, "release2"),
            )
        except Exception as error:
            raise ProtocolError(
                f"failed to decode combinational output snapshot: {error}"
            ) from error
        return OutputSnapshot(keys=keys, masks=masks)

    return capture


def _capture_accepted_write(bundle: Any):
    def capture(event: Any) -> AcceptedWriteSnapshot:
        sample = bundle.sample().as_dict()
        try:
            cycle = WriteCycle.from_field_values(sample, allow_extra=True)
            keys = QueryKeys.from_field_values(sample, allow_extra=True)
        except Exception as error:
            raise ProtocolError(
                f"illegal or corrupt write inputs sampled at rising edge: {error}"
            ) from error
        return AcceptedWriteSnapshot(cycle=cycle, keys=keys)

    return capture


def make_output_monitor(
    bundle: Any, *, capacity: int = 256
) -> SamplingMonitor[OutputSnapshot]:
    return SamplingMonitor(
        CombStable(),
        capture=_capture_output(bundle),
        delivery="lossless",
        capacity=capacity,
    )


def make_write_monitor(
    bundle: Any, *, clock: Any, capacity: int = 256
) -> SamplingMonitor[AcceptedWriteSnapshot]:
    return SamplingMonitor(
        RisingEdge(clock),
        capture=_capture_accepted_write(bundle),
        delivery="lossless",
        capacity=capacity,
    )
