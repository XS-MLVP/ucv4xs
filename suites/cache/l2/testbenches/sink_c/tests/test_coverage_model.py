"""Self-check the coverage model and its signed report path."""

from collections import Counter
from dataclasses import replace
from pathlib import Path
import re

import pytest
import yaml

from ..coverage import BY_SCENARIO, FAMILIES, GAPS, POINTS, CoverageSampler
from ..coverage.snapshot import PIN_WIDTHS, TASK_FIELDS, Edge, Pins, Window
from ..transactions import CBeat
from .scenarios.schedule import Schedule
from suites.cache.l2 import ROOT


def _contract(kind):
    text = (ROOT / "docs" / "spec" / kind / "sink_c.md").read_text(encoding="utf-8")
    blocks = [yaml.safe_load(block) for block in re.findall(r"^```yaml\n(.*?)^```", text, re.M | re.S)]
    contract, = (block for block in blocks if block["kind"] == kind and block["dut"] == "sink_c")
    return contract


def _preserved_rows(text, heading):
    section = text.split(f"## {heading}\n", 1)[1]
    block = section.split("```text\n", 1)[1].split("\n```", 1)[0]
    return yaml.safe_load(block)


@pytest.mark.selftest
def test_coverage_traceability(request):
    design = _contract("design")
    verification = _contract("verification")
    requirements = {row["id"]: row for row in design["requirements"]}
    checkpoints = {row["id"]: row for row in design["checkpoints"]}
    scenarios = {row["id"]: row for row in verification["scenarios"]}
    matrix = {row["scenario"]: row for row in verification["behavior_matrix"]}
    assert matrix.keys() == scenarios.keys()
    assert all(len(ids) == len(rows) for ids, rows in (
        (checkpoints, design["checkpoints"]), (scenarios, verification["scenarios"]),
        (matrix, verification["behavior_matrix"]),
    ))
    assert FAMILIES == tuple(row["id"].removeprefix("BG-SC-").lower() for row in design["behavior_groups"])
    assert len(BY_SCENARIO) == len(POINTS)
    assert set(BY_SCENARIO) == {sid for sid, row in scenarios.items() if row["status"] == "active"}
    rtl = (ROOT / "rtl" / "sink_c" / "SinkC.sv").read_text(encoding="utf-8")
    ports = re.findall(r"^\s*(input|output)\s+(?:\[(\d+):0\]\s+)?(\w+)\s*,?\s*$",
                       rtl.split("module SinkC(", 1)[1].split(");", 1)[0], re.M)
    assert Counter(direction for direction, _, _ in ports) == {"input": 75, "output": 115}
    assert dict(PIN_WIDTHS) == {name: int(msb) + 1 if msb else 1 for _, msb, name in ports}
    reports = CoverageSampler(capture=False, prefix="sink_c_aux").reports()
    assert tuple(reports) == FAMILIES
    for family, report in reports.items():
        assert report["instance"] == f"sink_c_aux.{family}"
        assert report["goal"] == 100 and report["sampling_backend"] == "manual"
        assert not report["crosses"] and not report["samples"]
        schemas = {schema["name"]: schema for schema in report["schema"]["points"]}
        points = {p.name: p for p in POINTS if p.family == family}
        assert schemas.keys() == points.keys()
        for name, schema in schemas.items():
            assert schema["goal"] == 100 and schema["weight"] == 1
            bins = {bin_def["name"]: bin_def for bin_def in schema["bins"]}
            assert bins.keys() == set(points[name].bins)
            for index, bin_name in enumerate(points[name].bins):
                definition = bins[bin_name]
                assert definition["kind"] == "normal" and definition["at_least"] == 1
                assert definition["matcher"] == {"type": "values", "values": [index]}
        assert all(not point["excluded_bins"] for point in report["points"])
    verification_text = (ROOT / "docs" / "spec" / "verification" / "sink_c.md").read_text(encoding="utf-8")
    wiring = verification_text.split("## 覆盖接线\n", 1)[1].split("## 结构化场景\n", 1)[0]
    rows = re.findall(r"^\| ([A-Z][A-Z-]+) \| (.+) \| (.+) \|$", wiring, re.M)
    assert len(rows) == len(BY_SCENARIO)
    assert {f"S-SC-{name}" for name, _, _ in rows} == BY_SCENARIO.keys()
    for name, window, checker in rows:
        point = BY_SCENARIO[f"S-SC-{name}"]
        assert "`focus`" in window and checker
        assert point.checkpoint.removeprefix("CP-SC-") in checker
    assert {p.checkpoint for p in POINTS} == checkpoints.keys()
    assert set(BY_SCENARIO) == scenarios.keys()

    # Parent obligations are preserved in the specs' handoff sections.
    design_text = (ROOT / "docs" / "spec" / "design" / "sink_c.md").read_text(encoding="utf-8")
    open_rows = _preserved_rows(design_text, "八项父级 OPEN 与原检查点")
    open_requirements = {row["id"]: row for row in open_rows if "basis" in row}
    open_checkpoints = {row["id"]: row for row in open_rows if "requirement" in row}
    assert len(open_requirements) + len(open_checkpoints) == len(open_rows)
    assert requirements.keys().isdisjoint(open_requirements)
    assert checkpoints.keys().isdisjoint(open_checkpoints)
    assert GAPS.keys() == open_checkpoints.keys()
    assert {row["requirement"] for row in open_checkpoints.values()} == open_requirements.keys()

    history = _preserved_rows(verification_text, "十五个历史场景及五项静态观察的交接")
    historic_scenarios = {row["id"]: row for row in history if "id" in row}
    historic_matrix = {row["scenario"]: row for row in history if "scenario" in row}
    assert len(historic_scenarios) + len(historic_matrix) == len(history)
    gap_scenarios = {sid for ids in GAPS.values() for sid in ids}
    assert gap_scenarios == historic_scenarios.keys() == historic_matrix.keys()
    assert scenarios.keys().isdisjoint(gap_scenarios)
    for checkpoint, ids in GAPS.items():
        requirement = open_checkpoints[checkpoint]["requirement"]
        assert open_requirements[requirement]["basis"] == "open"
        assert any(historic_scenarios[sid]["requirement"] == requirement for sid in ids)
        for sid in ids:
            scenario = historic_scenarios[sid]
            result = historic_matrix[sid]
            assert scenario["requirement"] in requirements.keys() | open_requirements.keys()
            assert (scenario["status"], result["status"]) in (
                ("deferred", "gap"), ("out-of-domain", "out-of-domain"),
            )
            assert scenario["reason"] and result["reason"]
    family_requirements = {group["id"].removeprefix("BG-SC-").lower(): group["requirements"]
                           for group in design["behavior_groups"]}
    for point in POINTS:
        req = checkpoints[point.checkpoint]["requirement"]
        assert scenarios[point.scenario]["requirement"] == req
        assert req in family_requirements[point.family]
        assert point.bins and len(set(point.bins)) == len(point.bins)
        assert matrix[point.scenario]["status"] == "planned"
    # Future scenario markers must resolve to the accepted matrix and must
    # not turn an auxiliary test into functional scenario evidence.
    for node in request.session.items:
        if not Path(node.path).is_relative_to(Path(__file__).parent):
            continue
        for mark in node.iter_markers("scenario"):
            assert mark.args and not mark.kwargs and set(mark.args) <= scenarios.keys(), node.nodeid
            assert node.get_closest_marker("selftest") is None, node.nodeid


def _image(**values):
    return Pins({**dict.fromkeys(PIN_WIDTHS, 0), **values})


def _hit_counts(report, point):
    entry, = (entry for entry in report["points"] if entry["name"] == point)
    return +Counter(entry["counts"])


@pytest.mark.selftest
def test_snapshot_and_refill_auxiliary():
    assert len(TASK_FIELDS) == 98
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

    low, high = 1 << 255 | 3, 1 << 212 | 5
    common = {"io_c_valid": 1, "io_c_ready": 1, "io_c_bits_opcode": 7, "io_c_bits_size": 6,
              "io_c_bits_address": (2 << 18) | (3 << 8), "io_c_bits_source": 71}
    first = _image(**common, io_c_bits_data=low)
    last = _image(**common, io_c_bits_data=high)
    selected = {"io_task_valid": 1, "io_task_ready": 1, "io_task_bits_opcode": 7, "io_task_bits_size": 6,
                "io_task_bits_set": 3, "io_task_bits_tag": 2, "io_task_bits_sourceId": 71}
    lane = {"io_msInfo_0_valid": 1, "io_msInfo_0_bits_blockRefill": 1,
            "io_msInfo_0_bits_set": 3, "io_msInfo_0_bits_reqTag": 2}
    posted = _image(io_refillBufWrite_valid=1, io_refillBufWrite_bits_id=0,
                    io_refillBufWrite_bits_data_data=high << 256 | low)
    read = _image(io_bufResp_data_0=low, io_bufResp_data_1=high)
    sampler = CoverageSampler(capture=False, prefix="sink_c_aux")
    sid = "S-SC-REFILL-QUAL"
    seq = (Edge(0, first, snapshot), Edge(1, last, snapshot),
           Edge(2, _image(**selected, **lane), posted), Edge(3, snapshot, read))
    window = Window(seq, focus=2, c_pair=(0, 1))
    # Response-only corruption of one output half must prevent the matched bin.
    wrong_read = _image(io_bufResp_data_0=high, io_bufResp_data_1=low)
    assert sampler.consume(sid, replace(window, edges=(*seq[:-1], replace(seq[-1], post=wrong_read)))) is None
    assert sampler.consume(sid, window) == "lane0"
    with pytest.raises(ValueError, match="duplicate coverage window"):
        sampler.consume(sid, window)
    no_hit = (replace(seq[2], pre=_image(**selected), post=snapshot), seq[3])
    shifted = tuple(replace(edge, cycle=edge.cycle + 4) for edge in (*seq[:2], *no_hit))
    assert sampler.consume(sid, replace(window, edges=shifted, history="zero")) == "zero_no_write"
    report = sampler.reports()["refill"]
    assert _hit_counts(report, "refill_qual") == {"lane0": 1, "zero_no_write": 1}
    assert not _hit_counts(report, "refill_live")
    assert not _hit_counts(report, "refill_stream")

    # Matching the same tag/set during another UID's wait is insufficient.
    lane1 = {name.replace("_0_", "_1_"): value for name, value in lane.items()}
    waiting = _image(**(selected | {"io_task_ready": 0}), **lane)
    switched = Pins(dict(posted.values) | lane1)  # Retain the registered result when M changes.
    live_edges = (*seq[:2], Edge(2, waiting, snapshot),
                  Edge(3, seq[2].pre, posted, switched), Edge(4, snapshot, read))
    live = Window(live_edges, focus=3, prior=1, c_pair=(0, 1))
    other_uid = Pins(dict(waiting.values) | {"io_task_bits_sourceId": 70})
    wrong_wait = (*live_edges[:2], replace(live_edges[2], pre=other_uid), *live_edges[3:])
    assert sampler.consume("S-SC-REFILL-LIVE", replace(live, edges=wrong_wait)) is None
    assert sampler.consume("S-SC-REFILL-LIVE", live) == "miss_to_lane0_latched"

    eligibility = replace(window, prior=0, history="registered", expected_slot=0)
    eligibility_sid = "S-SC-SELECT-ELIGIBILITY"
    assert sampler.consume(eligibility_sid, replace(eligibility, expected_slot=1)) is None
    assert sampler.consume(eligibility_sid, eligibility) == "registered_match"
    tail = Edge(4, snapshot, read)
    read_window = replace(window, history="hold", edges=(*seq, tail))
    reset_image = _image(reset=1, io_bufResp_data_0=low, io_bufResp_data_1=high)
    read_sid = "S-SC-READ-PIPE"
    assert sampler.consume(read_sid, replace(read_window, edges=(*seq, replace(tail, post=reset_image)))) is None
    assert sampler.consume(read_sid, read_window) == "holds_across_gap"


@pytest.mark.selftest
def test_coverage_event_qualification():
    sampler = CoverageSampler(capture=False, prefix="sink_c_aux")
    idle = _image()
    common = {"io_c_valid": 1, "io_c_ready": 1, "io_c_bits_size": 6}
    admit = "S-SC-ADMIT-LEVEL"
    assert sampler.consume(admit, Window((Edge(0, _image(**common), idle),), occupancy=0)) is None
    even = _image(**common, io_c_bits_opcode=2)
    assert sampler.consume(admit, Window((Edge(0, even, idle),), occupancy=0, history="mshr_miss")) is None
    assert sampler.consume(admit, Window((Edge(0, even, idle),), occupancy=0)) == "occ0_accept"

    release_pins = common | {"io_c_bits_opcode": 5, "io_resp_valid": 1, "io_resp_respInfo_opcode": 5}
    first = Edge(1, _image(**release_pins, io_c_bits_data=13), idle)
    last = Edge(2, _image(**release_pins, io_c_bits_data=23, io_resp_respInfo_last=1,
                         io_releaseBufWrite_valid=1, io_releaseBufWrite_bits_data_data=(23 << 256) | 13), idle)
    first_window = Window((first,), occupancy=0)
    probe = "S-SC-PROBE-PROJECTION"
    assert sampler.consume(probe, first_window) is None
    assert sampler.consume(probe, replace(first_window, history="first")) == "op5_error0_occ0_first"
    bad_last = replace(last, pre=_image(**release_pins, io_c_bits_source=1))
    pair = Window((first, last), focus=1, prior=0, occupancy=0)
    assert sampler.consume(probe, replace(pair, edges=(first, bad_last))) is None
    assert sampler.consume(probe, pair) == "op5_error0_occ0_last"
    release = "S-SC-RELEASE-PAIR"
    bad_first = replace(first, pre=Pins(dict(first.pre.values) | {"io_resp_respInfo_last": 1}))
    assert sampler.consume(release, replace(pair, edges=(bad_first, last))) is None
    assert sampler.consume(release, pair) == "occ0_adjacent_dual"

    # An unrelated guard before the first data acceptance cannot cover STORE.
    task_c = common | {"io_c_bits_opcode": 3, "io_c_bits_source": 7}
    t = _image(io_task_valid=1, io_task_ready=1, io_task_bits_size=6,
               io_task_bits_sourceId=7, io_task_bits_opcode=3)
    read = _image(io_bufResp_data_0=31, io_bufResp_data_1=47)
    store = "S-SC-STORE-HALVES"
    hold = (Edge(3, even, idle), Edge(4, _image(**task_c, io_c_bits_data=31), idle),
            Edge(5, _image(**task_c, io_c_bits_data=47), idle), Edge(6, t, idle), Edge(7, idle, read))
    keep = Window(hold, focus=3, prior=0, c_pair=(1, 2), history="even_guard", expected_slot=0)
    assert sampler.consume(store, keep) is None
    assert sampler.consume(store, replace(keep, history="")) == "slot0_halves"

    held = _image(io_c_valid=1, io_c_bits_opcode=2)
    ready = Pins(dict(held.values) | {"io_c_ready": 1})
    old = Pins(dict(held.values) | {"io_task_valid": 1, "io_task_ready": 1, "io_task_bits_opcode": 2})
    full_edges = (Edge(8, old, ready), Edge(9, ready, idle), Edge(10, idle, idle))
    full = Window(full_edges, occupancy=4)
    odd_edges = (replace(full_edges[0], pre=Pins(dict(old.values) | {"io_c_bits_opcode": 3}),
                         post=Pins(dict(ready.values) | {"io_c_bits_opcode": 3})),
                 replace(full_edges[1], pre=Pins(dict(ready.values) | {"io_c_bits_opcode": 3})), full_edges[2])
    assert sampler.consume("S-SC-FREE-FULL", replace(full, edges=odd_edges)) is None
    assert sampler.consume("S-SC-FREE-FULL", full) == "no_data_accept_e1"


async def test_coverage_native_probe(sink_c_env):
    """One real two-beat release, scoped to coverage transport and local outputs."""
    s = Schedule(sink_c_env, 3)
    low, high = (1 << 252) + 21, (1 << 255) + 15
    beat = CBeat(5, 0, 6, 0, 0, low, 0)
    first, last = await s.send(("native-coverage", (beat, replace(beat, data=high))))
    await s.tail()
    s.cover("RELEASE-PAIR", first, expected="first_quiet", occupancy=0)
    s.cover("RELEASE-PAIR", last, prior=first, expected="occ0_adjacent_dual", occupancy=0)
    assert _hit_counts(sink_c_env.coverage_reports()["release"], "release_pair") == {
        "first_quiet": 1, "occ0_adjacent_dual": 1,
    }
    s.finish()
