"""Constrained-random TLB_2 scenarios on the real native DUT.

Each node draws a reproducible stream from the task seed reported by the
registered fixture and drives legal TLB_2 transactions.  Expected values come
only from the confirmed P-PIPE / P-LOOKUP / P-WALK rules in
``docs/spec/design/TLB_2.md`` and ``docs/spec/verification/TLB_2.md``.
"""

import random

import pytest

from suites.memblock.mmu.testbenches.dtlb_store.tests.tlb2_helpers import (
    EMPTY_EXPECTED,
    MASK36,
    MASK38,
    MASK44,
    MASK48,
    MASK50,
    MASK64,
    effective_va,
    empty_actual,
    exc_sel,
    make_return,
    per_config,
    query,
    s1_gpa,
    s1_leaf_paddr,
)

MASK51 = (1 << 51) - 1
EXC_KEYS = ("gpf_ld", "gpf_st", "pf_ld", "pf_st", "af_ld", "af_st")


def _rng(request, tag):
    seed = request.config.getoption("toffee_ut_seed")
    return random.Random(seed * 100003 + tag)


def _pmp_expected(prefetch, hyperinst, dmode, spvp):
    return dmode if (prefetch or not hyperinst) else spvp


def _exc_expected(**overrides):
    out = {key: 0 for key in EXC_KEYS}
    out.update(overrides)
    return out


def _leaf_paddr(gvpn, vaddr, level=0):
    ppn = gvpn & MASK36
    if level:
        low_mask = (1 << (9 * level)) - 1
        ppn = (ppn & ~low_mask) | ((vaddr >> 12) & low_mask)
    return ((ppn << 12) | (vaddr & 0xFFF)) & MASK48


def _record(store, matrix_id, expected, actual):
    if set(expected) != set(actual):
        raise AssertionError(
            f"{matrix_id} expected/actual keys differ: "
            f"{sorted(expected)} vs {sorted(actual)}")
    bucket = store.setdefault(matrix_id, {"expected": [], "actual": []})
    index = len(bucket["expected"])
    bucket["expected"].append({"record": index, **expected})
    bucket["actual"].append({"record": index, **actual})


def _flush_checks(env, store):
    for matrix_id in sorted(store):
        bucket = store[matrix_id]
        env.check(
            matrix_id,
            expected={"records": bucket["expected"]},
            actual={"records": bucket["actual"]},
        )


def _rand_page(rng, avoid=()):
    while True:
        vpn = (rng.randrange(1, 1 << 23) << 3) | 7
        v = (vpn << 12) | rng.randrange(0x1000)
        if all((v >> 12) != (o >> 12) for o in avoid):
            return v


def _walk_actual(resp, lane=0):
    w = resp[f"walk{lane}"]
    return {
        "miss": resp[f"reply{lane}"]["miss"],
        "walk_valid": w["valid"],
        "walk_vpn": w["vpn"],
        "walk_s2xlate": w["s2xlate"],
        "walk_get_gpa": w["get_gpa"],
        "walk_from_hw_prefetch": w["from_hw_prefetch"],
    }


def _walk_expected(valid=True, vpn=0, s2xlate=0, get_gpa=0,
                   prefetch=0, miss=1):
    return {
        "miss": miss,
        "walk_valid": int(valid),
        "walk_vpn": vpn,
        "walk_s2xlate": s2xlate,
        "walk_get_gpa": get_gpa,
        "walk_from_hw_prefetch": prefetch,
    }


@pytest.mark.random
@pytest.mark.scenario("SC-PIPE-INPUT")
@pytest.mark.asyncio
async def test_random_pipe_input_legal_combinations(uca_dtlb_store_env, ut_check, request):
    """Legal lane, command and access-class combinations align per lane."""
    env = uca_dtlb_store_env
    rng = _rng(request, 1)
    cfg = per_config(priv_dmode=rng.randrange(3), priv_spvp=rng.randrange(2))
    await env.reset(config=cfg)
    expected = []
    actual = []
    for _ in range(32):
        lanes = []
        for lane in (0, 1):
            if rng.random() < 0.65:
                lanes.append(query(
                    rng.getrandbits(50),
                    cmd=rng.choice((0, 1, 2, 3)),
                    fullva=rng.getrandbits(64),
                    checkfullva=0,
                    hyperinst=rng.randrange(2),
                    from_hw_prefetch=rng.randrange(2),
                    kill=rng.randrange(2),
                    rob_idx_flag=rng.randrange(2),
                    rob_idx_value=rng.randrange(256),
                    rob_idx_is_former=rng.randrange(2),
                ))
            else:
                lanes.append(None)
        resp = await env.cycle(config=cfg, query0=lanes[0], query1=lanes[1])
        e = {"cycle": resp.cycle_index}
        a = {"cycle": resp.cycle_index}
        for lane in (0, 1):
            qp = lanes[lane]
            r = resp[f"reply{lane}"]
            p = resp[f"protect{lane}"]
            if qp is None:
                e[f"lane{lane}_reply_valid"] = 0
                e[f"lane{lane}_protect_valid"] = 0
                e[f"lane{lane}_paddr"] = None
                e[f"lane{lane}_protect_addr"] = None
                e[f"lane{lane}_cmd"] = None
                e[f"lane{lane}_pmp"] = None
            else:
                e[f"lane{lane}_reply_valid"] = 1
                e[f"lane{lane}_protect_valid"] = 1
                e[f"lane{lane}_paddr"] = qp["vaddr"] & MASK48
                e[f"lane{lane}_protect_addr"] = qp["vaddr"] & MASK48
                e[f"lane{lane}_cmd"] = qp["cmd"]
                e[f"lane{lane}_pmp"] = _pmp_expected(
                    qp["from_hw_prefetch"], qp["hyperinst"],
                    cfg["priv_dmode"], cfg["priv_spvp"])
            a[f"lane{lane}_reply_valid"] = r["valid"]
            a[f"lane{lane}_protect_valid"] = p["valid"]
            a[f"lane{lane}_paddr"] = r["paddr_0"] if r["valid"] else None
            a[f"lane{lane}_protect_addr"] = p["addr"] if p["valid"] else None
            a[f"lane{lane}_cmd"] = p["cmd"] if r["valid"] else None
            a[f"lane{lane}_pmp"] = p["pmp_mode"] if r["valid"] else None
        expected.append(e)
        actual.append(a)
    env.check("M-INPUT-LEGAL", expected={"cycles": expected},
              actual={"cycles": actual})
    env.finish(ut_check=ut_check, matrix_id="M-INPUT-LEGAL")


@pytest.mark.random
@pytest.mark.scenario("SC-PIPE-ALIGN")
@pytest.mark.asyncio
async def test_random_pipe_align_and_pmpmode(uca_dtlb_store_env, ut_check, request):
    """Random lane/access-class/kill cycles align Reply and Protect next edge."""
    env = uca_dtlb_store_env
    rng = _rng(request, 2)
    dmode, spvp = rng.randrange(3), rng.randrange(2)
    cfg = per_config(priv_dmode=dmode, priv_spvp=spvp)
    await env.reset(config=cfg)
    store = {}
    for idx in range(32):
        lanes = []
        for lane in (0, 1):
            if rng.random() < 0.7:
                kill = (1 if (idx % 3 == 0 and lane == idx % 2)
                        else rng.randrange(2))
                lanes.append(query(
                    rng.getrandbits(50),
                    cmd=rng.randrange(4),
                    fullva=rng.getrandbits(64),
                    checkfullva=0,
                    hyperinst=(idx + lane) % 2,
                    from_hw_prefetch=((idx // 2) + lane) % 2,
                    kill=kill,
                ))
            else:
                lanes.append(None)
        resp = await env.cycle(config=cfg, query0=lanes[0], query1=lanes[1])
        e_valid = {"cycle": resp.cycle_index}
        a_valid = {"cycle": resp.cycle_index}
        e_pmp = {"cycle": resp.cycle_index}
        a_pmp = {"cycle": resp.cycle_index}
        e_empty = {"cycle": resp.cycle_index, "walk0_valid": 0,
                   "walk1_valid": 0}
        a_empty = {"cycle": resp.cycle_index,
                   "walk0_valid": resp["walk0"]["valid"],
                   "walk1_valid": resp["walk1"]["valid"]}
        kill_case = False
        for lane in (0, 1):
            qp = lanes[lane]
            r = resp[f"reply{lane}"]
            p = resp[f"protect{lane}"]
            if qp is None:
                e_valid[f"lane{lane}_reply_valid"] = 0
                e_valid[f"lane{lane}_protect_valid"] = 0
                e_valid[f"lane{lane}_paddr"] = None
                e_valid[f"lane{lane}_protect_addr"] = None
                e_valid[f"lane{lane}_cmd"] = None
                e_pmp[f"lane{lane}"] = None
                e_empty[f"lane{lane}_reply_valid"] = 0
                e_empty[f"lane{lane}_protect_valid"] = 0
                a_empty[f"lane{lane}_reply_valid"] = r["valid"]
                a_empty[f"lane{lane}_protect_valid"] = p["valid"]
            else:
                kill_case = kill_case or bool(qp["kill"])
                e_valid[f"lane{lane}_reply_valid"] = 1
                e_valid[f"lane{lane}_protect_valid"] = 1
                e_valid[f"lane{lane}_paddr"] = qp["vaddr"] & MASK48
                e_valid[f"lane{lane}_protect_addr"] = qp["vaddr"] & MASK48
                e_valid[f"lane{lane}_cmd"] = qp["cmd"]
                e_pmp[f"lane{lane}"] = _pmp_expected(
                    qp["from_hw_prefetch"], qp["hyperinst"], dmode, spvp)
            a_valid[f"lane{lane}_reply_valid"] = r["valid"]
            a_valid[f"lane{lane}_protect_valid"] = p["valid"]
            a_valid[f"lane{lane}_paddr"] = r["paddr_0"] if r["valid"] else None
            a_valid[f"lane{lane}_protect_addr"] = (
                p["addr"] if p["valid"] else None)
            a_valid[f"lane{lane}_cmd"] = p["cmd"] if r["valid"] else None
            a_pmp[f"lane{lane}"] = p["pmp_mode"] if r["valid"] else None
        _record(store, "M-PIPE-ALIGN-VALID", e_valid, a_valid)
        _record(store, "M-PIPE-ALIGN-PMPMODE", e_pmp, a_pmp)
        _record(store, "M-PIPE-ALIGN-EMPTY", e_empty, a_empty)
        if kill_case:
            e_kill = {"cycle": resp.cycle_index}
            a_kill = {"cycle": resp.cycle_index}
            for lane in (0, 1):
                active = 1 if lanes[lane] is not None else 0
                e_kill[f"reply{lane}_valid"] = active
                e_kill[f"protect{lane}_valid"] = active
                a_kill[f"reply{lane}_valid"] = resp[f"reply{lane}"]["valid"]
                a_kill[f"protect{lane}_valid"] = (
                    resp[f"protect{lane}"]["valid"])
            _record(store, "M-PIPE-ALIGN-KILL", e_kill, a_kill)
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-PIPE-ALIGN-VALID")


@pytest.mark.random
@pytest.mark.scenario("SC-RESET")
@pytest.mark.asyncio
async def test_random_reset_inflight_and_idle(uca_dtlb_store_env, ut_check, request):
    """Random histories observe immediate reset clearing and warmup recovery."""
    env = uca_dtlb_store_env
    rng = _rng(request, 3)
    cfg = per_config(priv_dmode=rng.randrange(3), priv_spvp=rng.randrange(2))
    store = {}
    for _ in range(8):
        await env.reset(config=cfg, hold_cycles=rng.randint(2, 4),
                        warmup_cycles=2)
        for _ in range(rng.randint(0, 3)):
            q0 = (query(rng.getrandbits(50), cmd=rng.randrange(4),
                        fullva=rng.getrandbits(64))
                  if rng.random() < 0.7 else None)
            q1 = (query(rng.getrandbits(50), cmd=rng.randrange(4),
                        fullva=rng.getrandbits(64))
                  if rng.random() < 0.5 else None)
            await env.cycle(config=cfg, query0=q0, query1=q1)
        probe = await env.probe_async_reset(config=cfg)
        _record(store, "M-RESET-INFLIGHT", EMPTY_EXPECTED,
                empty_actual(probe))
        warm = await env.reset(config=cfg, hold_cycles=rng.randint(2, 4),
                               warmup_cycles=2)
        _record(store, "M-RESET-WARMUP", EMPTY_EXPECTED, empty_actual(warm))
        v = rng.getrandbits(50)
        first = await env.cycle(
            config=cfg, query0=query(v, cmd=0, fullva=rng.getrandbits(64)))
        _record(
            store, "M-RESET-WARMUP",
            {"reply0_valid": 1, "reply0_paddr": v & MASK48,
             "protect0_valid": 1, "protect0_addr": v & MASK48,
             "reply1_valid": 0, "protect1_valid": 0,
             "walk0_valid": 0, "walk1_valid": 0},
            {"reply0_valid": first["reply0"]["valid"],
             "reply0_paddr": first["reply0"]["paddr_0"],
             "protect0_valid": first["protect0"]["valid"],
             "protect0_addr": first["protect0"]["addr"],
             "reply1_valid": first["reply1"]["valid"],
             "protect1_valid": first["protect1"]["valid"],
             "walk0_valid": first["walk0"]["valid"],
             "walk1_valid": first["walk1"]["valid"]},
        )
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-RESET-WARMUP")


@pytest.mark.random
@pytest.mark.scenario("SC-PERF")
@pytest.mark.asyncio
async def test_random_perf_sequence_delay(uca_dtlb_store_env, ut_check, request):
    """Random multi-cycle windows check two-cycle delayed Events counts."""
    env = uca_dtlb_store_env
    rng = _rng(request, 4)
    store = {}
    minimal_cfg = per_config(satp_mode=8,
                             satp_asid=rng.randrange(1, 65536))
    await env.reset(config=minimal_cfg)
    start = env.cycle_index + 1
    minimal_plan = [
        query(0x12000, cmd=0, fullva=0x12000),
        query(0x12000, cmd=0, fullva=0x12000, kill=1),
        None,
        None,
    ]
    minimal_history = {}
    minimal_responses = []
    for q0 in minimal_plan:
        resp = await env.cycle(config=minimal_cfg, query0=q0)
        active = 1 if q0 is not None else 0
        walk = 1 if (q0 is not None and q0.get("kill", 0) == 0) else 0
        minimal_history[resp.cycle_index] = (active, walk)
        minimal_responses.append(resp)
    for resp in minimal_responses:
        source = resp.cycle_index - 2
        if source < start:
            continue
        exp0, exp1 = minimal_history[source]
        _record(store, "M-PERF-TRANS",
                {"cycle": resp.cycle_index, "perf_0": exp0},
                {"cycle": resp.cycle_index,
                 "perf_0": resp["perf"]["perf_0"]})
        _record(store, "M-PERF-WALK",
                {"cycle": resp.cycle_index, "perf_1": exp1},
                {"cycle": resp.cycle_index,
                 "perf_1": resp["perf"]["perf_1"]})
    windows = [
        (per_config(satp_mode=8, satp_asid=rng.randrange(1, 65536)), True),
        (per_config(priv_dmode=rng.randrange(3)), False),
        (per_config(satp_mode=8, satp_asid=rng.randrange(1, 65536),
                    priv_dmode=3), False),
    ]
    for cfg, translation_enabled in windows:
        await env.reset(config=cfg)
        start = env.cycle_index + 1
        history = {}
        responses = []
        for _ in range(20):
            lanes = []
            for _lane in (0, 1):
                if rng.random() < 0.65:
                    lanes.append(query(
                        rng.getrandbits(50),
                        cmd=rng.choice((0, 1, 2)),
                        fullva=rng.getrandbits(64),
                        from_hw_prefetch=rng.randrange(2),
                        kill=rng.randrange(2),
                    ))
                else:
                    lanes.append(None)
            resp = await env.cycle(config=cfg, query0=lanes[0],
                                   query1=lanes[1])
            active = sum(1 for qp in lanes if qp is not None)
            if translation_enabled:
                trans = active
                walk = sum(1 for qp in lanes
                           if qp is not None and qp["kill"] == 0)
            else:
                trans = 0
                walk = 0
            history[resp.cycle_index] = (trans, walk)
            responses.append(resp)
        for resp in responses:
            source = resp.cycle_index - 2
            if source < start:
                continue
            exp0, exp1 = history[source]
            _record(store, "M-PERF-TRANS",
                    {"cycle": resp.cycle_index, "perf_0": exp0},
                    {"cycle": resp.cycle_index,
                     "perf_0": resp["perf"]["perf_0"]})
            _record(store, "M-PERF-WALK",
                    {"cycle": resp.cycle_index, "perf_1": exp1},
                    {"cycle": resp.cycle_index,
                     "perf_1": resp["perf"]["perf_1"]})
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-PERF-TRANS")


def _addr_config(rng, kind):
    asid = rng.randrange(1, 65536)
    vmid = rng.randrange(16384)
    dmode = rng.randrange(3)
    if kind == "off":
        return per_config(priv_virt=rng.randrange(2),
                          priv_dmode=dmode), None
    if kind == "off_priv3":
        return per_config(satp_mode=8, satp_asid=asid,
                          priv_dmode=3), None
    if kind == "sv39":
        return per_config(satp_mode=8, satp_asid=asid,
                          priv_dmode=dmode), 0
    if kind == "sv48":
        return per_config(satp_mode=9, satp_asid=asid,
                          priv_dmode=dmode), 0
    if kind == "vs":
        return per_config(priv_virt=1, vsatp_mode=rng.choice((8, 9)),
                          vsatp_asid=asid, hgatp_mode=0, hgatp_vmid=vmid,
                          priv_dmode=dmode), 1
    if kind == "s2":
        return per_config(priv_virt=1, vsatp_mode=0,
                          hgatp_mode=rng.choice((8, 9)), hgatp_vmid=vmid,
                          priv_dmode=dmode), 2
    if kind == "two":
        return per_config(priv_virt=1, vsatp_mode=rng.choice((8, 9)),
                          vsatp_asid=asid, hgatp_mode=rng.choice((8, 9)),
                          hgatp_vmid=vmid, priv_dmode=dmode), 3
    raise ValueError(kind)


@pytest.mark.random
@pytest.mark.scenario("SC-ADDR-SELECT")
@pytest.mark.asyncio
async def test_random_addr_select_modes_and_bypass(uca_dtlb_store_env, ut_check, request):
    """Random addresses/modes/bypass stages check address and miss outcomes."""
    env = uca_dtlb_store_env
    rng = _rng(request, 5)
    kinds = ["off", "off_priv3", "sv39", "sv48", "vs", "s2", "two"] * 4
    rng.shuffle(kinds)
    store = {}
    for kind in kinds:
        cfg, stage = _addr_config(rng, kind)
        await env.reset(config=cfg)
        vaddr = rng.getrandbits(38)
        fullva = rng.getrandbits(64)
        vpn = (vaddr >> 12) & MASK38
        if stage is None:
            resp = await env.cycle(
                config=cfg, query0=query(vaddr, cmd=rng.randrange(2),
                                         fullva=fullva))
            _record(store, "M-ADDR-PADDR",
                    {"kind": kind, "paddr_0": vaddr & MASK48, "miss": 0,
                     "pbmt_0": 0},
                    {"kind": kind, "paddr_0": resp["reply0"]["paddr_0"],
                     "miss": resp["reply0"]["miss"],
                     "pbmt_0": resp["reply0"]["pbmt_0"]})
            _record(store, "M-ADDR-FULLVA",
                    {"kind": kind, "fullva": effective_va(fullva, 0, False)},
                    {"kind": kind, "fullva": resp["reply0"]["fullva"]})
            _record(store, "M-ADDR-MODE",
                    {"kind": kind, "paddr_0": vaddr & MASK48, "miss": 0},
                    {"kind": kind, "paddr_0": resp["reply0"]["paddr_0"],
                     "miss": resp["reply0"]["miss"]})
            continue
        asid = (cfg.get("vsatp_asid") if stage in (1, 3)
                else cfg.get("satp_asid", 0))
        vmid = cfg.get("hgatp_vmid", 0)
        pbmt1 = rng.randrange(4)
        pbmt2 = rng.randrange(4)
        gvpn = rng.getrandbits(36)
        kwargs = {
            "s2xlate": stage,
            "s1_asid": asid if stage in (0, 1, 3) else 0,
            "s1_vmid": vmid if stage in (1, 3) else 0,
            "s2_vmid": vmid if stage in (2, 3) else 0,
            "s1_level": 0,
            "s2_level": 0,
            "pbmt": pbmt1,
            "s2_pbmt": pbmt2,
            "get_gpa": 1,
        }
        if rng.random() < 0.6:
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=rng.randrange(2), fullva=fullva),
                ptw_resp=make_return(vaddr, gvpn, **kwargs),
            )
            if stage in (0, 1):
                exp_pbmt = pbmt1
            elif stage == 2:
                exp_pbmt = pbmt2
            else:
                exp_pbmt = pbmt1 if pbmt1 else pbmt2
            _record(store, "M-ADDR-PADDR",
                    {"kind": kind, "paddr_0": s1_leaf_paddr(gvpn, vaddr),
                     "miss": 0, "pbmt_0": exp_pbmt},
                    {"kind": kind, "paddr_0": resp["reply0"]["paddr_0"],
                     "miss": resp["reply0"]["miss"],
                     "pbmt_0": resp["reply0"]["pbmt_0"]})
            _record(store, "M-ADDR-FULLVA",
                    {"kind": kind, "fullva": effective_va(fullva, 0, False)},
                    {"kind": kind, "fullva": resp["reply0"]["fullva"]})
            _record(store, "M-ADDR-MODE",
                    {"kind": kind, "paddr_0": s1_leaf_paddr(gvpn, vaddr),
                     "miss": 0, "walk0_valid": 0},
                    {"kind": kind, "paddr_0": resp["reply0"]["paddr_0"],
                     "miss": resp["reply0"]["miss"],
                     "walk0_valid": resp["walk0"]["valid"]})
        else:
            dims = ["stage", "tag"]
            if stage in (0, 1, 3):
                dims.append("asid")
            if stage in (1, 2, 3):
                dims.append("vmid")
            dim = rng.choice(dims)
            ret_vaddr = vaddr
            if dim == "stage":
                kwargs["s2xlate"] = rng.choice(
                    [s for s in (0, 1, 2, 3) if s != stage])
            elif dim == "asid":
                kwargs["s1_asid"] = (asid + 1) & 0xFFFF
                kwargs["g"] = 0
            elif dim == "vmid":
                kwargs["s1_vmid"] = (vmid + 1) & 0x3FFF
                kwargs["s2_vmid"] = (vmid + 1) & 0x3FFF
            else:
                ret_vaddr = vaddr ^ (1 << 20)
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=rng.randrange(2), fullva=fullva),
                ptw_resp=make_return(ret_vaddr, gvpn, **kwargs),
            )
            _record(store, "M-ADDR-MISS",
                    {"kind": kind, "miss": 1, "walk0_valid": 1,
                     "walk0_vpn": vpn},
                    {"kind": kind, "miss": resp["reply0"]["miss"],
                     "walk0_valid": resp["walk0"]["valid"],
                     "walk0_vpn": resp["walk0"]["vpn"]})
            _record(store, "M-ADDR-FULLVA",
                    {"kind": kind, "fullva": effective_va(fullva, 0, False)},
                    {"kind": kind, "fullva": resp["reply0"]["fullva"]})
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-ADDR-PADDR")


def _cfg_stage_info(cfg):
    virt = cfg.get("priv_virt", 0)
    satp = cfg.get("satp_mode", 0)
    vsatp = cfg.get("vsatp_mode", 0)
    hgatp = cfg.get("hgatp_mode", 0)
    if virt:
        if vsatp in (8, 9) and hgatp in (8, 9):
            stage = 3
        elif vsatp in (8, 9) and hgatp == 0:
            stage = 1
        elif vsatp == 0 and hgatp in (8, 9):
            stage = 2
        else:
            stage = None
    else:
        stage = 0 if satp in (8, 9) else None
    if stage is None:
        return None
    asid = (cfg.get("vsatp_asid", 0) if stage in (1, 3)
            else cfg.get("satp_asid", 0))
    return stage, asid, cfg.get("hgatp_vmid", 0)


def _fault_fullva(rng, kind):
    if kind == "pf39":
        sign = rng.randrange(2)
        low = rng.getrandbits(38)
        value = (sign << 38) | low
        if sign:
            value |= ((1 << 25) - 1) << 39
        value ^= 1 << rng.randrange(39, 64)
    elif kind == "pf48":
        sign = rng.randrange(2)
        low = rng.getrandbits(47)
        value = (sign << 47) | low
        if sign:
            value |= ((1 << 16) - 1) << 48
        value ^= 1 << rng.randrange(48, 64)
    elif kind == "gpf41":
        value = rng.getrandbits(41) | (1 << rng.randrange(41, 64))
    elif kind == "gpf50":
        value = rng.getrandbits(50) | (1 << rng.randrange(50, 64))
    elif kind == "af":
        value = rng.getrandbits(48) | (1 << rng.randrange(48, 64))
    else:
        raise ValueError(kind)
    return value & MASK64


@pytest.mark.random
@pytest.mark.scenario("SC-PRECHECK")
@pytest.mark.asyncio
async def test_random_precheck_fault_classes(uca_dtlb_store_env, ut_check, request):
    """Random non-canonical/high-bit fullva with varying level and command."""
    env = uca_dtlb_store_env
    rng = _rng(request, 6)
    asid = rng.randrange(1, 65536)
    vmid = rng.randrange(16384)
    classes = []
    for _ in range(4):
        classes.extend([
            (per_config(satp_mode=8, satp_asid=asid), "pf39", "pf"),
            (per_config(satp_mode=9, satp_asid=asid), "pf48", "pf"),
            (per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                        hgatp_mode=0, hgatp_vmid=vmid), "pf39", "pf"),
            (per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=8,
                        hgatp_vmid=vmid), "gpf41", "gpf"),
            (per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=9,
                        hgatp_vmid=vmid), "gpf50", "gpf"),
            (per_config(priv_dmode=rng.randrange(3)), "af", "af"),
            (per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                        hgatp_mode=8, hgatp_vmid=vmid), "pf39", "pf"),
        ])
    rng.shuffle(classes)
    store = {}
    for cfg, fault_kind, fault_class in classes:
        await env.reset(config=cfg)
        fullva = _fault_fullva(rng, fault_kind)
        vaddr = fullva & MASK50
        cmd = rng.choice((0, 1, 2))
        if rng.random() < 0.25:
            info = _cfg_stage_info(cfg)
            if info is None:
                resp = await env.cycle(
                    config=cfg,
                    query0=query(vaddr, cmd=rng.randrange(2), fullva=fullva,
                                 checkfullva=0))
            else:
                stage, cfg_asid, cfg_vmid = info
                resp = await env.cycle(
                    config=cfg,
                    query0=query(vaddr, cmd=rng.randrange(2), fullva=fullva,
                                 checkfullva=0),
                    ptw_resp=make_return(
                        vaddr, rng.getrandbits(36), s2xlate=stage,
                        s1_asid=cfg_asid if stage in (0, 1, 3) else 0,
                        s1_vmid=cfg_vmid if stage in (1, 3) else 0,
                        s2_vmid=cfg_vmid if stage in (2, 3) else 0,
                        s1_level=0, s2_level=0, pbmt=0, get_gpa=1))
            exp_disable = {**_exc_expected(), "va_need_ext": 1, "miss": 0}
            act_disable = {**exc_sel(resp, 0),
                           "va_need_ext": resp["reply0"]["va_need_ext"],
                           "miss": resp["reply0"]["miss"]}
            _record(store, "M-PRECHECK-DISABLE", exp_disable, act_disable)
            continue
        resp = await env.cycle(
            config=cfg,
            query0=query(vaddr, cmd=cmd, fullva=fullva, checkfullva=1))
        if cmd in (0, 1):
            bit = {
                ("pf", 0): "pf_ld", ("pf", 1): "pf_st",
                ("gpf", 0): "gpf_ld", ("gpf", 1): "gpf_st",
                ("af", 0): "af_ld", ("af", 1): "af_st",
            }[(fault_class, cmd)]
            _record(store, "M-PRECHECK-FAULTS",
                    _exc_expected(**{bit: 1}), exc_sel(resp, 0))
        _record(store, "M-PRECHECK-SUPPRESS",
                {"miss": 0, "va_need_ext": 0,
                 "is_for_vs_nonleaf_pte": 0},
                {"miss": resp["reply0"]["miss"],
                 "va_need_ext": resp["reply0"]["va_need_ext"],
                 "is_for_vs_nonleaf_pte":
                     resp["reply0"]["is_for_vs_nonleaf_pte"]})
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-PRECHECK-FAULTS")


def _match_config(rng, kind):
    asid = rng.randrange(1, 65536)
    vmid = rng.randrange(16384)
    if kind == "sv39":
        return per_config(satp_mode=8, satp_asid=asid), 0, asid, vmid
    if kind == "vs":
        return per_config(priv_virt=1, vsatp_mode=rng.choice((8, 9)),
                          vsatp_asid=asid, hgatp_mode=0,
                          hgatp_vmid=vmid), 1, asid, vmid
    if kind == "s2":
        return per_config(priv_virt=1, vsatp_mode=0,
                          hgatp_mode=rng.choice((8, 9)),
                          hgatp_vmid=vmid), 2, asid, vmid
    if kind == "two":
        return per_config(priv_virt=1, vsatp_mode=rng.choice((8, 9)),
                          vsatp_asid=asid, hgatp_mode=rng.choice((8, 9)),
                          hgatp_vmid=vmid), 3, asid, vmid
    raise ValueError(kind)


@pytest.mark.random
@pytest.mark.scenario("SC-MATCH")
@pytest.mark.asyncio
async def test_random_match_stage_identity_priority(uca_dtlb_store_env, ut_check, request):
    """Random broadcast stage/tag/asid/vmid/level hits and mismatches."""
    env = uca_dtlb_store_env
    rng = _rng(request, 7)
    kinds = ["sv39", "vs", "s2", "two"] * 6
    rng.shuffle(kinds)
    store = {}
    for kind in kinds:
        cfg, stage, asid, vmid = _match_config(rng, kind)
        await env.reset(config=cfg)
        vaddr = rng.getrandbits(38)
        vpn = (vaddr >> 12) & MASK38
        gvpn = rng.getrandbits(36)
        pbmt1 = rng.randrange(4)
        pbmt2 = rng.randrange(4)
        level = rng.choice((0, 1)) if kind in ("sv39", "vs") else 0
        base = {
            "s2xlate": stage,
            "s1_asid": asid if stage in (0, 1, 3) else 0,
            "s1_vmid": vmid if stage in (1, 3) else 0,
            "s2_vmid": vmid if stage in (2, 3) else 0,
            "s1_level": level,
            "s2_level": 0,
            "pbmt": pbmt1,
            "s2_pbmt": pbmt2,
            "get_gpa": 1,
        }
        outcome = rng.random()
        if outcome < 0.45:
            use_global = kind in ("sv39", "vs") and rng.random() < 0.3
            kwargs = dict(base)
            if use_global:
                kwargs["s1_asid"] = (asid + 1) & 0xFFFF
                kwargs["g"] = 1
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=rng.randrange(2), fullva=vaddr),
                ptw_resp=make_return(vaddr, gvpn, **kwargs))
            if stage in (0, 1):
                exp_pbmt = pbmt1
            elif stage == 2:
                exp_pbmt = pbmt2
            else:
                exp_pbmt = pbmt1 if pbmt1 else pbmt2
            _record(
                store, "M-MATCH-HIT",
                {"kind": kind, "paddr_0": _leaf_paddr(gvpn, vaddr, level),
                 "pbmt_0": exp_pbmt, "miss": 0, "walk0_valid": 0,
                 **_exc_expected()},
                {"kind": kind, "paddr_0": resp["reply0"]["paddr_0"],
                 "pbmt_0": resp["reply0"]["pbmt_0"],
                 "miss": resp["reply0"]["miss"],
                 "walk0_valid": resp["walk0"]["valid"],
                 **exc_sel(resp, 0)},
            )
        elif outcome < 0.55:
            kwargs = dict(base)
            kwargs["valid"] = 0
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=rng.randrange(2), fullva=vaddr),
                ptw_resp=make_return(vaddr, gvpn, **kwargs))
            _record(
                store, "M-MATCH-NOBYPASS",
                {"kind": kind, "miss": 1, "walk0_valid": 1,
                 "walk0_vpn": vpn},
                {"kind": kind, "miss": resp["reply0"]["miss"],
                 "walk0_valid": resp["walk0"]["valid"],
                 "walk0_vpn": resp["walk0"]["vpn"]},
            )
        else:
            dims = ["stage", "tag"]
            if stage in (0, 1, 3):
                dims.append("asid")
            if stage in (1, 2, 3):
                dims.append("vmid")
            dim = rng.choice(dims)
            kwargs = dict(base)
            ret_vaddr = vaddr
            if dim == "stage":
                kwargs["s2xlate"] = rng.choice(
                    [s for s in (0, 1, 2, 3) if s != stage])
            elif dim == "asid":
                kwargs["s1_asid"] = (asid + 1) & 0xFFFF
                kwargs["g"] = 0
            elif dim == "vmid":
                if stage in (1, 3):
                    kwargs["s1_vmid"] = (vmid + 1) & 0x3FFF
                else:
                    kwargs["s2_vmid"] = (vmid + 1) & 0x3FFF
            else:
                ret_vaddr = vaddr ^ (1 << 20)
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=rng.randrange(2), fullva=vaddr),
                ptw_resp=make_return(ret_vaddr, gvpn, **kwargs))
            _record(
                store, "M-MATCH-MISS",
                {"kind": kind, "dim": dim, "miss": 1, "walk0_valid": 1,
                 "walk0_vpn": vpn, "walk0_get_gpa": 0,
                 "walk0_from_hw_prefetch": 0},
                {"kind": kind, "dim": dim, "miss": resp["reply0"]["miss"],
                 "walk0_valid": resp["walk0"]["valid"],
                 "walk0_vpn": resp["walk0"]["vpn"],
                 "walk0_get_gpa": resp["walk0"]["get_gpa"],
                 "walk0_from_hw_prefetch":
                     resp["walk0"]["from_hw_prefetch"]},
            )
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-MATCH-HIT")


def _perm_config(rng, kind):
    asid = rng.randrange(1, 65536)
    vmid = rng.randrange(16384)
    dmode = rng.randrange(2)
    mxr = rng.randrange(2)
    summ = rng.randrange(2)
    common = {
        "priv_dmode": dmode,
        "priv_mxr": mxr, "priv_vmxr": mxr,
        "priv_sum": summ, "priv_vsum": summ,
    }
    if kind == "s1":
        return per_config(satp_mode=8, satp_asid=asid, **common), 0, asid, vmid
    if kind == "vs":
        return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                          hgatp_mode=0, hgatp_vmid=vmid, **common), 1, asid, vmid
    if kind == "s2":
        return per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=8,
                          hgatp_vmid=vmid, **common), 2, asid, vmid
    if kind == "two":
        return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                          hgatp_mode=8, hgatp_vmid=vmid, **common), 3, asid, vmid
    if kind == "off":
        return per_config(
            priv_dmode=rng.randrange(3),
            priv_mxr=rng.randrange(2), priv_vmxr=rng.randrange(2),
            priv_sum=rng.randrange(2), priv_vsum=rng.randrange(2),
        ), None, asid, vmid
    if kind == "priv3":
        return per_config(satp_mode=8, satp_asid=asid,
                          priv_dmode=3), None, asid, vmid
    raise ValueError(kind)


@pytest.mark.random
@pytest.mark.scenario("SC-PERM")
@pytest.mark.asyncio
async def test_random_perm_pbmt_nonleaf_combinations(uca_dtlb_store_env, ut_check, request):
    """Random permission, AF, PBMT, stage and nonleaf/fake combinations."""
    env = uca_dtlb_store_env
    rng = _rng(request, 8)
    kinds = ["s1", "vs", "s2", "two", "off", "priv3"] * 5
    rng.shuffle(kinds)
    store = {}
    for kind in kinds:
        cfg, stage, asid, vmid = _perm_config(rng, kind)
        await env.reset(config=cfg)
        vaddr = rng.getrandbits(38)
        cmd = rng.randrange(2)
        if stage is None:
            resp = await env.cycle(
                config=cfg, query0=query(vaddr, cmd=cmd, fullva=vaddr))
            _record(
                store, "M-PERM-PBMT",
                {"kind": kind, "pbmt_0": 0, **_exc_expected()},
                {"kind": kind, "pbmt_0": resp["reply0"]["pbmt_0"],
                 **exc_sel(resp, 0)},
            )
            continue
        gvpn = rng.getrandbits(36)
        pbmt1 = rng.randrange(4)
        pbmt2 = rng.randrange(4)
        dmode = cfg["priv_dmode"]
        mxr = cfg["priv_mxr"]
        summ = cfg["priv_sum"]
        s1_r, s1_w, s1_x = (rng.randrange(2) for _ in range(3))
        if kind in ("s1", "vs") and rng.random() < 0.18:
            if rng.random() < 0.5:
                s1_v, s1_r, s1_w, s1_x = 1, 0, 0, 0
            else:
                s1_v = 0
            ret = make_return(
                vaddr, gvpn, s2xlate=stage, s1_asid=asid,
                s1_vmid=vmid if stage in (1, 3) else 0,
                s1_level=0, pbmt=pbmt1, r=s1_r, w=s1_w, x=s1_x,
                a=0, d=0, u=1, s1_v=s1_v, get_gpa=1)
            resp = await env.cycle(
                config=cfg, query0=query(vaddr, cmd=cmd, fullva=vaddr),
                ptw_resp=ret)
            _record(
                store, "M-PERM-NONLEAF",
                {"kind": kind, "is_for_vs_nonleaf_pte": 1,
                 **_exc_expected()},
                {"kind": kind,
                 "is_for_vs_nonleaf_pte":
                     resp["reply0"]["is_for_vs_nonleaf_pte"],
                 **exc_sel(resp, 0)},
            )
            continue
        if not (s1_r or s1_w or s1_x):
            s1_w = 1
        s1_a, s1_d, s1_u = (rng.randrange(2) for _ in range(3))
        if kind == "s2":
            s1_r = s1_w = s1_x = s1_a = s1_d = s1_u = 1
        s2_r, s2_w, s2_a, s2_d = (rng.randrange(2) for _ in range(4))
        if stage in (0, 1, 3):
            if dmode == 0:
                priv_ok = s1_u == 1
            else:
                priv_ok = (s1_u == 0) or (summ == 1)
            if cmd == 0:
                ok1 = (s1_a == 1 and (s1_r == 1 or (mxr == 1 and s1_x == 1))
                       and priv_ok)
            else:
                ok1 = (s1_a == 1 and s1_d == 1 and s1_w == 1 and priv_ok)
            s1_bad = not ok1
        else:
            s1_bad = False
        if stage in (2, 3):
            if cmd == 0:
                ok2 = s2_a == 1 and s2_r == 1
            else:
                ok2 = s2_a == 1 and s2_d == 1 and s2_w == 1
            s2_bad = not ok2
        else:
            s2_bad = False
        s1_af = 0
        s2_gaf = 0
        if s1_bad and rng.random() < 0.25:
            s1_af = 1
        if stage == 2 and s2_bad and rng.random() < 0.25:
            s2_gaf = 1
        suffix = "ld" if cmd == 0 else "st"
        exc = {key: 0 for key in EXC_KEYS}
        if s1_af:
            exc[f"af_{suffix}"] = 1
        elif s2_gaf:
            exc[f"af_{suffix}"] = 1
        elif s1_bad:
            exc[f"pf_{suffix}"] = 1
        elif s2_bad:
            exc[f"gpf_{suffix}"] = 1
        ret = make_return(
            vaddr, gvpn, s2xlate=stage,
            s1_asid=asid if stage in (0, 1, 3) else 0,
            s1_vmid=vmid if stage in (1, 3) else 0,
            s2_vmid=vmid if stage in (2, 3) else 0,
            s1_level=0, s2_level=0, pbmt=pbmt1, s2_pbmt=pbmt2,
            r=s1_r, w=s1_w, x=s1_x, a=s1_a, d=s1_d, u=s1_u,
            s2_r=s2_r, s2_w=s2_w, s2_x=0, s2_a=s2_a, s2_d=s2_d,
            s1_af=s1_af, s2_gaf=s2_gaf, s1_v=1, get_gpa=1)
        resp = await env.cycle(
            config=cfg, query0=query(vaddr, cmd=cmd, fullva=vaddr),
            ptw_resp=ret)
        _record(store, "M-PERM-EXCP",
                {"kind": kind, "cmd": cmd, **exc},
                {"kind": kind, "cmd": cmd, **exc_sel(resp, 0)})
        if all(value == 0 for value in exc.values()):
            if stage in (0, 1):
                exp_pbmt = pbmt1
            elif stage == 2:
                exp_pbmt = pbmt2
            else:
                exp_pbmt = pbmt1 if pbmt1 else pbmt2
            _record(store, "M-PERM-PBMT",
                    {"kind": kind, "pbmt_0": exp_pbmt},
                    {"kind": kind, "pbmt_0": resp["reply0"]["pbmt_0"]})
            _record(store, "M-PERM-NONLEAF",
                    {"kind": kind, "is_for_vs_nonleaf_pte": 0},
                    {"kind": kind,
                     "is_for_vs_nonleaf_pte":
                         resp["reply0"]["is_for_vs_nonleaf_pte"]})
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-PERM-EXCP")


@pytest.mark.random
@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_random_refill_walk_suppression_and_write(uca_dtlb_store_env, ut_check, request):
    """Random pages and timings check Walk emission and refill write gating."""
    env = uca_dtlb_store_env
    rng = _rng(request, 9)
    kinds = ["cold", "kill", "prefetch", "write", "getgpa", "fence",
             "csr", "samematch"] * 2
    rng.shuffle(kinds)
    store = {}
    for kind in kinds:
        asid = rng.randrange(1, 65536)
        cfg = per_config(satp_mode=8, satp_asid=asid, priv_dmode=0)
        await env.reset(config=cfg)
        vaddr = rng.getrandbits(38)
        vpn = (vaddr >> 12) & MASK38
        gvpn = rng.getrandbits(36)
        pbmt = rng.randrange(4)
        if kind == "cold":
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=rng.randrange(2), fullva=vaddr))
            _record(store, "M-REFILL-WALK",
                    {"kind": kind, **_walk_expected(True, vpn)},
                    {"kind": kind, **_walk_actual(resp, 0)})
        elif kind == "kill":
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=rng.randrange(2), fullva=vaddr,
                             kill=1))
            _record(store, "M-REFILL-SUPPRESS",
                    {"kind": kind, **_walk_expected(False, vpn)},
                    {"kind": kind, **_walk_actual(resp, 0)})
        elif kind == "prefetch":
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=rng.randrange(2), fullva=vaddr,
                             from_hw_prefetch=1))
            _record(
                store, "M-REFILL-WALK",
                {"kind": kind, **_walk_expected(True, vpn, prefetch=1)},
                {"kind": kind, **_walk_actual(resp, 0)},
            )
        elif kind == "write":
            await env.cycle(
                config=cfg,
                ptw_resp=make_return(vaddr, gvpn, s2xlate=0,
                                     s1_asid=asid, s1_level=0,
                                     pbmt=pbmt, get_gpa=0))
            await env.cycle(config=cfg)
            resp = await env.cycle(
                config=cfg, query0=query(vaddr, cmd=0, fullva=vaddr))
            _record(
                store, "M-REFILL-WRITE",
                {"kind": kind, **_walk_expected(False, vpn, miss=0),
                 "paddr_0": s1_leaf_paddr(gvpn, vaddr),
                 "pbmt_0": pbmt,
                 "is_for_vs_nonleaf_pte": 0},
                {"kind": kind, **_walk_actual(resp, 0),
                 "paddr_0": resp["reply0"]["paddr_0"],
                 "pbmt_0": resp["reply0"]["pbmt_0"],
                 "is_for_vs_nonleaf_pte":
                     resp["reply0"]["is_for_vs_nonleaf_pte"]},
            )
        elif kind == "getgpa":
            await env.cycle(
                config=cfg,
                ptw_resp=make_return(vaddr, gvpn, s2xlate=0,
                                     s1_asid=asid, s1_level=0,
                                     pbmt=pbmt, get_gpa=1))
            await env.cycle(config=cfg)
            resp = await env.cycle(
                config=cfg, query0=query(vaddr, cmd=0, fullva=vaddr))
            _record(
                store, "M-REFILL-WRITE",
                {"kind": kind, **_walk_expected(True, vpn)},
                {"kind": kind, **_walk_actual(resp, 0)},
            )
        elif kind == "fence":
            await env.cycle(config=cfg, fence={"valid": 1})
            await env.cycle(config=cfg, fence={"valid": 0})
            await env.cycle(
                config=cfg,
                ptw_resp=make_return(vaddr, gvpn, s2xlate=0,
                                     s1_asid=asid, s1_level=0,
                                     pbmt=pbmt, get_gpa=0))
            await env.cycle(config=cfg)
            resp = await env.cycle(
                config=cfg, query0=query(vaddr, cmd=0, fullva=vaddr))
            _record(
                store, "M-REFILL-WRITE",
                {"kind": kind, **_walk_expected(True, vpn)},
                {"kind": kind, **_walk_actual(resp, 0)},
            )
        elif kind == "csr":
            cfg_ch = per_config(satp_mode=8, satp_asid=asid,
                                satp_changed=1, priv_dmode=0)
            await env.cycle(config=cfg_ch)
            await env.cycle(config=cfg_ch)
            await env.cycle(
                config=cfg_ch,
                ptw_resp=make_return(vaddr, gvpn, s2xlate=0,
                                     s1_asid=asid, s1_level=0,
                                     pbmt=pbmt, get_gpa=0))
            await env.cycle(config=cfg)
            await env.cycle(config=cfg)
            resp = await env.cycle(
                config=cfg, query0=query(vaddr, cmd=0, fullva=vaddr))
            _record(
                store, "M-REFILL-WRITE",
                {"kind": kind, **_walk_expected(True, vpn)},
                {"kind": kind, **_walk_actual(resp, 0)},
            )
        else:
            resp = await env.cycle(
                config=cfg,
                query0=query(vaddr, cmd=0, fullva=vaddr),
                ptw_resp=make_return(vaddr, gvpn, s2xlate=0,
                                     s1_asid=asid, s1_level=0,
                                     pbmt=pbmt, get_gpa=1))
            _record(
                store, "M-REFILL-SUPPRESS",
                {"kind": kind, **_walk_expected(False, vpn, miss=0),
                 "paddr_0": s1_leaf_paddr(gvpn, vaddr),
                 "pbmt_0": pbmt},
                {"kind": kind, **_walk_actual(resp, 0),
                 "paddr_0": resp["reply0"]["paddr_0"],
                 "pbmt_0": resp["reply0"]["pbmt_0"]},
            )
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-WALK")


def _rob_query(vaddr, rob, cmd=0):
    flag, value, is_former = rob
    return query(vaddr, cmd=cmd, fullva=vaddr, rob_idx_flag=flag,
                 rob_idx_value=value, rob_idx_is_former=is_former)


def _rob_pending(rob):
    flag, value, is_former = rob
    return {"flag": flag, "value": value, "is_former": is_former}


def _gpa_cfg(asid, vmid):
    return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                      hgatp_mode=8, hgatp_vmid=vmid, priv_dmode=0)


async def _fill_gpa_page(env, cfg, vaddr, gvpn):
    asid = cfg["vsatp_asid"]
    vmid = cfg["hgatp_vmid"]
    return await env.cycle(
        config=cfg,
        ptw_resp=make_return(
            vaddr, gvpn, s2xlate=3, s1_asid=asid, s1_vmid=vmid,
            s2_vmid=vmid, s1_level=0, s2_level=0, s2_gpf=1,
            get_gpa=0, pteidx=0xFF),
    )


async def _gpa_query(env, cfg, vaddr, rob, cmd=0, pending=None):
    pending = rob if pending is None else pending
    return await env.cycle(
        config=cfg, rob_pending=_rob_pending(pending),
        query0=_rob_query(vaddr, rob, cmd=cmd))


@pytest.mark.random
@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_random_gpa_occupancy_rob_and_release(uca_dtlb_store_env, ut_check, request):
    """Random pages/ROB ids drive GPA getGpa, occupancy and releases."""
    env = uca_dtlb_store_env
    rng = _rng(request, 10)
    kinds = ["cold", "occupy", "rob_mismatch", "instr_qual",
             "release_refill", "release_redirect", "dual_priority"] * 2
    rng.shuffle(kinds)
    store = {}
    for kind in kinds:
        asid = rng.randrange(1, 65536)
        vmid = rng.randrange(16384)
        cfg = _gpa_cfg(asid, vmid)
        flag = rng.randrange(2)
        value = rng.randrange(1, 256)
        rob = (flag, value, 0)
        await env.reset(config=cfg)
        if kind == "cold":
            v = _rand_page(rng)
            resp = await _gpa_query(env, cfg, v, rob,
                                    cmd=rng.randrange(2))
            _record(
                store, "M-GPA-GETFLAG",
                {"kind": kind, "walk_valid": 1, "walk_get_gpa": 0,
                 "miss": 1},
                {"kind": kind, "walk_valid": resp["walk0"]["valid"],
                 "walk_get_gpa": resp["walk0"]["get_gpa"],
                 "miss": resp["reply0"]["miss"]},
            )
        elif kind == "occupy":
            vx = _rand_page(rng)
            vy = _rand_page(rng, avoid=(vx,))
            await _fill_gpa_page(env, cfg, vx, rng.getrandbits(36))
            alloc = await _gpa_query(env, cfg, vx, rob)
            _record(
                store, "M-GPA-GETFLAG",
                {"kind": kind, "walk_valid": 1, "walk_get_gpa": 1,
                 "miss": 1},
                {"kind": kind, "walk_valid": alloc["walk0"]["valid"],
                 "walk_get_gpa": alloc["walk0"]["get_gpa"],
                 "miss": alloc["reply0"]["miss"]},
            )
            await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
            blocked = await _gpa_query(env, cfg, vy, rob)
            _record(
                store, "M-GPA-OCCUPY",
                {"kind": kind, "walk_valid": 0, "miss": 1},
                {"kind": kind, "walk_valid": blocked["walk0"]["valid"],
                 "miss": blocked["reply0"]["miss"]},
            )
        elif kind == "rob_mismatch":
            vx = _rand_page(rng)
            vy = _rand_page(rng, avoid=(vx,))
            await _fill_gpa_page(env, cfg, vx, rng.getrandbits(36))
            wrong = (flag, (value + 1) & 0xFF, 0)
            first = await _gpa_query(env, cfg, vx, wrong, pending=rob)
            _record(
                store, "M-GPA-ROB",
                {"kind": kind, "walk_valid": 0, "miss": 1},
                {"kind": kind, "walk_valid": first["walk0"]["valid"],
                 "miss": first["reply0"]["miss"]},
            )
            second = await _gpa_query(env, cfg, vy, rob, pending=rob)
            _record(
                store, "M-GPA-ROB",
                {"kind": kind, "walk_valid": 1, "miss": 1},
                {"kind": kind, "walk_valid": second["walk0"]["valid"],
                 "miss": second["reply0"]["miss"]},
            )
        elif kind == "instr_qual":
            vx = _rand_page(rng)
            vy = _rand_page(rng, avoid=(vx,))
            await _fill_gpa_page(env, cfg, vx, rng.getrandbits(36))
            wrong = (flag, (value + 1) & 0xFF, 0)
            first = await _gpa_query(env, cfg, vx, wrong, cmd=2,
                                     pending=rob)
            _record(
                store, "M-GPA-ROB",
                {"kind": kind, "walk_valid": 1, "walk_get_gpa": 1,
                 "miss": 1},
                {"kind": kind, "walk_valid": first["walk0"]["valid"],
                 "walk_get_gpa": first["walk0"]["get_gpa"],
                 "miss": first["reply0"]["miss"]},
            )
            second = await _gpa_query(env, cfg, vy, rob, pending=rob)
            _record(
                store, "M-GPA-ROB",
                {"kind": kind, "walk_valid": 0, "miss": 1},
                {"kind": kind, "walk_valid": second["walk0"]["valid"],
                 "miss": second["reply0"]["miss"]},
            )
        elif kind == "release_refill":
            vx = _rand_page(rng)
            vy = _rand_page(rng, avoid=(vx,))
            await _fill_gpa_page(env, cfg, vx, rng.getrandbits(36))
            alloc = await _gpa_query(env, cfg, vx, rob)
            _record(
                store, "M-GPA-GETFLAG",
                {"kind": kind, "walk_valid": 1, "walk_get_gpa": 1,
                 "miss": 1},
                {"kind": kind, "walk_valid": alloc["walk0"]["valid"],
                 "walk_get_gpa": alloc["walk0"]["get_gpa"],
                 "miss": alloc["reply0"]["miss"]},
            )
            await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
            await env.cycle(
                config=cfg,
                ptw_resp=make_return(
                    vx, rng.getrandbits(36), s2xlate=3, s1_asid=asid,
                    s1_vmid=vmid, s2_vmid=vmid, s1_level=0, s2_level=0,
                    s2_gpf=1, get_gpa=0, pteidx=0xFF))
            rmatch = await _gpa_query(env, cfg, vx, rob)
            _record(
                store, "M-GPA-RELEASE",
                {"kind": kind, "walk_valid": 0, "miss": 0},
                {"kind": kind, "walk_valid": rmatch["walk0"]["valid"],
                 "miss": rmatch["reply0"]["miss"]},
            )
            rprobe = await _gpa_query(env, cfg, vy, rob)
            _record(
                store, "M-GPA-RELEASE",
                {"kind": kind, "walk_valid": 1, "miss": 1},
                {"kind": kind, "walk_valid": rprobe["walk0"]["valid"],
                 "miss": rprobe["reply0"]["miss"]},
            )
        elif kind == "release_redirect":
            vx = _rand_page(rng)
            vy = _rand_page(rng, avoid=(vx,))
            await _fill_gpa_page(env, cfg, vx, rng.getrandbits(36))
            alloc = await _gpa_query(env, cfg, vx, rob)
            _record(
                store, "M-GPA-GETFLAG",
                {"kind": kind, "walk_valid": 1, "walk_get_gpa": 1,
                 "miss": 1},
                {"kind": kind, "walk_valid": alloc["walk0"]["valid"],
                 "walk_get_gpa": alloc["walk0"]["get_gpa"],
                 "miss": alloc["reply0"]["miss"]},
            )
            await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
            redirect = {"valid": 1, "level": 0, "rob_idx_flag": flag,
                        "rob_idx_value": rng.randrange(0, value),
                        "rob_idx_is_former": 0}
            await env.cycle(
                config=cfg, redirect=redirect,
                rob_pending=_rob_pending(rob),
                query0=_rob_query(vx, rob))
            rprobe = await _gpa_query(env, cfg, vy, rob)
            _record(
                store, "M-GPA-RELEASE",
                {"kind": kind, "walk_valid": 1, "miss": 1},
                {"kind": kind, "walk_valid": rprobe["walk0"]["valid"],
                 "miss": rprobe["reply0"]["miss"]},
            )
        else:
            va = _rand_page(rng)
            vb = _rand_page(rng, avoid=(va,))
            await _fill_gpa_page(env, cfg, va, rng.getrandbits(36))
            await env.cycle(config=cfg)
            await _fill_gpa_page(env, cfg, vb, rng.getrandbits(36))
            await env.cycle(config=cfg)
            dual = await env.cycle(
                config=cfg, rob_pending=_rob_pending(rob),
                query0=_rob_query(va, rob), query1=_rob_query(vb, rob))
            _record(
                store, "M-GPA-ROB",
                {"kind": kind, "miss0": 1, "miss1": 1,
                 "walk0_valid": 1, "walk1_valid": 1,
                 "walk0_get_gpa": 1, "walk1_get_gpa": 1},
                {"kind": kind, "miss0": dual["reply0"]["miss"],
                 "miss1": dual["reply1"]["miss"],
                 "walk0_valid": dual["walk0"]["valid"],
                 "walk1_valid": dual["walk1"]["valid"],
                 "walk0_get_gpa": dual["walk0"]["get_gpa"],
                 "walk1_get_gpa": dual["walk1"]["get_gpa"]},
            )
            ra = await _gpa_query(env, cfg, va, rob)
            _record(
                store, "M-GPA-ROB",
                {"kind": kind, "walk_valid": 0, "miss": 1},
                {"kind": kind, "walk_valid": ra["walk0"]["valid"],
                 "miss": ra["reply0"]["miss"]},
            )
            rb = await _gpa_query(env, cfg, vb, rob)
            _record(
                store, "M-GPA-ROB",
                {"kind": kind, "walk_valid": 1, "miss": 1},
                {"kind": kind, "walk_valid": rb["walk0"]["valid"],
                 "miss": rb["reply0"]["miss"]},
            )
    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-GPA-GETFLAG")


@pytest.mark.random
@pytest.mark.scenario("SC-GPADDR")
@pytest.mark.asyncio
async def test_random_gpaddr_sources(uca_dtlb_store_env, ut_check, request):
    """Random precheck, bypass leaf/nonleaf and S2 cross-page GPA sources."""
    env = uca_dtlb_store_env
    rng = _rng(request, 11)
    asid = rng.randrange(1, 65536)
    vmid = rng.randrange(16384)
    store = {}

    fault_kinds = ["pf39", "pf48", "vs39", "vs48", "gpf41", "gpf50",
                   "af"] * 3
    rng.shuffle(fault_kinds)
    for kind in fault_kinds:
        if kind == "pf39":
            cfg, fkind, fclass = per_config(satp_mode=8, satp_asid=asid), \
                "pf39", "pf"
        elif kind == "pf48":
            cfg, fkind, fclass = per_config(satp_mode=9, satp_asid=asid), \
                "pf48", "pf"
        elif kind == "vs39":
            cfg = per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                             hgatp_mode=0, hgatp_vmid=vmid)
            fkind, fclass = "pf39", "pf"
        elif kind == "vs48":
            cfg = per_config(priv_virt=1, vsatp_mode=9, vsatp_asid=asid,
                             hgatp_mode=0, hgatp_vmid=vmid)
            fkind, fclass = "pf48", "pf"
        elif kind == "gpf41":
            cfg = per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=8,
                             hgatp_vmid=vmid)
            fkind, fclass = "gpf41", "gpf"
        elif kind == "gpf50":
            cfg = per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=9,
                             hgatp_vmid=vmid)
            fkind, fclass = "gpf50", "gpf"
        else:
            cfg = per_config(priv_dmode=rng.randrange(3))
            fkind, fclass = "af", "af"
        await env.reset(config=cfg)
        fullva = _fault_fullva(rng, fkind)
        vaddr = fullva & MASK50
        cmd = rng.choice((0, 1, 2))
        resp = await env.cycle(
            config=cfg,
            query0=query(vaddr, cmd=cmd, fullva=fullva, checkfullva=1))
        exp_gpaddr = (fullva & MASK51) if cmd == 2 else fullva
        expected = {"kind": kind, "order": cmd, "gpaddr_0": exp_gpaddr,
                    "miss": 0, "va_need_ext": 0,
                    "is_for_vs_nonleaf_pte": 0}
        actual = {"kind": kind, "order": cmd,
                  "gpaddr_0": resp["reply0"]["gpaddr_0"],
                  "miss": resp["reply0"]["miss"],
                  "va_need_ext": resp["reply0"]["va_need_ext"],
                  "is_for_vs_nonleaf_pte":
                      resp["reply0"]["is_for_vs_nonleaf_pte"]}
        if cmd in (0, 1):
            bit = {
                ("pf", 0): "pf_ld", ("pf", 1): "pf_st",
                ("gpf", 0): "gpf_ld", ("gpf", 1): "gpf_st",
                ("af", 0): "af_ld", ("af", 1): "af_st",
            }[(fclass, cmd)]
            expected.update(_exc_expected(**{bit: 1}))
            actual.update(exc_sel(resp, 0))
        _record(store, "M-GPADDR-PRECHECK", expected, actual)

    leaf_kinds = ["leaf", "nonleaf"] * 6
    rng.shuffle(leaf_kinds)
    for kind in leaf_kinds:
        cfg = per_config(satp_mode=8, satp_asid=asid)
        await env.reset(config=cfg)
        vaddr = rng.getrandbits(38)
        gvpn = rng.getrandbits(36)
        cmd = rng.randrange(2)
        pbmt = rng.randrange(4)
        if kind == "leaf":
            level = 0
            index_offset = vaddr & 0xFFF
            expected_nonleaf = 0
            ret = make_return(
                vaddr, gvpn, s2xlate=0, s1_asid=asid, s1_level=0,
                pbmt=pbmt, get_gpa=1)
        else:
            level = rng.choice((1, 2))
            index = (vaddr >> (12 + 9 * (level - 1))) & 0x1FF
            index_offset = index << 3
            expected_nonleaf = 1
            ret = make_return(
                vaddr, gvpn, s2xlate=0, s1_asid=asid, s1_level=level,
                pbmt=pbmt, r=0, w=0, x=0, a=0, d=0, u=1, s1_v=1,
                get_gpa=1)
        resp = await env.cycle(
            config=cfg, query0=query(vaddr, cmd=cmd, fullva=vaddr),
            ptw_resp=ret)
        _record(
            store, "M-GPADDR-LEAF",
            {"kind": kind, "level": level,
             "gpaddr_0": s1_gpa(gvpn, index_offset), "miss": 0,
             "is_for_vs_nonleaf_pte": expected_nonleaf,
             **_exc_expected()},
            {"kind": kind, "level": level,
             "gpaddr_0": resp["reply0"]["gpaddr_0"],
             "miss": resp["reply0"]["miss"],
             "is_for_vs_nonleaf_pte":
                 resp["reply0"]["is_for_vs_nonleaf_pte"],
             **exc_sel(resp, 0)},
        )

    cross_kinds = ["equal", "bit12diff", "inst"] * 4
    rng.shuffle(cross_kinds)
    for kind in cross_kinds:
        cfg = per_config(priv_virt=1, vsatp_mode=0,
                         hgatp_mode=rng.choice((8, 9)),
                         hgatp_vmid=vmid, priv_dmode=0)
        await env.reset(config=cfg)
        vaddr = rng.getrandbits(38)
        gvpn = rng.getrandbits(36)
        if kind == "inst":
            cmd = 2
            fullva = vaddr
        elif kind == "bit12diff":
            cmd = rng.randrange(2)
            fullva = vaddr ^ (1 << 12)
        else:
            cmd = rng.randrange(2)
            fullva = vaddr
        ret = make_return(
            vaddr, gvpn, s2xlate=2, s2_level=0, s2_vmid=vmid,
            s2_ppn=gvpn & MASK38, get_gpa=1)
        resp = await env.cycle(
            config=cfg,
            query0=query(vaddr, cmd=cmd, fullva=fullva),
            ptw_resp=ret)
        _record(
            store, "M-GPADDR-CROSS",
            {"kind": kind, "gpaddr_0": vaddr, "miss": 0},
            {"kind": kind, "gpaddr_0": resp["reply0"]["gpaddr_0"],
             "miss": resp["reply0"]["miss"]},
        )

    _flush_checks(env, store)
    env.finish(ut_check=ut_check, matrix_id="M-GPADDR-PRECHECK")
