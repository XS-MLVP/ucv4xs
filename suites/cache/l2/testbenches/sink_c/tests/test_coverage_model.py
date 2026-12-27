"""Auxiliary checks for the SinkC functional coverage model.

These tests never claim DUT functional credit. They instantiate formal groups
with capture disabled and verify traceability, report semantics, and a focused
set of positive/negative classifier controls.
"""

from collections import Counter
from dataclasses import replace
from pathlib import Path
import re

import pytest
import yaml

from suites.cache.l2.testbenches.sink_c.env.coverage import (
    BEHAVIOR_GROUPS,
    BY_SCENARIO,
    FAMILIES,
    FAMILY_OBSERVATIONS,
    FAMILY_REQUIREMENTS,
    GAPS,
    POINTS,
    CoverageSampler,
)
from suites.cache.l2.testbenches.sink_c.env.coverage_snapshot import C_FIELDS, PIN_WIDTHS, TASK_FIELDS, Edge, Pins, Window

from suites.cache.l2 import ROOT



def _contract(kind):
    text = (ROOT / "docs" / "spec" / kind / "sink_c.md").read_text(encoding="utf-8")
    blocks = [
        yaml.safe_load(block)
        for block in re.findall(r"^```yaml\n(.*?)^```", text, re.M | re.S)
    ]
    contract, = (
        block for block in blocks
        if block["kind"] == kind and block["dut"] == "sink_c"
    )
    return contract


def _image(**values):
    return Pins({**dict.fromkeys(PIN_WIDTHS, 0), **values})


def _hit_counts(report, point):
    entry, = (entry for entry in report["points"] if entry["name"] == point)
    return +Counter(entry["counts"])


@pytest.mark.selftest
def test_coverage_traceability_and_contract():
    design = _contract("design")
    verification = _contract("verification")
    requirements = {row["id"]: row for row in design["requirements"]}
    checkpoints = {row["id"]: row for row in design["checkpoints"]}
    groups = {row["id"]: row for row in design["behavior_groups"]}
    scenarios = {row["id"]: row for row in verification["scenarios"]}
    matrix = {row["scenario"]: row for row in verification["behavior_matrix"]}

    assert matrix.keys() == scenarios.keys()
    assert FAMILIES == tuple(
        row["id"].removeprefix("BG-SC-").lower()
        for row in design["behavior_groups"]
    )
    assert set(BEHAVIOR_GROUPS) == set(groups)
    for family in FAMILIES:
        group_id = f"BG-SC-{family.upper()}"
        assert FAMILY_REQUIREMENTS[family] == tuple(groups[group_id]["requirements"])
        assert family in FAMILY_OBSERVATIONS

    assert len(BY_SCENARIO) == len(POINTS)
    active_scenarios = {
        sid for sid, row in scenarios.items() if row["status"] == "active"
    }
    assert set(BY_SCENARIO) == active_scenarios

    open_requirements = {
        rid for rid, row in requirements.items() if row["basis"] == "open"
    }
    open_checkpoints = {
        cid for cid, row in checkpoints.items()
        if row["requirement"] in open_requirements
    }
    assert set(GAPS) == open_checkpoints
    assert FAMILY_REQUIREMENTS.keys() == set(FAMILIES)
    assert {point.checkpoint for point in POINTS} == set(checkpoints) - open_checkpoints

    gap_scenarios = {sid for ids in GAPS.values() for sid in ids}
    expected_gap_scenarios = {
        sid for sid, row in scenarios.items()
        if row["status"] in ("deferred", "out-of-domain")
    }
    assert gap_scenarios == expected_gap_scenarios
    for checkpoint, ids in GAPS.items():
        requirement = checkpoints[checkpoint]["requirement"]
        assert requirement in open_requirements
        for sid in ids:
            assert scenarios[sid]["requirement"] in requirements.keys() | open_requirements
            assert scenarios[sid]["status"] in ("deferred", "out-of-domain")
            assert scenarios[sid]["reason"]
            assert matrix[sid]["status"] in ("gap", "out-of-domain")
            assert matrix[sid]["reason"]

    for point in POINTS:
        checkpoint = checkpoints[point.checkpoint]
        scenario = scenarios[point.scenario]
        assert point.requirement == checkpoint["requirement"] == scenario["requirement"]
        assert point.scenario in active_scenarios
        assert matrix[point.scenario]["status"] == "planned"
        assert point.requirement in FAMILY_REQUIREMENTS[point.family]
        assert point.bins and len(set(point.bins)) == len(point.bins)


@pytest.mark.selftest
def test_coverage_schema_and_sources():
    sampler = CoverageSampler(capture=False, prefix="sink_c_aux")
    reports = sampler.reports()
    assert tuple(reports) == FAMILIES
    for family, report in reports.items():
        assert report["instance"] == f"sink_c_aux.{family}"
        assert report["goal"] == 100
        assert report["sampling_backend"] == "manual"
        assert report["crosses"] == []
        assert not report["samples"]
        schemas = {schema["name"]: schema for schema in report["schema"]["points"]}
        points = {point.name: point for point in POINTS if point.family == family}
        assert schemas.keys() == points.keys()
        for name, schema in schemas.items():
            assert schema["goal"] == 100
            assert schema["weight"] == 1
            bins = {bin_def["name"]: bin_def for bin_def in schema["bins"]}
            assert bins.keys() == set(points[name].bins)
            for index, bin_name in enumerate(points[name].bins):
                definition = bins[bin_name]
                assert definition["kind"] == "normal"
                assert definition["at_least"] == 1
                assert definition["matcher"] == {"type": "values", "values": [index]}
        assert all(not point["excluded_bins"] for point in report["points"])

    assert len(TASK_FIELDS) == 98
    rtl = (ROOT / "rtl" / "sink_c" / "SinkC.sv").read_text(encoding="utf-8")
    ports = re.findall(
        r"^\s*(input|output)\s+(?:\[(\d+):0\]\s+)?(\w+)\s*,?\s*$",
        rtl.split("module SinkC(", 1)[1].split(");", 1)[0],
        re.M,
    )
    assert Counter(direction for direction, _, _ in ports) == {
        "input": 75,
        "output": 115,
    }
    assert dict(PIN_WIDTHS) == {
        name: int(msb) + 1 if msb else 1
        for _, msb, name in ports
    }


@pytest.mark.selftest
def test_snapshot_and_refill_auxiliary():
    input_values = dict.fromkeys(PIN_WIDTHS, 0)
    snapshot = Pins.capture(input_values.__getitem__)
    input_values["reset"] = 1
    assert snapshot["reset"] == 0
    with pytest.raises(ValueError, match="pin set mismatch"):
        Pins({})
    with pytest.raises(ValueError, match="unsigned 256-bit"):
        _image(io_c_bits_data=1 << 256)
    with pytest.raises(ValueError, match="consecutive"):
        Window((Edge(0, snapshot, snapshot), Edge(2, snapshot, snapshot)))

    low, high = (1 << 255) | 3, (1 << 212) | 5
    common = {
        "io_c_valid": 1,
        "io_c_ready": 1,
        "io_c_bits_opcode": 7,
        "io_c_bits_size": 6,
        "io_c_bits_address": (2 << 18) | (3 << 8),
        "io_c_bits_source": 71,
    }
    first = _image(**common, io_c_bits_data=low)
    last = _image(**common, io_c_bits_data=high)
    selected = {
        "io_task_valid": 1,
        "io_task_ready": 1,
        "io_task_bits_opcode": 7,
        "io_task_bits_size": 6,
        "io_task_bits_set": 3,
        "io_task_bits_tag": 2,
        "io_task_bits_sourceId": 71,
    }
    lane = {
        "io_msInfo_0_valid": 1,
        "io_msInfo_0_bits_blockRefill": 1,
        "io_msInfo_0_bits_set": 3,
        "io_msInfo_0_bits_reqTag": 2,
    }
    posted = _image(
        io_refillBufWrite_valid=1,
        io_refillBufWrite_bits_id=0,
        io_refillBufWrite_bits_data_data=(high << 256) | low,
    )
    read = _image(io_bufResp_data_0=low, io_bufResp_data_1=high)
    sampler = CoverageSampler(capture=False, prefix="sink_c_aux")
    scenario = "S-SC-REFILL-QUAL"
    sequence = (
        Edge(0, first, snapshot),
        Edge(1, last, snapshot),
        Edge(2, _image(**selected, **lane), posted),
        Edge(3, snapshot, read),
    )
    window = Window(sequence, focus=2, c_pair=(0, 1))

    wrong_read = _image(io_bufResp_data_0=high, io_bufResp_data_1=low)
    bad_sequence = (
        *sequence[:-1],
        replace(sequence[-1], post=wrong_read),
    )
    assert sampler.consume(scenario, replace(window, edges=bad_sequence)) is None
    assert sampler.consume(scenario, window) == "lane0"
    with pytest.raises(ValueError, match="duplicate coverage window"):
        sampler.consume(scenario, window)

    no_hit = (replace(sequence[2], pre=_image(**selected), post=snapshot), sequence[3])
    shifted = tuple(
        replace(edge, cycle=edge.cycle + 4)
        for edge in (*sequence[:2], *no_hit)
    )
    assert sampler.consume(
        scenario,
        replace(window, edges=shifted, history="zero"),
    ) == "zero_no_write"
    report = sampler.reports()["refill"]
    assert _hit_counts(report, "refill_qual") == {
        "lane0": 1,
        "zero_no_write": 1,
    }
    assert not _hit_counts(report, "refill_live")
    assert not _hit_counts(report, "refill_stream")

    lane1 = {name.replace("_0_", "_1_"): value for name, value in lane.items()}
    waiting = _image(**(selected | {"io_task_ready": 0}), **lane)
    switched = Pins(dict(posted.values) | lane1)
    live_edges = (
        *sequence[:2],
        Edge(2, waiting, snapshot),
        Edge(3, sequence[2].pre, posted, switched),
        Edge(4, snapshot, read),
    )
    live = Window(live_edges, focus=3, prior=1, c_pair=(0, 1))
    other_uid = Pins(dict(waiting.values) | {"io_task_bits_sourceId": 70})
    wrong_wait = (*live_edges[:2], replace(live_edges[2], pre=other_uid), *live_edges[3:])
    assert sampler.consume("S-SC-REFILL-LIVE", replace(live, edges=wrong_wait)) is None
    assert sampler.consume("S-SC-REFILL-LIVE", live) == "miss_to_lane0_latched"

    eligibility = replace(window, prior=0, history="registered", expected_slot=0)
    eligibility_scenario = "S-SC-SELECT-ELIGIBILITY"
    assert sampler.consume(eligibility_scenario, replace(eligibility, expected_slot=1)) is None
    assert sampler.consume(eligibility_scenario, eligibility) == "registered_match"


@pytest.mark.selftest
def test_coverage_event_qualification():
    sampler = CoverageSampler(capture=False, prefix="sink_c_aux")
    idle = _image()
    common = {"io_c_valid": 1, "io_c_ready": 1, "io_c_bits_size": 6}
    admit = "S-SC-ADMIT-LEVEL"
    assert sampler.consume(admit, Window((Edge(0, _image(**common), idle),), occupancy=0)) is None
    even = _image(**common, io_c_bits_opcode=2)
    assert sampler.consume(
        admit,
        Window((Edge(0, even, idle),), occupancy=0, history="mshr_miss"),
    ) is None
    assert sampler.consume(
        admit,
        Window((Edge(0, even, idle),), occupancy=0),
    ) == "occ0_accept"

    release_pins = common | {
        "io_c_bits_opcode": 5,
        "io_resp_valid": 1,
        "io_resp_respInfo_opcode": 5,
    }
    first = Edge(1, _image(**release_pins, io_c_bits_data=13), idle)
    last = Edge(
        2,
        _image(
            **release_pins,
            io_c_bits_data=23,
            io_resp_respInfo_last=1,
            io_releaseBufWrite_valid=1,
            io_releaseBufWrite_bits_data_data=(23 << 256) | 13,
        ),
        idle,
    )
    first_window = Window((first,), occupancy=0)
    probe = "S-SC-PROBE-PROJECTION"
    assert sampler.consume(probe, first_window) is None
    assert sampler.consume(
        probe,
        replace(first_window, history="first"),
    ) == "op5_error0_occ0_first"
    bad_last = replace(last, pre=_image(**release_pins, io_c_bits_source=1))
    pair = Window((first, last), focus=1, prior=0, occupancy=0)
    assert sampler.consume(probe, replace(pair, edges=(first, bad_last))) is None
    assert sampler.consume(probe, pair) == "op5_error0_occ0_last"
    release = "S-SC-RELEASE-PAIR"
    bad_first = replace(
        first,
        pre=Pins(dict(first.pre.values) | {"io_resp_respInfo_last": 1}),
    )
    assert sampler.consume(release, replace(pair, edges=(bad_first, last))) is None
    assert sampler.consume(release, pair) == "occ0_adjacent_dual"

    task_c = common | {"io_c_bits_opcode": 3, "io_c_bits_source": 7}
    task_image = _image(
        io_task_valid=1,
        io_task_ready=1,
        io_task_bits_size=6,
        io_task_bits_sourceId=7,
        io_task_bits_opcode=3,
    )
    read = _image(io_bufResp_data_0=31, io_bufResp_data_1=47)
    store = "S-SC-STORE-HALVES"
    hold = (
        Edge(3, even, idle),
        Edge(4, _image(**task_c, io_c_bits_data=31), idle),
        Edge(5, _image(**task_c, io_c_bits_data=47), idle),
        Edge(6, task_image, idle),
        Edge(7, idle, read),
    )
    keep = Window(
        hold,
        focus=3,
        prior=0,
        c_pair=(1, 2),
        history="even_guard",
        expected_slot=0,
    )
    assert sampler.consume(store, keep) is None
    assert sampler.consume(store, replace(keep, history="")) == "slot0_halves"

    held = _image(io_c_valid=1, io_c_bits_opcode=2)
    ready = Pins(dict(held.values) | {"io_c_ready": 1})
    old = Pins(
        dict(held.values) | {
            "io_task_valid": 1,
            "io_task_ready": 1,
            "io_task_bits_opcode": 2,
        }
    )
    full_edges = (Edge(8, old, ready), Edge(9, ready, idle), Edge(10, idle, idle))
    full = Window(full_edges, occupancy=4)
    odd_edges = (
        replace(
            full_edges[0],
            pre=Pins(dict(old.values) | {"io_c_bits_opcode": 3}),
            post=Pins(dict(ready.values) | {"io_c_bits_opcode": 3}),
        ),
        replace(
            full_edges[1],
            pre=Pins(dict(ready.values) | {"io_c_bits_opcode": 3}),
        ),
        full_edges[2],
    )
    assert sampler.consume(
        "S-SC-FREE-FULL",
        replace(full, edges=odd_edges),
    ) is None
    assert sampler.consume("S-SC-FREE-FULL", full) == "no_data_accept_e1"


def test_coverage_native_probe(sink_c_native_dut):
    """One real two-beat release, scoped to coverage transport and local outputs."""
    from ..env.release_probe import check_release, sample_release

    sampler = CoverageSampler()
    low, high = (1 << 252) + 21, (1 << 255) + 15
    first, last, tail = sample_release(sink_c_native_dut, low, high)
    check_release(first, last, tail, low, high)
    sid = "S-SC-RELEASE-PAIR"
    assert sampler.consume(sid, Window((first,), occupancy=0)) == "first_quiet"
    assert sampler.consume(sid, Window((first, last), focus=1, prior=0, occupancy=0)) == "occ0_adjacent_dual"
    assert _hit_counts(sampler.reports()["release"], "release_pair") == {"first_quiet": 1, "occ0_adjacent_dual": 1}
