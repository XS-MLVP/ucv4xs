from toffee import Bin, CoverGroupDef, CoverPointDef

from .transactions import Segment


def case(segment: Segment) -> str:
    return f"fields{segment.fields}_e{segment.element_bytes * 8}"


def checked_segments():
    names = (case(Segment(fields, size)) for size in (1, 2, 4, 8) for fields in range(1, 9))
    point = CoverPointDef("segment", {name: Bin.values(name) for name in names})
    return CoverGroupDef("nf_mapped_elem_idx.checked", (point,)).instantiate("vec_region.ranges")
