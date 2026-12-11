"""Check coverage routing without contributing DUT functional samples."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.coverage import CoverageSampler, Snapshot


@pytest.mark.selftest
def test_public_samples_do_not_imply_internal_events():
    sampler = CoverageSampler(capture=False)
    before = Snapshot(
        reset=False, link_state=2, flit_valid=True,
        ready=True, valid=False, grant=False, reclaim=True, raw_opcode=0,
    )

    grant = sampler.groups["COV-GRANT"]
    accept = sampler.groups["COV-ACCEPT"]
    zero = sampler.groups["COV-ZERO"]
    delivery = sampler.groups["COV-DELIVER"]
    original_grant = grant.report()
    original_accept = accept.report()
    original_zero = zero.report()
    original_delivery = delivery.report()

    # The rising edge can register a grant and make an output visible.
    # Only an output that was valid before this edge can be delivered on it.
    after = replace(before, valid=True, grant=True, reclaim=False, raw_opcode=1)
    sampler.sample_edge(before, after)
    assert grant.report() != original_grant
    assert accept.report() == original_accept
    assert zero.report() == original_zero
    assert delivery.report() == original_delivery

    sampler.sample_edge(after, replace(after, valid=False))
    assert delivery.report() != original_delivery
