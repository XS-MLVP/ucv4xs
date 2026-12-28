import pytest

from suites.backend.int_region.testbenches.connect_variant.checker import compare
from suites.backend.int_region.testbenches.connect_variant.transactions import Cycle, pattern


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_controls(connect_variant_env):
    env = connect_variant_env
    a, b = pattern(0), pattern(-1)
    await env.run([Cycle(a), Cycle(b, pop=True), Cycle(pop=True), Cycle()])
    observed = [actual for _, actual in env.trace]
    assert observed == [a, b, None, None]
    for i, expected in enumerate([a, b]):
        compare(expected, observed[i], i)
        with pytest.raises(AssertionError, match="payload"):
            compare(expected, observed[1-i], i)
        for field in range(len(expected)):
            wrong = list(observed[i])
            wrong[field] ^= 1
            with pytest.raises(AssertionError, match="payload"):
                compare(expected, wrong, i)
    compare(None, observed[-1], 4)
    with pytest.raises(AssertionError, match="valid"):
        compare(None, a, 4)
    env.finish()
    env.model.advance(Cycle(a))
    with pytest.raises(AssertionError):
        env.finish()
