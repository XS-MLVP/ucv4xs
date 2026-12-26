"""Basic API functional test on the real LsqWrapper DUT.

Scenario SC-ENQ-GATE-STORE (FC-ENQ-GATE / CK-ENQ-GATE /
M-ENQ-GATE-STORE-ALLOC): one legal Store-only dispatch enq request on lane 0
allocates exactly one StoreQueue entry, observable as sqEmpty changing from 1
to 0 after the acceptance edge and remaining stable in the bounded idle
completion window.

Oracle: design specification FC-ENQ-GATE / FC-ALLOC-STATUS (inferred, no
independent document) plus the transaction API handoff contract. The expected
values are specified independently of the DUT snapshot.
"""

from __future__ import annotations

import pytest

from ut_project.env import EnqRequest


_WATCH_RESPONSE_CHANNELS = (
    ("uncache", "uncache_req_valid"),
    ("mmio", "mmioStout_valid"),
    ("cmo", "cmoOpReq_valid"),
    ("sbuffer", "sbuffer_req_0_valid"),
    ("sbuffer", "sbuffer_req_1_valid"),
    ("exception", "ldExceptionInfo_valid"),
    ("exception", "stExceptionInfo_valid"),
    ("mdp", "mdpTrain_valid"),
    ("rollback", "nuke_rollback_0_valid"),
    ("rollback", "nack_rollback_0_valid"),
)


def _store_only_enq() -> EnqRequest:
    return EnqRequest(
        lane=0,
        valid=1,
        need_alloc=0b10,
        rob_idx_flag=0,
        rob_idx_value=0x07,
        rob_idx_is_former=0,
        num_ls_elem=1,
        # One Store from initial SQ enq pointer 0 ends at physical SQ index 1.
        req_end_sq_idx_first_flag=0,
        req_end_sq_idx_second_flag=0,
        req_end_sq_idx_value=1,
        req_start_lq_idx_flag=0,
        req_start_lq_idx_value=0,
    )


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-GATE-STORE")
@pytest.mark.asyncio
async def test_basic_api_enq_gate_store(env):
    tx = env.transactions

    # 1. Idle reset state from the independent specification: StoreQueue empty.
    reset = await tx.reset(assert_cycles=2, release_cycles=1)
    post_reset = tx.observe(
        "status", ["sqEmpty", "sqFull"], cycle=reset.last_cycle, phase="post"
    )
    env.checker.check_fields(
        "M-ENQ-GATE-STORE-ALLOC",
        expected={"sqEmpty": 1, "sqFull": 0},
        actual={
            "sqEmpty": post_reset.value("sqEmpty"),
            "sqFull": post_reset.value("sqFull"),
        },
    )

    # 2. Offer one legal Store-only enq request (needAlloc=0b10, valid=1).
    pending = tx.issue_enq(_store_only_enq())
    acceptance = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acceptance.accepted is True
    assert acceptance.reason == "valid_and_need_alloc"
    assert tx.pending_count == 0
    assert tx.accepted_count == 1

    # 3. First contract response: post-edge public queue status after the
    #    accepted allocation edge. Compare all sampled fields and widths.
    post_enq = tx.observe(
        "status", ["sqEmpty", "sqFull"], cycle=acceptance.cycle, phase="post"
    )
    env.checker.check_and_sample(
        "M-ENQ-GATE-STORE-ALLOC",
        expected={"sqEmpty": 0, "sqFull": 0},
        actual={
            "sqEmpty": post_enq.value("sqEmpty"),
            "sqFull": post_enq.value("sqFull"),
        },
        checkpoint="CK-ENQ-GATE",
        coverage_fields={"enq_gate_outcome": "store_only_alloc"},
        metadata={"scenario": "SC-ENQ-GATE-STORE", "cycle": acceptance.cycle_index},
    )
    post_enq.check_widths(
        env.checker,
        "M-ENQ-GATE-STORE-ALLOC",
        fields=["sqEmpty", "sqFull"],
    )

    # 4. Bounded completion: no pending request/obligation, no extra response
    #    on watched channels during the idle window, and the allocated Store
    #    occupancy stays visible.
    finish = await tx.finish(observe_cycles=2, watch=_WATCH_RESPONSE_CHANNELS)
    assert finish.ok is True
    assert finish.accepted_count == 1
    assert finish.response_count == 0
    assert finish.width_mismatches == {}

    stable = tx.observe("status", ["sqEmpty", "sqFull"], phase="post")
    env.checker.check_fields(
        "M-ENQ-GATE-STORE-ALLOC",
        expected={"sqEmpty": 0, "sqFull": 0},
        actual={
            "sqEmpty": stable.value("sqEmpty"),
            "sqFull": stable.value("sqFull"),
        },
    )
