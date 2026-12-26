from itertools import product

from toffee import Bin, CoverGroupDef, CoverPointDef


def encoding(operators):
    return "_".join(map(str, operators))


def checked_events():
    points = [CoverPointDef(f"slot{slot}", {f"source{index}": Bin.values(index) for index in range(27)})
              for slot in range(4)]
    points.append(CoverPointDef("operators", {
        encoding(codes): Bin.values(encoding(codes)) for codes in product((0, 1, 2, 4), repeat=3)
    }))
    return CoverGroupDef("h_perf_counter.checked", tuple(points)).instantiate("ctrl.h_perf_counter")
