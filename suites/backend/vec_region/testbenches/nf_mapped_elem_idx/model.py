def predict(request):
    """FC-RANGE hypothesis. Expand each register across segment fields."""
    widths = {1: 8, 2: 16, 4: 32, 8: 64}
    if request.oh not in widths:
        raise ValueError(request)
    capacity = 128 // widths[request.oh]
    start = 0
    slots = []
    while len(slots) < 8:
        stop = start + capacity
        slots.extend([(start, stop)] * (request.nf + 1))
        start = stop
    return tuple(slots[:8])
