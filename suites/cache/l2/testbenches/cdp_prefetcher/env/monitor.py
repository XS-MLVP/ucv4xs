"""Capture a settled pre-edge view and an immutable rising-edge readback."""

from dataclasses import dataclass

from toffee import RisingEdge, SamplingMonitor

from ..transactions import (
    RESP_FIELDS, TRAIN_FIELDS, EdgeSnapshot, L2Request, PmpResponse, PreEdge, TlbRequest,
)


class EdgeCaptureError(AssertionError):
    """The observation pipeline lost a requested edge or sampled it twice."""


@dataclass(frozen=True)
class CapturedEdge:
    snapshot: EdgeSnapshot
    input_levels: tuple[int, ...]


class CDPMonitor:
    def __init__(self, bundle, clock, internal=None):
        self._bundle = bundle
        self._internal = internal
        self._prepared = None
        self._stream = SamplingMonitor(RisingEdge(clock), capture=self._capture, capacity=2)

    def start(self, execution):
        self._stream.start(execution)

    async def aclose(self):
        await self._stream.aclose()

    def prepare(self, edge):
        """Read all pre-edge channels after the frame reaches CombStable."""
        if self._prepared is not None:
            raise EdgeCaptureError("pre-edge snapshot was never consumed by a rising edge")

        def sample(channel, *fields):
            return self._bundle.sample((channel, name) for name in fields)

        def payload(channel, fields):
            valid, *values = sample(channel, "valid", *fields)
            return tuple(values) if valid else None

        offered = []
        for lane in range(4):
            channel = f"detect{lane}"
            data = payload(channel, ("data", "depth", "pf_source", "hit"))
            if data is not None:
                offered.append((channel, data))
        for channel in ("vpn", "filter"):
            data = payload(channel, TRAIN_FIELDS)
            if data is not None:
                offered.append((channel, data))
        for bank in range(3):
            channel = f"mbist{bank}"
            ack, re, we, row, data, mask = sample(channel, "ack", "re", "we", "addr_rd", "wdata", "wmask")
            if ack and (re or we):
                offered.append((channel, (re, we, row, data, mask)))

        reset, enable = sample("control", "reset", "enable")
        tlb_ready, = sample("tlb_request", "ready")
        l2_ready, = sample("l2", "ready")
        tlb = payload("tlb_request", ("vaddr", "prefetch"))
        l2 = payload("l2", ("tag", "set", "vaddr", "need_t", "source", "pf_source", "depth"))
        before = PreEdge(
            tuple(offered), bool(reset), bool(enable), bool(tlb_ready),
            TlbRequest(*tlb) if tlb is not None else None,
            payload("tlb_response", RESP_FIELDS), PmpResponse(*sample("pmp", "ld", "mmio")),
            bool(l2_ready), L2Request(*l2) if l2 is not None else None,
        )
        internal_before = self._internal.sample() if self._internal is not None else None
        self._prepared = edge, before, self._bundle.sample(self._bundle.input_widths), internal_before

    def _capture(self, event):
        prepared, self._prepared = self._prepared, None
        if prepared is None:
            return None
        edge, before, levels, internal_before = prepared
        internal_after = self._internal.sample() if self._internal is not None else None
        return CapturedEdge(
            EdgeSnapshot(edge, event.tick, before,
                         self._bundle.sample((f"mbist{i}", "rdata") for i in range(3)),
                         internal_before, internal_after),
            levels,
        )

    async def receive(self, edge):
        transfer = await self._stream.recv()
        captured = transfer.value
        if captured is None or captured.snapshot.edge != edge:
            observed = None if captured is None else captured.snapshot.edge
            raise EdgeCaptureError(f"edge {edge}: missing or out-of-order pre-edge sample (got {observed})")
        return captured
