"""Executable HPTW scenario tests for the active verification matrix.

All expected values are derived independently from HPTW/component_spec.md via
``suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle``; the tests drive the real HPTW DUT through the
project environment and compare every planned matrix cell with ``ut_check``.
"""

import pytest

from suites.memblock.mmu.testbenches.hptw.checker import check_response
from suites.memblock.mmu.testbenches.hptw.env.ucagent.peers import MemoryResponse
from suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle import (
    expected_gaf_response,
    expected_response,
    make_leaf_pte,
    make_pointer_pte,
    mode9_root_address,
    nonroot_address,
)
from suites.memblock.mmu.testbenches.hptw.tests.scenario_utils import (
    records_between,
    run_walk,
    walk_pairs,
)
from suites.memblock.mmu.testbenches.hptw.transactions import RESPONSE_FIELDS, HptwConfig, HptwRequest


def _assert_response_fields(actual, expected):
    for name in RESPONSE_FIELDS:
        assert actual[name] == expected[name], (
            f"response {name}: expected {expected[name]!r}, observed {actual[name]!r}"
        )


async def _check_mode_walk(
    env,
    ut_check,
    cfg,
    request,
    ptes,
    *,
    start_id,
    walk_id,
    root_id=None,
    expect_root=False,
):
    start, steps, _, result = await run_walk(env, cfg, request, ptes)
    pairs = walk_pairs(env, result)
    assert len(pairs) == len(steps), (
        f"expected {len(steps)} M handshakes, observed {len(pairs)}"
    )
    final = steps[-1]
    exp_resp = expected_response(cfg, request, ptes[-1], final["m_level"], final["af_level"])
    _assert_response_fields(result.response.payload, exp_resp)
    first_prot, first_m = pairs[0]
    ut_check(
        start_id,
        expected={
            "start_level": start,
            "first_prot_refill_level": start,
            "first_m_refill_level": start,
            "final_r_level": final["m_level"],
            "m_fires": len(steps),
        },
        actual={
            "start_level": first_prot.out("refill", "level"),
            "first_prot_refill_level": first_prot.out("refill", "level"),
            "first_m_refill_level": first_m.out("refill", "level"),
            "final_r_level": result.response.payload["level"],
            "m_fires": len(pairs),
        },
    )
    for index, (step, (prot_rec, m_rec)) in enumerate(zip(steps, pairs)):
        ut_check(
            walk_id,
            expected={
                "step": index,
                "m_addr": step["m_addr"],
                "m_refill_vpn": request.gvpn,
                "m_refill_source": request.source,
                "m_refill_level": step["m_level"],
                "prot_addr": step["prot_addr"],
                "prot_refill_vpn": request.gvpn,
                "prot_refill_source": request.source,
                "prot_refill_level": step["prot_level"],
            },
            actual={
                "step": index,
                "m_addr": m_rec.out("mem_req", "addr"),
                "m_refill_vpn": m_rec.out("refill", "vpn"),
                "m_refill_source": m_rec.out("refill", "source"),
                "m_refill_level": m_rec.out("refill", "level"),
                "prot_addr": prot_rec.out("pmp_req", "addr"),
                "prot_refill_vpn": prot_rec.out("refill", "vpn"),
                "prot_refill_source": prot_rec.out("refill", "source"),
                "prot_refill_level": prot_rec.out("refill", "level"),
            },
        )
    if expect_root and root_id is not None:
        root_step = steps[0]
        prot_rec, m_rec = pairs[0]
        ut_check(
            root_id,
            expected={
                "root_addr": root_step["m_addr"],
                "prot_addr": root_step["prot_addr"],
                "refill_level": root_step["m_level"],
            },
            actual={
                "root_addr": m_rec.out("mem_req", "addr"),
                "prot_addr": prot_rec.out("pmp_req", "addr"),
                "refill_level": m_rec.out("refill", "level"),
            },
        )
    return start, steps, result


@pytest.mark.api
@pytest.mark.scenario("SC-ENV-NORMAL")
async def test_env_orphan_d_not_read_completion(uca_hptw_env, ut_check):
    """A D without an unanswered M must not complete a read."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1111,
        hgatp_ppn=0x20,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=2,
        id=3,
        gvpn=0x123456789A,
        ppn=0xABCDE,
        l1Hit=1,
    )
    real_addr = nonroot_address(request.ppn, request.gvpn, 0)
    real_leaf_ppn = 0x1234
    orphan_leaf_ppn = 0x777
    env.set_config(cfg)
    env.memory.set_map({real_addr: make_leaf_pte(real_leaf_ppn)})
    env.memory._held = MemoryResponse(addr=0xDEAD, pte=make_leaf_pte(orphan_leaf_ppn), way=0x5)
    env.send_request(request)
    accepted = await env.wait_accept(timeout_cycles=30)
    response = await env.wait_response(timeout_cycles=60)
    records = records_between(env, accepted.cycle, response.cycle)
    accept_rec = next(rec for rec in records if rec.index == accepted.cycle)
    m_recs = [rec for rec in records if rec.m_fire]
    orphan_seen = accept_rec.d_valid and not accept_rec.m_fire
    ut_check(
        "M-ENV-ORPHAN-D",
        expected={
            "orphan_d_valid_at_idle_accept": 1,
            "m_fires": 1,
            "m_addr": real_addr,
            "r_fires": 1,
            "r_ppn": real_leaf_ppn,
            "r_gpf": 0,
            "r_gaf": 0,
            "r_id": request.id,
            "r_tag": request.gvpn,
        },
        actual={
            "orphan_d_valid_at_idle_accept": int(orphan_seen),
            "m_fires": len(m_recs),
            "m_addr": m_recs[0].out("mem_req", "addr") if m_recs else None,
            "r_fires": sum(rec.r_fire for rec in records),
            "r_ppn": response.payload["ppn"],
            "r_gpf": response.payload["gpf"],
            "r_gaf": response.payload["gaf"],
            "r_id": response.payload["id"],
            "r_tag": response.payload["tag"],
        },
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ENV-RESET")
async def test_env_reset_first_and_overlap_reject(uca_hptw_env, ut_check):
    """First non-flush edge after reset accepts; reset/flush overlap is rejected."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1234,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    first_req = HptwRequest(source=1, id=5, gvpn=0x123456789A, ppn=0xABCDE, l1Hit=1)
    first_addr = nonroot_address(first_req.ppn, first_req.gvpn, 0)
    env.set_config(cfg)
    env.memory.set_map({first_addr: make_leaf_pte(0x1234)})
    env.send_request(first_req)
    accepted = await env.wait_accept(timeout_cycles=10)
    first_rec = next(rec for rec in env.history if rec.index == accepted.cycle)
    reset_recs = [rec for rec in env.history if rec.reset]
    ut_check(
        "M-ENV-RESET-FIRST",
        expected={
            "reset_released": 1,
            "first_edge_after_reset": 1,
            "first_edge_q_ready": 1,
            "first_edge_q_accept": 1,
            "first_edge_no_flush": 1,
        },
        actual={
            "reset_released": int(not first_rec.reset),
            "first_edge_after_reset": int(first_rec.index == reset_recs[-1].index + 1),
            "first_edge_q_ready": first_rec.observation.int("req_ready", "ready"),
            "first_edge_q_accept": int(first_rec.q_accept),
            "first_edge_no_flush": int(not first_rec.flush),
        },
    )
    response = await env.wait_response(timeout_cycles=60)
    assert response.payload["id"] == first_req.id
    assert response.payload["gpf"] == 0 and response.payload["gaf"] == 0
    await env.finish()

    old_req = HptwRequest(source=0, id=1, gvpn=0x1111111111, ppn=0x11111, l1Hit=1)
    old_addr = nonroot_address(old_req.ppn, old_req.gvpn, 0)
    new_req = HptwRequest(source=3, id=6, gvpn=0x2222222222, ppn=0x22222, l1Hit=1)
    new_addr = nonroot_address(new_req.ppn, new_req.gvpn, 0)
    env.memory.set_map({old_addr: make_leaf_pte(0x111), new_addr: make_leaf_pte(0x222)})

    env._reset_level = 1
    env._stage_inputs()
    env.send_request(old_req)
    rec_overlap = await env._step()
    assert rec_overlap.reset and rec_overlap.inputs["req"]["valid"] == 1
    env._reset_level = 0
    env._stage_inputs()
    idle_recs = [await env._step() for _ in range(3)]
    env.send_request(new_req)
    new_accepted = await env.wait_accept(timeout_cycles=10)
    new_response = await env.wait_response(timeout_cycles=60)
    new_records = records_between(env, new_accepted.cycle, new_response.cycle)
    new_m = [rec for rec in new_records if rec.m_fire]
    ut_check(
        "M-ENV-OVERLAP-REJECT",
        expected={
            "sample": "reset",
            "overlap_reset_active": 1,
            "overlap_q_valid": 1,
            "overlap_q_ready": 1,
            "overlap_q_fire": 1,
            "overlap_q_accept": 0,
            "overlap_m_valid": 0,
            "overlap_b_valid": 0,
            "overlap_r_valid": 0,
            "overlap_br_ready": 0,
            "overlap_refill_level": 3,
            "idle_mbr_valid_sum": 0,
            "idle_q_ready_min": 1,
            "idle_accepts": 0,
            "new_m_fires": 1,
            "new_m_addr": new_addr,
            "new_r_fires": 1,
            "new_r_id": new_req.id,
            "new_r_tag": new_req.gvpn,
            "new_r_ppn": 0x222,
            "new_gpf": 0,
            "new_gaf": 0,
        },
        actual={
            "sample": "reset",
            "overlap_reset_active": int(rec_overlap.reset),
            "overlap_q_valid": rec_overlap.inputs["req"]["valid"],
            "overlap_q_ready": rec_overlap.out("req_ready", "ready"),
            "overlap_q_fire": int(rec_overlap.q_fire),
            "overlap_q_accept": int(rec_overlap.q_accept),
            "overlap_m_valid": rec_overlap.out("mem_req", "valid") or 0,
            "overlap_b_valid": rec_overlap.out("bitmap_req", "valid") or 0,
            "overlap_r_valid": rec_overlap.out("resp", "valid") or 0,
            "overlap_br_ready": rec_overlap.out("bitmap_resp_ready", "ready") or 0,
            "overlap_refill_level": rec_overlap.out("refill", "level"),
            "idle_mbr_valid_sum": sum(
                (rec.out("mem_req", "valid") or 0)
                + (rec.out("bitmap_req", "valid") or 0)
                + (rec.out("resp", "valid") or 0)
                + (rec.out("bitmap_resp_ready", "ready") or 0)
                for rec in idle_recs
            ),
            "idle_q_ready_min": min(rec.out("req_ready", "ready") for rec in idle_recs),
            "idle_accepts": sum(int(rec.q_accept) for rec in idle_recs),
            "new_m_fires": len(new_m),
            "new_m_addr": new_m[0].out("mem_req", "addr") if new_m else None,
            "new_r_fires": sum(int(rec.r_fire) for rec in new_records),
            "new_r_id": new_response.payload["id"],
            "new_r_tag": new_response.payload["tag"],
            "new_r_ppn": new_response.payload["ppn"],
            "new_gpf": new_response.payload["gpf"],
            "new_gaf": new_response.payload["gaf"],
        },
    )
    await env.finish()

    env.pulse_flush("sfence_valid")
    env.send_request(old_req)
    rec_flush_overlap = await env._step()
    assert rec_flush_overlap.flush and rec_flush_overlap.inputs["ctl"]["sfence_valid"] == 1
    assert rec_flush_overlap.inputs["req"]["valid"] == 1
    idle_recs2 = [await env._step() for _ in range(2)]
    new_req2 = HptwRequest(source=2, id=7, gvpn=0x3333333333, ppn=0x33333, l1Hit=1)
    new_addr2 = nonroot_address(new_req2.ppn, new_req2.gvpn, 0)
    env.memory.set_map({new_addr2: make_leaf_pte(0x333)})
    env.send_request(new_req2)
    new_accepted2 = await env.wait_accept(timeout_cycles=10)
    new_response2 = await env.wait_response(timeout_cycles=60)
    new_records2 = records_between(env, new_accepted2.cycle, new_response2.cycle)
    new_m2 = [rec for rec in new_records2 if rec.m_fire]
    ut_check(
        "M-ENV-OVERLAP-REJECT",
        expected={
            "sample": "sfence",
            "overlap_flush_active": 1,
            "overlap_q_valid": 1,
            "overlap_q_ready": 1,
            "overlap_q_fire": 1,
            "overlap_q_accept": 0,
            "overlap_m_valid": 0,
            "overlap_b_valid": 0,
            "overlap_r_valid": 0,
            "overlap_br_ready": 0,
            "idle_mbr_valid_sum": 0,
            "idle_q_ready_min": 1,
            "idle_accepts": 0,
            "new_m_fires": 1,
            "new_m_addr": new_addr2,
            "new_r_fires": 1,
            "new_r_id": new_req2.id,
            "new_r_tag": new_req2.gvpn,
            "new_r_ppn": 0x333,
            "new_gpf": 0,
            "new_gaf": 0,
        },
        actual={
            "sample": "sfence",
            "overlap_flush_active": int(rec_flush_overlap.flush),
            "overlap_q_valid": rec_flush_overlap.inputs["req"]["valid"],
            "overlap_q_ready": rec_flush_overlap.out("req_ready", "ready"),
            "overlap_q_fire": int(rec_flush_overlap.q_fire),
            "overlap_q_accept": int(rec_flush_overlap.q_accept),
            "overlap_m_valid": rec_flush_overlap.out("mem_req", "valid") or 0,
            "overlap_b_valid": rec_flush_overlap.out("bitmap_req", "valid") or 0,
            "overlap_r_valid": rec_flush_overlap.out("resp", "valid") or 0,
            "overlap_br_ready": rec_flush_overlap.out("bitmap_resp_ready", "ready") or 0,
            "idle_mbr_valid_sum": sum(
                (rec.out("mem_req", "valid") or 0)
                + (rec.out("bitmap_req", "valid") or 0)
                + (rec.out("resp", "valid") or 0)
                + (rec.out("bitmap_resp_ready", "ready") or 0)
                for rec in idle_recs2
            ),
            "idle_q_ready_min": min(rec.out("req_ready", "ready") for rec in idle_recs2),
            "idle_accepts": sum(int(rec.q_accept) for rec in idle_recs2),
            "new_m_fires": len(new_m2),
            "new_m_addr": new_m2[0].out("mem_req", "addr") if new_m2 else None,
            "new_r_fires": sum(int(rec.r_fire) for rec in new_records2),
            "new_r_id": new_response2.payload["id"],
            "new_r_tag": new_response2.payload["tag"],
            "new_r_ppn": new_response2.payload["ppn"],
            "new_gpf": new_response2.payload["gpf"],
            "new_gaf": new_response2.payload["gaf"],
        },
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-MODE9")
async def test_addr_mode9_multilevel(uca_hptw_env, ut_check):
    """Mode 9 covers start levels 0-3, root address and non-root continuations."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1234,
        hgatp_ppn=0x123456789AB,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    cases = [
        (
            HptwRequest(
                source=0,
                id=1,
                gvpn=0x2A5B6C7D8E,
                ppn=0x1ABCDE,
                l1Hit=0,
                l2Hit=0,
                l3Hit=0,
            ),
            [
                make_pointer_pte(0x111111),
                make_pointer_pte(0x222222),
                make_leaf_pte(0x4000),
            ],
            True,
        ),
        (
            HptwRequest(
                source=1,
                id=2,
                gvpn=0x1F3E5D7C9B,
                ppn=0x3ABCDE,
                l1Hit=0,
                l2Hit=0,
                l3Hit=1,
            ),
            [make_pointer_pte(0x333333), make_leaf_pte(0x6000)],
            False,
        ),
        (
            HptwRequest(
                source=2,
                id=3,
                gvpn=0x0ABCDEF12,
                ppn=0x2BCDEF,
                l1Hit=0,
                l2Hit=1,
                l3Hit=1,
            ),
            [make_pointer_pte(0x444444), make_leaf_pte(0x1234)],
            False,
        ),
        (
            HptwRequest(
                source=3,
                id=4,
                gvpn=0x0FEDCBA98,
                ppn=0x5ABCDE,
                l1Hit=1,
                l2Hit=1,
                l3Hit=1,
            ),
            [make_leaf_pte(0x2345)],
            False,
        ),
    ]
    for request, ptes, expect_root in cases:
        await _check_mode_walk(
            env,
            ut_check,
            cfg,
            request,
            ptes,
            start_id="M-ADDR-MODE9-START",
            walk_id="M-ADDR-MODE9-WALK",
            root_id="M-ADDR-MODE9-ROOT",
            expect_root=expect_root,
        )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-NON9")
async def test_addr_non9_multilevel(uca_hptw_env, ut_check):
    """Non-mode-9 ignores l3Hit, covers start 0-2 and a non-root continuation."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=8,
        hgatp_vmid=0x2ABC,
        hgatp_ppn=0x123456789AB,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    cases = [
        (
            HptwRequest(
                source=3,
                id=7,
                gvpn=0x2F5A5C3D1,
                ppn=0x1ABCDE,
                l1Hit=0,
                l2Hit=0,
                l3Hit=1,
            ),
            [make_pointer_pte(0x555555), make_leaf_pte(0x8000)],
            True,
        ),
        (
            HptwRequest(
                source=2,
                id=6,
                gvpn=0x0ABCDEF12,
                ppn=0x2BCDEF,
                l1Hit=0,
                l2Hit=1,
                l3Hit=1,
            ),
            [make_pointer_pte(0x666666), make_leaf_pte(0x3456)],
            False,
        ),
        (
            HptwRequest(
                source=1,
                id=5,
                gvpn=0x0FEDCBA98,
                ppn=0x5ABCDE,
                l1Hit=1,
                l2Hit=1,
                l3Hit=1,
            ),
            [make_leaf_pte(0x4567)],
            False,
        ),
    ]
    for request, ptes, expect_root in cases:
        await _check_mode_walk(
            env,
            ut_check,
            cfg,
            request,
            ptes,
            start_id="M-ADDR-NON9-START",
            walk_id="M-ADDR-NON9-WALK",
            root_id="M-ADDR-NON9-ROOT",
            expect_root=expect_root,
        )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-HIT-AF")
async def test_addr_hit_base_and_af_level(uca_hptw_env, ut_check):
    """Mixed hit/miss base selection and separate protection/query levels."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1234,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=1,
        id=2,
        gvpn=0x1ABCDEF12,
        ppn=0x2BCDEF,
        l1Hit=0,
        l2Hit=1,
        l3Hit=0,
    )
    ptes = [make_pointer_pte(0x777777), make_leaf_pte(0x1234)]
    start, steps, _, result = await run_walk(env, cfg, request, ptes)
    pairs = walk_pairs(env, result)
    assert start == 1 and len(pairs) == len(steps) == 2
    final = steps[-1]
    exp_resp = expected_response(cfg, request, ptes[-1], final["m_level"], final["af_level"])
    _assert_response_fields(result.response.payload, exp_resp)

    for index, (step, (prot_rec, m_rec)) in enumerate(zip(steps, pairs)):
        af_level = step["af_level"]
        hit = bool(
            request.l3Hit if af_level == 2 else request.l2Hit if af_level == 1 else request.l1Hit
        )
        base_source = "req_ppn" if hit else "pte_ppn"
        base_ppn = request.ppn if hit else step["pte_ppn_base"]
        candidate_req = nonroot_address(request.ppn, request.gvpn, step["m_level"])
        candidate_pte = nonroot_address(step["pte_ppn_base"], request.gvpn, step["m_level"])
        observed_m = m_rec.out("mem_req", "addr")
        if observed_m == candidate_req:
            observed_base = "req_ppn"
            observed_base_ppn = request.ppn
        elif observed_m == candidate_pte:
            observed_base = "pte_ppn"
            observed_base_ppn = step["pte_ppn_base"]
        else:
            observed_base = "other"
            observed_base_ppn = None
        ut_check(
            "M-ADDR-HIT-BASE",
            expected={
                "step": index,
                "base_source": base_source,
                "base_ppn": base_ppn,
                "m_addr": step["m_addr"],
                "candidate_req": candidate_req,
                "candidate_pte": candidate_pte,
            },
            actual={
                "step": index,
                "base_source": observed_base,
                "base_ppn": observed_base_ppn,
                "m_addr": observed_m,
                "candidate_req": candidate_req,
                "candidate_pte": candidate_pte,
            },
        )
        ut_check(
            "M-ADDR-AF-LEVEL",
            expected={
                "step": index,
                "prot_addr": step["prot_addr"],
                "prot_refill_level": step["prot_level"],
                "m_addr": step["m_addr"],
                "m_refill_level": step["m_level"],
                "prot_differs_from_m": int(step["prot_addr"] != step["m_addr"]),
                "r_level": final["m_level"],
            },
            actual={
                "step": index,
                "prot_addr": prot_rec.out("pmp_req", "addr"),
                "prot_refill_level": prot_rec.out("refill", "level"),
                "m_addr": observed_m,
                "m_refill_level": m_rec.out("refill", "level"),
                "prot_differs_from_m": int(prot_rec.out("pmp_req", "addr") != observed_m),
                "r_level": result.response.payload["level"],
            },
        )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-HIT-AF")
async def test_addr_mask_retry(uca_hptw_env, ut_check):
    """Mask withdraws M.valid and the unmasked retry keeps the same address."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1234,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(source=1, id=2, gvpn=0x123456789A, ppn=0xABCDE, l1Hit=1)
    addr = nonroot_address(request.ppn, request.gvpn, 0)
    env.set_config(cfg)
    env.memory.set_map({addr: make_leaf_pte(0x1234)})
    env.memory.req_ready = 0
    env.send_request(request)
    accepted = await env.wait_accept(timeout_cycles=10)
    rec_mvalid = None
    for _ in range(10):
        rec = await env._step()
        if rec.out("mem_req", "valid") == 1:
            rec_mvalid = rec
            break
    assert rec_mvalid is not None, "M.valid never asserted while ready was low"
    assert not rec_mvalid.m_fire
    env.set_mem_mask(1)
    rec_masked = await env._step()
    env.set_mem_mask(0)
    rec_retry = await env._step()
    env.memory.req_ready = 1
    env._stage_inputs()
    rec_fire = await env._step()
    response = await env.wait_response(timeout_cycles=60)
    records = records_between(env, accepted.cycle, response.cycle)
    ut_check(
        "M-ADDR-MASK-RETRY",
        expected={
            "masked_valid": 0,
            "masked_addr": addr,
            "retry_valid": 1,
            "retry_addr": addr,
            "fire_valid": 1,
            "fire_addr": addr,
            "m_fires": 1,
            "r_id": request.id,
            "r_ppn": 0x1234,
        },
        actual={
            "masked_valid": rec_masked.out("mem_req", "valid") or 0,
            "masked_addr": rec_masked.out("mem_req", "addr"),
            "retry_valid": rec_retry.out("mem_req", "valid") or 0,
            "retry_addr": rec_retry.out("mem_req", "addr"),
            "fire_valid": rec_fire.out("mem_req", "valid") or 0,
            "fire_addr": rec_fire.out("mem_req", "addr"),
            "m_fires": sum(int(rec.m_fire) for rec in records),
            "r_id": response.payload["id"],
            "r_ppn": response.payload["ppn"],
        },
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-PMP")
@pytest.mark.scenario("SC-RESULT-GAF")
async def test_pmp_mmio_deny_reports_gaf_with_allow_control(uca_hptw_env, ut_check):
    """PMP MMIO blocks M and reports GAF; an allowed control read settles."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x0555,
        hgatp_ppn=0x123,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=1,
        id=2,
        gvpn=(0x155 << 27) | 0x2A5,
        ppn=0x10,
        l1Hit=0,
        l2Hit=0,
        l3Hit=0,
    )
    root_addr = mode9_root_address(cfg, request.gvpn)
    env.set_config(cfg)
    env.pmp.deny_mmio(root_addr, root_addr)
    result = await env.transact(request, timeout_cycles=80)
    records = result.records
    pmp_rec = next(rec for rec in records if rec.inputs["pmp"]["resp_mmio"] == 1)
    ut_check(
        "M-ADDR-PMP-MMIO",
        expected={
            "m_fires": 0,
            "pmp_addr": root_addr,
            "pmp_resp_mmio": 1,
        },
        actual={
            "m_fires": sum(int(rec.m_fire) for rec in records),
            "pmp_addr": pmp_rec.pmp_addr,
            "pmp_resp_mmio": pmp_rec.inputs["pmp"]["resp_mmio"],
        },
    )
    check_response(
        ut_check,
        "M-RESULT-GAF-PROT",
        expected_gaf_response(cfg, request, 3),
        result.response.payload,
    )
    env.pmp.reset()
    leaf_ppn = 0x20000000
    env.memory.set_map({root_addr: make_leaf_pte(leaf_ppn)})
    control = await env.transact(request, timeout_cycles=80)
    ctrl_m = sum(int(rec.m_fire) for rec in control.records)
    assert ctrl_m == 1, f"allowed control expected 1 M fire, observed {ctrl_m}"
    ctrl_expected = expected_response(cfg, request, make_leaf_pte(leaf_ppn), 3, 3)
    _assert_response_fields(control.response.payload, ctrl_expected)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-BITS-FILTER")
async def test_bits_filter_no_b_for_nonleaf_and_faults(uca_hptw_env, ut_check):
    """Non-leaf and page-fault leaves never issue B; a qualified leaf does."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    env.set_config(cfg)
    # Non-leaf pointer chain ending in a page-fault leaf.
    chain_req = HptwRequest(source=1, id=1, gvpn=0x0ABCDEF01, ppn=0x12345, l2Hit=1)
    chain_ptes = [make_pointer_pte(0x333333), make_leaf_pte(0x1234, 0xC3)]
    _, chain_steps, _, chain_res = await run_walk(env, cfg, chain_req, chain_ptes)
    chain_exp = expected_response(
        cfg, chain_req, chain_ptes[-1], chain_steps[-1]["m_level"], chain_steps[-1]["af_level"]
    )
    _assert_response_fields(chain_res.response.payload, chain_exp)
    chain_recs = chain_res.records
    ut_check(
        "M-BITS-NONLEAF-NO-B",
        expected={
            "sample": "nonleaf_then_fault",
            "max_b_valid": 0,
            "b_fires": 0,
            "r_gpf": 1,
            "r_gaf": 0,
            "r_level": chain_exp["level"],
            "r_ppn": chain_exp["ppn"],
        },
        actual={
            "sample": "nonleaf_then_fault",
            "max_b_valid": max((rec.out("bitmap_req", "valid") or 0) for rec in chain_recs),
            "b_fires": sum(int(rec.b_fire) for rec in chain_recs),
            "r_gpf": chain_res.response.payload["gpf"],
            "r_gaf": chain_res.response.payload["gaf"],
            "r_level": chain_res.response.payload["level"],
            "r_ppn": chain_res.response.payload["ppn"],
        },
    )

    fault_variants = [
        (
            "reserved",
            HptwRequest(source=0, id=2, gvpn=0x111111111, ppn=0x22222, l1Hit=1),
            make_leaf_pte(0x1234) | (1 << 54),
        ),
        (
            "pbmt3",
            HptwRequest(source=0, id=3, gvpn=0x111111112, ppn=0x22222, l1Hit=1),
            make_leaf_pte(0x1234) | (3 << 61),
        ),
        (
            "missing_u",
            HptwRequest(source=0, id=4, gvpn=0x111111113, ppn=0x22222, l1Hit=1),
            make_leaf_pte(0x1234, 0xC3),
        ),
        (
            "write_only",
            HptwRequest(source=0, id=5, gvpn=0x111111114, ppn=0x22222, l1Hit=1),
            make_leaf_pte(0x1234, 0xD5),
        ),
        (
            "missing_a",
            HptwRequest(source=0, id=6, gvpn=0x111111115, ppn=0x22222, l1Hit=1),
            make_leaf_pte(0x1234, 0x93),
        ),
        (
            "missing_v",
            HptwRequest(source=0, id=7, gvpn=0x111111116, ppn=0x22222, l1Hit=1),
            make_leaf_pte(0x1234, 0xD2),
        ),
        (
            "n_ppn_mismatch",
            HptwRequest(source=0, id=1, gvpn=0x111111117, ppn=0x22222, l1Hit=1),
            make_leaf_pte(0x1234) | (1 << 63),
        ),
        (
            "misaligned_superpage",
            HptwRequest(source=0, id=2, gvpn=0x111111118, ppn=0x22222, l2Hit=1),
            make_leaf_pte(0x1234),
        ),
    ]
    for name, request, pte in fault_variants:
        _, steps, _, res = await run_walk(env, cfg, request, [pte])
        exp = expected_response(cfg, request, pte, steps[-1]["m_level"], steps[-1]["af_level"])
        _assert_response_fields(res.response.payload, exp)
        assert exp["gpf"] == 1 and exp["gaf"] == 0
        recs = res.records
        ut_check(
            "M-BITS-NONLEAF-NO-B",
            expected={
                "sample": name,
                "max_b_valid": 0,
                "b_fires": 0,
                "r_gpf": 1,
                "r_gaf": 0,
                "r_level": exp["level"],
                "r_ppn": exp["ppn"],
            },
            actual={
                "sample": name,
                "max_b_valid": max((rec.out("bitmap_req", "valid") or 0) for rec in recs),
                "b_fires": sum(int(rec.b_fire) for rec in recs),
                "r_gpf": res.response.payload["gpf"],
                "r_gaf": res.response.payload["gaf"],
                "r_level": res.response.payload["level"],
                "r_ppn": res.response.payload["ppn"],
            },
        )

    control_req = HptwRequest(source=0, id=3, gvpn=0x111111119, ppn=0x22222, l1Hit=1)
    control_pte = make_leaf_pte(0x1234)
    _, control_steps, _, control_res = await run_walk(env, cfg, control_req, [control_pte])
    control_exp = expected_response(
        cfg, control_req, control_pte, control_steps[-1]["m_level"], control_steps[-1]["af_level"]
    )
    _assert_response_fields(control_res.response.payload, control_exp)
    control_b = sum(int(rec.b_fire) for rec in control_res.records)
    assert control_b == 1, f"qualified leaf control expected 1 B fire, observed {control_b}"
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-BITS-FILTER")
async def test_bits_filter_disabled_skips_b_and_ignores_cf(uca_hptw_env, ut_check):
    """Disabled bitmap skips B and reaches R success even if enabled cf would fail."""
    env = uca_hptw_env
    enabled_cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    disabled_bme0 = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    disabled_cmode1 = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=1,
        mPBMTE=0,
    )
    prime_req = HptwRequest(source=1, id=1, gvpn=0x0ABCDEF01, ppn=0x12345, l1Hit=1)
    prime_pte = make_leaf_pte(0x1234)
    env.set_config(enabled_cfg)
    env.memory.set_map({nonroot_address(prime_req.ppn, prime_req.gvpn, 0): prime_pte})
    env.bitmap.set_cf(1)
    prime_res = await env.transact(prime_req, timeout_cycles=120)
    assert prime_res.response.payload["gaf"] == 1, "enabled cf=1 prime did not report GAF"

    for name, cfg, req, leaf_ppn in [
        (
            "bme0",
            disabled_bme0,
            HptwRequest(source=2, id=2, gvpn=0x0ABCDEF02, ppn=0x22222, l1Hit=1),
            0x1234,
        ),
        (
            "cmode1",
            disabled_cmode1,
            HptwRequest(source=3, id=3, gvpn=0x0ABCDEF03, ppn=0x33333, l1Hit=1),
            0x2345,
        ),
    ]:
        pte = make_leaf_pte(leaf_ppn)
        _, steps, _, res = await run_walk(env, cfg, req, [pte])
        exp = expected_response(cfg, req, pte, steps[-1]["m_level"], steps[-1]["af_level"])
        _assert_response_fields(res.response.payload, exp)
        recs = res.records
        ut_check(
            "M-BITS-DISABLED-NO-B",
            expected={
                "sample": name,
                "max_b_valid": 0,
                "b_fires": 0,
                "br_fires": 0,
                "r_gpf": 0,
                "r_gaf": 0,
                "r_ppn": leaf_ppn,
                "r_level": exp["level"],
                "r_id": req.id,
                "r_tag": req.gvpn,
            },
            actual={
                "sample": name,
                "max_b_valid": max((rec.out("bitmap_req", "valid") or 0) for rec in recs),
                "b_fires": sum(int(rec.b_fire) for rec in recs),
                "br_fires": sum(int(rec.br_fire) for rec in recs),
                "r_gpf": res.response.payload["gpf"],
                "r_gaf": res.response.payload["gaf"],
                "r_ppn": res.response.payload["ppn"],
                "r_level": res.response.payload["level"],
                "r_id": res.response.payload["id"],
                "r_tag": res.response.payload["tag"],
            },
        )

    env.bitmap.set_cf(0)
    ctrl_req = HptwRequest(source=0, id=4, gvpn=0x0ABCDEF04, ppn=0x44444, l1Hit=1)
    ctrl_pte = make_leaf_pte(0x3456)
    _, ctrl_steps, _, ctrl_res = await run_walk(env, enabled_cfg, ctrl_req, [ctrl_pte])
    ctrl_exp = expected_response(
        enabled_cfg, ctrl_req, ctrl_pte, ctrl_steps[-1]["m_level"], ctrl_steps[-1]["af_level"]
    )
    _assert_response_fields(ctrl_res.response.payload, ctrl_exp)
    ctrl_b = sum(int(rec.b_fire) for rec in ctrl_res.records)
    assert ctrl_b == 1, f"qualified leaf control expected 1 B fire, observed {ctrl_b}"
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-BITS-JUMP")
async def test_bits_jump_fromsp_and_index8(uca_hptw_env, ut_check):
    """Jump uses cached Q PTEs, covers fromSP/index8, levels, ways and BR.cf."""
    env = uca_hptw_env
    from suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle import pte_fields

    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    # Prime bypassed=1 with a normal request so the jump sideband is deterministic.
    prime_req = HptwRequest(
        source=1, id=1, gvpn=0x0ABCDEF01, ppn=0x12345, l1Hit=1, bypassed=1
    )
    prime_pte = make_leaf_pte(0x1234)
    env.set_config(cfg)
    env.bitmap.set_cf(0)
    env.memory.set_map({nonroot_address(prime_req.ppn, prime_req.gvpn, 0): prime_pte})
    prime_res = await env.transact(prime_req, timeout_cycles=120)
    _assert_response_fields(
        prime_res.response.payload,
        expected_response(cfg, prime_req, prime_pte, 0, 0),
    )

    jump_cases = []
    # fromSP=1: single pte item, levels 0..3, ways 0..3.
    fromsp_levels = [
        (0, 0x1238, make_leaf_pte(0x1238, 0xD3) | (1 << 63)),
        (1, 0x1200, make_leaf_pte(0x1200)),
        (2, 0x40000, make_leaf_pte(0x40000)),
        (3, 0x08000000, make_leaf_pte(0x08000000)),
    ]
    other_ptes = tuple(make_leaf_pte(0xAAAA) for _ in range(8))
    for index, (level, _ppn, leaf_pte) in enumerate(fromsp_levels):
        gvpn = 0x1ABCDEF01 + index
        jump_cases.append(
            {
                "kind": "fromSP",
                "request": HptwRequest(
                    source=index % 4,
                    id=index % 8,
                    gvpn=gvpn,
                    ppn=0x11111,
                    jump=1,
                    pte=leaf_pte,
                    ptes=other_ptes,
                    hitway=index,
                    fromSP=1,
                    SPlevel=level,
                    bypassed=0,
                ),
                "cf": index % 2,
            }
        )
    # fromSP=0: eight-way ptes selection by gvpn[2:0], ways 4..11.
    ptes8 = list(make_leaf_pte(0x2000 + k * 0x100) for k in range(8))
    ptes8[6] = make_leaf_pte(0x2008, 0xD3) | (1 << 63)
    ptes8 = tuple(ptes8)
    for k in range(8):
        gvpn = 0x200000000 + k
        jump_cases.append(
            {
                "kind": "index8",
                "request": HptwRequest(
                    source=k % 4,
                    id=k % 8,
                    gvpn=gvpn,
                    ppn=0x22222,
                    jump=1,
                    pte=make_leaf_pte(0x999),
                    ptes=ptes8,
                    hitway=4 + k,
                    fromSP=0,
                    SPlevel=(k % 4),
                    bypassed=0,
                ),
                "cf": k % 2,
            }
        )
    # Extra ways 12..15.
    for j in range(4):
        gvpn = 0x300000000 + j * 8 + (j % 8)
        jump_cases.append(
            {
                "kind": "index8",
                "request": HptwRequest(
                    source=j % 4,
                    id=j % 8,
                    gvpn=gvpn,
                    ppn=0x33333,
                    jump=1,
                    pte=make_leaf_pte(0x999),
                    ptes=ptes8,
                    hitway=12 + j,
                    fromSP=0,
                    SPlevel=3,
                    bypassed=0,
                ),
                "cf": j % 2,
            }
        )

    for case in jump_cases:
        request = case["request"]
        cf = case["cf"]
        env.bitmap.set_cf(cf)
        accepted = await env.offer_request(request, timeout_cycles=30)
        response = await env.wait_response(timeout_cycles=60)
        records = records_between(env, accepted.cycle, response.cycle)
        b_rec = next(rec for rec in records if rec.b_fire)
        br_rec = next(rec for rec in records if rec.br_fire)
        r_rec = next(rec for rec in records if rec.r_fire)
        m_fires = sum(int(rec.m_fire) for rec in records)
        selected_pte = request.pte if request.fromSP else request.ptes[request.gvpn & 7]
        selected = pte_fields(selected_pte)
        level = request.SPlevel if request.fromSP else 0
        b_expected = {
            "valid": 1,
            "bmppn": selected["ppn"],
            "vpn": request.gvpn,
            "level": level,
            "way_info": request.hitway,
            "hptw_bypassed": 1,
            "n": selected["n"],
        }
        b_actual = b_rec.payload("bitmap_req")
        if request.fromSP:
            ut_check(
                "M-BITS-JUMP-FROMSP",
                expected={
                    **b_expected,
                    "m_fires": 0,
                    "r_id": request.id,
                    "r_tag": request.gvpn,
                    "sp_level": request.SPlevel,
                },
                actual={
                    **b_actual,
                    "m_fires": m_fires,
                    "r_id": response.payload["id"],
                    "r_tag": response.payload["tag"],
                    "sp_level": request.SPlevel,
                },
            )
        else:
            ut_check(
                "M-BITS-JUMP-INDEX8",
                expected={
                    **b_expected,
                    "m_fires": 0,
                    "r_id": request.id,
                    "r_tag": request.gvpn,
                    "jump_index": request.gvpn & 7,
                },
                actual={
                    **b_actual,
                    "m_fires": m_fires,
                    "r_id": response.payload["id"],
                    "r_tag": response.payload["tag"],
                    "jump_index": request.gvpn & 7,
                },
            )
        ut_check(
            "M-BITS-JUMP-TIMING",
            expected={
                "b_after_accept": 1,
                "br_after_b": 1,
                "r_after_br": 1,
                "m_fires": 0,
            },
            actual={
                "b_after_accept": b_rec.index - accepted.cycle,
                "br_after_b": br_rec.index - b_rec.index,
                "r_after_br": r_rec.index - br_rec.index,
                "m_fires": m_fires,
            },
        )
        exp_resp = expected_response(
            cfg, request, selected_pte, level, level, bitmap_failed=cf
        )
        ut_check(
            "M-BITS-JUMP-BR-CF",
            expected={
                "cf": cf,
                **{name: exp_resp[name] for name in RESPONSE_FIELDS},
            },
            actual={
                "cf": cf,
                **{name: response.payload[name] for name in RESPONSE_FIELDS},
            },
        )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-BITS-JUMP")
@pytest.mark.scenario("SC-BITS-FILTER")
@pytest.mark.scenario("SC-RESULT-GPF")
async def test_bits_jump_pte_field_toggles(uca_hptw_env, ut_check):
    """Toggle PTE payload fields on jump and normal-walk paths with oracle checks."""
    env = uca_hptw_env
    from suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle import pte_fields

    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    env.set_config(cfg)
    env.bitmap.set_cf(0)

    leaf_low = 0x3  # V=1,R=1 leaf with page fault; PPn/high bits clear
    leaf_high = (1 << 64) - 1  # all 64 PTE bits set; leaf with page fault
    leaf_no_r = 0xD5  # V=1,W=1,X=1,U=1,A=1,D=1 leaf; R=0 page fault

    prime_req = HptwRequest(
        source=1, id=1, gvpn=0x0ABCDEF01, ppn=0x12345, l1Hit=1, bypassed=1
    )
    prime_pte = make_leaf_pte(0x1234)
    env.memory.set_map({nonroot_address(prime_req.ppn, prime_req.gvpn, 0): prime_pte})
    prime_res = await env.transact(prime_req, timeout_cycles=120)
    _assert_response_fields(
        prime_res.response.payload,
        expected_response(cfg, prime_req, prime_pte, 0, 0),
    )

    jump_requests = [
        (
            "low_baseline",
            HptwRequest(
                source=0,
                id=2,
                gvpn=0x1ABCDEF01,
                ppn=0x11111,
                jump=1,
                pte=leaf_low,
                ptes=(leaf_low,) * 8,
                hitway=1,
                fromSP=1,
                SPlevel=0,
                bypassed=0,
            ),
        ),
        (
            "all_bits_high",
            HptwRequest(
                source=1,
                id=3,
                gvpn=0x1ABCDEF02,
                ppn=0x22222,
                jump=1,
                pte=leaf_high,
                ptes=(leaf_high,) * 8,
                hitway=2,
                fromSP=1,
                SPlevel=0,
                bypassed=0,
            ),
        ),
        (
            "clear_high_r_zero",
            HptwRequest(
                source=2,
                id=4,
                gvpn=0x1ABCDEF03,
                ppn=0x33333,
                jump=1,
                pte=leaf_no_r,
                ptes=(leaf_no_r,) * 8,
                hitway=3,
                fromSP=1,
                SPlevel=0,
                bypassed=0,
            ),
        ),
        (
            "low_again_u_zero",
            HptwRequest(
                source=3,
                id=5,
                gvpn=0x1ABCDEF04,
                ppn=0x44444,
                jump=1,
                pte=leaf_low,
                ptes=(leaf_low,) * 8,
                hitway=4,
                fromSP=1,
                SPlevel=0,
                bypassed=0,
            ),
        ),
    ]
    for name, request in jump_requests:
        accepted = await env.offer_request(request, timeout_cycles=30)
        response = await env.wait_response(timeout_cycles=60)
        records = records_between(env, accepted.cycle, response.cycle)
        b_rec = next(rec for rec in records if rec.b_fire)
        br_rec = next(rec for rec in records if rec.br_fire)
        r_rec = next(rec for rec in records if rec.r_fire)
        m_fires = sum(int(rec.m_fire) for rec in records)
        selected = pte_fields(request.pte)
        level = request.SPlevel
        b_expected = {
            "valid": 1,
            "bmppn": selected["ppn"],
            "vpn": request.gvpn,
            "level": level,
            "way_info": request.hitway,
            "hptw_bypassed": 1,
            "n": selected["n"],
        }
        ut_check(
            "M-BITS-JUMP-FROMSP",
            expected={
                "sample": name,
                **b_expected,
                "m_fires": 0,
                "sp_level": level,
                "r_id": request.id,
                "r_tag": request.gvpn,
            },
            actual={
                "sample": name,
                **b_rec.payload("bitmap_req"),
                "m_fires": m_fires,
                "sp_level": level,
                "r_id": response.payload["id"],
                "r_tag": response.payload["tag"],
            },
        )
        ut_check(
            "M-BITS-JUMP-TIMING",
            expected={
                "sample": name,
                "b_after_accept": 1,
                "br_after_b": 1,
                "r_after_br": 1,
                "m_fires": 0,
            },
            actual={
                "sample": name,
                "b_after_accept": b_rec.index - accepted.cycle,
                "br_after_b": br_rec.index - b_rec.index,
                "r_after_br": r_rec.index - br_rec.index,
                "m_fires": m_fires,
            },
        )
        exp_resp = expected_response(
            cfg, request, request.pte, level, level, bitmap_failed=0
        )
        _assert_response_fields(response.payload, exp_resp)
        ut_check(
            "M-BITS-JUMP-BR-CF",
            expected={
                "sample": name,
                "cf": 0,
                **{field: exp_resp[field] for field in RESPONSE_FIELDS},
            },
            actual={
                "sample": name,
                "cf": 0,
                **{field: response.payload[field] for field in RESPONSE_FIELDS},
            },
        )

    normal_cases = [
        (
            "d_all_high",
            HptwRequest(source=2, id=6, gvpn=0x2ABCDEF11, ppn=0x55555, l1Hit=1),
            leaf_high,
        ),
        (
            "d_clear",
            HptwRequest(source=3, id=7, gvpn=0x2ABCDEF12, ppn=0x66666, l1Hit=1),
            leaf_low,
        ),
    ]
    for name, request, pte in normal_cases:
        _, steps, _, res = await run_walk(env, cfg, request, [pte])
        exp = expected_response(
            cfg, request, pte, steps[-1]["m_level"], steps[-1]["af_level"]
        )
        _assert_response_fields(res.response.payload, exp)
        recs = res.records
        ut_check(
            "M-BITS-NONLEAF-NO-B",
            expected={
                "sample": name,
                "max_b_valid": 0,
                "b_fires": 0,
                "r_gpf": 1,
                "r_gaf": 0,
                "r_level": exp["level"],
                "r_ppn": exp["ppn"],
            },
            actual={
                "sample": name,
                "max_b_valid": max(
                    (rec.out("bitmap_req", "valid") or 0) for rec in recs
                ),
                "b_fires": sum(int(rec.b_fire) for rec in recs),
                "r_gpf": res.response.payload["gpf"],
                "r_gaf": res.response.payload["gaf"],
                "r_level": res.response.payload["level"],
                "r_ppn": res.response.payload["ppn"],
            },
        )
        ut_check(
            "M-RESULT-GPF-ENC",
            expected={
                "sample": name,
                **{field: exp[field] for field in RESPONSE_FIELDS},
            },
            actual={
                "sample": name,
                **{field: res.response.payload[field] for field in RESPONSE_FIELDS},
            },
        )
    await env.finish()


async def _cancel_case(
    env,
    ut_check,
    *,
    case_name,
    cancel_kind,
    flush_name,
    phase,
    old_cfg,
    old_request,
    old_leaf_ppn,
    memory_latency,
    bitmap_latency,
    pmp_deny,
    new_cfg,
    new_request,
    new_leaf_ppn,
):
    old_addr = nonroot_address(old_request.ppn, old_request.gvpn, 0)
    env.set_config(old_cfg)
    env.memory.set_map({old_addr: make_leaf_pte(old_leaf_ppn)})
    env.memory.latency = memory_latency
    env.memory.req_ready = 1
    env.bitmap.latency = bitmap_latency
    env.bitmap.req_ready = 1
    env.bitmap.set_cf(0)
    env.pmp.reset()
    if pmp_deny:
        env.pmp.deny_load(old_addr, old_addr)
    env.set_resp_ready(0 if phase == "resp_visible" else 1)
    env.send_request(old_request)
    await env.wait_accept(timeout_cycles=20)
    reached = None
    for _ in range(60):
        rec = await env._step()
        if phase in ("wait_d", "reset_wait_d") and rec.m_fire:
            reached = rec
            break
        if phase == "wait_b_br" and rec.b_fire:
            reached = rec
            break
        if phase == "resp_visible" and rec.out("resp", "valid") == 1:
            reached = rec
            break
    assert reached is not None, f"{case_name}: phase {phase} was not reached"

    if cancel_kind == "reset":
        env._reset_level = 1
        env._stage_inputs()
        rec_cancel = await env._step()
        assert rec_cancel.reset
    else:
        env.pulse_flush(flush_name)
        rec_cancel = await env._step()
        assert rec_cancel.flush and rec_cancel.inputs["ctl"][flush_name] == 1
    if cancel_kind == "reset":
        env._reset_level = 0
        env._stage_inputs()
    rec_after = await env._step()
    rec_idle2 = await env._step()

    cancel_probes = [p for p in env.coverage_probe if p[0] == "end" and p[1] == "cancel"]
    last_probe = cancel_probes[-1][2] if cancel_probes else {}
    cancel_window = [
        rec for rec in env.history if rec_cancel.index <= rec.index <= rec_idle2.index
    ]
    old_r_fires = sum(int(rec.r_fire) for rec in cancel_window)

    env.pmp.reset()
    env.memory.latency = 1
    env.bitmap.latency = 1
    env.memory.req_ready = 1
    env.bitmap.req_ready = 1
    env.bitmap.set_cf(0)
    env.set_resp_ready(1)
    env.set_config(new_cfg)
    new_addr = nonroot_address(new_request.ppn, new_request.gvpn, 0)
    new_pte = make_leaf_pte(new_leaf_ppn)
    env.memory.set_map({new_addr: new_pte})
    new_accepted = await env.offer_request(new_request, timeout_cycles=20)
    new_response = await env.wait_response(timeout_cycles=60)
    new_records = records_between(env, new_accepted.cycle, new_response.cycle)
    new_exp = expected_response(new_cfg, new_request, new_pte, 0, 0)
    _assert_response_fields(new_response.payload, new_exp)
    new_m = [rec for rec in new_records if rec.m_fire]
    assert len(new_m) == 1, f"{case_name}: new request M fires {len(new_m)}"
    new_m_addr = new_m[0].out("mem_req", "addr")
    new_refill_source = new_m[0].out("refill", "source")
    new_r_fires = sum(int(rec.r_fire) for rec in new_records)

    if cancel_kind == "reset":
        ut_check(
            "M-RESULT-RESET-OUTPUTS",
            expected={
                "case": case_name,
                "reset_active": 1,
                "q_ready": 1,
                "m_valid": 0,
                "b_valid": 0,
                "r_valid": 0,
                "br_ready": 0,
                "refill_level": 3,
                "q_accept": 0,
                "old_r_fires": 0,
            },
            actual={
                "case": case_name,
                "reset_active": int(rec_cancel.reset),
                "q_ready": rec_cancel.out("req_ready", "ready"),
                "m_valid": rec_cancel.out("mem_req", "valid") or 0,
                "b_valid": rec_cancel.out("bitmap_req", "valid") or 0,
                "r_valid": rec_cancel.out("resp", "valid") or 0,
                "br_ready": rec_cancel.out("bitmap_resp_ready", "ready") or 0,
                "refill_level": rec_cancel.out("refill", "level"),
                "q_accept": int(rec_cancel.q_accept),
                "old_r_fires": old_r_fires,
            },
        )
    else:
        kind_key = {
            "sfence": "SFENCE",
            "satp": "SATP",
            "vsatp": "VSATP",
            "hgatp": "HGATP",
            "priv": "PRIV",
        }[cancel_kind]
        ut_check(
            f"M-RESULT-FLUSH-{kind_key}",
            expected={
                "case": case_name,
                "cancel_kind": cancel_kind,
                "cancel_phase": phase.replace("reset_wait_d", "wait_d"),
                "old_r_fires": 0,
                "post_cancel_q_ready": 1,
                "post_cancel_m_valid": 0,
                "post_cancel_b_valid": 0,
                "post_cancel_r_valid": 0,
                "post_cancel_br_ready": 0,
                "new_r_fires": 1,
                "new_r_id": new_request.id,
                "new_r_tag": new_request.gvpn,
                "new_r_ppn": new_leaf_ppn,
                "new_gpf": 0,
                "new_gaf": 0,
            },
            actual={
                "case": case_name,
                "cancel_kind": last_probe.get("cancel_kind"),
                "cancel_phase": last_probe.get("cancel_phase"),
                "old_r_fires": old_r_fires,
                "post_cancel_q_ready": rec_after.out("req_ready", "ready"),
                "post_cancel_m_valid": rec_after.out("mem_req", "valid") or 0,
                "post_cancel_b_valid": rec_after.out("bitmap_req", "valid") or 0,
                "post_cancel_r_valid": rec_after.out("resp", "valid") or 0,
                "post_cancel_br_ready": rec_after.out("bitmap_resp_ready", "ready") or 0,
                "new_r_fires": new_r_fires,
                "new_r_id": new_response.payload["id"],
                "new_r_tag": new_response.payload["tag"],
                "new_r_ppn": new_response.payload["ppn"],
                "new_gpf": new_response.payload["gpf"],
                "new_gaf": new_response.payload["gaf"],
            },
        )
    ut_check(
        "M-RESULT-CANCEL-NEW",
        expected={
            "case": case_name,
            "cancel_kind": cancel_kind,
            "old_r_fires": 0,
            "new_m_fires": 1,
            "new_m_addr": new_addr,
            "new_refill_source": new_request.source,
            "new_r_fires": 1,
            "new_r_id": new_request.id,
            "new_r_tag": new_request.gvpn,
            "new_r_ppn": new_leaf_ppn,
            "new_gpf": 0,
            "new_gaf": 0,
        },
        actual={
            "case": case_name,
            "cancel_kind": last_probe.get("cancel_kind"),
            "old_r_fires": old_r_fires,
            "new_m_fires": len(new_m),
            "new_m_addr": new_m_addr,
            "new_refill_source": new_refill_source,
            "new_r_fires": new_r_fires,
            "new_r_id": new_response.payload["id"],
            "new_r_tag": new_response.payload["tag"],
            "new_r_ppn": new_response.payload["ppn"],
            "new_gpf": new_response.payload["gpf"],
            "new_gaf": new_response.payload["gaf"],
        },
    )


@pytest.mark.api
@pytest.mark.scenario("SC-RESULT-CANCEL")
async def test_result_cancel_flushes_reset_and_new(uca_hptw_env, ut_check):
    """Five flushes and reset cancel in-flight work; the next request settles."""
    env = uca_hptw_env
    cfg_base = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1234,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    cfg_bitmap = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1234,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    specs = [
        ("sfence_wait_d", "sfence", "sfence_valid", "wait_d", cfg_base, 2, 1, False),
        ("satp_wait_d", "satp", "csr_satp_changed", "wait_d", cfg_base, 3, 1, False),
        ("vsatp_wait_b_br", "vsatp", "csr_vsatp_changed", "wait_b_br", cfg_bitmap, 1, 2, False),
        ("hgatp_resp_visible", "hgatp", "csr_hgatp_changed", "resp_visible", cfg_base, 1, 1, False),
        ("priv_resp_visible", "priv", "csr_priv_virtChanged", "resp_visible", cfg_base, 1, 1, True),
        ("reset_wait_d", "reset", None, "reset_wait_d", cfg_base, 2, 1, False),
    ]
    for index, (name, kind, flush_name, phase, old_cfg, mem_lat, bmp_lat, pmp_deny) in enumerate(
        specs
    ):
        old_id = index % 8
        old_source = index % 4
        new_id = (index + 3) % 8
        new_source = (index + 1) % 4
        old_req = HptwRequest(
            source=old_source,
            id=old_id,
            gvpn=0x0100000000 + index * 0x1111111 + 0x101,
            ppn=0x10000 + index * 0x1111,
            l1Hit=1,
        )
        new_req = HptwRequest(
            source=new_source,
            id=new_id,
            gvpn=0x0200000000 + index * 0x2222222 + 0x202,
            ppn=0x20000 + index * 0x2222,
            l1Hit=1,
        )
        await _cancel_case(
            env,
            ut_check,
            case_name=name,
            cancel_kind=kind,
            flush_name=flush_name,
            phase=phase,
            old_cfg=old_cfg,
            old_request=old_req,
            old_leaf_ppn=0x1000 + index,
            memory_latency=mem_lat,
            bitmap_latency=bmp_lat,
            pmp_deny=pmp_deny,
            new_cfg=cfg_base,
            new_request=new_req,
            new_leaf_ppn=0x2000 + index,
        )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-RESULT-GPF")
async def test_result_gpf_priority_over_candidate_gaf(uca_hptw_env, ut_check):
    """Page fault overrides a simultaneous candidate access fault."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x0AAA,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(source=1, id=4, gvpn=0x1FEDCBA98, ppn=0xABCDE, l1Hit=1)
    addr = nonroot_address(request.ppn, request.gvpn, 0)
    leaf_ppn = 0x1234
    overlap_pte = make_leaf_pte(leaf_ppn, 0xC3) | (1 << 46)
    env.set_config(cfg)
    env.memory.set_map({addr: overlap_pte})
    result = await env.transact(request, timeout_cycles=80)
    exp = expected_response(cfg, request, overlap_pte, 0, 0)
    assert exp["gpf"] == 1 and exp["gaf"] == 0
    ut_check(
        "M-RESULT-GPF-PRIORITY",
        expected={
            **{name: exp[name] for name in RESPONSE_FIELDS},
            "gpf_wins": 1,
        },
        actual={
            **{name: result.response.payload[name] for name in RESPONSE_FIELDS},
            "gpf_wins": int(
                result.response.payload["gpf"] == 1 and result.response.payload["gaf"] == 0
            ),
        },
    )
    # Control: the same ppn_high without a page fault is a candidate access fault.
    ctrl_req = HptwRequest(source=2, id=5, gvpn=0x0FEDCBA98, ppn=0x5ABCDE, l1Hit=1)
    ctrl_addr = nonroot_address(ctrl_req.ppn, ctrl_req.gvpn, 0)
    ctrl_pte = make_leaf_pte(leaf_ppn, 0xD3) | (1 << 46)
    env.memory.set_map({ctrl_addr: ctrl_pte})
    ctrl = await env.transact(ctrl_req, timeout_cycles=80)
    ctrl_exp = expected_response(cfg, ctrl_req, ctrl_pte, 0, 0)
    assert ctrl_exp["gpf"] == 0 and ctrl_exp["gaf"] == 1
    _assert_response_fields(ctrl.response.payload, ctrl_exp)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-RESULT-GAF")
async def test_result_gaf_protection_priority_over_page_fault(uca_hptw_env, ut_check):
    """Protection deny GAF overrides a simultaneous page-faulting D value."""
    env = uca_hptw_env
    from suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle import classify_pte

    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x0555,
        hgatp_ppn=0x123,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=1,
        id=2,
        gvpn=(0x155 << 27) | 0x2A5,
        ppn=0x10,
        l1Hit=0,
        l2Hit=0,
        l3Hit=0,
    )
    root_addr = mode9_root_address(cfg, request.gvpn)
    faulting_pte = make_leaf_pte(0x1234) | (1 << 54)
    assert classify_pte(cfg, faulting_pte, 3)["page_fault"] is True
    env.set_config(cfg)
    env.memory._held = MemoryResponse(addr=0xDEAD, pte=faulting_pte, way=0)
    env.pmp.deny_load(root_addr, root_addr)
    result = await env.transact(request, timeout_cycles=80)
    exp = expected_gaf_response(cfg, request, 3)
    ut_check(
        "M-RESULT-GAF-PRIORITY",
        expected={
            **{name: exp[name] for name in RESPONSE_FIELDS},
            "protect_wins": 1,
        },
        actual={
            **{name: result.response.payload[name] for name in RESPONSE_FIELDS},
            "protect_wins": int(
                result.response.payload["gaf"] == 1 and result.response.payload["gpf"] == 0
            ),
        },
    )
    # Control: with PMP allowed the same faulting PTE produces a page fault.
    env.pmp.reset()
    env.memory._held = None
    env.memory.set_map({root_addr: faulting_pte})
    control = await env.transact(request, timeout_cycles=80)
    assert control.response.payload["gpf"] == 1 and control.response.payload["gaf"] == 0
    await env.finish()


async def _run_b_wait_case(
    env, ut_check, *, matrix_id, wait_cycles, cfg, request, leaf_ppn, way
):
    addr = nonroot_address(request.ppn, request.gvpn, 0)
    env.set_config(cfg)
    env.memory.set_map({addr: make_leaf_pte(leaf_ppn)})
    env.memory.set_way(lambda _: way)
    env.memory.latency = 1
    env.memory.req_ready = 1
    env.bitmap.latency = 1
    env.bitmap.req_ready = 0
    env.bitmap.set_cf(0)
    env.set_resp_ready(1)
    env.send_request(request)
    accepted = await env.wait_accept(timeout_cycles=20)
    wait_recs = []
    for _ in range(30):
        rec = await env._step()
        if rec.out("bitmap_req", "valid") == 1:
            wait_recs.append(rec)
            if len(wait_recs) == wait_cycles:
                break
        elif wait_recs:
            raise AssertionError("B.valid dropped during the wait segment")
    assert len(wait_recs) == wait_cycles, (
        f"expected {wait_cycles} B wait cycles, observed {len(wait_recs)}"
    )
    assert all(not rec.b_fire for rec in wait_recs)
    env.bitmap.req_ready = 1
    env._stage_inputs()
    rec_b = await env._step()
    assert rec_b.b_fire, "B did not handshake when ready recovered"
    response = await env.wait_response(timeout_cycles=80)
    records = records_between(env, accepted.cycle, response.cycle)
    b_recs = [rec for rec in records if rec.b_fire]
    br_recs = [rec for rec in records if rec.br_fire]
    r_recs = [rec for rec in records if rec.r_fire]
    assert len(b_recs) == 1 and len(br_recs) == 1 and len(r_recs) == 1
    br_rec = br_recs[0]
    r_rec = r_recs[0]
    b_expected = {
        "valid": 1,
        "bmppn": leaf_ppn,
        "vpn": request.gvpn,
        "level": 0,
        "way_info": way,
        "hptw_bypassed": request.bypassed,
        "n": 0,
    }
    payloads = [rec.payload("bitmap_req") for rec in wait_recs]
    payload_stable = all(p == payloads[0] for p in payloads) and payloads[0] == b_expected
    wait_q_ready_all_low = all(rec.out("req_ready", "ready") == 0 for rec in wait_recs)
    wait_br_ready_all_low = all(
        rec.out("bitmap_resp_ready", "ready") == 0 for rec in wait_recs
    )
    wait_no_fire = all(
        not (rec.b_fire or rec.br_fire or rec.r_fire or rec.m_fire) for rec in wait_recs
    )
    d_vals = [
        (rec.inputs["mem"]["resp_valid"], rec.inputs["mem"]["resp_bits"])
        for rec in wait_recs
    ]
    way_vals = [rec.inputs["way"]["l0_way_info"] for rec in wait_recs]
    cfg_vals = [tuple(sorted(rec.inputs["cfg"].items())) for rec in wait_recs]
    inputs_stable = (
        all(v == d_vals[0] for v in d_vals)
        and all(v == way_vals[0] for v in way_vals)
        and all(v == cfg_vals[0] for v in cfg_vals)
    )
    exp_resp = expected_response(cfg, request, make_leaf_pte(leaf_ppn), 0, 0)
    _assert_response_fields(response.payload, exp_resp)
    coverage_tag = "single" if wait_cycles == 1 else "multi"
    assert ("wait", "b", coverage_tag) in env.coverage_probe
    ut_check(
        matrix_id,
        expected={
            "wait_cycles": wait_cycles,
            "wait_q_ready_all_low": 1,
            "wait_br_ready_all_low": 1,
            "wait_no_other_fire": 1,
            "wait_payload_stable": 1,
            "wait_inputs_stable": 1,
            "b_fire_after_wait": 1,
            "br_after_b": 1,
            "r_after_br": 1,
            "b_payload": b_expected,
            "r_id": request.id,
            "r_ppn": leaf_ppn,
            "r_gpf": 0,
            "r_gaf": 0,
        },
        actual={
            "wait_cycles": len(wait_recs),
            "wait_q_ready_all_low": int(wait_q_ready_all_low),
            "wait_br_ready_all_low": int(wait_br_ready_all_low),
            "wait_no_other_fire": int(wait_no_fire),
            "wait_payload_stable": int(payload_stable),
            "wait_inputs_stable": int(inputs_stable),
            "b_fire_after_wait": int(rec_b.b_fire),
            "br_after_b": br_rec.index - rec_b.index,
            "r_after_br": r_rec.index - br_rec.index,
            "b_payload": b_recs[0].payload("bitmap_req"),
            "r_id": response.payload["id"],
            "r_ppn": response.payload["ppn"],
            "r_gpf": response.payload["gpf"],
            "r_gaf": response.payload["gaf"],
        },
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-WAIT-B")
async def test_wait_b_single_and_multi(uca_hptw_env, ut_check):
    """B single-cycle and multi-cycle wait segments hold payload and block Q."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    req1 = HptwRequest(
        source=1, id=2, gvpn=0x0ABCDEF01, ppn=0x12345, l1Hit=1, bypassed=1
    )
    await _run_b_wait_case(
        env,
        ut_check,
        matrix_id="M-WAIT-B-SINGLE",
        wait_cycles=1,
        cfg=cfg,
        request=req1,
        leaf_ppn=0x1234,
        way=0xA,
    )
    req2 = HptwRequest(
        source=2, id=3, gvpn=0x0ABCDEF02, ppn=0x22345, l1Hit=1, bypassed=0
    )
    await _run_b_wait_case(
        env,
        ut_check,
        matrix_id="M-WAIT-B-MULTI",
        wait_cycles=2,
        cfg=cfg,
        request=req2,
        leaf_ppn=0x2345,
        way=0x5,
    )


async def _run_r_wait_case(env, ut_check, *, matrix_id, wait_cycles, cfg, request, leaf_ppn):
    addr = nonroot_address(request.ppn, request.gvpn, 0)
    env.set_config(cfg)
    env.memory.set_map({addr: make_leaf_pte(leaf_ppn)})
    env.memory.latency = 1
    env.memory.req_ready = 1
    env.bitmap.latency = 1
    env.bitmap.req_ready = 1
    env.bitmap.set_cf(0)
    env.set_resp_ready(0)
    env.send_request(request)
    accepted = await env.wait_accept(timeout_cycles=20)
    wait_recs = []
    for _ in range(40):
        rec = await env._step()
        if rec.out("resp", "valid") == 1:
            wait_recs.append(rec)
            if len(wait_recs) == wait_cycles:
                break
        elif wait_recs:
            raise AssertionError("R.valid dropped during the wait segment")
    assert len(wait_recs) == wait_cycles, (
        f"expected {wait_cycles} R wait cycles, observed {len(wait_recs)}"
    )
    assert all(not rec.r_fire for rec in wait_recs)
    exp_resp = expected_response(cfg, request, make_leaf_pte(leaf_ppn), 0, 0)
    exp_fields = {name: exp_resp[name] for name in RESPONSE_FIELDS}
    wait_payloads = [
        {name: rec.response_payload()[name] for name in RESPONSE_FIELDS}
        for rec in wait_recs
    ]
    payload_stable = all(p == wait_payloads[0] for p in wait_payloads) and (
        wait_payloads[0] == exp_fields
    )
    wait_q_ready_all_low = all(rec.out("req_ready", "ready") == 0 for rec in wait_recs)
    wait_no_fire = all(
        not (rec.b_fire or rec.br_fire or rec.r_fire or rec.m_fire) for rec in wait_recs
    )
    d_vals = [
        (rec.inputs["mem"]["resp_valid"], rec.inputs["mem"]["resp_bits"])
        for rec in wait_recs
    ]
    cfg_vals = [tuple(sorted(rec.inputs["cfg"].items())) for rec in wait_recs]
    inputs_stable = all(v == d_vals[0] for v in d_vals) and all(
        v == cfg_vals[0] for v in cfg_vals
    )
    env.set_resp_ready(1)
    env._stage_inputs()
    rec_fire = await env._step()
    assert rec_fire.r_fire, "R did not handshake when ready recovered"
    rec_after = await env._step()
    response = env.responses[-1]
    _assert_response_fields(response.payload, exp_resp)
    coverage_tag = "single" if wait_cycles == 1 else "multi"
    assert ("wait", "r", coverage_tag) in env.coverage_probe
    ut_check(
        matrix_id,
        expected={
            "wait_cycles": wait_cycles,
            "wait_q_ready_all_low": 1,
            "wait_no_other_fire": 1,
            "wait_payload_stable": 1,
            "wait_inputs_stable": 1,
            "r_fire_on_ready": 1,
            "r_fire_q_ready_low": 1,
            "q_ready_next_high": 1,
            "no_extra_r": 1,
            "r_payload": exp_fields,
        },
        actual={
            "wait_cycles": len(wait_recs),
            "wait_q_ready_all_low": int(wait_q_ready_all_low),
            "wait_no_other_fire": int(wait_no_fire),
            "wait_payload_stable": int(payload_stable),
            "wait_inputs_stable": int(inputs_stable),
            "r_fire_on_ready": int(rec_fire.r_fire),
            "r_fire_q_ready_low": int(rec_fire.out("req_ready", "ready") == 0),
            "q_ready_next_high": int(rec_after.out("req_ready", "ready") == 1),
            "no_extra_r": int(
                rec_after.r_fire == 0 and rec_after.out("resp", "valid") == 0
            ),
            "r_payload": {name: response.payload[name] for name in RESPONSE_FIELDS},
        },
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-WAIT-R")
async def test_wait_r_single_and_multi(uca_hptw_env, ut_check):
    """R single-cycle and multi-cycle wait segments hold payload and block Q."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1234,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    req1 = HptwRequest(source=1, id=2, gvpn=0x123456789A, ppn=0xABCDE, l1Hit=1)
    await _run_r_wait_case(
        env,
        ut_check,
        matrix_id="M-WAIT-R-SINGLE",
        wait_cycles=1,
        cfg=cfg,
        request=req1,
        leaf_ppn=0x1234,
    )
    req2 = HptwRequest(source=2, id=3, gvpn=0x23456789AB, ppn=0xBCDEF, l1Hit=1)
    await _run_r_wait_case(
        env,
        ut_check,
        matrix_id="M-WAIT-R-MULTI",
        wait_cycles=2,
        cfg=cfg,
        request=req2,
        leaf_ppn=0x2345,
    )


@pytest.mark.api
@pytest.mark.scenario("SC-ENV-NORMAL")
async def test_env_busy_offer_blocks_until_release(uca_hptw_env, ut_check):
    """A second legal Q offer while the slot is busy waits until the first R releases it."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1234,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    req1 = HptwRequest(source=1, id=5, gvpn=0x123456789A, ppn=0xABCDE, l1Hit=1)
    req2 = HptwRequest(source=2, id=3, gvpn=0x23456789AB, ppn=0xBCDEF, l1Hit=1)
    addr1 = nonroot_address(req1.ppn, req1.gvpn, 0)
    addr2 = nonroot_address(req2.ppn, req2.gvpn, 0)
    env.set_config(cfg)
    env.memory.set_map(
        {addr1: make_leaf_pte(0x1234), addr2: make_leaf_pte(0x2345)}
    )
    env.send_request(req1)
    acc1 = await env.wait_accept(timeout_cycles=10)
    env.send_request(req2)
    resp1 = await env.wait_response(timeout_cycles=60)
    busy_recs = [
        rec
        for rec in env.history
        if acc1.cycle < rec.index <= resp1.cycle
        and rec.inputs["req"]["valid"] == 1
        and rec.out("req_ready", "ready") == 0
    ]
    busy_payload_stable = bool(busy_recs) and all(
        rec.inputs["req"] == req2.fields(valid=1) for rec in busy_recs
    )
    busy_q_ready_low = all(rec.out("req_ready", "ready") == 0 for rec in busy_recs)
    acc2 = await env.wait_accept(timeout_cycles=10)
    resp2 = await env.wait_response(timeout_cycles=60)
    second_records = records_between(env, acc2.cycle, resp2.cycle)
    ut_check(
        "M-ENV-ACCEPT",
        expected={
            "busy_cycles_positive": 1,
            "busy_q_ready_all_low": 1,
            "busy_payload_stable": 1,
            "first_r_id": req1.id,
            "first_r_ppn": 0x1234,
            "second_accept_after_first_r": 1,
            "second_m_fires": 1,
            "second_m_addr": addr2,
            "second_r_fires": 1,
            "second_r_id": req2.id,
            "second_r_tag": req2.gvpn,
            "second_r_ppn": 0x2345,
            "second_gpf": 0,
            "second_gaf": 0,
        },
        actual={
            "busy_cycles_positive": int(len(busy_recs) > 0),
            "busy_q_ready_all_low": int(busy_q_ready_low),
            "busy_payload_stable": int(busy_payload_stable),
            "first_r_id": resp1.payload["id"],
            "first_r_ppn": resp1.payload["ppn"],
            "second_accept_after_first_r": int(acc2.cycle > resp1.cycle),
            "second_m_fires": sum(int(rec.m_fire) for rec in second_records),
            "second_m_addr": next(
                (rec.out("mem_req", "addr") for rec in second_records if rec.m_fire),
                None,
            ),
            "second_r_fires": sum(int(rec.r_fire) for rec in second_records),
            "second_r_id": resp2.payload["id"],
            "second_r_tag": resp2.payload["tag"],
            "second_r_ppn": resp2.payload["ppn"],
            "second_gpf": resp2.payload["gpf"],
            "second_gaf": resp2.payload["gaf"],
        },
    )
    await env.finish()
