"""Transaction API contract self-checks for MissTrack (stage 9).

These tests exercise the strict legal transaction classes, the offered /
accepted / response / settlement distinction and the minimal legal sequence
through the real native DUT.  They are environment/API contract self-checks
(marked selftest/envcheck), not full DUT functional scenario credit.
"""

import pytest

from checker import OutstandingObligationError
from transactions import (
    ClearTxn,
    CycleInput,
    InstallTxn,
    InvalidateTxn,
    QueryTxn,
    S2TrainTxn,
    dcache_idx,
)

ADDR_HIT = 0x1234560
ADDR_MISS = 0x2ABCDE0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_strict_transactions_reject_unknown_missing_and_out_of_domain_fields():
    # Missing required fields and unknown keyword fields are rejected.
    with pytest.raises(TypeError):
        QueryTxn(lane=0)
    with pytest.raises(TypeError):
        InstallTxn(vaddr=ADDR_HIT)
    with pytest.raises(TypeError):
        QueryTxn(lane=0, vaddr=ADDR_HIT, bogus=1)
    with pytest.raises(TypeError):
        S2TrainTxn(lane=0, vaddr=ADDR_HIT, way=0b0001, extra=True)

    # Width, lane and one-hot legal-domain checks.
    with pytest.raises(ValueError):
        QueryTxn(lane=3, vaddr=ADDR_HIT)
    with pytest.raises(ValueError):
        QueryTxn(lane=0, vaddr=1 << 50)
    with pytest.raises(TypeError):
        QueryTxn(lane=0, vaddr="not-an-int")
    for bad_way in (0, 0b0011, 0b1111, 0x10):
        with pytest.raises(ValueError):
            InstallTxn(vaddr=ADDR_HIT, way=bad_way)
        with pytest.raises(ValueError):
            S2TrainTxn(lane=1, vaddr=ADDR_HIT, way=bad_way)
    with pytest.raises(ValueError):
        InvalidateTxn(idx=0x100, way=0b0001)
    with pytest.raises(ValueError):
        InvalidateTxn(idx=0, way=0x10)

    # Legal transactions produce only their own channel.
    query_cycle = QueryTxn(lane=2, vaddr=ADDR_HIT).to_cycle_input()
    assert query_cycle == CycleInput(s0_valid=(0, 0, 1), s0_vaddr=(0, 0, ADDR_HIT))
    install_cycle = InstallTxn(vaddr=ADDR_HIT, way=0b0010).to_cycle_input()
    assert install_cycle.install_valid == 1
    assert install_cycle.install_way == 0b0010
    assert install_cycle.s0_valid == (0, 0, 0)
    train_cycle = S2TrainTxn(lane=1, vaddr=ADDR_HIT, way=0b0100).to_cycle_input()
    assert train_cycle.s2_valid == (0, 1, 0)
    assert train_cycle.s2_way == (0, 0b0100, 0)
    inv_cycle = InvalidateTxn(idx=dcache_idx(ADDR_HIT), way=0b0110).to_cycle_input()
    assert inv_cycle.invalidate_valid == 1
    assert inv_cycle.invalidate_way == 0b0110
    assert ClearTxn().to_cycle_input() == CycleInput(clear=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_transaction_distinguishes_emit_accept_response_completion(env):
    reset = await env.reset()
    assert reset[-1].offered.reset == 1
    assert reset[-1].accepted == reset[-1].offered
    assert reset[-1].response == reset[-1].snapshot.spec

    install = await env.install(ADDR_HIT, 0b0001)
    assert install.offered.install_valid == 1
    assert install.accepted == install.offered
    assert install.accepted_query_lanes == ()
    assert install.settled_lanes == ()

    query = await env.query(0, ADDR_HIT)
    # The query is accepted at this edge; its response is due next edge.
    assert query.accepted == query.offered
    assert query.accepted_query_lanes == (0,)
    assert query.settled_lanes == ()
    assert query.response == query.snapshot.spec == (0, 0, 0)
    assert env.checker.outstanding_queries() == (0,)

    # Explicit response/completion step settles the lane 0 obligation with
    # the independent expected hit response (io_spec_0 = 0).
    hit = await env.receive(expect_lanes=(0,))
    assert hit.settled_lanes == (0,)
    assert hit.accepted_query_lanes == ()
    assert hit.response == hit.snapshot.spec == (0, 0, 0)
    assert env.checker.outstanding_queries() == ()
    assert await env.settle() == ()

    # A miss query on lane 1 responds with io_spec_1 = 1 on the next edge.
    miss_query = await env.query(1, ADDR_MISS)
    assert miss_query.accepted_query_lanes == (1,)
    miss = await env.receive(expect_lanes=(1,))
    assert miss.settled_lanes == (1,)
    assert miss.response == miss.snapshot.spec == (0, 1, 0)

    # Clear gates the response combinationally on the clear edge.
    await env.query(2, ADDR_MISS)
    cleared = await env.clear()
    assert cleared.offered.clear == 1
    assert cleared.accepted == cleared.offered
    assert cleared.response == cleared.snapshot.spec == (0, 0, 0)
    assert cleared.settled_lanes == (2,)
    assert env.checker.outstanding_queries() == ()

    # Unknown transaction objects are rejected before any edge advances.
    checked_before = env.checker.checked_cycles
    with pytest.raises(TypeError):
        await env.offer(object())
    with pytest.raises(TypeError):
        await env.step(CycleInput(clear=1).summary())
    assert env.checker.checked_cycles == checked_before

    summary = await env.finish(timeout_cycles=50, observe_cycles=0)
    assert summary["pending_queries"] == ()
    assert summary["completed_queries"] == 3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_receive_rejects_wrong_expected_lanes_before_driving(env):
    await env.reset()
    await env.query(0, ADDR_MISS)
    checked_before = env.checker.checked_cycles
    with pytest.raises(AssertionError) as excinfo:
        await env.receive(expect_lanes=(1,))
    assert "pending query lanes (0,)" in str(excinfo.value)
    # Rejected receive must not advance the DUT or settle the obligation.
    assert env.checker.checked_cycles == checked_before
    assert env.checker.outstanding_queries() == (0,)
    with pytest.raises(OutstandingObligationError):
        await env.finish(timeout_cycles=20, observe_cycles=0)
    settled = await env.settle(max_cycles=1)
    assert len(settled) == 1
    assert settled[0].settled_lanes == (0,)
    assert settled[0].response == (1, 0, 0)
    await env.finish(timeout_cycles=20, observe_cycles=0)
