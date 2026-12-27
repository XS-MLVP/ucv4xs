"""Controlled snapshots share the live comparison and ledger paths."""
import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.connect_variant_4.checker import compare
from suites.backend.int_region.testbenches.connect_variant_4.model import Ledger
from suites.backend.int_region.testbenches.connect_variant_4.transactions import Beat


@pytest.mark.selftest
@pytest.mark.envcheck
def test_controls(connect_variant_4_check):
    """Known full-width response, high-bit error, ghost and missing completion."""
    ut_check = connect_variant_4_check
    words = (1, 2, 1, 0, 1, 5, 2**63, 4, 6, 1, 8, 0, 9)
    compare(ut_check, "LOAD", words, 1, words)
    wrong = words[:6] + (0,) + words[7:]
    with pytest.raises(ScoreboardMismatch, match="M-LOAD-1"):
        compare(ut_check, "LOAD", words, 1, wrong)
    compare(ut_check, "FLUSH", (), 0, ())
    with pytest.raises(ScoreboardMismatch, match="M-FLUSH-0"):
        compare(ut_check, "FLUSH", (), 1, ())
    for consume in (True, False):
        ledger = Ledger()
        assert ledger.apply(Beat(words)) == words
        if consume:
            assert ledger.apply(Beat(pop=True)) == ()
            ledger.finish()
        else:
            with pytest.raises(AssertionError):
                ledger.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_sampling(connect_variant_4_env):
    """Exercise actual port capture, asynchronous cancellation and idle tail."""
    env = connect_variant_4_env
    assert env.ports.widths[1]["valid"] == 1
    await env.run([Beat((1,) * 13), Beat(reset=True), Beat()])
