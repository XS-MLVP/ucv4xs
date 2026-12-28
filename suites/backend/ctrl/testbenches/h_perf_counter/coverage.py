"""Coverage of accepted configurations aligned with their due output."""

from toffee import Bin, CoverGroupDef, CoverPointDef


def point(name, values, description):
    return CoverPointDef(name, {f"v{x}": Bin.values(x) for x in values},
                         description=description)


SELECTION = CoverGroupDef("FG-SEL", tuple(
    point(f"slot{i}", range(27), "[CK-SEL] FC-SEL accepted selector")
    for i in range(4)
))

OPERATIONS = CoverGroupDef("FG-OP", tuple(
    point(f"node{i}", (0, 1, 2, 4), "[CK-OP] FC-OP accepted operation")
    for i in range(3)
) + (
    point("combination", (a | b << 5 | c << 10
                          for a in (0, 1, 2, 4)
                          for b in (0, 1, 2, 4)
                          for c in (0, 1, 2, 4)),
          "[CK-OP] accepted three-node encoding in S-OPS"),
))

PIPELINE = CoverGroupDef("FG-PIPE", (
    point("first", (0, 1), "[CK-PIPE] FC-PIPE first or subsequent due sample"),
    point("result", (0, 63), "[CK-PIPE] FC-PIPE observed output boundaries"),
))


class EventCoverage:
    """Monitor supplies the accepted word and its aligned output before comparison."""

    def __init__(self):
        self.selection = SELECTION.instantiate("hpc.selection")
        self.operations = OPERATIONS.instantiate("hpc.operations")
        self.pipeline = PIPELINE.instantiate("hpc.pipeline")

    def sample(self, accepted_word: int, actual: int, first: bool):
        self.selection.sample({
            f"slot{i}": (accepted_word >> (10 * i)) & 31 for i in range(4)
        })
        codes = (accepted_word >> 40) & 0x7fff
        self.operations.sample({
            "combination": codes,
            **{f"node{i}": (codes >> (5 * i)) & 31 for i in range(3)},
        })
        self.pipeline.sample({"first": int(first), "result": actual})
