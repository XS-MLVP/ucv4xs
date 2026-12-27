"""Managed leaf comparison for the independently reset controlled-client pair."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.grant_buffer.env.parent_grant_flight import load_grant_flight
from suites.cache.l2.testbenches.grant_buffer.transactions import GrantAck


@pytest.mark.scenario("GB-E-TRACK")
@pytest.mark.parametrize("deferred", [False, True], ids=["flight0", "flight1"])
async def test_controlled_dual_beat_grant_flight(grant_buffer_env, deferred):
    live = set()
    delivered = {}
    peak = 0
    for frame in load_grant_flight(deferred):
        intent = frame.intent
        if frame.ack_uid is not None:
            uid = frame.ack_uid
            assert uid in live and delivered[uid] == [0, 1]
            ack = grant_buffer_env.grant_ack(uid)
            assert ack.token.sink == frame.ack_sink
            if deferred and frame.edge == 1793:
                wrong = GrantAck(replace(ack.token, sink=14))
                with pytest.raises(ValueError, match="recorded D.fire history"):
                    await grant_buffer_env.cycle(replace(intent, ack=wrong))
            intent = replace(intent, ack=ack)

        observation = await grant_buffer_env.cycle(intent)
        assert sum(slot.valid for slot in observation.slots) == len(live)
        assert not observation.h_valid
        assert observation.ingress_accepted == (intent.task is not None)
        if intent.task is not None:
            assert observation.ingress_uid == intent.task.uid
            if intent.task.tracks_e:
                assert intent.task.uid not in live
                live.add(intent.task.uid)
        if observation.d_fire:
            receipt = (observation.d_uid, observation.d_beat)
            assert receipt == frame.d_receipt
            delivered.setdefault(observation.d_uid, []).append(observation.d_beat)
        else:
            assert frame.d_receipt is None
        assert observation.ack_uid == frame.ack_uid
        assert observation.e_fire == (frame.ack_uid is not None)
        if observation.e_fire:
            assert observation.e_sink == frame.ack_sink
            live.remove(observation.ack_uid)
        peak = max(peak, len(live))

    assert delivered == {**{uid: [0, 1] for uid in range(17)}, 17: [0]}
    assert not live and peak == (16 if deferred else 1)
    await grant_buffer_env.finish(observe_cycles=4)
