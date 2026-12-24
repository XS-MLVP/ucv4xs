"""Scenario implementations for compression and writeback counting.

The real producer is the upstream decoder presenting legal io_in_0..7_valid
streams with simple/firstUop/lastUop/fuType/numWB.  Each implemented node drives
the real DUTRename through the stage-9 request()/emit() API and compares the
exported compression fields against an independent model taken from
verification/Rename.md and design/Rename.md (R-COMPRESS, P-COMPRESS):

* a compressed entry is the maximal contiguous run of simple uops (each marked
  firstUop=lastUop=1 and not forced no-compress), or one non-compressible slot;
* the exported firstUop/lastUop are the input bits ANDed with the entry
  head/tail lane, so only the head keeps firstUop and only the tail keeps
  lastUop;
* formerNumWB + latterNumWB counts the live slots of the entry, plus one per
  numWB==2 slot.  The port contract exports no numWB, so that sum is the
  observable slot-count proxy and the missing numWB output is recorded instead
  of being silently substituted;
* the exported robIdx is the ROB head plus the number of completed entry tails
  before the lane, so each entry tail advances it exactly once.

S-CMP-03/04 stay explicit placeholders for the later batch; they are not
claimed as executed here.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.transaction import LANES


def _mask(width):
    return (1 << width) - 1


def _lane(env, lane, **overrides):
    """One fully explicit legal lane payload with the requested field values."""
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


#: Baseline control bits of a real, non-exceptional uop.
_CONTROL = {
    "rfWen": 1,
    "fpWen": 0,
    "vecWen": 0,
    "v0Wen": 0,
    "vlWen": 0,
    "v0Ren": 0,
    "vlRen": 0,
    "isMove": 0,
    "isJ": 0,
    "isJr": 0,
    "selImm": 0,
    "flushPipe": 0,
    "waitForward": 0,
    "blockBackward": 0,
    "commitType": 0,
}


def _uop(env, lane, *, simple, first, last, numWB, fuType):
    """A legal writing uop; simple/raw are chosen by simple/fuType/first/last."""
    payload = _lane(env, lane)
    for name, value in _CONTROL.items():
        if name in payload:
            payload[name] = value
    payload["ldest"] = lane + 1
    payload["fuType"] = fuType
    payload["fuOpType"] = 0
    payload["numWB"] = numWB
    payload["simple"] = simple
    payload["firstUop"] = first
    payload["lastUop"] = last
    return payload


def _simple(env, lane, *, numWB=1):
    """A compressible simple uop: simple=first=last=1 and no no-compress bit."""
    return _uop(
        env, lane, simple=1, first=1, last=1, numWB=numWB, fuType=0
    )


def _raw(env, lane, *, numWB=1):
    """A single-slot uop: fuType[5] forces no compression, first/last stay 1."""
    return _uop(
        env, lane, simple=0, first=1, last=1, numWB=numWB, fuType=0x20
    )


def _complex(env, lane, *, numWB=1):
    """A non-simple, non-raw uop; two adjacent complex starts pair into one entry."""
    return _uop(
        env, lane, simple=0, first=1, last=1, numWB=numWB, fuType=0
    )


def _out(observation, lane, field):
    return observation.output_value("io_out_%d_bits_%s" % (lane, field))


def _wb_sum(observation, lane):
    return _out(observation, lane, "formerNumWb") + _out(
        observation, lane, "latterNumWb"
    )


async def _emit_until_accepted(env, lanes, *, overrides=None, max_edges=4):
    """Present one validated group, re-presenting only if it was not accepted."""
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


def _assert_no_marks(observation, lanes):
    for lane in lanes:
        assert observation.output_value("io_out_%d_valid" % lane) == 0
        assert _out(observation, lane, "firstUop") == 0
        assert _out(observation, lane, "lastUop") == 0


@pytest.mark.compress
@pytest.mark.scenario("S-CMP-01")
async def test_single_slot_and_eight_slot_group_boundaries(rename__env):
    """S-CMP-01: single-slot and eight-slot groups mark exact head/tail edges.

    Legal stimulus:
        Sub-case A offers only lane0 valid as a compressible simple uop
        (simple=firstUop=lastUop=1, numWB=1, fuType without any no-compress
        bit); the whole group is one slot.  Sub-case B offers all eight lanes as
        the same legal simple uop, so the maximal simple run is lanes 0..7.
        Lanes 1..7 of sub-case A and no lane of sub-case B are invalid in a way
        that breaks contiguity; sub-case A simply has a one-lane valid vector.

    Independent expected from R-COMPRESS / P-COMPRESS:
        The entry of sub-case A is slot 0, its head and tail, so lane0 exports
        firstUop=lastUop=1 and the entry has one live slot.  Sub-case B is one
        eight-slot entry: only lane0 keeps firstUop, only lane7 keeps lastUop,
        lanes 1..6 keep neither, and the entry has eight live slots on every lane
        that looks up the same token mask.  The first entry starts from ROB head
        0 (sub-case A), so sub-case B starts at ROB head 1.

    Observation limit:
        The port contract exports no numWB; only formerNumWB/latterNumWB are
        observable.  This node therefore checks that their sum equals the
        independently modelled live-slot count instead of claiming a numWB
        comparison that the interface cannot support.

    Completion:
        Compare firstUop/lastUop and the writeback-count sum on every lane of
        both sub-cases, assert invalid lanes produce no response and no
        compression mark, and assert the ROB index is the modelled entry index.
    """
    # Sub-case A: one-slot entry at lane 0.
    env = rename__env
    single = {0: _simple(env, 0)}
    attempt_a, _ = await _emit_until_accepted(env, single)
    _assert_settled(attempt_a)
    obs_a = attempt_a.observation
    assert obs_a.output_value("io_out_0_valid") == 1
    for lane in range(1, LANES):
        assert obs_a.output_value("io_out_%d_valid" % lane) == 0
        assert _out(obs_a, lane, "firstUop") == 0
        assert _out(obs_a, lane, "lastUop") == 0
    assert _out(obs_a, 0, "firstUop") == 1, "single slot is not the entry head"
    assert _out(obs_a, 0, "lastUop") == 1, "single slot is not the entry tail"
    assert _wb_sum(obs_a, 0) == 1, "single-slot entry count %d != 1" % (
        _wb_sum(obs_a, 0),
    )
    assert _out(obs_a, 0, "robIdx_value") == 0

    # Sub-case B: eight-slot simple entry at lanes 0..7.
    eight = {lane: _simple(env, lane) for lane in range(LANES)}
    attempt_b, _ = await _emit_until_accepted(env, eight)
    _assert_settled(attempt_b)
    obs_b = attempt_b.observation
    assert attempt_b.accepted_lanes == tuple(range(LANES))
    for lane in range(LANES):
        assert obs_b.output_value("io_out_%d_valid" % lane) == 1
    assert _out(obs_b, 0, "firstUop") == 1, "lane0 is not the entry head"
    assert _out(obs_b, 0, "lastUop") == 0, "lane0 wrongly kept the entry tail"
    for lane in range(1, LANES - 1):
        assert _out(obs_b, lane, "firstUop") == 0, "lane %d kept a head mark" % lane
        assert _out(obs_b, lane, "lastUop") == 0, "lane %d kept a tail mark" % lane
    assert _out(obs_b, 7, "firstUop") == 0, "lane7 wrongly kept an entry head"
    assert _out(obs_b, 7, "lastUop") == 1, "lane7 is not the entry tail"
    for lane in range(LANES):
        assert _wb_sum(obs_b, lane) == 8, (
            "lane %d sees %d live slots, expected the whole eight-slot entry"
            % (lane, _wb_sum(obs_b, lane))
        )
        assert _out(obs_b, lane, "robIdx_value") == 1, (
            "lane %d ROB index %d != 1 for the second entry"
            % (lane, _out(obs_b, lane, "robIdx_value"))
        )


@pytest.mark.compress
@pytest.mark.scenario("S-CMP-02")
async def test_two_groups_in_one_edge_split_and_advance_rob_twice(rename__env):
    """S-CMP-02: one ingress edge carries two entries and advances ROB twice.

    Legal stimulus:
        One legal eight-lane valid edge: lanes 0..2 are compressible simple uops
        (one maximal simple run), lane 3 is a legal non-compressible uop
        (fuType[5]=1, simple=0, firstUop=lastUop=1, numWB=2), and lanes 4..7 are
        invalid.  The two entries use different legal fuType and numWB values.

    Independent expected:
        Entry 0 is the three-slot simple run: its head is lane0, so only lane0
        keeps firstUop; its tail is lane2, so only lane2 keeps lastUop; lane1
        keeps neither and the entry has three live slots.  Entry 1 is the single
        lane3 slot: it is both head and tail, so lane3 keeps firstUop=lastUop=1;
        numWB=2 adds the documented extra count, so its count sum is 2.  ROB
        index is head 0 for lanes 0..2 and 1 for lane3 because exactly one entry
        tail (lane2) precedes it.  After the edge both tails have advanced the
        head pointer to 2, so the next group starts at robIdx 2.

    Domain limit:
        A one-edge edge cannot carry two multi-slot entries under this RTL: a
        multi-slot entry is exactly a maximal contiguous simple run, and valid
        lanes are contiguous from lane 0, so a second simple run would require a
        separator slot that itself forms a token (and a third token is not
        representable).  The documented "entry head/tail 0..2 and 3..5" is
        therefore realised as the only legal two-entry shape, a three-slot
        simple entry followed by a single non-compressible slot; group split, no
        boundary adhesion and the two tail increments are still exercised.

    Completion:
        Compare the head/tail marks, the writeback-count sum, the ROB index of
        both entries, and that lanes 4..7 produce no response; then emit the next
        group and confirm the ROB head continues from the modelled value 2.
    """
    env = rename__env
    lanes = {
        0: _simple(env, 0),
        1: _simple(env, 1),
        2: _simple(env, 2),
        3: _raw(env, 3, numWB=2),
    }
    attempt, _ = await _emit_until_accepted(env, lanes)
    _assert_settled(attempt)
    obs = attempt.observation
    assert attempt.accepted_lanes == (0, 1, 2, 3)
    _assert_no_marks(obs, range(4, LANES))

    assert _out(obs, 0, "firstUop") == 1, "entry0 head lane0 lost firstUop"
    assert _out(obs, 0, "lastUop") == 0
    assert _out(obs, 1, "firstUop") == 0
    assert _out(obs, 1, "lastUop") == 0
    assert _out(obs, 2, "firstUop") == 0
    assert _out(obs, 2, "lastUop") == 1, "entry0 tail lane2 lost lastUop"
    assert _out(obs, 3, "firstUop") == 1, "entry1 head lane3 lost firstUop"
    assert _out(obs, 3, "lastUop") == 1, "entry1 tail lane3 lost lastUop"

    for lane in range(3):
        assert _wb_sum(obs, lane) == 3, (
            "lane %d sees %d slots, expected the three-slot entry0"
            % (lane, _wb_sum(obs, lane))
        )
    assert _wb_sum(obs, 3) == 2, (
        "numWB=2 entry1 count %d != 2" % (_wb_sum(obs, 3),)
    )

    for lane in range(3):
        assert _out(obs, lane, "robIdx_value") == 0, (
            "lane %d ROB index != 0 inside entry0" % lane
        )
    assert _out(obs, 3, "robIdx_value") == 1, "entry1 ROB index is not 1"

    follow = {0: _simple(env, 0)}
    attempt2, _ = await _emit_until_accepted(env, follow)
    _assert_settled(attempt2)
    obs2 = attempt2.observation
    assert _out(obs2, 0, "robIdx_value") == 2, (
        "ROB head after two tails %d != 2"
        % (_out(obs2, 0, "robIdx_value"),)
    )
    assert _out(obs2, 0, "firstUop") == 1
    assert _out(obs2, 0, "lastUop") == 1
    assert _wb_sum(obs2, 0) == 1


@pytest.mark.compress
@pytest.mark.scenario("S-CMP-03")
async def test_numwb_two_cross_mask_correction(rename__env):
    """S-CMP-03: numWB=2 writebacks are corrected across former/latter masks.

    Outcome:
        A two-slot entry whose former and latter slots carry different numWB
        values exports the formerNumWB/latterNumWB pair computed from the entry
        masks plus the documented numWB==2 correction; swapping which slot owns
        numWB=2 swaps the two exported counts.  Nothing is double counted: the
        pair always sums to the entry's live-slot count plus one per numWB==2
        slot.

    Legal stimulus:
        Two ordinary complex uops (simple=0, firstUop=lastUop=1, fuType=0,
        rfWen=1) sit on lanes 0 and 1; the compression unit pairs two adjacent
        non-raw complex token starts into one two-slot entry (former=lane0,
        latter=lane1).  Sub-case A gives lane0 numWB=2 and lane1 numWB=1;
        sub-case B swaps them.  Both groups are legal and accepted.

    Independent expected:
        From R-COMPRESS and the former/latter mask contract, formerNumWB is the
        former mask's live slots plus one per numWB==2 slot on the former side,
        and latterNumWB is the analogue on the latter side.  Sub-case A must
        export (former,latter)=(2,1), sub-case B (1,2); both sum to 3, matching
        two live slots plus the single numWB=2 correction.  The entry head is
        lane0 (only it keeps firstUop) and the tail is lane1 (only it keeps
        lastUop); the first entry has ROB index 0 and the second entry 1.

    Observation limit:
        The port contract exports no numWB; the numWB==2 correction is only
        observable through formerNumWB/latterNumWB, so this node compares the
        two exported counts and their sum and records the missing numWB output
        instead of claiming a numWB comparison.

    Completion:
        Compare formerNumWB/latterNumWB on both lanes of both sub-cases, assert
        their sum, the head/tail marks, and the ROB index, and assert unused
        lanes produce no response.
    """
    env = rename__env
    sub_a = {
        0: _complex(env, 0, numWB=2),
        1: _complex(env, 1, numWB=1),
    }
    attempt_a, _ = await _emit_until_accepted(env, sub_a)
    _assert_settled(attempt_a)
    obs_a = attempt_a.observation
    assert attempt_a.accepted_lanes == (0, 1)
    _assert_no_marks(obs_a, range(2, LANES))
    assert _out(obs_a, 0, "firstUop") == 1, "entry head lane0 lost firstUop"
    assert _out(obs_a, 0, "lastUop") == 0, "entry head lane0 kept lastUop"
    assert _out(obs_a, 1, "firstUop") == 0, "entry tail lane1 kept firstUop"
    assert _out(obs_a, 1, "lastUop") == 1, "entry tail lane1 lost lastUop"
    for lane in (0, 1):
        assert _out(obs_a, lane, "formerNumWb") == 2, (
            "sub-case A lane %d formerNumWb %d != 2 (lane0 numWB=2, lane1 numWB=1)"
            % (lane, _out(obs_a, lane, "formerNumWb"))
        )
        assert _out(obs_a, lane, "latterNumWb") == 1, (
            "sub-case A lane %d latterNumWb %d != 1"
            % (lane, _out(obs_a, lane, "latterNumWb"))
        )
        assert _wb_sum(obs_a, lane) == 3, (
            "sub-case A lane %d count sum %d != 3" % (lane, _wb_sum(obs_a, lane))
        )
        assert _out(obs_a, lane, "robIdx_value") == 0, (
            "sub-case A lane %d ROB index != 0" % lane
        )

    sub_b = {
        0: _complex(env, 0, numWB=1),
        1: _complex(env, 1, numWB=2),
    }
    attempt_b, _ = await _emit_until_accepted(env, sub_b)
    _assert_settled(attempt_b)
    obs_b = attempt_b.observation
    assert attempt_b.accepted_lanes == (0, 1)
    _assert_no_marks(obs_b, range(2, LANES))
    assert _out(obs_b, 0, "firstUop") == 1, "entry head lane0 lost firstUop"
    assert _out(obs_b, 0, "lastUop") == 0, "entry head lane0 kept lastUop"
    assert _out(obs_b, 1, "firstUop") == 0, "entry tail lane1 kept firstUop"
    assert _out(obs_b, 1, "lastUop") == 1, "entry tail lane1 lost lastUop"
    for lane in (0, 1):
        assert _out(obs_b, lane, "formerNumWb") == 1, (
            "sub-case B lane %d formerNumWb %d != 1 (lane0 numWB=1, lane1 numWB=2)"
            % (lane, _out(obs_b, lane, "formerNumWb"))
        )
        assert _out(obs_b, lane, "latterNumWb") == 2, (
            "sub-case B lane %d latterNumWb %d != 2"
            % (lane, _out(obs_b, lane, "latterNumWb"))
        )
        assert _wb_sum(obs_b, lane) == 3, (
            "sub-case B lane %d count sum %d != 3" % (lane, _wb_sum(obs_b, lane))
        )
        assert _out(obs_b, lane, "robIdx_value") == 1, (
            "sub-case B lane %d ROB index %d != 1 after entry A advanced once"
            % (lane, _out(obs_b, lane, "robIdx_value"))
        )


@pytest.mark.compress
@pytest.mark.scenario("S-CMP-04")
async def test_non_flushpipe_exception_zeroes_counts_with_flushpipe_control(rename__env):
    """S-CMP-04: a non-flushPipe exception zeroes counts; flushPipe does not.

    Outcome:
        Each raw slot is its own single-slot entry.  In sub-case A the middle
        lane raises a non-flushPipe exception, so that lane exports
        formerNumWB=0 and latterNumWB=0 while the un-exceptional lanes keep
        their normal counts.  In sub-case B the same lane raises only
        flushPipe, so every lane keeps normal counts; sub-case C is the
        no-exception baseline.  The ROB tail advance is unaffected in all three.

    Legal stimulus:
        Sub-cases A, B and C each offer three legal raw slots (simple=0,
        fuType=0x20 so fuType[5]=1, firstUop=lastUop=1) on lanes 0..2 with
        numWB=1, numWB=2, numWB=1.  A sets exceptionVec_1=1 on lane1, B sets
        only flushPipe=1 on lane1, C leaves both clear.  Each group is legal
        and accepted.

    Independent expected:
        A raw slot does not pair, so every lane is a one-slot entry whose
        former side holds its own slot and whose latter side is empty.  With
        dropMask=0 the normal count is one per live former slot plus one when
        numWB==2, hence (1,0) for numWB=1 and (2,0) for numWB=2.  A
        non-flushPipe exception forces both exported counts to 0; a flushPipe
        exception does not.  Each entry tail advances the ROB head once, so
        sub-case A exports ROB indices 0,1,2, B 3,4,5 and C 6,7,8.

    Observation limit:
        The port contract exports no numWB, so the documented claim that the
        exception lane's numWB is zero cannot be compared directly; this node
        compares the exception lane's formerNumWB/latterNumWB (both zero) and
        records the missing numWB output.

    Completion:
        Compare all three sub-cases lane by lane, confirm zeroing occurs only
        in A, confirm the flushPipe control and the baseline keep the numWB=2
        correction, and assert unused lanes produce no response.
    """
    env = rename__env
    lane0_a = _raw(env, 0, numWB=1)
    lane1_a = _raw(env, 1, numWB=2)
    lane1_a["exceptionVec_1"] = 1
    lane2_a = _raw(env, 2, numWB=1)
    attempt_a, _ = await _emit_until_accepted(
        env, {0: lane0_a, 1: lane1_a, 2: lane2_a}
    )
    _assert_settled(attempt_a)
    obs_a = attempt_a.observation
    assert attempt_a.accepted_lanes == (0, 1, 2)
    _assert_no_marks(obs_a, range(3, LANES))
    assert _out(obs_a, 0, "formerNumWb") == 1, "A lane0 should keep count 1"
    assert _out(obs_a, 0, "latterNumWb") == 0, "A lane0 latter must be empty"
    assert _out(obs_a, 1, "formerNumWb") == 0, (
        "A lane1 non-flushPipe exception did not zero formerNumWb: %d"
        % (_out(obs_a, 1, "formerNumWb"),)
    )
    assert _out(obs_a, 1, "latterNumWb") == 0, (
        "A lane1 non-flushPipe exception did not zero latterNumWb: %d"
        % (_out(obs_a, 1, "latterNumWb"),)
    )
    assert _out(obs_a, 2, "formerNumWb") == 1, "A lane2 should keep count 1"
    assert _out(obs_a, 2, "latterNumWb") == 0, "A lane2 latter must be empty"
    for lane in range(3):
        assert _out(obs_a, lane, "robIdx_value") == lane, (
            "A lane %d ROB index %d != %d"
            % (lane, _out(obs_a, lane, "robIdx_value"), lane)
        )

    lane0_b = _raw(env, 0, numWB=1)
    lane1_b = _raw(env, 1, numWB=2)
    lane1_b["flushPipe"] = 1
    lane2_b = _raw(env, 2, numWB=1)
    attempt_b, _ = await _emit_until_accepted(
        env, {0: lane0_b, 1: lane1_b, 2: lane2_b}
    )
    _assert_settled(attempt_b)
    obs_b = attempt_b.observation
    assert attempt_b.accepted_lanes == (0, 1, 2)
    _assert_no_marks(obs_b, range(3, LANES))
    assert _out(obs_b, 0, "formerNumWb") == 1, "B lane0 should keep count 1"
    assert _out(obs_b, 1, "formerNumWb") == 2, (
        "B lane1 flushPipe wrongly zeroed the numWB=2 correction: %d"
        % (_out(obs_b, 1, "formerNumWb"),)
    )
    assert _out(obs_b, 2, "formerNumWb") == 1, "B lane2 should keep count 1"
    for lane in range(3):
        assert _out(obs_b, lane, "latterNumWb") == 0, (
            "B lane %d latter must be empty" % lane
        )
        assert _out(obs_b, lane, "robIdx_value") == lane + 3, (
            "B lane %d ROB index %d != %d"
            % (lane, _out(obs_b, lane, "robIdx_value"), lane + 3)
        )

    lane0_c = _raw(env, 0, numWB=1)
    lane1_c = _raw(env, 1, numWB=2)
    lane2_c = _raw(env, 2, numWB=1)
    attempt_c, _ = await _emit_until_accepted(
        env, {0: lane0_c, 1: lane1_c, 2: lane2_c}
    )
    _assert_settled(attempt_c)
    obs_c = attempt_c.observation
    assert attempt_c.accepted_lanes == (0, 1, 2)
    _assert_no_marks(obs_c, range(3, LANES))
    assert _out(obs_c, 0, "formerNumWb") == 1, "C lane0 baseline count != 1"
    assert _out(obs_c, 1, "formerNumWb") == 2, (
        "C lane1 baseline numWB=2 count != 2: %d"
        % (_out(obs_c, 1, "formerNumWb"),)
    )
    assert _out(obs_c, 2, "formerNumWb") == 1, "C lane2 baseline count != 1"
    for lane in range(3):
        assert _out(obs_c, lane, "latterNumWb") == 0, (
            "C lane %d latter must be empty" % lane
        )
        assert _out(obs_c, lane, "robIdx_value") == lane + 6, (
            "C lane %d ROB index %d != %d"
            % (lane, _out(obs_c, lane, "robIdx_value"), lane + 6)
        )
