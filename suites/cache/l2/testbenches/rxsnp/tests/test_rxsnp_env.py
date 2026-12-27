"""Real RXSNP facility controls and positive/negative comparison checks."""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.rxsnp.model import canonical_source_from_snoop, expected_task_from_source
from suites.cache.l2.testbenches.rxsnp.transactions import IDLE_SLOTS, Snoop

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


FIRST = Snoop(
    "first",
    0x123400,
    0x07,
    0x075,
    0xDEA,
    qos=0,
    fwd_nid=0,
    fwd_txn_id=0,
    ns=0,
    do_not_go_to_sd=1,
    ret_to_src=0,
    trace_tag=0,
    mpam_perf_mon_group=0,
    mpam_part_id=0,
    mpam_mpam_ns=0,
)
SECOND = Snoop(
    "second",
    0x200000,
    0x08,
    0x232,
    0xA0D,
    qos=0,
    fwd_nid=0,
    fwd_txn_id=0,
    ns=0,
    do_not_go_to_sd=1,
    ret_to_src=0,
    trace_tag=0,
    mpam_perf_mon_group=0,
    mpam_part_id=0,
    mpam_mpam_ns=0,
)
THIRD = Snoop(
    "third",
    0x2A0100,
    0x09,
    0x7FF,
    0xFFF,
    qos=0,
    fwd_nid=0,
    fwd_txn_id=0,
    ns=0,
    do_not_go_to_sd=1,
    ret_to_src=0,
    trace_tag=0,
    mpam_perf_mon_group=0,
    mpam_part_id=0,
    mpam_mpam_ns=0,
)
FOURTH = Snoop(
    "fourth",
    0x2A0100,
    0x07,
    0x7FF,
    0xFFF,
    qos=0,
    fwd_nid=0,
    fwd_txn_id=0,
    ns=0,
    do_not_go_to_sd=1,
    ret_to_src=0,
    trace_tag=1,
    mpam_perf_mon_group=0,
    mpam_part_id=0,
    mpam_mpam_ns=0,
)


async def test_real_queue_handoff_full_wait_and_completion(rxsnp_env):
    async with rxsnp_env:
        rxsnp_env.offer(FIRST)
        first = await rxsnp_env.step(ready=False)
        assert first.accepted == "first" and first.delivered is None
        assert first.source_valid and first.source_ready

        rxsnp_env.offer(SECOND)
        exchange = await rxsnp_env.step(ready=True)
        assert exchange.pending == ("first",)
        assert (exchange.accepted, exchange.delivered) == ("second", "first")
        assert exchange.task["txn_id"] == FIRST.txn_id

        rxsnp_env.offer(THIRD)
        held = await rxsnp_env.step(ready=False)
        assert held.accepted == "third" and held.delivered is None
        assert held.pending == ("second",)

        rxsnp_env.offer(FOURTH)
        full = await rxsnp_env.step(ready=True)
        assert full.pending == ("second", "third")
        assert not full.source_ready and full.accepted is None
        assert full.delivered == "second"

        exchange = await rxsnp_env.step(ready=True)
        assert exchange.pending == ("third",)
        assert (exchange.accepted, exchange.delivered) == ("fourth", "third")

        last = await rxsnp_env.step(ready=True)
        assert last.delivered == "fourth" and last.pending == ("fourth",)

        record = await rxsnp_env.finish(minimum_accepted=4)
        assert record.accepted == ("first", "second", "third", "fourth")
        assert record.delivered == ("first", "second", "third", "fourth")
        assert record.cancelled == ()

        reports = rxsnp_env.coverage_reports()
        assert "G-QUEUE" in reports
        cross = next(
            item
            for item in reports["G-QUEUE"]["crosses"]
            if item["name"] == "occupancy_source_target"
        )
        assert any(cross["counts"].values())


async def test_real_release_hit_uses_previous_edge_history(rxsnp_env):
    source = canonical_source_from_snoop(FIRST)
    task = expected_task_from_source(source)
    slot0 = replace(
        IDLE_SLOTS[0],
        valid=True,
        set=task["set"],
        meta_tag=task["tag"],
        meta_dirty=1,
        meta_state=1,
        meta_clients=1,
        w_rprobeacklast=1,
        w_repl_resp=1,
    )
    slots = (slot0,) + IDLE_SLOTS[1:]

    async with rxsnp_env:
        await rxsnp_env.step(ready=False, slots=slots)
        rxsnp_env.offer(FIRST)
        accepted = await rxsnp_env.step(ready=False, slots=slots)
        assert accepted.accepted == "first"
        delivered = await rxsnp_env.step(ready=True, slots=slots)
        assert delivered.delivered == "first"
        assert delivered.task["hit"] == 1
        assert delivered.task["slot"] == 0
        assert delivered.task["to_inval"] == 1
        assert delivered.task["meta_state"] == 1
        assert delivered.hit_slots == (0,)
        record = await rxsnp_env.finish(minimum_accepted=1)
        assert record.delivered == ("first",)


async def test_real_reset_cancels_old_identity_and_allows_new(rxsnp_env_with_observation_control):
    async with rxsnp_env_with_observation_control() as rxsnp_env:
        rxsnp_env.offer(FIRST)
        assert (await rxsnp_env.step(ready=False)).accepted == "first"
        rxsnp_env.offer(THIRD)
        pulse = await rxsnp_env.reset(rising_edges=2)
        assert pulse.cancelled == ("first",)
        assert pulse.rising_edges == 2
        assert not pulse.target_valid

        rxsnp_env.offer(SECOND)
        new = await rxsnp_env.step(ready=True)
        assert new.accepted == "second" and new.delivered is None
        delivered = await rxsnp_env.step(ready=True)
        assert delivered.delivered == "second"
        record = await rxsnp_env.finish(minimum_accepted=2)
        assert record.accepted == ("first", "second")
        assert record.cancelled == ("first",)
        assert record.delivered == ("second",)


async def test_detects_wrong_observed_task_field(rxsnp_env_with_observation_control):
    def corrupt_task(snapshot):
        if snapshot.target_valid and snapshot.target_ready:
            return replace(snapshot, task={**snapshot.task, "off": snapshot.task["off"] ^ 1})
        return snapshot

    with pytest.raises(ScoreboardMismatch, match="task mapping"):
        async with rxsnp_env_with_observation_control(corrupt_task) as rxsnp_env:
            rxsnp_env.offer(FIRST)
            await rxsnp_env.step(ready=True)
            await rxsnp_env.step(ready=True)


async def test_detects_missing_observed_response(rxsnp_env_with_observation_control):
    def drop_response(snapshot):
        if snapshot.target_valid and snapshot.target_ready:
            return replace(snapshot, target_valid=False, task=None)
        return snapshot

    with pytest.raises(ScoreboardMismatch, match="blocker gate"):
        async with rxsnp_env_with_observation_control(drop_response) as rxsnp_env:
            rxsnp_env.offer(FIRST)
            await rxsnp_env.step(ready=True)
            await rxsnp_env.step(ready=True)


async def test_detects_duplicate_observed_response(rxsnp_env_with_observation_control):
    saved = None

    def replay_once(snapshot):
        nonlocal saved
        if snapshot.target_valid:
            saved = snapshot.task
        elif saved is not None and not snapshot.reset:
            payload, saved = saved, None
            return replace(snapshot, target_valid=True, task=payload)
        return snapshot

    with pytest.raises(ScoreboardMismatch, match="blocker gate"):
        async with rxsnp_env_with_observation_control(replay_once) as rxsnp_env:
            rxsnp_env.offer(FIRST)
            await rxsnp_env.step(ready=True)
            assert (await rxsnp_env.step(ready=True)).delivered == "first"
            await rxsnp_env.step(ready=True)


async def test_detects_wrong_observed_source_field(rxsnp_env_with_observation_control):
    def corrupt_source(snapshot):
        if snapshot.source_valid:
            return replace(snapshot, source={**snapshot.source, "addr": snapshot.source["addr"] ^ 1})
        return snapshot

    with pytest.raises(ScoreboardMismatch, match="source payload"):
        async with rxsnp_env_with_observation_control(corrupt_source) as rxsnp_env:
            rxsnp_env.offer(FIRST)
            await rxsnp_env.step(ready=True)


async def test_finish_requires_real_acceptance(rxsnp_env):
    with pytest.raises(AssertionError, match="zero or insufficient accepts"):
        async with rxsnp_env:
            await rxsnp_env.step(ready=True)
            await rxsnp_env.finish(timeout_cycles=0)


async def test_finish_preserves_unsettled_accepted_uid(rxsnp_env):
    with pytest.raises(AssertionError, match="unsettled accepted UIDs.*first"):
        async with rxsnp_env:
            rxsnp_env.offer(FIRST)
            assert (await rxsnp_env.step(ready=False)).accepted == "first"
            await rxsnp_env.finish(timeout_cycles=0)


def test_transaction_constructor_rejects_width_and_alignment_errors():
    with pytest.raises(ValueError, match="8-byte aligned"):
        replace(FIRST, address=0x123401)
    with pytest.raises(ValueError, match="snoop opcode"):
        replace(FIRST, opcode=32)
    with pytest.raises(ValueError, match="snoop txn_id"):
        replace(FIRST, txn_id=1 << 12)
