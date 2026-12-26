"""Seeded random functional tests for HPTW combination space.

Inputs are generated deterministically from the task seed exposed as the
``toffee_ut_seed`` pytest option (the same value wired into the native DUT by
``conftest.py``).  Expected values always come from the independent
specification models in ``suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle``; the real DUT is driven
through ``HptwEnv``.  These tests supplement the directed scenario matrix with
randomized legal inputs, histories and combinations.
"""

from __future__ import annotations

import random

import pytest

from suites.memblock.mmu.testbenches.hptw.checker import check_response
from suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle import (
    aligned_ppn,
    classify_pte,
    expected_gaf_response,
    expected_response,
    make_pointer_pte,
    model_walk,
    nonroot_address,
    pte_fields,
    start_level,
    walk_address,
)
from suites.memblock.mmu.testbenches.hptw.tests.scenario_utils import (
    first_fire,
    records_between,
    run_walk,
    walk_pairs,
)
from suites.memblock.mmu.testbenches.hptw.transactions import RESPONSE_FIELDS, HptwConfig, HptwRequest

FLUSH_FOR_KIND = {
    "sfence": "sfence_valid",
    "satp": "csr_satp_changed",
    "vsatp": "csr_vsatp_changed",
    "hgatp": "csr_hgatp_changed",
    "priv": "csr_priv_virtChanged",
}
FLUSH_MATRIX_KEY = {
    "sfence": "SFENCE",
    "satp": "SATP",
    "vsatp": "VSATP",
    "hgatp": "HGATP",
    "priv": "PRIV",
}


@pytest.fixture
def task_seed(request):
    return int(request.config.getoption("toffee_ut_seed"))


@pytest.fixture
def rng(task_seed):
    return random.Random(task_seed)


def _assert_response_fields(actual, expected):
    for name in RESPONSE_FIELDS:
        assert actual[name] == expected[name], (
            f"response {name}: expected {expected[name]!r}, observed {actual[name]!r}"
        )


def _project(payload):
    return {name: payload[name] for name in RESPONSE_FIELDS}


def _hits_for_start(rng, start, mode):
    if start == 0:
        return 1, rng.randint(0, 1), rng.randint(0, 1)
    if start == 1:
        return 0, 1, rng.randint(0, 1)
    if start == 2:
        return (0, 0, 1) if mode == 9 else (0, 0, rng.randint(0, 1))
    return 0, 0, 0


def _make_valid_leaf(rng, level, cfg, *, ppn=None, ppn_high=None):
    if ppn is None:
        ppn = rng.getrandbits(36)
    if level in (1, 2, 3):
        ppn = aligned_ppn(level, ppn)
    n = 0
    if level == 0 and rng.random() < 0.35:
        n = 1
        ppn = (ppn & ~0xF) | 0x8
    pbmt = rng.choice([0, 1, 2]) if cfg.mPBMTE else 0
    d = rng.randint(0, 1)
    w = rng.randint(0, 1)
    x = rng.randint(0, 1)
    pte = (
        (n << 63)
        | (pbmt << 61)
        | (ppn << 10)
        | (d << 7)
        | (1 << 6)
        | (1 << 4)
        | (x << 3)
        | (w << 2)
        | (1 << 1)
        | 1
    )
    if ppn_high is not None:
        pte |= (ppn_high & 0xFF) << 46
    return pte


def _random_terminal_pte(rng, cfg, level):
    if level > 0 and rng.random() < 0.25:
        pte = make_pointer_pte(rng.getrandbits(36))
        if rng.random() < 0.7:
            choice = rng.choice(["u", "a", "d", "n", "pbmt", "reserved", "pbmt3"])
            if choice == "u":
                pte |= 1 << 4
            elif choice == "a":
                pte |= 1 << 6
            elif choice == "d":
                pte |= 1 << 7
            elif choice == "n":
                pte |= 1 << 63
            elif choice == "pbmt":
                pte |= rng.choice([1, 2]) << 61
            elif choice == "reserved":
                pte |= rng.randint(1, 0x7F) << 54
            else:
                pte |= 3 << 61
    else:
        ppn = rng.getrandbits(36)
        if level in (1, 2, 3) and rng.random() < 0.75:
            ppn = aligned_ppn(level, ppn)
        n = 0
        if level == 0 and rng.random() < 0.25:
            n = 1
            ppn = (ppn & ~0xF) | 0x8
        pbmt = rng.choice([0, 1, 2, 3]) if rng.random() < 0.4 else 0
        r = rng.randint(0, 1)
        w = rng.randint(0, 1)
        x = rng.randint(0, 1)
        if rng.random() < 0.5 and not (r or w or x):
            r = 1
        u = 1 if rng.random() < 0.8 else 0
        a = 1 if rng.random() < 0.8 else 0
        d = rng.randint(0, 1)
        v = 1 if rng.random() < 0.85 else 0
        pte = (
            (n << 63)
            | (pbmt << 61)
            | (ppn << 10)
            | (d << 7)
            | (a << 6)
            | (u << 4)
            | (x << 3)
            | (w << 2)
            | (r << 1)
            | v
        )
        if rng.random() < 0.2:
            pte |= rng.randint(1, 0x7F) << 54
        if rng.random() < 0.2:
            pte |= rng.randint(1, 0xFF) << 46
    if classify_pte(cfg, pte, level)["continue_walk"]:
        pte |= 1 << 4
    return pte


def _unique_chain(rng, cfg, request, *, final_factory=None, length=None):
    start = start_level(cfg, request)
    for _ in range(20):
        if length is None:
            length = rng.randint(1, start + 1)
        ptes = [make_pointer_pte(rng.getrandbits(36)) for _ in range(length - 1)]
        final_level = start - (length - 1)
        if final_factory is None:
            final_pte = _random_terminal_pte(rng, cfg, final_level)
        else:
            final_pte = final_factory(final_level)
        ptes.append(final_pte)
        if classify_pte(cfg, final_pte, final_level)["continue_walk"]:
            raise AssertionError("final random PTE is not terminal")
        try:
            _, steps = model_walk(cfg, request, ptes)
        except AssertionError:
            continue
        addrs = [step["m_addr"] for step in steps]
        if len(set(addrs)) == len(addrs):
            return ptes
    raise AssertionError("could not build a collision-free random walk chain")


@pytest.mark.random
@pytest.mark.scenario("SC-ADDR-MODE9")
@pytest.mark.scenario("SC-ADDR-NON9")
@pytest.mark.scenario("SC-ADDR-HIT-AF")
@pytest.mark.scenario("SC-RESULT-OK")
async def test_random_walk_addresses_mode9_non9(uca_hptw_env, ut_check, rng):
    """Randomized legal walks across modes, start levels, hit mixes and chain lengths."""
    env = uca_hptw_env
    specs = [
        (9, 0, 0, 0),
        (9, 1, 0, 0),
        (9, 0, 1, 0),
        (9, 0, 0, 1),
        (8, 0, 0, 0),
        (0, 1, 0, 0),
        (15, 0, 1, 1),
        (7, 0, 0, 1),
    ]
    for mode, l1, l2, l3 in specs:
        if mode != 9:
            l3 = rng.randint(0, 1)
        cfg = HptwConfig(
            hgatp_mode=mode,
            hgatp_vmid=rng.getrandbits(16),
            hgatp_ppn=rng.getrandbits(44),
            mbmc_BME=0,
            mbmc_CMODE=0,
            mPBMTE=rng.randint(0, 1),
        )
        request = HptwRequest(
            source=rng.randint(0, 3),
            id=rng.randint(0, 7),
            gvpn=rng.getrandbits(38),
            ppn=rng.getrandbits(36),
            l1Hit=l1,
            l2Hit=l2,
            l3Hit=l3,
            bypassed=rng.randint(0, 1),
        )
        ptes = _unique_chain(
            rng,
            cfg,
            request,
            final_factory=lambda level, cfg=cfg: _make_valid_leaf(rng, level, cfg),
        )
        start, steps, _, result = await run_walk(env, cfg, request, ptes)
        pairs = walk_pairs(env, result)
        assert len(pairs) == len(steps)
        final = steps[-1]
        exp_resp = expected_response(
            cfg, request, ptes[-1], final["m_level"], final["af_level"]
        )
        _assert_response_fields(result.response.payload, exp_resp)
        check_response(
            ut_check, "M-RESULT-OK-FIELDS", exp_resp, result.response.payload
        )
        mode9 = cfg.hgatp_mode == 9
        start_id = "M-ADDR-MODE9-START" if mode9 else "M-ADDR-NON9-START"
        walk_id = "M-ADDR-MODE9-WALK" if mode9 else "M-ADDR-NON9-WALK"
        root_id = "M-ADDR-MODE9-ROOT" if mode9 else "M-ADDR-NON9-ROOT"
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
            observed_m = m_rec.out("mem_req", "addr")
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
                    "prot_differs_from_m": int(
                        prot_rec.out("pmp_req", "addr") != observed_m
                    ),
                    "r_level": result.response.payload["level"],
                },
            )
            is_root_step = (mode9 and step["af_level"] == 3) or (
                (not mode9) and step["af_level"] == 2
            )
            if not is_root_step:
                af_level = step["af_level"]
                if mode9:
                    hit = bool(
                        request.l3Hit
                        if af_level == 2
                        else request.l2Hit
                        if af_level == 1
                        else request.l1Hit
                    )
                else:
                    hit = bool(request.l2Hit if af_level == 1 else request.l1Hit)
                base_source = "req_ppn" if hit else "pte_ppn"
                base_ppn = request.ppn if hit else step["pte_ppn_base"]
                cand_req = nonroot_address(request.ppn, request.gvpn, step["m_level"])
                cand_pte = nonroot_address(
                    step["pte_ppn_base"], request.gvpn, step["m_level"]
                )
                if observed_m == cand_req:
                    observed_base = "req_ppn"
                    observed_base_ppn = request.ppn
                elif observed_m == cand_pte:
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
                        "candidate_req": cand_req,
                        "candidate_pte": cand_pte,
                    },
                    actual={
                        "step": index,
                        "base_source": observed_base,
                        "base_ppn": observed_base_ppn,
                        "m_addr": observed_m,
                        "candidate_req": cand_req,
                        "candidate_pte": cand_pte,
                    },
                )
        if (mode9 and start == 3) or ((not mode9) and start == 2):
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
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-RESULT-OK")
@pytest.mark.scenario("SC-RESULT-GPF")
@pytest.mark.scenario("SC-RESULT-GAF")
async def test_random_pte_result_domains(uca_hptw_env, ut_check, rng):
    """Random PTE field combinations over success, GPF, candidate GAF and priority."""
    env = uca_hptw_env
    categories = [
        "ok",
        "ok",
        "ok_n1",
        "ok_n1",
        "gaf_cand",
        "gaf_cand",
        "gpf",
        "gpf",
        "priority",
        "random",
    ]
    for category in categories:
        mode = rng.choice([9, 9, 9, 8, 0, 15])
        max_start = 3 if mode == 9 else 2
        start_choice = rng.randint(0, max_start)
        l1, l2, l3 = _hits_for_start(rng, start_choice, mode)
        cfg = HptwConfig(
            hgatp_mode=mode,
            hgatp_vmid=rng.getrandbits(16),
            hgatp_ppn=rng.getrandbits(44),
            mbmc_BME=0,
            mbmc_CMODE=0,
            mPBMTE=rng.randint(0, 1),
        )
        request = HptwRequest(
            source=rng.randint(0, 3),
            id=rng.randint(0, 7),
            gvpn=rng.getrandbits(38),
            ppn=rng.getrandbits(36),
            l1Hit=l1,
            l2Hit=l2,
            l3Hit=l3,
            bypassed=rng.randint(0, 1),
        )
        assert start_level(cfg, request) == start_choice
        forced_length = start_choice + 1 if category == "ok_n1" else None
        if category == "random":
            ptes = _unique_chain(rng, cfg, request)
        elif category == "ok":
            ptes = _unique_chain(
                rng,
                cfg,
                request,
                final_factory=lambda level, cfg=cfg: _make_valid_leaf(
                    rng, level, cfg
                ),
            )
        elif category == "ok_n1":
            def ok_n1(level, cfg=cfg):
                ppn = (rng.getrandbits(36) & ~0xF) | 0x8
                pte = _make_valid_leaf(rng, 0, cfg, ppn=ppn) | (1 << 63)
                return pte

            ptes = _unique_chain(
                rng, cfg, request, final_factory=ok_n1, length=forced_length
            )
        elif category == "gaf_cand":
            ptes = _unique_chain(
                rng,
                cfg,
                request,
                final_factory=lambda level, cfg=cfg: _make_valid_leaf(
                    rng, level, cfg, ppn_high=rng.randint(1, 0xFF)
                ),
            )
        elif category == "gpf":
            ptes = _unique_chain(
                rng,
                cfg,
                request,
                final_factory=lambda level, cfg=cfg: _make_valid_leaf(
                    rng, level, cfg
                )
                & ~(1 << 4),
            )
        else:
            ptes = _unique_chain(
                rng,
                cfg,
                request,
                final_factory=lambda level, cfg=cfg: (
                    _make_valid_leaf(
                        rng, level, cfg, ppn_high=rng.randint(1, 0xFF)
                    )
                    & ~(1 << 4)
                ),
            )
        _, steps, _, result = await run_walk(env, cfg, request, ptes)
        final = steps[-1]
        cls = classify_pte(cfg, ptes[-1], final["m_level"])
        exp = expected_response(
            cfg, request, ptes[-1], final["m_level"], final["af_level"]
        )
        payload = result.response.payload
        _assert_response_fields(payload, exp)
        if category == "ok":
            assert exp["gpf"] == 0 and exp["gaf"] == 0
            check_response(ut_check, "M-RESULT-OK-FIELDS", exp, payload)
        elif category == "ok_n1":
            assert exp["gpf"] == 0 and exp["gaf"] == 0 and exp["n"] == 1
            check_response(ut_check, "M-RESULT-OK-FIELDS", exp, payload)
        elif category == "gaf_cand":
            assert exp["gpf"] == 0 and exp["gaf"] == 1
            check_response(ut_check, "M-RESULT-GAF-CAND", exp, payload)
        elif category == "gpf":
            assert exp["gpf"] == 1 and exp["gaf"] == 0
            check_response(ut_check, "M-RESULT-GPF-ENC", exp, payload)
        elif category == "priority":
            assert exp["gpf"] == 1 and exp["gaf"] == 0
            assert cls["page_fault"] and cls["ppn_af"]
            check_response(ut_check, "M-RESULT-GPF-ENC", exp, payload)
            ut_check(
                "M-RESULT-GPF-PRIORITY",
                expected={**_project(exp), "gpf_wins": 1},
                actual={
                    **_project(payload),
                    "gpf_wins": int(payload["gpf"] == 1 and payload["gaf"] == 0),
                },
            )
        else:
            if cls["page_fault"]:
                check_response(ut_check, "M-RESULT-GPF-ENC", exp, payload)
                if cls["ppn_af"]:
                    ut_check(
                        "M-RESULT-GPF-PRIORITY",
                        expected={**_project(exp), "gpf_wins": 1},
                        actual={
                            **_project(payload),
                            "gpf_wins": int(
                                payload["gpf"] == 1 and payload["gaf"] == 0
                            ),
                        },
                    )
            elif cls["ppn_af"]:
                check_response(ut_check, "M-RESULT-GAF-CAND", exp, payload)
            else:
                check_response(ut_check, "M-RESULT-OK-FIELDS", exp, payload)
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-BITS-NORMAL")
@pytest.mark.scenario("SC-BITS-FILTER")
@pytest.mark.scenario("SC-RESULT-OK")
@pytest.mark.scenario("SC-RESULT-GAF")
async def test_random_bitmap_normal_and_filter(uca_hptw_env, ut_check, rng):
    """Random qualified leaves, high-PPN leaves, page faults and disabled bitmap paths."""
    env = uca_hptw_env
    for sample_index in range(10):
        mode = rng.choice([9, 9, 8, 0])
        max_start = 3 if mode == 9 else 2
        start_choice = rng.randint(0, max_start)
        l1, l2, l3 = _hits_for_start(rng, start_choice, mode)
        if sample_index < 4:
            cfg = HptwConfig(
                hgatp_mode=mode,
                hgatp_vmid=rng.getrandbits(16),
                hgatp_ppn=rng.getrandbits(44),
                mbmc_BME=1,
                mbmc_CMODE=0,
                mPBMTE=rng.randint(0, 1),
            )
            request = HptwRequest(
                source=rng.randint(0, 3),
                id=rng.randint(0, 7),
                gvpn=rng.getrandbits(38),
                ppn=rng.getrandbits(36),
                l1Hit=l1,
                l2Hit=l2,
                l3Hit=l3,
                bypassed=rng.randint(0, 1),
            )
            level = start_level(cfg, request)
            pte = _make_valid_leaf(rng, level, cfg)
            way = rng.randint(0, 15)
            env.memory.set_way(lambda _: way)
            env.bitmap.set_cf(0)
            _, steps, _, result = await run_walk(env, cfg, request, [pte])
            records = result.records
            m_rec = first_fire(records, "m_fire")
            d_rec = next(
                rec for rec in records if rec.d_valid and rec.index > m_rec.index
            )
            b_rec = first_fire(records, "b_fire")
            br_rec = first_fire(records, "br_fire")
            r_rec = first_fire(records, "r_fire")
            fields = pte_fields(pte)
            ut_check(
                "M-BITS-NORMAL-FIELDS",
                expected={
                    "valid": 1,
                    "bmppn": fields["ppn"],
                    "vpn": request.gvpn,
                    "level": level,
                    "way_info": way,
                    "hptw_bypassed": request.bypassed,
                    "n": fields["n"],
                },
                actual=b_rec.payload("bitmap_req"),
            )
            ut_check(
                "M-BITS-NORMAL-WAY",
                expected={"way_info": way},
                actual={"way_info": b_rec.out("bitmap_req", "way_info")},
            )
            ut_check(
                "M-BITS-NORMAL-TIMING",
                expected={"b_after_d": 2, "br_after_b": 1, "r_after_br": 1},
                actual={
                    "b_after_d": b_rec.index - d_rec.index,
                    "br_after_b": br_rec.index - b_rec.index,
                    "r_after_br": r_rec.index - br_rec.index,
                },
            )
            exp = expected_response(
                cfg, request, pte, steps[-1]["m_level"], steps[-1]["af_level"]
            )
            _assert_response_fields(result.response.payload, exp)
            check_response(
                ut_check, "M-RESULT-OK-FIELDS", exp, result.response.payload
            )
        elif sample_index == 4:
            cfg = HptwConfig(
                hgatp_mode=9,
                hgatp_vmid=rng.getrandbits(16),
                hgatp_ppn=rng.getrandbits(44),
                mbmc_BME=1,
                mbmc_CMODE=0,
                mPBMTE=rng.randint(0, 1),
            )
            level = rng.randint(0, 3)
            l1, l2, l3 = _hits_for_start(rng, level, 9)
            request = HptwRequest(
                source=rng.randint(0, 3),
                id=rng.randint(0, 7),
                gvpn=rng.getrandbits(38),
                ppn=rng.getrandbits(36),
                l1Hit=l1,
                l2Hit=l2,
                l3Hit=l3,
                bypassed=rng.randint(0, 1),
            )
            pte = _make_valid_leaf(
                rng, level, cfg, ppn_high=rng.randint(1, 0xFF)
            )
            way = rng.randint(0, 15)
            env.memory.set_way(lambda _: way)
            env.bitmap.set_cf(0)
            _, steps, _, result = await run_walk(env, cfg, request, [pte])
            records = result.records
            b_rec = first_fire(records, "b_fire")
            fields = pte_fields(pte)
            ut_check(
                "M-BITS-HIGHPPN",
                expected={
                    "b_fires": 1,
                    "bmppn": fields["ppn"],
                    "r_gaf": 1,
                    "r_gpf": 0,
                },
                actual={
                    "b_fires": sum(int(rec.b_fire) for rec in records),
                    "bmppn": b_rec.out("bitmap_req", "bmppn"),
                    "r_gaf": result.response.payload["gaf"],
                    "r_gpf": result.response.payload["gpf"],
                },
            )
            exp = expected_response(
                cfg, request, pte, steps[-1]["m_level"], steps[-1]["af_level"]
            )
            assert exp["gaf"] == 1 and exp["gpf"] == 0
            check_response(
                ut_check, "M-RESULT-GAF-CAND", exp, result.response.payload
            )
        elif sample_index in (5, 6):
            cfg = HptwConfig(
                hgatp_mode=mode,
                hgatp_vmid=rng.getrandbits(16),
                hgatp_ppn=rng.getrandbits(44),
                mbmc_BME=1,
                mbmc_CMODE=0,
                mPBMTE=rng.randint(0, 1),
            )
            request = HptwRequest(
                source=rng.randint(0, 3),
                id=rng.randint(0, 7),
                gvpn=rng.getrandbits(38),
                ppn=rng.getrandbits(36),
                l1Hit=l1,
                l2Hit=l2,
                l3Hit=l3,
                bypassed=rng.randint(0, 1),
            )
            level = start_level(cfg, request)
            pte = _make_valid_leaf(rng, level, cfg) & ~(1 << 4)
            env.bitmap.set_cf(0)
            _, steps, _, result = await run_walk(env, cfg, request, [pte])
            records = result.records
            exp = expected_response(
                cfg, request, pte, steps[-1]["m_level"], steps[-1]["af_level"]
            )
            assert exp["gpf"] == 1 and exp["gaf"] == 0
            _assert_response_fields(result.response.payload, exp)
            ut_check(
                "M-BITS-NONLEAF-NO-B",
                expected={
                    "sample": f"random_pagefault_{sample_index}",
                    "max_b_valid": 0,
                    "b_fires": 0,
                    "r_gpf": 1,
                    "r_gaf": 0,
                    "r_level": exp["level"],
                    "r_ppn": exp["ppn"],
                },
                actual={
                    "sample": f"random_pagefault_{sample_index}",
                    "max_b_valid": max(
                        (rec.out("bitmap_req", "valid") or 0) for rec in records
                    ),
                    "b_fires": sum(int(rec.b_fire) for rec in records),
                    "r_gpf": result.response.payload["gpf"],
                    "r_gaf": result.response.payload["gaf"],
                    "r_level": result.response.payload["level"],
                    "r_ppn": result.response.payload["ppn"],
                },
            )
        elif sample_index == 7:
            cfg = HptwConfig(
                hgatp_mode=9,
                hgatp_vmid=rng.getrandbits(16),
                hgatp_ppn=rng.getrandbits(44),
                mbmc_BME=1,
                mbmc_CMODE=0,
                mPBMTE=rng.randint(0, 1),
            )
            level = rng.choice([1, 2, 3])
            l1, l2, l3 = _hits_for_start(rng, level, 9)
            request = HptwRequest(
                source=rng.randint(0, 3),
                id=rng.randint(0, 7),
                gvpn=rng.getrandbits(38),
                ppn=rng.getrandbits(36),
                l1Hit=l1,
                l2Hit=l2,
                l3Hit=l3,
                bypassed=rng.randint(0, 1),
            )
            pointer = make_pointer_pte(rng.getrandbits(36))
            leaf = _make_valid_leaf(rng, level - 1, cfg) & ~(1 << 4)
            env.bitmap.set_cf(0)
            _, steps, _, result = await run_walk(
                env, cfg, request, [pointer, leaf]
            )
            records = result.records
            exp = expected_response(
                cfg, request, leaf, steps[-1]["m_level"], steps[-1]["af_level"]
            )
            assert exp["gpf"] == 1 and exp["gaf"] == 0
            _assert_response_fields(result.response.payload, exp)
            ut_check(
                "M-BITS-NONLEAF-NO-B",
                expected={
                    "sample": "random_nonleaf_fault",
                    "max_b_valid": 0,
                    "b_fires": 0,
                    "r_gpf": 1,
                    "r_gaf": 0,
                    "r_level": exp["level"],
                    "r_ppn": exp["ppn"],
                },
                actual={
                    "sample": "random_nonleaf_fault",
                    "max_b_valid": max(
                        (rec.out("bitmap_req", "valid") or 0) for rec in records
                    ),
                    "b_fires": sum(int(rec.b_fire) for rec in records),
                    "r_gpf": result.response.payload["gpf"],
                    "r_gaf": result.response.payload["gaf"],
                    "r_level": result.response.payload["level"],
                    "r_ppn": result.response.payload["ppn"],
                },
            )
        else:
            disabled_name = "bme0" if sample_index == 8 else "cmode1"
            cfg = HptwConfig(
                hgatp_mode=mode,
                hgatp_vmid=rng.getrandbits(16),
                hgatp_ppn=rng.getrandbits(44),
                mbmc_BME=0 if sample_index == 8 else 1,
                mbmc_CMODE=0 if sample_index == 8 else 1,
                mPBMTE=rng.randint(0, 1),
            )
            request = HptwRequest(
                source=rng.randint(0, 3),
                id=rng.randint(0, 7),
                gvpn=rng.getrandbits(38),
                ppn=rng.getrandbits(36),
                l1Hit=l1,
                l2Hit=l2,
                l3Hit=l3,
                bypassed=rng.randint(0, 1),
            )
            level = start_level(cfg, request)
            pte = _make_valid_leaf(rng, level, cfg)
            env.bitmap.set_cf(1)
            _, steps, _, result = await run_walk(env, cfg, request, [pte])
            records = result.records
            exp = expected_response(
                cfg, request, pte, steps[-1]["m_level"], steps[-1]["af_level"]
            )
            _assert_response_fields(result.response.payload, exp)
            fields = pte_fields(pte)
            ut_check(
                "M-BITS-DISABLED-NO-B",
                expected={
                    "sample": f"random_{disabled_name}",
                    "max_b_valid": 0,
                    "b_fires": 0,
                    "br_fires": 0,
                    "r_gpf": 0,
                    "r_gaf": 0,
                    "r_ppn": fields["ppn"],
                    "r_level": exp["level"],
                    "r_id": request.id,
                    "r_tag": request.gvpn,
                },
                actual={
                    "sample": f"random_{disabled_name}",
                    "max_b_valid": max(
                        (rec.out("bitmap_req", "valid") or 0) for rec in records
                    ),
                    "b_fires": sum(int(rec.b_fire) for rec in records),
                    "br_fires": sum(int(rec.br_fire) for rec in records),
                    "r_gpf": result.response.payload["gpf"],
                    "r_gaf": result.response.payload["gaf"],
                    "r_ppn": result.response.payload["ppn"],
                    "r_level": result.response.payload["level"],
                    "r_id": result.response.payload["id"],
                    "r_tag": result.response.payload["tag"],
                },
            )
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-BITS-JUMP")
@pytest.mark.scenario("SC-RESULT-OK")
@pytest.mark.scenario("SC-RESULT-GAF")
async def test_random_jump_bitmap(uca_hptw_env, ut_check, rng):
    """Random fromSP/index8 jump fields, levels, ways, BR.cf and primed sideband."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=rng.getrandbits(16),
        hgatp_ppn=rng.getrandbits(44),
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=rng.randint(0, 1),
    )
    primed_bypassed = rng.randint(0, 1)
    prime_req = HptwRequest(
        source=rng.randint(0, 3),
        id=rng.randint(0, 7),
        gvpn=rng.getrandbits(38),
        ppn=rng.getrandbits(36),
        l1Hit=1,
        bypassed=primed_bypassed,
    )
    prime_pte = _make_valid_leaf(rng, 0, cfg)
    env.set_config(cfg)
    env.bitmap.set_cf(0)
    env.memory.set_map(
        {nonroot_address(prime_req.ppn, prime_req.gvpn, 0): prime_pte}
    )
    prime_res = await env.transact(prime_req, timeout_cycles=120)
    _assert_response_fields(
        prime_res.response.payload,
        expected_response(cfg, prime_req, prime_pte, 0, 0),
    )
    for _ in range(8):
        from_sp = rng.randint(0, 1)
        level = rng.randint(0, 3) if from_sp else 0
        hitway = rng.randint(0, 15)
        gvpn = rng.getrandbits(38)
        if from_sp:
            selected = _make_valid_leaf(rng, level, cfg)
            ptes = tuple(_make_valid_leaf(rng, level, cfg) for _ in range(8))
            pte = selected
        else:
            ptes_list = [_make_valid_leaf(rng, 0, cfg) for _ in range(8)]
            selected = ptes_list[gvpn & 7]
            ptes = tuple(ptes_list)
            pte = _make_valid_leaf(rng, 0, cfg)
        cf = rng.randint(0, 1)
        request = HptwRequest(
            source=rng.randint(0, 3),
            id=rng.randint(0, 7),
            gvpn=gvpn,
            ppn=rng.getrandbits(36),
            jump=1,
            pte=pte,
            ptes=ptes,
            hitway=hitway,
            fromSP=from_sp,
            SPlevel=level if from_sp else rng.randint(0, 3),
            bypassed=1 - primed_bypassed,
        )
        env.bitmap.set_cf(cf)
        accepted = await env.offer_request(request, timeout_cycles=30)
        response = await env.wait_response(timeout_cycles=60)
        records = records_between(env, accepted.cycle, response.cycle)
        b_rec = first_fire(records, "b_fire")
        br_rec = first_fire(records, "br_fire")
        r_rec = first_fire(records, "r_fire")
        m_fires = sum(int(rec.m_fire) for rec in records)
        selected_fields = pte_fields(selected)
        b_expected = {
            "valid": 1,
            "bmppn": selected_fields["ppn"],
            "vpn": request.gvpn,
            "level": level,
            "way_info": hitway,
            "hptw_bypassed": primed_bypassed,
            "n": selected_fields["n"],
        }
        b_actual = b_rec.payload("bitmap_req")
        if from_sp:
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
            cfg, request, selected, level, level, bitmap_failed=cf
        )
        _assert_response_fields(response.payload, exp_resp)
        ut_check(
            "M-BITS-JUMP-BR-CF",
            expected={"cf": cf, **_project(exp_resp)},
            actual={"cf": cf, **_project(response.payload)},
        )
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-RESULT-CANCEL")
async def test_random_cancel_recovery(uca_hptw_env, ut_check, rng):
    """Random cancel kinds, phases, identities and latencies with new-request isolation."""
    env = uca_hptw_env
    for index, kind in enumerate(["sfence", "satp", "vsatp", "hgatp", "priv", "reset"]):
        if kind == "reset":
            phase = rng.choice(["wait_d", "wait_b_br"])
        else:
            phase = rng.choice(["wait_d", "wait_b_br", "resp_visible"])
        old_cfg = HptwConfig(
            hgatp_mode=rng.choice([9, 8]),
            hgatp_vmid=rng.getrandbits(16),
            hgatp_ppn=rng.getrandbits(44),
            mbmc_BME=1 if phase == "wait_b_br" else 0,
            mbmc_CMODE=0,
            mPBMTE=rng.randint(0, 1),
        )
        old_req = HptwRequest(
            source=rng.randint(0, 3),
            id=rng.randint(0, 7),
            gvpn=rng.getrandbits(38),
            ppn=rng.getrandbits(36),
            l1Hit=1,
            bypassed=rng.randint(0, 1),
        )
        old_pte = _make_valid_leaf(rng, 0, old_cfg)
        old_addr = nonroot_address(old_req.ppn, old_req.gvpn, 0)
        env.set_config(old_cfg)
        env.memory.set_map({old_addr: old_pte})
        env.memory.latency = 2 if phase == "wait_d" else 1
        env.memory.req_ready = 1
        env.bitmap.latency = 2 if phase == "wait_b_br" else 1
        env.bitmap.req_ready = 1
        env.bitmap.set_cf(0)
        env.pmp.reset()
        env.set_resp_ready(0 if phase == "resp_visible" else 1)
        env.send_request(old_req)
        await env.wait_accept(timeout_cycles=20)
        reached = None
        for _ in range(60):
            rec = await env._step()
            if phase == "wait_d" and rec.m_fire:
                reached = rec
                break
            if phase == "wait_b_br" and rec.b_fire:
                reached = rec
                break
            if phase == "resp_visible" and rec.out("resp", "valid") == 1:
                reached = rec
                break
        assert reached is not None, f"{kind}/{phase}: cancel phase not reached"
        if kind == "reset":
            env._reset_level = 1
            env._stage_inputs()
            rec_cancel = await env._step()
            assert rec_cancel.reset
        else:
            flush_name = FLUSH_FOR_KIND[kind]
            env.pulse_flush(flush_name)
            rec_cancel = await env._step()
            assert rec_cancel.flush and rec_cancel.inputs["ctl"][flush_name] == 1
        if kind == "reset":
            env._reset_level = 0
            env._stage_inputs()
        rec_after = await env._step()
        rec_idle2 = await env._step()
        cancel_window = [
            rec for rec in env.history if rec_cancel.index <= rec.index <= rec_idle2.index
        ]
        old_r_fires = sum(int(rec.r_fire) for rec in cancel_window)
        cancel_probes = [
            p for p in env.coverage_probe if p[0] == "end" and p[1] == "cancel"
        ]
        last_probe = cancel_probes[-1][2] if cancel_probes else {}

        env.pmp.reset()
        env.memory.latency = 1
        env.bitmap.latency = 1
        env.memory.req_ready = 1
        env.bitmap.req_ready = 1
        env.bitmap.set_cf(0)
        env.set_resp_ready(1)
        new_cfg = HptwConfig(
            hgatp_mode=rng.choice([9, 8]),
            hgatp_vmid=rng.getrandbits(16),
            hgatp_ppn=rng.getrandbits(44),
            mbmc_BME=0,
            mbmc_CMODE=0,
            mPBMTE=0,
        )
        new_id = (old_req.id + rng.randint(1, 7)) % 8
        new_source = (old_req.source + rng.randint(1, 3)) % 4
        new_gvpn = rng.getrandbits(38)
        while new_gvpn == old_req.gvpn:
            new_gvpn = rng.getrandbits(38)
        new_req = HptwRequest(
            source=new_source,
            id=new_id,
            gvpn=new_gvpn,
            ppn=rng.getrandbits(36),
            l1Hit=1,
        )
        new_pte = _make_valid_leaf(rng, 0, new_cfg)
        new_addr = nonroot_address(new_req.ppn, new_req.gvpn, 0)
        env.set_config(new_cfg)
        env.memory.set_map({new_addr: new_pte})
        new_accepted = await env.offer_request(new_req, timeout_cycles=20)
        new_response = await env.wait_response(timeout_cycles=60)
        new_records = records_between(env, new_accepted.cycle, new_response.cycle)
        new_m = [rec for rec in new_records if rec.m_fire]
        new_exp = expected_response(new_cfg, new_req, new_pte, 0, 0)
        _assert_response_fields(new_response.payload, new_exp)
        assert len(new_m) == 1
        new_m_addr = new_m[0].out("mem_req", "addr")
        new_refill_source = new_m[0].out("refill", "source")
        new_r_fires = sum(int(rec.r_fire) for rec in new_records)
        case_name = f"random_{kind}_{phase}"

        if kind == "reset":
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
            ut_check(
                f"M-RESULT-FLUSH-{FLUSH_MATRIX_KEY[kind]}",
                expected={
                    "case": case_name,
                    "cancel_kind": kind,
                    "cancel_phase": phase,
                    "old_r_fires": 0,
                    "post_cancel_q_ready": 1,
                    "post_cancel_m_valid": 0,
                    "post_cancel_b_valid": 0,
                    "post_cancel_r_valid": 0,
                    "post_cancel_br_ready": 0,
                    "new_r_fires": 1,
                    "new_r_id": new_req.id,
                    "new_r_tag": new_req.gvpn,
                    "new_r_ppn": new_exp["ppn"],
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
                    "post_cancel_br_ready": rec_after.out("bitmap_resp_ready", "ready")
                    or 0,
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
                "cancel_kind": kind,
                "old_r_fires": 0,
                "new_m_fires": 1,
                "new_m_addr": new_addr,
                "new_refill_source": new_req.source,
                "new_r_fires": 1,
                "new_r_id": new_req.id,
                "new_r_tag": new_req.gvpn,
                "new_r_ppn": new_exp["ppn"],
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
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-ADDR-PMP")
@pytest.mark.scenario("SC-RESULT-GAF")
async def test_random_pmp_deny_and_control(uca_hptw_env, ut_check, rng):
    """Random PMP deny type/address/mode with allowed control walk."""
    env = uca_hptw_env
    for index in range(5):
        mode = 9 if index % 2 == 0 else rng.choice([8, 0, 15])
        max_start = 3 if mode == 9 else 2
        start_choice = rng.randint(0, max_start)
        l1, l2, l3 = _hits_for_start(rng, start_choice, mode)
        cfg = HptwConfig(
            hgatp_mode=mode,
            hgatp_vmid=rng.getrandbits(16),
            hgatp_ppn=rng.getrandbits(44),
            mbmc_BME=0,
            mbmc_CMODE=0,
            mPBMTE=rng.randint(0, 1),
        )
        request = HptwRequest(
            source=rng.randint(0, 3),
            id=rng.randint(0, 7),
            gvpn=rng.getrandbits(38),
            ppn=rng.getrandbits(36),
            l1Hit=l1,
            l2Hit=l2,
            l3Hit=l3,
            bypassed=rng.randint(0, 1),
        )
        start = start_level(cfg, request)
        assert start == start_choice
        first_addr = walk_address(cfg, request, start, start, 0)
        deny_mmio = rng.random() < 0.5
        env.set_config(cfg)
        env.pmp.reset()
        if deny_mmio:
            env.pmp.deny_mmio(first_addr, first_addr)
        else:
            env.pmp.deny_load(first_addr, first_addr)
        result = await env.transact(request, timeout_cycles=80)
        records = result.records
        pmp_rec = next(rec for rec in records if rec.pmp_addr == first_addr)
        m_fires = sum(int(rec.m_fire) for rec in records)
        exp_gaf = expected_gaf_response(cfg, request, start)
        _assert_response_fields(result.response.payload, exp_gaf)
        if deny_mmio:
            ut_check(
                "M-ADDR-PMP-MMIO",
                expected={
                    "m_fires": 0,
                    "pmp_addr": first_addr,
                    "pmp_resp_mmio": 1,
                },
                actual={
                    "m_fires": m_fires,
                    "pmp_addr": pmp_rec.pmp_addr,
                    "pmp_resp_mmio": pmp_rec.inputs["pmp"]["resp_mmio"],
                },
            )
        else:
            ut_check(
                "M-ADDR-PMP-LD",
                expected={"m_fires": 0, "pmp_addr": first_addr, "pmp_resp_ld": 1},
                actual={
                    "m_fires": m_fires,
                    "pmp_addr": pmp_rec.pmp_addr,
                    "pmp_resp_ld": pmp_rec.inputs["pmp"]["resp_ld"],
                },
            )
        check_response(
            ut_check, "M-RESULT-GAF-PROT", exp_gaf, result.response.payload
        )
        env.pmp.reset()
        ptes = _unique_chain(
            rng,
            cfg,
            request,
            final_factory=lambda level, cfg=cfg: _make_valid_leaf(rng, level, cfg),
        )
        _, steps2, _, ctrl = await run_walk(env, cfg, request, ptes)
        final2 = steps2[-1]
        exp_ctrl = expected_response(
            cfg, request, ptes[-1], final2["m_level"], final2["af_level"]
        )
        _assert_response_fields(ctrl.response.payload, exp_ctrl)
        assert sum(int(rec.m_fire) for rec in ctrl.records) == len(steps2)
    await env.finish()
