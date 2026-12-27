"""Sample settled output values before comparison, once per vector."""
from toffee import Bin, CoverGroupDef, CoverPointDef


CMD = CoverGroupDef("FC_CMD", (
    CoverPointDef("array", {"zero": Bin.values(0), "ones": Bin.values((1 << 8) - 1)},
                  description="[CK-CMD] FC-CMD settled DUT array"),
    CoverPointDef("all", {"zero": Bin.values(0), "ones": Bin.values(1)},
                  description="[CK-CMD] FC-CMD settled DUT all"),
    CoverPointDef("req", {"zero": Bin.values(0), "ones": Bin.values(1)},
                  description="[CK-CMD] FC-CMD settled DUT req"),
    CoverPointDef("writeen", {"zero": Bin.values(0), "ones": Bin.values(1)},
                  description="[CK-CMD] FC-CMD settled DUT writeen"),
    CoverPointDef("readen", {"zero": Bin.values(0), "ones": Bin.values(1)},
                  description="[CK-CMD] FC-CMD settled DUT readen"),
))

DATA = CoverGroupDef("FC_DATA", (
    CoverPointDef("be", {"zero": Bin.values(0), "ones": Bin.values((1 << 76) - 1)},
                  description="[CK-DATA] FC-DATA settled DUT be"),
    CoverPointDef("addr", {"zero": Bin.values(0), "ones": Bin.values((1 << 10) - 1)},
                  description="[CK-DATA] FC-DATA settled DUT addr"),
    CoverPointDef("addr_rd", {"zero": Bin.values(0), "ones": Bin.values((1 << 10) - 1)},
                  description="[CK-DATA] FC-DATA settled DUT addr_rd"),
    CoverPointDef("indata", {"zero": Bin.values(0), "ones": Bin.values((1 << 192) - 1)},
                  description="[CK-DATA] FC-DATA settled DUT indata"),
))

RETURN = CoverGroupDef("FC_RETURN", (
    CoverPointDef("ack", {"zero": Bin.values(0), "ones": Bin.values(1)},
                  description="[CK-RETURN] FC-RETURN settled DUT ack"),
    CoverPointDef("outdata", {"zero": Bin.values(0), "ones": Bin.values((1 << 192) - 1)},
                  description="[CK-RETURN] FC-RETURN settled DUT outdata"),
))

# Project only for coverage. Preserve raw vectors in the checker.
INTERACTION = CoverGroupDef("control_pairs", (
    CoverPointDef("req_ack", {str(n): Bin.values(n) for n in range(4)},
                  description="[CK-CMD] [CK-RETURN] settled req and ack levels"),
    CoverPointDef("write_read", {str(n): Bin.values(n) for n in range(4)},
                  description="[CK-CMD] settled writeen and readen levels"),
))


class OutputCoverage:
    def __init__(self):
        self.cmd = CMD.instantiate("frontend.command")
        self.data = DATA.instantiate("frontend.payload")
        self.response = RETURN.instantiate("frontend.response")
        self.controls = INTERACTION.instantiate("frontend.controls")

    def sample(self, actual):
        self.cmd.sample(actual)
        self.data.sample(actual)
        self.response.sample(actual)
        self.controls.sample({
            "req_ack": 2 * actual["req"] + actual["ack"],
            "write_read": 2 * actual["writeen"] + actual["readen"],
        })
