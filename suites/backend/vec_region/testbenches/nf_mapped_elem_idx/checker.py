def compare(request, actual, expected):
    assert (actual.nf, actual.oh) == (request.nf, request.oh), (request, actual)
    assert len(actual.ranges) == len(expected) == 8
    for i, (got, want) in enumerate(zip(actual.ranges, expected)):
        assert got == want, (request, i, got, want)
