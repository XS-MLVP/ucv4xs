"""Self-checks for the public transaction API and its field validation."""

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent import (
    SPEC_REPLY_WIDTHS,
    ExpectedReply,
    FillRequest,
    MissingPortError,
    QueryRequest,
    TransactionFieldError,
)


def make_tag(tag25, group, byte_sel=0, low3=0):
    """Build a 36-bit query/fill tag: [35:11]=tag25, [10:6]=group, [5:3]=byte."""
    return (tag25 << 11) | (group << 6) | (byte_sel << 3) | low3


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_transaction_field_validation():
    """Unknown/missing fields and out-of-range or non-int values are rejected."""
    query = QueryRequest.from_fields({"order": 0x5A, "tag": 0x123})
    assert (query.order, query.tag) == (0x5A, 0x123)
    with pytest.raises(TransactionFieldError, match="unknown"):
        QueryRequest.from_fields({"order": 1, "tag": 2, "bogus": 3})
    with pytest.raises(TransactionFieldError, match="missing"):
        QueryRequest.from_fields({"order": 1})
    with pytest.raises(ValueError, match="8-bit"):
        QueryRequest(order=0x100, tag=0)
    with pytest.raises(ValueError, match="36-bit"):
        QueryRequest(order=0, tag=1 << 36)
    with pytest.raises(TypeError):
        QueryRequest(order=True, tag=0)

    fill = FillRequest.from_fields({"tag": 1, "data": 2})
    assert (fill.tag, fill.data) == (1, 2)
    with pytest.raises(TransactionFieldError, match="unknown"):
        FillRequest.from_fields({"tag": 1, "data": 2, "extra": 0})
    with pytest.raises(TransactionFieldError, match="missing"):
        FillRequest.from_fields({"tag": 1})
    with pytest.raises(ValueError, match="64-bit"):
        FillRequest(tag=0, data=1 << 64)
    with pytest.raises(TypeError):
        FillRequest(tag=0, data=False)

    assert ExpectedReply(hit=1, cfs=0xFF, order=0xFF).spec_widths == SPEC_REPLY_WIDTHS
    with pytest.raises(ValueError, match="expected reply"):
        ExpectedReply(hit=2, cfs=0, order=0)
    with pytest.raises(ValueError, match="expected reply"):
        ExpectedReply(hit=1, cfs=0x100, order=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_env_admission_validation(uca_bitmapcache_env):
    """Environment transaction methods reject unknown fields and bad ranges."""
    env = uca_bitmapcache_env
    with pytest.raises(MissingPortError, match="unknown input"):
        env.set_inputs(no_such_port=1)
    with pytest.raises(ValueError, match="8-bit"):
        env.send_query(0x100, 0)
    with pytest.raises(ValueError, match="36-bit"):
        env.send_query(0, 1 << 36)
    with pytest.raises(TypeError):
        env.send_query(True, 0)
    with pytest.raises(ValueError, match="64-bit"):
        await env.fill(0, 1 << 64)
    with pytest.raises(TransactionFieldError):
        await env.pulse()
    with pytest.raises(ValueError, match="timeout_cycles"):
        await env.wait_response(timeout_cycles=0)
    with pytest.raises(ValueError, match="hold_cycles"):
        await env.reset(hold_cycles=0)
    with pytest.raises(TypeError):
        await env.backpressure(1, ready=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_sent_accepted_response_finish_distinction(uca_bitmapcache_env, ut_check):
    """Issued, accepted, response returned and finished are distinct events."""
    env = uca_bitmapcache_env
    await env.reset()
    tag = make_tag(0x12345, group=0, byte_sel=2)
    data = 0x0807060504030201
    await env.fill(tag, data)
    assert (env.issued, env.accepted, env.consumed, env.inflight) == (0, 0, 0, 0)

    request = env.send_query(0x5A, tag)
    assert env.issued == 1
    assert env.accepted == 0
    assert env.inflight == 0
    with pytest.raises(RuntimeError, match="awaiting acceptance"):
        env.send_query(0x5B, tag)

    acceptance = await env.wait_accept(request)
    assert acceptance.request == request
    assert acceptance.snapshot.io_req_ready == 1
    assert env.accepted == 1
    assert env.inflight == 1

    presented = await env.wait_response(timeout_cycles=8, ready=False)
    assert presented.io_resp_valid == 1
    assert env.consumed == 0
    assert env.inflight == 1

    reply = await env.receive_reply(timeout_cycles=8)
    assert env.consumed == 1
    assert env.inflight == 0
    assert reply.widths == SPEC_REPLY_WIDTHS

    expected = ExpectedReply(hit=1, cfs=(data >> (8 * 2)) & 0xFF, order=0x5A)
    assert expected.values == (1, 0x03, 0x5A)
    env.check_reply("M-MATCH-HIT", expected=expected, snapshot=presented)
    with pytest.raises(ScoreboardMismatch, match="M-MATCH-HIT"):
        env.check_reply(
            "M-MATCH-HIT",
            expected=ExpectedReply(hit=1, cfs=0x04, order=0x5A),
            snapshot=presented,
        )

    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["issued"] == 1
    assert result["accepted"] == 1
    assert result["consumed"] == 1
    assert result["inflight"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_miss_property_and_finish_obligation(uca_bitmapcache_env, ut_check):
    """A miss returns hit=0 and order; finish never clears an outstanding query."""
    env = uca_bitmapcache_env
    await env.reset()
    tag = make_tag(0x0ABCD, group=2, byte_sel=1)
    await env.offer_query(0x33, tag)
    assert env.inflight == 1
    with pytest.raises(TimeoutError, match="accepted obligation"):
        await env.finish(timeout_cycles=0, observe_cycles=0)

    reply = await env.receive_reply(timeout_cycles=8)
    assert reply.hit == 0
    assert reply.order == 0x33
    assert reply.widths == SPEC_REPLY_WIDTHS
    ut_check("M-MATCH-MISS", expected=(0, 0x33), actual=(reply.hit, reply.order))

    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0
