"""Cycle-level helpers for PtwCache scenario tests.

The helpers reuse the environment's bound input/output channels and the
project transaction types. They drive legal protocol phases at the falling
edge, sample pre-edge values, and then advance the rising edge explicitly so
each test can compare exact handshake cycles.
"""

from toffee import DriveStable, FallingEdge, RisingEdge

from suites.memblock.mmu.testbenches.ptwcache.transactions import Context, Refill, ReqInfo, Request, Sfence, Response


ENTRY0_KEYS = (
    "tag",
    "asid",
    "vmid",
    "n",
    "pbmt",
    "perm_d",
    "perm_a",
    "perm_g",
    "perm_u",
    "perm_x",
    "perm_w",
    "perm_r",
    "level",
    "v",
    "ppn",
    "ppn_low",
    "pf",
)

ENTRY0_KEYS_NO_PBMT = tuple(key for key in ENTRY0_KEYS if key != "pbmt")


def _ints(snapshot):
    return {name: value.as_int() for name, value in snapshot.items()}


def make_leaf_pte(
    *,
    ppn,
    v=1,
    r=1,
    w=0,
    x=0,
    u=0,
    g=0,
    a=1,
    d=1,
    pbmt=0,
    n=0,
):
    if not 0 <= ppn < (1 << 38):
        raise ValueError("ppn out of range")
    pte = 0
    for bit, value in (
        (0, v),
        (1, r),
        (2, w),
        (3, x),
        (4, u),
        (5, g),
        (6, a),
        (7, d),
    ):
        pte |= (int(bool(value)) & 1) << bit
    pte |= (ppn & ((1 << 38) - 1)) << 10
    pte |= (pbmt & 0x3) << 61
    pte |= (int(bool(n)) & 1) << 63
    return pte


def make_refill(vpn, pte, *, level="l0", source=0, s2xlate=0, ptes=None, sel_pte=None):
    entries = ptes if ptes is not None else (pte,) * 8
    selected = pte if sel_pte is None else sel_pte
    info = ReqInfo(vpn=vpn, s2xlate=s2xlate, source=source)
    return Refill(
        ptes=entries,
        level=level,
        req_info_dup=(info, info, info),
        level_dup=(0, 0, 0),
        sel_pte_dup=(selected, selected, selected),
    )


def make_middle_pte(*, ppn, v=1, pbmt=0, g=0):
    return make_leaf_pte(
        ppn=ppn,
        v=v,
        r=0,
        w=0,
        x=0,
        u=0,
        g=g,
        a=0,
        d=0,
        pbmt=pbmt,
        n=0,
    )


def make_vpn(*, tag, group, entry=0):
    return ((tag & ((1 << 29) - 1)) << 9) | ((group & 0x3F) << 3) | (entry & 0x7)


def expected_l0_hit(request, *, pte, ppn, context=None):
    context = context or Context()
    s2xlate = request.s2xlate
    asid = context.vsatp_asid if s2xlate != 0 else context.satp_asid
    g_bit = 1 if (not (s2xlate == 2) and ((pte >> 5) & 1) and (pte & 1)) else 0
    entry = {
        "tag": (request.vpn >> 3) & ((1 << 35) - 1),
        "asid": asid & 0xFFFF,
        "vmid": context.hgatp_vmid & 0x3FFF,
        "n": 0,
        "pbmt": (pte >> 61) & 0x3,
        "perm_d": (pte >> 7) & 1,
        "perm_a": (pte >> 6) & 1,
        "perm_g": g_bit,
        "perm_u": (pte >> 4) & 1,
        "perm_x": (pte >> 3) & 1,
        "perm_w": (pte >> 2) & 1,
        "perm_r": (pte >> 1) & 1,
        "level": 0,
        "v": 1,
        "ppn": (ppn >> 3) & ((1 << 35) - 1),
        "ppn_low": ppn & 0x7,
        "pf": 0,
    }
    return {
        "vpn": request.vpn,
        "s2xlate": request.s2xlate,
        "source": request.source,
        "is_first": int(request.is_first),
        "isHptwReq": int(request.is_hptw_req),
        "toHptw_id": request.hptw_id,
        "hit": 1,
        "prefetch": 0,
        "bypassed": 0,
        "toFsm_l1Hit": 0,
        "toFsm_l2Hit": 0,
        "toFsm_l3Hit": 0,
        "toFsm_stage1Hit": 0,
        "toFsm_bitmapCheck_jmp_bitmap_check": 0,
        "toFsm_bitmapCheck_toLLPTW": 0,
        "toHptw_l1Hit": 0,
        "toHptw_l2Hit": 0,
        "toHptw_l3Hit": 0,
        "toHptw_resp_gpf": 0,
        "toHptw_bypassed": 0,
        "stage1_not_super": 1,
        "stage1_entry_0": {key: entry[key] for key in ENTRY0_KEYS},
    }


def expected_middle_hit(
    request, *, level, ppn, context=None, entry_keys=ENTRY0_KEYS
):
    context = context or Context()
    asid = context.vsatp_asid if request.s2xlate != 0 else context.satp_asid
    entry = {
        "tag": (request.vpn >> 3) & ((1 << 35) - 1),
        "asid": asid & 0xFFFF,
        "vmid": context.hgatp_vmid & 0x3FFF,
        "n": 0,
        "pbmt": 0,
        "perm_d": 0,
        "perm_a": 0,
        "perm_g": 0,
        "perm_u": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 0,
        "level": level,
        "v": 1,
        "ppn": (ppn >> 3) & ((1 << 35) - 1),
        "ppn_low": ppn & 0x7,
        "pf": 0,
    }
    return {
        "vpn": request.vpn,
        "s2xlate": request.s2xlate,
        "source": request.source,
        "is_first": int(request.is_first),
        "isHptwReq": int(request.is_hptw_req),
        "toHptw_id": request.hptw_id,
        "hit": 0,
        "prefetch": 0,
        "bypassed": 0,
        "toFsm_l1Hit": 1 if level == 1 else 0,
        "toFsm_l2Hit": 1 if level == 2 else 0,
        "toFsm_l3Hit": 1 if level == 3 else 0,
        "toFsm_stage1Hit": 0,
        "toFsm_ppn": ppn,
        "toFsm_bitmapCheck_jmp_bitmap_check": 0,
        "toFsm_bitmapCheck_toLLPTW": 0,
        "toHptw_l1Hit": 0,
        "toHptw_l2Hit": 0,
        "toHptw_l3Hit": 0,
        "toHptw_resp_gpf": 0,
        "toHptw_bypassed": 0,
        "stage1_not_super": 0,
        "stage1_entry_0": {key: entry[key] for key in entry_keys},
    }


def expected_sp_hit(
    request, *, pte, ppn, level=0, prefetch=0, context=None
):
    context = context or Context()
    asid = context.vsatp_asid if request.s2xlate != 0 else context.satp_asid
    g_bit = 1 if (not (request.s2xlate == 2) and ((pte >> 5) & 1) and (pte & 1)) else 0
    entry = {
        "tag": (request.vpn >> 3) & ((1 << 35) - 1),
        "asid": asid & 0xFFFF,
        "vmid": context.hgatp_vmid & 0x3FFF,
        "n": (pte >> 63) & 1,
        "pbmt": (pte >> 61) & 0x3,
        "perm_d": (pte >> 7) & 1,
        "perm_a": (pte >> 6) & 1,
        "perm_g": g_bit,
        "perm_u": (pte >> 4) & 1,
        "perm_x": (pte >> 3) & 1,
        "perm_w": (pte >> 2) & 1,
        "perm_r": (pte >> 1) & 1,
        "level": level,
        "v": 1,
        "ppn": (ppn >> 3) & ((1 << 35) - 1),
        "ppn_low": ppn & 0x7,
        "pf": 0,
    }
    return {
        "vpn": request.vpn,
        "s2xlate": request.s2xlate,
        "source": request.source,
        "is_first": int(request.is_first),
        "isHptwReq": int(request.is_hptw_req),
        "toHptw_id": request.hptw_id,
        "hit": 1,
        "prefetch": prefetch,
        "bypassed": 0,
        "toFsm_l1Hit": 0,
        "toFsm_l2Hit": 0,
        "toFsm_l3Hit": 0,
        "toFsm_stage1Hit": 0,
        "toFsm_bitmapCheck_jmp_bitmap_check": 0,
        "toFsm_bitmapCheck_toLLPTW": 0,
        "toHptw_l1Hit": 0,
        "toHptw_l2Hit": 0,
        "toHptw_l3Hit": 0,
        "toHptw_resp_gpf": 0,
        "toHptw_bypassed": 0,
        "stage1_not_super": 0,
        "stage1_entry_0": {key: entry[key] for key in ENTRY0_KEYS},
    }


def expected_miss(request):
    return {
        "vpn": request.vpn,
        "s2xlate": request.s2xlate,
        "source": request.source,
        "is_first": int(request.is_first),
        "isHptwReq": int(request.is_hptw_req),
        "toHptw_id": request.hptw_id,
        "hit": 0,
        "prefetch": 0,
        "bypassed": 0,
        "toFsm_l1Hit": 0,
        "toFsm_l2Hit": 0,
        "toFsm_l3Hit": 0,
        "toFsm_stage1Hit": 0,
        "toFsm_bitmapCheck_jmp_bitmap_check": 0,
        "toFsm_bitmapCheck_toLLPTW": 0,
        "toHptw_l1Hit": 0,
        "toHptw_l2Hit": 0,
        "toHptw_l3Hit": 0,
        "toHptw_resp_gpf": 0,
        "toHptw_bypassed": 0,
        "stage1_not_super": 0,
    }


def response_subset(
    response,
    *,
    include_prefetch=0,
    include_hit=True,
    include_entry=True,
    include_ppn=False,
    entry_keys=ENTRY0_KEYS,
):
    actual = {
        "vpn": response.vpn,
        "s2xlate": response.s2xlate,
        "source": response.source,
        "is_first": response.is_first,
        "isHptwReq": response.isHptwReq,
        "toHptw_id": response.toHptw_id,
        "bypassed": response.bypassed,
        "toFsm_l1Hit": response.toFsm_l1Hit,
        "toFsm_l2Hit": response.toFsm_l2Hit,
        "toFsm_l3Hit": response.toFsm_l3Hit,
        "toFsm_stage1Hit": response.toFsm_stage1Hit,
        "toFsm_bitmapCheck_jmp_bitmap_check": response.toFsm_bitmapCheck_jmp_bitmap_check,
        "toFsm_bitmapCheck_toLLPTW": response.toFsm_bitmapCheck_toLLPTW,
        "toHptw_l1Hit": response.toHptw_l1Hit,
        "toHptw_l2Hit": response.toHptw_l2Hit,
        "toHptw_l3Hit": response.toHptw_l3Hit,
        "toHptw_resp_gpf": response.toHptw_resp_gpf,
        "toHptw_bypassed": response.toHptw_bypassed,
        "stage1_not_super": response.stage1_not_super,
    }
    if include_hit:
        actual["hit"] = response.hit
    if include_prefetch is not None:
        actual["prefetch"] = response.prefetch
    if include_ppn:
        actual["toFsm_ppn"] = response.toFsm_ppn
    if include_entry and response.stage1_entry:
        actual["stage1_entry_0"] = {
            key: response.stage1_entry[0][key] for key in entry_keys
        }
    return actual


class PtwCacheCycleEnv:
    """Drive and sample PtwCache cycle-by-cycle through env bundles."""

    def __init__(self, env):
        self.env = env
        self.context = Context()
        self.pbmt = (0, 0)
        self.cycle_index = 0
        self.replica_contexts = {}

    def set_context(self, context):
        self.context = context

    def set_replica_context(self, dup, context):
        self.replica_contexts[dup] = context

    def clear_replica_contexts(self):
        self.replica_contexts.clear()

    def set_pbmt(self, machine, hypervisor):
        self.pbmt = (int(bool(machine)), int(bool(hypervisor)))

    def _drive_inputs(
        self,
        *,
        req,
        refill,
        wakeup,
        sfence,
        resp_ready,
        reset,
        context,
        pbmt,
    ):
        env = self.env
        req_payload = req.payload() if req is not None else env.idle_payloads["req"]
        refill_payload = (
            refill.payload() if refill is not None else env.idle_payloads["refill"]
        )
        wakeup_payload = (
            wakeup.payload() if wakeup is not None else env.idle_payloads["wakeup"]
        )
        sfence_payload = (
            sfence.payload() if sfence is not None else env.idle_payloads["sfence"]
        )
        ctx = self.context if context is None else context
        csr_payload = ctx.payload()
        for dup, replica_ctx in self.replica_contexts.items():
            prefix = f"io_csr_dup_{dup}_"
            replica_payload = replica_ctx.payload()
            for key, value in replica_payload.items():
                if key.startswith(prefix):
                    csr_payload[key] = value
        m_pbmt, h_pbmt = self.pbmt if pbmt is None else pbmt
        env.inputs["req"].drive(req_payload)
        env.inputs["resp_ready"].drive({"io_resp_ready": int(bool(resp_ready))})
        env.inputs["refill"].drive(refill_payload)
        env.inputs["sfence"].drive(sfence_payload)
        env.inputs["csr"].drive(csr_payload)
        env.inputs["wakeup"].drive(wakeup_payload)
        env.inputs["d"].drive(env.idle_payloads["d"])
        env.control.drive(
            {
                "reset": int(bool(reset)),
                "io_csr_mPBMTE": m_pbmt,
                "io_csr_hPBMTE": h_pbmt,
            }
        )

    def _snapshot(self):
        env = self.env
        resp_snapshot = env.outputs["resp"].sample()
        perf_snapshot = env.outputs["perf"].sample()
        return {
            "resp_snapshot": resp_snapshot,
            "resp_valid": resp_snapshot["io_resp_valid"].as_int(),
            "req_ready": env.outputs["req_ready"].sample()["io_req_ready"].as_int(),
            "wakeup_ready": env.outputs["wakeup_ready"].sample()[
                "io_bitmap_wakeup_ready"
            ].as_int(),
            "l0_way_info": env.outputs["l0_way"].sample()["io_l0_way_info"].as_int(),
            "perf": {
                idx: perf_snapshot[f"io_perf_{idx}_value"].as_int()
                for idx in range(8)
            },
            "req_in": _ints(env.inputs["req"].sample()),
            "wakeup_in": _ints(env.inputs["wakeup"].sample()),
            "refill_in": _ints(env.inputs["refill"].sample()),
            "csr_in": _ints(env.inputs["csr"].sample()),
            "sfence_in": _ints(env.inputs["sfence"].sample()),
            "resp_ready_in": _ints(env.inputs["resp_ready"].sample()),
        }

    async def drive(
        self,
        *,
        req=None,
        refill=None,
        wakeup=None,
        sfence=None,
        resp_ready=0,
        reset=0,
        context=None,
        pbmt=None,
    ):
        await FallingEdge(self.env.dut.clock)
        self._drive_inputs(
            req=req,
            refill=refill,
            wakeup=wakeup,
            sfence=sfence,
            resp_ready=resp_ready,
            reset=reset,
            context=context,
            pbmt=pbmt,
        )
        await DriveStable(self.env.dut.clock)
        return self._snapshot()

    async def rise(self):
        await RisingEdge(self.env.dut.clock)

    async def step(
        self,
        *,
        req=None,
        refill=None,
        wakeup=None,
        sfence=None,
        resp_ready=0,
        reset=0,
        context=None,
        pbmt=None,
    ):
        snapshot = await self.drive(
            req=req,
            refill=refill,
            wakeup=wakeup,
            sfence=sfence,
            resp_ready=resp_ready,
            reset=reset,
            context=context,
            pbmt=pbmt,
        )
        snapshot["cycle"] = self.cycle_index
        self.cycle_index += 1
        await self.rise()
        return snapshot

    async def reset(self, cycles=2):
        await self.env.reset(cycles=cycles)
        self.context = Context()
        self.pbmt = (0, 0)
        self.replica_contexts.clear()

    async def accept_request(self, request, *, resp_ready=0, timeout=20):
        for _ in range(timeout):
            snapshot = await self.step(req=request, resp_ready=resp_ready)
            if snapshot["req_ready"]:
                return snapshot
        raise TimeoutError(f"request not accepted within {timeout} cycles")

    async def transact(self, request, *, resp_ready=1, timeout=30):
        accepted = False
        accept_cycle = None
        for _ in range(timeout):
            snapshot = await self.step(
                req=request if not accepted else None,
                resp_ready=resp_ready,
            )
            if not accepted and snapshot["req_ready"]:
                accepted = True
                accept_cycle = snapshot["cycle"]
            if snapshot["resp_valid"] and resp_ready:
                response = Response.from_snapshot(snapshot["resp_snapshot"])
                return response, accept_cycle, snapshot["cycle"], snapshot
        raise TimeoutError(
            f"transaction not completed within {timeout} cycles (accepted={accepted})"
        )

    async def transact_snapshots(self, request, *, resp_ready=1, timeout=30):
        snapshots = []
        accepted = False
        for _ in range(timeout):
            snapshot = await self.step(
                req=request if not accepted else None,
                resp_ready=resp_ready,
            )
            snapshots.append(snapshot)
            if not accepted and snapshot["req_ready"]:
                accepted = True
            if snapshot["resp_valid"] and resp_ready:
                response = Response.from_snapshot(snapshot["resp_snapshot"])
                return response, snapshots
        raise TimeoutError(
            f"transaction snapshots not completed within {timeout} cycles"
        )

    async def observe_no_response(self, *, cycles=2, resp_ready=1):
        seen = []
        for _ in range(cycles):
            snapshot = await self.step(resp_ready=resp_ready)
            if snapshot["resp_valid"]:
                seen.append(snapshot)
        return seen

    async def wait_response_valid(
        self,
        *,
        resp_ready=0,
        timeout=20,
    ):
        for _ in range(timeout):
            snapshot = await self.step(resp_ready=resp_ready)
            if snapshot["resp_valid"]:
                return snapshot
        raise TimeoutError(f"response valid not observed within {timeout} cycles")
