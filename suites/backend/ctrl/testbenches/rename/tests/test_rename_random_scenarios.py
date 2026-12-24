"""Constrained random scenarios for the Rename DUT (stage 17).

Each node below answers one question the directed suite cannot: does the DUT
still match its independent model when the *legal* stimulus space is sampled
instead of hand-picked?  Randomness is used only to widen the input/history
space (multi-bit srcType combinations over a seeded RAT history, then 1..8
offered lanes, egress pass-through field bit patterns, SSIT combinations and
the LSQ fuType/fuOpType filter combinations).  The independent expected value
still comes from the offered input history plus the documented models; nothing
is read back from the DUT to build an expectation, and no random sample can
stand in for a missing expected or a directed boundary.

Seed handling
-------------
The stimulus stream is derived from the pytest fixture `toffee_seed`, which is
the seed requested by RunToffee.  The fixture also asserts the requested value
against the native wiring record (`+verilator+seed+<n>` on the constructor
argv plus `xspcomm.XSeed`).  A successful build/step proves the argv was
accepted; it does not by itself prove the native RNG changed an observable
stimulus.  These nodes therefore record the seed and reuse it for the Python
stream, and the stage evidence distinguishes those two claims.
"""

import random

import pytest

from suites.backend.ctrl.testbenches.rename.env.environment import DIRECT_PASS_THROUGH_FIELDS

LANES = 8

#: Arch registers seeded before the random RAT groups.  Values are legal 6-bit
#: lsrc encodings and are disjoint from the random ldest range below, so a
#: lane's own destination can never create an intra-group bypass of its source.
ARCH_REGS = tuple(range(20, 26))
LDEST_RANGE = 8


def _mask(width):
    return (1 << width) - 1


def _rng(seed, salt):
    """A deterministic stream per node, derived from the requested seed."""
    return random.Random(((int(seed) * 0x9E3779B1) ^ salt) & 0xFFFFFFFF)


def _assert_seed_wiring(native_dut, toffee_seed):
    """Record that the requested seed reached the native argv/XSeed wiring."""
    wiring = native_dut.toffee_seed_wiring
    assert wiring["requested_seed"] == toffee_seed, (
        "fixture recorded seed %r but RunToffee requested %r"
        % (wiring["requested_seed"], toffee_seed)
    )
    assert native_dut.toffee_seed == toffee_seed
    assert "+verilator+seed+%d" % toffee_seed in wiring["native_argv"], (
        "native argv %r does not carry the requested seed %d"
        % (wiring["native_argv"], toffee_seed)
    )
    assert wiring["xsp_seed"], "xspcomm XSeed was not applied"


def _out(observation, lane, field):
    return observation.output_value("io_out_%d_bits_%s" % (lane, field))


def _class_sum(src, integer, floating, vector):
    value = 0
    if src & 1:
        value |= integer
    if src & 2:
        value |= floating
    if src & 4:
        value |= vector
    return value & 0xFF


def _fp_vec_sum(src, floating, vector):
    value = 0
    if src & 2:
        value |= floating
    if src & 4:
        value |= vector
    return value & 0xFF


async def _reset(env):
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


def _rat_uop(env, lane, *, ldest, src0, src1, src2, lsrc0, lsrc1, lsrc2):
    """A legal integer-destination uop with explicit source operands."""
    payload = env.ingress.blank(lane)
    for name in (
        "fpWen",
        "vecWen",
        "v0Wen",
        "vlWen",
        "v0Ren",
        "vlRen",
        "isMove",
        "isJ",
        "isJr",
        "selImm",
        "flushPipe",
        "waitForward",
        "blockBackward",
    ):
        if name in payload:
            payload[name] = 0
    payload.update(
        rfWen=1,
        ldest=int(ldest),
        fuType=0,
        fuOpType=0,
        numWB=1,
        simple=1,
        firstUop=1,
        lastUop=1,
        srcType_0=int(src0),
        srcType_1=int(src1),
        srcType_2=int(src2),
        lsrc_0=int(lsrc0),
        lsrc_1=int(lsrc1),
    )
    # Lane 0 has no lsrc_2 port (its psrc_2 uses the lane-0 read data directly).
    if "lsrc_2" in payload:
        payload["lsrc_2"] = int(lsrc2)
    for name, value in list(payload.items()):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(value) & _mask(spec.width)
    return payload


def _dest(env, kind, ldest):
    payload = _rat_uop(
        env, 0, ldest=ldest, src0=0, src1=0, src2=0, lsrc0=0x3F, lsrc1=0x3F,
        lsrc2=0x3F,
    )
    payload["rfWen"] = 1 if kind == "int" else 0
    payload["fpWen"] = 1 if kind == "fp" else 0
    payload["vecWen"] = 1 if kind == "vec" else 0
    payload["vlWen"] = 1 if kind == "vl" else 0
    return payload


async def _seed_identity(env, kind, ldest):
    """Allocate one identity of class kind to arch register ldest; return it."""
    attempt = await env.emit(env.request({0: _dest(env, kind, ldest)}))
    assert attempt.accepted and attempt.responded, (
        "seeding %s identity for arch %d was not accepted/responded" % (kind, ldest)
    )
    field = "pdestVl" if kind == "vl" else "pdest"
    return _out(attempt.observation, 0, field)


#: Control values that keep every random egress lane a legal integer uop.  All
#: other DIRECT_PASS_THROUGH_FIELDS values are drawn per lane below.
_EGR_FIXED = {
    "rfWen": 1,
    "fpWen": 0,
    "vecWen": 0,
    "v0Wen": 0,
    "vlWen": 0,
    "v0Ren": 0,
    "vlRen": 0,
    "srcType_0": 1,
    "waitForward": 0,
    "blockBackward": 0,
    "flushPipe": 0,
    "selImm": 0,
    "uopIdx": 0,
}


def _egr_lane(env, lane, rng, ldest):
    """A legal lane whose compared fields are random within their declared width."""
    payload = env.ingress.blank(lane)
    for name in DIRECT_PASS_THROUGH_FIELDS:
        spec = env.binding.specs["io_in_0_bits_%s" % name]
        if name in _EGR_FIXED:
            value = _EGR_FIXED[name]
        elif name == "ldest":
            value = ldest
        elif name in ("srcType_1", "srcType_2"):
            value = rng.randrange(0, 8)
        elif name == "fuType":
            value = rng.randrange(0, 16)
        else:
            value = rng.getrandbits(spec.width)
        payload[name] = int(value) & _mask(spec.width)
    payload["numWB"] = 1
    payload["simple"] = 1
    payload["firstUop"] = 1
    payload["lastUop"] = 1
    payload["isMove"] = 0
    payload["isJ"] = 0
    payload["isJr"] = 0
    payload["lsrc_0"] = 0x3F
    payload["lsrc_1"] = 0x3F
    if "lsrc_2" in payload:
        payload["lsrc_2"] = 0x3F
    return payload


def _lsq_lane(env, lane, rng):
    """A legal integer lane with random filter-relevant fuType/fuOpType bits."""
    fu_type = rng.getrandbits(20)
    fu_type &= ~((1 << 5) | (1 << 6) | (1 << 16) | (1 << 18))
    if lane == 0:
        if rng.getrandbits(1):
            fu_type |= 1 << 18
        fu_op = rng.getrandbits(12) & ~1
    else:
        if rng.getrandbits(1):
            fu_type |= 1 << 16
        fu_op = rng.getrandbits(12)

    payload = env.ingress.blank(lane)
    for name in (
        "fpWen",
        "vecWen",
        "v0Wen",
        "vlWen",
        "v0Ren",
        "vlRen",
        "isMove",
        "isJ",
        "isJr",
        "selImm",
        "flushPipe",
        "waitForward",
        "blockBackward",
    ):
        if name in payload:
            payload[name] = 0
    payload.update(
        rfWen=1,
        ldest=rng.randrange(0, LDEST_RANGE),
        fuType=fu_type,
        fuOpType=fu_op,
        numWB=1,
        simple=1,
        firstUop=1,
        lastUop=1,
        srcType_0=1,
        lsrc_0=0x3F,
        lsrc_1=0x3F,
    )
    if "lsrc_2" in payload:
        payload["lsrc_2"] = 0x3F
    for name, value in list(payload.items()):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(value) & _mask(spec.width)
    return payload


def _lsq_expected(fu_type, fu_op):
    """Independent R-LSQ boolean filter; agrees with the head-only form here."""
    return not ((fu_type >> 18) & 1) and not (((fu_type >> 16) & 1) and (fu_op & 1))


@pytest.mark.random
@pytest.mark.rat
@pytest.mark.scenario("S-RAT-01")
async def test_random_srctype_selection_across_seeded_rat_history(
    rename__env, rename__native_dut, rename__toffee_seed
):
    """S-RAT-01 random: srcType class selection over a seeded RAT history.

    Outcome:
        For every random lane, psrc_0/psrc_1 equal the OR of the class read data
        selected by that operand's srcType bits, and psrc_2 equals the
        floating/vector-only OR of its own srcType_2; an unselected class
        contributes zero.

    Legal stimulus:
        Reset, then allocate one integer, floating-point and vector identity to
        each arch register 20..25 (18 accepted single-lane groups).  Three legal
        groups of 8, then 1..8, then 1..8 contiguous lanes each draw independent
        srcType_0/1/2 in 0..7 and lsrc_0/1/2 from 20..25; every read port address
        is set to the matching lsrc, ldest is drawn from 0..7 so it never aliases
        a seeded source, and every lane is an integer destination with
        isJ=isJr=0, fuType=0 and selImm=0 so no link/imm override applies.

    Independent expected:
        The independent RAT model keyed by read address (identities exported by
        the seeding allocations) plus the documented srcType bit selection.
        psrc_2 has no integer read port, so srcType_2 bit 0 is ignored.

    Completion:
        Compare every offered lane in all three groups, then require an idle
        edge with no acceptance and no egress valid; the seed wiring record is
        asserted against the requested seed.
    """
    env = rename__env
    native_dut = rename__native_dut
    toffee_seed = rename__toffee_seed
    _assert_seed_wiring(native_dut, toffee_seed)
    await _reset(env)
    rng = _rng(toffee_seed, 0x51A7)

    data = {"int": {}, "fp": {}, "vec": {}}
    for kind in ("int", "fp", "vec"):
        for arch in ARCH_REGS:
            data[kind][arch] = await _seed_identity(env, kind, arch)
    seeded = list(data["int"].values()) + list(data["fp"].values()) + list(
        data["vec"].values()
    )
    assert len(set(seeded)) == len(seeded), (
        "seeded class identities are not pairwise distinct, so a wrong class "
        "selection could hide: %r" % (seeded,)
    )

    sizes = (LANES, rng.randint(1, LANES), rng.randint(1, LANES))
    for group_index, size in enumerate(sizes):
        lanes, reads, meta = {}, {}, {}
        for lane in range(size):
            src = [rng.randrange(0, 8) for _ in range(3)]
            srcs = [rng.choice(ARCH_REGS) for _ in range(3)]
            lanes[lane] = _rat_uop(
                env,
                lane,
                ldest=rng.randrange(0, LDEST_RANGE),
                src0=src[0],
                src1=src[1],
                src2=src[2],
                lsrc0=srcs[0],
                lsrc1=srcs[1],
                lsrc2=srcs[2],
            )
            reads["io_intReadPorts_%d_0_addr" % lane] = srcs[0]
            reads["io_intReadPorts_%d_1_addr" % lane] = srcs[1]
            for port in range(3):
                reads["io_fpReadPorts_%d_%d_addr" % (lane, port)] = srcs[port]
                reads["io_vecReadPorts_%d_%d_addr" % (lane, port)] = srcs[port]
            meta[lane] = (src, srcs)

        # The RAT read data is registered: present the read addresses for one
        # edge first, then offer the group with the same addresses.  This is the
        # same pre-drive pattern the directed S-RAT-01 node uses.
        await env.step(reads)
        request = env.request(lanes, overrides=reads)
        attempt = await env.emit(request)
        assert attempt.accepted, (
            "random RAT group %d (seed %d) was not accepted; missing=%r"
            % (group_index, toffee_seed, attempt.missing_acceptance)
        )
        assert attempt.settled, (
            "random RAT group %d did not settle; spurious=%r missing=%r"
            % (group_index, attempt.spurious_lanes, attempt.missing_response)
        )
        obs = attempt.observation
        for lane in range(size):
            src, arch = meta[lane]
            expected0 = _class_sum(
                src[0], data["int"][arch[0]], data["fp"][arch[0]], data["vec"][arch[0]]
            )
            expected1 = _class_sum(
                src[1], data["int"][arch[1]], data["fp"][arch[1]], data["vec"][arch[1]]
            )
            expected2 = _fp_vec_sum(src[2], data["fp"][arch[2]], data["vec"][arch[2]])
            assert obs.output_value("io_out_%d_valid" % lane) == 1
            assert _out(obs, lane, "psrc_0") == expected0, (
                "group %d lane %d srcType_0=%#x psrc_0 %#x != model %#x"
                % (group_index, lane, src[0], _out(obs, lane, "psrc_0"), expected0)
            )
            assert _out(obs, lane, "psrc_1") == expected1, (
                "group %d lane %d srcType_1=%#x psrc_1 %#x != model %#x"
                % (group_index, lane, src[1], _out(obs, lane, "psrc_1"), expected1)
            )
            assert _out(obs, lane, "psrc_2") == expected2, (
                "group %d lane %d srcType_2=%#x psrc_2 %#x != fp/vec model %#x"
                % (group_index, lane, src[2], _out(obs, lane, "psrc_2"), expected2)
            )

    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0


@pytest.mark.random
@pytest.mark.egress
@pytest.mark.scenario("S-EGR-01")
async def test_random_egress_passthrough_and_ssit_across_lane_counts(
    rename__env, rename__native_dut, rename__toffee_seed
):
    """S-EGR-01 random: pass-through fields and SSIT mapping over random lanes.

    Outcome:
        Every offered lane forwards every DIRECT_PASS_THROUGH_FIELDS value
        unchanged at its own lane, and the three SSIT fields follow
        storeSetHit=valid, loadWaitStrict=strict&valid, ssid=ssid.

    Legal stimulus:
        Three groups with 8, 1..8 and 1..8 contiguous lanes.  Each lane is an
        integer-destination uop (rfWen=1, other write enables 0, srcType_0=1,
        numWB=1, simple/firstUop/lastUop=1, isJ=isJr=0) and every declared
        pass-through field is drawn within its legal width, with fuType kept in
        0..15 and srcType_1/2 in 0..7.  SSIT valid/strict/ssid are drawn per
        lane.

    Independent expected:
        The offered payload history plus the documented per-field mapping; no
        computed egress field (pdest/psrc/compression/ROB/trace) is claimed.

    Completion:
        Compare all compared fields on every offered lane of every group, require
        no response on unoffered lanes, then an idle edge with no egress.
    """
    env = rename__env
    native_dut = rename__native_dut
    toffee_seed = rename__toffee_seed
    _assert_seed_wiring(native_dut, toffee_seed)
    rng = _rng(toffee_seed, 0xE6A1)
    sizes = (LANES, rng.randint(1, LANES), rng.randint(1, LANES))

    for group_index, size in enumerate(sizes):
        lanes, ssit = {}, {}
        for lane in range(size):
            lanes[lane] = _egr_lane(env, lane, rng, rng.randrange(0, LDEST_RANGE))
            ssit[lane] = {
                "valid": rng.getrandbits(1),
                "strict": rng.getrandbits(1),
                "ssid": rng.getrandbits(6),
            }
        group = await env.offer(lanes, ssit=ssit, max_cycles=5)
        assert group.accepted, (
            "random egress group %d (seed %d, %d lanes) was not accepted"
            % (group_index, toffee_seed, size)
        )
        report = env.checker.check_group(group)
        assert report.lanes_checked == tuple(range(size))
        obs = group.observation
        for lane in range(size):
            expected = env.checker.expected_lane(lanes[lane], ssit[lane])
            actual = env.checker.actual_lane(obs, lane)
            assert actual == expected, (
                "group %d lane %d compared-field mismatch: %r != %r"
                % (group_index, lane, actual, expected)
            )

    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0


@pytest.mark.random
@pytest.mark.lsq
@pytest.mark.scenario("S-LSQ-01")
async def test_random_lsq_filter_combinations(rename__env, rename__native_dut, rename__toffee_seed):
    """S-LSQ-01 random: LSQ request filter over random fuType/fuOpType bits.

    Outcome:
        Lane0 requests exactly when fuType[18]=0; lanes 1..7 request exactly when
        ~(fuType[16]&fuOpType[0]); every request payload's fuType passes through
        unchanged.

    Legal stimulus:
        Three groups with 8, 1..8 and 1..8 contiguous integer-destination lanes.
        Each lane draws fuType bits 0..19 (bits 5/6 cleared so no no-compress or
        imm rewrite is involved) and fuOpType bits 0..11; only lane0 may set
        fuType[18] and its fuOpType[0] is forced 0, while only lanes 1..7 may set
        fuType[16].  This keeps the documented head-only formula and the RTL
        conjunction equivalent on every legal sample.

    Independent expected:
        The independent handshake/boolean-filter model from the offered
        fuType/fuOpType, plus the unconditional fuType pass-through.

    Completion:
        Compare request valid and req_i_bits_fuType for every offered lane,
        require both filtered and requesting lanes to appear across the run,
        then an idle edge with no request.
    """
    env = rename__env
    native_dut = rename__native_dut
    toffee_seed = rename__toffee_seed
    _assert_seed_wiring(native_dut, toffee_seed)
    rng = _rng(toffee_seed, 0x45F1)
    sizes = (LANES, rng.randint(1, LANES), rng.randint(1, LANES))
    seen_request = seen_filtered = False

    for group_index, size in enumerate(sizes):
        lanes = {lane: _lsq_lane(env, lane, rng) for lane in range(size)}
        attempt = await env.emit(env.request(lanes))
        assert attempt.accepted, (
            "random LSQ group %d (seed %d) was not accepted; missing=%r"
            % (group_index, toffee_seed, attempt.missing_acceptance)
        )
        obs = attempt.observation
        for lane in range(size):
            fu_type = lanes[lane]["fuType"]
            fu_op = lanes[lane]["fuOpType"]
            assert obs.output_value("io_out_%d_valid" % lane) == 1
            expected = _lsq_expected(fu_type, fu_op)
            actual = obs.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane)
            assert actual == (1 if expected else 0), (
                "group %d lane %d fuType=%#x fuOpType=%#x request %d != model %d"
                % (group_index, lane, fu_type, fu_op, actual, 1 if expected else 0)
            )
            assert (
                obs.lsq_value("io_toLsqEnqCtrl_req_%d_bits_fuType" % lane) == fu_type
            ), "group %d lane %d request fuType was not the input value" % (
                group_index,
                lane,
            )
            seen_request = seen_request or expected
            seen_filtered = seen_filtered or not expected

    assert seen_request and seen_filtered, (
        "random LSQ samples did not exercise both filter outcomes; a constant "
        "valid implementation could pass"
    )
    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0
        assert idle.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane) == 0
