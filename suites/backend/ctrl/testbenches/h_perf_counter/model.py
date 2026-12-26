import operator

from .transactions import Events


OPERATIONS = {0: operator.or_, 1: operator.and_, 2: operator.xor, 4: operator.add}


def increment(events: Events) -> int:
    sources = (0,) + events.values
    operands = tuple(sources[index] for index in events.selectors)
    left, right, combine = (OPERATIONS[code] for code in events.operators)
    return combine(left(*operands[:2]), right(*operands[2:])) % 64
