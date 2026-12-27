"""Deterministic native toggle and per-slot dependency stress.

The stress sequence uses legal transaction values.  It drives request,
response-info, and acknowledgement sideband bits through both polarities,
fills and drains all 16 buffer slots with complementary slot-distinct payloads,
and unlocks every slot index.  The cycle environment obtains expected outputs
from the independent reference model and compares the complete output vector
on every cycle.
"""

from __future__ import annotations

import pytest

from suites.cache.llc.testbenches.snoop_unit.env import Ack, Request, RespInfo


ACK_OPCODE = 0x02
MATCH_OPCODE = 0x26


def _request(value: int, *, repl_snp: int) -> Request:
    return Request(
        set=0x1FFF if value else 0,
        bank=0x3 if value else 0,
        tag=0x7FFFFFF if value else 0,
        repl_snp=repl_snp,
        snp_vec_0=value,
        txn_id=0xFFF if value else 0,
        chi_opcode=0x7F if value else 0,
        ret_to_src=value,
    )


def _invert(value: int, width: int) -> int:
    return value ^ ((1 << width) - 1)


def _slot_request(index: int, *, inverted: bool) -> Request:
    """Return one of two complementary, mutually distinct slot payloads."""
    set_value = 0x1555
    bank = index & 0x3
    tag = 0x01555555
    phase_bit = index & 0x1
    txn_id = 0x0800 | index
    chi_opcode = 0x40 | index

    if inverted:
        set_value = _invert(set_value, 13)
        bank = _invert(bank, 2)
        tag = _invert(tag, 27)
        phase_bit = _invert(phase_bit, 1)
        txn_id = _invert(txn_id, 12)
        chi_opcode = _invert(chi_opcode, 7)

    return Request(
        set=set_value,
        bank=bank,
        tag=tag,
        repl_snp=phase_bit,
        snp_vec_0=phase_bit,
        txn_id=txn_id,
        chi_opcode=chi_opcode,
        ret_to_src=phase_bit,
    )


def _waiting_request(index: int, *, inverted: bool) -> Request:
    """Return a distinct legal payload that can match a respInfo entry."""
    request = _slot_request(index, inverted=inverted)
    return Request(
        set=request.set,
        bank=request.bank,
        tag=request.tag,
        repl_snp=1,
        snp_vec_0=request.snp_vec_0,
        txn_id=request.txn_id,
        chi_opcode=request.chi_opcode,
        ret_to_src=request.ret_to_src,
    )


def _payload(value) -> tuple[int, ...]:
    return (
        value.set,
        value.bank,
        value.tag,
        value.snp_vec_0,
        value.txn_id,
        value.chi_opcode,
        value.ret_to_src,
    )


async def _fill_and_drain_payload(
    snoop_unit_env, requests: tuple[Request, ...]
) -> None:
    assert len(requests) == 16
    for request in requests:
        result = await snoop_unit_env.offer(request, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
        assert result.actual_output.valid == 1
        assert _payload(result.actual_output) == _payload(requests[0])

    drained = [await snoop_unit_env.idle(out_ready=1) for _ in range(17)]
    handshakes = [result.handshake for result in drained if result.handshake is not None]
    assert len(handshakes) == 16
    assert all(handshake.source == "buffer" for handshake in handshakes)
    assert [_payload(handshake.payload) for handshake in handshakes] == [
        _payload(request) for request in requests
    ]
    assert drained[-1].handshake is None


async def _fill_waiting_and_unlock_all(snoop_unit_env, request: Request, req_id: int) -> None:
    entry = RespInfo(
        valid=1,
        set=request.set,
        tag=request.tag,
        opcode=MATCH_OPCODE,
        req_id=req_id,
        w_compack=0,
    )
    table = (entry,) * 16

    for _ in range(16):
        write = await snoop_unit_env.offer(request, out_ready=1, resp_info=table)
        assert write.prediction.dep_match is True
        assert write.prediction.alloc is True
        assert write.actual_output.valid == 0
        assert write.handshake is None

    ack = Ack(valid=1, txn_id=req_id, opcode=ACK_OPCODE)
    ack_cycles = [await snoop_unit_env.idle(out_ready=1, ack=ack) for _ in range(16)]
    tail = [await snoop_unit_env.idle(out_ready=1) for _ in range(2)]
    assert ack_cycles[0].handshake is None
    assert all(result.handshake is not None for result in ack_cycles[1:])
    assert tail[0].handshake is not None
    assert tail[1].handshake is None
    handshakes = [
        result.handshake
        for result in [*ack_cycles, *tail]
        if result.handshake is not None
    ]
    assert len(handshakes) == 16
    assert all(handshake.source == "buffer" for handshake in handshakes)
    assert all(_payload(handshake.payload) == _payload(request) for handshake in handshakes)
    assert tail[-1].handshake is None


async def _fill_waiting_with_unique_ids(
    snoop_unit_env, requests: tuple[Request, ...]
) -> tuple[int, ...]:
    """Fill all slots with distinct waitIDs for one matching request per slot."""
    assert len(requests) == 16
    wait_ids: list[int] = []
    for index, request in enumerate(requests):
        wait_id = 0x700 | index
        entry = RespInfo(
            valid=1,
            set=request.set,
            tag=request.tag,
            opcode=MATCH_OPCODE,
            req_id=wait_id,
            w_compack=0,
        )
        table = (entry,) + (RespInfo(),) * 15
        write = await snoop_unit_env.offer(request, out_ready=1, resp_info=table)
        assert write.prediction.dep_match is True
        assert write.prediction.wait_id == wait_id
        assert write.prediction.alloc is True
        assert write.actual_output.valid == 0
        assert write.handshake is None
        wait_ids.append(wait_id)
    return tuple(wait_ids)


@pytest.mark.scenario("S-ALLOC-FIELD-HOLD")
async def test_native_toggle_all_slots_and_sideband(snoop_unit_env):
    """Toggle every reachable slot/sideband bit while checking legal behavior."""
    await snoop_unit_env.reset()

    all_ones_sideband = tuple(
        RespInfo(
            valid=1,
            set=0x1FFF,
            tag=0x7FFFFFF,
            opcode=0x7F,
            req_id=0xFFF,
            w_compack=1,
        )
        for _ in range(16)
    )
    high = await snoop_unit_env.idle(
        out_ready=1,
        resp_info=all_ones_sideband,
        ack=Ack(valid=1, txn_id=0xFFF, opcode=0x7F),
    )
    assert high.actual_output.valid == 0

    low = await snoop_unit_env.idle(out_ready=0, ack=Ack())
    assert low.actual_output.valid == 0

    first_pass = tuple(_slot_request(index, inverted=False) for index in range(16))
    second_pass = tuple(_slot_request(index, inverted=True) for index in range(16))
    await _fill_and_drain_payload(snoop_unit_env, first_pass)
    await _fill_and_drain_payload(snoop_unit_env, second_pass)

    # Reset clears the sticky slot doNotGoToSD and all remaining slot state.
    await snoop_unit_env.reset()

    # Waiting writes set every waitID bit to 1; shared waitID toggles all
    # update_vec bits.  Repeating with req_id=0 clears those bits.
    waiting_request = _request(1, repl_snp=1)
    await _fill_waiting_and_unlock_all(snoop_unit_env, waiting_request, 0xFFF)
    await _fill_waiting_and_unlock_all(snoop_unit_env, waiting_request, 0)

    summary = await snoop_unit_env.finish()
    assert summary.offered == 64
    assert summary.accepted == 64
    assert summary.completed == 64
    assert summary.outstanding == 0


@pytest.mark.scenario("S-DEP-ACK-MULTI")
async def test_native_dependency_update_id_paths(snoop_unit_env):
    """Exercise every update_id selection path with one distinct waitID per slot."""
    await snoop_unit_env.reset()
    requests = tuple(
        _waiting_request(index, inverted=False) for index in range(16)
    )
    wait_ids = await _fill_waiting_with_unique_ids(snoop_unit_env, requests)

    ack_cycles = [
        await snoop_unit_env.idle(
            out_ready=1,
            ack=Ack(valid=1, txn_id=wait_id, opcode=ACK_OPCODE),
        )
        for wait_id in reversed(wait_ids)
    ]
    tail = [await snoop_unit_env.idle(out_ready=1) for _ in range(2)]

    assert ack_cycles[0].handshake is None
    assert all(result.handshake is not None for result in ack_cycles[1:])
    assert tail[0].handshake is not None
    assert tail[1].handshake is None
    handshakes = [
        result.handshake
        for result in [*ack_cycles, *tail]
        if result.handshake is not None
    ]
    assert len(handshakes) == 16
    assert all(handshake.source == "buffer" for handshake in handshakes)
    assert [_payload(handshake.payload) for handshake in handshakes] == [
        _payload(request) for request in reversed(requests)
    ]

    summary = await snoop_unit_env.finish()
    assert summary.offered == 16
    assert summary.accepted == 16
    assert summary.completed == 16
    assert summary.outstanding == 0
