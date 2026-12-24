"""Positive and single-error controls for the environment comparison chain."""

import pytest

from suites.backend.ctrl.testbenches.fusion_decoder.checker import FusionDecoderChecker


PAIR0_WORD0 = 0x02001293
PAIR0_WORD1 = 0x0202D293


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_wrong_field_at_compare(fusion_decoder__env):
    """A wrong expected field must fail at the declared comparison point."""

    env = fusion_decoder__env
    snapshot = await env.drive_pair(0, PAIR0_WORD0, PAIR0_WORD1)
    assert snapshot.clear_vector() & 0x01

    with pytest.raises(Exception) as excinfo:
        env.checker.check_expected({"clear": {"clear1": 0}}, snapshot.outputs)

    message = str(excinfo.value)
    assert "clear1" in message or "Mismatch" in type(excinfo.value).__name__
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_wrong_identity(fusion_decoder__env):
    """An expected identity that does not exist in the snapshot must fail."""

    env = fusion_decoder__env
    snapshot = await env.drive_pair(0, PAIR0_WORD0, PAIR0_WORD1)

    with pytest.raises(AssertionError, match="missing field 'out7'"):
        env.checker.check_expected({"out": {"out7": {"valid": 0}}}, snapshot.outputs)

    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_dropped_response(fusion_decoder__env):
    """A declared accepted response that never appears must fail completion."""

    env = fusion_decoder__env
    snapshot = await env.drive_pair(0, PAIR0_WORD0, PAIR0_WORD1)
    checker = FusionDecoderChecker()
    checker.expect_accepted(1)
    checker.observe(snapshot, accepted_pairs=())

    with pytest.raises(AssertionError, match="completion obligation failed"):
        checker.finish()

    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_zero_observation():
    """A checker with no reached cycle cannot claim completion."""

    checker = FusionDecoderChecker()
    with pytest.raises(AssertionError, match="reached no cycle observations"):
        checker.finish()
