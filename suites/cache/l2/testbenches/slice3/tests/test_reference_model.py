"""Model self-checks with known samples and paired wrong-rule controls.

These tests exercise only the independent Python model.  They do not run the
DUT and are marked ``selftest``/``modelcheck`` rather than scenario credit.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.slice3.model import (
    Basis,
    CacheAddress,
    MODEL_RULES,
    ModelGapError,
    ModelProtocolViolation,
    ModelStateError,
    MshrMissActivity,
    SnoopAddress,
    TaggedSetCacheModel,
    compute_chi_data_check,
    decode_rx_dat_beat,
    is_dcache_hint_source,
    map_prefetch_request,
    predict_l2_miss,
)


def _known_a_address() -> tuple[int, int, int, int]:
    tag = 0x12345
    set_index = 0x2A5
    ignored_slice_bits = 0x2
    offset = 0x38
    address = (
        (tag << 18)
        | (set_index << 8)
        | (ignored_slice_bits << 6)
        | offset
    )
    return address, tag, set_index, offset


def _a_request(address: int, *, source: int = 0x23) -> dict[str, int]:
    return {
        "opcode": 4,
        "param": 0,
        "size": 3,
        "source": source,
        "address": address,
        "user_reqSource": 1,
        "user_alias": 2,
        "user_vaddr": 0xABC,
        "echo_isKeyword": 0,
        "user_needHint": 1,
        "corrupt": 0,
    }


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_rules_keep_derive_basis_and_open_limits():
    rules = {rule.rule_id: rule for rule in MODEL_RULES}
    assert rules["RM-A-ADDRESS"].basis is Basis.INFERRED
    assert rules["RM-E-PERF-OPEN"].basis is Basis.OPEN
    assert "no independent counter event map" in (
        rules["RM-E-PERF-OPEN"].limitation.lower()
    )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_starts_empty_and_cleans_up(slice3_reference_model):
    assert slice3_reference_model.closed is False
    assert slice3_reference_model.accepted_sources == ()
    assert slice3_reference_model.cache.snapshot() == {}

    address, _, _, _ = _known_a_address()
    slice3_reference_model.accept_a(_a_request(address, source=0x23))
    slice3_reference_model.cache.fill(address, 0xCAFE)
    assert slice3_reference_model.accepted_sources == (0x23,)
    assert slice3_reference_model.cache.resident_count(0x2A5) == 1

    slice3_reference_model.close()
    assert slice3_reference_model.closed is True
    assert slice3_reference_model.accepted_sources == ()
    assert slice3_reference_model.cache.snapshot() == {}
    assert slice3_reference_model.refills.completed_slots == frozenset()

    # Fixture finalization calls close again; cleanup must remain idempotent.
    slice3_reference_model.close()
    assert slice3_reference_model.closed is True


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_a_address_mapping_known_sample_and_wrong_bit_placement_control(ut_check):
    address, tag, set_index, offset = _known_a_address()
    coordinates = CacheAddress.from_a_address(address)
    actual = {
        "tag": coordinates.tag,
        "set": coordinates.set_index,
        "offset": coordinates.offset,
        "task_address": coordinates.task_address,
        "error_address": coordinates.error_address,
        "chi_address": coordinates.chi_request_address(slice_id=3),
    }
    expected = {
        "tag": tag,
        "set": set_index,
        "offset": offset,
        "task_address": (tag << 16) | (set_index << 6) | offset,
        "error_address": (tag << 16) | (set_index << 6) | offset,
        "chi_address": (
            (tag << 18) | (set_index << 8) | (3 << 6) | offset
        ),
    }
    ut_check("RM-A-ADDRESS", expected=expected, actual=actual)

    # Wrong rule: retain the input's bits [7:6] in the internal/error address.
    wrong_task = (tag << 16) | (set_index << 6) | (2 << 6) | offset
    wrong = dict(actual)
    wrong["task_address"] = wrong_task
    with pytest.raises(ScoreboardMismatch, match="RM-A-ADDRESS"):
        ut_check("RM-A-ADDRESS", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_prefetch_rearrangement_known_sample_and_wrong_set_rule(ut_check):
    tag = 0x80000005
    set_index = 0x2AB
    mapped = map_prefetch_request(
        tag=tag,
        set_index=set_index,
        vaddr=0x123456,
        need_t=1,
        source=0x11,
        pf_source=9,
        cdp_pf_depth=2,
    )
    actual = {
        "tag": mapped.tag,
        "set": mapped.set_index,
        "offset": mapped.offset,
        "opcode": mapped.opcode,
        "param": mapped.param,
        "size": mapped.size,
        "from_l2pft": mapped.from_l2pft,
        "dropped_set_bits": mapped.dropped_set_bits,
    }
    expected = {
        "tag": 0x20000001,
        "set": 0x1AA,
        "offset": 0,
        "opcode": 5,
        "param": 1,
        "size": 6,
        "from_l2pft": 1,
        "dropped_set_bits": 3,
    }
    ut_check("RM-P-ADDRESS", expected=expected, actual=actual)

    # Wrong rule: place source set[1:0] in low bits instead of tag[1:0].
    wrong = dict(actual)
    wrong["set"] = ((tag & 0x3) << 8) | (set_index & 0xFF)
    with pytest.raises(ScoreboardMismatch, match="RM-P-ADDRESS"):
        ut_check("RM-P-ADDRESS", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_prefetch_priority_is_a_first_and_wrong_arith_or_rule_differs(
    slice3_reference_model, ut_check
):
    cases = [(0, 0), (1, 0), (0, 1), (1, 1)]
    actual = [
        {
            "task_ready": ready,
            "a_valid": a_valid,
            "prefetch_ready": slice3_reference_model.expected_prefetch_ready(
                task_ready=ready, a_valid=a_valid
            ),
        }
        for ready, a_valid in cases
    ]
    expected = [
        {"task_ready": 0, "a_valid": 0, "prefetch_ready": 0},
        {"task_ready": 1, "a_valid": 0, "prefetch_ready": 1},
        {"task_ready": 0, "a_valid": 1, "prefetch_ready": 0},
        {"task_ready": 1, "a_valid": 1, "prefetch_ready": 0},
    ]
    ut_check("RM-P-PRIO", expected=expected, actual=actual)

    # Wrong rule: ignore A priority and leave prefetch ready asserted.
    wrong = [
        {
            "task_ready": ready,
            "a_valid": a_valid,
            "prefetch_ready": int(bool(ready)),
        }
        for ready, a_valid in cases
    ]
    with pytest.raises(ScoreboardMismatch, match="RM-P-PRIO"):
        ut_check("RM-P-PRIO", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_chi_data_check_odd_parity_known_vectors_and_wrong_even_rule(ut_check):
    all_zero_bytes = 0
    one_low_bit = 1
    all_one_bytes = (1 << 256) - 1
    two_sparse_bytes = 0x0101

    actual = {
        "all_zero_bytes": compute_chi_data_check(all_zero_bytes),
        "one_low_bit": compute_chi_data_check(one_low_bit),
        "all_one_bytes": compute_chi_data_check(all_one_bytes),
        "two_sparse_bytes": compute_chi_data_check(two_sparse_bytes),
    }
    expected = {
        "all_zero_bytes": 0xFFFFFFFF,
        "one_low_bit": 0xFFFFFFFE,
        "all_one_bytes": 0xFFFFFFFF,
        "two_sparse_bytes": 0xFFFFFFFC,
    }
    ut_check("RM-R-CHECK", expected=expected, actual=actual)

    # Wrong rule: emit even-parity check bits, the complement in every lane.
    wrong = {
        "all_zero_bytes": 0x00000000,
        "one_low_bit": 0x00000001,
        "all_one_bytes": 0x00000000,
        "two_sparse_bytes": 0x00000003,
    }
    with pytest.raises(ScoreboardMismatch, match="RM-R-CHECK"):
        ut_check("RM-R-CHECK", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_refill_first_last_middle_beats_and_wrong_half_order(
    slice3_reference_model, ut_check
):
    first = int("0123456789ABCDEFFEDCBA9876543210" * 2, 16)
    last = int("F0E1D2C3B4A5968778695A4B3C2D1E0F" * 2, 16)
    middle = (1 << 256) - 1
    first_check = compute_chi_data_check(first)
    last_check = compute_chi_data_check(last)
    middle_check = compute_chi_data_check(middle)

    model = slice3_reference_model.refills
    updates = [
        model.ingest(
            valid=1,
            txn_id=0x003,
            data_id=0,
            data=first,
            data_check=first_check,
            resp_err=0,
            poison=0,
        ),
        model.ingest(
            valid=1,
            txn_id=0x003,
            data_id=1,
            data=middle,
            data_check=middle_check,
            resp_err=0,
            poison=0,
        ),
        model.ingest(
            valid=1,
            txn_id=0x003,
            data_id=3,
            data=middle,
            data_check=middle_check,
            resp_err=0,
            poison=0,
        ),
    ]
    assert all(update.line_after.complete is False for update in updates)
    last_update = model.ingest(
        valid=1,
        txn_id=0xa03,
        data_id=2,
        data=last,
        data_check=last_check,
        resp_err=0,
        poison=0,
    )

    actual = {
        "slots": [update.effect.mshr_slot for update in updates]
        + [last_update.effect.mshr_slot],
        "masks": [update.effect.beat_mask for update in updates]
        + [last_update.effect.beat_mask],
        "notifies": [update.effect.notifies_mshr for update in updates]
        + [last_update.effect.notifies_mshr],
        "complete_before_last": updates[-1].line_after.complete,
        "complete_after_last": last_update.line_after.complete,
        "line": model.expected_line(3),
    }
    expected = {
        "slots": [3, 3, 3, 3],
        "masks": [1, 0, 0, 2],
        "notifies": [1, 0, 0, 1],
        "complete_before_last": False,
        "complete_after_last": True,
        "line": (last << 256) | first,
    }
    ut_check("RM-R-DAT", expected=expected, actual=actual)

    # Wrong rule: swap first and last halves.
    wrong = dict(actual)
    wrong["line"] = (first << 256) | last
    with pytest.raises(ScoreboardMismatch, match="RM-R-DAT"):
        ut_check("RM-R-DAT", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_refill_unmatched_slot_does_not_mutate_history(slice3_reference_model):
    model = slice3_reference_model.refills
    clean = 0x1234
    check = compute_chi_data_check(clean)
    model.ingest(
        valid=1,
        txn_id=0x002,
        data_id=0,
        data=0x1111,
        data_check=compute_chi_data_check(0x1111),
        resp_err=0,
        poison=0,
    )
    before = model.assembly(2)
    unmatched = model.ingest(
        valid=1,
        txn_id=0x20,
        data_id=2,
        data=clean,
        data_check=check,
        resp_err=0,
        poison=0,
    )
    assert unmatched.matched is False
    assert unmatched.slot is None
    assert model.assembly(2) == before
    assert model.completed_slots == frozenset()
    # A low byte 0x20 is outside the 16 modeled slots and cannot complete slot 2.
    assert model.assembly(3) is None


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_rxdat_corrupt_exact_rules_and_wrong_nonzero_resperr_rule(ut_check):
    data = int("00112233445566778899AABBCCDDEEFF" * 2, 16)
    data_check = compute_chi_data_check(data)

    def corrupt_for(
        *, check: int = data_check, resp_err: int = 0, poison: int = 0
    ) -> int:
        return decode_rx_dat_beat(
            valid=1,
            txn_id=3,
            data_id=0,
            data=data,
            data_check=check,
            resp_err=resp_err,
            poison=poison,
        ).corrupt

    samples = {
        "clean": corrupt_for(),
        "resp1": corrupt_for(resp_err=1),
        "resp2": corrupt_for(resp_err=2),
        "resp3": corrupt_for(resp_err=3),
        "poison": corrupt_for(poison=1),
        "bad_parity": corrupt_for(check=data_check ^ 1),
    }
    expected = {
        "clean": 0,
        "resp1": 0,
        "resp2": 1,
        "resp3": 1,
        "poison": 1,
        "bad_parity": 1,
    }
    ut_check("RM-R-CORRUPT", expected=expected, actual=samples)

    # Wrong rule: any non-zero respErr is corrupt; respErr==01 is allowed here.
    wrong = dict(samples)
    wrong["resp1"] = 1
    with pytest.raises(ScoreboardMismatch, match="RM-R-CORRUPT"):
        ut_check("RM-R-CORRUPT", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_snoop_address_known_sample_and_wrong_raw_offset(ut_check):
    tag = 0x23456
    set_index = 0x155
    ignored = 0x2
    lane = 0x5
    address = (tag << 15) | (set_index << 5) | (ignored << 3) | lane
    mapped = SnoopAddress.from_address(address)
    actual = {
        "tag": mapped.tag,
        "set": mapped.set_index,
        "offset": mapped.offset,
        "ignored": mapped.ignored_bits,
        "task_address": mapped.task_address,
    }
    expected = {
        "tag": tag,
        "set": set_index,
        "offset": lane << 3,
        "ignored": ignored,
        "task_address": (tag << 16) | (set_index << 6) | (lane << 3),
    }
    ut_check("RM-R-SNP-ADDRESS", expected=expected, actual=actual)

    # Wrong rule: leak ignored address[4:3] into the task offset.
    wrong = dict(actual)
    wrong["offset"] = address & 0x3F
    with pytest.raises(ScoreboardMismatch, match="RM-R-SNP-ADDRESS"):
        ut_check("RM-R-SNP-ADDRESS", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_line_history_is_order_independent_and_does_not_invent_victim(
    slice3_reference_model, ut_check
):
    first_address = (
        0x111 << 18
    ) | (0x55 << 8)
    second_address = (
        0x222 << 18
    ) | (0x55 << 8)
    first_data = int("11" * 64, 16)
    second_data = int("22" * 64, 16)

    forward = slice3_reference_model.cache
    forward.fill(first_address, first_data)
    forward.fill(second_address, second_data)
    reverse = TaggedSetCacheModel()
    reverse.fill(second_address, second_data)
    reverse.fill(first_address, first_data)

    actual = {
        "forward_first": forward.expected_read_line(first_address),
        "reverse_first": reverse.expected_read_line(first_address),
        "forward_second": forward.expected_read_line(second_address),
        "reverse_second": reverse.expected_read_line(second_address),
        "count": forward.resident_count(0x55),
    }
    expected = {
        "forward_first": first_data,
        "reverse_first": first_data,
        "forward_second": second_data,
        "reverse_second": second_data,
        "count": 2,
    }
    ut_check("RM-M-LINE-HISTORY", expected=expected, actual=actual)

    forward.write_full_line(first_address, first_data ^ 1)
    assert forward.lookup(first_address).dirty is True
    assert forward.invalidate(first_address).data == first_data ^ 1
    assert forward.lookup(first_address) is None

    # Fill all eight tags; adding a ninth must not guess a replacement victim.
    for tag in range(0x300, 0x307):
        forward.fill((tag << 18) | (0x55 << 8), tag)
    with pytest.raises(ModelGapError, match="replacement victim"):
        forward.fill((0x308 << 18) | (0x55 << 8), 0x308)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_credit_query_known_sample_and_wrong_source_identity(
    slice3_reference_model, ut_check
):
    credits = slice3_reference_model.credits
    credits.on_retry_ack(5, src_id=0x321, pcredit_type=9)
    expected_obligation = credits.expected_query(5)
    actual = {
        "valid": expected_obligation is not None,
        "slot": expected_obligation.slot,
        "srcID": expected_obligation.src_id,
        "pCrdType": expected_obligation.pcredit_type,
    }
    expected = {"valid": True, "slot": 5, "srcID": 0x321, "pCrdType": 9}
    ut_check("RM-R-CRED", expected=expected, actual=actual)

    # Wrong rule: extend the 8-bit TileLink source into the 11-bit CHI srcID.
    wrong = dict(actual)
    wrong["srcID"] = 0x023
    with pytest.raises(ScoreboardMismatch, match="RM-R-CRED"):
        ut_check("RM-R-CRED", expected=expected, actual=wrong)

    credits.on_grant(5)
    assert credits.expected_query(5) is None
    with pytest.raises(ModelProtocolViolation, match="no pending RetryAck"):
        credits.on_grant(5)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_l2_miss_property_filters_source_and_channel_with_wrong_or_rule(ut_check):
    activities = (
        MshrMissActivity(valid=0, channel=0, request_source=2),
        MshrMissActivity(valid=1, channel=1, request_source=3),
        MshrMissActivity(valid=1, channel=0, request_source=1),
    )
    zero = {"l2Miss": predict_l2_miss(activities)}
    active = (
        *activities,
        MshrMissActivity(valid=1, channel=0, request_source=3),
    )
    one = {"l2Miss": predict_l2_miss(active)}
    ut_check("RM-E-L2MISS", expected={"l2Miss": False}, actual=zero)
    ut_check("RM-E-L2MISS", expected={"l2Miss": True}, actual=one)

    # Wrong rule: OR only the valid bit and ignore channel/requestSource.
    with pytest.raises(ScoreboardMismatch, match="RM-E-L2MISS"):
        ut_check(
            "RM-E-L2MISS",
            expected={"l2Miss": False},
            actual={"l2Miss": any(item.valid for item in activities)},
        )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_mshr_txnid_properties_and_duplicate_slot_rejection(slice3_reference_model):
    checker = slice3_reference_model.mshrs
    assert checker.issue(0x003, "source:0x23") == 3
    with pytest.raises(ModelProtocolViolation, match="already owned"):
        checker.issue(0x003, "source:0x24")
    with pytest.raises(ModelProtocolViolation, match="non-zero high nibble"):
        checker.issue(0x103, "source:0x25")
    with pytest.raises(ModelProtocolViolation, match="outside slots"):
        checker.issue(0x010, "source:0x26")
    assert checker.complete(0x003) == "source:0x23"
    checker.finish()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_hint_dcache_classification_and_wrong_low_six_bit_rule(ut_check):
    sources = [0x00, 0x23, 0x24, 0x63, 0x83]
    actual = {hex(source): is_dcache_hint_source(source) for source in sources}
    expected = {
        "0x0": True,
        "0x23": True,
        "0x24": False,
        "0x63": False,
        "0x83": False,
    }
    ut_check("RM-P-HINT-CLASS", expected=expected, actual=actual)

    # Wrong rule: inspect only source[5:0] and ignore source[7:6].
    wrong = dict(actual)
    wrong["0x63"] = True
    with pytest.raises(ScoreboardMismatch, match="RM-P-HINT-CLASS"):
        ut_check("RM-P-HINT-CLASS", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_identity_flow_and_open_rules_are_explicit(
    slice3_reference_model,
):
    address, _, _, _ = _known_a_address()
    model = slice3_reference_model
    accepted = model.accept_a(_a_request(address, source=0x23))
    assert model.expected_d_identity(accepted) == {"source": 0x23}
    with pytest.raises(ModelProtocolViolation, match="already outstanding"):
        model.accept_a(_a_request(address, source=0x23))
    assert model.complete_d_source(0x23) == accepted
    with pytest.raises(ModelProtocolViolation, match="no accepted request"):
        model.complete_d_source(0x23)

    with pytest.raises(ModelGapError, match="FC-E-PERF"):
        model.predict_performance_counters()
    with pytest.raises(ModelGapError, match="replacement victim"):
        model.predict_replacement_victim()
    with pytest.raises(ModelGapError, match="OP-06"):
        model.predict_error_timing()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_incomplete_refill_is_not_promoted_to_an_expected_line(slice3_reference_model):
    model = slice3_reference_model.refills
    data = 0x5A
    model.ingest(
        valid=1,
        txn_id=7,
        data_id=0,
        data=data,
        data_check=compute_chi_data_check(data),
        resp_err=0,
        poison=0,
    )
    with pytest.raises(ModelStateError, match="complete line"):
        model.expected_line(7)
