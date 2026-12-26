"""Shared driving / shadow-table helpers for TLB_1 scenario tests.

All helpers only call the public ``TLB1Env`` API and build inputs from the
independent oracle in ``suites.memblock.mmu.testbenches.dtlb_load.model``.  They never read DUT internals.
"""

from __future__ import annotations

from suites.memblock.mmu.testbenches.dtlb_load import model

LANES = (0, 1, 2, 3)

# --- categorical coverage codes (mirror ut_project/coverage.py bins) ---
MAP_CODES = {
    "priv": {"u": 0, "s": 1},
    "xlate_mode": {
        "off": 0, "normal": 1, "only_s1": 2, "only_s2": 3, "two_stage": 4,
    },
    "addr_kind": {
        "direct": 0, "table_hit": 1, "bypass_hit": 2,
        "table_and_bypass": 3, "miss": 4,
    },
    "excp_kind": {"none": 0, "pf": 1, "gpf": 2, "af": 3},
    "precheck_case": {
        "ok": 0, "pf_bound": 1, "gpf_bound": 2, "af_bound": 3,
        "disabled": 4,
    },
    "perm_case": {
        "allowed": 0, "cmd_denied": 1, "priv_denied": 2,
        "sum_mxr_denied": 3, "hlvx_denied": 4, "ad_missing": 5,
    },
    "priority_case": {
        "none": 0, "af_over_pf": 1, "pf_over_gpf": 2,
        "precheck_masks_miss": 3,
    },
    "fast_miss": {"no": 0, "yes": 1},
    "internal_cause": {"none": 0, "table_miss": 1, "gpa_fault": 2},
    "gpa_exclude": {
        "not_applicable": 0, "only_s2": 1, "hw_prefetch": 2,
        "matched_result": 3, "bypass": 4, "redirect": 5,
    },
}

WALK_CODES = {
    "dispatch": {"idle": 0, "walk": 1, "retry": 2},
    "candidate_cause": {"none": 0, "table_miss": 1, "gpa_fault": 2},
    "block_reason": {
        "none": 0, "matched_return_current": 1, "matched_return_prev": 2,
        "retry_needed": 3, "shared_conflict": 4, "late_kill": 5,
    },
    "late_kill_case": {
        "none": 0, "retry_on_late_kill": 1, "lane3_no_late_kill_path": 2,
    },
    "gpa_eligibility": {
        "not_applicable": 0, "rob_match": 1, "cmd_low2_eq2": 2,
        "mabuf_lane3": 3, "ineligible_blocked": 4,
    },
    "shared_relation": {
        "not_applicable": 0, "same_page_same_type": 1,
        "other_page": 2, "other_type": 3,
    },
    "gpa_cause": {"normal_miss": 0, "gpa_fault": 1},
    "shared_cleanup": {
        "none": 0, "matched_fill_used": 1, "redirect_cleared": 2,
        "multihit_cleared": 3, "bypass_cleared": 4,
        "counter_full_cleared": 5, "reset_cleared": 6,
        "nonmatching_kept": 7, "counter_incremented": 8,
    },
    "public_miss_masked": {"no": 0, "yes": 1},
    "conflict_kind": {"none": 0, "other_page": 1, "other_type": 2},
    "walk_s2xlate": {
        "not_applicable": 0, "normal": 1, "only_s1": 2,
        "only_s2": 3, "two_stage": 4,
    },
    "walk_get_gpa": {"not_applicable": 0, "zero": 1, "one": 2},
    "walk_from_hw_prefetch": {
        "not_applicable": 0, "zero": 1, "one": 2,
    },
}

FILL_CODES = {
    "table_level": {"empty": 0, "partial": 1, "full": 2},
    "write_gate": {
        "written": 0, "blocked_change": 1, "blocked_fence": 2,
        "blocked_occupancy": 3, "blocked_new_need": 4,
        "blocked_gpa_return": 5,
    },
    "return_fence_overlap": {"none": 0, "overlapped": 1},
    "noqueue_check": {"not_applicable": 0, "no_late_write": 1},
    "keep_existing": {"not_applicable": 0, "existing_kept": 1},
    "replace_kind": {
        "none": 0, "first_fill": 1, "replacement": 2, "touch_update": 3,
    },
    "fence_category": {
        "none": 0, "normal": 1, "virtual": 2, "gpa": 3,
        "gpa_over_virtual": 4,
    },
    "fence_scope": {
        "not_applicable": 0, "matched": 1, "not_matched": 2,
        "asid_global_protected": 3, "gpa_rs2_set": 4, "gpa_rs2_clear": 5,
    },
    "mask_case": {
        "not_applicable": 0, "multihit_forced_clear": 1,
        "normal_clear_mask": 2, "write_selected_no_clear": 3,
    },
    "reset_event": {
        "none": 0, "valid_cleared": 1, "history_cleared": 2,
    },
}


def _code(mapping, value):
    if isinstance(value, str):
        return mapping[value]
    return value


SAMPLING_ONLY_KEYS = frozenset({
    "shared_relation", "shared_cleanup", "gpa_eligibility",
    "conflict_kind", "block_reason", "public_miss_masked",
    "priority_case", "perm_case", "gpa_exclude",
})


def split_eval_kwargs(kwargs):
    eval_kw = {
        k: v for k, v in kwargs.items() if k not in SAMPLING_ONLY_KEYS
    }
    sample_kw = {
        k: v for k, v in kwargs.items() if k in SAMPLING_ONLY_KEYS
    }
    return eval_kw, sample_kw


def _cov(env):
    return getattr(env, "coverage", None)


def table_level_of(entries) -> str:
    n = len(entries or [])
    if n == 0:
        return "empty"
    if n >= 48:
        return "full"
    return "partial"


def merge_vectors(*parts):
    out = {}
    for part in parts:
        if part:
            out.update(part)
    return out


def lane_off_overrides():
    return {f"io_requestor_{lane}_req_valid": 0 for lane in LANES}


async def configure(env, ctx):
    """Install a stable Context and flush its two-stage delay via reset."""
    env.clear_context()
    env.set_context(**ctx)
    reset = await env.reset()
    assert reset["startup_satisfied"] is True
    assert reset["async_valid"] == [0, 0, 0, 0]
    assert reset["startup_valid"] == []
    return reset


async def switch_context(env, ctx, idle_cycles=2):
    """Change Context mid-test and flush the two-stage CSR delay."""
    env.clear_context()
    env.set_context(**ctx)
    return await env.idle(idle_cycles)


async def drive_cycle(env, requests=None, ret=None, extra=None):
    """Drive one cycle with zero or more lane requests and an optional Return."""
    overrides = lane_off_overrides()
    if requests:
        lanes = [int(r["lane"]) for r in requests]
        if len(set(lanes)) != len(lanes):
            raise ValueError(f"duplicate lanes in one cycle: {lanes}")
        for req in requests:
            overrides.update(model.request_port_fields(req))
    if ret is not None:
        overrides.update(model.return_port_fields(ret))
    if extra:
        overrides.update(extra)
    return await env.step(overrides)


def lane_values(record, lane, fields):
    out = {}
    for field in fields:
        port = f"io_requestor_{lane}_{field}"
        out[field] = record.outputs[port].as_int()
    return out


def response_map(env, record, lane, fields):
    resp = env.lane_response(record, lane)
    return {field: resp.values[field] for field in fields}


def expected_map(ev, fields):
    return {field: ev[field] for field in fields}


def make_entry(vaddr, ppn, *, s2xlate=0, s1_pbmt=0, s2_pbmt=0,
               vmid=0, asid=0, g=0,
               s1_r=1, s1_w=1, s1_x=1, s1_u=1, s1_a=1, s1_d=1,
               s1_v=1, s1_pf=0, s1_af=0,
               s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
               s2_gpf=0, s2_gaf=0, getGpa=0, fromHwPrefetch=0):
    """Build a level-0 entry / Return matching ``vaddr`` (and ppn)."""
    vpn = (vaddr >> 12) & model.mask(38)
    k = vpn & 7
    ppn_low = [0] * 8
    ppn_low[k] = ppn & 7
    s1_ppn = (ppn >> 3) & model.mask(41)
    s1_tag = (vpn >> 3) & model.mask(35)
    s2_tag = vpn & model.mask(38)
    return model.make_return(
        s2xlate=s2xlate,
        getGpa=getGpa,
        fromHwPrefetch=fromHwPrefetch,
        s1_tag=s1_tag,
        s1_asid=asid,
        s1_vmid=vmid,
        s1_n=0,
        s1_pbmt=s1_pbmt,
        s1_perm_d=s1_d,
        s1_perm_a=s1_a,
        s1_perm_g=g,
        s1_perm_u=s1_u,
        s1_perm_x=s1_x,
        s1_perm_w=s1_w,
        s1_perm_r=s1_r,
        s1_level=0,
        s1_v=s1_v,
        s1_ppn=s1_ppn,
        s1_addr_low=k,
        s1_pf=s1_pf,
        s1_af=s1_af,
        s1_ppn_low=ppn_low,
        s1_valididx=(1 << k),
        s1_pteidx=(1 << k),
        s2_tag=s2_tag,
        s2_vmid=vmid,
        s2_n=0,
        s2_pbmt=s2_pbmt,
        s2_ppn=ppn & model.mask(38),
        s2_perm_d=s2_d,
        s2_perm_a=s2_a,
        s2_perm_x=s2_x,
        s2_perm_w=s2_w,
        s2_perm_r=s2_r,
        s2_level=0,
        s2_gpf=s2_gpf,
        s2_gaf=s2_gaf,
    )


# ---------------------------------------------------------------------------
# Functional coverage sampling (same consumption path as comparison)
# ---------------------------------------------------------------------------

def _map_gpf_ms(ctx, req, ev, *, last_redirect_match=False,
                matched_gpa_result=False):
    return bool(
        ev["has_gpf"]
        and not ev["bypass_hit"]
        and ev["s2xlate"] != 2
        and not req.get("fromHwPrefetch", 0)
        and not last_redirect_match
        and not matched_gpa_result
    )


def _classify_perm(ctx, req, sel, chk):
    if sel is None or not chk["translateEnable"]:
        return -1
    fault_keys = (
        "pf_ld", "pf_st", "pf_instr", "gpf_ld", "gpf_st", "gpf_instr",
        "af_ld", "af_st", "af_instr",
    )
    if not any(chk[k] for k in fault_keys):
        return "allowed"
    perms = model.perms_from_sel(sel)
    mode = ctx["priv_spvp"] if req["hyperinst"] else ctx["priv_dmode"]
    active = req.get("req_valid", 1) == 1 and not req["kill"]
    is_virt = bool(ctx["priv_virt"]) or (active and bool(req["hyperinst"]))
    sum_bit = ctx["priv_vsum"] if is_virt else ctx["priv_sum"]
    cmd = req["cmd"] & 0x7
    is_st = (cmd & 0x3) == 1 or cmd == 5
    is_inst = (cmd & 0x3) == 2
    if perms.get("perm_af") or perms.get("g_af"):
        return "ad_missing"
    if not is_st and not is_inst and not perms.get("perm_a"):
        return "ad_missing"
    if is_st and (not perms.get("perm_a") or not perms.get("perm_d")):
        return "ad_missing"
    if is_inst and not perms.get("perm_a"):
        return "ad_missing"
    if req["hlvx"]:
        return "hlvx_denied"
    if mode == 1 and perms.get("perm_u") and not sum_bit:
        return "sum_mxr_denied"
    if mode == 0 and not perms.get("perm_u"):
        return "priv_denied"
    mxr = ctx["priv_mxr"] or (is_virt and ctx["priv_vmxr"])
    if ((cmd & 0x3) == 0 and not req["hlvx"] and perms.get("perm_x")
            and not perms.get("perm_w") and not perms.get("perm_r")
            and not mxr):
        return "sum_mxr_denied"
    return "cmd_denied"


def _classify_priority(ctx, req, ev, sel, pre, *, gpf_ms):
    translate = model.access_translate_enable(ctx, req)
    if pre["prefault_any"] and (gpf_ms or (translate and not ev["hit"])):
        return "precheck_masks_miss"
    if ev["excp_0_af_ld"] or ev["excp_0_af_st"]:
        if sel is not None:
            perms = model.perms_from_sel(sel)
            p2 = dict(perms)
            p2["perm_af"] = 0
            p2["g_af"] = 0
            chk2 = model.access_check(ctx, req, p2)
            if any(chk2[k] for k in (
                    "pf_ld", "pf_st", "pf_instr",
                    "gpf_ld", "gpf_st", "gpf_instr")):
                return "af_over_pf"
        return "none"
    if ev["s2xlate"] == 3 and (ev["excp_0_pf_ld"] or ev["excp_0_pf_st"]):
        if sel is not None:
            perms = model.perms_from_sel(sel)
            if perms.get("g_pf"):
                return "pf_over_gpf"
    return "none"


def sample_map_event(env, ctx, req, ev, *, ret=None, entries=None,
                     last_redirect_match=False, matched_gpa_result=False,
                     priority_case=None, perm_case=None, gpa_exclude=None):
    """Sample COV-MAP once for one real response observation."""
    cov = _cov(env)
    if cov is None:
        return
    mode = ctx["priv_spvp"] if req.get("hyperinst") else ctx["priv_dmode"]
    if mode == 0:
        priv = "u"
    elif mode == 1:
        priv = "s"
    else:
        priv = -1
    translate = model.access_translate_enable(ctx, req)
    s2 = ev["s2xlate"]
    if not translate:
        xlate_mode = "off"
        addr_kind = "direct"
    else:
        xlate_mode = {
            0: "normal", 1: "only_s1", 2: "only_s2", 3: "two_stage",
        }[s2]
        if ev["bypass_hit"] and ev["table_hit"]:
            addr_kind = "table_and_bypass"
        elif ev["bypass_hit"]:
            addr_kind = "bypass_hit"
        elif ev["table_hit"]:
            addr_kind = "table_hit"
        else:
            addr_kind = "miss"
    if ev["excp_0_pf_ld"] or ev["excp_0_pf_st"]:
        excp_kind = "pf"
    elif ev["excp_0_gpf_ld"] or ev["excp_0_gpf_st"]:
        excp_kind = "gpf"
    elif ev["excp_0_af_ld"] or ev["excp_0_af_st"]:
        excp_kind = "af"
    else:
        excp_kind = "none"
    pre = model.precheck(ctx, req)
    if not req.get("checkfullva", 0):
        precheck_case = "disabled"
    elif pre["prefault_pf"]:
        precheck_case = "pf_bound"
    elif pre["prefault_gpf"]:
        precheck_case = "gpf_bound"
    elif pre["prefault_af"]:
        precheck_case = "af_bound"
    else:
        precheck_case = "ok"
    fast_miss = "yes" if ev["fastMiss"] else "no"
    gpf_ms = _map_gpf_ms(
        ctx, req, ev, last_redirect_match=last_redirect_match,
        matched_gpa_result=matched_gpa_result)
    if gpf_ms:
        internal_cause = "gpa_fault"
    elif translate and not ev["hit"]:
        internal_cause = "table_miss"
    else:
        internal_cause = "none"
    if gpa_exclude is None:
        if ev["has_gpf"] and not gpf_ms:
            if ev["bypass_hit"]:
                gpa_exclude = "bypass"
            elif s2 == 2:
                gpa_exclude = "only_s2"
            elif req.get("fromHwPrefetch", 0):
                gpa_exclude = "hw_prefetch"
            elif last_redirect_match:
                gpa_exclude = "redirect"
            elif matched_gpa_result:
                gpa_exclude = "matched_result"
            else:
                gpa_exclude = "not_applicable"
        else:
            gpa_exclude = "not_applicable"
    sel = None
    if ev["bypass_hit"]:
        sel = ret
    elif ev["table_hit"] and entries is not None:
        sel = model.table_hit(ctx, req, entries)
    if perm_case is None:
        if sel is None or not translate:
            perm_case = -1
        else:
            perms = model.perms_from_sel(sel)
            chk = model.access_check(ctx, req, perms)
            perm_case = _classify_perm(ctx, req, sel, chk)
    if priority_case is None:
        priority_case = _classify_priority(ctx, req, ev, sel, pre,
                                           gpf_ms=gpf_ms)
    cov.sample_map(
        lane=int(req["lane"]),
        priv=_code(MAP_CODES["priv"], priv),
        xlate_mode=_code(MAP_CODES["xlate_mode"], xlate_mode),
        addr_kind=_code(MAP_CODES["addr_kind"], addr_kind),
        excp_kind=_code(MAP_CODES["excp_kind"], excp_kind),
        precheck_case=_code(MAP_CODES["precheck_case"], precheck_case),
        perm_case=_code(MAP_CODES["perm_case"], perm_case),
        priority_case=_code(MAP_CODES["priority_case"], priority_case),
        fast_miss=_code(MAP_CODES["fast_miss"], fast_miss),
        internal_cause=_code(MAP_CODES["internal_cause"], internal_cause),
        gpa_exclude=_code(MAP_CODES["gpa_exclude"], gpa_exclude),
    )


def sample_walk_event(env, ctx, req, ev, record, *, lane=None,
                      shared_block=False, prev_return_block=False,
                      matched_return_current=False, prev_raw_valid=False,
                      last_redirect_match=False, matched_gpa_result=False,
                      rob_pending=(0, 0, 0),
                      block_reason=None, shared_relation=None,
                      shared_cleanup=None, gpa_eligibility=None,
                      conflict_kind=None, public_miss_masked=None):
    """Sample COV-WALK once for one real response observation."""
    cov = _cov(env)
    if cov is None:
        return
    lane = int(req["lane"]) if lane is None else int(lane)
    walk_valid = record.outputs[f"io_ptw_req_{lane}_valid"].as_int()
    retry = record.outputs[f"io_tlbreplay_{lane}"].as_int()
    dispatch = "walk" if walk_valid else ("retry" if retry else "idle")
    accepted = req.get("req_valid", 1) == 1 and not req["kill"]
    translate = model.access_translate_enable(ctx, req)
    gpf_ms = _map_gpf_ms(
        ctx, req, ev, last_redirect_match=last_redirect_match,
        matched_gpa_result=matched_gpa_result)
    if not accepted:
        candidate_cause = "none"
    elif gpf_ms:
        candidate_cause = "gpa_fault"
    elif translate and not ev["hit"]:
        candidate_cause = "table_miss"
    else:
        candidate_cause = "none"
    if candidate_cause == "gpa_fault":
        gpa_cause = "gpa_fault"
    elif candidate_cause == "table_miss":
        gpa_cause = "normal_miss"
    else:
        gpa_cause = -1
    late_kill = bool(
        lane < 3 and req.get("req_kill", 0) and prev_raw_valid)
    triplet = (
        req["debug_robIdx_flag"],
        req["debug_robIdx_value"],
        req["debug_robIdx_isFormer"],
    )
    can_get_gpa = bool(
        triplet == tuple(rob_pending)
        or (req["cmd"] & 0x3) == 2
        or (lane == 3 and req.get("frm_mabuf", 0))
    )
    if block_reason is None:
        if retry:
            if late_kill:
                block_reason = "late_kill"
            elif matched_return_current:
                block_reason = "matched_return_current"
            elif shared_block:
                block_reason = "shared_conflict"
            elif gpf_ms and accepted and not req.get("req_kill", 0) \
                    and not can_get_gpa:
                block_reason = "retry_needed"
            elif prev_return_block:
                block_reason = "matched_return_prev"
            else:
                block_reason = "none"
        else:
            block_reason = "none"
    if late_kill:
        late_kill_case = "retry_on_late_kill"
    elif lane == 3 and prev_raw_valid:
        late_kill_case = "lane3_no_late_kill_path"
    else:
        late_kill_case = "none"
    if gpa_eligibility is None:
        if not gpf_ms:
            gpa_eligibility = "not_applicable"
        elif triplet == tuple(rob_pending):
            gpa_eligibility = "rob_match"
        elif (req["cmd"] & 0x3) == 2:
            gpa_eligibility = "cmd_low2_eq2"
        elif lane == 3 and req.get("frm_mabuf", 0):
            gpa_eligibility = "mabuf_lane3"
        else:
            gpa_eligibility = "ineligible_blocked"
    if shared_relation is None:
        shared_relation = "not_applicable"
    if shared_cleanup is None:
        shared_cleanup = "none"
    if public_miss_masked is None:
        pre = model.precheck(ctx, req)
        would_miss = gpf_ms or (translate and not ev["hit"])
        public_miss_masked = "yes" if (
            pre["prefault_any"] and would_miss) else "no"
    if conflict_kind is None:
        conflict_kind = "none"
    if not walk_valid:
        walk_s2xlate = "not_applicable"
        walk_get_gpa = "not_applicable"
        walk_from_hw_prefetch = "not_applicable"
    else:
        walk_s2xlate = {
            0: "normal", 1: "only_s1", 2: "only_s2", 3: "two_stage",
        }[ev["walk_s2xlate"]]
        get_gpa = record.outputs[
            f"io_ptw_req_{lane}_bits_getGpa"].as_int()
        hw_pref = record.outputs[
            f"io_ptw_req_{lane}_bits_fromHwPrefetch"].as_int()
        walk_get_gpa = "one" if get_gpa else "zero"
        walk_from_hw_prefetch = "one" if hw_pref else "zero"
    cov.sample_walk(
        lane=lane,
        dispatch=_code(WALK_CODES["dispatch"], dispatch),
        candidate_cause=_code(
            WALK_CODES["candidate_cause"], candidate_cause),
        block_reason=_code(WALK_CODES["block_reason"], block_reason),
        late_kill_case=_code(
            WALK_CODES["late_kill_case"], late_kill_case),
        gpa_eligibility=_code(
            WALK_CODES["gpa_eligibility"], gpa_eligibility),
        shared_relation=_code(
            WALK_CODES["shared_relation"], shared_relation),
        gpa_cause=_code(WALK_CODES["gpa_cause"], gpa_cause),
        shared_cleanup=_code(
            WALK_CODES["shared_cleanup"], shared_cleanup),
        public_miss_masked=_code(
            WALK_CODES["public_miss_masked"], public_miss_masked),
        conflict_kind=_code(
            WALK_CODES["conflict_kind"], conflict_kind),
        walk_s2xlate=_code(
            WALK_CODES["walk_s2xlate"], walk_s2xlate),
        walk_get_gpa=_code(
            WALK_CODES["walk_get_gpa"], walk_get_gpa),
        walk_from_hw_prefetch=_code(
            WALK_CODES["walk_from_hw_prefetch"], walk_from_hw_prefetch),
    )


def sample_fill_event(env, *, entries=None, table_level=None, write_gate=-1,
                      return_fence_overlap="none",
                      noqueue_check="not_applicable",
                      keep_existing="not_applicable",
                      replace_kind="none", fence_category="none",
                      fence_scope="not_applicable",
                      mask_case="not_applicable", reset_event="none"):
    """Sample COV-FILL once for one write/fence/reset/requery observation."""
    cov = _cov(env)
    if cov is None:
        return
    if table_level is None:
        table_level = table_level_of(entries)
    cov.sample_fill(
        table_level=_code(FILL_CODES["table_level"], table_level),
        write_gate=_code(FILL_CODES["write_gate"], write_gate),
        return_fence_overlap=_code(
            FILL_CODES["return_fence_overlap"], return_fence_overlap),
        noqueue_check=_code(
            FILL_CODES["noqueue_check"], noqueue_check),
        keep_existing=_code(
            FILL_CODES["keep_existing"], keep_existing),
        replace_kind=_code(FILL_CODES["replace_kind"], replace_kind),
        fence_category=_code(
            FILL_CODES["fence_category"], fence_category),
        fence_scope=_code(FILL_CODES["fence_scope"], fence_scope),
        mask_case=_code(FILL_CODES["mask_case"], mask_case),
        reset_event=_code(FILL_CODES["reset_event"], reset_event),
    )


def sample_observation(env, ctx, req, ev, record, *, ret=None, entries=None,
                       **kwargs):
    """Sample MAP and WALK for one real query observation."""
    map_kwargs = {}
    for key in ("last_redirect_match", "matched_gpa_result",
                "priority_case", "perm_case", "gpa_exclude"):
        if key in kwargs:
            map_kwargs[key] = kwargs[key]
    sample_map_event(env, ctx, req, ev, ret=ret, entries=entries,
                     **map_kwargs)
    walk_kwargs = {}
    for key in ("lane", "shared_block", "prev_return_block",
                "matched_return_current", "prev_raw_valid",
                "last_redirect_match", "matched_gpa_result",
                "rob_pending", "block_reason", "shared_relation",
                "shared_cleanup", "gpa_eligibility", "conflict_kind",
                "public_miss_masked"):
        if key in kwargs:
            walk_kwargs[key] = kwargs[key]
    sample_walk_event(env, ctx, req, ev, record, **walk_kwargs)


async def write_entry(env, ctx, entries, entry, *, eligible=True,
                      coverage=None):
    """Drive a Return write and update the shadow table when the gate allows."""
    before = len(entries)
    record = await drive_cycle(env, requests=None, ret=entry)
    gate_open = model.write_gate_open(ctx, ret=entry)
    if eligible and gate_open:
        stored = dict(entry)
        stored["valid"] = 1
        entries.append(stored)
    cov_kw = dict(coverage or {})
    if "write_gate" not in cov_kw:
        if gate_open:
            cov_kw["write_gate"] = "written"
        elif entry.get("getGpa", 0):
            cov_kw["write_gate"] = "blocked_gpa_return"
        elif (ctx["satp_changed"] or ctx["vsatp_changed"]
              or ctx["hgatp_changed"] or ctx["priv_virtChanged"]):
            cov_kw["write_gate"] = "blocked_change"
        else:
            cov_kw["write_gate"] = -1
    if "replace_kind" not in cov_kw:
        if not gate_open:
            cov_kw["replace_kind"] = "none"
        elif before == 0:
            cov_kw["replace_kind"] = "first_fill"
        elif before >= 48:
            cov_kw["replace_kind"] = "replacement"
        else:
            cov_kw["replace_kind"] = "none"
    sample_fill_event(env, entries=entries, **cov_kw)
    return record


def clear_entries(entries):
    entries.clear()


async def query_cycle(env, ctx, entries, req, ret=None, **kwargs):
    """Drive a single-lane query cycle; return (record, expected_event)."""
    eval_kw, sample_kw = split_eval_kwargs(kwargs)
    record = await drive_cycle(env, requests=[req], ret=ret)
    ev = model.evaluate(ctx, req, entries=entries, ret=ret, **eval_kw)
    sample_observation(env, ctx, req, ev, record, ret=ret, entries=entries,
                       **kwargs)
    if ev["table_hit"] and model.access_translate_enable(ctx, req):
        sample_fill_event(env, entries=entries, replace_kind="touch_update")
    return record, ev


async def query_cycle_tracked(env, ctx, entries, req, ret=None, **kwargs):
    """Evaluate before driving, drive, then mirror a legal Return write."""
    eval_kw, sample_kw = split_eval_kwargs(kwargs)
    ev = model.evaluate(ctx, req, entries=entries, ret=ret, **eval_kw)
    record = await drive_cycle(env, requests=[req], ret=ret)
    sample_observation(env, ctx, req, ev, record, ret=ret, entries=entries,
                       **kwargs)
    if ev["table_hit"] and model.access_translate_enable(ctx, req):
        sample_fill_event(env, entries=entries, replace_kind="touch_update")
    if ret is not None and model.write_gate_open(ctx, ret=ret):
        stored = dict(ret)
        stored["valid"] = 1
        entries.append(stored)
    return record, ev
