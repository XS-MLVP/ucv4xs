"""Self-check the transaction environment with the registered native build."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.grant_buffer.checker import GrantBufferChecker
from suites.cache.l2.testbenches.grant_buffer.transactions import Address, CycleIntent, MainPipeTask, Opcode, ResponseFields

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


async def test_idle_environment(grant_buffer_env):
    observation = await grant_buffer_env.cycle()
    assert observation.d is None
    assert not observation.e_fire
    assert not observation.h_fire
    await grant_buffer_env.finish()


async def test_grant_environment(grant_buffer_env):
    """Compare one legal Grant and return its accepted sink on a later edge."""
    await _exercise_grant(grant_buffer_env)


async def _exercise_grant(grant_buffer_env):
    task = MainPipeTask(
        uid=1, address=Address(3, 0x51),
        response=ResponseFields(Opcode.GRANT, source=0x35, param=0, keyword=False),
        line=0,
    )
    await grant_buffer_env.cycle(CycleIntent(task=task))
    delivery = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert delivery.d_fire
    assert delivery.d_uid == task.uid
    assert delivery.d.source == task.response.source

    # Route E only after the complete D response has actually transferred.
    ack = grant_buffer_env.grant_ack(task.uid)
    assert ack.token.sink == delivery.d.sink
    accepted = await grant_buffer_env.cycle(CycleIntent(ack=ack))
    assert accepted.e_fire
    assert accepted.e_sink == delivery.d.sink
    assert accepted.ack_uid == task.uid
    await grant_buffer_env.finish()


@pytest.mark.parametrize("fault", ["d_source", "e_sink_upper_bit"])
async def test_rejects_corrupt_transfer_sample(grant_buffer_env, monkeypatch, fault):
    """Reject one altered observation, then deliver the original edge once."""
    check_edge = GrantBufferChecker.check_edge
    rejections = 0

    def check_with_fault(checker, intent, observation, slots_after):
        nonlocal rejections
        if fault == "d_source" and observation.d_fire:
            changed_d = replace(observation.d, source=observation.d.source ^ 1)
            bad_sample = replace(observation, d=changed_d)
            expected_error = r"^D UID 1 beat 1: expected"
        elif fault == "e_sink_upper_bit" and observation.e_fire:
            # Preserve the low slot index while corrupting the full 8-bit sink.
            bad_sample = replace(observation, e_sink=observation.e_sink ^ 0x80)
            expected_error = r"^E UID 1 full sink: expected"
        else:
            return check_edge(checker, intent, observation, slots_after)

        # Each designated comparison rejects before committing the edge.
        with pytest.raises(AssertionError, match=expected_error):
            check_edge(checker, intent, bad_sample, slots_after)
        rejections += 1
        return check_edge(checker, intent, observation, slots_after)

    monkeypatch.setattr(GrantBufferChecker, "check_edge", check_with_fault)
    await _exercise_grant(grant_buffer_env)
    assert rejections == 1


async def test_grant_data_hold_and_completion(grant_buffer_env):
    """Observe two D beats, hold the second, and require a later E transfer."""
    low, high = 0x1234, (1 << 255) | 0x5678
    task = MainPipeTask(
        uid=2, address=Address(7, 0x62),
        response=ResponseFields(Opcode.GRANT_DATA, source=0x49, param=0, keyword=False),
        line=(high << 256) | low,
    )
    await grant_buffer_env.cycle(CycleIntent(task=task))
    offered = await grant_buffer_env.cycle()
    assert offered.d is not None and not offered.d_fire
    with pytest.raises(ValueError, match=r"^UID 2 has no eligible first accepted D grant$"):
        grant_buffer_env.grant_ack(task.uid)

    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first.d_fire and (first.d_uid, first.d_beat) == (task.uid, 0)
    assert first.d.data == low
    for _ in range(2):
        held = await grant_buffer_env.cycle()
        assert not held.d_fire and (held.d_uid, held.d_beat) == (task.uid, 1)
        assert held.d is not None and (held.d.data, held.d.sink) == (high, first.d.sink)

    last = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert last.d_fire and (last.d_uid, last.d_beat) == (task.uid, 1)
    assert last.d == held.d
    with pytest.raises(AssertionError, match=r"^outstanding obligations: .*'E slots': \(\(0, 2\),\)"):
        await grant_buffer_env.finish()

    ack = grant_buffer_env.grant_ack(task.uid)
    assert ack.token.cycle == first.cycle
    assert ack.token.sink == first.d.sink
    accepted = await grant_buffer_env.cycle(CycleIntent(ack=ack))
    assert accepted.e_fire and accepted.ack_uid == task.uid
    assert accepted.e_sink == first.d.sink
    await grant_buffer_env.finish()
