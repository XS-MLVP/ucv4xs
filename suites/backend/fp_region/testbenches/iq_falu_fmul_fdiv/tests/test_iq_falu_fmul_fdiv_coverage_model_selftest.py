"""Definition-level self-check for the functional coverage model.

``@pytest.mark.selftest``: this does not drive the DUT and is not DUT functional
credit.  It proves that every formal coverage group/point/bin is a valid Toffee
declaration, that checkpoint and functional-point IDs are traceable, and that
the ``capture=False`` auxiliary and open-characterisation groups sample locally.
Whether the real scenario sampling path runs is established by the coverage-fill
case and the signed full run.
"""

import pytest

_FIELDS = {
    "iq_enq": {
        "enq_offer": 3, "flush_cycle": 0, "capacity_seen": 1, "accepted_delta": 2,
    },
    "iq_alloc": {
        "fast_free_before": 2, "moved_count": 2, "slot_released": 1,
    },
    "iq_wakeup": {
        "wake_group": 1, "hit": 1, "port_count": 2, "target_source": 0,
        "ready_after": 1, "bypass_updated": 1,
    },
    "iq_issue_arb": {
        "deq_valid": 1, "candidate_count": 2, "selection_is_oldest": 1,
        "same_cycle_enq_issue": 1,
    },
    "iq_issue_payload": {
        "fu_type_bits": 3, "latency_boundary": 2, "busy_valid": 0,
        "non_fixed_lat": 1, "payload_match": 1,
    },
    "iq_response": {
        "channel": 0, "kind": 0, "issued_match": 1, "timer_stage": 3,
        "duplicate_release": 0,
    },
    "iq_cancel": {
        "cancel_kind": 4, "target_source": 1, "hit": 1, "entry_still_valid": 1,
    },
    "iq_flush": {
        "flush_valid": 1, "flush_level": 1, "flush_is_former": 0, "same_cycle_enq": 1,
    },
    "iq_reset": {
        "reset_active": 1, "entries_before": 2, "deq_valid_during_reset": 0,
        "can_accept_during_reset": 1, "valid_num_during_reset": 0,
        "busy_valid_during_reset": 0, "post_reset_accept": 1,
    },
    "iq_capacity": {
        "fast_free": 1, "can_accept": 0, "valid_num": 17,
    },
    "iq_obs_field": {
        "src_type_low3": 5, "gp_ren": 1, "fp_ren": 0, "vp_ren": 1,
        "src12_rev": 1, "mapping_match": 1,
    },
}


@pytest.mark.selftest
def test_coverage_definitions_are_valid_and_sample():
    import suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.coverage as cov

    defs = cov.group_definitions()
    assert len(defs) == 11
    assert len(cov.COVERAGE_GROUPS) == 11
    formal_ids = {
        "C-ENQ", "C-ALLOC", "C-WAKE", "C-ARB", "C-PAYLOAD", "C-RESP",
        "C-CANCEL", "C-FLUSH", "C-RESET", "C-CAP", "C-OBS-FIELD",
    }
    open_ids = {"C-BYPASS-ENC", "C-RESP-CHANNEL", "C-FLUSH-SEM"}
    joined = " ".join(d.description for d in defs)
    for cid in formal_ids:
        assert cid in joined, cid
    assert set(cov.CHECKPOINT_IDS) == formal_ids | open_ids
    assert len(cov.CHECKPOINT_IDS) == 14
    assert set(cov.GROUP_SAMPLING_PLAN) == {d.name for d in defs}
    for name, plan in cov.GROUP_SAMPLING_PLAN.items():
        assert {"checkpoint", "stimulus", "phase", "valid", "comparison"} <= set(plan), name
        assert plan["checkpoint"] in formal_ids, name
    join_points = " ".join(p.description for d in defs for p in d.points)
    for fp in ["FP-ENQ-1", "FP-ALLOC-2", "FP-WAKE-1", "FP-ARB-1", "FP-PAYLOAD-2",
               "FP-RESP-1", "FP-CANCEL-2", "FP-FLUSH-1", "FP-RESET-1", "FP-CAP-1",
               "FP-OBS-1"]:
        assert fp in join_points, fp
    assert "OPEN-BYPASS-01" not in joined

    point_count = sum(len(d.points) for d in defs)
    bin_count = sum(len(p.bins) for d in defs for p in d.points)
    assert (point_count, bin_count) == (51, 128), (point_count, bin_count)

    model = cov.Coverage(capture=False)
    for name, fields in _FIELDS.items():
        model.group(name).sample(dict(fields))
    report = model.report()
    assert set(report) == set(_FIELDS)
    for name, group_report in report.items():
        assert group_report, name

    aux = cov.SELFCHECK_GROUP.instantiate("probe.selfcheck", capture=False)
    aux.sample({"occupancy_model": 1, "no_duplicate_issue": 1,
                "reset_zeroing": 1, "capacity_relation": 1, "alloc_conserved": 1})
    assert aux.report()

    open_model = cov.OpenCharacterization()
    open_model.sample_bypass_enc({"source_index": 4, "bypass_delay": 2})
    open_model.sample_resp_channel({"timer_to_channel": 2})
    open_model.sample_flush_sem({"level_is_former": 3})
    assert len(open_model.report()) == 3
