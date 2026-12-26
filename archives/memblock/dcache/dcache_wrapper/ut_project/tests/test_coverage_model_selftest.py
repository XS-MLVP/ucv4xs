"""Consistency self-checks for the DCacheWrapper functional coverage model.

These checks prove only that the traceable coverage definitions are complete,
constructible, and locally sampleable with the capture=False auxiliary group.
They do not execute the DUT and do not grant functional verification credit.
"""

from pathlib import Path

import pytest

import coverage as cov


pytestmark = pytest.mark.selftest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DESIGN_SPEC = PROJECT_ROOT / "docs" / "spec" / "design" / "DCacheWrapper.md"
VERIFICATION_SPEC = PROJECT_ROOT / "docs" / "spec" / "verification" / "DCacheWrapper.md"


def _all_descriptions(group_def):
    yield group_def.description
    for point in group_def.points:
        yield point.description


def _representative(matcher):
    kind = matcher.get("type")
    if kind == "values":
        return matcher["values"][0]
    if kind == "ranges":
        return matcher["ranges"][0][0]
    if kind == "range":
        return matcher["low"]
    raise AssertionError(f"unexpected bin matcher {matcher!r}")


def test_traceability_ids_and_descriptions():
    design_text = DESIGN_SPEC.read_text(encoding="utf-8")
    verification_text = VERIFICATION_SPEC.read_text(encoding="utf-8")

    assert set(cov.BEHAVIOR_GROUP_IDS) == set(cov.GROUP_DEFS)
    assert set(cov.BEHAVIOR_GROUP_IDS) == set(cov.BEHAVIOR_GROUP_TRACEABILITY)
    assert set(cov.BEHAVIOR_GROUP_IDS) == set(cov.SAMPLING_PATHS)
    assert len(cov.CHECKPOINT_IDS) == 22
    assert len(cov.SCENARIO_IDS) == 39
    assert len(set(cov.CHECKPOINT_IDS)) == len(cov.CHECKPOINT_IDS)
    assert len(set(cov.SCENARIO_IDS)) == len(cov.SCENARIO_IDS)

    for behavior_group in cov.BEHAVIOR_GROUP_IDS:
        info = cov.BEHAVIOR_GROUP_TRACEABILITY[behavior_group]
        group_def = cov.GROUP_DEFS[behavior_group]
        assert group_def.name == behavior_group
        assert group_def.points
        assert info["requirements"] and info["checkpoints"] and info["scenarios"]
        assert callable(cov.SAMPLING_PATHS[behavior_group])
        assert cov.GROUP_INSTANCE_NAMES[behavior_group]
        joined = "\n".join(_all_descriptions(group_def))
        point_text = "\n".join(point.description for point in group_def.points)
        for requirement in info["requirements"]:
            assert requirement in design_text
        for checkpoint in info["checkpoints"]:
            assert checkpoint in design_text
            assert checkpoint in point_text, (behavior_group, checkpoint)
        for scenario in info["scenarios"]:
            assert scenario in verification_text
            assert scenario in joined, (behavior_group, scenario)
        for point in group_def.points:
            assert point.description
            assert point.bins
        point_names = [point.name for point in group_def.points]
        assert len(point_names) == len(set(point_names))


def test_all_formal_bins_are_constructible_and_sampleable():
    seen_crosses = {}
    for behavior_group in cov.BEHAVIOR_GROUP_IDS:
        group_def = cov.GROUP_DEFS[behavior_group]
        schema = group_def.to_dict()
        assert schema["name"] == behavior_group
        point_sources = {}
        point_bin_values = {}
        first_values = {}
        for point in schema["points"]:
            source = point.get("source") or point["name"]
            point_sources[point["name"]] = source
            assert point["bins"], point["name"]
            point_bin_values[point["name"]] = {
                bin_def["name"]: _representative(bin_def["matcher"])
                for bin_def in point["bins"]
            }
            first_values[source] = _representative(point["bins"][0]["matcher"])

        group = group_def.instantiate(f"selftest.{behavior_group}", capture=False)
        for point in schema["points"]:
            source = point_sources[point["name"]]
            for bin_def in point["bins"]:
                record = dict(first_values)
                record[source] = _representative(bin_def["matcher"])
                group.sample(record)
        for cross in schema["crosses"]:
            assert cross["description"], (behavior_group, cross["name"])
            include = cross["include"]
            assert include, (behavior_group, cross["name"])
            for combo in include:
                record = dict(first_values)
                for point_name, bin_name in zip(cross["points"], combo):
                    record[point_sources[point_name]] = point_bin_values[point_name][bin_name]
                group.sample(record)
            seen_crosses[(behavior_group, cross["name"])] = len(include)
        report = group.report()
        assert report["covered"] is True, (behavior_group, report)
        assert report["goal_met"] is True, (behavior_group, report)
        assert report["coverage"] == 100.0, (behavior_group, report["coverage"])
        assert report["has_illegal"] is False
        assert report["collection_complete"] is True
        for point_report in report["points"]:
            assert point_report["coverage"] == 100.0, (
                behavior_group,
                point_report["name"],
                point_report["counts"],
            )
            assert all(count > 0 for count in point_report["counts"].values())
        assert len(report["crosses"]) == len(schema["crosses"])
        for cross_report in report["crosses"]:
            assert cross_report["coverage"] == 100.0, (
                behavior_group,
                cross_report["name"],
                cross_report["counts"],
            )
            assert len(cross_report["counts"]) == seen_crosses[
                (behavior_group, cross_report["name"])
            ]
            assert all(count > 0 for count in cross_report["counts"].values())
    assert seen_crosses


def test_auxiliary_group_local_sampling_and_report():
    assert cov.SELFTEST_AUX.name == "AUX-SELFTEST"
    assert "AUX-SELFTEST" not in cov.BEHAVIOR_GROUP_IDS
    aux = cov.selftest_aux_group("selftest.dcachewrapper.aux")
    sections = (
        "groups",
        "points",
        "bins",
        "checkpoints",
        "scenarios",
        "sampling_paths",
    )
    for section in sections:
        aux.sample({"model_section": section, "schema_ok": "ok"})
    report = aux.report()
    assert report["instance"] == "selftest.dcachewrapper.aux"
    assert report["covered"] is True
    assert report["goal_met"] is True
    assert report["coverage"] == 100.0
    assert report["has_illegal"] is False
    for point_report in report["points"]:
        assert all(count > 0 for count in point_report["counts"].values())


def test_sampling_path_association():
    import inspect

    for behavior_group in cov.BEHAVIOR_GROUP_IDS:
        sampler = cov.SAMPLING_PATHS[behavior_group]
        source = inspect.getsource(sampler)
        if behavior_group == "G-RESET-IDLE":
            assert "bind(" in source
            assert "Execution(" in source
            assert "RisingEdge(clock)" in source
            point_names = {point.name for point in cov.GROUP_DEFS[behavior_group].points}
            assert point_names == set(cov.RESET_IDLE_PIN_FIELDS)
        else:
            assert "group.sample" in source or "_sample_complete" in source
            signature = inspect.signature(sampler)
            assert list(signature.parameters)[0] == "group"
