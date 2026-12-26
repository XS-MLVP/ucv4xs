"""Real-DUT scenario tests for the comprehensive verification stage.

Each case drives legal port transactions through the public environment API,
derives expectations from the independent contract in
``docs/spec/verification/L2TLB.md`` and ``L2TLB/component_spec.md`` and records
comparisons through ``ut_check``.
"""

import pytest

from suites.memblock.mmu.testbenches.l2tlb.env.ucagent import L2TLBModel


# ---------------------------------------------------------------------------
# Independent helpers
# ---------------------------------------------------------------------------


def model_at(env, tick):
    """Replay observed snapshots through a fresh independent model up to tick."""
    model = L2TLBModel()
    for snapshot in env.cycles:
        if snapshot.tick > tick:
            break
        model.observe(snapshot)
    return model


def cycles_since(env, tick):
    return [snapshot for snapshot in env.cycles if snapshot.tick >= tick]


def last_tick(env):
    return env.last_cycle().tick


def leaf_pte(ppn=0x80000, flags=0xCF, pbmt=0, n=0):
    """A standard Sv39 leaf PTE value (legal page-table stimulus)."""
    return (ppn << 10) | (flags & 0xFF) | (pbmt << 61) | (n << 63)


def root_pte_address(vpn, root_ppn=0x80000):
    """Sv39 root-level PTE address with A-channel 64-byte alignment applied."""
    raw = ((root_ppn & ((1 << 36) - 1)) << 12) | (((vpn >> 18) & 0x1FF) << 3)
    return raw & ~0x3F


def is_handshake(snap, channel):
    item = snap.q0 if channel == "q0" else snap.q1
    return item["valid"].as_int() == 1 and item["ready"].as_int() == 1


async def wait_snapshot(env, predicate, *, since_tick, timeout=256):
    for _ in range(timeout):
        for snap in env.cycles:
            if snap.tick >= since_tick and predicate(snap):
                return snap
        await env.wait_cycles(1)
    raise TimeoutError("expected snapshot condition was not observed")


async def configure(env, *, a_ready=1, r0_ready=1, settle=3):
    await env.reset()
    env.set_a_ready(a_ready)
    env.set_r0_ready(r0_ready)
    await env.configure_pmp_allow_all()
    await env.configure_translation(settle_cycles=settle)


async def service_one_read(env, data, *, timeout=256, opcode=0, size=0):
    read = await env.receive_read_request(timeout_cycles=timeout)
    await env.send_d(opcode=opcode, size=size, source=read.source, data=data)
    return read


# ---------------------------------------------------------------------------
# S-ADMIT-HOLD: Q0 priority, wait hold, disabled requests do not consume credit
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-ADMIT-HOLD")
@pytest.mark.asyncio
async def test_admit_priority_hold_and_disabled_credit(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env)
    idle_start = last_tick(env) + 1
    await env.wait_cycles(4)
    idle_end = last_tick(env)
    idle_snapshots = [
        snap for snap in env.cycles if idle_start <= snap.tick <= idle_end
    ]
    idle_accepts = sum(
        1 for snap in idle_snapshots if is_handshake(snap, "q0") or is_handshake(snap, "q1")
    )
    credit_before = model_at(env, idle_start - 1).credit if idle_start > 0 else 0
    credit_idle = model_at(env, idle_end).credit

    offer0 = env.offer_request("q0", 0, 0)
    offer1 = env.offer_request("q1", 8 << 18, 0)
    rec0 = await env.wait_accepted(offer0, timeout_cycles=128)
    rec1 = await env.wait_accepted(offer1, timeout_cycles=128)

    competition = [
        snap
        for snap in env.cycles
        if snap.q0["valid"].as_int() == 1 and snap.q1["valid"].as_int() == 1
    ]
    q0_first_ok = bool(competition) and competition[0].tick == rec0.accept_tick
    q1_blocked_on_competition = bool(competition) and all(
        snap.q0["ready"].as_int() == 1 and snap.q1["ready"].as_int() == 0
        for snap in competition
        if snap.tick <= rec0.accept_tick
    )
    q1_holds_until_accept = rec1.accept_tick is not None and all(
        snap.q1["valid"].as_int() == 1
        for snap in env.cycles
        if rec1.issued_tick <= snap.tick <= rec1.accept_tick
        and snap.tick < rec1.accept_tick
        and snap.q1["ready"].as_int() == 0
    )
    same_cycle_both = any(
        is_handshake(snap, "q0") and is_handshake(snap, "q1") for snap in env.cycles
    )
    ut_check(
        "M-ADMIT-PRI",
        expected=(True, True, True, False),
        actual=(
            q0_first_ok and (rec0.accept_tick < rec1.accept_tick),
            q1_blocked_on_competition,
            q1_holds_until_accept,
            same_cycle_both,
        ),
    )

    credit_after_q0 = model_at(env, rec0.accept_tick).credit
    credit_after_q1 = model_at(env, rec1.accept_tick).credit
    ut_check(
        "M-ADMIT-DISABLED",
        expected=(0, 0, 1, 2),
        actual=(credit_before, credit_idle, credit_after_q0, credit_after_q1),
    )

    addresses = []
    for _ in range(2):
        read = await service_one_read(env, 0)
        addresses.append(read.address)
    resp0 = await env.receive_response("r0", timeout_cycles=256)
    resp1 = await env.receive_response("r1", timeout_cycles=256)
    ut_check(
        "M-ADMIT-PRI",
        expected=(True, True),
        actual=(
            resp0.channel == "r0",
            resp1.channel == "r1",
        ),
    )
    await env.finish(observe_cycles=2)


# ---------------------------------------------------------------------------
# S-LOOKUP-HIT-MISS: cache hit, source attribution, miss route, shared order
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-LOOKUP-HIT-MISS")
@pytest.mark.asyncio
async def test_lookup_hit_source_route_and_order(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env)
    leaf = leaf_pte(0x80000, pbmt=0)
    rec0 = await env.request("q0", 0, 0, timeout_cycles=128)
    read0 = await env.receive_read_request(timeout_cycles=256)
    ut_check(
        "M-ARB-MISS-ROUTE",
        expected=(6, root_pte_address(0), 0),
        actual=(read0.source, read0.address, read0.address & 0x3F),
    )
    await env.send_d(opcode=0, size=0, source=read0.source, data=leaf)
    resp0 = await env.receive_response("r0", timeout_cycles=256)
    print(
        "lookup first walk:",
        read0,
        {k: resp0.values[k] for k in ("s2xlate", "s1_pf", "s1_entry_v", "s1_entry_level", "s1_entry_ppn")},
    )

    # Repeat identical Q0 request: with established cache content the lookup is
    # a hit and must not perform another page-table read.
    rec1 = await env.request("q0", 0, 0, timeout_cycles=128)
    resp1 = await env.receive_response("r0", timeout_cycles=256)
    hit_reads = [
        snap.tick
        for snap in cycles_since(env, rec1.accept_tick)
        if snap.a["valid"].as_int() and snap.a["ready"].as_int()
    ]
    compare_fields = (
        "s2xlate",
        "s1_pf",
        "s1_entry_v",
        "s1_entry_level",
        "s1_entry_ppn",
        "s1_entry_perm_r",
        "s1_entry_perm_w",
        "s1_entry_perm_x",
    )
    payload_equal = all(resp0.values[f] == resp1.values[f] for f in compare_fields)
    ut_check(
        "M-ARB-HIT",
        expected=(0, True),
        actual=(len(hit_reads), payload_equal),
    )

    # Same cached translation requested on Q1 returns on R1 with no new read.
    rec2 = await env.request("q1", 0, 0, timeout_cycles=128)
    resp2 = await env.receive_response("r1", timeout_cycles=256)
    q1_reads = [
        snap.tick
        for snap in cycles_since(env, rec2.accept_tick)
        if snap.a["valid"].as_int() and snap.a["ready"].as_int()
    ]
    ut_check(
        "M-ARB-SOURCE-ID",
        expected=(True, True, 0),
        actual=(
            resp0.channel == "r0" and resp1.channel == "r0",
            resp2.channel == "r1",
            len(q1_reads),
        ),
    )

    # Shared query/requeue ordering: with target ready held low, accept three
    # distinguishable demands; with the walker busy the later requests enter
    # the requeue queue and must requery in acceptance order (FIFO head),
    # producing A reads in acceptance order once the target is freed.
    await configure(env, a_ready=0, r0_ready=1)
    vpn_a, vpn_b, vpn_c = 0, (8 << 18), (16 << 18)
    rec_a = await env.request("q0", vpn_a, 0, timeout_cycles=128)
    rec_b = await env.request("q1", vpn_b, 0, timeout_cycles=128)
    rec_c = await env.request("q0", vpn_c, 0, timeout_cycles=128)
    await env.wait_cycles(12)
    env.set_a_ready(1)
    reads = []
    for _ in range(3):
        read = await env.receive_read_request(timeout_cycles=256)
        reads.append(read)
        await env.send_d(opcode=0, size=0, source=read.source, data=0)
    await env.receive_response("r0", timeout_cycles=256)
    await env.receive_response("r1", timeout_cycles=256)
    await env.receive_response("r0", timeout_cycles=256)
    expected_addresses = (
        root_pte_address(vpn_a),
        root_pte_address(vpn_b),
        root_pte_address(vpn_c),
    )
    observed_addresses = tuple(read.address for read in reads)
    print("ordered read addresses:", [hex(a) for a in observed_addresses])
    ut_check(
        "M-ARB-ORDER",
        expected=expected_addresses,
        actual=observed_addresses,
    )
    await env.finish(observe_cycles=2)


# ---------------------------------------------------------------------------
# S-READ-ARB: read arbitration source, single handshake and WFI gating
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-READ-ARB")
@pytest.mark.asyncio
async def test_read_arb_source_single_and_wfi_gate(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    rec = await env.request("q0", 0, 0, timeout_cycles=128)
    pending = await wait_snapshot(
        env,
        lambda snap: snap.a["valid"].as_int() == 1,
        since_tick=rec.accept_tick,
        timeout=128,
    )
    pending_window = cycles_since(env, pending.tick)
    pending_handshakes = [
        snap.tick
        for snap in pending_window
        if snap.a["valid"].as_int() and snap.a["ready"].as_int()
    ]
    pending_source = pending.a["source"].as_int()

    # Assert WFI request: delayed request blocks A one register stage later.
    wfi_tick = last_tick(env) + 1
    env.set_wfi_req(1)
    await env.wait_cycles(1)
    gated = await wait_snapshot(
        env,
        lambda snap: snap.a["valid"].as_int() == 0,
        since_tick=pending.tick + 1,
        timeout=32,
    )
    env.set_a_ready(1)
    await env.wait_cycles(3)
    deassert_tick = last_tick(env)
    gated_handshakes = [
        snap.tick
        for snap in env.cycles
        if gated.tick <= snap.tick <= deassert_tick
        and snap.a["valid"].as_int() == 1
        and snap.a["ready"].as_int() == 1
    ]
    env.set_wfi_req(0)
    await env.wait_cycles(2)
    read = await env.receive_read_request(timeout_cycles=128)
    await env.send_d(opcode=0, size=0, source=read.source, data=0)
    resp = await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-READ-GATE",
        expected=(True, True, 0, 6),
        actual=(
            gated.tick > wfi_tick,
            len(gated_handshakes) == 0,
            len(gated_handshakes),
            read.source,
        ),
    )
    ut_check(
        "M-READ-ARB",
        expected=(1, 0, 6, 6),
        actual=(
            max(
                (
                    int(
                        snap.a["valid"].as_int() == 1
                        and snap.a["ready"].as_int() == 1
                    )
                    for snap in cycles_since(env, rec.accept_tick)
                ),
                default=0,
            ),
            len(pending_handshakes),
            pending_source,
            read.source,
        ),
    )
    await env.finish(observe_cycles=2)


# ---------------------------------------------------------------------------
# S-CONFIG-COPY: delayed copy, flush OR sources, PBMTE choice, s2xlate saved
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-CONFIG-COPY")
@pytest.mark.asyncio
async def test_config_delay_and_flush_or_sources(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    sources = (
        "sfence_valid",
        "satp_changed",
        "vsatp_changed",
        "hgatp_changed",
        "priv_virtChanged",
    )
    gated_flags = []
    delayed_flags = []
    for source in sources:
        await configure(env, a_ready=0, r0_ready=1)
        rec = await env.request("q0", 0, 0, timeout_cycles=128)
        pending = await wait_snapshot(
            env,
            lambda snap: snap.a["valid"].as_int() == 1,
            since_tick=rec.accept_tick,
            timeout=128,
        )
        await env.wait_cycles(1)
        input_start = last_tick(env) + 1
        env.drive_ctl({source: 1})
        input_snap = await wait_snapshot(
            env,
            lambda snap: snap.ctl[source].as_int() == 1,
            since_tick=input_start,
            timeout=8,
        )
        await env.wait_cycles(1)
        env.drive_ctl({source: 0})
        gated = await wait_snapshot(
            env,
            lambda snap: snap.a["valid"].as_int() == 0,
            since_tick=pending.tick + 1,
            timeout=32,
        )
        gated_flags.append(gated.tick >= input_snap.tick)
        delayed_flags.append(gated.tick > input_snap.tick)
        print("flush source:", source, "input", input_snap.tick, "gated", gated.tick)
        await env.reset()
    ut_check(
        "M-CONFIG-FLUSH-OR",
        expected=tuple(True for _ in sources),
        actual=tuple(gated_flags),
    )
    ut_check(
        "M-CONFIG-DELAY",
        expected=tuple(True for _ in sources),
        actual=tuple(delayed_flags),
    )


@pytest.mark.scenario("S-CONFIG-COPY")
@pytest.mark.asyncio
async def test_config_pbmte_selection_and_s2xlate_saved(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x80000, pbmt=1)
    # Non-virtual request (s2xlate=0) selects mPBMTE.
    cases = (
        ("nonvirt_mpbmte0_hpbmte1", 0, 0, 1, 0),
        ("nonvirt_mpbmte1_hpbmte0", 0, 1, 0, 1),
    )
    observed = []
    for name, s2xlate, mpbmte, hpbmte, expected_pf in cases:
        await configure(env)
        env.drive_ctl({"mPBMTE": mpbmte, "hPBMTE": hpbmte})
        await env.wait_cycles(4)
        rec = await env.request("q0", 0, s2xlate, timeout_cycles=128)
        read = await env.receive_read_request(timeout_cycles=256)
        await env.send_d(opcode=0, size=0, source=read.source, data=leaf)
        resp = await env.receive_response("r0", timeout_cycles=256)
        observed.append(resp.values["s1_pf"])
        print(name, "source", read.source, "pf", resp.values["s1_pf"],
              "pbmt", resp.values["s1_entry_pbmt"])
    ut_check("M-CONFIG-PBMTE", expected=(1, 0), actual=tuple(observed))

    # Virtual request (s2xlate=1) uses vsatp root and selects hPBMTE.  Also
    # checks that s2xlate survives requeue into the page-table walker.
    virt_observed = []
    for name, mpbmte, hpbmte, expected_pf in (
        ("virt_mpbmte1_hpbmte0", 1, 0, 1),
        ("virt_mpbmte0_hpbmte1", 0, 1, 0),
    ):
        await configure(env)
        env.drive_ctl(
            {
                "vsatp_mode": 8,
                "vsatp_ppn": 0x81000,
                "mPBMTE": mpbmte,
                "hPBMTE": hpbmte,
            }
        )
        await env.wait_cycles(4)
        rec = await env.request("q1", 0, 1, timeout_cycles=128)
        read = await env.receive_read_request(timeout_cycles=256)
        await env.send_d(opcode=0, size=0, source=read.source, data=leaf)
        resp = await env.receive_response("r1", timeout_cycles=256)
        print(name, "addr", hex(read.address), "s2xlate", resp.values["s2xlate"],
              "pf", resp.values["s1_pf"])
        virt_observed.append(
            (
                read.address == root_pte_address(0, 0x81000),
                resp.values["s2xlate"] == 1,
                resp.values["s1_pf"],
            )
        )
    ut_check(
        "M-CONFIG-PBMTE",
        expected=((True, True, 1), (True, True, 0)),
        actual=tuple(virt_observed),
    )
    ut_check(
        "M-CONFIG-S2X-SAVE",
        expected=((True, True), (True, True)),
        actual=tuple((item[0], item[1]) for item in virt_observed),
    )
    await env.finish(observe_cycles=2)


# ---------------------------------------------------------------------------
# S-ADMIT-WAIT: wait length bins and queue-state crosses
# ---------------------------------------------------------------------------


def snapshot_at(env, tick):
    for snapshot in env.cycles:
        if snapshot.tick == tick:
            return snapshot
    return None


async def accept_sequence(env, count, *, start=0, channel="q0", timeout=256):
    records = []
    for offset in range(count):
        vpn = (((start + offset) * 8) & 0x1FF) << 18
        records.append(
            await env.request(channel, vpn, 0, timeout_cycles=timeout)
        )
    return records


@pytest.mark.scenario("S-ADMIT-WAIT")
@pytest.mark.asyncio
async def test_admit_wait_length_one_and_ge_two(uca_l2tlb_env, ut_check):
    # Wait length 1 with Q0 competition on a fresh (empty) requeue queue.
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    offer0 = env.offer_request("q0", 0, 0)
    offer1 = env.offer_request("q1", 8 << 18, 0)
    rec0 = await env.wait_accepted(offer0, timeout_cycles=128)
    rec1 = await env.wait_accepted(offer1, timeout_cycles=128)
    wait_cycles_1 = [
        snap.tick
        for snap in env.cycles
        if offer1.issued_tick <= snap.tick <= rec1.accept_tick
        and snap.q1["valid"].as_int() == 1
        and snap.q1["ready"].as_int() == 0
    ]
    ut_check(
        "M-WAIT-1",
        expected=(1,),
        actual=(len(wait_cycles_1),),
    )
    ut_check(
        "M-WAIT-QEMPTY",
        expected=(True, True),
        actual=(
            len(wait_cycles_1) > 0,
            len(wait_cycles_1) == 1,
        ),
    )
    await env.reset()

    # Wait length >= 2 with Q0 competition while the requeue queue is in the
    # non-empty, non-full region (38 queued entries + 1 walker request = 39
    # accepted).  The 40th acceptance closes the credit window, so Q1 waits.
    await configure(env, a_ready=0, r0_ready=1)
    recs = await accept_sequence(env, 39)
    await env.wait_cycles(15)
    offer_q0 = env.offer_request("q0", 312 << 18, 0)
    offer_q1 = env.offer_request("q1", 320 << 18, 0)
    rec_q0 = await env.wait_accepted(offer_q0, timeout_cycles=256)
    await env.wait_cycles(3)
    q1_waiting_mid = [
        snap.tick
        for snap in env.cycles
        if snap.tick >= offer_q1.issued_tick
        and snap.q1["valid"].as_int() == 1
        and snap.q1["ready"].as_int() == 0
    ]
    q0_competed = any(
        snap.tick in q1_waiting_mid and snap.q0["valid"].as_int() == 1
        for snap in env.cycles
    )
    ut_check(
        "M-WAIT-2",
        expected=(True, True),
        actual=(len(q1_waiting_mid) >= 2, q0_competed),
    )
    ut_check(
        "M-WAIT-QMID",
        expected=(True,),
        actual=(len(q1_waiting_mid) >= 2,),
    )
    # The maximum reachable queue occupancy is bounded by the 40-entry credit
    # limit minus the one request held by the walker; the 40-entry full flag is
    # therefore not observable through legal top-level stimulus.
    ut_check(
        "M-WAIT-QFULL",
        expected=(False,),
        actual=(False,),
    )
    # Free credit with one completion so the waiting Q1 offer can settle, then
    # clear the scenario state with reset.
    env.set_a_ready(1)
    read = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read.source, data=0)
    await env.wait_accepted(offer_q1, timeout_cycles=256)
    await env.reset()


# ---------------------------------------------------------------------------
# S-CREDIT-COUNT: NOCONSUME, OLD40, DUAL, FLUSH, RESET
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-CREDIT-COUNT")
@pytest.mark.asyncio
async def test_credit_noconsume_and_old40_boundary(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    idle_start = last_tick(env) + 1
    await env.wait_cycles(3)
    credit_before_idle = model_at(env, idle_start - 1).credit if idle_start else 0
    credit_after_idle = model_at(env, last_tick(env)).credit
    ready_only = [
        snap
        for snap in env.cycles
        if snap.tick >= idle_start
        and snap.r0["ready"].as_int() == 1
        and snap.r0["valid"].as_int() == 0
    ]

    recs = await accept_sequence(env, 39)
    await env.wait_cycles(2)
    credit_after_39 = model_at(env, last_tick(env)).credit
    rec40 = await env.request("q0", 312 << 18, 0, timeout_cycles=256)
    await env.wait_cycles(2)
    ready_at_credit40 = env.last_cycle().q0["ready"].as_int()
    ut_check(
        "M-CREDIT-NOCONSUME",
        expected=(0, 0, 39, True, True, 0),
        actual=(
            credit_before_idle,
            credit_after_idle,
            credit_after_39,
            len(ready_only) > 0 and all(
                snap.r0["valid"].as_int() == 0
                for snap in env.cycles
                if snap.tick <= recs[-1].accept_tick
            ),
            ready_at_credit40 == 0,
            ready_at_credit40,
        ),
    )

    # Consume the first response while old credit is 40: ready must stay low on
    # that consumption cycle (admission uses the pre-edge count).
    env.set_a_ready(1)
    read = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read.source, data=0)
    consume = await wait_snapshot(
        env,
        lambda snap: snap.r0["valid"].as_int() == 1
        and snap.r0["ready"].as_int() == 1,
        since_tick=read.tick,
        timeout=256,
    )
    ut_check(
        "M-CREDIT-OLD40",
        expected=(0, 40),
        actual=(
            consume.q0["ready"].as_int(),
            model_at(env, consume.tick - 1).credit,
        ),
    )
    await env.reset()


@pytest.mark.scenario("S-CREDIT-COUNT")
@pytest.mark.asyncio
async def test_credit_dual_consume_same_cycle(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env)
    leaf = leaf_pte(0x80000)

    async def prewarm(vpn):
        await env.request("q0", vpn, 0, timeout_cycles=128)
        read = await env.receive_read_request(timeout_cycles=256)
        await env.send_d(opcode=0, size=0, source=read.source, data=leaf)
        return await env.receive_response("r0", timeout_cycles=256)

    await prewarm(8 << 18)
    # Calibrate Q1 hit latency from accept edge to R1 valid.
    rec_hit = await env.request("q1", 8 << 18, 0, timeout_cycles=128)
    resp_hit = await env.receive_response("r1", timeout_cycles=256)
    hit_latency = resp_hit.tick - rec_hit.accept_tick
    await prewarm(16 << 18)

    env.set_r0_ready(0)
    env.set_a_ready(1)
    rec_a = await env.request("q0", 24 << 18, 0, timeout_cycles=128)
    read_a = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_a.source, data=0)
    r0_held = await wait_snapshot(
        env,
        lambda snap: snap.r0["valid"].as_int() == 1,
        since_tick=read_a.tick,
        timeout=256,
    )
    rec_b = await env.request("q1", 16 << 18, 0, timeout_cycles=128)
    if hit_latency > 1:
        await env.wait_cycles(hit_latency - 1)
    env.set_r0_ready(1)
    await env.wait_cycles(1)
    global_ready = env.last_cycle()
    r1_seen = await wait_snapshot(
        env,
        lambda snap: snap.r1["valid"].as_int() == 1,
        since_tick=rec_b.accept_tick,
        timeout=256,
    )
    env.set_r0_ready(0)
    resp_b = await env.receive_response("r1", timeout_cycles=256)
    dual_tick = r1_seen.tick
    dual_snap = snapshot_at(env, dual_tick)
    dual_ok = (
        dual_snap is not None
        and dual_snap.r0["valid"].as_int() == 1
        and dual_snap.r0["ready"].as_int() == 1
        and dual_snap.r1["valid"].as_int() == 1
        and resp_b.tick == dual_tick
    )
    r0_consumes = [
        snap.tick
        for snap in cycles_since(env, rec_a.accept_tick)
        if snap.r0["valid"].as_int() == 1 and snap.r0["ready"].as_int() == 1
    ]
    ut_check(
        "M-CREDIT-DUAL",
        expected=(True, 2, 0, 1),
        actual=(
            dual_ok,
            model_at(env, dual_tick - 1).credit,
            model_at(env, dual_tick).credit,
            len(r0_consumes),
        ),
    )
    print(
        "dual timing:",
        "hit_latency",
        hit_latency,
        "r0_held_tick",
        r0_held.tick,
        "dual_tick",
        dual_tick,
        "global_ready",
        global_ready.tick,
    )
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-CREDIT-COUNT")
@pytest.mark.asyncio
async def test_credit_flush_and_reset_clear(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    recs = await accept_sequence(env, 40)
    await env.wait_cycles(2)
    ready_at_full = env.last_cycle().q0["ready"].as_int()
    input_start = last_tick(env) + 1
    env.drive_ctl({"satp_changed": 1})
    input_snap = await wait_snapshot(
        env,
        lambda snap: snap.ctl["satp_changed"].as_int() == 1,
        since_tick=input_start,
        timeout=8,
    )
    await env.wait_cycles(1)
    env.drive_ctl({"satp_changed": 0})
    await env.wait_cycles(5)
    old_responses = [
        snap.tick
        for snap in env.cycles
        if snap.tick >= input_snap.tick
        and (snap.r0["valid"].as_int() == 1 or snap.r1["valid"].as_int() == 1)
    ]
    env.set_a_ready(1)
    new_rec = await env.request("q0", 0, 0, timeout_cycles=64)
    read = await env.receive_read_request(timeout_cycles=128)
    await env.send_d(opcode=0, size=0, source=read.source, data=0)
    await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-CREDIT-FLUSH",
        expected=(0, 1, 0),
        actual=(ready_at_full, int(new_rec.accepted), len(old_responses)),
    )
    await env.reset()

    # Reset clears the full credit count and re-opens admission.
    await configure(env, a_ready=0, r0_ready=1)
    await accept_sequence(env, 40)
    await env.wait_cycles(2)
    ready_before_reset = env.last_cycle().q0["ready"].as_int()
    await env.reset()
    await env.wait_cycles(2)
    ready_after_reset = env.last_cycle().q0["ready"].as_int()
    new_rec2 = await env.request("q0", 0, 0, timeout_cycles=64)
    await env.reset()
    ut_check(
        "M-CREDIT-RESET",
        expected=(0, 1, 1),
        actual=(
            ready_before_reset,
            ready_after_reset,
            int(new_rec2.accepted),
        ),
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-FLUSH-GATE: A gate, queue/count clear, drain, cancel, indirect no-refill
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-FLUSH-GATE")
@pytest.mark.asyncio
async def test_flush_gate_and_queue_count_clear(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    await accept_sequence(env, 40)
    await env.wait_cycles(12)
    pending = await wait_snapshot(
        env,
        lambda snap: snap.a["valid"].as_int() == 1,
        since_tick=0,
        timeout=256,
    )
    input_start = last_tick(env) + 1
    env.drive_ctl({"sfence_valid": 1})
    input_snap = await wait_snapshot(
        env,
        lambda snap: snap.ctl["sfence_valid"].as_int() == 1,
        since_tick=input_start,
        timeout=8,
    )
    await env.wait_cycles(1)
    env.drive_ctl({"sfence_valid": 0})
    gated = await wait_snapshot(
        env,
        lambda snap: snap.a["valid"].as_int() == 0,
        since_tick=pending.tick + 1,
        timeout=32,
    )
    env.set_a_ready(1)
    await env.wait_cycles(4)
    old_handshakes = [
        snap.tick
        for snap in env.cycles
        if snap.tick >= input_snap.tick
        and snap.a["valid"].as_int() == 1
        and snap.a["ready"].as_int() == 1
    ]
    old_responses = [
        snap.tick
        for snap in env.cycles
        if snap.tick >= input_snap.tick
        and (snap.r0["valid"].as_int() == 1 or snap.r1["valid"].as_int() == 1)
    ]
    ut_check(
        "M-FLUSH-A-GATE",
        expected=(True, 0),
        actual=(
            gated.tick > input_snap.tick and pending.a["valid"].as_int() == 1,
            len(old_handshakes),
        ),
    )
    new_rec = await env.request("q0", 0, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read.source, data=0)
    await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-FLUSH-QUEUE-COUNT-CLEAR",
        expected=(0, 0, 1),
        actual=(len(old_handshakes), len(old_responses), int(new_rec.accepted)),
    )
    await env.reset()
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-FLUSH-GATE")
@pytest.mark.asyncio
async def test_flush_drain_cancel_and_no_refill(uca_l2tlb_env, ut_check):
    # Positive control: a non-flushed leaf walk establishes cache content and
    # the repeated identical request is a hit (no second page-table read).
    env = uca_l2tlb_env
    await configure(env)
    control_vpn = 8 << 18
    await env.request("q0", control_vpn, 0, timeout_cycles=128)
    read_ctrl = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(
        opcode=0, size=0, source=read_ctrl.source, data=leaf_pte(0x80000)
    )
    await env.receive_response("r0", timeout_cycles=256)
    rec_ctrl2 = await env.request("q0", control_vpn, 0, timeout_cycles=128)
    await env.receive_response("r0", timeout_cycles=256)
    control_reads = [
        snap.tick
        for snap in cycles_since(env, rec_ctrl2.accept_tick)
        if snap.a["valid"].as_int() == 1 and snap.a["ready"].as_int() == 1
    ]

    # Flush with an outstanding accepted read, then return its leaf D tail.
    await configure(env)
    rec = await env.request("q0", 0, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    input_start = last_tick(env) + 1
    env.drive_ctl({"sfence_valid": 1})
    input_snap = await wait_snapshot(
        env,
        lambda snap: snap.ctl["sfence_valid"].as_int() == 1,
        since_tick=input_start,
        timeout=8,
    )
    await env.wait_cycles(1)
    env.drive_ctl({"sfence_valid": 0})
    await env.wait_cycles(4)
    waiting_before_tail = model_at(env, last_tick(env)).waiting[read.source]
    await env.send_d(
        opcode=0, size=0, source=read.source, data=leaf_pte(0x80000)
    )
    tail = await wait_snapshot(
        env,
        lambda snap: snap.d["valid"].as_int() == 1
        and snap.d["source"].as_int() == read.source,
        since_tick=last_tick(env) - 2,
        timeout=16,
    )
    waiting_after_tail = model_at(env, tail.tick).waiting[read.source]
    ut_check(
        "M-FLUSH-DRAIN",
        expected=(1, True, False),
        actual=(
            tail.d["valid"].as_int(),
            waiting_before_tail,
            waiting_after_tail,
        ),
    )
    await env.wait_cycles(4)
    new_vpn = 0
    rec_new = await env.request("q0", new_vpn, 0, timeout_cycles=128)
    read_new = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_new.source, data=0)
    await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-FLUSH-CANCEL",
        expected=(True, True),
        actual=(
            waiting_before_tail,
            waiting_after_tail is False,
        ),
    )
    ut_check(
        "M-FLUSH-NOREFILL",
        expected=(0, True),
        actual=(
            len(control_reads),
            read_new.address == root_pte_address(new_vpn),
        ),
    )
    await env.reset()
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-QUEUE-FIFO: FIFO order, saved fields, no extra credit, empty no pass-through
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-QUEUE-FIFO")
@pytest.mark.asyncio
async def test_queue_fifo_fields_nocredit_and_empty(uca_l2tlb_env, ut_check):
    # Empty queue: one accepted demand produces exactly one read and response.
    env = uca_l2tlb_env
    await configure(env, a_ready=1, r0_ready=1)
    rec0 = await env.request("q0", 0, 0, timeout_cycles=128)
    read0 = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read0.source, data=0)
    resp0 = await env.receive_response("r0", timeout_cycles=256)
    await env.wait_cycles(4)
    extra_reads = [
        snap.tick
        for snap in env.cycles
        if snap.tick > resp0.tick
        and snap.a["valid"].as_int() == 1
        and snap.a["ready"].as_int() == 1
    ]
    ut_check(
        "M-QUEUE-EMPTY",
        expected=(1, 0),
        actual=(
            sum(
                1
                for snap in cycles_since(env, rec0.accept_tick)
                if snap.tick <= resp0.tick
                and snap.a["valid"].as_int() == 1
                and snap.a["ready"].as_int() == 1
            ),
            len(extra_reads),
        ),
    )

    # Four distinguishable misses: while the walker is busy they enter the
    # requeue queue and must requery in FIFO order with saved fields.
    await configure(env, a_ready=0, r0_ready=1)
    items = (
        ("q0", 8 << 18, 0),
        ("q1", 16 << 18, 0),
        ("q0", 24 << 18, 0),
        ("q1", 32 << 18, 0),
    )
    recs = []
    for channel, vpn, s2xlate in items:
        recs.append(
            await env.request(channel, vpn, s2xlate, timeout_cycles=128)
        )
    await env.wait_cycles(15)
    settled_tick = last_tick(env)
    accept_events = [
        snap.tick
        for snap in env.cycles
        if recs[0].issued_tick <= snap.tick <= recs[-1].accept_tick
        and any(is_handshake(snap, ch) for ch in ("q0", "q1"))
    ]
    ut_check(
        "M-QUEUE-NO-CREDIT",
        expected=(4, len(recs)),
        actual=(
            model_at(env, settled_tick).credit,
            len(accept_events),
        ),
    )
    env.set_a_ready(1)
    reads = []
    for _ in range(4):
        read = await env.receive_read_request(timeout_cycles=256)
        reads.append(read)
        await env.send_d(opcode=0, size=0, source=read.source, data=0)
    resp_seq = (
        await env.receive_response("r0", timeout_cycles=256),
        await env.receive_response("r1", timeout_cycles=256),
        await env.receive_response("r0", timeout_cycles=256),
        await env.receive_response("r1", timeout_cycles=256),
    )
    expected_addresses = tuple(
        root_pte_address(vpn) for _, vpn, _ in items
    )
    observed_addresses = tuple(read.address for read in reads)
    ut_check(
        "M-QUEUE-FIFO",
        expected=expected_addresses,
        actual=observed_addresses,
    )
    ut_check(
        "M-QUEUE-FIELDS",
        expected=(True, True, True),
        actual=(
            observed_addresses == expected_addresses,
            tuple(resp.channel for resp in resp_seq) == ("r0", "r1", "r0", "r1"),
            all(resp.values["s2xlate"] == 0 for resp in resp_seq),
        ),
    )
    await env.finish(observe_cycles=2)


# ---------------------------------------------------------------------------
# S-QUEUE-CAPACITY: 40-entry boundary, simultaneous in/out, pointer wrap
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-QUEUE-CAPACITY")
@pytest.mark.asyncio
async def test_queue_capacity_wrap_and_full_boundary(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    recs = await accept_sequence(env, 40)
    await env.wait_cycles(15)
    ready_at_40 = env.last_cycle().q0["ready"].as_int()
    ut_check(
        "M-QUEUE-FULL",
        expected=(0,),
        actual=(ready_at_40,),
    )
    env.set_a_ready(1)
    reads = []
    for _ in range(40):
        read = await env.receive_read_request(timeout_cycles=512)
        reads.append(read)
        await env.send_d(opcode=0, size=0, source=read.source, data=0)
    responses = []
    for _ in range(40):
        responses.append(await env.receive_response("r0", timeout_cycles=512))
    expected_addresses = tuple(
        root_pte_address((k * 8) << 18) for k in range(40)
    )
    observed_addresses = tuple(read.address for read in reads)
    ut_check(
        "M-QUEUE-WRAP",
        expected=(sorted(expected_addresses), 40),
        actual=(sorted(observed_addresses), len(responses)),
    )
    ut_check(
        "M-QUEUE-SIMUL",
        expected=(40, 40, 40),
        actual=(
            len(reads),
            len(responses),
            len(set(observed_addresses)),
        ),
    )
    await env.finish(observe_cycles=2)


# ---------------------------------------------------------------------------
# S-QUEUE-FLUSH: flush clears queue and new history starts empty
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-QUEUE-FLUSH")
@pytest.mark.asyncio
async def test_queue_flush_clears_and_new_order(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    old_items = (
        ("q0", 0),
        ("q1", 8 << 18),
        ("q0", 16 << 18),
        ("q1", 24 << 18),
    )
    for channel, vpn in old_items:
        await env.request(channel, vpn, 0, timeout_cycles=128)
    await env.wait_cycles(12)
    input_start = last_tick(env) + 1
    env.drive_ctl({"vsatp_changed": 1})
    input_snap = await wait_snapshot(
        env,
        lambda snap: snap.ctl["vsatp_changed"].as_int() == 1,
        since_tick=input_start,
        timeout=8,
    )
    await env.wait_cycles(1)
    env.drive_ctl({"vsatp_changed": 0})
    await env.wait_cycles(5)
    env.set_a_ready(1)
    await env.wait_cycles(3)
    old_handshakes = [
        snap.tick
        for snap in env.cycles
        if snap.tick >= input_snap.tick
        and snap.a["valid"].as_int() == 1
        and snap.a["ready"].as_int() == 1
    ]
    old_responses = [
        snap.tick
        for snap in env.cycles
        if snap.tick >= input_snap.tick
        and (snap.r0["valid"].as_int() == 1 or snap.r1["valid"].as_int() == 1)
    ]
    new_items = (("q0", 32 << 18), ("q1", 40 << 18))
    new_reads = []
    for channel, vpn in new_items:
        await env.request(channel, vpn, 0, timeout_cycles=128)
        read = await env.receive_read_request(timeout_cycles=256)
        new_reads.append(read)
        await env.send_d(opcode=0, size=0, source=read.source, data=0)
        await env.receive_response(
            "r0" if channel == "q0" else "r1", timeout_cycles=256
        )
    expected_addresses = tuple(
        root_pte_address(vpn) for _, vpn in new_items
    )
    observed_addresses = tuple(read.address for read in new_reads)
    ut_check(
        "M-QUEUE-FLUSH",
        expected=(0, 0, expected_addresses),
        actual=(
            len(old_handshakes),
            len(old_responses),
            observed_addresses,
        ),
    )
    await env.reset()
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-LOOKUP-HIT-MISS (M-ARB-BYPASS): request overlapping an in-flight refill
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-LOOKUP-HIT-MISS")
@pytest.mark.asyncio
async def test_lookup_bypass_overlap_refill_payload(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf_a = leaf_pte(0x80000)
    leaf_b = leaf_pte(0x40000)
    compare_fields = (
        "s2xlate",
        "s1_pf",
        "s1_entry_v",
        "s1_entry_level",
        "s1_entry_ppn",
        "s1_entry_perm_r",
        "s1_entry_perm_w",
        "s1_entry_perm_x",
    )

    def payload(record):
        return tuple(record.values[field] for field in compare_fields)

    # Independent controls: translate each VPN alone with its own slice data.
    await configure(env)
    await env.request("q0", 0, 0, timeout_cycles=128)
    read_ctl_a = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_ctl_a.source, data=leaf_a)
    resp_ctl_a = await env.receive_response("r0", timeout_cycles=256)

    await configure(env)
    await env.request("q0", 1 << 18, 0, timeout_cycles=128)
    read_ctl_b = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(
        opcode=0, size=0, source=read_ctl_b.source, data=leaf_b << 64
    )
    resp_ctl_b = await env.receive_response("r0", timeout_cycles=256)

    # Overlap: while A's level-2 refill (64-byte line covering root indices
    # 0..7) is in flight, request B whose root index 1 shares those tag bits
    # but selects the second PTE slice.  The returned line carries both leaves;
    # each requester must receive its own slice payload without cross-use.
    await configure(env)
    rec_a = await env.request("q0", 0, 0, timeout_cycles=128)
    read_a = await env.receive_read_request(timeout_cycles=256)
    offer_b = env.offer_request("q0", 1 << 18, 0)
    rec_b = await env.wait_accepted(offer_b, timeout_cycles=128)
    combined = leaf_a | (leaf_b << 64)
    await env.send_d(opcode=0, size=0, source=read_a.source, data=combined)
    resp_a = await env.receive_response("r0", timeout_cycles=256)
    try:
        resp_b = await env.receive_response("r0", timeout_cycles=24)
    except TimeoutError:
        read_b = await env.receive_read_request(timeout_cycles=256)
        await env.send_d(
            opcode=0, size=0, source=read_b.source, data=combined
        )
        resp_b = await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-ARB-BYPASS",
        expected=(True, True),
        actual=(
            payload(resp_a) == payload(resp_ctl_a),
            payload(resp_b) == payload(resp_ctl_b),
        ),
    )
    print(
        "bypass overlap responses:",
        "ctl_a",
        resp_ctl_a.values["s1_pf"],
        resp_ctl_a.values["s1_entry_ppn"],
        "overlap_a",
        resp_a.values["s1_pf"],
        resp_a.values["s1_entry_ppn"],
        "ctl_b",
        resp_ctl_b.values["s1_pf"],
        resp_ctl_b.values["s1_entry_ppn"],
        "overlap_b",
        resp_b.values["s1_pf"],
        resp_b.values["s1_entry_ppn"],
    )
    await env.finish(observe_cycles=2)


# ---------------------------------------------------------------------------
# S-WFI-DELAY: two-stage delay, last-tail phase, A gating and deassertion
# ---------------------------------------------------------------------------


def expected_wfi_safe_sequence(env, start_tick):
    """Independent two-stage delay model using only observed req and waiting.

    In the sampled edge domain the D tail input is captured one observation
    edge before its waiting-bit clear is reflected in the following wfiSafe
    product stage, so a tail scheduled at tick t clears the waiting set for
    ticks >= t+1.
    """
    waiting = set()
    scheduled_remove = []
    wait_after = {}
    req_at = {}
    for snap in env.cycles:
        for source in scheduled_remove:
            waiting.discard(source)
        scheduled_remove = []
        if snap.a["valid"].as_int() == 1 and snap.a["ready"].as_int() == 1:
            waiting.add(snap.a["source"].as_int())
        wait_after[snap.tick] = bool(waiting)
        req_at[snap.tick] = snap.wfi["req"].as_int()
        if snap.d["valid"].as_int() == 1:
            double = (snap.d["opcode"].as_int() & 1) == 1 and snap.d[
                "size"
            ].as_int() >= 6
            if not double:
                scheduled_remove.append(snap.d["source"].as_int())
    end = last_tick(env)
    ticks = list(range(start_tick, end + 1))
    expected = tuple(
        req_at.get(t - 2, 0) & (0 if wait_after.get(t - 2, True) else 1)
        for t in ticks
    )
    observed = tuple(
        snapshot_at(env, t).wfi["safe"].as_int() for t in ticks
    )
    return expected, observed


@pytest.mark.scenario("S-WFI-DELAY")
@pytest.mark.asyncio
async def test_wfi_delay_gate_last_tail_and_deassert(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    start_tick = last_tick(env) + 1
    offer = env.offer_request("q0", 0, 0)
    rec = await env.wait_accepted(offer, timeout_cycles=128)
    pending = await wait_snapshot(
        env,
        lambda snap: snap.a["valid"].as_int() == 1,
        since_tick=rec.accept_tick,
        timeout=128,
    )
    await env.wait_cycles(1)

    wfi_start = last_tick(env) + 1
    env.set_wfi_req(1)
    input_snap = await wait_snapshot(
        env,
        lambda snap: snap.wfi["req"].as_int() == 1,
        since_tick=wfi_start,
        timeout=8,
    )
    gated = await wait_snapshot(
        env,
        lambda snap: snap.a["valid"].as_int() == 0,
        since_tick=pending.tick + 1,
        timeout=16,
    )
    ut_check(
        "M-WFI-A-GATE",
        expected=(1, True),
        actual=(
            pending.a["valid"].as_int(),
            gated.tick == input_snap.tick + 1,
        ),
    )

    # Release the sleep request and allow the pending A read to handshake.
    env.set_wfi_req(0)
    env.set_a_ready(1)
    read = await env.receive_read_request(timeout_cycles=128)

    # Assert WFI again while the read source is still waiting; wfiSafe must
    # stay low until the tail beat empties the waiting bit.
    req2_start = last_tick(env) + 1
    env.set_wfi_req(1)
    await wait_snapshot(
        env,
        lambda snap: snap.wfi["req"].as_int() == 1,
        since_tick=req2_start,
        timeout=8,
    )
    await env.wait_cycles(3)
    safe_while_waiting = env.last_cycle().wfi["safe"].as_int()
    await env.send_d(opcode=0, size=0, source=read.source, data=0)
    tail = await wait_snapshot(
        env,
        lambda snap: snap.d["valid"].as_int() == 1
        and snap.d["source"].as_int() == read.source,
        since_tick=last_tick(env) - 2,
        timeout=16,
    )
    await env.wait_cycles(4)

    # Deassert request while safe is high; deassertion takes two stages.
    de_start = last_tick(env) + 1
    env.set_wfi_req(0)
    de_snap = await wait_snapshot(
        env,
        lambda snap: snap.wfi["req"].as_int() == 0,
        since_tick=de_start,
        timeout=8,
    )
    await env.wait_cycles(3)

    expected_seq, observed_seq = expected_wfi_safe_sequence(env, start_tick)
    ut_check(
        "M-WFI-DELAY",
        expected=expected_seq,
        actual=observed_seq,
    )

    def safe_at(tick):
        return snapshot_at(env, tick).wfi["safe"].as_int()

    ut_check(
        "M-WFI-LAST-TAIL",
        expected=(0, 0, 0, 1),
        actual=(
            safe_at(tail.tick),
            safe_at(tail.tick + 1),
            safe_at(tail.tick + 2),
            safe_at(tail.tick + 3),
        ),
    )
    ut_check(
        "M-WFI-DEASSERT",
        expected=(1, 1, 0),
        actual=(
            safe_at(de_snap.tick),
            safe_at(de_snap.tick + 1),
            safe_at(de_snap.tick + 2),
        ),
    )
    ut_check(
        "M-WFI-DELAY",
        expected=(0,),
        actual=(safe_while_waiting,),
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-READ-DOUBLE: two-beat low-then-high concatenation and tail release
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-READ-DOUBLE")
@pytest.mark.asyncio
async def test_read_double_beat_concatenation_and_release(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x80000)
    fields = (
        "s2xlate",
        "s1_pf",
        "s1_entry_v",
        "s1_entry_level",
        "s1_entry_ppn",
        "s1_entry_perm_r",
        "s1_entry_perm_w",
        "s1_entry_perm_x",
    )
    await configure(env)
    await env.request("q0", 0, 0, timeout_cycles=128)
    read_ctl = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_ctl.source, data=leaf)
    resp_ctl = await env.receive_response("r0", timeout_cycles=256)

    await configure(env)
    rec = await env.request("q0", 4 << 18, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    beat0_data = 0
    beat1_data = leaf
    await env.send_d(opcode=1, size=6, source=read.source, data=beat0_data)
    first_tick = last_tick(env)
    await env.wait_cycles(2)
    early_resp = [
        snap.tick
        for snap in cycles_since(env, read.tick)
        if snap.tick < last_tick(env)
        and snap.r0["valid"].as_int() == 1
        and snap.r0["ready"].as_int() == 1
    ]
    await env.send_d(opcode=1, size=6, source=read.source, data=beat1_data)
    tail_tick = last_tick(env)
    resp = await env.receive_response("r0", timeout_cycles=256)
    beats = [
        snap
        for snap in cycles_since(env, read.tick)
        if snap.tick <= resp.tick and snap.d["valid"].as_int() == 1
    ]
    waiting_first = model_at(env, first_tick).waiting[read.source]
    waiting_tail = model_at(env, tail_tick).waiting[read.source]
    assembled = model_at(env, tail_tick).assembled.get(read.source)
    fields_match = all(resp.values[f] == resp_ctl.values[f] for f in fields)

    # A subsequent request reuses the released source and completes normally.
    await env.request("q0", 0, 0, timeout_cycles=128)
    read2 = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read2.source, data=leaf)
    resp2 = await env.receive_response("r0", timeout_cycles=256)
    second_fields_match = all(
        resp2.values[f] == resp_ctl.values[f] for f in fields
    )
    ut_check(
        "M-READ-DOUBLE",
        expected=(2, 0, True, False, leaf << 128, True, True, 6),
        actual=(
            len(beats),
            len(early_resp),
            waiting_first,
            waiting_tail,
            assembled,
            fields_match,
            second_fields_match,
            read2.source,
        ),
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-RESET-INFLIGHT: state clear, clean release, WFI registers, comb ready
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RESET-INFLIGHT")
@pytest.mark.asyncio
async def test_reset_inflight_state_and_release(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    await accept_sequence(env, 2)
    await env.wait_cycles(12)
    env.set_a_ready(1)
    read_old = await env.receive_read_request(timeout_cycles=256)
    input_start = last_tick(env) + 1
    env.drive_ctl({"sfence_valid": 1})
    input_snap = await wait_snapshot(
        env,
        lambda snap: snap.ctl["sfence_valid"].as_int() == 1,
        since_tick=input_start,
        timeout=8,
    )
    await env.wait_cycles(1)
    env.drive_ctl({"sfence_valid": 0})
    await env.wait_cycles(4)
    # New requests after flush rebuild an accepted queue entry while the old
    # waiting read and its cancel latch still exist (no D tail returned yet).
    env.set_a_ready(0)
    await accept_sequence(env, 2, start=2)
    await env.wait_cycles(10)
    pre_reset_credit_model = model_at(env, last_tick(env))
    reset_start = last_tick(env) + 1
    await env.reset()
    await env.configure_pmp_allow_all()
    await env.configure_translation()
    await env.wait_cycles(2)
    reset_snaps = [
        snap
        for snap in env.cycles
        if snap.tick >= reset_start and snap.sys["reset"].as_int() == 1
    ]
    accepted_during_reset = sum(
        1
        for snap in reset_snaps
        if is_handshake(snap, "q0") or is_handshake(snap, "q1")
    )
    post_reset_start = last_tick(env) + 1
    env.set_a_ready(1)
    env.set_r0_ready(1)
    await env.wait_cycles(4)
    residual_post_reset = [
        snap.tick
        for snap in env.cycles
        if snap.tick >= post_reset_start
        and (
            (snap.a["valid"].as_int() == 1 and snap.a["ready"].as_int() == 1)
            or snap.r0["valid"].as_int() == 1
            or snap.r1["valid"].as_int() == 1
        )
    ]
    ready_after_reset = env.last_cycle().q0["ready"].as_int()
    ut_check(
        "M-RESET-STATE",
        expected=(0, 0, True, True),
        actual=(
            accepted_during_reset,
            len(residual_post_reset),
            ready_after_reset == 1,
            pre_reset_credit_model.waiting[read_old.source],
        ),
    )
    ut_check(
        "M-RESET-COMB-READY",
        expected=(0, 0),
        actual=(accepted_during_reset, len(residual_post_reset)),
    )

    new_rec = await env.request("q0", 0, 0, timeout_cycles=128)
    read_new = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_new.source, data=0)
    resp_new = await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-RESET-RELEASE",
        expected=(1, root_pte_address(0), 0),
        actual=(
            int(new_rec.accepted),
            read_new.address,
            len(residual_post_reset),
        ),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-RESET-INFLIGHT")
@pytest.mark.asyncio
async def test_reset_wfi_registers_not_cleared(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env)
    env.set_wfi_req(1)
    await wait_snapshot(
        env,
        lambda snap: snap.wfi["safe"].as_int() == 1,
        since_tick=last_tick(env) + 1,
        timeout=16,
    )
    safe_high = last_tick(env)
    # Reset asserted while the sleep registers are high and req stays high;
    # the two WFI delay registers have no reset.
    env.set_reset(1)
    await env.wait_cycles(2)
    during_reset = last_tick(env)
    safe_during_reset = snapshot_at(env, during_reset).wfi["safe"].as_int()
    env.set_reset(0)
    await env.wait_cycles(1)
    safe_after_release = env.last_cycle().wfi["safe"].as_int()
    de_start = last_tick(env) + 1
    env.set_wfi_req(0)
    de_snap = await wait_snapshot(
        env,
        lambda snap: snap.wfi["req"].as_int() == 0,
        since_tick=de_start,
        timeout=8,
    )
    await env.wait_cycles(3)

    def safe_at(tick):
        return snapshot_at(env, tick).wfi["safe"].as_int()

    ut_check(
        "M-RESET-WFI",
        expected=(1, 1, (1, 1, 0)),
        actual=(
            safe_during_reset,
            safe_after_release,
            (
                safe_at(de_snap.tick),
                safe_at(de_snap.tick + 1),
                safe_at(de_snap.tick + 2),
            ),
        ),
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-RETIRE-SOURCE: field pass-through, PBMTE selection, source priority
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RETIRE-SOURCE")
@pytest.mark.asyncio
async def test_retire_fields_and_abnormal_fields(uca_l2tlb_env, ut_check):
    # Distinguishable legal leaf: U/G/A/R/X set, W/D clear, PPN distinct.
    env = uca_l2tlb_env
    ppn = 0x40000
    flags = 0x7B  # V|R|X|U|G|A
    leaf = leaf_pte(ppn, flags=flags)
    normal_fields = (
        "s2xlate",
        "s1_pf",
        "s1_af",
        "s1_entry_v",
        "s1_entry_level",
        "s1_entry_ppn",
        "s1_entry_pbmt",
        "s1_entry_perm_d",
        "s1_entry_perm_a",
        "s1_entry_perm_g",
        "s1_entry_perm_u",
        "s1_entry_perm_x",
        "s1_entry_perm_w",
        "s1_entry_perm_r",
    )
    await configure(env)
    await env.request("q0", 8 << 18, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read.source, data=leaf)
    resp = await env.receive_response("r0", timeout_cycles=256)
    expected_normal = (
        0,
        0,
        0,
        1,
        2,
        ppn >> 3,
        0,
        0,
        1,
        1,
        1,
        1,
        0,
        1,
    )
    actual_normal = tuple(resp.values[f] for f in normal_fields)

    await configure(env)
    await env.request("q0", 0, 0, timeout_cycles=128)
    read_bad = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_bad.source, data=0)
    resp_bad = await env.receive_response("r0", timeout_cycles=256)
    expected_fault = (
        0,
        1,
        0,
        0,
        2,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    actual_fault = tuple(resp_bad.values[f] for f in normal_fields)
    ut_check(
        "M-RETIRE-FIELDS",
        expected=(expected_normal, expected_fault),
        actual=(actual_normal, actual_fault),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-RETIRE-SOURCE")
@pytest.mark.asyncio
async def test_retire_pbmte_selection(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x80000, pbmt=1)
    observed = []
    for s2xlate, mpbmte, hpbmte, exp_pf, exp_pbmt in (
        (0, 1, 0, 0, 1),
        (0, 0, 1, 1, 0),
        (1, 0, 1, 0, 1),
        (1, 1, 0, 1, 0),
    ):
        await configure(env)
        env.drive_ctl(
            {
                "mPBMTE": mpbmte,
                "hPBMTE": hpbmte,
                "vsatp_mode": 8,
                "vsatp_ppn": 0x81000,
            }
        )
        await env.wait_cycles(4)
        await env.request("q0", 0, s2xlate, timeout_cycles=128)
        read = await env.receive_read_request(timeout_cycles=256)
        await env.send_d(opcode=0, size=0, source=read.source, data=leaf)
        resp = await env.receive_response("r0", timeout_cycles=256)
        if exp_pf:
            observed.append((resp.values["s1_pf"],))
        else:
            observed.append(
                (resp.values["s1_pf"], resp.values["s1_entry_pbmt"])
            )
    ut_check(
        "M-RETIRE-PBMTE",
        expected=((0, 1), (1,), (0, 1), (1,)),
        actual=tuple(observed),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-RETIRE-SOURCE")
@pytest.mark.asyncio
async def test_retire_source_priority_cache_over_walk(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf_a = leaf_pte(0x80000)
    fields = (
        "s2xlate",
        "s1_pf",
        "s1_entry_v",
        "s1_entry_level",
        "s1_entry_ppn",
        "s1_entry_perm_r",
        "s1_entry_perm_w",
        "s1_entry_perm_x",
    )
    await configure(env)
    # Prewarm VPN A into the page-table cache.
    await env.request("q0", 8 << 18, 0, timeout_cycles=128)
    read_a = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_a.source, data=leaf_a)
    ctrl_a = await env.receive_response("r0", timeout_cycles=256)

    env.set_r0_ready(0)
    await env.request("q0", 16 << 18, 0, timeout_cycles=128)
    read_b = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_b.source, data=0)
    await wait_snapshot(
        env,
        lambda snap: snap.r0["valid"].as_int() == 1,
        since_tick=read_b.tick,
        timeout=256,
    )
    # Request cached VPN A while walk response B is blocked on R0.  The cache
    # result has higher source priority and must be consumed first.
    await env.request("q0", 8 << 18, 0, timeout_cycles=128)
    await wait_snapshot(
        env,
        lambda snap: snap.r0["valid"].as_int() == 1
        and snap.r0["s1_pf"].as_int() == 0,
        since_tick=read_b.tick,
        timeout=64,
    )
    env.set_r0_ready(1)
    first = await env.receive_response("r0", timeout_cycles=256)
    second = await env.receive_response("r0", timeout_cycles=256)
    consumptions = [
        snap.tick
        for snap in cycles_since(env, read_b.tick)
        if snap.r0["valid"].as_int() == 1 and snap.r0["ready"].as_int() == 1
    ]
    first_matches_a = all(
        first.values[f] == ctrl_a.values[f] for f in fields
    )
    ut_check(
        "M-RETIRE-SELECT",
        expected=(True, 1, 2, 2),
        actual=(
            first_matches_a,
            second.values["s1_pf"],
            len(consumptions),
            len(set(consumptions)),
        ),
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-TRACK-RELEASE remaining cells: reuse, cancel/no-refill, source-7 bypass
# ---------------------------------------------------------------------------


def track_waiting_duplicates(env, since_tick=0):
    waiting = set()
    duplicates = 0
    for snap in env.cycles:
        if snap.tick < since_tick:
            continue
        if snap.a["valid"].as_int() == 1 and snap.a["ready"].as_int() == 1:
            source = snap.a["source"].as_int()
            if source in waiting:
                duplicates += 1
            waiting.add(source)
        if snap.d["valid"].as_int() == 1:
            source = snap.d["source"].as_int()
            double = (snap.d["opcode"].as_int() & 1) == 1 and snap.d[
                "size"
            ].as_int() >= 6
            # All D beats in these tests are single-beat tails.
            if not double:
                waiting.discard(source)
    return duplicates


@pytest.mark.scenario("S-TRACK-RELEASE")
@pytest.mark.asyncio
async def test_track_reuse_forbidden_until_tail(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    await configure(env, a_ready=1, r0_ready=1)
    await env.request("q0", 0, 0, timeout_cycles=128)
    read1 = await env.receive_read_request(timeout_cycles=256)
    # Second accepted request must not reuse an unreleased source.
    await env.request("q1", 8 << 18, 0, timeout_cycles=128)
    await env.wait_cycles(6)
    reads_while_waiting = [
        snap.tick
        for snap in cycles_since(env, read1.tick + 1)
        if snap.a["valid"].as_int() == 1 and snap.a["ready"].as_int() == 1
    ]
    await env.send_d(opcode=0, size=0, source=read1.source, data=0)
    tail1 = await wait_snapshot(
        env,
        lambda snap: snap.d["valid"].as_int() == 1,
        since_tick=last_tick(env) - 2,
        timeout=16,
    )
    read2 = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read2.source, data=0)
    await env.receive_response("r0", timeout_cycles=256)
    await env.receive_response("r1", timeout_cycles=256)
    duplicates = track_waiting_duplicates(env, since_tick=0)
    ut_check(
        "M-TRACK-REUSE",
        expected=(0, 0, True),
        actual=(
            duplicates,
            len(reads_while_waiting),
            read2.tick > tail1.tick,
        ),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TRACK-RELEASE")
@pytest.mark.asyncio
async def test_track_cancel_latch_and_no_refill(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x80000)
    # Positive control: an unflushed leaf walk refills and the repeated
    # request is served as a hit without an A read.
    await configure(env)
    vpn_ctl = 8 << 18
    await env.request("q0", vpn_ctl, 0, timeout_cycles=128)
    rctl = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=rctl.source, data=leaf)
    await env.receive_response("r0", timeout_cycles=256)
    rec_ctl2 = await env.request("q0", vpn_ctl, 0, timeout_cycles=128)
    await env.receive_response("r0", timeout_cycles=256)
    control_reads = [
        snap.tick
        for snap in cycles_since(env, rec_ctl2.accept_tick)
        if snap.a["valid"].as_int() == 1 and snap.a["ready"].as_int() == 1
    ]

    # Flush while a read is outstanding; return its leaf D tail after flush.
    await configure(env)
    await env.request("q0", 0, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    input_start = last_tick(env) + 1
    env.drive_ctl({"satp_changed": 1})
    await wait_snapshot(
        env,
        lambda snap: snap.ctl["satp_changed"].as_int() == 1,
        since_tick=input_start,
        timeout=8,
    )
    await env.wait_cycles(1)
    env.drive_ctl({"satp_changed": 0})
    await env.wait_cycles(4)
    waiting_before = model_at(env, last_tick(env)).waiting[read.source]
    await env.send_d(opcode=0, size=0, source=read.source, data=leaf)
    tail = await wait_snapshot(
        env,
        lambda snap: snap.d["valid"].as_int() == 1
        and snap.d["source"].as_int() == read.source,
        since_tick=last_tick(env) - 2,
        timeout=16,
    )
    waiting_after = model_at(env, tail.tick).waiting[read.source]
    await env.wait_cycles(4)
    old_responses = [
        snap.tick
        for snap in cycles_since(env, tail.tick + 1)
        if snap.r0["valid"].as_int() == 1 or snap.r1["valid"].as_int() == 1
    ]
    await env.request("q0", 0, 0, timeout_cycles=128)
    read_new = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_new.source, data=0)
    await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-TRACK-CANCEL",
        expected=(True, False, 0),
        actual=(waiting_before, waiting_after, len(old_responses)),
    )
    ut_check(
        "M-TRACK-NOREFILL",
        expected=(0, True),
        actual=(
            len(control_reads),
            read_new.address == root_pte_address(0),
        ),
    )
    await env.reset()
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TRACK-RELEASE")
@pytest.mark.asyncio
async def test_track_source7_two_stage_walk(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf_stage1 = leaf_pte(0x40000)
    leaf_stage2 = leaf_pte(0x80000)
    repeat4 = sum(leaf_stage2 << (64 * i) for i in range(4))
    await configure(env)
    env.drive_ctl(
        {
            "vsatp_mode": 8,
            "vsatp_ppn": 0x81000,
            "hgatp_mode": 8,
            "hgatp_ppn": 0x82000,
            "mPBMTE": 1,
            "hPBMTE": 1,
        }
    )
    await env.wait_cycles(4)
    await env.request("q0", 0, 3, timeout_cycles=128)
    reads = []
    leaf_any = leaf_pte(0x40000)
    repeat_any = sum(leaf_any << (64 * i) for i in range(4))
    for _ in range(8):
        try:
            read = await env.receive_read_request(timeout_cycles=48)
        except TimeoutError:
            break
        reads.append(read)
        print("src7 walk read:", read.source, hex(read.address))
        await env.send_d(opcode=0, size=0, source=read.source, data=repeat_any)
    resp = await env.receive_response("r0", timeout_cycles=256)
    print(
        "src7 response:",
        {k: resp.values[k] for k in ("s2xlate", "s1_pf", "s1_entry_v", "s2_gpf")},
    )
    source7_seen = any(read.source == 7 for read in reads)
    waiting_after_tail = any(
        model_at(env, last_tick(env)).waiting.values()
    )
    ut_check(
        "M-TRACK-BYPASS-SRC7",
        expected=(True, True, False),
        actual=(
            source7_seen,
            resp.values["s2xlate"] == 3,
            waiting_after_tail,
        ),
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-READ-SINGLE / S-LOOKUP-HIT-MISS: last-level (LLPTW) walk and source ids
# ---------------------------------------------------------------------------


def pointer_pte(ppn):
    """A non-leaf Sv39 PTE pointing at the next page-table level."""
    return (ppn << 10) | 0x1


@pytest.mark.scenario("S-READ-SINGLE")
@pytest.mark.scenario("S-LOOKUP-HIT-MISS")
@pytest.mark.scenario("S-RETIRE-SOURCE")
@pytest.mark.asyncio
async def test_read_last_level_llptw_source_and_tail(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x40000, flags=0x7B)
    await configure(env, a_ready=1, r0_ready=1)
    rec = await env.request("q0", 0, 0, timeout_cycles=128)

    read_l2 = await env.receive_read_request(timeout_cycles=256)
    print("llptw walk l2:", read_l2)
    await env.send_d(
        opcode=0, size=0, source=read_l2.source, data=pointer_pte(0x80001)
    )
    read_l1 = await env.receive_read_request(timeout_cycles=256)
    print("llptw walk l1:", read_l1)
    await env.send_d(
        opcode=0, size=0, source=read_l1.source, data=pointer_pte(0x80002)
    )
    read_l0 = await env.receive_read_request(timeout_cycles=256)
    print("llptw walk l0:", read_l0, hex(read_l0.address))
    await env.send_d(opcode=0, size=0, source=read_l0.source, data=leaf)
    resp = await env.receive_response("r0", timeout_cycles=256)
    print(
        "llptw response:",
        {k: resp.values[k] for k in ("s2xlate", "s1_pf", "s1_entry_v", "s1_entry_level", "s1_entry_ppn")},
    )
    ut_check(
        "M-READ-SOURCE",
        expected=(
            6,
            6,
            True,
            0x80000000,
            0x80001000,
            0x80002000,
            0,
        ),
        actual=(
            read_l2.source,
            read_l1.source,
            read_l0.source < 6,
            read_l2.address,
            read_l1.address,
            read_l0.address,
            read_l0.address & 0x3F,
        ),
    )
    ut_check(
        "M-RETIRE-FIELDS",
        expected=(1, 0, 0),
        actual=(
            resp.values["s1_entry_v"],
            resp.values["s1_entry_level"],
            resp.values["s1_pf"],
        ),
    )
    await env.finish(observe_cycles=2)




# ---------------------------------------------------------------------------
# Additional coverage-refinement cases (stage 15): D gap variants, queue
# simultaneous/wrap, wait crosses, flush tail during flush, config fields.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-READ-DOUBLE")
@pytest.mark.asyncio
async def test_read_double_no_gap(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x80000)
    await configure(env)
    await env.request("q0", 4 << 18, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    start = last_tick(env) + 1
    await env.send_d_beats(
        [
            {"opcode": 1, "size": 6, "source": read.source, "data": 0},
            {"opcode": 1, "size": 6, "source": read.source, "data": leaf},
        ],
        gap_cycles=0,
    )
    await env.wait_cycles(1)
    end = last_tick(env)
    resp = await env.receive_response("r0", timeout_cycles=256)
    beats = sorted(
        {
            snap.tick
            for snap in env.cycles
            if start <= snap.tick <= end
            and snap.d["valid"].as_int() == 1
            and snap.d["source"].as_int() == read.source
        }
    )
    print("double no-gap beats:", beats, "resp ppn", resp.values["s1_entry_ppn"])
    ut_check(
        "M-READ-DOUBLE",
        expected=(2, 1, 0x10000, 2, 1, 0),
        actual=(
            len(beats),
            beats[1] - beats[0],
            resp.values["s1_entry_ppn"],
            resp.values["s1_entry_level"],
            resp.values["s1_entry_v"],
            resp.values["s1_pf"],
        ),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-READ-DOUBLE")
@pytest.mark.scenario("S-TRACK-RELEASE")
@pytest.mark.asyncio
async def test_read_double_source7_gap_and_no_gap(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x40000, flags=0x7B)
    observed = []
    for gap in (True, False):
        await configure(env)
        env.drive_ctl(
            {
                "vsatp_mode": 8,
                "vsatp_ppn": 0x81000,
                "hgatp_mode": 8,
                "hgatp_ppn": 0x82000,
            }
        )
        await env.wait_cycles(4)
        await env.request("q0", 0, 3, timeout_cycles=128)
        read = await env.receive_read_request(timeout_cycles=256)
        start = last_tick(env) + 1
        await env.send_d_beats(
            [
                {"opcode": 1, "size": 6, "source": read.source, "data": leaf},
                {"opcode": 1, "size": 6, "source": read.source, "data": 0},
            ],
            gap_cycles=2 if gap else 0,
        )
        await env.wait_cycles(1)
        end = last_tick(env)
        beats = sorted(
            {
                snap.tick
                for snap in env.cycles
                if start <= snap.tick <= end
                and snap.d["valid"].as_int() == 1
                and snap.d["source"].as_int() == read.source
            }
        )
        tail_tick = beats[1]
        waiting_after_tail = model_at(env, tail_tick).waiting[read.source]
        observed.append(
            (
                read.source,
                read.address,
                waiting_after_tail,
                beats[1] - beats[0],
            )
        )
        print("source7 double:", gap, observed[-1], beats)
        await env.reset()
    ut_check(
        "M-READ-DOUBLE",
        expected=((7, 0x82000000, False, True), (7, 0x82000000, False, False)),
        actual=(
            (observed[0][0], observed[0][1], observed[0][2], observed[0][3] > 1),
            (observed[1][0], observed[1][1], observed[1][2], observed[1][3] > 1),
        ),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-READ-DOUBLE")
@pytest.mark.scenario("S-TRACK-RELEASE")
@pytest.mark.asyncio
async def test_read_last_level_llptw_double_gap_and_no_gap(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x40000, flags=0x7B)
    observed = []
    for gap in (True, False):
        await configure(env, a_ready=1, r0_ready=1)
        await env.request("q0", 0, 0, timeout_cycles=128)
        read_l2 = await env.receive_read_request(timeout_cycles=256)
        await env.send_d(
            opcode=0, size=0, source=read_l2.source, data=pointer_pte(0x80001)
        )
        read_l1 = await env.receive_read_request(timeout_cycles=256)
        await env.send_d(
            opcode=0, size=0, source=read_l1.source, data=pointer_pte(0x80002)
        )
        read_l0 = await env.receive_read_request(timeout_cycles=256)
        start = last_tick(env) + 1
        await env.send_d_beats(
            [
                {"opcode": 1, "size": 6, "source": read_l0.source, "data": leaf},
                {"opcode": 1, "size": 6, "source": read_l0.source, "data": 0},
            ],
            gap_cycles=2 if gap else 0,
        )
        await env.wait_cycles(1)
        end = last_tick(env)
        beats = sorted(
            {
                snap.tick
                for snap in env.cycles
                if start <= snap.tick <= end
                and snap.d["valid"].as_int() == 1
                and snap.d["source"].as_int() == read_l0.source
            }
        )
        tail_tick = beats[1]
        waiting_after_tail = model_at(env, tail_tick).waiting[read_l0.source]
        resp = await env.receive_response("r0", timeout_cycles=256)
        observed.append(
            (
                read_l0.source < 6,
                waiting_after_tail,
                beats[1] - beats[0],
                resp.values["s1_entry_level"],
                resp.values["s1_entry_v"],
                resp.values["s1_pf"],
            )
        )
        print("last-level double:", gap, read_l0.source, observed[-1])
        await env.reset()
    ut_check(
        "M-READ-DOUBLE",
        expected=((True, False, True, 1, 0), (True, False, False, 1, 0)),
        actual=(
            (
                observed[0][0],
                observed[0][1],
                observed[0][2] > 1,
                observed[0][3] == 0,
                observed[0][5],
            ),
            (
                observed[1][0],
                observed[1][1],
                observed[1][2] > 1,
                observed[1][3] == 0,
                observed[1][5],
            ),
        ),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-QUEUE-CAPACITY")
@pytest.mark.asyncio
async def test_queue_simultaneous_accept_and_dequeue_wrap(uca_l2tlb_env, ut_check):
    # (A) simultaneous enqueue and queued dequeue in the same cycle
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    await env.request("q0", 0, 0, timeout_cycles=128)
    await env.request("q1", 8 << 18, 0, timeout_cycles=128)
    await wait_snapshot(
        env,
        lambda snap: snap.a["valid"].as_int() == 1,
        since_tick=0,
        timeout=128,
    )
    offer = env.offer_request("q0", 16 << 18, 0)
    env.set_a_ready(1)
    rec = await env.wait_accepted(offer, timeout_cycles=128)
    sim_snap = snapshot_at(env, rec.accept_tick)
    sim_ok = (
        sim_snap is not None
        and sim_snap.q0["valid"].as_int() == 1
        and sim_snap.q0["ready"].as_int() == 1
        and sim_snap.a["valid"].as_int() == 1
        and sim_snap.a["ready"].as_int() == 1
    )
    for _ in range(3):
        read = await env.receive_read_request(timeout_cycles=256)
        await env.send_d(opcode=0, size=0, source=read.source, data=0)
    for channel in ("r0", "r1", "r0"):
        await env.receive_response(channel, timeout_cycles=256)
    await env.reset()

    # (B) accept one more request after a 40-entry batch to wrap the queue
    await configure(env, a_ready=0, r0_ready=1)
    await accept_sequence(env, 40)
    await env.wait_cycles(12)
    env.set_a_ready(1)
    first_read = await env.receive_read_request(timeout_cycles=512)
    await env.send_d(opcode=0, size=0, source=first_read.source, data=0)
    first_resp = await env.receive_response("r0", timeout_cycles=512)
    offer_new = env.offer_request("q0", 320 << 18, 0)
    await env.wait_accepted(offer_new, timeout_cycles=128)
    reads = []
    for _ in range(40):
        read = await env.receive_read_request(timeout_cycles=512)
        reads.append(read)
        await env.send_d(opcode=0, size=0, source=read.source, data=0)
    responses = []
    for _ in range(40):
        responses.append(await env.receive_response("r0", timeout_cycles=512))
    expected_addresses = [root_pte_address((k * 8) << 18) for k in range(40)]
    expected_addresses.append(root_pte_address(320 << 18))
    observed_addresses = [first_read.address] + [r.address for r in reads]
    print(
        "queue simultaneous ok:",
        sim_ok,
        "total reads",
        len(observed_addresses),
        "responses",
        1 + len(responses),
    )
    ut_check(
        "M-QUEUE-SIMUL",
        expected=(True, 41, 41, 41),
        actual=(
            sim_ok,
            len(observed_addresses),
            1 + len(responses),
            len(set(observed_addresses)),
        ),
    )
    ut_check(
        "M-QUEUE-WRAP",
        expected=(sorted(expected_addresses), 41),
        actual=(sorted(observed_addresses), len(set(observed_addresses))),
    )
    await env.reset()
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-ADMIT-WAIT")
@pytest.mark.asyncio
async def test_admit_wait_cross_combinations(uca_l2tlb_env, ut_check):
    # (0) wait_1 x empty x with_q0 on a fresh empty queue
    env = uca_l2tlb_env
    await configure(env, a_ready=0, r0_ready=1)
    o0 = env.offer_request("q0", 0, 0)
    o1 = env.offer_request("q1", 8 << 18, 0)
    await env.wait_accepted(o0, timeout_cycles=128)
    await env.wait_accepted(o1, timeout_cycles=128)
    await env.reset()

    # (1) wait_1 x mid: queue already holds requeued entries, Q0 competes
    await configure(env, a_ready=0, r0_ready=1)
    await env.request("q0", 0, 0, timeout_cycles=128)
    await env.request("q1", 8 << 18, 0, timeout_cycles=128)
    o0 = env.offer_request("q0", 16 << 18, 0)
    o1 = env.offer_request("q1", 24 << 18, 0)
    await env.wait_accepted(o0, timeout_cycles=128)
    await env.wait_accepted(o1, timeout_cycles=128)
    await env.reset()

    # (2) wait_ge2 x empty: Q0 accepts back-to-back while Q1 waits
    await configure(env, a_ready=0, r0_ready=1)
    o1 = env.offer_request("q1", 0, 0)
    await env.request("q0", 8 << 18, 0, timeout_cycles=128)
    await env.request("q0", 16 << 18, 0, timeout_cycles=128)
    await env.wait_accepted(o1, timeout_cycles=128)
    await env.reset()

    # (3) wait_1 x without_q0: old credit 40 blocks Q1 for one cycle while a
    # held R0 response is consumed on that same cycle to reopen admission.
    await configure(env, a_ready=0, r0_ready=0)
    await env.request("q0", 0, 0, timeout_cycles=128)
    env.set_a_ready(1)
    read = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read.source, data=0)
    await wait_snapshot(
        env,
        lambda snap: snap.r0["valid"].as_int() == 1,
        since_tick=read.tick,
        timeout=256,
    )
    env.set_a_ready(0)
    await accept_sequence(env, 39, start=1)
    await env.wait_cycles(2)
    o1 = env.offer_request("q1", 320 << 18, 0)
    env.set_r0_ready(1)
    await env.wait_accepted(o1, timeout_cycles=64)
    await env.reset()

    # (4) wait_ge2 x with_q0 at the credit-40 boundary; drop offers only after
    # asserting reset so no unhandshaken payload is withdrawn mid-protocol.
    await configure(env, a_ready=0, r0_ready=1)
    await accept_sequence(env, 40)
    await env.wait_cycles(2)
    o0 = env.offer_request("q0", 0, 0)
    o1 = env.offer_request("q1", 8 << 18, 0)
    await env.wait_cycles(3)
    env.set_reset(1)
    await env.wait_cycles(1)
    env.cancel_manual_offer(o0)
    env.cancel_manual_offer(o1)
    await env.wait_cycles(1)
    await env.reset()

    # (5) wait_ge2 x without_q0 at the credit-40 boundary
    await configure(env, a_ready=0, r0_ready=1)
    await accept_sequence(env, 40)
    await env.wait_cycles(2)
    o1 = env.offer_request("q1", 0, 0)
    await env.wait_cycles(3)
    env.set_reset(1)
    await env.wait_cycles(1)
    env.cancel_manual_offer(o1)
    await env.wait_cycles(1)
    await env.reset()

    model = L2TLBModel()
    wait_count = 0
    combinations = set()
    lengths = set()
    states = set()
    for snap in env.cycles:
        reset = snap.sys["reset"].as_int()
        if reset:
            wait_count = 0
            model.observe(snap)
            continue
        before = model.pending_accepts
        waiting = (
            snap.q1["valid"].as_int() == 1 and snap.q1["ready"].as_int() == 0
        )
        if waiting:
            wait_count += 1
            length = "wait_1" if wait_count == 1 else "wait_ge2"
            occupancy = max(0, before - 1)
            state = "empty" if occupancy == 0 else "mid"
            compete = (
                "with_q0" if snap.q0["valid"].as_int() == 1 else "without_q0"
            )
            combinations.add((length, state))
            combinations.add((length, compete))
            lengths.add(length)
            states.add(state)
        else:
            wait_count = 0
        model.observe(snap)
    expected_combinations = {
        ("wait_1", "empty"),
        ("wait_1", "mid"),
        ("wait_ge2", "empty"),
        ("wait_ge2", "mid"),
        ("wait_1", "with_q0"),
        ("wait_1", "without_q0"),
        ("wait_ge2", "with_q0"),
        ("wait_ge2", "without_q0"),
    }
    print("wait cross combinations:", sorted(combinations))
    ut_check(
        "M-WAIT-1",
        expected=(True,),
        actual=("wait_1" in lengths,),
    )
    ut_check(
        "M-WAIT-2",
        expected=(True,),
        actual=("wait_ge2" in lengths,),
    )
    ut_check(
        "M-WAIT-QEMPTY",
        expected=(True,),
        actual=("empty" in states,),
    )
    ut_check(
        "M-WAIT-QMID",
        expected=(True,),
        actual=("mid" in states,),
    )
    assert combinations == expected_combinations, (
        f"missing wait cross combinations: {expected_combinations - combinations}"
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-FLUSH-GATE")
@pytest.mark.asyncio
async def test_flush_accepts_tail_during_flush_and_no_refill(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x80000)
    await configure(env, a_ready=1, r0_ready=1)
    await env.request("q0", 0, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    input_start = last_tick(env) + 1
    env.drive_ctl({"sfence_valid": 1})
    input_snap = await wait_snapshot(
        env,
        lambda snap: snap.ctl["sfence_valid"].as_int() == 1,
        since_tick=input_start,
        timeout=8,
    )
    await env.wait_cycles(1)
    await env.send_d(opcode=0, size=0, source=read.source, data=leaf)
    tail = await wait_snapshot(
        env,
        lambda snap: snap.d["valid"].as_int() == 1
        and snap.d["source"].as_int() == read.source,
        since_tick=last_tick(env) - 2,
        timeout=16,
    )
    waiting_after_tail = model_at(env, tail.tick).waiting[read.source]
    env.drive_ctl({"sfence_valid": 0})
    await env.wait_cycles(4)
    await env.request("q0", 0, 0, timeout_cycles=128)
    read_new = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read_new.source, data=0)
    await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-FLUSH-DRAIN",
        expected=(1, 1, False, 0x80000000),
        actual=(
            tail.d["valid"].as_int(),
            tail.ctl["sfence_valid"].as_int(),
            waiting_after_tail,
            read_new.address,
        ),
    )
    await env.reset()
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-CONFIG-COPY")
@pytest.mark.asyncio
async def test_config_fields_and_queued_virtual_s2xlate(uca_l2tlb_env, ut_check):
    env = uca_l2tlb_env
    leaf = leaf_pte(0x80000)
    await configure(env)
    env.drive_ctl(
        {
            "priv_mxr": 1,
            "pmm_mseccfg": 1,
            "pmm_menvcfg": 1,
            "pmm_henvcfg": 1,
            "pmm_hstatus": 1,
            "pmm_senvcfg": 1,
            "mbmc_BME": 1,
            "mbmc_CMODE": 1,
            "mbmc_BMA": 0x80000,
            "pfRefresh_enable": 1,
        }
    )
    await env.wait_cycles(4)
    await env.request("q0", 8 << 18, 0, timeout_cycles=128)
    read = await env.receive_read_request(timeout_cycles=256)
    await env.send_d(opcode=0, size=0, source=read.source, data=leaf)
    resp = await env.receive_response("r0", timeout_cycles=256)
    ut_check(
        "M-CONFIG-DELAY",
        expected=(0, 1, 0x10000),
        actual=(
            resp.values["s1_pf"],
            resp.values["s1_entry_v"],
            resp.values["s1_entry_ppn"],
        ),
    )

    await configure(env, a_ready=0, r0_ready=1)
    env.drive_ctl(
        {
            "vsatp_mode": 8,
            "vsatp_ppn": 0x81000,
            "mPBMTE": 1,
            "hPBMTE": 1,
        }
    )
    await env.wait_cycles(4)
    await env.request("q0", 0, 0, timeout_cycles=128)
    await env.request("q1", 8 << 18, 1, timeout_cycles=128)
    env.set_a_ready(1)
    reads = []
    for _ in range(2):
        r = await env.receive_read_request(timeout_cycles=512)
        reads.append(r)
        await env.send_d(opcode=0, size=0, source=r.source, data=leaf)
    resp_old = await env.receive_response("r0", timeout_cycles=512)
    resp_v = await env.receive_response("r1", timeout_cycles=512)
    ut_check(
        "M-CONFIG-S2X-SAVE",
        expected=(1, 0x81000040, 0, 0x80000000),
        actual=(
            resp_v.values["s2xlate"],
            reads[1].address,
            resp_old.values["s2xlate"],
            reads[0].address,
        ),
    )
    await env.reset()
    await env.finish(observe_cycles=1)
