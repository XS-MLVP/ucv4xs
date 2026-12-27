"""Fixed-answer controls for the TXSNP reference plan and checker.

The literals come from the verification spec's minimum probe, handoff history,
and encoding boundaries. These synthetic snapshots test leaf characterization
and checker obligations without sampling DUT pins or functional coverage.
"""

from dataclasses import replace

import pytest

from suites.cache.llc.testbenches.txsnp.checker import TXSNPCounts
from suites.cache.llc.testbenches.txsnp.transactions import TXSNPOutput, TXSNPRequest, TXSNPSnapshot


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# docs/spec/verification/txsnp.md: minimum fixed answer and STALL-RELEASE.
_BLOCKED_REQUEST = TXSNPRequest(
    task_valid=1, set_index=3, bank=2, tag=1, target_mask=1,
    txn_id=0x135, fwd_nid=0x2A6, fwd_txn_id=0xC59, chi_opcode=0x12,
    ret_to_src=0, do_not_go_to_sd=1, snoop_ready=0,
)
_BLOCKED_OUTPUT = TXSNPOutput(
    task_ready=0, snoop_valid=1, txn_id=0x135, fwd_nid=0x2A6,
    fwd_txn_id=0xC59, opcode=0x12, address=0x40070,
    do_not_go_to_sd=1, ret_to_src=0, target_mask=1,
)
_READY_REQUEST = replace(_BLOCKED_REQUEST, snoop_ready=1)
_READY_OUTPUT = replace(_BLOCKED_OUTPUT, task_ready=1)
_HANDOFF = (
    TXSNPSnapshot(1, _BLOCKED_REQUEST, _BLOCKED_OUTPUT),
    TXSNPSnapshot(2, _BLOCKED_REQUEST, _BLOCKED_OUTPUT),
    TXSNPSnapshot(3, _READY_REQUEST, _READY_OUTPUT),
    TXSNPSnapshot(
        4, replace(_READY_REQUEST, txn_id=0xA36), replace(_READY_OUTPUT, txn_id=0xA36),
    ),
    TXSNPSnapshot(
        5, replace(_READY_REQUEST, task_valid=0), replace(_READY_OUTPUT, snoop_valid=0),
    ),
)


def _compare_handoff_prefix(plan, checker, count):
    for entry, snapshot in zip(plan.samples[:count], _HANDOFF[:count], strict=True):
        checker.offer(entry.request, entry.expected)
        checker.observe(snapshot)


def test_known_handoff_answers(txsnp_reference_model):
    plan, checker = txsnp_reference_model

    assert plan.expected_count == 25
    assert plan.permission_ordinals == (3, 4)
    assert tuple(sample.expected_permission for sample in plan.samples[:5]) == (
        False, False, True, True, False,
    )
    assert tuple(
        (sample.ordinal, sample.request.txn_id)
        for sample in _HANDOFF if sample.permitted
    ) == ((3, 0x135), (4, 0xA36))

    _compare_handoff_prefix(plan, checker, 5)
    assert checker.finish(expected_count=5) == TXSNPCounts(5, 5, 5, 5, 2)


def test_known_encoding_answers(txsnp_reference_model):
    plan, _ = txsnp_reference_model

    assert tuple(
        (sample.request.chi_opcode, sample.expected.opcode)
        for sample in plan.samples[9:13]
    ) == ((0x13, 0x13), (0x15, 0x15), (0x35, 0x15), (0x55, 0x15))

    assert tuple(
        (sample.request.tag, sample.request.set_index, sample.request.bank, sample.expected.address)
        for sample in plan.samples[13:22]
    ) == (
        (2, 3, 2, 0x80070),
        (1, 4, 2, 0x40090),
        (1, 3, 3, 0x40078),
        (0, 0, 1, 0x8),
        (0, 0, 2, 0x10),
        (0, 1, 0, 0x20),
        (0, 0x1000, 0, 0x20000),
        (1, 0, 0, 0x40000),
        (0x400_0000, 0, 0, 0x1000_0000_0000),
    )


def test_rejects_one_bit_address_displacement_in_model(txsnp_reference_model):
    plan, checker = txsnp_reference_model
    entry = plan.samples[0]
    # A model using bit 17 as the start of tag would answer 0x20070.
    wrong_expected = replace(entry.expected, address=0x20070)
    checker.offer(entry.request, wrong_expected)
    with pytest.raises(
        AssertionError,
        match=r"vector 1 output mismatch: address: expected=0x20070, actual=0x40070$",
    ):
        checker.observe(_HANDOFF[0])


@pytest.mark.parametrize(
    ("output", "diagnostic"),
    [
        pytest.param(
            replace(_BLOCKED_OUTPUT, target_mask=0),
            r"vector 1 output mismatch: target_mask: expected=0x1, actual=0x0$",
            id="ready-gated-mask",
        ),
        pytest.param(
            replace(_BLOCKED_OUTPUT, txn_id=0xC59, fwd_txn_id=0x135),
            r"vector 1 output mismatch: txn_id: expected=0x135, actual=0xc59, "
            r"fwd_txn_id: expected=0xc59, actual=0x135$",
            id="swapped-transaction-roles",
        ),
    ],
)
def test_rejects_wrong_output_fields(txsnp_reference_model, output, diagnostic):
    plan, checker = txsnp_reference_model
    first = plan.samples[0]
    checker.offer(first.request, first.expected)
    with pytest.raises(AssertionError, match=diagnostic):
        checker.observe(replace(_HANDOFF[0], output=output))


def test_rejects_replay_one_phase_late(txsnp_reference_model):
    plan, checker = txsnp_reference_model
    _compare_handoff_prefix(plan, checker, 2)

    third = plan.samples[2]
    checker.offer(third.request, third.expected)
    with pytest.raises(AssertionError, match=r"sample order: expected vector 3, got 2$"):
        checker.observe(_HANDOFF[1])


@pytest.mark.parametrize(
    ("snapshot", "diagnostic"),
    [
        pytest.param(
            replace(_HANDOFF[3], request=_HANDOFF[2].request),
            r"vector 4 input readback: txn_id: expected=0xa36, actual=0x135$",
            id="stale-input",
        ),
        pytest.param(
            replace(_HANDOFF[3], output=_HANDOFF[2].output),
            r"vector 4 output mismatch: txn_id: expected=0xa36, actual=0x135$",
            id="stale-output",
        ),
    ],
)
def test_rejects_stale_identity_at_correct_ordinal(txsnp_reference_model, snapshot, diagnostic):
    plan, checker = txsnp_reference_model
    _compare_handoff_prefix(plan, checker, 3)

    fourth = plan.samples[3]
    checker.offer(fourth.request, fourth.expected)
    with pytest.raises(AssertionError, match=diagnostic):
        checker.observe(snapshot)


def test_rejects_missing_observation_at_finish(txsnp_reference_model):
    plan, checker = txsnp_reference_model
    _compare_handoff_prefix(plan, checker, 4)

    fifth = plan.samples[4]
    checker.offer(fifth.request, fifth.expected)
    with pytest.raises(AssertionError, match=r"sample missing for vector 5$"):
        checker.finish(expected_count=5)


def test_rejects_omitted_submission_at_finish(txsnp_reference_model):
    plan, checker = txsnp_reference_model
    _compare_handoff_prefix(plan, checker, 4)

    with pytest.raises(
        AssertionError,
        match=r"expected 5 complete vectors.*offered=4, sampled=4, compared=4, matched=4",
    ):
        checker.finish(expected_count=5)


def test_rejects_duplicate_observation(txsnp_reference_model):
    plan, checker = txsnp_reference_model
    _compare_handoff_prefix(plan, checker, 5)

    with pytest.raises(AssertionError, match=r"unexpected sample for vector 5$"):
        checker.observe(_HANDOFF[4])
    assert checker.finish(expected_count=5) == TXSNPCounts(5, 5, 5, 5, 2)
