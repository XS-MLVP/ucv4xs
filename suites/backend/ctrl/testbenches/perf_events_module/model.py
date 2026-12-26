from .transactions import Access, Readback


def update(previous: int, access: Access) -> Readback:
    if access.reset:
        return Readback(0, 0)
    if not access.write:
        return Readback(previous, previous)
    result = access.data & 0xFC00_00FF_FFFF_FFFF
    for offset in (40, 45, 50):
        proposed = (access.data >> offset) & 31
        retained = (previous >> offset) & 31
        result |= (proposed if proposed in (0, 1, 2, 4) else retained) << offset
    return Readback(previous, result)
