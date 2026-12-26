"""Targeted native-toggle coverage test for L2TlbPrefetch candidate data bits.

Eight distinct candidates are streamed through legal handshakes in three
rounds so each history slot receives a value, its bitwise complement, and the
value again.  Expected values come from the independent specification
arithmetic; the environment also compares every cycle against the independent
reference model.
"""

import pytest

from suites.memblock.mmu.testbenches.l2pf.checker import check_matrix_outputs
from suites.memblock.mmu.testbenches.l2pf.transactions import CANDIDATE_HIGH_WIDTH, independent_candidate_vpn

CANDIDATE_BITS_MASK = ((1 << 38) - 1) & ~7
HIGH_MASK = (1 << CANDIDATE_HIGH_WIDTH) - 1


def _candidate_to_vpn(candidate, low3):
    high_out = candidate >> 3
    in_high = (high_out - 1) & HIGH_MASK
    return (in_high << 3) | low3


def _toggle_candidates():
    base = [
        ((1 << 8) - 1) << 3,
        ((1 << 8) - 1) << 11,
        ((1 << 8) - 1) << 19,
        ((1 << 11) - 1) << 27,
    ]
    return base + [CANDIDATE_BITS_MASK ^ value for value in base] + base


def _check(ut_check, result, *, phase):
    exp = result.expectation
    actual = result.pre if phase == "pre" else result.post
    if phase == "pre":
        ev, ep, es = exp.pre_valid, exp.pre_vpn, exp.pre_s2xlate
    else:
        ev, ep, es = exp.post_valid, exp.post_vpn, exp.post_s2xlate
    check_matrix_outputs(
        ut_check,
        "M-SEND-CONTINUOUS-THROUGHPUT",
        expected_valid=ev,
        expected_vpn=ep,
        expected_s2xlate=es,
        actual=actual,
    )


@pytest.mark.scenario("S-SEND-CONTINUOUS")
async def test_candidate_bit_toggle_stream(uca_l2pf_env, ut_check):
    env = uca_l2pf_env
    mode = {"priv_virt": 1, "vsatp_mode": 1, "hgatp_mode": 1}
    candidates = _toggle_candidates()
    vpns = [_candidate_to_vpn(c, idx & 7) for idx, c in enumerate(candidates)]
    for candidate, vpn in zip(candidates, vpns):
        assert independent_candidate_vpn(vpn) == candidate
        assert candidate & 7 == 0
    assert len(set(candidates)) == 8

    await env.reset()
    first = await env.cycle(in_valid=1, in_vpn=vpns[0], out_ready=1, **mode)
    assert first.expectation.handshake is False
    assert first.pre.valid == 0
    assert first.post.valid == 1
    assert first.post.vpn == candidates[0]
    _check(ut_check, first, phase="pre")
    _check(ut_check, first, phase="post")

    for idx in range(1, len(vpns)):
        res = await env.cycle(in_valid=1, in_vpn=vpns[idx], out_ready=1, **mode)
        assert res.expectation.handshake is True
        assert res.pre.valid == 1
        assert res.pre.vpn == candidates[idx - 1]
        assert res.post.valid == 1
        assert res.post.vpn == candidates[idx]
        _check(ut_check, res, phase="pre")
        _check(ut_check, res, phase="post")

    final = await env.cycle(out_ready=1, **mode)
    assert final.expectation.handshake is True
    assert final.pre.valid == 1
    assert final.pre.vpn == candidates[-1]
    assert final.post.valid == 0
    _check(ut_check, final, phase="pre")
    _check(ut_check, final, phase="post")

    idle = await env.cycle(**mode)
    assert idle.pre.valid == 0 and idle.post.valid == 0
