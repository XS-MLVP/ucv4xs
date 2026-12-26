"""Environment self-checks with controlled positive and negative snapshots."""

from __future__ import annotations

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.coverage import SECTOR_GROUP
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent import TLBFA1Env
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import (
    LANE3_STAGE2_ABSENT,
    STAGE0_FIELDS,
    STAGE2_FIELDS,
    compare_response,
    expected_read_fields,
    expected_response_widths,
    leaf_entry_from_write,
)
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.transactions import ReadRequest, SampledResponse, SfenceRequest, WriteRequest


SECTOR_VECTOR_WRITE = WriteRequest(
    way_idx=7,
    s2xlate=0,
    s1_tag=0x2468,
    s1_asid=3,
    s1_level=0,
    s1_n=0,
    s1_ppn=0x34560 >> 3,
    s1_ppn_low=(1, 2, 5, 4, 6, 7, 0, 3),
    s1_valididx=1 << 2,
    s1_v=1,
    s1_perm_r=1,
    s1_perm_a=1,
    s1_perm_d=1,
    s1_perm_u=1,
    s1_perm_w=1,
    s1_perm_x=0,
    s1_perm_g=0,
    s1_pf=0,
    s1_af=1,
    s1_pbmt=1,
    s2_pbmt=2,
    s2_gpf=1,
    s2_gaf=0,
    s2_perm_d=1,
    s2_perm_a=1,
    s2_perm_x=0,
    s2_perm_w=0,
    s2_perm_r=1,
)

SECOND_SECTOR_WRITE = replace(
    SECTOR_VECTOR_WRITE,
    way_idx=8,
    s1_tag=0x2469,
    s1_ppn=0x20008 >> 3,
    s1_pbmt=2,
)


def _sector_expected() -> dict[str, int]:
    request = ReadRequest(lane=0, vpn=0x12342)
    return expected_read_fields(
        [leaf_entry_from_write(SECTOR_VECTOR_WRITE)],
        request,
        {"satp_asid": 3},
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_comparison_positive_and_single_field_negatives(ut_check):
    expected = _sector_expected()
    assert expected["hit"] == 1
    assert expected["ppn_0"] == 0x34565
    actual = dict(expected)
    compare_response(ut_check, "M-SECTOR-FIELDS", expected, actual, lane=0)
    for field in ("hit", "ppn_0", "pbmt_0", "g_pbmt_0", "perm_0_v", "g_perm_0_d"):
        wrong = dict(actual)
        wrong[field] ^= 1
        with pytest.raises(ScoreboardMismatch, match="M-SECTOR-FIELDS"):
            compare_response(ut_check, "M-SECTOR-FIELDS", expected, wrong, lane=0)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_missing_field_is_binding_error(ut_check):
    expected = _sector_expected()
    incomplete = dict(expected)
    incomplete.pop("ppn_0")
    with pytest.raises(KeyError, match="ppn_0"):
        compare_response(ut_check, "M-SECTOR-FIELDS", expected, incomplete, lane=0)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_restored_stage2_width_control(ut_check):
    fields = expected_response_widths(0, stage2_present=True)
    assert set(fields) == set(STAGE0_FIELDS) | set(STAGE2_FIELDS)
    full = {name: 0 for name in fields}
    full["hit"] = 1
    full["ppn_0"] = (1 << 35) | 0x12345
    full["ppn_1"] = (1 << 35) | 0x23456
    compare_response(ut_check, "M-SECTOR-FIELDS", full, dict(full), lane=0)
    wrong = dict(full)
    wrong["ppn_1"] ^= 1 << 35
    with pytest.raises(ScoreboardMismatch, match="M-SECTOR-FIELDS"):
        compare_response(ut_check, "M-SECTOR-FIELDS", full, wrong, lane=0)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_bindings_and_lane3_absence(uca_tlbfa_dtlb_load_env, ut_check):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    bound = env.bound_response_widths()
    expected = env.expected_widths()
    for lane in range(4):
        assert bound[lane].keys() == expected[lane].keys()
        compare_response(
            ut_check, "M-SECTOR-FIELDS", expected[lane], bound[lane], lane=lane
        )
    lane3_bound = set(bound[3])
    stage2 = set(STAGE2_FIELDS)
    reported = set(env.ports.lane3_unexported_fields())
    if stage2 <= lane3_bound:
        assert reported == set()
    else:
        assert reported == stage2 - lane3_bound
        assert reported == stage2 & set(LANE3_STAGE2_ABSENT)
        for name in reported:
            assert name not in lane3_bound
    assert isinstance(env, TLBFA1Env)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_real_dut_known_leaf(uca_tlbfa_dtlb_load_env, ut_check):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3)
    write_obs = await env.write_entry(SECTOR_VECTOR_WRITE)
    assert write_obs.request_lanes == ()

    request = ReadRequest(lane=0, vpn=0x12342)
    hit_obs = await env.read(request)
    assert hit_obs.cycle == write_obs.cycle + 1
    assert set(hit_obs.touch[0]) == {"valid", "bits"}
    expected = env.expected_for(
        [leaf_entry_from_write(SECTOR_VECTOR_WRITE)], request
    )
    assert expected["hit"] == 1
    assert expected["ppn_0"] == 0x34565
    env.check_observation("M-SECTOR-HIT", hit_obs, 0, expected)

    actual = hit_obs.response(0)
    wrong = dict(actual)
    wrong["ppn_0"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-SECTOR-HIT"):
        env.check_response("M-SECTOR-HIT", 0, wrong, expected)

    miss_request = ReadRequest(lane=1, vpn=0x12343)
    miss_obs = await env.read(miss_request)
    env.check_observation(
        "M-SECTOR-MISS-UNSEL", miss_obs, 1, {"hit": 0}
    )
    assert "ppn_0" in env.uncompared_fields({"hit": 0}, miss_obs.response(1))

    bubble = await env.step_cycle()
    assert bubble.request_lanes == ()
    with pytest.raises(KeyError):
        bubble.response(0)
    await env.finish(timeout_cycles=1, observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_legal_domain_rejects_out_of_range():
    with pytest.raises(ValueError):
        ReadRequest(lane=4, vpn=0)
    with pytest.raises(ValueError):
        ReadRequest(lane=0, vpn=1 << 38)
    with pytest.raises(ValueError):
        WriteRequest(way_idx=48)
    with pytest.raises(ValueError):
        WriteRequest(way_idx=0, s1_ppn_low=(0, 0, 0, 0, 0, 0, 0, 8))


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_same_cycle_two_lanes_and_attribution_negative(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3)
    await env.write_entry(SECTOR_VECTOR_WRITE)
    await env.write_entry(SECOND_SECTOR_WRITE)

    req0 = ReadRequest(lane=0, vpn=0x12342)
    req1 = ReadRequest(lane=1, vpn=0x1234A)
    obs = await env.read_many([req0, req1])
    assert obs.request_lanes == (0, 1)
    entries = [
        leaf_entry_from_write(SECTOR_VECTOR_WRITE),
        leaf_entry_from_write(SECOND_SECTOR_WRITE),
    ]
    exp0 = env.expected_for(entries, req0)
    exp1 = env.expected_for(entries, req1)
    assert exp0["hit"] == 1 and exp1["hit"] == 1
    assert exp0["ppn_0"] == 0x34565
    assert exp1["ppn_0"] == 0x2000D
    assert exp0["ppn_0"] != exp1["ppn_0"]
    env.check_observation("M-SECTOR-FIELDS", obs, 0, exp0)
    env.check_observation("M-SECTOR-FIELDS", obs, 1, exp1)

    for lane, expected in ((0, exp0), (1, exp1)):
        other = obs.response(1 - lane)
        with pytest.raises(ScoreboardMismatch, match="M-SECTOR-FIELDS"):
            env.check_response("M-SECTOR-FIELDS", lane, other, expected)
    await env.finish(timeout_cycles=1, observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_finish_detects_outstanding_obligation(uca_tlbfa_dtlb_load_env):
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    await env.finish(timeout_cycles=1, observe_cycles=1)
    env._outstanding += 1
    try:
        with pytest.raises(AssertionError, match="outstanding"):
            await env.finish(timeout_cycles=1, observe_cycles=1)
        assert env._outstanding == 1
    finally:
        env._outstanding -= 1
    with pytest.raises(ValueError):
        await env.finish(observe_cycles=-1)
    await env.finish(timeout_cycles=1, observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_coverage_sampling_hits_controlled_bins():
    aux = SECTOR_GROUP.instantiate("tlbfa1.sector", capture=False)
    first = aux.sample(
        {
            "lane": "lane0",
            "subpage": "sub2",
            "valididx_bitmap": "bit2_only",
            "select_result": "selected_hit",
            "query_kind": "leaf",
        }
    )
    assert first is not None
    points = {point["name"]: point for point in aux.report()["points"]}
    assert points["subpage"]["counts"]["sub2"] == 1
    assert points["subpage"]["counts"]["sub0"] == 0
    assert points["valididx_bitmap"]["counts"]["bit2_only"] == 1
    assert points["valididx_bitmap"]["counts"]["bits_0_5_7"] == 0
    assert points["select_result"]["counts"]["selected_hit"] == 1
    assert points["select_result"]["counts"]["unselected_miss"] == 0
    assert points["query_kind"]["counts"]["leaf"] == 1
    assert points["lane"]["counts"]["lane0"] == 1

    aux.sample(
        {
            "lane": "lane3",
            "subpage": "sub5",
            "valididx_bitmap": "bits_0_5_7",
            "select_result": "unselected_miss",
            "query_kind": "eight_sub",
        }
    )
    points = {point["name"]: point for point in aux.report()["points"]}
    assert points["subpage"]["counts"]["sub5"] == 1
    assert points["valididx_bitmap"]["counts"]["bits_0_5_7"] == 1
    assert points["select_result"]["counts"]["unselected_miss"] == 1
    assert points["query_kind"]["counts"]["eight_sub"] == 1
    assert points["lane"]["counts"]["lane3"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_apicheck_minimal_fixed_answers_match_independent_model():
    from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import (
        MINIMAL_SECTOR_WRITE,
        expected_minimal_cold_miss,
        expected_minimal_sector_hit,
        minimal_legal_cold_read,
        minimal_legal_sector_read,
        minimal_legal_sector_write,
    )

    cold = minimal_legal_cold_read()
    assert cold == ReadRequest(lane=0, vpn=0)
    assert expected_minimal_cold_miss() == {"hit": 0}
    assert expected_minimal_cold_miss() == expected_read_fields(
        [], cold, {"satp_asid": 0}
    )

    sector_write = minimal_legal_sector_write()
    assert sector_write == MINIMAL_SECTOR_WRITE
    assert minimal_legal_sector_write(way_idx=0).way_idx == 0
    assert expected_minimal_sector_hit()["ppn_0"] == 0x34565
    request = minimal_legal_sector_read()
    model_expected = expected_read_fields(
        [leaf_entry_from_write(sector_write)], request, {"satp_asid": 3}
    )
    assert expected_minimal_sector_hit() == model_expected


@pytest.mark.selftest
@pytest.mark.envcheck
def test_apicheck_transaction_validation_unknown_missing_and_ranges():
    with pytest.raises(KeyError, match="unknown"):
        ReadRequest.from_mapping({"lane": 0, "vpn": 0, "bogus": 1})
    with pytest.raises(KeyError, match="missing"):
        ReadRequest.from_mapping({"lane": 0})
    with pytest.raises(KeyError, match="unknown"):
        WriteRequest.from_mapping({"way_idx": 0, "bogus": 1})
    with pytest.raises(KeyError, match="missing"):
        WriteRequest.from_mapping({})
    with pytest.raises(KeyError, match="unknown"):
        SfenceRequest.from_mapping({"bogus": 1})
    with pytest.raises(TypeError):
        ReadRequest(lane=True, vpn=0)
    with pytest.raises(TypeError):
        WriteRequest(way_idx=True)
    with pytest.raises(ValueError):
        ReadRequest(lane=4, vpn=0)
    with pytest.raises(ValueError):
        ReadRequest(lane=0, vpn=-1)
    with pytest.raises(ValueError):
        WriteRequest(way_idx=48)
    with pytest.raises(ValueError):
        WriteRequest(way_idx=0, s2xlate=4)
    with pytest.raises(ValueError):
        SfenceRequest(addr=1 << 50)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_apicheck_issue_accept_receive_finish_and_widths(uca_tlbfa_dtlb_load_env, ut_check):
    env = uca_tlbfa_dtlb_load_env
    from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import (
        expected_minimal_sector_hit,
        minimal_legal_sector_read,
        minimal_legal_sector_write,
    )

    await env.reset()
    with pytest.raises(KeyError, match="unknown"):
        env.set_csr(bogus=1)
    with pytest.raises(ValueError):
        env.set_csr(satp_asid=1 << 16)
    env.set_csr(satp_asid=3)

    write_tx = env.issue_write(minimal_legal_sector_write())
    assert write_tx.accepted_cycle is None
    write_acceptance = await env.accept()
    assert write_acceptance.write_accepted is True
    assert write_acceptance.read_lanes == ()
    assert write_tx.accepted_cycle == write_acceptance.cycle

    with pytest.raises(KeyError, match="missing"):
        env.issue_read({"lane": 0})
    with pytest.raises(KeyError, match="unknown"):
        env.issue_read({"lane": 0, "vpn": 0, "bogus": 1})

    read_tx = env.issue_read(minimal_legal_sector_read())
    assert read_tx.accepted_cycle is None
    assert read_tx.response is None
    with pytest.raises(ValueError, match="already has"):
        env.issue_read(minimal_legal_sector_read())
    with pytest.raises(AssertionError, match="unaccepted"):
        await env.finish()

    read_acceptance = await env.accept()
    assert read_acceptance.read_lanes == (0,)
    assert read_tx.accepted_cycle == read_acceptance.cycle
    assert read_tx.response is not None
    with pytest.raises(AssertionError, match="outstanding"):
        await env.finish()

    response = await env.receive(read_tx)
    assert isinstance(response, SampledResponse)
    assert response.lane == 0
    assert response.width("hit") == 1
    assert response.width("ppn_0") == 36
    assert response.width("pbmt_0") == 2
    assert response.width("perm_0_r") == 1
    assert response.widths() == env.expected_widths()[0]
    env.check_response("M-SECTOR-FIELDS", 0, response, expected_minimal_sector_hit())
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_apicheck_minimal_cold_transaction_fixed_answer(uca_tlbfa_dtlb_load_env, ut_check):
    env = uca_tlbfa_dtlb_load_env
    from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import (
        expected_minimal_cold_miss,
        minimal_legal_cold_read,
    )

    await env.reset()
    tx = env.issue_read(minimal_legal_cold_read(lane=2, vpn=0x12342))
    assert not tx.accepted
    batch = await env.accept()
    assert batch.read_lanes == (2,)
    response = await env.receive(tx)
    assert response["hit"] == 0
    env.check_response("M-COLD-PERLANE", 2, response, expected_minimal_cold_miss())
    await env.finish(observe_cycles=1)
