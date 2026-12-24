"""Basic transaction-API tests against the real native DUT.

These exercise only the public environment API (``env.offer`` /
``env.accepted_offers`` / ``env.response_events`` / ``env.writeback_events`` /
``env.finish``); they never touch a physical pin, never call ``Step`` inside an
``Execution``, and never derive an expected value from a DUT output.

The minimal legal transaction is the FADD-class FALU request from verification
scenario S-ACCEPT-BASE: explicit robIdx/fuType/opcode/latency/pdest and a
write-enable.  ``fuType[11]`` selects the FALU path in the provided spec
(P-DISPATCH); this test does not close the open IPF-ENCODE mapping, and it does
not judge numeric ALU data or fflags (no independent IEEE-754/ISA model yet).
The independent criteria are the accepted request's identity, the exactly-once
writeback by robIdx, its fp/gp write-enable, and transaction conservation.
"""

import pytest

pytestmark = [pytest.mark.api]

#: RTL-observed FALU (FADD/FMA) dispatch bit (FEX0.sv); see test_env_fixture.
#: This only selects the execution path, it is not an IPF-ENCODE proof.
FALU_FU_TYPE = 1 << 11


def _falu_request(**overrides):
    fields = dict(
        rob_flag=0,
        rob_value=2,
        rob_is_former=0,
        fu_type=FALU_FU_TYPE,
        opcode=0,
        latency=1,
        frm=0,
        pdest=6,
        fp_wen=1,
        gp_wen=0,
    )
    fields.update(overrides)
    return fields


@pytest.mark.scenario("S-ACCEPT-BASE")
async def test_single_legal_falu_offer_accept_response_finish(pipe_falu_fmul_fcvt_fcmp__env):
    """A legal request is accepted once, writes back once, and settles."""
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})

    offer = await env.offer(**_falu_request())

    # Acceptance is the valid rising edge (no ready), distinct from response.
    assert offer.accepted is True
    assert offer.accept_tick is not None
    assert env.accepted_offers() == [offer]

    await env.finish(observe_cycles=4)

    # The writeback event is joined by the *offered* robIdx, once only.
    writebacks = [e for e in env.writeback_events() if e.rob_key == (0, 2, 0)]
    assert len(writebacks) == 1
    assert (writebacks[0].fp_wen, writebacks[0].gp_wen) == (1, 0)

    # A successful normal instruction produces a response event at a
    # completed stage; O-RESP-ID means it is correlated by stage/phase only.
    responses = env.response_events()
    assert any(
        event.success
        for event in responses
        if event.stage in ("ex0", "ex1")
    )

    report = env.checker.report
    assert (report.offers, report.ex0_checked, report.writeback_checked) == (1, 1, 1)


async def test_offer_rejects_unknown_field(pipe_falu_fmul_fcvt_fcmp__env):
    """An undeclared request field is rejected, not ignored or zero-filled."""
    env = pipe_falu_fmul_fcvt_fcmp__env
    with pytest.raises(KeyError, match="unknown request fields"):
        await env.offer(**_falu_request(), in_not_a_real_field=1)
    assert env.checker.offers == []


async def test_offer_rejects_missing_required_field(pipe_falu_fmul_fcvt_fcmp__env):
    """A request missing its identity/write obligation is rejected."""
    env = pipe_falu_fmul_fcvt_fcmp__env
    request = _falu_request()
    del request["rob_value"]
    with pytest.raises(KeyError, match="missing required request fields"):
        await env.offer(**request)
    assert env.checker.offers == []


async def test_offer_rejects_out_of_domain_field(pipe_falu_fmul_fcvt_fcmp__env):
    """A value outside its declared bit width is rejected before any drive."""
    env = pipe_falu_fmul_fcvt_fcmp__env
    with pytest.raises(ValueError, match="legal 3-bit domain"):
        await env.offer(**_falu_request(latency=8))
    assert env.checker.offers == []


async def test_offer_rejects_wrong_tuple_shape(pipe_falu_fmul_fcvt_fcmp__env):
    """A three-source field with the wrong arity is rejected."""
    env = pipe_falu_fmul_fcvt_fcmp__env
    with pytest.raises(ValueError, match="3-element tuple"):
        await env.offer(**_falu_request(), fp_ren=(1, 0))
    assert env.checker.offers == []


@pytest.mark.scenario("S-NOBP-STREAM")
async def test_no_backpressure_stream_accepts_and_completes_each(pipe_falu_fmul_fcvt_fcmp__env):
    """Back-to-back valid edges are each accepted once and drained by latency.

    The top level has no ready/valid backpressure (IPF-NOBP): every valid
    rising edge accepts exactly one uop, and each accepted identity completes
    exactly one writeback at its fixed latency with no replay.  The expected
    identities come only from the offered history, never from a DUT output.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    requests = [
        _falu_request(rob_value=10, pdest=4),
        _falu_request(rob_value=11, pdest=5),
        _falu_request(rob_value=14, pdest=6),
    ]
    offers = [await env.offer(**request) for request in requests]

    assert all(offer.accepted for offer in offers)
    assert env.accepted_offers() == offers
    assert [offer.rob_key for offer in offers] == [(0, 10, 0), (0, 11, 0), (0, 14, 0)]

    await env.finish(observe_cycles=4)

    writebacks = env.writeback_events()
    for request in requests:
        key = (0, request["rob_value"], 0)
        matched = [event for event in writebacks if event.rob_key == key]
        assert len(matched) == 1, (key, [event.rob_key for event in writebacks])
        assert (matched[0].fp_wen, matched[0].gp_wen) == (1, 0)
        assert matched[0].fp_pdest == request["pdest"]

    # Transaction conservation: exactly one writeback per accepted identity,
    # nothing replayed or duplicated on the drain cycles.
    assert len(writebacks) == len(requests)
    report = env.checker.report
    assert (report.offers, report.ex0_checked, report.writeback_checked) == (3, 3, 3)


@pytest.mark.scenario("S-WB-EXACTLY-ONCE")
async def test_writeback_exactly_once_with_matching_destination(pipe_falu_fmul_fcvt_fcmp__env):
    """Each accepted identity writes back exactly once to its requested PDEST.

    IPF-WB requires a single writeback per instruction; the destination and
    write-enable come from the offered request, so this checks the identity of
    the write (robIdx, PDEST, wen) rather than any numeric result.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    first = await env.offer(**_falu_request(rob_value=21, pdest=9))
    second = await env.offer(**_falu_request(rob_value=22, pdest=10))
    await env.finish(observe_cycles=4)

    expected = {(0, first.rob_value, 0): 9, (0, second.rob_value, 0): 10}
    writebacks = env.writeback_events()
    assert sorted(event.rob_key for event in writebacks) == sorted(expected)
    for event in writebacks:
        assert event.fp_pdest == expected[event.rob_key]
        assert (event.fp_wen, event.gp_wen) == (1, 0)
    report = env.checker.report
    assert (report.offers, report.ex0_checked, report.writeback_checked) == (2, 2, 2)
