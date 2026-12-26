"""Local self-checks for the EnterSbufferQueue functional coverage model."""

import pytest

import coverage as cov


CHECKPOINT_IDS = (
    "C-RESET",
    "C-RESET-EDGE",
    "C-RESET-DATA",
    "C-DOMAIN-STATIC",
    "C-ADMIT",
    "C-ADMIT-ACCEPT",
    "C-ORDER",
    "C-COMPACT",
    "C-NO-BYPASS",
    "C-EMPTY",
    "C-HOLD",
    "C-REUSE",
    "C-REUSE-FULL",
    "C-CREDIT",
    "C-CREDIT-SPLIT",
    "C-CREDIT-SAME-CYCLE",
    "C-PAYLOAD",
    "C-IDLE",
    "C-CONCURRENT",
    "C-THROUGHPUT",
)


@pytest.mark.selftest
def test_coverage_groups_and_checkpoint_traceability():
    """Each formal group must declare valid traceability and live schema."""
    assert cov.__file__.endswith("ut_project/coverage.py"), cov.__file__
    assert set(cov.FORMAL_GROUP_DEFS) == set(cov.GROUP_TRACEABILITY)
    seen_checkpoints = set()
    seen_scenarios = set()
    for name, definition in cov.FORMAL_GROUP_DEFS.items():
        item = cov.GROUP_TRACEABILITY[name]
        assert item["behavior_group"].startswith("G-")
        assert definition.description
        assert item["requirements"]
        assert item["checkpoints"]
        assert item["scenarios"]
        assert item["observation"]
        for checkpoint in item["checkpoints"]:
            assert checkpoint in definition.description, (name, checkpoint)
            seen_checkpoints.add(checkpoint)
        for scenario in item["scenarios"]:
            assert scenario in definition.description, (name, scenario)
            seen_scenarios.add(scenario)
        assert definition.goal == 100.0
        for point in definition.points:
            assert point.goal == 100.0
            assert point.description
    assert set(CHECKPOINT_IDS) <= seen_checkpoints
    assert len(seen_checkpoints) == len(CHECKPOINT_IDS)
    assert set(cov.CHECKPOINT_OBSERVATION_CONTRACTS) == set(CHECKPOINT_IDS)
    for checkpoint, contract in cov.CHECKPOINT_OBSERVATION_CONTRACTS.items():
        assert contract["group"] in cov.FORMAL_GROUP_DEFS, checkpoint
        assert contract["sample"] in dir(cov.EnterSbufferCoverage), checkpoint
        assert contract["legal_stimulus"], checkpoint
        assert contract["sampling_phase"], checkpoint
        assert contract["valid_condition"], checkpoint
        assert contract["comparison"], checkpoint


@pytest.mark.selftest
def test_manual_sampling_and_auxiliary_selftest_isolation():
    """Formal and capture=False self-check groups support manual sampling."""
    local = cov.EnterSbufferCoverage(
        instance_prefix="selftest_local", capture=False
    )
    local.sample_reset(
        reset_context=0,
        old_uid_result=0,
        post_reset_progress=0,
        edge_observation=0,
        data_lane_observation=0,
    )
    local.sample_admit(
        occupancy_before=0,
        out_fire_count=0,
        ready_pair=3,
        accept_count=1,
        admit_case=1,
        domain_event=0,
    )
    local.sample_order(
        order_event=0,
        queue_length=0,
        empty=1,
        no_bypass=0,
    )
    local.sample_hold(
        hold_depth=0,
        hold_cycles=1,
        hold_state=0,
        resume_pattern=0,
    )
    local.sample_reuse(
        reuse_form=0,
        full_block_fire=0,
        isolation_check=0,
        reuse_credit_context=0,
    )
    local.sample_credit(
        credit_value=1,
        fire=1,
        credit_event=1,
        split_case=0,
        same_cycle_case=0,
        pulse_total=1,
        credit_path=0,
    )
    local.sample_payload(
        field_mode=0,
        field_lane_source=0,
        field_route=0,
        field_checked=0,
        field_result=0,
    )
    local.sample_idle(
        idle_context=0,
        noise_kind=0,
        idle_effect=0,
    )
    local.sample_concurrent(
        traffic_mode=0,
        conserve_invariant=0,
        throughput_check=0,
    )
    reports = local.report()
    assert set(reports) == set(cov.FORMAL_GROUP_DEFS)
    for name, report in reports.items():
        assert report["samples"] == 1, (name, report)
        assert report["schema_digest"], name
        assert report["coverage"] > 0.0, (name, report["coverage"])
        assert report["points"], name
    cov.selftest_coverage_model()
