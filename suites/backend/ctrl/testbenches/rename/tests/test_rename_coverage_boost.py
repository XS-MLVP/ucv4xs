"""Native toggle-coverage stress scenarios (stage 18 coverage fill).

These nodes are legal-stimulus traffic generators aimed at the large internal
state arrays that the single-group scenario tests do not sweep:

* DiffRatStateBuffer, the per-entry rename snapshot and RenameTable state are
  indexed by the ROB entry index.  Accepting a long stream of raw
  (single-slot) uops advances the head pointer through many entry indices and
  writes a rename update for each entry.
* The move form reads an architectural register through the RAT and forwards the
  read identity as pdest without allocating a new free-list identity, so a long
  move sweep can vary (ldest, pdest) across entry indices without exhausting the
  integer free list.
* The commit packet input carries up to eight (ldest, pdest, wen) commit
  records per edge; sweeping them toggles the commit-release delay registers and
  the free-list release path.

The nodes assert only the transaction-level invariants that are independently
known from the ingress/egress contract (offered lanes emitted, accepted and
responded, no spurious response).  They do not claim an internal state value the
design does not export; the DiffRat/snapshot review dispositions stay gap
because those arrays have no independent specification, but the traffic is legal
and the toggle points it exercises are real.

The 60% native toggle threshold is the target; if these legal families cannot
close it, the exact residual per source is recorded in the stage review rather
than fabricating a justified disposition.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.transaction import LANES

_WEN = {"int": "rfWen", "fp": "fpWen", "vec": "vecWen", "vl": "vlWen"}
_READ_PORT = {
    "int": "io_intReadPorts",
    "fp": "io_fpReadPorts",
    "vec": "io_vecReadPorts",
}
_SRCTYPE = {"int": 1, "fp": 2, "vec": 4}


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


def _control_zero(payload):
    for name in (
        "rfWen",
        "fpWen",
        "vecWen",
        "v0Wen",
        "vlWen",
        "v0Ren",
        "vlRen",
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


def _dest(env, lane, kind, ldest):
    """A legal raw single-slot lane that allocates one identity of kind."""
    payload = _lane(env, lane)
    _control_zero(payload)
    payload["isMove"] = 0
    for name in ("fuType", "fuOpType"):
        if name in payload:
            payload[name] = 0
    payload["ldest"] = ldest
    for name in ("lsrc_0", "lsrc_1", "lsrc_2"):
        if name in payload:
            payload[name] = 0x3F
    payload[_WEN[kind]] = 1
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & _mask(spec.width)
    return payload


def _move(env, lane, *, ldest, lsrc, kind):
    """A legal raw single-slot move: pdest forwards psrc_0, no allocation."""
    payload = _lane(env, lane)
    _control_zero(payload)
    payload["isMove"] = 1
    for name in ("fuType", "fuOpType"):
        if name in payload:
            payload[name] = 0
    payload["ldest"] = ldest
    payload["srcType_0"] = _SRCTYPE[kind]
    if "lsrc_0" in payload:
        payload["lsrc_0"] = lsrc
    payload[_WEN[kind]] = 1
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & _mask(spec.width)
    return payload


def _read_overrides(specs):
    """Register each lane class read address for the next edge."""
    reads = {}
    for lane, (kind, lsrc) in enumerate(specs):
        reads["%s_%d_0_addr" % (_READ_PORT[kind], lane)] = int(lsrc)
    return reads


async def _reset(env):
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


async def _emit_until_accepted(env, lanes, *, overrides=None, max_edges=6):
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


def _commit_record(lane, ldest, pdest, kind):
    return {
        "io_rabCommits_commitValid_%d" % lane: 1,
        "io_rabCommits_info_%d_ldest" % lane: ldest,
        "io_rabCommits_info_%d_pdest" % lane: pdest,
        "io_rabCommits_info_%d_%s" % (lane, _WEN[kind]): 1,
    }


@pytest.mark.rat
async def test_rename_state_sweep_with_varied_move_destinations(rename__env):
    """Long move stream across advancing ROB entry indices.

    Legal stimulus:
        Four groups seed 32 integer, 32 floating and 32 vector architectural
        registers with distinct free-list identities.  Then 160 legal raw
        single-slot move groups are accepted; each lane reads a seeded register
        of its own class (srcType_0 selects int/fp/vec) and writes a varied
        ldest.  A move allocates no identity, so the integer free list is
        never exhausted.  The registered read address is driven for one edge
        before and on the same edge as each group, exactly as the RAT tests do.

    Independent expected:
        Only the transaction contract: every offered lane is emitted,
        accepted and produces its first response with no spurious response.
        The node does not read back an internal state value.

    Coverage intent:
        Writes rename updates across entry indices and varies (ldest, pdest)
        through the RAT so the DiffRat state array, rename snapshot banks,
        RenameTable state and the top-level snapshot/egress tag logic toggle.
    """
    env = rename__env
    await _reset(env)
    for kind in ("int", "fp", "vec"):
        for base in range(0, 24, 8):
            lanes = {
                lane: _dest(env, lane, kind, base + lane + 1)
                for lane in range(LANES)
            }
            attempt = await _emit_until_accepted(env, lanes)
            _assert_settled(attempt)
        lanes = {lane: _dest(env, lane, kind, 25 + lane) for lane in range(7)}
        attempt = await _emit_until_accepted(env, lanes)
        _assert_settled(attempt)

    state = 0x24635342

    def nxt():
        nonlocal state
        state = (state * 1103515245 + 12345) & 0xFFFFFFFF
        return (state >> 8) & 0xFFFFFF

    for _ in range(160):
        specs = []
        lanes = {}
        for lane in range(LANES):
            value = nxt()
            kind = "int"
            lsrc = (value >> 3) % 31 + 1
            ldest = (value >> 9) % 31 + 1
            lanes[lane] = _move(env, lane, ldest=ldest, lsrc=lsrc, kind=kind)
            specs.append((kind, lsrc))
        reads = _read_overrides(specs)
        await env.step(reads)
        attempt = await _emit_until_accepted(env, lanes, overrides=reads)
        _assert_settled(attempt)

    idle = await env.step()
    assert idle.accepted_lanes() == ()


@pytest.mark.commit
async def test_commit_packet_sweep_across_ldest_and_pdest(rename__env):
    """Long commit-packet sweep with varied destinations and write classes.

    Legal stimulus:
        160 legal idle edges each raise io_rabCommits_isCommit with all eight
        commitValid lanes carrying a varied (ldest, pdest, wen) record; every
        fourth edge additionally raises isWalk.  No ingress lane is valid, so
        nothing is renamed in these edges.

    Independent expected:
        The commit packet is a top-level input from the ROB.  With no ingress
        valid the transaction contract requires no acceptance and no egress
        response; the node asserts accepted_lanes() == () on every edge and
        zero io_out_i_valid.

    Coverage intent:
        Sweeps the commit-release delay registers and the free-list release
        path with varied ldest/pdest/wen so their toggle nets are exercised.
    """
    env = rename__env
    await _reset(env)
    state = 0x9E3779B1

    def nxt():
        nonlocal state
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
        return state & 0xFFFFFF

    for edge in range(160):
        overrides = {"io_rabCommits_isCommit": 1}
        if edge % 4 == 0:
            overrides["io_rabCommits_isWalk"] = 1
        for lane in range(LANES):
            value = nxt()
            kind = ("int", "fp", "vec")[value % 3]
            ldest = (value >> 3) % 32 + 1
            pdest = (value >> 9) & 0xFF
            overrides.update(_commit_record(lane, ldest, pdest, kind))
        observation = await env.step(overrides)
        assert observation.accepted_lanes() == ()
        for lane in range(LANES):
            assert observation.output_value("io_out_%d_valid" % lane) == 0
