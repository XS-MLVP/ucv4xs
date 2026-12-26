"""Self-checks for the HPTW environment fixture.

These tests verify the sampling, comparison and completion chain with
independent hand-derived specification samples and controlled negative
controls.  They are marked selftest/envcheck and are not DUT functional credit.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.hptw.checker import (
    MINIMAL_LEGAL_CFG,
    MINIMAL_LEGAL_EXPECTED_RESPONSE,
    MINIMAL_LEGAL_LEAF_PTE,
    MINIMAL_LEGAL_READ_ADDR,
    MINIMAL_LEGAL_REQUEST,
    check_response,
    check_response_widths,
    check_widths,
    compare_payload,
    response_projection,
)
from suites.memblock.mmu.testbenches.hptw.env.ucagent import EnvironmentObligationError
from suites.memblock.mmu.testbenches.hptw.transactions import HptwConfig, HptwRequest


SINGLE_LEVEL_CFG = HptwConfig(
    hgatp_mode=9,
    hgatp_vmid=0x1234,
    hgatp_ppn=0x10,
    mbmc_BME=0,
    mbmc_CMODE=0,
    mPBMTE=0,
)

SINGLE_LEVEL_REQUEST = HptwRequest(
    source=1,
    id=5,
    gvpn=0x123456789A,
    ppn=0xABCDE,
    l1Hit=1,
)

LEVEL0_READ_ADDR = (SINGLE_LEVEL_REQUEST.ppn << 12) | (
    (SINGLE_LEVEL_REQUEST.gvpn & 0x1FF) << 3
)


def _leaf_pte(ppn: int, perm_bits: int) -> int:
    return (ppn << 10) | perm_bits


def _expected_single_level(cfg: HptwConfig, request: HptwRequest, leaf_ppn: int, perms: dict) -> dict:
    return {
        "tag": request.gvpn,
        "vmid": cfg.hgatp_vmid & 0x3FFF,
        "n": 0,
        "pbmt": 0,
        "ppn": leaf_ppn,
        "perm_d": perms["d"],
        "perm_a": perms["a"],
        "perm_x": perms["x"],
        "perm_w": perms["w"],
        "perm_r": perms["r"],
        "level": 0,
        "gpf": 0,
        "gaf": 0,
        "id": request.id,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_overview(uca_hptw_env):
    """Reset drives Q.ready high, clears valid outputs and sets F level to 3."""
    env = uca_hptw_env
    reset_records = [rec for rec in env.history if rec.reset]
    assert reset_records, "environment reset was not sampled"
    rec = reset_records[-1]
    assert rec.observation.int("req_ready", "ready") == 1
    assert rec.observation.int("mem_req", "valid") == 0
    assert rec.observation.int("bitmap_req", "valid") == 0
    assert rec.observation.int("resp", "valid") == 0
    assert rec.observation.int("bitmap_resp_ready", "ready") == 0
    assert rec.observation.int("refill", "level") == 3
    assert ("end", "reset_state", {"q_ready": 1}) in env.coverage_probe
    assert ("end", "reset_state", {"valid_or": 0}) in env.coverage_probe
    assert ("end", "reset_state", {"refill_level": 3}) in env.coverage_probe


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_level_transaction(uca_hptw_env, ut_check):
    """Drive one legal level-0 walk and compare the full response snapshot."""
    env = uca_hptw_env
    env.set_config(SINGLE_LEVEL_CFG)
    leaf_ppn = 0x1234
    env.memory.set_map({LEVEL0_READ_ADDR: _leaf_pte(leaf_ppn, 0xD3)})
    result = await env.transact(SINGLE_LEVEL_REQUEST, timeout_cycles=60)
    assert [addr for _, addr in env.memory.accepted_reads] == [LEVEL0_READ_ADDR]
    accepted = result.accepted
    response = result.response
    assert accepted.cycle < response.cycle
    assert any(rec.m_fire for rec in result.records)
    assert [rec.index for rec in result.records if rec.r_fire] == [response.cycle]
    expected = _expected_single_level(
        SINGLE_LEVEL_CFG,
        SINGLE_LEVEL_REQUEST,
        leaf_ppn,
        {"d": 1, "a": 1, "x": 0, "w": 0, "r": 1},
    )
    check_response(ut_check, "M-RESULT-OK-FIELDS", expected, result.actual)

    assert ("read", "accept", {}) in env.coverage_probe
    assert ("read", "reset_first_accept", {}) in env.coverage_probe
    assert ("read", "handshake", {"channel": "m"}) in env.coverage_probe
    assert ("read", "handshake", {"channel": "r"}) in env.coverage_probe
    assert ("read", "release", {}) in env.coverage_probe
    result_probes = [
        p for p in env.coverage_probe if p[0] == "end" and p[1] == "result"
    ]
    assert result_probes, "no result coverage probe recorded"
    assert result_probes[-1][2] == {
        "outcome": "ok",
        "contention": "none",
        "zeroing": "",
        "timing": "bitmap_off_d_plus_1",
    }
    walk_probes = [
        p for p in env.coverage_probe if p[0] == "read" and p[1] == "walk"
    ]
    assert any(
        p[2]["mode"] == "mode9"
        and p[2]["walk_kind"] == "nonroot"
        and p[2]["start_level"] == 0
        and p[2]["layer"] == 0
        and p[2]["base_source"] == "req_ppn"
        for p in walk_probes
    ), f"walk coverage probe missing expected sample: {walk_probes}"
    assert ("read", "pmp_sample", {"pmp_result": "allow"}) in env.coverage_probe
    assert ("read", "prot_sample", {"af_level": 0}) in env.coverage_probe
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_level_legal_variation(uca_hptw_env, ut_check):
    """A different legal leaf/identity still matches its independent expected."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2ABC,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    env.set_config(cfg)
    request = HptwRequest(
        source=2,
        id=3,
        gvpn=0x2FEDCBA98,
        ppn=0x54321,
        l1Hit=1,
    )
    addr = (request.ppn << 12) | ((request.gvpn & 0x1FF) << 3)
    leaf_ppn = 0x4321
    env.memory.set_map({addr: _leaf_pte(leaf_ppn, 0x59)})
    result = await env.transact(request, timeout_cycles=60)
    assert [a for _, a in env.memory.accepted_reads] == [addr]
    expected = _expected_single_level(
        cfg,
        request,
        leaf_ppn,
        {"d": 0, "a": 1, "x": 1, "w": 0, "r": 0},
    )
    check_response(ut_check, "M-RESULT-OK-FIELDS", expected, result.actual)
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_and_negative_comparison():
    """Positive control passes; single-field, identity and missing-field negatives fail."""
    expected = _expected_single_level(
        SINGLE_LEVEL_CFG,
        SINGLE_LEVEL_REQUEST,
        0x1234,
        {"d": 1, "a": 1, "x": 0, "w": 0, "r": 1},
    )
    matrix_id = "env-response-selftest"
    positive = dict(expected)
    check_response(None, matrix_id, expected, positive)

    for field, value in (
        ("ppn", expected["ppn"] ^ 1),
        ("id", expected["id"] ^ 1),
        ("gpf", 1),
        ("perm_w", 1),
    ):
        negative = dict(expected)
        negative[field] = value
        with pytest.raises(ScoreboardMismatch, match=matrix_id):
            check_response(None, matrix_id, expected, negative)

    incomplete = dict(expected)
    del incomplete["ppn"]
    with pytest.raises(KeyError):
        check_response(None, matrix_id, expected, incomplete)
    with pytest.raises(KeyError):
        response_projection(expected, fields=("ppn", "missing_field"))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_identity_swap_same_total_negative(uca_hptw_env, ut_check):
    """Swapping two complete responses keeps the total but must be rejected."""
    env = uca_hptw_env
    env.set_config(SINGLE_LEVEL_CFG)
    addresses = {}
    expected_ids = []
    for request, leaf in (
        (HptwRequest(source=0, id=2, gvpn=0x100000001, ppn=0x11111, l1Hit=1), 0x2201),
        (HptwRequest(source=1, id=6, gvpn=0x200000002, ppn=0x22222, l1Hit=1), 0x2202),
    ):
        addr = (request.ppn << 12) | ((request.gvpn & 0x1FF) << 3)
        addresses[addr] = _leaf_pte(leaf, 0xD3)
        expected_ids.append((request.id, leaf))
    env.memory.set_map(addresses)
    observed = []
    for request, leaf in (
        (HptwRequest(source=0, id=2, gvpn=0x100000001, ppn=0x11111, l1Hit=1), 0x2201),
        (HptwRequest(source=1, id=6, gvpn=0x200000002, ppn=0x22222, l1Hit=1), 0x2202),
    ):
        result = await env.transact(request, timeout_cycles=60)
        observed.append((result.actual["id"], result.actual["ppn"]))
    assert observed == expected_ids
    compare_payload(None, "identity-order", expected_ids, observed)

    swapped = [observed[1], observed[0]]
    assert len(swapped) == len(expected_ids)
    with pytest.raises(ScoreboardMismatch, match="identity-order"):
        compare_payload(None, "identity-order", expected_ids, swapped)
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_completion_obligation(uca_hptw_env):
    """finish() rejects an accepted request without response and never clears it."""
    env = uca_hptw_env
    env.set_config(SINGLE_LEVEL_CFG)
    env.memory.set_map({LEVEL0_READ_ADDR: _leaf_pte(0x1234, 0xD3)})
    await env.offer_request(SINGLE_LEVEL_REQUEST, timeout_cycles=30)
    with pytest.raises(EnvironmentObligationError, match="accepted request without response"):
        await env.finish()
    response = await env.wait_response(timeout_cycles=60)
    assert response.payload["ppn"] == 0x1234
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_width_comparison_negative():
    """A controlled width report passes, and lowering one restored bit is rejected."""
    report = {
        "spec_widths": {
            "io_resp_bits_resp_entry_ppn": 38,
            "io_mem_req_bits_addr": 48,
        },
        "actual_widths": {
            "io_resp_bits_resp_entry_ppn": 38,
            "io_mem_req_bits_addr": 48,
        },
    }
    check_widths(None, "M-WIDTH", report)

    clipped = {
        "spec_widths": report["spec_widths"],
        "actual_widths": dict(report["actual_widths"]),
    }
    clipped["actual_widths"]["io_resp_bits_resp_entry_ppn"] = 37
    with pytest.raises(ScoreboardMismatch, match="M-WIDTH"):
        check_widths(None, "M-WIDTH", clipped)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_public_api_contract(uca_hptw_env, ut_check):
    """Public API separates offer/accept/response/finish and validates fields."""
    env = uca_hptw_env
    with pytest.raises(ValueError):
        HptwRequest(source=4)
    with pytest.raises(ValueError):
        HptwConfig(hgatp_mode=16)
    cfg_fields = MINIMAL_LEGAL_CFG.fields()
    assert HptwConfig.from_fields(cfg_fields) == MINIMAL_LEGAL_CFG
    bad_cfg = dict(cfg_fields)
    bad_cfg.pop("hgatp_mode")
    with pytest.raises(ValueError, match="missing"):
        HptwConfig.from_fields(bad_cfg)
    with pytest.raises(ValueError, match="extra"):
        HptwConfig.from_fields({**cfg_fields, "unknown": 1})

    request_fields = MINIMAL_LEGAL_REQUEST.fields(valid=1)
    assert HptwRequest.from_payload(request_fields, include_valid=True) == MINIMAL_LEGAL_REQUEST
    bad_request = dict(request_fields)
    bad_request.pop("gvpn")
    with pytest.raises(ValueError, match="missing"):
        HptwRequest.from_payload(bad_request, include_valid=True)
    with pytest.raises(ValueError, match="extra"):
        HptwRequest.from_payload({**request_fields, "unknown": 1}, include_valid=True)
    no_valid = dict(request_fields)
    no_valid.pop("valid")
    with pytest.raises(ValueError, match="missing"):
        HptwRequest.from_payload(no_valid, include_valid=True)

    with pytest.raises(RuntimeError, match="no accepted request"):
        await env.wait_response(timeout_cycles=1)

    env.set_config(MINIMAL_LEGAL_CFG)
    env.memory.set_map({MINIMAL_LEGAL_READ_ADDR: MINIMAL_LEGAL_LEAF_PTE})
    history_before = len(env.history)
    env.send_request(MINIMAL_LEGAL_REQUEST)
    assert len(env.history) == history_before
    assert env.accepted == []
    accepted = await env.wait_accept(timeout_cycles=30)
    assert accepted.request == MINIMAL_LEGAL_REQUEST
    response = await env.wait_response(timeout_cycles=60)
    assert response.cycle > accepted.cycle
    check_response(
        ut_check,
        "M-RESULT-OK-FIELDS",
        MINIMAL_LEGAL_EXPECTED_RESPONSE,
        response.payload,
    )
    check_response_widths(ut_check, "M-RESPONSE-WIDTHS", response.sampled_widths)
    clipped = dict(response.sampled_widths)
    clipped["ppn"] = clipped["ppn"] - 1
    with pytest.raises(ScoreboardMismatch, match="M-RESPONSE-WIDTHS"):
        check_response_widths(ut_check, "M-RESPONSE-WIDTHS", clipped)
    await env.finish()
