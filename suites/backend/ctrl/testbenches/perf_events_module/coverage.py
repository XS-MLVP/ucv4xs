from toffee import Bin, CoverGroupDef, CoverPointDef


def checked_writes():
    points = tuple(CoverPointDef(f"op{slot}", {
        f"from_{old}_write_{new}": Bin.values((old << 5) | new)
        for old in (0, 1, 2, 4) for new in range(32)
    }) for slot in range(3))
    return CoverGroupDef("perf_events_module.warl", points).instantiate("ctrl.perf_events_module")


def transitions(previous, data):
    return {f"op{slot}": (((previous >> offset) & 31) << 5) | ((data >> offset) & 31)
            for slot, offset in enumerate((40, 45, 50))}
