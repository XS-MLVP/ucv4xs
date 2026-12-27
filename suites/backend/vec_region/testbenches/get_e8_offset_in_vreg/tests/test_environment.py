import pytest
from toffee import ScoreboardMismatch
from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.transactions import Request


@pytest.mark.selftest
@pytest.mark.envcheck
def test_snapshot(get_e8_offset_in_vreg_env):
    env = get_e8_offset_in_vreg_env
    req = Request(4, 3)
    assert env.evaluate(req, 12) == 12
    env.checker.finish(1)
    with pytest.raises(ScoreboardMismatch):
        env.checker.compare(req, (4, 3, 4), 12)
    with pytest.raises(ScoreboardMismatch):
        env.checker.compare(req, (4, 2, 12), 12)
    with pytest.raises(ScoreboardMismatch):
        env.checker.finish(2)
    assert "width4_byte12" in str(env.coverage.byte.report())
