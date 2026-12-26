"""Basic transaction-API functional tests on the real HPTW DUT.

Expected values are derived from HPTW/component_spec.md rules (P-WALK address
and start layer, P-RETURN field/fault encoding, P-BITMAP request fields) and
hand-computed inputs, never from the DUT output or RTL internal state.
"""

import pytest

from suites.memblock.mmu.testbenches.hptw.checker import (
    MINIMAL_LEGAL_CFG,
    MINIMAL_LEGAL_EXPECTED_RESPONSE,
    MINIMAL_LEGAL_LEAF_PTE,
    MINIMAL_LEGAL_READ_ADDR,
    MINIMAL_LEGAL_REQUEST,
    check_response,
    check_response_widths,
)
from suites.memblock.mmu.testbenches.hptw.transactions import HptwConfig, HptwRequest

PPN_MASK = (1 << 36) - 1
ADDR_MASK = (1 << 48) - 1


def mode9_root_address(cfg: HptwConfig, gvpn: int) -> int:
    """Root read address for mode 9: ppn[35:0]<<12 OR G[49:39]<<3."""
    root_ppn = cfg.hgatp_ppn & PPN_MASK
    g_high = (gvpn >> 27) & 0x7FF
    return ((root_ppn << 12) | (g_high << 3)) & ADDR_MASK


def non9_root_address(cfg: HptwConfig, gvpn: int) -> int:
    """Root read address for non-mode-9: ppn[35:0]<<12 OR G[40:30]<<3."""
    root_ppn = cfg.hgatp_ppn & PPN_MASK
    g_high = (gvpn >> 18) & 0x7FF
    return ((root_ppn << 12) | (g_high << 3)) & ADDR_MASK


def nonroot_address(base_ppn: int, gvpn: int, level: int) -> int:
    """Non-root read address: base_ppn[35:0] and G nine-bit slice at level."""
    index = (gvpn >> (9 * level)) & 0x1FF
    return (((base_ppn & PPN_MASK) << 12) | (index << 3)) & ADDR_MASK


def make_leaf_pte(ppn: int, perm_bits: int) -> int:
    return ((ppn & PPN_MASK) << 10) | perm_bits


def expected_success_response(cfg, request, leaf_ppn, level, *, n=0, pbmt=0):
    return {
        "tag": request.gvpn,
        "vmid": cfg.hgatp_vmid & 0x3FFF,
        "n": n,
        "pbmt": pbmt,
        "ppn": leaf_ppn & ((1 << 38) - 1),
        "perm_d": 1,
        "perm_a": 1,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 1,
        "level": level,
        "gpf": 0,
        "gaf": 0,
        "id": request.id,
    }


def expected_gaf_response(cfg, request, level):
    return {
        "tag": request.gvpn,
        "vmid": cfg.hgatp_vmid & 0x3FFF,
        "n": 0,
        "pbmt": 0,
        "ppn": 0,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 0,
        "level": level,
        "gpf": 0,
        "gaf": 1,
        "id": request.id,
    }


def expected_gpf_response(cfg, request, leaf_ppn, level):
    return {
        "tag": request.gvpn,
        "vmid": cfg.hgatp_vmid & 0x3FFF,
        "n": 0,
        "pbmt": 0,
        "ppn": leaf_ppn & ((1 << 38) - 1),
        "perm_d": 1,
        "perm_a": 1,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 1,
        "level": level,
        "gpf": 1,
        "gaf": 0,
        "id": request.id,
    }


def records_between(env, accepted_cycle, last_cycle):
    return [rec for rec in env.history if accepted_cycle <= rec.index <= last_cycle]


def first_fire(records, attr):
    for rec in records:
        if getattr(rec, attr):
            return rec
    raise AssertionError(f"no record fired {attr}")


@pytest.mark.api
@pytest.mark.scenario("SC-ENV-NORMAL")
@pytest.mark.scenario("SC-RESULT-OK")
@pytest.mark.scenario("SC-ADDR-MODE9")
async def test_api_minimal_normal_transaction(uca_hptw_env, ut_check):
    """Minimal single-level leaf: offer, accept, M/D/R handshakes, compare, finish."""
    env = uca_hptw_env
    env.set_config(MINIMAL_LEGAL_CFG)
    env.memory.set_map({MINIMAL_LEGAL_READ_ADDR: MINIMAL_LEGAL_LEAF_PTE})

    history_before = len(env.history)
    env.send_request(MINIMAL_LEGAL_REQUEST)
    assert len(env.history) == history_before

    accepted = await env.wait_accept(timeout_cycles=30)
    response = await env.wait_response(timeout_cycles=60)
    records = records_between(env, accepted.cycle, response.cycle)
    accept_rec = next(rec for rec in records if rec.index == accepted.cycle)
    next_rec = next(rec for rec in records if rec.index == accepted.cycle + 1)

    ut_check(
        "M-ENV-ACCEPT",
        expected={"q_ready_at_accept": 1, "q_accept": 1, "q_ready_next": 0},
        actual={
            "q_ready_at_accept": accept_rec.observation.int("req_ready", "ready"),
            "q_accept": int(accept_rec.q_accept),
            "q_ready_next": next_rec.observation.int("req_ready", "ready"),
        },
    )

    m_rec = first_fire(records, "m_fire")
    ut_check(
        "M-ADDR-MODE9-WALK",
        expected={
            "m_addr": MINIMAL_LEGAL_READ_ADDR,
            "refill_vpn": MINIMAL_LEGAL_REQUEST.gvpn,
            "refill_source": MINIMAL_LEGAL_REQUEST.source,
            "refill_level": 0,
        },
        actual={
            "m_addr": m_rec.out("mem_req", "addr"),
            "refill_vpn": m_rec.out("refill", "vpn"),
            "refill_source": m_rec.out("refill", "source"),
            "refill_level": m_rec.out("refill", "level"),
        },
    )

    ut_check(
        "M-ENV-HANDSHAKE",
        expected={"m": 1, "b": 0, "br": 0, "r": 1},
        actual={
            "m": sum(rec.m_fire for rec in records),
            "b": sum(rec.b_fire for rec in records),
            "br": sum(rec.br_fire for rec in records),
            "r": sum(rec.r_fire for rec in records),
        },
    )

    check_response(
        ut_check,
        "M-RESULT-OK-FIELDS",
        MINIMAL_LEGAL_EXPECTED_RESPONSE,
        response.payload,
    )
    check_response_widths(None, "api-response-widths", response.sampled_widths)

    d_rec = next(rec for rec in records if rec.d_valid and rec.index > m_rec.index)
    resp_rec = first_fire(records, "r_fire")
    ut_check(
        "M-RESULT-OK-TIMING",
        expected={"d_to_r": 1, "b_fires": 0},
        actual={"d_to_r": resp_rec.index - d_rec.index, "b_fires": sum(rec.b_fire for rec in records)},
    )

    await env.finish(observe_cycles=1)
    after_rec = env.history[-1]
    ut_check(
        "M-ENV-RELEASE",
        expected={"r_fire": 1, "q_ready_after": 1},
        actual={
            "r_fire": int(resp_rec.r_fire),
            "q_ready_after": after_rec.observation.int("req_ready", "ready"),
        },
    )


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-MODE9")
@pytest.mark.scenario("SC-RESULT-OK")
async def test_api_mode9_root_address(uca_hptw_env, ut_check):
    """Mode 9 no-hit starts at level 3 and emits the root address with G[49:39]."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x1ABC,
        hgatp_ppn=0x123456789AB,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=2,
        id=6,
        gvpn=(0x155 << 27) | 0x2A5,
        ppn=0x55,
        l1Hit=0,
        l2Hit=0,
        l3Hit=0,
    )
    root_addr = mode9_root_address(cfg, request.gvpn)
    leaf_ppn = 0x20000000
    env.set_config(cfg)
    env.memory.set_map({root_addr: make_leaf_pte(leaf_ppn, 0xD3)})

    result = await env.transact(request, timeout_cycles=80)
    records = result.records
    m_rec = first_fire(records, "m_fire")

    ut_check(
        "M-ADDR-MODE9-ROOT",
        expected={"m_addr": root_addr, "pmp_addr": root_addr},
        actual={
            "m_addr": m_rec.out("mem_req", "addr"),
            "pmp_addr": m_rec.out("pmp_req", "addr"),
        },
    )
    ut_check(
        "M-ADDR-MODE9-START",
        expected={"refill_level": 3, "r_level": 3},
        actual={
            "refill_level": m_rec.out("refill", "level"),
            "r_level": result.response.payload["level"],
        },
    )
    check_response(
        ut_check,
        "M-RESULT-OK-FIELDS",
        expected_success_response(cfg, request, leaf_ppn, 3),
        result.response.payload,
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-MODE9")
@pytest.mark.scenario("SC-RESULT-OK")
async def test_api_mode9_hit_start_level(uca_hptw_env, ut_check):
    """Mode 9 with l2Hit/l3Hit selects start level 1 and base from stored ppn."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x0123,
        hgatp_ppn=0x20,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=0,
        id=1,
        gvpn=(0x0A5 << 9) | 0x0F,
        ppn=0xABCDE,
        l1Hit=0,
        l2Hit=1,
        l3Hit=1,
    )
    addr = nonroot_address(request.ppn, request.gvpn, 1)
    leaf_ppn = 0x400
    env.set_config(cfg)
    env.memory.set_map({addr: make_leaf_pte(leaf_ppn, 0xD3)})

    result = await env.transact(request, timeout_cycles=80)
    records = result.records
    m_rec = first_fire(records, "m_fire")

    ut_check(
        "M-ADDR-MODE9-START",
        expected={"start_level": 1, "first_m_addr": addr},
        actual={
            "start_level": m_rec.out("refill", "level"),
            "first_m_addr": m_rec.out("mem_req", "addr"),
        },
    )
    ut_check(
        "M-ADDR-MODE9-WALK",
        expected={
            "m_addr": addr,
            "refill_vpn": request.gvpn,
            "refill_source": request.source,
            "refill_level": 1,
        },
        actual={
            "m_addr": m_rec.out("mem_req", "addr"),
            "refill_vpn": m_rec.out("refill", "vpn"),
            "refill_source": m_rec.out("refill", "source"),
            "refill_level": m_rec.out("refill", "level"),
        },
    )
    check_response(
        ut_check,
        "M-RESULT-OK-FIELDS",
        expected_success_response(cfg, request, leaf_ppn, 1),
        result.response.payload,
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-NON9")
@pytest.mark.scenario("SC-RESULT-OK")
async def test_api_non9_root_address(uca_hptw_env, ut_check):
    """Non-mode-9 ignores l3Hit, starts at level 2 and emits the root address."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=8,
        hgatp_vmid=0x2ABC,
        hgatp_ppn=0x123456789AB,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=3,
        id=7,
        gvpn=(0x155 << 18) | 0x2A5,
        ppn=0x10,
        l1Hit=0,
        l2Hit=0,
        l3Hit=1,
    )
    root_addr = non9_root_address(cfg, request.gvpn)
    leaf_ppn = 0x40000
    env.set_config(cfg)
    env.memory.set_map({root_addr: make_leaf_pte(leaf_ppn, 0xD3)})

    result = await env.transact(request, timeout_cycles=80)
    records = result.records
    m_rec = first_fire(records, "m_fire")

    ut_check(
        "M-ADDR-NON9-ROOT",
        expected={"m_addr": root_addr, "refill_level": 2},
        actual={
            "m_addr": m_rec.out("mem_req", "addr"),
            "refill_level": m_rec.out("refill", "level"),
        },
    )
    ut_check(
        "M-ADDR-NON9-START",
        expected={"start_level": 2},
        actual={"start_level": m_rec.out("refill", "level")},
    )
    check_response(
        ut_check,
        "M-RESULT-OK-FIELDS",
        expected_success_response(cfg, request, leaf_ppn, 2),
        result.response.payload,
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ADDR-PMP")
@pytest.mark.scenario("SC-RESULT-GAF")
async def test_api_pmp_ld_deny_reports_gaf(uca_hptw_env, ut_check):
    """PMP read deny blocks the M read and reports a protection access fault."""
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
    env.pmp.deny_load(root_addr, root_addr)

    result = await env.transact(request, timeout_cycles=80)
    records = result.records
    pmp_rec = next(rec for rec in records if rec.pmp_addr == root_addr)

    ut_check(
        "M-ADDR-PMP-LD",
        expected={"m_fires": 0, "pmp_addr": root_addr, "pmp_resp_ld": 1},
        actual={
            "m_fires": sum(rec.m_fire for rec in records),
            "pmp_addr": pmp_rec.pmp_addr,
            "pmp_resp_ld": pmp_rec.inputs["pmp"]["resp_ld"],
        },
    )
    check_response(
        ut_check,
        "M-RESULT-GAF-PROT",
        expected_gaf_response(cfg, request, 3),
        result.response.payload,
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-RESULT-GPF")
async def test_api_page_fault_preserves_response_fields(uca_hptw_env, ut_check):
    """Missing U bit on an otherwise valid leaf reports GPF and keeps fields."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x0AAA,
        hgatp_ppn=0x10,
        mbmc_BME=0,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=1,
        id=4,
        gvpn=0x1FEDCBA98,
        ppn=0xABCDE,
        l1Hit=1,
    )
    addr = nonroot_address(request.ppn, request.gvpn, 0)
    leaf_ppn = 0x1234
    fault_pte = make_leaf_pte(leaf_ppn, 0xC3)
    env.set_config(cfg)
    env.memory.set_map({addr: fault_pte})

    result = await env.transact(request, timeout_cycles=80)
    check_response(
        ut_check,
        "M-RESULT-GPF-ENC",
        expected_gpf_response(cfg, request, leaf_ppn, 0),
        result.response.payload,
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-BITS-NORMAL")
@pytest.mark.scenario("SC-RESULT-OK")
async def test_api_bitmap_normal_leaf(uca_hptw_env, ut_check):
    """Bitmap-enabled valid leaf issues B with way/level fields then returns R."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=2,
        id=4,
        gvpn=0x1ABCDEF01,
        ppn=0xABCDE,
        l1Hit=1,
        bypassed=1,
    )
    addr = nonroot_address(request.ppn, request.gvpn, 0)
    leaf_ppn = 0x1234
    env.set_config(cfg)
    env.memory.set_map({addr: make_leaf_pte(leaf_ppn, 0xD3)})
    env.memory.set_way(lambda _: 0xA)

    result = await env.transact(request, timeout_cycles=100)
    records = result.records
    m_rec = first_fire(records, "m_fire")
    d_rec = next(rec for rec in records if rec.d_valid and rec.index > m_rec.index)
    b_rec = first_fire(records, "b_fire")
    br_rec = first_fire(records, "br_fire")
    resp_rec = first_fire(records, "r_fire")

    ut_check(
        "M-BITS-NORMAL-FIELDS",
        expected={
            "valid": 1,
            "bmppn": leaf_ppn,
            "vpn": request.gvpn,
            "level": 0,
            "way_info": 0xA,
            "hptw_bypassed": request.bypassed,
            "n": 0,
        },
        actual=b_rec.payload("bitmap_req"),
    )
    ut_check(
        "M-BITS-NORMAL-WAY",
        expected={"way_info": 0xA},
        actual={"way_info": b_rec.out("bitmap_req", "way_info")},
    )
    ut_check(
        "M-BITS-NORMAL-TIMING",
        expected={"b_after_d": 2, "br_after_b": 1, "r_after_br": 1},
        actual={
            "b_after_d": b_rec.index - d_rec.index,
            "br_after_b": br_rec.index - b_rec.index,
            "r_after_br": resp_rec.index - br_rec.index,
        },
    )
    check_response(
        ut_check,
        "M-RESULT-OK-FIELDS",
        expected_success_response(cfg, request, leaf_ppn, 0),
        result.response.payload,
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-BITS-NORMAL")
@pytest.mark.scenario("SC-RESULT-GAF")
async def test_api_high_ppn_leaf_issues_b_and_reports_candidate_gaf(uca_hptw_env, ut_check):
    """High PPN still issues B and produces a candidate access fault at R."""
    env = uca_hptw_env
    cfg = HptwConfig(
        hgatp_mode=9,
        hgatp_vmid=0x2222,
        hgatp_ppn=0x10,
        mbmc_BME=1,
        mbmc_CMODE=0,
        mPBMTE=0,
    )
    request = HptwRequest(
        source=3,
        id=6,
        gvpn=0x1ABCDEF02,
        ppn=0x12345,
        l1Hit=1,
        bypassed=0,
    )
    addr = nonroot_address(request.ppn, request.gvpn, 0)
    leaf_ppn = 0x4321
    high_pte = (1 << 46) | make_leaf_pte(leaf_ppn, 0xD3)
    env.set_config(cfg)
    env.memory.set_map({addr: high_pte})
    env.memory.set_way(lambda _: 0x3)
    env.bitmap.set_cf(0)

    result = await env.transact(request, timeout_cycles=100)
    records = result.records
    b_rec = first_fire(records, "b_fire")

    ut_check(
        "M-BITS-HIGHPPN",
        expected={"b_fires": 1, "bmppn": leaf_ppn, "r_gaf": 1, "r_gpf": 0},
        actual={
            "b_fires": sum(rec.b_fire for rec in records),
            "bmppn": b_rec.out("bitmap_req", "bmppn"),
            "r_gaf": result.response.payload["gaf"],
            "r_gpf": result.response.payload["gpf"],
        },
    )
    check_response(
        ut_check,
        "M-RESULT-GAF-CAND",
        expected_gaf_response(cfg, request, 0),
        result.response.payload,
    )
    await env.finish()
