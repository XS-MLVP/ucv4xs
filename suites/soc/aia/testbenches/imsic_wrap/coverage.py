from toffee import Bin, CoverGroupDef, CoverPointDef


def checked_routes():
    point = CoverPointDef("route", {
        f"file_{slot}_id_{identity}": Bin.values((slot << 8) | identity)
        for slot in range(9) for identity in (1, 2, 4, 8, 16, 32, 64, 128, 255)
    })
    return CoverGroupDef("imsic_wrap.checked", (point,)).instantiate("aia.imsic_wrap")
