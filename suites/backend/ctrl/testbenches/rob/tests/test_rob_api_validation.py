"""Boundary self-check for the Rob transaction API.

These cases verify the constructor legal-domain validation and the independent
expected-value helpers without running the DUT.  They are selftests, not DUT
functional credit.
"""

import pytest

from suites.backend.ctrl.testbenches.rob.checker import expected_accept, expected_commit, expected_commit_empty, expected_commit_sequence
from suites.backend.ctrl.testbenches.rob.transactions import EnqRequest, Writeback


@pytest.mark.selftest
def test_enq_minimal_legal_defaults():
    request = EnqRequest(lane=0, rob_idx=0)
    values = request.port_values()
    assert values["in_enq_req_0_valid"] == 1
    assert values["in_enq_req_0_bits_robIdx_value"] == 0
    assert values["in_enq_req_0_bits_firstUop"] == 1


@pytest.mark.selftest
def test_enq_accepts_full_legal_boundary():
    request = EnqRequest(
        lane=7,
        rob_idx=159,
        first_uop=0,
        snapshot=1,
        block_backward=1,
        former_num_wb=31,
        latter_num_wb=7,
        entry_pair_type=3,
        ftq_ptr=63,
        ftq_offset=5,
        rob_idx_flag=1,
        rob_idx_is_former=1,
        ftq_ptr_flag=1,
    )
    assert request.port_values()["in_enq_req_7_bits_ftqPtr_value"] == 63


@pytest.mark.selftest
@pytest.mark.parametrize(
    "kwargs",
    [
        {"lane": 8},
        {"lane": -1},
        {"rob_idx": 160},
        {"rob_idx": -1},
        {"first_uop": 2},
        {"snapshot": 2},
        {"block_backward": 2},
        {"rob_idx_flag": 2},
        {"rob_idx_is_former": 2},
        {"ftq_ptr_flag": 2},
        {"ftq_ptr": 64},
        {"ftq_offset": 6},
        {"former_num_wb": 32},
        {"latter_num_wb": 8},
        {"entry_pair_type": 4},
    ],
)
def test_enq_rejects_illegal_domain(kwargs):
    base = {"lane": 0, "rob_idx": 0}
    base.update(kwargs)
    with pytest.raises((TypeError, ValueError)):
        EnqRequest(**base)


@pytest.mark.selftest
def test_enq_rejects_unknown_field():
    with pytest.raises(TypeError):
        EnqRequest(lane=0, rob_idx=0, bogus=1)


@pytest.mark.selftest
def test_enq_rejects_missing_required_field():
    with pytest.raises(TypeError):
        EnqRequest(lane=0)


@pytest.mark.selftest
def test_writeback_accepts_boundary_and_rejects_illegal_domain():
    Writeback(rob_idx=159, lane=28, is_former=0, rob_idx_flag=1)
    for kwargs in (
        {"rob_idx": 0, "lane": 29},
        {"rob_idx": 160, "lane": 0},
        {"rob_idx": 0, "lane": 0, "is_former": 2},
        {"rob_idx": 0, "lane": 0, "rob_idx_flag": 2},
    ):
        with pytest.raises((TypeError, ValueError)):
            Writeback(**kwargs)


@pytest.mark.selftest
def test_expected_accept_threshold_split():
    assert expected_accept(entry_count=144).can_accept == 1
    assert expected_accept(entry_count=144).can_accept_for_dispatch == 1
    assert expected_accept(entry_count=145).can_accept == 1
    assert expected_accept(entry_count=145).can_accept_for_dispatch == 0
    assert expected_accept(entry_count=152).can_accept == 1
    assert expected_accept(entry_count=152).can_accept_for_dispatch == 0
    assert expected_accept(entry_count=153).can_accept == 0
    assert expected_accept(entry_count=153).can_accept_for_dispatch == 0
    assert expected_accept(entry_count=0, blocked=True).can_accept == 0


@pytest.mark.selftest
def test_expected_commit_helpers_use_input_identity():
    single = expected_commit(rob_idx=7, ftq_idx=3)
    assert single.first_valid() == (0, 7, 3)
    assert expected_commit_empty().first_valid() is None
    burst = expected_commit_sequence(rob_indices=[0, 1, 2], ftq_indices=[5, 6, 7])
    assert burst.valid == (1, 1, 1, 0, 0, 0, 0, 0)
    only_one = expected_commit_sequence(
        rob_indices=[0, 1, 2], ftq_indices=[5, 6, 7], only_one=True
    )
    assert only_one.valid == (1, 0, 0, 0, 0, 0, 0, 0)
