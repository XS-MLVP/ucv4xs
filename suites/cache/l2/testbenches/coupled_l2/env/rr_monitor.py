"""Per-engine recent-request write monitor for the demand window."""

import json

LINE_BYTES = 64
VA_BIAS = 0x7F80000000


class RRWrites:
    """Check a fixed group of demand identities at the local RR consumer."""

    def __init__(self, dut, demand_base):
        root = "CoupledL2Dut_top.CoupledL2.prefetcher."
        self.pending = {}
        self.seen = {}
        self.addresses = {demand_base + i * LINE_BYTES for i in range(11, 16)}
        self.pins = {}

        for block in ("pbop", "vbop"):
            names = ["io_train_valid", "io_train_ready", "io_train_bits_tag", "io_train_bits_set",
                     "io_train_bits_source", "rrTable.io_w_valid", "rrTable.io_w_ready",
                     "rrTable.io_w_bits"]
            if block == "vbop":
                names.append("io_train_bits_vaddr")
            pins = {name: dut.GetInternalSignal(root + block + "." + name) for name in names}
            assert all(pin is not None for pin in pins.values()), (block, names)
            self.pins[block] = pins
            self.pending[block] = {}
            self.seen[block] = {}

    def observe(self, edge, demand):
        for block, pins in self.pins.items():
            def get(name):
                return int(pins[name].value)

            bias = VA_BIAS if block == "vbop" else 0
            pending, seen = self.pending[block], self.seen[block]
            if get("io_train_valid") and get("io_train_ready"):
                pa = (get("io_train_bits_tag") << 16) | (get("io_train_bits_set") << 6)
                if pa in self.addresses:
                    assert pa == demand.demand_base + (demand.accepted - 1) * LINE_BYTES
                    assert get("io_train_bits_source") == demand.source, (block, edge, pa)
                    if block == "vbop":
                        assert get("io_train_bits_vaddr") * LINE_BYTES == pa + VA_BIAS
                    assert pa not in pending and pa not in seen, (block, edge, pa)
                    pending[pa] = edge

            if get("rrTable.io_w_valid") and get("rrTable.io_w_ready"):
                pa = get("rrTable.io_w_bits") - bias
                if pa in self.addresses:
                    assert pa in pending and pending[pa] < edge, (block, edge, pa, pending)
                    seen[pa] = (pending.pop(pa), edge)

    def finish(self, record_property):
        for block, seen in self.seen.items():
            assert seen.keys() == self.addresses and not self.pending[block], (block, seen)
        record_property("rr_training_and_write_edges", json.dumps(self.seen))
