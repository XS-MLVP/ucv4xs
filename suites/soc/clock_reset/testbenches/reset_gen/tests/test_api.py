import pytest
from suites.soc.clock_reset.testbenches.reset_gen.transactions import Levels


@pytest.mark.api
@pytest.mark.scenario("S-RELEASE")
async def test_release(reset_gen_env):
    """After assertion, count four edges and compare each stable phase."""
    env = reset_gen_env
    samples = await env.run("RELEASE", [
        (Levels(reset=1), None, None),
        (Levels(), None, "M-10"),
        (Levels(), "M-10", "M-10"),
        (Levels(), "M-10", "M-11"),
        (Levels(), "M-11", "M-11"),
    ])
    assert [s[2] for s in samples] == [1]*7 + [0]*3
    assert all(s[3] == 1 for s in samples)
