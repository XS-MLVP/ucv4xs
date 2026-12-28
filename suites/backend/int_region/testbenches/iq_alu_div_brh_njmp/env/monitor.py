"""Immutable output sampling for IssueQueueAluDivBrhNjmp."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CycleSample:
    """All public output groups captured at one clock edge."""

    flat: object
    deq_0: object
    deq_1: object
    og1_0: object
    og1_1: object

    def int(self, field):
        return self.flat[field].as_int()

    def deq(self, port, field):
        bundle = self.deq_0 if port == 0 else self.deq_1
        return bundle[field].as_int()

    def deq_valid(self, port):
        return bool(self.deq(port, "valid"))

    def ready(self):
        return bool(self.int("enq_0_ready"))


class IssueQueueMonitor:
    """Read a coherent immutable snapshot of all observable channels."""

    def __init__(self, bundles):
        self.bundles = bundles

    def capture(self):
        outputs = self.bundles.outputs
        return CycleSample(
            flat=outputs.flat.sample(),
            deq_0=outputs.deq_0.sample(),
            deq_1=outputs.deq_1.sample(),
            og1_0=outputs.og1_0.sample(),
            og1_1=outputs.og1_1.sample(),
        )
