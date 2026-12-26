"""Reusable legal-stimulus builders and independent RAR/RAW ledgers."""

from __future__ import annotations

from typing import Mapping


def payload(env, view: str, overrides: Mapping[str, int] | None = None) -> dict[str, int]:
    """Build a complete view payload with all unspecified fields zero."""
    schema = env.ports.view_schema(view)
    result = {field: 0 for field in schema}
    if overrides:
        for field, value in overrides.items():
            if field not in schema:
                raise AssertionError(f"{view} has no field {field!r}")
            result[field] = int(value)
    return result


def decode(env, snapshot, view: str) -> dict[str, int]:
    """Decode one sampled output view from an immutable snapshot."""
    return env.checker.decode_output_view(snapshot, view)


def circ_ge(a_flag, a_val, b_flag, b_val) -> bool:
    return bool((int(a_flag) ^ int(b_flag)) ^ int(a_val >= b_val))


def circ_gt(a_flag, a_val, b_flag, b_val) -> bool:
    return bool((int(a_flag) ^ int(b_flag)) ^ int(a_val > b_val))


def rar_paddr_hash(paddr: int) -> int:
    p = [(paddr >> i) & 1 for i in range(48)]
    bits = [
        p[16] ^ p[27] ^ p[38],
        p[15] ^ p[26] ^ p[37],
        p[14] ^ p[25] ^ p[36] ^ p[47],
        p[13] ^ p[24] ^ p[35] ^ p[46],
        p[12] ^ p[23] ^ p[34] ^ p[45],
        p[11] ^ p[22] ^ p[33] ^ p[44],
        p[10] ^ p[21] ^ p[32] ^ p[43],
        p[9] ^ p[20] ^ p[31] ^ p[42],
        p[8] ^ p[19] ^ p[30] ^ p[41],
        p[7] ^ p[18] ^ p[29] ^ p[40],
        p[6] ^ p[17] ^ p[28] ^ p[39],
        p[10] ^ p[11],
        p[9] ^ p[12],
        p[8] ^ p[13],
        p[7] ^ p[14],
        p[6] ^ p[15],
    ]
    value = 0
    for bit in bits:
        value = (value << 1) | bit
    return value


def choose_paddrs(count: int, *, start: int = 0x100000) -> list[int]:
    """Choose paddr values with distinct RAR hashes and distinct 64B lines."""
    chosen: list[int] = []
    used_hashes: set[int] = set()
    used_lines: set[int] = set()
    candidate = start
    while len(chosen) < count:
        h = rar_paddr_hash(candidate)
        line = candidate >> 6
        if h not in used_hashes and line not in used_lines:
            used_hashes.add(h)
            used_lines.add(line)
            chosen.append(candidate)
        candidate += 0x40
    return chosen


def rar_req(env, lane: int, **overrides) -> dict[str, int]:
    values = {
        "req_valid": 1,
        "req_bits_robIdx_flag": 0,
        "req_bits_robIdx_value": 0,
        "req_bits_robIdx_isFormer": 0,
        "req_bits_paddr": 0,
        "req_bits_lqIdx_flag": 0,
        "req_bits_lqIdx_value": 0,
        "req_bits_dataValid": 0,
        "req_bits_nc": 0,
        "revokeLastCycle": 0,
        "revokeLastLastCycle": 0,
    }
    values.update(overrides)
    return payload(env, f"rarNukeQuery_req_{lane}", values)


def raw_query(env, lane: int, **overrides) -> dict[str, int]:
    values = {
        "req_valid": 1,
        "req_bits_robIdx_flag": 0,
        "req_bits_robIdx_value": 0,
        "req_bits_robIdx_isFormer": 0,
        "req_bits_paddr": 0,
        "req_bits_sqIdx_first_flag": 0,
        "req_bits_sqIdx_second_flag": 0,
        "req_bits_sqIdx_value": 0,
        "req_bits_dataValid": 1,
        "req_bits_mask": 0x000F,
        "req_bits_isRVC": 0,
        "req_bits_ftqPtr_flag": 0,
        "req_bits_ftqPtr_value": 0,
        "req_bits_ftqOffset": 0,
        "revokeLastCycle": 0,
        "revokeLastLastCycle": 0,
    }
    values.update(overrides)
    return payload(env, f"rawNukeQuery_req_{lane}", values)


def store_addr(env, lane: int, **overrides) -> dict[str, int]:
    values = {
        "valid": 1,
        "bits_paddr": 0,
        "bits_mask": 0x000F,
        "bits_tlbMiss": 0,
        "bits_wlineflag": 0,
        "bits_uop_robIdx_flag": 0,
        "bits_uop_robIdx_value": 0,
        "bits_uop_robIdx_isFormer": 0,
        "bits_uop_ftqPtr_flag": 0,
        "bits_uop_ftqPtr_value": 0,
        "bits_uop_ftqOffset": 0,
        "bits_uop_isRVC": 0,
    }
    values.update(overrides)
    return payload(env, f"storeAddrIn_{lane}", values)


def sq_state(env, *, st_ptr_value=0, st_ptr_first=0, st_ptr_second=0) -> dict[str, int]:
    return payload(
        env,
        "sq",
        {
            "stAddrReadySqPtr_value": st_ptr_value,
            "stAddrReadySqPtr_first_flag": st_ptr_first,
            "stAddrReadySqPtr_second_flag": st_ptr_second,
        },
    )


def enq_req(env, lane: int = 0, **overrides) -> dict[str, int]:
    values = {
        "valid": 1,
        "bits_lqIdx_flag": 0,
        "bits_lqIdx_value": 0,
        "bits_numLsElem": 1,
        "bits_robIdx_flag": 0,
        "bits_robIdx_value": 0,
        "bits_robIdx_isFormer": 0,
    }
    values.update(overrides)
    return payload(env, f"enq_req_{lane}", values)


def ldin_commit(env, lane: int = 0, **overrides) -> dict[str, int]:
    values = {
        "valid": 1,
        "bits_uop_lqIdx_flag": 0,
        "bits_uop_lqIdx_value": 0,
        "bits_updateAddrValid": 1,
        "bits_rep_info_need_rep": 0,
    }
    values.update(overrides)
    return payload(env, f"ldin_{lane}", values)


def release_payload(env, *, paddr: int, valid: int = 1) -> dict[str, int]:
    return payload(env, "release", {"valid": valid, "bits_paddr": paddr})


class RarLedger:
    """Independent RAR record/release/query ledger for chosen paddr history."""

    CAPACITY = 96

    def __init__(self):
        self.records: list[dict[str, int | bool]] = []
        self.wb_flag = 0
        self.wb_value = 0

    def need_enqueue(self, p) -> bool:
        return circ_gt(
            p["req_bits_lqIdx_flag"],
            p["req_bits_lqIdx_value"],
            self.wb_flag,
            self.wb_value,
        )

    def predict_ready(self, p) -> int:
        if p["req_valid"] == 0:
            return 1
        if not self.need_enqueue(p):
            return 1
        return 1 if len(self.records) < self.CAPACITY else 0

    def nuke_for(self, p) -> int:
        query_hash = rar_paddr_hash(p["req_bits_paddr"])
        for r in self.records:
            if not r["released"]:
                continue
            if rar_paddr_hash(r["paddr"]) != query_hash:
                continue
            rf = r["rob_flag"]
            rv = r["rob_value"]
            qf = p["req_bits_robIdx_flag"]
            qv = p["req_bits_robIdx_value"]
            if rf == qf and rv == qv:
                qualifies = (not r["rob_isFormer"]) and bool(p["req_bits_robIdx_isFormer"])
            else:
                qualifies = circ_gt(rf, rv, qf, qv)
            if qualifies:
                return 1
        return 0

    def accept(self, p, *, release_paddr: int | None = None) -> None:
        if p["req_valid"] != 1:
            return
        if self.predict_ready(p) != 1 or not self.need_enqueue(p):
            return
        released = bool(p["req_bits_nc"])
        if (
            p["req_bits_dataValid"]
            and release_paddr is not None
            and (p["req_bits_paddr"] >> 6) == (release_paddr >> 6)
        ):
            released = True
        self.records.append(
            {
                "paddr": p["req_bits_paddr"],
                "lq_flag": p["req_bits_lqIdx_flag"],
                "lq_value": p["req_bits_lqIdx_value"],
                "rob_flag": p["req_bits_robIdx_flag"],
                "rob_value": p["req_bits_robIdx_value"],
                "rob_isFormer": p["req_bits_robIdx_isFormer"],
                "released": released,
            }
        )

    def release(self, paddr: int) -> None:
        line = paddr >> 6
        for r in self.records:
            if (r["paddr"] >> 6) == line:
                r["released"] = True

    def advance_wb(self, flag: int, value: int) -> None:
        self.wb_flag = int(flag)
        self.wb_value = int(value)
        self.records = [
            r
            for r in self.records
            if not circ_ge(flag, value, r["lq_flag"], r["lq_value"])
        ]


async def rar_cycle(
    env,
    ledger: RarLedger,
    lane_payloads: Mapping[int, Mapping[str, int]],
    *,
    release_paddr: int | None = None,
    response_window: int = 4,
    coverage_classes: Mapping[int, str] | None = None,
    wrap_state: str = "normal",
):
    """Drive one RAR query cycle (optionally with release) and reconcile it."""
    updates = {
        f"rarNukeQuery_req_{lane}": dict(p) for lane, p in lane_payloads.items()
    }
    if release_paddr is not None:
        updates["release"] = release_payload(env, paddr=release_paddr)
    req_snap = await env.step(updates)
    expectations: dict[int, dict[str, int]] = {}
    for lane, p in lane_payloads.items():
        ready = ledger.predict_ready(p)
        nuke = ledger.nuke_for(p) if p["req_valid"] else 0
        obs_ready = decode(env, req_snap, f"rarNukeQuery_resp_{lane}")["req_ready"]
        expectations[lane] = {
            "req_ready": ready,
            "resp_bits_nuke": nuke,
            "observed_ready": obs_ready,
        }
    resp_snap = None
    for _ in range(response_window):
        snap = await env.step({})
        resp_snap = snap
        if all(
            decode(env, snap, f"rarNukeQuery_resp_{lane}")["resp_valid"] == 1
            for lane, p in lane_payloads.items()
            if p["req_valid"]
        ):
            break
    if coverage_classes is not None and resp_snap is not None:
        valid_lanes = [
            lane for lane, p in lane_payloads.items() if p["req_valid"]
        ]
        for lane in valid_lanes:
            label = coverage_classes.get(lane)
            if label is None:
                continue
            obs = decode(env, resp_snap, f"rarNukeQuery_resp_{lane}")
            if obs["resp_valid"] != 1:
                continue
            expected_nuke = 1 if label in ("hit_nuke", "keep_unreleased") else 0
            if obs["resp_bits_nuke"] != expected_nuke:
                continue
            env.sample_coverage(
                "rar_query",
                {
                    "query_response": label,
                    "query_batch": len(valid_lanes),
                    "query_lane": lane,
                    "wrap_state": wrap_state,
                },
            )
    for lane, p in lane_payloads.items():
        if p["req_valid"]:
            ledger.accept(p, release_paddr=release_paddr)
    return req_snap, resp_snap, expectations


async def rar_release_step(env, ledger: RarLedger, paddr: int, *, settle_cycles: int = 1):
    """Drive io_release_valid and allow the released bit to propagate."""
    await env.step({"release": release_payload(env, paddr=paddr)})
    for _ in range(settle_cycles):
        await env.step({})
    ledger.release(paddr)


async def rar_observe_no_extra(env, lanes, *, cycles: int = 3):
    for _ in range(cycles):
        snap = await env.step({})
        for lane in lanes:
            decoded = decode(env, snap, f"rarNukeQuery_resp_{lane}")
            assert decoded["resp_valid"] == 0, (
                f"unexpected extra response on lane {lane}: {decoded}"
            )


async def wait_lq_ptr(env, expected_flag: int, expected_value: int, *, max_cycles: int = 16):
    last = None
    for _ in range(max_cycles):
        snap = await env.step({})
        last = snap
        ptr = decode(env, snap, "lqDeqPtr")
        if ptr["flag"] == expected_flag and ptr["value"] == expected_value:
            return snap, ptr
    ptr = decode(env, last, "lqDeqPtr")
    raise AssertionError(
        f"lqDeqPtr observed={ptr} expected flag={expected_flag} value={expected_value}"
    )


async def collect_lq_beats(env, *, cycles: int = 10):
    beats = []
    snaps = []
    for _ in range(cycles):
        snap = await env.step({})
        snaps.append(snap)
        lq = decode(env, snap, "lqDeq")
        if lq["valid"] == 1:
            beats.append(snap)
    return beats, snaps


async def check_cr_new_completion(env, ut_check, matrix_id: str, *, cycles: int = 10):
    beats, snaps = await collect_lq_beats(env, cycles=cycles)
    assert len(beats) == 1, (
        f"{matrix_id}: expected exactly one lqDeq valid beat in {cycles} cycles, "
        f"observed {len(beats)}"
    )
    beat = beats[0]
    env.check_output_view(ut_check, matrix_id, "lqDeq", {"bits": 1, "valid": 1}, beat)
    env.check_output_view(ut_check, matrix_id, "lqDeqPtr", {"flag": 0, "value": 1}, beat)
    final = snaps[-1]
    final_lq = decode(env, final, "lqDeq")
    final_ptr = decode(env, final, "lqDeqPtr")
    assert final_lq["valid"] == 0, f"unexpected extra lqDeq after completion: {final_lq}"
    assert final_ptr == {"flag": 0, "value": 1}, f"unexpected lqDeqPtr final: {final_ptr}"


def expected_rollback(record, store) -> dict[str, int]:
    return {
        "valid": 1,
        "bits_ftqIdx_flag": record["ftq_flag"],
        "bits_ftqIdx_value": record["ftq_value"],
        "bits_ftqOffset": record["ftq_offset"],
        "bits_isRVC": record["isRVC"],
        "bits_robIdx_flag": record["rob_flag"],
        "bits_robIdx_value": record["rob_value"],
        "bits_robIdx_isFormer": record["rob_isFormer"],
        "bits_stFtqIdx_flag": store["bits_uop_ftqPtr_flag"],
        "bits_stFtqIdx_value": store["bits_uop_ftqPtr_value"],
        "bits_stFtqOffset": store["bits_uop_ftqOffset"],
        "bits_stIsRVC": store["bits_uop_isRVC"],
    }


def expected_mdp_train(record, store) -> dict[str, int]:
    return {
        "valid": 1,
        "bits_ftqIdx_value": record["ftq_value"],
        "bits_ftqOffset": record["ftq_offset"],
        "bits_isRVC": record["isRVC"],
        "bits_stFtqIdx_value": store["bits_uop_ftqPtr_value"],
        "bits_stFtqOffset": store["bits_uop_ftqOffset"],
        "bits_stIsRVC": store["bits_uop_isRVC"],
    }


def raw_valid_fields(env, snapshot) -> dict[str, int]:
    return {
        "rollback_0_valid": decode(env, snapshot, "nuke_rollback_0")["valid"],
        "rollback_1_valid": decode(env, snapshot, "nuke_rollback_1")["valid"],
        "mdpTrain_valid": decode(env, snapshot, "mdpTrain")["valid"],
    }


async def raw_wait_pulse(env, *, view: str = "nuke_rollback_0", max_cycles: int = 12):
    last = None
    for _ in range(max_cycles):
        snap = await env.step({})
        last = snap
        if decode(env, snap, view)["valid"] == 1:
            return snap, True
    return last, False


async def raw_observe_no_pulse(env, *, cycles: int = 5):
    last = None
    for _ in range(cycles):
        snap = await env.step({})
        last = snap
        fields = raw_valid_fields(env, snap)
        assert fields == {
            "rollback_0_valid": 0,
            "rollback_1_valid": 0,
            "mdpTrain_valid": 0,
        }, f"unexpected rollback/mdpTrain pulse: {fields}"
    return last


# ---------------------------------------------------------------------------
# Batch-2 Replay / Uncache / Top glue helpers
# ---------------------------------------------------------------------------


def replay_alloc(
    env,
    lane: int,
    *,
    lq_value: int = 0,
    rob_value: int = 0,
    lq_flag: int = 0,
    rob_flag: int = 0,
    rob_is_former: int = 0,
    valid: int = 1,
) -> dict[str, int]:
    return payload(
        env,
        f"lrqAlloc_{lane}",
        {
            "valid": valid,
            "bits_lqIdx_flag": lq_flag,
            "bits_lqIdx_value": lq_value,
            "bits_robIdx_flag": rob_flag,
            "bits_robIdx_isFormer": rob_is_former,
            "bits_robIdx_value": rob_value,
        },
    )


def replay_ldin(
    env,
    lane: int,
    *,
    sched_index: int,
    lq_value: int,
    rob_value: int,
    need_rep: int = 1,
    cause: int | None = None,
    nc: int = 0,
    vaddr: int = 0x100,
    mask: int = 0x000F,
    fu_op: int = 0,
    aligned_type: int = 0,
    isvec: int = 0,
    mshr_id: int = 0,
    handled_by_mshr: int = 1,
    last_beat: int = 0,
    tlb_id: int = 0,
    tlb_full: int = 0,
    special_mode_request: int = 0,
    **overrides,
) -> dict[str, int]:
    values = {
        "valid": 1,
        "bits_schedIndex": sched_index,
        "bits_rep_info_need_rep": need_rep,
        "bits_uop_lqIdx_value": lq_value,
        "bits_uop_robIdx_value": rob_value,
        "bits_vaddr": vaddr,
        "bits_mask": mask,
        "bits_uop_fuOpType": fu_op,
        "bits_alignedType": aligned_type,
        "bits_isvec": isvec,
        "bits_rep_info_mshr_id": mshr_id,
        "bits_handledByMSHR": handled_by_mshr,
        "bits_rep_info_last_beat": last_beat,
        "bits_rep_info_tlb_id": tlb_id,
        "bits_rep_info_tlb_full": tlb_full,
        "bits_specialModeRequest": special_mode_request,
        "bits_nc": nc,
        "bits_updateAddrValid": 0,
    }
    if cause is not None:
        values[f"bits_rep_info_cause_{cause}"] = 1
    values.update(overrides)
    return payload(env, f"ldin_{lane}", values)


def expected_replay_view(ldin: Mapping[str, int], *, slot: int) -> dict[str, int]:
    """Independent full replay output payload for one enqueued ldin item."""
    isvec = int(ldin["bits_isvec"])
    fu_op = int(ldin["bits_uop_fuOpType"])
    vaddr = int(ldin["bits_vaddr"])
    if isvec:
        size = int(ldin["bits_alignedType"])
        mask = int(ldin["bits_mask"]) & 0xFFFF
    else:
        size = (fu_op >> 1) & 0x7
        width_code = (fu_op >> 1) & 0x3
        base = (1, 3, 0xF, 0xFF)[width_code]
        mask = (base << (vaddr & 0xF)) & 0xFFFF
    cause0 = int(ldin["bits_rep_info_cause_0"])
    cause6 = int(ldin["bits_rep_info_cause_6"])
    handled = int(ldin["bits_handledByMSHR"])
    mshr_id = int(ldin["bits_rep_info_mshr_id"]) if handled else 0
    result = {
        "valid": 1,
        "bits_entrance": 2 if (cause0 or cause6) else 8,
        "bits_accessType_instrType": 2 if isvec else 1,
        "bits_fullva": vaddr,
        "bits_vaddr": vaddr,
        "bits_size": size,
        "bits_mask": mask,
        "bits_mshrId": mshr_id,
        "bits_replayQueueIdx": slot,
        "bits_forwardDChannel": cause6,
        "bits_uncacheReplay": cause0,
        "bits_ncReplay": cause0 & int(ldin["bits_nc"]),
    }
    uop_fields = (
        "exceptionVec_15",
        "exceptionVec_19",
        "exceptionVec_23",
        "exceptionVec_6",
        "exceptionVec_7",
        "fpWen",
        "ftqOffset",
        "ftqPtr_flag",
        "ftqPtr_value",
        "fuOpType",
        "isRVC",
        "loadWaitBit",
        "loadWaitStrict",
        "lqIdx_flag",
        "lqIdx_value",
        "pdest",
        "rfWen",
        "robIdx_flag",
        "robIdx_isFormer",
        "robIdx_value",
        "sqIdx_first_flag",
        "sqIdx_second_flag",
        "sqIdx_value",
        "storeSetHit",
        "v0Wen",
        "vecWen",
        "waitSqIdx_first_flag",
        "waitSqIdx_second_flag",
        "waitSqIdx_value",
    )
    for field in uop_fields:
        key = f"bits_uop_{field}"
        result[key] = int(ldin[key])
    return result


def replay_feedback(
    env,
    lane: int,
    *,
    sched_index: int,
    lq_value: int,
    need_rep: int = 0,
    cause: int | None = None,
    update_addr_valid: int = 0,
    **overrides,
) -> dict[str, int]:
    values = {
        "valid": 1,
        "bits_schedIndex": sched_index,
        "bits_rep_info_need_rep": need_rep,
        "bits_uop_lqIdx_value": lq_value,
        "bits_updateAddrValid": update_addr_valid,
    }
    if cause is not None:
        values[f"bits_rep_info_cause_{cause}"] = 1
    values.update(overrides)
    return payload(env, f"ldin_{lane}", values)


def uncache_ldin(
    env,
    lane: int,
    *,
    lq_value: int,
    rob_value: int,
    paddr: int,
    vaddr: int | None = None,
    fullva: int | None = None,
    nc: int = 0,
    mmio: int = 0,
    mask: int = 0x000F,
    sched_index: int = 35,
    **overrides,
) -> dict[str, int]:
    values = {
        "valid": 1,
        "bits_schedIndex": sched_index,
        "bits_rep_info_cause_0": 1,
        "bits_rep_info_need_rep": 1,
        "bits_uop_lqIdx_value": lq_value,
        "bits_uop_robIdx_value": rob_value,
        "bits_paddr": paddr,
        "bits_vaddr": paddr if vaddr is None else vaddr,
        "bits_fullva": paddr if fullva is None else fullva,
        "bits_nc": nc,
        "bits_mmio": mmio,
        "bits_mask": mask,
        "bits_updateAddrValid": 0,
    }
    values.update(overrides)
    return payload(env, f"ldin_{lane}", values)


def expected_uncache_req(ldin: Mapping[str, int], *, slot_id: int) -> dict[str, int]:
    mask = int(ldin["bits_mask"])
    paddr = int(ldin["bits_paddr"])
    mask8 = ((mask >> 8) & 0xFF) if (paddr & 0x8) else (mask & 0xFF)
    return {
        "valid": 1,
        "bits_robIdx_flag": int(ldin["bits_uop_robIdx_flag"]),
        "bits_robIdx_value": int(ldin["bits_uop_robIdx_value"]),
        "bits_robIdx_isFormer": int(ldin["bits_uop_robIdx_isFormer"]),
        "bits_cmd": 0,
        "bits_addr": paddr,
        "bits_vaddr": int(ldin["bits_vaddr"]),
        "bits_data": 0,
        "bits_mask": mask8,
        "bits_id": slot_id,
        "bits_nc": int(ldin["bits_nc"]),
        "bits_memBackTypeMM": int(ldin["bits_memBackTypeMM"]),
    }


def expected_bypass_s1(paddr: int) -> dict[str, int]:
    return {"valid": 1, "bits_paddr": int(paddr)}


def expected_bypass_s2(data: int, *, derr: int = 0, nderr: int = 0) -> dict[str, int]:
    return {
        "valid": 1,
        "bits_data": int(data) | (int(data) << 64),
        "bits_derr": int(derr),
        "bits_nderr": int(nderr),
    }


def expected_exception_info(
    ldin: Mapping[str, int], *, derr: int = 0, nderr: int = 0
) -> dict[str, int]:
    return {
        "valid": 1,
        "bits_robIdx_flag": int(ldin["bits_uop_robIdx_flag"]),
        "bits_robIdx_value": int(ldin["bits_uop_robIdx_value"]),
        "bits_robIdx_isFormer": int(ldin["bits_uop_robIdx_isFormer"]),
        "bits_exceptionVec_23": int(ldin["bits_uop_exceptionVec_23"]),
        "bits_exceptionVec_21": int(ldin["bits_uop_exceptionVec_21"]),
        "bits_exceptionVec_19": int(derr),
        "bits_exceptionVec_15": int(ldin["bits_uop_exceptionVec_15"]),
        "bits_exceptionVec_13": int(ldin["bits_uop_exceptionVec_13"]),
        "bits_exceptionVec_7": int(ldin["bits_uop_exceptionVec_7"]),
        "bits_exceptionVec_6": int(ldin["bits_uop_exceptionVec_6"]),
        "bits_exceptionVec_5": int(nderr),
        "bits_exceptionVec_4": int(ldin["bits_uop_exceptionVec_4"]),
        "bits_exceptionVec_3": int(ldin["bits_uop_exceptionVec_3"]),
        "bits_vaddr": int(ldin["bits_fullva"]),
        "bits_isHyper": int(ldin["bits_isHyper"]),
        "bits_gpaddr": int(ldin["bits_gpaddr"]),
        "bits_isForVSnonLeafPTE": int(ldin["bits_isForVSnonLeafPTE"]),
    }


def expected_nack_rollback(ldin: Mapping[str, int], *, level: int = 1) -> dict[str, int]:
    return {
        "valid": 1,
        "bits_ftqIdx_flag": int(ldin["bits_uop_ftqPtr_flag"]),
        "bits_ftqIdx_value": int(ldin["bits_uop_ftqPtr_value"]),
        "bits_ftqOffset": int(ldin["bits_uop_ftqOffset"]),
        "bits_isRVC": int(ldin["bits_uop_isRVC"]),
        "bits_level": int(level),
        "bits_robIdx_flag": int(ldin["bits_uop_robIdx_flag"]),
        "bits_robIdx_value": int(ldin["bits_uop_robIdx_value"]),
        "bits_robIdx_isFormer": int(ldin["bits_uop_robIdx_isFormer"]),
    }


def flatten_view(prefix: str, view: Mapping[str, int]) -> dict[str, int]:
    return {f"{prefix}_{name}": int(value) for name, value in view.items()}


def merge_flat(*parts: Mapping[str, int]) -> dict[str, int]:
    merged: dict[str, int] = {}
    for part in parts:
        for key, value in part.items():
            if key in merged:
                raise AssertionError(f"duplicate summary key {key!r}")
            merged[key] = int(value)
    return merged


async def wait_view_valid(env, view: str, *, updates=None, max_cycles: int = 16):
    """Step bounded cycles and return (snapshot, found) at first valid==1."""
    last = None
    for _ in range(max_cycles):
        snap = await env.step(dict(updates or {}))
        last = snap
        if decode(env, snap, view)["valid"] == 1:
            return snap, True
    return last, False


async def collect_view_valid_beats(
    env, view: str, *, updates=None, cycles: int = 8
):
    """Step bounded cycles and collect every snapshot where view.valid==1."""
    beats = []
    snaps = []
    for _ in range(cycles):
        snap = await env.step(dict(updates or {}))
        snaps.append(snap)
        if decode(env, snap, view)["valid"] == 1:
            beats.append(snap)
    return beats, snaps
