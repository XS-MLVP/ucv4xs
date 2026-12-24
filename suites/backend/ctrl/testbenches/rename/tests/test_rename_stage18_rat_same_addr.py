"""Stage-18 RAT same-address multi-write and read-write bypass node.

Legal stimulus
--------------
The upstream decoder presents groups whose valid lanes are contiguous from lane
0.  One node seeds the floating-point RAT for architectural registers 1..31,
then for each integer register 1..31 presents a five-lane group:

* lane 0 allocates an integer destination to arch register "a";
* lane 1 reads "a" as an integer source (same-group read-after-write);
* lane 2 allocates a second integer destination to the same "a";
* lane 3 reads "a" after the second writer;
* lane 4 reads "a" as a floating-point source, while only integer writers
  touched "a".

Each group is preceded by one idle edge that registers every read address, and
the read addresses are held on the accepting edge, matching the documented RAT
read timing.  A following single-lane group reads "a" as an integer source
after the accepted edge, so the architectural RAT, not the group bypass, is
observed.

Independent expected
--------------------
The integer identity model is the documented reset entry sequence 1,2,3,...,
and the confirmed R-FUSION rule says the nearest earlier same-class writer
supplies the source.  Therefore lane 1 must see lane 0's allocated identity,
lane 3 must see lane 2's allocated identity, and lane 4 must see the mapping
established by the earlier accepted floating seed for the same architectural
number because the integer writers are a different class.  The floating seed
identities are asserted nonzero and pairwise distinct before use, so a
cross-class read cannot silently agree with an uninitialised value.
After the group is accepted, program order makes lane 2's destination the
architectural mapping for "a", so the following group's integer read must
return that identity.  Every integer pdest is also compared with the model
counter, so a wrong allocation cannot be hidden by using DUT output as the
expected value.

Coverage intent
---------------
Exercises the RAT architectural write ports with two writes to one address in
the same group, integer read-after-write bypass, class-isolated fallback to the
floating RAT, and the cross-edge table write/read path for every 5-bit
architectural register.  The node does not read an internal RAT data wire.
"""

import pytest


def _mask(width):
    return (1 << width) - 1


def _lane(env, lane, **overrides):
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

_WEN = {"int": "rfWen", "fp": "fpWen", "vec": "vecWen", "vl": "vlWen"}


def _uop(env, lane, **fields):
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


def _writer(env, lane, kind, ldest):
    payload = _uop(env, lane, ldest=ldest)
    payload[_WEN[kind]] = 1
    for name in ("lsrc_0", "lsrc_1", "lsrc_2"):
        if name in payload:
            payload[name] = 0x3F
    return payload


def _reader(env, lane, arch, src_type):
    payload = _uop(env, lane, lsrc_0=arch, srcType_0=src_type)
    for name in ("lsrc_1", "lsrc_2"):
        if name in payload:
            payload[name] = 0x3F
    return payload


def _all_reads(arch):
    overrides = {}
    for lane in range(8):
        for port in (0, 1):
            overrides["io_intReadPorts_%d_%d_addr" % (lane, port)] = arch
        for port in (0, 1, 2):
            overrides["io_fpReadPorts_%d_%d_addr" % (lane, port)] = arch
            overrides["io_vecReadPorts_%d_%d_addr" % (lane, port)] = arch
    return overrides


async def _reset(env):
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


async def _emit_until_accepted(env, lanes, *, overrides=None, max_edges=4):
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


def _assert_settled(attempt):
    assert attempt.emitted, "offered lanes never reached the ingress pins"
    assert attempt.accepted, "offered group was not accepted on the accept edge"
    assert attempt.responded, "accepted lanes had no first response"
    assert attempt.settled, "group did not settle; spurious=%r missing=%r" % (
        attempt.spurious_lanes,
        attempt.missing_response,
    )


def _out(observation, lane, field):
    return observation.output_value("io_out_%d_bits_%s" % (lane, field))


@pytest.mark.rat
async def test_rat_same_address_multi_write_and_read_bypass(rename__env):
    """Same-address writes plus intra-group and cross-edge read bypass."""
    env = rename__env
    await _reset(env)

    # Independent floating mappings for the same architectural numbers used
    # below.  Groups of up to eight floating writers allocate identity 1..; the
    # last partial group uses seven lanes for arch 25..31.
    fp_expected = {}
    arches = list(range(1, 32))
    for base in range(0, len(arches), 8):
        chunk = arches[base:base + 8]
        lanes = {
            lane: _writer(env, lane, "fp", arch)
            for lane, arch in enumerate(chunk)
        }
        attempt = await _emit_until_accepted(env, lanes)
        _assert_settled(attempt)
        for lane, arch in enumerate(chunk):
            pdest = _out(attempt.observation, lane, "pdest")
            assert pdest != 0, "fp seed arch %d returned identity 0" % arch
            assert pdest not in fp_expected.values(), (
                "fp seed arch %d reused identity %d" % (arch, pdest)
            )
            fp_expected[arch] = pdest

    int_next = 1
    last_integer = {}
    for arch in arches:
        lanes = {
            0: _writer(env, 0, "int", arch),
            1: _reader(env, 1, arch, 1),
            2: _writer(env, 2, "int", arch),
            3: _reader(env, 3, arch, 1),
            4: _reader(env, 4, arch, 2),
        }
        reads = _all_reads(arch)
        # Register the read addresses for one edge before the accepting edge.
        await env.step(reads)
        attempt = await _emit_until_accepted(env, lanes, overrides=reads)
        _assert_settled(attempt)
        observation = attempt.observation

        pdest0 = _out(observation, 0, "pdest")
        pdest2 = _out(observation, 2, "pdest")
        assert pdest0 == int_next, (
            "arch %d first int pdest %d != model %d" % (arch, pdest0, int_next)
        )
        int_next += 1
        assert pdest2 == int_next, (
            "arch %d second int pdest %d != model %d" % (arch, pdest2, int_next)
        )
        int_next += 1

        assert _out(observation, 1, "psrc_0") == pdest0, (
            "arch %d lane1 read %d != nearest earlier writer %d"
            % (arch, _out(observation, 1, "psrc_0"), pdest0)
        )
        assert _out(observation, 3, "psrc_0") == pdest2, (
            "arch %d lane3 read %d != nearest earlier writer %d"
            % (arch, _out(observation, 3, "psrc_0"), pdest2)
        )
        assert _out(observation, 4, "psrc_0") == fp_expected[arch], (
            "arch %d class-isolated fp read %d != seeded fp mapping %d"
            % (arch, _out(observation, 4, "psrc_0"), fp_expected[arch])
        )
        last_integer[arch] = pdest2

        # Cross-edge architectural read: after lane 2's accepted write, program
        # order makes its identity the mapping for arch.
        reads_next = _all_reads(arch)
        await env.step(reads_next)
        single = await _emit_until_accepted(
            env, {0: _reader(env, 0, arch, 1)}, overrides=reads_next
        )
        _assert_settled(single)
        got = _out(single.observation, 0, "psrc_0")
        assert got == last_integer[arch], (
            "arch %d cross-edge read %d != last accepted write %d"
            % (arch, got, last_integer[arch])
        )

    # 31 integer registers with two writers each consume 62 integer identities;
    # 31 floating seeds consume 31 distinct floating identities.  The integer
    # table stays far from its threshold.
    assert int_next == 63
    assert len(set(fp_expected.values())) == 31
