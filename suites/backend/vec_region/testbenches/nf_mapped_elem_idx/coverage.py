from toffee import Bin, CoverGroupDef, CoverPointDef

MAPPING = CoverGroupDef("FG-MAP", (
    CoverPointDef("pair", {
        f"nf{nf}_oh{oh}": Bin.values(16 * nf + oh)
        for nf in range(8) for oh in (1, 2, 4, 8)
    }, description="[CK-VECTOR] FC-RANGE observed nf and one-hot EEW"),
), description="[FG-MAP] FC-RANGE stable input snapshot")


class MappingCoverage:
    def __init__(self):
        self.group = MAPPING.instantiate("mapping")

    def observe(self, snapshot):
        """Count stable pin pairs immediately before CK-VECTOR."""
        self.group.sample({"pair": 16 * snapshot.nf + snapshot.oh})
