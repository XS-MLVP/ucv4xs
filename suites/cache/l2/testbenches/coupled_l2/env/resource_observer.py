"""Read-only checks of the four child interfaces and their registered parent."""

from collections import deque


class ResourceObserver:
    def __init__(self, replay, *, performance):
        self.replay = replay
        self.history = deque()
        self.nonzero = set()
        self.performance = performance
        self.samples = 0
        self.paths = []
        for lane in range(4):
            root = f"CoupledL2Dut_top.CoupledL2.slices_{lane}."
            fields = [(f"io_perf_{i}_value", f"io_perf_{17*lane+i+1}_value")
                      for i in range(17) if i != 2] if performance else [("io_l2Miss", "io_l2Miss")]
            for child, parent in fields:
                signal = replay.dut.GetInternalSignal(root + child)
                if signal is None:
                    raise ValueError(f"unobservable child output {root + child}")
                self.paths.append((lane, signal, parent))

    def observe(self, edge):
        current = {}
        for lane, pin, parent in self.paths:
            val = int(pin.value)
            if val:
                self.nonzero.add(lane)
            current[parent] = current.get(parent, 0) | val
        self.history.append(current)
        if len(self.history) > (2 if self.performance else 1):
            for parent, expected in self.history.popleft().items():
                actual = self.replay.value(parent)
                assert actual == expected, (edge, parent, actual, expected)
            self.samples += 1
