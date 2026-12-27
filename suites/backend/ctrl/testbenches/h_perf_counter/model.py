"""Candidate contract. Compute bit membership independently of RTL arithmetic."""


def combine(a, b, code):
    operation = (0, 1, 2, 1, 4, 1, 2, 1)[code % 8]
    if operation == 4:
        return (a + b) % 64
    x, y = ({k for k in range(6) if value & (1 << k)} for value in (a, b))
    bits = {0: x.union, 1: x.intersection, 2: x.symmetric_difference}[operation](y)
    return sum(2**k for k in bits)


def predict(event):
    table = (0,) + event.values
    a, b, c, d = (table[i] for i in event.indices)
    first, second, final = (event.word >> n for n in (40, 45, 50))
    return combine(combine(a, b, first), combine(c, d, second), final)
