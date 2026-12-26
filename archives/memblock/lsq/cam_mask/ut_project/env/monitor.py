"""Phase-synchronized monitor for LqMaskModule.

Two Toffee ``SamplingMonitor`` instances are owned by the root
``Execution``: one captures the combinational stable snapshot before a
rising edge (after the driver has applied inputs in the low phase), and one
captures the rising-edge stable snapshot after each sampling edge.  Each
capture synchronously reads an immutable ``Bundle.sample()`` of all 124
exported ports and converts it to an immutable ``PortSnapshot`` with plain
integers, so the checker and coverage consumers never read live DUT state.

A single consumer (the environment's step path) drains each monitor in the
same order the triggers are requested, keeping the observation stream
lossless and avoiding competing recv() consumers.
"""

from __future__ import annotations

from typing import Any, Tuple

from toffee import CombStable, RisingEdge, SamplingMonitor

from transactions import (
    FULL_MASK,
    NUM_QUERY_PORTS,
    NUM_SLOTS,
    NUM_WRITE_PORTS,
    PortSnapshot,
)


def _known_value(value: Any, name: str) -> int:
    if not getattr(value, "is_known", True):
        raise ValueError(f"{name} contains X/Z: {value!r}")
    return int(value.value)


def decode_sample(sample: Any, *, phase: str) -> PortSnapshot:
    """Decode an immutable BundleValue into a plain PortSnapshot."""
    clock = _known_value(sample["clock"], "clock") & 1
    wen = tuple(
        _known_value(sample["write"]["wen"][index], f"io_wen_{index}") & 1
        for index in range(NUM_WRITE_PORTS)
    )
    waddr = tuple(
        _known_value(sample["write"]["waddr"][index], f"io_waddr_{index}")
        for index in range(NUM_WRITE_PORTS)
    )
    wdata = tuple(
        _known_value(sample["write"]["wdata"][index], f"io_wdata_{index}")
        for index in range(NUM_WRITE_PORTS)
    )
    query_masks = tuple(
        _known_value(sample["query"]["data"][index], f"io_violationMdata_{index}")
        for index in range(NUM_QUERY_PORTS)
    )
    result_masks = []
    for port in range(NUM_QUERY_PORTS):
        bits = sample["result"]["mmask"][port]
        if len(bits) != NUM_SLOTS:
            raise ValueError(
                f"query output port {port} has {len(bits)} leaves, expected {NUM_SLOTS}"
            )
        mask = 0
        for slot, bit in enumerate(bits):
            value = _known_value(bit, f"io_violationMmask_{port}_{slot}")
            if value not in (0, 1):
                raise ValueError(
                    f"io_violationMmask_{port}_{slot} returned non-bit value {value}"
                )
            mask |= value << slot
        result_masks.append(mask)
    return PortSnapshot(
        phase=phase,
        cycle=None,
        clock=clock,
        wen=wen,
        waddr=waddr,
        wdata=wdata,
        query_masks=query_masks,
        result_masks=tuple(result_masks),
    )


class LqMaskMonitor:
    """Owner of the pre-edge and post-edge SamplingMonitor streams."""

    def __init__(self, ports: Any) -> None:
        self.ports = ports
        self.pre = SamplingMonitor(
            CombStable(),
            capture=self._capture_pre,
            delivery="lossless",
            capacity=64,
        )
        self.post = SamplingMonitor(
            RisingEdge(ports.clock),
            capture=self._capture_post,
            delivery="lossless",
            capacity=64,
        )
        self.monitors = (self.pre, self.post)

    def _capture_pre(self, event):
        return decode_sample(self.ports.sample(), phase="comb_stable")

    def _capture_post(self, event):
        return decode_sample(self.ports.sample(), phase="rising_stable")

    async def recv_pre(self) -> PortSnapshot:
        transfer = await self.pre.recv()
        return transfer.value

    async def recv_post(self) -> PortSnapshot:
        transfer = await self.post.recv()
        return transfer.value
