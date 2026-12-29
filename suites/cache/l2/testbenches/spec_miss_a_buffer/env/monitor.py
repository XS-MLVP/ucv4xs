"""Immutable settled capture, once per explicitly requested drive cycle."""

from dataclasses import dataclass

from toffee import CombStable, SamplingMonitor

from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import CycleSample, Enqueue, Payload, Reservation, ResetSample, Resolve

from .bundle import PAYLOAD_FIELDS


@dataclass(frozen=True)
class Capture:
    reset: bool
    cycle: CycleSample

    def asserted_reset(self):
        sample = self.cycle
        return ResetSample(
            self.reset, sample.enq is not None, sample.enq_ready, sample.deq is not None,
            sample.deq_ready, tuple(slot.valid for slot in sample.resolve), sample.notice,
        )


class CycleMonitor(SamplingMonitor):
    """Capture input and output together, before the owner issues the next rise."""

    def __init__(self, bundle):
        self._read = bundle.read
        self._edge = 0
        super().__init__(CombStable(), capture=self._capture, capacity=2)

    def _payload(self, bus):
        values = {}
        for attr, _, width in PAYLOAD_FIELDS:
            value = self._read(f"{bus}.{attr}")
            values[attr] = bool(value) if width == 1 else value
        return Payload(**values)

    def _capture(self, event):
        self._edge += 1
        read = self._read
        reset = bool(read("reset"))
        enq = None
        if read("enq.valid"):
            enq = Enqueue(
                self._payload("enq"), bool(read("enq.speculative")), bool(read("enq.committed")),
                Reservation(read("enq.owner"), read("enq.id")),
            )
        deq = self._payload("deq") if read("deq.valid") else None
        if deq is not None and not reset and read("deq.keyword") != 0:
            raise AssertionError("SpecMissABuffer must clear echo_isKeyword on valid data")
        resolve = tuple(
            Resolve(bool(read(f"resolve.{i}.valid")), read(f"resolve.{i}.id"),
                    bool(read(f"resolve.{i}.commit")))
            for i in range(3)
        )
        return Capture(
            reset,
            CycleSample(
                self._edge, enq, bool(read("enq.ready")), resolve,
                tuple(bool(read(f"notice.{i}")) for i in range(3)), deq,
                bool(read("deq.ready")),
            ),
        )
