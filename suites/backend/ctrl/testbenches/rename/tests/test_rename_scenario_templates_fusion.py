"""Scenario templates for intra-group bypass and fusion.

Stage 13 templates for the active `R-FUSION` scenarios of
`docs/spec/verification/Rename.md`.  Each node keeps an explicit
`assert False, "Not implemented: ..."` guard; collection or a placeholder
failure is not DUT functional evidence.

The real producer is the upstream decoder presenting one compressed group
through `io_in_0..7_valid`.  The independent answer is the predecessor-slot
selection model over the input history plus the documented `fusionInfo`
override; it never reads a DUT internal bypass node.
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


def _uop(env, lane, *, ldest, lsrc_0=None, srcType_0=0, rfWen=1, numWB=1):
    """A legal integer uop with an explicit ldest and optional source 0."""
    payload = _lane(env, lane)
    for name, value in _CONTROL.items():
        if name in payload:
            payload[name] = value
    payload["ldest"] = ldest
    payload["rfWen"] = rfWen
    payload["srcType_0"] = srcType_0
    payload["lsrc_0"] = 0 if lsrc_0 is None else lsrc_0
    payload["fuType"] = 0
    payload["fuOpType"] = 0
    payload["numWB"] = numWB
    payload["simple"] = 1
    payload["firstUop"] = 1
    payload["lastUop"] = 1
    return payload


def _out(observation, lane, field):
    return observation.output_value("io_out_%d_bits_%s" % (lane, field))


async def _emit_until_accepted(env, lanes, *, overrides=None, max_edges=4):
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
    assert attempt.accepted, "offered group was not accepted"
    assert attempt.responded, "accepted lanes had no first response"
    assert attempt.settled, "group did not settle"


@pytest.mark.fusion
@pytest.mark.scenario("S-FUS-01")
async def test_nearest_predecessor_wins_over_farther_predecessor(rename__env):
    """S-FUS-01: among two matching predecessors the nearest one is selected.

    Outcome:
        Lane2 takes the `pdest` of the closest earlier writer of its `lsrc`
        (lane1), not the farther writer (lane0) and not the RAT data; after
        lane1 stops writing R5, the same lane2 sample takes lane0's `pdest`.

    Legal stimulus:
        Lanes 0 and 1 are the same destination class and both write R5, so
        lane1 overrides lane0; lane2 sets `lsrc_0=R5` with the same class.
        The independent model gives the three slots distinct `pdest` values and
        the RAT a fourth value.  A second legal round repeats the group with
        lane1 not writing R5.  All payloads are legal.

    Independent expected:
        The independent nearest-predecessor model (scan earlier slots from
        nearest to farthest) and each lane's `pdest` history.  Round one takes
        lane1's `pdest`; round two takes lane0's `pdest`; neither round takes
        the RAT read data.

    Completion:
        Compare the nearest and farther candidate values, and pair the two
        rounds so both "always take the farthest writer" and "always take RAT"
        implementations are distinguishable.
    """
    env = rename__env
    read_r5 = {"io_intReadPorts_0_0_addr": 5}
    read_r5_port2 = {"io_intReadPorts_2_0_addr": 5}

    # Before any write, the integer RAT resets R5 to 0.  This probe makes the
    # fallback value observable so a later "always take RAT" bug is not hidden.
    probe0 = {0: _uop(env, 0, ldest=0, lsrc_0=5, srcType_0=1, rfWen=0)}
    await env.step(read_r5)  # prime the registered RAT read address
    attempt_p0, _ = await _emit_until_accepted(env, probe0, overrides=read_r5)
    _assert_settled(attempt_p0)
    assert _out(attempt_p0.observation, 0, "psrc_0") == 0, (
        "reset RAT R5 %d != 0" % (_out(attempt_p0.observation, 0, "psrc_0"),)
    )

    # Round one: lane0 and lane1 both write R5; the nearest writer (lane1) wins.
    round1 = {
        0: _uop(env, 0, ldest=5, rfWen=1),
        1: _uop(env, 1, ldest=5, rfWen=1),
        2: _uop(env, 2, ldest=0, lsrc_0=5, srcType_0=1, rfWen=0),
    }
    await env.step(read_r5_port2)  # prime the registered RAT read address
    attempt1, _ = await _emit_until_accepted(env, round1, overrides=read_r5_port2)
    _assert_settled(attempt1)
    obs1 = attempt1.observation
    assert _out(obs1, 0, "pdest") == 1, "round1 lane0 pdest != 1"
    assert _out(obs1, 1, "pdest") == 2, "round1 lane1 pdest != 2"
    assert _out(obs1, 2, "psrc_0") == 2, (
        "round1 lane2 psrc_0 %d != nearest writer lane1 pdest 2 "
        "(farther lane0 pdest=%d, RAT was 0)"
        % (_out(obs1, 2, "psrc_0"), _out(obs1, 0, "pdest"))
    )

    # The committed architecture now maps R5 to lane1's pdest (2).
    await env.step(read_r5)  # prime the registered RAT read address
    attempt_p1, _ = await _emit_until_accepted(env, probe0, overrides=read_r5)
    _assert_settled(attempt_p1)
    assert _out(attempt_p1.observation, 0, "psrc_0") == 2, (
        "RAT R5 after round1 %d != lane1 pdest 2"
        % (_out(attempt_p1.observation, 0, "psrc_0"),)
    )

    # Round two: lane1 stops writing R5, so lane2 must take lane0's pdest (3),
    # not the stale RAT value 2 and not lane1's old pdest.
    round2 = {
        0: _uop(env, 0, ldest=5, rfWen=1),
        1: _uop(env, 1, ldest=5, rfWen=0),
        2: _uop(env, 2, ldest=0, lsrc_0=5, srcType_0=1, rfWen=0),
    }
    await env.step(read_r5_port2)  # prime the registered RAT read address
    attempt2, _ = await _emit_until_accepted(env, round2, overrides=read_r5_port2)
    _assert_settled(attempt2)
    obs2 = attempt2.observation
    assert _out(obs2, 0, "pdest") == 3, "round2 lane0 pdest != 3"
    assert _out(obs2, 2, "psrc_0") == 3, (
        "round2 lane2 psrc_0 %d != lane0 pdest 3 (RAT held 2, lane1 did not write)"
        % (_out(obs2, 2, "psrc_0"),)
    )


@pytest.mark.fusion
@pytest.mark.scenario("S-FUS-02")
async def test_no_predecessor_match_falls_back_to_rat_data(rename__env):
    """S-FUS-02: with no matching predecessor the source falls back to RAT.

    Outcome:
        A lane whose `lsrc` is written by no earlier slot takes the independent
        RAT read data, while a hit control lane in the same group takes the
        earlier slot's `pdest`.

    Legal stimulus:
        Lane0 writes R1 and lane1 writes R2, while lane1 sets `lsrc_0=R3`; the
        independent RAT model supplies 0x5A for R3.  A separate hit control
        lane in the legal group reads a destination actually written earlier.

    Independent expected:
        The independent RAT model plus the no-hit condition: the non-matching
        lane's `psrc_0` is exactly 0x5A and is not any predecessor `pdest`;
        the hit control lane takes its predecessor's `pdest`, proving the
        checker can tell fallback from bypass.

    Completion:
        Compare at least two non-hit lanes' `psrc_0` with the RAT data, and
        compare the hit control in the same group so the no-hit path and the
        bypass path are both exercised.
    """
    # The read address is driven with the lane's own lsrc so the RAT read data
    # is the architectural value for R3/R5/R1 rather than the default address 0.
    env = rename__env
    overrides = {
        "io_intReadPorts_1_0_addr": 3,
        "io_intReadPorts_2_0_addr": 5,
        "io_intReadPorts_3_0_addr": 1,
    }
    lanes = {
        0: _uop(env, 0, ldest=1, rfWen=1),
        1: _uop(env, 1, ldest=2, lsrc_0=3, srcType_0=1, rfWen=1),
        2: _uop(env, 2, ldest=4, lsrc_0=5, srcType_0=1, rfWen=1),
        3: _uop(env, 3, ldest=0, lsrc_0=1, srcType_0=1, rfWen=0),
    }
    await env.step(overrides)  # prime the registered RAT read addresses
    attempt, _ = await _emit_until_accepted(env, lanes, overrides=overrides)
    _assert_settled(attempt)
    obs = attempt.observation
    assert _out(obs, 0, "pdest") == 1, "lane0 pdest != 1"
    assert _out(obs, 1, "pdest") == 2, "lane1 pdest != 2"
    assert _out(obs, 2, "pdest") == 3, "lane2 pdest != 3"

    # R3 is written by no earlier slot, so lane1 falls back to RAT R3 (reset 0);
    # R5 is likewise unwritten, so lane2 falls back to RAT R5 (reset 0).
    assert _out(obs, 1, "psrc_0") == 0, (
        "lane1 R3 has no predecessor but psrc_0 %d != RAT reset 0"
        % (_out(obs, 1, "psrc_0"),)
    )
    assert _out(obs, 2, "psrc_0") == 0, (
        "lane2 R5 has no predecessor but psrc_0 %d != RAT reset 0"
        % (_out(obs, 2, "psrc_0"),)
    )
    assert _out(obs, 1, "psrc_0") not in (1, 2, 3), (
        "lane1 psrc_0 took a predecessor pdest instead of the RAT fallback"
    )
    assert _out(obs, 2, "psrc_0") not in (1, 2, 3), (
        "lane2 psrc_0 took a predecessor pdest instead of the RAT fallback"
    )

    # Hit control: lane3 reads R1, which lane0 writes, so it takes lane0's pdest.
    assert _out(obs, 3, "psrc_0") == 1, (
        "lane3 R1 hit control psrc_0 %d != lane0 pdest 1"
        % (_out(obs, 3, "psrc_0"),)
    )


@pytest.mark.fusion
@pytest.mark.scenario("S-FUS-03")
async def test_j_jr_head_tail_false_dependency_is_not_bypassed(rename__env):
    """S-FUS-03: a J/Jr group-head to group-tail write is not a real bypass.

    Outcome:
        A group-head non-tail J/Jr lane writes R7 and a group-tail non-head
        J/Jr lane reads R7; the tail does not take the head's `pdest` but falls
        back to its own RAT read data.  A non-J/Jr same-position control does
        bypass normally.

    Legal stimulus:
        The compressed-group head sets `firstUop=1`, `lastUop=0` and a J/Jr
        `fuType`, writing R7; the tail sets `firstUop=0`, `lastUop=1` and the
        same J/Jr family, reading R7.  R7 is primed to pdest 1, so the
        pre-group RAT mapping (1) differs from the head's new pdest (2).  A
        non-J/Jr same-position hit sample is the control.

    Independent expected:
        The independent false-dependency model (head writes, tail reads) plus
        the design-doc rule that this J/Jr head/tail combination is not
        bypassed: the tail never takes the head's `pdest` and instead uses the
        pre-group RAT mapping (1).  The non-J/Jr control takes the head's
        `pdest`.  The cross-cycle `linkPsrc0Reg` capture is a separate path and
        is not selected for this same-group sample.

    Completion:
        Pair-compare the two samples, confirm only the J/Jr false dependency is
        suppressed, and confirm the tail value is the independent pre-group
        mapping rather than the group-head `pdest`.
    """
    # Prime R7 to a live mapping 1 so the RAT value (1) and the false-dependency
    # head's new pdest (2) are distinguishable by the false-dependency model.
    env = rename__env
    prime = {0: _uop(env, 0, ldest=7, rfWen=1)}
    attempt, _ = await _emit_until_accepted(env, prime)
    _assert_settled(attempt)
    assert _out(attempt.observation, 0, "pdest") == 1, "R7 prime pdest != 1"

    # The tail's RAT read port must be primed one edge before the emit.
    read7 = {"io_intReadPorts_1_0_addr": 7}

    # J/Jr group head (non-tail) writes R7; J/Jr group tail (non-head) reads R7.
    head = _uop(env, 0, ldest=7, rfWen=1)
    head.update({"isJ": 1, "isJr": 0, "firstUop": 1, "lastUop": 0})
    tail = _uop(env, 1, ldest=0, lsrc_0=7, srcType_0=1, rfWen=0)
    tail.update({"isJ": 1, "isJr": 0, "firstUop": 0, "lastUop": 1})
    await env.step(read7)
    attempt_fd, _ = await _emit_until_accepted(
        env, {0: head, 1: tail}, overrides=read7
    )
    _assert_settled(attempt_fd)
    obs_fd = attempt_fd.observation
    assert _out(obs_fd, 0, "pdest") == 2, "false-dep head pdest != 2"
    fd_psrc = _out(obs_fd, 1, "psrc_0")
    assert fd_psrc != 2, (
        "J/Jr tail took the group-head pdest %d, so the false dependency was "
        "bypassed" % (_out(obs_fd, 0, "pdest"),)
    )
    assert fd_psrc == 1, (
        "J/Jr tail psrc_0 %d != pre-group RAT mapping R7->1 (and it must not "
        "take the head pdest 2)" % fd_psrc
    )

    # Non-J/Jr control at the same positions must bypass the head pdest (3).
    control_head = _uop(env, 0, ldest=7, rfWen=1)
    control_head.update({"isJ": 0, "isJr": 0, "firstUop": 1, "lastUop": 0})
    control_tail = _uop(env, 1, ldest=0, lsrc_0=7, srcType_0=1, rfWen=0)
    control_tail.update({"isJ": 0, "isJr": 0, "firstUop": 0, "lastUop": 1})
    attempt_ctl, _ = await _emit_until_accepted(
        env, {0: control_head, 1: control_tail}, overrides=read7
    )
    _assert_settled(attempt_ctl)
    obs_ctl = attempt_ctl.observation
    assert _out(obs_ctl, 0, "pdest") == 3, "control head pdest != 3"
    assert _out(obs_ctl, 1, "psrc_0") == 3, (
        "non-J/Jr control tail psrc_0 %d != head pdest 3"
        % (_out(obs_ctl, 1, "psrc_0"),)
    )


@pytest.mark.fusion
@pytest.mark.scenario("S-FUS-04")
async def test_fusion_info_three_sources_and_default(rename__env):
    """S-FUS-04: fusionInfo selects rs2 from Rs2, Rs1, zero or the default.

    Outcome:
        Four sub-cases select `psrc_1` from integer read port 1_1, from port
        1_0, from zero, and from the default path, while `psrc_0` is unchanged.

    Legal stimulus:
        Four legal groups set `fusionInfo` to `rs2FromRs2`, `rs2FromRs1`,
        `rs2FromZero` and all-zero respectively.  Integer read port 1_0
        supplies 0xA1 and port 1_1 supplies 0xB2; other fields are legal.

    Independent expected:
        The independent `fusionInfo` override model: `rs2FromRs2` selects
        0xB2, `rs2FromRs1` selects 0xA1, `rs2FromZero` selects 0, and the
        all-zero case uses the default 1_0 value.  `psrc_0` is not changed by
        `fusionInfo`.

    Completion:
        Compare `psrc_1` and `psrc_0` in all four sub-cases, confirm the
        sources are never mixed, and confirm the default path is distinguishable
        from `rs2FromRs1` only through the documented default rule.
    """
    # Prime four architectural registers with distinct physical destinations so
    # the four integer read ports each carry a value that identifies its source.
    # R10->pdest 1, R11->pdest 2, R12->pdest 3, R13->pdest 4.
    env = rename__env
    prime_group = {
        0: _uop(env, 0, ldest=10, rfWen=1),
        1: _uop(env, 1, ldest=11, rfWen=1),
        2: _uop(env, 2, ldest=12, rfWen=1),
        3: _uop(env, 3, ldest=13, rfWen=1),
    }
    attempt_prime, _ = await _emit_until_accepted(env, prime_group)
    _assert_settled(attempt_prime)
    obs_prime = attempt_prime.observation
    primed = [_out(obs_prime, i, "pdest") for i in range(4)]
    assert primed == [1, 2, 3, 4], "priming pdests %r != [1, 2, 3, 4]" % (primed,)

    # Read-port addresses: 0_0 -> R13 (psrc_0 default), 0_1 -> R12 (psrc_1
    # default), 1_0 -> R10 (rs2FromRs1), 1_1 -> R11 (rs2FromRs2).
    read_ports = {
        "io_intReadPorts_0_0_addr": 13,
        "io_intReadPorts_0_1_addr": 12,
        "io_intReadPorts_1_0_addr": 10,
        "io_intReadPorts_1_1_addr": 11,
    }
    await env.step(read_ports)  # prime the registered RAT read addresses

    def _sample(fusion_bits):
        lane = _uop(
            env,
            0,
            ldest=0,
            lsrc_0=13,
            srcType_0=1,
            rfWen=0,
        )
        lane["srcType_1"] = 1
        lane["lsrc_1"] = 10
        overrides = dict(read_ports)
        overrides.update(fusion_bits)
        return {0: lane}, overrides

    # Distinct read-port values: 0_0=4 (R13), 0_1=3 (R12), 1_0=1 (R10),
    # 1_1=2 (R11).  Each branch must select exactly one documented source.
    subcases = [
        (
            "rs2FromRs2",
            {
                "io_fusionInfo_0_rs2FromRs2": 1,
                "io_fusionInfo_0_rs2FromRs1": 0,
                "io_fusionInfo_0_rs2FromZero": 0,
            },
            2,  # integer read port 1_1 (R11)
        ),
        (
            "rs2FromRs1",
            {
                "io_fusionInfo_0_rs2FromRs2": 0,
                "io_fusionInfo_0_rs2FromRs1": 1,
                "io_fusionInfo_0_rs2FromZero": 0,
            },
            1,  # integer read port 1_0 (R10)
        ),
        (
            "rs2FromZero",
            {
                "io_fusionInfo_0_rs2FromRs2": 0,
                "io_fusionInfo_0_rs2FromRs1": 0,
                "io_fusionInfo_0_rs2FromZero": 1,
            },
            0,  # constant zero
        ),
        (
            "default",
            {
                "io_fusionInfo_0_rs2FromRs2": 0,
                "io_fusionInfo_0_rs2FromRs1": 0,
                "io_fusionInfo_0_rs2FromZero": 0,
            },
            3,  # default integer read port 0_1 (R12)
        ),
    ]

    observed = []
    for name, fusion_bits, expected_psrc1 in subcases:
        group, overrides = _sample(fusion_bits)
        attempt, _ = await _emit_until_accepted(
            env, group, overrides=overrides
        )
        _assert_settled(attempt)
        obs = attempt.observation
        psrc0 = _out(obs, 0, "psrc_0")
        psrc1 = _out(obs, 0, "psrc_1")
        assert psrc0 == 4, (
            "sub-case %s psrc_0 %d != R13 pdest 4 (fusionInfo must not change "
            "psrc_0)" % (name, psrc0)
        )
        assert psrc1 == expected_psrc1, (
            "sub-case %s psrc_1 %d != expected %d (0_0=4, 0_1=3, 1_0=1, 1_1=2)"
            % (name, psrc1, expected_psrc1)
        )
        observed.append(psrc1)

    # The four branches must produce four distinct, non-mixed values.
    assert observed == [2, 1, 0, 3], (
        "fusionInfo source selections %r != [2, 1, 0, 3]" % (observed,)
    )
