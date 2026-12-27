"""Full-width event observations after pipeline fill, before comparison."""
from toffee import Bin, CoverGroupDef, CoverPointDef

BINARY = {"absent": Bin.values(0), "present": Bin.values(1)}

EXEC = CoverGroupDef("FG-EXEC", (
    CoverPointDef("event0", BINARY, description="[CK-EXEC] FC-EXEC 实测沿后事件值"),
))

LOAD = CoverGroupDef("FG-LOAD", (
    CoverPointDef("event1", BINARY, description="[CK-LOAD] FC-LOAD 实测沿后事件值"),
    CoverPointDef("event3", BINARY, description="[CK-L1] FC-L1 实测沿后事件值"),
    CoverPointDef("event4", BINARY, description="[CK-L2] FC-L2 实测沿后事件值"),
    CoverPointDef("event5", BINARY, description="[CK-L3] FC-L3 实测沿后事件值"),
))

STORE = CoverGroupDef("FG-STORE", (
    CoverPointDef("event2", BINARY, description="[CK-STORE] FC-STORE 实测沿后事件值"),
))

CONTEXT = CoverGroupDef("context", (
    CoverPointDef("total", {"below": Bin.values(3), "edge": Bin.values(4)},
                  description="Driven issue boundary at current edge"),
    CoverPointDef("full", {str(i): Bin.values(i) for i in range(4)},
                  description="SQ + 2*SB at qualified store opportunity"),
))

DEPTH = CoverGroupDef("depth", (
    CoverPointDef("depth", {str(i): Bin.values(i) for i in range(4)},
                  description="Observed highest miss during actual load"),
))


class EventCoverage:
    def __init__(self):
        self.execution = EXEC.instantiate("execution")
        self.loads = LOAD.instantiate("loads")
        self.stores = STORE.instantiate("stores")
        self.context = CONTEXT.instantiate("store_context")
        self.depth = DEPTH.instantiate("miss_depth")

    def sample(self, actual, opportunity):
        self.execution.sample({"event0": actual[0]})
        self.loads.sample({f"event{i}": actual[i] for i in (1, 3, 4, 5)})
        self.stores.sample({"event2": actual[2]})
        if actual[1]:
            self.depth.sample({"depth": sum(actual[3:])})
        if opportunity is not None:
            total, full = opportunity
            self.context.sample({"total": total, "full": full})
