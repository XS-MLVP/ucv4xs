"""Environment facility positive/negative self-checks (no DUT functional credit).

These checks exercise the real DUT interaction and comparison chain: unique
driver ownership, edge monitor snapshots, MaskChecker positive and single-error
controls, N/N+1 write visibility sampling, legal-domain validation, combinational
query-port independence and bounded finish/cleanup behaviour.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from checker import MaskMismatch
from env import CamEnv
from env.driver import WriteDriver
from transactions import (
    QueryRequest,
    WriteBatch,
    WritePortCommand,
)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_unique_driver_claim_negative_control(env):
    ownership = env.ports.ownership
    assert ownership.owner_of("io_wen_0") == "write_port[0]"
    assert ownership.owner_of("io_violationMdata_0") == "query_port[0]"
    assert ownership.owner_of("io_violationMmask_0_0") == "output_monitor"

    duplicate = WriteDriver(env.clock, env.ports.write_ports, name="duplicate_write")
    with pytest.raises(RuntimeError, match="already have a driver"):
        await duplicate.send(WriteBatch.idle())

    # The failed claim must not corrupt the active environment.
    response = await env.query(QueryRequest.same(0, 0))
    assert len(response.masks.port_masks) == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_write_visibility_monitor_and_checker_controls(env):
    key = 0x123456
    slot = 5
    slot_mask = 1 << slot

    await env.reset()
    edge_n = await env.write(WriteBatch.single(0, slot, key))
    assert edge_n.write.ports[0].enabled is True
    assert edge_n.write.ports[0].waddr == slot
    assert edge_n.write.ports[0].wdata == key
    assert edge_n.masks.slot(0, slot) == 0
    with pytest.raises(FrozenInstanceError):
        edge_n.tick = 0

    # After sampling edge N the new key is not visible yet.
    after_n = await env.query(QueryRequest.same(key, 0))
    env.checker.check_slot_mask((0, 0), after_n.masks, port=0, slot_mask=slot_mask,
                                context="N_after_old_key")
    env.checker.check_slot_mask((0, 0), after_n.masks, port=1, slot_mask=slot_mask,
                                context="N_after_old_key_port1")

    # After N+1 the new key participates in combinational queries.
    edge_n1 = await env.wait_edges(1)
    assert edge_n1.tick == edge_n.tick + 2
    assert edge_n1.query.mdata == (key, key)
    assert edge_n1.masks.slot(0, slot) == 1
    after_n1 = await env.query(QueryRequest.same(key, 0))
    env.checker.check_slot_mask((slot_mask, slot_mask), after_n1.masks, port=0,
                                slot_mask=slot_mask, context="N1_new_key")
    env.checker.check_slot_mask((slot_mask, slot_mask), after_n1.masks, port=1,
                                slot_mask=slot_mask, context="N1_new_key_port1")

    # Single-error control: expecting the new key too early is rejected at slot 5.
    with pytest.raises(MaskMismatch) as early:
        env.checker.check_slot_mask((slot_mask, slot_mask), after_n.masks, port=0,
                                    slot_mask=slot_mask, context="wrong_early_control")
    assert early.value.differences[0].port == 0
    assert early.value.differences[0].slot == slot
    assert early.value.differences[0].expected == 1
    assert early.value.differences[0].actual == 0

    # Single-error control: expecting the old key after N+1 is rejected.
    with pytest.raises(MaskMismatch) as late:
        env.checker.check_slot_mask((0, 0), after_n1.masks, port=0,
                                    slot_mask=slot_mask, context="wrong_late_control")
    assert late.value.differences[0].expected == 0
    assert late.value.differences[0].actual == 1

    # Single-error control: wrong query port is identified precisely.
    with pytest.raises(MaskMismatch) as wrong_port:
        env.checker.check_slot_mask((slot_mask, 0), after_n1.masks, port=1,
                                    slot_mask=slot_mask, context="wrong_port_control")
    assert wrong_port.value.differences[0].port == 1
    assert wrong_port.value.differences[0].slot == slot


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_legal_domain_and_finish_completion(env):
    # Constructor boundaries: illegal enabled encodings rejected.
    with pytest.raises(ValueError):
        WritePortCommand(True, 56, 1)
    with pytest.raises(ValueError):
        WritePortCommand(True, 63, 1)
    with pytest.raises(ValueError):
        WriteBatch.from_ports([
            WritePortCommand(True, 7, 1),
            WritePortCommand(True, 7, 2),
            WritePortCommand(False, 0, 0),
        ])
    with pytest.raises(ValueError):
        QueryRequest((1 << 24, 0), (0, 0))
    with pytest.raises(ValueError):
        QueryRequest((0, 0), (2, 0))

    # Disabled ports may carry poison payloads, including out-of-range address.
    poison_batch = WriteBatch.from_ports([
        WritePortCommand(True, 10, 0xABC),
        WritePortCommand(False, 0, 0xFFFFFF),
        WritePortCommand(False, 56, 0xFFFFFF),
    ])
    assert poison_batch.enabled_writes == ((0, 10, 0xABC),)

    await env.reset()
    await env.write(poison_batch)
    await env.wait_edges(1)
    hit = await env.query(QueryRequest.same(0xABC, 0))
    env.checker.check_slot_mask((1 << 10, 1 << 10), hit.masks, port=0,
                                slot_mask=1 << 10, context="enabled_write_hit")
    poisoned_query = await env.query(QueryRequest.same(0xFFFFFF, 0))
    env.checker.check_slot_mask((0, 0), poisoned_query.masks, port=0,
                                slot_mask=1 << 10, context="disabled_poison_isolated")

    # Bounded finish drains with idle write inputs and invents no new write.
    drained = await env.finish(drain_cycles=2)
    assert all(not command.enabled for command in drained.write.ports)
    after_finish = await env.query(QueryRequest.same(0xABC, 0))
    env.checker.check_slot_mask((1 << 10, 1 << 10), after_finish.masks, port=0,
                                slot_mask=1 << 10, context="after_finish")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_query_ports_comb_stable_independence(env):
    key = 0x2A5A5C
    same_line_diff_word = key ^ 0x3
    other_line = key ^ 0x4
    slot_mask = 1 << 12

    await env.reset()
    await env.write(WriteBatch.single(2, 12, key))
    await env.wait_edges(1)

    response = await env.query(QueryRequest((key, other_line), (0, 0)))
    env.checker.check_slot_mask((slot_mask, 0), response.masks, port=0,
                                slot_mask=slot_mask, context="p0_hit_p1_miss")

    response = await env.query(QueryRequest((other_line, key), (0, 0)))
    env.checker.check_slot_mask((0, slot_mask), response.masks, port=1,
                                slot_mask=slot_mask, context="p1_hit_p0_miss")

    response = await env.query(QueryRequest((same_line_diff_word, same_line_diff_word), (1, 0)))
    env.checker.check_slot_mask((slot_mask, 0), response.masks, port=0,
                                slot_mask=slot_mask, context="p0_line_hit_p1_exact_miss")
    with pytest.raises(MaskMismatch):
        env.checker.check_slot_mask((slot_mask, slot_mask), response.masks, port=1,
                                    slot_mask=slot_mask, context="wrong_port_control")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_release_preserves_body_error(native_dut):
    environment = CamEnv(native_dut)
    with pytest.raises(RuntimeError, match="injected_body_failure"):
        async with environment:
            await environment.reset()
            raise RuntimeError("injected_body_failure")
    assert environment._execution is None
    assert environment._backend is None
    assert environment.last_snapshot is not None
    assert environment.last_snapshot.write.ports[0].enabled is False
