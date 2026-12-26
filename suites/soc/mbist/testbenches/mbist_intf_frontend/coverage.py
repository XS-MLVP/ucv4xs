from toffee import Bin, CoverGroupDef, CoverPointDef

from .transactions import Transfer


def controls(transfer: Transfer) -> int:
    bits = (transfer.request, transfer.acknowledge, transfer.broadcast, transfer.read, transfer.write)
    return sum(value << index for index, value in enumerate(bits))


def checked_controls():
    point = CoverPointDef("controls", {f"ctrl_{code:05b}": Bin.values(code) for code in range(32)})
    return CoverGroupDef("mbist_intf_frontend.checked", (point,)).instantiate("mbist.frontend")
