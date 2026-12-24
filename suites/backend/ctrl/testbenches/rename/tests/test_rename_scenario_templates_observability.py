"""Scenario implementations for configuration and clock/reset observability.

Two active scenarios of docs/spec/verification/Rename.md are implemented here
against the real DUTRename through the stage-9 request()/emit() API:

* S-CFG-01 changes only io_singleStep for one identical eight-lane simple
  sequence.  With singleStep=0 the eight simple slots form one compressed
  entry; with singleStep=1 the compression unit's forceNoCompress splits them
  into eight single-slot entries.  Expected values come from the independent
  compression model (maximal simple run vs. forced no-compress) and the ROB
  model (one tail advance per entry); the integer pdest sequence is the same
  1..24 in both configurations because singleStep only affects compression.
* S-CLK-02 raises reset for one sampled edge after two accepted single-slot
  transactions, then checks that the post-release sequence restarts from the
  reset baseline (first integer pdest 1, first robIdx 0) rather than continuing.

The remaining nodes (S-PRF-01, S-PEX-01, S-VOP-01, S-VLB-01, S-DIF-01) stay
explicit placeholders for later batches and are not claimed as executed here.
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


#: Baseline control bits of a real, non-exceptional writing uop.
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


def _uop(env, lane, *, simple, first, last, numWB=1, fuType=0):
    """A legal writing uop; simple/first/last/fuType select its compressibility."""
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


def _simple(env, lane):
    """A compressible simple uop: simple=first=last=1, numWB=1, no no-compress bit."""
    return _uop(env, lane, simple=1, first=1, last=1, numWB=1, fuType=0)


def _single_slot(env, lane):
    """A non-compressible single-slot writing uop: one entry per accepted edge."""
    return _uop(env, lane, simple=0, first=1, last=1, numWB=1, fuType=0x40)


def _out(observation, lane, field):
    return observation.output_value("io_out_%d_bits_%s" % (lane, field))


def _wb_sum(observation, lane):
    return _out(observation, lane, "formerNumWb") + _out(
        observation, lane, "latterNumWb"
    )


#: Inferred free-list capacities from R-CAP (OPEN-CAP-01).
_CAPACITY = {"int": 223, "fp": 224, "vec": 81, "vl": 31}
_WEN = {"int": "rfWen", "fp": "fpWen", "vec": "vecWen", "vl": "vlWen"}

#: Integer occupancy bin edges from StdFreeList.sv: <0x37, 0x37..0x6E,
#: 0x6F..0xA6, >0xA6.  OPEN-PERF-01 keeps the other tables' thresholds out of
#: scope for this node.
_INT_BIN_EDGES = (0x37, 0x6F, 0xA7)


def _int_expected_bin(free):
    """Independent integer freeRegCnt binning model."""
    count = 0
    for edge in _INT_BIN_EDGES:
        if free >= edge:
            count += 1
    return count


def _one_hot(index, width=4):
    return [1 if position == index else 0 for position in range(width)]


def _perf_values(env):
    """Sample the 25 io_perf_*_value leaves directly from the bound output pins."""
    bundle = env.binding.outputs["perf"].sample()
    values = {}
    for index in range(25):
        name = "io_perf_%d_value" % index
        node = bundle[name]
        values[index] = int(getattr(node, "value", node))
    return values


def _int_perf_bins(env):
    values = _perf_values(env)
    return [values[9], values[10], values[11], values[12]]


async def _wait_for_int_bin(env, expected, max_edges=10):
    """Idle until the integer perf bin equals one-hot(expected); return edge count."""
    for edge in range(1, max_edges + 1):
        await env.step()
        if _int_perf_bins(env) == _one_hot(expected):
            return edge
    raise AssertionError(
        "integer perf bin never became one-hot(%d) within %d edges; last %r"
        % (expected, max_edges, _int_perf_bins(env))
    )


def _dest_lane(env, lane, kind):
    """A legal lane whose only destination write is of class kind."""
    payload = _uop(env, lane, simple=0, first=1, last=1, numWB=1, fuType=0x40)
    for name in ("rfWen", "fpWen", "vecWen", "v0Wen", "vlWen"):
        payload[name] = 0
    payload[_WEN[kind]] = 1
    payload["ldest"] = lane + 1
    return payload


async def _fill_to_free7(env, kind):
    """Allocate capacity-7 identities of one class; leaves freeRegCnt=7."""
    target = _CAPACITY[kind] - 7
    full, rem = divmod(target, LANES)
    for _ in range(full):
        attempt, _ = await _emit_until_accepted(
            env, {lane: _dest_lane(env, lane, kind) for lane in range(LANES)}
        )
        _assert_settled(attempt)
    if rem:
        attempt, _ = await _emit_until_accepted(
            env, {lane: _dest_lane(env, lane, kind) for lane in range(rem)}
        )
        _assert_settled(attempt)


async def _reset(env):
    """Four asserted reset edges plus one deassert edge, matching the fixture."""
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


async def _allocate_int_to_free(env, free, target):
    """Allocate integer identities in legal groups until exactly target remain."""
    assert 0 < target < free <= _CAPACITY["int"]
    while free - target >= LANES:
        attempt, _ = await _emit_until_accepted(
            env, {lane: _dest_lane(env, lane, "int") for lane in range(LANES)}
        )
        _assert_settled(attempt)
        free -= LANES
    remaining = free - target
    if remaining:
        attempt, _ = await _emit_until_accepted(
            env, {lane: _dest_lane(env, lane, "int") for lane in range(remaining)}
        )
        _assert_settled(attempt)
        free -= remaining
    assert free == target, "free model %d != target %d" % (free, target)
    return free


def _assert_perf_domain(values):
    """Every perf leaf is six-bit; the occupancy indicators are one-bit levels."""
    for index, value in values.items():
        assert 0 <= value <= 63, "perf_%d value %d is not six bits" % (index, value)
        if index >= 9:
            assert value in (0, 1), (
                "occupancy field perf_%d value %d is not a one-bit level"
                % (index, value)
            )


def _assert_event_fields(values, expected):
    """Compare perf_0..8 against an independent event model; unlisted are zero."""
    for index in range(9):
        want = expected.get(index, 0)
        assert values[index] == want, (
            "perf_%d value %d != event model %d (all: %r)"
            % (index, values[index], want, [values[i] for i in range(9)])
        )


def _field_trace(samples, field):
    return [sample[field] for sample in samples]


async def _trace_perf(env, lanes, overrides, drive_edges=3, idle_edges=9):
    """Drive one event for drive_edges, then idle, sampling all 25 perf fields."""
    request = env.request(lanes, overrides=overrides)
    samples = []
    for _ in range(drive_edges):
        await env.emit(request)
        samples.append(_perf_values(env))
    for _ in range(idle_edges):
        await env.step()
        samples.append(_perf_values(env))
    return samples


async def _settle_perf(env, idle_edges=9):
    """Idle until the per-cycle event fields have drained out of the pipeline."""
    samples = []
    for _ in range(idle_edges):
        await env.step()
        samples.append(_perf_values(env))
    for field in range(9):
        assert _field_trace(samples, field)[-1] == 0
    return samples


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


def _pdests(observation, lanes):
    return [
        observation.output_value("io_out_%d_bits_pdest" % lane) for lane in lanes
    ]


@pytest.mark.config
@pytest.mark.scenario("S-CFG-01")
async def test_singlestep_changes_compression_group_partition(rename__env):
    """S-CFG-01: singleStep forces no compression and changes grouping.

    Legal stimulus:
        The same legal eight-lane simple sequence (simple=firstUop=lastUop=1,
        numWB=1, fuType without any no-compress bit, distinct ldest) is run
        three times.  Run 0 uses io_singleStep=0, run 1 uses io_singleStep=1,
        run 2 returns to io_singleStep=0.  Only that one configuration input
        differs between run 0 and run 1; the lane payloads are identical.

    Independent expected:
        The independent compression model in forceNoCompress off and on.  With
        singleStep=0 the maximal contiguous simple run is one entry, so only
        lane0 keeps firstUop, only lane7 keeps lastUop, lanes 1..6 keep neither,
        every lane sees the eight-slot writeback count, and all eight lanes carry
        the same robIdx (the single entry head).  With singleStep=1 forceNoCompress
        disables merging, so each lane is its own single-slot entry: every lane
        keeps firstUop=lastUop=1, sees a one-slot writeback count, and robIdx
        advances once per lane.  Because singleStep only changes compression, the
        integer pdest sequence is the same model in both runs: run 0 gives 1..8,
        run 1 gives 9..16 and run 2 continues 17..24.

    Completion:
        Compare firstUop/lastUop, the writeback-count sum, robIdx and pdest on
        every lane of all three runs, confirm the run-0 and run-1 group partitions
        differ (one shared robIdx vs. eight advancing robIdx values), confirm the
        difference is confined to compression/grouping fields (pdest keeps the
        same consecutive model), and confirm each group settles with no residual
        response.
    """
    # Run 0: singleStep=0, one eight-slot simple entry.
    env = rename__env
    lanes = {lane: _simple(env, lane) for lane in range(LANES)}
    attempt_a, _ = await _emit_until_accepted(env, lanes)
    _assert_settled(attempt_a)
    obs_a = attempt_a.observation
    assert attempt_a.accepted_lanes == tuple(range(LANES))
    for lane in range(LANES):
        assert obs_a.output_value("io_out_%d_valid" % lane) == 1
    assert _out(obs_a, 0, "firstUop") == 1, "entry head lane0 lost firstUop"
    assert _out(obs_a, 0, "lastUop") == 0
    for lane in range(1, LANES - 1):
        assert _out(obs_a, lane, "firstUop") == 0, "lane %d kept a head mark" % lane
        assert _out(obs_a, lane, "lastUop") == 0, "lane %d kept a tail mark" % lane
    assert _out(obs_a, 7, "firstUop") == 0
    assert _out(obs_a, 7, "lastUop") == 1, "entry tail lane7 lost lastUop"
    for lane in range(LANES):
        assert _wb_sum(obs_a, lane) == 8, "lane %d slot count %d != 8" % (
            lane,
            _wb_sum(obs_a, lane),
        )
        assert _out(obs_a, lane, "robIdx_value") == 0, (
            "one entry: lane %d robIdx %d != 0"
            % (lane, _out(obs_a, lane, "robIdx_value"))
        )
    assert _pdests(obs_a, range(LANES)) == list(range(1, 9))

    # Run 1: same lanes, singleStep=1 forces no compression -> eight entries.
    attempt_b, _ = await _emit_until_accepted(
        env, lanes, overrides={"io_singleStep": 1}
    )
    _assert_settled(attempt_b)
    obs_b = attempt_b.observation
    assert attempt_b.accepted_lanes == tuple(range(LANES))
    for lane in range(LANES):
        assert obs_b.output_value("io_out_%d_valid" % lane) == 1
        assert _out(obs_b, lane, "firstUop") == 1, (
            "singleStep entry head lane %d lost firstUop" % lane
        )
        assert _out(obs_b, lane, "lastUop") == 1, (
            "singleStep entry tail lane %d lost lastUop" % lane
        )
        assert _wb_sum(obs_b, lane) == 1, (
            "singleStep lane %d slot count %d != 1" % (lane, _wb_sum(obs_b, lane))
        )
        assert _out(obs_b, lane, "robIdx_value") == lane + 1, (
            "singleStep lane %d robIdx %d != %d"
            % (lane, _out(obs_b, lane, "robIdx_value"), lane + 1)
        )
    assert _pdests(obs_b, range(LANES)) == list(range(9, 17))

    # The two partitions must differ: one shared robIdx vs eight advancing ones.
    rob_a = {_out(obs_a, lane, "robIdx_value") for lane in range(LANES)}
    rob_b = {_out(obs_b, lane, "robIdx_value") for lane in range(LANES)}
    assert len(rob_a) == 1, "singleStep=0 did not collapse the simple run"
    assert len(rob_b) == LANES, "singleStep=1 did not split the simple run"

    # Run 2: back to singleStep=0; the ROB head continues from the eight entries.
    attempt_c, _ = await _emit_until_accepted(env, lanes)
    _assert_settled(attempt_c)
    obs_c = attempt_c.observation
    for lane in range(LANES):
        assert obs_c.output_value("io_out_%d_valid" % lane) == 1
        assert _wb_sum(obs_c, lane) == 8
        assert _out(obs_c, lane, "robIdx_value") == 9, (
            "third entry lane %d robIdx %d != 9"
            % (lane, _out(obs_c, lane, "robIdx_value"))
        )
    assert _out(obs_c, 0, "firstUop") == 1
    assert _out(obs_c, 7, "lastUop") == 1
    assert _pdests(obs_c, range(LANES)) == list(range(17, 25))


@pytest.mark.perf
@pytest.mark.scenario("S-PRF-01")
async def test_integer_four_bin_adjacent_boundary_levels(rename__env):
    """S-PRF-01: integer occupancy bins change at the documented boundaries.

    Legal stimulus:
        From the post-reset integer capacity 223, legal integer-destination
        groups push freeRegCnt down to 0xA7, then one more single-lane
        allocation crosses to 0xA6; the same is done for 0x6F -> 0x6E and
        0x37 -> 0x36.  Lane0 ready, io_toLsqEnqCtrl_canAccept and all output
        ready stay high, so every offered group is accepted and only the
        occupancy changes.

    Independent expected:
        The integer binning model from StdFreeList.sv: bin0 free<0x37,
        bin1 0x37..0x6E, bin2 0x6F..0xA6, bin3 free>0xA6.  At each high point
        perf_9..12 must be the one-hot of the high bin; on the allocating edge
        it must still show that high bin (no premature step), and only after
        the freeRegCntReg/bin/register pipeline must it become the adjacent
        lower bin without skipping a level.  Each side is held several idle
        edges to confirm the level is a stable level and not a one-edge pulse.

    Observation limit:
        freeRegCnt and its registers are internal; the only visible form is the
        exported perf_9..12 one-hot level.  The field indices follow
        R-PERF-EXPORT and are inferred.  The measured settling delay is noted
        here (five pipeline stages: freeRegCntReg, bin register, bin output
        register and the two top-level perf registers) instead of being
        asserted as an exact cycle count, and the node never treats the six-bit
        field as an accumulated counter.

    Completion:
        For all three boundary pairs compare the high one-hot, the unchanged
        level on the allocating edge and the adjacent lower one-hot, keep each
        side stable for several edges, and confirm no skip or premature change.
    """
    env = rename__env
    free = _CAPACITY["int"]
    boundaries = ((0xA7, 0xA6), (0x6F, 0x6E), (0x37, 0x36))
    for high, low in boundaries:
        free = await _allocate_int_to_free(env, free, high)
        high_bin = _int_expected_bin(free)
        assert high_bin >= 1 and high_bin <= 3
        edges = await _wait_for_int_bin(env, high_bin, max_edges=12)
        assert edges <= 12, "high-side bin %d took %d edges" % (high_bin, edges)
        for _ in range(3):
            await env.step()
            assert _int_perf_bins(env) == _one_hot(high_bin), (
                "high side free=0x%X did not stay one-hot(%d): %r"
                % (free, high_bin, _int_perf_bins(env))
            )

        attempt, _ = await _emit_until_accepted(
            env, {0: _dest_lane(env, 0, "int")}
        )
        _assert_settled(attempt)
        free -= 1
        assert free == low, "model free 0x%X != low edge 0x%X" % (free, low)
        low_bin = _int_expected_bin(free)
        assert low_bin == high_bin - 1, "no adjacent bin for 0x%X" % (free,)
        assert _int_perf_bins(env) == _one_hot(high_bin), (
            "bin changed on the allocating edge for 0x%X -> 0x%X: %r"
            % (high, low, _int_perf_bins(env))
        )

        edges = await _wait_for_int_bin(env, low_bin, max_edges=12)
        assert 2 <= edges <= 10, (
            "low-side bin %d took %d edges (pipeline depth out of range)"
            % (low_bin, edges)
        )
        for _ in range(3):
            await env.step()
            assert _int_perf_bins(env) == _one_hot(low_bin), (
                "low side free=0x%X did not stay one-hot(%d): %r"
                % (free, low_bin, _int_perf_bins(env))
            )
    assert free == 0x36, "final integer free model 0x%X != 0x36" % (free,)


@pytest.mark.perf
@pytest.mark.scenario("S-PEX-01")
async def test_perf_fields_six_bit_zero_extend_and_do_not_accumulate(rename__env):
    """S-PEX-01: the 25 perf fields are six-bit levels, not accumulators.

    Legal stimulus:
        After reset, separate sub-cycles drive each documented event and hold
        the event inputs for three consecutive edges so the two-stage perf
        pipeline fills: A an accepted eight-lane integer group, A2 an accepted
        single-lane group, B an eight-lane group with io_out_0_ready=0, C one
        lane with io_rabCommits_isWalk=1, and D-G one legal lane offered while
        the integer, floating, vector or VL free list is filled to seven free
        identities.  Reset restores the baseline between sub-cycles and the
        occupancy bins are read after every sub-cycle.

    Independent expected:
        The event model of R-PERF-EXPORT: perf_0 = sum(in_valid &
        in_0_ready), perf_1 = sum(in_valid & ~in_i_ready), perf_2 = lane0
        blocked, perf_3 = lane0 valid & walk, perf_4 = lane0 valid & ~walk &
        ~out_ready, and perf_5..8 = lane0 valid & ~walk & out_ready with one
        table's canAllocate low.  So A gives perf_0=8, A2 perf_0=1, B
        perf_1=8 / perf_2=1 / perf_4=1, C perf_3=1 (with perf_1=perf_2=1),
        and D-G each set exactly one of perf_5..8; every other event field is
        zero.  The integer occupancy perf_9..12 is compared against the
        independent integer binning model of S-PRF-01.

    Observation limit:
        The 25 field meanings and the non-integer table thresholds are
        inferred (R-PERF-EXPORT, OPEN-PERF-01); the non-integer bins are only
        checked to be one-bit levels, not against an undefined threshold.  The
        six-bit width is checked by requiring every sampled value to be 0..63
        so a wider counter cannot hide.  Event fields are verified as levels:
        repeating the same event three edges must keep the same value (never
        16 or 24), and the trace must return to 0 after the drive stops.

    Completion:
        Each event phase is sampled at least once, compared field by field to
        the independent event model, repeated to prove non-accumulation, and
        followed by an idle window that drains every event field back to zero;
        the integer bins are compared with the S-PRF-01 model.
    """
    # A: an accepted eight-lane group -> perf_0 = 8 and no other event.
    env = rename__env
    await _reset(env)
    lanes8 = {lane: _dest_lane(env, lane, "int") for lane in range(LANES)}
    samples = await _trace_perf(env, lanes8, None)
    for sample in samples:
        _assert_perf_domain(sample)
    _assert_event_fields(samples[2], {0: 8})
    assert set(_field_trace(samples, 0)) <= {0, 8}, "perf_0 accumulated across edges"
    assert max(_field_trace(samples, 0)) == 8
    assert _int_perf_bins(env) == _one_hot(_int_expected_bin(223 - 24)), (
        "integer bins after 24 accepted identities: %r" % (_int_perf_bins(env),)
    )

    # A2: an accepted single-lane group -> perf_0 = 1.
    await _reset(env)
    samples = await _trace_perf(env, {0: _dest_lane(env, 0, "int")}, None)
    for sample in samples:
        _assert_perf_domain(sample)
    _assert_event_fields(samples[2], {0: 1})
    assert max(_field_trace(samples, 0)) == 1
    assert _int_perf_bins(env) == _one_hot(_int_expected_bin(223 - 3))

    # B: lane0 not ready (egress backpressure) -> perf_1=8, perf_2=1, perf_4=1.
    await _reset(env)
    lanes8 = {lane: _dest_lane(env, lane, "int") for lane in range(LANES)}
    samples = await _trace_perf(env, lanes8, {"io_out_0_ready": 0})
    for sample in samples:
        _assert_perf_domain(sample)
    _assert_event_fields(samples[2], {1: 8, 2: 1, 4: 1})
    assert set(_field_trace(samples, 1)) <= {0, 8}, "perf_1 accumulated"
    assert max(_field_trace(samples, 1)) == 8
    assert _int_perf_bins(env) == _one_hot(_int_expected_bin(223))

    # C: walk blocks lane0 -> perf_3=1 (and perf_1/perf_2 remain one edge).
    await _reset(env)
    samples = await _trace_perf(
        env, {0: _dest_lane(env, 0, "int")}, {"io_rabCommits_isWalk": 1}
    )
    for sample in samples:
        _assert_perf_domain(sample)
    _assert_event_fields(samples[2], {1: 1, 2: 1, 3: 1})
    assert max(_field_trace(samples, 3)) == 1
    assert _int_perf_bins(env) == _one_hot(_int_expected_bin(223))

    # D-G: one table canAllocate low -> exactly one of perf_5..8 is set.
    for kind, field in (("int", 5), ("fp", 6), ("vec", 7), ("vl", 8)):
        await _reset(env)
        await _fill_to_free7(env, kind)
        await _settle_perf(env)
        samples = await _trace_perf(
            env, {lane: _dest_lane(env, lane, kind) for lane in range(LANES)}, None
        )
        for sample in samples:
            _assert_perf_domain(sample)
        _assert_event_fields(samples[2], {1: LANES, 2: 1, field: 1})
        assert max(_field_trace(samples, field)) == 1, (
            "%s canAllocate-blocked field perf_%d never asserted" % (kind, field)
        )
        int_free = 7 if kind == "int" else 223
        assert _int_perf_bins(env) == _one_hot(_int_expected_bin(int_free)), (
            "integer bins after filling %s: %r" % (kind, _int_perf_bins(env))
        )


@pytest.mark.clock
@pytest.mark.scenario("S-CLK-02")
async def test_asynchronous_reset_clears_state_to_baseline(rename__env):
    """S-CLK-02: reset clears the ROB head and free-list pointers to baseline.

    Legal stimulus:
        After the fixture reset, two non-compressible single-slot integer uops
        are offered and accepted on consecutive edges, taking the integer pdest
        sequence to 1,2 and the ROB head to 1.  The body then raises reset for
        one sampled edge with no valid transaction offered, and after release
        offers two more single-slot integer uops.

    Independent expected:
        The active-high reset model clears the ROB head and the four free-list
        pointers.  The post-release first transaction must therefore restart the
        integer identity sequence at 1 and carry robIdx 0, and the following one
        at 2 and robIdx 1, proving the state was cleared rather than continued
        from the pre-reset run.  The reset edge itself must accept nothing and
        produce no egress valid.

    Observation limit:
        The shared ingress driver holds one override across the sampled rising
        edge, so reset is asserted for a full edge rather than only in the gap
        between two edges.  This layer can observe that the head and free-list
        were cleared before the first post-release valid edge, but cannot
        isolate the pure between-edge asynchronous instant from a synchronous
        clear.  That distinction is recorded here instead of being claimed.

    Completion:
        Record the pre-reset (pdest 1,2 / robIdx 0,1), reset and post-release
        phases; confirm the reset edge accepts nothing with no egress valid, and
        confirm the first two post-release transactions return to the 1,2 / 0,1
        baseline with no residual response.
    """
    env = rename__env
    single = {0: _single_slot(env, 0)}
    pre1, _ = await _emit_until_accepted(env, single)
    _assert_settled(pre1)
    assert _out(pre1.observation, 0, "pdest") == 1
    assert _out(pre1.observation, 0, "robIdx_value") == 0

    pre2, _ = await _emit_until_accepted(env, single)
    _assert_settled(pre2)
    assert _out(pre2.observation, 0, "pdest") == 2
    assert _out(pre2.observation, 0, "robIdx_value") == 1

    reset_obs = await env.step({"reset": 1})
    assert reset_obs.accepted_lanes() == (), "reset edge accepted a transaction"
    for lane in range(LANES):
        assert reset_obs.input_value("io_in_%d_valid" % lane) == 0
        assert reset_obs.output_value("io_out_%d_valid" % lane) == 0, (
            "lane %d produced an egress valid during reset" % lane
        )

    post1, _ = await _emit_until_accepted(env, single)
    _assert_settled(post1)
    assert _out(post1.observation, 0, "pdest") == 1, (
        "integer identity did not restart at 1 after reset: %d"
        % (_out(post1.observation, 0, "pdest"),)
    )
    assert _out(post1.observation, 0, "robIdx_value") == 0, (
        "ROB head did not reset to 0: %d"
        % (_out(post1.observation, 0, "robIdx_value"),)
    )

    post2, _ = await _emit_until_accepted(env, single)
    _assert_settled(post2)
    assert _out(post2.observation, 0, "pdest") == 2
    assert _out(post2.observation, 0, "robIdx_value") == 1


def _vec_old_valid(env):
    """Sample the eight io_ratOldPdest_vecOldVdPdest_<i>_valid output pins."""
    bundle = env.binding.outputs["vec_old_pdest"].sample()
    values = []
    for index in range(8):
        node = bundle["io_ratOldPdest_vecOldVdPdest_%d_valid" % index]
        values.append(int(getattr(node, "value", node)))
    return values


@pytest.mark.vop
@pytest.mark.scenario("S-VOP-01")
async def test_no_replaced_vector_destination_keeps_valid_zero(rename__env):
    """S-VOP-01: without a replaced old vector destination valid stays zero.

    Legal stimulus:
        After reset the first vector-destination allocation is a legal
        single-slot group; nothing has replaced an existing vector mapping
        yet.  Two idle edges follow and then one legal non-vector (integer
        destination) group is accepted.

    Independent expected:
        The input history has no replaced old vector destination, so all eight
        `io_ratOldPdest_vecOldVdPdest_<i>_valid` bits must remain 0 on the
        allocation edge, on the following idle edges and on the non-vector
        group edge.  The port contract declares a 1-bit valid and a 7-bit bits
        field per lane; bits is not a criterion while valid is 0.

    Completion:
        Sample all eight valid bits across the first allocation, the next edge
        and the following non-vector group, compare each against the all-zero
        input-history expectation and confirm the declared valid/bits widths.
    """
    env = rename__env
    await _reset(env)
    alloc, _ = await _emit_until_accepted(env, {0: _dest_lane(env, 0, "vec")})
    _assert_settled(alloc)
    samples = [_vec_old_valid(env)]
    for _ in range(2):
        await env.step()
        samples.append(_vec_old_valid(env))
    nv, _ = await _emit_until_accepted(env, {0: _dest_lane(env, 0, "int")})
    _assert_settled(nv)
    samples.append(_vec_old_valid(env))

    for sample_index, valid in enumerate(samples):
        assert valid == [0] * 8, (
            "sample %d vecOldVdPdest valid %r != all-zero for a first vector "
            "allocation with no replaced old destination"
            % (sample_index, valid)
        )

    for index in range(8):
        assert env.binding.specs[
            "io_ratOldPdest_vecOldVdPdest_%d_valid" % index
        ].width == 1, "lane %d vecOldVdPdest valid is not one bit" % index
        assert env.binding.specs[
            "io_ratOldPdest_vecOldVdPdest_%d_bits" % index
        ].width == 7, "lane %d vecOldVdPdest bits is not seven bits" % index


async def _seed_vl_mapping(env):
    """Allocate one VL destination after reset; return the low five bits."""
    attempt, _ = await _emit_until_accepted(env, {0: _dest_lane(env, 0, "vl")})
    _assert_settled(attempt)
    return _out(attempt.observation, 0, "pdestVl") & 0x1F


def _vl_writer(env, lane):
    """A legal lane that allocates one VL destination this edge."""
    return _dest_lane(env, lane, "vl")


def _vl_reader(env, lane):
    """A legal integer-destination lane that reads the VL mapping."""
    payload = _dest_lane(env, lane, "int")
    payload["vlRen"] = 1
    return payload


def _vlb_expected(writers, reader):
    """Nearest earlier VL writer in the same group, else None (RAT read)."""
    earlier = [lane for lane in writers if lane < reader]
    return max(earlier) if earlier else None


@pytest.mark.vlb
@pytest.mark.scenario("S-VLB-01")
async def test_vl_predecessor_bypass_uses_nearest_earlier_writer(rename__env):
    """S-VLB-01: psrcVl bypasses to the nearest earlier VL writer in the group.

    Legal stimulus:
        Four independent sub-cases, each after reset and one seeded VL mapping:
        A lanes 0..2 with lane 1 vlWen and lane 2 vlRen; B lanes 0..2 with no
        vlWen and lane 2 vlRen; C only lane 0 with vlRen; D lanes 0..2 with
        lane 0 vlWen, lane 1 no vlWen and lane 2 vlRen.  Every lane is a legal
        single-slot destination-writing uop.

    Independent expected:
        The independent VL allocation/read model plus the VL bypass structure
        of Rename.sv:9738-9743: for out lane j the selected value is the
        nearest earlier lane i<j with vlWen=1 (its own pdestVl), else the VL
        read-port data low five bits.  A and D must equal the earlier writer's
        pdestVl (D is not adjacent, so a nearest-earlier model and an
        adjacent-only model differ); B and C equal the read data; a lane with
        vlRen=0 still reads the RAT even when a writer sits earlier.

    Completion:
        Compare psrcVl lane by lane for all four sub-cases, pair each bypass
        against the seeded read value, and confirm non-adjacent D still
        bypasses lane 0 while lane 1 (no vlRen) keeps the read value.
    """
    # A: lane1 writes, lane2 reads.
    env = rename__env
    await _reset(env)
    read_a = await _seed_vl_mapping(env)
    attempt_a, _ = await _emit_until_accepted(
        env,
        {
            0: _dest_lane(env, 0, "int"),
            1: _vl_writer(env, 1),
            2: _vl_reader(env, 2),
        },
    )
    _assert_settled(attempt_a)
    obs_a = attempt_a.observation
    writer_a = _out(obs_a, 1, "pdestVl") & 0x1F
    psrc_a = _out(obs_a, 2, "psrcVl")
    assert _vlb_expected([1], 2) == 1
    assert psrc_a == writer_a, (
        "A lane2 psrcVl %#x != nearest earlier writer lane1 pdestVl %#x"
        % (psrc_a, writer_a)
    )
    assert psrc_a != read_a, (
        "A lane2 psrcVl %#x equalled the seeded read value %#x, so no bypass"
        % (psrc_a, read_a)
    )

    # B: no writer, lane2 reads.
    await _reset(env)
    read_b = await _seed_vl_mapping(env)
    attempt_b, _ = await _emit_until_accepted(
        env,
        {
            0: _dest_lane(env, 0, "int"),
            1: _dest_lane(env, 1, "int"),
            2: _vl_reader(env, 2),
        },
    )
    _assert_settled(attempt_b)
    psrc_b = _out(attempt_b.observation, 2, "psrcVl")
    assert _vlb_expected([], 2) is None
    assert psrc_b == read_b, (
        "B lane2 psrcVl %#x != VL read data %#x with no earlier writer"
        % (psrc_b, read_b)
    )

    # C: only lane0 reads.
    await _reset(env)
    read_c = await _seed_vl_mapping(env)
    attempt_c, _ = await _emit_until_accepted(env, {0: _vl_reader(env, 0)})
    _assert_settled(attempt_c)
    psrc_c = _out(attempt_c.observation, 0, "psrcVl")
    assert _vlb_expected([], 0) is None
    assert psrc_c == read_c, (
        "C lane0 psrcVl %#x != VL read data %#x (slot 0 has no predecessor)"
        % (psrc_c, read_c)
    )

    # D: lane0 writes, lane1 stays quiet, lane2 reads (non-adjacent).
    await _reset(env)
    read_d = await _seed_vl_mapping(env)
    attempt_d, _ = await _emit_until_accepted(
        env,
        {
            0: _vl_writer(env, 0),
            1: _dest_lane(env, 1, "int"),
            2: _vl_reader(env, 2),
        },
    )
    _assert_settled(attempt_d)
    obs_d = attempt_d.observation
    writer_d = _out(obs_d, 0, "pdestVl") & 0x1F
    psrc_d = _out(obs_d, 2, "psrcVl")
    lane1_psrc_d = _out(obs_d, 1, "psrcVl")
    assert _vlb_expected([0], 2) == 0
    assert psrc_d == writer_d, (
        "D lane2 psrcVl %#x != non-adjacent earlier writer lane0 pdestVl %#x"
        % (psrc_d, writer_d)
    )
    assert psrc_d != read_d, (
        "D lane2 psrcVl %#x equalled the seeded read value %#x, so the "
        "non-adjacent writer was not bypassed" % (psrc_d, read_d)
    )
    assert lane1_psrc_d == read_d, (
        "D lane1 psrcVl %#x != read data %#x (no vlRen must not take the "
        "lane0 write)" % (lane1_psrc_d, read_d)
    )


def _diff_vl_rat_sample(env):
    """Read io_diff_vl_rat_0 as (value, x_mask) from the live bound output pin."""
    bundle = env.binding.outputs["diff_vl_rat"].sample()
    node = bundle["io_diff_vl_rat_0"]
    return int(getattr(node, "value", node)), int(getattr(node, "x_mask", 0))


@pytest.mark.diff
@pytest.mark.scenario("S-DIF-01")
async def test_diff_vl_rat_output_width_and_idle_stability(rename__env):
    """S-DIF-01: io_diff_vl_rat_0 is eight bits and stable on idle edges.

    Legal stimulus:
        After the fixture reset the body holds every ingress valid low and every
        commit/redirect/diff-commit input at its legal zero default, and only
        advances the clock.  No state-changing stimulus reaches the region that
        drives the differential RAT VL state.

    Independent expected / oracle:
        The independent port contract (appendix A of the requirement document,
        row IO-1744) declares this port as an 8-bit output.  Because the
        differential RAT protocol and the meaning of its state encoding are not
        published (OPEN-DIFF-01), this node makes no claim about which value is
        correct; the only independent obligations are the 8-bit width and that an
        idle, non-transitioning output stays constant and free of X.

    Observation limit:
        io_diff_vl_rat_0 is a registered top-level output that is not part of the
        out_uops bundle captured on every edge, so it is sampled directly from
        its bound output pin after each idle edge.  The check cannot and does not
        compare the state value against an independent encoding, nor the
        commit-robIdx-to-state transition; those stay deferred under
        OPEN-DIFF-01.

    Completion:
        Assert the declared width is 8, then sample the pin on at least ten
        consecutive idle edges and require a constant, X-free value; each idle
        edge must accept no transaction.
    """
    env = rename__env
    spec = env.binding.specs["io_diff_vl_rat_0"]
    assert spec.width == 8, (
        "declared io_diff_vl_rat_0 width %d != 8" % (spec.width,)
    )

    samples = []
    for _ in range(12):
        observation = await env.step()
        assert observation.accepted_lanes() == (), (
            "idle edge accepted a transaction: %r" % (observation.accepted_lanes(),)
        )
        samples.append(_diff_vl_rat_sample(env))

    for index, (value, x_mask) in enumerate(samples):
        assert x_mask == 0, (
            "idle edge %d sampled X on io_diff_vl_rat_0 (x_mask=0x%X)"
            % (index, x_mask)
        )

    observations = {value for value, _ in samples}
    assert len(observations) == 1, (
        "io_diff_vl_rat_0 changed across idle edges: %r" % (samples,)
    )
    assert 0 <= next(iter(observations)) <= 0xFF, (
        "io_diff_vl_rat_0 value %d does not fit in eight bits"
        % (next(iter(observations)),)
    )
