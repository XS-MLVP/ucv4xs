"""Coverage model consistency and classifier self-checks.

These selftests verify that the functional coverage model in coverage.py is
internally consistent with the design/verification specs and that the Monitor
snapshot classifier can reach every defined bin.  They do not drive the real
DUT and provide no DUT functional credit.
"""

import importlib.util
from pathlib import Path

import pytest
import yaml


def _project_root():
    return Path(__file__).resolve().parents[1]


def _load_coverage_module():
    path = _project_root() / "coverage.py"
    spec = importlib.util.spec_from_file_location("icache_coverage_model", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _yaml_blocks(path):
    text = path.read_text(encoding="utf-8")
    blocks = []
    marker = "```yaml"
    start = 0
    while True:
        begin = text.find(marker, start)
        if begin < 0:
            break
        body_start = text.find("\n", begin) + 1
        end = text.find("```", body_start)
        if end < 0:
            break
        data = yaml.safe_load(text[body_start:end])
        if isinstance(data, dict):
            blocks.append(data)
        start = end + 3
    return blocks


def _load_spec(kind, name):
    path = _project_root() / "docs" / "spec" / kind / name
    for block in _yaml_blocks(path):
        if block.get("kind") == kind:
            return block
    raise AssertionError(f"no kind: {kind} block in {path}")


def _snapshot(a_event, d_event, reset=0):
    keys = (
        "a_in_valid", "a_in_ready", "a_in_opcode", "a_in_param", "a_in_size",
        "a_in_source", "a_in_address", "a_in_mask", "a_in_data", "a_in_corrupt",
        "a_out_valid", "a_out_ready", "a_out_opcode", "a_out_size",
        "a_out_source", "a_out_address", "a_out_mask", "a_out_data",
        "d_out_valid", "d_out_ready", "d_out_opcode", "d_out_size",
        "d_out_source", "d_out_data",
        "d_in_valid", "d_in_ready", "d_in_opcode", "d_in_param", "d_in_size",
        "d_in_source", "d_in_sink", "d_in_denied", "d_in_data", "d_in_corrupt",
    )
    snap = {key: 0 for key in keys}
    snap["reset"] = reset
    for key, value in a_event.items():
        snap["a_" + key] = value
    for key, value in d_event.items():
        snap["d_" + key] = value
    return snap


def _a_payload(pattern):
    if pattern == "zero":
        return dict(opcode=0, size=0, source=0, address=0, mask=0, data=0)
    if pattern == "all_ones":
        return dict(opcode=0xF, size=3, source=0x1F, address=(1 << 30) - 1,
                    mask=0xFF, data=(1 << 64) - 1)
    if pattern == "walk_one":
        return dict(opcode=0, size=0, source=0, address=0, mask=0, data=1)
    if pattern == "alternating":
        return dict(opcode=0xA, size=2, source=0x15, address=0x2AAAAAAA,
                    mask=0xAA, data=0xAAAAAAAAAAAAAAAA)
    return dict(opcode=1, size=1, source=1, address=0x11, mask=0x01,
                data=0x1234)


def _d_payload(pattern):
    if pattern == "zero":
        return dict(opcode=0, size=0, source=0, data=0)
    if pattern == "all_ones":
        return dict(opcode=0xF, size=3, source=0x1F, data=(1 << 64) - 1)
    if pattern == "walk_one":
        return dict(opcode=0, size=0, source=0, data=1)
    if pattern == "alternating":
        return dict(opcode=0xA, size=2, source=0x15,
                    data=0xAAAAAAAAAAAAAAAA)
    return dict(opcode=1, size=1, source=1, data=0x4321)


def _a_events():
    events = [dict() for _ in range(23)]

    def set_in(index, payload=None, valid=0, ready=0, param=0, corrupt=0):
        events[index].update(
            in_valid=valid, in_ready=ready, in_param=param, in_corrupt=corrupt
        )
        if payload is not None:
            events[index].update({f"in_{k}": v for k, v in payload.items()})

    def set_out(index, payload=None, valid=0, ready=0):
        events[index].update(out_valid=valid, out_ready=ready)
        if payload is not None:
            events[index].update({f"out_{k}": v for k, v in payload.items()})

    u = _a_payload("unique")
    ones = _a_payload("all_ones")
    # c1-c3: empty enqueue, single delivery at latency 2
    set_in(0, u, 1, 1)
    set_out(2, u, 1, 1)
    # c4-c11: fill to capacity under backpressure, reject fifth, full dequeue
    set_in(3, ones, 1, 1)
    set_in(4, _a_payload("walk_one"), 1, 1)
    set_out(4, ones, 1, 0)
    set_in(5, _a_payload("alternating"), 1, 1)
    set_out(5, ones, 1, 0)
    set_out(6, ones, 1, 0)
    set_in(7, u, 1, 1)
    set_out(7, ones, 1, 0)
    set_out(8, ones, 1, 0)
    set_in(9, u, 1, 0)
    set_out(9, ones, 1, 0)
    set_in(10, u, 1, 0)
    set_out(10, ones, 1, 1)
    # c12-c14: drain remaining entries
    set_out(11, _a_payload("walk_one"), 1, 1)
    set_out(12, _a_payload("alternating"), 1, 1)
    set_out(13, u, 1, 1)
    # c15-c17: zero-payload single delivery
    set_in(14, _a_payload("zero"), 1, 1)
    set_out(16, _a_payload("zero"), 1, 1)
    # c18-c23: pointer wrap, same-cycle steady, param/corrupt crop observation
    set_in(17, u, 1, 1)
    set_in(19, u, 1, 1, param=1, corrupt=1)
    set_out(19, u, 1, 1)
    set_in(20, u, 1, 1)
    set_in(21, u, 1, 1)
    set_out(21, u, 1, 1)
    set_in(22, u, 1, 1)
    set_out(22, u, 1, 1)
    return events


def _d_events():
    events = [dict() for _ in range(23)]

    def set_out(index, payload=None, valid=0, ready=0):
        events[index].update(out_valid=valid, out_ready=ready)
        if payload is not None:
            events[index].update({f"out_{k}": v for k, v in payload.items()})

    def set_in(index, payload=None, valid=0, ready=0):
        events[index].update(in_valid=valid, in_ready=ready)
        if payload is not None:
            events[index].update({f"in_{k}": v for k, v in payload.items()})

    u = _d_payload("unique")
    ones = _d_payload("all_ones")
    set_out(0, u, 1, 1)
    set_in(2, u, 1, 1)
    set_out(3, ones, 1, 1)
    set_out(4, _d_payload("walk_one"), 1, 1)
    set_in(4, ones, 1, 0)
    set_out(5, _d_payload("alternating"), 1, 1)
    set_in(5, ones, 1, 0)
    set_in(6, ones, 1, 0)
    set_out(7, u, 1, 1)
    set_in(7, ones, 1, 0)
    set_in(8, ones, 1, 0)
    set_out(9, u, 1, 0)
    set_in(9, ones, 1, 0)
    set_out(10, u, 1, 0)
    set_in(10, ones, 1, 1)
    set_in(11, _d_payload("walk_one"), 1, 1)
    set_in(12, _d_payload("alternating"), 1, 1)
    set_in(13, u, 1, 1)
    set_out(14, _d_payload("zero"), 1, 1)
    set_in(16, _d_payload("zero"), 1, 1)
    set_out(17, u, 1, 1)
    set_out(19, u, 1, 1)
    set_in(19, u, 1, 1)
    set_out(20, u, 1, 1)
    set_out(21, u, 1, 1)
    set_in(21, u, 1, 1)
    set_out(22, u, 1, 1)
    set_in(22, u, 1, 1)
    return events


@pytest.mark.selftest
def test_coverage_model_traceability():
    """Check spec IDs, coverage points, bins and sampling metadata consistency."""
    cov = _load_coverage_module()
    design = _load_spec("design", "ICacheCtrlBuffer.md")
    verification = _load_spec("verification", "ICacheCtrlBuffer.md")

    design_checkpoints = {row["id"] for row in design.get("checkpoints", [])}
    assert set(cov.CHECKPOINT_IDS) == design_checkpoints
    assert set(cov.CHECKPOINT_TRACEABILITY) == design_checkpoints

    design_requirements = {row["id"] for row in design.get("requirements", [])}
    linked_requirements = {
        req for members in cov.BEHAVIOR_GROUP_REQUIREMENTS.values() for req in members
    }
    assert linked_requirements == design_requirements

    scenario_ids = {row["id"] for row in verification.get("scenarios", [])}
    matrix_ids = {row["scenario"] for row in verification.get("behavior_matrix", [])}
    assert matrix_ids <= scenario_ids
    scenario_requirements = {
        row["requirement"] for row in verification.get("scenarios", [])
    }
    assert scenario_requirements == design_requirements

    for checkpoint in design_checkpoints:
        group_name, point_name, scenarios, _sample, _cmp = (
            cov.CHECKPOINT_TRACEABILITY[checkpoint]
        )
        assert group_name in cov.FORMAL_COVERAGE_GROUPS
        for token in scenarios.split():
            if token.startswith("S-"):
                assert token in scenario_ids, token
        group = cov.FORMAL_COVERAGE_GROUPS[group_name]
        point_names = {point.name for point in group.points}
        for item in point_name.split("/"):
            assert item in point_names, (checkpoint, item)
        assert any(
            checkpoint in point.description for point in group.points
        ), checkpoint

    for group in cov.FORMAL_COVERAGE_GROUPS.values():
        assert group.goal == 100.0
        assert group.crosses == ()
        for point in group.points:
            assert point.goal == 100.0
            assert point.weight == 1
            assert point.normal_bins
            assert not point._ignore_bins
            assert not point._illegal_bins


@pytest.mark.selftest
def test_coverage_classifier_reaches_all_bins():
    """Exercise the Monitor snapshot classifier on synthetic legal handshakes."""
    cov = _load_coverage_module()
    collector = cov.ICacheCtrlBufferCoverage(
        instance_prefix="selftest", capture=False
    )
    a_events = _a_events()
    d_events = _d_events()
    snapshots = [_snapshot({}, {}, reset=1)]
    for cycle in range(27):
        a_event = a_events[cycle] if cycle < len(a_events) else {}
        d_cycle = cycle - 4
        d_event = d_events[d_cycle] if 0 <= d_cycle < len(d_events) else {}
        snapshots.append(_snapshot(a_event, d_event))
    snapshots.append(_snapshot({}, {}, reset=1))

    for snap in snapshots:
        collector.sample_cycle(snap)

    for group in collector.groups:
        report = group.report()
        assert report["collection_complete"] is True
        assert report["samples"] > 0
        assert report["covered"] is True, (group.instance, group.uncovered())
        assert report["coverage"] == 100.0, (group.instance, report["coverage"])


@pytest.mark.selftest
def test_coverage_auxiliary_group_is_isolated():
    """A capture=False auxiliary group reports local hits without formal capture."""
    cov = _load_coverage_module()
    group = cov.A_BUFFER_COVERAGE.instantiate(
        "selftest.aux_a_buffer", capture=False
    )
    group.sample({
        "a_order_delivery": cov.ORDER_SINGLE,
        "a_capacity": cov.CAP_EMPTY,
        "a_backpressure_hold": cov.NOT_APPLICABLE,
        "a_backpressure_stability": cov.NOT_APPLICABLE,
        "a_backpressure_limit": cov.NOT_APPLICABLE,
        "a_field_pattern": cov.FIELD_ZERO,
        "a_no_bypass": cov.NOT_APPLICABLE,
        "a_simul": cov.NOT_APPLICABLE,
    })
    report = group.report()
    assert report["samples"] == 1
    hit_names = {
        name
        for point in report["points"]
        for name, count in point["counts"].items()
        if count > 0
    }
    assert {"single", "empty", "zero"} <= hit_names
    assert group.instance == "selftest.aux_a_buffer"
