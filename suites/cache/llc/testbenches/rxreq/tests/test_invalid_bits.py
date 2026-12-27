"""Structural RXREQ idle patterns followed by one source-bound transaction."""
from dataclasses import replace

import pytest

from suites.cache.llc.testbenches.rxreq.transactions import ReadNotSharedDirtyWitness


@pytest.mark.api
@pytest.mark.scenario("RX-WAIT")
@pytest.mark.parametrize("control", ["quiet", "without_src", "all"])
async def test_invalid_bits_do_not_allocate(rxreq_startup_env, control):
    """Check that idle bits cannot consume the first post-reset allocation."""
    rxreq_env = rxreq_startup_env
    request = ReadNotSharedDirtyWitness(uid=71)
    original = request.payload
    for field, mask in (("tgtID", 0x2c0), ("srcID", 0x48), ("pCrdType", 0x2)):
        changed = control == "all" or (control == "without_src" and field != "srcID")
        value = getattr(original, field)
        pattern = replace(original, **{field: value | mask}) if changed else original
        for payload in (pattern, pattern, original):
            assert await rxreq_env.idle(bits=payload) is None
            for sample in (rxreq_env.last_edge.pre, rxreq_env.last_edge.post):
                assert not sample.req_valid and not sample.task_valid
                assert not sample.req_ready and not sample.task_ready
                assert sample.task["reqID"] == 0 and sample.request == payload
            assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == ()
    accepted = await rxreq_env.offer(request, ready=True)
    assert (accepted.uid, accepted.cycle) == (request.uid, rxreq_env.last_edge.cycle)
    assert (accepted.task["tgtID"], accepted.task["srcID"], accepted.task["txnID"]) == (2, 0, 0)
    assert (accepted.task["chiOpcode"], accepted.task["tag"], accepted.task["set"],
            accepted.task["bank"], accepted.task["off"]) == (0x26, 0x400, 0, 0, 0)
    assert (rxreq_env.last_edge.pre.low_id, rxreq_env.last_edge.post.low_id) == (0, 1)
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (request.uid,)
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (request.uid,)
    assert rxreq_env.last_edge.post.low_id == 1
