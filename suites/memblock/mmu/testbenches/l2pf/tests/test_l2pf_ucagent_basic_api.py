"""Basic transaction API cases on the real L2TlbPrefetch DUT.

Each case walks the public environment API (reset, send, wait_response, accept
and finish) and compares the contract-defined first response against
specification-derived expected values through ``ut_check`` matrix ids.
"""

import pytest

from suites.memblock.mmu.testbenches.l2pf.checker import check_matrix_outputs
from suites.memblock.mmu.testbenches.l2pf.transactions import CycleInputs, ModeConfig, SourceRequest

MAX_VPN = (1 << 38) - 1


def _assert_finish(report, *, offered, accepted, responded, cancelled=0):
    assert report.offered == offered
    assert report.accepted == accepted
    assert report.responded == responded
    assert report.cancelled == cancelled
    assert report.finished == offered
    assert report.widths_match_spec is True


@pytest.mark.api
@pytest.mark.scenario("S-SEND-EMPTY-LOAD")
async def test_api_empty_load_transaction(uca_l2pf_env, ut_check):
    """Offer one request, take the first response, accept it and settle."""
    env = uca_l2pf_env
    await env.reset()
    mode = ModeConfig(priv_virt=1, vsatp_mode=0x8, hgatp_mode=0)
    handle = await env.send(SourceRequest(vpn=0x100), mode=mode, out_ready=0)

    assert handle.offered is True
    response = await env.wait_response(handle, timeout_cycles=0)
    assert response.valid == 1
    assert response.vpn == 0x108  # ((0x100 >> 3) + 1) << 3
    assert response.s2xlate == 1  # priv_virt=1, vsatp nonzero, hgatp zero
    assert response.edge == handle.offered_edge
    assert response.widths_match_spec

    check_matrix_outputs(
        ut_check,
        "M-SEND-EMPTY-VALID",
        expected_valid=1,
        expected_vpn=0x108,
        expected_s2xlate=1,
        actual=response,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-EMPTY-ADDR",
        expected_valid=1,
        expected_vpn=0x108,
        expected_s2xlate=1,
        actual=response,
    )

    accepted = await env.accept(handle, timeout_cycles=1)
    assert handle.accepted is True
    assert handle.accepted_edge == handle.offered_edge + 1
    assert accepted.expectation.handshake is True
    assert accepted.pre.valid == 1
    assert accepted.pre.vpn == 0x108
    assert accepted.pre.s2xlate == 1
    assert accepted.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-EMPTY-ADDR",
        expected_valid=1,
        expected_vpn=0x108,
        expected_s2xlate=1,
        actual=accepted.pre,
    )

    report = await env.finish(handles=[handle], observe_cycles=2)
    _assert_finish(report, offered=1, accepted=1, responded=1)
    assert report.observed_idle_cycles == 2


@pytest.mark.api
@pytest.mark.scenario("S-SEND-BOUNDARY-WRAP")
@pytest.mark.parametrize(
    "vpn, expected_vpn, matrix_id",
    [
        (0, 8, "M-SEND-LOW3-ALIGN"),
        (7, 8, "M-SEND-LOW3-ALIGN"),
        (MAX_VPN, 0, "M-SEND-WRAP-MAX"),
    ],
)
async def test_api_boundary_and_wrap_vpn(uca_l2pf_env, ut_check, vpn, expected_vpn, matrix_id):
    """Boundary VPNs ignore the low three bits and wrap at 38-bit maximum."""
    env = uca_l2pf_env
    await env.reset()
    mode = ModeConfig(priv_virt=0, vsatp_mode=0, hgatp_mode=0)
    handle = await env.send(SourceRequest(vpn=vpn), mode=mode, out_ready=0)

    response = await env.wait_response(handle, timeout_cycles=0)
    assert response.valid == 1
    assert response.vpn == expected_vpn
    assert response.s2xlate == 0
    check_matrix_outputs(
        ut_check,
        matrix_id,
        expected_valid=1,
        expected_vpn=expected_vpn,
        expected_s2xlate=0,
        actual=response,
    )

    accepted = await env.accept(handle, timeout_cycles=1)
    assert handle.accepted is True
    assert accepted.expectation.handshake is True
    assert accepted.pre.valid == 1
    assert accepted.pre.vpn == expected_vpn
    assert accepted.post.valid == 0

    report = await env.finish(handles=[handle], observe_cycles=1)
    _assert_finish(report, offered=1, accepted=1, responded=1)


@pytest.mark.api
@pytest.mark.scenario("S-SEND-WAIT-IDLE")
async def test_api_wait_hold_then_accept(uca_l2pf_env, ut_check):
    """Waiting request holds valid and address across idle cycles."""
    env = uca_l2pf_env
    await env.reset()
    mode = ModeConfig(priv_virt=0, vsatp_mode=0, hgatp_mode=0)
    handle = await env.send(SourceRequest(vpn=0x30), mode=mode, out_ready=0)

    response = await env.wait_response(handle, timeout_cycles=0)
    assert response.valid == 1
    assert response.vpn == 0x38

    for _ in range(3):
        held = await env.cycle(CycleInputs(
            priv_virt=mode.priv_virt,
            vsatp_mode=mode.vsatp_mode,
            hgatp_mode=mode.hgatp_mode,
            out_ready=0,
        ))
        assert held.pre.valid == 1
        assert held.pre.vpn == 0x38
        assert held.post.valid == 1
        assert held.post.vpn == 0x38
        assert held.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-WAIT-HOLD-VALID",
            expected_valid=1,
            expected_vpn=0x38,
            expected_s2xlate=0,
            actual=held.pre,
        )
        check_matrix_outputs(
            ut_check,
            "M-SEND-WAIT-HOLD-ADDR",
            expected_valid=1,
            expected_vpn=0x38,
            expected_s2xlate=0,
            actual=held.post,
        )

    accepted = await env.accept(handle, timeout_cycles=1)
    assert handle.accepted is True
    assert accepted.expectation.handshake is True
    assert accepted.pre.valid == 1
    assert accepted.pre.vpn == 0x38
    assert accepted.post.valid == 0

    report = await env.finish(handles=[handle], observe_cycles=2)
    _assert_finish(report, offered=1, accepted=1, responded=1)


@pytest.mark.api
@pytest.mark.scenario("S-MODE-REALTIME-CHANGE")
async def test_api_mode_realtime_change_while_waiting(uca_l2pf_env, ut_check):
    """Changing mode while waiting updates the encoding and the handshake."""
    env = uca_l2pf_env
    await env.reset()
    initial_mode = ModeConfig(priv_virt=1, vsatp_mode=0, hgatp_mode=0)
    handle = await env.send(
        SourceRequest(vpn=0x20), mode=initial_mode, out_ready=0
    )

    response = await env.wait_response(handle, timeout_cycles=0)
    assert response.valid == 1
    assert response.vpn == 0x28
    assert response.s2xlate == 0

    changed_mode = ModeConfig(priv_virt=1, vsatp_mode=0x2, hgatp_mode=0x4)
    changed = await env.cycle(CycleInputs(
        priv_virt=changed_mode.priv_virt,
        vsatp_mode=changed_mode.vsatp_mode,
        hgatp_mode=changed_mode.hgatp_mode,
        out_ready=0,
    ))
    assert changed.pre.valid == 1
    assert changed.pre.vpn == 0x28
    assert changed.pre.s2xlate == 3
    assert changed.post.valid == 1
    assert changed.post.vpn == 0x28
    assert changed.post.s2xlate == 3
    check_matrix_outputs(
        ut_check,
        "M-MODE-REALTIME-WAIT",
        expected_valid=1,
        expected_vpn=0x28,
        expected_s2xlate=3,
        actual=changed.pre,
    )

    accepted = await env.accept(handle, timeout_cycles=1)
    assert handle.accepted is True
    assert accepted.expectation.handshake is True
    assert accepted.pre.valid == 1
    assert accepted.pre.vpn == 0x28
    assert accepted.pre.s2xlate == 3
    assert accepted.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-MODE-HANDSHAKE-CURRENT",
        expected_valid=1,
        expected_vpn=0x28,
        expected_s2xlate=3,
        actual=accepted.pre,
    )

    report = await env.finish(handles=[handle], observe_cycles=2)
    _assert_finish(report, offered=1, accepted=1, responded=1)
