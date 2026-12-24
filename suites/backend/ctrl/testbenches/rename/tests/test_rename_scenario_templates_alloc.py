"""Scenario implementations for destination allocation and capacity.

The real producer is the upstream decoder presenting legal uops through
io_in_0..7_valid.  Each node drives the real DUTRename through the stage-9
request() / emit() API, builds its expected values from the independent
four-free-list model (reset entry sequence, per-class table, threshold eight,
integer capacity 223) and compares the exported pdest / pdestVl identity
sequence.  Only the targeted scenarios of the current batch are implemented
here; the remaining move nodes stay explicit placeholders.

What is not observable from this layer is recorded at the node that needs it:
the integer free-list release request comes from the internal RAT need_free
path and is not a top-level input, so a released integer identity cannot be
forced from the pins.  This limitation is stated where it applies instead of
being papered over.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.transaction import LANES


def _mask(width):
    return (1 << width) - 1


def _lane(env, lane, **overrides):
    """One legal, fully explicit lane payload with the requested field values."""
    payload = env.ingress.blank(lane)
    for name, value in overrides.items():
        if name not in payload:
            raise AssertionError(
                "ingress lane %d has no declared field %r" % (lane, name)
            )
        payload[name] = int(value)
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & _mask(spec.width)
    return payload


#: Common zero-valued control of a real integer-writing uop.  blank() already
#: supplies legal zeros; these are set explicitly to document the intent.
_INT_CONTROL = {
    "rfWen": 1,
    "fpWen": 0,
    "vecWen": 0,
    "v0Wen": 0,
    "vlWen": 0,
    "v0Ren": 0,
    "vlRen": 0,
    "numWB": 1,
    "isMove": 0,
    "isJ": 0,
    "isJr": 0,
    "selImm": 0,
    "flushPipe": 0,
    "simple": 0,
    "firstUop": 0,
    "lastUop": 0,
}


def _int_lane(env, lane):
    """A legal integer-destination lane; ldest is nonzero so the uop writes."""
    payload = _lane(env, lane)
    for name, value in _INT_CONTROL.items():
        if name in payload:
            payload[name] = value
    payload["ldest"] = lane + 1
    if "lsrc_0" in payload:
        payload["lsrc_0"] = 0x3F
    return payload


def _dest_lane(env, lane, kind, *, lsrc_0=None, ldest=None):
    """A lane that requests exactly the destination class kind."""
    payload = _lane(env, lane)
    payload.update(
        {
            "rfWen": 0,
            "fpWen": 0,
            "vecWen": 0,
            "v0Wen": 0,
            "vlWen": 0,
            "v0Ren": 0,
            "vlRen": 0,
            "numWB": 1,
            "isMove": 0,
            "isJ": 0,
            "isJr": 0,
            "selImm": 0,
            "flushPipe": 0,
            "simple": 0,
            "firstUop": 0,
            "lastUop": 0,
        }
    )
    if kind == "int":
        payload["rfWen"] = 1
    elif kind == "fp":
        payload["fpWen"] = 1
    elif kind == "vec":
        payload["vecWen"] = 1
    elif kind == "vl":
        payload["vlWen"] = 1
    else:
        raise ValueError("unknown destination class %r" % (kind,))
    payload["ldest"] = lane + 1 if ldest is None else ldest
    if "lsrc_0" in payload:
        payload["lsrc_0"] = 0x3F if lsrc_0 is None else lsrc_0
    if "lsrc_1" in payload:
        payload["lsrc_1"] = 0x3F
    if "lsrc_2" in payload:
        payload["lsrc_2"] = 0x3F
    return payload


async def _emit_until_accepted(env, lanes, *, overrides=None, max_edges=4):
    """Present one validated group, re-presenting it only if it was not accepted.

    A rejected edge does not allocate, so re-presenting the same payload cannot
    change the identity sequence.  The loop is bounded and every attempt is
    returned, so an unexpected repeated block stays visible.
    """
    request = env.request(lanes, overrides=overrides)
    attempts = []
    for _ in range(max_edges):
        attempt = await env.emit(request)
        attempts.append(attempt)
        if attempt.accepted:
            return attempt, attempts
    raise AssertionError(
        "group was never accepted over %d edge(s); last missing=%r"
        % (len(attempts), attempts[-1].missing_acceptance)
    )


def _assert_settled(attempt):
    assert attempt.emitted, "offered lanes never reached the ingress pins"
    assert attempt.accepted, "offered group was not accepted on the accept edge"
    assert attempt.responded, "accepted lanes had no first response"
    assert attempt.settled, "group did not settle; spurious=%r missing=%r" % (
        attempt.spurious_lanes,
        attempt.missing_response,
    )


def _pdests(observation, lanes):
    return [
        observation.output_value("io_out_%d_bits_pdest" % lane) for lane in lanes
    ]


async def _reset(env):
    """Four asserted reset edges plus one deassert edge, matching the fixture."""
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


async def _seed_int_rat(env, ldest, expected):
    """Allocate one integer identity to ldest and return it (it also writes RAT)."""
    attempt, _ = await _emit_until_accepted(
        env, {0: _dest_lane(env, 0, "int", ldest=ldest)}
    )
    _assert_settled(attempt)
    pdest = attempt.observation.output_value("io_out_0_bits_pdest")
    assert pdest == expected, "seeded pdest %d != model %d" % (pdest, expected)
    return pdest


async def _preset_int_read(env, lane, arch):
    """One idle edge that registers the integer read address for the next edge."""
    await env.step({"io_intReadPorts_%d_0_addr" % lane: arch})


def _move_lane(env, lane, *, lsrc_0, ldest, exceptions=(), is_move=1):
    """A lane that reads lsrc_0 through the integer RAT and may be a move."""
    payload = _dest_lane(env, lane, "int", lsrc_0=lsrc_0, ldest=ldest)
    payload["srcType_0"] = 1
    payload["isMove"] = is_move
    for bit in exceptions:
        payload["exceptionVec_%d" % bit] = 1
    return payload


@pytest.mark.alloc
@pytest.mark.scenario("S-ALL-01")
async def test_integer_sequential_allocation_with_same_edge_release_and_walk(rename__env):
    """S-ALL-01: integer multi-slot order survives a commit/walk edge.

    Legal stimulus:
        Three consecutive legal eight-lane groups, each lane requesting an
        integer destination (rfWen=1, isMove=0, nonzero ldest).  Between group 2
        and group 3 one legal idle edge raises io_rabCommits_isWalk together
        with a one-uop integer commit (isCommit, commitValid_0, info_0_rfWen,
        info_0_isMove=0) and no ingress valid.

    Independent expected:
        The independent integer free-list model gives the post-reset entry
        sequence 1,2,3,...  Each eight-lane group consumes eight consecutive
        identities, so the three groups must show 1..8, 9..16 and 17..24.  A
        same-edge commit/walk edge with no ingress valid must not rewind or
        skip an allocation identity.

    Observation limit:
        The integer free-list release request is produced by the internal RAT
        need_free path (_rat_io_int_need_free_*) and is not a top-level input,
        so a released integer identity cannot be forced from the pins.  This
        node therefore checks that the allocation tail keeps advancing across a
        real commit/walk edge and does not claim to observe the released
        physical identity itself.

    Completion:
        Compare the full 24-lane pdest history against the model, confirm the
        commit/walk edge produced no ingress acceptance or egress response, and
        confirm no identity repeats or rewinds.
    """
    env = rename__env
    expected = list(range(1, 25))
    seen = []
    for group in range(3):
        lanes = {lane: _int_lane(env, lane) for lane in range(LANES)}
        attempt, _ = await _emit_until_accepted(env, lanes)
        _assert_settled(attempt)
        assert attempt.accepted_lanes == tuple(range(LANES))
        observed = _pdests(attempt.observation, range(LANES))
        assert len(set(observed)) == LANES, "a group reused an identity: %r" % (observed,)
        seen.extend(observed)
        if group == 1:
            idle = await env.step(
                {
                    "io_rabCommits_isWalk": 1,
                    "io_rabCommits_isCommit": 1,
                    "io_rabCommits_commitValid_0": 1,
                    "io_rabCommits_info_0_rfWen": 1,
                    "io_rabCommits_info_0_isMove": 0,
                }
            )
            assert idle.accepted_lanes() == ()
            for lane in range(LANES):
                assert idle.input_value("io_in_%d_valid" % lane) == 0
                assert idle.output_value("io_out_%d_valid" % lane) == 0
    assert seen == expected, "integer pdest sequence %r != model %r" % (seen, expected)


@pytest.mark.alloc
@pytest.mark.scenario("S-ALL-02")
async def test_fp_vector_vl_independent_allocation_and_widths(rename__env):
    """S-ALL-02: floating, vector and VL tables allocate independently.

    Legal stimulus:
        Group 1 has a floating destination on lane 0, a vector destination on
        lane 1, integer destinations on lanes 2..6 and a VL destination on lane
        7.  Group 2 is a five-lane integer-only group.

    Independent expected:
        The integer table starts at 1 and is advanced only by the integer lanes:
        lanes 2..6 must be 1..5 and group 2 must continue at 6..10.  The floating
        and vector lanes must draw distinct identities from their own tables,
        so pdest(0) and pdest(1) are nonzero, mutually different and outside the
        integer identities 1..5.  The VL lane has no integer/fp/vec destination
        (pdest==0) and carries a five-bit pdestVl; the first VL allocation is
        identity 1, and the next group exposes the advanced VL head 2.

    Endpoint gap:
        The document's illustrative pdestVl endpoint 0x1F is not reachable under
        this layer: the VL table has 31 entries and the canAllocate threshold is
        four free entries, so at most 24 VL allocations are observable before
        blocking.  This node therefore proves the field is a five-bit identity
        (0..0x1F) without fabricating the 0x1F endpoint.

    Completion:
        Compare pdest and pdestVl lane by lane, confirm fp/vec/VL allocation
        does not advance the integer sequence, and confirm the next integer group
        has no skipped identity.
    """
    env = rename__env
    kinds = ["fp", "vec", "int", "int", "int", "int", "int", "vl"]
    lanes = {lane: _dest_lane(env, lane, kinds[lane]) for lane in range(LANES)}
    attempt, _ = await _emit_until_accepted(env, lanes)
    _assert_settled(attempt)
    observation = attempt.observation

    int_lanes = [2, 3, 4, 5, 6]
    fp_pdest = observation.output_value("io_out_0_bits_pdest")
    vec_pdest = observation.output_value("io_out_1_bits_pdest")
    int_pdests = _pdests(observation, int_lanes)
    assert int_pdests == [1, 2, 3, 4, 5], "integer identities %r" % (int_pdests,)
    assert fp_pdest != 0 and vec_pdest != 0
    assert fp_pdest != vec_pdest, "fp and vec shared an identity"
    assert fp_pdest not in int_pdests, "fp identity crossed into the integer table"
    assert vec_pdest not in int_pdests, "vector identity crossed into the integer table"
    assert observation.output_value("io_out_7_bits_pdest") == 0
    assert observation.output_value("io_out_7_bits_pdestVl") == 1
    for lane in range(LANES):
        value = observation.output_value("io_out_%d_bits_pdestVl" % lane)
        assert 0 <= value <= 0x1F

    follow = {lane: _dest_lane(env, lane, "int") for lane in range(5)}
    attempt2, _ = await _emit_until_accepted(env, follow)
    _assert_settled(attempt2)
    int2 = _pdests(attempt2.observation, range(5))
    assert int2 == [6, 7, 8, 9, 10], "integer identities after mixed group %r" % (int2,)
    assert attempt2.observation.output_value("io_out_0_bits_pdestVl") == 2


@pytest.mark.alloc
@pytest.mark.scenario("S-ALL-03")
async def test_per_lane_destination_priority_selects_one_table(rename__env):
    """S-ALL-03: only the highest-priority destination is the lane's pdest.

    Legal stimulus:
        First a one-lane vector-only group establishes the vector base
        identity.  Then one eight-lane group: lane 0 requests fp+vec, lane 1
        int+fp, lane 2 is a move with an integer destination (all seven
        exception bits zero), lane 3 fp, lane 4 vec, lane 5 int, lane 6 vec,
        lane 7 int.  The move lane reads lsrc_0=10, which no lane writes.

    Independent expected from R-ALLOC/R-MOVE:
        pdest takes the highest-priority class isMove > int > fp > vec, while
        each free list still advances on its own wen.  Therefore lane 0 shows
        the fp identity, lane 1 the integer identity, lane 2 forwards psrc_0,
        lane 3 is the third fp identity (fp base + 2), lane 4 the second vector
        identity after the pre-group, lane 6 the third, and the integer lanes
        1/5/7 are 1/2/3.  The move lane consumes no integer identity, so a
        following integer group continues at 4.

    Completion:
        Compare each lane's pdest provenance, confirm the lower-priority table
        still advanced for the multi-request lanes, confirm the move lane is
        isMove=1 and pdest==psrc_0, and confirm the integer sequence skips the
        move lane without a gap.
    """
    env = rename__env
    pre = {0: _dest_lane(env, 0, "vec")}
    pre_attempt, _ = await _emit_until_accepted(env, pre)
    _assert_settled(pre_attempt)
    vec_base = pre_attempt.observation.output_value("io_out_0_bits_pdest")
    assert vec_base != 0

    lanes = {}
    lanes[0] = _dest_lane(env, 0, "fp")
    lanes[0]["vecWen"] = 1
    lanes[1] = _dest_lane(env, 1, "int")
    lanes[1]["fpWen"] = 1
    lanes[2] = _dest_lane(env, 2, "int", lsrc_0=10)
    lanes[2]["isMove"] = 1
    lanes[3] = _dest_lane(env, 3, "fp")
    lanes[4] = _dest_lane(env, 4, "vec")
    lanes[5] = _dest_lane(env, 5, "int")
    lanes[6] = _dest_lane(env, 6, "vec")
    lanes[7] = _dest_lane(env, 7, "int")
    lanes[2]["srcType_0"] = 1

    attempt, _ = await _emit_until_accepted(env, lanes)
    _assert_settled(attempt)
    observation = attempt.observation

    fp_lane0 = observation.output_value("io_out_0_bits_pdest")
    fp_lane3 = observation.output_value("io_out_3_bits_pdest")
    assert fp_lane3 == fp_lane0 + 2, "fp table did not advance for lanes 0/1/3"
    assert observation.output_value("io_out_4_bits_pdest") == vec_base + 2
    assert observation.output_value("io_out_6_bits_pdest") == vec_base + 3

    assert observation.output_value("io_out_1_bits_pdest") == 1
    assert observation.output_value("io_out_5_bits_pdest") == 2
    assert observation.output_value("io_out_7_bits_pdest") == 3

    assert observation.output_value("io_out_2_bits_isMove") == 1
    move_pdest = observation.output_value("io_out_2_bits_pdest")
    move_psrc0 = observation.output_value("io_out_2_bits_psrc_0")
    assert move_pdest == move_psrc0, "move did not forward psrc_0"
    assert move_pdest not in (1, 2, 3), "move consumed an integer identity"

    follow = {lane: _dest_lane(env, lane, "int") for lane in range(4)}
    follow_attempt, _ = await _emit_until_accepted(env, follow)
    _assert_settled(follow_attempt)
    follow_pdests = _pdests(follow_attempt.observation, range(4))
    assert follow_pdests == [4, 5, 6, 7], "integer sequence after move %r" % (
        follow_pdests,
    )


@pytest.mark.cap
@pytest.mark.scenario("S-CAP-01")
async def test_integer_threshold_eight_and_seven_accept_reject_pair(rename__env):
    """S-CAP-01: freeRegCnt eight accepts, seven rejects and holds.

    Legal stimulus:
        From reset the integer table has 223 free entries.  Twenty-six legal
        eight-lane integer groups allocate 208 entries (free 15), one seven-lane
        group allocates 7 (free 8), one idle edge is inserted, then a single
        integer lane is offered (free 8 -> 7), one more idle edge, and finally
        one integer lane is offered again when the independent model has seven
        free entries.

    Independent expected:
        The documented threshold freeRegCnt[7:3] != 0 (at least eight free
        entries) and the integer identity sequence 1,2,3,...  The single offer
        at eight free is accepted with the model identity 216; the offer at
        seven free shows every io_in_*_ready=0, no io_out_*_valid and keeps the
        offered payload on the pins.

    Observation limit:
        The integer release request comes from the internal RAT need_free path,
        so a release-restores-acceptance sub-case cannot be forced at this
        layer.  This node proves the accept/reject pair on both sides of the
        documented threshold and records the missing top-level release path
        instead of simulating recovery.

    Completion:
        Count every accepted identity up to 216, confirm the reject edge blocks
        all lanes and preserves the payload, and confirm the accepted identity
        sequence is continuous.
    """
    env = rename__env
    seen = []
    for _ in range(26):
        lanes = {lane: _int_lane(env, lane) for lane in range(LANES)}
        attempt, _ = await _emit_until_accepted(env, lanes)
        _assert_settled(attempt)
        seen.extend(_pdests(attempt.observation, range(LANES)))
    assert len(seen) == 208
    assert seen == list(range(1, 209))

    seven = {lane: _int_lane(env, lane) for lane in range(7)}
    attempt7, _ = await _emit_until_accepted(env, seven)
    _assert_settled(attempt7)
    seen.extend(_pdests(attempt7.observation, range(7)))
    assert seen == list(range(1, 216))
    assert seen[-1] == 215

    idle = await env.step()
    assert idle.accepted_lanes() == ()
    single = {0: _int_lane(env, 0)}
    attempt_last, _ = await _emit_until_accepted(env, single)
    _assert_settled(attempt_last)
    last_pdest = attempt_last.observation.output_value("io_out_0_bits_pdest")
    assert last_pdest == 216, "eight-free accept identity %d != 216" % last_pdest
    seen.append(last_pdest)

    idle = await env.step()
    assert idle.accepted_lanes() == ()
    blocked = env.request({lane: _int_lane(env, lane) for lane in range(LANES)})
    blocked_attempt = await env.emit(blocked)
    assert blocked_attempt.emitted, "blocked payload never reached the pins"
    assert not blocked_attempt.accepted, "eight-lane offer at seven free was accepted"
    assert blocked_attempt.accepted_lanes == ()
    observation = blocked_attempt.observation
    assert observation.ready_value("io_in_0_ready") == 0
    for lane in range(LANES):
        assert observation.ready_value("io_in_%d_ready" % lane) == 0
        assert observation.output_value("io_out_%d_valid" % lane) == 0
    assert observation.input_value("io_in_0_valid") == 1
    assert observation.input_value("io_in_0_bits_rfWen") == 1
    assert observation.input_value("io_in_0_bits_ldest") == 1
    idle = await env.step()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0
    assert seen == list(range(1, 217))


@pytest.mark.cap
@pytest.mark.scenario("S-CAP-02")
async def test_integer_table_capacity_exhaustion_and_reject(rename__env):
    """S-CAP-02: the integer table accepts 216 identities, then refuses.

    Implementation note:
        The verification draft text says 223 accepted, the 224th rejected, but
        the provided RTL gates canAllocate on freeRegCnt[7:3] != 0 (at least
        eight free entries).  The last admissible allocation therefore happens
        when eight entries are free, leaving seven.  That bounds the observable
        accepted count at 223 - 7 = 216 and is the number this node checks; the
        223/224 wording is recorded as a specification conflict, not forced onto
        the DUT.

    Legal stimulus:
        From reset, twenty-seven legal eight-lane integer groups allocate 216
        identities (the last group enters at fifteen free and is still
        admissible because fifteen>>3 is nonzero).  A further eight-lane integer
        group is then offered when the model has seven free entries.

    Independent expected:
        The integer identity sequence 1..216 with no repeat, and every
        io_in_*_ready=0 / io_out_*_valid=0 on the following offer.

    Completion:
        Count all 216 accepts against the model, confirm the single reject
        consumes no identity, and confirm no physical identity was allocated
        twice while live.
    """
    env = rename__env
    seen = []
    for group in range(27):
        lanes = {lane: _int_lane(env, lane) for lane in range(LANES)}
        attempt, _ = await _emit_until_accepted(env, lanes)
        _assert_settled(attempt)
        group_pdests = _pdests(attempt.observation, range(LANES))
        assert len(set(group_pdests)) == LANES
        seen.extend(group_pdests)
    assert len(seen) == 216, "accepted identities %d != 216" % len(seen)
    assert seen == list(range(1, 217)), "integer identity sequence mismatch"
    assert len(set(seen)) == 216, "an identity was allocated twice while live"

    reject = {lane: _int_lane(env, lane) for lane in range(LANES)}
    request = env.request(reject)
    attempt = await env.emit(request)
    assert attempt.emitted, "reject payload never reached the pins"
    assert not attempt.accepted, "offer at seven free was accepted"
    assert attempt.accepted_lanes == ()
    observation = attempt.observation
    for lane in range(LANES):
        assert observation.ready_value("io_in_%d_ready" % lane) == 0
        assert observation.output_value("io_out_%d_valid" % lane) == 0
    idle = await env.step()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0


@pytest.mark.move
@pytest.mark.scenario("S-MOV-01")
async def test_exception_free_move_does_not_consume_integer_allocation(rename__env):
    """S-MOV-01: an all-zero-exception move is eliminated without allocation.

    Legal stimulus:
        After reset, one legal integer uop writes ldest=6 and consumes the
        first model identity 1 (the reset entry sequence is 1,2,3,...).  The
        integer read address 6 is registered for one idle edge so the RAT
        supplies 1 as the source data.  Then a three-lane group is offered:
        lane 0 is a move (isMove=1, all seven exception vectors zero,
        srcType_0=1, lsrc_0=6, ldest=7), and lanes 1 and 2 are ordinary
        integer-destination uops (isMove=0, ldest=8 and 9, resources abundant).

    Independent expected:
        The move-elimination model gives isMove_0 = (all seven registered
        exceptions zero) & isMove, and the destination mux then takes
        pdest = psrc_0.  Lane 0 must therefore carry isMove=1, psrc_0=1 and
        pdest=1 without advancing the integer free list.  The two control lanes
        must draw the next identities 2 and 3, exactly as an identical group
        without the move would; any gap would mean the move consumed one.

    Observation limit:
        The integer RAT read data is an internal wire.  Its address is the
        top-level io_intReadPorts_0_0_addr input, but the returned identity is
        only visible through the egress psrc_0/pdest fields, so this node
        registers the read address itself and compares the forwarded psrc_0
        instead of the internal data wire.

    Completion:
        Compare isMove, psrc_0 and pdest on the move lane against the seeded
        identity, compare the two control-lane pdest values against the no-move
        model 2,3, and confirm every lane settled with no residual response.
    """
    env = rename__env
    seeded = await _seed_int_rat(env, 6, 1)
    await _preset_int_read(env, 0, 6)

    lanes = {
        0: _move_lane(env, 0, lsrc_0=6, ldest=7),
        1: _dest_lane(env, 1, "int", ldest=8),
        2: _dest_lane(env, 2, "int", ldest=9),
    }
    attempt, _ = await _emit_until_accepted(env, lanes)
    _assert_settled(attempt)
    observation = attempt.observation

    assert observation.output_value("io_out_0_bits_isMove") == 1, (
        "move lane did not forward isMove=1"
    )
    psrc = observation.output_value("io_out_0_bits_psrc_0")
    pdest = observation.output_value("io_out_0_bits_pdest")
    assert psrc == seeded, "move psrc_0 %d != seeded RAT identity %d" % (psrc, seeded)
    assert pdest == seeded, "move pdest %d != psrc_0 %d" % (pdest, psrc)

    controls = _pdests(observation, (1, 2))
    assert controls == [2, 3], (
        "control lanes drew %r but the no-move model is [2, 3]" % (controls,)
    )


@pytest.mark.move
@pytest.mark.scenario("S-MOV-02")
async def test_seven_exception_classes_degrade_move_to_normal_allocation(rename__env):
    """S-MOV-02: any of the seven registered exceptions degrades the move.

    Legal stimulus:
        Seven isolated sub-cycles, each starting from a fresh reset.  In each,
        the first integer uop writes ldest=6 (model identity 1), the address 6
        is registered for one idle edge, and then a single lane is offered with
        isMove=1, srcType_0=1, lsrc_0=6, ldest=7 and exactly one of the
        registered exception vectors 1,2,3,12,19,20,22 set.  A final control
        sub-cycle offers the same lane with isMove=0 and no exception.

    Independent expected:
        The exception-mask model gives isMove_0 = (the seven exception bits are
        all zero) & isMove.  For every single-bit sub-cycle isMove must read 0
        and the destination mux must take the normal integer allocation.  With
        the seed at identity 1, pdest must be 2 (not the psrc_0 value 1), and
        the integer free list must advance once.  The isMove=0 control behaves
        the same; only the all-zero case (S-MOV-01) is eliminated.

    Observation limit:
        As in S-MOV-01 the RAT read data is internal; the source identity is
        visible only through psrc_0.  The exception mask itself is verified
        through the egress isMove field, not by reading an internal signal.

    Completion:
        For each of the seven bits compare isMove=0, psrc_0=1 and pdest=2,
        confirm pdest differs from psrc_0, and confirm the control lane also
        allocates; each sub-cycle must settle with no residual response.
    """
    env = rename__env
    for bit in (1, 2, 3, 12, 19, 20, 22):
        await _reset(env)
        seeded = await _seed_int_rat(env, 6, 1)
        await _preset_int_read(env, 0, 6)
        lane = _move_lane(env, 0, lsrc_0=6, ldest=7, exceptions=(bit,))
        attempt, _ = await _emit_until_accepted(env, {0: lane})
        _assert_settled(attempt)
        observation = attempt.observation
        assert observation.output_value("io_out_0_bits_isMove") == 0, (
            "exception bit %d left the move eliminated" % bit
        )
        psrc = observation.output_value("io_out_0_bits_psrc_0")
        pdest = observation.output_value("io_out_0_bits_pdest")
        assert psrc == seeded, (
            "bit %d psrc_0 %d != seeded RAT identity %d" % (bit, psrc, seeded)
        )
        assert pdest == 2, (
            "bit %d pdest %d != normal allocation 2" % (bit, pdest)
        )
        assert pdest != psrc, "bit %d still forwarded psrc_0 instead of allocating" % bit

    await _reset(env)
    seeded = await _seed_int_rat(env, 6, 1)
    await _preset_int_read(env, 0, 6)
    lane = _move_lane(env, 0, lsrc_0=6, ldest=7, is_move=0)
    attempt, _ = await _emit_until_accepted(env, {0: lane})
    _assert_settled(attempt)
    observation = attempt.observation
    assert observation.output_value("io_out_0_bits_isMove") == 0
    assert observation.output_value("io_out_0_bits_psrc_0") == seeded
    assert observation.output_value("io_out_0_bits_pdest") == 2, (
        "isMove=0 control pdest != normal allocation 2"
    )
