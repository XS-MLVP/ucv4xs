from toffee import Bin, CoverGroupDef, CoverPointDef

from .transactions import Element


def case(element: Element) -> str:
    return f"e{element.size_bytes * 8}_index{element.index}"


def checked_elements():
    names = (case(Element(index, size)) for size in (1, 2, 4, 8) for index in range(128))
    point = CoverPointDef("element", {name: Bin.values(name) for name in names})
    return CoverGroupDef("get_e8_offset_in_vreg.checked", (point,)).instantiate("vec_region.offset")
