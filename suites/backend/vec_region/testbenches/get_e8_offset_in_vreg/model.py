"""Candidate 16-byte register layout, pending parent contract."""


def position(width, index):
    starts = range(0, 16, width)
    return starts[index % len(starts)]
