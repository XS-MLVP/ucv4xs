"""Observed o_reset levels within each exercised contract family."""
from toffee import Bin, CoverGroupDef, CoverPointDef

SELECT = CoverGroupDef("FG-SELECT", (
    CoverPointDef("o_reset", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="[CK-SELECT] FC-SELECT 实测稳定相和沿后 o_reset"),
))

RELEASE = CoverGroupDef("FG-RELEASE", (
    CoverPointDef("o_reset", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="[CK-RELEASE] FC-RELEASE 实测稳定相和沿后 o_reset"),
))

SCAN = CoverGroupDef("FG-SCAN", (
    CoverPointDef("o_reset", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="[CK-SCAN] FC-SCAN 实测稳定相和沿后 o_reset"),
))


class ResetCoverage:
    def __init__(self):
        self.select = SELECT.instantiate("reset.select")
        self.release = RELEASE.instantiate("reset.release")
        self.scan = SCAN.instantiate("reset.scan")

    def observe(self, family, actual):
        value = {"o_reset": actual}
        if family == "SELECT":
            self.select.sample(value)
        elif family == "RELEASE":
            self.release.sample(value)
        elif family == "SCAN":
            self.scan.sample(value)
        else:
            raise ValueError(family)
