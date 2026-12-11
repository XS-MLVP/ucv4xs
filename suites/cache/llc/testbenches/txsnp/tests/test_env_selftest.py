"""Controls for the native TXSNP observation and comparison path."""

from dataclasses import replace

import pytest
from toffee import Scoreboard

from suites.cache.llc.testbenches.txsnp.checker import TXSNPChecker, TXSNPCounts
from suites.cache.llc.testbenches.txsnp.transactions import TXSNPOutput, TXSNPRequest


# Literal controls for the fixture's wiring and comparisons. These test the
# observation path against fixed examples, with no system CHI oracle credit.
REQUEST = TXSNPRequest(
    task_valid=1, set_index=3, bank=2, tag=1, target_mask=1,
    txn_id=0x135, fwd_nid=0x2A6, fwd_txn_id=0xC59, chi_opcode=0x12,
    ret_to_src=0, do_not_go_to_sd=1, snoop_ready=0,
)
EXPECTED = TXSNPOutput(
    task_ready=0, snoop_valid=1, txn_id=0x135, fwd_nid=0x2A6,
    fwd_txn_id=0xC59, opcode=0x12, address=0x40070,
    do_not_go_to_sd=1, ret_to_src=0, target_mask=1,
)
NEXT_REQUEST = TXSNPRequest(
    task_valid=1, set_index=1, bank=1, tag=2, target_mask=0,
    txn_id=0xA36, fwd_nid=0x102, fwd_txn_id=0xB41, chi_opcode=0x06,
    ret_to_src=1, do_not_go_to_sd=0, snoop_ready=1,
)
NEXT_EXPECTED = TXSNPOutput(
    task_ready=1, snoop_valid=1, txn_id=0xA36, fwd_nid=0x102,
    fwd_txn_id=0xB41, opcode=0x06, address=0x80028,
    do_not_go_to_sd=0, ret_to_src=1, target_mask=0,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_stable_snapshots(txsnp_env):
    checkpoint = "C-TXSNP-READY"
    before = txsnp_env.coverage_report(checkpoint)
    first = txsnp_env.probe(REQUEST, EXPECTED, checkpoints=(checkpoint,))
    second = txsnp_env.probe(NEXT_REQUEST, NEXT_EXPECTED, checkpoints=(checkpoint,))

    assert txsnp_env.coverage_report(checkpoint) != before
    assert (first.ordinal, second.ordinal) == (1, 2)
    assert first.request == REQUEST
    assert first.output == EXPECTED
    assert second.request == NEXT_REQUEST
    assert second.output == NEXT_EXPECTED
    assert (first.permitted, second.permitted) == (False, True)
    assert txsnp_env.finish(expected_count=2) == TXSNPCounts(2, 2, 2, 2, 1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_wrong_expected_field(txsnp_env):
    checkpoint = "C-TXSNP-READY"
    before = txsnp_env.coverage_report(checkpoint)
    wrong = replace(EXPECTED, txn_id=0x134)
    with pytest.raises(
        AssertionError, match=r"vector 1 output mismatch: txn_id: expected=0x134, actual=0x135",
    ):
        txsnp_env.probe(REQUEST, wrong, checkpoints=(checkpoint,))
    assert txsnp_env.coverage_report(checkpoint) == before


@pytest.mark.selftest
@pytest.mark.envcheck
def test_replayed_snapshot_is_rejected(txsnp_env):
    first = txsnp_env.probe(REQUEST, EXPECTED)
    txsnp_env.finish(expected_count=1)

    checker = TXSNPChecker(Scoreboard("txsnp.replay_control"))
    checker.offer(REQUEST, EXPECTED)
    checker.observe(first)
    checker.offer(NEXT_REQUEST, NEXT_EXPECTED)
    with pytest.raises(AssertionError, match=r"sample order: expected vector 2, got 1"):
        checker.observe(first)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_missing_vector_is_rejected_at_finish(txsnp_env):
    txsnp_env.probe(REQUEST, EXPECTED)
    with pytest.raises(AssertionError, match=r"expected 2 complete vectors.*sampled=1"):
        txsnp_env.finish(expected_count=2)
    assert txsnp_env.finish(expected_count=1) == TXSNPCounts(1, 1, 1, 1, 0)
