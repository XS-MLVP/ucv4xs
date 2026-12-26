"""Consistency and local-sampling self-checks for the ICacheBuffer coverage model.

These checks verify traceability to the signed design/verification contracts and
that each coverage definition can reach all of its bins through the documented
sample shape. They never count as DUT functional verification credit.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

import coverage as cov


ROOT = Path(__file__).resolve().parents[1]


def _yaml_block(path: Path, kind: str) -> dict:
    text = path.read_text(encoding="utf-8")
    for chunk in text.split("```yaml")[1:]:
        block = chunk.split("```", 1)[0]
        data = yaml.safe_load(block)
        if isinstance(data, dict) and data.get("kind") == kind and data.get("dut") == "ICacheBuffer":
            return data
    raise AssertionError(f"missing kind={kind} block for ICacheBuffer in {path}")


def _all_ids() -> tuple[dict, dict]:
    design = _yaml_block(ROOT / "docs/spec/design/ICacheBuffer.md", "design")
    verification = _yaml_block(ROOT / "docs/spec/verification/ICacheBuffer.md", "verification")
    return design, verification


def _assert_all_bins_hit(group) -> None:
    report = group.report()
    assert not group.uncovered(), (
        f"{group.instance} has uncovered bins: {group.uncovered()}; report={report}"
    )
    assert group.coverage == pytest.approx(100.0)
    assert not group.illegal_hits
    assert not report.get("illegal_hits")


@pytest.mark.selftest
def test_coverage_model_is_local_to_project():
    assert Path(cov.__file__).resolve() == (ROOT / "coverage.py").resolve()
    assert cov.ALL_GROUP_DEFS
    names = [definition.name for definition in cov.ALL_GROUP_DEFS]
    assert len(names) == len(set(names))
    instances = [spec[1] for spec in cov.TRANSACTION_GROUP_SPECS.values()]
    instances += [spec[1] for spec in cov.PIN_GROUP_SPECS.values()]
    assert len(instances) == len(set(instances))


@pytest.mark.selftest
def test_coverage_definitions_trace_to_signed_specs():
    design, verification = _all_ids()
    descriptions = []
    for definition in cov.ALL_GROUP_DEFS:
        assert definition.description.strip(), definition.name
        descriptions.append(definition.description)
        for point in definition.points:
            assert point.description.strip(), f"{definition.name}.{point.name}"
            assert "C-" in point.description, f"{definition.name}.{point.name}"
            descriptions.append(point.description)
        for cross in definition.crosses:
            assert cross.description.strip(), f"{definition.name}.{cross.name}"
            assert "C-" in cross.description, f"{definition.name}.{cross.name}"
            descriptions.append(cross.description)

    text = "\n".join(descriptions)
    for item in design.get("behavior_groups", []):
        assert item["id"] in text, f"behavior group {item['id']} missing from coverage descriptions"
    for item in design.get("requirements", []):
        assert item["id"] in text, f"requirement {item['id']} missing from coverage descriptions"
    for item in design.get("checkpoints", []):
        assert item["id"] in text, f"checkpoint {item['id']} missing from coverage descriptions"
    assert set(cov.CHECKPOINT_IDS) == {item["id"] for item in design.get("checkpoints", [])}
    assert set(cov.SAMPLING_CONTRACTS) == set(cov.CHECKPOINT_IDS)
    for checkpoint, contract in cov.SAMPLING_CONTRACTS.items():
        assert contract["scenarios"], checkpoint
        assert contract["phase"].strip() and contract["valid_condition"].strip()
        assert contract["comparison_owner"].strip()
    scenarios = verification.get("scenarios", [])
    assert scenarios
    for item in scenarios:
        assert item["id"] in text, f"scenario {item['id']} missing from coverage descriptions"

    # Matrix/scenario linkage must remain internally consistent in the signed spec.
    scenario_ids = {item["id"] for item in scenarios}
    matrix_ids = {item["scenario"] for item in verification.get("behavior_matrix", [])}
    assert matrix_ids == scenario_ids


@pytest.mark.selftest
def test_transaction_groups_hit_all_bins_with_legal_snapshots():
    groups = cov.instantiate_transaction_groups(capture=False)
    a_groups = [groups["a_forward_obs"], groups["a_fields_obs"]]
    addresses = [0, (1 << 48) - 1, 1 << 47, 0x555555555555, 0x123456789ABC]
    for index, address in enumerate(addresses):
        cov.sample_a_delivery(
            a_groups,
            opcode=0x4,
            param=0x0,
            size=0x6,
            source=(0, 15, 7, 0, 15)[index],
            address=address,
            user_alias=index % 4,
            user_reqsource=0x1,
            corrupt=0x0,
            was_backpressured=index % 2,
            inflight_before=min(index + 1, 4),
        )
    for source in (0, 15, 7):
        for alias in range(4):
            cov.sample_a_delivery(
                a_groups,
                opcode=0x4,
                param=0x0,
                size=0x6,
                source=source,
                address=0x123456789ABC,
                user_alias=alias,
                user_reqsource=0x1,
                corrupt=0x0,
                was_backpressured=1,
                inflight_before=1,
            )
    for inflight in (1, 2, 3, 4):
        cov.sample_a_delivery(
            a_groups,
            opcode=0x4,
            param=0x0,
            size=0x6,
            source=7,
            address=0x123456789ABC,
            user_alias=1,
            user_reqsource=0x1,
            corrupt=0x0,
            was_backpressured=0,
            inflight_before=inflight,
        )
    for group in a_groups:
        _assert_all_bins_hit(group)

    d_groups = [groups["d_forward_obs"], groups["d_fields_obs"]]
    all_ones_data = (1 << 256) - 1
    alternating_data = sum(1 << bit for bit in range(0, 256, 2))
    data_values = [0, all_ones_data, 1 << 128, alternating_data, 0x1234]
    for index, data in enumerate(data_values):
        cov.sample_d_in(
            d_groups,
            opcode=(0, 15, 4, 4, 4)[index],
            source=(0, 15, 5, 5, 5)[index],
            denied=index % 2,
            data=data,
            corrupt=(index // 2) % 2,
            back_to_back=index % 2,
        )
    for denied in (0, 1):
        for corrupt in (0, 1):
            for back_to_back in (0, 1):
                cov.sample_d_in(
                    d_groups,
                    opcode=4,
                    source=5,
                    denied=denied,
                    data=0x1234,
                    corrupt=corrupt,
                    back_to_back=back_to_back,
                )
    for group in d_groups:
        _assert_all_bins_hit(group)


@pytest.mark.selftest
def test_pin_groups_hit_all_observable_level_bins():
    for key, (definition, instance, field_map) in cov.PIN_GROUP_SPECS.items():
        group = definition.instantiate(instance, capture=False)
        names = list(field_map)
        if key == "reset_observation_obs":
            for level in (0, 1):
                group.sample({"reset_level": level})
        elif key == "d_buffer_obs":
            for valid in (0, 1):
                for ready in (0, 1):
                    for in_valid in (0, 1):
                        group.sample(
                            {
                                "d_out_valid": valid,
                                "d_out_ready": ready,
                                "d_in_valid": in_valid,
                            }
                        )
        else:
            for mask in range(1 << len(names)):
                snapshot = {
                    name: (mask >> bit) & 1 for bit, name in enumerate(names)
                }
                group.sample(snapshot)
        _assert_all_bins_hit(group)


@pytest.mark.selftest
def test_pin_groups_bind_to_real_native_ports(native_dut):
    from toffee import RisingEdge

    groups = cov.bind_pin_groups(native_dut, capture=False)
    assert set(groups) == set(cov.PIN_GROUP_SPECS)
    clock = native_dut.GetXClock()
    for key, group in groups.items():
        _, _, field_map = cov.PIN_GROUP_SPECS[key]
        binding = group._binding
        assert isinstance(binding["trigger"], RisingEdge)
        assert binding["trigger"].source is clock
        assert set(binding["fields"]) == set(field_map)
        for source, port in field_map.items():
            signal = binding["fields"][source]
            assert signal is getattr(native_dut, port)
            assert callable(getattr(signal, "XMask", None))
            assert callable(getattr(signal, "W", None))
