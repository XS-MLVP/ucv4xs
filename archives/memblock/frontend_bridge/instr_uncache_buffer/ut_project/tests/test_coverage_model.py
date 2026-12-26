"""Self-check for the InstrUncacheBuffer functional coverage model.

This is verification-infrastructure evidence only (marked selftest); it is not
DUT functional coverage credit and does not claim any simulation passed.

It checks:
* scenario/checkpoint/requirement traceability between the signed specs and
  the formal coverage group descriptions;
* explicit disposal of deferred/gap/out-of-domain scenarios;
* that formal groups expose non-empty points and bins;
* the payload builders and single sample() entry point on capture=False local
  copies of every monitor-sampled group (no unmatched/unknown samples);
* the capture=False auxiliary self-check group and a negative control proving
  an unmatched sample does not hit a bin.
"""

import re
from pathlib import Path

import pytest
import yaml

import coverage as cov

SPEC_DIR = Path(__file__).resolve().parent.parent / "docs" / "spec"


def _load_yaml_block(path, kind):
    text = path.read_text(encoding="utf-8")
    blocks = re.findall(r"```yaml\s*\n(.*?)```", text, re.S)
    for block in blocks:
        data = yaml.safe_load(block)
        if (
            isinstance(data, dict)
            and data.get("kind") == kind
            and data.get("dut") == cov.DUT_NAME
        ):
            return data
    raise AssertionError(f"no {kind} YAML block for {cov.DUT_NAME} in {path}")


def _schema_text(schema):
    parts = [schema.get("description") or ""]
    for point in schema.get("points", []):
        parts.append(point.get("description") or "")
    for cross in schema.get("crosses", []):
        parts.append(cross.get("description") or "")
    return "\n".join(parts)


def _inspect_schema(definition, key):
    group = definition.instantiate(f"selftest.inspect.{key}", capture=False)
    return group.report()["schema"]


@pytest.mark.selftest
def test_coverage_traceability_matches_specs():
    design = _load_yaml_block(
        SPEC_DIR / "design" / "InstrUncacheBuffer.md", "design"
    )
    verification = _load_yaml_block(
        SPEC_DIR / "verification" / "InstrUncacheBuffer.md", "verification"
    )

    spec_scenarios = {row["id"]: row for row in verification["scenarios"]}
    active = {
        sid for sid, row in spec_scenarios.items() if row["status"] == "active"
    }
    nonactive = {
        sid for sid, row in spec_scenarios.items() if row["status"] != "active"
    }
    assert active == set(cov.ACTIVE_SCENARIOS)
    assert nonactive == set(cov.DEFERRED_SCENARIOS)

    matrix_status = {
        row["scenario"]: row["status"]
        for row in verification["behavior_matrix"]
    }
    for sid in nonactive:
        row = cov.DEFERRED_SCENARIOS[sid]
        assert row["reason"].strip()
        assert row["owner"].strip()
        assert row["status"] == matrix_status[sid], (sid, row["status"], matrix_status[sid])
        assert row["checkpoint"] in cov.CHECKPOINT_IDS
        assert row["requirement"] in cov.REQUIREMENT_IDS

    spec_checkpoints = {row["id"] for row in design["checkpoints"]}
    spec_requirements = {row["id"] for row in design["requirements"]}
    assert set(cov.CHECKPOINT_IDS) == spec_checkpoints
    assert set(cov.REQUIREMENT_IDS) == spec_requirements


@pytest.mark.selftest
def test_formal_descriptions_link_all_ids():
    design = _load_yaml_block(
        SPEC_DIR / "design" / "InstrUncacheBuffer.md", "design"
    )
    verification = _load_yaml_block(
        SPEC_DIR / "verification" / "InstrUncacheBuffer.md", "verification"
    )
    active_requirements = {
        row["requirement"]
        for row in verification["scenarios"]
        if row["status"] == "active"
    }
    active_checkpoints = {
        row["id"]
        for row in design["checkpoints"]
        if row["requirement"] in active_requirements
    }
    deferred_checkpoints = {
        row["id"]
        for row in design["checkpoints"]
        if row["requirement"] not in active_requirements
    }

    texts = []
    for key, definition in cov.FORMAL_GROUP_DEFS.items():
        schema = _inspect_schema(definition, key)
        assert schema["points"], f"formal group {key} has no points"
        assert (schema.get("description") or "").strip()
        for point in schema["points"]:
            assert point["bins"], f"formal group {key} point {point['name']} has no bins"
            assert (point.get("description") or "").strip()
        texts.append(_schema_text(schema))
    joined = "\n".join(texts)
    for sid in cov.ACTIVE_SCENARIOS:
        assert sid in joined, f"active scenario {sid} not linked in formal descriptions"
    for cid in active_checkpoints:
        assert cid in joined, f"active checkpoint {cid} not linked in formal descriptions"
    for rid in active_requirements:
        assert rid in joined, f"active requirement {rid} not linked in formal descriptions"

    deferred_text = "\n".join(
        " ".join(str(value) for value in row.values())
        for row in cov.DEFERRED_SCENARIOS.values()
    )
    for cid in deferred_checkpoints:
        assert cid in deferred_text, f"deferred checkpoint {cid} not disposed"
    for rid in set(cov.REQUIREMENT_IDS) - active_requirements:
        assert rid in deferred_text, f"deferred requirement {rid} not disposed"


@pytest.mark.selftest
def test_signal_group_fields_match_point_names():
    for key, fields in (
        ("a_signal", cov.A_SIGNAL_FIELDS),
        ("d_signal", cov.D_SIGNAL_FIELDS),
    ):
        schema = _inspect_schema(cov.FORMAL_GROUP_DEFS[key], key)
        point_names = {point["name"] for point in schema["points"]}
        assert point_names == set(fields)


@pytest.mark.selftest
def test_monitor_payload_builders_and_sampling():
    cases = {
        "a_cycle": cov.a_cycle_payload(
            accepted=True, delivered=False, inflight=1, ready=True
        ),
        "a_delivery": cov.a_delivery_payload(
            address=0x1234,
            user_nc=1,
            user_mm=0,
            param=0,
            corrupt=0,
            wait_cycles=1,
            latency_cycles=3,
            delivery_count=5,
        ),
        "d_cycle": cov.d_cycle_payload(accepted=True, delivered=True, inflight=2),
        "d_delivery": cov.d_delivery_payload(
            source=1,
            denied=1,
            corrupt=0,
            data=0x1_0000_0000,
            delivery_count=3,
            accept_run=2,
            latency_cycles=2,
        ),
        "reset_state": cov.reset_payload(
            phase="asserted", a_occupancy=4, d_occupancy=1, controls_ok=True
        ),
        "reset_recovery": cov.reset_recovery_payload(channel="a"),
        "channel_indep": cov.channel_indep_payload(mode="a_backpressure_with_d_stream"),
    }
    assert set(cases) == set(cov.MONITOR_GROUP_DEFS)

    for key, payload in cases.items():
        definition = cov.MONITOR_GROUP_DEFS[key]
        schema = _inspect_schema(definition, key)
        point_names = {point["name"] for point in schema["points"]}
        assert set(payload) == point_names, (key, set(payload), point_names)
        local = definition.instantiate(f"selftest.sample.{key}", capture=False)
        sample = cov.sample_snapshot(local, payload)
        assert sample is not None
        report = local.report()
        assert report["samples"] == 1
        assert report["sampling_backend"] == "manual"
        for point in report["points"]:
            assert point["unmatched"] == 0, (key, point["name"], point["unmatched"])
            assert point["unknown"] == 0, (key, point["name"], point["unknown"])
            assert point["gated"] == 0, (key, point["name"], point["gated"])
            assert sum(point["counts"].values()) == 1, (key, point["name"], point["counts"])


@pytest.mark.selftest
def test_payload_builders_reject_out_of_range_values():
    with pytest.raises(ValueError):
        cov.a_delivery_payload(
            address=1 << 48,
            user_nc=0,
            user_mm=0,
            param=0,
            corrupt=0,
            wait_cycles=0,
            latency_cycles=2,
            delivery_count=1,
        )
    with pytest.raises(ValueError):
        cov.d_delivery_payload(
            source=0,
            denied=0,
            corrupt=0,
            data=1 << 64,
            delivery_count=1,
            accept_run=1,
            latency_cycles=2,
        )
    with pytest.raises(ValueError):
        cov.reset_payload(phase="unknown", a_occupancy=0, d_occupancy=0, controls_ok=True)
    with pytest.raises(ValueError):
        cov.channel_indep_payload(mode="unknown")
    with pytest.raises(ValueError):
        cov.a_cycle_payload(accepted=False, delivered=False, inflight=-1, ready=True)


@pytest.mark.selftest
def test_auxiliary_selfcheck_capture_false_and_negative_control():
    payload = {
        "scenario_ids": 1,
        "checkpoint_ids": 1,
        "requirement_ids": 1,
        "deferred_ids": 1,
        "negative_control": 1,
    }
    group = cov.instantiate_selfcheck_group()
    assert group.sample(payload) is not None
    report = group.report()
    assert report["samples"] == 1
    assert report["sampling_backend"] == "manual"
    assert report["goal_met"] is True
    assert report["coverage"] == 100.0
    for point in report["points"]:
        assert point["counts"], point["name"]
        assert point["unmatched"] == 0

    negative = cov.instantiate_selfcheck_group()
    bad = dict(payload)
    bad["negative_control"] = 0
    assert negative.sample(bad) is not None
    neg_report = negative.report()
    assert neg_report["goal_met"] is False
    by_name = {point["name"]: point for point in neg_report["points"]}
    assert by_name["negative_control"]["unmatched"] == 1
    assert not by_name["negative_control"]["counts"] or all(
        count == 0 for count in by_name["negative_control"]["counts"].values()
    )
    assert by_name["scenario_ids"]["counts"]


@pytest.mark.selftest
def test_signal_group_bind_uses_real_dut_pins(native_dut):
    pins = {
        "auto_in_a_ready": native_dut.auto_in_a_ready,
        "auto_out_a_valid": native_dut.auto_out_a_valid,
        "auto_out_a_bits_param": native_dut.auto_out_a_bits_param,
        "auto_out_a_bits_corrupt": native_dut.auto_out_a_bits_corrupt,
        "auto_out_d_ready": native_dut.auto_out_d_ready,
        "auto_in_d_valid": native_dut.auto_in_d_valid,
    }
    groups = cov.bind_signal_groups(native_dut.clock, pins)
    assert [group.report()["instance"] for group in groups] == [
        "instr_uncache_buffer.a_signal",
        "instr_uncache_buffer.d_signal",
    ]
    with pytest.raises(KeyError):
        cov.bind_signal_groups(native_dut.clock, {"auto_in_a_ready": pins["auto_in_a_ready"]})


@pytest.mark.selftest
def test_point_semantics_cover_every_formal_point():
    assert set(cov.POINT_SEMANTICS) == set(cov.FORMAL_GROUP_DEFS)
    for key, definition in cov.FORMAL_GROUP_DEFS.items():
        entry = cov.POINT_SEMANTICS[key]
        for field in ("legal_stimulus", "sampling_phase", "valid_condition", "comparison_location"):
            assert isinstance(entry.get(field), str) and entry[field].strip(), (key, field)
        schema = _inspect_schema(definition, key)
        point_names = {point["name"] for point in schema["points"]}
        assert set(entry["points"]) == point_names, (key, set(entry["points"]), point_names)
        for name, rationale in entry["points"].items():
            assert isinstance(rationale, str) and rationale.strip(), (key, name)
