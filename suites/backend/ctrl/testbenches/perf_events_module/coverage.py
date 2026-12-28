"""Sample control and field classes from actual CSR bus snapshots."""

from toffee import Bin, CoverGroupDef, CoverPointDef


STATE = CoverGroupDef("state", (
    CoverPointDef("control", {"reset": Bin.values(2), "collision": Bin.values(3),
                              "idle": Bin.values(0), "write": Bin.values(1)},
                  description="[CK-RESET, CK-HOLD] reset and write enable pair"),
))

WRITE = CoverGroupDef("write", (
    CoverPointDef("payload", {"clear": Bin.values(0), "events": Bin.values(1),
                              "flags": Bin.values(2), "both": Bin.values(3)},
                  description="[CK-DATA] nonzero flags and events on enabled writes"),
    CoverPointDef("legal_mask", {
        "none": Bin.values(0), "low": Bin.values(1), "middle": Bin.values(2),
        "high": Bin.values(4), "low_middle": Bin.values(3),
        "outer": Bin.values(5), "upper": Bin.values(6), "all": Bin.values(7)},
        description="[CK-OP] legal operation slots on enabled writes"),
))

READ = CoverGroupDef("read", (
    CoverPointDef("reserved", {"zero": Bin.values(0), "ones": Bin.values(7)},
                  description="[CK-MASK] reserved input bits on writes with readback"),
))


class BusCoverage:
    def __init__(self):
        self.state = STATE.instantiate("csr.state")
        self.write = WRITE.instantiate("csr.write")
        self.read = READ.instantiate("csr.read")

    def sample(self, reset, wen, data):
        """Consume the monitor snapshot paired with the post-edge comparison."""
        self.state.sample({"control": (reset << 1) | wen})
        if reset or not wen:
            return
        flags = int(bool(data >> 58))
        events = int(bool(data & ((1 << 40) - 1)))
        legal = sum(1 << i for i in range(3)
                    if (data >> (40 + 5 * i)) & 31 in (0, 1, 2, 4))
        self.write.sample({"payload": 2 * flags + events, "legal_mask": legal})
        self.read.sample({"reserved": (data >> 55) & 7})
