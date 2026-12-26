from toffee import Bin, CoverGroupDef, CoverPointDef

from .model import ADDRESSES


def checked_accesses():
    names = [f"file{slot}_{address:x}_{op}" for slot in range(9) for address in ADDRESSES
             for op in ("read", 1, 2, 3)]
    point = CoverPointDef("access", {name: Bin.values(name) for name in names})
    return CoverGroupDef("imsic.checked", (point,)).instantiate("aia.imsic")
