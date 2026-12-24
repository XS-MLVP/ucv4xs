"""Scenario implementations for RAT read and source selection.

Implemented against the real DUTRename through the request()/emit() API for the
active R-RAT scenarios.  The RAT read data is internal: only the registered read
address (io_*ReadPorts_<lane>_<port>_addr) and the selected egress psrc_* fields
are exported.  Each node therefore seeds a real architectural mapping by
allocating a destination to a chosen lsrc register, registers the read address
for one edge, and computes the expected psrc from the independent
"srcType selects the class read data, unselected classes contribute zero" model.

psrc_0/psrc_1 take the integer/floating/vector read data of their own operand
index according to srcType_0/srcType_1; psrc_2 only reaches the floating/vector
ports because the integer table has no third read port.  The J/Jr cross-cycle
link register and the fuType=0x40/selImm 3 or 0xE immediate correction are two
documented overrides on psrc_0.
"""

import pytest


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


#: Zero-valued control of a legal, non-exceptional uop.  A node turns on only
#: the fields it means to exercise.
_CONTROL = {
    "rfWen": 0,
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


def _uop(env, lane, **fields):
    """A legal uop; callers override the read/destination fields they need."""
    payload = _lane(env, lane)
    for name, value in _CONTROL.items():
        if name in payload:
            payload[name] = value
    payload["ldest"] = 0
    payload["fuType"] = 0
    payload["fuOpType"] = 0
    payload["numWB"] = 1
    payload["simple"] = 1
    payload["firstUop"] = 1
    payload["lastUop"] = 1
    for name, value in fields.items():
        payload[name] = int(value)
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & _mask(spec.width)
    return payload


_WEN = {"int": "rfWen", "fp": "fpWen", "vec": "vecWen", "vl": "vlWen"}


def _dest(env, lane, kind, ldest):
    """A lane that writes exactly one destination class to arch register ldest."""
    payload = _uop(env, lane, ldest=ldest)
    payload[_WEN[kind]] = 1
    for name in ("lsrc_0", "lsrc_1", "lsrc_2"):
        if name in payload:
            payload[name] = 0x3F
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


async def _seed(env, kind, ldest):
    """Allocate one identity of class kind to arch register ldest; return it.

    The physical identity is the exported pdest (pdestVl for the VL table); the
    RAT is written on the same accepted edge, so a later read of ldest returns
    exactly this value.  This is the independent "arch register maps to the
    identity just allocated to it" model, not a DUT internal read.
    """
    attempt, _ = await _emit_until_accepted(env, {0: _dest(env, 0, kind, ldest)})
    _assert_settled(attempt)
    field = "pdestVl" if kind == "vl" else "pdest"
    return _out(attempt.observation, 0, field)


def _all_reads(arch):
    """Register every integer/floating/vector read address of every lane."""
    overrides = {}
    for lane in range(8):
        for port in (0, 1):
            overrides["io_intReadPorts_%d_%d_addr" % (lane, port)] = arch
        for port in (0, 1, 2):
            overrides["io_fpReadPorts_%d_%d_addr" % (lane, port)] = arch
            overrides["io_vecReadPorts_%d_%d_addr" % (lane, port)] = arch
    return overrides


def _class_sum(src, integer, floating, vector):
    """OR of the class read data selected by srcType bits 0/1/2."""
    value = 0
    if src & 1:
        value |= integer
    if src & 2:
        value |= floating
    if src & 4:
        value |= vector
    return value & 0xFF


def _fp_vec_sum(src, floating, vector):
    """psrc_2 has no integer read port, so bit 0 of srcType_2 is ignored."""
    value = 0
    if src & 2:
        value |= floating
    if src & 4:
        value |= vector
    return value & 0xFF


@pytest.mark.rat
@pytest.mark.scenario("S-RAT-01")
async def test_srctype_class_selection_and_unselected_zero(rename__env):
    """S-RAT-01: three srcType classes select their own data; others are zero.

    Outcome:
        A lane with exactly one `srcType` bit takes that class's read data into
        `psrc_0`, unselected class contributions are zero, `psrc_2` is nonzero
        only for floating-point/vector lanes, and an all-zero `srcType` lane
        has all `psrc` values zero.

    Legal stimulus:
        One legal eight-lane group assigns `srcType[0]`, `srcType[1]` and
        `srcType[2]` as single bits on separate lanes, repeats each class, and
        includes an all-zero `srcType` lane.  Every `lsrc` is legal; the
        independent RAT model supplies distinct integer, floating-point and
        vector read data at the matching
        `io_intReadPorts_*`/`io_fpReadPorts_*`/`io_vecReadPorts_*`
        addresses.  The distinct physical identities are produced by allocating
        one destination of each class to arch register 20, and all read ports
        are registered to that same address for one edge before the group.

    Independent expected:
        The independent RAT model keyed by read address plus the documented
        `srcType` bit selection.  A single-bit lane's `psrc_0` equals the
        selected class data and the other class contributions are 0; an integer
        lane keeps `psrc_2=0`; an all-zero `srcType` lane drives all three
        `psrc` values to 0; `psrcVl` follows the independent VL read model
        (the single VL mapping allocated just before the group, low five bits).

    Completion:
        At least one lane per `srcType` class, compare `psrc_0`, `psrc_1`,
        `psrc_2` and `psrcVl` lane by lane, and confirm the unselected values
        are exactly zero rather than stale data.
    """
    env = rename__env
    await _reset(env)
    int_phys = await _seed(env, "int", 20)
    fp_phys = await _seed(env, "fp", 20)
    vec_phys = await _seed(env, "vec", 20)
    vl_phys = await _seed(env, "vl", 20)
    assert int_phys != 0, "seeded integer identity is zero"
    assert fp_phys != 0, "seeded floating identity is zero"
    assert vec_phys != 0, "seeded vector identity is zero"
    assert len({int_phys, fp_phys, vec_phys}) == 3, (
        "the three class read data are not distinct: int=%d fp=%d vec=%d"
        % (int_phys, fp_phys, vec_phys)
    )

    reads = _all_reads(20)
    await env.step(reads)

    srcs = (1, 2, 4, 0, 3, 5, 6, 7)
    lanes = {}
    for lane, src in enumerate(srcs):
        lanes[lane] = _uop(
            env,
            lane,
            ldest=lane + 1,
            rfWen=1,
            srcType_0=src,
            srcType_1=src,
            srcType_2=src,
            lsrc_0=20,
            lsrc_1=20,
        )
    attempt, _ = await _emit_until_accepted(env, lanes, overrides=reads)
    _assert_settled(attempt)
    observation = attempt.observation

    for lane, src in enumerate(srcs):
        assert observation.output_value("io_out_%d_valid" % lane) == 1
        expected0 = _class_sum(src, int_phys, fp_phys, vec_phys)
        expected2 = _fp_vec_sum(src, fp_phys, vec_phys)
        actual0 = _out(observation, lane, "psrc_0")
        actual1 = _out(observation, lane, "psrc_1")
        actual2 = _out(observation, lane, "psrc_2")
        assert actual0 == expected0, (
            "lane %d srcType=%#x psrc_0 %#x != independent class OR %#x"
            % (lane, src, actual0, expected0)
        )
        assert actual1 == expected0, (
            "lane %d srcType=%#x psrc_1 %#x != independent class OR %#x"
            % (lane, src, actual1, expected0)
        )
        assert actual2 == expected2, (
            "lane %d srcType=%#x psrc_2 %#x != fp/vec-only OR %#x"
            % (lane, src, actual2, expected2)
        )
        assert _out(observation, lane, "psrcVl") == (vl_phys & 0x1F), (
            "lane %d psrcVl %#x != seeded VL identity %#x"
            % (lane, _out(observation, lane, "psrcVl"), vl_phys & 0x1F)
        )

    # Unselected classes must be exactly zero: the all-zero lane proves no
    # stale or OR-ed value leaks in.
    assert _out(observation, 3, "psrc_0") == 0
    assert _out(observation, 3, "psrc_2") == 0


@pytest.mark.rat
@pytest.mark.scenario("S-RAT-02")
async def test_j_jr_tail_uses_link_psrc_and_head_is_not_chained(rename__env):
    """S-RAT-02: a J/Jr tail takes linkPsrc0Reg while the head keeps RAT data.

    Outcome:
        The link register is captured from lane 7 when it is a J/Jr uop that is
        `firstUop=1`, `lastUop=0`, and the next group's lane 0 J/Jr tail
        (`firstUop=0`, `lastUop=1`) takes that captured value for `psrc_0`.
        The J/Jr head keeps its own RAT read data instead of the link value.

    Legal stimulus:
        Producer: lanes 0..6 are ordinary integer writers and lane 7 is a
        cross-group J/Jr head with `firstUop=1`, `lastUop=0` reading arch
        register 20; the accepted edge loads `linkPsrc0Reg` from lane 7.  The
        next group contains only the lane 0 J/Jr tail with `lastUop=1`,
        `firstUop=0`, `srcType[0]=1` reading arch register 21.  Register 20
        maps to identity 1 and register 21 to 2, and the link register is 0 after
        reset, so the head RAT value, the captured link value and the tail's own
        RAT value are all distinguishable.

    Independent expected:
        The independent J/Jr chaining model: only out lane 0 selects the link
        input, and only when `lastUop && !firstUop` holds.  The producer head
        lane 7 `psrc_0` is RAT(20)=1 (the link was still 0, so a head must not
        be chained); the consumer tail `psrc_0` is the captured link value 1,
        not its own RAT(21)=2.

    Completion:
        Compare the producer head against its RAT value and the consumer tail
        against the captured link value, and confirm the tail is not the
        RAT(21) value and the link was not taken on a head.
    """
    env = rename__env
    await _reset(env)
    p20 = await _seed(env, "int", 20)
    p21 = await _seed(env, "int", 21)
    assert p20 != p21, "seeded RAT values at 20 and 21 are equal (%d)" % (p20,)

    # Producer: ordinary writers 0..6 plus a J/Jr head on lane 7.  Lane 7 reads
    # arch 20, so the accepted edge captures RAT(20) into linkPsrc0Reg.
    reads7 = {"io_intReadPorts_7_0_addr": 20}
    await env.step(reads7)
    producer = {lane: _uop(env, lane, ldest=lane + 1, rfWen=1) for lane in range(7)}
    producer[7] = _uop(
        env,
        7,
        ldest=0,
        rfWen=0,
        isJ=1,
        firstUop=1,
        lastUop=0,
        srcType_0=1,
        lsrc_0=20,
    )
    attempt_p, _ = await _emit_until_accepted(env, producer, overrides=reads7)
    _assert_settled(attempt_p)
    # linkPsrc0Reg was 0 before this edge, so a chained head would read 0 here;
    # the head instead reads its own RAT value.
    assert _out(attempt_p.observation, 7, "psrc_0") == p20, (
        "producer head lane7 psrc_0 %d != RAT(20)=%d (a head must not be chained)"
        % (_out(attempt_p.observation, 7, "psrc_0"), p20)
    )

    # Consumer: out lane 0 is the J/Jr tail (firstUop=0, lastUop=1) reading
    # arch 21; it must take the captured link value, not its own RAT(21).
    reads0 = {"io_intReadPorts_0_0_addr": 21}
    await env.step(reads0)
    consumer = {
        0: _uop(
            env, 0, ldest=0, rfWen=0, isJ=1, firstUop=0, lastUop=1,
            srcType_0=1, lsrc_0=21,
        ),
    }
    attempt_c, _ = await _emit_until_accepted(env, consumer, overrides=reads0)
    _assert_settled(attempt_c)
    tail_psrc = _out(attempt_c.observation, 0, "psrc_0")
    assert tail_psrc == p20, (
        "J/Jr tail psrc_0 %d != captured link value %d (it must not take the "
        "RAT(21) data %d)" % (tail_psrc, p20, p21)
    )
    assert tail_psrc != p21, (
        "J/Jr tail psrc_0 took its own RAT(21)=%d instead of the link value %d"
        % (p21, p20)
    )


@pytest.mark.rat
@pytest.mark.scenario("S-RAT-03")
async def test_imm_correction_three_selimm_branches(rename__env):
    """S-RAT-03: selImm 3 and 0xE zero psrc_0, other selImm keeps RAT data.

    Outcome:
        Three paired sub-cases show the documented imm correction: with
        `fuType=0x40` and `srcType[0]=1`, `selImm` 3 or 0xE forces
        `psrc_0=0`, while a different `selImm` value keeps the RAT read data.

    Legal stimulus:
        Three lanes in one legal group set `fuType=0x40`, `srcType[0]=1` and
        `selImm` to 3, 0xE and 0 respectively; the independent RAT integer read
        data is nonzero (seeded arch register 20 = identity 1, read address 20
        registered for one edge).  `srcType[1]=1` with the same address is set
        so the untouched `psrc_1` path is also checked; `srcType[2]=0`.

    Independent expected:
        The independent imm-correction model that clears `psrc_0` only for
        `selImm` 3 and 0xE.  The other sub-case must equal the RAT read data,
        and `psrc_1` stays at the RAT data for all three lanes because the
        correction is applied only to `psrc_0`.

    Completion:
        Compare all three lanes' `psrc_0` in the same group, pair a cleared
        lane with the preserved lane, and confirm the correction does not leak
        into neighbouring lanes or other sources.
    """
    env = rename__env
    await _reset(env)
    p20 = await _seed(env, "int", 20)
    assert p20 != 0, "seeded RAT identity is zero"

    reads = _all_reads(20)
    await env.step(reads)

    selimms = (3, 0xE, 0)
    lanes = {}
    for lane, selimm in enumerate(selimms):
        lanes[lane] = _uop(
            env,
            lane,
            ldest=lane + 1,
            rfWen=1,
            fuType=0x40,
            selImm=selimm,
            srcType_0=1,
            srcType_1=1,
            lsrc_0=20,
            lsrc_1=20,
            simple=0,
        )
    attempt, _ = await _emit_until_accepted(env, lanes, overrides=reads)
    _assert_settled(attempt)
    observation = attempt.observation

    expected0 = [0, 0, p20]
    for lane in range(3):
        actual0 = _out(observation, lane, "psrc_0")
        actual1 = _out(observation, lane, "psrc_1")
        actual2 = _out(observation, lane, "psrc_2")
        assert actual0 == expected0[lane], (
            "lane %d selImm=%#x psrc_0 %d != independent correction %d"
            % (lane, selimms[lane], actual0, expected0[lane])
        )
        assert actual1 == p20, (
            "lane %d selImm=%#x psrc_1 %d != RAT(20)=%d (correction leaked)"
            % (lane, selimms[lane], actual1, p20)
        )
        assert actual2 == 0, (
            "lane %d psrc_2 %d != 0 for an integer-only srcType_2"
            % (lane, actual2)
        )

    # Paired contrast inside one group: cleared lanes 0/1 vs preserved lane 2.
    assert expected0[0] == 0 and expected0[1] == 0 and expected0[2] == p20
