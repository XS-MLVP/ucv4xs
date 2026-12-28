import pytest

from suites.soc.mbist.testbenches.mbist_intf_frontend.transactions import WIDTHS


@pytest.mark.api
@pytest.mark.scenario("S-CMD")
@pytest.mark.scenario("S-DATA")
@pytest.mark.scenario("S-RETURN")
async def test_transfer(mbist_intf_frontend_env):
    """All-zero frame must be visible at first settle, with no pending work."""
    env = mbist_intf_frontend_env
    zero = dict.fromkeys(WIDTHS, 0)
    assert env.measure() == (WIDTHS, WIDTHS)
    uid, actual, widths = await env.transfer(zero)
    assert (uid, actual, widths) == (0, zero, WIDTHS)
    assert env.completed == env.offered == 1
