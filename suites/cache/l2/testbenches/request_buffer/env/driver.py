"""One send represents one physical edge, even when ingress stalls."""

from dataclasses import asdict

from suites.cache.l2.testbenches.request_buffer.coverage import Feedback, PipelineTask

from .bundle import PORTS
from suites.cache.l2.testbenches.request_buffer.transactions import Request, Window


_IDLE_PAYLOAD = Request(0, 0, 0, size=0, opcode=0)

FEEDBACK_FIELDS = {
    "channel": "channel",
    "set": "set",
    "reqTag": "req_tag",
    "willFree": "will_free",
    "needRelease": "need_release",
    "metaTag": "meta_tag",
    "dirHit": "directory_hit",
    "isAcqOrPrefetch": "acq_or_prefetch",
    "isPrefetch": "prefetch",
    "param": "param",
    "mergeA": "merge_a",
    "w_grantlast": "grant_last",
    "w_grant": "grant",
}


def encode_window(window: Window) -> dict[str, int]:
    """Map transaction fields to the complete non-clock pin image."""
    values = {"reset": window.reset, "io_out_ready": window.ready,
              "io_in_valid": window.request is not None}
    payload = window.request or window.idle_payload or _IDLE_PAYLOAD
    for key, value in asdict(payload).items():
        values["io_in_bits_" + key] = value
    for i, row in enumerate(window.feedback):
        if not isinstance(row, Feedback):
            raise TypeError(f"feedback[{i}] must be a Feedback")
        prefix = f"io_mshrInfo_{i}_"
        values[prefix + "valid"] = row.valid
        for word, field in FEEDBACK_FIELDS.items():
            values[prefix + "bits_" + word] = getattr(row, field)
    for i in range(2):
        values[f"io_mainPipeBlock_{i}"] = window.blocks[i]
        values[f"io_pipeStatusVec_{i}_valid"] = window.pipes[i]
    values["io_s1Entrance_valid"] = window.s1 is not None
    values["io_s1Entrance_bits_set"] = window.s1 if window.s1 is not None else window.idle_s1_set
    values["io_taskFromArb_s2_valid"] = window.s2 is not None
    s2 = window.s2 if window.s2 is not None else window.idle_s2
    values["io_taskFromArb_s2_bits_set"] = s2.set
    values["io_taskFromArb_s2_bits_channel"] = s2.channel
    values["io_taskFromArb_s2_bits_mshrTask"] = s2.mshr_task
    return values


class WindowDriver:
    # A ready/valid send-until-accepted would hide independent sideband edges.
    def __init__(self, bundle):
        self.bundle = bundle
        self.names = {name for name, (_, writable) in PORTS.items()
                      if writable and name != "clock"}
        bundle.claim(self, self.names)
        self.closed = False

    def close(self):
        if not self.closed:
            for name in self.names:
                del self.bundle.owners[name]
            self.closed = True

    def drive(self, window: Window, *, diagnostic=False):
        if self.closed:
            raise RuntimeError("RequestBuffer driver is closed")
        if not isinstance(window, Window):
            raise TypeError("drive requires a Window")
        if window.request is not None and window.idle_payload is not None:
            raise ValueError("idle_payload requires an invalid ingress window")
        for field in ("request", "idle_payload"):
            payload = getattr(window, field)
            if payload is not None and not isinstance(payload, Request):
                raise TypeError(f"{field} must be a Request")
        for field, count in (("feedback", 16), ("blocks", 2), ("pipes", 2)):
            vector = getattr(window, field)
            if not isinstance(vector, tuple) or len(vector) != count:
                raise ValueError(f"{field} requires a tuple of {count} values")
        if window.s2 is not None and not isinstance(window.s2, PipelineTask):
            raise TypeError("s2 must be a PipelineTask")
        if not isinstance(window.idle_s2, PipelineTask):
            raise TypeError("idle_s2 must be a PipelineTask")
        values = encode_window(window)
        if self.names != values.keys():
            raise ValueError(f"unbound inputs {self.names ^ values.keys()}")
        for name, value in values.items():
            width = PORTS[name][0]
            if (not isinstance(value, int)
                    or (isinstance(value, bool) and width != 1)
                    or not 0 <= value < 1 << width):
                raise ValueError(
                    f"out of range {name}: {value!r} (expected unsigned {width}-bit value)"
                )
        # MSHR.scala:1306–1308,1343,1351–1358 defines these relations.
        if not diagnostic:
            for i, row in enumerate(window.feedback):
                if not row.valid:
                    continue
                if row.will_free and (not row.grant or not row.grant_last or row.need_release):
                    raise ValueError(
                        f"feedback[{i}]: valid will_free requires both Grants and no pending release"
                    )
                if row.prefetch and not row.acq_or_prefetch:
                    raise ValueError(f"feedback[{i}]: prefetch requires acq_or_prefetch")
        for name, value in values.items():
            self.bundle.pins[name].ImmSet(int(value))
        return values
