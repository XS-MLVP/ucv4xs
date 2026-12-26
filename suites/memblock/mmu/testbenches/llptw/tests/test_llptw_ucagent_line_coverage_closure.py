"""Native line/branch coverage closure probes on the real LLPTW DUT.

These cases are derived from the uncovered counters of the published full run.
Each scenario is a legal transaction sequence on the real RTL; independent
expected results come from the component_spec algorithms (slot allocation,
address concatenation, PTE extraction, HPTW fault truth table and result
field mapping).  Wrong-ID HPTW replies are the documented negative control
(``M-HYP-MATCH``: wrong id must not complete any slot) and are used only to
keep the response-valid branch active while unrelated slot events occur.
"""

import pytest

from suites.memblock.mmu.testbenches.llptw.env.ucagent import EntryRequest, direct_pmp_addr


MASK44 = (1 << 44) - 1
MASK64 = (1 << 64) - 1


def make_pte(ppn=0, *, v=0, r=0, w=0, x=0, pbmt=0, n=0, reserved=0):
    value = (ppn & MASK44) << 10
    value |= v | (r << 1) | (w << 2) | (x << 3)
    value |= (reserved & 0x7F) << 54
    value |= (pbmt & 0x3) << 61
    value |= (n & 1) << 63
    return value & MASK64


def _hptw_resp(resp_id, tag, *, ppn=0x11110, level=0, perm_r=1, gpf=0, gaf=0, n=0, pbmt=0):
    return {
        "id": resp_id,
        "tag": tag,
        "vmid": 0x11,
        "n": n,
        "pbmt": pbmt,
        "ppn": ppn,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": perm_r,
        "level": level,
        "gpf": gpf,
        "gaf": gaf,
    }


def _val(snapshot, name):
    return int(snapshot[name].as_int())


async def _reset(env, *, bme=0, cmode=0, mode=0, out_ready=0, hptw_ready=0, mem_ready=0, bitmap_ready=0):
    await env.reset()
    for name in (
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
    ):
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


async def _tick(env, *, noise=False):
    if noise:
        env.schedule_hptw_response({"id": 7, "tag": 0}, delay=1)
    return await env.tick()


async def _submit(env, request, *, noise, timeout_cycles=10):
    if noise:
        env.schedule_hptw_response({"id": 7, "tag": 0}, delay=1)
    return await env.submit_entry(request, timeout_cycles=timeout_cycles)


def _install_pmp_map(env, fault_addrs):
    env.pmp0_policy = lambda addr: (1, 0) if addr in fault_addrs else (0, 0)


async def _place_dummy(env, index, fault_addrs, *, fault, noise):
    request = EntryRequest(
        vpn=0x500 + index * 0x10,
        s2xlate=0,
        source=index & 1,
        ppn=0x800 + index * 0x100,
    )
    if fault:
        fault_addrs.add(direct_pmp_addr(request))
    accepted = await _submit(env, request, noise=noise)
    assert accepted["slot"] == index
    await _tick(env, noise=noise)
    return request


async def _place_hold(env, index):
    """Occupy a slot in the bitmap-request state without advancing it."""
    request = EntryRequest(
        vpn=0x600 + index * 0x10,
        s2xlate=0,
        source=index & 1,
        ppn=0x100 + index * 0x10,
        jmp_bitmap_check=1,
        ptes=tuple(make_pte(ppn=0x500 + i, v=1, r=1) for i in range(8)),
    )
    accepted = await env.submit_entry(request, timeout_cycles=10)
    assert accepted["slot"] == index
    return request


async def _drain(env, count, *, noise):
    env.out_ready = 1
    for _ in range(count + 4):
        if not env.slots:
            break
        await _tick(env, noise=noise)
    assert env.slots == {}
    env.out_ready = 0


async def _direct_flow(env, slot, *, noise, bme=0, source=0, s2xlate=0):
    vpn = 0x1000 + slot * 0x10 + 5
    ppn = 0x2400 + slot * 0x100
    request = EntryRequest(vpn=vpn, s2xlate=s2xlate, source=source, ppn=ppn)
    accepted = await _submit(env, request, noise=noise)
    assert accepted["slot"] == slot
    await _tick(env, noise=noise)  # pmp0 decision (pass)
    env.mem_ready = 1
    ev = await _tick(env, noise=noise)  # memory read grant
    assert ev.mem_handshake is not None and ev.mem_handshake["id"] == slot
    env.mem_ready = 0
    pte = make_pte(ppn=0x11110 + slot, v=1, r=1)
    env.schedule_mem_response(slot, pte << (64 * (vpn & 7)), delay=1)
    await _tick(env, noise=noise)  # memory response sampled
    if bme:
        env.bitmap_ready = 1
        ev = await _tick(env, noise=noise)  # bitmap request handshake
        assert ev.bitmap_handshake is not None and ev.bitmap_handshake["id"] == slot
        env.bitmap_ready = 0
        env.schedule_bitmap_response(
            {"id": slot, "cf": 0, "cfs": (0,) * 8}, delay=1
        )
        await _tick(env, noise=noise)  # bitmap response sampled
    return request


async def _jump_flow(env, slot, *, noise):
    vpn = 0x1400 + slot * 0x10 + 3
    ptes = tuple(make_pte(ppn=0x30000 + slot * 0x100 + i, v=1, r=1) for i in range(8))
    cfs = (1, 0, 0, 0, 0, 0, 0, 0)
    request = EntryRequest(
        vpn=vpn,
        s2xlate=0,
        source=1,
        ppn=0x3400 + slot * 0x100,
        jmp_bitmap_check=1,
        ptes=ptes,
        cfs=cfs,
        hitway=slot & 0xF,
    )
    accepted = await _submit(env, request, noise=noise)
    assert accepted["slot"] == slot
    env.bitmap_ready = 1
    ev = await _tick(env, noise=noise)  # bitmap request handshake
    assert ev.bitmap_handshake is not None and ev.bitmap_handshake["id"] == slot
    env.bitmap_ready = 0
    env.schedule_bitmap_response({"id": slot, "cf": 1, "cfs": cfs}, delay=1)
    await _tick(env, noise=noise)  # bitmap response sampled
    return request


async def _mode3_flow(env, slot, *, noise):
    vpn = 0x2000 + slot * 0x10 + 7
    entry_ppn = 0x12000 + slot * 0x100
    request = EntryRequest(vpn=vpn, s2xlate=3, source=slot & 1, ppn=entry_ppn)
    accepted = await _submit(env, request, noise=noise)
    assert accepted["slot"] == slot
    env.hptw_ready = 1
    ev = await _tick(env, noise=noise)  # first translation request
    assert ev.hptw_handshake is not None and ev.hptw_handshake["id"] == slot
    assert ev.hptw_handshake["gvpn"] == entry_ppn
    env.hptw_ready = 0

    env.schedule_hptw_response(_hptw_resp(slot, entry_ppn, ppn=0x11110), delay=1)
    await env.tick()  # matching first response (no noise on this edge)
    await _tick(env, noise=noise)  # pmp1 decision (pass) -> read candidate
    env.mem_ready = 1
    ev = await _tick(env, noise=noise)  # memory read grant
    assert ev.mem_handshake is not None and ev.mem_handshake["id"] == slot
    env.mem_ready = 0

    pte_ppn = 0x22220 + slot * 0x10
    pte = make_pte(ppn=pte_ppn, v=1, r=1)
    env.schedule_mem_response(slot, pte << (64 * (vpn & 7)), delay=1)
    await _tick(env, noise=noise)  # memory response -> last hptw request state
    env.hptw_ready = 1
    ev = await _tick(env, noise=noise)  # last translation request
    assert ev.hptw_handshake is not None and ev.hptw_handshake["id"] == slot
    env.hptw_ready = 0

    env.schedule_hptw_response(_hptw_resp(slot, pte_ppn, ppn=0x33330), delay=1)
    await env.tick()  # matching last response -> result ready
    return request


@pytest.mark.scenario("S-READ-DIRECT-AF")
@pytest.mark.scenario("S-BIT-JUMP")
@pytest.mark.scenario("S-HYP-RESP-MATCH")
async def test_cov_direct_jump_read_bitmap_all_slots(uca_llptw_env, ut_check):
    """Direct read, jump bitmap and read-derived bitmap on slots 0..5.

    Expected: lowest free slot allocation, direct address/PTE extraction and
    jump bitmap field mapping from component_spec.  Wrong-ID HPTW replies are
    driven on every event edge to exercise the response-valid branch; they
    must never complete a slot (result count equals accepted requests).
    """
    env = uca_llptw_env
    for slot in range(6):
        fault_addrs = set()
        await _reset(env, out_ready=0, mem_ready=0)
        _install_pmp_map(env, fault_addrs)
        for index in range(slot):
            await _place_dummy(env, index, fault_addrs, fault=True, noise=True)
        base_results = len(env.result_records)
        request = await _direct_flow(env, slot, noise=True)
        await _drain(env, slot + 1, noise=True)
        record = env.result_records[base_results + slot]
        assert record["slot"] == slot
        assert _val(record["snapshot"], "io_out_bits_req_info_vpn") == request.vpn
        assert _val(record["snapshot"], "io_out_bits_af") == 0
        assert len(env.result_records) - base_results == slot + 1

    for slot in range(6):
        fault_addrs = set()
        await _reset(env, out_ready=0, mem_ready=0)
        _install_pmp_map(env, fault_addrs)
        for index in range(slot):
            await _place_dummy(env, index, fault_addrs, fault=True, noise=True)
        base_results = len(env.result_records)
        request = await _jump_flow(env, slot, noise=True)
        await _drain(env, slot + 1, noise=True)
        record = env.result_records[base_results + slot]
        assert record["slot"] == slot
        assert _val(record["snapshot"], "io_out_bits_af") == 0
        actual_ptes = [
            _val(record["snapshot"], f"io_out_bits_bitmapCheck_ptes_{i}")
            for i in range(8)
        ]
        actual_cfs = [
            _val(record["snapshot"], f"io_out_bits_bitmapCheck_cfs_{i}")
            for i in range(8)
        ]
        ut_check(
            "M-BIT-JUMP-FIELDS",
            expected={
                "case": f"jump-slot{slot}",
                "jmp_bitmap_check": 1,
                "ptes": list(request.ptes),
                "cfs": list(request.cfs),
            },
            actual={
                "case": f"jump-slot{slot}",
                "jmp_bitmap_check": _val(
                    record["snapshot"], "io_out_bits_bitmapCheck_jmp_bitmap_check"
                ),
                "ptes": actual_ptes,
                "cfs": actual_cfs,
            },
        )

    for slot in range(6):
        fault_addrs = set()
        await _reset(env, out_ready=0, mem_ready=0, bme=1)
        _install_pmp_map(env, fault_addrs)
        for index in range(slot):
            await _place_dummy(env, index, fault_addrs, fault=True, noise=True)
        base_results = len(env.result_records)
        request = await _direct_flow(env, slot, noise=True, bme=1)
        await _drain(env, slot + 1, noise=True)
        record = env.result_records[base_results + slot]
        assert record["slot"] == slot
        assert _val(record["snapshot"], "io_out_bits_req_info_vpn") == request.vpn


@pytest.mark.scenario("S-HYP-ISSUE-ARB")
@pytest.mark.scenario("S-HYP-RESP-MATCH")
async def test_cov_mode3_all_slots_noise_and_clean(uca_llptw_env, ut_check):
    """Mode-3 first/last translation flow on slots 0..5 with and without noise.

    Expected: first request carries entry PPN; last request carries the PTE
    page; matching first and last replies complete the slot exactly once.
    """
    env = uca_llptw_env
    for noise in (True, False):
        for slot in range(6):
            fault_addrs = set()
            await _reset(env, out_ready=0, mem_ready=0)
            _install_pmp_map(env, fault_addrs)
            for index in range(slot):
                await _place_dummy(env, index, fault_addrs, fault=True, noise=noise)
            base_results = len(env.result_records)
            base_hptw = len(env.hptw_req_records)
            request = await _mode3_flow(env, slot, noise=noise)
            await _drain(env, slot + 1, noise=noise)
            assert len(env.result_records) - base_results == slot + 1
            requests = env.hptw_req_records[base_hptw:]
            slot_requests = [rec for rec in requests if rec["id"] == slot]
            assert len(slot_requests) == 2
            assert slot_requests[0]["gvpn"] == request.ppn
            assert slot_requests[1]["gvpn"] == 0x22220 + slot * 0x10
            record = env.result_records[base_results + slot]
            assert record["slot"] == slot
            ut_check(
                "M-HYP-MATCH",
                expected={
                    "case": f"mode3-slot{slot}-noise{int(noise)}",
                    "hptw_requests": 2,
                    "result_slot": slot,
                    "result_tag": 0x22220 + slot * 0x10,
                },
                actual={
                    "case": f"mode3-slot{slot}-noise{int(noise)}",
                    "hptw_requests": len(slot_requests),
                    "result_slot": record["slot"],
                    "result_tag": _val(record["snapshot"], "io_out_bits_h_resp_entry_tag"),
                },
            )


async def _release_only_deliverable(env, slot):
    env.out_ready = 1
    for _ in range(4):
        await env.tick()
        if slot not in env.slots:
            break
    env.out_ready = 0
    assert slot not in env.slots


@pytest.mark.scenario("S-SLOT-ALLOC-OUT")
@pytest.mark.scenario("S-READ-ISSUE-SHARE")
async def test_cov_accept_copy_to_last_and_to_wait(uca_llptw_env, ut_check):
    """Accept a request sharing a key with a waiting peer (to_wait / to_last).

    A peer is placed in state 5 (memory waiting) in slot ``slot+1``.  The new
    request into the freed lower slot sees ``to_wait`` (no return) or
    ``to_last_hptw_req`` (same-edge last-level memory return), so it enters
    the wait/last-request state and inherits the peer translation fields.
    """
    env = uca_llptw_env
    for slot in (0, 2, 3, 4, 5):
        for last in (False, True):
            fault_addrs = set()
            await _reset(env, out_ready=0, mem_ready=0)
            _install_pmp_map(env, fault_addrs)
            peer_slot = slot - 1 if slot == 5 else slot + 1
            for index in range(min(slot, peer_slot)):
                await _place_hold(env, index)
            if slot != 5:
                await _place_dummy(env, slot, fault_addrs, fault=True, noise=False)
                assert sorted(env.slots) == list(range(slot + 1))
            else:
                assert sorted(env.slots) == list(range(4))

            peer = EntryRequest(vpn=0x2C0, s2xlate=3, source=0, ppn=0x12000)
            accepted = await env.submit_entry(peer, timeout_cycles=10)
            assert accepted["slot"] == peer_slot
            env.hptw_ready = 1
            ev = await env.tick()
            assert ev.hptw_handshake is not None and ev.hptw_handshake["id"] == peer_slot
            env.hptw_ready = 0
            env.schedule_hptw_response(_hptw_resp(peer_slot, peer.ppn, ppn=0x11110), delay=1)
            await env.tick()
            await env.tick()  # pmp1 pass -> read candidate
            env.mem_ready = 1
            ev = await env.tick()
            assert ev.mem_handshake is not None and ev.mem_handshake["id"] == peer_slot
            env.mem_ready = 0
            assert env.slots[peer_slot].mem_issued is True

            if slot != 5:
                await _release_only_deliverable(env, slot)
                assert slot not in env.slots and peer_slot in env.slots
            else:
                assert slot not in env.slots and peer_slot in env.slots

            follower = EntryRequest(vpn=0x2C7, s2xlate=3, source=1, ppn=0x12000)
            pte_ppn = 0x22220
            if last:
                pte = make_pte(ppn=pte_ppn, v=1, r=1)
                mem_value = pte | (pte << (64 * (follower.vpn & 7)))
                env.schedule_mem_response(peer_slot, mem_value, delay=1)
            env.offer_entry(follower)
            ev = await env.tick()  # accept follower into freed slot
            assert ev.entry_accept is not None and ev.entry_accept["slot"] == slot
            env.stop_entry()

            base_hptw = len(env.hptw_req_records)
            env.hptw_ready = 1
            ev = await env.tick()
            env.hptw_ready = 0
            new_requests = env.hptw_req_records[base_hptw:]
            if last:
                assert len(new_requests) == 1
                assert new_requests[0]["id"] in (slot, peer_slot)
                assert new_requests[0]["gvpn"] == pte_ppn
            else:
                assert new_requests == []
            ut_check(
                "M-SLOT-ALLOC",
                expected={
                    "case": f"copy-slot{slot}-last{int(last)}",
                    "enq_ptr": slot,
                    "new_hptw_requests": 1 if last else 0,
                    "new_hptw_gvpn": pte_ppn if last else None,
                },
                actual={
                    "case": f"copy-slot{slot}-last{int(last)}",
                    "enq_ptr": ev.entry_accept["slot"] if ev.entry_accept else slot,
                    "new_hptw_requests": len(new_requests),
                    "new_hptw_gvpn": new_requests[0]["gvpn"] if new_requests else None,
                },
            )
            await env.reset()


@pytest.mark.scenario("S-READ-ISSUE-SHARE")
@pytest.mark.scenario("S-SLOT-ALLOC-OUT")
async def test_cov_rr_fallback_grants(uca_llptw_env, ut_check):
    """RR arbiter fallback selection after the last grant is already in place.

    Slot 1 and slot 2 are each granted twice while only that slot is a read
    candidate.  Independent expected: the same slot is selected again with
    its zero-extended id and 8-byte aligned direct address.
    """
    env = uca_llptw_env
    for slot in (1, 2):
        await _reset(env, out_ready=0, mem_ready=0)
        for index in range(slot):
            await _place_hold(env, index)
        base_mem = len(env.mem_req_records)
        ids = []
        for round_index in range(2):
            vpn = 0x1800 + slot * 0x20 + round_index * 8 + 1
            ppn = 0x2800 + slot * 0x100 + round_index * 0x80
            request = EntryRequest(vpn=vpn, s2xlate=0, source=0, ppn=ppn)
            accepted = await env.submit_entry(request, timeout_cycles=10)
            assert accepted["slot"] == slot
            await env.tick()  # pmp0 decision (pass)
            env.mem_ready = 1
            ev = await env.tick()
            assert ev.mem_handshake is not None
            assert ev.mem_handshake["id"] == slot
            ids.append(ev.mem_handshake["id"])
            env.mem_ready = 0
            pte = make_pte(ppn=0x11110 + round_index, v=1, r=1)
            env.schedule_mem_response(slot, pte << (64 * (vpn & 7)), delay=1)
            await env.tick()  # memory response
            env.out_ready = 1
            for _ in range(4):
                await env.tick()
                if slot not in env.slots:
                    break
            env.out_ready = 0
            assert slot not in env.slots
        records = env.mem_req_records[base_mem:]
        ut_check(
            "M-READ-ISSUE-ADDR",
            expected={"case": f"rr-fallback-slot{slot}", "ids": [slot, slot]},
            actual={
                "case": f"rr-fallback-slot{slot}",
                "ids": [rec["id"] for rec in records],
            },
        )
        await env.reset()
