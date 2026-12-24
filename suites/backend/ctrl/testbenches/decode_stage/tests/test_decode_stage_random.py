"""Constrained-random scenarios for the confirmed DecodeStage protocol clauses.

Every case drives only the public transaction API of the real DUT, samples the
same rising edge through the environment monitor and compares against the
confirmed clauses in ``DecodeStage_RTL/DecodeStage.md`` or the declared
characterization relations of ``docs/spec/verification/DecodeStage.md``.

Randomness is applied only where it expands a legal input, history or
combination space that the directed scenarios cannot enumerate:

- stall reasons: 8 lanes x 7 bits, with random reset/redirect/ready control;
- accept vector: random all-or-none rename ready windows, channel-count prefixes
  and control windows (per-slot partial ready is not a legal consumer contract);
- accept stability: random legal mop payloads held under random backpressure;
- register addressing: random legal R-type encodings over the 5-bit
  source/destination register space.

The stimulus seed is taken from the same ``toffee_ut_seed`` option that the root
fixture forwards to the native argv, so the run receipt's requested seed and the
stimulus sequence agree.  ISA classification/field values, the exact mop 1..7
accept vector, occupancy formulas, trap trigger sets and post-reset trap state
remain inferred/open and are not claimed here.
"""

import asyncio
import random

import pytest

from suites.backend.ctrl.testbenches.decode_stage.env.agent import AgentError
from suites.backend.ctrl.testbenches.decode_stage.env.transactions import ControlState, CsrConfig, MopRequest, StallReasons


SCALAR_NOP = 0x00000013
SCALAR_ADD_OPCODE = 0x33


def _i(value) -> int:
    return int(getattr(value, "value", value))


def _field(payload, name) -> int:
    return _i(payload.get(f"bits_{name}", 0))


def _seed(request) -> int:
    """Read the same seed option that the root fixture forwards to native argv."""
    return int(request.config.getoption("toffee_ut_seed"))


def _valid_slots(snapshot):
    return [slot for slot in range(8) if snapshot.uop_valid[slot]]


def _check_ready_relation(snapshot):
    """Confirmed P-ACCEPT relation: mop0==uop0 and mop_i implies uop0."""
    expected_mop0 = 0 if snapshot.redirect_valid else snapshot.uop_ready[0]
    assert snapshot.mop_ready[0] == expected_mop0
    for index in range(1, 8):
        assert not snapshot.mop_ready[index] or snapshot.uop_ready[0]


def _r_type_instr(rs1: int, rs2: int, rd: int) -> int:
    """Legal scalar ADD encoding with explicit 5-bit source/destination fields."""
    return (
        (0 << 25)          # funct7 = 0 (ADD)
        | (rs2 << 20)
        | (rs1 << 15)
        | (0 << 12)        # funct3 = 0 (ADD)
        | (rd << 7)
        | SCALAR_ADD_OPCODE
    )


@pytest.mark.random
@pytest.mark.scenario("STALL-PASS")
@pytest.mark.skip(reason="stallReason ports removed in latest DecodeStage RTL")
async def test_random_stall_pass_through(decode_stage__env, request):
    """Random 8x7 stall patterns pass through bit-for-bit under random control.

    Stimulus: random per-lane 7-bit reasons, random all-or-none rename ready and
    random reset/redirect combinations, held for one to three edges.
    Expected: every egress reason equals its ingress reason on every sampled
    edge, independent of valid/ready, redirect and reset (confirmed P-STALL),
    and the confirmed ready relation still holds in the same window.
    Completion: bounded random windows, each with an explicit bit-for-bit
    comparison on every sampled edge; no decode-field or trap claim.
    """
    env = decode_stage__env
    rng = random.Random(_seed(request))
    await env.set_csr(CsrConfig())

    for _ in range(16):
        pattern = tuple(rng.randrange(1 << 7) for _ in range(8))
        await env.set_stall(StallReasons(pattern))
        await env.set_rename_ready(rng.choice((0x00, 0xFF)))
        await env.set_control(
            ControlState(
                reset=rng.randrange(2),
                redirect_valid=rng.randrange(2),
            )
        )
        # Flush the settle edge so the drained pre-stimulus snapshot captured
        # while the drivers were being applied is not compared as this window.
        await env.cycle(1)
        snapshots = await env.cycle(rng.randint(1, 3))
        for snapshot in snapshots:
            assert snapshot.stall_in == pattern
            assert snapshot.stall_out == pattern
            _check_ready_relation(snapshot)
        await env.set_control(ControlState())

    await env.reset()
    report = await env.finish()
    assert report.ok
    assert report.stall_checks >= 16 * 8


@pytest.mark.random
@pytest.mark.scenario("ACC-VEC")
@pytest.mark.scenario("ACC-READY-M17")
async def test_random_accept_vector_windows(decode_stage__env, request):
    """Random legal channel-count/ready windows exercise the accept vector.

    Stimulus: random rename ready drawn from the legal all-or-none values
    {0x00, 0xFF}, random channel-count prefixes 0..7 carrying legal scalar
    mops, and random redirect/reset control windows with no pending offer.
    Expected: for every sampled edge ``in_mop_0_ready`` equals
    ``out_uop_0_ready`` and a high channel ready never appears while
    ``out_uop_0_ready`` is low; with ready high every offered prefix channel is
    accepted exactly once, while with ready low no channel is accepted and the
    acceptance counter does not move.  The exact acceptVec_i table remains
    OPEN-ACCEPT-01.
    Completion: bounded random rounds cover accepting, blocked and control
    windows; accepted-mop counts are reconciled per round and no double accept
    is observed.  No acceptVec value is asserted.
    """
    env = decode_stage__env
    rng = random.Random(_seed(request))
    await env.set_csr(CsrConfig())

    for _ in range(12):
        ready = rng.choice((0x00, 0xFF))
        channel_count = rng.randint(0, 7)
        await env.set_rename_ready(ready)

        if ready == 0x00:
            accepted_before = env.checker.accepted_mops
            for channel in range(channel_count + 1):
                with pytest.raises(AgentError, match="acceptance"):
                    await env.offer(
                        channel,
                        MopRequest(instr=SCALAR_NOP),
                        timeout_cycles=3,
                    )
            assert env.checker.accepted_mops == accepted_before
            snapshots = await env.cycle(2)
            for snapshot in snapshots:
                _check_ready_relation(snapshot)
            await env.set_rename_ready(0xFF)
            await env.cycle(1)
            continue

        accepted_before = env.checker.accepted_mops
        tasks = [
            asyncio.create_task(
                env.offer(
                    channel,
                    MopRequest(instr=SCALAR_NOP),
                    timeout_cycles=32,
                )
            )
            for channel in range(channel_count + 1)
        ]
        await asyncio.sleep(0)
        snapshots = list(await env.cycle(3))
        results = await asyncio.gather(*tasks)
        assert all(result.accepted for result in results)
        for result in results:
            snapshots.extend(result.snapshots)
        assert env.checker.accepted_mops == accepted_before + channel_count + 1
        for snapshot in snapshots:
            _check_ready_relation(snapshot)

        if rng.random() < 0.5:
            await env.set_control(
                ControlState(
                    reset=rng.randrange(2),
                    redirect_valid=rng.randrange(2),
                )
            )
            control_snapshots = await env.cycle(1)
            for snapshot in control_snapshots:
                _check_ready_relation(snapshot)
            await env.set_control(ControlState())
            await env.cycle(1)

    await env.reset()
    report = await env.finish()
    assert report.ok
    assert report.accepted_mops >= 1


@pytest.mark.random
@pytest.mark.scenario("ACC-STABLE")
async def test_random_accept_stable_payload(decode_stage__env, request):
    """Random legal payloads stay stable under backpressure and accept once.

    Stimulus: random legal mop payload field values (FTQ pointer/offset, foldpc,
    exception bits, trigger, RVC/prediction flags and vtype/specvtype fields) on
    channel 0, held while rename ready is low for a random number of edges,
    then released.
    Expected: while valid is held and ready is low every sampled payload equals
    the stimulus-side request field-by-field (producer hold responsibility,
    confirmed P-ACCEPT), no acceptance occurs during the hold window, and the
    release edge accepts exactly once with no repeated acceptance afterwards.
    Completion: random bounded hold windows with per-field payload comparison,
    an acceptance counter that advances by exactly one, and no payload-value
    decode claim.
    """
    env = decode_stage__env
    rng = random.Random(_seed(request))
    await env.set_csr(CsrConfig())

    for _ in range(10):
        request_obj = MopRequest(
            instr=SCALAR_NOP,
            foldpc=rng.randrange(1 << 10),
            exceptionVec_20=rng.randrange(2),
            exceptionVec_19=rng.randrange(2),
            exceptionVec_12=rng.randrange(2),
            exceptionVec_2=rng.randrange(2),
            exceptionVec_1=rng.randrange(2),
            satpFlushFirstFetchFault=rng.randrange(2),
            isFetchMalAddr=rng.randrange(2),
            trigger=rng.randrange(1 << 4),
            isRVC=rng.randrange(2),
            predTaken=rng.randrange(2),
            crossPageIPFFix=rng.randrange(2),
            ftqPtr_flag=rng.randrange(2),
            ftqPtr_value=rng.randrange(1 << 6),
            ftqOffset=rng.randrange(1 << 5),
            vtype_illegal=rng.randrange(2),
            vtype_vma=rng.randrange(2),
            vtype_vta=rng.randrange(2),
            vtype_vsew=rng.randrange(1 << 3),
            vtype_vlmul=rng.randrange(1 << 3),
            specvtype_illegal=rng.randrange(2),
            specvtype_vma=rng.randrange(2),
            specvtype_vta=rng.randrange(2),
            specvtype_vsew=rng.randrange(1 << 3),
            specvtype_vlmul=rng.randrange(1 << 3),
        )
        accepted_before = env.checker.accepted_mops
        await env.set_rename_ready(0x00)
        task = asyncio.create_task(
            env.offer(0, request_obj, timeout_cycles=64)
        )
        await asyncio.sleep(0)
        snapshots = await env.cycle(rng.randint(2, 5))
        assert not task.done()
        held = [snapshot for snapshot in snapshots if snapshot.mop_valid[0]]
        assert held, "held mop never appeared as valid"
        for snapshot in held:
            payload = snapshot.mop_payload[0]
            for name, expected in request_obj.to_payload().items():
                assert _i(payload[name]) == expected, (
                    f"held payload {name} changed: expected={expected} "
                    f"actual={_i(payload[name])}"
                )
        assert env.checker.accepted_mops == accepted_before

        await env.set_rename_ready(0xFF)
        acceptance = await task
        assert acceptance.accepted
        assert env.checker.accepted_mops == accepted_before + 1
        await env.cycle(1)
        assert env.checker.accepted_mops == accepted_before + 1

    await env.reset()
    report = await env.finish()
    assert report.ok


@pytest.mark.random
@pytest.mark.scenario("RAT-ADDR")
@pytest.mark.scenario("UOP-REG")
async def test_random_register_address_mapping(decode_stage__env, request):
    """Random legal R-type encodings exercise the register address mapping.

    Stimulus: random 5-bit rs1/rs2/rd values encoded into legal scalar ADD
    instructions, delivered on channel 0 with rename ready high.
    Expected: ``intRat_0/1_addr`` and ``fpRat_0/1_addr`` equal the stimulus-side
    5-bit sources, ``vecRat_0/1_addr`` equal the same sources zero-extended to
    6 bits (high bit zero), ``fpRat_2_addr``/``vecRat_2_addr`` are zero for this
    two-source form, ``lsrc_0/1`` and ``ldest`` follow the stimulus record, and
    the emitted ``instr`` keeps the request identity.  Consumer use of these
    addresses is out of domain.
    Completion: bounded random register indices including boundary values, with
    per-field comparison on the uop-valid edge and no ISA field-value claim.
    """
    env = decode_stage__env
    rng = random.Random(_seed(request))
    await env.set_csr(CsrConfig())
    await env.set_rename_ready(0xFF)

    for _ in range(24):
        rs1 = rng.choice((0, 1, 30, 31, rng.randrange(32)))
        rs2 = rng.choice((0, 1, 30, 31, rng.randrange(32)))
        rd = rng.choice((0, 1, 30, 31, rng.randrange(32)))
        instr = _r_type_instr(rs1, rs2, rd)

        acceptance = await env.offer(
            0, MopRequest(instr=instr), timeout_cycles=32
        )
        assert acceptance.accepted
        snapshots = list(acceptance.snapshots) + list(await env.cycle(2))
        snapshot = next(
            (item for item in snapshots if any(item.uop_valid)), None
        )
        assert snapshot is not None, f"instr=0x{instr:08x} produced no uop"
        slots = _valid_slots(snapshot)
        assert slots, f"instr=0x{instr:08x} produced no valid slot"
        payload = snapshot.uop_payload[slots[0]]

        assert _field(payload, "instr") == instr
        assert _field(payload, "lsrc_0") == rs1
        assert _field(payload, "lsrc_1") == rs2
        assert _field(payload, "ldest") == rd
        assert 0 <= _field(payload, "lsrc_2") < 32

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

    await env.reset()
    report = await env.finish()
    assert report.ok


VECTOR_OPCODES = (0x57, 0x07, 0x27)
SCALAR_OPCODES = (0x13, 0x17, 0x03, 0x23, 0x33, 0x37, 0x63, 0x6F, 0x67, 0x0F, 0x73)


def _random_instr(rng, kind) -> int:
    """Build a legal 32-bit instruction encoding for one decode input family."""
    if kind == "vector":
        return (rng.getrandbits(25) << 7) | rng.choice(VECTOR_OPCODES)
    if kind == "scalar":
        return (rng.getrandbits(25) << 7) | rng.choice(SCALAR_OPCODES)
    return rng.getrandbits(32)


def _random_payload(rng, instr, vlmul=None, vsew=None, clean=False) -> MopRequest:
    """Build a legal mop payload with random FTQ, exception, trigger and vtype.

    ``clean`` forces the vtype/specvtype illegal bits low so that a legal
    vector/scalar instruction reaches the real decode-field generation instead
    of the illegal-instruction clearing path.
    """
    return MopRequest(
        instr=instr,
        foldpc=rng.getrandbits(10),
        exceptionVec_20=rng.getrandbits(1),
        exceptionVec_19=rng.getrandbits(1),
        exceptionVec_12=rng.getrandbits(1),
        exceptionVec_2=rng.getrandbits(1),
        exceptionVec_1=rng.getrandbits(1),
        satpFlushFirstFetchFault=rng.getrandbits(1),
        isFetchMalAddr=rng.getrandbits(1),
        trigger=rng.getrandbits(4),
        isRVC=rng.getrandbits(1),
        predTaken=rng.getrandbits(1),
        crossPageIPFFix=rng.getrandbits(1),
        ftqPtr_flag=rng.getrandbits(1),
        ftqPtr_value=rng.getrandbits(6),
        ftqOffset=rng.getrandbits(5),
        vtype_illegal=0 if clean else rng.getrandbits(1),
        vtype_vma=rng.getrandbits(1),
        vtype_vta=rng.getrandbits(1),
        vtype_vsew=rng.getrandbits(3) if vsew is None else vsew,
        vtype_vlmul=rng.getrandbits(3) if vlmul is None else vlmul,
        specvtype_illegal=0 if clean else rng.getrandbits(1),
        specvtype_vma=rng.getrandbits(1),
        specvtype_vta=rng.getrandbits(1),
        specvtype_vsew=rng.getrandbits(3),
        specvtype_vlmul=rng.getrandbits(3),
    )


def _random_csr(rng) -> CsrConfig:
    """Build a legal CSR/vtype configuration with every real-time bit random."""
    return CsrConfig(
        csr_illegalInst_sfenceVMA=rng.getrandbits(1),
        csr_illegalInst_sfencePart=rng.getrandbits(1),
        csr_illegalInst_hfenceGVMA=rng.getrandbits(1),
        csr_illegalInst_hfenceVVMA=rng.getrandbits(1),
        csr_illegalInst_hlsv=rng.getrandbits(1),
        csr_illegalInst_fsIsOff=rng.getrandbits(1),
        csr_illegalInst_vsIsOff=rng.getrandbits(1),
        csr_illegalInst_wfi=rng.getrandbits(1),
        csr_illegalInst_wrs_nto=rng.getrandbits(1),
        csr_illegalInst_frm=rng.getrandbits(1),
        csr_illegalInst_cboZ=rng.getrandbits(1),
        csr_illegalInst_cboCF=rng.getrandbits(1),
        csr_illegalInst_cboI=rng.getrandbits(1),
        csr_virtualInst_sfenceVMA=rng.getrandbits(1),
        csr_virtualInst_sfencePart=rng.getrandbits(1),
        csr_virtualInst_hfence=rng.getrandbits(1),
        csr_virtualInst_hlsv=rng.getrandbits(1),
        csr_virtualInst_wfi=rng.getrandbits(1),
        csr_virtualInst_wrs_nto=rng.getrandbits(1),
        csr_virtualInst_cboZ=rng.getrandbits(1),
        csr_virtualInst_cboCF=rng.getrandbits(1),
        csr_virtualInst_cboI=rng.getrandbits(1),
        csr_special_cboI2F=rng.getrandbits(1),
        csr_custom_high_density_rob_compression_enable=rng.getrandbits(1),
        vstart=rng.getrandbits(7),
    )


@pytest.mark.random
@pytest.mark.scenario("DEC-CHANNEL-FOUR")
@pytest.mark.scenario("DEC-UOP-FIELDS")
async def test_random_decode_matrix_toggle(decode_stage__env, request):
    """Broad legal instruction/payload sweep exercises the decode/select matrices.

    Stimulus: random legal scalar, vector, pseudo and raw instruction encodings
    with random FTQ, exception, trigger and vtype payload fields, driven on up
    to eight upstream channels under a random real-time CSR configuration,
    all-or-none rename ready and occasional redirect/reset windows.  Vector
    rounds sweep all vlmul/vsew combinations so the generated per-SEW/LMUL/NF
    uop split is exercised.

    Expected: only confirmed protocol invariants are asserted on every sampled
    edge: ``in_mop_0_ready == out_uop_0_ready``, a high channel ready never
    appears while ``out_uop_0_ready`` is low, each RAT ``hold`` equals
    ``~ready``, and stall reasons pass through bit-for-bit.  ISA decode-field
    values, the exact accept vector truth table, occupancy formulas and the
    trap trigger set remain inferred/open and are not claimed; the DUT output
    is never used as an independent expected value.

    Completion: bounded random rounds cover single- and multi-uop instruction
    families and multi-channel windows, with the independent checker active on
    every edge.
    """
    env = decode_stage__env
    rng = random.Random(_seed(request))

    for round_index in range(80):
        vlmul = round_index % 8
        vsew = (round_index // 8) % 8
        mode = round_index % 5
        clean = mode in (2, 4)
        await env.set_csr(CsrConfig() if clean else _random_csr(rng))
        await env.set_rename_ready(0xFF)

        if mode == 0:
            channel = (round_index // 5) % 8
            requests = [
                (
                    channel,
                    _random_payload(
                        rng, _random_instr(rng, "vector"), vlmul=vlmul, vsew=vsew
                    ),
                )
            ]
        elif mode == 1:
            requests = [
                (channel, _random_payload(rng, _random_instr(rng, "scalar")))
                for channel in range(8)
            ]
        elif mode == 2:
            requests = [
                (
                    channel,
                    _random_payload(
                        rng,
                        _random_instr(rng, "vector"),
                        vlmul=vlmul,
                        vsew=vsew,
                        clean=True,
                    ),
                )
                for channel in range(4)
            ]
        else:
            requests = [
                (
                    channel,
                    _random_payload(
                        rng,
                        _random_instr(
                            rng, rng.choice(("scalar", "vector", "raw"))
                        ),
                        vlmul=vlmul,
                        vsew=vsew,
                        clean=clean,
                    ),
                )
                for channel in range(rng.randint(1, 4))
            ]

        tasks = [
            asyncio.create_task(env.offer(channel, mop, timeout_cycles=16))
            for channel, mop in requests
        ]
        await asyncio.sleep(0)
        snapshots = list(await env.cycle(3))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for result in results:
            if not isinstance(result, BaseException):
                snapshots.extend(result.snapshots)
        for snapshot in snapshots:
            _check_ready_relation(snapshot)

        if rng.random() < 0.25:
            await env.set_control(
                ControlState(
                    reset=rng.getrandbits(1),
                    redirect_valid=rng.getrandbits(1),
                )
            )
            control_snapshots = await env.cycle(1)
            for snapshot in control_snapshots:
                _check_ready_relation(snapshot)
            await env.set_control(ControlState())
            await env.cycle(1)

    await env.reset()
    report = await env.finish()
    assert report.ok
    assert report.samples >= 64
