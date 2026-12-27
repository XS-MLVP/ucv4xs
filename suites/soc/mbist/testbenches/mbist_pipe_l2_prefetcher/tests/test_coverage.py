"""Check coverage definitions and sampling isolation without product credit."""

from suites.soc.mbist import ROOT as SUITE_ROOT

from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.coverage import PORTS, MbistCoverage, validate_contract_mapping


pytestmark = pytest.mark.selftest
DUT = "mbist_pipe_l2_prefetcher"
SPEC_DIR = SUITE_ROOT / "docs" / "spec"
RESET_CP = ("CP-RESET-CONTRACT",)


def _contract(kind):
    text = (SPEC_DIR / kind / f"{DUT}.md").read_text(encoding="utf-8")
    return yaml.safe_load(text.split("```yaml\n", 1)[1].split("```", 1)[0])


def _reports(coverage):
    return [deepcopy(group.report()) for group in coverage.groups]


def test_checkpoint_scenarios_match_contract():
    validate_contract_mapping(_contract("design"), _contract("verification"))


async def test_native_facility_observations_do_not_hit_functional_bins(mbist_pipe_l2_prefetcher_env):
    coverage = mbist_pipe_l2_prefetcher_env._monitor._coverage
    empty = _reports(coverage)

    async def scenario():
        await mbist_pipe_l2_prefetcher_env.sample()
        await mbist_pipe_l2_prefetcher_env.tick()
        mbist_pipe_l2_prefetcher_env.finish(observations=2, edges=1)

    await mbist_pipe_l2_prefetcher_env.run(scenario)
    assert _reports(coverage) == empty

    # A synthetic transaction frame must not earn native identity coverage.
    auxiliary = MbistCoverage(capture=False)
    auxiliary_empty = _reports(auxiliary)
    frame = dict.fromkeys(PORTS, 0)
    with pytest.raises(ValueError, match="sampled clock phase"):
        auxiliary.observe(frame, frame, rising=True)
    with pytest.raises(ValueError, match="requires the native port inventory"):
        auxiliary.observe(frame, frame, rising=False, eligible=("CP-IDENTITY",))
    assert _reports(auxiliary) == auxiliary_empty
    assert _reports(coverage) == empty


@pytest.mark.parametrize(
    ("assertion", "release", "first_edge_hit"),
    [((), RESET_CP, False), (RESET_CP, (), False), (RESET_CP, RESET_CP, True)],
    ids=["unqualified-assertion", "unqualified-release", "both-qualified"],
)
def test_reset_first_edge_requires_qualified_history(assertion, release, first_edge_hit):
    coverage = MbistCoverage(capture=False)
    history = dict.fromkeys(PORTS, 0)
    history.update(toSRAM_16_re=1, toSRAM_16_wdata=3, toSRAM_1_wmask=1, toSRAM_16_rdata=5)
    held = dict.fromkeys(PORTS, 0)
    held["reset"] = 1
    released = dict(held, reset=0, mbist_req=1, mbist_readen=1, mbist_array=16)
    coverage.observe(history, held, rising=False, eligible=assertion)
    coverage.observe(held, released, rising=False, eligible=release)

    before_first_edge = deepcopy(coverage.reset.report())
    coverage.observe(released, dict(released, clock=1), rising=True, eligible=RESET_CP)
    assert (coverage.reset.report() != before_first_edge) is first_edge_hit
