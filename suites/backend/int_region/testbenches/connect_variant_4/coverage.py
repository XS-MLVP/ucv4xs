"""Transaction coverage from sampled controls and observed output.
FG-PERMIT remains a protocol gap until overwrite permission is known.
"""
from toffee import Bin, CoverGroupDef, CoverPointDef


TRANSFER = CoverGroupDef("FG-TRANSFER", (
    CoverPointDef("event", {
        "load": Bin.values(1), "replace": Bin.values(2),
        "hold": Bin.values(3), "pop": Bin.values(4), "idle": Bin.values(0),
    }, description="[CK-LOAD, CK-HOLD, CK-POP] sampled inputs and prior occupancy"),
    CoverPointDef("valid", {"empty": Bin.values(0), "full": Bin.values(1)},
                  description="[CK-HOLD] observed post-edge io_out_valid"),
))

CLEAR = CoverGroupDef("FG-CLEAR", (
    CoverPointDef("cause", {
        "reset": Bin.values(0), "flush": Bin.values(1),
        "flush_write": Bin.values(2), "flush_pop": Bin.values(3),
        "flush_replace": Bin.values(4),
    }, description="[CK-RESET, CK-FLUSH] sampled reset or flush with write and consumption"),
))


class PipeCoverage:
    """Called once before comparison with one monitor snapshot per edge."""

    def __init__(self):
        self.transfer = TRANSFER.instantiate("pipe.transfer")
        self.clear = CLEAR.instantiate("pipe.clear")

    def sample(self, *, occupied, reset, flush, write, pop, valid):
        if reset or flush:
            cause = 0 if reset else 1 + int(write) + 2 * int(pop)
            self.clear.sample({"cause": cause})
            return
        if write:
            if occupied and not pop:
                raise ValueError("Overwrite permission unresolved")
            event = 2 if pop else 1
        elif pop:
            event = 4
        else:
            event = 3 if occupied else 0
        self.transfer.sample({"event": event, "valid": int(valid)})
