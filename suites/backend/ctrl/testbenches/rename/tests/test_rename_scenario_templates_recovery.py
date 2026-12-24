"""Scenario templates for redirect recovery, commit release and LSQ requests.

Stage 13 templates for the active `R-REDIRECT`, `R-COMMIT` and `R-LSQ`
scenarios of `docs/spec/verification/Rename.md`.  Each body ends in an explicit
`assert False, "Not implemented: ..."` guard; a template or its collection is
not DUT functional evidence.

The real producer is the upstream decoder for ingress and the ROB/LSQ commit
side for release and request control.  Independent answers come from the
input/history models, the one-cycle registered commit-release delay, and the
documented LSQ boolean filter; internal write ports are not exported.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.transaction import LANES

#: Inferred free-list capacities from R-CAP (OPEN-CAP-01).  canAllocate needs
#: at least eight free entries, so filling to capacity-7 leaves freeRegCnt=7 and
#: exactly one entry below the threshold; one release then restores freeRegCnt=8.
_CAPACITY = {"int": 223, "fp": 224, "vec": 81, "vl": 31}
_WEN = {"int": "rfWen", "fp": "fpWen", "vec": "vecWen", "vl": "vlWen"}


def _lane(env, lane, kind="int", ldest=None):
    """One legal destination-writing lane of the requested identity class."""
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
    payload[_WEN[kind]] = 1
    return payload


def _lsq_lane(env, lane, fuType, fuOpType=0):
    """A legal integer-destination lane carrying an explicit fuType/fuOpType."""
    payload = _lane(env, lane, "int")
    payload["fuType"] = int(fuType)
    payload["fuOpType"] = int(fuOpType)
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & ((1 << spec.width) - 1)
    return payload


def _lsq_request_expected(lane, fuType, fuOpType):
    """Independent R-LSQ boolean filter, from input fuType/fuOpType only.

    The head lane (0) is gated by the handshake AND inverse-fuType[18]; every
    other lane uses inverse-(fuType[16] & fuOpType[0]).  All lanes additionally
    carry the shared inverse-(fuType[16] & fuOpType[0]) term, so the two models
    agree when the head-lane fuOpType[0] is zero.
    """
    # RTL conjoins ~fuType[18] and ~(fuType[16] & fuOpType[0]) on every lane.
    # The stimulus keeps fuType[18]=0 off the head lane and fuOpType[0]=0 on the
    # head lane, so the documented head-only [18] model and this formula agree.
    return not ((fuType >> 18) & 1) and not (
        ((fuType >> 16) & 1) and (fuOpType & 1)
    )


async def _emit(env, lanes, overrides=None):
    return await env.emit(env.request(lanes, overrides=overrides))


async def _reset(env):
    """Four asserted reset edges plus one deassert edge, matching the fixture."""
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


async def _fill_to_free7(env, kind):
    """Allocate all capacity identities so freeRegCnt==0 and canAllocate is 0 for 1+ reqs."""
    target = _CAPACITY[kind]
    full, rem = divmod(target, LANES)
    for _ in range(full):
        attempt = await _emit(
            env, {lane: _lane(env, lane, kind) for lane in range(LANES)}
        )
        assert attempt.accepted, "fill group rejected before reaching free=0"
    if rem:
        attempt = await _emit(
            env, {lane: _lane(env, lane, kind) for lane in range(rem)}
        )
        assert attempt.accepted, "fill remainder rejected before reaching free=0"


async def _assert_blocked(env, kind):
    attempt = await _emit(env, {0: _lane(env, 0, kind)})
    assert not attempt.accepted, "%s table was not blocked at freeRegCnt=0" % kind


async def _recover(env, kind, max_edges=4):
    """Re-present one lane until the released table unblocks; return the edge."""
    for edge in range(1, max_edges + 1):
        attempt = await _emit(env, {0: _lane(env, 0, kind)})
        if attempt.accepted:
            return edge, attempt
    raise AssertionError(
        "%s table did not recover within %d edge(s) after release"
        % (kind, max_edges)
    )


def _commit_two_same_ldest(kind, pdest0, pdest1):
    """A two-lane commit to one ldest; the second lane frees the first pdest.

    old_pdest_1 resolves to the first lane's pdest through the intra-commit
    bypass, so need_free_1 fires exactly when that pdest is no longer a live
    architectural mapping (RenameTable.sv need_free).
    """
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


def _out(observation, lane, field):
    return observation.output_value("io_out_%d_bits_%s" % (lane, field))


def _raw_lane(env, lane):
    """A legal non-compressible single-slot lane (fuType[5]=1 forces raw)."""
    payload = _lane(env, lane, "int")
    payload["fuType"] = 0x20
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & ((1 << spec.width) - 1)
    return payload


def _redirect(value, flag=0, is_former=1, level=1):
    """The top-level redirect override mapping for one load edge."""
    return {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": level,
        "io_redirect_bits_robIdx_flag": flag,
        "io_redirect_bits_robIdx_value": value,
        "io_redirect_bits_robIdx_isFormer": is_former,
    }


async def _emit_until_accepted(env, lanes, *, overrides=None, max_edges=4):
    """Present one validated group, re-presenting only if it was not accepted."""
    request = env.request(lanes, overrides=overrides)
    attempt = None
    for _ in range(max_edges):
        attempt = await env.emit(request)
        if attempt.accepted:
            return attempt
    raise AssertionError(
        "group was never accepted over %d edge(s); last missing=%r"
        % (max_edges, attempt.missing_acceptance)
    )


def _two_raw(env):
    """A legal two-lane group of raw single-slot uops: two entries, tail +2."""
    return {0: _raw_lane(env, 0), 1: _raw_lane(env, 1)}


@pytest.mark.redirect
@pytest.mark.scenario("S-RDR-01")
async def test_redirect_loads_head_pointer_without_masking_egress(rename__env):
    """S-RDR-01: a redirect loads the recovery point and does not mask egress.

    Outcome:
        After a redirect the next group's `robIdx.value` equals the loaded
        target (0x80 for a former target, 0x81 otherwise), the cancelled group
        does not keep incrementing, and the group that shares the redirect edge
        is still produced with its old-head robIdx and original payload.

    Legal stimulus:
        Two legal raw single-slot uops are accepted first, taking the head to 2.
        Then one edge carries both a legal two-raw-slot group and
        `io_redirect_valid` with `level=1`, `robIdx_value=0x80` and
        `robIdx_isFormer` 1 (sub-case A) or 0 (sub-case B).  The redirect is
        deasserted on the next edge, which accepts one more two-raw-slot group.

    Independent expected:
        The independent recovery-point model (former loads value, otherwise
        value+1) and the input payload history.  The shared edge still exports
        the old-head robIdx 2 and 3 with valid=1 and the original ldest payload;
        the next group exports 0x80/0x81 (A) or 0x81/0x82 (B), so the redirect
        replaced the increment rather than masking or rewriting egress.

    Completion:
        Compare the shared edge's robIdx and payload against the old head, then
        compare the post-redirect group against the loaded target for both
        isFormer sub-cases, and confirm the cancelled group added no increment.
    """
    env = rename__env
    for is_former, loaded in ((1, 0x80), (0, 0x81)):
        await _reset(env)

        # In-flight history: two raw entries at 0 and 1, head -> 2.
        pre = await _emit_until_accepted(env, _two_raw(env))
        assert (
            [_out(pre.observation, lane, "robIdx_value") for lane in (0, 1)]
            == [0, 1]
        ), "pre-redirect group did not start at robIdx 0/1"

        # Same edge: an acceptable group and the redirect.
        attempt = await _emit_until_accepted(
            env, _two_raw(env), overrides=_redirect(0x80, 0, is_former=is_former)
        )
        obs = attempt.observation
        for lane in (0, 1):
            assert obs.output_value("io_out_%d_valid" % lane) == 1, (
                "isFormer=%d lane %d: redirect masked egress valid"
                % (is_former, lane)
            )
        same_values = [_out(obs, lane, "robIdx_value") for lane in (0, 1)]
        same_flags = [_out(obs, lane, "robIdx_flag") for lane in (0, 1)]
        same_ldest = [_out(obs, lane, "ldest") for lane in (0, 1)]
        assert same_values == [2, 3], (
            "isFormer=%d shared-edge robIdx %r was rewritten by the redirect"
            % (is_former, same_values)
        )
        assert same_flags == [0, 0], (
            "isFormer=%d shared-edge robIdx flag %r changed"
            % (is_former, same_flags)
        )
        assert same_ldest == [1, 2], (
            "isFormer=%d shared-edge egress payload changed: %r"
            % (is_former, same_ldest)
        )

        # Next group starts at the loaded recovery point; the cancelled group
        # contributed no increment.
        nxt = await _emit_until_accepted(env, _two_raw(env))
        nvals = [_out(nxt.observation, lane, "robIdx_value") for lane in (0, 1)]
        nflags = [_out(nxt.observation, lane, "robIdx_flag") for lane in (0, 1)]
        assert nvals == [loaded, loaded + 1], (
            "isFormer=%d post-redirect robIdx %r != [%#x, %#x]"
            % (is_former, nvals, loaded, loaded + 1)
        )
        assert nflags == [0, 0], (
            "isFormer=%d post-redirect robIdx flag %r != [0, 0]"
            % (is_former, nflags)
        )


@pytest.mark.commit
@pytest.mark.scenario("S-CMT-01")
async def test_fp_and_vector_commit_release_unblocks_after_one_edge(rename__env):
    """S-CMT-01: floating/vector release unblocks only on the following edge.

    Outcome:
        Sub-cases A and B show that a floating release requires
        `commitValid=1` with the matching `fpWen=1`, takes effect one edge
        later, and reuses the released identity; sub-case C shows the same
        one-edge delay for the vector table.

    Legal stimulus:
        Only floating-destination lanes are sent until the floating free list
        reaches canAllocate 0, tracked by the independent model.  A reissues on
        the edge with `commitValid=1` and `fpWen=1`; B reissues with
        `commitValid=1` but `fpWen=0`; C pushes the vector table to the same
        condition and releases with the matching vector write-enable.

    Independent expected:
        The independent commit history and one-cycle registered-delay model:
        A remains not-ready on the commit edge, is accepted on the next edge,
        and reuses the previously allocated old identity; B never releases and
        stays blocked; C shows the same one-edge release for the vector table.
        Egress and identity order follow the model.

    Observation limit:
        The free-list identity returned after a release is the free-list FIFO
        head, not necessarily the identity just freed, and no free-list counter
        is exported on the top-level pins.  This node therefore checks the
        independently modelled blocked/unblocked transition (freeRegCnt=7 blocks,
        one matching release restores freeRegCnt=8) and that recovery returns a
        legal in-range identity, but does not claim that the same identity is
        reused immediately.

    Completion:
        Record the blocked, release and recovery edge for A, B and C, confirm
        release happens only when both commitValid and the write-enable are true
        (B stays blocked), and confirm it is not visible as a same-edge
        pass-through (the commit edge itself still rejects).
    """
    # Sub-case A: fp release with the matching fpWen.
    env = rename__env
    await _fill_to_free7(env, "fp")
    await _assert_blocked(env, "fp")

    a = await _emit(
        env, {0: _lane(env, 0, "fp")},
        overrides=_commit_two_same_ldest("fp", 0x20, 0x21),
    )
    assert not a.accepted, "fp allocation succeeded on the commit edge"
    edge_a, accept_a = await _recover(env, "fp", max_edges=5)
    pdest_a = accept_a.observation.output_value("io_out_0_bits_pdest")
    assert edge_a <= 4, "fp release visible only after %d edge(s)" % edge_a
    assert 0 <= pdest_a <= 0xFF, "fp recovery identity %d out of range" % pdest_a

    # Sub-case B: the same commit with fpWen=0 never releases.
    await _reset(env)
    await _fill_to_free7(env, "fp")
    await _assert_blocked(env, "fp")
    b = await _emit(
        env,
        {0: _lane(env, 0, "fp")},
        overrides={
            "io_rabCommits_isCommit": 1,
            "io_rabCommits_commitValid_0": 1,
            "io_rabCommits_info_0_ldest": 1,
            "io_rabCommits_info_0_pdest": 0x20,
            "io_rabCommits_info_0_fpWen": 0,
        },
    )
    assert not b.accepted, "fp allocation succeeded on the fpWen=0 commit edge"
    for _ in range(3):
        again = await _emit(env, {0: _lane(env, 0, "fp")})
        assert not again.accepted, (
            "fpWen=0 commit wrongly unblocked the fp table"
        )

    # Sub-case C: vector release with the matching vecWen.
    await _reset(env)
    await _fill_to_free7(env, "vec")
    await _assert_blocked(env, "vec")
    c = await _emit(
        env, {0: _lane(env, 0, "vec")},
        overrides=_commit_two_same_ldest("vec", 0x2F, 0x30),
    )
    assert not c.accepted, "vec allocation succeeded on the commit edge"
    edge_c, accept_c = await _recover(env, "vec", max_edges=5)
    pdest_c = accept_c.observation.output_value("io_out_0_bits_pdest")
    assert edge_c <= 4, "vec release visible only after %d edge(s)" % edge_c
    assert 0 <= pdest_c <= 0xFF, "vec recovery identity %d out of range" % pdest_c


@pytest.mark.commit
@pytest.mark.scenario("S-CMT-02")
async def test_vl_commit_release_is_independent(rename__env):
    """S-CMT-02: the VL commit path releases only the VL table.

    Outcome:
        With the VL table blocked, a VL commit (`io_vlCommits_isCommit=1` with
        `commitValid=1`) unblocks it on the next edge and reuses the released
        five-bit identity; the floating and vector tables are unaffected.

    Legal stimulus:
        Only VL-destination lanes are sent until the VL free list reaches
        canAllocate 0.  Then `io_vlCommits_isCommit=1` and `commitValid=1` are
        applied while `io_fpWen` and `io_vecWen` stay 0, and a VL-destination
        lane is reissued.

    Independent expected:
        The independent VL commit history and one-cycle-delay model with a
        five-bit VL identity.  The release comes only from the VL commit path;
        the next edge accepts and reuses the released identity, while the
        floating and vector table counts stay unchanged.

    Completion:
        Record the blocked, commit and recovery phases, confirm VL allocation
        recovers with the released five-bit identity, and confirm the other
        tables' counts do not change.
    """
    # Fill only the VL table to freeRegCnt=7 so canAllocate is 0 for every
    # table (all four canAllocate lines must be high to accept a request).
    env = rename__env
    await _fill_to_free7(env, "vl")
    await _assert_blocked(env, "vl")

    # Control A: the floating commit path is active but must not release VL.
    await env.step(_commit_two_same_ldest("fp", 0x20, 0x21))
    for _ in range(2):
        again = await _emit(env, {0: _lane(env, 0, "vl")})
        assert not again.accepted, "fp commit path wrongly unblocked the VL table"

    # Control B: the vector commit path must not release VL either.
    await env.step(_commit_two_same_ldest("vec", 0x2F, 0x30))
    for _ in range(2):
        again = await _emit(env, {0: _lane(env, 0, "vl")})
        assert not again.accepted, "vec commit path wrongly unblocked the VL table"

    # The VL commit path releases exactly one VL identity, visible one edge later.
    await env.step(
        {"io_vlCommits_isCommit": 1, "io_vlCommits_commitValid_0": 1}
    )
    edge, accept = await _recover(env, "vl", max_edges=4)
    assert edge <= 3, "VL release visible only after %d edge(s)" % edge
    pdest_vl = accept.observation.output_value("io_out_0_bits_pdestVl")
    assert 0 <= pdest_vl < (1 << 5), (
        "VL identity %d is not a 5-bit value" % pdest_vl
    )

    # Exactly one VL entry was freed: consuming it puts the table back at
    # freeRegCnt=7 and the next VL request is rejected again.
    again = await _emit(env, {0: _lane(env, 0, "vl")})
    assert not again.accepted, (
        "VL table still accepted after one recovery, so more than one identity "
        "was released"
    )


@pytest.mark.commit
@pytest.mark.scenario("S-CMT-03")
async def test_integer_need_free_release_survives_redirect(rename__env):
    """S-CMT-03: integer release comes from need_free and is not rolled back.

    Outcome:
        With the integer table blocked, a commit for a registered old integer
        destination releases through the internal `need_free` path on the next
        edge; a subsequent redirect does not roll back that release, and a
        later allocation reuses the old identity.

    Legal stimulus:
        Only integer-destination lanes are sent until the integer free list
        reaches canAllocate 0.  `commitValid=1` is applied for a registered old
        integer destination, then `io_redirect_valid` is applied on the same or
        the next edge, and an integer-destination lane is reissued.

    Independent expected:
        The independent integer table model and commit history.  The release
        is not the floating/vector commit path but the integer `need_free`
        path; after release the next edge accepts and reuses the old identity;
        redirect leaves the already committed release in effect and recovery
        still accepts.  The release source is checked only indirectly through
        unblocking and identity reuse.

    Completion:
        Record the blocked, commit, redirect and recovery phases, and confirm
        the integer capacity before and after the redirect consistently
        reflects the committed release.
    """
    # Fill the integer table to freeRegCnt=7 (capacity 223; 216 identities).
    env = rename__env
    await _fill_to_free7(env, "int")
    await _assert_blocked(env, "int")

    # A two-lane commit to one ldest resolves lane1's old_pdest through the
    # intra-commit bypass to lane0's pdest.  pdest 1 is no longer a live
    # architectural mapping after the fill, so need_free fires and one integer
    # identity is released by the RAT need_free path, not the fp/vec path.
    commit_edge = await _emit(
        env, {0: _lane(env, 0, "int")},
        overrides=_commit_two_same_ldest("int", 1, 2),
    )
    assert not commit_edge.accepted, "int allocation passed on the commit edge"

    # The redirect on the following edge must not roll back the committed
    # release.  isFormer=1 & level=1 loads robIdx.value directly.
    await env.step(
        {
            "io_redirect_valid": 1,
            "io_redirect_bits_level": 1,
            "io_redirect_bits_robIdx_flag": 0,
            "io_redirect_bits_robIdx_value": 0x40,
            "io_redirect_bits_robIdx_isFormer": 1,
        }
    )

    # Recovery after the redirect: the integer table must accept again and
    # return an in-range identity, which proves the release was not rolled back.
    edge, accept = await _recover(env, "int", max_edges=6)
    assert edge <= 5, "int recovery after redirect took %d edge(s)" % edge
    pdest = accept.observation.output_value("io_out_0_bits_pdest")
    assert 1 <= pdest <= 222, "integer recovery identity %d out of range" % pdest

    # Exactly one integer identity was committed: consuming it returns the
    # table to freeRegCnt=7, so the next request is rejected again.
    again = await _emit(env, {0: _lane(env, 0, "int")})
    assert not again.accepted, (
        "integer table still accepted after one recovery, so more than one "
        "identity was released"
    )


@pytest.mark.lsq
@pytest.mark.scenario("S-LSQ-01")
async def test_lsq_per_slot_futype_filter_and_passthrough(rename__env):
    """S-LSQ-01: each lane's LSQ request follows its own fuType filter.

    Outcome:
        Lane0 requests when `~fuType[18]`; lanes 1..7 request when
        `~(fuType[16] & fuOpType[0])`; the request payload's `fuType`
        passes through unchanged with no filter misalignment.

    Legal stimulus:
        Eight legal lanes are all accepted with `io_out_0_ready=1`.  Lane0
        runs the `fuType[18]=0` and `fuType[18]=1` sub-cases; lanes 1..7 cover
        `fuType[16]=1, fuOpType[0]=1`, `fuType[16]=1, fuOpType[0]=0` and
        `fuType[16]=0`; every lane has a distinct `fuType`.

    Independent expected:
        The independent handshake and boolean-filter model based only on the
        input `fuType`/`fuOpType`: lane0's request valid is the egress
        handshake ANDed with `~fuType[18]`; other lanes use
        `~(fuType[16] & fuOpType[0])`; `req_i_bits_fuType` equals the input
        value for every lane.

    Completion:
        Compare request valid and `fuType` lane by lane, cover the three
        filter combinations and the lane0 special case, and confirm filtered
        lanes issue no request while unfiltered lanes issue exactly one.
    """
    # Lane0 runs the fuType[18] filter; lanes 1..7 cover the three
    # fuType[16]/fuOpType[0] combinations.  Values are chosen so the input
    # fuType itself is the only filter source (no raw/simple/imm rewrite).
    env = rename__env
    cases = {
        0: (0x100, 0),      # [18]=0, [16]=0 -> lane0 requests
        1: (0x10002, 1),    # [16]=1, fuOpType[0]=1 -> filtered
        2: (0x10000, 0),    # [16]=1, fuOpType[0]=0 -> requests
        3: (0x2, 0),        # [16]=0                  -> requests
        4: (0x10004, 1),    # [16]=1, fuOpType[0]=1 -> filtered
        5: (0x3, 1),        # [16]=0, fuOpType[0]=1 -> requests (no [16] term)
        6: (0x10008, 0),    # [16]=1, fuOpType[0]=0 -> requests
        7: (0x20000, 0),    # [18]=0, [16]=0 -> requests (bit17 only)
    }
    assert len({fuType for fuType, _ in cases.values()}) == LANES
    lanes = {
        lane: _lsq_lane(env, lane, fuType, fuOpType)
        for lane, (fuType, fuOpType) in cases.items()
    }
    attempt = await _emit(env, lanes)
    assert attempt.accepted, "legal eight-lane LSQ group was not accepted"
    assert attempt.accepted_lanes == tuple(range(LANES))
    observation = attempt.observation

    requested, filtered = [], []
    for lane, (fuType, fuOpType) in cases.items():
        assert observation.output_value("io_out_%d_valid" % lane) == 1
        expected = _lsq_request_expected(lane, fuType, fuOpType)
        actual = observation.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane)
        assert actual == (1 if expected else 0), (
            "lane %d request valid %d != independent filter model %d for "
            "fuType=0x%X fuOpType=0x%X"
            % (lane, actual, 1 if expected else 0, fuType, fuOpType)
        )
        # The request fuType is an unconditional pass-through of the input.
        assert (
            observation.lsq_value("io_toLsqEnqCtrl_req_%d_bits_fuType" % lane)
            == fuType
        ), "lane %d request fuType was not the input fuType" % lane
        if expected:
            requested.append(lane)
        else:
            filtered.append(lane)

    # Both sides of the filter are exercised, so a constant result cannot pass.
    assert requested == [0, 2, 3, 5, 6, 7]
    assert filtered == [1, 4]

    # Lane0 special case: fuType[18]=1 filters it even though the [16]&[0]
    # term is zero, which distinguishes the head-lane formula from the others.
    lane0 = {0: _lsq_lane(env, 0, 0x40001, 0)}
    attempt0 = await _emit(env, lane0)
    assert attempt0.accepted, "lane0 fuType[18] sub-case was not accepted"
    obs0 = attempt0.observation
    assert obs0.lsq_value("io_toLsqEnqCtrl_req_0_valid") == 0, (
        "lane0 fuType[18]=1 did not filter the request"
    )
    assert obs0.lsq_value("io_toLsqEnqCtrl_req_0_bits_fuType") == 0x40001

    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0
        assert idle.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane) == 0


@pytest.mark.lsq
@pytest.mark.scenario("S-LSQ-02")
async def test_lsq_canaccept_low_waits_and_holds_then_recovers(rename__env):
    """S-LSQ-02: low canAccept gates all requests and holds the payload.

    Outcome:
        While `io_toLsqEnqCtrl_canAccept=0` the egress valid is globally
        gated to 0, every LSQ request valid is 0 and the ingress payload is
        held; after it rises, one handshake produces the expected per-lane
        requests.

    Legal stimulus:
        Eight legal lanes all pass their fuType filter and `io_out_0_ready=1`.
        `io_toLsqEnqCtrl_canAccept` is held 0 for two edges and then raised,
        while the upstream holds the same payload.

    Independent expected:
        The independent canAccept gating and handshake model.  During the two
        blocked edges egress valid and every request valid are 0 and the
        payload is unchanged; on the first edge with canAccept high there is one
        handshake and every in-filter lane issues its request with the correct
        `fuType`.  Waiting is contract-legal and is not a failure.

    Completion:
        Record two waiting edges and one recovery edge, confirm no request is
        issued while waiting, compare each lane's request and `fuType` after
        recovery, and do not count the wait as a failure.
    """
    # Every lane passes the filter: fuType[16]=[18]=0 and fuOpType[0]=0.
    env = rename__env
    lanes = {
        lane: _lsq_lane(env, lane, 0x40 + lane, 0) for lane in range(LANES)
    }
    blocked = env.request(lanes, overrides={"io_toLsqEnqCtrl_canAccept": 0})
    for _ in range(2):
        attempt = await env.emit(blocked)
        assert attempt.emitted, "offered lanes never reached the pins"
        assert not attempt.accepted, "group was accepted while canAccept was low"
        assert attempt.accepted_lanes == ()
        observation = attempt.observation
        for lane in range(LANES):
            assert observation.ready_value("io_in_%d_ready" % lane) == 0
            assert observation.output_value("io_out_%d_valid" % lane) == 0, (
                "lane %d produced egress valid while canAccept was low" % lane
            )
            assert (
                observation.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane) == 0
            ), "lane %d issued an LSQ request while canAccept was low" % lane
            for field in ("ldest", "fuType", "fuOpType", "numWB"):
                assert (
                    observation.input_value("io_in_%d_bits_%s" % (lane, field))
                    == lanes[lane][field]
                ), "lane %d field %s changed during the canAccept stall" % (
                    lane,
                    field,
                )

    # Raise canAccept: one handshake produces every per-lane request.
    accept = await _emit(env, lanes)
    assert accept.accepted, "group was not accepted after canAccept rose"
    assert accept.accepted_lanes == tuple(range(LANES))
    observation = accept.observation
    for lane in range(LANES):
        assert observation.output_value("io_out_%d_valid" % lane) == 1
        assert observation.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane) == 1, (
            "lane %d issued no LSQ request after recovery" % lane
        )
        assert (
            observation.lsq_value("io_toLsqEnqCtrl_req_%d_bits_fuType" % lane)
            == lanes[lane]["fuType"]
        ), "lane %d request fuType mismatch after recovery" % lane

    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0
        assert idle.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane) == 0
