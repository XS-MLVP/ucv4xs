"""Self-check of the stable base transaction API (stage 9).

These checks exercise the environment/transaction boundary itself: unknown and
missing uop fields are rejected, out-of-domain values are rejected, and a
minimal legal uop can be emitted, accepted, and later observed at the ex0
mirror while the completion ledger stays honest. They are infrastructure
self-checks (``selftest``/``envcheck``); passing proves the API wiring, not the
full numeric or protocol correctness of the DUT.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env import Uop, UopFieldError
from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env.uop import UOP_FIELDS, expected_ex0_identity

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_unknown_uop_field_rejected():
    with pytest.raises(UopFieldError) as info:
        Uop.minimal(not_a_field=1)
    assert "not_a_field" in str(info.value)


def test_missing_uop_field_rejected():
    # ``complete`` requires every field, so a partial mapping must be refused.
    with pytest.raises(UopFieldError) as info:
        Uop.complete({"valid": 1, "robIdx_value": 1})
    assert "missing required uop field" in str(info.value)


def test_out_of_width_rejected():
    with pytest.raises(UopFieldError) as info:
        Uop.minimal(fuType=1 << 32)
    assert "fuType" in str(info.value)


def test_out_of_route_domain_rejected():
    # Seven M2 write-back bypass routes are populated (0..6); index 15 is a
    # within-width but illegal route and must fail at the boundary.
    with pytest.raises(UopFieldError) as info:
        Uop.minimal(bypassSource_0=15)
    assert "bypassSource_0" in str(info.value)


def test_minimal_uop_maps_every_entry_pin():
    uop = Uop.minimal(rob_idx_value=0x2A)
    pins = uop.to_pins()
    assert len(pins) == len(UOP_FIELDS)
    assert pins["in_is0Next_valid"] == 1
    assert pins["in_is0Next_bits_robIdx_value"] == 0x2A


def test_expected_identity_follows_realtime_frm_rule():
    uop = Uop.minimal(rob_idx_value=3, frm=0x7, latency=1)
    expected = expected_ex0_identity(uop, in_frm=0x2)
    assert expected["out_ex0_bits_ctrl_frm"] == 0x2
    assert expected["out_ex0_bits_ctrl_robIdx_value"] == 3
    assert expected["out_ex0_bits_ctrl_latency"] == 1


async def test_offer_accept_then_response_identity(pipe_falu_fmul_fdiv_1__env):
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()
    uop = Uop.minimal(rob_idx_value=0x2A, uopIdx=0, latency=0)

    offer = await env.offer(uop)
    assert offer.emitted is True
    assert offer.accepted is True
    assert offer.expected_ex0["out_ex0_bits_ctrl_robIdx_value"] == 0x2A

    response = await env.receive(offer, timeout_cycles=8)
    assert offer.matches_ex0(response.snapshot)
    # Compare against the full ex0 channel: the identity expectation covers both
    # the ctrl and bypassCtrl sub-channels of the execute-entry mirror.
    env.checker.check_fields(
        offer.expected_ex0,
        response.snapshot.channels["ex0"],
        label="ex0.identity",
    )
    # is0/is1 success are architecturally constant 0; success is via ex0Resp.
    assert response.snapshot.resp("out_is0Resp").success == 0
    assert response.snapshot.resp("out_is1Resp").success == 0
    assert await env.finish() is True


async def test_finish_detects_unsettled_accepted_offer(pipe_falu_fmul_fdiv_1__env):
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()
    offer = await env.offer(Uop.minimal(rob_idx_value=0x11))
    assert offer.accepted is True
    with pytest.raises(RuntimeError) as info:
        await env.finish()
    assert str(offer.uid) in str(info.value)
    # Settling the response clears the debt; finish then passes.
    await env.receive(offer, timeout_cycles=8)
    assert await env.finish() is True


async def test_reset_offer_is_emitted_but_not_accepted(pipe_falu_fmul_fdiv_1__env):
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()
    offer = await env.offer(Uop.minimal(rob_idx_value=0x33), reset=1)
    assert offer.emitted is True
    assert offer.accepted is False
    assert offer.expected_ex0 == {}
    # No obligation is created for an unaccepted emission.
    assert await env.finish() is True
