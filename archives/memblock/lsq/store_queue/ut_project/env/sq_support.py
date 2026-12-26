"""Reusable low-level transaction helpers for StoreQueue scenarios.

The helpers only drive legal input channels through StoreQueueEnv.step and
read immutable output snapshots captured by the SamplingMonitor.  Expected
values in tests are computed independently from input history / spec rules.
"""

from __future__ import annotations


_UNOBSERVED_BIN = "__unobserved__"


def _coverage_sample_keys(group_id: str) -> tuple[str, ...]:
    try:
        from ut_project.coverage import SAMPLE_KEYS
    except ImportError:  # pragma: no cover - direct module layout fallback
        from coverage import SAMPLE_KEYS
    return SAMPLE_KEYS[group_id]


def sample_group(driver_or_env, group_id: str, **bins):
    """Sample one formal coverage group for the bins evidenced by a check.

    Points not supplied by the caller receive a non-matching sentinel so this
    call claims no hit for them. Callers pass only bins backed by a real legal
    stimulus edge and an actual DUT observation/comparison in the same test.
    """
    env = getattr(driver_or_env, "env", driver_or_env)
    keys = _coverage_sample_keys(group_id)
    unknown = set(bins) - set(keys)
    if unknown:
        raise KeyError(
            f"unknown coverage point(s) for {group_id}: {sorted(unknown)}"
        )
    snapshot = {
        name: bins.get(name, _UNOBSERVED_BIN)
        for name in keys
    }
    return env.sample_coverage(group_id, snapshot)


def _diagnostic_sample_keys(group_id: str) -> tuple[str, ...]:
    try:
        from ut_project.coverage import DIAGNOSTIC_GROUPS
    except ImportError:  # pragma: no cover - direct module layout fallback
        from coverage import DIAGNOSTIC_GROUPS
    return tuple(point.name for point in DIAGNOSTIC_GROUPS[group_id].points)


def sample_diag_group(driver_or_env, group_id: str, **bins):
    """Sample one capture=False diagnostic group without formal credit.

    Diagnostic groups record measured distributions (including violations) and
    open-basis observations separately from formal functional coverage goals.
    """
    env = getattr(driver_or_env, "env", driver_or_env)
    keys = _diagnostic_sample_keys(group_id)
    unknown = set(bins) - set(keys)
    if unknown:
        raise KeyError(
            f"unknown diagnostic point(s) for {group_id}: {sorted(unknown)}"
        )
    snapshot = {
        name: bins.get(name, _UNOBSERVED_BIN)
        for name in keys
    }
    return env.sample_coverage(group_id, snapshot)


def ptr_bits(ptr: int) -> dict:
    ptr &= 0xFF
    return {
        "first_flag": (ptr >> 7) & 1,
        "second_flag": (ptr >> 6) & 1,
        "value": ptr & 0x3F,
    }


def ptr_records(prefix: str, ptr: int) -> dict:
    bits = ptr_bits(ptr)
    return {
        f"{prefix}.first_flag": (1, bits["first_flag"]),
        f"{prefix}.second_flag": (1, bits["second_flag"]),
        f"{prefix}.value": (6, bits["value"]),
    }


def read_ptr(sample, prefix: str) -> int:
    first = sample.value(f"{prefix}.first_flag")
    second = sample.value(f"{prefix}.second_flag")
    value = sample.value(f"{prefix}.value")
    return (first << 7) | (second << 6) | value


def rob_records(prefix: str, value: int, flag: int = 0, is_former: int = 0) -> dict:
    return {
        f"{prefix}.flag": (1, flag),
        f"{prefix}.value": (8, value),
        f"{prefix}.isFormer": (1, is_former),
    }


def enq_lane_updates(
    lane: int,
    *,
    valid: int = 1,
    need_alloc: int = 1,
    rob_idx: int = 0,
    rob_flag: int = 0,
    is_former: int = 0,
    num_ls_elem: int = 1,
    end_ptr: int = 1,
) -> dict:
    base = f"enq.lane{lane}"
    out = {
        f"{base}.valid": valid,
        f"{base}.bits.needAlloc": need_alloc,
        f"{base}.bits.uop.robIdx.flag": rob_flag,
        f"{base}.bits.uop.robIdx.value": rob_idx,
        f"{base}.bits.uop.robIdx.isFormer": is_former,
        f"{base}.bits.uop.numLsElem": num_ls_elem,
    }
    for name, val in ptr_bits(end_ptr).items():
        out[f"{base}.bits.reqEndPtr.sqIdx.{name}"] = val
    return out


def dispatch_updates(lanes: list[dict]) -> dict:
    updates = {}
    for lane_info in lanes:
        lane = lane_info["lane"]
        kwargs = {k: v for k, v in lane_info.items() if k != "lane"}
        updates.update(enq_lane_updates(lane, **kwargs))
    return updates


def sta_updates(
    port: int,
    *,
    sq_idx: int,
    vaddr: int,
    paddr: int,
    size: int = 3,
    fu_op: int = 0,
    tlb_miss: int = 0,
    is_unalign: int = 0,
    cross16: int = 0,
    is_last: int = 1,
    is_hyper: int = 0,
    valid: int = 1,
) -> dict:
    base = f"storeAddrIn.port{port}"
    return {
        f"{base}.valid": valid,
        f"{base}.bits.uop.sqIdx.value": sq_idx & 0x3F,
        f"{base}.bits.uop.fuOpType": fu_op,
        f"{base}.bits.tlbMiss": tlb_miss,
        f"{base}.bits.vaddr": vaddr,
        f"{base}.bits.paddr": paddr,
        f"{base}.bits.size": size,
        f"{base}.bits.isHyper": is_hyper,
        f"{base}.bits.isUnalign": is_unalign,
        f"{base}.bits.cross16Byte": cross16,
        f"{base}.bits.isLastRequest": is_last,
    }


def stare_updates(
    port: int,
    *,
    is_last: int = 1,
    nc: int = 0,
    mmio: int = 0,
    mem_back: int = 1,
    has_exc: int = 0,
) -> dict:
    base = f"storeAddrInRe.port{port}"
    return {
        f"{base}.isLastRequest": is_last,
        f"{base}.nc": nc,
        f"{base}.mmio": mmio,
        f"{base}.memBackTypeMM": mem_back,
        f"{base}.hasException": has_exc,
    }


def std_updates(
    port: int,
    *,
    sq_idx: int,
    data: int,
    fu_op: int = 0,
    valid: int = 1,
) -> dict:
    base = f"storeDataIn.port{port}"
    return {
        f"{base}.valid": valid,
        f"{base}.bits.fuOpType": fu_op,
        f"{base}.bits.data": data,
        f"{base}.bits.sqIdx.value": sq_idx & 0x3F,
    }


def rob_head_updates(value: int, flag: int = 0, is_former: int = 0) -> dict:
    return {
        "fromRob.robHeadPtr.flag": flag,
        "fromRob.robHeadPtr.value": value & 0xFF,
        "fromRob.robHeadPtr.isFormer": is_former,
    }


def redirect_updates(
    *,
    valid: int = 1,
    level: int = 0,
    rob_idx: int = 0,
    rob_flag: int = 0,
    is_former: int = 0,
) -> dict:
    return {
        "redirect.valid": valid,
        "redirect.bits.level": level,
        "redirect.bits.robIdx.flag": rob_flag,
        "redirect.bits.robIdx.value": rob_idx & 0xFF,
        "redirect.bits.robIdx.isFormer": is_former,
    }


def forward_s0_updates(
    lane: int,
    *,
    valid: int = 1,
    vaddr: int,
    sq_idx: int,
    size: int = 2,
    sq_first: int = 0,
    sq_second: int = 0,
    load_wait_bit: int = 0,
    load_wait_strict: int = 0,
    wait_sq_idx: int = 0,
    wait_first: int = 0,
    wait_second: int = 0,
) -> dict:
    base = f"forward.lane{lane}"
    return {
        f"{base}.s0Req.valid": valid,
        f"{base}.s0Req.bits.vaddr": vaddr,
        f"{base}.s0Req.bits.sqIdx.first_flag": sq_first,
        f"{base}.s0Req.bits.sqIdx.second_flag": sq_second,
        f"{base}.s0Req.bits.sqIdx.value": sq_idx & 0x3F,
        f"{base}.s0Req.bits.size": size,
        f"{base}.s0Req.bits.loadWaitBit": load_wait_bit,
        f"{base}.s0Req.bits.loadWaitStrict": load_wait_strict,
        f"{base}.s0Req.bits.waitSqIdx.first_flag": wait_first,
        f"{base}.s0Req.bits.waitSqIdx.second_flag": wait_second,
        f"{base}.s0Req.bits.waitSqIdx.value": wait_sq_idx & 0x3F,
    }


def forward_s1_updates(lane: int, *, paddr: int = 0, s1_kill: int = 0) -> dict:
    base = f"forward.lane{lane}"
    return {f"{base}.s1Req.paddr": paddr, f"{base}.s1Kill": s1_kill}


class SqHarness:
    """Cycle driver with explicit complete input state on every cycle."""

    def __init__(self, env):
        self.env = env

    async def reset(self, high_cycles: int = 2, release_cycles: int = 1):
        return await self.env.reset(
            high_cycles=high_cycles, release_cycles=release_cycles
        )

    async def step(self, updates: dict | None = None):
        self.env.idle_inputs(drive=False)
        return await self.env.step(updates or {})

    async def cycle(self, *parts):
        merged = {}
        for part in parts:
            if part:
                merged.update(part)
        return await self.step(merged)

    def compare(self, matrix_id: str, sample, expected_records: dict):
        return self.env.compare_field_records(matrix_id, sample, expected_records)

    def sample(self):
        return self.env.last_sample


def forward_mask_records(lane: int, mask16: int) -> dict:
    return {
        f"forward.lane{lane}.s2Resp.bits.forwardMask.byte{b}": (1, (mask16 >> b) & 1)
        for b in range(16)
    }


def forward_data_records(lane: int, data128: int) -> dict:
    return {
        f"forward.lane{lane}.s2Resp.bits.forwardData.byte{b}": (
            8,
            (data128 >> (8 * b)) & 0xFF,
        )
        for b in range(16)
    }


class ScenarioDriver(SqHarness):
    """SqHarness that records every driven input and sampled snapshot."""

    def __init__(self, env):
        super().__init__(env)
        self.history = []
        self.inputs = []

    async def cycle(self, *parts):
        merged = {}
        for part in parts:
            if part:
                merged.update(part)
        s = await super().cycle(merged)
        self.history.append(s)
        self.inputs.append(merged)
        return s

    def last(self):
        return self.history[-1]

    def write_fires(self):
        events = []
        for i, s in enumerate(self.history):
            for p in (0, 1):
                vp = f"writeToSbuffer.port{p}.req.valid"
                rp = f"writeToSbuffer.port{p}.req.ready"
                if s.value(vp) == 1 and self.inputs[i].get(rp, 0) == 1:
                    events.append({
                        "cycle": i,
                        "port": p,
                        "sample": s,
                        "addr": s.value(f"writeToSbuffer.port{p}.req.bits.addr"),
                        "vaddr": s.value(f"writeToSbuffer.port{p}.req.bits.vaddr"),
                        "mask": s.value(f"writeToSbuffer.port{p}.req.bits.mask"),
                        "data": s.value(f"writeToSbuffer.port{p}.req.bits.data"),
                        "wline": s.value(f"writeToSbuffer.port{p}.req.bits.wline"),
                    })
        return events

    def sqdeq_events(self):
        return [
            {
                "cycle": i,
                "sample": s,
                "bits": s.value("toLsqEnqCtrl.sqDeq.bits"),
                "deq_ptr": read_ptr(s, "sqDeqPtr"),
            }
            for i, s in enumerate(self.history)
            if s.value("toLsqEnqCtrl.sqDeq.valid") == 1
        ]

    def dcache_req_fires(self):
        return [
            {
                "cycle": i,
                "sample": s,
                "opcode": s.value("toDCache.req.bits.opcode"),
                "address": s.value("toDCache.req.bits.address"),
            }
            for i, s in enumerate(self.history)
            if s.value("toDCache.req.valid") == 1
            and self.inputs[i].get("toDCache.req.ready", 0) == 1
        ]

    def uncache_req_fires(self):
        return [
            {
                "cycle": i,
                "sample": s,
                "addr": s.value("toUncacheBuffer.req.bits.addr"),
                "vaddr": s.value("toUncacheBuffer.req.bits.vaddr"),
                "data": s.value("toUncacheBuffer.req.bits.data"),
                "mask": s.value("toUncacheBuffer.req.bits.mask"),
                "nc": s.value("toUncacheBuffer.req.bits.nc"),
                "mem_back": s.value("toUncacheBuffer.req.bits.memBackTypeMM"),
                "id": s.value("toUncacheBuffer.req.bits.id"),
            }
            for i, s in enumerate(self.history)
            if s.value("toUncacheBuffer.req.valid") == 1
            and self.inputs[i].get("toUncacheBuffer.req.ready", 0) == 1
        ]

    def wb_fires(self):
        return [
            {
                "cycle": i,
                "sample": s,
                "rob_value": s.value("writeBack.bits.robIdx.value"),
            }
            for i, s in enumerate(self.history)
            if s.value("writeBack.valid") == 1
            and self.inputs[i].get("writeBack.ready", 0) == 1
        ]


def logical_store_fields(vaddr: int, paddr: int, data: int, size: int) -> dict:
    """Independent aligned 16B Sbuffer write expectation for a non-split store."""
    offset = vaddr & 0xF
    nbytes = 1 << size
    if offset + nbytes > 16:
        raise ValueError("cross-16B store must be modelled with split segments")
    mask16 = ((1 << nbytes) - 1) << offset
    data128 = data & ((1 << 128) - 1)
    rot = (offset * 8) % 128
    if rot:
        out_data = ((data128 << rot) | (data128 >> (128 - rot))) & ((1 << 128) - 1)
    else:
        out_data = data128
    addr = ((paddr >> 12) << 12) | (vaddr & 0xFF0)
    out_vaddr = vaddr & ~0xF
    return {
        "addr": addr,
        "vaddr": out_vaddr,
        "mask": mask16,
        "data": out_data,
        "wline": 0,
    }


def write_record_fields(port: int, expected: dict) -> dict:
    base = f"writeToSbuffer.port{port}.req.bits"
    return {
        f"{base}.addr": (48, expected["addr"]),
        f"{base}.vaddr": (50, expected["vaddr"]),
        f"{base}.mask": (16, expected["mask"]),
        f"{base}.data": (128, expected["data"]),
        f"{base}.wline": (1, expected["wline"]),
    }


def split16_segments(vaddr: int, paddr: int, data: int, size: int,
                     second_page_paddr: int | None = None) -> list[dict]:
    """Independent split model for a legal cross-16B store (low then high)."""
    offset = vaddr & 0xF
    nbytes = 1 << size
    if offset + nbytes <= 16:
        return [logical_store_fields(vaddr, paddr, data, size)]
    low_bytes = 16 - offset
    high_bytes = nbytes - low_bytes
    data128 = data & ((1 << 128) - 1)
    rot = (offset * 8) % 128
    if rot:
        out_data = ((data128 << rot) | (data128 >> (128 - rot))) & ((1 << 128) - 1)
    else:
        out_data = data128
    low_mask = (((1 << low_bytes) - 1) << offset) & 0xFFFF
    high_mask = (1 << high_bytes) - 1
    base_addr = ((paddr >> 12) << 12) | (vaddr & 0xFF0)
    base_vaddr = vaddr & ~0xF
    if second_page_paddr is not None:
        # UnalignQueue stores only paddr[47:12]; DeqModule emits the second
        # segment with a page-aligned address ({paddrHigh, 12'h0}).
        hi_addr = (second_page_paddr >> 12) << 12
    else:
        hi_addr = (base_addr + 0x10) & ~0xF
    return [
        {
            "addr": base_addr,
            "vaddr": base_vaddr,
            "mask": low_mask,
            "data": out_data,
            "wline": 0,
        },
        {
            "addr": hi_addr,
            "vaddr": base_vaddr + 0x10,
            "mask": high_mask,
            "data": out_data,
            "wline": 0,
        },
    ]


def compare_write_events(driver, matrix_id: str, expected_sequence: list[dict]):
    """Compare every observed write fire against the independent expected list."""
    observed = driver.write_fires()
    assert len(observed) == len(expected_sequence), (
        f"write fire count {len(observed)} != expected {len(expected_sequence)}; "
        f"observed={[(e['cycle'], e['port'], hex(e['addr']), hex(e['mask'])) for e in observed]}"
    )
    for event, expected in zip(observed, expected_sequence):
        driver.compare(
            matrix_id,
            event["sample"],
            write_record_fields(event["port"], expected),
        )
    return observed



async def drive_dispatch(driver, lanes: list[dict], extra: dict | None = None):
    updates = dispatch_updates(lanes)
    if extra:
        updates.update(extra)
    return await driver.cycle(updates)


async def drive_single_store_setup(
    driver,
    *,
    slot: int,
    rob: int,
    vaddr: int,
    paddr: int,
    data: int,
    size: int = 2,
    fu_op: int = 0,
    nc: int = 0,
    mmio: int = 0,
    mem_back: int = 1,
    has_exc: int = 0,
    is_unalign: int = 0,
    cross16: int = 0,
    is_last: int = 1,
    tlb_miss: int = 0,
    rob_head: int | None = None,
    extra: dict | None = None,
    port: int = 0,
):
    common = dict(extra or {})
    if rob_head is not None:
        common.update(rob_head_updates(rob_head))
    await driver.cycle(
        sta_updates(
            port,
            sq_idx=slot,
            vaddr=vaddr,
            paddr=paddr,
            size=size,
            fu_op=fu_op,
            is_unalign=is_unalign,
            cross16=cross16,
            is_last=is_last,
            tlb_miss=tlb_miss,
        ),
        std_updates(port, sq_idx=slot, data=data, fu_op=fu_op),
        common,
    )
    common2 = dict(extra or {})
    if rob_head is not None:
        common2.update(rob_head_updates(rob_head))
    await driver.cycle(
        stare_updates(
            port,
            is_last=is_last,
            nc=nc,
            mmio=mmio,
            mem_back=mem_back,
            has_exc=has_exc,
        ),
        common2,
    )


def ptr_field_records(prefix: str, ptr: int) -> dict:
    return ptr_records(prefix, ptr)
