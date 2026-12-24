"""Real-DUT scenarios for R-RESET (asynchronous reset family).

Reset is async active-high and clears every stage/completion valid without
clearing payloads.  Payloads are never judged while invalid.  A reset legitimately
cancels in-flight obligations, so the env drops those UID obligations before the
pulse; the release case then requires a fresh UID to traverse the full pipeline
exactly once with no stale replay.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.tests.scenario_support import assert_ex0_matches, legal_request

_VALID_OUTPUTS = (
    ("vp_rd_addr", "ren"),
    ("vp_wakeup", "wen"),
    ("resp_is0", "fail"),
    ("resp_is0", "success"),
    ("resp_is1", "fail"),
    ("resp_is1", "success"),
    ("ex0_uop", "valid"),
    ("rob_wb", "valid"),
    ("sq_wb", "valid"),
)


@pytest.mark.scenario("S-RESET-DURING")
async def test_reset_clears_all_valid_outputs(pipe_vstd__env):
    """R-RESET: while reset is high every output valid is cleared."""
    env = pipe_vstd__env
    in_flight = [
        legal_request(uid, robIdx_value=value, vpRen=1)
        for uid, value in ((1, 0x30), (2, 0x20), (3, 0x10))
    ]
    for request in in_flight:
        acceptance = await env.send(request)
        assert acceptance.accepted is True

    cancelled = env.cancel_pending(lambda uid, expected: True)
    assert set(cancelled) == {r.uid for r in in_flight}

    snapshots = await env.pulse_reset_cycles(2)
    assert len(snapshots) >= 2
    for snapshot in snapshots:
        for channel, field in _VALID_OUTPUTS:
            assert int(snapshot[channel][field]) == 0, (
                f"reset active but {channel}.{field}=1"
            )

    summary = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RESET-RESUME")
async def test_reset_release_resumes_new_transaction(pipe_vstd__env):
    """R-RESET: after release a fresh UID traverses the pipeline; no stale replay."""
    env = pipe_vstd__env
    stale = [
        legal_request(uid, robIdx_value=value, vpRen=1)
        for uid, value in ((10, 0x50), (11, 0x40))
    ]
    for request in stale:
        acceptance = await env.send(request)
        assert acceptance.accepted is True
    cancelled = env.cancel_pending(lambda uid, expected: True)
    assert set(cancelled) == {r.uid for r in stale}

    await env.pulse_reset_cycles(2)

    fresh = legal_request(200, robIdx_value=0x77, vpRen=1)
    acceptance = await env.send(fresh)
    assert acceptance.accepted is True
    snapshot = await env.receive_ex0(timeout_cycles=6)
    assert_ex0_matches(fresh, snapshot["ex0_uop"], env.raw_vp_data)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (fresh.uid,)
    assert summary["outstanding"] == 0
    for request in stale:
        assert request.uid not in summary["delivered_uids"]
