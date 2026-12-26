"""Transaction-snapshot coverage observer for TLB_2.

The observer consumes the same per-cycle input payload and immutable DUT output
snapshot that the environment uses for checking.  It maintains independent
models of delayed configuration/Fence, broadcast history, table writes and GPA
occupancy only to classify coverage bins; it never feeds expected values back to
the checkers.
"""

from suites.memblock.mmu.testbenches.dtlb_store.coverage import classify_cmd

MASK36 = (1 << 36) - 1
MASK38 = (1 << 38) - 1
MASK44 = (1 << 44) - 1
MASK48 = (1 << 48) - 1
MASK50 = (1 << 50) - 1
MASK64 = (1 << 64) - 1


def _mask_vpn(vpn, level):
    if level == 1:
        return vpn & ~((1 << 9) - 1)
    if level == 2:
        return vpn & ~((1 << 18) - 1)
    return vpn


def _outputs_clear(decoded):
    for lane in (0, 1):
        if decoded[f"reply{lane}"]["valid"]:
            return False
        if decoded[f"protect{lane}"]["valid"]:
            return False
        if decoded[f"walk{lane}"]["valid"]:
            return False
    return True


def _rule_conf(query):
    cmd = int(query["cmd"]) & 0x7
    low = cmd & 0x3
    is_ld = (low == 0) and cmd != 5
    is_st = (low == 1) or cmd == 5
    is_inst = (low == 2)
    return is_ld, is_st, is_inst


def prepare_query(query, cfg):
    """Independent P-LOOKUP/P-PRECHECK preparation and precheck model."""
    fullva = int(query["fullva"]) & MASK64
    vaddr = int(query["vaddr"]) & MASK50
    virt = bool(cfg["priv_virt"] or query["hyperinst"])
    premode = int(cfg["priv_spvp"] & 0x1) if query["hyperinst"] else int(cfg["priv_dmode"])
    satp_mode = int(cfg["satp_mode"])
    vsatp_mode = int(cfg["vsatp_mode"])
    hgatp_mode = int(cfg["hgatp_mode"])
    sv39 = satp_mode == 8
    sv48 = satp_mode == 9
    vs39 = vsatp_mode == 8
    vs48 = vsatp_mode == 9
    hg39 = hgatp_mode == 8
    hg48 = hgatp_mode == 9
    prevm = (not virt) and (sv39 or sv48) and premode != 3
    pres2 = virt and (vs39 or vs48 or hg39 or hg48) and premode != 3
    if virt:
        if vsatp_mode != 0 and hgatp_mode != 0:
            s2xlate = 3
        elif vsatp_mode == 0:
            s2xlate = 2
        elif hgatp_mode == 0:
            s2xlate = 1
        else:
            s2xlate = 0
    else:
        s2xlate = 0
    translate_enable = prevm or pres2
    if premode == 3:
        pmm = int(cfg["pmm_mseccfg"])
    elif (virt and cfg["priv_vmxr"]) or cfg["priv_mxr"]:
        pmm = 0
    elif (not virt) and premode == 1:
        pmm = int(cfg["pmm_menvcfg"])
    elif virt and premode == 1:
        pmm = int(cfg["pmm_henvcfg"])
    elif query["hyperinst"] and int(cfg["priv_imode"]) == 0:
        pmm = int(cfg["pmm_hstatus"])
    elif premode == 0:
        pmm = int(cfg["pmm_senvcfg"])
    else:
        pmm = 0
    sign_path = prevm or (pres2 and vsatp_mode != 0)
    if pmm == 2:
        eff = fullva & ((1 << 57) - 1)
        if sign_path and ((fullva >> 56) & 1):
            eff |= ((1 << 7) - 1) << 57
        eff &= MASK64
    elif pmm == 3:
        eff = fullva & ((1 << 48) - 1)
        if sign_path and ((fullva >> 47) & 1):
            eff |= ((1 << 16) - 1) << 48
        eff &= MASK64
    else:
        eff = fullva
    check = bool(query["valid"] and query["checkfullva"])
    base_en = prevm or pres2
    pf48 = eff != (((1 << 16) - 1) * ((eff >> 47) & 1) | (eff & MASK48))
    pf39 = eff != (((1 << 25) - 1) * ((eff >> 38) & 1) | (eff & ((1 << 39) - 1)))
    if base_en and s2xlate != 2:
        if s2xlate in (1, 3):
            pf_raw = pf48 if vs48 else (vs39 and pf39)
        else:
            pf_raw = pf48 if sv48 else (sv39 and pf39)
    else:
        pf_raw = False
    pf = check and base_en and s2xlate != 2 and bool(pf_raw)
    if base_en and s2xlate == 2:
        if hg48:
            gpf_raw = (eff >> 50) != 0
        else:
            gpf_raw = hg39 and ((eff >> 41) != 0)
    else:
        gpf_raw = False
    gpf = check and base_en and s2xlate == 2 and bool(gpf_raw)
    af = check and (not base_en) and ((eff >> 48) != 0)
    if pf:
        fault = "pf_l1_noncanonical"
    elif gpf:
        fault = "gpf_l2_high"
    elif af:
        fault = "af_untranslated"
    else:
        fault = "none"
    if premode == 3 or not translate_enable:
        mode = "disabled"
    elif s2xlate == 3:
        mode = "two_stage"
    elif s2xlate == 1:
        mode = "sv39_only" if vs39 else "sv48_only"
    elif s2xlate == 2:
        mode = "sv39_only" if hg39 else "sv48_only"
    else:
        if sv39:
            mode = "sv39_only"
        elif sv48:
            mode = "sv48_only"
        else:
            mode = "disabled"
    if pmm == 2:
        pmm_sel = "low57"
    elif pmm == 3:
        pmm_sel = "low48"
    else:
        pmm_sel = "no_mask"
    if pmm in (2, 3):
        ext = "sign_extended" if sign_path else "zero_extended"
    else:
        ext = "sign_extended" if translate_enable else "zero_extended"
    return {
        "vaddr": vaddr,
        "fullva": fullva,
        "eff": eff,
        "vpn": (vaddr >> 12) & ((1 << 38) - 1),
        "virt": virt,
        "premode": premode,
        "s2xlate": s2xlate,
        "translate_enable": translate_enable,
        "pmm": pmm,
        "pmm_sel": pmm_sel,
        "fullva_ext": ext,
        "mode": mode,
        "fault": fault,
        "cmd_class": classify_cmd(query["cmd"]),
    }


def _return_vpn(ret, stage):
    if stage == 2:
        return int(ret["s2_entry_tag"]) & ((1 << 38) - 1)
    tag = int(ret["s1_entry_tag"]) & ((1 << 35) - 1)
    low = int(ret["s1_addr_low"]) & 0x7
    return ((tag << 3) | low) & ((1 << 38) - 1)


def _match_broadcast(qinfo, ret, cfg):
    if not ret["valid"]:
        return "no_valid_broadcast"
    if int(ret["s2xlate"]) != qinfo["s2xlate"]:
        return "mismatch_stage"
    stage = qinfo["s2xlate"]
    if stage == 2:
        level = int(ret["s2_entry_level"])
        tag = _mask_vpn(int(ret["s2_entry_tag"]) & ((1 << 38) - 1), level)
        if tag != _mask_vpn(qinfo["vpn"], level):
            return "mismatch_tag"
        if int(ret["s2_entry_vmid"]) != int(cfg["hgatp_vmid"]):
            return "mismatch_vmid"
        return "match_s2"
    level = int(ret["s1_entry_level"])
    tag = _mask_vpn(_return_vpn(ret, stage), level)
    if tag != _mask_vpn(qinfo["vpn"], level):
        return "mismatch_tag"
    applicable_asid = int(cfg["vsatp_asid"]) if stage in (1, 3) else int(cfg["satp_asid"])
    if not ret["s1_entry_perm_g"] and int(ret["s1_entry_asid"]) != applicable_asid:
        return "mismatch_asid"
    if int(ret["s1_entry_vmid"]) != int(cfg["hgatp_vmid"]):
        return "mismatch_vmid"
    if ret["s1_entry_perm_g"] and int(ret["s1_entry_asid"]) != applicable_asid:
        return "match_global_asid_exempt"
    if level > 0:
        return "match_s1_superpage"
    return "match_s1_leaf"


def _entry_matches(entry, qinfo, cfg):
    stage = qinfo["s2xlate"]
    if entry["stage"] != stage:
        return False
    vpn = qinfo["vpn"]
    if stage == 2:
        level = entry["s2_level"]
        if _mask_vpn(entry["s2_tag"], level) != _mask_vpn(vpn, level):
            return False
        return entry["s2_vmid"] == int(cfg["hgatp_vmid"])
    level = entry["s1_level"]
    if _mask_vpn(entry["s1_vpn"], level) != _mask_vpn(vpn, level):
        return False
    applicable_asid = int(cfg["vsatp_asid"]) if stage in (1, 3) else int(cfg["satp_asid"])
    if not entry["s1_g"] and entry["s1_asid"] != applicable_asid:
        return False
    if entry["s1_vmid"] != int(cfg["hgatp_vmid"]):
        return False
    return True


def _entry_from_return(ret):
    stage = int(ret["s2xlate"])
    return {
        "stage": stage,
        "s1_vpn": _return_vpn(ret, stage),
        "s1_level": int(ret["s1_entry_level"]),
        "s1_asid": int(ret["s1_entry_asid"]),
        "s1_vmid": int(ret["s1_entry_vmid"]),
        "s1_g": int(ret["s1_entry_perm_g"]),
        "s1_v": int(ret["s1_entry_v"]),
        "s1_pf": int(ret["s1_pf"]),
        "s1_af": int(ret["s1_af"]),
        "s1_pbmt": int(ret["s1_entry_pbmt"]),
        "s1_d": int(ret["s1_entry_perm_d"]),
        "s1_a": int(ret["s1_entry_perm_a"]),
        "s1_u": int(ret["s1_entry_perm_u"]),
        "s1_x": int(ret["s1_entry_perm_x"]),
        "s1_w": int(ret["s1_entry_perm_w"]),
        "s1_r": int(ret["s1_entry_perm_r"]),
        "s2_tag": int(ret["s2_entry_tag"]) & ((1 << 38) - 1),
        "s2_level": int(ret["s2_entry_level"]),
        "s2_vmid": int(ret["s2_entry_vmid"]),
        "s2_pbmt": int(ret["s2_entry_pbmt"]),
        "s2_d": int(ret["s2_entry_perm_d"]),
        "s2_a": int(ret["s2_entry_perm_a"]),
        "s2_x": int(ret["s2_entry_perm_x"]),
        "s2_w": int(ret["s2_entry_perm_w"]),
        "s2_r": int(ret["s2_entry_perm_r"]),
        "s2_gpf": int(ret["s2_gpf"]),
        "s2_gaf": int(ret["s2_gaf"]),
        "ppn": int(ret["s1_entry_ppn"]),
        "s2_ppn": int(ret["s2_entry_ppn"]),
    }


def _perm_model(cmd, cfg, qinfo, entry):
    is_ld, is_st, is_inst = _rule_conf({"cmd": cmd})
    premode = qinfo["premode"]
    s2xlate = qinfo["s2xlate"]
    translate = qinfo["translate_enable"]
    if entry is None:
        return {
            "result": "inst_not_observable" if is_inst and qinfo["fault"] != "none" else "allowed",
            "cause": "af_fault" if qinfo["fault"] == "af_untranslated" else "allow_all",
            "priority": "normal",
            "pbmt": 0,
            "pbmt_path": "translation_off" if not translate else ("two_stage_s1_nonzero" if ((s2xlate == 3) and 0) else "single_stage"),
            "nonleaf": False,
            "has_fault": qinfo["fault"] != "none",
        }
    s1_valid = translate and s2xlate != 2
    s2_valid = translate and s2xlate in (2, 3)
    s1_pf = entry["s1_pf"] if s1_valid else 0
    s1_af = entry["s1_af"] if s1_valid else 0
    s2_pf = entry["s2_gpf"] if s2_valid else 0
    s2_af = entry["s2_gaf"] if s2_valid else 0
    af = bool(s1_af or s2_af)
    s1_r = entry["s1_r"]
    s1_w = entry["s1_w"]
    s1_x = entry["s1_x"]
    s1_u = entry["s1_u"]
    s1_a = entry["s1_a"]
    s1_d = entry["s1_d"]
    s1_v = entry["s1_v"]
    s2_r = entry["s2_r"]
    s2_w = entry["s2_w"]
    s2_x = entry["s2_x"]
    s2_a = entry["s2_a"]
    s2_d = entry["s2_d"]
    mode_fail = (
        (premode == 0 and not s1_u)
        or (premode == 1 and s1_u and ((not cfg["priv_sum"]) or is_inst))
    )
    mode_ok = not mode_fail if premode in (0, 1) else True
    fake = (not s1_v) and (not s1_pf) and (not s1_af) and s1_valid
    nonleaf = (not (s1_r or s1_w or s1_x)) and s1_v and (not s1_pf) and (not s1_af) and s1_valid
    ld_perm_bad = (
        not mode_ok or not (s1_r or (cfg["priv_mxr"] and s1_x))
    )
    st_perm_bad = not mode_ok or not s1_w
    inst_perm_bad = not mode_ok or not s1_x
    ld_pf_raw = (ld_perm_bad or s1_pf or (not s1_a)) and is_ld
    st_pf_raw = (st_perm_bad or s1_pf or (not s1_a) or (not s1_d)) and is_st
    inst_pf_raw = (inst_perm_bad or s1_pf or (not s1_a)) and is_inst
    raw_s1_pf = bool((ld_pf_raw or st_pf_raw or inst_pf_raw) and s1_valid)
    has_pf = raw_s1_pf and not af and not fake and not nonleaf
    g_ld_bad = not (s2_r or (cfg["priv_vmxr"] and s2_x))
    g_st_bad = not s2_w
    g_inst_bad = not s2_x
    raw_gpf = bool(s2_valid and (
        (g_ld_bad or s2_pf or (not s2_a)) and is_ld
        or (g_st_bad or s2_pf or (not s2_a) or (not s2_d)) and is_st
        or (g_inst_bad or s2_pf or (not s2_a)) and is_inst
    ))
    gpf_out = raw_gpf and not af and not has_pf
    pf_out = has_pf and not af
    fault_valid = s1_valid or s2_valid
    af_out = af and fault_valid
    if is_inst:
        any_fault = pf_out or gpf_out or af_out or qinfo["fault"] != "none"
        result = "inst_not_observable" if any_fault else "allowed"
    elif af_out:
        result = "access_fault"
    elif pf_out:
        result = "page_fault"
    elif gpf_out:
        result = "guest_page_fault"
    else:
        result = "allowed"
    if af:
        cause = "af_fault"
    elif has_pf:
        perm_missing = (
            (is_ld and ld_perm_bad)
            or (is_st and st_perm_bad)
            or (is_inst and inst_perm_bad)
        )
        cause = "pf_perm" if perm_missing else "pf_ad"
    elif gpf_out:
        perm_missing = (
            (is_ld and g_ld_bad)
            or (is_st and g_st_bad)
            or (is_inst and g_inst_bad)
        )
        cause = "gpf_perm" if perm_missing else "gpf_ad"
    else:
        cause = "allow_all"
    if s1_valid and (fake or nonleaf) and raw_s1_pf:
        priority = "fake_or_nonleaf_l1_suppressed"
    elif af and (raw_s1_pf or raw_gpf):
        priority = "af_suppresses_pf"
    elif raw_s1_pf and raw_gpf and has_pf:
        priority = "pf_suppresses_gpf"
    else:
        priority = "normal"
    if not translate:
        pbmt_path = "translation_off"
    elif s2xlate == 3:
        pbmt_path = "two_stage_s1_nonzero" if entry["s1_pbmt"] else "two_stage_s1_zero_s2"
    else:
        pbmt_path = "single_stage"
    pbmt = 0
    if translate:
        if s2xlate == 2:
            pbmt = entry["s2_pbmt"]
        elif s2xlate == 3:
            pbmt = entry["s1_pbmt"] if entry["s1_pbmt"] else entry["s2_pbmt"]
        else:
            pbmt = entry["s1_pbmt"]
    return {
        "result": result,
        "cause": cause,
        "priority": priority,
        "pbmt": pbmt,
        "pbmt_path": pbmt_path,
        "nonleaf": bool(nonleaf or fake),
        "has_fault": bool(pf_out or gpf_out or af_out or qinfo["fault"] != "none"),
    }


class TLB2CoverageObserver:
    def __init__(self, model):
        self.model = model
        self.payload_hist = []
        self.in_reset = False
        self.reset_phase = "idle"
        self.reset_phase_for_reply = "idle"
        self.had_query = False
        self.release_cycles = 2
        self.awaiting_first_reply = False
        self.table_entries = []
        self.gpa_occ = None
        self.recent_returns = []
        self.released_recent = False
        self.multi_hit_seen = False

    def _enter_reset(self, decoded, forced_phase=None):
        if not self.in_reset:
            self.in_reset = True
            self.reset_phase = forced_phase or ("inflight" if self.had_query else "idle")
            self.release_cycles = -1
            self.awaiting_first_reply = False
            self.table_entries.clear()
            self.gpa_occ = None
            self.recent_returns.clear()
            self.released_recent = False
            self.had_query = False
            self.multi_hit_seen = False
        if _outputs_clear(decoded):
            self.model.sample_reset(
                in_flight=self.reset_phase == "inflight",
                outcome="valid_cleared",
            )

    def observe_async_reset(self, decoded):
        phase = "inflight" if self.had_query else "idle"
        self._enter_reset(decoded, forced_phase=phase)

    def observe_cycle(self, payload, decoded, cycle_index):
        if payload["reset"]:
            self._enter_reset(decoded)
            self._remember(payload)
            return
        if self.in_reset:
            self.in_reset = False
            self.reset_phase_for_reply = self.reset_phase
            self.release_cycles = -1
            self.awaiting_first_reply = True
        self.release_cycles += 1
        if self.release_cycles == 0:
            if _outputs_clear(decoded):
                self.model.sample_reset(
                    in_flight=self.reset_phase_for_reply == "inflight",
                    outcome="release_no_result",
                )
        if self.release_cycles < 2:
            if payload["query0"]["valid"] or payload["query1"]["valid"]:
                self.had_query = True
            self._remember(payload)
            return
        self._sample_cycle(payload, decoded, cycle_index)
        self._remember(payload)

    def _remember(self, payload):
        self.payload_hist.append(payload)
        if len(self.payload_hist) > 6:
            self.payload_hist = self.payload_hist[-6:]

    def _delayed_payload(self, payload):
        if len(self.payload_hist) >= 2:
            return self.payload_hist[-2]
        return payload

    def _sample_cycle(self, payload, decoded, cycle_index):
        delayed = self._delayed_payload(payload)
        delayed_cfg = delayed["config"]
        fence_delayed = bool(delayed["fence"]["valid"])
        csr_changed = any(
            int(delayed_cfg[name]) & 1
            for name in (
                "satp_changed", "vsatp_changed", "hgatp_changed",
                "priv_virt_changed",
            )
        )
        qinfos = []
        for lane in (0, 1):
            q = payload[f"query{lane}"]
            if q["valid"]:
                qinfos.append(prepare_query(q, delayed_cfg))
            else:
                qinfos.append(None)
        ret = payload["ptw_resp"]
        return_valid = bool(ret["valid"])
        match_results = []
        table_matches = []
        for lane in (0, 1):
            qinfo = qinfos[lane]
            if qinfo is None:
                match_results.append(None)
                table_matches.append([])
                continue
            match_results.append(_match_broadcast(qinfo, ret, delayed_cfg))
            table_matches.append([
                e for e in self.table_entries
                if _entry_matches(e, qinfo, delayed_cfg)
            ])
        if payload["query0"]["valid"]:
            self.had_query = True
        if payload["query1"]["valid"]:
            self.had_query = True

        self.model.sample_pipe_entry(
            req_valid_0=payload["query0"]["valid"],
            req_valid_1=payload["query1"]["valid"],
            cmd0=payload["query0"]["cmd"],
            cmd1=payload["query1"]["cmd"],
            from_hw_prefetch0=payload["query0"]["from_hw_prefetch"],
            from_hw_prefetch1=payload["query1"]["from_hw_prefetch"],
            hyperinst0=payload["query0"]["hyperinst"],
            hyperinst1=payload["query1"]["hyperinst"],
        )
        self.model.sample_pipe_response(
            resp_valid_0=decoded["reply0"]["valid"],
            resp_valid_1=decoded["reply1"]["valid"],
            pmp_valid_0=decoded["protect0"]["valid"],
            pmp_valid_1=decoded["protect1"]["valid"],
            pmp_mode_0=decoded["protect0"]["pmp_mode"],
            pmp_mode_1=decoded["protect1"]["pmp_mode"],
            kill_any=(
                (payload["query0"]["valid"] and payload["query0"]["kill"])
                or (payload["query1"]["valid"] and payload["query1"]["kill"])
            ),
            prev_req_valid_0=payload["query0"]["valid"],
            prev_req_valid_1=payload["query1"]["valid"],
            prev_from_hw_prefetch0=payload["query0"]["from_hw_prefetch"],
            prev_from_hw_prefetch1=payload["query1"]["from_hw_prefetch"],
            prev_hyperinst0=payload["query0"]["hyperinst"],
            prev_hyperinst1=payload["query1"]["hyperinst"],
        )

        gpa_pre = self.gpa_occ
        gpa_new_candidate = False
        for lane in (0, 1):
            if not decoded[f"reply{lane}"]["valid"]:
                continue
            walk = decoded[f"walk{lane}"]
            if walk["valid"] and walk["get_gpa"]:
                gpa_new_candidate = True
        precheck_ineligible = bool(
            return_valid and (
                int(ret["get_gpa"]) == 1
                or int(ret["s1_entry_v"]) == 0
                or int(ret["s1_pf"]) == 1
                or int(ret["s1_af"]) == 1
            )
        )
        if not return_valid:
            write_state = "no_return_broadcast"
        elif precheck_ineligible:
            write_state = "blocked_precheck_ineligible"
        elif gpa_pre is not None or gpa_new_candidate:
            write_state = "blocked_gpa_need"
        elif fence_delayed:
            write_state = "blocked_fence_conflict"
        elif csr_changed:
            write_state = "blocked_csr_change"
        else:
            write_state = "write_committed"
        write_committed = write_state == "write_committed"
        self.model.sample_refill_write(
            return_valid=return_valid,
            fence_delayed=fence_delayed,
            write_state=write_state,
        )

        release_events = self._release_events(
            payload, decoded, qinfos, ret, delayed_cfg, table_matches
        )
        release_name = None
        for name in (
            "release_matched_broadcast",
            "release_matched_redirect",
            "release_count_full",
            "release_multi_hit",
        ):
            if release_events.get(name):
                release_name = name
                break

        first_reply_done = False
        for lane in (0, 1):
            reply = decoded[f"reply{lane}"]
            if not reply["valid"]:
                continue
            qinfo = qinfos[lane]
            if qinfo is None:
                continue
            q = payload[f"query{lane}"]
            walk = decoded[f"walk{lane}"]
            if (self.awaiting_first_reply and not first_reply_done
                    and self.release_cycles >= 2):
                self.model.sample_reset(
                    in_flight=self.reset_phase_for_reply == "inflight",
                    outcome="first_reply_after_warmup",
                )
                self.awaiting_first_reply = False
                first_reply_done = True
            match_result = match_results[lane]
            table_hit_entries = table_matches[lane]
            table_hit = bool(table_hit_entries)
            bypass_matched = match_result.startswith("match_")
            source = self._addr_source(
                qinfo, match_result, table_hit, ret, delayed_cfg
            )
            self.model.sample_addr(
                lane=f"lane{lane}",
                source=source,
                translate_mode=qinfo["mode"],
                cmd=qinfo["cmd_class"],
                pmm_sel=qinfo["pmm_sel"],
                fullva_ext=qinfo["fullva_ext"],
            )
            public_class, suppressed = self._precheck_public(reply, qinfo)
            self.model.sample_precheck(
                lane=f"lane{lane}",
                check_enabled=bool(q["checkfullva"]),
                cmd=qinfo["cmd_class"],
                fault=qinfo["fault"],
                public_class=public_class,
                suppressed=suppressed,
            )
            if bypass_matched:
                write_state_match = (
                    "write_and_bypass" if write_committed
                    else "bypass_without_write"
                )
            elif return_valid and write_committed:
                write_state_match = "write_without_bypass"
            else:
                write_state_match = "no_write"
            if bypass_matched and table_hit:
                priority_result = "bypass_over_table"
            elif bypass_matched:
                priority_result = "bypass_only"
            elif table_hit:
                priority_result = "table_only"
            else:
                priority_result = "no_source"
            self.model.sample_match(
                lane=f"lane{lane}",
                match_result=match_result,
                write_state=write_state_match,
                priority_result=priority_result,
            )
            entry = self._chosen_entry(
                bypass_matched, table_hit_entries, ret
            )
            perm = _perm_model(q["cmd"], delayed_cfg, qinfo, entry)
            if qinfo["cmd_class"] == "inst":
                result_public = (
                    "inst_not_observable" if perm["has_fault"] else "allowed"
                )
            elif reply["af_ld"] or reply["af_st"]:
                result_public = "access_fault"
            elif reply["pf_ld"] or reply["pf_st"]:
                result_public = "page_fault"
            elif reply["gpf_ld"] or reply["gpf_st"]:
                result_public = "guest_page_fault"
            else:
                result_public = "allowed"
            nonleaf_obs = "nonleaf_vs_pte" if reply["is_for_vs_nonleaf_pte"] else "leaf_or_normal"
            self.model.sample_perm(
                lane=f"lane{lane}",
                cmd=qinfo["cmd_class"],
                result_public=result_public,
                cause=perm["cause"],
                priority=perm["priority"],
                pbmt=reply["pbmt_0"],
                pbmt_path=perm["pbmt_path"],
                nonleaf=nonleaf_obs,
            )
            walk_issue = self._walk_issue(
                q, walk, reply, qinfo, match_result, table_hit,
                gpa_pre, ret, delayed_cfg,
            )
            self.model.sample_refill_walk(
                lane=f"lane{lane}",
                issue=walk_issue,
                walk_valid=walk["valid"],
                walk_getgpa=walk["get_gpa"],
                walk_prefetch=walk["from_hw_prefetch"],
                walk_s2xlate=walk["s2xlate"],
            )
            gpaddr_source = self._gpaddr_source(
                q, qinfo, match_result, table_hit_entries, reply, ret
            )
            self.model.sample_gpaddr(
                lane=f"lane{lane}",
                source=gpaddr_source,
                cmd=qinfo["cmd_class"],
            )
            self._sample_gpa_lane(
                lane, payload, decoded, qinfo, match_result, table_hit,
                ret, delayed_cfg, gpa_pre, release_name, release_events,
            )
            self._sample_retry(lane, qinfo, reply, cycle_index)
        if release_name is not None:
            self._sample_gpa_release_event(
                release_name, payload, decoded, qinfos, ret, delayed_cfg,
                release_events,
            )
        self._update_state(
            payload, decoded, qinfos, ret, delayed_cfg, write_committed,
            release_events, release_name, cycle_index,
        )

    def _release_events(self, payload, decoded, qinfos, ret, cfg, table_matches):
        events = {
            "release_matched_broadcast": False,
            "release_matched_redirect": False,
            "release_count_full": False,
            "release_multi_hit": False,
        }
        occ = self.gpa_occ
        if occ is None:
            return events
        if ret["valid"] and int(ret["s2xlate"]) == occ["stage"]:
            stage = occ["stage"]
            vpn_ret = _return_vpn(ret, stage)
            level = int(ret["s2_entry_level"] if stage == 2 else ret["s1_entry_level"])
            if _mask_vpn(vpn_ret, level) == _mask_vpn(occ["vpn"], level):
                events["release_matched_broadcast"] = True
        redirect = payload["redirect"]
        if redirect["valid"]:
            rflag = int(redirect["rob_idx_flag"])
            rval = int(redirect["rob_idx_value"])
            rformer = int(redirect["rob_idx_is_former"])
            o_flag, o_val, o_former = occ["rob"]
            same = (o_flag == rflag) and (o_val == rval)
            cond = (
                (int(redirect["level"]) and same and o_former == rformer)
                or ((o_flag ^ rflag) ^ (1 if o_val > rval else 0))
                or (same and (not o_former) and rformer)
            )
            if cond:
                events["release_matched_redirect"] = True
        if occ["count"] >= 511:
            events["release_count_full"] = True
        for lane in (0, 1):
            if len(table_matches[lane]) >= 2:
                events["release_multi_hit"] = True
                self.multi_hit_seen = True
        return events

    def _addr_source(self, qinfo, match_result, table_hit, ret, cfg):
        fault = qinfo["fault"]
        if fault == "pf_l1_noncanonical":
            return "precheck_pf"
        if fault == "gpf_l2_high":
            return "precheck_gpf"
        if fault == "af_untranslated":
            return "precheck_af"
        if not qinfo["translate_enable"]:
            return "passthrough"
        if match_result.startswith("match_"):
            return "bypass_hit"
        if table_hit:
            return "table_hit"
        return "internal_miss"

    def _precheck_public(self, reply, qinfo):
        fault = qinfo["fault"]
        if fault == "none":
            return "none", False
        cmd = qinfo["cmd_class"]
        if cmd == "inst":
            public = "inst_not_observable"
        elif reply["pf_ld"]:
            public = "pf_ld"
        elif reply["pf_st"]:
            public = "pf_st"
        elif reply["gpf_ld"]:
            public = "gpf_ld"
        elif reply["gpf_st"]:
            public = "gpf_st"
        elif reply["af_ld"]:
            public = "af_ld"
        elif reply["af_st"]:
            public = "af_st"
        else:
            public = "none"
        suppressed = (
            reply["miss"] == 0
            and reply["is_for_vs_nonleaf_pte"] == 0
            and reply["va_need_ext"] == 0
        )
        return public, suppressed

    def _chosen_entry(self, bypass_matched, table_entries, ret):
        if bypass_matched:
            return _entry_from_return(ret)
        if table_entries:
            return table_entries[0]
        return None

    def _walk_issue(self, q, walk, reply, qinfo, match_result, table_hit,
                    gpa_pre, ret, cfg):
        if walk["valid"]:
            if walk["get_gpa"]:
                return "walk_issued_getgpa"
            if q["from_hw_prefetch"]:
                return "walk_issued_prefetch"
            return "walk_issued_normal"
        if match_result.startswith("match_") and not table_hit:
            return "suppressed_match"
        if match_result.startswith("match_") and table_hit:
            return "suppressed_match"
        if reply["miss"] == 0:
            return "no_internal_miss"
        if qinfo["fault"] != "none":
            return "no_internal_miss"
        if q["kill"]:
            return "suppressed_cancel"
        if gpa_pre is not None:
            same_stage = (gpa_pre["stage"] == qinfo["s2xlate"])
            same_page = (gpa_pre["vpn"] == qinfo["vpn"])
            if not same_stage:
                return "suppressed_gpa_occupy"
            if not same_page:
                return "suppressed_gpa_occupy"
        if not qinfo["translate_enable"]:
            return "no_internal_miss"
        if qinfo["fault"] != "none":
            return "no_internal_miss"
        return "no_internal_miss"

    def _gpaddr_source(self, q, qinfo, match_result, table_entries, reply, ret):
        fault = qinfo["fault"]
        is_ld, is_st, is_inst = _rule_conf(q)
        if fault != "none":
            if is_inst:
                return "precheck_fault_instr_low51_zero_ext"
            return "precheck_fault_processed_fullva"
        if not qinfo["translate_enable"]:
            return "no_gpa_needed"
        bypass_matched = match_result.startswith("match_")
        entry = None
        if bypass_matched:
            entry = _entry_from_return(ret)
        elif table_entries:
            entry = table_entries[0]
        if entry is None:
            return "no_gpa_needed"
        stage = qinfo["s2xlate"]
        if stage == 2:
            if is_inst or (((qinfo["fullva"] >> 12) & 1) != ((qinfo["vaddr"] >> 12) & 1)):
                return "s2_only_cross_page_fallback_zero_ext"
            return "s2_only_cross_page_fix"
        s1_r = entry["s1_r"]
        s1_w = entry["s1_w"]
        s1_x = entry["s1_x"]
        s1_v = entry["s1_v"]
        s1_pf = entry["s1_pf"]
        s1_af = entry["s1_af"]
        nonleaf = (not (s1_r or s1_w or s1_x)) and s1_v and (not s1_pf) and (not s1_af)
        if nonleaf:
            return "hit_nonleaf_index_x8"
        return "hit_leaf_offset"

    def _sample_gpa_lane(self, lane, payload, decoded, qinfo, match_result,
                         table_hit, ret, delayed_cfg, gpa_pre, release_name,
                         release_events):
        q = payload[f"query{lane}"]
        walk = decoded[f"walk{lane}"]
        reply = decoded[f"reply{lane}"]
        if walk["valid"] and walk["get_gpa"]:
            getflag = "hit_gpf_getgpa_high"
        elif walk["valid"]:
            getflag = "cold_miss_getgpa_low"
        else:
            getflag = "no_walk"
        redirect = payload["redirect"]
        if not redirect["valid"]:
            redirect_state = "no_redirect"
        elif self.gpa_occ is not None and release_events.get("release_matched_redirect"):
            redirect_state = "redirect_matched"
        else:
            redirect_state = "redirect_unmatched"
        rob_flag = int(q["rob_idx_flag"])
        rob_value = int(q["rob_idx_value"])
        rob_former = int(q["rob_idx_is_former"])
        pend = payload["rob_pending"]
        rob_match = (
            rob_flag == int(pend["flag"])
            and rob_value == int(pend["value"])
            and rob_former == int(pend["is_former"])
        )
        is_ld, is_st, is_inst = _rule_conf(q)
        dual_candidates = False
        if qinfo is not None:
            q0 = payload["query0"]
            q1 = payload["query1"]
            both_ok = (
                q0["valid"] and q1["valid"]
                and decoded["walk0"]["valid"] and decoded["walk1"]["valid"]
                and decoded["walk0"]["get_gpa"] and decoded["walk1"]["get_gpa"]
            )
            dual_candidates = bool(both_ok)
        if dual_candidates and lane == 1:
            rob_state = "dual_candidate_lane1_recorded"
        elif rob_match:
            rob_state = "rob_matched"
        elif is_inst:
            rob_state = "cmd_inst_low2_is_2"
        else:
            rob_state = "rob_not_matched"
        if gpa_pre is not None:
            if release_name is not None:
                occupy = release_name
            elif not (gpa_pre["stage"] == qinfo["s2xlate"] and gpa_pre["vpn"] == qinfo["vpn"]):
                if gpa_pre["stage"] != qinfo["s2xlate"]:
                    occupy = "blocked_other_stage"
                else:
                    occupy = "blocked_other_page"
            elif walk["valid"] and walk["get_gpa"]:
                occupy = "allocated_hit_gpf"
            else:
                occupy = "idle"
        else:
            if walk["valid"] and walk["get_gpa"]:
                occupy = "allocated_hit_gpf"
            elif self.released_recent and walk["valid"]:
                occupy = "retry_after_release"
            else:
                occupy = "idle"
        self.model.sample_gpa(
            lane=f"lane{lane}",
            getflag=getflag,
            occupy=occupy,
            rob_state=rob_state,
            redirect_state=redirect_state,
        )
        if occupy == "retry_after_release":
            self.released_recent = False

    def _sample_gpa_release_event(self, release_name, payload, decoded, qinfos,
                                  ret, cfg, release_events):
        redirect = payload["redirect"]
        if not redirect["valid"]:
            redirect_state = "no_redirect"
        elif release_events.get("release_matched_redirect"):
            redirect_state = "redirect_matched"
        else:
            redirect_state = "redirect_unmatched"
        q = payload["query0"] if payload["query0"]["valid"] else payload["query1"]
        if payload["query0"]["valid"] or payload["query1"]["valid"]:
            pend = payload["rob_pending"]
            rob_match = (
                int(q["rob_idx_flag"]) == int(pend["flag"])
                and int(q["rob_idx_value"]) == int(pend["value"])
                and int(q["rob_idx_is_former"]) == int(pend["is_former"])
            )
            is_ld, is_st, is_inst = _rule_conf(q)
            rob_state = "rob_matched" if rob_match else (
                "cmd_inst_low2_is_2" if is_inst else "rob_not_matched"
            )
        else:
            rob_state = "rob_not_matched"
        lane = "lane0" if payload["query0"]["valid"] or not payload["query1"]["valid"] else "lane1"
        self.model.sample_gpa(
            lane=lane,
            getflag="no_walk",
            occupy=release_name,
            rob_state=rob_state,
            redirect_state=redirect_state,
        )

    def _sample_retry(self, lane, qinfo, reply, cycle_index):
        hit = None
        for item in self.recent_returns:
            if (item["stage"] == qinfo["s2xlate"]
                    and item["vpn"] == qinfo["vpn"]):
                hit = item
                break
        if hit is not None:
            outcome = "retry_hit" if reply["miss"] == 0 else "retry_miss"
            self.model.sample_refill_retry(lane=f"lane{lane}", outcome=outcome)

    def _update_state(self, payload, decoded, qinfos, ret, cfg, write_committed,
                      release_events, release_name, cycle_index):
        for item in self.recent_returns:
            item["ttl"] -= 1
        self.recent_returns = [i for i in self.recent_returns if i["ttl"] > 0]
        if ret["valid"]:
            stage = int(ret["s2xlate"])
            vpn = _return_vpn(ret, stage)
            if not any(
                i["stage"] == stage and i["vpn"] == vpn
                for i in self.recent_returns
            ):
                self.recent_returns.append({"stage": stage, "vpn": vpn, "ttl": 8})
        if write_committed:
            self.table_entries.append(_entry_from_return(ret))
            if len(self.table_entries) > 64:
                self.table_entries = self.table_entries[-64:]
        occ = self.gpa_occ
        released = bool(release_name is not None)
        count_full_now = False
        if occ is not None and not released:
            if ret["valid"] and int(ret["get_gpa"]) == 1:
                occ["count"] = min(511, occ["count"] + 1)
                if occ["count"] >= 511:
                    released = True
                    release_name = "release_count_full"
                    count_full_now = True
        if released:
            was_active = occ is not None
            if count_full_now:
                self.model.sample_gpa(
                    lane="lane0",
                    getflag="no_walk",
                    occupy="release_count_full",
                    rob_state="rob_not_matched",
                    redirect_state=(
                        "redirect_matched"
                        if release_events.get("release_matched_redirect")
                        else ("no_redirect" if not payload["redirect"]["valid"] else "redirect_unmatched")
                    ),
                )
            self.gpa_occ = None
            if was_active:
                self.released_recent = True
        else:
            dual_ok = []
            for lane in (0, 1):
                w = decoded[f"walk{lane}"]
                q = payload[f"query{lane}"]
                qinfo = qinfos[lane]
                if (w["valid"] and w["get_gpa"] and qinfo is not None
                        and q["valid"] and not q["kill"]
                        and not q["from_hw_prefetch"]):
                    dual_ok.append((lane, qinfo, q))
            if dual_ok and self.gpa_occ is None and not self._allocation_blocked(payload):
                lane, qinfo, q = dual_ok[-1]
                self.gpa_occ = {
                    "vpn": qinfo["vpn"],
                    "stage": qinfo["s2xlate"],
                    "rob": (
                        int(q["rob_idx_flag"]),
                        int(q["rob_idx_value"]),
                        int(q["rob_idx_is_former"]),
                    ),
                    "count": 0,
                }

    def _allocation_blocked(self, payload):
        return False
