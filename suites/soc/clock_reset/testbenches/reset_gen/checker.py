"""Each ordered input requires one immediate and one post-edge sample."""
def compare(check, cell, expected, actual):
    check(cell, expected=expected, actual=actual)


def complete(count, cycles):
    assert count == 2 * cycles, (count, cycles)
