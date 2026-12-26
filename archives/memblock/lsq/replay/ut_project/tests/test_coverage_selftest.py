"""Self-check for the LoadQueueReplay functional coverage model.

This selftest verifies internal traceability, auxiliary capture=False sampling,
transaction-group sample adapters and real-pin binding of signal groups. It
does not exercise DUT behavior and provides no functional verification credit.
"""

import pytest

import coverage as cov


@pytest.mark.selftest
def test_coverage_traceability_contract():
    summary = cov.validate_traceability()
    assert summary["formal_groups"] == len(cov.FORMAL_GROUP_DEFS)
    assert summary["requirements"] == 19
    assert summary["checkpoints"] == 19
    assert summary["active_scenarios"] == 42
    assert summary["signal_groups"] == 2
    assert summary["transaction_groups"] == 14


@pytest.mark.selftest
def test_coverage_auxiliary_capture_false():
    result = cov.selftest_auxiliary_sampling()
    assert result["samples"] == 2
    assert result["coverage"] == 100.0
    assert result["illegal_raised"] is True


@pytest.mark.selftest
def test_transaction_groups_sample_first_bin():
    groups = cov.instantiate_transaction_groups(capture=False)
    snapshots = {
        "lqr.admit.alloc": {
            "alloc_lane_pattern": cov.ALLOC_PATTERN_SINGLE,
            "alloc_slot_band": cov.ALLOC_BAND_LOW,
            "alloc_outcome": cov.ALLOC_OUTCOME_DISTINCT,
            "capacity_state": cov.CAPACITY_PARTIAL,
        },
        "lqr.admit.owner": {"owner_lifecycle_event": cov.OWNER_FIRST_ENQUEUE},
        "lqr.select.order": {
            "selected_lane": cov.SELECT_LANE_0,
            "bank_mapping": cov.BANK_MAP_LANE0,
            "parallel_activity": cov.PARALLEL_SINGLE_FIRE,
            "priority_group": cov.PRIORITY_HIGH,
            "window_relation": cov.WINDOW_EXACT,
            "age_order": cov.AGE_OLDER_FIRST,
        },
        "lqr.select.control": {
            "event_domain": cov.SELECT_DOMAIN_HOLD,
            "hold_state": cov.HOLD_READY0_STABLE,
            "cooldown_state": cov.COOLDOWN_BELOW,
        },
        "lqr.cause.code": {"cause_code": cov.CAUSE_UNCACHE},
        "lqr.cause.unlock": {"unlock_path": cov.UNLOCK_MA_PTR},
        "lqr.cause.negative": {
            "negative_control": cov.NEG_WRONG_SQ_VALUE,
            "blocking_outcome": cov.BLOCK_STAYS_THEN_LEGAL,
        },
        "lqr.payload": {
            "data_kind": cov.PAYLOAD_KIND_SCALAR,
            "instr_type": cov.INSTR_TYPE_SCALAR,
            "scalar_size_class": cov.SCALAR_SIZE_1B,
            "scalar_mask_derivation": cov.SCALAR_MASK_ALIGNED,
            "vector_aligned_type_class": cov.VECTOR_ALIGNED_LOW,
            "mask_source": cov.MASK_SOURCE_SCALAR,
            "exception_vec_cleared": cov.EXC_ZERO_TO_ZERO,
            "entrance_value": cov.ENTRANCE_HIGH_0X02,
            "forward_d_channel": cov.FLAG_CLEAR,
            "uncache_replay": cov.FLAG_CLEAR,
            "nc_replay": cov.FLAG_CLEAR,
            "uop_subset_preserved": 1,
            "vaddr_fullva_derived": 1,
            "mshr_id_preserved": 1,
            "replay_queue_idx_matches_slot": 1,
        },
        "lqr.redirect.cancel": {
            "redirect_state": cov.REDIRECT_STATE_PENDING,
            "cancel_outcome": cov.CANCEL_NO_REPLAY,
        },
        "lqr.redirect.recycle": {"recycle_event": cov.RECYCLE_PARTIAL_REFILL},
        "lqr.special.mode": {"special_event": cov.SPECIAL_BELOW_2047},
        "lqr.special.control": {"special_control": cov.SPECIAL_CTRL_LIMIT_LDWB_SELECTED},
        "lqr.idle.window": {
            "idle_window_class": cov.IDLE_EMPTY_WINDOW,
            "idle_replay_valid": cov.IDLE_VALID_NEGATIVE_ZERO,
        },
        "lqr.idle.negative": {
            "negative_input_class": cov.NEG_INPUT_WRONG_ID_HINT,
            "isolation_outcome": cov.ISOLATION_TARGET_BLOCKED,
        },
    }
    samplers = {
        "lqr.admit.alloc": cov.sample_admit_alloc,
        "lqr.admit.owner": cov.sample_admit_owner,
        "lqr.select.order": cov.sample_select_order,
        "lqr.select.control": cov.sample_select_control,
        "lqr.cause.code": cov.sample_cause_code,
        "lqr.cause.unlock": cov.sample_cause_unlock,
        "lqr.cause.negative": cov.sample_cause_negative,
        "lqr.payload": cov.sample_payload,
        "lqr.redirect.cancel": cov.sample_redirect_cancel,
        "lqr.redirect.recycle": cov.sample_redirect_recycle,
        "lqr.special.mode": cov.sample_special_mode,
        "lqr.special.control": cov.sample_special_control,
        "lqr.idle.window": cov.sample_idle_window,
        "lqr.idle.negative": cov.sample_idle_negative,
    }
    assert set(groups) == set(snapshots) == set(samplers)
    for name, group in groups.items():
        samplers[name](group, snapshots[name])
        report = group.report()
        assert report["samples"] == 1, name
        assert report["has_illegal"] is False, name


@pytest.mark.selftest
def test_transaction_group_missing_field_is_rejected():
    groups = cov.instantiate_transaction_groups()
    with pytest.raises(KeyError):
        cov.sample_payload(groups["lqr.payload"], {"data_kind": 0})


@pytest.mark.selftest
def test_signal_groups_bind_real_dut_pins(native_dut):
    reset_fields = cov.reset_fields_from_dut(native_dut)
    status_fields = cov.status_fields_from_dut(native_dut)
    assert set(reset_fields) == {(point.source or point.name) for point in cov.RESET_GROUP.points}
    assert set(status_fields) == {(point.source or point.name) for point in cov.STATUS_GROUP.points}
    reset_group = cov.build_reset_coverage_group(native_dut, native_dut.clock)
    status_group = cov.build_status_coverage_group(native_dut, native_dut.clock)
    assert reset_group.instance == "lqr.reset"
    assert status_group.instance == "lqr.status"
    assert reset_group.report()["sampling_backend"] is not None
    assert status_group.report()["sampling_backend"] is not None
