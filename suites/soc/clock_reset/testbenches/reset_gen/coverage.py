from itertools import product

from toffee import Bin, CoverGroupDef, CoverPointDef

from .transactions import ResetLevels


def transition(remaining: int, levels: ResetLevels) -> str:
    return (f"left{remaining}_sys{int(levels.system)}_logic{int(levels.logic)}"
            f"_select{int(levels.use_logic)}_scan{int(levels.scan)}")


def checked_transitions():
    names = [transition(remaining, ResetLevels(*controls))
             for remaining in range(4) for controls in product((False, True), repeat=4)]
    point = CoverPointDef("transition", {name: Bin.values(name) for name in names})
    return CoverGroupDef("reset_gen.checked", (point,)).instantiate("clock_reset.reset_gen")
