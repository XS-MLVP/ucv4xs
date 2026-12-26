"""Environment self-checks: known-answer sampling and comparison controls."""

import copy

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.mmu.testbenches.pmp.env.ucagent import (
    OUTPUT_PORT_MAP,
    PMPResponse,
    PMPTableState,
    PMPWrite,
    SPEC_OUTPUT_WIDTHS,
    compare_table_states,
)


def _pma_config_fields(byte):
    return {
        "cfg_c": (byte >> 6) & 1,
        "cfg_atomic": (byte >> 5) & 1,
        "cfg_a": (byte >> 3) & 3,
        "cfg_x": (byte >> 2) & 1,
        "cfg_w": (byte >> 1) & 1,
        "cfg_r": byte & 1,
    }


def spec_default_table():
    """Fixed reset defaults from PMP/component_spec.md P-RESET / Appendix B."""
    table = {}
    for index in range(32):
        for field in ("cfg_l", "cfg_a", "cfg_x", "cfg_w", "cfg_r", "addr", "mask"):
            table[f"pmp_{index}_{field}"] = 0

    pma_cfg_words = (0, 0, 0x0B0B0F0B00000000, 0x186F0B080B0B0F0B)
    pma_addr = [0] * 20 + [
        0x4000000,
        0x8000000,
        0xC004000,
        0xC014000,
        0xE008000,
        0xE008400,
        0xE400000,
        0xE400800,
        0xE800000,
        0x20000000,
        0x20000000000,
        0x1FFFFFFFFFFF,
    ]
    for index in range(32):
        group = index // 8
        byte_pos = index % 8
        byte = (pma_cfg_words[group] >> (8 * byte_pos)) & 0xFF
        for field, value in _pma_config_fields(byte).items():
            table[f"pma_{index}_{field}"] = value
        table[f"pma_{index}_addr"] = pma_addr[index]
        table[f"pma_{index}_mask"] = 0xFFF if index < 31 else (1 << 48) - 1
    return table


def controlled_state(expected, widths=None):
    if widths is None:
        widths = {name: SPEC_OUTPUT_WIDTHS[name] for name in OUTPUT_PORT_MAP}
    return PMPTableState(dict(expected), dict(widths))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_comparator_known_answer_and_negative_control():
    """Known answer passes; one-field and restored-bit errors fail at compare."""
    expected = spec_default_table()
    good = controlled_state(expected)
    truncated, widened = compare_table_states(expected, good, marker="env_selftest")
    assert truncated == {}
    assert widened == {}

    bad_values = copy.deepcopy(expected)
    bad_values["pmp_7_cfg_a"] = 1
    with pytest.raises(ScoreboardMismatch, match="pmp_7_cfg_a"):
        compare_table_states(expected, PMPTableState(bad_values, good.widths), marker="env_selftest")

    missing = dict(expected)
    missing.pop("pma_31_mask")
    with pytest.raises(KeyError, match="missing"):
        compare_table_states(missing, good, marker="env_selftest")

    truncated_widths = dict(good.widths)
    truncated_widths["pmp_0_cfg_l"] = 0
    truncated_values = copy.deepcopy(expected)
    truncated_values["pmp_0_cfg_l"] = 1
    truncated, widened = compare_table_states(
        expected,
        PMPTableState(truncated_values, truncated_widths),
        marker="env_selftest",
    )
    assert truncated == {"pmp_0_cfg_l": (1, 0)}
    assert widened == {}

    restored_values = copy.deepcopy(expected)
    restored_values["pmp_0_cfg_l"] = 1
    with pytest.raises(ScoreboardMismatch, match="pmp_0_cfg_l"):
        compare_table_states(
            expected,
            PMPTableState(restored_values, good.widths),
            marker="env_selftest",
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_request_field_validation():
    """Request constructor enforces ranges and rejects unknown/missing fields."""
    request = PMPWrite.from_mapping({"addr": 0x3A0, "data": 0x0D})
    assert request.to_mapping() == {"addr": 0x3A0, "data": 0x0D}

    for bad_addr in (-1, 1 << 12, True, 1.5):
        with pytest.raises(ValueError):
            PMPWrite(addr=bad_addr, data=0)
    for bad_data in (-1, 1 << 64, False, 1.5):
        with pytest.raises(ValueError):
            PMPWrite(addr=0, data=bad_data)

    with pytest.raises(KeyError, match="unknown"):
        PMPWrite.from_mapping({"addr": 0, "data": 0, "bogus": 1})
    with pytest.raises(KeyError, match="missing"):
        PMPWrite.from_mapping({"addr": 0})
    with pytest.raises(TypeError, match="mapping"):
        PMPWrite.from_mapping([("addr", 0), ("data", 0)])


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_reset_write_interaction_selftest(uca_pmp_env):
    """Reset default snapshot and known write flows through the public API."""
    env = uca_pmp_env
    default_table = spec_default_table()
    await env.reset_values(cycles=2)
    env.compare(default_table, env.sample_state(), marker="env_selftest_reset")

    aux_def = CoverGroupDef(
        "env_selftest_aux",
        (
            CoverPointDef(
                "pmp0_cfg_a",
                {f"a{v}": Bin.values(v) for v in range(4)},
                description="[SELFTEST] monitor snapshot pmp_0_cfg_a for env coverage path",
            ),
        ),
    )
    aux = aux_def.instantiate("env.selftest.aux", capture=False)

    def observe(state):
        aux.sample({"pmp0_cfg_a": state["pmp_0_cfg_a"]})

    env.set_sample_callback(observe)

    expected_after = copy.deepcopy(default_table)
    expected_after["pmp_0_cfg_l"] = 0
    expected_after["pmp_0_cfg_a"] = 1
    expected_after["pmp_0_cfg_x"] = 1
    expected_after["pmp_0_cfg_w"] = 0
    expected_after["pmp_0_cfg_r"] = 1

    handle = env.offer_write(0x3A0, 0x0D)
    assert not handle.is_accepted()
    accepted = await handle.wait_accepted()
    assert accepted.request == PMPWrite(addr=0x3A0, data=0x0D)
    assert (accepted.addr, accepted.data) == (0x3A0, 0x0D)
    assert env.accepted_count == 1

    response = await handle.wait_response()
    assert isinstance(response, PMPResponse)
    assert response.request == handle.request
    assert response.widths["pmp_0_cfg_a"] == 2
    assert response.widths["pmp_0_addr"] == 46
    assert response.widths["pma_31_mask"] == 48
    assert response.width_differences() == {}
    env.check_response(response, expected_after, marker="env_selftest_write")

    bad_values = copy.deepcopy(expected_after)
    bad_values["pmp_0_cfg_a"] = 2
    with pytest.raises(ScoreboardMismatch, match="pmp_0_cfg_a"):
        env.compare(
            expected_after,
            PMPTableState(bad_values, response.state.widths),
            marker="env_selftest_write",
        )

    expected_after_second = copy.deepcopy(default_table)
    expected_after_second["pmp_1_cfg_a"] = 1
    expected_after_second["pmp_1_cfg_x"] = 1
    expected_after_second["pmp_1_cfg_w"] = 0
    expected_after_second["pmp_1_cfg_r"] = 1
    second_response = await env.write_fields(
        {"addr": 0x3A0, "data": 0x0D00},
        expected=expected_after_second,
        marker="env_selftest_write_fields",
    )
    assert isinstance(second_response, PMPResponse)
    assert env.accepted_count == 2

    status = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert status.checked == 2

    counts = aux.report()["points"][0]["counts"]
    assert counts["a0"] >= 1
    assert counts["a1"] >= 1
