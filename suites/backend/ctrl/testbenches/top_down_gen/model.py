from .transactions import Cycle


def classification(earlier: Cycle, issued: Cycle) -> str:
    if issued.count >= 4:
        return "busy"
    if not issued.count:
        return "load"
    return "suppressed" if earlier.store_now else "store"


def events(earlier: Cycle, issued: Cycle, current: Cycle) -> tuple[int, ...]:
    kind = classification(earlier, issued)
    memory = current.memory
    load = kind == "load" and memory.replay
    store = kind == "store" and (memory.sq_full or memory.sb_full)
    misses = (memory.l1_miss, memory.l2_miss, memory.l3_miss)
    levels = tuple(int(load and all(misses[:depth])) for depth in (1, 2, 3))
    return (int(current.count < 4), int(load), int(store), *levels)
