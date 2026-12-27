"""The sole writer of RequestArb data/control inputs during Execution."""

from suites.cache.l2.testbenches.request_arb.transactions import Feedback, Task
from .bundle import INPUTS, SOURCE_PREFIX, TASK_WIDTHS, MSINFO_WIDTHS


IDLE_TASK_FIELDS = dict.fromkeys(TASK_WIDTHS, 0)


class RequestArbDriver:
    def __init__(self, bundle):
        self._bundle = bundle
        self._owner = object()
        bundle.claim(self._owner, INPUTS - {"clock"})
        self.offers = {}
        self.feedback = Feedback()

    def present(self, source, task: Task):
        if source not in SOURCE_PREFIX:
            raise ValueError(f"Unknown source {source}")
        if source in self.offers:
            raise ValueError(f"{source}: existing offer must be accepted or reset")
        self.offers[source] = task

    def retire(self, sources):
        for source in sources:
            del self.offers[source]

    def cancel(self):
        self.offers.clear()

    def apply(self, *, reset=False):
        """Drive complete input levels; omitted offers are explicitly idle."""
        values = {"reset": int(reset), "io_ATag": self.feedback.a_tag,
                  "io_ASet": self.feedback.a_set,
                  "io_dirRead_s1_ready": int(self.feedback.directory_ready),
                  "io_hint_s1QueueFull": int(self.feedback.hint_full)}
        for source, prefix in SOURCE_PREFIX.items():
            task = self.offers.get(source)
            values[prefix + "_valid"] = int(task is not None)
            bits = task.fields if task else self.feedback.invalid_payloads.get(source, IDLE_TASK_FIELDS)
            values.update({prefix + "_bits_" + key: value for key, value in bits.items()})
        for producer in ("MSHRCtl", "MainPipe", "GrantBuffer"):
            prefix = f"io_from{producer}_"
            if producer == "GrantBuffer":
                prefix += "blockSinkReqEntrance_"
            for source in ("A", "B", "C"):
                values[f"{prefix}block{source}_s1"] = int((producer, source) in self.feedback.sink_blocks)
            values[f"{prefix}blockG_s1"] = int(self.feedback.mainpipe_g if producer == "MainPipe"
                                               else producer in self.feedback.unused_g)
        for producer in ("GrantBuffer", "TXDAT", "TXRSP", "TXREQ"):
            values[f"io_from{producer}_blockMSHRReqEntrance"] = int(producer in self.feedback.mshr_blocks)
        for producer in ("TXDAT", "TXRSP"):
            values[f"io_from{producer}_blockSinkBReqEntrance"] = int((producer, "B") in self.feedback.sink_blocks)
        for index in range(16):
            values[f"io_msInfo_{index}_valid"] = self.feedback.msinfo.get((index, "valid"), 0)
            for field in MSINFO_WIDTHS:
                values[f"io_msInfo_{index}_bits_{field}"] = self.feedback.msinfo.get((index, field), 0)
        if values.keys() != INPUTS - {"clock"}:
            raise ValueError("driver input mapping is incomplete")
        self._bundle.drive(self._owner, values)
