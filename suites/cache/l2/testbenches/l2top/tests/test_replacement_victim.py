"""Verify one bounded dirty victim crossed by a real snoop."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import check_replacement_snoop_window, check_replacement_traffic
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.chi_coherence import ReplacementVictimMonitor
from .test_chi_coherence_replay import bound_outer_projection
from .test_chi_nested_cmo import FULL_LINK_BALANCES


@pytest.mark.parametrize(("variant", "vector_sha", "fst_sha"), [
    ("edge", "7cf364eaf5b4db7aface49702268f53ea097c71c65bd1622aa4e70de16d5dad3",
     "669c4db8be27ed8198a69886a384cc4eb78789fbd8da4181c209e6e3b5df457c"),
    ("later", "9ea8c0520edd338a26add62b18137181dfa43c1d32d3d0ac0ec89aa17790ea70",
     "ef808e53080bf3f66217d6fcbd9d187781865ca469d872fbe9553d5208251a9e"),
    ("other", "ca2686e266db04c6d375aa0796e42564509dbb7dbec973325165dab47065366d",
     "b201f78cdda82faf5b36e850928554d2288a0a7700b95543636b1acdefc8f27a"),
], ids=("edge", "later", "other"))
def test_replacement_victim(l2top_reset_asserted_before_first_eval, record_property, variant, vector_sha, fst_sha):
    changes = bound_outer_projection(
        "chi-replacement-victim-20261222", variant, vector_sha, fst_sha, 1492, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = ReplacementVictimMonitor(dut)
    replay_public_inputs(dut, changes, 1492, monitor.sample)
    monitor.finish()
    assert monitor.credits == FULL_LINK_BALANCES, ("replacement six-link settlement", monitor.credits)
    check_replacement_traffic(monitor, variant)
    check_replacement_snoop_window(monitor.history, variant)

    rows = dict(monitor.history)
    rx, slot = rows[1329]
    rows[1329] = ({**rx, "replaceBlockSnpMask_REG": rx["replaceBlockSnpMask_REG"] ^ 1}, slot)
    with pytest.raises(AssertionError, match="replacement previous guard"):
        check_replacement_snoop_window(rows, variant)

    corrupted = [(edge, channel, word ^ (1 << 98) if edge == 1389 and channel == "tx_dat" else word)
                 for edge, channel, word in monitor.chi]
    with pytest.raises(AssertionError, match="replacement CHI data and identity"):
        check_replacement_traffic(monitor, variant, chi=corrupted)
    print(f"{variant}: nine dirty histories, controlled victim transaction and all six links settled")
