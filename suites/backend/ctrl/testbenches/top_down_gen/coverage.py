from itertools import product

from toffee import Bin, CoverGroupDef, CoverPointDef

from .model import classification


def checked_windows():
    names = (f"{kind}_{mask}" for kind, mask in product(("load", "store", "suppressed", "busy"), range(64)))
    point = CoverPointDef("window", {name: Bin.values(name) for name in names})
    return CoverGroupDef("top_down_gen.checked", (point,)).instantiate("ctrl.top_down_gen")


def label(earlier, issued, current):
    mask = sum(int(bit) << offset for offset, bit in enumerate(vars(current.memory).values()))
    return f"{classification(earlier, issued)}_{mask}"
