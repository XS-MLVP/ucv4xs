"""Real-DUT basic transaction API tests for PMPChecker.

Each case drives one stable input group through the public transaction API:
``send_request`` issues and accepts the group, ``wait_response`` samples the
five response bits together exactly once, the result is compared against an
independent expectation, and ``finish`` verifies bounded conservation.
"""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent import (
    MINIMAL_EXPECTED,
    PMAEntry,
    PMPEntry,
    Request,
    build_config,
    minimal_transaction,
)


def _range_config():
    """PMP[0] range [0, 0x1000) r=1; PMA[0] range [0, 0x2000) r=1, c=0, atomic=1."""
    return build_config(
        mode=0,
        debug=0,
        pmp_overrides={0: PMPEntry(cfg_a=1, addr=1 << 10, cfg_r=1)},
        pma_overrides={
            0: PMAEntry(
                cfg_a=1,
                addr=2 << 10,
                cfg_r=1,
                cfg_c=0,
                cfg_atomic=1,
            )
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-PRIORITY-NOHIT")
async def test_minimal_transaction(uca_pmp_checker_env, ut_check):
    """Minimal legal group: accept, first response, compare and finish."""
    env = uca_pmp_checker_env
    request, config = minimal_transaction()
    tx = await env.send_request(request, config)
    assert tx.accepted and not tx.responded and not tx.finished
    assert tx.awaiting_response

    response = await env.wait_response(tx)
    assert tx.responded and not tx.finished
    assert response.widths == MINIMAL_EXPECTED.widths == (1, 1, 1, 1, 1)
    assert response.as_tuple() == MINIMAL_EXPECTED.as_tuple() == (1, 0, 0, 1, 0)
    ut_check(
        "M-PRIORITY-DEFAULT",
        expected=MINIMAL_EXPECTED.as_tuple(),
        actual=response.as_tuple(),
    )

    report = await env.finish(tx)
    assert report.ok
    assert (
        report.issued,
        report.accepted,
        report.responded,
        report.finished,
        report.outstanding,
    ) == (1, 1, 1, 1, 0)
    assert tx.finished and not tx.outstanding


@pytest.mark.api
@pytest.mark.scenario("S-COMB-STATELESS")
async def test_stateless_sequence(uca_pmp_checker_env, ut_check):
    """Changed and repeated stable groups recompute with no inherited state."""
    env = uca_pmp_checker_env
    config = _range_config()

    first = await env.evaluate(Request(addr=0x0F00, cmd=0), config)
    assert first.actual.as_tuple() == (0, 0, 0, 1, 1)
    assert first.width_matches_spec()
    first.check(ut_check, "M-COMB-REPEAT")

    changed_cmd = await env.evaluate(Request(addr=0x0F00, cmd=1), config)
    assert changed_cmd.actual.as_tuple() == (0, 1, 0, 1, 1)
    changed_cmd.check(ut_check, "M-COMB-RECOMPUTE")

    changed_addr = await env.evaluate(Request(addr=0x3000, cmd=0), config)
    assert changed_addr.actual.as_tuple() == (1, 0, 0, 1, 0)
    changed_addr.check(ut_check, "M-COMB-NOHISTORY")

    repeated = await env.evaluate(Request(addr=0x0F00, cmd=0), config)
    assert repeated.actual.as_tuple() == first.actual.as_tuple()
    repeated.check(ut_check, "M-COMB-REPEAT")
