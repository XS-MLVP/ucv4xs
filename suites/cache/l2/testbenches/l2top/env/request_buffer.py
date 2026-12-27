"""Sample the real slice-0 RequestBuffer allocation and wait state."""

from .cache_stream import _registered_pins
from .prefetch import L2


class RequestBufferMonitor:
    def __init__(self, dut, slots):
        self.slots = slots
        self.fields = ("valid", "task_tag", "task_set", "task_sourceId", "timer", "waitMS", "waitMP", "rdy")
        names = (
            "io_in_valid", "io_in_ready", "io_in_bits_tag", "io_in_bits_set", "io_in_bits_sourceId",
            "doFlow", "alloc", "io_out_valid", "io_out_ready",
            "io_out_bits_tag", "io_out_bits_set", "io_out_bits_sourceId",
            *(f"buffer_{slot}_{field}" for slot in range(slots) for field in self.fields),
        )
        self.pins = _registered_pins(dut, L2 + "slices_0.reqBuf.", names)
        self.samples = []
        self.routing = {}
        self.outgoing = {}

    def sample(self, edge):
        def get(name):
            return int(self.pins[name].value)

        outgoing = None
        if get("io_out_valid") and get("io_out_ready"):
            outgoing = tuple(get("io_out_bits_" + field) for field in ("tag", "set", "sourceId"))
            self.outgoing[edge] = outgoing

        ingress = None
        if get("io_in_valid") and get("io_in_ready"):
            ingress = tuple(get("io_in_bits_" + field) for field in ("tag", "set", "sourceId"))
            self.routing[edge] = (get("doFlow"), get("alloc"), outgoing)
        slots = tuple(tuple(get(f"buffer_{slot}_{field}") for field in self.fields) for slot in range(self.slots))
        if ingress or any(slot[0] for slot in slots):
            self.samples.append((edge, ingress, slots))
