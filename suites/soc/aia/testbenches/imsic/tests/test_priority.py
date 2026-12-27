import pytest

from suites.soc.aia.testbenches.imsic.checker import compare_priority
from suites.soc.aia.testbenches.imsic.transactions import MachineFile
from suites.soc.aia.testbenches.imsic.coverage import PriorityCoverage


@pytest.mark.api
@pytest.mark.scenario("SC-PRIORITY")
def test_machine_priority(imsic_env, imsic_check):
    env = imsic_env
    ut_check = imsic_check
    machine = MachineFile(env)
    coverage = PriorityCoverage()
    enabled = {5, 37}
    for pending, cell in (
        (set(), "M-PRIORITY-EMPTY"),
        ({37}, "M-PRIORITY-SINGLE"),
        ({5, 37}, "M-PRIORITY-1"),
    ):
        machine.configure(enabled, pending)
        winner = min(enabled & pending, default=0)
        observed = machine.top()
        coverage.observe(observed)
        compare_priority(ut_check, cell, (winner << 16) | winner, observed)
