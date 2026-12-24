"""Reset and single legal pair smoke test for the environment infrastructure."""

import pytest


# Representative fusionVec_0 pair: both rd nonzero and rd0 == rs1 of slot1.
PAIR0_WORD0 = 0x02001293
PAIR0_WORD1 = 0x0202D293


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reset_and_single_pair_smoke(fusion_decoder__env):
    env = fusion_decoder__env
    env.checker.expect_cycles(6)
    env.checker.expect_accepted(1)
    assert env.checker.reset_high_cycles >= 1
    assert env.checker.reset_release_seen

    expected = {
        "clear": {f"clear{i}": (1 if i == 1 else 0) for i in range(1, 8)},
        "out": {
            f"out{i}": {"valid": (1 if i == 0 else 0)}
            for i in range(7)
        },
    }
    snapshot = await env.drive_pair(0, PAIR0_WORD0, PAIR0_WORD1, expected=expected)
    assert env.checker.accepted == 1
    assert snapshot.clear_vector() == 0x01
    assert snapshot.out_valid_vector() == 0x01
    await env.finish()
