import pytest
from suites.backend.int_region.testbenches.connect_variant_6.checker import compare
from suites.backend.int_region.testbenches.connect_variant_6.coverage import PipeCoverage
from suites.backend.int_region.testbenches.connect_variant_6.transactions import Cycle


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_controls(connect_variant_6_env):
    env = connect_variant_6_env
    a = (1, 2, 1, 0, 3, 4, 5, 6, 1, 7, 1, 8, 9)
    b = (*a[:-1], 25)
    trace = await env.run([Cycle(a), Cycle(b, fire=1), Cycle(fire=1), Cycle(), Cycle()])
    for i, expected in enumerate([(1, a), (1, b), (0, ()), (0, ()), (0, ())]):
        compare(expected, trace[i][2], i)
        wrong = (1, b if i == 0 else a)
        with pytest.raises(AssertionError):
            compare(expected, wrong, i)
    cov = PipeCoverage(capture=False)
    cov.sample(before=0, incoming=1, fire=0, reset=0, flush=0, after=1)
    assert cov.transfer.report()
