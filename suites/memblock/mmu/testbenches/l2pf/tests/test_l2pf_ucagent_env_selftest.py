"""Environment and comparison self-checks with known-good/bad samples.

These tests validate the interaction, sampling, and comparison chain only.
They are marked ``selftest`` and are not DUT functional coverage credit.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.l2pf.checker import DecodedOutputs, check_matrix_outputs
from suites.memblock.mmu.testbenches.l2pf.model import candidate_vpn


GOOD_OUTPUT = DecodedOutputs(
    valid=1,
    vpn=0x80,
    s2xlate=3,
    valid_width=1,
    vpn_width=38,
    s2xlate_width=2,
)

SELFTEST_VALID = "SELFTEST-ENV-VALID"
SELFTEST_ADDR = "SELFTEST-ENV-ADDR"
SELFTEST_VALID_NEG = "SELFTEST-ENV-VALID-NEG"
SELFTEST_ADDR_NEG = "SELFTEST-ENV-ADDR-NEG"


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_checker_accepts_good_and_rejects_single_field_errors(ut_check):
    """Known-good passes; each single-field mutation is rejected at its field."""
    check_matrix_outputs(
        ut_check,
        SELFTEST_VALID,
        expected_valid=1,
        expected_vpn=0x80,
        expected_s2xlate=3,
        actual=GOOD_OUTPUT,
    )

    mutations = (
        (replace(GOOD_OUTPUT, vpn=0x88), SELFTEST_ADDR_NEG),
        (replace(GOOD_OUTPUT, vpn=GOOD_OUTPUT.vpn | (1 << 37)), SELFTEST_ADDR_NEG),
        (replace(GOOD_OUTPUT, valid=0), SELFTEST_VALID_NEG),
        (replace(GOOD_OUTPUT, s2xlate=1), SELFTEST_VALID_NEG),
    )
    for wrong, negative_id in mutations:
        with pytest.raises(ScoreboardMismatch, match=negative_id):
            check_matrix_outputs(
                ut_check,
                negative_id,
                expected_valid=1,
                expected_vpn=0x80,
                expected_s2xlate=3,
                actual=wrong,
            )

    # Invalid transaction addresses are outside the assertion domain and may vary.
    invalid_variant = replace(GOOD_OUTPUT, valid=0, vpn=0x1234)
    check_matrix_outputs(
        ut_check,
        SELFTEST_VALID,
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=3,
        actual=invalid_variant,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_real_dut_known_good_and_derived_negative_controls(uca_l2pf_env, ut_check):
    """Real DUT good sample passes; derived single-field bad samples are identified."""
    env = uca_l2pf_env
    widths = env.check_spec_widths()
    assert widths == (1, 38, 2), f"unexpected L2TlbPrefetch bound widths: {widths}"

    asserted, released = await env.reset()
    assert asserted.pre.valid == 0, "reset did not clear valid before the held edge"
    assert asserted.post.valid == 0, "valid not cleared while reset was held"
    assert released.post.valid == 0, "reset release produced a request"

    good = await env.cycle(in_valid=1, in_vpn=0, out_ready=0)
    assert good.pre.valid == 0, "input bypassed combinationally to io_out_valid"
    assert good.post.valid == 1, "input did not create a pending request after the edge"
    assert good.post.vpn == candidate_vpn(0) == 8, (
        f"expected candidate address 8 for VPN 0, got {good.post.vpn!r}"
    )
    assert good.post.s2xlate == 0, "priv_virt=0 must produce translation code 00"

    check_matrix_outputs(
        ut_check,
        SELFTEST_VALID,
        expected_valid=1,
        expected_vpn=8,
        expected_s2xlate=0,
        actual=good.post,
    )
    check_matrix_outputs(
        ut_check,
        SELFTEST_ADDR,
        expected_valid=1,
        expected_vpn=8,
        expected_s2xlate=0,
        actual=good.post,
    )

    wrong_address = replace(good.post, vpn=0x10)
    with pytest.raises(ScoreboardMismatch, match=SELFTEST_ADDR_NEG):
        check_matrix_outputs(
            ut_check,
            SELFTEST_ADDR_NEG,
            expected_valid=1,
            expected_vpn=8,
            expected_s2xlate=0,
            actual=wrong_address,
        )

    wrong_valid = replace(good.post, valid=0)
    with pytest.raises(ScoreboardMismatch, match=SELFTEST_VALID_NEG):
        check_matrix_outputs(
            ut_check,
            SELFTEST_VALID_NEG,
            expected_valid=1,
            expected_vpn=8,
            expected_s2xlate=0,
            actual=wrong_valid,
        )

    accepted = await env.cycle(out_ready=1)
    assert accepted.expectation.handshake is True, "pending request did not handshake"
    assert accepted.pre.valid == 1 and accepted.pre.vpn == 8, (
        f"handshake did not use pre-edge payload: {accepted.pre!r}"
    )
    assert accepted.post.valid == 0, "accepted request was not cleared without input"


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_async_reset_clears_valid_between_edges(uca_l2pf_env):
    """Async reset clears the pending valid bit before the next rising edge."""
    env = uca_l2pf_env
    await env.reset()
    loaded = await env.cycle(in_valid=1, in_vpn=0)
    assert loaded.post.valid == 1, "failed to establish request before reset test"
    cleared = await env.cycle(reset=1)
    assert cleared.pre.valid == 0, "reset did not clear io_out_valid asynchronously"
    assert cleared.post.valid == 0, "reset did not hold io_out_valid clear across edge"
