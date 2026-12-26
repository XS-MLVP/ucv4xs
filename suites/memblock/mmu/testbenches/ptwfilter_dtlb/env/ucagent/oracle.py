"""Independent cycle-accurate reference model for PTWFilter_1.

Expected values are derived only from the provided specification
(PTWFilter_1/component_spec.md P-ALLOC/P-ISSUE/P-RETURN/P-CLEAR and Appendix
A/B, and the design/verification specs) plus the driven test inputs. The model
never reads DUT internals or uses actual DUT output to compute an expectation.
It tracks the documented slot partitions, group round-robin history, delayed
two-stage clear pipeline, registered reply, request/response hint registers and
fast-hint bypass so tests can compare every observed cycle.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import (
    CtxInput,
    CycleInputs,
    CycleSnapshot,
    Reply,
    SubmitRequest,
)

GROUP_OF_LANE = {0: "A", 1: "A", 2: "A", 3: "A", 4: "B", 5: "B", 6: "C", 7: "C", 8: "C"}
GROUP_LANES = {"A": (0, 1, 2, 3), "B": (4, 5), "C": (6, 7, 8)}
GROUP_SIZE = {"A": 16, "B": 8, "C": 16}
GROUP_INDEX = {"A": 0, "B": 1, "C": 2}
INDEX_GROUP = {0: "A", 1: "B", 2: "C"}
# lane -> (partition base, partition size) in group-local slot numbering
PARTITION = {
    0: (0, 4),
    1: (4, 4),
    2: (8, 4),
    3: (12, 4),
    4: (0, 4),
    5: (4, 4),
    6: (0, 5),
    7: (5, 5),
    8: (10, 6),
}

LIVE_CTX = CtxInput(satp_asid=0x1234, vsatp_asid=0x5678, hgatp_vmid=0x0123)


@dataclass
class Slot:
    vpn: int
    mode: int
    gpa: int
    pf: int
    sent: bool = False
    created_satp: int = 0
    created_vsatp: int = 0
    created_vmid: int = 0
    alloc_cycle: int = 0


@dataclass
class ExpWalk:
    valid: int
    vpn: int
    mode: int
    group: Optional[str]
    idx: Optional[int]


@dataclass
class ExpHintReq:
    id: int
    full: int
    id_meaningful: bool


@dataclass
class ExpHintResp:
    valid: int
    id: int
    replay: int
    id_meaningful: bool


@dataclass
class ExpFast:
    valid: int
    id: Optional[int]
    id_meaningful: bool


@dataclass
class Expected:
    walk: ExpWalk
    fill_valid: int
    vec: Dict[str, int]
    gpa: Dict[str, Optional[int]]
    prefetch: Optional[int]
    payload_obj: Optional[Reply]
    hint_req: List[ExpHintReq]
    hint_resp: ExpHintResp
    fast: ExpFast
    a_match_count: int


def _match(reply: dict, vpn: int, mode: int, satp_asid: int, vsatp_asid: int, hgatp_vmid: int) -> bool:
    """Independent P-RETURN matching predicate for one slot key."""
    if reply["s2xlate"] != mode:
        return False
    if mode == 0:
        if not (reply["s1_entry_asid"] == satp_asid or reply["s1_entry_perm_g"]):
            return False
        tag = reply["s1_entry_tag"]
        lvl = reply["s1_entry_level"]
        m3 = ((tag >> 24) & 0x7FF) == ((vpn >> 27) & 0x7FF)
        m2 = ((tag >> 15) & 0x1FF) == ((vpn >> 18) & 0x1FF)
        m1 = ((tag >> 6) & 0x1FF) == ((vpn >> 9) & 0x1FF)
        if lvl == 3:
            return m3
        if lvl == 2:
            return m3 and m2
        if lvl == 1:
            return m3 and m2 and m1
        if reply["s1_entry_n"]:
            low = ((tag >> 1) & 0x1F) == ((vpn >> 4) & 0x1F)
        else:
            low = (tag & 0x3F) == ((vpn >> 3) & 0x3F)
        if not (m3 and m2 and m1 and low):
            return False
        if reply["s1_entry_n"]:
            return True
        return bool(reply[f"s1_valididx_{vpn & 7}"])

    if mode == 2:
        if (reply["s2_entry_vmid"] & 0xFFFF) != hgatp_vmid:
            return False
        tag = reply["s2_entry_tag"]
        lvl = reply["s2_entry_level"]
        m3 = ((tag >> 27) & 0x7FF) == ((vpn >> 27) & 0x7FF)
        m2 = ((tag >> 18) & 0x1FF) == ((vpn >> 18) & 0x1FF)
        m1 = ((tag >> 9) & 0x1FF) == ((vpn >> 9) & 0x1FF)
        if lvl == 3:
            return m3
        if lvl == 2:
            return m3 and m2
        if lvl == 1:
            return m3 and m2 and m1
        if reply["s2_entry_n"]:
            low = ((tag >> 4) & 0x1F) == ((vpn >> 4) & 0x1F)
        else:
            low = (tag & 0x1FF) == (vpn & 0x1FF)
        return m3 and m2 and m1 and low

    # modes 1 and 3
    if (reply["s1_entry_vmid"] & 0xFFFF) != hgatp_vmid:
        return False
    if not (reply["s1_entry_asid"] == vsatp_asid or reply["s1_entry_perm_g"]):
        return False
    if mode == 1:
        level = reply["s1_entry_level"]
    else:
        level = min(reply["s1_entry_level"], reply["s2_entry_level"])
    tag = reply["s1_entry_tag"]
    m3 = ((tag >> 24) & 0x7FF) == ((vpn >> 27) & 0x7FF)
    m2 = ((tag >> 15) & 0x1FF) == ((vpn >> 18) & 0x1FF)
    m1 = ((tag >> 6) & 0x1FF) == ((vpn >> 9) & 0x1FF)
    if level == 3:
        return m3
    if level == 2:
        return m3 and m2
    if level == 1:
        return m3 and m2 and m1
    if not (m3 and m2 and m1):
        return False
    if mode == 1:
        shorten = bool(reply["s1_entry_n"])
    else:
        s1n = reply["s1_entry_n"]
        s2n = reply["s2_entry_n"]
        s1_lvl_nz = reply["s1_entry_level"] != 0
        s2_lvl_nz = reply["s2_entry_level"] != 0
        shorten = bool((s1n and s2_lvl_nz) or (s2n and s1_lvl_nz) or (s1n and s2n))
    if shorten:
        return ((tag >> 1) & 0x1F) == ((vpn >> 4) & 0x1F)
    low = ((tag & 0x3F) << 3) | reply["s1_addr_low"]
    return (vpn & 0x1FF) == low


class PTWFilterModel:
    def __init__(self) -> None:
        self.slots: Dict[str, List[Optional[Slot]]] = {
            g: [None] * GROUP_SIZE[g] for g in ("A", "B", "C")
        }
        self.last_grant = 0
        self.reg1 = 0
        self.flush_now = 0
        self.ptw_resp_valid = False
        self.reg_reply: Optional[dict] = None
        self.reg_reply_obj: Optional[Reply] = None
        self.hint_req: List[Tuple[int, int]] = [(0, 0), (0, 0), (0, 0)]
        self.hint_req_meaning: List[bool] = [False, False, False]
        self.nrm_valid = 0
        self.nrm_data = (0, 0)
        self.nrm_id_meaning = False
        self.fast_valid_reg = 0
        self.fast_mask = 0

    # ---- state helpers ----
    def _find_slot(self, group: str, vpn: int, mode: int) -> Optional[int]:
        for i, s in enumerate(self.slots[group]):
            if s is not None and s.vpn == vpn and s.mode == mode:
                return i
        return None

    def _partition_full(self, group: str, lane: int) -> bool:
        base, size = PARTITION[lane]
        return all(self.slots[group][i] is not None for i in range(base, base + size))

    def _free_slot(self, group: str, lane: int) -> int:
        base, size = PARTITION[lane]
        for i in range(base, base + size):
            if self.slots[group][i] is None:
                return i
        raise RuntimeError("partition is full")

    def _match_indices(self, ctx: CtxInput) -> Dict[str, List[int]]:
        result: Dict[str, List[int]] = {"A": [], "B": [], "C": []}
        if not self.ptw_resp_valid or self.reg_reply is None:
            return result
        for g in ("A", "B", "C"):
            for i, s in enumerate(self.slots[g]):
                if s is not None and _match(
                    self.reg_reply,
                    s.vpn,
                    s.mode,
                    ctx.satp_asid,
                    ctx.vsatp_asid,
                    ctx.hgatp_vmid,
                ):
                    result[g].append(i)
        return result

    def _compute_allocations(self, inputs: CycleInputs):
        ctx = inputs.ctx
        reply = self.reg_reply if self.ptw_resp_valid else None
        req_by_lane = {r.lane: r for r in inputs.submits}
        allocs = []
        hint_out = [(0, 0), (0, 0), (0, 0)]
        hint_meaning = [False, False, False]
        all_lane_res = {}
        for g in ("A", "B", "C"):
            lanes = GROUP_LANES[g]
            lane_res = {}
            for lane in lanes:
                req = req_by_lane.get(lane)
                if req is None:
                    vpn, mode, valid = 0, 0, 0
                else:
                    vpn, mode, valid = req.vpn, req.mode, 1
                lower = None
                for l2 in lanes:
                    if l2 == lane:
                        break
                    r2 = req_by_lane.get(l2)
                    if r2 is not None and r2.vpn == vpn and r2.mode == mode:
                        lower = l2
                        break
                existing = self._find_slot(g, vpn, mode)
                pfull = self._partition_full(g, lane)
                overlap = bool(
                    reply is not None
                    and _match(
                        reply,
                        vpn,
                        mode,
                        ctx.satp_asid,
                        ctx.vsatp_asid,
                        ctx.hgatp_vmid,
                    )
                )
                if lower is not None:
                    lr = lane_res[lower]
                    canenq = lr["canenq"]
                    enqidx = lr["enqidx"]
                    enqvalid = False
                    full_flag = int((not canenq) or overlap)
                    id_meaning = lr["id_meaning"]
                else:
                    canenq = not pfull
                    if (not valid) or overlap or existing is not None or pfull:
                        enqvalid = False
                    else:
                        enqvalid = True
                    if enqvalid:
                        enqidx = self._free_slot(g, lane)
                        id_meaning = True
                    else:
                        enqidx = existing if existing is not None else 0
                        id_meaning = bool(valid and existing is not None)
                    full_flag = int((not canenq) or overlap)
                lane_res[lane] = {
                    "enqvalid": enqvalid,
                    "enqidx": enqidx,
                    "canenq": canenq,
                    "full": full_flag,
                    "id_meaning": id_meaning,
                }
                if enqvalid:
                    allocs.append((g, lane, enqidx, req))
            all_lane_res.update(lane_res)
            if g == "A":
                for k in (0, 1, 2):
                    hint_out[k] = (lane_res[k]["enqidx"], lane_res[k]["full"])
                    hint_meaning[k] = lane_res[k]["id_meaning"]
        return allocs, hint_out, hint_meaning, all_lane_res

    def expected(self, snapshot: CycleSnapshot) -> Expected:
        ctx = snapshot.inputs.ctx
        # walk candidate
        cand = {}
        for g in ("A", "B", "C"):
            for i, s in enumerate(self.slots[g]):
                if s is not None and not s.sent:
                    cand[g] = (i, s)
                    break
        order = [
            INDEX_GROUP[(self.last_grant + 1) % 3],
            INDEX_GROUP[(self.last_grant + 2) % 3],
            INDEX_GROUP[self.last_grant],
        ]
        wg = next((g for g in order if g in cand), None)
        if wg is None:
            walk = ExpWalk(0, 0, 0, None, None)
        else:
            wi, ws = cand[wg]
            walk = ExpWalk(1, ws.vpn, ws.mode, wg, wi)
        # fill
        matches = self._match_indices(ctx)
        vec = {g: (1 if matches[g] else 0) for g in ("A", "B", "C")}
        fill_valid = 1 if self.ptw_resp_valid and any(matches[g] for g in ("A", "B", "C")) else 0
        gpa: Dict[str, Optional[int]] = {}
        for g in ("A", "B", "C"):
            if matches[g]:
                gpa[g] = self.slots[g][matches[g][0]].gpa
            else:
                gpa[g] = None
        prefetch = None
        if fill_valid:
            for g in ("C", "B", "A"):
                if matches[g]:
                    prefetch = self.slots[g][matches[g][0]].pf
                    break
        payload_obj = self.reg_reply_obj if fill_valid else None
        hint_req = [
            ExpHintReq(self.hint_req[k][0], self.hint_req[k][1], self.hint_req_meaning[k])
            for k in range(3)
        ]
        hint_resp = ExpHintResp(
            self.nrm_valid, self.nrm_data[0], self.nrm_data[1], self.nrm_id_meaning
        )
        fast_valid = 1 if (self.fast_valid_reg and self.fast_mask != 0 and not self.flush_now) else 0
        if fast_valid:
            fast_count = bin(self.fast_mask).count("1")
            lowbit = self.fast_mask & -self.fast_mask
            fast_id = lowbit.bit_length() - 1
            fast = ExpFast(1, fast_id, fast_count == 1)
        else:
            fast = ExpFast(0, None, False)
        return Expected(
            walk=walk,
            fill_valid=fill_valid,
            vec=vec,
            gpa=gpa,
            prefetch=prefetch,
            payload_obj=payload_obj,
            hint_req=hint_req,
            hint_resp=hint_resp,
            fast=fast,
            a_match_count=len(matches["A"]),
        )

    def advance(self, snapshot: CycleSnapshot, exp: Expected) -> None:
        inputs = snapshot.inputs
        ctx = inputs.ctx
        raw = inputs.reply
        raw_valid = bool(raw is not None and raw.valid == 1)

        # pre-edge computations
        matches = self._match_indices(ctx)
        allocs, hint_out, hint_meaning, _ = self._compute_allocations(inputs)
        new_fast_mask = None
        if raw_valid:
            rd = raw.to_drive_dict()
            if rd["s2xlate"] == 2:
                fast_vpn = rd["s2_entry_tag"] & ((1 << 38) - 1)
            else:
                fast_vpn = ((rd["s1_entry_tag"] << 3) | rd["s1_addr_low"]) & ((1 << 38) - 1)
            mask = 0
            for i, s in enumerate(self.slots["A"]):
                if s is not None and s.mode == rd["s2xlate"] and s.vpn == fast_vpn:
                    mask |= 1 << i
            new_fast_mask = mask

        # mutate slots
        if self.flush_now:
            self.slots = {g: [None] * GROUP_SIZE[g] for g in ("A", "B", "C")}
        else:
            for g, idxs in matches.items():
                for i in idxs:
                    self.slots[g][i] = None
            for g, lane, idx, req in allocs:
                self.slots[g][idx] = Slot(
                    vpn=req.vpn,
                    mode=req.mode,
                    gpa=req.get_gpa,
                    pf=req.from_hw_prefetch,
                    sent=False,
                    created_satp=ctx.satp_asid,
                    created_vsatp=ctx.vsatp_asid,
                    created_vmid=ctx.hgatp_vmid,
                    alloc_cycle=snapshot.cycle,
                )

        # walk handshake
        if exp.walk.valid and inputs.walk_ready and exp.walk.group is not None:
            s = self.slots[exp.walk.group][exp.walk.idx]
            if s is not None:
                s.sent = True
            self.last_grant = GROUP_INDEX[exp.walk.group]

        # normal hint registers (from pre-edge A match and registered reply valid)
        a_list = matches["A"]
        a_fill_valid = 1 if (self.ptw_resp_valid and a_list) else 0
        self.nrm_valid = a_fill_valid
        if a_fill_valid:
            self.nrm_data = (a_list[0], 1 if len(a_list) >= 2 else 0)
            self.nrm_id_meaning = len(a_list) == 1
        else:
            self.nrm_id_meaning = False

        # fast hint registers
        if new_fast_mask is not None:
            self.fast_mask = new_fast_mask
        self.fast_valid_reg = 1 if (raw_valid and not self.flush_now) else 0

        # registered reply
        if raw_valid:
            self.ptw_resp_valid = True
            self.reg_reply = raw.to_drive_dict()
            self.reg_reply_obj = raw
        else:
            self.ptw_resp_valid = False

        # request hint registers and two-stage clear pipeline
        self.hint_req = hint_out
        self.hint_req_meaning = hint_meaning
        event_t = 1 if ctx.has_event else 0
        old_reg1 = self.reg1
        self.reg1 = event_t
        self.flush_now = old_reg1


# ---------------------------------------------------------------------------
# Reply builders
# ---------------------------------------------------------------------------

_DEFAULT_EXTRA = {
    "s1_entry_pbmt": 2,
    "s1_entry_perm_d": 1,
    "s1_entry_perm_a": 1,
    "s1_entry_perm_u": 1,
    "s1_entry_perm_x": 1,
    "s1_entry_perm_w": 1,
    "s1_entry_perm_r": 1,
    "s1_entry_v": 1,
    "s1_entry_ppn": 0x123456789,
    "s1_pf": 0,
    "s1_af": 0,
    "s2_entry_pbmt": 1,
    "s2_entry_ppn": 0x23456789A,
    "s2_entry_perm_d": 0,
    "s2_entry_perm_a": 1,
    "s2_entry_perm_x": 1,
    "s2_entry_perm_w": 0,
    "s2_entry_perm_r": 1,
    "s2_gpf": 0,
    "s2_gaf": 0,
}


def make_reply(
    mode: int,
    vpn: int,
    *,
    s1_level: int = 3,
    s2_level: int = 3,
    s1_tag: Optional[int] = None,
    s2_tag: Optional[int] = None,
    s1_n: int = 0,
    s2_n: int = 0,
    s1_asid: int = 0,
    s1_vmid: int = 0,
    s2_vmid: int = 0,
    perm_g: int = 0,
    valididx: int = 0xFF,
    addr_low: Optional[int] = None,
    extra: Optional[dict] = None,
) -> Reply:
    if s1_tag is None:
        s1_tag = (vpn >> 3) & ((1 << 35) - 1)
    if s2_tag is None:
        s2_tag = vpn & ((1 << 38) - 1)
    if addr_low is None:
        addr_low = vpn & 0x7
    values = dict(_DEFAULT_EXTRA)
    values.update(
        {
            "s2xlate": mode,
            "s1_entry_tag": s1_tag,
            "s1_entry_asid": s1_asid,
            "s1_entry_vmid": s1_vmid,
            "s1_entry_n": s1_n,
            "s1_entry_perm_g": perm_g,
            "s1_entry_level": s1_level,
            "s1_addr_low": addr_low,
            "s2_entry_tag": s2_tag,
            "s2_entry_vmid": s2_vmid,
            "s2_entry_n": s2_n,
            "s2_entry_level": s2_level,
        }
    )
    for i in range(8):
        values[f"s1_valididx_{i}"] = (valididx >> i) & 1
    if extra:
        values.update(extra)
    return Reply.active(**values)


def ctx_with(
    base: CtxInput,
    *,
    satp_asid: Optional[int] = None,
    vsatp_asid: Optional[int] = None,
    hgatp_vmid: Optional[int] = None,
    sfence_valid: int = 0,
    satp_changed: int = 0,
    vsatp_changed: int = 0,
    hgatp_changed: int = 0,
    priv_virt_changed: int = 0,
) -> CtxInput:
    return CtxInput(
        satp_asid=base.satp_asid if satp_asid is None else satp_asid,
        vsatp_asid=base.vsatp_asid if vsatp_asid is None else vsatp_asid,
        hgatp_vmid=base.hgatp_vmid if hgatp_vmid is None else hgatp_vmid,
        sfence_valid=sfence_valid,
        satp_changed=satp_changed,
        vsatp_changed=vsatp_changed,
        hgatp_changed=hgatp_changed,
        priv_virt_changed=priv_virt_changed,
    )


def submit(lane: int, vpn: int, mode: int = 0, get_gpa: int = 0, pf: int = 0) -> SubmitRequest:
    return SubmitRequest(lane=lane, vpn=vpn, mode=mode, get_gpa=get_gpa, from_hw_prefetch=pf)


class OracleHarness:
    """Drive real DUT steps and compare with the independent model."""

    def __init__(self, env, checker) -> None:
        from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.sampling import FormalSampler

        self.env = env
        self.checker = checker
        self.model = PTWFilterModel()
        coverage = getattr(env, "coverage", None)
        self.sampler = FormalSampler(coverage) if coverage is not None else None

    async def reset(self) -> None:
        await self.env.reset()
        self.model = PTWFilterModel()
        if self.sampler is not None:
            self.sampler.reset_state()

    def _apply(self, kind: str, mid: str, args, snap: CycleSnapshot, exp: Expected) -> None:
        c = self.checker
        if kind == "walk":
            c.check_walk(
                mid,
                snap,
                valid=exp.walk.valid,
                vpn=exp.walk.vpn if exp.walk.valid else None,
                mode=exp.walk.mode if exp.walk.valid else None,
            )
        elif kind == "fill":
            c.check_fill_vector(
                mid,
                snap,
                valid=exp.fill_valid,
                vector_a=exp.vec["A"],
                vector_b=exp.vec["B"],
                vector_c=exp.vec["C"],
            )
        elif kind == "fill_payload":
            if exp.fill_valid:
                c.check_fill_payload(
                    mid,
                    snap,
                    exp.payload_obj,
                    expected_from_hw_prefetch=exp.prefetch,
                )
        elif kind == "fill_prefetch":
                expected = (exp.fill_valid, exp.prefetch if exp.fill_valid else None)
                actual = (
                    snap.fill.valid,
                    snap.fill.data["fromHwPrefetch"] if snap.fill.valid else None,
                )
                c.check(mid, expected=expected, actual=actual)
        elif kind == "fill_attrs":
            c.check_fill_attrs(
                mid,
                snap,
                expected_get_gpa={
                    "a": exp.gpa["A"],
                    "b": exp.gpa["B"],
                    "c": exp.gpa["C"],
                },
                expected_prefetch=exp.prefetch,
            )
        elif kind == "hint_req":
            lanes = args if args else (0, 1, 2)
            for lane in lanes:
                hr = exp.hint_req[lane]
                if hr.id_meaningful:
                    c.check(
                        mid,
                        expected=(hr.id, hr.full),
                        actual=(snap.hint.req_id[lane], snap.hint.req_full[lane]),
                    )
                else:
                    c.check(
                        mid,
                        expected=(hr.full,),
                        actual=(snap.hint.req_full[lane],),
                    )
        elif kind == "hint_req_raw":
            lanes = args if args else (0, 1, 2)
            for lane in lanes:
                hr = exp.hint_req[lane]
                c.check(
                    mid,
                    expected=(hr.id, hr.full),
                    actual=(snap.hint.req_id[lane], snap.hint.req_full[lane]),
                )
        elif kind == "hint_resp":
            if not exp.hint_resp.valid:
                c.check(mid, expected=(0,), actual=(snap.hint.resp_valid,))
            elif exp.hint_resp.id_meaningful:
                c.check(
                    mid,
                    expected=(1, exp.hint_resp.id, exp.hint_resp.replay),
                    actual=(
                        snap.hint.resp_valid,
                        snap.hint.resp_id,
                        snap.hint.resp_replay_all,
                    ),
                )
            else:
                c.check(
                    mid,
                    expected=(1, exp.hint_resp.replay),
                    actual=(snap.hint.resp_valid, snap.hint.resp_replay_all),
                )
        elif kind == "fast":
            if not exp.fast.valid:
                c.check(mid, expected=(0,), actual=(snap.hint.fast_valid,))
            elif exp.fast.id_meaningful:
                c.check(
                    mid,
                    expected=(1, exp.fast.id),
                    actual=(snap.hint.fast_valid, snap.hint.fast_id),
                )
            else:
                c.check(mid, expected=(1,), actual=(snap.hint.fast_valid,))
        elif kind == "accept":
            offered = snap.walk.valid
            ready = snap.inputs.walk_ready
            c.check(
                mid,
                expected=(exp.walk.valid, 1, exp.walk.valid),
                actual=(offered, ready, offered & ready),
            )
        elif kind == "quiet":
            c.check_quiet(mid, snap)
        else:
            raise ValueError(f"unknown check kind {kind!r}")

    async def step(self, inputs: CycleInputs, checks=None):
        snap = await self.env.step(inputs)
        exp = self.model.expected(snap)
        if checks:
            for item in checks:
                kind = item[0]
                mid = item[1]
                args = item[2] if len(item) > 2 else None
                self._apply(kind, mid, args, snap, exp)
        if self.sampler is not None:
            self.sampler.sample(snap, inputs, exp, self.model)
        self.model.advance(snap, exp)
        return snap, exp

    def check_snapshot(self, snap: CycleSnapshot, exp: Expected, checks) -> None:
        for item in checks:
            kind = item[0]
            mid = item[1]
            args = item[2] if len(item) > 2 else None
            self._apply(kind, mid, args, snap, exp)
