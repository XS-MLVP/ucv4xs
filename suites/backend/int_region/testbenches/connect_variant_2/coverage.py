"""Classify settled monitor snapshots before checker comparisons.

Each bin needs one hit. Flush uses 4*prior_valid + 2*fire + input_valid.
Only occupied slots may fire. Overwrite without flush is diagnostic because
producer permission is unknown. Payload identity belongs to matrix D checks.
"""
from toffee import Bin, CoverGroupDef, CoverPointDef


CANCEL = CoverGroupDef("cancel", (
    CoverPointDef("reset", {"empty": Bin.values(0), "full": Bin.values(1)},
                  description="[CK-RESET] pre-reset occupancy followed by invalid"),
    CoverPointDef("flush", {
        "empty": Bin.values(0), "incoming": Bin.values(1),
        "occupied": Bin.values(4), "overwrite": Bin.values(5),
        "consume": Bin.values(6), "both": Bin.values(7)},
        description="[CK-FLUSH] invalid after occupancy/fire/input cross"),
), description="FG-CANCEL reset and flush responses")

TRANSFER = CoverGroupDef("transfer", (
    CoverPointDef("load", {"accepted": Bin.values(1)},
                  description="[CK-LOAD] empty slot receives valid data"),
    CoverPointDef("hold", {"idle": Bin.values(0), "occupied": Bin.values(1)},
                  description="[CK-HOLD] stable valid on idle cycle"),
    CoverPointDef("pop", {"empty": Bin.values(1)},
                  description="[CK-POP] consumed without refill and invalid"),
    CoverPointDef("swap", {"full": Bin.values(1)},
                  description="[CK-SWAP] concurrent refill and valid"),
    CoverPointDef("over", {"pressure": Bin.values(1)}, weight=0,
                  description="[CK-OVER] diagnostic full write without consume"),
), description="FG-TRANSFER observed occupancy changes")


class PipeCoverage:
    def __init__(self, capture=True):
        self.cancel = CANCEL.instantiate("pipe_cancel", capture=capture)
        self.transfer = TRANSFER.instantiate("pipe_transfer", capture=capture)

    def sample(self, *, prior, reset, flush, fire, offered, valid):
        """Use observed bits only. -1 leaves unrelated points unhit."""
        code = 4 * int(prior) + 2 * int(fire) + int(offered)
        self.cancel.sample({
            "reset": int(prior) if reset and not valid else -1,
            "flush": code if not reset and flush and not valid else -1,
        })
        if reset or flush:
            return
        self.transfer.sample({
            "load": int(code == 1 and valid),
            "hold": int(valid) if code in (0, 4) and prior == valid else -1,
            "pop": int(code == 6 and not valid),
            "swap": int(code == 7 and valid),
            "over": int(code == 5 and valid),
        })
