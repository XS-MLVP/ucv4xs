"""Scenario implementations for ROB index generation.

Implemented against the real DUTRename through the request()/emit() API for
the active R-ROBIDX scenarios.  The independent answer is a head-pointer model
whose register keeps an 8-bit folded value plus a flag:

* the exported robIdx value is the head register folded at 0xA0: a register
  value >= 0xA0 exports (value - 0xA0) and toggles the flag, exactly as
  Rename.sv:2501-2505 computes reverseFlag; the register therefore never leaves
  0x00..0x9F after a group advance, so the visible value wraps 0x9F -> 0x00 with
  a flag toggle (not 0xFF -> 0x00);
* redirect loads the head register: isFormer & level takes robIdx_value, the
  non-former path takes robIdx_value + 1; both apply the same 0xA0 fold to the
  loaded value;
* one accepted entry tail advances the register by one; an idle window does not.

The internal head register is not exported, so it is only observed through the
robIdx of later groups; that is exactly what each node compares.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.transaction import LANES


#: The fold point observed in Rename.sv:2501-2505.  A head register value at or
#: above it exports value-0xA0 and flips the flag.
_FOLD_BASE = 0xA0


def _fold(raw, flag):
    """Independent head-pointer fold: map a 9-bit raw pointer to (value, flag)."""
    raw &= 0x1FF
    if raw >= _FOLD_BASE:
        return (raw - _FOLD_BASE) & 0xFF, (flag & 1) ^ 1
    return raw & 0xFF, flag & 1


class _HeadModel:
    """Independent 0xA0-folded head pointer model (value register + flag)."""

    def __init__(self, value=0, flag=0):
        self.value = value & 0xFF
        self.flag = flag & 1

    def out(self):
        """The (robIdx_value, robIdx_flag) a group at this pointer exports."""
        return _fold(self.value, self.flag)

    def advance(self, tails):
        """Advance by the number of accepted entry tails (one per entry)."""
        self.value, self.flag = _fold(self.value + tails, self.flag)

    def load_redirect(self, value, flag, is_former, level):
        """Apply the documented redirect load rule to the head register."""
        if is_former and level:
            self.value = value & 0xFF
            self.flag = flag & 1
        else:
            self.value, self.flag = _fold((value & 0xFF) + 1, flag)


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
    """A legal writing uop; simple/first/last/fuType select its entry shape."""
    payload = env.ingress.blank(lane)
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
    """A compressible simple uop: a contiguous run merges into one entry."""
    return _uop(env, lane, simple=1, first=1, last=1, fuType=0)


def _raw(env, lane):
    """A non-compressible single-slot uop: fuType[5] forces its own entry."""
    return _uop(env, lane, simple=0, first=1, last=1, fuType=0x20)


def _out(observation, lane, field):
    return observation.output_value("io_out_%d_bits_%s" % (lane, field))


def _rob(observation, lane):
    return (
        _out(observation, lane, "robIdx_value"),
        _out(observation, lane, "robIdx_flag"),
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


async def _reset(env):
    """Four asserted reset edges plus one deassert edge, matching the fixture."""
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


def _redirect(value, flag=0, is_former=1, level=1):
    """The top-level redirect override mapping for one load or cancel edge."""
    return {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": level,
        "io_redirect_bits_robIdx_flag": flag,
        "io_redirect_bits_robIdx_value": value,
        "io_redirect_bits_robIdx_isFormer": is_former,
    }


async def _accept_group(env, lanes, model, *, overrides=None, max_edges=4,
                        multi=False):
    """Emit a group, assert it settles, and compare every lane to the model.

    A simple run merges into a single entry, so every lane of the group exports
    the same head robIdx.  A raw run of N single-slot uops produces N entries,
    each at its own consecutive pointer, so `multi=True` compares lane i with
    the pointer advanced by i from the same head model.
    """
    attempt, _ = await _emit_until_accepted(
        env, lanes, overrides=overrides, max_edges=max_edges
    )
    _assert_settled(attempt)
    ordered = sorted(lanes)
    for slot, lane in enumerate(ordered):
        expected = (
            _fold(model.value + slot, model.flag) if multi else model.out()
        )
        assert _rob(attempt.observation, lane) == expected, (
            "lane %d slot %d robIdx %r != independent model %r"
            % (lane, slot, _rob(attempt.observation, lane), expected)
        )
    return attempt


async def _idle(env, edges=2):
    """Idle edges that must not accept anything or advance the head pointer."""
    for _ in range(edges):
        observation = await env.step()
        assert observation.accepted_lanes() == (), (
            "idle edge accepted a transaction: %r" % (observation.accepted_lanes(),)
        )


@pytest.mark.rob
@pytest.mark.scenario("S-ROB-01")
async def test_group_increment_idle_hold_and_eight_bit_wrap(rename__env):
    """S-ROB-01: consecutive groups increment, an idle window holds, and value wraps.

    Outcome:
        Three accepted groups of 3, 5 and 1 slots produce tail `robIdx.value`
        0x9F, 0x00 and 0x01; the third group crosses the 0xA0 fold, so the value
        wraps 0x9F -> 0x00 while the flag toggles, and it does not wrap at 0xFF.
        The idle window between groups does not advance the head and each group
        head continues from the previous tail.

    Legal stimulus:
        Before the sequence, `io_redirect_valid` with `robIdx_isFormer=0`,
        `level=1`, `robIdx_value=0x9E` preloads the head register to 0x9F.
        After reset release the producer is accepted with 3-slot, 5-slot and
        1-slot legal simple groups (each merging to exactly one entry), with two
        idle edges (`io_in_*_valid=0`, no redirect) between groups.

    Independent expected:
        The independent 0xA0-folded value plus flag pointer model and the
        redirect load rule (non-former loads value+1).  The three entry tails
        export 0x9F/flag0, 0x00/flag1 and 0x01/flag1 in order; group heads reuse
        the previous tail, the idle window does not increment, and the flag
        follows the model.

    Completion:
        Record each group head and tail `robIdx` and compare against the model;
        confirm the idle window has no increment, the third group wraps at the
        0xA0 fold (not at 0xFF), and no increment is missing.
    """
    env = rename__env
    model = _HeadModel(0, 0)
    await _redirect_step(env, model, value=0x9E, flag=0, is_former=0)
    assert model.out() == (0x9F, 0), "preload model %r != expected (0x9F, 0)" % (
        model.out(),
    )

    seen = []
    for count in (3, 5, 1):
        lanes = {lane: _simple(env, lane) for lane in range(count)}
        attempt = await _accept_group(env, lanes, model)
        seen.append(_rob(attempt.observation, 0))
        model.advance(1)
        await _idle(env, 2)

    # The three exported group values are the documented 0xA0 fold sequence:
    # the third group wraps 0x9F -> 0x00 at the fold and then continues to 0x01;
    # it does not wrap at 0xFF.
    assert seen == [(0x9F, 0), (0x00, 1), (0x01, 1)], (
        "observed group head sequence %r != [(0x9F, 0), (0x00, 1), (0x01, 1)]"
        % (seen,)
    )


async def _redirect_step(env, model, *, value, flag=0, is_former=1, level=1):
    """Apply one redirect edge and update the independent head model."""
    await env.step(_redirect(value, flag, is_former, level))
    model.load_redirect(value, flag, is_former, level)


@pytest.mark.rob
@pytest.mark.scenario("S-ROB-02")
async def test_reverseflag_toggles_flag_without_changing_value(rename__env):
    """S-ROB-02: the 0xA0 fold toggles the flag while value keeps advancing.

    Outcome:
        When accepting one entry moves the head register to 0x9F the next group
        exports value 0x9F with an unchanged flag; when it moves the register to
        0xA0 the fold exports value 0x00 with the flag toggled.  The value
        continues by group in both sub-cases.

    Legal stimulus:
        reverseFlag is an internal fold bit, not a top-level input, so the two
        sub-cases are built from two legal preloads that land just below and just
        on the fold point: A preloads the head to 0x9E (non-former redirect
        value 0x9D) and accepts one entry (head -> 0x9F); B preloads the head to
        0x9F (non-former redirect value 0x9E) and accepts one entry (head ->
        0xA0).  Each then accepts one more identical one-entry group.  Neither
        sub-case applies a redirect during the two compared groups.

    Independent expected:
        The independent flag model (0xA0-fold reverseFlag XOR current flag) and
        the independent value model.  A's second group is (0x9F, flag 0); B's
        second group is (0x00, flag 1).  Only B flips the flag, and its value is
        the folded continuation of 0xA0, not a reset.

    Completion:
        Pair-compare the two sub-cases' flag and value, and confirm only the
        crossing sample flips the flag and neither group loses an increment.
    """
    # Sub-case A: head 0x9E -> accept -> 0x9F -> next group 0x9F, flag 0.
    env = rename__env
    await _reset(env)
    model_a = _HeadModel(0, 0)
    await _redirect_step(env, model_a, value=0x9D, is_former=0)
    assert _out_group(await _accept_group(env, {0: _simple(env, 0)}, model_a), 0) == (
        0x9E,
        0,
    )
    model_a.advance(1)
    group_a = await _accept_group(env, {0: _simple(env, 0)}, model_a)
    a_value, a_flag = _rob(group_a.observation, 0)
    assert (a_value, a_flag) == (0x9F, 0), "sub-case A next group %r != (0x9F, 0)" % (
        (a_value, a_flag),
    )

    # Sub-case B: head 0x9F -> accept -> 0xA0 folds to 0x00 -> next group 0x00, flag 1.
    await _reset(env)
    model_b = _HeadModel(0, 0)
    await _redirect_step(env, model_b, value=0x9E, is_former=0)
    assert _out_group(await _accept_group(env, {0: _simple(env, 0)}, model_b), 0) == (
        0x9F,
        0,
    )
    model_b.advance(1)
    group_b = await _accept_group(env, {0: _simple(env, 0)}, model_b)
    b_value, b_flag = _rob(group_b.observation, 0)
    assert (b_value, b_flag) == (0x00, 1), "sub-case B next group %r != (0x00, 1)" % (
        (b_value, b_flag),
    )

    # Pair comparison: same value-continuation, only B flips the flag.
    assert (a_value - b_value) % 0x100 == 0x9F, (
        "value continuation gap A=%#x B=%#x" % (a_value, b_value)
    )
    assert a_flag == 0 and b_flag == 1, (
        "only the fold-crossing sample may flip the flag: A=%d B=%d"
        % (a_flag, b_flag)
    )


def _out_group(attempt, lane):
    return _rob(attempt.observation, lane)


@pytest.mark.rob
@pytest.mark.scenario("S-ROB-03")
async def test_redirect_loads_value_or_value_plus_one_by_isformer(rename__env):
    """S-ROB-03: redirect loads value for a former target and value+1 otherwise.

    Outcome:
        A redirect with `robIdx_isFormer=1` and `robIdx_value=0x40` makes the
        next group start at 0x40; the same redirect with `isFormer=0` makes it
        start at 0x41.  The redirect edge replaces the in-flight pointer and does
        not additionally increment from the cancelled group.

    Legal stimulus:
        Sub-cases A and B both first accept one legal two-entry group (two raw
        uops) to establish in-flight history.  A then applies
        `io_redirect_valid` with `robIdx_isFormer=1`, `level=1`,
        `robIdx_value=0x40`; B applies `isFormer=0`, `level=1`,
        `robIdx_value=0x40`.  Each then accepts one legal two-entry group.

    Independent expected:
        The independent redirect-load model (former takes `value`, non-former
        takes `value+1`) and the 0xA0 fold.  A gives the next group 0x40/0x41
        and B gives 0x41/0x42; the cancelled in-flight pointer contributes no
        extra increment.

    Completion:
        Pair-compare the next group's value and flag in both sub-cases, and
        confirm the redirect edge replaced the pointer rather than adding to it.
    """
    # Sub-case A: former redirect -> next 2-entry group 0x40, 0x41.
    env = rename__env
    await _reset(env)
    model_a = _HeadModel(0, 0)
    await _accept_group(env, {0: _raw(env, 0), 1: _raw(env, 1)}, model_a,
                        multi=True)
    model_a.advance(2)  # in-flight group, head 0 -> 2
    await _redirect_step(env, model_a, value=0x40, flag=0, is_former=1, level=1)
    group_a = await _accept_group(
        env, {0: _raw(env, 0), 1: _raw(env, 1)}, model_a, multi=True
    )
    values_a = [_out(group_a.observation, lane, "robIdx_value") for lane in (0, 1)]
    flags_a = [_out(group_a.observation, lane, "robIdx_flag") for lane in (0, 1)]
    assert values_a == [0x40, 0x41], "former redirect group values %r" % (values_a,)
    assert flags_a == [0, 0], "former redirect group flags %r" % (flags_a,)

    # Sub-case B: non-former redirect -> next 2-entry group 0x41, 0x42.
    await _reset(env)
    model_b = _HeadModel(0, 0)
    await _accept_group(env, {0: _raw(env, 0), 1: _raw(env, 1)}, model_b,
                        multi=True)
    model_b.advance(2)
    await _redirect_step(env, model_b, value=0x40, flag=0, is_former=0, level=1)
    group_b = await _accept_group(
        env, {0: _raw(env, 0), 1: _raw(env, 1)}, model_b, multi=True
    )
    values_b = [_out(group_b.observation, lane, "robIdx_value") for lane in (0, 1)]
    flags_b = [_out(group_b.observation, lane, "robIdx_flag") for lane in (0, 1)]
    assert values_b == [0x41, 0x42], "non-former redirect group values %r" % (
        values_b,
    )
    assert flags_b == [0, 0], "non-former redirect group flags %r" % (flags_b,)
    assert values_b[0] == (values_a[0] + 1) & 0xFF, "isFormer load offset differs"


@pytest.mark.rob
@pytest.mark.scenario("S-ROB-04")
async def test_redirect_wins_over_accept_in_the_same_edge(rename__env):
    """S-ROB-04: a same-edge redirect takes priority over an acceptable group.

    Outcome:
        When a legal acceptable group and a `level=1` redirect are valid in
        the same edge, the redirect wins: the cancelled group does not advance
        the head, the next group starts at `value+1`, and the produced egress
        payload in that edge is not rewritten.

    Legal stimulus:
        After one accepted two-entry group (head -> 2), one edge has an
        acceptable legal two-entry group (canOut true) together with
        `io_redirect_valid`, `level=1`, `robIdx_value=0x27`, `isFormer=0`.
        The upstream deasserts both on the next edge and then accepts one more
        two-entry group.

    Independent expected:
        The independent priority model (redirect above canOut) and the load
        rule.  The same-edge group still exports its old-head robIdx 2 and 3
        with valid=1; the next group exports 0x28 and 0x29, and the redirect
        edge performed only a load.

    Completion:
        Compare the same-edge group's robIdx with the old head (not a rewritten
        value), confirm only a load and no increment occurred, and confirm the
        post-redirect first group starts at value+1.
    """
    env = rename__env
    await _reset(env)
    model = _HeadModel(0, 0)
    await _accept_group(env, {0: _raw(env, 0), 1: _raw(env, 1)}, model,
                        multi=True)
    model.advance(2)

    # Same edge: an acceptable group and a level-1 non-former redirect.
    redirect = _redirect(0x27, 0, is_former=0, level=1)
    attempt, _ = await _emit_until_accepted(
        env, {0: _raw(env, 0), 1: _raw(env, 1)}, overrides=redirect
    )
    _assert_settled(attempt)
    observation = attempt.observation
    for lane in (0, 1):
        assert observation.output_value("io_out_%d_valid" % lane) == 1, (
            "same-edge redirect masked egress valid on lane %d" % lane
        )
    same_values = [_out(observation, lane, "robIdx_value") for lane in (0, 1)]
    assert same_values == [2, 3], (
        "same-edge group robIdx %r was rewritten by the redirect" % (same_values,)
    )
    # The redirect load wins over the group advance.
    model.load_redirect(0x27, 0, is_former=0, level=1)
    assert model.out() == (0x28, 0)

    # Next group starts from the loaded value+1.
    group_next = await _accept_group(
        env, {0: _raw(env, 0), 1: _raw(env, 1)}, model, multi=True
    )
    next_values = [_out(group_next.observation, lane, "robIdx_value") for lane in (0, 1)]
    assert next_values == [0x28, 0x29], "post-redirect group values %r" % (
        next_values,
    )
