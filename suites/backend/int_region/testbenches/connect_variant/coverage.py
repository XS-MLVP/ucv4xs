from toffee import Bin, CoverGroupDef, CoverPointDef


PIPE = CoverGroupDef("pipe", (
    CoverPointDef("event", {
        "load": Bin.values(1), "replace": Bin.values(3),
        "idle": Bin.values(0), "stall": Bin.values(8),
        "consume": Bin.values(2), "flush": Bin.values(4),
        "reset": Bin.values(5), "collision": Bin.values(6),
    }, description="[CK-LOAD=load, CK-LOAD=replace, CK-HOLD=idle, CK-HOLD=stall, CK-POP=consume, CK-KILL=flush, CK-KILL=reset, CK-KILL=collision] 实际输入事件及沿前占用"),
    CoverPointDef("valid", {"empty": Bin.values(0), "full": Bin.values(1)},
                  description="[CK-LOAD, CK-HOLD, CK-POP, CK-KILL] 沿后实测有效位"),
))


class PipeCoverage:
    def __init__(self):
        self.group = PIPE.instantiate("pipe.events")

    def observe(self, request, before, after):
        if request.reset:
            event = 5
        elif request.flush:
            event = 6 if request.word is not None else 4
        elif request.word is not None:
            event = 3 if request.pop else 1
        elif request.pop:
            event = 2
        else:
            event = 8 if before is not None else 0
        self.group.sample({"event": event, "valid": int(after is not None)})
