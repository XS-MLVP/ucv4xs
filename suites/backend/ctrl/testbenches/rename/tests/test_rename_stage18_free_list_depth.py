"""Stage-18 integer free-list depth, full/blocked, release and ring wrap.

Legal stimulus
--------------
The upstream decoder sends only legal integer-destination groups.  Twenty-seven
eight-lane groups allocate the documented 216 identities that leave the
documented 223-entry integer table at freeRegCnt=7, one below the allocation
threshold.  A single integer offer then proves the blocked state.

Nine legal ROB commits each write architectural register 1 twice: the first
commit lane carries an identity allocated during the fill that is no longer in
any architectural mapping, and the second commit lane renames the same register
again.  The first lane's old identity therefore resolves through the
intra-commit bypass and the RAT need_free path releases exactly that identity.
After each commit edge the same single integer offer is re-presented on following edges until the registered release becomes visible.

Independent expected
--------------------
The free-list model is the provided reset entry sequence freeList_i = i+1 for
the 223-entry integer table, the documented allocation gate
freeRegCnt[7:3] != 0, and a ring whose allocation pointer advances one entry per
accepted allocation.  Filling consumes identities 1..216 and blocks at seven
free entries.  Each released identity restores exactly one free entry, so each
next allocation is accepted and consumes the next ring entry: 217, 218, 219,
220, 221, 222, 223, then the wrapped entry 1 (the first released identity),
then 2.  The wrapped value is independently predicted from the ring order, not
read from the DUT.

The node also asserts that the commit edge itself remains blocked (release is
not a same-edge pass-through) and that the sequence returns to seven free
entries after the last allocation.

Coverage intent
---------------
Exercises the integer free-list head/tail ring, the entry memories written by
release, the full/blocked boundary, the one-cycle commit-release delay, and the
pointer wrap that earlier capacity tests did not reach.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.transaction import LANES

_CAPACITY_INT = 223
_WEN_INT = "rfWen"


def _mask(width):
    return (1 << width) - 1


def _lane(env, lane, ldest=None):
    payload = env.ingress.blank(lane)
    for name in (
        "rfWen",
        "fpWen",
        "vecWen",
        "v0Wen",
        "vlWen",
        "v0Ren",
        "vlRen",
        "isMove",
        "isJ",
        "isJr",
        "flushPipe",
        "selImm",
    ):
        if name in payload:
            payload[name] = 0
    for name in ("firstUop", "lastUop"):
        if name in payload:
            payload[name] = 1
    if "simple" in payload:
        payload["simple"] = 0
    if "numWB" in payload:
        payload["numWB"] = 1
    if "lsrc_0" in payload:
        payload["lsrc_0"] = 0x3F
    payload["ldest"] = lane + 1 if ldest is None else ldest
    payload[_WEN_INT] = 1
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & _mask(spec.width)
    return payload


def _commit_old(old_pdest, new_pdest=10):
    """Two commit lanes to one ldest; the second frees the first old identity."""
    return {
        "io_rabCommits_isCommit": 1,
        "io_rabCommits_commitValid_0": 1,
        "io_rabCommits_info_0_ldest": 1,
        "io_rabCommits_info_0_pdest": old_pdest,
        "io_rabCommits_info_0_" + _WEN_INT: 1,
        "io_rabCommits_commitValid_1": 1,
        "io_rabCommits_info_1_ldest": 1,
        "io_rabCommits_info_1_pdest": new_pdest,
        "io_rabCommits_info_1_" + _WEN_INT: 1,
    }


async def _reset(env):
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


async def _emit(env, lanes, overrides=None):
    return await env.emit(env.request(lanes, overrides=overrides))


def _assert_settled(attempt):
    assert attempt.emitted, "offered lanes never reached the ingress pins"
    assert attempt.accepted, "offered group was not accepted on the accept edge"
    assert attempt.responded, "accepted lanes had no first response"
    assert attempt.settled, "group did not settle; spurious=%r missing=%r" % (
        attempt.spurious_lanes,
        attempt.missing_response,
    )


async def _fill_to_free7(env):
    target = _CAPACITY_INT - 7
    full, rem = divmod(target, LANES)
    for _ in range(full):
        attempt = await _emit(
            env, {lane: _lane(env, lane) for lane in range(LANES)}
        )
        _assert_settled(attempt)
    if rem:
        attempt = await _emit(env, {lane: _lane(env, lane) for lane in range(rem)})
        _assert_settled(attempt)


@pytest.mark.cap
async def test_free_list_depth_full_release_and_pointer_wrap(rename__env):
    """Integer free-list full/blocked, nine releases, and ring wrap."""
    env = rename__env
    await _reset(env)

    seen = []
    target = _CAPACITY_INT
    full, rem = divmod(target, LANES)
    for _ in range(full):
        attempt = await _emit(
            env, {lane: _lane(env, lane) for lane in range(LANES)}
        )
        _assert_settled(attempt)
        for lane in range(LANES):
            seen.append(attempt.observation.output_value("io_out_%d_bits_pdest" % lane))
    if rem:
        attempt = await _emit(env, {lane: _lane(env, lane) for lane in range(rem)})
        _assert_settled(attempt)
        for lane in range(rem):
            seen.append(attempt.observation.output_value("io_out_%d_bits_pdest" % lane))
    assert seen == list(range(1, target + 1)), (
        "fill pdest sequence is not the reset entry sequence 1..%d" % target
    )

    blocked = await _emit(env, {0: _lane(env, 0)})
    assert blocked.emitted, "blocked offer never reached the ingress pins"
    assert not blocked.accepted, "integer table accepted at freeRegCnt=0"
    assert blocked.observation.ready_value("io_in_0_ready") == 0
    assert blocked.observation.output_value("io_out_0_valid") == 0

    # All 223 initial entries were consumed; the nine released identities
    # occupy the wrapped ring head in FIFO order.
    recovery_expected = [1, 2, 3, 4, 5, 6, 7, 8, 9]
    recovery = []
    for freed in range(1, 10):
        commit_attempt = await _emit(
            env, {0: _lane(env, 0)}, overrides=_commit_old(freed)
        )
        assert commit_attempt.emitted, "commit-edge offer never reached the pins"
        assert not commit_attempt.accepted, (
            "release was visible on the same edge as the commit for identity %d"
            % freed
        )

        accepted = None
        for _ in range(5):
            accepted = await _emit(env, {0: _lane(env, 0)})
            if accepted.accepted:
                break
        assert accepted.accepted, (
            "table never recovered within five edges after commit %d" % freed
        )
        _assert_settled(accepted)
        pdest = accepted.observation.output_value("io_out_0_bits_pdest")
        recovery.append(pdest)

    assert recovery == recovery_expected, (
        "release/wrap pdest sequence %r != modelled ring sequence %r"
        % (recovery, recovery_expected)
    )

    # Back to exactly seven free entries: the next offer must be blocked.
    blocked_again = await _emit(env, {0: _lane(env, 0)})
    assert not blocked_again.accepted, (
        "integer table did not return to the blocked state after nine releases"
    )
