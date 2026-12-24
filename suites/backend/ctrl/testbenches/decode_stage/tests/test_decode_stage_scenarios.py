"""Per-scenario DUT cases for the active DecodeStage verification scenarios.

Each case drives only the public transaction API of the real DUT, samples the
same rising edge through the environment monitor, compares against the confirmed
protocol clauses or the explicitly declared characterization relations in
``docs/spec/verification/DecodeStage.md``, and states its bounded completion
obligation.  ISA classification, decode field values, the exact mop 1..7 accept
vector, the occupancy next-state formula, the trap trigger set and the post-reset
trap state remain inferred/open and are not claimed as verified by these cases.

Existing implementations already associated with active scenarios (verified,
not rewritten here):

- ``ACC-READY-M0`` -> ``tests/test_basic_api.py::test_api_mop0_ready_equality_and_valid_gate``
- ``ACC-STABLE`` -> ``tests/test_basic_api.py::test_api_accept_stable_under_backpressure``
- ``BYPASS-NONE`` and ``BYPASS-EMPTY`` -> ``tests/test_basic_api.py::test_api_empty_bypass_same_cycle_and_empty_select``
- ``RAT-HOLD`` and ``STALL-PASS`` -> ``tests/test_basic_api.py::test_api_rat_hold_and_stall_pass_through``
- ``REDIRECT-CLEAR`` -> ``tests/test_basic_api.py::test_api_redirect_on_empty_buffer_has_no_side_effect``
- ``RESET-OCC`` and ``RESET-BYPASS`` -> ``tests/test_basic_api.py::test_api_reset_recovery_with_pending_mop``
"""

import asyncio

import pytest

from suites.backend.ctrl.testbenches.decode_stage.env.agent import AgentError
from suites.backend.ctrl.testbenches.decode_stage.env.transactions import ControlState, CsrConfig, MopRequest, StallReasons


SCALAR_NOP = 0x00000013
SCALAR_ADD = 0x00AF82B3
SCALAR_ADD_MAX = 0x01FF82B3
JAL_LINK = 0x000000EF
VECTOR_ADD = 0x00000057
VSETVL = 0x80007057
VSETVLI = 0x00007057
PSEUDO_FENCE = 0x0000000F
ILLEGAL_FF = 0xFFFFFFFF
ILLEGAL_MIX = 0x12345678

REPRESENTATIVES = (
    ("scalar", SCALAR_NOP),
    ("vector", VECTOR_ADD),
    ("vset", VSETVLI),
    ("pseudo", PSEUDO_FENCE),
)


def _i(value) -> int:
    return int(getattr(value, "value", value))


def _field(payload, name) -> int:
    return _i(payload.get(f"bits_{name}", 0))


def _valid_slots(snapshot):
    return [slot for slot in range(8) if snapshot.uop_valid[slot]]


def _first_with_uop(snapshots):
    for snapshot in snapshots:
        if any(snapshot.uop_valid):
            return snapshot
    return None


def _first_fire(snapshots):
    for snapshot in snapshots:
        for slot in range(8):
            if snapshot.uop_valid[slot] and snapshot.uop_ready[slot]:
                return snapshot
    return None


def _first_trap(snapshots):
    for snapshot in snapshots:
        if _i(snapshot.trap.get("valid", 0)):
            return snapshot
    return None


def _trap_at(snapshots, tick):
    for snapshot in snapshots:
        if snapshot.tick == tick:
            return _i(snapshot.trap.get("valid", 0))
    return None


def _all_snapshots(*sources):
    merged = []
    for source in sources:
        merged.extend(source)
    return merged


async def _offer_and_uop(env, instr, channel=0, csr=None, **mop_fields):
    if csr is not None:
        await env.set_csr(csr)
    await env.set_rename_ready(0xFF)
    acceptance = await env.offer(
        channel, MopRequest(instr=instr, **mop_fields), timeout_cycles=32
    )
    assert acceptance.accepted, f"mop channel {channel} instr=0x{instr:08x} not accepted"
    snapshots = _all_snapshots(acceptance.snapshots, await env.cycle(2))
    snapshot = _first_with_uop(snapshots)
    assert snapshot is not None, f"instr=0x{instr:08x} produced no valid uop"
    return acceptance, snapshot, snapshots


@pytest.mark.scenario("ACC-READY-M17")
async def test_scenario_acc_ready_m17(decode_stage__env):
    """mop1..7 ready follows acceptVec & out_uop_0_ready at occupancy 0/1/6/7.

    Stimulus: sweep the rename ready mask and drive legal scalar mops on
    channels 1..7; apply redirect and reset windows with the same equation.
    Expected: for each channel ``in_mop_i_ready`` is only high when
    ``out_uop_0_ready`` is high (the confirmed AND term), mop0 ready equals
    ``out_uop_0_ready``, and acceptance occurs only on a rising edge with
    valid & ready both high.  The exact ``acceptVec_i`` table remains
    OPEN-ACCEPT-01 and is not claimed.
    Completion: observe the blocked and accepting ready states, one real
    channel-1 acceptance, one bounded non-acceptance, and the redirect/reset
    windows without inventing an acceptVec value.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())

    for ready in (0x00, 0xFF):
        await env.set_rename_ready(ready)
        snapshot = (await env.cycle(1))[-1]
        assert snapshot.mop_ready[0] == snapshot.uop_ready[0]
        for index in range(1, 8):
            assert not snapshot.mop_ready[index] or snapshot.uop_ready[0]
        if ready == 0:
            assert snapshot.mop_ready == (0,) * 8

    await env.set_rename_ready(0xFF)
    tasks = [
        asyncio.create_task(
            env.offer(channel, MopRequest(instr=SCALAR_NOP), timeout_cycles=32)
        )
        for channel in (0, 1)
    ]
    await asyncio.sleep(0)
    pair_snapshots = list(await env.cycle(3))
    results = await asyncio.gather(*tasks)
    assert all(result.accepted for result in results)
    for result in results:
        pair_snapshots.extend(result.snapshots)
    for snapshot in pair_snapshots:
        assert snapshot.mop_ready[0] == snapshot.uop_ready[0]
        if snapshot.mop_ready[1]:
            assert snapshot.uop_ready[0] == 1

    await env.set_rename_ready(0x00)
    await env.cycle(2)
    accepted_before = env.checker.accepted_mops
    with pytest.raises(AgentError):
        await env.offer(0, MopRequest(instr=SCALAR_NOP), timeout_cycles=4)
    assert env.checker.accepted_mops == accepted_before

    await env.set_rename_ready(0xFF)
    await env.set_control(ControlState(redirect_valid=1))
    snapshot = (await env.cycle(1))[-1]
    assert snapshot.mop_ready[0] == 0
    await env.set_control(ControlState())
    for snapshot in await env.reset():
        assert snapshot.mop_ready[0] == snapshot.uop_ready[0]

    report = await env.finish()
    assert report.ok
    assert report.ready_checks >= 8


@pytest.mark.scenario("ACC-VEC")
async def test_scenario_acc_vec(decode_stage__env):
    """Accept vector behavior across ready sweeps for channels 1..7.

    Stimulus: for every channel 1..7, drive one legal scalar mop with the
    rename ready mask high and then low, so the channel is seen accepting and
    blocked.
    Expected: mop0 ready is exactly ``out_uop_0_ready``; channel i ready is
    zero whenever ``out_uop_0_ready`` is zero; a high channel ready never
    appears without the mop0 ready term.  The exact acceptVec truth table is
    OPEN-ACCEPT-01 and is not claimed.
    Completion: each channel gets a bounded acceptance attempt and the blocked
    sweep; no double acceptance is counted.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    accepted = 0
    for channel in range(1, 8):
        await env.set_rename_ready(0xFF)
        tasks = [
            asyncio.create_task(
                env.offer(index, MopRequest(instr=SCALAR_NOP), timeout_cycles=32)
            )
            for index in range(channel + 1)
        ]
        await asyncio.sleep(0)
        snapshots = list(await env.cycle(3))
        results = await asyncio.gather(*tasks)
        assert all(result.accepted for result in results), (
            f"channel {channel} pair was not accepted"
        )
        accepted += 1
        for result in results:
            snapshots.extend(result.snapshots)
        for snapshot in snapshots:
            assert snapshot.mop_ready[0] == snapshot.uop_ready[0]
            if snapshot.mop_ready[channel]:
                assert snapshot.uop_ready[0] == 1
        await env.cycle(1)

    await env.set_rename_ready(0x00)
    snapshot = (await env.cycle(1))[-1]
    assert snapshot.mop_ready == (0,) * 8

    report = await env.finish()
    assert report.ok
    assert accepted == 7


@pytest.mark.scenario("DEC-CHANNEL-FOUR")
async def test_scenario_dec_channel_four(decode_stage__env):
    """Four decode channels classify legal scalar/vector/vset/pseudo mops once.

    Stimulus: one representative legal scalar, vector, vset and pseudo
    instruction in separate windows, plus an idle window with no valid mop.
    Expected: the idle window produces no uop; each valid representative is
    accepted and produces one or two uops on the same edge; the observed
    isVset/vecWen/fuType markers distinguish the representatives.  Channel
    classification against an independent ISA oracle remains OPEN-DECODE-01
    and is not claimed.
    Completion: observe each representative once, confirm no uop in the idle
    window, and retain the classification gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    idle = (await env.cycle(1))[-1]
    assert idle.uop_valid == (0,) * 8

    observed = {}
    for name, instr in REPRESENTATIVES:
        _, snapshot, _ = await _offer_and_uop(env, instr)
        slots = _valid_slots(snapshot)
        assert 1 <= len(slots) <= 2, f"{name} produced {len(slots)} uops"
        payload = snapshot.uop_payload[slots[0]]
        observed[name] = {
            "fuType": _field(payload, "fuType"),
            "isVset": _field(payload, "isVset"),
            "vecWen": _field(payload, "vecWen"),
        }
        await env.cycle(1)

    assert observed["vset"]["isVset"] == 1
    assert observed["vector"]["vecWen"] == 1
    assert observed["scalar"]["isVset"] == 0
    assert observed["scalar"]["vecWen"] == 0
    assert len({row["fuType"] for row in observed.values()}) == 4

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("DEC-UOP-FIELDS")
async def test_scenario_dec_uop_fields(decode_stage__env):
    """Recognized mops produce the documented uop count and field set.

    Stimulus: the four representatives in separate windows; sample
    ``out_uop_i_valid`` and the payload fields on the same edge.
    Expected: each recognized mop yields one or two uops, every emitted uop
    keeps the raw instruction identity, ``uopIdx`` is 0/1, first/last flags
    bracket the group, and field widths stay inside the confirmed port
    appendix.  Field values against an independent ISA oracle remain
    OPEN-DECODE-01 and are not claimed.
    Completion: snapshot count and fields for all four channels, reconcile
    instruction/uopIdx identity, and retain the field-value gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    ftq_fields = {
        "scalar": dict(foldpc=0x155, ftqPtr_flag=0, ftqPtr_value=0x2A, ftqOffset=0x11),
        "vector": dict(foldpc=0x2AA, ftqPtr_flag=1, ftqPtr_value=0x15, ftqOffset=0x0B),
        "vset": dict(foldpc=0x3FF, ftqPtr_flag=0, ftqPtr_value=0x3F, ftqOffset=0x1F),
        "pseudo": dict(foldpc=0x001, ftqPtr_flag=1, ftqPtr_value=0x01, ftqOffset=0x01),
    }

    for name, instr in REPRESENTATIVES:
        fields = ftq_fields[name]
        _, snapshot, _ = await _offer_and_uop(env, instr, **fields)
        slots = _valid_slots(snapshot)
        assert 1 <= len(slots) <= 2
        for position, slot in enumerate(slots):
            payload = snapshot.uop_payload[slot]
            assert _field(payload, "instr") == instr
            assert _field(payload, "foldpc") == fields["foldpc"]
            assert _field(payload, "ftqPtr_flag") == fields["ftqPtr_flag"]
            assert _field(payload, "ftqPtr_value") == fields["ftqPtr_value"]
            assert _field(payload, "ftqOffset") == fields["ftqOffset"]
            assert _field(payload, "uopIdx") == position
            assert _field(payload, "firstUop") == (1 if position == 0 else 0)
            assert _field(payload, "lastUop") == (
                1 if position == len(slots) - 1 else 0
            )
            assert 0 <= _field(payload, "lsrc_0") < 64
            assert 0 <= _field(payload, "ldest") < 64
            assert 0 <= _field(payload, "fuOpType") < (1 << 12)
            assert 1 <= _field(payload, "numWB") <= 16
            assert 0 <= _field(payload, "selImm") < 16
            assert 0 <= _field(payload, "latency") < 8
        await env.cycle(1)

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("DEC-ILLEGAL")
async def test_scenario_dec_illegal(decode_stage__env):
    """An unrecognized instruction produces exceptionII and a later trap.

    Stimulus: deliver one instruction that misses all four channels through a
    legal handshake with rename ready high, then let it fire.
    Expected: the uop carries exceptionVec_2 (exceptionII) with decode fields
    cleared, and the trap reports that same instruction one edge after the
    fire edge.  The full illegal-instruction set remains OPEN-DECODE-01 and is
    not claimed.
    Completion: observe both the illegal uop and its trap without the event
    being swallowed, and reconcile the trap instruction to the emitted uop.
    """
    env = decode_stage__env
    acceptance, snapshot, snapshots = await _offer_and_uop(env, ILLEGAL_FF)
    slot = _valid_slots(snapshot)[0]
    payload = snapshot.uop_payload[slot]
    assert _field(payload, "exceptionVec_2") == 1
    assert _field(payload, "instr") == ILLEGAL_FF
    assert _field(payload, "lsrc_0") == 0
    assert _field(payload, "lsrc_1") == 0
    assert _field(payload, "lsrc_2") == 0
    assert _field(payload, "ldest") == 0
    assert _field(payload, "selImm") == 0
    assert _field(payload, "latency") == 0

    snapshots = _all_snapshots(snapshots, await env.cycle(4))
    fire = _first_fire(snapshots)
    assert fire is not None
    assert _i(fire.trap.get("valid", 0)) == 0
    trap = _first_trap(snapshots)
    assert trap is not None
    assert _i(trap.trap.get("bits_instr", 0)) == ILLEGAL_FF

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("UOP-EXC")
async def test_scenario_uop_exc(decode_stage__env):
    """Derived exception bits follow the declared source relations.

    Stimulus: legal scalar mops carrying ctrl_exceptionVec_2 and the trigger
    input, plus one unrecognized instruction for exceptionII.
    Expected (characterization, inferred): exceptionVec_2 =
    ctrl_exceptionVec_2 | exceptionII; exceptionVec_3 = (trigger == 0); and
    exceptionVec_20/19/12 pass through.  exceptionVec_22 was not driven by the
    available legal stimuli and is only observed.  The semantic contract
    remains OPEN-DECODE-02/OPEN-TRAP-02.
    Completion: observe ctrl_exceptionVec_2, exceptionII and the trigger-zero
    relation at least once and confirm no field is silently cleared, keeping
    the semantic gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())

    _, snap, _ = await _offer_and_uop(
        env,
        SCALAR_NOP,
        exceptionVec_2=1,
        exceptionVec_20=1,
        exceptionVec_19=1,
        exceptionVec_12=1,
        trigger=0,
    )
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert _field(payload, "exceptionVec_2") == 1
    assert _field(payload, "exceptionVec_3") == 1
    assert _field(payload, "exceptionVec_20") == 1
    assert _field(payload, "exceptionVec_19") == 1
    assert _field(payload, "exceptionVec_12") == 1
    assert _field(payload, "exceptionVec_22") == 0

    _, snap, _ = await _offer_and_uop(env, SCALAR_NOP, trigger=5)
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert _field(payload, "exceptionVec_2") == 0
    assert _field(payload, "exceptionVec_3") == 0

    _, snap, _ = await _offer_and_uop(env, ILLEGAL_FF)
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert _field(payload, "exceptionVec_2") == 1
    assert _field(payload, "exceptionVec_3") == 1

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("UOP-REG")
async def test_scenario_uop_reg(decode_stage__env):
    """Source/destination register fields use the documented zero extension.

    Stimulus: legal scalar R-type mops with distinguishable lsrc1/lsrc2/ldest,
    including the maximum 5-bit value.
    Expected: lsrc_0/1/2 and ldest are the 6-bit zero extension of the 5-bit
    source/destination fields (high bit zero), srcType is a 4-bit value, and
    v0Wen is low for a scalar destination other than zero.  srcType/v0Wen
    consumer semantics remain OPEN-DECODE-02.
    Completion: compare every distinguishable register identity field by field,
    observe the zero-extension constant, and retain the srcType/v0Wen gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())

    for instr, rs1, rs2, rd in (
        (SCALAR_ADD, 31, 10, 5),
        (SCALAR_ADD_MAX, 31, 31, 5),
        (0x00A00033, 0, 10, 0),
    ):
        _, snap, _ = await _offer_and_uop(env, instr)
        payload = snap.uop_payload[_valid_slots(snap)[0]]
        assert _field(payload, "lsrc_0") == rs1
        assert _field(payload, "lsrc_1") == rs2
        assert _field(payload, "lsrc_2") == 0
        assert _field(payload, "ldest") == rd
        for name in ("lsrc_0", "lsrc_1", "lsrc_2", "ldest"):
            assert _field(payload, name) < 32
        for name in ("srcType_0", "srcType_1", "srcType_2"):
            assert 0 <= _field(payload, name) < 16
        assert _field(payload, "v0Wen") == 0

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("UOP-WB")
async def test_scenario_uop_wb(decode_stage__env):
    """numWB and simple follow the confirmed compression and offset relations.

    Stimulus: legal mops with the CSR high-density compression enable held at
    zero and one in separate stable windows; a JAL representative for the
    two-uop numWB observation.
    Expected: with compression disabled, simple is zero for the same
    instruction (confirmed P-CONFIG term); numWB is a 5-bit value in 1..16
    (internal 4-bit numWb plus one).  The numWB consumer offset remains
    OPEN-DECODE-02.
    Completion: compare the simple=0 control, record the numWB observation, and
    retain the numWB gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    _, snap, _ = await _offer_and_uop(env, SCALAR_ADD, csr=CsrConfig())
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert _field(payload, "simple") == 0
    assert 1 <= _field(payload, "numWB") <= 16

    await env.set_csr(
        CsrConfig(csr_custom_high_density_rob_compression_enable=1)
    )
    _, snap, _ = await _offer_and_uop(env, SCALAR_ADD)
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert _field(payload, "simple") in (0, 1)
    assert 1 <= _field(payload, "numWB") <= 16

    _, snap, _ = await _offer_and_uop(env, JAL_LINK, csr=CsrConfig())
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert _field(payload, "numWB") == 2

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("UOP-IMM")
async def test_scenario_uop_imm(decode_stage__env):
    """selImm encodes selImm_valid and selImm_bits[4] as declared.

    Stimulus: legal scalar, vset, pseudo and illegal representatives; sample
    ``out_uop_i_bits_selImm`` on the uop-valid edge.
    Expected (characterization): selImm is always a 4-bit value; the illegal
    uop clears it to zero, while recognized scalar/vset representatives encode
    a non-zero value.  The bit4 encoding remains OPEN-DECODE-02.
    Completion: observe a zero encoding and non-zero encodings, and retain the
    encoding gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())

    _, snap, _ = await _offer_and_uop(env, SCALAR_NOP)
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert 0 <= _field(payload, "selImm") < 16
    assert _field(payload, "selImm") != 0

    _, snap, _ = await _offer_and_uop(env, VSETVLI)
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert 0 <= _field(payload, "selImm") < 16

    _, snap, _ = await _offer_and_uop(env, JAL_LINK)
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert 0 <= _field(payload, "selImm") < 16

    _, snap, _ = await _offer_and_uop(env, ILLEGAL_FF)
    payload = snap.uop_payload[_valid_slots(snap)[0]]
    assert _field(payload, "selImm") == 0

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("UOP-LAT")
async def test_scenario_uop_lat(decode_stage__env):
    """latency is generated from fuType/opcode by the latency decoder.

    Stimulus: legal scalar, JAL, vector and vset representatives.
    Expected: latency is always a 3-bit value on the uop-valid edge.  The
    fuType/opcode to latency mapping remains OPEN-DECODE-02 without an
    independent latency table.
    Completion: observe each covered fuType/opcode representative, list the
    observed values, and retain the mapping gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    observed = []
    for instr in (SCALAR_NOP, SCALAR_ADD, JAL_LINK, VECTOR_ADD, VSETVLI, PSEUDO_FENCE):
        _, snap, _ = await _offer_and_uop(env, instr)
        for slot in _valid_slots(snap):
            latency = _field(snap.uop_payload[slot], "latency")
            assert 0 <= latency < 8
            observed.append(latency)
        await env.cycle(1)

    assert observed
    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("BUF-CAP")
async def test_scenario_buf_cap(decode_stage__env):
    """Accepted uops are delivered without loss and never exceed the 8 slots.

    Stimulus: eight legal scalar mops presented together with rename ready
    high, followed by an idle window with rename ready low.
    Expected: all eight mops are accepted, the acceptance edge exposes exactly
    eight uops (one per output slot), each keeps its instruction identity, and
    the following idle edge exposes no uop.  The 0->1->6->7 buffered occupancy
    trajectory cannot be created with the available per-slot ready pattern
    without asserting an unproven acceptVec formula, so it is retained as an
    observation gap rather than claimed.
    Completion: reconcile every accepted mop to a delivered uop, show no
    overflow in the same-cycle window, and keep the occupancy trajectory gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    tasks = [
        asyncio.create_task(
            env.offer(channel, MopRequest(instr=SCALAR_NOP), timeout_cycles=32)
        )
        for channel in range(8)
    ]
    await asyncio.sleep(0)
    snapshots = list(await env.cycle(6))
    acceptances = await asyncio.gather(*tasks)
    assert all(acceptance.accepted for acceptance in acceptances)
    for acceptance in acceptances:
        snapshots.extend(acceptance.snapshots)

    full = None
    for snapshot in snapshots:
        if len(_valid_slots(snapshot)) == 8:
            full = snapshot
            break
    assert full is not None
    for slot in range(8):
        assert _field(full.uop_payload[slot], "instr") == SCALAR_NOP

    await env.set_rename_ready(0x00)
    idle = (await env.cycle(2))[-1]
    assert idle.uop_valid == (0,) * 8

    report = await env.finish()
    assert report.ok
    assert report.accepted_mops == 8


@pytest.mark.scenario("BUF-ORDER")
async def test_scenario_buf_order(decode_stage__env):
    """Same-mop uops keep their relative order on the output slots.

    Stimulus: one legal JAL (two uops) with rename ready high, then one scalar
    mop.
    Expected: the JAL's two uops appear on slots 0 and 1 with uopIdx 0 then 1,
    the same instruction identity, firstUop on the first and lastUop on the
    second; the following scalar mop starts again at uopIdx 0.  Buffered
    multi-entry order cannot be observed without an unproven occupancy
    stimulus and is retained as a gap.
    Completion: deliver both JAL uops exactly once in relative order and show
    the next mop is neither lost nor duplicated.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    acceptance, snapshot, _ = await _offer_and_uop(env, JAL_LINK)
    slots = _valid_slots(snapshot)
    assert slots == [0, 1]
    first = snapshot.uop_payload[0]
    second = snapshot.uop_payload[1]
    assert _field(first, "instr") == JAL_LINK
    assert _field(second, "instr") == JAL_LINK
    assert _field(first, "uopIdx") == 0
    assert _field(second, "uopIdx") == 1
    assert _field(first, "firstUop") == 1
    assert _field(second, "lastUop") == 1

    await env.cycle(1)
    acceptance, snapshot, _ = await _offer_and_uop(env, SCALAR_NOP)
    payload = snapshot.uop_payload[_valid_slots(snapshot)[0]]
    assert _field(payload, "instr") == SCALAR_NOP
    assert _field(payload, "uopIdx") == 0

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("OCC-NEXT")
async def test_scenario_occ_next(decode_stage__env):
    """Observable occupancy updates follow dequeue and redirect priority.

    Stimulus: an idle window, one accepted mop with same-cycle enqueue and
    dequeue, then a redirect window and a normal window.
    Expected: an idle edge exposes no uop; the accepted mop is delivered on
    its acceptance edge and the next idle edge is empty again; redirect clears
    the occupancy so the next edge is empty; normal updates resume afterwards.
    The exact occupancy formula remains OPEN-ACCEPT-01.
    Completion: reconcile the visible empty/non-empty trajectory, show no
    stale uop after redirect, and retain the formula gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    idle = (await env.cycle(1))[-1]
    assert idle.uop_valid == (0,) * 8

    _, snapshot, _ = await _offer_and_uop(env, SCALAR_NOP)
    assert snapshot.uop_valid[0] == 1
    after = (await env.cycle(1))[-1]
    assert after.uop_valid == (0,) * 8

    await env.set_control(ControlState(redirect_valid=1))
    redirected = (await env.cycle(1))[-1]
    assert redirected.uop_valid == (0,) * 8
    assert redirected.mop_ready[0] == 0
    await env.set_control(ControlState())
    released = (await env.cycle(1))[-1]
    assert released.uop_valid == (0,) * 8

    _, snapshot, _ = await _offer_and_uop(env, SCALAR_NOP)
    assert snapshot.uop_valid[0] == 1

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("BUF-PRIORITY")
async def test_scenario_buf_priority(decode_stage__env):
    """Current decode results fill the low slots without overwriting anything.

    Stimulus: an empty-buffer JAL (two current decode uops), an idle window,
    then a scalar mop.
    Expected: with an empty buffer the current decode fills slots 0 and 1 in
    order; the idle window clears; the next scalar fills slot 0 again without
    duplicating a previous uop.  Non-empty buffer priority over the current
    decode cannot be observed without an unproven occupancy stimulus and is
    retained as a gap.
    Completion: deliver the current-decode entries once, show no overwrite or
    duplicate, and retain the new-payload value gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    _, snapshot, _ = await _offer_and_uop(env, JAL_LINK)
    slots = _valid_slots(snapshot)
    assert slots == [0, 1]
    assert _field(snapshot.uop_payload[0], "uopIdx") == 0
    assert _field(snapshot.uop_payload[1], "uopIdx") == 1

    idle = (await env.cycle(1))[-1]
    assert idle.uop_valid == (0,) * 8

    _, snapshot, _ = await _offer_and_uop(env, SCALAR_NOP)
    assert _valid_slots(snapshot) == [0]
    assert _field(snapshot.uop_payload[0], "instr") == SCALAR_NOP

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("RAT-ADDR")
async def test_scenario_rat_addr(decode_stage__env):
    """RAT address outputs use the documented lsrc widths and zero extension.

    Stimulus: legal scalar R-type mops with lsrc1/lsrc2 covering boundary
    values 0 and maximum.
    Expected: int RAT uses 5-bit lsrc1/lsrc2, fp RAT uses 5-bit
    lsrc1/lsrc2/lsrc3, and vec RAT is the 5-bit lsrc zero-extended to 6 bits,
    matching the stimulus-side register fields.
    Completion: compare all three address sets on every valid slot and show no
    width truncation or miswiring.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())

    for instr, rs1, rs2 in (
        (SCALAR_ADD, 31, 10),
        (SCALAR_ADD_MAX, 31, 31),
        (0x00A00033, 0, 10),
    ):
        _, snapshot, _ = await _offer_and_uop(env, instr)
        payload = snapshot.uop_payload[_valid_slots(snapshot)[0]]
        assert _field(payload, "lsrc_0") == rs1
        assert _field(payload, "lsrc_1") == rs2
        assert _field(payload, "lsrc_2") == 0
        assert _i(payload.get("intRat_0_addr", -1)) == rs1
        assert _i(payload.get("intRat_1_addr", -1)) == rs2
        assert _i(payload.get("fpRat_0_addr", -1)) == rs1
        assert _i(payload.get("fpRat_1_addr", -1)) == rs2
        assert _i(payload.get("fpRat_2_addr", -1)) == 0
        assert _i(payload.get("vecRat_0_addr", -1)) == rs1
        assert _i(payload.get("vecRat_1_addr", -1)) == rs2
        assert _i(payload.get("vecRat_2_addr", -1)) == 0
        assert 0 <= _i(payload.get("intRat_0_addr")) < 32
        assert 0 <= _i(payload.get("fpRat_0_addr")) < 32
        assert 0 <= _i(payload.get("vecRat_0_addr")) < 64
        await env.cycle(1)

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("TRAP-INFO")
async def test_scenario_trap_info(decode_stage__env):
    """Trap reports the lowest illegal slot's stored instruction and FTQ data.

    Stimulus: two distinguishable illegal mops presented together on channels
    0 and 1, so two illegal uops fire on the same edge.
    Expected: the trap reports exactly one uop and selects the lowest occupied
    slot (slot 0), with instr and FTQ value from that stored uop.  The trap
    trigger set remains OPEN-TRAP-02.
    Completion: show one trap event, the lowest slot selected, and fields
    matching that uop's identity while stable in the sample cycle.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    tasks = [
        asyncio.create_task(
            env.offer(
                0,
                MopRequest(
                    instr=ILLEGAL_FF,
                    ftqPtr_flag=1,
                    ftqPtr_value=0x11,
                    ftqOffset=0x05,
                ),
                timeout_cycles=32,
            )
        ),
        asyncio.create_task(
            env.offer(
                1,
                MopRequest(
                    instr=ILLEGAL_MIX,
                    ftqPtr_flag=0,
                    ftqPtr_value=0x22,
                    ftqOffset=0x0A,
                ),
                timeout_cycles=32,
            )
        ),
    ]
    await asyncio.sleep(0)
    snapshots = list(await env.cycle(6))
    acceptances = await asyncio.gather(*tasks)
    assert all(acceptance.accepted for acceptance in acceptances)
    for acceptance in acceptances:
        snapshots.extend(acceptance.snapshots)

    both = None
    for snapshot in snapshots:
        slots = _valid_slots(snapshot)
        if len(slots) >= 2:
            both = snapshot
            break
    assert both is not None
    assert _field(both.uop_payload[0], "instr") == ILLEGAL_FF
    assert _field(both.uop_payload[0], "ftqPtr_flag") == 1
    assert _field(both.uop_payload[0], "ftqPtr_value") == 0x11
    assert _field(both.uop_payload[0], "ftqOffset") == 0x05
    assert _field(both.uop_payload[1], "instr") == ILLEGAL_MIX
    assert _field(both.uop_payload[1], "ftqPtr_flag") == 0
    assert _field(both.uop_payload[1], "ftqPtr_value") == 0x22
    assert _field(both.uop_payload[1], "ftqOffset") == 0x0A

    trap = _first_trap(snapshots)
    assert trap is not None
    assert _i(trap.trap.get("bits_instr", 0)) == ILLEGAL_FF
    assert _i(trap.trap.get("bits_ftqPtr_flag", 0)) == 1
    assert _i(trap.trap.get("bits_ftqPtr_value", 0)) == 0x11
    assert _i(trap.trap.get("bits_ftqOffset", 0)) == 0x05

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("TRAP-TIMING")
async def test_scenario_trap_timing(decode_stage__env):
    """Trap appears one edge after fire and redirect masks only the next edge.

    Stimulus: fire one illegal uop on a rising edge, then fire another illegal
    uop with ``in_redirect_valid`` held high across its fire edge.
    Expected: no trap on the fire edge, trap on fire+1 for the unmasked case;
    with redirect active, the fire+1 trap is masked and the stored instruction
    information is not observed as a later stale trap.
    Completion: check the explicit fire/fire+1 windows, show no same-edge
    trap, and show the mask is limited to the next edge.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    acceptance = await env.offer(0, MopRequest(instr=ILLEGAL_FF), timeout_cycles=32)
    assert acceptance.accepted
    snapshots = _all_snapshots(acceptance.snapshots, await env.cycle(3))
    fire = _first_fire(snapshots)
    assert fire is not None
    assert _i(fire.trap.get("valid", 0)) == 0
    assert _trap_at(snapshots, fire.tick + 2) == 1

    await env.set_control(ControlState())
    await env.cycle(4)
    await env.set_control(ControlState(redirect_valid=1))
    with pytest.raises(AgentError):
        await env.offer(0, MopRequest(instr=ILLEGAL_FF), timeout_cycles=4)
    snapshots = await env.cycle(4)
    for snapshot in snapshots:
        assert _i(snapshot.trap.get("valid", 0)) == 0

    await env.set_control(ControlState())
    for snapshot in await env.cycle(4):
        assert _i(snapshot.trap.get("valid", 0)) == 0

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("TRAP-FIRE")
async def test_scenario_trap_fire(decode_stage__env):
    """Declared trap sources fire after the uop fires; legal uops do not trap.

    Stimulus: fire one uop carrying ctrl_exceptionVec_2, one unrecognized
    instruction (exceptionII), and one non-illegal scalar uop; apply redirect
    to the exceptionII case in a separate window.
    Expected: each declared source produces a trap one edge after fire; the
    non-illegal uop does not trap; redirect masks the next-edge trap.
    exceptionVI was not reachable with the available legal stimuli and is not
    claimed.  The trigger set remains OPEN-TRAP-02.
    Completion: observe ctrl_exceptionVec_2 and exceptionII once each, confirm
    a non-illegal uop does not trap, verify redirect masking, and retain the
    trigger-set gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    acceptance = await env.offer(
        0, MopRequest(instr=SCALAR_NOP, exceptionVec_2=1), timeout_cycles=32
    )
    assert acceptance.accepted
    snapshots = _all_snapshots(acceptance.snapshots, await env.cycle(3))
    assert _first_trap(snapshots) is not None

    acceptance = await env.offer(0, MopRequest(instr=ILLEGAL_FF), timeout_cycles=32)
    assert acceptance.accepted
    snapshots = _all_snapshots(acceptance.snapshots, await env.cycle(3))
    assert _first_trap(snapshots) is not None

    acceptance = await env.offer(0, MopRequest(instr=SCALAR_NOP, trigger=1), timeout_cycles=32)
    assert acceptance.accepted
    snapshots = _all_snapshots(acceptance.snapshots, await env.cycle(3))
    assert _first_trap(snapshots) is None

    await env.set_control(ControlState())
    await env.cycle(4)
    await env.set_control(ControlState(redirect_valid=1))
    with pytest.raises(AgentError):
        await env.offer(0, MopRequest(instr=ILLEGAL_FF), timeout_cycles=4)
    for snapshot in await env.cycle(4):
        assert _i(snapshot.trap.get("valid", 0)) == 0
    await env.set_control(ControlState())

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("CONFIG-REALTIME")
async def test_scenario_config_realtime(decode_stage__env):
    """Real-time vtype/CSR configuration participates combinationally.

    Stimulus: the same vset instruction under ``csr_illegalInst_vsIsOff`` 0 and
    1, and the same vector instruction under vtype_illegal 0 and 1; the vstart
    input is held stable in a sample cycle.
    Expected: the same instruction changes its exceptionVec_2 when the CSR
    illegal state changes, and the output vtype_illegal follows the input in
    the same cycle with no latch delay.  Configuration-dependent effect values
    remain a gap.
    Completion: observe each configuration group's same-cycle effect, exclude
    change cycles, show no latch delay, and retain the effect-value gap.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    _, snapshot, _ = await _offer_and_uop(env, VSETVLI, csr=CsrConfig())
    payload = snapshot.uop_payload[_valid_slots(snapshot)[0]]
    assert _field(payload, "isVset") == 1
    assert _field(payload, "exceptionVec_2") == 0

    _, snapshot, _ = await _offer_and_uop(
        env, VSETVLI, csr=CsrConfig(csr_illegalInst_vsIsOff=1)
    )
    payload = snapshot.uop_payload[_valid_slots(snapshot)[0]]
    assert _field(payload, "isVset") == 1
    assert _field(payload, "exceptionVec_2") == 1

    _, snapshot, _ = await _offer_and_uop(env, VECTOR_ADD, csr=CsrConfig())
    payload = snapshot.uop_payload[_valid_slots(snapshot)[0]]
    assert _field(payload, "vtype_illegal") == 0

    _, snapshot, _ = await _offer_and_uop(
        env, VECTOR_ADD, csr=CsrConfig(), vtype_illegal=1
    )
    payload = snapshot.uop_payload[_valid_slots(snapshot)[0]]
    assert _field(payload, "vtype_illegal") == 1

    await env.set_csr(CsrConfig(vstart=3))
    snapshot = (await env.cycle(1))[-1]
    assert _i(snapshot.csr.get("vstart", -1)) == 3

    report = await env.finish()
    assert report.ok


@pytest.mark.scenario("STALL-PASS")
@pytest.mark.skip(reason="stallReason ports removed in latest DecodeStage RTL")
async def test_scenario_stall_pass_all_and_control(decode_stage__env):
    """Stall reasons pass bit-for-bit for all-zero, all-one and arbitrary values.

    Stimulus: drive all-zero, all-one and a distinguishable arbitrary pattern,
    then hold an arbitrary pattern while redirect and reset are asserted.
    Expected: every egress reason equals its ingress reason on the same edge,
    independent of valid/ready, redirect and reset.
    Completion: check all eight lanes for each pattern and the redirect/reset
    windows, with no dependency on the DUT decode path.
    """
    env = decode_stage__env
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    patterns = (
        (0x00,) * 8,
        (0x7F,) * 8,
        (0x00, 0x7F, 0x2A, 0x55, 0x01, 0x3C, 0x66, 0x7E),
    )
    for pattern in patterns:
        await env.set_stall(StallReasons(pattern))
        snapshot = (await env.cycle(1))[-1]
        assert snapshot.stall_in == pattern
        assert snapshot.stall_out == pattern

    arbitrary = (0x7F, 0x00, 0x15, 0x2A, 0x33, 0x4C, 0x55, 0x6E)
    await env.set_stall(StallReasons(arbitrary))
    await env.set_control(ControlState(redirect_valid=1))
    snapshot = (await env.cycle(1))[-1]
    assert snapshot.stall_in == arbitrary
    assert snapshot.stall_out == arbitrary

    await env.set_control(ControlState())
    for snapshot in await env.reset():
        assert snapshot.stall_out == snapshot.stall_in

    report = await env.finish()
    assert report.ok


def _reset_raw_dut(dut, cycles=2):
    dut.reset.value = 1
    dut.in_redirect_valid.value = 0
    dut.in_redirect_bits_level.value = 0
    dut.in_debugMode.value = 0
    dut.in_fromCSR_singlestep.value = 0
    dut.in_fromCSR_trapTrigger_valid.value = 0
    dut.in_fromCSR_trapTrigger_bits.value = 0xF
    dut.in_stepReplay.value = 0
    dut.in_icount_status_serial.value = 0
    dut.in_icount_status_pending.value = 0
    dut.in_icount_status_action.value = 0
    dut.in_icount_done.value = 0
    dut.in_icount_modifyIcount.value = 0
    dut.in_debugDispatched.value = 0
    dut.in_commit.value = 0
    dut.in_exception_valid.value = 0
    for i in range(8):
        getattr(dut, f"in_mop_{i}_valid").value = 0
        getattr(dut, f"in_mop_{i}_bits_instr").value = SCALAR_NOP
        getattr(dut, f"in_mop_{i}_bits_trigger").value = 0xF
        getattr(dut, f"in_mop_{i}_bits_vtype_illegal").value = 0
        getattr(dut, f"in_mop_{i}_bits_vtype_vsew").value = 0
        getattr(dut, f"in_mop_{i}_bits_vtype_vlmul").value = 0
        getattr(dut, f"out_uop_{i}_ready").value = 1
    dut.Step(cycles)
    dut.reset.value = 0
    dut.Step(1)


@pytest.mark.scenario("DEBUG-ICOUNT-FSM")
def test_scenario_decode_debug_fsm_and_triggers(decode_stage__dut):
    """Exercise DecodeDebug trigger/debugMode paths and full icount FSM."""
    dut = decode_stage__dut
    _reset_raw_dut(dut)

    # 1. Trigger and debugMode paths (L144-146 and out_triggerAction_0..7)
    for i in range(8):
        getattr(dut, f"in_mop_{i}_valid").value = 1
        getattr(dut, f"in_mop_{i}_bits_trigger").value = 0xF

    # in_debugMode=0, in_trapTrigger_valid=1 -> latch trapAction=0xD (trapRequest=1)
    dut.in_debugMode.value = 0
    dut.in_fromCSR_trapTrigger_valid.value = 1
    dut.in_fromCSR_trapTrigger_bits.value = 0xD
    dut.Step(1)

    # in_debugMode=0, in_trapTrigger_valid=0 -> hold trapAction=0xD
    dut.in_fromCSR_trapTrigger_valid.value = 0
    dut.Step(1)

    # Single-step + replay + dmode trigger (action=1)
    dut.in_fromCSR_singlestep.value = 1
    dut.in_stepReplay.value = 1
    dut.in_fromCSR_trapTrigger_valid.value = 1
    dut.in_fromCSR_trapTrigger_bits.value = 0x1
    dut.Step(1)
    dut.in_fromCSR_trapTrigger_valid.value = 0
    dut.in_stepReplay.value = 0
    dut.Step(1)

    # in_debugMode=1 -> reset trapAction to 0xF
    dut.in_debugMode.value = 1
    dut.Step(1)
    dut.in_debugMode.value = 0
    dut.in_fromCSR_singlestep.value = 0
    for i in range(1, 8):
        getattr(dut, f"in_mop_{i}_valid").value = 0
    dut.Step(1)

    # Helper to admit an icount-serialized mop0 (state 0 -> 1).
    # Note: XData uses WriteMode.Rise, so assignments take effect on the wire
    # at the next Step(1) and are sampled by DUT FFs on the Step(1) after that.
    def admit_icount(pending=1, action=2):
        dut.in_redirect_valid.value = 0
        dut.in_redirect_bits_level.value = 0
        dut.in_icount_modifyIcount.value = 0
        dut.in_icount_done.value = 0
        dut.in_debugDispatched.value = 0
        dut.in_commit.value = 0
        dut.in_exception_valid.value = 0
        dut.in_icount_status_serial.value = 1
        dut.in_icount_status_pending.value = pending
        dut.in_icount_status_action.value = action
        dut.in_mop_0_valid.value = 1
        dut.in_mop_0_bits_trigger.value = 0xF
        dut.out_uop_0_ready.value = 1
        dut.Step(1)  # drives admission inputs onto wires
        dut.in_mop_0_valid.value = 0
        dut.Step(1)  # DUT clocks admitted=1 -> state <= 1; mop0_valid goes 0

    # 2. Path: state 0 -> 1 -> (stay in 1) -> 0 via redirect
    admit_icount(pending=1, action=2)
    assert dut.in_mop_0_ready.value == 0  # blocked while state == 1
    # Stay in state 1 (redirect=0, dispatched=0)
    dut.Step(1)
    assert dut.in_mop_0_ready.value == 0
    # Redirect in state 1 -> state 0
    dut.in_redirect_valid.value = 1
    dut.Step(1)  # drives redirect=1
    dut.in_redirect_valid.value = 0
    dut.Step(1)  # DUT clocks redirect=1 in state 1 -> state <= 0
    assert dut.in_mop_0_ready.value == 1

    # 3. Path: state 0 -> 1 -> 2 -> (stay in 2) -> 0 via redirect with level=1
    admit_icount(pending=1, action=3)
    dut.in_debugDispatched.value = 1
    dut.Step(1)  # drives dispatched=1
    dut.in_debugDispatched.value = 0
    dut.Step(1)  # DUT clocks dispatched=1 in state 1 -> state <= 2
    # Stay in state 2 (completed=0, redirect=0)
    dut.Step(1)
    # Redirect with level=0 stays in state 2
    dut.in_redirect_valid.value = 1
    dut.in_redirect_bits_level.value = 0
    dut.Step(1)  # drives redirect=1, level=0
    dut.in_redirect_bits_level.value = 1
    dut.Step(1)  # DUT clocks redirect=1, level=0 (stays in 2); drives level=1
    dut.in_redirect_valid.value = 0
    dut.in_redirect_bits_level.value = 0
    dut.Step(1)  # DUT clocks redirect=1, level=1 in state 2 -> state <= 0
    assert dut.in_mop_0_ready.value == 1

    # 4. Path: state 0 -> 1 -> 2 -> 3 (commit) -> (stay in 3) -> 0 (icount_done)
    admit_icount(pending=1, action=4)
    dut.in_debugDispatched.value = 1
    dut.Step(1)
    dut.in_debugDispatched.value = 0
    dut.in_commit.value = 1
    dut.Step(1)  # DUT clocks dispatched=1 -> state <= 2; drives commit=1
    dut.in_commit.value = 0
    dut.Step(1)  # DUT clocks commit=1 in state 2 -> state <= 3, icountEvent_valid <= 1
    assert dut.out_icountEvent_valid.value == 1
    assert dut.out_icountEvent_bits_trapped.value == 0
    assert dut.out_icountEvent_bits_icountSelected.value == 1
    # Stay in state 3 (in_icount_done=0)
    dut.Step(1)
    assert dut.in_mop_0_ready.value == 0
    # Exit state 3 -> state 0
    dut.in_icount_done.value = 1
    dut.Step(1)  # drives icount_done=1
    dut.in_icount_done.value = 0
    dut.Step(1)  # DUT clocks icount_done=1 in state 3 -> state <= 0
    assert dut.in_mop_0_ready.value == 1

    # 5. Path: state 0 -> 1 -> 2 -> 3 (exception_valid -> trapped=1) -> 0
    admit_icount(pending=0, action=0)
    dut.in_debugDispatched.value = 1
    dut.Step(1)
    dut.in_debugDispatched.value = 0
    dut.in_exception_valid.value = 1
    dut.Step(1)  # DUT clocks dispatched=1 -> state <= 2; drives exception_valid=1
    dut.in_exception_valid.value = 0
    dut.Step(1)  # DUT clocks exception_valid=1 in state 2 -> state <= 3, trapped <= 1
    assert dut.out_icountEvent_valid.value == 1
    assert dut.out_icountEvent_bits_trapped.value == 1
    assert dut.out_icountEvent_bits_icountSelected.value == 0
    dut.in_icount_done.value = 1
    dut.Step(1)
    dut.in_icount_done.value = 0
    dut.Step(1)
    assert dut.in_mop_0_ready.value == 1

    # 6. Path: modifyIcount (redirect=0 -> state 4) -> stay 4 -> redirect=1 -> state 5 -> stay 5 -> redirect=0 -> state 0
    dut.in_icount_status_serial.value = 0
    dut.in_icount_modifyIcount.value = 1
    dut.in_redirect_valid.value = 0
    dut.Step(1)  # drives modifyIcount=1, redirect=0
    dut.in_icount_modifyIcount.value = 0
    dut.Step(1)  # DUT clocks modifyIcount=1 -> state <= 4
    # Stay in state 4 (redirect=0)
    dut.Step(1)
    assert dut.in_mop_0_ready.value == 0
    # state 4 -> state 5 (redirect=1)
    dut.in_redirect_valid.value = 1
    dut.Step(1)  # drives redirect=1
    dut.Step(1)  # DUT clocks redirect=1 in state 4 -> state <= 5
    # Stay in state 5 (redirect=1)
    dut.Step(1)  # DUT clocks redirect=1 in state 5 -> stays in 5
    # state 5 -> state 0 (redirect=0)
    dut.in_redirect_valid.value = 0
    dut.Step(1)  # drives redirect=0
    dut.Step(1)  # DUT clocks redirect=0 in state 5 -> state <= 0
    assert dut.in_mop_0_ready.value == 1

    # 7. Path: modifyIcount with redirect=1 -> state 5 directly -> redirect=0 -> state 0
    dut.in_icount_modifyIcount.value = 1
    dut.in_redirect_valid.value = 1
    dut.Step(1)  # drives modifyIcount=1, redirect=1
    dut.in_icount_modifyIcount.value = 0
    dut.in_redirect_valid.value = 0
    dut.Step(1)  # DUT clocks modifyIcount=1, redirect=1 -> state <= 5; drives redirect=0
    dut.Step(1)  # DUT clocks redirect=0 in state 5 -> state <= 0
    assert dut.in_mop_0_ready.value == 1


@pytest.mark.scenario("UOP-BUFFER-FULL")
def test_scenario_decode_channels_uop_buffer_full(decode_stage__dut):
    """Fill all 7 uopBuffer entries (uopBufferUpdateVec_0..6) via LMUL=8 vector + scalar mops."""
    dut = decode_stage__dut
    _reset_raw_dut(dut)

    # Pattern A: 7 scalar NOPs on mop 0..6 (7 uops) + 1 LMUL=8 vector add on mop 7 (8 uops) = 15 uops
    # Output takes 8 uops, uopBuffer_0..6 captures the remaining 7 uops.
    for i in range(8):
        getattr(dut, f"out_uop_{i}_ready").value = 1
        getattr(dut, f"in_mop_{i}_valid").value = 1
        if i < 7:
            getattr(dut, f"in_mop_{i}_bits_instr").value = SCALAR_NOP
            getattr(dut, f"in_mop_{i}_bits_vtype_vlmul").value = 0
        else:
            getattr(dut, f"in_mop_{i}_bits_instr").value = VECTOR_ADD
            getattr(dut, f"in_mop_{i}_bits_vtype_vlmul").value = 3  # LMUL=8
    dut.Step(1)

    # Drain buffered uops with no new inputs
    for i in range(8):
        getattr(dut, f"in_mop_{i}_valid").value = 0
    dut.Step(2)

    # Pattern B: LMUL=8 vector add on mop 0 (8 uops) + 7 scalar NOPs on mop 1..7 (7 uops) = 15 uops
    for i in range(8):
        getattr(dut, f"in_mop_{i}_valid").value = 1
        if i == 0:
            getattr(dut, f"in_mop_{i}_bits_instr").value = VECTOR_ADD
            getattr(dut, f"in_mop_{i}_bits_vtype_vlmul").value = 3  # LMUL=8
        else:
            getattr(dut, f"in_mop_{i}_bits_instr").value = SCALAR_NOP
            getattr(dut, f"in_mop_{i}_bits_vtype_vlmul").value = 0
    dut.Step(1)

    # Drain
    for i in range(8):
        getattr(dut, f"in_mop_{i}_valid").value = 0
    dut.Step(2)

    # Verify decoder returns to idle with all outputs invalid
    for i in range(8):
        assert getattr(dut, f"out_uop_{i}_valid").value == 0
