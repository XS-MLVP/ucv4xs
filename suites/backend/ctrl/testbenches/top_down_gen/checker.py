"""Each index is a fixed deadline. None is confined to unfilled history."""
EVENTS = ("EXEC", "LOAD", "STORE", "L1", "L2", "L3")


def predict(history):
    due = [None] * 6
    opportunity = None
    if len(history) >= 2:
        status = history[-2]
        due[0] = int(status.total in range(4))
    if len(history) >= 3:
        issued = history[-3].total
        depth = (0, 1, 0, 2, 0, 1, 0, 3)[status.misses]
        # An empty issue slot followed by replay starts the miss chain.
        levels = depth + 1 if issued == 0 and status.replay else 0
        for rank, channel in enumerate((1, 3, 4, 5)):
            due[channel] = int(rank < levels)
    if len(history) >= 4:
        eligible = issued in (1, 2, 3) and history[-4].no_store
        if eligible:
            opportunity = status.total, status.full
        due[2] = int(bool(eligible and status.full))
    return tuple(due), opportunity


def compare(check, expected, actual, focus=None):
    assert len(expected) == len(actual) == len(EVENTS)
    for name, want, seen in zip(EVENTS, expected, actual):
        if want is not None and focus is not None and name != focus:
            assert seen == want, (name, want, seen)
        elif want is not None:
            check(f"M-{name}-{want}", expected=want, actual=seen)
