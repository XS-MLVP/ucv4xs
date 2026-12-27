"""Observed pre-edge occupancy and controls, then post-edge validity.

FC-OVER has no legal trigger established. Keep it outside scored bins
until the upstream permission contract is available.
"""
from toffee import Bin, CoverGroupDef, CoverPointDef


TRANSFER = CoverGroupDef("transfer", (
    CoverPointDef("event", {
        "idle": Bin.values(0), "load": Bin.values(2),
        "hold": Bin.values(4), "pop": Bin.values(5), "swap": Bin.values(7),
    }, description="[CK-LOAD] [CK-HOLD] [CK-POP] [CK-SWAP] pre-edge valid, input valid, fire"),
    CoverPointDef("valid", {"empty": Bin.values(0), "occupied": Bin.values(1)},
                  description="[FC-LOAD FC-HOLD FC-POP FC-SWAP] observed post-edge io_out_valid"),
))

CANCEL = CoverGroupDef("cancel", (
    CoverPointDef("history", {
        "reset_empty": Bin.values(0), "reset_full": Bin.values(1),
        "flush_empty": Bin.values(2), "flush_full": Bin.values(3),
    }, description="[CK-RESET] [CK-FLUSH] occupancy before asserting cancellation"),
    CoverPointDef("post_valid", {"cleared": Bin.values(0)},
                  description="Observed validity after cancellation. Checker also checks two idle cycles."),
    CoverPointDef("cause", {"reset": Bin.values(1), "flush": Bin.values(2)},
                  description="[CK-RESET] [CK-FLUSH] observed reset or synchronous flush"),
))


class PipeCoverage:
    """One sample per monitored cycle after initialization, before checking."""

    def __init__(self, *, capture=True):
        self.transfer = TRANSFER.instantiate("pipe.transfer", capture=capture)
        self.cancel = CANCEL.instantiate("pipe.cancel", capture=capture)

    def sample(self, *, before, incoming, fire, reset, flush, after):
        """Use actual validity before driving and after the rising edge."""
        if reset or flush:
            cause = 1 if reset else 2
            self.cancel.sample({
                "cause": cause, "history": 2 * (cause - 1) + before,
                "post_valid": after,
            })
        else:
            self.transfer.sample({
                "event": (before << 2) | (incoming << 1) | fire,
                "valid": after,
            })
