import pytest
from suites.backend.int_region.testbenches.connect_variant_2.checker import Ledger
from suites.backend.int_region.testbenches.connect_variant_2.transactions import Beat


@pytest.mark.selftest
@pytest.mark.envcheck
def test_ledger():
    def compare(field, expected, actual):
        assert actual == expected, field

    a = tuple(range(9))
    b = a[::-1]
    book = Ledger()
    assert book.advance(0, Beat(a)) == "LOAD"
    book.compare((1, *a), compare)
    assert book.advance(1, Beat(b, fire=True)) == "SWAP"
    book.compare((1, *b), compare)
    for index in range(9):
        bad = list(b)
        bad[index] ^= 1
        with pytest.raises(AssertionError, match="D"):
            book.compare((1, *bad), compare)
    with pytest.raises(AssertionError, match="D"):
        book.compare((1, *a), compare)
    assert book.advance(2, Beat(flush=True)) == "FLUSH"
    book.compare((0,), compare)
    with pytest.raises(AssertionError, match="V"):
        book.compare((1,), compare)
    assert book.closed == {0: "consumed", 1: "cancelled"}

    from suites.backend.int_region.testbenches.connect_variant_2.coverage import PipeCoverage
    cov = PipeCoverage(capture=False)
    def sample(fire, valid):
        cov.sample(prior=1, reset=False, flush=False, fire=fire, offered=1, valid=valid)
        return cov.transfer.report()
    before = sample(True, 0)
    after = sample(True, 1)
    assert before != after
    assert sample(False, 1) != after
