def compare(expected, actual, cycle):
    assert (expected is None) == (actual is None), ("valid", cycle, expected, actual)
    if expected is not None:
        for index, (want, got) in enumerate(zip(expected, actual, strict=True)):
            assert want == got, ("payload", cycle, index, want, got)
