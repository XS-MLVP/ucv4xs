"""Read-only TXREQ port sampling and coverage history from observed events."""

import asyncio
from dataclasses import replace

from toffee import RisingEdge

from suites.cache.l2.testbenches.txreq.coverage import Ingress, Observation, Slot, Source

from .bundle import MSHR_FIELDS, OUT_FIELDS, PIPE_FIELDS, SLOTS


class TxreqMonitor:
    """One-shot full-interface sampling for the single TXREQ checker consumer.

    A background ready/valid monitor would split this multi-source edge from
    the queue-history update. Keep Toffee's RisingEdge trigger in Execution's
    clock owner and return one immutable snapshot to checker and coverage.
    """

    def __init__(self, bundle, clock, native_clock):
        self._read = bundle.read
        self._rising = RisingEdge(clock)
        self.half_tick = native_clock.GetHalfTick
        self._samples = asyncio.Queue(maxsize=1)
        self._pending = None
        self._task = None

    def start(self, execution):
        if self._task is not None:
            raise RuntimeError("TXREQ monitor cannot be started twice")
        self._task = asyncio.create_task(self._sample_edges())

    async def aclose(self):
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    async def _sample_edges(self):
        while True:
            event = await self._rising
            pending = self._pending
            if pending is None:
                raise AssertionError("TXREQ monitor observed an unrequested rising edge")
            edge, depth, expected_tick = pending
            try:
                if (event.tick != expected_tick or self.half_tick() != expected_tick
                        or self._read("clock") != 1):
                    raise AssertionError(
                        f"TXREQ edge {edge}: expected rising native tick {expected_tick}, got {event}"
                    )
                sample = self.snapshot(edge, depth)
                self._samples.put_nowait((edge, sample, None))
            except Exception as exc:
                self._samples.put_nowait((edge, None, exc))
                raise
            finally:
                self._pending = None

    def snapshot(self, edge, depth):
        read = self._read

        def payload(prefix, fields, valid):
            return {field: read(f"{prefix}_bits_{field}") for field in fields} if valid else None

        pipe = bool(read("io_pipeReq_valid"))
        mshr = bool(read("io_mshrReq_valid"))
        out = bool(read("io_out_valid"))
        return Observation(
            edge=edge,
            reset=bool(read("reset")),
            pipe_valid=pipe,
            mshr_valid=mshr,
            mshr_ready=bool(read("io_mshrReq_ready")),
            out_valid=out,
            out_ready=bool(read("io_out_ready")),
            block=bool(read("io_toReqArb_blockMSHRReqEntrance")),
            slots=tuple(Slot(bool(read(f"{name}_valid")),
                             bool(read(f"{name}_bits_mshrTask")),
                             read(f"{name}_bits_txChannel")) for name in SLOTS),
            slice_id=read("io_sliceId"),
            observed_depth=depth,
            pipe_payload=payload("io_pipeReq", PIPE_FIELDS, pipe),
            mshr_payload=payload("io_mshrReq", MSHR_FIELDS, mshr),
            out_payload=payload("io_out", OUT_FIELDS, out),
            invalid_pipe_bits=payload("io_pipeReq", PIPE_FIELDS, not pipe),
            invalid_mshr_bits=payload("io_mshrReq", MSHR_FIELDS, not mshr),
        )

    async def observe_edge(self, edge, depth):
        if self._task is None:
            raise RuntimeError("TXREQ monitor is not managed by Execution")
        if self._pending is not None:
            raise RuntimeError("TXREQ monitor already has a pending edge")
        next_rise = self.half_tick() + 1 + self._read("clock")
        self._pending = edge, depth, next_rise
        sampled_edge, sample, error = await self._samples.get()
        if sampled_edge != edge:
            raise AssertionError(f"TXREQ monitor sampled edge {sampled_edge}, expected {edge}")
        if error is not None:
            raise error
        return sample

class PortHistory:
    """Coverage correlation derived from observed port events.

    Depth is inferred from observed enqueue/dequeue events with the documented
    non-full pipe qualification. An inconsistent history suspends depth credit
    until reset. The checker maintains its own independent expected queue.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.depth = 0
        self._ingress = {}

    def head(self, snapshot):
        if not snapshot.out_valid:
            return None
        return self._ingress.get(snapshot.out_payload["txnID"])

    def on_slice(self, slice_id):
        for txn, entry in self._ingress.items():
            if entry is not None and entry.slice_stable and entry.slice_id != slice_id:
                self._ingress[txn] = replace(entry, slice_stable=False)

    def on_edge(self, snapshot):
        if snapshot.reset:
            return
        at_capacity = self.depth == 16
        if self.depth is not None and bool(self.depth) != snapshot.out_valid:
            self.depth = None
        if snapshot.delivers:
            self._ingress.pop(snapshot.out_payload["txnID"], None)
        if snapshot.accepts_mshr:
            source, fields = Source.MSHR, snapshot.mshr_payload
        elif snapshot.pipe_valid and self.depth is not None and not at_capacity:
            source, fields = Source.PIPE, snapshot.pipe_payload
        else:
            source, fields = None, None
        if fields is not None:
            key = fields["txnID"]
            self._ingress[key] = (
                None if key in self._ingress else Ingress(source, fields, snapshot.slice_id, True)
            )
        if self.depth is not None:
            self.depth += int(fields is not None) - int(snapshot.delivers)
