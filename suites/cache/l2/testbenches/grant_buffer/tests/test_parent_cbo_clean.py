"""Exercise the low-occupancy CBOClean completion through the managed leaf agent."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.grant_buffer.env.parent_cbo_clean import load_quiet_clean
from suites.cache.l2.testbenches.grant_buffer.transactions import Opcode


def check_completions(delivered, credited):
    assert delivered == [
        (0, 0, Opcode.GRANT_DATA, 64), (0, 1, Opcode.GRANT_DATA, 64),
        (1, 0, Opcode.RELEASE_ACK, 81), (2, 0, Opcode.CBO_ACK, 81),
    ], "D completion identities and beats"
    assert credited == [(0, 0)], "E completion identity and full sink"


@pytest.mark.scenario("GB-INGRESS-PATHS")
async def test_quiet_cboclean_completes_new_generation(grant_buffer_env):
    delivered, credited = [], []
    for frame in load_quiet_clean():
        intent = frame.intent
        if frame.ack_uid is not None:
            ack = grant_buffer_env.grant_ack(frame.ack_uid)
            assert ack.token.sink == frame.ack_sink
            intent = replace(intent, ack=ack)
        observation = await grant_buffer_env.cycle(intent)
        assert not observation.h_valid
        assert observation.e_fire == (frame.ack_uid is not None)
        if observation.e_fire:
            credited.append((observation.ack_uid, observation.e_sink))
        elif frame.edge >= 1086:
            assert not any(slot.valid for slot in observation.slots)
        receipt = (observation.d_uid, observation.d_beat) if observation.d_fire else None
        assert receipt == frame.d_receipt
        if observation.d_fire:
            delivered.append((*receipt, observation.d.opcode, observation.d.source))

    check_completions(delivered, credited)
    old_generation = (1, *delivered[-1][1:])
    for changed in (delivered[:-1], delivered + delivered[-1:], delivered[:-1] + [old_generation]):
        with pytest.raises(AssertionError, match="D completion identities"):
            check_completions(changed, credited)
    with pytest.raises(AssertionError, match="E completion identity"):
        check_completions(delivered, credited + [(2, 0)])
    for uid in (1, 2):
        with pytest.raises(ValueError, match="no eligible first accepted D grant"):
            grant_buffer_env.grant_ack(uid)
    await grant_buffer_env.finish(observe_cycles=4)
