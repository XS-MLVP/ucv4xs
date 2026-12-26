"""Real-DUT scenario tests for active ForwardModule verification scenarios.

Stage 14.1 replaces the stage-13 template placeholders with real legal stimulus,
independent expected responses (transactions.forward_model_expected), actual
S2-edge comparison through the registered env/checker and bounded completion.

The seven active scenarios already implemented by tests/test_basic_api.py are
not duplicated here. Deferred/out-of-domain scenarios (S-INIT-OPEN,
S-ENCODING-OPEN, S-SCOPE-OPEN) have no active entry.

Every test drives only the public transaction API (set_store/set_ctrl_info/
set_unalign/submit/step/receive/finish). Expected values come from the driven
input history and public boundaries, never from DUT outputs or internal nets.
"""

from __future__ import annotations

import random

import pytest

from transactions import (
    CtrlInfo,
    ExpectedResponse,
    FORWARD_BYTES,
    LANE_COUNT,
    LoadQuery,
    SIZE_BYTES,
    SqPtr,
    StoreEntry,
    UnalignEntry,
    forward_model_expected,
    ring_distance,
    slot_identity,
    sq_ptr_dec,
    sq_ptr_from_int,
    sq_ptr_is_after,
    sq_ptr_is_before,
    sq_ptr_to_int,
)

PADDR_HIGH = 0x12
OTHER_PADDR_HIGH = 0x13
BASE_VADDR = 0x1000


def ptr(value: int) -> SqPtr:
    return sq_ptr_from_int(value)


def deq_plus_64(deq: SqPtr) -> SqPtr:
    return sq_ptr_from_int(sq_ptr_to_int(deq) + 64)


def paddr_for(vaddr: int, high: int = PADDR_HIGH) -> int:
    return (high << 12) | (vaddr & 0xFFF)


def data_bytes(seed: int) -> int:
    return sum(((seed + i * 0x11) & 0xFF) << (8 * i) for i in range(FORWARD_BYTES))


def make_store(
    slot: int,
    *,
    vaddr: int = BASE_VADDR,
    size: int = 2,
    paddr_high: int = PADDR_HIGH,
    byte_mask: int | None = None,
    data: int | None = None,
    data_valid: int = 1,
    addr_valid: int = 1,
    cross_16_byte: int = 0,
    is_cbo: int = 0,
    cbo_type: int = 0,
) -> StoreEntry:
    if byte_mask is None:
        byte_mask = (1 << SIZE_BYTES[size]) - 1
    if data is None:
        data = data_bytes(0x20 + slot)
    return StoreEntry(
        slot=slot,
        size=size,
        vaddr=vaddr,
        paddr_high=paddr_high,
        byte_mask=byte_mask,
        data=data,
        cbo_type=cbo_type,
        data_valid=data_valid,
        addr_valid=addr_valid,
        cross_16_byte=cross_16_byte,
        is_cbo=is_cbo,
    )


def make_query(
    lane: int = 0,
    *,
    vaddr: int = BASE_VADDR,
    sq_idx: SqPtr | None = None,
    size: int = 2,
    load_wait_bit: int = 0,
    load_wait_strict: int = 0,
    wait_sq_idx: SqPtr | None = None,
    s1_paddr: int | None = None,
    s1_kill: int = 0,
    paddr_high: int = PADDR_HIGH,
) -> LoadQuery:
    if sq_idx is None:
        sq_idx = SqPtr(0, 0, 1)
    if wait_sq_idx is None:
        wait_sq_idx = SqPtr()
    if s1_paddr is None:
        s1_paddr = paddr_for(vaddr, paddr_high)
    return LoadQuery(
        lane=lane,
        vaddr=vaddr,
        sq_idx=sq_idx,
        size=size,
        load_wait_bit=load_wait_bit,
        load_wait_strict=load_wait_strict,
        wait_sq_idx=wait_sq_idx,
        s1_paddr=s1_paddr,
        s1_kill=s1_kill,
    )


def make_ctrl(deq: SqPtr, upper: SqPtr | None = None) -> CtrlInfo:
    if upper is None:
        upper = deq_plus_64(deq)
    return CtrlInfo(deq_ptr=deq, physical_queue_upper=upper)


def apply_bank(env, bank: dict[int, StoreEntry]) -> None:
    prev = getattr(env, "_scenario_bank", {})
    for slot in set(prev) - set(bank):
        env.set_store(StoreEntry.idle(slot))
    for slot, entry in bank.items():
        if prev.get(slot) != entry:
            env.set_store(entry)
    env._scenario_bank = dict(bank)


def apply_unalign(env, entries: tuple[UnalignEntry, ...]) -> None:
    by_index = {
        0: UnalignEntry(index=0, valid=0),
        1: UnalignEntry(index=1, valid=0),
    }
    for entry in entries:
        by_index[entry.index] = entry
    prev = getattr(env, "_scenario_unalign", None)
    if prev == by_index:
        return
    for index in (0, 1):
        env.set_unalign(by_index[index])
    env._scenario_unalign = by_index


def assert_expected_response(response, expected: ExpectedResponse) -> None:
    assert response.valid == expected.valid
    assert response.forward_mask == expected.forward_mask
    assert response.forward_invalid == expected.forward_invalid
    assert response.match_invalid == expected.match_invalid
    assert response.addr_invalid_valid == expected.addr_invalid_valid
    assert response.data_invalid_valid == expected.data_invalid_valid
    if expected.addr_invalid_valid:
        assert response.addr_invalid == expected.addr_invalid
    if expected.data_invalid_valid:
        assert response.data_invalid == expected.data_invalid
    for index in range(FORWARD_BYTES):
        if (expected.forward_mask >> index) & 1:
            assert response.forward_data[index] == expected.forward_data[index]


async def run_single_query(
    env,
    query: LoadQuery,
    *,
    s0_ctrl: CtrlInfo,
    s1_ctrl: CtrlInfo | None = None,
    s2_ctrl: CtrlInfo | None = None,
    s1_bank: dict[int, StoreEntry] | None = None,
    s2_bank: dict[int, StoreEntry] | None = None,
    s1_unalign: tuple[UnalignEntry, ...] = (),
    source: str,
):
    s1_ctrl = s0_ctrl if s1_ctrl is None else s1_ctrl
    s2_ctrl = s1_ctrl if s2_ctrl is None else s2_ctrl
    s1_bank = {} if s1_bank is None else s1_bank
    s2_bank = s1_bank if s2_bank is None else s2_bank
    expected = forward_model_expected(
        query,
        s0_ctrl=s0_ctrl,
        s1_ctrl=s1_ctrl,
        s1_stores=s1_bank,
        s1_unalign=s1_unalign,
        s1_paddr=query.s1_paddr,
        s2_ctrl=s2_ctrl,
        s2_stores=s2_bank,
        source=source,
    )
    env.set_ctrl_info(s0_ctrl)
    apply_bank(env, s1_bank)
    apply_unalign(env, s1_unalign)
    handle = env.submit(query, expected)
    await env.step()  # S0 edge: query accepted
    assert handle.state == "accepted"
    env.set_ctrl_info(s1_ctrl)
    await env.step()  # S1 edge: selection snapshot
    env.set_ctrl_info(s2_ctrl)
    apply_bank(env, s2_bank)
    response = await env.receive(handle, timeout_cycles=1)  # S2 edge: checked response
    assert handle.state == "completed"
    assert_expected_response(response, expected)
    return handle, response, expected


@pytest.mark.scenario("S-AGE-DOMAIN")
async def test_s_age_domain(env):
    """S-AGE-DOMAIN: only in-domain addrValid=1 older store may be selected."""
    deq = SqPtr(0, 0, 0)
    ctrl = make_ctrl(deq)
    lane = 0

    # (a) in-domain candidate selected.
    store_a = make_store(0, data=data_bytes(0xA0))
    q = make_query(lane, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: store_a}, source="S-AGE-DOMAIN/in-domain"
    )
    assert resp.forward_invalid == 0 and resp.match_invalid == 0
    assert resp.data_invalid_valid == 0 and resp.forward_mask == 0x000F
    lane = (lane + 1) % LANE_COUNT

    # (b) already-dequeued slot before deqPtr excluded; only slot 2 in domain.
    deq2 = SqPtr(0, 0, 2)
    ctrl2 = make_ctrl(deq2)
    store_retired = make_store(1, data=data_bytes(0xB1))
    store_domain = make_store(2, data=data_bytes(0xB2))
    q = make_query(lane, sq_idx=SqPtr(0, 0, 3))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl2,
        s1_bank={1: store_retired, 2: store_domain},
        source="S-AGE-DOMAIN/retired-excluded",
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F
    lane = (lane + 1) % LANE_COUNT
    q = make_query(lane, sq_idx=SqPtr(0, 0, 3))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl2,
        s1_bank={1: store_retired},
        source="S-AGE-DOMAIN/retired-only-no-candidate",
    )
    assert resp.forward_mask == 0 and resp.data_invalid_valid == 0
    lane = (lane + 1) % LANE_COUNT

    # (c) younger slot beyond load excluded; slot 0 still selected when both exist.
    store_younger = make_store(2, data=data_bytes(0xC2))
    q = make_query(lane, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: store_a, 2: store_younger},
        source="S-AGE-DOMAIN/younger-excluded",
    )
    assert resp.forward_data[0] == exp.forward_data[0] == (data_bytes(0xA0) & 0xFF)
    lane = (lane + 1) % LANE_COUNT
    q = make_query(lane, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={2: store_younger},
        source="S-AGE-DOMAIN/younger-only-no-candidate",
    )
    assert resp.forward_mask == 0 and resp.data_invalid_valid == 0
    lane = (lane + 1) % LANE_COUNT

    # (d) addrValid=0 slot excluded while valid slot 1 in the same domain is selected.
    store_invalid = make_store(0, data=data_bytes(0xD0), addr_valid=0)
    store_valid = make_store(1, data=data_bytes(0xD1))
    q = make_query(lane, sq_idx=SqPtr(0, 0, 2))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: store_invalid, 1: store_valid},
        source="S-AGE-DOMAIN/addrValid0-excluded",
    )
    assert resp.forward_data[0] == exp.forward_data[0] == (data_bytes(0xD1) & 0xFF)
    lane = (lane + 1) % LANE_COUNT
    q = make_query(lane, sq_idx=SqPtr(0, 0, 2))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: store_invalid},
        source="S-AGE-DOMAIN/addrValid0-only-no-candidate",
    )
    assert resp.forward_mask == 0 and resp.data_invalid_valid == 0

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 7 and final.completed == 7 and final.cancelled == 0
    assert final.outstanding == 0 and final.failures == 0


@pytest.mark.scenario("S-AGE-OUT-OF-RANGE")
async def test_s_age_out_of_range(env):
    """S-AGE-OUT-OF-RANGE: load beyond upper trims domain to public upper mask."""
    deq = SqPtr(0, 0, 10)
    upper = ptr(sq_ptr_to_int(deq) + 60)  # legal lagging upper (60-slot window)
    ctrl = make_ctrl(deq, upper)
    # load 80 entries after deq (> upper key 60, <128): loadOutOfRange=1.
    load_idx = ptr(sq_ptr_to_int(deq) + 80)
    inside = make_store(15, data=data_bytes(0x31))
    outside = make_store(8, data=data_bytes(0x38))
    lane = 0
    q = make_query(lane, sq_idx=load_idx)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: inside, 8: outside},
        source="S-AGE-OUT-OF-RANGE/trim-outside-candidate",
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F
    assert resp.data_invalid_valid == 0 and resp.forward_invalid == 0
    lane = (lane + 1) % LANE_COUNT
    # Only outside-window slot present -> no candidate.
    q = make_query(lane, sq_idx=load_idx)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={8: outside},
        source="S-AGE-OUT-OF-RANGE/outside-only",
    )
    assert resp.forward_mask == 0 and resp.data_invalid_valid == 0
    lane = (lane + 1) % LANE_COUNT
    # Selected store dataValid=0 -> full SqPtr identity of selected in-window slot.
    inside_nodata = make_store(15, data=data_bytes(0x35), data_valid=0)
    q = make_query(lane, sq_idx=load_idx)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: inside_nodata, 8: outside},
        source="S-AGE-OUT-OF-RANGE/selected-identity",
    )
    assert resp.data_invalid_valid == 1
    assert resp.data_invalid == exp.data_invalid == slot_identity(deq, 15)
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 3 and final.completed == 3 and final.failures == 0


@pytest.mark.scenario("S-AGE-WRAP")
async def test_s_age_wrap(env):
    """S-AGE-WRAP: full SqPtr age across flag wrap, 64 slots and 128 endpoint."""
    # 1) Multi-turn wrap: deq in (0,1,50), load 100 entries later (beyond window).
    deq = ptr(114)
    upper = deq_plus_64(deq)
    ctrl = make_ctrl(deq, upper)
    load_idx = ptr((114 + 100) & 0xFF)
    bank = {
        55: make_store(55, data=data_bytes(0x55)),
        60: make_store(60, data=data_bytes(0x60)),
        5: make_store(5, data=data_bytes(0x05)),
    }
    q = make_query(0, sq_idx=load_idx)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank=bank,
        source="S-AGE-WRAP/two-segment-youngest",
    )
    assert resp.forward_data[0] == exp.forward_data[0] == (data_bytes(0x05) & 0xFF)

    # 2) First-flag wrap generation: deq=(1,1,50), load 20 entries later.
    deq2 = ptr(242)
    ctrl2 = make_ctrl(deq2)
    load2 = ptr((242 + 20) & 0xFF)
    bank2 = {
        63: make_store(63, data=data_bytes(0x63)),
        3: make_store(3, data=data_bytes(0x03), data_valid=0),
    }
    q = make_query(1, sq_idx=load2)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl2,
        s1_bank=bank2,
        source="S-AGE-WRAP/first-flag-wrap-identity",
    )
    assert resp.data_invalid_valid == 1
    assert resp.data_invalid == exp.data_invalid == SqPtr(0, 0, 3)

    # 2b) Two-segment slot-value wrap without first-flag change:
    # deq=(0,0,50), upper=(0,1,50), load=(0,1,10) (key 24).
    deq_seg = ptr(50)
    ctrl_seg = make_ctrl(deq_seg)
    load_seg = ptr(74)
    bank_seg = {0: make_store(0, data=data_bytes(0x70))}
    q = make_query(0, sq_idx=load_seg)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl_seg,
        s1_bank=bank_seg,
        source="S-AGE-WRAP/two-segment-slot-wrap",
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F
    assert resp.forward_data[0] == exp.forward_data[0] == (data_bytes(0x70) & 0xFF)

    # 3) 64-slot bank populated; sweep loads selecting youngest slots.
    deq3 = SqPtr(0, 0, 0)
    ctrl3 = make_ctrl(deq3)
    full_bank = {slot: make_store(slot, data=data_bytes(0x80 + slot)) for slot in range(64)}
    for lane, load_value in enumerate((8, 16, 32, 48, 63)):
        q = make_query(lane % 3, sq_idx=SqPtr(0, 0, load_value))
        _, resp, exp = await run_single_query(
            env,
            q,
            s0_ctrl=ctrl3,
            s1_bank=full_bank,
            source=f"S-AGE-WRAP/64-slot-sweep-{load_value}",
        )
        assert resp.forward_data[0] == exp.forward_data[0]

    # 4) 128 full-pool endpoint (inferred): load 128 entries after deq=(0,0,0).
    endpoint_load = ptr(128)
    q = make_query(0, sq_idx=endpoint_load)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl3,
        s1_bank=full_bank,
        source="S-AGE-WRAP/128-endpoint-inferred",
    )
    assert resp.forward_data[0] == exp.forward_data[0] == (data_bytes(0x80 + 63) & 0xFF)

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 9 and final.completed == 9 and final.failures == 0


@pytest.mark.scenario("S-SELECT-YOUNGEST")
async def test_s_select_youngest(env):
    """S-SELECT-YOUNGEST: youngest older store; not-ready youngest never falls back."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    bank = {
        0: make_store(0, data=data_bytes(0x10)),
        1: make_store(1, data=data_bytes(0x11)),
        2: make_store(2, data=data_bytes(0x12), data_valid=0),
        3: make_store(3, data=data_bytes(0x13)),
    }
    q = make_query(0, sq_idx=SqPtr(0, 0, 4))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank=bank, source="S-SELECT-YOUNGEST/youngest-ready"
    )
    assert resp.forward_data[0] == exp.forward_data[0] == (data_bytes(0x13) & 0xFF)

    # Youngest (slot 2) not ready; older ready slot 1 must not be forwarded.
    q = make_query(1, sq_idx=SqPtr(0, 0, 3))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank=bank,
        source="S-SELECT-YOUNGEST/youngest-not-ready",
    )
    assert resp.data_invalid_valid == 1
    assert resp.data_invalid == exp.data_invalid == SqPtr(0, 0, 2)
    assert resp.forward_data[0] == exp.forward_data[0] == (data_bytes(0x12) & 0xFF)

    # Wrapped two-segment candidates: youngest is in wrapped low segment.
    deq = ptr(124)  # (0,1,60)
    ctrl_wrap = make_ctrl(deq)
    wrap_bank = {
        61: make_store(61, data=data_bytes(0x61)),
        63: make_store(63, data=data_bytes(0x63)),
        2: make_store(2, data=data_bytes(0x02)),
    }
    q = make_query(2, sq_idx=SqPtr(1, 0, 5))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl_wrap,
        s1_bank=wrap_bank,
        source="S-SELECT-YOUNGEST/wrap-two-segments",
    )
    assert resp.forward_data[0] == exp.forward_data[0] == (data_bytes(0x02) & 0xFF)
    wrap_bank_nodata = dict(wrap_bank)
    wrap_bank_nodata[2] = make_store(2, data=data_bytes(0x02), data_valid=0)
    q = make_query(0, sq_idx=SqPtr(1, 0, 5))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl_wrap,
        s1_bank=wrap_bank_nodata,
        source="S-SELECT-YOUNGEST/wrap-youngest-not-ready",
    )
    assert resp.data_invalid_valid == 1
    assert resp.data_invalid == exp.data_invalid == SqPtr(1, 0, 2)
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 4 and final.completed == 4 and final.failures == 0


@pytest.mark.scenario("S-SELECT-MULTI")
async def test_s_select_multi(env):
    """S-SELECT-MULTI: multi-candidate partial coverage replays; full controls forward."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    # Group A: load [4,7]; younger slot 1 covers only [6,7].
    bank_a = {
        0: make_store(0, vaddr=0x1004, size=2, data=data_bytes(0xA0)),
        1: make_store(1, vaddr=0x1006, size=1, data=data_bytes(0xA1)),
    }
    q = make_query(0, vaddr=0x1004, size=2, sq_idx=SqPtr(0, 0, 2))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank=bank_a, source="S-SELECT-MULTI/groupA-partial"
    )
    assert resp.forward_invalid == 1 and resp.match_invalid == 0
    assert resp.forward_mask == exp.forward_mask

    # Group B: single candidate full coverage control.
    q = make_query(1, vaddr=0x1004, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: bank_a[0]},
        source="S-SELECT-MULTI/groupB-single-full",
    )
    assert resp.forward_invalid == 0 and resp.match_invalid == 0
    assert resp.forward_mask == 0x00F0

    # Group C: multiple candidates, youngest fully covers.
    bank_c = {
        0: make_store(0, vaddr=0x1004, size=2, data=data_bytes(0xC0)),
        1: make_store(1, vaddr=0x1004, size=2, data=data_bytes(0xC1)),
    }
    q = make_query(2, vaddr=0x1004, size=2, sq_idx=SqPtr(0, 0, 2))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank=bank_c, source="S-SELECT-MULTI/groupC-multi-full"
    )
    assert resp.forward_invalid == 0 and resp.match_invalid == 0
    assert resp.forward_data[4] == exp.forward_data[4] == (data_bytes(0xC1) & 0xFF)
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 3 and final.completed == 3 and final.failures == 0


@pytest.mark.scenario("S-BYTE-ROTATE")
async def test_s_byte_rotate(env):
    """S-BYTE-ROTATE: directed 16 offsets x {1,2,4,8,16} byte rotation grid."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    size_for_length = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4}
    count = 0
    for offset in range(16):
        for length in (1, 2, 4, 8, 16):
            size = size_for_length[length]
            vaddr = BASE_VADDR + offset
            cross = 1 if offset + length > 16 else 0
            store = make_store(
                0,
                vaddr=vaddr,
                size=size,
                byte_mask=(1 << length) - 1,
                data=data_bytes(0x40 + offset * 7 + length),
                cross_16_byte=cross,
            )
            q = make_query(
                count % LANE_COUNT,
                vaddr=vaddr,
                size=size,
                sq_idx=SqPtr(0, 0, 1),
            )
            _, resp, exp = await run_single_query(
                env,
                q,
                s0_ctrl=ctrl,
                s1_bank={0: store},
                source=f"S-BYTE-ROTATE/off{offset}-len{length}",
            )
            assert resp.forward_mask == exp.forward_mask
            assert resp.forward_invalid == 0 and resp.match_invalid == 0
            count += 1
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 80 and final.completed == 80 and final.failures == 0


@pytest.mark.scenario("S-SIZE-DOMAIN")
async def test_s_size_domain_sizes_0_to_3(env):
    """S-SIZE-DOMAIN: size 0..3 map to 1/2/4/8 byte ranges (independent compare)."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    for size in range(4):
        store = make_store(0, vaddr=BASE_VADDR, size=size, data=data_bytes(0x50 + size))
        q = make_query(size % LANE_COUNT, vaddr=BASE_VADDR, size=size, sq_idx=SqPtr(0, 0, 1))
        _, resp, exp = await run_single_query(
            env,
            q,
            s0_ctrl=ctrl,
            s1_bank={0: store},
            source=f"S-SIZE-DOMAIN/size{size}",
        )
        assert resp.forward_mask == exp.forward_mask
        assert resp.forward_mask == (1 << SIZE_BYTES[size]) - 1
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 4 and final.completed == 4 and final.failures == 0


@pytest.mark.scenario("S-SIZE-DOMAIN")
@pytest.mark.uncertain(
    reason="MemorySize 4..7=16B encoding is inferred pending MemCommon.scala (FWD-ENCODING-OPEN)",
    reference="ut_project/docs/spec/verification/ForwardModule.md",
)
async def test_s_size_domain_sizes_4_to_7_inferred(env):
    """S-SIZE-DOMAIN: size 4..7 executed under inferred 16B encoding (gap)."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    for size in range(4, 8):
        store = make_store(
            0,
            vaddr=BASE_VADDR,
            size=size,
            byte_mask=0xFFFF,
            data=data_bytes(0x60 + size),
        )
        q = make_query(size % LANE_COUNT, vaddr=BASE_VADDR, size=size, sq_idx=SqPtr(0, 0, 1))
        _, resp, exp = await run_single_query(
            env,
            q,
            s0_ctrl=ctrl,
            s1_bank={0: store},
            source=f"S-SIZE-DOMAIN/size{size}-inferred",
        )
        assert resp.forward_mask == exp.forward_mask
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 4 and final.completed == 4 and final.failures == 0


@pytest.mark.scenario("S-CROSS-16B")
async def test_s_cross_16b(env):
    """S-CROSS-16B: same-page next-16B hit, non-cross control and page-tag controls."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    # Cross-segment hit: store block k=0 byteStart=12 size=8B cross16Byte=1;
    # load in block k+1=1 at byteStart 0 size=4B.
    cross_store = make_store(
        0,
        vaddr=BASE_VADDR + 0x0C,
        size=3,
        byte_mask=0x00FF,
        data=data_bytes(0x71),
        cross_16_byte=1,
    )
    q = make_query(0, vaddr=BASE_VADDR + 0x10, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: cross_store}, source="S-CROSS-16B/next16-hit"
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F
    assert resp.forward_invalid == 0 and resp.match_invalid == 0

    # Shortened non-crossing control: store range [12,15], no next-16B candidate.
    short_store = make_store(
        0,
        vaddr=BASE_VADDR + 0x0C,
        size=2,
        byte_mask=0x000F,
        data=data_bytes(0x72),
        cross_16_byte=0,
    )
    q = make_query(1, vaddr=BASE_VADDR + 0x10, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: short_store}, source="S-CROSS-16B/shortened-control"
    )
    assert resp.forward_mask == 0 and resp.data_invalid_valid == 0
    assert resp.forward_invalid == 0 and resp.match_invalid == 0

    # Different 4KB page tag negative control (store VA page tag 2, load tag 1).
    other_page_store = make_store(
        0,
        vaddr=0x200C,
        size=3,
        byte_mask=0x00FF,
        data=data_bytes(0x73),
        paddr_high=OTHER_PADDR_HIGH,
        cross_16_byte=1,
    )
    q = make_query(2, vaddr=BASE_VADDR + 0x10, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: other_page_store}, source="S-CROSS-16B/page-tag-control"
    )
    assert resp.forward_mask == 0 and resp.match_invalid == 0 and resp.forward_invalid == 0

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 3 and final.completed == 3 and final.failures == 0


@pytest.mark.scenario("S-CROSS-16B")
async def test_s_cross_16b_page_boundary_no_carry(env):
    """S-CROSS-16B page-boundary control: cross-page tag must not long-carry.

    Store sits at the last 16B block of page tag 1 (vaddr 0x1FF1, byteStart 1,
    16B range, cross16Byte=1); load is in page tag 2 at 16B block 0 (vaddr
    0x2000, 4B). Independent page-tag model expects no VA/PA match, mask=0 and
    matchInvalid=0. Any matchInvalid=1 here is a real RTL long-carry failure
    (static candidate S-PADDR-NEXT16-CARRY) and is retained as FAIL.
    """
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    boundary_store = make_store(
        0,
        vaddr=0x1FF1,
        size=4,
        byte_mask=0xFFFF,
        data=data_bytes(0x74),
        paddr_high=PADDR_HIGH,
        cross_16_byte=1,
    )
    q = make_query(
        0,
        vaddr=0x2000,
        size=2,
        sq_idx=SqPtr(0, 0, 1),
        s1_paddr=paddr_for(0x2000, OTHER_PADDR_HIGH),
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: boundary_store},
        source="S-CROSS-16B/page-boundary-no-carry",
    )
    assert resp.forward_mask == 0 and resp.match_invalid == 0 and resp.forward_invalid == 0


@pytest.mark.scenario("S-CROSS-PAGE")
async def test_s_cross_page(env):
    """S-CROSS-PAGE: older valid UQ page requests replay; four negative classes."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    store = make_store(0, vaddr=BASE_VADDR, size=2, data=data_bytes(0x81))
    bank = {0: store}
    load_sq = SqPtr(0, 0, 5)
    s1_paddr = paddr_for(BASE_VADDR)
    q = make_query(0, vaddr=BASE_VADDR, size=2, sq_idx=load_sq)
    # Older valid matching page on each UQ entry -> forwardInvalid=1.
    for item in (0, 1):
        entry = UnalignEntry(index=item, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 4), valid=1)
        _, resp, exp = await run_single_query(
            env,
            q,
            s0_ctrl=ctrl,
            s1_bank=bank,
            s1_unalign=(entry,),
            source=f"S-CROSS-PAGE/older-valid-item{item}",
        )
        assert resp.forward_invalid == 1 and exp.forward_invalid == 1
        assert resp.match_invalid == 0

    negatives = (
        ("invalid", UnalignEntry(index=0, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 4), valid=0)),
        ("younger", UnalignEntry(index=1, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 6), valid=1)),
        ("wrong-sq", UnalignEntry(index=0, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 5), valid=1)),
        (
            "addr-mismatch",
            UnalignEntry(index=1, paddr=paddr_for(BASE_VADDR, OTHER_PADDR_HIGH), sq_idx=SqPtr(0, 0, 4), valid=1),
        ),
    )
    for label, entry in negatives:
        _, resp, exp = await run_single_query(
            env,
            make_query(1, vaddr=BASE_VADDR, size=2, sq_idx=load_sq),
            s0_ctrl=ctrl,
            s1_bank=bank,
            s1_unalign=(entry,),
            source=f"S-CROSS-PAGE/negative-{label}",
        )
        assert resp.forward_invalid == 0 and exp.forward_invalid == 0
        assert resp.forward_mask == exp.forward_mask == 0x000F
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 6 and final.completed == 6 and final.failures == 0


@pytest.mark.scenario("S-VAPA-ALIAS-SAFETY")
async def test_s_vapa_alias_safety(env):
    """S-VAPA-ALIAS-SAFETY: younger physical alias blocks safe old-value completion."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    load_sq = SqPtr(0, 0, 2)
    # Positive: VA1 old slot0 and VA2 younger slot1 physically alias same PA/range.
    old_va1 = make_store(0, vaddr=0x100C, size=2, data=data_bytes(0xA1))
    alias_va2 = make_store(1, vaddr=0x200C, size=2, data=data_bytes(0xA2))
    q = make_query(0, vaddr=0x100C, size=2, sq_idx=load_sq)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: old_va1, 1: alias_va2},
        source="S-VAPA-ALIAS-SAFETY/same-word-alias",
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1
    assert resp.forward_invalid == 0

    # Cross-word alias: VA2 store crosses 16B and overlaps the old VA1 byte range.
    cross_alias = make_store(
        1, vaddr=0x200E, size=3, data=data_bytes(0xA4), cross_16_byte=1
    )
    q = make_query(1, vaddr=0x100C, size=2, sq_idx=load_sq)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: old_va1, 1: cross_alias},
        source="S-VAPA-ALIAS-SAFETY/cross-word-alias",
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1

    # Negative control: younger store at different PA is not an alias.
    non_alias = make_store(1, vaddr=0x2010, size=2, data=data_bytes(0xA5))
    q = make_query(2, vaddr=0x100C, size=2, sq_idx=load_sq)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: old_va1, 1: non_alias},
        source="S-VAPA-ALIAS-SAFETY/non-alias-control",
    )
    assert resp.match_invalid == 0 and resp.forward_invalid == 0
    assert resp.forward_data[12] == exp.forward_data[12]

    # Negative control: alias is younger than load (outside candidate domain).
    q = make_query(0, vaddr=0x100C, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: old_va1, 1: alias_va2},
        source="S-VAPA-ALIAS-SAFETY/younger-than-load-control",
    )
    assert resp.match_invalid == 0 and resp.forward_invalid == 0

    # Negative control: alias slot addrValid=0 does not participate.
    invalid_alias = make_store(
        1, vaddr=0x200C, size=2, data=data_bytes(0xA6), addr_valid=0
    )
    q = make_query(1, vaddr=0x100C, size=2, sq_idx=load_sq)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: old_va1, 1: invalid_alias},
        source="S-VAPA-ALIAS-SAFETY/invalid-alias-control",
    )
    assert resp.match_invalid == 0 and resp.forward_invalid == 0
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 5 and final.completed == 5 and final.failures == 0


@pytest.mark.scenario("S-WAIT-STRICT")
async def test_s_wait_strict(env):
    """S-WAIT-STRICT: strict waits for older addrValid=0 or out-of-range load."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    load_sq = SqPtr(0, 0, 2)
    # strict with an older addrValid=0 store (slot 0) and a valid candidate slot 1.
    invalid_store = make_store(0, data=data_bytes(0xB0), addr_valid=0)
    valid_store = make_store(1, data=data_bytes(0xB1))
    q = make_query(0, sq_idx=load_sq, load_wait_strict=1)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: invalid_store, 1: valid_store},
        source="S-WAIT-STRICT/strict-older-addrValid0",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == sq_ptr_dec(load_sq)
    assert resp.forward_data[0] == exp.forward_data[0]

    # Late addrValid (changed at S2) must not release strict wait sampled at S1.
    q = make_query(1, sq_idx=load_sq, load_wait_strict=1)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: invalid_store, 1: valid_store},
        s2_bank={0: make_store(0, data=data_bytes(0xB0), addr_valid=1), 1: valid_store},
        source="S-WAIT-STRICT/late-addrValid-s1-sampled",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == sq_ptr_dec(load_sq)

    # strict with loadOutOfRange=1 (load 80 after deq, upper at key 60).
    deq = SqPtr(0, 0, 10)
    upper = ptr(sq_ptr_to_int(deq) + 60)
    ctrl_range = make_ctrl(deq, upper)
    load_range = ptr(sq_ptr_to_int(deq) + 80)
    store_in = make_store(15, data=data_bytes(0xB5))
    q = make_query(2, sq_idx=load_range, load_wait_strict=1)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl_range,
        s1_bank={15: store_in},
        source="S-WAIT-STRICT/load-out-of-range",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == sq_ptr_dec(load_range)

    # strict no-wait control: all older stores addrValid=1, in-range load.
    q = make_query(0, sq_idx=load_sq, load_wait_strict=1, load_wait_bit=1)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: make_store(0, data=data_bytes(0xB8)), 1: valid_store},
        source="S-WAIT-STRICT/all-valid-no-wait",
    )
    assert resp.addr_invalid_valid == 0 and exp.addr_invalid_valid == 0
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 4 and final.completed == 4 and final.failures == 0


@pytest.mark.scenario("S-WAIT-PRECISE")
async def test_s_wait_precise(env):
    """S-WAIT-PRECISE: precise MDP retired/in-window/out-of-window and live S2."""
    deq = SqPtr(0, 0, 10)
    upper = deq_plus_64(deq)
    ctrl = make_ctrl(deq, upper)
    load_sq = SqPtr(0, 0, 20)
    candidate = make_store(15, data=data_bytes(0xC5))
    idle_wait0 = make_store(20, data=data_bytes(0xC0), addr_valid=0)
    idle_wait1 = make_store(20, data=data_bytes(0xC0), addr_valid=1)

    # Retired wait target (< deqPtr): no wait.
    q = make_query(
        0,
        sq_idx=load_sq,
        load_wait_bit=1,
        wait_sq_idx=SqPtr(0, 0, 5),
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: candidate},
        source="S-WAIT-PRECISE/retired-no-wait",
    )
    assert resp.addr_invalid_valid == 0 and exp.addr_invalid_valid == 0

    # In-window wait target with addrValid=0 -> wait with waitSqIdx identity.
    wait_in = SqPtr(0, 0, 20)
    q = make_query(
        1,
        sq_idx=load_sq,
        load_wait_bit=1,
        wait_sq_idx=wait_in,
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: candidate, 20: idle_wait0},
        source="S-WAIT-PRECISE/in-window-addrValid0",
    )
    assert resp.addr_invalid_valid == 1 and resp.addr_invalid == wait_in

    # In-window wait target with addrValid=1 -> no wait.
    q = make_query(2, sq_idx=load_sq, load_wait_bit=1, wait_sq_idx=wait_in)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: candidate, 20: idle_wait1},
        source="S-WAIT-PRECISE/in-window-addrValid1",
    )
    assert resp.addr_invalid_valid == 0

    # Out-of-window wait target -> wait with waitSqIdx identity.
    wait_out = SqPtr(0, 1, 30)
    q = make_query(0, sq_idx=load_sq, load_wait_bit=1, wait_sq_idx=wait_out)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: candidate, 20: idle_wait0},
        source="S-WAIT-PRECISE/out-of-window",
    )
    assert resp.addr_invalid_valid == 1 and resp.addr_invalid == wait_out

    # strict=1 masks precise path: all older slots addrValid=1 -> strict no-wait.
    strict_bank = {
        slot: make_store(slot, vaddr=0x3000, addr_valid=1) for slot in range(10, 20)
    }
    strict_bank[15] = candidate
    strict_bank[20] = idle_wait0
    q = make_query(
        1,
        sq_idx=load_sq,
        load_wait_bit=1,
        load_wait_strict=1,
        wait_sq_idx=wait_in,
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank=strict_bank,
        source="S-WAIT-PRECISE/strict-masks-precise",
    )
    assert resp.addr_invalid_valid == 0

    # loadWaitBit=0: no precise wait even for out-of-window target.
    q = make_query(
        2,
        sq_idx=load_sq,
        load_wait_bit=0,
        wait_sq_idx=wait_out,
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: candidate, 20: idle_wait0},
        source="S-WAIT-PRECISE/loadWaitBit0",
    )
    assert resp.addr_invalid_valid == 0

    # Live S2 update: addrValid 0->1 during S2 valid cycle removes wait.
    q = make_query(0, sq_idx=load_sq, load_wait_bit=1, wait_sq_idx=wait_in)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: candidate, 20: idle_wait0},
        s2_bank={15: candidate, 20: idle_wait1},
        source="S-WAIT-PRECISE/live-addrValid-0-to-1",
    )
    assert resp.addr_invalid_valid == 0

    # Live S2 update: addrValid 1->0 during S2 valid cycle creates wait.
    q = make_query(1, sq_idx=load_sq, load_wait_bit=1, wait_sq_idx=wait_in)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={15: candidate, 20: idle_wait1},
        s2_bank={15: candidate, 20: idle_wait0},
        source="S-WAIT-PRECISE/live-addrValid-1-to-0",
    )
    assert resp.addr_invalid_valid == 1 and resp.addr_invalid == wait_in

    # Live S2 ctrlInfo update retires the wait target -> no wait.
    wait_retire = SqPtr(0, 0, 12)
    ctrl_retire = make_ctrl(SqPtr(0, 0, 15))
    q = make_query(
        2,
        sq_idx=load_sq,
        load_wait_bit=1,
        wait_sq_idx=wait_retire,
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s2_ctrl=ctrl_retire,
        s1_bank={15: candidate, 12: idle_wait0},
        source="S-WAIT-PRECISE/live-deq-retire",
    )
    assert resp.addr_invalid_valid == 0

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 9 and final.completed == 9 and final.failures == 0


@pytest.mark.scenario("S-WAIT-IDENTITY-ADDR")
async def test_s_wait_identity_addr(env):
    """S-WAIT-IDENTITY-ADDR: full SqPtr identity for strict/non-strict addrInvalid."""
    deq = ptr(124)  # (0,1,60)
    upper = deq_plus_64(deq)  # (1,0,60) crosses first_flag
    ctrl = make_ctrl(deq, upper)
    load_sq = ptr(138)  # (1,0,10), key 14 in window
    valid_candidate = make_store(6, data=data_bytes(0xD6))
    invalid_slot5 = make_store(5, data=data_bytes(0xD5), addr_valid=0)

    # a) strict=1 with older addrValid=0; identity loadSqIdx-1 across flag.
    q = make_query(0, sq_idx=load_sq, load_wait_strict=1)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={5: invalid_slot5},
        source="S-WAIT-IDENTITY-ADDR/strict-cross-flag",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == sq_ptr_dec(load_sq) == SqPtr(1, 0, 9)

    # b) non-strict in-window low-segment target identity = waitSqIdx.
    wait_low = SqPtr(1, 0, 5)
    q = make_query(1, sq_idx=load_sq, load_wait_bit=1, wait_sq_idx=wait_low)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={5: invalid_slot5, 6: valid_candidate},
        source="S-WAIT-IDENTITY-ADDR/non-strict-low-segment",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == wait_low
    assert resp.forward_data[0] == exp.forward_data[0]

    # c) non-strict out-of-window target identity = waitSqIdx (cross generation).
    wait_out = SqPtr(1, 1, 5)
    q = make_query(2, sq_idx=load_sq, load_wait_bit=1, wait_sq_idx=wait_out)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={6: valid_candidate},
        source="S-WAIT-IDENTITY-ADDR/non-strict-out-of-window",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == wait_out

    # d) load <128 from deq but outside physical window; strict identity loadSqIdx-1.
    load_range = ptr((124 + 100) & 0xFF)  # (1,1,32), key 100 > 64
    q = make_query(0, sq_idx=load_range, load_wait_strict=1)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={},
        source="S-WAIT-IDENTITY-ADDR/outside-window-strict",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == sq_ptr_dec(load_range)

    # e) non-strict high-segment in-window target identity = waitSqIdx.
    wait_high = SqPtr(0, 1, 63)
    invalid_high = make_store(63, data=data_bytes(0xD9), addr_valid=0)
    q = make_query(1, sq_idx=load_sq, load_wait_bit=1, wait_sq_idx=wait_high)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={63: invalid_high, 6: valid_candidate},
        source="S-WAIT-IDENTITY-ADDR/non-strict-high-segment",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == wait_high

    # f) low-segment identity with same first_flag boundary (first_flag unchanged):
    # deq=(0,0,50), upper=(0,1,50); waitSqIdx=(0,1,5) value 5 < deq.value=50.
    deq_seg2 = ptr(50)
    upper_seg2 = ptr(114)
    ctrl_seg2 = make_ctrl(deq_seg2, upper_seg2)
    load_seg2 = ptr(84)  # (0,1,20), key 34 inside physical window
    wait_low2 = ptr(69)  # (0,1,5)
    seg_bank = {
        5: make_store(5, data=data_bytes(0xDB), addr_valid=0),
        15: make_store(15, data=data_bytes(0xDC)),
    }
    q = make_query(0, sq_idx=load_seg2, load_wait_bit=1, wait_sq_idx=wait_low2)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl_seg2,
        s1_bank=seg_bank,
        source="S-WAIT-IDENTITY-ADDR/non-strict-low-segment-no-flag-cross",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == wait_low2

    # g) high-segment identity with same first_flag boundary: value 55 >= 50.
    wait_high2 = ptr(55)  # (0,0,55)
    seg_bank_high = {
        55: make_store(55, data=data_bytes(0xDD), addr_valid=0),
        15: make_store(15, data=data_bytes(0xDE)),
    }
    q = make_query(1, sq_idx=load_seg2, load_wait_bit=1, wait_sq_idx=wait_high2)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl_seg2,
        s1_bank=seg_bank_high,
        source="S-WAIT-IDENTITY-ADDR/non-strict-high-segment-no-flag-cross",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == wait_high2

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 7 and final.completed == 7 and final.failures == 0


@pytest.mark.scenario("S-CBO-ZERO")
@pytest.mark.uncertain(
    reason="CboType zero encoding (cboType==3) is inferred pending MemCommon.scala (FWD-ENCODING-OPEN)",
    reference="ut_project/docs/spec/verification/ForwardModule.md",
)
async def test_s_cbo_zero(env):
    """S-CBO-ZERO: inferred CBO.zero same-cacheline zero forward and dataValid=0 control."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    cbo_zero = make_store(
        0,
        vaddr=BASE_VADDR,
        size=4,
        byte_mask=0xFFFF,
        data=0,
        data_valid=1,
        addr_valid=1,
        is_cbo=1,
        cbo_type=3,
    )
    q = make_query(0, vaddr=BASE_VADDR + 0x10, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: cbo_zero},
        source="S-CBO-ZERO/zero-forward-inferred",
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F
    assert all(resp.forward_data[i] == 0 for i in range(4))
    assert resp.forward_invalid == 0 and resp.data_invalid_valid == 0

    cbo_zero_nodata = make_store(
        0,
        vaddr=BASE_VADDR,
        size=4,
        byte_mask=0xFFFF,
        data=0,
        data_valid=0,
        addr_valid=1,
        is_cbo=1,
        cbo_type=3,
    )
    q = make_query(1, vaddr=BASE_VADDR + 0x10, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: cbo_zero_nodata},
        source="S-CBO-ZERO/dataValid0-control-inferred",
    )
    assert resp.data_invalid_valid == 1
    assert resp.data_invalid == exp.data_invalid == SqPtr(0, 0, 0)
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 2 and final.completed == 2 and final.failures == 0


@pytest.mark.scenario("S-CBO-OTHER")
@pytest.mark.uncertain(
    reason="CboType non-zero encoding (cboType!=3) is inferred pending MemCommon.scala (FWD-ENCODING-OPEN)",
    reference="ut_project/docs/spec/verification/ForwardModule.md",
)
async def test_s_cbo_other(env):
    """S-CBO-OTHER: inferred non-zero CBO requests replay; normal store control forwards."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    cbo_other = make_store(
        0,
        vaddr=BASE_VADDR,
        size=4,
        byte_mask=0xFFFF,
        data=data_bytes(0xE0),
        data_valid=1,
        addr_valid=1,
        is_cbo=1,
        cbo_type=1,
    )
    q = make_query(0, vaddr=BASE_VADDR + 0x10, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: cbo_other},
        source="S-CBO-OTHER/nonzero-replay-inferred",
    )
    assert resp.forward_invalid == 1 and exp.forward_invalid == 1
    assert resp.data_invalid_valid == 1
    assert resp.data_invalid == exp.data_invalid == SqPtr(0, 0, 0)
    assert resp.match_invalid == 0

    normal_store = make_store(
        0,
        vaddr=BASE_VADDR,
        size=2,
        byte_mask=0x000F,
        data=data_bytes(0xE1),
        data_valid=1,
        addr_valid=1,
        is_cbo=0,
        cbo_type=0,
    )
    q = make_query(1, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: normal_store},
        source="S-CBO-OTHER/normal-store-control",
    )
    assert resp.forward_invalid == 0 and resp.data_invalid_valid == 0
    assert resp.forward_mask == exp.forward_mask == 0x000F
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 2 and final.completed == 2 and final.failures == 0


@pytest.mark.scenario("S-UQ")
async def test_s_uq(env):
    """S-UQ: older valid UQ page replays; invalid/younger/wrong-SQ/mismatch controls."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    store = make_store(0, vaddr=BASE_VADDR, size=2, data=data_bytes(0xF0))
    bank = {0: store}
    load_sq = SqPtr(0, 0, 5)
    s1_paddr = paddr_for(BASE_VADDR)
    q = make_query(0, vaddr=BASE_VADDR, size=2, sq_idx=load_sq)

    # Positive older valid matching page on both UQ input entries.
    for item in (0, 1):
        entry = UnalignEntry(index=item, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 4), valid=1)
        _, resp, exp = await run_single_query(
            env,
            q,
            s0_ctrl=ctrl,
            s1_bank=bank,
            s1_unalign=(entry,),
            source=f"S-UQ/older-valid-item{item}",
        )
        assert resp.forward_invalid == 1
        assert resp.forward_mask == exp.forward_mask == 0x000F

    # Negative classes across both UQ input entries.
    mismatch_paddr = paddr_for(BASE_VADDR, OTHER_PADDR_HIGH)
    negatives = (
        (0, "invalid", UnalignEntry(index=0, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 4), valid=0)),
        (1, "invalid", UnalignEntry(index=1, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 4), valid=0)),
        (0, "younger", UnalignEntry(index=0, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 6), valid=1)),
        (1, "younger", UnalignEntry(index=1, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 6), valid=1)),
        (0, "wrong-sq", UnalignEntry(index=0, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 5), valid=1)),
        (1, "wrong-sq", UnalignEntry(index=1, paddr=s1_paddr, sq_idx=SqPtr(0, 0, 5), valid=1)),
        (0, "addr-mismatch", UnalignEntry(index=0, paddr=mismatch_paddr, sq_idx=SqPtr(0, 0, 4), valid=1)),
        (1, "addr-mismatch", UnalignEntry(index=1, paddr=mismatch_paddr, sq_idx=SqPtr(0, 0, 4), valid=1)),
    )
    for lane, label, entry in negatives:
        _, resp, exp = await run_single_query(
            env,
            make_query(lane, vaddr=BASE_VADDR, size=2, sq_idx=load_sq),
            s0_ctrl=ctrl,
            s1_bank=bank,
            s1_unalign=(entry,),
            source=f"S-UQ/negative-{label}-item{entry.index}",
        )
        assert resp.forward_invalid == 0
        assert resp.forward_mask == exp.forward_mask == 0x000F
        assert resp.forward_data[0] == exp.forward_data[0]
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 10 and final.completed == 10 and final.failures == 0


@pytest.mark.scenario("S-LIVE-S2")
async def test_s_live_s2(env):
    """S-LIVE-S2: S1 snapshot data/mask vs S2 live CAM/MDP and strict S1 sampling."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    store_a = make_store(0, vaddr=BASE_VADDR, size=2, byte_mask=0x000F, data=data_bytes(0x21))
    q = make_query(0, sq_idx=SqPtr(0, 0, 1))

    # a) Snapshot data/mask hold: S2 changes to data/mask do not alter output.
    store_a_changed = make_store(
        0, vaddr=BASE_VADDR, size=2, byte_mask=0x00F0, data=data_bytes(0x71)
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: store_a},
        s2_bank={0: store_a_changed},
        source="S-LIVE-S2/snapshot-data-mask-hold",
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F
    assert resp.forward_data[:4] == tuple(
        (data_bytes(0x21) >> (8 * i)) & 0xFF for i in range(4)
    )

    # b) Live S2 paddr update changes physical CAM -> matchInvalid=1.
    store_a_pa_changed = make_store(
        0,
        vaddr=BASE_VADDR,
        size=2,
        byte_mask=0x000F,
        data=data_bytes(0x21),
        paddr_high=OTHER_PADDR_HIGH,
    )
    q = make_query(1, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: store_a},
        s2_bank={0: store_a_pa_changed},
        source="S-LIVE-S2/live-paddr-matchInvalid",
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1
    assert resp.forward_mask == exp.forward_mask == 0x000F

    # c) Live S2 isCbo update on an overlapping non-VA candidate -> matchInvalid=1.
    other = make_store(1, vaddr=BASE_VADDR + 0x10, size=2, data=data_bytes(0x22), is_cbo=0)
    other_cbo = make_store(
        1, vaddr=BASE_VADDR + 0x10, size=2, data=data_bytes(0x22), is_cbo=1
    )
    q = make_query(2, sq_idx=SqPtr(0, 0, 2))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: store_a, 1: other},
        s2_bank={0: store_a, 1: other_cbo},
        source="S-LIVE-S2/live-isCbo-matchInvalid",
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1

    # d) Live S2 cross16Byte update creates a physical next-16B match -> matchInvalid=1.
    load_next = make_query(0, vaddr=BASE_VADDR + 0x10, size=2, sq_idx=SqPtr(0, 0, 2))
    cand_next = make_store(0, vaddr=BASE_VADDR + 0x10, size=2, data=data_bytes(0x23))
    prev_block = make_store(
        1, vaddr=BASE_VADDR, size=2, data=data_bytes(0x24), cross_16_byte=0
    )
    prev_block_cross = make_store(
        1, vaddr=BASE_VADDR, size=2, data=data_bytes(0x24), cross_16_byte=1
    )
    _, resp, exp = await run_single_query(
        env,
        load_next,
        s0_ctrl=ctrl,
        s1_bank={0: cand_next, 1: prev_block},
        s2_bank={0: cand_next, 1: prev_block_cross},
        source="S-LIVE-S2/live-cross16-matchInvalid",
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1

    # e) Live S2 addrValid update changes non-strict precise MDP wait.
    deq = SqPtr(0, 0, 10)
    ctrl10 = make_ctrl(deq)
    load20 = SqPtr(0, 0, 20)
    cand15 = make_store(15, data=data_bytes(0x25))
    wait_slot_valid = make_store(20, data=data_bytes(0x26), addr_valid=1)
    wait_slot_invalid = make_store(20, data=data_bytes(0x26), addr_valid=0)
    q = make_query(
        1,
        sq_idx=load20,
        load_wait_bit=1,
        wait_sq_idx=SqPtr(0, 0, 20),
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl10,
        s1_bank={15: cand15, 20: wait_slot_valid},
        s2_bank={15: cand15, 20: wait_slot_invalid},
        source="S-LIVE-S2/live-precise-addrValid",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == SqPtr(0, 0, 20)

    # f) Live S2 deqPtr update retires precise MDP target.
    q = make_query(
        2,
        sq_idx=load20,
        load_wait_bit=1,
        wait_sq_idx=SqPtr(0, 0, 12),
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl10,
        s2_ctrl=make_ctrl(SqPtr(0, 0, 15)),
        s1_bank={15: cand15, 12: wait_slot_invalid},
        source="S-LIVE-S2/live-deqPtr-precise",
    )
    assert resp.addr_invalid_valid == 0

    # g) Strict wait is sampled at S1: addrValid 0->1 at S2 keeps wait=1.
    q = make_query(0, sq_idx=SqPtr(0, 0, 2), load_wait_strict=1)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: make_store(0, addr_valid=0), 1: make_store(1, data=data_bytes(0x27))},
        s2_bank={0: make_store(0, addr_valid=1), 1: make_store(1, data=data_bytes(0x27))},
        source="S-LIVE-S2/strict-s1-sampled-wait",
    )
    assert resp.addr_invalid_valid == 1
    assert resp.addr_invalid == exp.addr_invalid == sq_ptr_dec(SqPtr(0, 0, 2))

    # h) Strict wait is sampled at S1: addrValid 1->0 at S2 keeps wait=0.
    q = make_query(1, sq_idx=SqPtr(0, 0, 2), load_wait_strict=1)
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={
            0: make_store(0, data=data_bytes(0x28)),
            1: make_store(1, data=data_bytes(0x29)),
        },
        s2_bank={
            0: make_store(0, data=data_bytes(0x28), addr_valid=0),
            1: make_store(1, data=data_bytes(0x29)),
        },
        source="S-LIVE-S2/strict-s1-sampled-no-wait",
    )
    assert resp.addr_invalid_valid == 0

    # i) Live S2 physicalQueueUpper-only update (legal one-cycle lag):
    # deq advances to 15; upper stays 74 at S1 then catches up to 79 at S2.
    deq_adv = SqPtr(0, 0, 15)
    upper_lag = ptr(74)  # old deq 10 + 64
    upper_new = ptr(79)  # new deq 15 + 64
    ctrl_s0_i = make_ctrl(SqPtr(0, 0, 10), upper_lag)
    ctrl_s1_i = make_ctrl(deq_adv, upper_lag)
    ctrl_s2_i = make_ctrl(deq_adv, upper_new)
    wait_upper = ptr(75)  # (0,1,11): out at S1 upper 74, in at S2 upper 79
    cand15 = make_store(15, data=data_bytes(0x2A))
    wait_slot11 = make_store(11, data=data_bytes(0x2B), addr_valid=1)
    q = make_query(
        0, sq_idx=SqPtr(0, 0, 20), load_wait_bit=1, wait_sq_idx=wait_upper
    )
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl_s0_i,
        s1_ctrl=ctrl_s1_i,
        s2_ctrl=ctrl_s2_i,
        s1_bank={15: cand15, 11: wait_slot11},
        source="S-LIVE-S2/live-upper-only",
    )
    assert resp.addr_invalid_valid == 0 and exp.addr_invalid_valid == 0
    assert resp.forward_mask == exp.forward_mask == 0x000F

    # j) S1 snapshot data hold: only data changes at S2 (mask unchanged).
    store_a_data_changed = make_store(
        0, vaddr=BASE_VADDR, size=2, byte_mask=0x000F, data=data_bytes(0x55)
    )
    q = make_query(0, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: store_a},
        s2_bank={0: store_a_data_changed},
        source="S-LIVE-S2/snapshot-data-only-change",
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F
    assert resp.forward_data[:4] == tuple(
        (data_bytes(0x21) >> (8 * i)) & 0xFF for i in range(4)
    )

    # k) S1 snapshot mask hold: only byteMask changes at S2 (data unchanged).
    store_a_mask_changed = make_store(
        0, vaddr=BASE_VADDR, size=2, byte_mask=0x0003, data=data_bytes(0x21)
    )
    q = make_query(1, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env,
        q,
        s0_ctrl=ctrl,
        s1_bank={0: store_a},
        s2_bank={0: store_a_mask_changed},
        source="S-LIVE-S2/snapshot-mask-only-change",
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 11 and final.completed == 11 and final.failures == 0


@pytest.mark.scenario("S-CONCURRENT")
@pytest.mark.random
async def test_s_concurrent(env, request):
    """S-CONCURRENT: 3-lane concurrent/back-to-back plus requested-seed legal random."""
    seed = request.config._forwardmodule_requested_seed
    rng = random.Random(seed)
    deq = SqPtr(0, 0, 0)
    ctrl = make_ctrl(deq)
    addrs = (0x1000, 0x1010, 0x1020, 0x1030)
    bank = {}
    for slot in range(64):
        size = rng.randrange(4)
        vaddr = addrs[rng.randrange(len(addrs))]
        bank[slot] = make_store(
            slot, vaddr=vaddr, size=size, data=data_bytes((0x20 + slot * 3) & 0xFF)
        )

    cycles = []
    c0_queries = [
        (make_query(0, vaddr=0x1000, sq_idx=SqPtr(0, 0, 4), size=2), "S-CONCURRENT/3lane-lane0"),
        (make_query(1, vaddr=0x1010, sq_idx=SqPtr(0, 0, 5), size=1), "S-CONCURRENT/3lane-lane1"),
        (make_query(2, vaddr=0x1020, sq_idx=SqPtr(0, 0, 6), size=3), "S-CONCURRENT/3lane-lane2"),
    ]
    c1_queries = [
        (make_query(0, vaddr=0x1030, sq_idx=SqPtr(0, 0, 7), size=2), "S-CONCURRENT/b2b-lane0-a"),
        (
            make_query(1, vaddr=0x1000, sq_idx=SqPtr(0, 0, 3), size=0, load_wait_strict=1),
            "S-CONCURRENT/strict-lane1",
        ),
        (
            make_query(
                2,
                vaddr=0x1010,
                sq_idx=SqPtr(0, 0, 4),
                size=2,
                load_wait_bit=1,
                wait_sq_idx=SqPtr(0, 1, 5),
            ),
            "S-CONCURRENT/precise-out-lane2",
        ),
    ]
    c2_queries = [
        (make_query(0, vaddr=0x1020, sq_idx=SqPtr(0, 0, 8), size=1), "S-CONCURRENT/b2b-lane0-b"),
        (make_query(2, vaddr=0x1030, sq_idx=SqPtr(0, 0, 2), size=2), "S-CONCURRENT/b2b-lane2-a"),
    ]
    cycles.append({"ctrl": ctrl, "bank": dict(bank), "unalign": (), "queries": c0_queries})
    cycles.append({"ctrl": ctrl, "bank": dict(bank), "unalign": (), "queries": c1_queries})
    cycles.append({"ctrl": ctrl, "bank": dict(bank), "unalign": (), "queries": c2_queries})

    current_bank = dict(bank)
    for cycle_index in range(24):
        for _ in range(2):
            slot = rng.randrange(64)
            size = rng.randrange(4)
            vaddr = addrs[rng.randrange(len(addrs))]
            current_bank[slot] = make_store(
                slot,
                vaddr=vaddr,
                size=size,
                data=data_bytes(rng.randrange(256)),
            )
        qlist = []
        for lane in range(LANE_COUNT):
            if rng.random() < 0.6:
                vaddr = addrs[rng.randrange(len(addrs))]
                size = rng.randrange(4)
                sq_val = rng.randrange(1, 64)
                wait_bit = rng.randrange(2)
                strict = 1 if (wait_bit == 0 and rng.random() < 0.25) else 0
                wait_sq = ptr(rng.randrange(128))
                qlist.append(
                    (
                        make_query(
                            lane,
                            vaddr=vaddr,
                            size=size,
                            sq_idx=SqPtr(0, 0, sq_val),
                            load_wait_bit=wait_bit,
                            load_wait_strict=strict,
                            wait_sq_idx=wait_sq,
                        ),
                        f"S-CONCURRENT/random-seed{seed:#x}-cycle{cycle_index}-lane{lane}",
                    )
                )
        cycles.append({"ctrl": ctrl, "bank": dict(current_bank), "unalign": (), "queries": qlist})

    # Final >=2 idle cycles with all s0Req_valid=0 and stable bank.
    for _ in range(4):
        cycles.append({"ctrl": ctrl, "bank": dict(current_bank), "unalign": (), "queries": []})

    def state_at(index: int):
        return cycles[min(index, len(cycles) - 1)]

    scheduled = []
    for cycle_index, cycle in enumerate(cycles):
        for query, source in cycle["queries"]:
            s0 = state_at(cycle_index)
            s1 = state_at(cycle_index + 1)
            s2 = state_at(cycle_index + 2)
            expected = forward_model_expected(
                query,
                s0_ctrl=s0["ctrl"],
                s1_ctrl=s1["ctrl"],
                s1_stores=s1["bank"],
                s1_unalign=s1["unalign"],
                s1_paddr=query.s1_paddr,
                s2_ctrl=s2["ctrl"],
                s2_stores=s2["bank"],
                source=source,
            )
            scheduled.append((cycle_index, query, expected, source))

    by_cycle = {}
    for item in scheduled:
        by_cycle.setdefault(item[0], []).append(item)
    handles = []
    for cycle_index, cycle in enumerate(cycles):
        env.set_ctrl_info(cycle["ctrl"])
        apply_bank(env, cycle["bank"])
        apply_unalign(env, cycle["unalign"])
        for _, query, expected, source in by_cycle.get(cycle_index, ()):
            handle = env.submit(query, expected)
            handles.append((handle, source))
        await env.step()

    final = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert final.accepted == len(scheduled)
    assert final.completed == len(scheduled)
    assert final.cancelled == 0
    assert final.outstanding == 0
    assert final.failures == 0
    assert final.response_checks == len(scheduled)
    for handle, source in handles:
        assert handle.state == "completed", source
        assert handle.response_cycle == handle.accepted_cycle + 2, source
    assert len(env.checker.records()) == len(scheduled)


@pytest.mark.scenario("S-BYTE-RANGE")
async def test_s_byte_range(env):
    """S-BYTE-RANGE: aligned, unaligned, cross-16B, shortened and no-overlap controls."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))

    # a) aligned same-start control.
    aligned_store = make_store(0, vaddr=BASE_VADDR, size=2, data=data_bytes(0x31))
    q = make_query(0, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: aligned_store}, source="S-BYTE-RANGE/aligned"
    )
    assert resp.forward_mask == exp.forward_mask == 0x000F

    # b) unaligned overlap: store [2,5], load [4,5].
    unaligned_store = make_store(0, vaddr=BASE_VADDR + 0x2, size=2, data=data_bytes(0x32))
    q = make_query(1, vaddr=BASE_VADDR + 0x4, size=1, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: unaligned_store}, source="S-BYTE-RANGE/unaligned-overlap"
    )
    assert resp.forward_mask == exp.forward_mask == 0x0030

    # c) cross-16B store next-segment hit: store [14,17] cross16Byte=1, load [16,17].
    cross_store = make_store(
        0, vaddr=BASE_VADDR + 0xE, size=2, byte_mask=0x000F,
        data=data_bytes(0x33), cross_16_byte=1,
    )
    q = make_query(2, vaddr=BASE_VADDR + 0x10, size=1, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: cross_store}, source="S-BYTE-RANGE/cross16-hit"
    )
    assert resp.forward_mask == exp.forward_mask == 0x0003
    assert resp.forward_invalid == 0 and resp.match_invalid == 0

    # d) shortened store without load tail: store [0,0] vs load [0,3].
    short_store = make_store(
        0, vaddr=BASE_VADDR, size=0, byte_mask=0x0001, data=data_bytes(0x34)
    )
    q = make_query(0, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: short_store}, source="S-BYTE-RANGE/shortened-no-tail"
    )
    assert resp.forward_mask == exp.forward_mask == 0x0001
    assert resp.forward_invalid == 0

    # e) no-overlap control: store in next 16B block, non-crossing.
    other_block_store = make_store(
        0, vaddr=BASE_VADDR + 0x10, size=2, data=data_bytes(0x35)
    )
    q = make_query(1, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: other_block_store}, source="S-BYTE-RANGE/no-overlap"
    )
    assert resp.forward_mask == exp.forward_mask == 0
    assert resp.data_invalid_valid == 0

    # f) load shortened to first segment: store [0,3], load [0,0].
    q = make_query(2, vaddr=BASE_VADDR, size=0, sq_idx=SqPtr(0, 0, 1))
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: aligned_store}, source="S-BYTE-RANGE/load-shortened"
    )
    assert resp.forward_mask == exp.forward_mask == 0x0001

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 6 and final.completed == 6 and final.failures == 0


@pytest.mark.scenario("S-VAPA-CONSISTENCY")
async def test_s_vapa_consistency(env):
    """S-VAPA-CONSISTENCY: VA/PA set consistency, same-VA diff-PA, alias and live PA."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    store0 = make_store(
        0, vaddr=BASE_VADDR, size=2, paddr_high=PADDR_HIGH, data=data_bytes(0x11)
    )

    # a) consistent VA/PA set control.
    q = make_query(
        0, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 1),
        s1_paddr=paddr_for(BASE_VADDR, PADDR_HIGH),
    )
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: store0}, source="S-VAPA-CONSISTENCY/consistent"
    )
    assert resp.match_invalid == 0 and resp.forward_invalid == 0

    # b) same VA, two different PAs: only the PA-matching slot is in PA set.
    store0_same = make_store(
        0, vaddr=BASE_VADDR, size=2, paddr_high=PADDR_HIGH, data=data_bytes(0x12)
    )
    store1_diff = make_store(
        1, vaddr=BASE_VADDR, size=2, paddr_high=OTHER_PADDR_HIGH, data=data_bytes(0x13)
    )
    q = make_query(
        1, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 2),
        s1_paddr=paddr_for(BASE_VADDR, OTHER_PADDR_HIGH),
    )
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: store0_same, 1: store1_diff},
        source="S-VAPA-CONSISTENCY/same-va-diff-pa",
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1
    assert resp.forward_invalid == 0

    # c) set mismatch: single VA candidate whose PA does not match S1 paddr.
    q = make_query(
        2, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 1),
        s1_paddr=paddr_for(BASE_VADDR, OTHER_PADDR_HIGH),
    )
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: store0}, source="S-VAPA-CONSISTENCY/set-mismatch"
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1

    # d) VA alias same PA across pages: PA hit set has an extra physical alias.
    alias_store = make_store(
        1, vaddr=0x2000, size=2, paddr_high=PADDR_HIGH, data=data_bytes(0x15)
    )
    q = make_query(
        0, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 2),
        s1_paddr=paddr_for(BASE_VADDR, PADDR_HIGH),
    )
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: store0, 1: alias_store},
        source="S-VAPA-CONSISTENCY/alias-same-pa",
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1

    # e) S2 live PA update invalidates the previously matching VA slot.
    store0_changed = make_store(
        0, vaddr=BASE_VADDR, size=2, paddr_high=OTHER_PADDR_HIGH, data=data_bytes(0x11)
    )
    q = make_query(
        1, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 1),
        s1_paddr=paddr_for(BASE_VADDR, PADDR_HIGH),
    )
    _, resp, exp = await run_single_query(
        env, q, s0_ctrl=ctrl, s1_bank={0: store0}, s2_bank={0: store0_changed},
        source="S-VAPA-CONSISTENCY/live-s2-pa-update",
    )
    assert resp.match_invalid == 1 and exp.match_invalid == 1

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 5 and final.completed == 5 and final.failures == 0


@pytest.mark.scenario("S-CONCURRENT")
@pytest.mark.random
async def test_s_concurrent_settled_controls(env, request):
    """S-CONCURRENT: settled isolated single/two/three-lane, b2b and requested-seed random."""
    ctrl = make_ctrl(SqPtr(0, 0, 0))
    store = make_store(0, vaddr=BASE_VADDR, size=2, data=data_bytes(0x91))
    bank = {0: store}
    env.set_ctrl_info(ctrl)
    apply_bank(env, bank)
    apply_unalign(env, ())

    async def run_group(queries, *, label):
        submitted = []
        for query, source in queries:
            expected = forward_model_expected(
                query,
                s0_ctrl=ctrl,
                s1_stores=bank,
                s1_unalign=(),
                s1_paddr=query.s1_paddr,
                s2_ctrl=ctrl,
                s2_stores=bank,
                source=source,
            )
            handle = env.submit(query, expected)
            submitted.append((handle, expected))
        for handle, expected in submitted:
            response = await env.receive(handle, timeout_cycles=8)
            assert_expected_response(response, expected)
        await env.step(cycles=2)
        assert env.checker.outstanding() == 0 and not env.checker.has_inflight(), label

    def q_for(lane, label):
        return (
            make_query(lane, vaddr=BASE_VADDR, size=2, sq_idx=SqPtr(0, 0, 1)),
            f"S-CONCURRENT/{label}",
        )

    await run_group([q_for(0, "settled-single")], label="single")
    await run_group(
        [q_for(0, "settled-two-a"), q_for(1, "settled-two-b")], label="two"
    )
    await run_group(
        [
            q_for(0, "settled-three-a"),
            q_for(1, "settled-three-b"),
            q_for(2, "settled-three-c"),
        ],
        label="three",
    )
    await run_group(
        [q_for(0, "settled-b2b-a"), q_for(0, "settled-b2b-b")],
        label="back-to-back",
    )
    seed = request.config._forwardmodule_requested_seed
    rng = random.Random(seed)
    random_query = make_query(
        rng.randrange(LANE_COUNT),
        vaddr=BASE_VADDR,
        size=rng.randrange(4),
        sq_idx=SqPtr(0, 0, rng.randrange(1, 64)),
        load_wait_bit=rng.randrange(2),
        wait_sq_idx=ptr(rng.randrange(128)),
    )
    await run_group(
        [(random_query, f"S-CONCURRENT/random-seed{seed:#x}-settled")],
        label="random-fixed-seed",
    )

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 9 and final.completed == 9 and final.failures == 0
    assert final.outstanding == 0


@pytest.mark.scenario("S-AGE-WRAP")
async def test_s_age_wrap_full_bank_field_sweep(env):
    """S-AGE-WRAP: full-width store-bank field fill and 64-slot segment sweep.

    Covers the legal full width of every store-bank and UQ input field with an
    inactive all-ones fill (addr_valid=0, data_valid=0 => no candidates), then
    builds a distinct 64-slot bank and selects every slot in every lane through
    both the high and low age segments with independent model comparison.
    """
    # 1) Inactive full-width field fill: no active candidate obligations.
    wide = {}
    for slot in range(64):
        wide[slot] = StoreEntry(
            slot=slot,
            size=7,
            vaddr=(1 << 50) - 1,
            paddr_high=(1 << 36) - 1,
            byte_mask=0xFFFF,
            data=(1 << 128) - 1,
            cbo_type=3,
            data_valid=0,
            addr_valid=0,
            cross_16_byte=1,
            is_cbo=1,
        )
    apply_bank(env, wide)
    apply_unalign(
        env,
        (
            UnalignEntry(index=0, paddr=(1 << 48) - 1, sq_idx=SqPtr(1, 1, 63), valid=0),
            UnalignEntry(index=1, paddr=(1 << 48) - 1, sq_idx=SqPtr(1, 1, 63), valid=0),
        ),
    )
    env.set_ctrl_info(make_ctrl(SqPtr(0, 0, 63), SqPtr(0, 1, 63)))
    await env.step()  # settle wide inactive inputs, no obligations
    apply_unalign(env, ())

    # 2) Functional 64-slot bank with distinct 16B addresses and field widths.
    bank = {}
    for slot in range(64):
        if slot == 0:
            vaddr = ((1 << 46) - 1) << 4  # bits [49:4] all ones, aligned offset 0
            paddr_high = (1 << 36) - 1
            data = (1 << 128) - 1
            cbo_type = 0
        elif slot == 1:
            vaddr = 0xFF0
            paddr_high = 0
            data = 0
            cbo_type = 1
        elif slot == 2:
            vaddr = 0
            paddr_high = 1
            data = data_bytes(0x22)
            cbo_type = 2
        else:
            vaddr = slot << 4
            paddr_high = (slot * 0x25) & ((1 << 36) - 1)
            data = data_bytes((0x20 + slot * 7) & 0xFF)
            cbo_type = slot & 0x3
        bank[slot] = make_store(
            slot,
            vaddr=vaddr,
            size=2,
            paddr_high=paddr_high,
            byte_mask=0x000F,
            data=data,
            cbo_type=cbo_type,
            data_valid=1,
            addr_valid=1,
            cross_16_byte=0,
            is_cbo=0,
        )
    ctrl_high = make_ctrl(SqPtr(0, 0, 0), SqPtr(0, 1, 0))
    env.set_ctrl_info(ctrl_high)
    apply_bank(env, bank)
    await env.step()  # settle functional bank

    # 3) High-segment selection sweep: every slot in every lane.
    for lane in range(LANE_COUNT):
        for slot in range(64):
            store = bank[slot]
            load_idx = SqPtr(0, 1, 0) if slot == 63 else SqPtr(0, 0, slot + 1)
            q = make_query(
                lane,
                vaddr=store.vaddr,
                size=2,
                sq_idx=load_idx,
                s1_paddr=paddr_for(store.vaddr, store.paddr_high),
            )
            _, resp, exp = await run_single_query(
                env,
                q,
                s0_ctrl=ctrl_high,
                s1_bank=bank,
                source=f"S-AGE-WRAP/full-bank-high-lane{lane}-slot{slot}",
            )
            assert resp.forward_mask == exp.forward_mask
            assert resp.forward_invalid == 0 and resp.match_invalid == 0
            assert resp.data_invalid_valid == 0

    # 4) Low-segment selection sweep: slots 0..62 in every lane.
    ctrl_low = make_ctrl(SqPtr(0, 0, 63), SqPtr(0, 1, 63))
    load_low = SqPtr(0, 1, 63)
    for lane in range(LANE_COUNT):
        for slot in range(63):
            store = bank[slot]
            q = make_query(
                lane,
                vaddr=store.vaddr,
                size=2,
                sq_idx=load_low,
                s1_paddr=paddr_for(store.vaddr, store.paddr_high),
            )
            _, resp, exp = await run_single_query(
                env,
                q,
                s0_ctrl=ctrl_low,
                s1_bank=bank,
                source=f"S-AGE-WRAP/full-bank-low-lane{lane}-slot{slot}",
            )
            assert resp.forward_mask == exp.forward_mask
            assert resp.forward_invalid == 0 and resp.match_invalid == 0
            assert resp.data_invalid_valid == 0

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    total = 64 * LANE_COUNT + 63 * LANE_COUNT
    assert final.accepted == total and final.completed == total and final.failures == 0


@pytest.mark.scenario("S-CROSS-16B")
@pytest.mark.scenario("S-BYTE-ROTATE")
async def test_s_cross_16b_full_bank_next16b_sweep(env):
    """S-CROSS-16B: full-bank next-16B sweep plus lane1 UQ and rotation edge."""
    page_tag = 0x12
    paddr_high = PADDR_HIGH
    bank = {}
    for slot in range(64):
        k = slot * 4  # distinct 16B block offsets within one 4KB page
        vaddr = (page_tag << 12) | (k << 4) | 0xC
        bank[slot] = make_store(
            slot,
            vaddr=vaddr,
            size=3,
            paddr_high=paddr_high,
            byte_mask=0x00FF,
            data=data_bytes((0x30 + slot * 5) & 0xFF),
            data_valid=1,
            addr_valid=1,
            cross_16_byte=1,
            is_cbo=0,
        )
    ctrl = make_ctrl(SqPtr(0, 0, 0), SqPtr(0, 1, 0))
    for lane in range(LANE_COUNT):
        for slot in range(64):
            k = slot * 4
            load_vaddr = (page_tag << 12) | ((k + 1) << 4)
            load_paddr = (paddr_high << 12) | ((k + 1) << 4)
            load_idx = SqPtr(0, 1, 0) if slot == 63 else SqPtr(0, 0, slot + 1)
            q = make_query(
                lane,
                vaddr=load_vaddr,
                size=2,
                sq_idx=load_idx,
                s1_paddr=load_paddr,
            )
            _, resp, exp = await run_single_query(
                env,
                q,
                s0_ctrl=ctrl,
                s1_bank=bank,
                source=f"S-CROSS-16B/full-bank-next16b-lane{lane}-slot{slot}",
            )
            assert resp.forward_mask == exp.forward_mask
            assert resp.forward_invalid == 0 and resp.match_invalid == 0

    # Lane1 valid older UQ second-page match triggers forwardInvalid.
    uq_store = make_store(
        0, vaddr=BASE_VADDR, size=2, paddr_high=PADDR_HIGH, data=data_bytes(0x77)
    )
    uq_query = make_query(
        1,
        vaddr=BASE_VADDR,
        size=2,
        sq_idx=SqPtr(0, 0, 1),
        s1_paddr=paddr_for(BASE_VADDR, PADDR_HIGH),
    )
    uq_entry = UnalignEntry(
        index=0,
        paddr=paddr_for(BASE_VADDR, PADDR_HIGH),
        sq_idx=SqPtr(0, 0, 0),
        valid=1,
    )
    _, resp, exp = await run_single_query(
        env,
        uq_query,
        s0_ctrl=ctrl,
        s1_bank={0: uq_store},
        s1_unalign=(uq_entry,),
        source="S-CROSS-16B/lane1-unalign-match",
    )
    assert resp.forward_invalid == exp.forward_invalid == 1

    # Rotated 8B store at byteStart 13 vs 1B load at 15 exercises mask bits 29/30.
    for lane in range(LANE_COUNT):
        rot_store = make_store(
            0,
            vaddr=BASE_VADDR + 0xD,
            size=3,
            byte_mask=0x00FF,
            data=data_bytes(0x55),
            cross_16_byte=1,
        )
        q = make_query(
            lane, vaddr=BASE_VADDR + 0xF, size=0, sq_idx=SqPtr(0, 0, 1)
        )
        _, resp, exp = await run_single_query(
            env,
            q,
            s0_ctrl=ctrl,
            s1_bank={0: rot_store},
            source=f"S-CROSS-16B/final-mask-rotation-edge-lane{lane}",
        )
        assert resp.forward_mask == exp.forward_mask

    # S-BYTE-ROTATE 16B length at byteStart 15 on every lane (size 4 inferred
    # 16B grid entry) exercises the high final-mask bits 29/30 per lane.
    for lane in range(LANE_COUNT):
        rot16_store = make_store(
            0,
            vaddr=BASE_VADDR + 0xF,
            size=4,
            byte_mask=0xFFFF,
            data=data_bytes(0x66),
            cross_16_byte=1,
        )
        q = make_query(
            lane, vaddr=BASE_VADDR + 0xF, size=4, sq_idx=SqPtr(0, 0, 1)
        )
        _, resp, exp = await run_single_query(
            env,
            q,
            s0_ctrl=ctrl,
            s1_bank={0: rot16_store},
            source=f"S-BYTE-ROTATE/full-bank-length16-edge-lane{lane}",
        )
        assert resp.forward_mask == exp.forward_mask

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    total = 64 * LANE_COUNT + 1 + LANE_COUNT + LANE_COUNT
    assert final.accepted == total and final.completed == total and final.failures == 0
