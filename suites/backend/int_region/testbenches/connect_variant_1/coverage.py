"""Single-slot coverage classified from sampled controls and prior occupancy."""
from toffee import Bin, CoverGroupDef, CoverPointDef


CANCEL = CoverGroupDef("cancel", (
    CoverPointDef("cause", {"reset": Bin.values(0), "flush": Bin.values(1),
                             "flush_swap": Bin.values(2)},
                  description="CK-RESET CK-FLUSH sampled cancellation"),
), description="FG-CANCEL control events")


TRANSFER = CoverGroupDef("transfer", (
    CoverPointDef("event", {
        "load": Bin.values(0), "hold": Bin.values(1),
        "pop": Bin.values(2), "swap": Bin.values(3),
    }, description="CK-LOAD CK-HOLD CK-POP CK-SWAP sampled transaction"),
), description="FG-TRANSFER uncancelled input history")


OBSERVED = CoverGroupDef("observed", (
    CoverPointDef("valid", {"empty": Bin.values(0), "full": Bin.values(1)},
                  description="CK-HOLD actual valid before checker comparison"),
), description="DUT post-edge occupancy")


def recorder():
    cancel = CANCEL.instantiate("pipe.cancel")
    transfer = TRANSFER.instantiate("pipe.transfer")
    observed = OBSERVED.instantiate("pipe.observed")

    def record(beat, occupied, valid):
        observed.sample({"valid": valid})
        if beat.reset or beat.flush:
            cancel.sample({"cause": 0 if beat.reset else 2 if beat.fire and beat.valid else 1})
        elif beat.fire:
            transfer.sample({"event": 3 if beat.valid else 2})
        elif beat.valid or occupied:
            transfer.sample({"event": 0 if beat.valid else 1})

    return record
