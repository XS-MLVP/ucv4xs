"""Pytest entry-point templates for active LLPTW verification scenarios.

Stage 13 (create_test_case_templates): every ``active`` scenario in
``ut_project/docs/spec/verification/LLPTW.md`` has a pytest-collected entry
point associated with its real scenario ID via ``@pytest.mark.scenario``.
Each docstring records the legal stimulus, independent oracle/expected result
and completion obligation from the verification specification.

Unimplemented templates deliberately fail with ``assert False, "Not implemented"``
so a collected template can never be mistaken for DUT functional evidence.
Implemented scenario entries already exist in ``tests/test_basic_api.py`` and
are only audited for association there, not duplicated here:
``S-SLOT-ALLOC-OUT`` and ``S-READ-DIRECT-AF``.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.llptw.env.ucagent import SPEC_PORT_WIDTHS, EntryRequest, direct_pmp_addr, extract_pte


MASK64 = (1 << 64) - 1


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
    value = (ppn & ((1 << 44) - 1)) << 10
    value |= v | (r << 1) | (w << 2) | (x << 3) | (u << 4) | (g << 5) | (a << 6) | (d << 7)
    value |= (rsw & 0x3) << 8
    value |= (reserved & 0x7F) << 54
    value |= (pbmt & 0x3) << 61
    value |= (n & 1) << 63
    return value & MASK64


def _jump_expected_req(request, slot):
    selected = request.ptes[request.vpn & 0x7]
    return {
        "bmppn": (selected >> 10) & ((1 << 36) - 1),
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


def _hpaddr_low48(page38, vpn, level=0, n=0, original_ppn20=0):
    if level == 0:
        if n:
            translated = ((page38 >> 4) << 4) | (original_ppn20 & 0xF)
        else:
            translated = page38 & ((1 << 38) - 1)
    elif level == 1:
        translated = ((page38 >> 9) << 9) | (original_ppn20 & 0x1FF)
    elif level == 2:
        translated = ((page38 >> 18) << 18) | (original_ppn20 & 0x3FFFF)
    elif level == 3:
        translated = ((page38 >> 27) << 27) | (original_ppn20 & 0x7FFFFFF)
    else:
        raise ValueError(level)
    return ((translated & ((1 << 36) - 1)) << 12) | ((vpn & 0x1FF) << 3)


async def _flow_mode3_to_last_req(
    env,
    request,
    *,
    first_response,
    pte,
):
    """Drive one mode-3 request through first translation, read return and to the last request."""
    accepted = await env.submit_entry(request, timeout_cycles=10)
    slot = accepted["slot"]
    first_ev = await env.tick()
    first_req = first_ev.hptw_handshake
    assert first_req is not None, "first translation request handshake expected"
    assert first_req["id"] == slot
    assert first_req["gvpn"] == request.ppn

    env.schedule_hptw_response(first_response, delay=1)
    await env.tick()  # first response sampled
    pmp1_ev = await env.tick()  # pmp1 decision cycle
    mem_ev = await env.tick()  # memory read issue handshake
    assert mem_ev.mem_handshake is not None, "memory read handshake expected after first success"
    assert mem_ev.mem_handshake["id"] == slot
    mem_value = (pte & MASK64) << (64 * (request.vpn & 0x7))
    env.schedule_mem_response(slot, mem_value, delay=1)
    await env.tick()  # memory return sampled, enters last translation request state
    last_ev = await env.tick()  # last translation request handshake
    last_req = last_ev.hptw_handshake
    assert last_req is not None, "last translation request handshake expected"
    assert last_req["id"] == slot
    return {
        "slot": slot,
        "first_req": first_req,
        "pmp1_ev": pmp1_ev,
        "mem_ev": mem_ev,
        "last_req": last_req,
        "pmp1_addr": _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"),
    }


@pytest.mark.scenario("S-SLOT-ENV")
async def test_template_slot_env_legal_domain(uca_llptw_env, ut_check):
    """S-SLOT-ENV (FC-SLOT, CK-ENV).

    Legal stimulus: upstream holds entry valid and full payload while
    ``io_in_valid=1``, ``io_in_ready=0`` and there is no flush/reset cancel;
    each responder returns only live issued IDs once, translation tags match
    recorded page numbers, protection responses align with the registered
    address cycle, bitmap responses hold under backpressure, shared keys keep
    one access semantics with stale responses isolated, reset release avoids
    the sampling clock edge, and liveness has no fixed upper bound.

    Independent expected/oracle: ``LLPTW/component_spec.md`` transaction model,
    Appendix A protocol columns and CK-ENV assumptions; monitor/assertions on
    blocking, response and cancel cycles see zero violations on legal flows and
    detect a negative control that relaxes a constraint. This is a stimulus
    precondition only, not proof of DUT correctness.

    Completion: continuous monitor/assertion during every active scenario run;
    legal flows clean and negative control caught.

    Planned matrix units: M-SLOT-ENV-HOLD, M-SLOT-ENV-RESP, M-SLOT-ENV-ISOL.
    """
    env = uca_llptw_env
    config_keys = (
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

    async def prepare(bme=0):
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.config["io_csr_mbmc_BME"] = bme
        env.out_ready = 1
        env.hptw_ready = 0
        env.mem_ready = 0
        env.bitmap_ready = 0
        env.cache_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        env.pmp0_policy = lambda addr: (0, 0)
        env.pmp1_policy = lambda addr: (0, 0)
        env.mem_mask = [0] * 6
        env.flush_latch = [0] * 6

    # --- HOLD legal: blocked entry holds valid and payload stable. ---
    await prepare()
    env.out_ready = 0
    fill_reqs = [
        EntryRequest(
            vpn=0x100 + index * 0x10,
            s2xlate=0,
            source=index & 1,
            ppn=0x2000 + index * 0x100,
        )
        for index in range(7)
    ]
    for index in range(6):
        accepted = await env.submit_entry(fill_reqs[index], timeout_cycles=10)
        assert accepted["slot"] == index
    await env.tick()  # last pmp decision
    env.offer_entry(fill_reqs[6])
    hold1 = await env.tick()
    payload1 = env.ports.input_channel_state("entry")
    hold2 = await env.tick()
    payload2 = env.ports.input_channel_state("entry")
    ut_check(
        "M-SLOT-ENV-HOLD",
        expected={
            "blocked_valid_t1": 1,
            "blocked_in_ready": 0,
            "payload_stable": 1,
            "hold_violation": 0,
        },
        actual={
            "blocked_valid_t1": env.ports.input_value("entry", "io_in_valid"),
            "blocked_in_ready": _val(hold2.snapshot, "io_in_ready"),
            "payload_stable": 1 if payload1 == payload2 else 0,
            "hold_violation": 0 if payload1 == payload2 else 1,
        },
    )
    env.stop_entry()

    # --- RESP legal: live IDs once, tag matches page, aligned protection, bitmap hold. ---
    await prepare()
    env.mem_ready = 1
    base_mem = len(env.mem_req_records)
    base_results = len(env.result_records)
    req_direct = EntryRequest(vpn=0x1A0, s2xlate=0, source=1, ppn=0x2200)
    accepted = await env.submit_entry(req_direct, timeout_cycles=10)
    slot = accepted["slot"]
    pmp_ev = await env.tick()
    protect_aligned = (
        _val(pmp_ev.snapshot, "io_pmp_0_req_bits_addr")
        == direct_pmp_addr(req_direct)
    )
    mem_ev = await env.tick()
    assert mem_ev.mem_handshake is not None
    issued_id = mem_ev.mem_handshake["id"]
    pte = make_pte(ppn=0x12340, v=1, r=1)
    env.schedule_mem_response(
        issued_id, (pte & MASK64) << (64 * (req_direct.vpn & 0x7)), delay=1
    )
    await env.tick()  # response
    await env.tick()  # result
    mem_live_once = (
        len(env.mem_req_records) - base_mem == 1
        and issued_id == slot
        and len(env.result_records) - base_results == 1
    )

    await prepare()
    env.hptw_ready = 1
    env.mem_ready = 1
    req3 = EntryRequest(vpn=0x1A0, s2xlate=3, source=0, ppn=0x2200)
    accepted3 = await env.submit_entry(req3, timeout_cycles=10)
    slot3 = accepted3["slot"]
    first_ev = await env.tick()
    assert first_ev.hptw_handshake is not None
    recorded_page = first_ev.hptw_handshake["gvpn"]
    tag = recorded_page & ((1 << 38) - 1)
    env.schedule_hptw_response(
        {
            "id": slot3,
            "tag": tag,
            "vmid": 0x11,
            "n": 0,
            "pbmt": 0,
            "ppn": 0x1111,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": 1,
            "level": 0,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()  # response
    pmp1_ev = await env.tick()
    expected_hpaddr = _hpaddr_low48(0x1111, req3.vpn, level=0, n=0, original_ppn20=req3.ppn)
    tag_matches = (
        (tag == (recorded_page & ((1 << 38) - 1)))
        and _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr") == expected_hpaddr
    )

    await prepare(bme=1)
    env.bitmap_ready = 1
    ptes = tuple(make_pte(ppn=0x3300 + i, v=1, r=1) for i in range(8))
    req_jmp = EntryRequest(
        vpn=0x305,
        s2xlate=0,
        source=0,
        ppn=0x2600,
        jmp_bitmap_check=1,
        ptes=ptes,
        cfs=(0,) * 8,
        hitway=0x1,
    )
    base_bitmap = len(env.bitmap_req_records)
    accepted_jmp = await env.submit_entry(req_jmp, timeout_cycles=10)
    slot_jmp = accepted_jmp["slot"]
    bm_ev = await env.tick()
    assert bm_ev.bitmap_handshake is not None
    wait_id = bm_ev.bitmap_handshake["id"]
    env.schedule_bitmap_response(
        {"id": wait_id, "cf": 1, "cfs": (1,) * 8}, delay=1
    )
    bm_resp_ev = await env.tick()
    bitmap_resp_ok = (
        bm_resp_ev.bitmap_resp_handshake is not None
        and bm_resp_ev.bitmap_resp_handshake["id"] == wait_id
        and _val(bm_resp_ev.snapshot, "io_bitmap_resp_ready") == 1
        and len(env.bitmap_req_records) - base_bitmap == 1
    )
    await env.tick()  # result

    # Responder hold under response backpressure (environment premise self-check).
    await prepare()
    env.schedule_bitmap_response(
        {"id": 0, "cf": 1, "cfs": (1,) * 8}, delay=1
    )
    hold_ev1 = await env.tick()
    active_after_1 = env._bitmap_active is not None
    valid_input_1 = env.ports.input_value("bitmap", "io_bitmap_resp_valid")
    ready_1 = _val(hold_ev1.snapshot, "io_bitmap_resp_ready")
    hold_ev2 = await env.tick()
    active_after_2 = env._bitmap_active is not None
    bitmap_hold_ok = (
        ready_1 == 0
        and active_after_1
        and active_after_2
        and valid_input_1 == 1
    )
    ut_check(
        "M-SLOT-ENV-RESP",
        expected={
            "protect_addr_aligned": 1,
            "mem_live_id_once": 1,
            "hptw_tag_matches_page": 1,
            "bitmap_resp_matches_wait_id": 1,
            "bitmap_hold_under_backpressure": 1,
            "coverage_errors": 0,
        },
        actual={
            "protect_addr_aligned": 1 if protect_aligned else 0,
            "mem_live_id_once": 1 if mem_live_once else 0,
            "hptw_tag_matches_page": 1 if tag_matches else 0,
            "bitmap_resp_matches_wait_id": 1 if bitmap_resp_ok else 0,
            "bitmap_hold_under_backpressure": 1 if bitmap_hold_ok else 0,
            "coverage_errors": len(env.coverage_errors),
        },
    )

    # --- ISOL: shared key single read, stale response isolated, reset release, delayed liveness. ---
    await prepare()
    env.out_ready = 1
    env.mem_ready = 0
    req_old = EntryRequest(vpn=0x1A0, s2xlate=0, source=0, ppn=0x2000)
    req_new = EntryRequest(vpn=0x1A7, s2xlate=0, source=1, ppn=0x2400)
    base_shared = len(env.mem_req_records)
    base_results = len(env.result_records)
    accepted = await env.submit_entry(req_old, timeout_cycles=10)
    assert accepted["slot"] == 0
    await env.tick()  # pmp0 -> state 4
    env.mem_ready = 1
    issue_ev = await env.tick()
    assert issue_ev.mem_handshake is not None
    env.mem_ready = 0
    accepted_new = await env.submit_entry(req_new, timeout_cycles=10)
    assert accepted_new["slot"] == 1
    pte0 = make_pte(ppn=0x11110, v=1, r=1)
    pte7 = make_pte(ppn=0x22220, v=1, r=1)
    shared_return = pte0 | (pte7 << (64 * 7))
    env.schedule_mem_response(0, shared_return, delay=1)
    await env.tick()  # response
    await env.tick()  # result 0
    await env.tick()  # result 1
    shared_one_read = (
        len(env.mem_req_records) - base_shared == 1
        and len(env.result_records) - base_results == 2
    )

    await prepare()
    env.mem_ready = 1
    req_s = EntryRequest(vpn=0x200, s2xlate=0, source=0, ppn=0x2800)
    base_stale = len(env.result_records)
    base_stale_mem = len(env.mem_req_records)
    accepted = await env.submit_entry(req_s, timeout_cycles=10)
    assert accepted["slot"] == 0
    await env.tick()  # pmp0 decision
    issue_ev = await env.tick()
    assert issue_ev.mem_handshake is not None
    recovery_req = EntryRequest(vpn=0x300, s2xlate=0, source=1, ppn=0x2A00)
    reset_events = await env.reset(cycles=1, offer=recovery_req)
    release_ev = reset_events[1]
    reset_release_accept = (
        release_ev.entry_accept is not None
        and release_ev.entry_accept["slot"] == 0
    )
    env.out_ready = 1
    env.mem_ready = 0
    env.auto_mem = False
    env.schedule_mem_response(
        0, (pte0 & MASK64) << (64 * (req_s.vpn & 0x7)), delay=1
    )
    await env.tick()  # stale response sampled after reset
    await env.tick()
    stale_isolated = len(env.result_records) == base_stale
    env.mem_ready = 1
    env.mem_response_fn = lambda record, value=pte0: (5, value)
    env.out_ready = 1
    for _ in range(20):
        await env.tick()
        if len(env.result_records) > base_stale:
            break
    delayed_liveness = len(env.result_records) - base_stale == 1
    ut_check(
        "M-SLOT-ENV-ISOL",
        expected={
            "shared_single_read": 1,
            "stale_response_isolated": 1,
            "reset_release_accepts": 1,
            "delayed_liveness_completes": 1,
            "coverage_errors": 0,
        },
        actual={
            "shared_single_read": 1 if shared_one_read else 0,
            "stale_response_isolated": 1 if stale_isolated else 0,
            "reset_release_accepts": 1 if reset_release_accept else 0,
            "delayed_liveness_completes": 1 if delayed_liveness else 0,
            "coverage_errors": len(env.coverage_errors),
        },
    )

    # --- HOLD negative control: relaxing the hold constraint is detected by the monitor. ---
    await prepare()
    env.out_ready = 0
    for index in range(6):
        accepted = await env.submit_entry(fill_reqs[index], timeout_cycles=10)
        assert accepted["slot"] == index
    await env.tick()
    env.offer_entry(fill_reqs[6])
    await env.tick()  # blocked: _prev_offer recorded
    env.stop_entry()  # violate hold: valid withdrawn while still not accepted

    def negative_check(check_id, *, expected, actual):
        if expected != actual:
            raise AssertionError(
                f"negative control detected by {check_id}: expected={expected} actual={actual}"
            )
        return None

    previous_check = env.ut_check
    env.ut_check = negative_check
    caught = 0
    try:
        await env.tick()
    except AssertionError as exc:
        if "M-SLOT-ENV-HOLD" in str(exc):
            caught = 1
    env.ut_check = previous_check
    ut_check(
        "M-SLOT-ENV-HOLD",
        expected={"negative_control_caught": 1},
        actual={"negative_control_caught": caught},
    )


@pytest.mark.scenario("S-SLOT-FULL-RELEASE")
async def test_template_slot_full_release(uca_llptw_env, ut_check):
    """S-SLOT-FULL-RELEASE (FC-SLOT, CK-SLOT).

    Legal stimulus: occupy all six slots with unconsumed, uncancelled records
    and keep a seventh legal entry request asserted. Round A: no output-side
    handshake this cycle. Round B: release one slot via a result or recache
    handshake in the same cycle while holding the seventh request into the
    next cycle.

    Independent expected/oracle: P-SLOT full-slot and allocation/release order
    plus an independent slot occupancy ledger. Round A must keep
    ``io_in_ready=0`` with no entry handshake. Round B still refuses the entry
    in the release cycle and accepts it on the next cycle at the lowest free
    slot after release; allocation/release IDs match the ledger per cycle with
    no over/under-acceptance.

    Completion: compare both no-release and same-cycle-release rounds; adjacent
    cycles' handshakes and allocated/released IDs agree without borrowing the
    same-cycle released slot.

    Planned matrix units: M-SLOT-FULL-NORELEASE, M-SLOT-FULL-SAMERELEASE.
    """
    env = uca_llptw_env
    config_keys = (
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
    await env.reset()
    for name in config_keys:
        env.config[name] = 0
    env.out_ready = 0
    env.hptw_ready = 0
    env.mem_ready = 0
    env.bitmap_ready = 0
    env.auto_mem = False
    env.mem_response_fn = None
    reqs = [
        EntryRequest(
            vpn=0x100 + index * 0x10,
            s2xlate=0,
            source=index & 1,
            ppn=0x2000 + index * 0x100,
        )
        for index in range(7)
    ]
    fault_addr = direct_pmp_addr(reqs[5])
    env.pmp0_policy = lambda addr: (1, 0) if addr == fault_addr else (0, 0)
    base_entries = len(env.entry_records)
    for index in range(6):
        accepted = await env.submit_entry(reqs[index], timeout_cycles=10)
        assert accepted["slot"] == index
    await env.tick()  # slot 5 pmp decision -> result held
    assert env.slots[5].pmp_fault is True
    env.offer_entry(reqs[6], )

    # Round A: full slots with no release: seventh request refused.
    round_a = await env.tick()
    ut_check(
        "M-SLOT-FULL-NORELEASE",
        expected={
            "in_ready": 0,
            "entry_accepted": 0,
            "entry_valid": 1,
            "occupancy": 6,
        },
        actual={
            "in_ready": _val(round_a.snapshot, "io_in_ready"),
            "entry_accepted": 0 if round_a.entry_accept is None else 1,
            "entry_valid": env.ports.input_value("entry", "io_in_valid"),
            "occupancy": len(env.slots),
        },
    )

    # Round B: same-cycle result release still refuses the entry; next cycle accepts at freed slot 5.
    env.out_ready = 1
    round_b = await env.tick()
    ut_check(
        "M-SLOT-FULL-SAMERELEASE",
        expected={
            "release_cycle_in_ready": 0,
            "release_cycle_entry_accepted": 0,
            "release_handshake": 1,
            "release_slot": 5,
        },
        actual={
            "release_cycle_in_ready": _val(round_b.snapshot, "io_in_ready"),
            "release_cycle_entry_accepted": 0
            if round_b.entry_accept is None
            else 1,
            "release_handshake": 1
            if round_b.result_handshake is not None
            else 0,
            "release_slot": (
                round_b.result_handshake["slot"]
                if round_b.result_handshake is not None
                else -1
            ),
        },
    )
    next_round = await env.tick()
    env.stop_entry()
    ut_check(
        "M-SLOT-FULL-SAMERELEASE",
        expected={
            "next_cycle_in_ready": 1,
            "next_cycle_accepted_slot": 5,
            "entries_delta": 1,
            "occupancy_after": 6,
        },
        actual={
            "next_cycle_in_ready": _val(next_round.snapshot, "io_in_ready"),
            "next_cycle_accepted_slot": (
                next_round.entry_accept["slot"]
                if next_round.entry_accept is not None
                else -1
            ),
            "entries_delta": len(env.entry_records) - base_entries - 6,
            "occupancy_after": len(env.slots),
        },
    )


@pytest.mark.scenario("S-SLOT-WAITCOVER")
async def test_template_slot_waitcover(uca_llptw_env, ut_check):
    """S-SLOT-WAITCOVER (FC-SLOT, CK-WAIT).

    Legal stimulus: with six occupied uncancelled slots hold entry
    ``io_in_valid=1`` and ``io_in_ready=0``; construct one cycle with no
    result/recache handshake and one cycle with a result or recache handshake.

    Independent expected/oracle: P-SLOT CK-WAIT and COV-FULL coverage contract.
    Neither cycle produces an entry handshake; the COV-FULL log records both
    full-wait without release and full-wait with same-cycle release classes,
    and display values are never used to infer acceptance.

    Completion: both wait coverage bins hit at least once from traces already
    passing slot-ledger comparison.

    Planned matrix units: M-SLOT-WAIT-NOHS, M-SLOT-WAIT-HS.
    """
    env = uca_llptw_env
    config_keys = (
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
    await env.reset()
    for name in config_keys:
        env.config[name] = 0
    env.out_ready = 0
    env.hptw_ready = 0
    env.mem_ready = 0
    env.bitmap_ready = 0
    env.auto_mem = False
    env.mem_response_fn = None
    reqs = [
        EntryRequest(
            vpn=0x100 + index * 0x10,
            s2xlate=0,
            source=index & 1,
            ppn=0x2000 + index * 0x100,
        )
        for index in range(7)
    ]
    fault_addr = direct_pmp_addr(reqs[5])
    env.pmp0_policy = lambda addr: (1, 0) if addr == fault_addr else (0, 0)
    base_entries = len(env.entry_records)
    for index in range(6):
        accepted = await env.submit_entry(reqs[index], timeout_cycles=10)
        assert accepted["slot"] == index
    await env.tick()  # slot 5 pmp decision -> result held
    env.offer_entry(reqs[6])

    no_hs_ev = await env.tick()
    ut_check(
        "M-SLOT-WAIT-NOHS",
        expected={
            "entry_valid_on_bus": 1,
            "in_ready": 0,
            "entry_accepted": 0,
            "wait_class": "wait_no_handshake",
            "release_handshake": 0,
        },
        actual={
            "entry_valid_on_bus": env.ports.input_value("entry", "io_in_valid"),
            "in_ready": _val(no_hs_ev.snapshot, "io_in_ready"),
            "entry_accepted": 0 if no_hs_ev.entry_accept is None else 1,
            "wait_class": no_hs_ev.entry_full_wait,
            "release_handshake": 1
            if no_hs_ev.result_handshake is not None
            else 0,
        },
    )

    env.out_ready = 1
    with_hs_ev = await env.tick()
    env.stop_entry()
    ut_check(
        "M-SLOT-WAIT-HS",
        expected={
            "entry_valid_on_bus": 1,
            "in_ready": 0,
            "entry_accepted": 0,
            "wait_class": "wait_with_handshake",
            "release_handshake": 1,
            "release_slot": 5,
            "entries_delta": 0,
        },
        actual={
            "entry_valid_on_bus": env.ports.input_value("entry", "io_in_valid"),
            "in_ready": _val(with_hs_ev.snapshot, "io_in_ready"),
            "entry_accepted": 0 if with_hs_ev.entry_accept is None else 1,
            "wait_class": with_hs_ev.entry_full_wait,
            "release_handshake": 1
            if with_hs_ev.result_handshake is not None
            else 0,
            "release_slot": (
                with_hs_ev.result_handshake["slot"]
                if with_hs_ev.result_handshake is not None
                else -1
            ),
            "entries_delta": len(env.entry_records) - base_entries - 6,
        },
    )


@pytest.mark.scenario("S-SLOT-REQCACHE")
async def test_template_slot_reqcache(uca_llptw_env, ut_check):
    """S-SLOT-REQCACHE (FC-SLOT, CK-SLOT).

    Legal stimulus: build three predecessor states where a peer entry already
    has a pending deliverable result, has bitmap work, or has an outstanding
    last translation; submit a normal non-jump peer request (same
    ``vpn[37:3]`` and same ``s2xlate``) in a cycle with no shareable issue
    opportunity for the peer; include a control where a shareable issue
    opportunity exists; sample the cache handshake on
    ``io_cache_valid && io_cache_ready``.

    Independent expected/oracle: P-SLOT recache eligibility, bitwise-OR key
    (single candidate equals selection) and release semantics with an
    independent slot ledger. Each of the three predecessor states makes the
    eligible normal request a recache candidate with ``io_cache_valid=1``;
    single-candidate key matches the candidate; the cache handshake releases
    only its own slot once without requiring a result handshake; no candidate
    drives ``io_cache_valid=0`` and ignores payload; the share-opportunity
    control does not become a candidate; display without handshake releases
    nothing. Multiple concurrent candidates stay out of this scenario
    (FC-CACHE-CONC).

    Completion: at least one example for each of the three candidate
    conditions and the share-opportunity control compared field by field;
    candidate key matches and release slot is unique.

    Planned matrix units: M-SLOT-REQCACHE-CAND, M-SLOT-REQCACHE-KEYFREE,
    M-SLOT-REQCACHE-SHARE.
    """
    env = uca_llptw_env
    config_keys = (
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

    async def prepare():
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 0
        env.cache_ready = 0
        env.hptw_ready = 0
        env.mem_ready = 0
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        env.pmp0_policy = lambda addr: (0, 0)
        env.pmp1_policy = lambda addr: (0, 0)
        env.mem_mask = [0] * 6
        env.flush_latch = [0] * 6

    # No candidate: cache_valid low, cache handshake never occurs.
    await prepare()
    env.cache_ready = 1
    base_no_cand = len(env.cache_records)
    empty_ev = await env.tick()
    no_candidate_valid = _val(empty_ev.snapshot, "io_cache_valid")
    no_candidate_handshake = len(env.cache_records) - base_no_cand

    # Case A: predecessor with pending deliverable result.
    await prepare()
    pred_req = EntryRequest(vpn=0x1A0, s2xlate=0, source=0, ppn=0x2000)
    peer_req = EntryRequest(vpn=0x1A7, s2xlate=0, source=1, ppn=0x2400)
    pred_addr = direct_pmp_addr(pred_req)
    env.pmp0_policy = lambda addr: (1, 0) if addr == pred_addr else (0, 0)
    base_cache = len(env.cache_records)
    base_results = len(env.result_records)
    acc_pred = await env.submit_entry(pred_req, timeout_cycles=10)
    assert acc_pred["slot"] == 0
    await env.tick()  # pmp0 fault -> result state 6 held
    assert env.slots[0].pmp_fault is True
    acc_peer = await env.submit_entry(peer_req, timeout_cycles=10)
    assert acc_peer["slot"] == 1
    display_ev = await env.tick()
    key_match = (
        _val(display_ev.snapshot, "io_cache_bits_vpn") == peer_req.vpn
        and _val(display_ev.snapshot, "io_cache_bits_s2xlate") == peer_req.s2xlate
        and _val(display_ev.snapshot, "io_cache_bits_source") == peer_req.source
    )
    ut_check(
        "M-SLOT-REQCACHE-CAND",
        expected={"condition": "result", "cache_valid": 1, "key_match": 1},
        actual={
            "condition": "result",
            "cache_valid": _val(display_ev.snapshot, "io_cache_valid"),
            "key_match": 1 if key_match else 0,
        },
    )
    display_no_release = 1 if 1 in env.slots else 0
    env.cache_ready = 1
    handshake_ev = await env.tick()
    cache_records = env.cache_records[base_cache:]
    released_slot = (
        cache_records[0].get("released_slot", -1) if cache_records else -1
    )
    after_ev = await env.tick()
    ut_check(
        "M-SLOT-REQCACHE-KEYFREE",
        expected={
            "no_candidate_valid": 0,
            "no_candidate_handshake": 0,
            "candidate_key_match": 1,
            "display_no_release": 1,
            "cache_handshake": 1,
            "released_slot": 1,
            "released_once": 1,
            "pred_slot_kept": 1,
            "peer_slot_removed": 1,
            "cache_valid_after_release": 0,
            "no_result_required": 1,
        },
        actual={
            "no_candidate_valid": no_candidate_valid,
            "no_candidate_handshake": no_candidate_handshake,
            "candidate_key_match": 1 if key_match else 0,
            "display_no_release": display_no_release,
            "cache_handshake": len(cache_records),
            "released_slot": released_slot,
            "released_once": 1
            if sum(
                1 for rec in cache_records if rec.get("released_slot") == 1
            )
            == 1
            else 0,
            "pred_slot_kept": 1 if 0 in env.slots else 0,
            "peer_slot_removed": 1 if 1 not in env.slots else 0,
            "cache_valid_after_release": _val(
                after_ev.snapshot, "io_cache_valid"
            ),
            "no_result_required": 1
            if len(env.result_records) == base_results
            else 0,
        },
    )

    # Case B: predecessor with bitmap work.
    await prepare()
    ptes = tuple(make_pte(ppn=0x3300 + i, v=1, r=1) for i in range(8))
    pred_bm = EntryRequest(
        vpn=0x300,
        s2xlate=0,
        source=0,
        ppn=0x2600,
        jmp_bitmap_check=1,
        ptes=ptes,
        cfs=(0,) * 8,
        hitway=0x1,
    )
    peer_bm = EntryRequest(vpn=0x307, s2xlate=0, source=1, ppn=0x2800)
    acc_pred = await env.submit_entry(pred_bm, timeout_cycles=10)
    assert acc_pred["slot"] == 0
    acc_peer = await env.submit_entry(peer_bm, timeout_cycles=10)
    assert acc_peer["slot"] == 1
    display_ev = await env.tick()
    key_match = (
        _val(display_ev.snapshot, "io_cache_bits_vpn") == peer_bm.vpn
        and _val(display_ev.snapshot, "io_cache_bits_s2xlate") == peer_bm.s2xlate
        and _val(display_ev.snapshot, "io_cache_bits_source") == peer_bm.source
    )
    ut_check(
        "M-SLOT-REQCACHE-CAND",
        expected={"condition": "bitmap", "cache_valid": 1, "key_match": 1},
        actual={
            "condition": "bitmap",
            "cache_valid": _val(display_ev.snapshot, "io_cache_valid"),
            "key_match": 1 if key_match else 0,
        },
    )
    env.cache_ready = 1
    bm_handshake_ev = await env.tick()
    env.cache_ready = 0
    ut_check(
        "M-SLOT-REQCACHE-KEYFREE",
        expected={"case": "bitmap-release", "released_slot": 1, "pred_kept": 1},
        actual={
            "case": "bitmap-release",
            "released_slot": (
                bm_handshake_ev.cache_handshake.get("released_slot", -1)
                if bm_handshake_ev.cache_handshake is not None
                else -1
            ),
            "pred_kept": 1 if 0 in env.slots else 0,
        },
    )

    # Case C: predecessor with outstanding last translation.
    await prepare()
    req_old3 = EntryRequest(vpn=0x400, s2xlate=3, source=0, ppn=0x2A00)
    peer_last = EntryRequest(vpn=0x407, s2xlate=3, source=1, ppn=0x2C00)
    env.hptw_ready = 1
    env.mem_ready = 1
    accepted = await env.submit_entry(req_old3, timeout_cycles=10)
    assert accepted["slot"] == 0
    first_ev = await env.tick()
    assert first_ev.hptw_handshake is not None
    env.schedule_hptw_response(
        {
            "id": 0,
            "tag": req_old3.ppn,
            "vmid": 0x11,
            "n": 0,
            "pbmt": 0,
            "ppn": 0x1111,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": 1,
            "level": 0,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()  # first response
    await env.tick()  # pmp1 decision
    mem_ev = await env.tick()
    assert mem_ev.mem_handshake is not None
    env.hptw_ready = 0
    env.mem_ready = 0
    pte_page = 0x12340
    pte = make_pte(ppn=pte_page, v=1, r=1)
    env.schedule_mem_response(
        0, (pte & MASK64) << (64 * (req_old3.vpn & 0x7)), delay=1
    )
    await env.tick()  # memory return -> state 7 last-class candidate (hptw_ready 0)
    acc_peer = await env.submit_entry(peer_last, timeout_cycles=10)
    assert acc_peer["slot"] == 1
    display_ev = await env.tick()
    key_match = (
        _val(display_ev.snapshot, "io_cache_bits_vpn") == peer_last.vpn
        and _val(display_ev.snapshot, "io_cache_bits_s2xlate") == peer_last.s2xlate
        and _val(display_ev.snapshot, "io_cache_bits_source") == peer_last.source
    )
    ut_check(
        "M-SLOT-REQCACHE-CAND",
        expected={"condition": "last_hptw", "cache_valid": 1, "key_match": 1},
        actual={
            "condition": "last_hptw",
            "cache_valid": _val(display_ev.snapshot, "io_cache_valid"),
            "key_match": 1 if key_match else 0,
        },
    )
    env.cache_ready = 1
    last_handshake_ev = await env.tick()
    env.cache_ready = 0
    ut_check(
        "M-SLOT-REQCACHE-KEYFREE",
        expected={"case": "last-hptw-release", "released_slot": 1, "pred_kept": 1},
        actual={
            "case": "last-hptw-release",
            "released_slot": (
                last_handshake_ev.cache_handshake.get("released_slot", -1)
                if last_handshake_ev.cache_handshake is not None
                else -1
            ),
            "pred_kept": 1 if 0 in env.slots else 0,
        },
    )

    # Case D: share opportunity exists -> peer joins read wait instead of becoming cache candidate.
    await prepare()
    req0 = EntryRequest(vpn=0x110, s2xlate=0, source=0, ppn=0x2000)
    req1 = EntryRequest(vpn=0x111, s2xlate=0, source=1, ppn=0x2200)
    req2 = EntryRequest(vpn=0x117, s2xlate=0, source=1, ppn=0x2400)
    reject_addr = direct_pmp_addr(req1)
    env.pmp0_policy = lambda addr: (1, 0) if addr == reject_addr else (0, 0)
    base_mem = len(env.mem_req_records)
    base_cache = len(env.cache_records)
    acc0 = await env.submit_entry(req0, timeout_cycles=10)
    assert acc0["slot"] == 0
    await env.tick()  # slot 0 pmp0 -> state 4 candidate
    acc1 = await env.submit_entry(req1, timeout_cycles=10)
    assert acc1["slot"] == 1
    await env.tick()  # slot 1 pmp0 fault -> state 6 result
    assert env.slots[1].pmp_fault is True
    env.mem_ready = 1
    env.offer_entry(req2)
    accept_ev = await env.tick()
    env.stop_entry()
    env.mem_ready = 0
    after_ev = await env.tick()
    ut_check(
        "M-SLOT-REQCACHE-SHARE",
        expected={
            "case": "share-opportunity",
            "cache_valid": 0,
            "mem_handshakes": 1,
            "peer_slot": 2,
            "slots_after": 3,
            "cache_handshakes": 0,
        },
        actual={
            "case": "share-opportunity",
            "cache_valid": _val(after_ev.snapshot, "io_cache_valid"),
            "mem_handshakes": len(env.mem_req_records) - base_mem,
            "peer_slot": (
                accept_ev.entry_accept["slot"]
                if accept_ev.entry_accept is not None
                else -1
            ),
            "slots_after": len(env.slots),
            "cache_handshakes": len(env.cache_records) - base_cache,
        },
    )


@pytest.mark.scenario("S-READ-ISSUE-SHARE")
async def test_template_read_issue_share(uca_llptw_env, ut_check):
    """S-READ-ISSUE-SHARE (FC-READ, CK-MEM).

    Legal stimulus: six eligible unmasked records ready in turn with
    ``io_mem_req_ready`` driven 0/1 and sampled on the issue handshake cycle;
    drive ``io_mem_resp_valid/id/value`` on the response cycle; construct peer
    requests with VPN low bits 0 and 7 (same ``vpn[37:3]``, same ``s2xlate``),
    both accepted in the same cycle as the first issue and arriving after the
    first issue; add controls with different ``s2xlate`` and with only
    source/ppn differing; set and clear ``io_mem_req_mask_N``.

    Independent expected/oracle: P-MEM round-robin, shared key and address
    concatenation with an independent round-robin model and input history. The
    mem read request is valid only with eligible unmasked candidates and no
    flush; backpressure cycles are not issues and occupy no wait ID; each
    issue address is the low-36-bit pPN concatenated with ``vpn[8:0]`` and
    3'b000 (8-byte aligned) with ID equal to the zero-extended slot; six-way
    round-robin scans upward after the last grant and wraps, starting from
    history 0 after reset; same-key peers issue one read only and late items
    join the existing wait ID (same-cycle issue takes priority over wait-ID
    merge); returns multicast to all slots sharing that wait ID; source/ppn
    differences never split sharing while different ``s2xlate`` never shares;
    masking excludes only its own candidate.

    Completion: compare address/ID/handshake/wait-ID for every issue and prove
    no duplicate reads; masking and backpressure controls show no wrong issue;
    every candidate settles.

    Planned matrix units: M-READ-ISSUE-ADDR, M-READ-ISSUE-RR, M-READ-SHARE-ID.
    """
    env = uca_llptw_env
    config_keys = (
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

    async def prepare():
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 1
        env.hptw_ready = 0
        env.mem_ready = 0
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        env.pmp0_policy = lambda addr: (0, 0)
        env.mem_mask = [0] * 6

    async def build_candidates(requests):
        for index, request in enumerate(requests):
            accepted = await env.submit_entry(request, timeout_cycles=10)
            assert accepted["slot"] == index
        await env.tick()  # finish last pmp0 decision -> all candidates state 4
        return sorted(env.slots)

    # A1: backpressure is not an issue/wait-id; six-way RR order from history 0 is 1..5,0.
    await prepare()
    rr_requests = [
        EntryRequest(
            vpn=0x100 + index * 0x10,
            s2xlate=0,
            source=index & 1,
            ppn=0x2000 + index * 0x100,
        )
        for index in range(6)
    ]
    base_mem = len(env.mem_req_records)
    await build_candidates(rr_requests)
    for _ in range(2):
        bp_ev = await env.tick()
        ut_check(
            "M-READ-ISSUE-ADDR",
            expected={"bp_req_valid": 1, "bp_issues": 0, "bp_wait_ids": 0},
            actual={
                "bp_req_valid": _val(bp_ev.snapshot, "io_mem_req_valid"),
                "bp_issues": len(env.mem_req_records) - base_mem,
                "bp_wait_ids": sum(
                    1 for slot in env.slots.values() if slot.wait_id is not None
                ),
            },
        )
    env.mem_ready = 1
    expected_order = [1, 2, 3, 4, 5, 0]
    actual_ids = []
    actual_addrs = []
    for expected_slot in expected_order:
        grant_ev = await env.tick()
        handshake = grant_ev.mem_handshake
        assert handshake is not None
        actual_ids.append(handshake["id"])
        actual_addrs.append(handshake["addr"])
    ut_check(
        "M-READ-ISSUE-RR",
        expected={
            "order": expected_order,
            "addresses": [direct_pmp_addr(rr_requests[i]) for i in expected_order],
        },
        actual={"order": actual_ids, "addresses": actual_addrs},
    )
    ut_check(
        "M-READ-ISSUE-ADDR",
        expected={
            "issues": 6,
            "ids": expected_order,
            "aligned": [1] * 6,
            "id_zero_extended": [1] * 6,
        },
        actual={
            "issues": len(env.mem_req_records) - base_mem,
            "ids": [rec["id"] for rec in env.mem_req_records[base_mem:]],
            "aligned": [1 if rec["addr"] & 0x7 == 0 else 0 for rec in env.mem_req_records[base_mem:]],
            "id_zero_extended": [1 if rec["id"] < 6 else 0 for rec in env.mem_req_records[base_mem:]],
        },
    )

    # A2: masking excludes only its own candidate (slot 1 masked; grant 2 then 0 then 1).
    await prepare()
    mask_requests = [
        EntryRequest(
            vpn=0x200 + index * 0x10,
            s2xlate=0,
            source=index & 1,
            ppn=0x4000 + index * 0x100,
        )
        for index in range(3)
    ]
    base_mask = len(env.mem_req_records)
    await build_candidates(mask_requests)
    env.mem_mask[1] = 1
    env.mem_ready = 1
    masked_ids = []
    masked_addrs = []
    for _ in range(3):
        grant_ev = await env.tick()
        handshake = grant_ev.mem_handshake
        assert handshake is not None
        masked_ids.append(handshake["id"])
        masked_addrs.append(handshake["addr"])
        env.mem_mask[1] = 0
    ut_check(
        "M-READ-ISSUE-RR",
        expected={
            "masked_order": [2, 0, 1],
            "masked_addresses": [
                direct_pmp_addr(mask_requests[2]),
                direct_pmp_addr(mask_requests[0]),
                direct_pmp_addr(mask_requests[1]),
            ],
        },
        actual={"masked_order": masked_ids, "masked_addresses": masked_addrs},
    )

    # B1: same-cycle accept and issue share key; low3 0 and 7; source/ppn differ.
    await prepare()
    req_a = EntryRequest(vpn=0x1A0, s2xlate=0, source=0, ppn=0x2000)
    req_b = EntryRequest(vpn=0x1A7, s2xlate=0, source=1, ppn=0x2400)
    base_share = len(env.mem_req_records)
    base_results = len(env.result_records)
    accepted_a = await env.submit_entry(req_a, timeout_cycles=10)
    await env.tick()  # pmp0 decision -> state 4
    env.mem_ready = 1
    accepted_b = await env.submit_entry(req_b, timeout_cycles=10)
    same_cycle_records = env.mem_req_records[base_share:]
    ut_check(
        "M-READ-SHARE-ID",
        expected={
            "case": "same-cycle",
            "issues": 1,
            "issue_id": accepted_a["slot"],
            "issue_addr": direct_pmp_addr(req_a),
            "peer_slot": 1,
        },
        actual={
            "case": "same-cycle",
            "issues": len(same_cycle_records),
            "issue_id": same_cycle_records[0]["id"] if same_cycle_records else -1,
            "issue_addr": same_cycle_records[0]["addr"] if same_cycle_records else -1,
            "peer_slot": accepted_b["slot"],
        },
    )
    env.mem_ready = 0
    pte0 = make_pte(ppn=0x11110, v=1, r=1)
    pte7 = make_pte(ppn=0x22220, v=1, r=1)
    mem_value = (pte0 << 0) | (pte7 << (64 * 7))
    env.schedule_mem_response(0, mem_value, delay=1)
    await env.tick()  # response sampled; multicast to both waiting slots
    await env.tick()  # result slot 0
    await env.tick()  # result slot 1
    results = env.result_records[base_results:]
    result_summary = [
        (
            _val(rec["snapshot"], "io_out_bits_id"),
            _val(rec["snapshot"], "io_out_bits_req_info_vpn"),
            _val(rec["snapshot"], "io_out_bits_req_info_source"),
            _val(rec["snapshot"], "io_out_bits_af"),
        )
        for rec in results
    ]
    ut_check(
        "M-READ-SHARE-ID",
        expected={
            "case": "same-cycle-results",
            "results": 2,
            "result_summary": [(0, 0x1A0, 0, 0), (1, 0x1A7, 1, 0)],
            "total_issues": 1,
        },
        actual={
            "case": "same-cycle-results",
            "results": len(results),
            "result_summary": sorted(result_summary),
            "total_issues": len(env.mem_req_records) - base_share,
        },
    )

    # B2: late peer merges into existing wait id; only one read; multicast return.
    await prepare()
    req_c = EntryRequest(vpn=0x2C0, s2xlate=0, source=0, ppn=0x2600)
    req_d = EntryRequest(vpn=0x2C7, s2xlate=0, source=1, ppn=0x2800)
    base_late = len(env.mem_req_records)
    base_results = len(env.result_records)
    acc_c = await env.submit_entry(req_c, timeout_cycles=10)
    await env.tick()  # pmp0 -> state 4
    env.mem_ready = 1
    issue_ev = await env.tick()
    assert issue_ev.mem_handshake is not None
    assert issue_ev.mem_handshake["id"] == 0
    env.mem_ready = 0
    acc_d = await env.submit_entry(req_d, timeout_cycles=10)
    assert acc_d["slot"] == 1
    env.mem_ready = 1
    no_dup_ev = await env.tick()
    ut_check(
        "M-READ-ISSUE-ADDR",
        expected={"late_issue_extra": 0, "late_req_valid": 0},
        actual={
            "late_issue_extra": len(env.mem_req_records) - base_late - 1,
            "late_req_valid": _val(no_dup_ev.snapshot, "io_mem_req_valid"),
        },
    )
    env.mem_ready = 0
    env.schedule_mem_response(0, mem_value, delay=1)
    await env.tick()
    await env.tick()
    await env.tick()
    late_results = env.result_records[base_results:]
    late_summary = [
        (
            _val(rec["snapshot"], "io_out_bits_id"),
            _val(rec["snapshot"], "io_out_bits_req_info_vpn"),
            _val(rec["snapshot"], "io_out_bits_req_info_source"),
            _val(rec["snapshot"], "io_out_bits_af"),
        )
        for rec in late_results
    ]
    ut_check(
        "M-READ-SHARE-ID",
        expected={
            "case": "late-merge",
            "results": 2,
            "result_summary": [(0, 0x2C0, 0, 0), (1, 0x2C7, 1, 0)],
            "total_issues": 1,
        },
        actual={
            "case": "late-merge",
            "results": len(late_results),
            "result_summary": sorted(late_summary),
            "total_issues": len(env.mem_req_records) - base_late,
        },
    )

    # B3: different s2xlate never shares.
    await prepare()
    req_e = EntryRequest(vpn=0x300, s2xlate=0, source=0, ppn=0x3000)
    req_f = EntryRequest(vpn=0x307, s2xlate=1, source=0, ppn=0x3200)
    base_diff = len(env.mem_req_records)
    await build_candidates([req_e, req_f])
    env.mem_ready = 1
    diff_ids = []
    diff_addrs = []
    for _ in range(2):
        grant_ev = await env.tick()
        handshake = grant_ev.mem_handshake
        assert handshake is not None
        diff_ids.append(handshake["id"])
        diff_addrs.append(handshake["addr"])
    ut_check(
        "M-READ-SHARE-ID",
        expected={
            "case": "diff-s2xlate",
            "issues": 2,
            "ids": [1, 0],
            "addrs": [direct_pmp_addr(req_f), direct_pmp_addr(req_e)],
        },
        actual={
            "case": "diff-s2xlate",
            "issues": len(env.mem_req_records) - base_diff,
            "ids": diff_ids,
            "addrs": diff_addrs,
        },
    )

    # B4: different vpn high bits do not share.
    await prepare()
    req_g = EntryRequest(vpn=0x100, s2xlate=0, source=0, ppn=0x3400)
    req_h = EntryRequest(vpn=0x120, s2xlate=0, source=1, ppn=0x3600)
    base_diff_vpn = len(env.mem_req_records)
    await build_candidates([req_g, req_h])
    env.mem_ready = 1
    diff_vpn_ids = []
    for _ in range(2):
        grant_ev = await env.tick()
        handshake = grant_ev.mem_handshake
        assert handshake is not None
        diff_vpn_ids.append(handshake["id"])
    ut_check(
        "M-READ-SHARE-ID",
        expected={"case": "diff-vpn", "issues": 2, "ids": [1, 0]},
        actual={
            "case": "diff-vpn",
            "issues": len(env.mem_req_records) - base_diff_vpn,
            "ids": diff_vpn_ids,
        },
    )


@pytest.mark.scenario("S-READ-BYPASS-LATCH")
async def test_template_read_bypass_latch(uca_llptw_env, ut_check):
    """S-READ-BYPASS-LATCH (FC-READ, CK-MEM).

    Legal stimulus: with a peer read waiting for a memory return, accept a
    new same-mode peer request in the return-valid cycle (mode 0/1, mode 3
    with page-check exception, mode 3 without exception); separately drive
    ``io_mem_flush_latch_<resp_id>`` to 0 and 1; add a control accepting a
    like request in a cycle with no same-cycle return. Mode 2 is out of this
    scenario.

    Independent expected/oracle: P-MEM same-cycle return bypass selection and
    per-ID flush latch with an independent slot/return ledger. With latch 0
    the new request directly consumes the return ahead of continued waiting
    and routes to result/bitmap (mode 0/1 or mode 3 page-check exception) or
    last translation (mode 3 without exception), still delivered after
    registration; latch 1 blocks the direct bypass; the no-return control
    cannot use the return directly; the per-ID latch only limits same-cycle
    bypass and never masks other slots' existing returns.

    Completion: compare the four routing branches with latch 0/1 and the
    no-return control for state selection and result/translation destination;
    no duplicate delivery.

    Planned matrix units: M-READ-BYPASS, M-READ-LATCH.
    """
    env = uca_llptw_env
    config_keys = (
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
    req_old0 = EntryRequest(vpn=0x1A0, s2xlate=0, source=0, ppn=0x2000)
    req_new0 = EntryRequest(vpn=0x1A7, s2xlate=0, source=1, ppn=0x2400)
    req_old3 = EntryRequest(vpn=0x2C0, s2xlate=3, source=0, ppn=0x2600)
    req_new3 = EntryRequest(vpn=0x2C7, s2xlate=3, source=1, ppn=0x2800)
    pte0 = make_pte(ppn=0x11110, v=1, r=1)
    pte7 = make_pte(ppn=0x22220, v=1, r=1)
    valid_return = (pte0 & MASK64) | ((pte7 & MASK64) << (64 * 7))
    bad_pte = make_pte(ppn=0x0, v=0, r=0)
    exc_return = (bad_pte & MASK64) | ((bad_pte & MASK64) << (64 * 7))

    async def prepare(bme=0):
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.config["io_csr_mbmc_BME"] = bme
        env.out_ready = 1
        env.hptw_ready = 0
        env.mem_ready = 0
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        env.pmp0_policy = lambda addr: (0, 0)
        env.pmp1_policy = lambda addr: (0, 0)
        env.mem_mask = [0] * 6
        env.flush_latch = [0] * 6

    async def setup_old_mode0(bme=0):
        await prepare(bme)
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        base_bitmap = len(env.bitmap_req_records)
        accepted = await env.submit_entry(req_old0, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        await env.tick()  # pmp0 decision
        env.mem_ready = 1
        issue_ev = await env.tick()
        assert issue_ev.mem_handshake is not None
        assert issue_ev.mem_handshake["id"] == 0
        env.mem_ready = 0
        return slot, base_mem, base_results, base_bitmap

    first_response3 = {
        "id": 0,
        "tag": req_old3.ppn,
        "vmid": 0x11,
        "n": 0,
        "pbmt": 0,
        "ppn": 0x1111,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 1,
        "level": 0,
        "gpf": 0,
        "gaf": 0,
    }

    async def setup_old_mode3():
        await prepare(bme=0)
        env.hptw_ready = 1
        env.mem_ready = 1
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(req_old3, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        env.schedule_hptw_response(first_response3, delay=1)
        await env.tick()  # first response
        await env.tick()  # pmp1 decision
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        assert mem_ev.mem_handshake["id"] == 0
        env.mem_ready = 0
        base_hptw = len(env.hptw_req_records)
        return slot, base_mem, base_results, base_hptw

    async def accept_with_return(req_new, resp_id, value, latch):
        env.flush_latch[resp_id] = latch
        env.offer_entry(req_new)
        env.schedule_mem_response(resp_id, value, delay=1)
        ev = await env.tick()
        env.stop_entry()
        assert ev.entry_accept is not None
        assert ev.entry_accept["slot"] == 1
        return ev

    async def collect_results(count, base_results, max_ticks=8):
        for _ in range(max_ticks):
            if len(env.result_records) - base_results >= count:
                break
            await env.tick()
        return env.result_records[base_results:]

    # B1: mode 0 latch 0, bitmap disabled -> both peers deliver results from same return.
    slot0, base_mem, base_results, base_bitmap = await setup_old_mode0(bme=0)
    await accept_with_return(req_new0, slot0, valid_return, latch=0)
    results = await collect_results(2, base_results)
    await env.tick(2)
    results = env.result_records[base_results:]
    summary = [
        (
            _val(rec["snapshot"], "io_out_bits_id"),
            _val(rec["snapshot"], "io_out_bits_req_info_vpn"),
            _val(rec["snapshot"], "io_out_bits_req_info_source"),
        )
        for rec in results
    ]
    ut_check(
        "M-READ-BYPASS",
        expected={
            "case": "mode0-latch0-result",
            "results": 2,
            "summary": [(0, req_old0.vpn, 0), (1, req_new0.vpn, 1)],
            "mem_reads": len(env.mem_req_records) - base_mem,
            "bitmap_requests": len(env.bitmap_req_records) - base_bitmap,
        },
        actual={
            "case": "mode0-latch0-result",
            "results": len(results),
            "summary": summary,
            "mem_reads": len(env.mem_req_records) - base_mem,
            "bitmap_requests": len(env.bitmap_req_records) - base_bitmap,
        },
    )

    # B2: mode 0 latch 0, bitmap enabled -> both peers route to bitmap from same return.
    slot0, base_mem, base_results, base_bitmap = await setup_old_mode0(bme=1)
    await accept_with_return(req_new0, slot0, valid_return, latch=0)
    env.bitmap_ready = 1
    first_bm = await env.tick()
    second_bm = await env.tick()
    assert first_bm.bitmap_handshake is not None
    assert second_bm.bitmap_handshake is not None
    bm_records = env.bitmap_req_records[base_bitmap:]
    ut_check(
        "M-READ-BYPASS",
        expected={
            "case": "mode0-latch0-bitmap",
            "handshakes": 2,
            "ids": [0, 1],
            "bmppns": [0x11110, 0x22220],
            "vpns": [req_old0.vpn, req_new0.vpn],
            "results": 0,
        },
        actual={
            "case": "mode0-latch0-bitmap",
            "handshakes": len(bm_records),
            "ids": [rec["id"] for rec in bm_records],
            "bmppns": [rec["bmppn"] for rec in bm_records],
            "vpns": [rec["vpn"] for rec in bm_records],
            "results": len(env.result_records) - base_results,
        },
    )

    # B3: mode 3 page-check exception latch 0 -> both peers route to result.
    slot0, base_mem, base_results, base_hptw = await setup_old_mode3()
    env.hptw_ready = 0
    await accept_with_return(req_new3, slot0, exc_return, latch=0)
    results = await collect_results(2, base_results)
    await env.tick(2)
    results = env.result_records[base_results:]
    summary = [
        (
            _val(rec["snapshot"], "io_out_bits_id"),
            _val(rec["snapshot"], "io_out_bits_req_info_vpn"),
            _val(rec["snapshot"], "io_out_bits_req_info_source"),
        )
        for rec in results
    ]
    ut_check(
        "M-READ-BYPASS",
        expected={
            "case": "mode3-exception-latch0",
            "results": 2,
            "summary": [(0, req_old3.vpn, 0), (1, req_new3.vpn, 1)],
            "last_hptw_requests": 0,
            "mem_reads": len(env.mem_req_records) - base_mem,
        },
        actual={
            "case": "mode3-exception-latch0",
            "results": len(results),
            "summary": summary,
            "last_hptw_requests": len(env.hptw_req_records) - base_hptw,
            "mem_reads": len(env.mem_req_records) - base_mem,
        },
    )

    # B4: mode 3 no exception latch 0 -> both peers route directly to last translation.
    slot0, base_mem, base_results, base_hptw = await setup_old_mode3()
    env.out_ready = 0
    env.hptw_ready = 1
    await accept_with_return(req_new3, slot0, valid_return, latch=0)
    last1 = await env.tick()
    assert last1.hptw_handshake is not None
    assert last1.hptw_handshake["id"] == 1
    assert last1.hptw_handshake["gvpn"] == 0x22220
    env.schedule_hptw_response(
        {
            "id": 1,
            "tag": 0x22220,
            "vmid": 0x12,
            "n": 0,
            "pbmt": 0,
            "ppn": 0x3333,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": 1,
            "level": 0,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()  # last response for slot 1
    last2 = await env.tick()
    assert last2.hptw_handshake is not None
    last_records = env.hptw_req_records[base_hptw:]
    ut_check(
        "M-READ-BYPASS",
        expected={
            "case": "mode3-noexception-latch0",
            "last_ids": [1, 0],
            "last_gvpns": [0x22220, 0x11110],
            "results": 0,
        },
        actual={
            "case": "mode3-noexception-latch0",
            "last_ids": [rec["id"] for rec in last_records],
            "last_gvpns": [rec["gvpn"] for rec in last_records],
            "results": len(env.result_records) - base_results,
        },
    )

    # B5: mode 0 latch 1 blocks direct bypass; old peer still receives its return.
    slot0, base_mem, base_results, base_bitmap = await setup_old_mode0(bme=0)
    await accept_with_return(req_new0, slot0, valid_return, latch=1)
    results = await collect_results(1, base_results)
    await env.tick(3)
    results = env.result_records[base_results:]
    summary = [
        (
            _val(rec["snapshot"], "io_out_bits_id"),
            _val(rec["snapshot"], "io_out_bits_req_info_vpn"),
        )
        for rec in results
    ]
    ut_check(
        "M-READ-LATCH",
        expected={
            "case": "mode0-latch1-blocks",
            "results": 1,
            "summary": [(0, req_old0.vpn)],
            "peer_results": 0,
            "bitmap_requests": 0,
        },
        actual={
            "case": "mode0-latch1-blocks",
            "results": len(results),
            "summary": summary,
            "peer_results": 1 if any(item[0] == 1 for item in summary) else 0,
            "bitmap_requests": len(env.bitmap_req_records) - base_bitmap,
        },
    )

    # B6: mode 3 latch 1; old peer still goes to last translation, new peer does not.
    slot0, base_mem, base_results, base_hptw = await setup_old_mode3()
    env.hptw_ready = 1
    await accept_with_return(req_new3, slot0, valid_return, latch=1)
    last_ev = await env.tick()
    assert last_ev.hptw_handshake is not None
    await env.tick(2)
    last_records = env.hptw_req_records[base_hptw:]
    ut_check(
        "M-READ-LATCH",
        expected={
            "case": "mode3-latch1-blocks",
            "last_ids": [0],
            "last_gvpns": [0x11110],
            "results": 0,
        },
        actual={
            "case": "mode3-latch1-blocks",
            "last_ids": [rec["id"] for rec in last_records],
            "last_gvpns": [rec["gvpn"] for rec in last_records],
            "results": len(env.result_records) - base_results,
        },
    )

    # B7: no same-cycle return control cannot use return directly; later return multicasts.
    slot0, base_mem, base_results, base_bitmap = await setup_old_mode0(bme=0)
    acc_new = await env.submit_entry(req_new0, timeout_cycles=10)
    assert acc_new["slot"] == 1
    await env.tick()
    results_before = len(env.result_records) - base_results
    env.schedule_mem_response(slot0, valid_return, delay=1)
    await env.tick()  # return sampled by both waiting peers
    results = await collect_results(2, base_results)
    await env.tick(2)
    results = env.result_records[base_results:]
    summary = [
        (
            _val(rec["snapshot"], "io_out_bits_id"),
            _val(rec["snapshot"], "io_out_bits_req_info_vpn"),
        )
        for rec in results
    ]
    ut_check(
        "M-READ-BYPASS",
        expected={
            "case": "no-return-control",
            "results_before": 0,
            "results_after": 2,
            "summary": [(0, req_old0.vpn), (1, req_new0.vpn)],
        },
        actual={
            "case": "no-return-control",
            "results_before": results_before,
            "results_after": len(results),
            "summary": summary,
        },
    )

    # B8: no same-cycle return with the waiting peer's latch high: no bypass,
    # and the latch only limits same-cycle bypass so the existing return still multicasts.
    slot0, base_mem, base_results, base_bitmap = await setup_old_mode0(bme=0)
    env.flush_latch[slot0] = 1
    acc_new = await env.submit_entry(req_new0, timeout_cycles=10)
    assert acc_new["slot"] == 1
    await env.tick()
    results_before = len(env.result_records) - base_results
    env.schedule_mem_response(slot0, valid_return, delay=1)
    await env.tick()  # return sampled by both waiting peers
    results = await collect_results(2, base_results)
    await env.tick(2)
    results = env.result_records[base_results:]
    summary = [
        (
            _val(rec["snapshot"], "io_out_bits_id"),
            _val(rec["snapshot"], "io_out_bits_req_info_vpn"),
        )
        for rec in results
    ]
    ut_check(
        "M-READ-LATCH",
        expected={
            "case": "no-return-latch-high",
            "results_before": 0,
            "results_after": 2,
            "summary": [(0, req_old0.vpn), (1, req_new0.vpn)],
        },
        actual={
            "case": "no-return-latch-high",
            "results_before": results_before,
            "results_after": len(results),
            "summary": summary,
        },
    )


@pytest.mark.scenario("S-READ-VALUE-BUFFER")
async def test_template_read_value_buffer(uca_llptw_env, ut_check):
    """S-READ-VALUE-BUFFER (FC-READ, CK-MEM).

    Legal stimulus: for the same 512-bit return, accept requests with
    ``vpn[2:0]`` = 0..7 (including boundary 0 and 7) and with ``vpn[3:0]``
    varied for N=0 and N=1; after the return observe the buffer indication and
    refill identity on the following cycle, construct consecutive returns; on a
    cycle where ``io_mem_buffer_it_<N>`` is valid change ``io_l0_way_info``
    before consuming the result.

    Independent expected/oracle: P-MEM PTE extraction, N replacement, buffer
    non-continuity, refill and way bypass with an independent PTE extraction
    algorithm. Each slot selects the 64-bit PTE item indexed by VPN low 3 bits;
    with N set the extracted page-number low 4 bits are replaced by
    ``vpn[3:0]``; ``io_mem_buffer_it_*`` appears on the cycle after a return
    and is inhibited by itself being high on the previous cycle (no
    back-to-back high); ``io_mem_refill_vpn/s2xlate/source`` are indexed by the
    registered return ID and interpreted only on a valid buffer cycle; a
    normal read bypasses and latches external ``io_l0_way_info`` on the buffer
    cycle for later use; storage returns never directly serve as the eight
    jump PTEs.

    Completion: compare all 8 item selections, N replacement, buffer timing,
    refill identity and way bypass/latch item by item; idle-cycle sideband is
    not compared.

    Planned matrix units: M-READ-PTE, M-READ-BUFFER.
    """
    env = uca_llptw_env
    config_keys = (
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

    async def prepare(bme=1):
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.config["io_csr_mbmc_BME"] = bme
        env.out_ready = 1
        env.hptw_ready = 0
        env.mem_ready = 1
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        env.pmp0_policy = lambda addr: (0, 0)

    # Same 512-bit return with eight distinguishable PTEs; run both N=0 and N=1.
    def expected_page36(pte, vpn):
        low36 = (pte >> 10) & ((1 << 36) - 1)
        if (pte >> 63) & 1:
            return ((low36 >> 4) << 4) | (vpn & 0xF)
        return low36

    req_vpn_base = 0x180  # low 3 bits select the item; low 4 bits vary with index
    for index in range(8):
        for n_bit in (0, 1):
            await prepare(bme=1)
            vpn = req_vpn_base | index
            request = EntryRequest(
                vpn=vpn, s2xlate=0, source=index & 1, ppn=0x2000
            )
            ppn = 0x10000 * (index + 1) + (0x8 if n_bit else 0x3)
            pte = make_pte(ppn=ppn, v=1, r=1, n=n_bit)
            return_value = pte << (64 * index)
            accepted = await env.submit_entry(request, timeout_cycles=10)
            slot = accepted["slot"]
            assert slot == 0
            await env.tick()  # pmp0 decision
            mem_ev = await env.tick()
            assert mem_ev.mem_handshake is not None
            env.schedule_mem_response(
                slot, (return_value & ((1 << 512) - 1)), delay=1
            )
            await env.tick()  # return sampled
            post_ev = await env.tick()  # cycle after return: buffer + bitmap candidate
            ut_check(
                "M-READ-PTE",
                expected={
                    "case": f"idx{index}-n{n_bit}",
                    "bmppn": expected_page36(pte, vpn),
                    "bitmap_valid": 1,
                },
                actual={
                    "case": f"idx{index}-n{n_bit}",
                    "bmppn": _val(post_ev.snapshot, "io_bitmap_req_bits_bmppn"),
                    "bitmap_valid": _val(post_ev.snapshot, "io_bitmap_req_valid"),
                },
            )
        ut_check(
            "M-READ-BUFFER",
            expected={
                "case": f"idx{index}-buffer",
                "buffer_high": 1,
                "refill_vpn": vpn,
                "refill_s2xlate": 0,
                "refill_source": request.source,
            },
            actual={
                "case": f"idx{index}-buffer",
                "buffer_high": _val(post_ev.snapshot, "io_mem_buffer_it_0"),
                "refill_vpn": _val(post_ev.snapshot, "io_mem_refill_vpn"),
                "refill_s2xlate": _val(
                    post_ev.snapshot, "io_mem_refill_s2xlate"
                ),
                "refill_source": _val(post_ev.snapshot, "io_mem_refill_source"),
            },
        )

    # Consecutive returns for two different slots: per-slot indicator is one cycle wide.
    await prepare(bme=0)
    env.out_ready = 0
    env.mem_ready = 0
    req0 = EntryRequest(vpn=0x1A0, s2xlate=1, source=1, ppn=0x2000)
    req1 = EntryRequest(vpn=0x2B0, s2xlate=0, source=1, ppn=0x2400)
    await env.submit_entry(req0, timeout_cycles=10)
    await env.submit_entry(req1, timeout_cycles=10)
    await env.tick()  # both direct requests become memory candidates
    env.mem_ready = 1
    first_grant = await env.tick()
    second_grant = await env.tick()
    assert first_grant.mem_handshake is not None
    assert second_grant.mem_handshake is not None
    assert first_grant.mem_handshake["id"] == 1
    assert second_grant.mem_handshake["id"] == 0
    env.mem_ready = 0
    value1 = make_pte(ppn=0x11110, v=1, r=1)
    value0 = make_pte(ppn=0x22220, v=1, r=1)
    env.schedule_mem_response(1, value1 << (64 * (req1.vpn & 0x7)), delay=1)
    env.schedule_mem_response(0, value0 << (64 * (req0.vpn & 0x7)), delay=2)
    return1_ev = await env.tick()  # first return sampled
    buf1_ev = await env.tick()  # second return sampled; buffer for slot 1 visible
    buf0_ev = await env.tick()  # buffer for slot 0 visible
    ut_check(
        "M-READ-BUFFER",
        expected={
            "case": "consecutive",
            "buffer_on_return_cycle": [0, 0],
            "buffer_slot1": 1,
            "buffer_slot0_at_slot1": 0,
            "refill_vpn_slot1": req1.vpn,
            "refill_s2xlate_slot1": req1.s2xlate,
            "refill_source_slot1": req1.source,
            "buffer_slot0": 1,
            "buffer_slot1_after_slot0": 0,
            "refill_vpn_slot0": req0.vpn,
            "refill_s2xlate_slot0": req0.s2xlate,
            "refill_source_slot0": req0.source,
        },
        actual={
            "case": "consecutive",
            "buffer_on_return_cycle": [
                _val(return1_ev.snapshot, "io_mem_buffer_it_0"),
                _val(return1_ev.snapshot, "io_mem_buffer_it_1"),
            ],
            "buffer_slot1": _val(buf1_ev.snapshot, "io_mem_buffer_it_1"),
            "buffer_slot0_at_slot1": _val(buf1_ev.snapshot, "io_mem_buffer_it_0"),
            "refill_vpn_slot1": _val(buf1_ev.snapshot, "io_mem_refill_vpn"),
            "refill_s2xlate_slot1": _val(
                buf1_ev.snapshot, "io_mem_refill_s2xlate"
            ),
            "refill_source_slot1": _val(
                buf1_ev.snapshot, "io_mem_refill_source"
            ),
            "buffer_slot0": _val(buf0_ev.snapshot, "io_mem_buffer_it_0"),
            "buffer_slot1_after_slot0": _val(
                buf0_ev.snapshot, "io_mem_buffer_it_1"
            ),
            "refill_vpn_slot0": _val(buf0_ev.snapshot, "io_mem_refill_vpn"),
            "refill_s2xlate_slot0": _val(
                buf0_ev.snapshot, "io_mem_refill_s2xlate"
            ),
            "refill_source_slot0": _val(
                buf0_ev.snapshot, "io_mem_refill_source"
            ),
        },
    )

    # Way info bypass and latch across the buffer cycle; changed input ignored later.
    await prepare(bme=1)
    vpn = 0x1A3
    way_pte = make_pte(ppn=0x12348, v=1, r=1, n=1)
    request = EntryRequest(vpn=vpn, s2xlate=0, source=1, ppn=0x2000)
    await env.submit_entry(request, timeout_cycles=10)
    await env.tick()  # pmp0
    mem_ev = await env.tick()
    assert mem_ev.mem_handshake is not None
    env.schedule_mem_response(
        0, (way_pte & MASK64) << (64 * (vpn & 0x7)), delay=1
    )
    await env.tick()  # return sampled
    env.l0_way_info = 0xA
    buf_ev = await env.tick()
    env.l0_way_info = 0xB
    env.bitmap_ready = 1
    req_ev = await env.tick()
    bitmap_req = req_ev.bitmap_handshake
    assert bitmap_req is not None
    ut_check(
        "M-READ-BUFFER",
        expected={
            "case": "way-latch",
            "way_on_buffer": 0xA,
            "way_at_request": 0xA,
            "buffer_after": 0,
        },
        actual={
            "case": "way-latch",
            "way_on_buffer": _val(
                buf_ev.snapshot, "io_bitmap_req_bits_way_info"
            ),
            "way_at_request": bitmap_req["way_info"],
            "buffer_after": _val(req_ev.snapshot, "io_mem_buffer_it_0"),
        },
    )
    ut_check(
        "M-READ-PTE",
        expected={"case": "way-latch", "bmppn": 0x12343},
        actual={"case": "way-latch", "bmppn": bitmap_req["bmppn"]},
    )


@pytest.mark.scenario("S-READ-L3-ADDR")
async def test_template_read_l3_addr(uca_llptw_env, ut_check):
    """S-READ-L3-ADDR (FC-READ, CK-MEM).

    Legal stimulus: after first translation succeeds for mode 3 a read request
    forms; in separate rounds make recorded and translated page numbers differ
    for ``io_hptw_resp_bits_h_resp_entry_level`` = 1/2/3 and level 0 (N=0/1)
    with distinguishable low 9/18/27 bits; on the next cycle drive protection
    channel 1 response and storage return.

    Independent expected/oracle: P-MEM level concatenation and P-HYP last
    response semantics with an independent concatenation algorithm. The read
    address uses the translated page number, replacing the original PPN low
    9/18/27 bits for level 1/2/3 and low 4 bits for level 0 with N set (no
    replacement for level 0 otherwise), takes the low 36 bits and appends the
    same ``vpn[8:0]`` and 3'b000 offset (8-byte aligned); protection channel 1
    address is sampled on its registered decision cycle; ``ld`` or ``mmio`` set
    produces an access fault with no independent read; a last translation
    response does not trigger a page-table read afterward.

    Completion: at least one example each for level 0 (N=0/1), 1, 2, 3
    comparing address and fault item by item; an eligible request's read
    address agrees with its returned result.

    Planned matrix units: M-READ-L3, M-READ-PMP1.
    """
    env = uca_llptw_env
    vpn = 0x1A0
    entry_ppn = 0x1234567
    request = EntryRequest(vpn=vpn, s2xlate=3, source=0, ppn=entry_ppn)
    config_keys = (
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

    async def prepare(pmp1_ld=0, pmp1_mmio=0):
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 1
        env.hptw_ready = 1
        env.mem_ready = 1
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        env.pmp1_policy = lambda addr: (pmp1_ld, pmp1_mmio)

    cases = [
        dict(name="level0-n0", level=0, n=0, resp_ppn=0x2ABCDE3),
        dict(name="level0-n1", level=0, n=1, resp_ppn=0x3ABCDE4),
        dict(name="level1", level=1, n=0, resp_ppn=0x2ABCDE3),
        dict(name="level2", level=2, n=0, resp_ppn=0x2ABCDE3),
        dict(name="level3", level=3, n=0, resp_ppn=(1 << 33) | 0x2ABCDE3),
    ]

    for case in cases:
        await prepare()
        expected_addr = _hpaddr_low48(
            case["resp_ppn"],
            vpn,
            level=case["level"],
            n=case["n"],
            original_ppn20=entry_ppn,
        )
        base_mem = len(env.mem_req_records)
        base_hptw = len(env.hptw_req_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        env.schedule_hptw_response(
            {
                "id": slot,
                "tag": entry_ppn,
                "vmid": 0x11,
                "n": case["n"],
                "pbmt": 0,
                "ppn": case["resp_ppn"],
                "perm_d": 0,
                "perm_a": 0,
                "perm_x": 0,
                "perm_w": 0,
                "perm_r": 1,
                "level": case["level"],
                "gpf": 0,
                "gaf": 0,
            },
            delay=1,
        )
        await env.tick()  # first response
        pmp1_ev = await env.tick()  # pmp1 decision
        issue_ev = await env.tick()  # memory read handshake
        handshake = issue_ev.mem_handshake
        assert handshake is not None
        ut_check(
            "M-READ-L3",
            expected={
                "case": case["name"],
                "pmp1_addr": expected_addr,
                "read_addr": expected_addr,
                "aligned": 1,
                "mem_reads": len(env.mem_req_records) - base_mem,
            },
            actual={
                "case": case["name"],
                "pmp1_addr": _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"),
                "read_addr": handshake["addr"],
                "aligned": 1 if handshake["addr"] & 0x7 == 0 else 0,
                "mem_reads": len(env.mem_req_records) - base_mem,
            },
        )

        if case["name"] == "level1":
            pte_page = 0x15555
            pte = make_pte(ppn=pte_page, v=1, r=1)
            env.schedule_mem_response(
                slot, (pte & MASK64) << (64 * (vpn & 0x7)), delay=1
            )
            await env.tick()  # memory return -> last request state
            last_ev = await env.tick()
            assert last_ev.hptw_handshake is not None
            assert last_ev.hptw_handshake["gvpn"] == pte_page
            env.schedule_hptw_response(
                {
                    "id": slot,
                    "tag": pte_page,
                    "vmid": 0x12,
                    "n": 0,
                    "pbmt": 0,
                    "ppn": pte_page,
                    "perm_d": 0,
                    "perm_a": 0,
                    "perm_x": 0,
                    "perm_w": 0,
                    "perm_r": 1,
                    "level": 0,
                    "gpf": 0,
                    "gaf": 0,
                },
                delay=1,
            )
            await env.tick()  # last response
            await env.tick()  # result consumed
            record = _result_by_slot(env, slot)
            ut_check(
                "M-READ-PMP1",
                expected={
                    "case": "last-response-no-read",
                    "mem_reads": 1,
                    "hptw_requests": 2,
                    "result_ppn": pte_page,
                },
                actual={
                    "case": "last-response-no-read",
                    "mem_reads": len(env.mem_req_records) - base_mem,
                    "hptw_requests": len(env.hptw_req_records) - base_hptw,
                    "result_ppn": _val(
                        record["snapshot"], "io_out_bits_h_resp_entry_ppn"
                    ),
                },
            )

    expected_level1 = _hpaddr_low48(
        0x2ABCDE3, vpn, level=1, n=0, original_ppn20=entry_ppn
    )
    for name, ld, mmio in (("ld-reject", 1, 0), ("mmio-reject", 0, 1)):
        await prepare(ld, mmio)
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        env.schedule_hptw_response(
            {
                "id": slot,
                "tag": entry_ppn,
                "vmid": 0x11,
                "n": 0,
                "pbmt": 0,
                "ppn": 0x2ABCDE3,
                "perm_d": 0,
                "perm_a": 0,
                "perm_x": 0,
                "perm_w": 0,
                "perm_r": 1,
                "level": 1,
                "gpf": 0,
                "gaf": 0,
            },
            delay=1,
        )
        await env.tick()  # first response
        pmp1_ev = await env.tick()  # pmp1 decision with reject
        decide_ev = await env.tick()
        results = len(env.result_records) - base_results
        record = _result_by_slot(env, slot) if results else None
        ut_check(
            "M-READ-PMP1",
            expected={
                "case": name,
                "pmp1_addr": expected_level1,
                "mem_reads": 0,
                "results": 1,
                "result_af": 1,
            },
            actual={
                "case": name,
                "pmp1_addr": _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"),
                "mem_reads": len(env.mem_req_records) - base_mem,
                "results": results,
                "result_af": (
                    _val(record["snapshot"], "io_out_bits_af")
                    if record is not None
                    else -1
                ),
            },
        )


@pytest.mark.scenario("S-READ-RT-CONFIG")
async def test_template_read_rt_config(uca_llptw_env, ut_check):
    """S-READ-RT-CONFIG (FC-READ, CK-MEM).

    Legal stimulus: after one in-flight read request is accepted and before
    its return/consumption, change exactly one of ``io_csr_mPBMTE``,
    ``io_csr_hPBMTE``, ``io_csr_hgatp_mode`` or ``io_csr_mbmc_BME/CMODE``;
    add an all-unchanged control; each change re-runs read return routing.

    Independent expected/oracle: P-MEM configuration pruning, P-HYP PBMTE and
    P-BIT real-time enable semantics with an independent combinational
    prediction. Return routing (whether to enter last translation/bitmap,
    PBMT permission and mode checks) follows the latest live value rather than
    a value frozen at entry acceptance; a single setting change neither causes
    a flush nor clears slots; result fields and gating match the live value.

    Completion: compare routing and result fields item by item for every single
    setting change and the unchanged control; no route error from stale frozen
    values.

    Planned matrix units: M-READ-RTCFG.
    """
    env = uca_llptw_env
    vpn = 0x1A0
    entry_ppn = 0x12345
    request3 = EntryRequest(vpn=vpn, s2xlate=3, source=0, ppn=entry_ppn)
    request0 = EntryRequest(vpn=vpn, s2xlate=0, source=0, ppn=0x2000)
    config_keys = (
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

    async def reset_config(initial):
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        for name, value in initial.items():
            env.config[name] = value
        env.out_ready = 1
        env.hptw_ready = 0
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        env.pmp0_policy = lambda addr: (0, 0)
        env.pmp1_policy = lambda addr: (0, 0)

    first_response3 = {
        "id": 0,
        "tag": entry_ppn,
        "vmid": 0x11,
        "n": 0,
        "pbmt": 0,
        "ppn": 0x1111,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 1,
        "level": 0,
        "gpf": 0,
        "gaf": 0,
    }

    async def mode3_to_issue(initial):
        await reset_config(initial)
        env.hptw_ready = 1
        env.mem_ready = 1
        base_hptw = len(env.hptw_req_records)
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request3, timeout_cycles=10)
        slot = accepted["slot"]
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        env.schedule_hptw_response(first_response3, delay=1)
        await env.tick()  # first response
        await env.tick()  # pmp1 decision
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        return slot, base_hptw, base_mem, base_results

    async def mode0_to_issue(initial):
        await reset_config(initial)
        env.mem_ready = 1
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request0, timeout_cycles=10)
        slot = accepted["slot"]
        await env.tick()  # pmp0 decision
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        return slot, base_mem, base_results

    # hgatp_mode changed after acceptance: mode 8 range check uses live mode.
    slot, base_hptw, base_mem, base_results = await mode3_to_issue(
        {"io_csr_hgatp_mode": 0}
    )
    env.config["io_csr_hgatp_mode"] = 8
    pte_mode = make_pte(ppn=1 << 29, v=1, r=1)
    env.schedule_mem_response(
        slot, (pte_mode & MASK64) << (64 * (vpn & 0x7)), delay=1
    )
    await env.tick()  # memory return sampled -> gpf result
    await env.tick()  # result consumed
    record = _result_by_slot(env, slot)
    ut_check(
        "M-READ-RTCFG",
        expected={
            "case": "hgatp_mode-live",
            "last_hptw_requests": 0,
            "result_gpf": 1,
            "results": 1,
            "no_flush_clear": 1,
        },
        actual={
            "case": "hgatp_mode-live",
            "last_hptw_requests": len(env.hptw_req_records) - base_hptw - 1,
            "result_gpf": _val(record["snapshot"], "io_out_bits_h_resp_gpf"),
            "results": len(env.result_records) - base_results,
            "no_flush_clear": 1
            if len(env.mem_req_records) - base_mem == 1
            else 0,
        },
    )

    # Control: unchanged mode 0 with same page numbers proceeds to last translation.
    slot, base_hptw, base_mem, base_results = await mode3_to_issue(
        {"io_csr_hgatp_mode": 0}
    )
    env.schedule_mem_response(
        slot, (pte_mode & MASK64) << (64 * (vpn & 0x7)), delay=1
    )
    await env.tick()  # memory return -> last request state
    last_ev = await env.tick()
    assert last_ev.hptw_handshake is not None
    page_mode = (pte_mode >> 10) & ((1 << 44) - 1)
    env.schedule_hptw_response(
        {
            "id": slot,
            "tag": page_mode & ((1 << 38) - 1),
            "vmid": 0x12,
            "n": 0,
            "pbmt": 0,
            "ppn": 0x2222,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": 1,
            "level": 0,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()  # last response
    await env.tick()  # result consumed
    record = _result_by_slot(env, slot)
    ut_check(
        "M-READ-RTCFG",
        expected={
            "case": "hgatp_mode-control",
            "last_hptw_requests": 1,
            "result_gpf": 0,
            "results": 1,
        },
        actual={
            "case": "hgatp_mode-control",
            "last_hptw_requests": len(env.hptw_req_records) - base_hptw - 1,
            "result_gpf": _val(record["snapshot"], "io_out_bits_h_resp_gpf"),
            "results": len(env.result_records) - base_results,
        },
    )

    # hPBMTE enabled after acceptance: PTE PBMT permission uses live value.
    slot, base_hptw, base_mem, base_results = await mode3_to_issue(
        {"io_csr_hPBMTE": 0}
    )
    env.config["io_csr_hPBMTE"] = 1
    pte_pbmt = make_pte(ppn=0x12340, v=1, r=1, pbmt=1)
    env.schedule_mem_response(
        slot, (pte_pbmt & MASK64) << (64 * (vpn & 0x7)), delay=1
    )
    await env.tick()  # memory return -> last request state
    last_ev = await env.tick()
    assert last_ev.hptw_handshake is not None
    env.schedule_hptw_response(
        {
            "id": slot,
            "tag": 0x12340,
            "vmid": 0x12,
            "n": 0,
            "pbmt": 0,
            "ppn": 0x2222,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": 1,
            "level": 0,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()
    await env.tick()
    record = _result_by_slot(env, slot)
    ut_check(
        "M-READ-RTCFG",
        expected={
            "case": "hPBMTE-live",
            "last_hptw_requests": 1,
            "result_gpf": 0,
            "results": 1,
        },
        actual={
            "case": "hPBMTE-live",
            "last_hptw_requests": len(env.hptw_req_records) - base_hptw - 1,
            "result_gpf": _val(record["snapshot"], "io_out_bits_h_resp_gpf"),
            "results": len(env.result_records) - base_results,
        },
    )

    # mPBMTE enabled after acceptance for mode 0: bitmap routing follows live value.
    slot, base_mem, base_results = await mode0_to_issue(
        {
            "io_csr_mbmc_BME": 1,
            "io_csr_mbmc_CMODE": 0,
            "io_csr_mPBMTE": 0,
            "io_csr_hPBMTE": 1,
        }
    )
    env.config["io_csr_mPBMTE"] = 1
    env.schedule_mem_response(
        slot, (pte_pbmt & MASK64) << (64 * (vpn & 0x7)), delay=1
    )
    await env.tick()  # memory return
    post_ev = await env.tick()  # state A bitmap candidate
    ut_check(
        "M-READ-RTCFG",
        expected={
            "case": "mPBMTE-live",
            "bitmap_valid": 1,
            "results": 0,
            "no_flush_clear": 1,
        },
        actual={
            "case": "mPBMTE-live",
            "bitmap_valid": _val(post_ev.snapshot, "io_bitmap_req_valid"),
            "results": len(env.result_records) - base_results,
            "no_flush_clear": 1
            if len(env.mem_req_records) - base_mem == 1
            else 0,
        },
    )

    pte_valid = make_pte(ppn=0x12340, v=1, r=1)

    async def mode0_enable_case(name, initial, change_key=None, change_value=None):
        slot, base_mem, base_results = await mode0_to_issue(initial)
        if change_key is not None:
            env.config[change_key] = change_value
        env.schedule_mem_response(
            slot, (pte_valid & MASK64) << (64 * (vpn & 0x7)), delay=1
        )
        await env.tick()  # memory return
        post_ev = await env.tick()
        ut_check(
            "M-READ-RTCFG",
            expected={
                "case": name,
                "bitmap_valid": 1,
                "results": 0,
                "no_flush_clear": 1,
            },
            actual={
                "case": name,
                "bitmap_valid": _val(post_ev.snapshot, "io_bitmap_req_valid"),
                "results": len(env.result_records) - base_results,
                "no_flush_clear": 1
                if len(env.mem_req_records) - base_mem == 1
                else 0,
            },
        )

    await mode0_enable_case(
        "BME-live",
        {"io_csr_mbmc_BME": 0, "io_csr_mbmc_CMODE": 0},
        "io_csr_mbmc_BME",
        1,
    )
    await mode0_enable_case(
        "CMODE-live",
        {"io_csr_mbmc_BME": 1, "io_csr_mbmc_CMODE": 1},
        "io_csr_mbmc_CMODE",
        0,
    )
    await mode0_enable_case(
        "unchanged-control",
        {"io_csr_mbmc_BME": 1, "io_csr_mbmc_CMODE": 0},
    )


@pytest.mark.scenario("S-HYP-ISSUE-ARB")
async def test_template_hyp_issue_arb(uca_llptw_env, ut_check):
    """S-HYP-ISSUE-ARB (FC-HYP, CK-HYP).

    Legal stimulus: mode 3 first-class and last-class translation candidates in
    separate rounds as first-only, last-only and both present;
    ``io_hptw_req_ready`` delayed several cycles then asserted; add a flush
    cycle control and a response-valid cycle control; sample source/id/gvpn on
    ``io_hptw_req_valid && io_hptw_req_ready``.

    Independent expected/oracle: P-HYP request gating, first-class priority and
    six-way round-robin with an independent arbiter model and slot history.
    With ``io_hptw_req_ready=0``, ``io_hptw_req_valid=0``; ready high and a
    candidate present without flush makes valid high; each class uses six-way
    round-robin and first class preempts last class; payload carries source,
    zero-extended 3-bit slot ID and 44-bit page number (entry PPN at
    acceptance, PTE page number after read return); an unanswered translation
    prevents issuing another request, including in a response-valid cycle;
    request count balances candidates.

    Completion: under every ready/candidate/flush combination source/id/gvpn
    match the independent ledger with no count mismatch.

    Planned matrix units: M-HYP-ISSUE-GATE, M-HYP-ISSUE-PRIO.
    """
    env = uca_llptw_env
    req = EntryRequest(vpn=0x1A0, s2xlate=3, source=0, ppn=0x2200)

    # Gate: ready low with a candidate hides valid; ready high exposes payload.
    await env.reset()
    env.out_ready = 1
    env.hptw_ready = 0
    await env.submit_entry(req, timeout_cycles=10)
    zero_ev = await env.tick()
    ut_check(
        "M-HYP-ISSUE-GATE",
        expected={"req_valid": 0},
        actual={"req_valid": _val(zero_ev.snapshot, "io_hptw_req_valid")},
    )
    env.hptw_ready = 1
    grant_ev = await env.tick()
    grant = grant_ev.hptw_handshake
    assert grant is not None
    ut_check(
        "M-HYP-ISSUE-GATE",
        expected={"req_valid": 1, "source": 0, "id": 0, "gvpn": 0x2200},
        actual={
            "req_valid": _val(grant_ev.snapshot, "io_hptw_req_valid"),
            "source": grant["source"],
            "id": grant["id"],
            "gvpn": grant["gvpn"],
        },
    )

    # Flush control: a live flush masks the translation request on that cycle.
    await env.reset()
    env.out_ready = 1
    env.hptw_ready = 0
    await env.submit_entry(req, timeout_cycles=10)
    env.hptw_ready = 1
    env.config["io_sfence_valid"] = 1
    flush_ev = await env.tick()
    ut_check(
        "M-HYP-ISSUE-GATE",
        expected={"req_valid": 0, "handshake": 0},
        actual={
            "req_valid": _val(flush_ev.snapshot, "io_hptw_req_valid"),
            "handshake": 0 if flush_ev.hptw_handshake is None else 1,
        },
    )
    env.config["io_sfence_valid"] = 0

    # Priority: first-class beats last-class; unanswered and response-valid cycles block new requests.
    pte_page = 0x34567
    pte = make_pte(ppn=pte_page, v=1, r=1)
    await env.reset()
    base_hptw = len(env.hptw_req_records)
    base_mem = len(env.mem_req_records)
    env.out_ready = 1
    env.hptw_ready = 1
    acc0 = await env.submit_entry(req, timeout_cycles=10)
    assert acc0["slot"] == 0
    first_ev = await env.tick()
    assert first_ev.hptw_handshake is not None
    env.schedule_hptw_response(
        {
            "id": 0,
            "tag": 0x2200,
            "vmid": 0x11,
            "n": 0,
            "pbmt": 0,
            "ppn": 0x1111,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": 1,
            "level": 0,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    env.hptw_ready = 0
    await env.tick()  # first response sampled -> state 3
    await env.tick()  # pmp1 decision -> state 4
    mem_ev = await env.tick()  # memory read handshake
    assert mem_ev.mem_handshake is not None
    env.schedule_mem_response(0, (pte & MASK64) << (64 * (req.vpn & 0x7)), delay=1)
    await env.tick()  # return sampled -> state 7 last-class candidate
    held_ev = await env.tick()
    assert _val(held_ev.snapshot, "io_hptw_req_valid") == 0

    req1 = EntryRequest(vpn=0x2B3, s2xlate=3, source=1, ppn=0x3300)
    acc1 = await env.submit_entry(req1, timeout_cycles=10)
    assert acc1["slot"] == 1
    low_ev = await env.tick()
    assert _val(low_ev.snapshot, "io_hptw_req_valid") == 0
    env.hptw_ready = 1
    prio_ev = await env.tick()
    prio = prio_ev.hptw_handshake
    assert prio is not None
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={"source": 1, "id": 1, "gvpn": 0x3300, "first_over_last": 1},
        actual={
            "source": prio["source"],
            "id": prio["id"],
            "gvpn": prio["gvpn"],
            "first_over_last": 1 if prio["id"] == 1 else 0,
        },
    )

    unanswered_ev = await env.tick()
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={"req_valid_while_unanswered": 0, "handshake": 0},
        actual={
            "req_valid_while_unanswered": _val(
                unanswered_ev.snapshot, "io_hptw_req_valid"
            ),
            "handshake": 0 if unanswered_ev.hptw_handshake is None else 1,
        },
    )
    env.schedule_hptw_response(
        {
            "id": 1,
            "tag": 0x3300,
            "vmid": 0x12,
            "n": 0,
            "pbmt": 0,
            "ppn": 0x2222,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": 1,
            "level": 0,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    resp_ev = await env.tick()
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={"req_valid_on_resp_cycle": 0, "handshake": 0},
        actual={
            "req_valid_on_resp_cycle": _val(
                resp_ev.snapshot, "io_hptw_req_valid"
            ),
            "handshake": 0 if resp_ev.hptw_handshake is None else 1,
        },
    )
    last_ev = await env.tick()
    last_grant = last_ev.hptw_handshake
    assert last_grant is not None
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={
            "source": 0,
            "id": 0,
            "gvpn": pte_page,
            "hptw_requests": 3,
            "mem_reads": 1,
        },
        actual={
            "source": last_grant["source"],
            "id": last_grant["id"],
            "gvpn": last_grant["gvpn"],
            "hptw_requests": len(env.hptw_req_records) - base_hptw,
            "mem_reads": len(env.mem_req_records) - base_mem,
        },
    )

    # Six-way first-class round robin after reset: history 0 grants 1,2,3,4,5,0.
    await env.reset()
    base_rr = len(env.hptw_req_records)
    env.out_ready = 0
    env.hptw_ready = 0
    rr_requests = [
        EntryRequest(
            vpn=0x100 + index * 0x10,
            s2xlate=3,
            source=index & 1,
            ppn=0x4000 + index * 0x100,
        )
        for index in range(6)
    ]
    for index, rr_req in enumerate(rr_requests):
        accepted = await env.submit_entry(rr_req, timeout_cycles=10)
        assert accepted["slot"] == index
    env.hptw_ready = 1
    expected_order = [1, 2, 3, 4, 5, 0]
    for expected_slot in expected_order:
        grant_ev = await env.tick()
        rec = grant_ev.hptw_handshake
        assert rec is not None
        ut_check(
            "M-HYP-ISSUE-PRIO",
            expected={
                "grant_slot": expected_slot,
                "gvpn": rr_requests[expected_slot].ppn,
                "source": rr_requests[expected_slot].source,
            },
            actual={
                "grant_slot": rec["id"],
                "gvpn": rec["gvpn"],
                "source": rec["source"],
            },
        )
        env.schedule_hptw_response(
            {
                "id": rec["id"],
                "tag": rr_requests[expected_slot].ppn,
                "vmid": 0x20 + expected_slot,
                "n": 0,
                "pbmt": 0,
                "ppn": 0x1000,
                "perm_d": 0,
                "perm_a": 0,
                "perm_x": 0,
                "perm_w": 0,
                "perm_r": 0,
                "level": 0,
                "gpf": 1,
                "gaf": 0,
            },
            delay=1,
        )
        await env.tick()  # fault response sampled; frees translation slot to result state
    ut_check(
        "M-HYP-ISSUE-PRIO",
        expected={"rr_requests": 6, "rr_unique_slots": 6},
        actual={
            "rr_requests": len(env.hptw_req_records) - base_rr,
            "rr_unique_slots": len(
                {rec["id"] for rec in env.hptw_req_records[base_rr:]}
            ),
        },
    )


@pytest.mark.scenario("S-HYP-RESP-MATCH")
async def test_template_hyp_resp_match(uca_llptw_env, ut_check):
    """S-HYP-RESP-MATCH (FC-HYP, CK-HYP).

    Legal stimulus: after a first/last translation request issues, drive
    ``io_hptw_resp_valid=1`` on a response cycle; positively make id equal the
    wait ID and the 38-bit tag equal the recorded page number low 38 bits;
    negatively drive wrong id and wrong tag; sample field write-back and
    whether the request completes.

    Independent expected/oracle: P-HYP response match predicate and field save
    rules with an independent match model. Only when id equals the wait ID and
    ``{6'h0, tag}`` equals the recorded page number does the DUT match and save
    tag/vmid/n/pbmt/ppn/perm/level plus record gpf/gaf; a wrong ID or tag does
    not write back, complete or consume the waiting item, and a later correct
    response can still complete; first success with no mergeable peer read
    goes to protection channel 1 on the next cycle; last success feeds result
    consumption; page-number high-6-bit nonzero inputs are not judged here.

    Completion: compare write-back and completion item by item for positive and
    negative responses; erroneous responses produce no result or bad write-back.

    Planned matrix units: M-HYP-MATCH.
    """
    env = uca_llptw_env
    vpn = 0x1A0
    entry_ppn = 0x12345
    request = EntryRequest(vpn=vpn, s2xlate=3, source=0, ppn=entry_ppn)
    config_keys = (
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

    async def prepare():
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 1
        env.hptw_ready = 1
        env.mem_ready = 0
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        env.pmp1_policy = lambda addr: (0, 0)

    good_fields = {
        "tag": entry_ppn,
        "vmid": 0x15,
        "n": 0,
        "pbmt": 1,
        "ppn": 0x0ABCDE,
        "perm_d": 1,
        "perm_a": 0,
        "perm_x": 1,
        "perm_w": 1,
        "perm_r": 1,
        "level": 1,
        "gpf": 0,
        "gaf": 0,
    }

    # First translation: wrong ID and wrong tag do not complete; later correct response does.
    await prepare()
    base_hptw = len(env.hptw_req_records)
    base_results = len(env.result_records)
    accepted = await env.submit_entry(request, timeout_cycles=10)
    slot = accepted["slot"]
    first_ev = await env.tick()
    assert first_ev.hptw_handshake is not None
    env.schedule_hptw_response(
        {
            "id": 5,
            "tag": entry_ppn,
            "vmid": 0x31,
            "n": 1,
            "pbmt": 2,
            "ppn": 0x033333,
            "perm_d": 1,
            "perm_a": 1,
            "perm_x": 1,
            "perm_w": 1,
            "perm_r": 0,
            "level": 2,
            "gpf": 1,
            "gaf": 1,
        },
        delay=1,
    )
    await env.tick()  # wrong ID response
    wrong_id_results = len(env.result_records) - base_results
    env.schedule_hptw_response(
        {
            "id": slot,
            "tag": entry_ppn ^ 1,
            "vmid": 0x32,
            "n": 1,
            "pbmt": 2,
            "ppn": 0x044444,
            "perm_d": 1,
            "perm_a": 1,
            "perm_x": 1,
            "perm_w": 1,
            "perm_r": 0,
            "level": 3,
            "gpf": 1,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()  # wrong tag response
    wrong_tag_results = len(env.result_records) - base_results
    env.schedule_hptw_response({"id": slot, **good_fields}, delay=1)
    await env.tick()  # correct response sampled
    pmp1_ev = await env.tick()  # next-cycle pm1 decision
    expected_hpaddr = _hpaddr_low48(
        good_fields["ppn"], vpn, level=good_fields["level"], n=good_fields["n"], original_ppn20=entry_ppn
    )
    ut_check(
        "M-HYP-MATCH",
        expected={
            "case": "first-wrong-then-correct",
            "wrong_id_results": 0,
            "wrong_tag_results": 0,
            "completed": 1,
            "pmp1_addr": expected_hpaddr,
            "hptw_requests": 1,
        },
        actual={
            "case": "first-wrong-then-correct",
            "wrong_id_results": wrong_id_results,
            "wrong_tag_results": wrong_tag_results,
            "completed": 1 if _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr") == expected_hpaddr else 0,
            "pmp1_addr": _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"),
            "hptw_requests": len(env.hptw_req_records) - base_hptw,
        },
    )

    # First translation positive match with fault: field write-back visible in result.
    await prepare()
    base_results = len(env.result_records)
    accepted = await env.submit_entry(request, timeout_cycles=10)
    slot = accepted["slot"]
    first_ev = await env.tick()
    assert first_ev.hptw_handshake is not None
    wb_fields = {
        "tag": entry_ppn,
        "vmid": 0x21,
        "n": 1,
        "pbmt": 2,
        "ppn": 0x055555,
        "perm_d": 1,
        "perm_a": 1,
        "perm_x": 0,
        "perm_w": 1,
        "perm_r": 1,
        "level": 3,
        "gpf": 1,
        "gaf": 0,
    }
    env.schedule_hptw_response({"id": slot, **wb_fields}, delay=1)
    await env.tick()  # response sampled -> fault result state
    await env.tick()  # result consumed
    record = _result_by_slot(env, slot)
    snapshot = record["snapshot"]
    expected = {
        "case": "first-writeback",
        "results": 1,
        "h_resp_entry_tag": wb_fields["tag"],
        "h_resp_entry_vmid": wb_fields["vmid"],
        "h_resp_entry_n": wb_fields["n"],
        "h_resp_entry_pbmt": wb_fields["pbmt"],
        "h_resp_entry_ppn": wb_fields["ppn"],
        "h_resp_entry_perm_d": wb_fields["perm_d"],
        "h_resp_entry_perm_a": wb_fields["perm_a"],
        "h_resp_entry_perm_x": wb_fields["perm_x"],
        "h_resp_entry_perm_w": wb_fields["perm_w"],
        "h_resp_entry_perm_r": wb_fields["perm_r"],
        "h_resp_entry_level": wb_fields["level"],
        "h_resp_gpf": 1,
        "h_resp_gaf": 0,
        "first_s2xlate_fault": 1,
    }
    actual = {
        "case": "first-writeback",
        "results": len(env.result_records) - base_results,
        "h_resp_entry_tag": _val(snapshot, "io_out_bits_h_resp_entry_tag"),
        "h_resp_entry_vmid": _val(snapshot, "io_out_bits_h_resp_entry_vmid"),
        "h_resp_entry_n": _val(snapshot, "io_out_bits_h_resp_entry_n"),
        "h_resp_entry_pbmt": _val(snapshot, "io_out_bits_h_resp_entry_pbmt"),
        "h_resp_entry_ppn": _val(snapshot, "io_out_bits_h_resp_entry_ppn"),
        "h_resp_entry_perm_d": _val(snapshot, "io_out_bits_h_resp_entry_perm_d"),
        "h_resp_entry_perm_a": _val(snapshot, "io_out_bits_h_resp_entry_perm_a"),
        "h_resp_entry_perm_x": _val(snapshot, "io_out_bits_h_resp_entry_perm_x"),
        "h_resp_entry_perm_w": _val(snapshot, "io_out_bits_h_resp_entry_perm_w"),
        "h_resp_entry_perm_r": _val(snapshot, "io_out_bits_h_resp_entry_perm_r"),
        "h_resp_entry_level": _val(snapshot, "io_out_bits_h_resp_entry_level"),
        "h_resp_gpf": _val(snapshot, "io_out_bits_h_resp_gpf"),
        "h_resp_gaf": _val(snapshot, "io_out_bits_h_resp_gaf"),
        "first_s2xlate_fault": _val(snapshot, "io_out_bits_first_s2xlate_fault"),
    }
    ut_check("M-HYP-MATCH", expected=expected, actual=actual)

    # Last translation: wrong ID/tag do not complete; correct response writes back and feeds result.
    await prepare()
    env.mem_ready = 1
    pte_page = 0x2B3C4
    pte = make_pte(ppn=pte_page, v=1, r=1)
    first_response = {
        "id": 0,
        "tag": entry_ppn,
        "vmid": 0x11,
        "n": 0,
        "pbmt": 0,
        "ppn": 0x1111,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 1,
        "level": 0,
        "gpf": 0,
        "gaf": 0,
    }
    base_hptw_round = len(env.hptw_req_records)
    base_mem_round = len(env.mem_req_records)
    base_results_last = len(env.result_records)
    flow = await _flow_mode3_to_last_req(
        env, request, first_response=first_response, pte=pte
    )
    slot = flow["slot"]
    env.schedule_hptw_response(
        {
            "id": 7,
            "tag": pte_page,
            "vmid": 0x41,
            "n": 1,
            "pbmt": 2,
            "ppn": 0x077777,
            "perm_d": 1,
            "perm_a": 1,
            "perm_x": 1,
            "perm_w": 1,
            "perm_r": 1,
            "level": 3,
            "gpf": 1,
            "gaf": 1,
        },
        delay=1,
    )
    await env.tick()
    last_wrong_id_results = len(env.result_records) - base_results_last
    env.schedule_hptw_response(
        {
            "id": slot,
            "tag": pte_page ^ 1,
            "vmid": 0x42,
            "n": 1,
            "pbmt": 2,
            "ppn": 0x088888,
            "perm_d": 1,
            "perm_a": 1,
            "perm_x": 1,
            "perm_w": 1,
            "perm_r": 1,
            "level": 3,
            "gpf": 1,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()
    last_wrong_tag_results = len(env.result_records) - base_results_last
    last_fields = {
        "tag": pte_page,
        "vmid": 0x43,
        "n": 1,
        "pbmt": 1,
        "ppn": 0x099999,
        "perm_d": 1,
        "perm_a": 0,
        "perm_x": 1,
        "perm_w": 0,
        "perm_r": 1,
        "level": 2,
        "gpf": 1,
        "gaf": 0,
    }
    env.schedule_hptw_response({"id": slot, **last_fields}, delay=1)
    await env.tick()  # correct last response sampled
    await env.tick()  # result consumed
    record = _result_by_slot(env, slot)
    snapshot = record["snapshot"]
    ut_check(
        "M-HYP-MATCH",
        expected={
            "case": "last-wrong-then-correct",
            "wrong_id_results": 0,
            "wrong_tag_results": 0,
            "results": 1,
            "hptw_requests": 2,
            "mem_reads": 1,
            "h_resp_entry_tag": last_fields["tag"],
            "h_resp_entry_vmid": last_fields["vmid"],
            "h_resp_entry_n": last_fields["n"],
            "h_resp_entry_pbmt": last_fields["pbmt"],
            "h_resp_entry_ppn": last_fields["ppn"],
            "h_resp_entry_perm_d": last_fields["perm_d"],
            "h_resp_entry_perm_a": last_fields["perm_a"],
            "h_resp_entry_perm_x": last_fields["perm_x"],
            "h_resp_entry_perm_w": last_fields["perm_w"],
            "h_resp_entry_perm_r": last_fields["perm_r"],
            "h_resp_entry_level": last_fields["level"],
            "h_resp_gpf": last_fields["gpf"],
            "h_resp_gaf": last_fields["gaf"],
        },
        actual={
            "case": "last-wrong-then-correct",
            "wrong_id_results": last_wrong_id_results,
            "wrong_tag_results": last_wrong_tag_results,
            "results": len(env.result_records) - base_results_last,
            "hptw_requests": len(env.hptw_req_records) - base_hptw_round,
            "mem_reads": len(env.mem_req_records) - base_mem_round,
            "h_resp_entry_tag": _val(snapshot, "io_out_bits_h_resp_entry_tag"),
            "h_resp_entry_vmid": _val(snapshot, "io_out_bits_h_resp_entry_vmid"),
            "h_resp_entry_n": _val(snapshot, "io_out_bits_h_resp_entry_n"),
            "h_resp_entry_pbmt": _val(snapshot, "io_out_bits_h_resp_entry_pbmt"),
            "h_resp_entry_ppn": _val(snapshot, "io_out_bits_h_resp_entry_ppn"),
            "h_resp_entry_perm_d": _val(snapshot, "io_out_bits_h_resp_entry_perm_d"),
            "h_resp_entry_perm_a": _val(snapshot, "io_out_bits_h_resp_entry_perm_a"),
            "h_resp_entry_perm_x": _val(snapshot, "io_out_bits_h_resp_entry_perm_x"),
            "h_resp_entry_perm_w": _val(snapshot, "io_out_bits_h_resp_entry_perm_w"),
            "h_resp_entry_perm_r": _val(snapshot, "io_out_bits_h_resp_entry_perm_r"),
            "h_resp_entry_level": _val(snapshot, "io_out_bits_h_resp_entry_level"),
            "h_resp_gpf": _val(snapshot, "io_out_bits_h_resp_gpf"),
            "h_resp_gaf": _val(snapshot, "io_out_bits_h_resp_gaf"),
        },
    )


@pytest.mark.scenario("S-HYP-FIRST-FAULT")
async def test_template_hyp_first_fault(uca_llptw_env, ut_check):
    """S-HYP-FIRST-FAULT (FC-HYP, CK-HYP).

    Legal stimulus: first-translation responses in separate rounds carrying
    GAF=1, GPF=1, GAF=0 with perm_r=0, and the eligible GAF=GPF=0 with perm_r=1
    control; observe the protection/result path and whether reads continue on
    the next cycle.

    Independent expected/oracle: P-HYP first-fault attribution rules with an
    independent fault truth table. GAF, GPF, or no-GAF-and-no-read-permission
    all report first fault (``io_out_bits_first_s2xlate_fault``) with missing
    read permission folded into GPF; the corresponding result carries the first
    fault plus GPF/GAF and issues no further read request; the eligible control
    reports no first fault and continues the first-success path; faults are
    reported exactly once with no extra result.

    Completion: compare fault fields, subsequent request presence and result
    count item by item for the four inputs.

    Planned matrix units: M-HYP-FIRST-FAULT.
    """
    env = uca_llptw_env
    vpn = 0x1A0
    entry_ppn = 0x2200
    pte_page = 0x2B3C4
    pte = make_pte(ppn=pte_page, v=1, r=1)
    request = EntryRequest(vpn=vpn, s2xlate=3, source=1, ppn=entry_ppn)

    cases = [
        dict(name="gaf", gpf_in=0, gaf_in=1, perm_r=1),
        dict(name="gpf", gpf_in=1, gaf_in=0, perm_r=1),
        dict(name="no-read-perm", gpf_in=0, gaf_in=0, perm_r=0),
        dict(name="eligible", gpf_in=0, gaf_in=0, perm_r=1),
    ]

    for case in cases:
        await env.reset()
        base_hptw = len(env.hptw_req_records)
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        env.hptw_ready = 1
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        assert first_ev.hptw_handshake["gvpn"] == entry_ppn
        response = {
            "id": slot,
            "tag": entry_ppn,
            "vmid": 0x11,
            "n": 0,
            "pbmt": 0,
            "ppn": 0x1111,
            "perm_d": 0,
            "perm_a": 0,
            "perm_x": 0,
            "perm_w": 0,
            "perm_r": case["perm_r"],
            "level": 0,
            "gpf": case["gpf_in"],
            "gaf": case["gaf_in"],
        }
        env.schedule_hptw_response(response, delay=1)
        await env.tick()  # first response sampled

        if case["name"] == "eligible":
            pmp1_ev = await env.tick()
            expected_pmp1 = _hpaddr_low48(
                0x1111, vpn, level=response["level"], n=response["n"]
            )
            assert _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr") == expected_pmp1
            mem_ev = await env.tick()
            assert mem_ev.mem_handshake is not None
            env.schedule_mem_response(
                slot, (pte & MASK64) << (64 * (vpn & 0x7)), delay=1
            )
            await env.tick()  # memory return
            last_ev = await env.tick()
            assert last_ev.hptw_handshake is not None
            assert last_ev.hptw_handshake["gvpn"] == pte_page
            env.schedule_hptw_response(
                {
                    "id": slot,
                    "tag": pte_page,
                    "vmid": 0x12,
                    "n": 0,
                    "pbmt": 0,
                    "ppn": 0x2222,
                    "perm_d": 0,
                    "perm_a": 0,
                    "perm_x": 0,
                    "perm_w": 0,
                    "perm_r": 1,
                    "level": 0,
                    "gpf": 0,
                    "gaf": 0,
                },
                delay=1,
            )
            await env.tick()  # last response sampled
            await env.tick()  # eligible result consumed
        else:
            await env.tick()  # fault result consumed

        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        expected_gpf = 1 if (case["gpf_in"] or (not case["gaf_in"] and not case["perm_r"])) else 0
        expected_gaf = case["gaf_in"]
        expected_fault = 1 if (expected_gpf or expected_gaf) else 0
        ut_check(
            "M-HYP-FIRST-FAULT",
            expected={
                "first_fault": expected_fault,
                "gpf": expected_gpf,
                "gaf": expected_gaf,
                "hptw_requests": 2 if case["name"] == "eligible" else 1,
                "mem_reads": 1 if case["name"] == "eligible" else 0,
                "results": 1,
            },
            actual={
                "first_fault": _val(snapshot, "io_out_bits_first_s2xlate_fault"),
                "gpf": _val(snapshot, "io_out_bits_h_resp_gpf"),
                "gaf": _val(snapshot, "io_out_bits_h_resp_gaf"),
                "hptw_requests": len(env.hptw_req_records) - base_hptw,
                "mem_reads": len(env.mem_req_records) - base_mem,
                "results": len(env.result_records) - base_results,
            },
        )
        before = (
            len(env.hptw_req_records),
            len(env.mem_req_records),
            len(env.result_records),
        )
        await env.tick(2)
        ut_check(
            "M-HYP-FIRST-FAULT",
            expected={"extra_requests": 0, "extra_results": 0},
            actual={
                "extra_requests": (len(env.hptw_req_records) - before[0])
                + (len(env.mem_req_records) - before[1]),
                "extra_results": len(env.result_records) - before[2],
            },
        )


@pytest.mark.scenario("S-HYP-LAST-FAULT")
async def test_template_hyp_last_fault(uca_llptw_env, ut_check):
    """S-HYP-LAST-FAULT (FC-HYP, CK-HYP).

    Legal stimulus: last-translation responses in separate rounds carrying
    GPF/GAF and field combinations, plus an eligible control; on the result
    consumption cycle observe ``io_out_bits_h_resp_gpf/gaf`` and
    ``io_out_bits_h_resp_entry_*`` and check whether any further page-table
    read is issued.

    Independent expected/oracle: P-HYP last record and result field semantics
    with an independent field mapping. The last response records GPF/GAF; a
    matching response saves tag/vmid/n/pbmt/ppn/perm/level; last success enters
    the result and issues no further page-table read; result faults and
    translation fields equal the response item by item; no extra result or
    translation.

    Completion: at least one fault and one eligible example with zero field
    difference and exactly one result.

    Planned matrix units: M-HYP-LAST.
    """
    env = uca_llptw_env
    vpn = 0x1A0
    entry_ppn = 0x2200
    pte_page = 0x34567
    pte = make_pte(ppn=pte_page, v=1, r=1)
    request = EntryRequest(vpn=vpn, s2xlate=3, source=1, ppn=entry_ppn)

    first_fields = {
        "vmid": 0x11,
        "n": 0,
        "pbmt": 0,
        "ppn": 0x1111,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 1,
        "level": 0,
        "gpf": 0,
        "gaf": 0,
    }

    cases = [
        dict(
            tag=pte_page,
            vmid=0x21,
            n=1,
            pbmt=2,
            ppn=0x0ABCDE,
            perm_d=1,
            perm_a=1,
            perm_x=1,
            perm_w=1,
            perm_r=0,
            level=2,
            gpf=1,
            gaf=1,
        ),
        dict(
            tag=pte_page,
            vmid=0x22,
            n=0,
            pbmt=1,
            ppn=0x12345,
            perm_d=0,
            perm_a=1,
            perm_x=0,
            perm_w=1,
            perm_r=1,
            level=1,
            gpf=0,
            gaf=0,
        ),
        dict(
            tag=pte_page,
            vmid=0x23,
            n=0,
            pbmt=0,
            ppn=0x23456,
            perm_d=1,
            perm_a=0,
            perm_x=0,
            perm_w=1,
            perm_r=1,
            level=0,
            gpf=1,
            gaf=0,
        ),
        dict(
            tag=pte_page,
            vmid=0x24,
            n=1,
            pbmt=0,
            ppn=0x34568,
            perm_d=0,
            perm_a=1,
            perm_x=1,
            perm_w=0,
            perm_r=1,
            level=3,
            gpf=0,
            gaf=1,
        ),
    ]

    for last_fields in cases:
        await env.reset()
        base_hptw = len(env.hptw_req_records)
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        env.hptw_ready = 1
        first_response = {"id": 0, "tag": entry_ppn, **first_fields}
        flow = await _flow_mode3_to_last_req(
            env, request, first_response=first_response, pte=pte
        )
        slot = flow["slot"]
        expected_hpaddr = _hpaddr_low48(
            first_fields["ppn"], vpn, level=first_fields["level"], n=first_fields["n"]
        )
        assert flow["pmp1_addr"] == expected_hpaddr
        assert flow["last_req"]["gvpn"] == pte_page
        assert flow["last_req"]["source"] == request.source

        last_response = {"id": slot, **last_fields}
        env.schedule_hptw_response(last_response, delay=1)
        await env.tick()  # last response sampled
        await env.tick()  # result handshake
        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        expected = {
            "id": slot,
            "vpn": vpn,
            "s2xlate": 3,
            "source": request.source,
            "h_resp_entry_tag": last_fields["tag"],
            "h_resp_entry_vmid": last_fields["vmid"],
            "h_resp_entry_n": last_fields["n"],
            "h_resp_entry_pbmt": last_fields["pbmt"],
            "h_resp_entry_ppn": last_fields["ppn"],
            "h_resp_entry_perm_d": last_fields["perm_d"],
            "h_resp_entry_perm_a": last_fields["perm_a"],
            "h_resp_entry_perm_x": last_fields["perm_x"],
            "h_resp_entry_perm_w": last_fields["perm_w"],
            "h_resp_entry_perm_r": last_fields["perm_r"],
            "h_resp_entry_level": last_fields["level"],
            "h_resp_gpf": last_fields["gpf"],
            "h_resp_gaf": last_fields["gaf"],
        }
        actual = {
            "id": _val(snapshot, "io_out_bits_id"),
            "vpn": _val(snapshot, "io_out_bits_req_info_vpn"),
            "s2xlate": _val(snapshot, "io_out_bits_req_info_s2xlate"),
            "source": _val(snapshot, "io_out_bits_req_info_source"),
            "h_resp_entry_tag": _val(snapshot, "io_out_bits_h_resp_entry_tag"),
            "h_resp_entry_vmid": _val(snapshot, "io_out_bits_h_resp_entry_vmid"),
            "h_resp_entry_n": _val(snapshot, "io_out_bits_h_resp_entry_n"),
            "h_resp_entry_pbmt": _val(snapshot, "io_out_bits_h_resp_entry_pbmt"),
            "h_resp_entry_ppn": _val(snapshot, "io_out_bits_h_resp_entry_ppn"),
            "h_resp_entry_perm_d": _val(snapshot, "io_out_bits_h_resp_entry_perm_d"),
            "h_resp_entry_perm_a": _val(snapshot, "io_out_bits_h_resp_entry_perm_a"),
            "h_resp_entry_perm_x": _val(snapshot, "io_out_bits_h_resp_entry_perm_x"),
            "h_resp_entry_perm_w": _val(snapshot, "io_out_bits_h_resp_entry_perm_w"),
            "h_resp_entry_perm_r": _val(snapshot, "io_out_bits_h_resp_entry_perm_r"),
            "h_resp_entry_level": _val(snapshot, "io_out_bits_h_resp_entry_level"),
            "h_resp_gpf": _val(snapshot, "io_out_bits_h_resp_gpf"),
            "h_resp_gaf": _val(snapshot, "io_out_bits_h_resp_gaf"),
        }
        ut_check("M-HYP-LAST", expected=expected, actual=actual)

        hptw_before = len(env.hptw_req_records)
        mem_before = len(env.mem_req_records)
        results_before = len(env.result_records)
        await env.tick(2)
        ut_check(
            "M-HYP-LAST",
            expected={
                "hptw_requests": 2,
                "mem_reads": 1,
                "results": 1,
                "extra": 0,
            },
            actual={
                "hptw_requests": hptw_before - base_hptw,
                "mem_reads": mem_before - base_mem,
                "results": results_before - base_results,
                "extra": (len(env.hptw_req_records) - hptw_before)
                + (len(env.mem_req_records) - mem_before)
                + (len(env.result_records) - results_before),
            },
        )


@pytest.mark.scenario("S-HYP-PTE-GATE")
async def test_template_hyp_pte_gate(uca_llptw_env, ut_check):
    """S-HYP-PTE-GATE (FC-HYP, CK-HYP).

    Legal stimulus: first construct an eligible control read return; then
    individually construct nonzero reserved bits, PBMT=3, nonzero PBMT without
    permission, invalid or non-leaf PTE, write-only without read, and N set
    with page-number low 4 bits not 8, changing exactly one condition at a
    time; observe whether a last translation request is produced and the
    result fault.

    Independent expected/oracle: P-HYP PTE check and PBMTE selection rules with
    an independent check truth table. Each single blocking condition stops the
    PTE from proceeding (no last translation and not completed as success) and
    surfaces the corresponding exception; the eligible control produces last
    translation normally; conditions do not mask each other; mode 0 uses
    ``io_csr_mPBMTE`` and nonzero modes use ``io_csr_hPBMTE``.

    Completion: compare whether last translation is produced and result faults
    item by item for every single condition and control; no erroneous entry to
    translation.

    Planned matrix units: M-HYP-PTE-GATE.
    """
    env = uca_llptw_env
    vpn = 0x1A0
    entry_ppn = 0x2200
    base_ppn = 0x12340
    request3 = EntryRequest(vpn=vpn, s2xlate=3, source=0, ppn=entry_ppn)
    config_keys = (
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

    mode3_cases = [
        dict(name="control", pte=make_pte(ppn=base_ppn, v=1, r=1), hpbte=0, expect_last=True),
        dict(name="reserved", pte=make_pte(ppn=base_ppn, v=1, r=1, reserved=1), hpbte=0, expect_last=False),
        dict(name="pbmt3", pte=make_pte(ppn=base_ppn, v=1, r=1, pbmt=3), hpbte=0, expect_last=False),
        dict(name="pbmt-unlicensed", pte=make_pte(ppn=base_ppn, v=1, r=1, pbmt=1), hpbte=0, expect_last=False),
        dict(name="pbmt-licensed", pte=make_pte(ppn=base_ppn, v=1, r=1, pbmt=1), hpbte=1, expect_last=True),
        dict(name="invalid", pte=make_pte(ppn=base_ppn, v=0, r=0), hpbte=0, expect_last=False),
        dict(name="nonleaf", pte=make_pte(ppn=base_ppn, v=1, r=0), hpbte=0, expect_last=False),
        dict(name="write-only", pte=make_pte(ppn=base_ppn, v=1, w=1), hpbte=0, expect_last=False),
        dict(name="n-low4", pte=make_pte(ppn=base_ppn, v=1, r=1, n=1), hpbte=0, expect_last=False),
    ]

    for case in mode3_cases:
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.config["io_csr_hPBMTE"] = case["hpbte"]
        env.out_ready = 1
        env.hptw_ready = 1
        env.mem_ready = 1
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        base_hptw = len(env.hptw_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request3, timeout_cycles=10)
        slot = accepted["slot"]
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        env.schedule_hptw_response(
            {
                "id": slot,
                "tag": entry_ppn,
                "vmid": 0x11,
                "n": 0,
                "pbmt": 0,
                "ppn": 0x1111,
                "perm_d": 0,
                "perm_a": 0,
                "perm_x": 0,
                "perm_w": 0,
                "perm_r": 1,
                "level": 0,
                "gpf": 0,
                "gaf": 0,
            },
            delay=1,
        )
        await env.tick()  # first response sampled
        await env.tick()  # pmp1 decision
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        env.schedule_mem_response(
            slot, (case["pte"] & MASK64) << (64 * (vpn & 0x7)), delay=1
        )
        await env.tick()  # memory return sampled -> state 7 or 6

        if case["expect_last"]:
            last_ev = await env.tick()
            assert last_ev.hptw_handshake is not None
            assert last_ev.hptw_handshake["gvpn"] == base_ppn
            env.schedule_hptw_response(
                {
                    "id": slot,
                    "tag": base_ppn,
                    "vmid": 0x12,
                    "n": 0,
                    "pbmt": 0,
                    "ppn": 0x2222,
                    "perm_d": 0,
                    "perm_a": 0,
                    "perm_x": 0,
                    "perm_w": 0,
                    "perm_r": 1,
                    "level": 0,
                    "gpf": 0,
                    "gaf": 0,
                },
                delay=1,
            )
            await env.tick()  # last response
            await env.tick()  # result
        else:
            post_ev = await env.tick()
            assert post_ev.hptw_handshake is None
        last_translations = len(env.hptw_req_records) - base_hptw - 1
        results = len(env.result_records) - base_results
        ut_check(
            "M-HYP-PTE-GATE",
            expected={
                "case": case["name"],
                "last_hptw_requests": 1 if case["expect_last"] else 0,
                "results": 1,
            },
            actual={
                "case": case["name"],
                "last_hptw_requests": last_translations,
                "results": results,
            },
        )

    mode0_cases = [
        dict(name="mode0-mpbmte-licensed", mpbmte=1, hpbte=0, expect_bitmap=True),
        dict(name="mode0-mpbmte-unlicensed", mpbmte=0, hpbte=1, expect_bitmap=False),
    ]
    mode0_pte = make_pte(ppn=base_ppn, v=1, r=1, pbmt=1)
    request0 = EntryRequest(vpn=vpn, s2xlate=0, source=0, ppn=0x2000)
    for case in mode0_cases:
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.config["io_csr_mbmc_BME"] = 1
        env.config["io_csr_mbmc_CMODE"] = 0
        env.config["io_csr_mPBMTE"] = case["mpbmte"]
        env.config["io_csr_hPBMTE"] = case["hpbte"]
        env.out_ready = 1
        env.hptw_ready = 0
        env.bitmap_ready = 0
        env.mem_ready = 1
        env.auto_mem = False
        env.mem_response_fn = lambda record, value=mode0_pte: (1, value)
        base_bitmap = len(env.bitmap_req_records)
        base_results = len(env.result_records)
        await env.submit_entry(request0, timeout_cycles=10)
        await env.tick()  # pmp0 decision
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        await env.tick()  # memory response sampled
        post_ev = await env.tick()
        bitmap_valid = _val(post_ev.snapshot, "io_bitmap_req_valid")
        ut_check(
            "M-HYP-PTE-GATE",
            expected={
                "case": case["name"],
                "bitmap_valid": 1 if case["expect_bitmap"] else 0,
                "results": 0 if case["expect_bitmap"] else 1,
            },
            actual={
                "case": case["name"],
                "bitmap_valid": bitmap_valid,
                "results": len(env.result_records) - base_results,
            },
        )


@pytest.mark.scenario("S-HYP-MODE-RANGE")
async def test_template_hyp_mode_range(uca_llptw_env, ut_check):
    """S-HYP-MODE-RANGE (FC-HYP, CK-HYP).

    Legal stimulus: for an eligible page number with no prior page fault, build
    high bits nonzero/zero for ``io_csr_hgatp_mode=8`` (high 15 bits) and
    mode=9 (high 6 bits), and the same inputs for other modes; also build an
    item with an existing prior page fault and out-of-range high bits; change
    only one of mode or page number each time.

    Independent expected/oracle: P-HYP mode out-of-range rules with an
    independent bitfield comparison model. Mode 8 checks page-number high 15
    bits, mode 9 checks high 6 bits, all other modes treat that item as zero;
    out-of-range applies only to eligible items with no prior fault; an item
    already blocked by a prior page fault is not altered again by out-of-range.

    Completion: compare out-of-range decision and result item by item for both
    sides of each mode boundary and the prior-fault control.

    Planned matrix units: M-HYP-MODE.
    """
    env = uca_llptw_env
    vpn = 0x1A0
    entry_ppn = 0x2200
    request = EntryRequest(vpn=vpn, s2xlate=3, source=0, ppn=entry_ppn)
    config_keys = (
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
    cases = [
        dict(name="mode8-in", mode=8, pte=make_pte(ppn=0x10000000, v=1, r=1), expect_last=1, expect_gpf=0),
        dict(name="mode8-out", mode=8, pte=make_pte(ppn=1 << 29, v=1, r=1), expect_last=0, expect_gpf=1),
        dict(name="mode9-in", mode=9, pte=make_pte(ppn=1 << 29, v=1, r=1), expect_last=1, expect_gpf=0),
        dict(name="mode9-out", mode=9, pte=make_pte(ppn=1 << 38, v=1, r=1), expect_last=0, expect_gpf=1),
        dict(name="other-mode-in", mode=0, pte=make_pte(ppn=1 << 29, v=1, r=1), expect_last=1, expect_gpf=0),
        dict(name="prior-fault", mode=8, pte=make_pte(ppn=1 << 40, v=1, r=1, reserved=1), expect_last=0, expect_gpf=0),
    ]

    for case in cases:
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.config["io_csr_hgatp_mode"] = case["mode"]
        env.out_ready = 1
        env.hptw_ready = 1
        env.mem_ready = 1
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None
        base_hptw = len(env.hptw_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        env.schedule_hptw_response(
            {
                "id": slot,
                "tag": entry_ppn,
                "vmid": 0x11,
                "n": 0,
                "pbmt": 0,
                "ppn": 0x1111,
                "perm_d": 0,
                "perm_a": 0,
                "perm_x": 0,
                "perm_w": 0,
                "perm_r": 1,
                "level": 0,
                "gpf": 0,
                "gaf": 0,
            },
            delay=1,
        )
        await env.tick()  # first response
        await env.tick()  # pmp1 decision
        mem_ev = await env.tick()
        assert mem_ev.mem_handshake is not None
        env.schedule_mem_response(
            slot, (case["pte"] & MASK64) << (64 * (vpn & 0x7)), delay=1
        )
        await env.tick()  # memory return sampled
        if case["expect_last"]:
            last_ev = await env.tick()
            assert last_ev.hptw_handshake is not None
            page = (case["pte"] >> 10) & ((1 << 44) - 1)
            env.schedule_hptw_response(
                {
                    "id": slot,
                    "tag": page & ((1 << 38) - 1),
                    "vmid": 0x12,
                    "n": 0,
                    "pbmt": 0,
                    "ppn": 0x2222,
                    "perm_d": 0,
                    "perm_a": 0,
                    "perm_x": 0,
                    "perm_w": 0,
                    "perm_r": 1,
                    "level": 0,
                    "gpf": 0,
                    "gaf": 0,
                },
                delay=1,
            )
            await env.tick()  # last response
        await env.tick()  # result consumed
        record = _result_by_slot(env, slot)
        last_translations = len(env.hptw_req_records) - base_hptw - 1
        ut_check(
            "M-HYP-MODE",
            expected={
                "case": case["name"],
                "last_hptw_requests": case["expect_last"],
                "result_gpf": case["expect_gpf"],
                "results": 1,
            },
            actual={
                "case": case["name"],
                "last_hptw_requests": last_translations,
                "result_gpf": _val(record["snapshot"], "io_out_bits_h_resp_gpf"),
                "results": len(env.result_records) - base_results,
            },
        )


@pytest.mark.scenario("S-HYP-PMP1")
async def test_template_hyp_pmp1(uca_llptw_env, ut_check):
    """S-HYP-PMP1 (FC-HYP, CK-HYP).

    Legal stimulus: after first translation succeeds with no mergeable peer
    read, on the next cycle sample ``io_pmp_1_req_bits_addr`` on protection
    channel 1's decision cycle and make ``io_pmp_1_resp_ld`` or ``mmio``
    eligible/rejecting; consume the read issued after an eligible decision;
    also change hpaddr-related fields on a last-translation response cycle
    which is not a decision cycle.

    Independent expected/oracle: P-MEM translated-read protection address and
    P-HYP first-success path with an independent hpaddr[47:0] concatenation.
    The first-success next-cycle ``io_pmp_1_req_bits_addr`` equals the level
    and low-36-bit concatenated hpaddr[47:0]; ``ld`` or ``mmio`` set produces
    an access fault with no independent read; the eligible control continues
    reading; last translation response is not a pmp1 decision cycle and idle
    sideband stays unproven per FC-RTL-SIDEBAND.

    Completion: compare address, fault and issue presence item by item for
    eligible, ld-reject and mmio-reject decisions.

    Planned matrix units: M-HYP-PMP1.
    """
    env = uca_llptw_env
    vpn = 0x1A0
    entry_ppn = 0x12345
    resp_ppn = 0x0ABCDE
    request = EntryRequest(vpn=vpn, s2xlate=3, source=0, ppn=entry_ppn)
    config_keys = (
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
    expected_hpaddr = _hpaddr_low48(
        resp_ppn, vpn, level=1, n=0, original_ppn20=entry_ppn
    )
    first_response = {
        "id": 0,
        "tag": entry_ppn,
        "vmid": 0x11,
        "n": 0,
        "pbmt": 0,
        "ppn": resp_ppn,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": 1,
        "level": 1,
        "gpf": 0,
        "gaf": 0,
    }

    async def prepare(mem_ready=1):
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 1
        env.hptw_ready = 1
        env.mem_ready = mem_ready
        env.bitmap_ready = 0
        env.auto_mem = False
        env.mem_response_fn = None

    async def run_first_success(pmp1_ld=0, pmp1_mmio=0):
        await prepare()
        env.pmp1_policy = lambda addr: (pmp1_ld, pmp1_mmio)
        base_mem = len(env.mem_req_records)
        base_results = len(env.result_records)
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        first_ev = await env.tick()
        assert first_ev.hptw_handshake is not None
        env.schedule_hptw_response(first_response, delay=1)
        await env.tick()  # first response sampled
        pmp1_ev = await env.tick()  # pmp1 decision cycle
        decision_ev = await env.tick()
        return {
            "slot": slot,
            "pmp1_addr": _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr"),
            "pmp1_valid_time": pmp1_ev,
            "decision_ev": decision_ev,
            "base_mem": base_mem,
            "base_results": base_results,
        }

    case = await run_first_success(0, 0)
    ut_check(
        "M-HYP-PMP1",
        expected={
            "case": "eligible",
            "pmp1_addr": expected_hpaddr,
            "mem_handshakes": 1,
            "results": 0,
        },
        actual={
            "case": "eligible",
            "pmp1_addr": case["pmp1_addr"],
            "mem_handshakes": len(env.mem_req_records) - case["base_mem"],
            "results": len(env.result_records) - case["base_results"],
        },
    )

    for name, policy in (
        ("ld-reject", (1, 0)),
        ("mmio-reject", (0, 1)),
        ("both-reject", (1, 1)),
    ):
        case = await run_first_success(*policy)
        results = len(env.result_records) - case["base_results"]
        record = _result_by_slot(env, case["slot"]) if results else None
        ut_check(
            "M-HYP-PMP1",
            expected={
                "case": name,
                "pmp1_addr": expected_hpaddr,
                "mem_handshakes": 0,
                "results": 1,
                "result_af": 1,
            },
            actual={
                "case": name,
                "pmp1_addr": case["pmp1_addr"],
                "mem_handshakes": len(env.mem_req_records) - case["base_mem"],
                "results": results,
                "result_af": (
                    _val(record["snapshot"], "io_out_bits_af")
                    if record is not None
                    else -1
                ),
            },
        )

    # Last-translation response is not a pmp1 decision cycle.
    await prepare()
    env.pmp1_policy = lambda addr: (0, 0)
    base_results = len(env.result_records)
    base_hptw = len(env.hptw_req_records)
    accepted = await env.submit_entry(request, timeout_cycles=10)
    slot = accepted["slot"]
    first_ev = await env.tick()
    assert first_ev.hptw_handshake is not None
    env.schedule_hptw_response(first_response, delay=1)
    await env.tick()  # first response
    pmp1_ev = await env.tick()  # pmp1 decision
    assert _val(pmp1_ev.snapshot, "io_pmp_1_req_bits_addr") == expected_hpaddr
    mem_ev = await env.tick()  # eligible memory issue
    assert mem_ev.mem_handshake is not None
    pte_page = 0x15555
    pte = make_pte(ppn=pte_page, v=1, r=1)
    env.schedule_mem_response(
        slot, (pte & MASK64) << (64 * (vpn & 0x7)), delay=1
    )
    await env.tick()  # memory return -> state 7
    last_ev = await env.tick()
    assert last_ev.hptw_handshake is not None
    assert last_ev.hptw_handshake["gvpn"] == pte_page
    env.pmp1_policy = lambda addr: (1, 0)  # would reject if mistaken for a decision cycle
    env.schedule_hptw_response(
        {
            "id": slot,
            "tag": pte_page,
            "vmid": 0x13,
            "n": 1,
            "pbmt": 2,
            "ppn": 0x0FEDC,
            "perm_d": 1,
            "perm_a": 1,
            "perm_x": 1,
            "perm_w": 1,
            "perm_r": 1,
            "level": 3,
            "gpf": 0,
            "gaf": 0,
        },
        delay=1,
    )
    await env.tick()  # last response sampled (hpaddr sideband may change; no decision)
    await env.tick()  # result consumed
    record = _result_by_slot(env, slot)
    ut_check(
        "M-HYP-PMP1",
        expected={
            "case": "last-response-no-decision",
            "last_requests": 2,
            "results": 1,
            "result_af": 0,
            "last_ppn": 0x0FEDC,
        },
        actual={
            "case": "last-response-no-decision",
            "last_requests": len(env.hptw_req_records) - base_hptw,
            "results": len(env.result_records) - base_results,
            "result_af": _val(record["snapshot"], "io_out_bits_af"),
            "last_ppn": _val(record["snapshot"], "io_out_bits_h_resp_entry_ppn"),
        },
    )


@pytest.mark.scenario("S-BIT-JUMP")
async def test_template_bit_jump(uca_llptw_env, ut_check):
    """S-BIT-JUMP (FC-BIT, CK-BIT).

    Legal stimulus: accept an entry with ``jmp_bitmap_check=1`` carrying eight
    distinguishable PTEs, hitway, ``vpn`` low 3 bits and ``s2xlate``; after the
    bitmap service is ready complete the request handshake and on the response
    cycle drive the cf/cfs vector with matching id, with separate rounds where
    one cfs bit differs; add bitmap_enable on/off controls.

    Independent expected/oracle: P-BIT jump fields, selection and gating with
    an independent PTE bitfield extraction and vector mapping. Jump bypasses
    the normal read and issues no mem read; the eight PTEs and hit way are
    saved; check page number is ``PTE[vpn[2:0]][45:10]`` and ``N=PTE[vpn[2:0]][63]``;
    request bmppn/id/vpn/way_info/s2xlate/n equal the independent extraction;
    matching return writes CF/CFS and result ptes/cfs match the write; result
    ``af`` equals ``bitmap_enable & cf`` OR protection fault; disabling enable
    does not withdraw an already-generated explicit jump candidate.

    Completion: compare request fields, return write and result PTE/CFS/af
    item by item; no mem-read side effect; at least one enabled and one
    disabled example.

    Planned matrix units: M-BIT-JUMP-FIELDS, M-BIT-JUMP-RESULT.
    """
    env = uca_llptw_env
    vpn = 0x1A5
    pte_index = vpn & 0x7
    ptes = tuple(
        make_pte(ppn=0x1000 + index * 0x100, v=1, r=1, n=(1 if index == pte_index else 0))
        for index in range(8)
    )
    entry_cfs = (1, 0, 0, 0, 0, 0, 0, 0)
    resp_cfs_a = (0, 1, 1, 0, 0, 0, 0, 1)
    resp_cfs_b = (0, 1, 1, 1, 0, 0, 0, 1)
    resp_cfs_c = (1, 1, 0, 0, 0, 0, 0, 0)
    hitway = 0x9
    request = EntryRequest(
        vpn=vpn,
        s2xlate=0,
        source=1,
        ppn=0x2020,
        jmp_bitmap_check=1,
        ptes=ptes,
        cfs=entry_cfs,
        hitway=hitway,
    )
    selected_pte = ptes[pte_index]
    expected_page36 = (selected_pte >> 10) & ((1 << 36) - 1)
    expected_n = (selected_pte >> 63) & 1

    cases = [
        dict(bme=1, cmode=0, cf=1, cfs=resp_cfs_a, af=1),
        dict(bme=1, cmode=0, cf=0, cfs=resp_cfs_b, af=0),
        dict(bme=0, cmode=0, cf=1, cfs=resp_cfs_c, af=0),
        dict(bme=0, cmode=0, cf=0, cfs=resp_cfs_b, af=0),
    ]

    for case in cases:
        await env.reset()
        base_mem = len(env.mem_req_records)
        base_hptw = len(env.hptw_req_records)
        env.config["io_csr_mbmc_BME"] = case["bme"]
        env.config["io_csr_mbmc_CMODE"] = case["cmode"]
        env.bitmap_ready = 1
        env.out_ready = 1
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        req_ev = await env.tick()
        req = req_ev.bitmap_handshake
        assert req is not None, "explicit jump bitmap request handshake expected"
        ut_check(
            "M-BIT-JUMP-FIELDS",
            expected={
                "bmppn": expected_page36,
                "id": slot,
                "vpn": vpn,
                "way_info": hitway,
                "s2xlate": 0,
                "n": expected_n,
                "mem_reads": 0,
                "hptw_requests": 0,
            },
            actual={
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
        env.schedule_bitmap_response(
            {"id": slot, "cf": case["cf"], "cfs": case["cfs"]}, delay=1
        )
        resp_ev = await env.tick()
        assert resp_ev.bitmap_resp_handshake is not None
        assert _val(resp_ev.snapshot, "io_bitmap_resp_ready") == 1
        await env.tick()  # result handshake
        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        expected_result = {
            "id": slot,
            "vpn": vpn,
            "s2xlate": 0,
            "source": request.source,
            "jmp_bitmap_check": 1,
            "af": case["af"],
        }
        actual_result = {
            "id": _val(snapshot, "io_out_bits_id"),
            "vpn": _val(snapshot, "io_out_bits_req_info_vpn"),
            "s2xlate": _val(snapshot, "io_out_bits_req_info_s2xlate"),
            "source": _val(snapshot, "io_out_bits_req_info_source"),
            "jmp_bitmap_check": _val(
                snapshot, "io_out_bits_bitmapCheck_jmp_bitmap_check"
            ),
            "af": _val(snapshot, "io_out_bits_af"),
        }
        for index in range(8):
            expected_result[f"ptes_{index}"] = ptes[index]
            expected_result[f"cfs_{index}"] = case["cfs"][index]
            actual_result[f"ptes_{index}"] = _val(
                snapshot, f"io_out_bits_bitmapCheck_ptes_{index}"
            )
            actual_result[f"cfs_{index}"] = _val(
                snapshot, f"io_out_bits_bitmapCheck_cfs_{index}"
            )
        ut_check("M-BIT-JUMP-RESULT", expected=expected_result, actual=actual_result)


@pytest.mark.scenario("S-BIT-READ-DERIVED")
async def test_template_bit_read_derived(uca_llptw_env, ut_check):
    """S-BIT-READ-DERIVED (FC-BIT, CK-BIT).

    Legal stimulus: a normal read return requiring no last translation and not
    blocked by a page fault; with enable on, return and change
    ``io_l0_way_info`` after the buffer-indication cycle; toggle BME or CMODE
    before consumption; add an enable-off control producing the same kind of
    read return.

    Independent expected/oracle: P-BIT read-derived, way bypass and enable
    rules with an independent extraction and gating model. With enable on the
    normal read return enters the bitmap request; the normal read path bypasses
    external ``io_l0_way_info`` on the buffer cycle and latches it for later
    use; check page number and N take PTE fields indexed by VPN low 3 bits;
    normal allocation clears jump PTEs and CFS starts from entry value then is
    overwritten by the matching response; with enable off the normal read
    introduces no bitmap check and CF does not contribute to af; an
    already-generated candidate is not withdrawn by later disabling; switching
    enable before consumption makes af follow the live value.

    Completion: compare enable on/off, way bypass/latch, result fields and af
    item by item; disabled control has no bitmap request and CF does not cause
    af.

    Planned matrix units: M-BIT-READ-DERIVED, M-BIT-READ-DISABLE.
    """
    env = uca_llptw_env
    cases = [
        dict(
            name="enabled-n1",
            vpn=0x1A3,
            pte_ppn=0x12348,
            n=1,
            pte_page=0x12343,
            entry_cfs=(0, 1, 0, 1, 0, 1, 0, 1),
            bme=1,
            cmode=0,
            cf=1,
            resp_cfs=(1, 0, 1, 0, 1, 0, 1, 0),
            way_a=0xA,
            way_b=0xB,
            disable_after_buffer=False,
            expect_bitmap=True,
            expect_af=1,
        ),
        dict(
            name="disabled-after-candidate",
            vpn=0x2B5,
            pte_ppn=0x23450,
            n=0,
            pte_page=0x23450,
            entry_cfs=(0, 1, 0, 1, 0, 1, 0, 1),
            bme=1,
            cmode=0,
            cf=1,
            resp_cfs=(0, 1, 1, 0, 0, 1, 0, 1),
            way_a=0x6,
            way_b=0x9,
            disable_after_buffer=True,
            expect_bitmap=True,
            expect_af=0,
        ),
        dict(
            name="disabled-from-start",
            vpn=0x3C7,
            pte_ppn=0x11110,
            n=0,
            pte_page=0x11110,
            entry_cfs=(0, 1, 0, 1, 0, 0, 0, 0),
            bme=0,
            cmode=0,
            cf=1,
            resp_cfs=None,
            way_a=0x2,
            way_b=0x4,
            disable_after_buffer=False,
            expect_bitmap=False,
            expect_af=0,
        ),
    ]

    for case in cases:
        await env.reset()
        base_bitmap = len(env.bitmap_req_records)
        base_results = len(env.result_records)
        env.out_ready = 1
        env.hptw_ready = 0
        env.bitmap_ready = 0
        env.l0_way_info = 0
        env.auto_mem = False
        env.config["io_csr_mbmc_BME"] = case["bme"]
        env.config["io_csr_mbmc_CMODE"] = case["cmode"]
        vpn = case["vpn"]
        selected_pte = make_pte(ppn=case["pte_ppn"], v=1, r=1, n=case["n"])
        mem_value = (selected_pte & MASK64) << (64 * (vpn & 0x7))
        env.mem_response_fn = lambda record, value=mem_value: (1, value)
        request = EntryRequest(
            vpn=vpn,
            s2xlate=0,
            source=1,
            ppn=0x2000,
            jmp_bitmap_check=0,
            ptes=(0,) * 8,
            cfs=case["entry_cfs"],
        )
        accepted = await env.submit_entry(request, timeout_cycles=10)
        slot = accepted["slot"]
        assert slot == 0
        await env.tick()  # pmp0 decision
        mem_ev = await env.tick()  # memory issue handshake
        assert mem_ev.mem_handshake is not None
        await env.tick()  # memory response sampled

        if case["expect_bitmap"]:
            env.l0_way_info = case["way_a"]
            buf_ev = await env.tick()
            buffer_high = _val(buf_ev.snapshot, "io_mem_buffer_it_0")
            way_on_buffer = _val(buf_ev.snapshot, "io_bitmap_req_bits_way_info")
            env.l0_way_info = case["way_b"]
            if case["disable_after_buffer"]:
                env.config["io_csr_mbmc_CMODE"] = 1
            env.bitmap_ready = 1
            req_ev = await env.tick()
            buffer_after = _val(req_ev.snapshot, "io_mem_buffer_it_0")
            req = req_ev.bitmap_handshake
            assert req is not None, "read-derived bitmap request expected"
            ut_check(
                "M-BIT-READ-DERIVED",
                expected={
                    "bmppn": case["pte_page"],
                    "id": slot,
                    "vpn": vpn,
                    "way_info": case["way_a"],
                    "s2xlate": 0,
                    "n": case["n"],
                    "buffer_high": 1,
                    "buffer_after": 0,
                    "way_on_buffer": case["way_a"],
                },
                actual={
                    "bmppn": req["bmppn"],
                    "id": req["id"],
                    "vpn": req["vpn"],
                    "way_info": req["way_info"],
                    "s2xlate": req["s2xlate"],
                    "n": req["n"],
                    "buffer_high": buffer_high,
                    "buffer_after": buffer_after,
                    "way_on_buffer": way_on_buffer,
                },
            )
            env.schedule_bitmap_response(
                {"id": slot, "cf": case["cf"], "cfs": case["resp_cfs"]}, delay=1
            )
            await env.tick()  # bitmap response sampled
            await env.tick()  # result consumed
            record = _result_by_slot(env, slot)
            snapshot = record["snapshot"]
            expected_result = {
                "id": slot,
                "vpn": vpn,
                "s2xlate": 0,
                "source": 1,
                "jmp_bitmap_check": 0,
                "af": case["expect_af"],
            }
            actual_result = {
                "id": _val(snapshot, "io_out_bits_id"),
                "vpn": _val(snapshot, "io_out_bits_req_info_vpn"),
                "s2xlate": _val(snapshot, "io_out_bits_req_info_s2xlate"),
                "source": _val(snapshot, "io_out_bits_req_info_source"),
                "jmp_bitmap_check": _val(
                    snapshot, "io_out_bits_bitmapCheck_jmp_bitmap_check"
                ),
                "af": _val(snapshot, "io_out_bits_af"),
            }
            for index in range(8):
                expected_result[f"ptes_{index}"] = 0
                expected_result[f"cfs_{index}"] = case["resp_cfs"][index]
                actual_result[f"ptes_{index}"] = _val(
                    snapshot, f"io_out_bits_bitmapCheck_ptes_{index}"
                )
                actual_result[f"cfs_{index}"] = _val(
                    snapshot, f"io_out_bits_bitmapCheck_cfs_{index}"
                )
            ut_check(
                "M-BIT-READ-DERIVED",
                expected=expected_result,
                actual=actual_result,
            )
            if case["disable_after_buffer"]:
                ut_check(
                    "M-BIT-READ-DISABLE",
                    expected={
                        "candidate_issued_after_disable": 1,
                        "cf_ignored_when_disabled": 1,
                        "af": 0,
                    },
                    actual={
                        "candidate_issued_after_disable": 1
                        if len(env.bitmap_req_records) - base_bitmap == 1
                        else 0,
                        "cf_ignored_when_disabled": 1
                        if _val(snapshot, "io_out_bits_af") == 0
                        else 0,
                        "af": _val(snapshot, "io_out_bits_af"),
                    },
                )
        else:
            await env.tick()  # disabled normal read result consumed
            record = _result_by_slot(env, slot)
            snapshot = record["snapshot"]
            ut_check(
                "M-BIT-READ-DISABLE",
                expected={
                    "bitmap_requests": 0,
                    "af": 0,
                    "ptes_zero": 1,
                    "cfs_from_entry": 1,
                    "results": 1,
                },
                actual={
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
                        == case["entry_cfs"][i]
                        for i in range(8)
                    )
                    else 0,
                    "results": len(env.result_records) - base_results,
                },
            )


@pytest.mark.scenario("S-BIT-ARB")
async def test_template_bit_arb(uca_llptw_env, ut_check):
    """S-BIT-ARB (FC-BIT, CK-BIT).

    Legal stimulus: build bitmap request candidates in both groups (high and
    low) with several entries each; on the first cycle after reset both groups
    valid; for two consecutive cycles both groups valid and
    ``io_bitmap_req_ready=1``; alternate making the in-group history-selected
    item valid and invalid; also apply handshake backpressure for several
    cycles then recover.

    Independent expected/oracle: P-BIT two-group three-way arbitration protocol
    with an independent arbitration history model. After reset with both groups
    valid the high group is selected first; with both groups continuously valid
    and accepted each cycle the groups alternate; within a group the historical
    selected item wins if still valid else the lowest ID; waiting does not lock
    the arbitration presentation so new candidates or backpressure may change
    it; only non-flush candidates are valid; selected request fields match the
    independent model.

    Completion: compare selected request fields per cycle for post-reset
    priority, alternation, in-group history vs low-ID fallback and the
    backpressure control.

    Planned matrix units: M-BIT-ARB.
    """
    env = uca_llptw_env
    def jump_request(index, page_base=0x1000, vpn_base=0x200):
        return EntryRequest(
            vpn=vpn_base + index * 0x10,
            s2xlate=0,
            source=index & 1,
            ppn=0x2000 + index * 0x40,
            jmp_bitmap_check=1,
            ptes=tuple(
                make_pte(ppn=page_base + index * 0x100, v=1, r=1) for _ in range(8)
            ),
            cfs=(0,) * 8,
            hitway=index & 0xF,
        )

    def dummy_mode3(index):
        return EntryRequest(
            vpn=0x300 + index * 0x10,
            s2xlate=3,
            source=0,
            ppn=0x5000 + index * 0x100,
        )

    # Round 1: six jump candidates, both groups valid after reset.
    await env.reset()
    base_records = len(env.bitmap_req_records)
    env.out_ready = 1
    env.hptw_ready = 0
    env.bitmap_ready = 0
    requests = [jump_request(index) for index in range(6)]
    for index, request in enumerate(requests):
        accepted = await env.submit_entry(request, timeout_cycles=10)
        assert accepted["slot"] == index

    expected_first = _jump_expected_req(requests[3], 3)
    for _ in range(2):
        wait_ev = await env.tick()
        ut_check(
            "M-BIT-ARB",
            expected={"req_valid": 1, **expected_first},
            actual={
                "req_valid": _val(wait_ev.snapshot, "io_bitmap_req_valid"),
                "bmppn": _val(wait_ev.snapshot, "io_bitmap_req_bits_bmppn"),
                "id": _val(wait_ev.snapshot, "io_bitmap_req_bits_id"),
                "vpn": _val(wait_ev.snapshot, "io_bitmap_req_bits_vpn"),
                "way_info": _val(wait_ev.snapshot, "io_bitmap_req_bits_way_info"),
                "s2xlate": _val(wait_ev.snapshot, "io_bitmap_req_bits_s2xlate"),
                "n": _val(wait_ev.snapshot, "io_bitmap_req_bits_n"),
            },
        )

    env.bitmap_ready = 1
    expected_order = [3, 0, 4, 1, 5, 2]
    for expected_slot in expected_order:
        grant_ev = await env.tick()
        rec = grant_ev.bitmap_handshake
        assert rec is not None, "bitmap request handshake expected"
        expected = _jump_expected_req(requests[expected_slot], expected_slot)
        actual = {
            "bmppn": rec["bmppn"],
            "id": rec["id"],
            "vpn": rec["vpn"],
            "way_info": rec["way_info"],
            "s2xlate": rec["s2xlate"],
            "n": rec["n"],
        }
        ut_check("M-BIT-ARB", expected=expected, actual=actual)
    ut_check(
        "M-BIT-ARB",
        expected={"grants": 6},
        actual={"grants": len(env.bitmap_req_records) - base_records},
    )

    # Round 2: in-group history preference over low-ID fallback.
    await env.reset()
    base_hist = len(env.bitmap_req_records)
    env.out_ready = 1
    env.hptw_ready = 0
    env.bitmap_ready = 0
    for index in range(3):
        accepted = await env.submit_entry(dummy_mode3(index), timeout_cycles=10)
        assert accepted["slot"] == index
    slot3_first = jump_request(3, page_base=0x3000, vpn_base=0x400)
    slot4_req = jump_request(4, page_base=0x3400, vpn_base=0x410)
    acc3 = await env.submit_entry(slot3_first, timeout_cycles=10)
    assert acc3["slot"] == 3
    acc4 = await env.submit_entry(slot4_req, timeout_cycles=10)
    assert acc4["slot"] == 4
    env.bitmap_ready = 1
    first_grant = await env.tick()
    assert first_grant.bitmap_handshake is not None
    assert first_grant.bitmap_handshake["id"] == 3
    env.bitmap_ready = 0
    env.schedule_bitmap_response({"id": 3, "cf": 0, "cfs": (0,) * 8}, delay=1)
    await env.tick()  # response sampled, slot 3 enters result state
    await env.tick()  # result consumed, slot 3 freed
    assert _result_by_slot(env, 3) is not None
    slot3_new = jump_request(5, page_base=0x3800, vpn_base=0x420)
    slot5_req = jump_request(6, page_base=0x3C00, vpn_base=0x430)
    acc3n = await env.submit_entry(slot3_new, timeout_cycles=10)
    assert acc3n["slot"] == 3
    acc5 = await env.submit_entry(slot5_req, timeout_cycles=10)
    assert acc5["slot"] == 5
    env.bitmap_ready = 1
    history_expected = [
        _jump_expected_req(slot4_req, 4),
        _jump_expected_req(slot5_req, 5),
        _jump_expected_req(slot3_new, 3),
    ]
    for expected in history_expected:
        grant_ev = await env.tick()
        rec = grant_ev.bitmap_handshake
        assert rec is not None
        actual = {
            "bmppn": rec["bmppn"],
            "id": rec["id"],
            "vpn": rec["vpn"],
            "way_info": rec["way_info"],
            "s2xlate": rec["s2xlate"],
            "n": rec["n"],
        }
        ut_check("M-BIT-ARB", expected=expected, actual=actual)
    ut_check(
        "M-BIT-ARB",
        expected={"history_grants": 3},
        actual={"history_grants": len(env.bitmap_req_records) - base_hist - 1},
    )

    # Round 3: flush masks a live bitmap candidate.
    await env.reset()
    env.out_ready = 1
    env.hptw_ready = 0
    env.bitmap_ready = 0
    flush_req = jump_request(7, page_base=0x4000, vpn_base=0x500)
    await env.submit_entry(flush_req, timeout_cycles=10)
    live_ev = await env.tick()
    assert _val(live_ev.snapshot, "io_bitmap_req_valid") == 1
    env.config["io_csr_satp_changed"] = 1
    flush_ev = await env.tick()
    ut_check(
        "M-BIT-ARB",
        expected={"bitmap_req_valid_on_flush": 0},
        actual={
            "bitmap_req_valid_on_flush": _val(
                flush_ev.snapshot, "io_bitmap_req_valid"
            )
        },
    )
    env.config["io_csr_satp_changed"] = 0


@pytest.mark.scenario("S-BIT-SHARE-RESP")
async def test_template_bit_share_resp(uca_llptw_env, ut_check):
    """S-BIT-SHARE-RESP (FC-BIT, CK-BIT).

    Legal stimulus: two items waiting for bitmap returns share the same
    low-36-bit page number but differ in vpn/way; after the first request
    handshake the second enters during waiting and shares the selected ID; the
    bitmap service returns both responses with a matching wait ID and with a
    nonmatching ID; observe ``io_bitmap_resp_ready`` before and after return.

    Independent expected/oracle: P-BIT shared-ID and return-write rules with an
    independent wait-ID and vector ledger. The request handshake lets pending
    items with the same low-36-bit page number share the selected ID without
    comparing vpn or way; any waiting item makes ``io_bitmap_resp_ready=1``
    without checking the returned ID; only a matching wait ID on the return
    handshake writes single CF and eight CFS entries to its slot and an
    unmatched slot is not written; matching return's result cf/cfs match the
    write; a wrong-ID handshake implies no write; different page numbers do not
    share.

    Completion: compare shared request count (no duplicate), return ready
    timing, matching and wrong-ID writes and result fields item by item; no
    wrong-ID write pollution.

    Planned matrix units: M-BIT-SHARE.
    """
    env = uca_llptw_env
    shared_page = 0x12345
    resp_vec = (1, 0, 1, 1, 0, 0, 1, 0)
    wrong_vec = (0, 1, 0, 0, 1, 1, 0, 1)
    ptes_shared = tuple(make_pte(ppn=shared_page, v=1, r=1) for _ in range(8))
    req_a = EntryRequest(
        vpn=0x1A5,
        s2xlate=0,
        source=0,
        ppn=0x2000,
        jmp_bitmap_check=1,
        ptes=ptes_shared,
        cfs=(0,) * 8,
        hitway=0x3,
    )
    req_b = EntryRequest(
        vpn=0x2B0,
        s2xlate=0,
        source=1,
        ppn=0x2040,
        jmp_bitmap_check=1,
        ptes=ptes_shared,
        cfs=(0,) * 8,
        hitway=0xA,
    )

    await env.reset()
    base_records = len(env.bitmap_req_records)
    base_results = len(env.result_records)
    env.out_ready = 1
    env.hptw_ready = 0
    env.bitmap_ready = 0
    env.config["io_csr_mbmc_BME"] = 1
    env.config["io_csr_mbmc_CMODE"] = 0
    acc_a = await env.submit_entry(req_a, timeout_cycles=10)
    assert acc_a["slot"] == 0
    acc_b = await env.submit_entry(req_b, timeout_cycles=10)
    assert acc_b["slot"] == 1

    pre_ev = await env.tick()
    ut_check(
        "M-BIT-SHARE",
        expected={"resp_ready_before_request": 0},
        actual={
            "resp_ready_before_request": _val(
                pre_ev.snapshot, "io_bitmap_resp_ready"
            )
        },
    )
    env.bitmap_ready = 1
    grant_ev = await env.tick()
    grant = grant_ev.bitmap_handshake
    assert grant is not None
    ut_check(
        "M-BIT-SHARE",
        expected={"shared_requests": 1, "grant_id": 0},
        actual={
            "shared_requests": len(env.bitmap_req_records) - base_records,
            "grant_id": grant["id"],
        },
    )
    wait_ev = await env.tick()
    ut_check(
        "M-BIT-SHARE",
        expected={
            "shared_requests": 1,
            "resp_ready_waiting": 1,
            "second_request": 0,
        },
        actual={
            "shared_requests": len(env.bitmap_req_records) - base_records,
            "resp_ready_waiting": _val(
                wait_ev.snapshot, "io_bitmap_resp_ready"
            ),
            "second_request": 0 if wait_ev.bitmap_handshake is None else 1,
        },
    )

    # Wrong-ID return handshake: resp_ready does not check ID, no write/completion.
    env.schedule_bitmap_response(
        {"id": 5, "cf": 0, "cfs": wrong_vec}, delay=1
    )
    wrong_ev = await env.tick()
    wrong_handshake = wrong_ev.bitmap_resp_handshake
    ut_check(
        "M-BIT-SHARE",
        expected={
            "wrong_id_resp_ready": 1,
            "wrong_id_handshake": 1,
            "results_after_wrong": 0,
            "resp_ready_after_wrong": 1,
        },
        actual={
            "wrong_id_resp_ready": _val(
                wrong_ev.snapshot, "io_bitmap_resp_ready"
            ),
            "wrong_id_handshake": 0 if wrong_handshake is None else 1,
            "results_after_wrong": len(env.result_records) - base_results,
            "resp_ready_after_wrong": _val(
                wrong_ev.snapshot, "io_bitmap_resp_ready"
            ),
        },
    )

    env.schedule_bitmap_response(
        {"id": 0, "cf": 1, "cfs": resp_vec}, delay=1
    )
    await env.tick()  # matching response sampled, both slots move to result
    resp_ready_ev = await env.tick()  # first result consumed; no waiter left
    ut_check(
        "M-BIT-SHARE",
        expected={"resp_ready_after_match": 0},
        actual={
            "resp_ready_after_match": _val(
                resp_ready_ev.snapshot, "io_bitmap_resp_ready"
            )
        },
    )
    await env.tick()  # second result consumed
    results = env.result_records[base_results:]
    ut_check(
        "M-BIT-SHARE",
        expected={"completed_results": 2},
        actual={"completed_results": len(results)},
    )
    for request, slot in ((req_a, 0), (req_b, 1)):
        record = _result_by_slot(env, slot)
        snapshot = record["snapshot"]
        expected = {
            "id": slot,
            "vpn": request.vpn,
            "s2xlate": 0,
            "source": request.source,
            "jmp_bitmap_check": 1,
            "af": 1,
        }
        actual = {
            "id": _val(snapshot, "io_out_bits_id"),
            "vpn": _val(snapshot, "io_out_bits_req_info_vpn"),
            "s2xlate": _val(snapshot, "io_out_bits_req_info_s2xlate"),
            "source": _val(snapshot, "io_out_bits_req_info_source"),
            "jmp_bitmap_check": _val(
                snapshot, "io_out_bits_bitmapCheck_jmp_bitmap_check"
            ),
            "af": _val(snapshot, "io_out_bits_af"),
        }
        for index in range(8):
            expected[f"cfs_{index}"] = resp_vec[index]
            actual[f"cfs_{index}"] = _val(
                snapshot, f"io_out_bits_bitmapCheck_cfs_{index}"
            )
        ut_check("M-BIT-SHARE", expected=expected, actual=actual)

    # Different low-36-bit pages do not share a request.
    await env.reset()
    base_diff = len(env.bitmap_req_records)
    env.out_ready = 1
    env.hptw_ready = 0
    env.bitmap_ready = 0
    diff_ptes_a = tuple(make_pte(ppn=0x11111, v=1, r=1) for _ in range(8))
    diff_ptes_b = tuple(make_pte(ppn=0x22222, v=1, r=1) for _ in range(8))
    req_da = EntryRequest(
        vpn=0x1A5,
        s2xlate=0,
        source=0,
        ppn=0x2000,
        jmp_bitmap_check=1,
        ptes=diff_ptes_a,
        cfs=(0,) * 8,
        hitway=0x1,
    )
    req_db = EntryRequest(
        vpn=0x1A5,
        s2xlate=0,
        source=0,
        ppn=0x2000,
        jmp_bitmap_check=1,
        ptes=diff_ptes_b,
        cfs=(0,) * 8,
        hitway=0x2,
    )
    await env.submit_entry(req_da, timeout_cycles=10)
    await env.submit_entry(req_db, timeout_cycles=10)
    env.bitmap_ready = 1
    first_diff = await env.tick()
    second_diff = await env.tick()
    ut_check(
        "M-BIT-SHARE",
        expected={"different_page_requests": 2, "ids": [0, 1]},
        actual={
            "different_page_requests": len(env.bitmap_req_records) - base_diff,
            "ids": [
                first_diff.bitmap_handshake["id"]
                if first_diff.bitmap_handshake
                else None,
                second_diff.bitmap_handshake["id"]
                if second_diff.bitmap_handshake
                else None,
            ],
        },
    )


@pytest.mark.scenario("S-FLUSH-FIVE")
async def test_template_flush_five(uca_llptw_env, ut_check):
    """S-FLUSH-FIVE (FC-FLUSH, CK-KILL).

    Legal stimulus: establish an in-flight state with reads outstanding and
    results backpressured (including issued mem read, translation request and
    bitmap request candidate); in five separate rounds raise exactly one of
    ``io_sfence_valid``, ``io_csr_satp_changed``, ``io_csr_vsatp_changed``,
    ``io_csr_hgatp_changed``, ``io_csr_priv_virtChanged`` for one cycle; on the
    flush cycle observe the three target request valids plus entry ready,
    result/recache valid and bitmap resp ready; after the flush edge observe
    old result/recache, drain old responses and then send a new key.

    Independent expected/oracle: P-FLUSH flush gating, clearing and visible
    handshake semantics with an independent slot ledger and cancel-cycle
    record. The five-source OR masks ``io_mem_req_valid``, ``io_hptw_req_valid``
    and ``io_bitmap_req_valid`` to zero on the flush cycle; flush does not
    directly lower ``io_in_ready``, ``io_out_valid``, ``io_cache_valid`` or
    ``io_bitmap_resp_ready``; the flush edge clears all slot occupancy
    preferentially even when an entry handshake occurs in that cycle (the
    request is not retained); after the edge old results/recaches are invalid;
    after recovery a new request is accepted and completes; each source has at
    least one zero-leak example.

    Completion: compare target valids and visible readies on the flush cycle
    and old result/recache validity after the edge, round by round for all five
    sources; new-key recovery accepted and consumed; zero violation per source.

    Planned matrix units: M-FLUSH-GATE, M-FLUSH-CANCEL.
    """
    env = uca_llptw_env
    source_keys = (
        "io_sfence_valid",
        "io_csr_satp_changed",
        "io_csr_vsatp_changed",
        "io_csr_hgatp_changed",
        "io_csr_priv_virtChanged",
    )
    config_keys = source_keys + (
        "io_csr_mbmc_BME",
        "io_csr_mbmc_CMODE",
        "io_csr_mPBMTE",
        "io_csr_hPBMTE",
        "io_csr_hgatp_mode",
    )
    jump_ptes = tuple(make_pte(ppn=0x3300 + i, v=1, r=1) for i in range(8))
    h_req = EntryRequest(vpn=0x1A0, s2xlate=3, source=0, ppn=0x2200)
    m_req = EntryRequest(vpn=0x1B0, s2xlate=0, source=1, ppn=0x2400)
    bwait_req = EntryRequest(
        vpn=0x300,
        s2xlate=0,
        source=0,
        ppn=0x2600,
        jmp_bitmap_check=1,
        ptes=jump_ptes,
        cfs=(0,) * 8,
        hitway=0x1,
    )
    fault_req = EntryRequest(vpn=0x1D0, s2xlate=0, source=1, ppn=0x2800)
    bcand_req = EntryRequest(
        vpn=0x1E5,
        s2xlate=0,
        source=1,
        ppn=0x2A00,
        jmp_bitmap_check=1,
        ptes=jump_ptes,
        cfs=(0,) * 8,
        hitway=0x2,
    )
    cache_req = EntryRequest(vpn=0x305, s2xlate=0, source=0, ppn=0x2C00)
    fault_addr = direct_pmp_addr(fault_req)

    def pmp0_policy(addr):
        return (1, 0) if addr == fault_addr else (0, 0)

    for source in source_keys:
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 0
        env.cache_ready = 0
        env.mem_ready = 0
        env.hptw_ready = 0
        env.bitmap_ready = 0
        env.auto_mem = False
        env.pmp0_policy = pmp0_policy
        base_mem = len(env.mem_req_records)
        base_hptw = len(env.hptw_req_records)
        base_bitmap = len(env.bitmap_req_records)
        base_results = len(env.result_records)

        await env.submit_entry(h_req, timeout_cycles=10)  # slot 0: hptw candidate
        await env.submit_entry(m_req, timeout_cycles=10)  # slot 1: direct state 3
        await env.tick()  # slot 1 pmp0 ok -> state 4 memory candidate
        await env.submit_entry(bwait_req, timeout_cycles=10)  # slot 2: jump bitmap
        env.bitmap_ready = 1
        await env.tick()  # slot 2 bitmap handshake -> state B waiting
        env.bitmap_ready = 0
        await env.submit_entry(fault_req, timeout_cycles=10)  # slot 3: direct fault
        await env.tick()  # slot 3 pmp0 fault -> state 6 result
        await env.submit_entry(bcand_req, timeout_cycles=10)  # slot 4: jump candidate
        await env.submit_entry(cache_req, timeout_cycles=10)  # slot 5: cache candidate
        assert sorted(env.slots) == [0, 1, 2, 3, 4, 5]
        pre_mem = len(env.mem_req_records)
        pre_hptw = len(env.hptw_req_records)
        pre_bitmap = len(env.bitmap_req_records)
        pre_results = len(env.result_records)

        env.config[source] = 1
        env.mem_ready = 1
        env.hptw_ready = 1
        env.bitmap_ready = 1
        flush_ev = await env.tick()
        ut_check(
            "M-FLUSH-GATE",
            expected={
                "mem_req_valid": 0,
                "hptw_req_valid": 0,
                "bitmap_req_valid": 0,
                "in_ready": 0,
                "out_valid": 1,
                "cache_valid": 1,
                "bitmap_resp_ready": 1,
            },
            actual={
                "mem_req_valid": _val(flush_ev.snapshot, "io_mem_req_valid"),
                "hptw_req_valid": _val(flush_ev.snapshot, "io_hptw_req_valid"),
                "bitmap_req_valid": _val(
                    flush_ev.snapshot, "io_bitmap_req_valid"
                ),
                "in_ready": _val(flush_ev.snapshot, "io_in_ready"),
                "out_valid": _val(flush_ev.snapshot, "io_out_valid"),
                "cache_valid": _val(flush_ev.snapshot, "io_cache_valid"),
                "bitmap_resp_ready": _val(
                    flush_ev.snapshot, "io_bitmap_resp_ready"
                ),
            },
        )
        env.config[source] = 0
        env.mem_ready = 0
        env.hptw_ready = 0
        env.bitmap_ready = 0
        post_ev = await env.tick()
        ut_check(
            "M-FLUSH-CANCEL",
            expected={
                "old_out_valid": 0,
                "old_cache_valid": 0,
                "old_bitmap_resp_ready": 0,
                "post_mem_valid": 0,
                "post_hptw_valid": 0,
                "post_bitmap_valid": 0,
                "target_handshakes_on_flush": 0,
            },
            actual={
                "old_out_valid": _val(post_ev.snapshot, "io_out_valid"),
                "old_cache_valid": _val(post_ev.snapshot, "io_cache_valid"),
                "old_bitmap_resp_ready": _val(
                    post_ev.snapshot, "io_bitmap_resp_ready"
                ),
                "post_mem_valid": _val(post_ev.snapshot, "io_mem_req_valid"),
                "post_hptw_valid": _val(post_ev.snapshot, "io_hptw_req_valid"),
                "post_bitmap_valid": _val(
                    post_ev.snapshot, "io_bitmap_req_valid"
                ),
                "target_handshakes_on_flush": (
                    len(env.mem_req_records)
                    - pre_mem
                    + len(env.hptw_req_records)
                    - pre_hptw
                    + len(env.bitmap_req_records)
                    - pre_bitmap
                ),
            },
        )

        # Drain late responses for old IDs; nothing may be produced or re-issued.
        env.schedule_mem_response(1, 0x1234, delay=1)
        env.schedule_bitmap_response(
            {"id": 2, "cf": 1, "cfs": (1,) * 8}, delay=1
        )
        await env.tick(2)
        ut_check(
            "M-FLUSH-CANCEL",
            expected={"late_response_results": 0, "late_response_requests": 0},
            actual={
                "late_response_results": len(env.result_records) - pre_results,
                "late_response_requests": (
                    len(env.mem_req_records) - pre_mem
                    + len(env.hptw_req_records) - pre_hptw
                    + len(env.bitmap_req_records) - pre_bitmap
                ),
            },
        )

        # Recovery: a new key is accepted and completes.
        env.out_ready = 1
        env.mem_ready = 1
        env.auto_mem = True
        env.pmp0_policy = lambda addr: (0, 0)
        new_req = EntryRequest(vpn=0x400, s2xlate=0, source=1, ppn=0x3000)
        new_acc = await env.submit_entry(new_req, timeout_cycles=10)
        assert new_acc["slot"] == 0
        for _ in range(10):
            await env.tick()
            if len(env.result_records) > pre_results:
                break
        assert len(env.result_records) > pre_results
        new_rec = env.result_records[-1]
        new_snapshot = new_rec["snapshot"]
        ut_check(
            "M-FLUSH-CANCEL",
            expected={
                "recovered_slot": new_acc["slot"],
                "recovered_vpn": new_req.vpn,
                "recovered_source": new_req.source,
                "recovered_results": 1,
            },
            actual={
                "recovered_slot": _val(new_snapshot, "io_out_bits_id"),
                "recovered_vpn": _val(
                    new_snapshot, "io_out_bits_req_info_vpn"
                ),
                "recovered_source": _val(
                    new_snapshot, "io_out_bits_req_info_source"
                ),
                "recovered_results": len(env.result_records) - pre_results,
            },
        )

    # Same-edge entry handshake on flush is not retained; flush does not lower entry ready.
    new_req = EntryRequest(vpn=0x600, s2xlate=0, source=1, ppn=0x3200)
    old_req = EntryRequest(vpn=0x500, s2xlate=0, source=0, ppn=0x3000)
    for source in source_keys:
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 1
        env.mem_ready = 0
        env.hptw_ready = 0
        env.bitmap_ready = 0
        env.auto_mem = False
        env.pmp0_policy = lambda addr: (0, 0)
        await env.submit_entry(old_req, timeout_cycles=10)
        env.offer_entry(new_req)
        env.config[source] = 1
        flush_ev = await env.tick()
        entry_ready_on_flush = _val(flush_ev.snapshot, "io_in_ready")
        entry_valid_on_flush = env.ports.input_value("entry", "io_in_valid")
        env.config[source] = 0
        env.stop_entry()
        post1 = await env.tick()
        post2 = await env.tick()
        retained = 1 if (
            _val(post1.snapshot, "io_out_valid")
            or _val(post2.snapshot, "io_out_valid")
            or _val(post1.snapshot, "io_mem_req_valid")
            or _val(post2.snapshot, "io_mem_req_valid")
            or _val(post2.snapshot, "io_hptw_req_valid")
            or _val(post2.snapshot, "io_bitmap_req_valid")
        ) else 0
        ut_check(
            "M-FLUSH-CANCEL",
            expected={
                "entry_ready_on_flush": 1,
                "entry_handshake": 1,
                "request_retained": 0,
                "entry_ready_after_flush": 1,
                "old_state_visible_after": 0,
            },
            actual={
                "entry_ready_on_flush": entry_ready_on_flush,
                "entry_handshake": 1
                if (entry_ready_on_flush == 1 and entry_valid_on_flush == 1)
                else 0,
                "request_retained": retained,
                "entry_ready_after_flush": _val(post1.snapshot, "io_in_ready"),
                "old_state_visible_after": retained,
            },
        )


@pytest.mark.scenario("S-FLUSH-RESET")
async def test_template_flush_reset(uca_llptw_env, ut_check):
    """S-FLUSH-RESET (FC-FLUSH, CK-KILL).

    Legal stimulus: with occupied slots, a buffer hit and nonzero arbitration
    history apply an active-high asynchronous ``io_reset`` pulse (reset
    release avoiding the rising clock edge); after release submit multi-slot
    requests and observe entry acceptance and mem round-robin grant order; add
    a control holding arbitration history across all five flush sources.

    Independent expected/oracle: P-FLUSH reset and flush difference rules with
    an independent arbitration history ledger. Reset asynchronously clears slot
    occupancy, buffer hit and arbitration history immediately; after reset the
    entry is usable with no old result or recache; the first normal edge after
    release can accept; mem round-robin starts from history 0 after reset; any
    of the five flush sources clears only occupancy without clearing history,
    with sub-arbiters updating from their own ready and candidates.

    Completion: compare occupancy/buffer/result before and after reset plus
    round-robin order after recovery item by item; flush control preserves
    arbitration history.

    Planned matrix units: M-FLUSH-RESET, M-FLUSH-ARBHIST.
    """
    env = uca_llptw_env
    source_keys = (
        "io_sfence_valid",
        "io_csr_satp_changed",
        "io_csr_vsatp_changed",
        "io_csr_hgatp_changed",
        "io_csr_priv_virtChanged",
    )
    config_keys = source_keys + (
        "io_csr_mbmc_BME",
        "io_csr_mbmc_CMODE",
        "io_csr_mPBMTE",
        "io_csr_hPBMTE",
        "io_csr_hgatp_mode",
    )
    req0 = EntryRequest(vpn=0x1B0, s2xlate=0, source=0, ppn=0x2000)
    req1 = EntryRequest(vpn=0x2B0, s2xlate=0, source=1, ppn=0x2400)

    # Round A: reset clears occupancy, buffer hit, and old result; recovery accepts on release edge.
    await env.reset()
    for name in config_keys:
        env.config[name] = 0
    env.out_ready = 0
    env.mem_ready = 0
    env.hptw_ready = 0
    env.bitmap_ready = 0
    env.auto_mem = False
    env.pmp0_policy = lambda addr: (0, 0)
    await env.submit_entry(req0, timeout_cycles=10)
    await env.submit_entry(req1, timeout_cycles=10)
    await env.tick()  # both direct requests become memory candidates
    env.mem_ready = 1
    grant_ev = await env.tick()
    assert grant_ev.mem_handshake is not None
    assert grant_ev.mem_handshake["id"] == 1
    env.mem_ready = 0
    pte = make_pte(ppn=0x12120, v=1, r=1)
    env.schedule_mem_response(1, (pte & MASK64) << (64 * (req1.vpn & 0x7)), delay=1)
    await env.tick()  # memory response sampled -> result + buffer hit
    old_ev = await env.tick()
    old_out = _val(old_ev.snapshot, "io_out_valid")
    old_buffer = _val(old_ev.snapshot, "io_mem_buffer_it_1")

    recovery_req = EntryRequest(vpn=0x3C0, s2xlate=0, source=1, ppn=0x2800)
    events = await env.reset(cycles=1, offer=recovery_req)
    reset_ev, release_ev = events[0], events[1]
    ut_check(
        "M-FLUSH-RESET",
        expected={
            "pre_reset_out_valid": 1,
            "pre_reset_buffer_high": 1,
            "reset_out_valid": 0,
            "reset_buffer_high": 0,
            "reset_cache_valid": 0,
            "reset_entry_ready": 1,
            "reset_mem_valid": 0,
            "reset_hptw_valid": 0,
            "reset_bitmap_valid": 0,
            "release_entry_ready": 1,
            "release_accepted_slot": 0,
        },
        actual={
            "pre_reset_out_valid": old_out,
            "pre_reset_buffer_high": old_buffer,
            "reset_out_valid": _val(reset_ev.snapshot, "io_out_valid"),
            "reset_buffer_high": _val(reset_ev.snapshot, "io_mem_buffer_it_1"),
            "reset_cache_valid": _val(reset_ev.snapshot, "io_cache_valid"),
            "reset_entry_ready": _val(reset_ev.snapshot, "io_in_ready"),
            "reset_mem_valid": _val(reset_ev.snapshot, "io_mem_req_valid"),
            "reset_hptw_valid": _val(reset_ev.snapshot, "io_hptw_req_valid"),
            "reset_bitmap_valid": _val(reset_ev.snapshot, "io_bitmap_req_valid"),
            "release_entry_ready": _val(release_ev.snapshot, "io_in_ready"),
            "release_accepted_slot": (
                release_ev.entry_accept["slot"]
                if release_ev.entry_accept is not None
                else None
            ),
        },
    )

    base_results = len(env.result_records)
    env.out_ready = 1
    env.mem_ready = 1
    env.auto_mem = True
    for _ in range(10):
        await env.tick()
        if len(env.result_records) > base_results:
            break
    assert len(env.result_records) > base_results
    rec_snapshot = env.result_records[-1]["snapshot"]
    ut_check(
        "M-FLUSH-RESET",
        expected={
            "recovered_results": 1,
            "recovered_slot": 0,
            "recovered_vpn": recovery_req.vpn,
        },
        actual={
            "recovered_results": len(env.result_records) - base_results,
            "recovered_slot": _val(rec_snapshot, "io_out_bits_id"),
            "recovered_vpn": _val(rec_snapshot, "io_out_bits_req_info_vpn"),
        },
    )

    # Round B: arbitration history reset vs preserved by each flush source.
    async def prime_two_and_grant(env):
        env.mem_ready = 0
        acc_a = await env.submit_entry(req0, timeout_cycles=10)
        assert acc_a["slot"] == 0
        acc_b = await env.submit_entry(req1, timeout_cycles=10)
        assert acc_b["slot"] == 1
        await env.tick()  # both requests become memory candidates
        env.mem_ready = 1
        grant = await env.tick()
        env.mem_ready = 0
        assert grant.mem_handshake is not None
        return grant.mem_handshake["id"]

    async def configure_round(env):
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 0
        env.mem_ready = 0
        env.hptw_ready = 0
        env.bitmap_ready = 0
        env.auto_mem = False
        env.pmp0_policy = lambda addr: (0, 0)

    await configure_round(env)
    first_reset_grant = await prime_two_and_grant(env)  # history 0 -> slot 1
    await env.reset()
    post_reset_grant = await prime_two_and_grant(env)
    ut_check(
        "M-FLUSH-ARBHIST",
        expected={"case": "reset", "first_grant": 1, "post_grant": 1},
        actual={
            "case": "reset",
            "first_grant": first_reset_grant,
            "post_grant": post_reset_grant,
        },
    )

    for source in source_keys:
        await configure_round(env)
        first_flush_grant = await prime_two_and_grant(env)
        env.config[source] = 1
        await env.tick()  # flush clears slots but preserves history
        env.config[source] = 0
        post_flush_grant = await prime_two_and_grant(env)
        ut_check(
            "M-FLUSH-ARBHIST",
            expected={
                "case": source,
                "first_grant": 1,
                "post_grant": 0,
            },
            actual={
                "case": source,
                "first_grant": first_flush_grant,
                "post_grant": post_flush_grant,
            },
        )


@pytest.mark.scenario("S-PERF-STATS")
async def test_template_perf_stats(uca_llptw_env, ut_check):
    """S-PERF-STATS (FC-FLUSH, CK-PERF).

    Legal stimulus: following a known cycle schedule vary entry activity
    (``io_in_valid`` and ready) and read backpressure (``io_mem_req_ready``
    0/1), applying one flush and one reset partway through; record the four
    event sequences (entry handshake, entry valid-not-ready, public read
    handshake, slots waiting for memory return) and the output after two
    register stages.

    Independent expected/oracle: P-FLUSH statistics event definitions, two-stage
    delay, no reset clearing and no enable pruning with an independent event
    history counter model. ``io_perf_0..3_value`` map in order to entry
    handshake, entry valid and not ready, public read handshake, and count of
    slots waiting for memory return; internal 1/1/1/3 bits zero-extend to 6
    bits; all four pass through two rising-edge register stages, so on a cycle
    with sufficiently known history the output equals the event two cycles
    earlier; reset does not clear them and flush/reset cycle events are not
    pruned; statistics are not pruned by enable.

    Completion: compare four counter mappings, two-cycle delay, flush-cycle
    counting, reset retention and width zero-extension per cycle; cycles with
    unknown history are not compared.

    Planned matrix units: M-PERF-MAP, M-PERF-LAT.
    """
    env = uca_llptw_env
    config_keys = (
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
    await env.reset()
    for name in config_keys:
        env.config[name] = 0
    env.out_ready = 0
    env.hptw_ready = 0
    env.mem_ready = 0
    env.bitmap_ready = 0
    env.auto_mem = False
    env.mem_response_fn = None
    env.pmp0_policy = lambda addr: (0, 0)

    events = []
    snapshots = []

    def record(ev, expected):
        events.append(expected)
        snapshots.append(ev.snapshot)

    async def step(expected, *, offer=None, mem_ready=None, stop_after=False):
        if mem_ready is not None:
            env.mem_ready = mem_ready
        if offer is not None:
            env.offer_entry(offer)
        ev = await env.tick()
        if stop_after:
            env.stop_entry()
        record(ev, expected)
        return ev

    reqs = [
        EntryRequest(
            vpn=0x100 + index * 0x10,
            s2xlate=0,
            source=index & 1,
            ppn=0x2000 + index * 0x100,
        )
        for index in range(7)
    ]

    # Fill all six slots with entry handshakes.
    for index in range(6):
        await step((1, 0, 0, 0), offer=reqs[index], mem_ready=0, stop_after=True)
    # Seventh entry is offered while full: valid-not-ready event.
    await step((0, 1, 0, 0), offer=reqs[6], mem_ready=0, stop_after=False)
    # Flush cycle still counts the entry-blocked event; flush clears all slots.
    env.config["io_sfence_valid"] = 1
    await step((0, 1, 0, 0), mem_ready=0)
    env.config["io_sfence_valid"] = 0
    # Recovery: same request is accepted after flush.
    await step((1, 0, 0, 0), mem_ready=0, stop_after=True)
    await step((0, 0, 0, 0), mem_ready=0)  # pmp0 decision
    await step((0, 0, 0, 0), mem_ready=0)  # memory candidate, still backpressured
    # Let the single read issue, then hold waiting and return one cycle later.
    await step((0, 0, 1, 0), mem_ready=1)
    pte = make_pte(ppn=0x12340, v=1, r=1)
    env.schedule_mem_response(0, (pte & MASK64), delay=2)
    await step((0, 0, 0, 1), mem_ready=1)
    await step((0, 0, 0, 1), mem_ready=1)
    await step((0, 0, 0, 0), mem_ready=0)

    # Reset cycle: slot state clears, but statistics retain old outputs and count reset-cycle event.
    reset_req = EntryRequest(vpn=0x400, s2xlate=0, source=1, ppn=0x4000)
    env.offer_entry(reset_req)
    reset_events = await env.reset(cycles=1)
    events.append((1, 0, 0, 0))  # entry handshake sampled on reset cycle
    snapshots.append(reset_events[0].snapshot)
    events.append((0, 0, 0, 0))  # release cycle, entry withdrawn
    snapshots.append(reset_events[1].snapshot)
    await step((0, 0, 0, 0), mem_ready=0)  # observes reset-cycle event after two stages

    # Phase B: three read slots waiting simultaneously exercises 3-bit waiting counter and 6-bit zero extension.
    req_a = EntryRequest(vpn=0x200, s2xlate=0, source=0, ppn=0x3000)
    req_b = EntryRequest(vpn=0x210, s2xlate=0, source=1, ppn=0x3100)
    req_c = EntryRequest(vpn=0x220, s2xlate=0, source=0, ppn=0x3200)
    await step((1, 0, 0, 0), offer=req_a, mem_ready=0, stop_after=True)
    await step((1, 0, 0, 0), offer=req_b, mem_ready=0, stop_after=True)
    await step((1, 0, 0, 0), offer=req_c, mem_ready=0, stop_after=True)
    await step((0, 0, 0, 0), mem_ready=0)  # third pmp decision -> all three state 4
    await step((0, 0, 1, 0), mem_ready=1)  # grant slot 1
    await step((0, 0, 1, 1), mem_ready=1)  # grant slot 2
    await step((0, 0, 1, 2), mem_ready=1)  # grant slot 0
    await step((0, 0, 0, 3), mem_ready=0)
    await step((0, 0, 0, 3), mem_ready=0)
    await step((0, 0, 0, 3), mem_ready=0)

    expected_perf = [events[index - 2] for index in range(2, len(events))]
    actual_perf = [
        (
            _val(snapshots[index], "io_perf_0_value"),
            _val(snapshots[index], "io_perf_1_value"),
            _val(snapshots[index], "io_perf_2_value"),
            _val(snapshots[index], "io_perf_3_value"),
        )
        for index in range(2, len(snapshots))
    ]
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
            "p3_max": 3,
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


@pytest.mark.scenario("S-FLUSH-CFG")
async def test_template_flush_cfg(uca_llptw_env, ut_check):
    """S-FLUSH-CFG (FC-FLUSH, CK-KILL).

    Legal stimulus: with in-flight slots change exactly one of
    ``io_csr_mbmc_BME``, ``io_csr_mbmc_CMODE``, ``io_csr_mPBMTE``,
    ``io_csr_hPBMTE`` or ``io_csr_hgatp_mode`` value (one at a time) without
    asserting any flush source; observe slot occupancy, target request valids
    and state.

    Independent expected/oracle: P-FLUSH flush expression and configuration
    pruning clauses. A single configuration change is not a flush: it causes
    no five-source OR masking or clearing, does not clear slots and does not
    mask mem/translation/bitmap requests; statistics are not pruned by enable;
    corresponding live functional effects are cross-referenced to the
    real-time read-routing scenario.

    Completion: for each single-setting change and the control, observe no
    cancel and no masking side effect, and record the cross reference to the
    real-time functional scenario.

    Planned matrix units: M-FLUSH-CFG.
    """
    env = uca_llptw_env
    config_keys = (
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
    cases = [
        ("io_csr_mbmc_BME", 1),
        ("io_csr_mbmc_CMODE", 1),
        ("io_csr_mPBMTE", 1),
        ("io_csr_hPBMTE", 1),
        ("io_csr_hgatp_mode", 8),
        (None, 0),
    ]
    jump_ptes = tuple(make_pte(ppn=0x3300 + i, v=1, r=1) for i in range(8))
    req_hptw = EntryRequest(vpn=0x1A0, s2xlate=3, source=0, ppn=0x2200)
    req_mem = EntryRequest(vpn=0x1B0, s2xlate=0, source=1, ppn=0x2400)
    req_bitmap = EntryRequest(
        vpn=0x1C5,
        s2xlate=0,
        source=1,
        ppn=0x2600,
        jmp_bitmap_check=1,
        ptes=jump_ptes,
        cfs=(0,) * 8,
        hitway=0x5,
    )

    for key, value in cases:
        await env.reset()
        for name in config_keys:
            env.config[name] = 0
        env.out_ready = 1
        env.hptw_ready = 0
        env.mem_ready = 0
        env.bitmap_ready = 0
        base_mem = len(env.mem_req_records)
        base_hptw = len(env.hptw_req_records)
        base_bitmap = len(env.bitmap_req_records)
        acc0 = await env.submit_entry(req_hptw, timeout_cycles=10)
        assert acc0["slot"] == 0
        acc1 = await env.submit_entry(req_mem, timeout_cycles=10)
        assert acc1["slot"] == 1
        await env.tick()  # pmp0 decision for slot 1 -> memory candidate
        acc2 = await env.submit_entry(req_bitmap, timeout_cycles=10)
        assert acc2["slot"] == 2
        if key is not None:
            env.config[key] = value
        env.mem_ready = 1
        env.hptw_ready = 1
        env.bitmap_ready = 1
        change_ev = await env.tick()
        post_ev = await env.tick()
        ut_check(
            "M-FLUSH-CFG",
            expected={
                "mem_req_valid": 1,
                "hptw_req_valid": 1,
                "bitmap_req_valid": 1,
                "mem_handshakes": 1,
                "hptw_handshakes": 1,
                "bitmap_handshakes": 1,
                "entry_ready": 1,
                "bitmap_resp_ready_after": 1,
                "setting_changed": 1 if key is not None else 0,
            },
            actual={
                "mem_req_valid": _val(change_ev.snapshot, "io_mem_req_valid"),
                "hptw_req_valid": _val(change_ev.snapshot, "io_hptw_req_valid"),
                "bitmap_req_valid": _val(
                    change_ev.snapshot, "io_bitmap_req_valid"
                ),
                "mem_handshakes": len(env.mem_req_records) - base_mem,
                "hptw_handshakes": len(env.hptw_req_records) - base_hptw,
                "bitmap_handshakes": len(env.bitmap_req_records) - base_bitmap,
                "entry_ready": _val(change_ev.snapshot, "io_in_ready"),
                "bitmap_resp_ready_after": _val(
                    post_ev.snapshot, "io_bitmap_resp_ready"
                ),
                "setting_changed": 1 if key is not None else 0,
            },
        )
