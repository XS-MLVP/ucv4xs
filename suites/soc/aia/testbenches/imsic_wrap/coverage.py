from toffee import Bin, CoverGroupDef, CoverPointDef


MACHINE_TOPEI = CoverGroupDef("machine_topei", (
    CoverPointDef("value", {
        "empty": Bin.values(0),
        "id2": Bin.values(0x00020002),
        "id7": Bin.values(0x00070007),
    }, description="[CK-PRIORITY] Stable machine TOPEI sampled during a configured file comparison"),
))


class PriorityCoverage:
    def __init__(self):
        self.group = MACHINE_TOPEI.instantiate("imsic.machine_topei")

    def sample(self, observed):
        self.group.sample({"value": observed})
