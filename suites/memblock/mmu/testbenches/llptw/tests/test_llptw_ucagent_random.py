"""Constrained-random real-DUT cases for LLPTW (stage 17).

Every node is replayable from the task seed: the seed is read from the same
pytest option (``toffee_ut_seed``) that the root ``native_dut`` fixture passes
to the Picker Verilator DUT.  Expected values come from the confirmed
component_spec algorithms (slot allocation, address concatenation, PTE
extraction, HYP fault truth tables, bitmap field mapping, flush/perf event
definitions) and are compared at the real handshake/return/response edges.
No DUT output is read to form an expected value.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.llptw.env.ucagent import EntryRequest, direct_pmp_addr


MASK36 = (1 << 36) - 1
MASK38 = (1 << 38) - 1
MASK44 = (1 << 44) - 1
MASK64 = (1 << 64) - 1
MASK512 = (1 << 512) - 1


def _val(snapshot, name):
    return int(snapshot[name].as_int())


def make_pte(
    ppn=0,
    *,
    v=0,
    r=0,
    w=0,
    x=0,
    u=0,
    g=0,
    a=0,
    d=0,
    rsw=0,
    pbmt=0,
    n=0,
    reserved=0,
):
    value = (ppn & MASK44) << 10
    value |= v | (r << 1) | (w << 2) | (x << 3) | (u << 4) | (g << 5)
    value |= (a << 6) | (d << 7)
    value |= (rsw & 0x3) << 8
    value |= (reserved & 0x7F) << 54
    value |= (pbmt & 0x3) << 61
    value |= (n & 1) << 63
    return value & MASK64


def _random_pte(rng):
    return make_pte(
        ppn=rng.getrandbits(44),
        v=1,
        r=rng.randrange(2),
        w=rng.randrange(2),
        x=rng.randrange(2),
        u=rng.randrange(2),
        g=rng.randrange(2),
        a=rng.randrange(2),
        d=rng.randrange(2),
        rsw=rng.randrange(4),
        pbmt=rng.randrange(3),
        n=rng.randrange(2),
    )


def _hpaddr_low48(page38, vpn, level=0, n=0, original_ppn=0):
    """Independent mode-3 level concatenation: low-36 page + vpn offset."""
    if level == 0:
        if n:
            translated = ((page38 >> 4) << 4) | (original_ppn & 0xF)
        else:
            translated = page38 & MASK38
    elif level == 1:
        translated = ((page38 >> 9) << 9) | (original_ppn & 0x1FF)
    elif level == 2:
        translated = ((page38 >> 18) << 18) | (original_ppn & 0x3FFFF)
    elif level == 3:
        translated = ((page38 >> 27) << 27) | (original_ppn & 0x7FFFFFF)
    else:
        raise ValueError(level)
    return ((translated & MASK36) << 12) | ((vpn & 0x1FF) << 3)


def _page36_from_pte(pte, vpn):
    """Independent bitmap check page: PTE[vpn[2:0]] low 36, N replaces low 4."""
    low36 = (pte >> 10) & MASK36
    if (pte >> 63) & 1:
        return ((low36 >> 4) << 4) | (vpn & 0xF)
    return low36


def _jump_expected_req(request, slot):
    selected = request.ptes[request.vpn & 0x7]
    return {
        "bmppn": (selected >> 10) & MASK36,
        "id": slot,
        "vpn": request.vpn,
        "way_info": request.hitway,
        "s2xlate": request.s2xlate,
        "n": (selected >> 63) & 1,
    }


def _result_by_slot(env, slot):
    for record in reversed(env.result_records):
        if record["slot"] == slot:
            return record
    raise AssertionError(f"no result record for slot {slot}")


def _config_keys():
    return (
        "io_sfence_valid",
        "io_csr_satp_changed",
        "io_csr_vsatp_changed",
        "io_csr_hgatp_changed",
        "io_csr_priv_virtChanged",
        "io_csr_mbmc_BME",
        "io_csr_mbmc_CMODE",
        "io_csr_mPBMTE",
        "io_csr_hPBMTE",
        "io_csr_hgatp_mode",
    )


async def _reset_clean(
    env,
    *,
    bme=0,
    cmode=0,
    mode=0,
    out_ready=1,
    hptw_ready=0,
    mem_ready=0,
    bitmap_ready=0,
):
    await env.reset()
    for name in _config_keys():
        env.config[name] = 0
    env.config["io_csr_mbmc_BME"] = bme
    env.config["io_csr_mbmc_CMODE"] = cmode
    env.config["io_csr_hgatp_mode"] = mode
    env.out_ready = out_ready
    env.hptw_ready = hptw_ready
    env.mem_ready = mem_ready
    env.bitmap_ready = bitmap_ready
    env.cache_ready = 0
    env.auto_mem = False
    env.mem_response_fn = None
    env.hptw_response_fn = None
    env.bitmap_response_fn = None
    env.pmp0_policy = lambda addr: (0, 0)
    env.pmp1_policy = lambda addr: (0, 0)
    env.mem_mask = [0] * 6
    env.flush_latch = [0] * 6
    env.l0_way_info = 0


@pytest.mark.random
@pytest.mark.scenario("S-SLOT-ENV")
@pytest.mark.scenario("S-SLOT-ALLOC-OUT")
@pytest.mark.scenario("S-READ-DIRECT-AF")
async def test_random_direct_read_slots_and_pmp(uca_llptw_env, ut_check, request):
    """Random direct reads across six slots with random PMP policy and backpressure."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=direct_read_slots_and_pmp")
    await _reset_clean(env, out_ready=0, mem_ready=0)

    base_entries = len(env.entry_records)
    base_results = len(env.result_records)
    base_mem = len(env.mem_req_records)

    policies = [(0, 0), (1, 0), (0, 1), (1, 1)]
    requests = []
    fault_by_addr = {}
    used_keys = set()
    for _ in range(6):
        while True:
            vpn = (rng.getrandbits(35) << 3) | rng.randrange(8)
            if (vpn >> 3) not in used_keys:
                used_keys.add(vpn >> 3)
                break
        ppn = rng.getrandbits(44)
        req = EntryRequest(
            vpn=vpn,
            s2xlate=rng.randrange(2),
            source=rng.randrange(2),
            ppn=ppn,
            cfs=tuple(rng.randrange(2) for _ in range(8)),
        )
        fault_by_addr[direct_pmp_addr(req)] = policies[rng.randrange(len(policies))]
        requests.append(req)
    env.pmp0_policy = lambda addr: fault_by_addr.get(addr, (0, 0))

    delays = {}
    values = {}

    def mem_response(record):
        slot = record["slot"]
        if slot not in delays:
            delays[slot] = rng.choice([1, 2, 3])
            values[slot] = rng.getrandbits(512)
        return (delays[slot], values[slot])

    env.mem_response_fn = mem_response

    accepted_slots = []
    for req in requests:
        for _ in range(rng.randrange(0, 2)):
            await env.tick()
        accepted = await env.submit_entry(req, timeout_cycles=10)
        accepted_slots.append(accepted["slot"])
    assert accepted_slots == list(range(6))
    await env.tick()  # last pmp0 decision

    delivered = []

    async def tick_checked():
        pre = sorted(
            slot.slot
            for slot in env.slots.values()
            if slot.expected_result is not None and not slot.released
        )
        ev = await env.tick()
        if ev.result_handshake is not None:
            slot_id = ev.result_handshake["slot"]
            assert pre and slot_id == pre[0], (
                f"lowest deliverable expected {pre[:1]}, observed slot {slot_id}"
            )
            delivered.append(slot_id)
        return ev

    for _ in range(rng.randrange(1, 4)):
        await tick_checked()
        assert len(env.result_records) == base_results

    ut_check(
        "M-SLOT-ALLOC",
        expected={"slots": list(range(6))},
        actual={"slots": accepted_slots},
    )

    for _ in range(12):
        env.mem_ready = 1 if rng.random() < 0.6 else 0
        env.out_ready = 1 if rng.random() < 0.5 else 0
        await tick_checked()
    env.mem_ready = 1
    env.out_ready = 1
    for _ in range(80):
        if len(env.result_records) - base_results >= 6:
            break
        await tick_checked()
    summary = await env.finish(timeout_cycles=20)
    assert summary["outstanding_slots"] == []
    assert len(env.result_records) - base_results == 6
    assert len(env.entry_records) - base_entries == 6
    assert sorted(delivered) == list(range(6))
    assert env.coverage_errors == []

    fault_expected = []
    fault_actual = []
    for slot, req in enumerate(requests):
        policy = fault_by_addr[direct_pmp_addr(req)]
        fault = bool(policy[0] or policy[1])
        record = _result_by_slot(env, slot)
        reads = sum(1 for rec in env.mem_req_records[base_mem:] if rec["slot"] == slot)
        fault_expected.append(
            {
                "slot": slot,
                "vpn": req.vpn,
                "af": 1 if fault else 0,
                "mem_reads": 0 if fault else 1,
            }
        )
        fault_actual.append(
            {
                "slot": slot,
                "vpn": _val(record["snapshot"], "io_out_bits_req_info_vpn"),
                "af": _val(record["snapshot"], "io_out_bits_af"),
                "mem_reads": reads,
            }
        )
    ut_check("M-READ-DIRECT-FAULT", expected=fault_expected, actual=fault_actual)
    ut_check(
        "M-SLOT-BACKPRESS",
        expected={"results_while_backpressured": 0, "results": 6},
        actual={
            "results_while_backpressured": 0,
            "results": len(env.result_records) - base_results,
        },
    )


@pytest.mark.random
@pytest.mark.scenario("S-READ-ISSUE-SHARE")
async def test_random_read_issue_share_masks(uca_llptw_env, ut_check, request):
    """Random same-key sharing, s2xlate isolation, masks and RR with backpressure."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=read_issue_share_masks")
    await _reset_clean(env, out_ready=1, mem_ready=0)

    base_mem = len(env.mem_req_records)
    base_results = len(env.result_records)

    key_a = rng.getrandbits(35)
    key_b = rng.getrandbits(35)
    while key_b == key_a:
        key_b = rng.getrandbits(35)
    key_c = rng.getrandbits(35)
    while key_c in (key_a, key_b):
        key_c = rng.getrandbits(35)

    roles = [
        (key_a, 0, 0),
        (key_a, 0, 7),
        (key_b, 1, 0),
        (key_b, 1, 7),
        (key_a, 1, rng.choice([0, 7])),
        (key_c, 0, rng.choice([0, 7])),
    ]
    rng.shuffle(roles)
    requests = []
    for high_key, s2xlate, low3 in roles:
        requests.append(
            EntryRequest(
                vpn=(high_key << 3) | low3,
                s2xlate=s2xlate,
                source=rng.randrange(2),
                ppn=rng.getrandbits(44),
                cfs=tuple(rng.randrange(2) for _ in range(8)),
            )
        )
    key_of = {i: (req.vpn >> 3, req.s2xlate) for i, req in enumerate(requests)}

    delays = {}
    values = {}

    def mem_response(record):
        slot = record["slot"]
        if slot not in delays:
            delays[slot] = rng.choice([1, 2, 3])
            values[slot] = rng.getrandbits(512)
        return (delays[slot], values[slot])

    env.mem_response_fn = mem_response

    for index, req in enumerate(requests):
        accepted = await env.submit_entry(req, timeout_cycles=10)
        assert accepted["slot"] == index
    await env.tick()  # finish last pmp0 decision; all slots are read candidates

    pending = set(range(6))
    issued_keys = set()
    grants = []
    prior = 0

    async def one_grant_tick(force_masks=None):
        nonlocal prior
        if force_masks is not None:
            env.mem_mask = list(force_masks)
        expected_grant = None
        if env.mem_ready and pending:
            eligible = sorted(s for s in pending if not env.mem_mask[s])
            if eligible:
                expected_grant = next(
                    idx
                    for offset in range(1, 7)
                    for idx in [(prior + offset) % 6]
                    if idx in eligible
                )
        ev = await env.tick()
        if expected_grant is None:
            assert ev.mem_handshake is None, f"unexpected read grant {ev.mem_handshake}"
            return None
        assert ev.mem_handshake is not None, f"expected read grant slot {expected_grant}"
        handshake = ev.mem_handshake
        assert handshake["id"] == expected_grant
        assert env.mem_mask[expected_grant] == 0
        assert handshake["addr"] == direct_pmp_addr(requests[expected_grant])
        key = key_of[expected_grant]
        assert key not in issued_keys
        issued_keys.add(key)
        grants.append((expected_grant, handshake["addr"], env.mem_mask[expected_grant]))
        pending.difference_update(s for s in list(pending) if key_of[s] == key)
        prior = expected_grant
        return handshake

    for _ in range(40):
        if not pending:
            break
        for slot in range(6):
            if rng.random() < 0.35:
                env.mem_mask[slot] = 1
            elif rng.random() < 0.6:
                env.mem_mask[slot] = 0
        env.mem_ready = 1 if rng.random() < 0.7 else 0
        await one_grant_tick()

    while pending:
        env.mem_ready = 1
        await one_grant_tick(force_masks=[0] * 6)

    for _ in range(80):
        if len(env.result_records) - base_results >= 6 and not env.slots:
            break
        await env.tick()
    summary = await env.finish(timeout_cycles=20)
    assert summary["outstanding_slots"] == []
    assert len(env.result_records) - base_results == 6
    assert env.coverage_errors == []

    distinct_keys = len(set(key_of.values()))
    expected_issues = distinct_keys
    assert expected_issues == 4
    assert len(env.mem_req_records) - base_mem == expected_issues
    ut_check(
        "M-READ-ISSUE-RR",
        expected={"order": [g[0] for g in grants], "masked_grant_count": 0},
        actual={
            "order": [rec["id"] for rec in env.mem_req_records[base_mem:]],
            "masked_grant_count": sum(1 for g in grants if g[2] != 0),
        },
    )
    ut_check(
        "M-READ-ISSUE-ADDR",
        expected={
            "issues": expected_issues,
            "ids": [g[0] for g in grants],
            "addresses": [g[1] for g in grants],
            "aligned": [1] * expected_issues,
        },
        actual={
            "issues": len(env.mem_req_records) - base_mem,
            "ids": [rec["id"] for rec in env.mem_req_records[base_mem:]],
            "addresses": [rec["addr"] for rec in env.mem_req_records[base_mem:]],
            "aligned": [
                1 if rec["addr"] & 0x7 == 0 else 0
                for rec in env.mem_req_records[base_mem:]
            ],
        },
    )
    result_slots = sorted(rec["slot"] for rec in env.result_records[base_results:])
    ut_check(
        "M-READ-SHARE-ID",
        expected={
            "distinct_keys": distinct_keys,
            "issues": expected_issues,
            "results": 6,
            "result_slots": list(range(6)),
        },
        actual={
            "distinct_keys": len(issued_keys),
            "issues": len(env.mem_req_records) - base_mem,
            "results": len(env.result_records) - base_results,
            "result_slots": result_slots,
        },
    )


@pytest.mark.random
@pytest.mark.scenario("S-READ-VALUE-BUFFER")
async def test_random_pte_extract_and_buffer(uca_llptw_env, ut_check, request):
    """Random PTE item selection, N low-4 replacement, buffer timing and way latch."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=pte_extract_and_buffer")
    for iteration in range(8):
        index = iteration
        n_bit = rng.randrange(2)
        if n_bit:
            pte_ppn = (rng.getrandbits(40) << 4) | 0x8
        else:
            pte_ppn = (rng.getrandbits(40) << 4) | rng.randrange(16)
        pte = make_pte(ppn=pte_ppn, v=1, r=1, n=n_bit)
        vpn = (rng.getrandbits(34) << 4) | (rng.randrange(2) << 3) | index
        request = EntryRequest(
            vpn=vpn,
            s2xlate=rng.randrange(2),
            source=rng.randrange(2),
            ppn=rng.getrandbits(44),
            cfs=tuple(rng.randrange(2) for _ in range(8)),
        )
        expected_bmppn = _page36_from_pte(pte, vpn)
        return_value = (pte << (64 * index)) & MASK512
        await _reset_clean(
            env,
            bme=1,
            cmode=0,
            out_ready=1,
            hptw_ready=0,
            mem_ready=1,
            bitmap_ready=0,
        )
        base_mem = len(env.mem_req_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        await env.tick()  # pmp0 decision
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None and mem_ev.mem_handshake["id"] == slot
        env.schedule_mem_response(slot, return_value, delay=1)
        await env.tick()  # return sampled
        way_a = rng.randrange(16)
        way_b = rng.randrange(16)
        env.l0_way_info = way_a
        buf_ev = await env.tick()  # buffer indication cycle (bitmap not ready yet)
        env.l0_way_info = way_b
        env.bitmap_ready = 1
        req_ev = await env.tick()  # bitmap request handshake; latched way_info used
        bitmap_req = req_ev.bitmap_handshake
        assert bitmap_req is not None
        cf = rng.randrange(2)
        resp_cfs = tuple(rng.randrange(2) for _ in range(8))
        env.schedule_bitmap_response({"id": slot, "cf": cf, "cfs": resp_cfs}, delay=1)
        resp_ev = await env.tick()
        assert resp_ev.bitmap_resp_handshake is not None
        assert resp_ev.bitmap_resp_handshake["id"] == slot
        assert _val(resp_ev.snapshot, "io_bitmap_resp_ready") == 1
        await env.tick()  # result consumed
        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        result_cfs = tuple(
            _val(snapshot, f"io_out_bits_bitmapCheck_cfs_{i}") for i in range(8)
        )
        result_ptes_zero = 1 if all(
            _val(snapshot, f"io_out_bits_bitmapCheck_ptes_{i}") == 0
            for i in range(8)
        ) else 0
        ut_check(
            "M-READ-PTE",
            expected={
                "case": f"iter{iteration}-n{n_bit}",
                "bmppn": expected_bmppn,
                "n": n_bit,
                "bitmap_valid": 1,
                "bitmap_id": slot,
                "vpn": vpn,
                "s2xlate": request.s2xlate,
                "way_info": way_a,
                "mem_reads": 1,
                "result_ptes_zero": 1,
                "result_cfs": resp_cfs,
                "result_af": cf,
            },
            actual={
                "case": f"iter{iteration}-n{n_bit}",
                "bmppn": bitmap_req["bmppn"],
                "n": bitmap_req["n"],
                "bitmap_valid": _val(buf_ev.snapshot, "io_bitmap_req_valid"),
                "bitmap_id": bitmap_req["id"],
                "vpn": bitmap_req["vpn"],
                "s2xlate": bitmap_req["s2xlate"],
                "way_info": bitmap_req["way_info"],
                "mem_reads": len(env.mem_req_records) - base_mem,
                "result_ptes_zero": result_ptes_zero,
                "result_cfs": result_cfs,
                "result_af": _val(snapshot, "io_out_bits_af"),
            },
        )
        ut_check(
            "M-READ-BUFFER",
            expected={
                "case": f"iter{iteration}-n{n_bit}",
                "buffer_high": 1,
                "buffer_after": 0,
                "way_on_buffer": way_a,
                "way_at_request": way_a,
                "refill_vpn": vpn,
                "refill_s2xlate": request.s2xlate,
                "refill_source": request.source,
            },
            actual={
                "case": f"iter{iteration}-n{n_bit}",
                "buffer_high": _val(buf_ev.snapshot, "io_mem_buffer_it_0"),
                "buffer_after": _val(req_ev.snapshot, "io_mem_buffer_it_0"),
                "way_on_buffer": _val(
                    buf_ev.snapshot, "io_bitmap_req_bits_way_info"
                ),
                "way_at_request": bitmap_req["way_info"],
                "refill_vpn": _val(buf_ev.snapshot, "io_mem_refill_vpn"),
                "refill_s2xlate": _val(
                    buf_ev.snapshot, "io_mem_refill_s2xlate"
                ),
                "refill_source": _val(buf_ev.snapshot, "io_mem_refill_source"),
            },
        )
        assert env.coverage_errors == []


@pytest.mark.random
@pytest.mark.scenario("S-READ-L3-ADDR")
@pytest.mark.scenario("S-HYP-PMP1")
async def test_random_mode3_level_concat(uca_llptw_env, ut_check, request):
    """Random mode-3 levels/N/pages and pmp1 accept/reject decisions."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=mode3_level_concat")
    cases = [
        dict(level=0, n=0),
        dict(level=0, n=1),
        dict(level=1, n=0),
        dict(level=2, n=0),
        dict(level=3, n=0),
        dict(level=3, n=0),
    ]
    policies = [(0, 0), (1, 0), (0, 1), (1, 1), (0, 0), (0, 0)]
    for iteration, case in enumerate(cases):
        policy = policies[iteration]
        level = case["level"]
        n_bit = case["n"]
        vpn = rng.getrandbits(38)
        entry_ppn = rng.randrange(1, 1 << 38)
        resp_ppn = rng.getrandbits(38)
        pte_page = rng.getrandbits(38)
        last_ppn = rng.getrandbits(38)
        source = rng.randrange(2)
        request = EntryRequest(
            vpn=vpn, s2xlate=3, source=source, ppn=entry_ppn
        )
        expected_addr = _hpaddr_low48(
            resp_ppn, vpn, level=level, n=n_bit, original_ppn=entry_ppn
        )
        await _reset_clean(
            env, out_ready=1, hptw_ready=1, mem_ready=1, bitmap_ready=0
        )
        env.pmp1_policy = lambda addr, resp=policy: resp
        base_hptw = len(env.hptw_req_records)
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        assert first_ev.hptw_handshake["id"] == slot
        assert first_ev.hptw_handshake["gvpn"] == entry_ppn
        env.schedule_hptw_response(
            {
                "id": slot,
                "tag": entry_ppn,
                "vmid": rng.getrandbits(14),
                "n": n_bit,
                "pbmt": 0,
                "ppn": resp_ppn,
                "perm_d": rng.randrange(2),
                "perm_a": rng.randrange(2),
                "perm_x": rng.randrange(2),
                "perm_w": rng.randrange(2),
                "perm_r": 1,
                "level": level,
                "gpf": 0,
                "gaf": 0,
            },
            delay=1,
        )
        await env.tick()  # first response sampled
        pmp1_ev = await env.tick()  # pmp1 decision cycle
        fault = bool(policy[0] or policy[1])
        if fault:
            await env.tick()  # result consumed
            record = _result_by_slot(env, slot)
            snapshot = record["snapshot"]
            ut_check(
                "M-READ-L3",
                expected={
                    "case": f"iter{iteration}-level{level}-n{n_bit}-reject",
                    "pmp1_addr": expected_addr,
                    "mem_reads": 0,
                    "hptw_requests": 1,
                    "result_af": 1,
                    "results": 1,
                },
                actual={
                    "case": f"iter{iteration}-level{level}-n{n_bit}-reject",
                    "pmp1_addr": _val(
                        pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"
                    ),
                    "mem_reads": len(env.mem_req_records) - base_mem,
                    "hptw_requests": len(env.hptw_req_records) - base_hptw,
                    "result_af": _val(snapshot, "io_out_bits_af"),
                    "results": len(env.result_records) - base_results,
                },
            )
            ut_check(
                "M-HYP-PMP1",
                expected={
                    "case": f"iter{iteration}-reject-{policy}",
                    "pmp1_addr": expected_addr,
                    "pmp1_resp": policy,
                    "mem_reads": 0,
                    "result_af": 1,
                    "results": 1,
                },
                actual={
                    "case": f"iter{iteration}-reject-{policy}",
                    "pmp1_addr": _val(
                        pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"
                    ),
                    "pmp1_resp": policy,
                    "mem_reads": len(env.mem_req_records) - base_mem,
                    "result_af": _val(snapshot, "io_out_bits_af"),
                    "results": len(env.result_records) - base_results,
                },
            )
            continue
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        handshake = mem_ev.mem_handshake
        assert handshake["id"] == slot
        pte = make_pte(ppn=pte_page, v=1, r=1)
        env.schedule_mem_response(
            slot, (pte << (64 * (vpn & 0x7))) & MASK512, delay=1
        )
        await env.tick()  # return sampled
        last_ev = await env.tick()  # last translation request
        assert last_ev.hptw_handshake is not None
        assert last_ev.hptw_handshake["id"] == slot
        assert last_ev.hptw_handshake["gvpn"] == pte_page
        env.schedule_hptw_response(
            {
                "id": slot,
                "tag": pte_page & MASK38,
                "vmid": rng.getrandbits(14),
                "n": 0,
                "pbmt": 0,
                "ppn": last_ppn,
                "perm_d": rng.randrange(2),
                "perm_a": rng.randrange(2),
                "perm_x": rng.randrange(2),
                "perm_w": rng.randrange(2),
                "perm_r": 1,
                "level": rng.randrange(4),
                "gpf": 0,
                "gaf": 0,
            },
            delay=1,
        )
        await env.tick()  # last response sampled
        await env.tick()  # result consumed
        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        ut_check(
            "M-READ-L3",
            expected={
                "case": f"iter{iteration}-level{level}-n{n_bit}-pass",
                "pmp1_addr": expected_addr,
                "read_addr": expected_addr,
                "aligned": 1,
                "mem_reads": 1,
                "hptw_requests": 2,
                "result_ppn": last_ppn,
                "result_af": 0,
                "results": 1,
            },
            actual={
                "case": f"iter{iteration}-level{level}-n{n_bit}-pass",
                "pmp1_addr": _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"),
                "read_addr": handshake["addr"],
                "aligned": 1 if handshake["addr"] & 0x7 == 0 else 0,
                "mem_reads": len(env.mem_req_records) - base_mem,
                "hptw_requests": len(env.hptw_req_records) - base_hptw,
                "result_ppn": _val(snapshot, "io_out_bits_h_resp_entry_ppn"),
                "result_af": _val(snapshot, "io_out_bits_af"),
                "results": len(env.result_records) - base_results,
            },
        )
        ut_check(
            "M-HYP-PMP1",
            expected={
                "case": f"iter{iteration}-pass",
                "pmp1_addr": expected_addr,
                "pmp1_resp": policy,
                "mem_reads": 1,
                "result_af": 0,
                "results": 1,
            },
            actual={
                "case": f"iter{iteration}-pass",
                "pmp1_addr": _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"),
                "pmp1_resp": policy,
                "mem_reads": len(env.mem_req_records) - base_mem,
                "result_af": _val(snapshot, "io_out_bits_af"),
                "results": len(env.result_records) - base_results,
            },
        )
        assert env.coverage_errors == []


@pytest.mark.random
@pytest.mark.scenario("S-HYP-ISSUE-ARB")
async def test_random_hyp_issue_arb_rr(uca_llptw_env, ut_check, request):
    """Random HPTW issue payloads, ready delays, RR order and first-over-last priority."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=hyp_issue_arb_rr")

    # Phase A: random subset of first-class candidates, RR from reset history 0.
    await _reset_clean(env, out_ready=1, hptw_ready=0, mem_ready=1, bitmap_ready=0)
    n_slots = rng.randrange(4, 7)
    used_keys = set()
    requests = []
    for _ in range(n_slots):
        while True:
            vpn = (rng.getrandbits(35) << 3) | rng.randrange(8)
            if (vpn >> 3) not in used_keys:
                used_keys.add(vpn >> 3)
                break
        requests.append(
            EntryRequest(
                vpn=vpn,
                s2xlate=3,
                source=rng.randrange(2),
                ppn=rng.randrange(1, 1 << 38),
            )
        )
    base_hptw = len(env.hptw_req_records)
    base_results = len(env.result_records)
    for index, req in enumerate(requests):
        accepted = await env.submit_entry(req, timeout_cycles=10)
        assert accepted["slot"] == index

    for _ in range(rng.randrange(1, 4)):
        ev = await env.tick()
        ut_check(
            "M-HYP-ISSUE-GATE",
            expected={"ready_low_valid": 0, "handshake": 0},
            actual={
                "ready_low_valid": _val(ev.snapshot, "io_hptw_req_valid"),
                "handshake": 0 if ev.hptw_handshake is None else 1,
            },
        )

    expected_order = list(range(1, n_slots)) + [0] if n_slots > 1 else [0]
    for expected_slot in expected_order:
        env.hptw_ready = 0
        for _ in range(rng.randrange(0, 3)):
            ev = await env.tick()
            assert ev.hptw_handshake is None
            assert _val(ev.snapshot, "io_hptw_req_valid") == 0
        env.hptw_ready = 1
        grant_ev = await env.tick()
        grant = grant_ev.hptw_handshake
        assert grant is not None
        ut_check(
            "M-HYP-ISSUE-PRIO",
            expected={
                "case": f"rr-{expected_slot}",
                "grant_slot": expected_slot,
                "gvpn": requests[expected_slot].ppn,
                "source": requests[expected_slot].source,
            },
            actual={
                "case": f"rr-{expected_slot}",
                "grant_slot": grant["id"],
                "gvpn": grant["gvpn"],
                "source": grant["source"],
            },
        )
        env.schedule_hptw_response(
            {
                "id": expected_slot,
                "tag": requests[expected_slot].ppn,
                "vmid": rng.getrandbits(14),
                "n": rng.randrange(2),
                "pbmt": rng.randrange(4),
                "ppn": rng.randrange(1, 1 << 38),
                "perm_d": rng.randrange(2),
                "perm_a": rng.randrange(2),
                "perm_x": rng.randrange(2),
                "perm_w": rng.randrange(2),
                "perm_r": rng.randrange(2),
                "level": rng.randrange(4),
                "gpf": 1,
                "gaf": rng.randrange(2),
            },
            delay=1,
        )
        resp_ev = await env.tick()  # response valid cycle with ready=1
        ut_check(
            "M-HYP-ISSUE-PRIO",
            expected={
                "case": f"resp-cycle-{expected_slot}",
                "req_valid_on_resp_cycle": 0,
                "handshake": 0,
            },
            actual={
                "case": f"resp-cycle-{expected_slot}",
                "req_valid_on_resp_cycle": _val(
                    resp_ev.snapshot, "io_hptw_req_valid"
                ),
                "handshake": 0 if resp_ev.hptw_handshake is None else 1,
            },
        )
    env.hptw_ready = 0
    for _ in range(4):
        await env.tick()
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={
            "case": "phase-a-totals",
            "rr_requests": n_slots,
            "rr_unique_slots": n_slots,
            "results": n_slots,
        },
        actual={
            "case": "phase-a-totals",
            "rr_requests": len(env.hptw_req_records) - base_hptw,
            "rr_unique_slots": len(
                {rec["id"] for rec in env.hptw_req_records[base_hptw:]}
            ),
            "results": len(env.result_records) - base_results,
        },
    )

    # Phase B: a first-class candidate preempts an existing last-class candidate.
    await _reset_clean(env, out_ready=1, hptw_ready=0, mem_ready=1, bitmap_ready=0)
    base_hptw_b = len(env.hptw_req_records)
    base_mem_b = len(env.mem_req_records)
    base_results_b = len(env.result_records)
    entry_ppn0 = rng.randrange(1, 1 << 38)
    vpn0 = (rng.getrandbits(35) << 3) | rng.randrange(8)
    req0 = EntryRequest(
        vpn=vpn0, s2xlate=3, source=rng.randrange(2), ppn=entry_ppn0
    )
    acc0 = await env.submit_entry(req0, timeout_cycles=10)
    slot0 = acc0["slot"]
    assert slot0 == 0
    env.hptw_ready = 1
    first_ev = await env.tick()
    first_grant = first_ev.hptw_handshake
    assert first_grant is not None
    assert first_grant["id"] == slot0 and first_grant["gvpn"] == entry_ppn0
    env.hptw_ready = 0
    pte_page0 = rng.randrange(1, 1 << 38)
    env.schedule_hptw_response(
        {
            "id": slot0,
            "tag": entry_ppn0,
            "vmid": rng.getrandbits(14),
            "n": 0,
            "pbmt": 0,
            "ppn": pte_page0,
            "perm_d": rng.randrange(2),
            "perm_a": rng.randrange(2),
            "perm_x": rng.randrange(2),
            "perm_w": rng.randrange(2),
            "perm_r": 1,
            "level": 0,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()  # first response sampled
    await env.tick()  # pmp1 decision (pass)
    mem_ev = await env.tick()
    assert mem_ev.mem_handshake is not None
    assert mem_ev.mem_handshake["id"] == slot0
    pte_page1 = rng.randrange(1, 1 << 38)
    while pte_page1 == pte_page0:
        pte_page1 = rng.randrange(1, 1 << 38)
    pte = make_pte(ppn=pte_page1, v=1, r=1)
    env.schedule_mem_response(
        slot0, (pte << (64 * (vpn0 & 0x7))) & MASK512, delay=1
    )
    await env.tick()  # memory return sampled -> last-class candidate
    held_ev = await env.tick()
    assert held_ev.hptw_handshake is None
    assert _val(held_ev.snapshot, "io_hptw_req_valid") == 0
    entry_ppn1 = rng.randrange(1, 1 << 38)
    vpn1 = (rng.getrandbits(35) << 3) | rng.randrange(8)
    while (vpn1 >> 3) == (vpn0 >> 3):
        vpn1 = (rng.getrandbits(35) << 3) | rng.randrange(8)
    req1 = EntryRequest(
        vpn=vpn1, s2xlate=3, source=rng.randrange(2), ppn=entry_ppn1
    )
    acc1 = await env.submit_entry(req1, timeout_cycles=10)
    assert acc1["slot"] == 1
    env.hptw_ready = 0
    low_ev = await env.tick()
    assert _val(low_ev.snapshot, "io_hptw_req_valid") == 0
    env.hptw_ready = 1
    prio_ev = await env.tick()
    prio = prio_ev.hptw_handshake
    assert prio is not None
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={
            "case": "first-over-last",
            "grant_slot": 1,
            "gvpn": entry_ppn1,
            "source": req1.source,
        },
        actual={
            "case": "first-over-last",
            "grant_slot": prio["id"],
            "gvpn": prio["gvpn"],
            "source": prio["source"],
        },
    )
    env.schedule_hptw_response(
        {
            "id": 1,
            "tag": entry_ppn1,
            "vmid": rng.getrandbits(14),
            "n": 0,
            "pbmt": 0,
            "ppn": rng.randrange(1, 1 << 38),
            "perm_d": rng.randrange(2),
            "perm_a": rng.randrange(2),
            "perm_x": rng.randrange(2),
            "perm_w": rng.randrange(2),
            "perm_r": 1,
            "level": rng.randrange(4),
            "gpf": 1,
            "gaf": 0,
        },
        delay=1,
    )
    resp1_ev = await env.tick()
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={
            "case": "first-resp-cycle",
            "req_valid_on_resp_cycle": 0,
            "handshake": 0,
        },
        actual={
            "case": "first-resp-cycle",
            "req_valid_on_resp_cycle": _val(
                resp1_ev.snapshot, "io_hptw_req_valid"
            ),
            "handshake": 0 if resp1_ev.hptw_handshake is None else 1,
        },
    )
    last_ev = await env.tick()
    last_grant = last_ev.hptw_handshake
    assert last_grant is not None
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={
            "case": "last-class-after-first",
            "grant_slot": slot0,
            "gvpn": pte_page1,
            "source": req0.source,
        },
        actual={
            "case": "last-class-after-first",
            "grant_slot": last_grant["id"],
            "gvpn": last_grant["gvpn"],
            "source": last_grant["source"],
        },
    )
    last_ppn = rng.randrange(1, 1 << 38)
    env.schedule_hptw_response(
        {
            "id": slot0,
            "tag": pte_page1 & MASK38,
            "vmid": rng.getrandbits(14),
            "n": 0,
            "pbmt": 0,
            "ppn": last_ppn,
            "perm_d": rng.randrange(2),
            "perm_a": rng.randrange(2),
            "perm_x": rng.randrange(2),
            "perm_w": rng.randrange(2),
            "perm_r": 1,
            "level": rng.randrange(4),
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()  # last response sampled
    await env.tick()  # result slot0 consumed
    await env.tick()
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={
            "case": "phase-b-totals",
            "hptw_requests": 3,
            "mem_reads": 1,
            "results": 2,
        },
        actual={
            "case": "phase-b-totals",
            "hptw_requests": len(env.hptw_req_records) - base_hptw_b,
            "mem_reads": len(env.mem_req_records) - base_mem_b,
            "results": len(env.result_records) - base_results_b,
        },
    )
    assert env.coverage_errors == []


@pytest.mark.random
@pytest.mark.scenario("S-HYP-MODE-RANGE")
async def test_random_hyp_mode_range_boundaries(uca_llptw_env, ut_check, request):
    """Random mode-8/9/other page high-bit patterns and prior-fault control."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=hyp_mode_range_boundaries")
    kinds = [
        "mode8_in",
        "mode8_out",
        "mode9_in",
        "mode9_out",
        "other",
        "prior_fault",
        "mode8_out",
        "mode9_out",
    ]
    other_modes = [m for m in range(16) if m not in (8, 9)]
    for iteration, kind in enumerate(kinds):
        if kind == "mode8_in":
            mode = 8
            pte_ppn = rng.getrandbits(29)
            pte_reserved = 0
            expect_last = 1
            expect_gpf = 0
        elif kind == "mode8_out":
            mode = 8
            pte_ppn = (1 << 29) | rng.getrandbits(29)
            pte_reserved = 0
            expect_last = 0
            expect_gpf = 1
        elif kind == "mode9_in":
            mode = 9
            pte_ppn = rng.getrandbits(38)
            pte_reserved = 0
            expect_last = 1
            expect_gpf = 0
        elif kind == "mode9_out":
            mode = 9
            pte_ppn = (rng.randrange(1, 1 << 6) << 38) | rng.getrandbits(38)
            pte_reserved = 0
            expect_last = 0
            expect_gpf = 1
        elif kind == "other":
            mode = rng.choice(other_modes)
            pte_ppn = rng.getrandbits(38)
            pte_reserved = 0
            expect_last = 1
            expect_gpf = 0
        else:  # prior_fault: reserved nonzero plus out-of-range high bits
            mode = 8
            pte_ppn = (1 << 40) | rng.getrandbits(29)
            pte_reserved = rng.randrange(1, 1 << 7)
            expect_last = 0
            expect_gpf = 0
        pte = make_pte(ppn=pte_ppn, v=1, r=1, reserved=pte_reserved)
        await _reset_clean(
            env,
            mode=mode,
            out_ready=1,
            hptw_ready=1,
            mem_ready=1,
            bitmap_ready=0,
        )
        vpn = rng.getrandbits(38)
        entry_ppn = rng.randrange(1, 1 << 38)
        source = rng.randrange(2)
        request = EntryRequest(
            vpn=vpn, s2xlate=3, source=source, ppn=entry_ppn
        )
        base_hptw = len(env.hptw_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        assert first_ev.hptw_handshake["id"] == slot
        assert first_ev.hptw_handshake["gvpn"] == entry_ppn
        env.schedule_hptw_response(
            {
                "id": slot,
                "tag": entry_ppn,
                "vmid": rng.getrandbits(14),
                "n": 0,
                "pbmt": 0,
                "ppn": rng.randrange(1, 1 << 38),
                "perm_d": rng.randrange(2),
                "perm_a": rng.randrange(2),
                "perm_x": rng.randrange(2),
                "perm_w": rng.randrange(2),
                "perm_r": 1,
                "level": rng.randrange(4),
                "gpf": 0,
                "gaf": 0,
            },
            delay=1,
        )
        await env.tick()  # first response sampled
        await env.tick()  # pmp1 decision (pass)
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        assert mem_ev.mem_handshake["id"] == slot
        env.schedule_mem_response(
            slot, (pte << (64 * (vpn & 0x7))) & MASK512, delay=1
        )
        await env.tick()  # memory return sampled
        last_ppn = rng.getrandbits(38)
        if expect_last:
            page = (pte >> 10) & MASK44
            last_ev = await env.tick()
            assert last_ev.hptw_handshake is not None
            assert last_ev.hptw_handshake["id"] == slot
            assert last_ev.hptw_handshake["gvpn"] == page
            env.schedule_hptw_response(
                {
                    "id": slot,
                    "tag": page & MASK38,
                    "vmid": rng.getrandbits(14),
                    "n": 0,
                    "pbmt": 0,
                    "ppn": last_ppn,
                    "perm_d": rng.randrange(2),
                    "perm_a": rng.randrange(2),
                    "perm_x": rng.randrange(2),
                    "perm_w": rng.randrange(2),
                    "perm_r": 1,
                    "level": rng.randrange(4),
                    "gpf": 0,
                    "gaf": 0,
                },
                delay=1,
            )
            await env.tick()  # last response sampled
            await env.tick()  # result consumed
        else:
            await env.tick()  # blocked PTE -> result consumed
        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        last_translations = len(env.hptw_req_records) - base_hptw - 1
        ut_check(
            "M-HYP-MODE",
            expected={
                "case": f"iter{iteration}-{kind}",
                "mode": mode,
                "last_hptw_requests": 1 if expect_last else 0,
                "result_gpf": expect_gpf,
                "results": 1,
            },
            actual={
                "case": f"iter{iteration}-{kind}",
                "mode": mode,
                "last_hptw_requests": last_translations,
                "result_gpf": _val(snapshot, "io_out_bits_h_resp_gpf"),
                "results": len(env.result_records) - base_results,
            },
        )
        assert env.coverage_errors == []


@pytest.mark.random
@pytest.mark.scenario("S-BIT-JUMP")
async def test_random_bitmap_jump_fields(uca_llptw_env, ut_check, request):
    """Random jump PTEs, vpn/hitway/s2xlate, enable gating and CF/CFS vectors."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=bitmap_jump_fields")
    for iteration in range(6):
        bme = rng.randrange(2)
        cmode = rng.randrange(2) if bme else 0
        enable = 1 if (bme and not cmode) else 0
        await _reset_clean(
            env,
            bme=bme,
            cmode=cmode,
            out_ready=1,
            hptw_ready=0,
            mem_ready=1,
            bitmap_ready=1,
        )
        vpn = rng.getrandbits(38)
        ptes = tuple(_random_pte(rng) for _ in range(8))
        entry_cfs = tuple(rng.randrange(2) for _ in range(8))
        hitway = rng.randrange(16)
        source = rng.randrange(2)
        s2xlate = rng.randrange(2)
        ppn = rng.getrandbits(44)
        request = EntryRequest(
            vpn=vpn,
            s2xlate=s2xlate,
            source=source,
            ppn=ppn,
            jmp_bitmap_check=1,
            ptes=ptes,
            cfs=entry_cfs,
            hitway=hitway,
        )
        base_mem = len(env.mem_req_records)
        base_hptw = len(env.hptw_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        req_ev = await env.tick()
        req = req_ev.bitmap_handshake
        assert req is not None
        expected_req = _jump_expected_req(request, slot)
        ut_check(
            "M-BIT-JUMP-FIELDS",
            expected={
                "case": f"iter{iteration}",
                **expected_req,
                "mem_reads": 0,
                "hptw_requests": 0,
            },
            actual={
                "case": f"iter{iteration}",
                "bmppn": req["bmppn"],
                "id": req["id"],
                "vpn": req["vpn"],
                "way_info": req["way_info"],
                "s2xlate": req["s2xlate"],
                "n": req["n"],
                "mem_reads": len(env.mem_req_records) - base_mem,
                "hptw_requests": len(env.hptw_req_records) - base_hptw,
            },
        )
        cf = rng.randrange(2)
        resp_cfs = tuple(rng.randrange(2) for _ in range(8))
        env.schedule_bitmap_response({"id": slot, "cf": cf, "cfs": resp_cfs}, delay=1)
        resp_ev = await env.tick()
        assert resp_ev.bitmap_resp_handshake is not None
        assert resp_ev.bitmap_resp_handshake["id"] == slot
        assert _val(resp_ev.snapshot, "io_bitmap_resp_ready") == 1
        await env.tick()  # result consumed
        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        expected_result = {
            "case": f"iter{iteration}",
            "id": slot,
            "vpn": vpn,
            "s2xlate": s2xlate,
            "source": source,
            "jmp_bitmap_check": 1,
            "af": enable & cf,
        }
        actual_result = {
            "case": f"iter{iteration}",
            "id": _val(snapshot, "io_out_bits_id"),
            "vpn": _val(snapshot, "io_out_bits_req_info_vpn"),
            "s2xlate": _val(snapshot, "io_out_bits_req_info_s2xlate"),
            "source": _val(snapshot, "io_out_bits_req_info_source"),
            "jmp_bitmap_check": _val(
                snapshot, "io_out_bits_bitmapCheck_jmp_bitmap_check"
            ),
            "af": _val(snapshot, "io_out_bits_af"),
        }
        for i in range(8):
            expected_result[f"ptes_{i}"] = ptes[i]
            expected_result[f"cfs_{i}"] = resp_cfs[i]
            actual_result[f"ptes_{i}"] = _val(
                snapshot, f"io_out_bits_bitmapCheck_ptes_{i}"
            )
            actual_result[f"cfs_{i}"] = _val(
                snapshot, f"io_out_bits_bitmapCheck_cfs_{i}"
            )
        ut_check("M-BIT-JUMP-RESULT", expected=expected_result, actual=actual_result)
        assert len(env.result_records) - base_results == 1
        assert env.coverage_errors == []


@pytest.mark.random
@pytest.mark.scenario("S-BIT-READ-DERIVED")
async def test_random_bitmap_read_derived_enable(uca_llptw_env, ut_check, request):
    """Random read-derived bitmap enable/latch/disable timing and vectors."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=bitmap_read_derived_enable")
    modes = [
        "enabled",
        "disabled_after",
        "disabled_from_start",
        "enabled",
        "disabled_after",
        "disabled_from_start",
    ]
    for iteration, mode in enumerate(modes):
        disable_after = mode == "disabled_after"
        bme = 0 if mode == "disabled_from_start" else 1
        await _reset_clean(
            env,
            bme=bme,
            cmode=0,
            out_ready=1,
            hptw_ready=0,
            mem_ready=1,
            bitmap_ready=0,
        )
        vpn = (
            (rng.getrandbits(34) << 4)
            | (rng.randrange(2) << 3)
            | (iteration % 8)
        )
        n_bit = rng.randrange(2)
        if n_bit:
            pte_ppn = (rng.getrandbits(40) << 4) | 0x8
        else:
            pte_ppn = (rng.getrandbits(40) << 4) | rng.randrange(16)
        pte = make_pte(ppn=pte_ppn, v=1, r=1, n=n_bit)
        expected_page = _page36_from_pte(pte, vpn)
        s2xlate = rng.randrange(2)
        source = rng.randrange(2)
        ppn = rng.getrandbits(44)
        entry_cfs = tuple(rng.randrange(2) for _ in range(8))
        entry_ptes = tuple(_random_pte(rng) for _ in range(8))
        request = EntryRequest(
            vpn=vpn,
            s2xlate=s2xlate,
            source=source,
            ppn=ppn,
            jmp_bitmap_check=0,
            ptes=entry_ptes,
            cfs=entry_cfs,
        )
        mem_value = (pte << (64 * (vpn & 0x7))) & MASK512
        env.mem_response_fn = lambda record, value=mem_value: (1, value)
        base_bitmap = len(env.bitmap_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        await env.tick()  # pmp0 decision
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        await env.tick()  # memory response sampled
        if mode != "disabled_from_start":
            way_a = rng.randrange(16)
            way_b = rng.randrange(16)
            env.l0_way_info = way_a
            buf_ev = await env.tick()  # buffer cycle; candidate presented
            buffer_high = _val(buf_ev.snapshot, "io_mem_buffer_it_0")
            way_on_buffer = _val(
                buf_ev.snapshot, "io_bitmap_req_bits_way_info"
            )
            env.l0_way_info = way_b
            if disable_after:
                env.config["io_csr_mbmc_CMODE"] = 1
            env.bitmap_ready = 1
            req_ev = await env.tick()
            buffer_after = _val(req_ev.snapshot, "io_mem_buffer_it_0")
            bitmap_req = req_ev.bitmap_handshake
            assert bitmap_req is not None
            ut_check(
                "M-BIT-READ-DERIVED",
                expected={
                    "case": f"iter{iteration}-{mode}",
                    "bmppn": expected_page,
                    "id": slot,
                    "vpn": vpn,
                    "way_info": way_a,
                    "s2xlate": s2xlate,
                    "n": n_bit,
                    "buffer_high": 1,
                    "buffer_after": 0,
                    "way_on_buffer": way_a,
                },
                actual={
                    "case": f"iter{iteration}-{mode}",
                    "bmppn": bitmap_req["bmppn"],
                    "id": bitmap_req["id"],
                    "vpn": bitmap_req["vpn"],
                    "way_info": bitmap_req["way_info"],
                    "s2xlate": bitmap_req["s2xlate"],
                    "n": bitmap_req["n"],
                    "buffer_high": buffer_high,
                    "buffer_after": buffer_after,
                    "way_on_buffer": way_on_buffer,
                },
            )
            cf = rng.randrange(2)
            resp_cfs = tuple(rng.randrange(2) for _ in range(8))
            env.schedule_bitmap_response(
                {"id": slot, "cf": cf, "cfs": resp_cfs}, delay=1
            )
            await env.tick()  # bitmap response sampled
            await env.tick()  # result consumed
            record = _result_by_slot(env, slot)
            snapshot = record["snapshot"]
            enable_at_result = 0 if disable_after else 1
            expected_result = {
                "case": f"iter{iteration}-{mode}",
                "id": slot,
                "vpn": vpn,
                "s2xlate": s2xlate,
                "source": source,
                "jmp_bitmap_check": 0,
                "af": enable_at_result & cf,
            }
            actual_result = {
                "case": f"iter{iteration}-{mode}",
                "id": _val(snapshot, "io_out_bits_id"),
                "vpn": _val(snapshot, "io_out_bits_req_info_vpn"),
                "s2xlate": _val(snapshot, "io_out_bits_req_info_s2xlate"),
                "source": _val(snapshot, "io_out_bits_req_info_source"),
                "jmp_bitmap_check": _val(
                    snapshot, "io_out_bits_bitmapCheck_jmp_bitmap_check"
                ),
                "af": _val(snapshot, "io_out_bits_af"),
            }
            for i in range(8):
                expected_result[f"ptes_{i}"] = 0
                expected_result[f"cfs_{i}"] = resp_cfs[i]
                actual_result[f"ptes_{i}"] = _val(
                    snapshot, f"io_out_bits_bitmapCheck_ptes_{i}"
                )
                actual_result[f"cfs_{i}"] = _val(
                    snapshot, f"io_out_bits_bitmapCheck_cfs_{i}"
                )
            ut_check(
                "M-BIT-READ-DERIVED",
                expected=expected_result,
                actual=actual_result,
            )
            if disable_after:
                af_val = _val(snapshot, "io_out_bits_af")
                ut_check(
                    "M-BIT-READ-DISABLE",
                    expected={
                        "case": f"iter{iteration}-{mode}",
                        "candidate_issued_after_disable": 1,
                        "cf_ignored_when_disabled": 1,
                        "af": 0,
                    },
                    actual={
                        "case": f"iter{iteration}-{mode}",
                        "candidate_issued_after_disable": 1
                        if len(env.bitmap_req_records) - base_bitmap == 1
                        else 0,
                        "cf_ignored_when_disabled": 1 if af_val == 0 else 0,
                        "af": af_val,
                    },
                )
        else:
            await env.tick()  # disabled normal read result consumed
            record = _result_by_slot(env, slot)
            snapshot = record["snapshot"]
            ut_check(
                "M-BIT-READ-DISABLE",
                expected={
                    "case": f"iter{iteration}-{mode}",
                    "bitmap_requests": 0,
                    "af": 0,
                    "ptes_zero": 1,
                    "cfs_from_entry": 1,
                    "results": 1,
                },
                actual={
                    "case": f"iter{iteration}-{mode}",
                    "bitmap_requests": len(env.bitmap_req_records) - base_bitmap,
                    "af": _val(snapshot, "io_out_bits_af"),
                    "ptes_zero": 1
                    if all(
                        _val(snapshot, f"io_out_bits_bitmapCheck_ptes_{i}") == 0
                        for i in range(8)
                    )
                    else 0,
                    "cfs_from_entry": 1
                    if all(
                        _val(snapshot, f"io_out_bits_bitmapCheck_cfs_{i}")
                        == entry_cfs[i]
                        for i in range(8)
                    )
                    else 0,
                    "results": len(env.result_records) - base_results,
                },
            )
        assert len(env.result_records) - base_results == 1
        assert env.coverage_errors == []


@pytest.mark.random
@pytest.mark.scenario("S-BIT-ARB")
async def test_random_bitmap_arb_two_groups(uca_llptw_env, ut_check, request):
    """Random jump payloads with two-group bitmap arbitration and backpressure."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=bitmap_arb_two_groups")
    for iteration in range(3):
        await _reset_clean(
            env,
            bme=1,
            cmode=0,
            out_ready=1,
            hptw_ready=0,
            mem_ready=1,
            bitmap_ready=0,
        )
        base_bitmap = len(env.bitmap_req_records)
        base_results = len(env.result_records)
        requests = []
        for index in range(6):
            ptes = [_random_pte(rng) for _ in range(8)]
            selected_idx = rng.randrange(8)
            ppn = (
                (rng.getrandbits(24) << 12)
                | (index << 8)
                | rng.randrange(0x100)
            )
            ptes[selected_idx] = make_pte(
                ppn=ppn, v=1, r=1, n=rng.randrange(2)
            )
            requests.append(
                EntryRequest(
                    vpn=(rng.getrandbits(35) << 3) | selected_idx,
                    s2xlate=rng.randrange(2),
                    source=rng.randrange(2),
                    ppn=rng.getrandbits(44),
                    jmp_bitmap_check=1,
                    ptes=tuple(ptes),
                    cfs=tuple(rng.randrange(2) for _ in range(8)),
                    hitway=rng.randrange(16),
                )
            )
        for index, req in enumerate(requests):
            accepted = await env.submit_entry(req, timeout_cycles=10)
            assert accepted["slot"] == index

        expected_first = _jump_expected_req(requests[3], 3)
        for _ in range(rng.randrange(1, 4)):
            wait_ev = await env.tick()
            ut_check(
                "M-BIT-ARB",
                expected={"case": f"iter{iteration}-wait", "req_valid": 1, **expected_first},
                actual={
                    "case": f"iter{iteration}-wait",
                    "req_valid": _val(wait_ev.snapshot, "io_bitmap_req_valid"),
                    "bmppn": _val(wait_ev.snapshot, "io_bitmap_req_bits_bmppn"),
                    "id": _val(wait_ev.snapshot, "io_bitmap_req_bits_id"),
                    "vpn": _val(wait_ev.snapshot, "io_bitmap_req_bits_vpn"),
                    "way_info": _val(
                        wait_ev.snapshot, "io_bitmap_req_bits_way_info"
                    ),
                    "s2xlate": _val(
                        wait_ev.snapshot, "io_bitmap_req_bits_s2xlate"
                    ),
                    "n": _val(wait_ev.snapshot, "io_bitmap_req_bits_n"),
                },
            )

        env.bitmap_ready = 1
        expected_order = [3, 0, 4, 1, 5, 2]
        grant_ids = []
        for expected_slot in expected_order:
            grant_ev = await env.tick()
            rec = grant_ev.bitmap_handshake
            assert rec is not None
            grant_ids.append(rec["id"])
            expected = _jump_expected_req(requests[expected_slot], expected_slot)
            actual = {
                "bmppn": rec["bmppn"],
                "id": rec["id"],
                "vpn": rec["vpn"],
                "way_info": rec["way_info"],
                "s2xlate": rec["s2xlate"],
                "n": rec["n"],
            }
            ut_check(
                "M-BIT-ARB",
                expected={"case": f"iter{iteration}-grant", **expected},
                actual={"case": f"iter{iteration}-grant", **actual},
            )
        cf_by_slot = {}
        for offset, slot_id in enumerate(range(6)):
            cf = rng.randrange(2)
            cf_by_slot[slot_id] = cf
            env.schedule_bitmap_response(
                {
                    "id": slot_id,
                    "cf": cf,
                    "cfs": tuple(rng.randrange(2) for _ in range(8)),
                },
                delay=1 + offset,
            )
        for _ in range(40):
            if len(env.result_records) - base_results >= 6 and not env.slots:
                break
            await env.tick()
        summary = await env.finish(timeout_cycles=20)
        assert summary["outstanding_slots"] == []
        assert len(env.result_records) - base_results == 6
        result_slots = sorted(
            rec["slot"] for rec in env.result_records[base_results:]
        )
        for rec in env.result_records[base_results:]:
            assert _val(rec["snapshot"], "io_out_bits_af") == cf_by_slot[rec["slot"]]
        ut_check(
            "M-BIT-ARB",
            expected={
                "case": f"iter{iteration}-totals",
                "grants": 6,
                "order": expected_order,
                "result_slots": list(range(6)),
            },
            actual={
                "case": f"iter{iteration}-totals",
                "grants": len(env.bitmap_req_records) - base_bitmap,
                "order": grant_ids,
                "result_slots": result_slots,
            },
        )
        assert env.coverage_errors == []


@pytest.mark.random
@pytest.mark.scenario("S-PERF-STATS")
async def test_random_perf_stats_sequence(uca_llptw_env, ut_check, request):
    """Random event schedule with flush/reset; two-stage perf comparison per cycle."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=perf_stats_sequence")
    await _reset_clean(env, out_ready=1, hptw_ready=0, mem_ready=0, bitmap_ready=0)

    events = []
    snapshots = []
    state = {"offer": None, "prior": 0}
    used_keys = set()

    def new_req():
        while True:
            vpn = (rng.getrandbits(35) << 3) | rng.randrange(8)
            if (vpn >> 3) not in used_keys:
                used_keys.add(vpn >> 3)
                return EntryRequest(
                    vpn=vpn,
                    s2xlate=0,
                    source=rng.randrange(2),
                    ppn=rng.getrandbits(44),
                )

    mem_delays = {}
    mem_values = {}

    def mem_response(record):
        slot = record["slot"]
        if slot not in mem_delays:
            mem_delays[slot] = rng.choice([1, 2, 3])
            mem_values[slot] = rng.getrandbits(512)
        return (mem_delays[slot], mem_values[slot])

    env.mem_response_fn = mem_response

    def predict(flush_active):
        occupied = len(env.slots)
        free = occupied < 6
        offer_active = state["offer"] is not None
        p0 = 1 if (offer_active and free) else 0
        p1 = 1 if (offer_active and not free) else 0
        pre_waiting = sum(
            1 for s in env.slots.values() if s.mem_issued and not s.mem_returned
        )
        eligible = sorted(
            s.slot
            for s in env.slots.values()
            if s.read_candidate
            and not s.mem_issued
            and not s.mem_returned
            and not env.mem_mask[s.slot]
        )
        grant = None
        if not flush_active and env.mem_ready and eligible:
            prior = state["prior"]
            grant = next(
                idx
                for offset in range(1, 7)
                for idx in [(prior + offset) % 6]
                if idx in eligible
            )
        p2 = 1 if grant is not None else 0
        return (p0, p1, p2, pre_waiting), grant

    async def step(*, offer=None, mem_ready=None, flush=False, stop_after=False):
        if mem_ready is not None:
            env.mem_ready = mem_ready
        if offer is not None:
            env.offer_entry(offer)
            state["offer"] = offer
        env.config["io_sfence_valid"] = 1 if flush else 0
        expected_event, grant = predict(flush)
        ev = await env.tick()
        env.config["io_sfence_valid"] = 0
        if grant is not None:
            assert ev.mem_handshake is not None, f"expected mem grant slot {grant}"
            assert ev.mem_handshake["id"] == grant
            state["prior"] = grant
        else:
            assert ev.mem_handshake is None, f"unexpected mem grant {ev.mem_handshake}"
        events.append(expected_event)
        snapshots.append(ev.snapshot)
        if stop_after:
            env.stop_entry()
            state["offer"] = None
        elif ev.entry_accept is not None:
            state["offer"] = None
        return ev

    fill_reqs = [new_req() for _ in range(6)]
    for index, req in enumerate(fill_reqs):
        for _ in range(rng.randrange(0, 2)):
            await step(mem_ready=0)
        ev = await step(offer=req, mem_ready=0, stop_after=True)
        assert ev.entry_accept is not None and ev.entry_accept["slot"] == index
    await step(mem_ready=0)  # last pmp0 decision

    seventh = new_req()
    for _ in range(rng.randrange(1, 3)):
        ev = await step(offer=seventh, mem_ready=0)
        assert ev.entry_accept is None
    flush_ev = await step(mem_ready=0, flush=True, stop_after=True)
    assert flush_ev.entry_accept is None

    base_results_r = len(env.result_records)
    recover_reqs = [new_req() for _ in range(3)]
    for index, req in enumerate(recover_reqs):
        for _ in range(rng.randrange(0, 2)):
            await step(mem_ready=0)
        ev = await step(offer=req, mem_ready=0, stop_after=True)
        assert ev.entry_accept is not None and ev.entry_accept["slot"] == index
    await step(mem_ready=0)  # last pmp0 decision

    for _ in range(30):
        if len(env.result_records) - base_results_r >= 3:
            break
        env.mem_ready = 1 if rng.random() < 0.6 else 0
        await step(mem_ready=env.mem_ready)
    for _ in range(40):
        if len(env.result_records) - base_results_r >= 3 and not env.slots:
            break
        await step(mem_ready=1)
    assert len(env.result_records) - base_results_r == 3
    assert not env.slots

    env.mem_ready = 0
    env.stop_entry()
    state["offer"] = None
    reset_events = await env.reset(cycles=1)
    events.append((0, 0, 0, 0))
    snapshots.append(reset_events[0].snapshot)
    events.append((0, 0, 0, 0))
    snapshots.append(reset_events[1].snapshot)
    state["prior"] = 0
    mem_delays.clear()
    mem_values.clear()

    base_results_after_reset = len(env.result_records)
    final_req = new_req()
    ev = await step(offer=final_req, mem_ready=0, stop_after=True)
    assert ev.entry_accept is not None and ev.entry_accept["slot"] == 0
    await step(mem_ready=0)  # pmp0 decision
    issue_ev = await step(mem_ready=1)
    assert issue_ev.mem_handshake is not None
    assert issue_ev.mem_handshake["id"] == 0
    for _ in range(10):
        if (
            len(env.result_records) - base_results_after_reset >= 1
            and not env.slots
        ):
            break
        await step(mem_ready=1)

    expected_perf = [events[index - 2] for index in range(2, len(events))]
    actual_perf = [
        tuple(_val(snapshots[index], f"io_perf_{j}_value") for j in range(4))
        for index in range(2, len(snapshots))
    ]
    assert len(expected_perf) == len(actual_perf)
    assert any(item[0] == 1 for item in expected_perf)
    assert any(item[1] == 1 for item in expected_perf)
    assert any(item[2] == 1 for item in expected_perf)
    expected_p3_max = max(item[3] for item in expected_perf)
    assert expected_p3_max >= 1
    ut_check(
        "M-PERF-LAT",
        expected={"ticks": list(range(2, len(events))), "perf": expected_perf},
        actual={"ticks": list(range(2, len(events))), "perf": actual_perf},
    )
    ut_check(
        "M-PERF-MAP",
        expected={
            "p0_seen": 1,
            "p1_seen": 1,
            "p2_seen": 1,
            "p3_max": expected_p3_max,
            "width_6bit_zero_extended": 1,
        },
        actual={
            "p0_seen": 1 if any(item[0] == 1 for item in actual_perf) else 0,
            "p1_seen": 1 if any(item[1] == 1 for item in actual_perf) else 0,
            "p2_seen": 1 if any(item[2] == 1 for item in actual_perf) else 0,
            "p3_max": max(item[3] for item in actual_perf),
            "width_6bit_zero_extended": 1
            if all(0 <= value < 64 for item in actual_perf for value in item)
            else 0,
        },
    )
    assert env.coverage_errors == []


@pytest.mark.random
@pytest.mark.scenario("S-HYP-RESP-MATCH")
async def test_random_hyp_resp_match_fields(uca_llptw_env, ut_check, request):
    """Random wrong ID/tag values then matching first response with field write-back."""
    env = uca_llptw_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    print(f"seed={seed} node=hyp_resp_match_fields")
    fault_combos = [
        (1, 0, 1),
        (0, 1, 1),
        (0, 0, 0),
        (1, 1, 1),
        (1, 0, 0),
    ]
    for iteration in range(4):
        gpf_in, gaf_in, perm_r = rng.choice(fault_combos)
        await _reset_clean(
            env, out_ready=1, hptw_ready=1, mem_ready=0, bitmap_ready=0
        )
        vpn = rng.getrandbits(38)
        entry_ppn = rng.randrange(1, 1 << 38)
        source = rng.randrange(2)
        request = EntryRequest(
            vpn=vpn, s2xlate=3, source=source, ppn=entry_ppn
        )
        base_hptw = len(env.hptw_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        assert first_ev.hptw_handshake["id"] == slot
        assert first_ev.hptw_handshake["gvpn"] == entry_ppn

        wrong_id = rng.choice([i for i in range(6) if i != slot])
        env.schedule_hptw_response(
            {
                "id": wrong_id,
                "tag": entry_ppn,
                "vmid": rng.getrandbits(14),
                "n": rng.randrange(2),
                "pbmt": rng.randrange(4),
                "ppn": rng.getrandbits(38),
                "perm_d": rng.randrange(2),
                "perm_a": rng.randrange(2),
                "perm_x": rng.randrange(2),
                "perm_w": rng.randrange(2),
                "perm_r": rng.randrange(2),
                "level": rng.randrange(4),
                "gpf": rng.randrange(2),
                "gaf": rng.randrange(2),
            },
            delay=1,
        )
        await env.tick()
        wrong_id_results = len(env.result_records) - base_results
        assert wrong_id_results == 0
        assert len(env.hptw_req_records) - base_hptw == 1

        wrong_tag = entry_ppn ^ (1 << rng.randrange(38))
        env.schedule_hptw_response(
            {
                "id": slot,
                "tag": wrong_tag,
                "vmid": rng.getrandbits(14),
                "n": rng.randrange(2),
                "pbmt": rng.randrange(4),
                "ppn": rng.getrandbits(38),
                "perm_d": rng.randrange(2),
                "perm_a": rng.randrange(2),
                "perm_x": rng.randrange(2),
                "perm_w": rng.randrange(2),
                "perm_r": rng.randrange(2),
                "level": rng.randrange(4),
                "gpf": rng.randrange(2),
                "gaf": rng.randrange(2),
            },
            delay=1,
        )
        await env.tick()
        wrong_tag_results = len(env.result_records) - base_results
        assert wrong_tag_results == 0
        assert len(env.hptw_req_records) - base_hptw == 1

        good_fields = {
            "tag": entry_ppn,
            "vmid": rng.getrandbits(14),
            "n": rng.randrange(2),
            "pbmt": rng.randrange(4),
            "ppn": rng.getrandbits(38),
            "perm_d": rng.randrange(2),
            "perm_a": rng.randrange(2),
            "perm_x": rng.randrange(2),
            "perm_w": rng.randrange(2),
            "perm_r": perm_r,
            "level": rng.randrange(4),
            "gpf": gpf_in,
            "gaf": gaf_in,
        }
        env.schedule_hptw_response({"id": slot, **good_fields}, delay=1)
        await env.tick()  # matching response sampled
        await env.tick()  # result consumed
        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        expected_gpf = 1 if (gpf_in or (not gaf_in and not perm_r)) else 0
        expected_gaf = gaf_in
        expected_fault = 1 if (expected_gpf or expected_gaf) else 0
        expected = {
            "case": f"iter{iteration}-gpf{gpf_in}-gaf{gaf_in}-pr{perm_r}",
            "wrong_id_results": 0,
            "wrong_tag_results": 0,
            "results": 1,
            "hptw_requests": 1,
            "h_resp_entry_tag": good_fields["tag"],
            "h_resp_entry_vmid": good_fields["vmid"],
            "h_resp_entry_n": good_fields["n"],
            "h_resp_entry_pbmt": good_fields["pbmt"],
            "h_resp_entry_ppn": good_fields["ppn"],
            "h_resp_entry_perm_d": good_fields["perm_d"],
            "h_resp_entry_perm_a": good_fields["perm_a"],
            "h_resp_entry_perm_x": good_fields["perm_x"],
            "h_resp_entry_perm_w": good_fields["perm_w"],
            "h_resp_entry_perm_r": good_fields["perm_r"],
            "h_resp_entry_level": good_fields["level"],
            "h_resp_gpf": expected_gpf,
            "h_resp_gaf": expected_gaf,
            "first_s2xlate_fault": expected_fault,
        }
        actual = {
            "case": expected["case"],
            "wrong_id_results": wrong_id_results,
            "wrong_tag_results": wrong_tag_results,
            "results": len(env.result_records) - base_results,
            "hptw_requests": len(env.hptw_req_records) - base_hptw,
            "h_resp_entry_tag": _val(snapshot, "io_out_bits_h_resp_entry_tag"),
            "h_resp_entry_vmid": _val(snapshot, "io_out_bits_h_resp_entry_vmid"),
            "h_resp_entry_n": _val(snapshot, "io_out_bits_h_resp_entry_n"),
            "h_resp_entry_pbmt": _val(snapshot, "io_out_bits_h_resp_entry_pbmt"),
            "h_resp_entry_ppn": _val(snapshot, "io_out_bits_h_resp_entry_ppn"),
            "h_resp_entry_perm_d": _val(
                snapshot, "io_out_bits_h_resp_entry_perm_d"
            ),
            "h_resp_entry_perm_a": _val(
                snapshot, "io_out_bits_h_resp_entry_perm_a"
            ),
            "h_resp_entry_perm_x": _val(
                snapshot, "io_out_bits_h_resp_entry_perm_x"
            ),
            "h_resp_entry_perm_w": _val(
                snapshot, "io_out_bits_h_resp_entry_perm_w"
            ),
            "h_resp_entry_perm_r": _val(
                snapshot, "io_out_bits_h_resp_entry_perm_r"
            ),
            "h_resp_entry_level": _val(
                snapshot, "io_out_bits_h_resp_entry_level"
            ),
            "h_resp_gpf": _val(snapshot, "io_out_bits_h_resp_gpf"),
            "h_resp_gaf": _val(snapshot, "io_out_bits_h_resp_gaf"),
            "first_s2xlate_fault": _val(
                snapshot, "io_out_bits_first_s2xlate_fault"
            ),
        }
        ut_check("M-HYP-MATCH", expected=expected, actual=actual)
        assert env.coverage_errors == []
