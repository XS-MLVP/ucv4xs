"""Scenario implementations for ingress acceptance and resource gating.

This module belongs to the ingress behavior family of
`docs/spec/verification/Rename.md`.  `S-ING-01` already has a real
implementation in `tests/test_basic_api_functional.py` and is therefore not
duplicated here.

The real producer is the upstream decoder: it drives `io_in_0..7_valid` with a
contiguous lane prefix and a complete uop payload, and holds that payload while
`io_in_i_ready` is low.  The legal domain is built by `env.request`/`env.emit`
from the independent port contract `env/ports.tsv`.

Two behaviours are exercised against the real DUTRename:

* S-ING-02 holds only `io_out_0_ready` low for three rising edges.  The
  documented canOut gate is `io_out_0_ready & four canAllocate & ~walk &
  canAccept`, so every `io_in_i_ready` is 0 while the group is blocked and
  every `io_out_i_valid` is still 1 (the egress valid assignment does not
  include `io_out_0_ready`).  Raising ready accepts the eight lanes together.
* S-ING-03 blocks one canOut term at a time (integer table at seven free
  entries, `io_toLsqEnqCtrl_canAccept=0`, `io_rabCommits_isWalk=1`) and checks
  that the held group waits, then is accepted on the edge after the term is
  restored.  The integer release is produced by a real two-lane commit that
  triggers the internal RAT `need_free` path.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.transaction import LANES

#: Inferred free-list capacities from R-CAP (OPEN-CAP-01).  `canAllocate`
#: needs at least eight free entries, so filling to capacity-7 leaves the table
#: at freeRegCnt=7 and exactly one entry below the threshold.
_CAPACITY = {"int": 223, "fp": 224, "vec": 81, "vl": 31}
_WEN = {"int": "rfWen", "fp": "fpWen", "vec": "vecWen", "vl": "vlWen"}

#: Per-lane payload fields compared while a group is held on the pins.
_HELD_FIELDS = (
    "ldest",
    "fuType",
    "fuOpType",
    "numWB",
    "srcType_0",
    "srcType_1",
    "srcType_2",
    "lsrc_0",
    "isMove",
)


def _mask(width):
    return (1 << width) - 1


def _base_lane(env, lane):
    """One legal lane with every control bit explicitly set.

    `blank()` supplies every declared field at zero; the explicit controls make
    it a real destination-writing uop with no accidental group bypass and put
    its destination identity on `ldest = lane + 1`.
    """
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
    payload["ldest"] = lane + 1
    return payload


def _dest_lane(env, lane, kind="int", ldest=None):
    """A legal lane whose only destination write is of class `kind`."""
    payload = _base_lane(env, lane)
    payload[_WEN[kind]] = 1
    payload["ldest"] = lane + 1 if ldest is None else ldest
    return payload


def _group_lane(env, lane):
    """A legal eight-slot group lane with mixed srcType classes and a unique id."""
    payload = _base_lane(env, lane)
    payload["rfWen"] = 1
    payload["firstUop"] = 1 if lane == 0 else 0
    payload["lastUop"] = 1 if lane == LANES - 1 else 0
    kind = lane % 3
    payload["srcType_0"] = 1 if kind == 0 else 0
    payload["srcType_1"] = 1 if kind == 1 else 0
    payload["srcType_2"] = 1 if kind == 2 else 0
    if "lsrc_1" in payload:
        payload["lsrc_1"] = 0x3E
    if "lsrc_2" in payload:
        payload["lsrc_2"] = 0x3D
    payload["fuType"] = 0x40 + lane
    payload["fuOpType"] = lane
    payload["uopIdx"] = lane
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & _mask(spec.width)
    return payload


def _assert_payload_held(observation, lanes):
    """Every offered lane still carries its own held payload on the pins."""
    for lane, payload in lanes.items():
        assert observation.input_value("io_in_%d_valid" % lane) == 1, (
            "lane %d dropped its valid while blocked" % lane
        )
        for field in _HELD_FIELDS:
            if field not in payload:
                continue
            assert (
                observation.input_value("io_in_%d_bits_%s" % (lane, field))
                == payload[field]
            ), "lane %d field %s changed while blocked" % (lane, field)


def _assert_ready_blocked(attempt, lanes):
    """Pure ready backpressure: ready low, but egress valid stays 1."""
    assert attempt.emitted, "offered lanes never reached the pins"
    assert not attempt.accepted, "group was accepted under ready backpressure"
    assert attempt.accepted_lanes == ()
    observation = attempt.observation
    for lane in lanes:
        assert observation.ready_value("io_in_%d_ready" % lane) == 0, (
            "lane %d ready was high under lane0 ready backpressure" % lane
        )
        # The egress valid assignment does not include io_out_0_ready, so a
        # pure ready stall must keep io_out_i_valid high.
        assert observation.output_value("io_out_%d_valid" % lane) == 1, (
            "lane %d egress valid dropped on a pure ready stall" % lane
        )
    _assert_payload_held(observation, lanes)


def _assert_group_blocked(attempt, lanes):
    """A canOut-term stall: ready low and egress valid low, payload held."""
    assert attempt.emitted, "offered lanes never reached the pins"
    assert not attempt.accepted, "group was accepted while a canOut term was low"
    assert attempt.accepted_lanes == ()
    observation = attempt.observation
    for lane in lanes:
        assert observation.ready_value("io_in_%d_ready" % lane) == 0, (
            "lane %d ready was high while canOut was low" % lane
        )
        assert observation.output_value("io_out_%d_valid" % lane) == 0, (
            "lane %d produced an egress response while canOut was low" % lane
        )
    _assert_payload_held(observation, lanes)


def _assert_group_accepted(attempt, lanes):
    """One full eight-lane acceptance with the held payload forwarded."""
    assert attempt.emitted, "offered lanes never reached the pins"
    assert attempt.accepted, "group was not accepted after the term was restored"
    assert attempt.accepted_lanes == tuple(sorted(lanes))
    assert attempt.responded, "accepted lanes had no same-edge egress response"
    observation = attempt.observation
    for lane, payload in lanes.items():
        assert observation.ready_value("io_in_%d_ready" % lane) == 1
        assert observation.output_value("io_out_%d_valid" % lane) == 1
        for field in ("ldest", "fuType", "fuOpType"):
            assert (
                observation.output_value("io_out_%d_bits_%s" % (lane, field))
                == payload[field]
            ), "lane %d forwarded a wrong %s" % (lane, field)


async def _reset(env):
    """Four asserted reset edges plus one deassert edge, matching the fixture."""
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


def _commit_two_same_ldest(kind, pdest0, pdest1):
    """A two-lane commit to one ldest; lane1 resolves old_pdest through bypass."""
    return {
        "io_rabCommits_isCommit": 1,
        "io_rabCommits_commitValid_0": 1,
        "io_rabCommits_info_0_ldest": 1,
        "io_rabCommits_info_0_pdest": pdest0,
        "io_rabCommits_info_0_" + _WEN[kind]: 1,
        "io_rabCommits_commitValid_1": 1,
        "io_rabCommits_info_1_ldest": 1,
        "io_rabCommits_info_1_pdest": pdest1,
        "io_rabCommits_info_1_" + _WEN[kind]: 1,
    }


async def _fill_to_free7(env, kind):
    """Allocate capacity-7 identities so freeRegCnt==7 and canAllocate is 0."""
    target = _CAPACITY[kind] - 7
    full, rem = divmod(target, LANES)
    for _ in range(full):
        attempt = await env.emit(
            env.request({lane: _dest_lane(env, lane, kind) for lane in range(LANES)})
        )
        assert attempt.accepted, "fill group rejected before reaching free=7"
    if rem:
        attempt = await env.emit(
            env.request({lane: _dest_lane(env, lane, kind) for lane in range(rem)})
        )
        assert attempt.accepted, "fill remainder rejected before reaching free=7"


@pytest.mark.ingress
@pytest.mark.scenario("S-ING-02")
async def test_lane0_backpressure_blocks_group_and_holds_payload(rename__env):
    """S-ING-02: lane0 backpressure blocks the whole group and holds payload.

    Outcome:
        While `io_out_0_ready` is low the whole group is blocked, every ingress
        lane stays unaccepted and the offered payload is unchanged; raising
        lane0 ready accepts the eight lanes together.

    Legal stimulus:
        The upstream decoder presents one legal eight-lane complex group
        (contiguous `io_in_0..7_valid`, legal `srcType_*`, `lsrc_*`,
        `ldest`, `fuType`, `fuOpType`, `numWB`, `isMove` and SSIT
        fields) and holds it while blocked.  Four free lists have enough
        entries, no walk bit is set and `io_toLsqEnqCtrl_canAccept=1`; only
        `io_out_0_ready` is held low for three rising edges, then raised.

    Independent expected:
        The independent canOut model (entry valid, four free-list
        canAllocate, non-walk, LSQ canAccept, lane0 ready) plus per-edge input
        payload snapshots.  With lane0 ready low every `io_in_i_ready=0` and
        the offered payload is unchanged.  Because the egress valid term does
        not include `io_out_0_ready`, `io_out_i_valid` stays 1 during the
        ready stall; on the first edge with ready high all eight lanes
        handshake and the egress payloads equal the held input history.

    Completion:
        Compare the payload in each hold edge with the first edge, observe one
        complete eight-lane acceptance, confirm no lane was partially accepted
        early, and confirm the following idle edge has no leftover response.
    """
    env = rename__env
    lanes = {lane: _group_lane(env, lane) for lane in range(LANES)}
    blocked_request = env.request(lanes, overrides={"io_out_0_ready": 0})

    first = await env.emit(blocked_request)
    _assert_ready_blocked(first, lanes)
    history = [first.observation]
    for _ in range(2):
        held = await env.emit(blocked_request)
        _assert_ready_blocked(held, lanes)
        history.append(held.observation)

    # The payload is unchanged across the hold window.
    for observation in history[1:]:
        for lane in range(LANES):
            for field in _HELD_FIELDS:
                if field not in lanes[lane]:
                    continue
                assert observation.input_value(
                    "io_in_%d_bits_%s" % (lane, field)
                ) == history[0].input_value("io_in_%d_bits_%s" % (lane, field)), (
                    "lane %d field %s changed during the hold window"
                    % (lane, field)
                )

    # Raise ready: the first ready edge accepts all eight lanes at once.
    accept_request = env.request(lanes)
    accepted = await env.emit(accept_request)
    _assert_group_accepted(accepted, lanes)

    # No partial lane was accepted before the ready edge.
    for lane in range(LANES):
        assert lane not in first.accepted_lanes

    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0, (
            "idle edge still reported a response on lane %d" % lane
        )


@pytest.mark.ingress
@pytest.mark.scenario("S-ING-03")
async def test_resource_walk_and_lsq_blocking_each_wait_then_recover(rename__env):
    """S-ING-03: resource, walk or LSQ blocking waits, then recovers.

    Outcome:
        Three paired sub-cases each block the ingress while one canOut term is
        false and accept the same held group on the first edge after the term
        is restored.

    Legal stimulus:
        The upstream decoder keeps one legal group valid for the whole window.
        Sub-case A sets the integer free-list count to seven so canAllocate is
        zero and restores it through a real two-lane commit that fires the
        internal RAT need_free release; sub-case B sets
        `io_toLsqEnqCtrl_canAccept=0`; sub-case C raises
        `io_rabCommits_isWalk` for the group.  All other resources, payload
        fields and egress ready remain legal.

    Independent expected:
        The independent canOut boolean model evaluated per sub-case (freeRegCnt
        threshold eight, canAccept, non-walk).  During blocking, every
        `io_in_i_ready=0`, every `io_out_i_valid=0` and the held payload
        is unchanged; after the term is restored one rising edge accepts the
        group and forwards the input-history payload.

    Completion:
        Record at least one blocking edge and one recovery edge per sub-case,
        pair-compare them, and account for every in-flight request so all three
        sub-cases settle with no residual response.
    """
    # -- Sub-case A: integer free list blocked at freeRegCnt=7 --------------
    env = rename__env
    group = {lane: _dest_lane(env, lane, "int") for lane in range(LANES)}
    await _fill_to_free7(env, "int")

    blocked_a = await env.emit(env.request(group))
    _assert_group_blocked(blocked_a, group)

    # The commit carries the same held group and fires the need_free release.
    commit_edge = await env.emit(
        env.request(group, overrides=_commit_two_same_ldest("int", 1, 2))
    )
    _assert_group_blocked(commit_edge, group)

    accept_a = None
    for _ in range(6):
        attempt = await env.emit(env.request(group))
        if attempt.accepted:
            accept_a = attempt
            break
        _assert_group_blocked(attempt, group)
    assert accept_a is not None, (
        "integer table did not restore canAllocate after the need_free release"
    )
    _assert_group_accepted(accept_a, group)
    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0

    # -- Sub-case B: io_toLsqEnqCtrl_canAccept=0 ---------------------------
    await _reset(env)
    group = {lane: _dest_lane(env, lane, "int") for lane in range(LANES)}
    blocked_b = env.request(group, overrides={"io_toLsqEnqCtrl_canAccept": 0})
    for _ in range(2):
        attempt = await env.emit(blocked_b)
        _assert_group_blocked(attempt, group)
    accept_b = await env.emit(env.request(group))
    _assert_group_accepted(accept_b, group)
    idle = await env.step()
    assert idle.accepted_lanes() == ()

    # -- Sub-case C: io_rabCommits_isWalk=1 --------------------------------
    await _reset(env)
    group = {lane: _dest_lane(env, lane, "int") for lane in range(LANES)}
    blocked_c = env.request(group, overrides={"io_rabCommits_isWalk": 1})
    attempt = await env.emit(blocked_c)
    _assert_group_blocked(attempt, group)
    accept_c = await env.emit(env.request(group))
    _assert_group_accepted(accept_c, group)
    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0
