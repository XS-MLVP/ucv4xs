"""Basic transaction-API functional scenarios on the real IssuePipeVstd DUT.

These are the directed ``@pytest.mark.api`` cases for the transaction API that is
actually implemented by ``transactions.py`` / ``env/__init__.py`` /
``checker.py``: emit one whole ``issue.request`` payload, decide acceptance at
the sampling ``posedge clock`` (the DUT has no ready), and settle every accepted
UID exactly once at ``ex0.uop`` with the pure forwarding identity from the
request history.

Scope note: only the normal accepted -> forwarded path is exercised here.
Flush cancellation, entry-failure suppression and the bypass/writeback data
selection belong to later behaviour families and are not claimed by these
cases.  ``uid`` is software identity; it is never driven onto a pin.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.transactions import EX0_FIELDS, IssueRequest

pytestmark = pytest.mark.api

_PIPELINE_WINDOW = 5


def _legal_request(
    uid: int,
    *,
    opcode: int | None = None,
    robIdx_value: int | None = None,
    pdest: int | None = None,
    psrc: int = 0xA5,
    chanelIdx: int = 1,
    uopIdx: int = 2,
    bypassSource_idx: int = 3,
    sqIdx_value: int = 5,
) -> IssueRequest:
    """Build a distinct, fully specified legal transaction for ``uid``."""
    return IssueRequest.minimal(
        uid=uid,
        opcode=(0x120 + uid) & 0xFFF if opcode is None else opcode,
        robIdx_value=(0x30 + uid) & 0xFF if robIdx_value is None else robIdx_value,
        pdest=(0x40 + uid) & 0xFF if pdest is None else pdest,
        psrc=psrc,
        chanelIdx=chanelIdx,
        uopIdx=uopIdx,
        bypassSource_idx=bypassSource_idx,
        sqIdx_value=sqIdx_value,
    )


def _assert_forwarded(request: IssueRequest, ex0, raw_data: int) -> None:
    """Compare every execution-level field against the independent identity."""
    expected = request.independent_expected(raw_data).as_dict()
    mismatched = {
        name: (expected[name], int(ex0[name]))
        for name in EX0_FIELDS
        if int(ex0[name]) != expected[name]
    }
    assert not mismatched, f"uid={request.uid} ex0 mismatch {mismatched}"


@pytest.mark.scenario("S-ACC-SINGLE", "S-EX0-VALID", "S-RESP-CONST")
async def test_api_single_request_accept_and_first_response(pipe_vstd__env):
    """One accepted request is forwarded once with the documented timing."""
    env = pipe_vstd__env
    raw = 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0
    env.set_raw_vp_data(raw)
    request = _legal_request(1, opcode=0x123, robIdx_value=0x5A, pdest=0x55)

    await env.idle(2)
    assert int(env.monitor.channel("ex0_uop")["valid"]) == 0

    emission = env.offer(request)
    assert emission.emitted is True
    assert emission.accepted is None
    accepted = await env.accept_edge()
    assert accepted.accepted is True
    assert int(env.monitor.channel("ex0_uop")["valid"]) == 0
    assert int(env.monitor.channel("resp_is0")["success"]) == 0
    assert int(env.monitor.channel("resp_is1")["fail"]) == 0

    accept_cycle = env.cycle
    snapshot = await env.receive_ex0(timeout_cycles=_PIPELINE_WINDOW)
    assert int(snapshot["ex0_uop"]["valid"]) == 1
    latency = env.cycle - accept_cycle
    assert 1 <= latency <= _PIPELINE_WINDOW, f"first ex0 latency={latency} cycles"
    _assert_forwarded(request, snapshot["ex0_uop"], raw)
    assert int(snapshot["resp_is0"]["success"]) == 0
    assert int(snapshot["resp_is1"]["fail"]) == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["emitted"] == 1
    assert summary["accepted"] == 1
    assert summary["checked_ex0"] == 1
    assert summary["outstanding"] == 0
    assert summary["delivered_uids"] == (request.uid,)
    assert all(count == 1 for count in env.checker.compared_fields.values())
    assert int(env.monitor.channel("ex0_uop")["valid"]) == 0


@pytest.mark.scenario("S-ACC-CONSEC", "S-EX0-VALID")
async def test_api_consecutive_requests_keep_order(pipe_vstd__env):
    """Consecutive accepted requests reach ex0 once each in offer order."""
    env = pipe_vstd__env
    raw = 0x112233445566778899AABBCCDDEEFF00
    env.set_raw_vp_data(raw)
    requests = [_legal_request(uid) for uid in (11, 12, 13)]

    for request in requests:
        accepted = await env.send(request)
        assert accepted.accepted is True

    for request in requests:
        snapshot = await env.receive_ex0(timeout_cycles=_PIPELINE_WINDOW)
        assert int(snapshot["ex0_uop"]["valid"]) == 1
        _assert_forwarded(request, snapshot["ex0_uop"], raw)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["emitted"] == len(requests)
    assert summary["accepted"] == len(requests)
    assert summary["checked_ex0"] == len(requests)
    assert summary["outstanding"] == 0
    assert summary["delivered_uids"] == tuple(request.uid for request in requests)
    assert all(count == len(requests) for count in env.checker.compared_fields.values())
    assert int(env.monitor.channel("ex0_uop")["valid"]) == 0


@pytest.mark.scenario("S-ACC-GAP", "S-EX0-EMPTY")
async def test_api_idle_gap_has_no_spurious_valid(pipe_vstd__env):
    """A drained gap between two requests must not raise ex0.uop.valid."""
    env = pipe_vstd__env
    raw = 0xCAFEBABE0123456789ABCDEF0FEDCBA9
    env.set_raw_vp_data(raw)

    first = _legal_request(31)
    accepted = await env.send(first)
    assert accepted.accepted is True
    snapshot = await env.receive_ex0(timeout_cycles=_PIPELINE_WINDOW)
    _assert_forwarded(first, snapshot["ex0_uop"], raw)

    first_summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert first_summary["delivered_uids"] == (first.uid,)
    assert first_summary["outstanding"] == 0

    for _ in range(3):
        await env.idle(1)
        assert int(env.monitor.channel("ex0_uop")["valid"]) == 0

    second = _legal_request(32)
    accepted = await env.send(second)
    assert accepted.accepted is True
    snapshot = await env.receive_ex0(timeout_cycles=_PIPELINE_WINDOW)
    _assert_forwarded(second, snapshot["ex0_uop"], raw)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["checked_ex0"] == 2
    assert summary["outstanding"] == 0
    assert summary["delivered_uids"] == (first.uid, second.uid)
    assert int(env.monitor.channel("ex0_uop")["valid"]) == 0
