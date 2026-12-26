from itertools import product

from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.transactions import Element


def test_smoke(get_e8_offset_in_vreg):
    locate = get_e8_offset_in_vreg.locate
    assert [locate(Element(index, 4)) for index in (1, 3, 4, 5)] == [4, 12, 0, 4]
    assert [locate(Element(127, size)) for size in (1, 2, 4, 8)] == [15, 14, 12, 8]
    assert locate(Element(0, 1)) == 0


def test_all_elements(get_e8_offset_in_vreg):
    for index, size in product(range(128), (1, 2, 4, 8)):
        get_e8_offset_in_vreg.locate(Element(index, size))
    get_e8_offset_in_vreg.require_all_elements()
