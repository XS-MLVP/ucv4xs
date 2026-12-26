from toffee import Bin, CoverGroupDef, CoverPointDef


def checked_routes():
    point = CoverPointDef("route", {
        f"{mode}_{array}": Bin.values(f"{mode}_{array}") for mode in ("read", "write") for array in range(246)
    })
    return CoverGroupDef("mbist_pipe_frontend.checked", (point,)).instantiate("mbist.pipe_frontend")
