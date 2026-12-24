"""Per-scenario tests for the active IssuePipeFaluFmulFcvtFcmp verification set.

Each entry registers one pytest node linked with ``@pytest.mark.scenario`` to the
scenario id in ``ut_project/docs/spec/verification/IssuePipeFaluFmulFcvtFcmp.md``.

Stimulus is driven through the real transaction environment (``env.offer`` /
``env.set_levels``) and every numeric scenario compares the observed writeback
against an *independent* oracle: the fixed SoftFloat/encoding vectors from the
locked ISA snapshot ``.ucagent/skills/ext/swarm-project-isa/SKILL.md`` (DUT/RTL
``a0c2a26cb``) and RISC-V IEEE-754 semantics.  No expected value is read from a
DUT output or copied from an RTL branch.

All twenty active scenarios are implemented: seventeen here (S-ACCEPT-FLUSH,
S-RESET-INFLIGHT, S-BYPASS-SELECT, S-DISPATCH-CHANNEL, S-ALU-FLOAT,
S-FRM-DYNAMIC, S-MUL-FMUL-FMA, S-CVT-NUMERIC, S-CVT-MOVE, S-CMP-BOOL,
S-CMP-NAN-FLAGS, S-RECOVERY-FLUSH, S-WAKEUP-CLASS, S-WAKEUP-CANCEL,
S-RESP-SUCCESS, S-RESP-FAIL, S-RESP-LAT1NEXT) plus S-ACCEPT-BASE,
S-NOBP-STREAM and S-WB-EXACTLY-ONCE in ``test_basic_api.py``.  No scenario
keeps an ``assert False`` placeholder.  Deferred / gap / out-of-domain
scenarios (S-BYPASS-OBS, S-ENCODE-MAP, S-LAT0-DATA, S-CVT-HIFILL,
S-WB-TIMING-PHASE, S-RECOVERY-LOADCANCEL, S-ENV-PROTOCOL, S-RDADDR-GATING,
S-OOD-UPSTREAM) have no entry here and remain unproven in the spec.
"""

import pytest

# ---------------------------------------------------------------------------
# Independent instruction catalog and reference vectors.
#
# Source: locked ISA snapshot ``.ucagent/skills/ext/swarm-project-isa/SKILL.md``
# (RTL a0c2a26cb, riscv-isa-release-9a330a2), lines 69-536.  ``opcode``/``fuType``
# are the internal decode values listed there; ``latency`` is ``out_lat``.  The
# ``opcode``/``fuType``/``latency`` are *stimulus encoding*, not a numeric oracle.
# The ``result``/``fflags`` of each vector are the independent expected value.
# ---------------------------------------------------------------------------
M64 = (1 << 64) - 1

INSTR = {
    "FADD_D": dict(opcode=0x006, fu_type=0x0800, latency=1, fp_wen=1, gp_wen=0),
    "FMUL_D": dict(opcode=0x106, fu_type=0x1000, latency=2, fp_wen=1, gp_wen=0),
    "FMADD_D": dict(opcode=0x026, fu_type=0x1000, latency=3, fp_wen=1, gp_wen=0),
    "FCVT_W_D": dict(opcode=0x162, fu_type=0x2000, latency=3, fp_wen=0, gp_wen=1),
    "FCVT_L_D": dict(opcode=0x1E2, fu_type=0x2000, latency=3, fp_wen=0, gp_wen=1),
    "FCVT_WU_D": dict(opcode=0x16A, fu_type=0x2000, latency=3, fp_wen=0, gp_wen=1),
    "FCVT_LU_D": dict(opcode=0x1EA, fu_type=0x2000, latency=3, fp_wen=0, gp_wen=1),
    "FCLASS_D": dict(opcode=0x046, fu_type=0x8000, latency=3, fp_wen=0, gp_wen=1),
    "FEQ_D": dict(opcode=0x00E, fu_type=0x8000, latency=3, fp_wen=0, gp_wen=1),
    "FLT_D": dict(opcode=0x06E, fu_type=0x8000, latency=3, fp_wen=0, gp_wen=1),
    "FLE_D": dict(opcode=0x02E, fu_type=0x8000, latency=3, fp_wen=0, gp_wen=1),
}

#: FADD.D SoftFloat vectors: (rm, a, b, result, fflags).
FADD_D_VECTORS = [
    (0, 0x3FF0000000000000, 0x4000000000000000, 0x4008000000000000, 0x00),
    (0, 0x3FF0000000000000, 0x3CA0000000000000, 0x3FF0000000000000, 0x01),
    (3, 0x3FF0000000000000, 0x3CA0000000000000, 0x3FF0000000000001, 0x01),
]

#: FMADD.D SoftFloat vectors: (rm, a, b, c, result, fflags).
FMADD_D_VECTORS = [
    (0, 0x3FF0000000000000, 0x4000000000000000, 0x3FF0000000000000,
     0x4008000000000000, 0x00),
    (0, 0x3FF0000000000000, 0x3FF0000000000000, 0x3CA0000000000000,
     0x3FF0000000000000, 0x01),
    (3, 0x3FF0000000000000, 0x3FF0000000000000, 0x3CA0000000000000,
     0x3FF0000000000001, 0x01),
]

#: FMUL.D SoftFloat vectors: (rm, a, b, result, fflags).
FMUL_D_VECTORS = [
    (0, 0x3FF0000000000000, 0x4000000000000000, 0x4000000000000000, 0x00),
    (0, 0x7FEFFFFFFFFFFFFF, 0x4000000000000000, 0x7FF0000000000000, 0x05),
    (0, 0x7FF0000000000000, 0x0000000000000000, 0x7FF8000000000000, 0x10),
    (0, 0x0000000000000001, 0x3FE0000000000000, 0x0000000000000000, 0x03),
]


def fclass64(bits: int) -> int:
    """Independent RISC-V FCLASS.D mask model over a raw 64-bit operand."""
    bits &= M64
    sign = (bits >> 63) & 1
    exponent = (bits >> 52) & 0x7FF
    fraction = bits & ((1 << 52) - 1)
    if exponent == 0x7FF:
        if fraction == 0:
            return 0x001 if sign else 0x080          # -inf / +inf
        quiet = (bits >> 51) & 1
        return 0x200 if quiet else 0x100             # qNaN / sNaN
    if exponent == 0:
        if fraction == 0:
            return 0x008 if sign else 0x010          # -0 / +0
        return 0x004 if sign else 0x020              # subnormal
    return 0x002 if sign else 0x040                  # normal


# ---------------------------------------------------------------------------
# Environment helpers (do not touch physical pins directly).
# ---------------------------------------------------------------------------
def _set_operands(env, a: int = 0, b: int = 0, c: int = 0) -> None:
    """Drive the three source operands through the exported is1 RF read path.

    ``fpRen=1`` with ``bypassDelay[1]=1`` makes the FEX0 bypass mux select the
    register-file read data (top-level ``in_is1FpRdDataNext_*_data``), which is
    the only operand path observable at the top level.
    """
    env.set_levels(
        "is1FpRdDataNext",
        {
            "in_is1FpRdDataNext_0_data": a & M64,
            "in_is1FpRdDataNext_1_data": b & M64,
            "in_is1FpRdDataNext_2_data": c & M64,
        },
    )


def _request(rob: int, instr: str, *, frm: int = 0, pdest: int = 0,
             fp_ren=(1, 1, 1), bypass_delay=(2, 2, 2), bypass_source=(0, 0, 0)):
    spec = INSTR[instr]
    return dict(
        rob_flag=0,
        rob_value=rob,
        rob_is_former=0,
        fu_type=spec["fu_type"],
        opcode=spec["opcode"],
        latency=spec["latency"],
        frm=frm,
        pdest=pdest,
        fp_wen=spec["fp_wen"],
        gp_wen=spec["gp_wen"],
        fp_ren=fp_ren,
        bypass_delay=bypass_delay,
        bypass_source=bypass_source,
        fma_src3_wait=0,
        fma_src3_load_m4=0,
    )


async def _run(env, rob, instr, a=0, b=0, c=0, *, frm=0, pdest=0,
               observe=12):
    """Offer one legal uop and drain its fixed-latency result."""
    _set_operands(env, a, b, c)
    offer = await env.offer(**_request(rob, instr, frm=frm, pdest=pdest))
    assert offer.accepted is True
    await env.finish(observe_cycles=observe)
    return offer


def _ex0_records(env):
    records = []
    for snapshot in env.observations():
        ex0 = snapshot.channel("ex0")
        if ex0.get("out_ex0_valid"):
            key = (
                ex0["out_ex0_bits_ctrl_robIdx_flag"],
                ex0["out_ex0_bits_ctrl_robIdx_value"],
                ex0["out_ex0_bits_ctrl_robIdx_isFormer"],
            )
            records.append((snapshot.tick, key, ex0))
    return records


def _ex0_for(env, key):
    return [record for record in _ex0_records(env) if record[1] == key]


def _writebacks_for(env, key):
    return [event for event in env.writeback_events() if event.rob_key == key]


# ---------------------------------------------------------------------------
# Batch-essential scenarios
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-ACCEPT-FLUSH")
async def test_accept_flush_drops_matching_uop_keeps_unmatched(pipe_falu_fmul_fcvt_fcmp__env):
    """Same-tick flush evicts the matching uop only.

    Stimulus: accept robIdx A=10 with no flush; then offer robIdx B=11 while
    ``in_flush_valid=1`` matches B's robIdx/isFormer/level at the same edge.
    Independent expected: B is rejected (no ex0, no writeback); A, which does
    not match, still writes back exactly once (P-ACCEPT flush priority).
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)
    a = await env.offer(**_request(10, "FADD_D", pdest=4))
    assert a.accepted is True

    env.set_levels(
        "flush",
        {
            "in_flush_valid": 1,
            "in_flush_bits_robIdx_flag": 0,
            "in_flush_bits_robIdx_value": 11,
            "in_flush_bits_robIdx_isFormer": 0,
            "in_flush_bits_level": 1,
        },
    )
    b = await env.offer(**_request(11, "FADD_D", pdest=5))
    env.set_levels("flush", {"in_flush_valid": 0})
    await env.idle(10)

    a_key = (0, 10, 0)
    b_key = (0, 11, 0)
    assert len(_writebacks_for(env, a_key)) == 1
    assert _writebacks_for(env, b_key) == []
    assert _ex0_for(env, b_key) == []
    # A was captured before B; order is not reordered.
    assert _ex0_for(env, a_key)
    assert b.accepted is True  # valid edge driven; DUT acceptance is judged above


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_reset_inflight_clears_pipeline_and_recovers(pipe_falu_fmul_fcvt_fcmp__env):
    """Asynchronous reset clears in-flight state, then recovers.

    Two uops are left in flight, then asynchronous reset is asserted and
    released.  During the reset-held edges every response/writeback/ex0/busy
    output must be zero; after release a fresh FADD.D must write back once.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)
    await env.offer(**_request(10, "FADD_D", pdest=4))
    await env.offer(**_request(11, "FCVT_W_D", pdest=5))

    await env.reset(cycles=2)

    snaps = env.observations()
    held = snaps[-3:-1]  # two snapshots with reset still asserted
    assert len(held) == 2
    for snap in held:
        ex0 = snap.channel("ex0")
        wb = snap.channel("writeback")
        resp = snap.channel("response")
        wk = snap.channel("wakeup")
        assert ex0.get("out_ex0_valid") == 0
        assert wb.get("out_robWbNext_valid") == 0
        assert wb.get("out_fpWbNext_wen") == 0
        assert wb.get("out_gpWbNext_wen") == 0
        assert wk.get("out_busyTableF2I") == 0
        for prefix in ("out_is0Resp_", "out_is1Resp_", "out_ex0Resp_", "out_ex1Resp_"):
            assert resp.get(prefix + "success", 0) == 0
            assert resp.get(prefix + "fail", 0) == 0
            for index in range(3):
                assert resp.get(prefix + f"srcCancel_{index}", 0) == 0

    assert _writebacks_for(env, (0, 10, 0)) == []
    assert _writebacks_for(env, (0, 11, 0)) == []

    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)
    c = await env.offer(**_request(12, "FADD_D", pdest=6))
    assert c.accepted is True
    await env.idle(10)
    assert len(_writebacks_for(env, c.rob_key)) == 1


@pytest.mark.scenario("S-BYPASS-SELECT")
async def test_bypass_select_controls_and_is1_rf_data(pipe_falu_fmul_fcvt_fcmp__env):
    """Three-source bypass controls and exported is1 RF data.

    Stimulus: one FADD.D with source delays 0/1/2 and distinct
    fpWb0Next/fpWb0/is1 RF readings; a second offer with all ``fpRen=0``.
    Independent expected: every ``out_ex0_bits_bypassCtrl_*`` equals the offered
    control, and ``out_ex0_bits_data_src_i`` equals the driven is1 RF data (top
    level direct wire).  The FEX0-internal selected operand is not exported and
    stays the S-BYPASS-OBS gap.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    env.set_levels("fpWb0Next", {"in_fpWb0Next_1": 0xAAAA000000000001})
    env.set_levels("fpWb0", {"in_fpWb0_2": 0xBBBB000000000002})
    rf = (0x1111000000000001, 0x2222000000000002, 0x3333000000000003)

    _set_operands(env, *rf)
    offer = await env.offer(
        **_request(
            20, "FADD_D", pdest=6,
            fp_ren=(1, 1, 1),
            bypass_delay=(0, 1, 2),
            bypass_source=(1, 2, 3),
        )
    )
    assert offer.accepted is True
    await env.finish(observe_cycles=10)

    key = offer.rob_key
    ex0 = _ex0_for(env, key)
    assert len(ex0) == 1
    fields = ex0[0][2]
    assert tuple(fields[f"out_ex0_bits_bypassCtrl_fpRen_{i}"] for i in range(3)) == (1, 1, 1)
    assert tuple(fields[f"out_ex0_bits_bypassCtrl_bypassDelay_{i}"] for i in range(3)) == (0, 1, 2)
    assert tuple(fields[f"out_ex0_bits_bypassCtrl_bypassSource_{i}_idx"] for i in range(3)) == (1, 2, 3)
    assert tuple(fields[f"out_ex0_bits_data_src_{i}"] for i in range(3)) == rf

    # fpRen=0 source also reads the register file (top-level direct wire).
    _set_operands(env, 0x5555000000000005, 0x6666000000000006, 0x7777000000000007)
    offer2 = await env.offer(
        **_request(21, "FADD_D", pdest=7, fp_ren=(0, 0, 0),
                   bypass_delay=(0, 0, 0), bypass_source=(0, 0, 0))
    )
    assert offer2.accepted is True
    await env.finish(observe_cycles=10)
    ex0b = _ex0_for(env, offer2.rob_key)
    assert len(ex0b) == 1
    fb = ex0b[0][2]
    assert tuple(fb[f"out_ex0_bits_bypassCtrl_fpRen_{i}"] for i in range(3)) == (0, 0, 0)
    assert tuple(fb[f"out_ex0_bits_data_src_{i}"] for i in range(3)) == (
        0x5555000000000005, 0x6666000000000006, 0x7777000000000007)


@pytest.mark.scenario("S-DISPATCH-CHANNEL")
async def test_dispatch_channel_unique_per_fu_type(pipe_falu_fmul_fcvt_fcmp__env):
    """Unique dispatch channel and latched control per fuType.

    Stimulus: legal FADD.D, FMADD.D, FMUL.D, FCVT.W.D and FEQ.D uops, drained
    one at a time.  Independent expected: ``out_ex0_bits_ctrl_*`` equals the
    offered fuType/opcode/latency/pdest/frm and each class writes back once.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    plan = [
        ("FADD_D", 30, 0x4008000000000000, 0, 0, 12),
        ("FMADD_D", 31, 0x4008000000000000, 0, 0, 12),
        ("FMUL_D", 32, 0x4000000000000000, 0, 0, 12),
        ("FCVT_W_D", 33, 0x4004000000000000, 0, 1, 14),
        ("FEQ_D", 34, 0x3FF0000000000000, 0x4000000000000000, 1, 14),
    ]
    for instr, rob, a, b, pdest, observe in plan:
        offer = await _run(env, rob, instr, a=a, b=b, pdest=pdest, observe=observe)
        key = offer.rob_key
        spec = INSTR[instr]
        ex0 = _ex0_for(env, key)
        assert len(ex0) == 1, (instr, key)
        fields = ex0[0][2]
        assert fields["out_ex0_bits_ctrl_fuType"] == spec["fu_type"], instr
        assert fields["out_ex0_bits_ctrl_opcode"] == spec["opcode"], instr
        assert fields["out_ex0_bits_ctrl_latency"] == spec["latency"], instr
        assert fields["out_ex0_bits_ctrl_pdest"] == pdest, instr
        assert fields["out_ex0_bits_ctrl_frm"] == 0, instr
        assert len(_writebacks_for(env, key)) == 1, instr


@pytest.mark.scenario("S-ALU-FLOAT")
async def test_alu_float_numeric_and_fflags_match_ieee754(pipe_falu_fmul_fcvt_fcmp__env):
    """FADD/FMA numeric result and 5-bit fflags vs the fixed IEEE-754 vectors.

    Independent expected: the SoftFloat result/fflags of each listed vector.
    The rm=0/rm=3 pair with a tiny addend distinguishes round-to-nearest-even
    from round-up on the same operands.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    rob = 40
    for rm, a, b, result, fflags in FADD_D_VECTORS:
        offer = await _run(env, rob, "FADD_D", a=a, b=b, frm=rm)
        key = offer.rob_key
        wbs = _writebacks_for(env, key)
        assert len(wbs) == 1, (key, [e.rob_key for e in env.writeback_events()])
        assert wbs[0].fp_wen == 1 and wbs[0].gp_wen == 0
        assert wbs[0].fp_data == result, (rm, hex(wbs[0].fp_data), hex(result))
        assert wbs[0].fflags == fflags, (rm, hex(wbs[0].fflags), hex(fflags))
        rob += 1

    for rm, a, b, c, result, fflags in FMADD_D_VECTORS:
        offer = await _run(env, rob, "FMADD_D", a=a, b=b, c=c, frm=rm, observe=14)
        key = offer.rob_key
        wbs = _writebacks_for(env, key)
        assert len(wbs) == 1, (key, [e.rob_key for e in env.writeback_events()])
        assert wbs[0].fp_wen == 1 and wbs[0].gp_wen == 0
        assert wbs[0].fp_data == result, (rm, hex(wbs[0].fp_data), hex(result))
        assert wbs[0].fflags == fflags, (rm, hex(wbs[0].fflags), hex(fflags))
        rob += 1

    # The two valid rounding modes on the same operands produce distinct results.
    assert FADD_D_VECTORS[1][3] != FADD_D_VECTORS[2][3]


@pytest.mark.scenario("S-FRM-DYNAMIC")
async def test_frm_dynamic_vs_static_selection(pipe_falu_fmul_fcvt_fcmp__env):
    """frm=7 uses live ``in_frm``; other frm uses the instruction field.

    The dynamic/static pair on the same instruction shows that changing
    ``in_frm`` changes the latched ex0 frm only for the dynamic encoding.
    """
    # Dynamic (frm all-ones) with live in_frm=5.
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 5})
    dyn = await _run(env, 50, "FADD_D", 0x3FF0000000000000, 0x3FF0000000000000,
                     frm=0b111)
    # Static frm=3 while the live in_frm is still 5.
    sta = await _run(env, 51, "FADD_D", 0x3FF0000000000000, 0x3FF0000000000000,
                     frm=3)
    # Change the live in_frm and repeat the dynamic encoding.
    env.set_levels("frm", {"in_frm": 2})
    dyn2 = await _run(env, 52, "FADD_D", 0x3FF0000000000000, 0x3FF0000000000000,
                      frm=0b111)

    assert _ex0_for(env, dyn.rob_key)[0][2]["out_ex0_bits_ctrl_frm"] == 5
    assert _ex0_for(env, sta.rob_key)[0][2]["out_ex0_bits_ctrl_frm"] == 3
    assert _ex0_for(env, dyn2.rob_key)[0][2]["out_ex0_bits_ctrl_frm"] == 2


@pytest.mark.scenario("S-MUL-FMUL-FMA")
async def test_mul_fmul_fma_forwarding_and_writeback(pipe_falu_fmul_fcvt_fcmp__env):
    """FMUL writes at ex_2; FMA forwards FALU for a single final add.

    Independent expected: FMUL vector results/flags from the fixed vectors; the
    FMA robIdx yields exactly one final-add writeback, never a separate
    intermediate multiply writeback.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    rob = 60
    for rm, a, b, result, fflags in FMUL_D_VECTORS:
        offer = await _run(env, rob, "FMUL_D", a=a, b=b, frm=rm)
        key = offer.rob_key
        wbs = _writebacks_for(env, key)
        assert len(wbs) == 1, (key, [e.rob_key for e in env.writeback_events()])
        assert wbs[0].fp_wen == 1 and wbs[0].gp_wen == 0
        assert wbs[0].fp_data == result, (rm, hex(wbs[0].fp_data), hex(result))
        assert wbs[0].fflags == fflags, (rm, hex(wbs[0].fflags), hex(fflags))
        rob += 1

    offer = await _run(env, rob, "FMADD_D",
                       a=0x3FF0000000000000, b=0x4000000000000000,
                       c=0x3FF0000000000000, observe=14)
    key = offer.rob_key
    wbs = _writebacks_for(env, key)
    assert len(wbs) == 1, ("FMA must have a single final writeback", key)
    assert wbs[0].fp_data == 0x4008000000000000
    assert wbs[0].fflags == 0x00


@pytest.mark.scenario("S-CVT-NUMERIC")
async def test_cvt_numeric_directions_and_fflags(pipe_falu_fmul_fcvt_fcmp__env):
    """FCVT float->int conversions across width and rounding.

    Independent expected: the fixed FCVT vectors.  ``.L`` targets compare the
    full 64-bit integer; ``.W`` targets compare the low 32 bits because the
    16/32-bit high-fill rule is still open (IPF-CVT-HIFILL).  int->float
    directions have no provided encoding/vectors and stay unproven.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    cases = [
        ("FCVT_W_D", 70, 0, 0x3FF0000000000000, 0x1, 0x00),
        ("FCVT_W_D", 71, 3, 0x4004000000000000, 0x3, 0x01),
        ("FCVT_W_D", 72, 0, 0xC004000000000000, 0xFFFFFFFE, 0x01),
        ("FCVT_W_D", 73, 0, 0x7FF8000000000000, 0x7FFFFFFF, 0x10),
        ("FCVT_L_D", 74, 0, 0x3FF0000000000000, 0x1, 0x00),
        ("FCVT_L_D", 75, 2, 0xC004000000000000, 0xFFFFFFFFFFFFFFFD, 0x01),
        ("FCVT_WU_D", 76, 0, 0xC004000000000000, 0x0, 0x10),
        ("FCVT_LU_D", 77, 0, 0x7FF8000000000000, 0xFFFFFFFFFFFFFFFF, 0x10),
    ]
    for instr, rob, rm, a, result, fflags in cases:
        offer = await _run(env, rob, instr, a=a, frm=rm, observe=14)
        key = offer.rob_key
        wbs = _writebacks_for(env, key)
        assert len(wbs) == 1, (instr, key)
        assert wbs[0].gp_wen == 1 and wbs[0].fp_wen == 0, instr
        mask = 0xFFFFFFFF if instr in ("FCVT_W_D", "FCVT_WU_D") else M64
        assert (wbs[0].gp_data & mask) == (result & mask), (
            instr, rm, hex(wbs[0].gp_data), hex(result))
        assert wbs[0].fflags == fflags, (instr, rm, hex(wbs[0].fflags))


@pytest.mark.scenario("S-CVT-MOVE")
async def test_cvt_move_and_class_data(pipe_falu_fmul_fcvt_fcmp__env):
    """FMV/FCLASS-style move data with zero move-class fflags.

    Uses FCLASS.D with an independent RISC-V classify model; the integer
    result must equal the 10-bit class mask and fflags must be 0.  Sign
    injection / explicit FMV variants lack provided encodings and stay
    unproven.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    operands = [
        0x0000000000000000,  # +0
        0x8000000000000000,  # -0
        0x3FF0000000000000,  # +1.0 normal
        0xBFF0000000000000,  # -1.0 normal
        0x7FF0000000000000,  # +inf
        0xFFF0000000000000,  # -inf
        0x7FF8000000000000,  # qNaN
        0x7FF0000000000001,  # sNaN
        0x0000000000000001,  # +subnormal
        0x8000000000000001,  # -subnormal
    ]
    rob = 80
    for operand in operands:
        expected = fclass64(operand)
        offer = await _run(env, rob, "FCLASS_D", a=operand, observe=14)
        key = offer.rob_key
        wbs = _writebacks_for(env, key)
        assert len(wbs) == 1, (hex(operand), key)
        assert wbs[0].gp_wen == 1 and wbs[0].fp_wen == 0
        assert (wbs[0].gp_data & 0x3FF) == expected, (
            hex(operand), hex(wbs[0].gp_data), hex(expected))
        assert wbs[0].fflags == 0, (hex(operand), hex(wbs[0].fflags))
        rob += 1


@pytest.mark.scenario("S-CMP-BOOL")
async def test_cmp_bool_lowbit_boolean(pipe_falu_fmul_fcvt_fcmp__env):
    """FEQ/FLT/FLE low-bit boolean equals an independent compare model.

    Ordered, equal, greater and less operand pairs; normal compares leave NV
    clear.  Result is the 64-bit integer 0/1 from the compare unit.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    one = 0x3FF0000000000000
    two = 0x4000000000000000
    cases = [
        ("FEQ_D", 90, one, two, 0),
        ("FEQ_D", 91, two, one, 0),
        ("FEQ_D", 92, one, one, 1),
        ("FLT_D", 93, one, two, 1),
        ("FLT_D", 94, two, one, 0),
        ("FLT_D", 95, one, one, 0),
        ("FLE_D", 96, one, two, 1),
        ("FLE_D", 97, two, one, 0),
        ("FLE_D", 98, one, one, 1),
    ]
    for instr, rob, a, b, expected in cases:
        offer = await _run(env, rob, instr, a=a, b=b, observe=14)
        key = offer.rob_key
        wbs = _writebacks_for(env, key)
        assert len(wbs) == 1, (instr, key)
        assert wbs[0].gp_wen == 1 and wbs[0].fp_wen == 0
        assert wbs[0].gp_data == expected, (instr, key, wbs[0].gp_data, expected)
        assert wbs[0].fflags == 0, (instr, key, hex(wbs[0].fflags))


@pytest.mark.scenario("S-CMP-NAN-FLAGS")
async def test_cmp_nan_zero_inf_flags(pipe_falu_fmul_fcvt_fcmp__env):
    """Ordered/zero/Inf/sNaN/qNaN compare result and NV fflags.

    Independent expected: sNaN sets NV for every compare; qNaN sets NV only for
    FLT/FLE (IEEE-754 quiet compare); the result stays the low 0/1 boolean.
    +0/-0 and +inf/+inf are ordered and set no flags.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    one = 0x3FF0000000000000
    qnan = 0x7FF8000000000000
    snan = 0x7FF0000000000001
    cases = [
        ("FEQ_D", 110, qnan, one, 0, 0x00),
        ("FEQ_D", 111, snan, one, 0, 0x10),
        ("FLT_D", 112, qnan, one, 0, 0x10),
        ("FLT_D", 113, snan, one, 0, 0x10),
        ("FLE_D", 114, qnan, one, 0, 0x10),
        ("FLE_D", 115, snan, one, 0, 0x10),
        ("FEQ_D", 116, 0x0000000000000000, 0x8000000000000000, 1, 0x00),
        ("FEQ_D", 117, 0x7FF0000000000000, 0x7FF0000000000000, 1, 0x00),
        ("FLE_D", 118, 0xFFF0000000000000, 0x7FF0000000000000, 1, 0x00),
    ]
    for instr, rob, a, b, expected, fflags in cases:
        offer = await _run(env, rob, instr, a=a, b=b, observe=14)
        key = offer.rob_key
        wbs = _writebacks_for(env, key)
        assert len(wbs) == 1, (instr, key)
        assert wbs[0].gp_wen == 1 and wbs[0].fp_wen == 0
        assert wbs[0].gp_data == expected, (instr, key, wbs[0].gp_data, expected)
        assert wbs[0].fflags == fflags, (instr, key, hex(wbs[0].fflags))

    # FCLASS NaN classes via the same classify model used for the move class.
    for rob, operand, mask in ((119, qnan, 0x200), (120, snan, 0x100)):
        offer = await _run(env, rob, "FCLASS_D", a=operand, observe=14)
        wbs = _writebacks_for(env, offer.rob_key)
        assert len(wbs) == 1
        assert (wbs[0].gp_data & 0x3FF) == mask, (hex(operand), hex(wbs[0].gp_data))
        assert wbs[0].fflags == 0


# ---------------------------------------------------------------------------
# Recovery / wakeup / response batch
# ---------------------------------------------------------------------------
def _wakeup_records(env):
    return [(snap.tick, snap.channel("wakeup")) for snap in env.observations()]


def _m2_pdests(env):
    return {
        wk.get("out_fpWbM2Wakeup_pdest")
        for _, wk in _wakeup_records(env)
        if wk.get("out_fpWbM2Wakeup_wen")
    }


@pytest.mark.scenario("S-RECOVERY-FLUSH")
async def test_recovery_flush_evicts_only_matching_uop(pipe_falu_fmul_fcvt_fcmp__env):
    """Flush evicts a matching in-flight uop, a non-matching one continues.

    A=10 is accepted first, B=11 next; after both are accepted (B in is0, A in
    is1) a flush matching B is driven for one edge, then released.  Independent
    expected: B never reaches ex0 and never writes back; A writes back once.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)
    a = await env.offer(**_request(10, "FADD_D", pdest=4))
    b = await env.offer(**_request(11, "FADD_D", pdest=5))
    assert a.accepted and b.accepted

    env.set_levels(
        "flush",
        {
            "in_flush_valid": 1,
            "in_flush_bits_robIdx_flag": 0,
            "in_flush_bits_robIdx_value": 11,
            "in_flush_bits_robIdx_isFormer": 0,
            "in_flush_bits_level": 1,
        },
    )
    await env.idle(1)
    env.set_levels("flush", {"in_flush_valid": 0})
    await env.idle(10)

    assert len(_writebacks_for(env, a.rob_key)) == 1
    assert _writebacks_for(env, b.rob_key) == []
    assert _ex0_for(env, b.rob_key) == []
    assert _ex0_for(env, a.rob_key)


@pytest.mark.scenario("S-WAKEUP-CLASS")
async def test_wakeup_class_by_latency_and_write_enable(pipe_falu_fmul_fcvt_fcmp__env):
    """M2/M4/integer wakeup class and busy table vs latency/write-enable.

    Independent expectation (P-WAKEUP): a latency=1 fpWen FALU raises M2; a
    latency=2 fpWen FMUL raises both M4 (same-tick) and M2; a latency=3 gpWen
    conversion raises the F2I integer wakeup and makes the busy table nonzero
    while only fpWen instructions leave it at zero.  Attribution uses the
    exported wakeup pdest.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})

    fadd = await _run(env, 33, "FADD_D",
                      0x3FF0000000000000, 0x3FF0000000000000, pdest=33)
    assert 33 in _m2_pdests(env)
    assert not any(
        wk.get("out_wakeupF2I_wen") and wk.get("out_wakeupF2I_pdest") == 33
        for _, wk in _wakeup_records(env)
    )

    fmul = await _run(env, 34, "FMUL_D",
                      0x3FF0000000000000, 0x4000000000000000, pdest=34)
    assert any(
        wk.get("out_fpWbM4Wakeup_wen") and wk.get("out_fpWbM4Wakeup_pdest") == 34
        for _, wk in _wakeup_records(env)
    ), "latency=2 FMUL must raise the same-tick M4 wakeup"
    assert 34 in _m2_pdests(env)

    cvt = await _run(env, 35, "FCVT_W_D",
                     0x3FF0000000000000, pdest=35, observe=14)
    assert any(
        wk.get("out_wakeupF2I_wen") and wk.get("out_wakeupF2I_pdest") == 35
        for _, wk in _wakeup_records(env)
    ), "latency=3 gpWen conversion must raise the F2I integer wakeup"
    assert any(wk.get("out_busyTableF2I", 0) != 0 for _, wk in _wakeup_records(env))
    # After a full drain the busy table returns to zero.
    assert env.observations()[-1].channel("wakeup")["out_busyTableF2I"] == 0


@pytest.mark.scenario("S-WAKEUP-CANCEL")
async def test_wakeup_cancel_suppresses_m2_wakeup(pipe_falu_fmul_fcvt_fcmp__env):
    """ex1 load M4 cancel suppresses the matching M2 wakeup.

    Builds an FMA load-M4 uop (fmaSrc3LoadM4=1, fmaSrc3Wait=2, source 4/delay 0)
    that raises an M2 wakeup from ex0.  A control copy runs without cancel and
    shows M2 with its pdest plus a final writeback; the cancelled copy asserts
    ``in_ldCancel_0_ld2Cancel`` while it sits at the ex1 stage, which must
    suppress the M2 pulse and the forwarded final add.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    env.set_levels("fpWb0Next", {"in_fpWb0Next_4": 0x3FF0000000000000})
    # Satisfy the M4 third-source dependency so the uop may leave is1: the
    # matching M2 wakeup vector for source 4 / psrc 0 is present.
    env.set_levels(
        "fpWbM2Vec",
        {"in_fpWbM2Vec_4_wen": 1, "in_fpWbM2Vec_4_pdest": 0},
    )

    def m4_request(rob, pdest):
        request = _request(
            rob, "FMADD_D", pdest=pdest,
            bypass_delay=(2, 2, 0), bypass_source=(0, 0, 4),
        )
        request["fma_src3_wait"] = 2
        request["fma_src3_load_m4"] = 1
        return request

    # Control: no cancel.
    _set_operands(env, 0x3FF0000000000000, 0x4000000000000000,
                  0x3FF0000000000000)
    control = await env.offer(**m4_request(40, 40))
    await env.idle(12)
    assert 40 in _m2_pdests(env), "control must show the M2 wakeup"
    assert len(_writebacks_for(env, control.rob_key)) == 1

    # Cancelled: assert ldCancel at the ex1 window.
    _set_operands(env, 0x3FF0000000000000, 0x4000000000000000,
                  0x3FF0000000000000)
    cancelled = await env.offer(**m4_request(41, 41))
    await env.idle(3)
    env.set_levels("ldCancel", {"in_ldCancel_0_ld2Cancel": 1})
    await env.idle(2)
    env.set_levels("ldCancel", {"in_ldCancel_0_ld2Cancel": 0})
    await env.idle(8)

    assert 41 not in _m2_pdests(env), "cancel must suppress the M2 wakeup"
    assert _writebacks_for(env, cancelled.rob_key) == []


@pytest.mark.scenario("S-RESP-SUCCESS")
async def test_response_success_per_stage(pipe_falu_fmul_fcvt_fcmp__env):
    """A surviving instruction reports success at its completion stage.

    Single-instruction isolation (O-RESP-ID has no robIdx) lets the success
    event be attributed to the only instruction in flight.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    offer = await _run(env, 50, "FADD_D",
                       0x3FF0000000000000, 0x3FF0000000000000, pdest=50)
    events = env.response_events()
    successes = [e for e in events if e.success]
    failures = [e for e in events if e.fail]
    assert successes, "a surviving instruction must report success"
    assert all(e.stage in ("ex0", "ex1") for e in successes)
    assert failures == []
    assert all(e.src_cancel == (0, 0, 0) for e in successes)
    assert len(_writebacks_for(env, offer.rob_key)) == 1


@pytest.mark.scenario("S-RESP-FAIL")
async def test_response_fail_and_cancel_mutually_exclusive(pipe_falu_fmul_fcvt_fcmp__env):
    """Fail / source-cancel vs success are mutually exclusive.

    A read-fail uop and an ex0RespFailLat1 source-cancel uop must each report at
    is0 and leave no ex0/writeback; a following normal uop writes back once and
    reports success.  No event is both success and fail.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)

    # Read-fail at is0.
    env.set_levels("is0RdFail", {"in_is0RdFail": 1})
    a = await env.offer(**_request(10, "FADD_D", pdest=4))
    await env.idle(2)
    env.set_levels("is0RdFail", {"in_is0RdFail": 0})
    await env.idle(4)

    # Source cancel at is0 via the ex0RespFailLat1 lane 0 (source 0, delay 0).
    env.set_levels("ex0RespFailLat1", {"in_ex0RespFailLat1_0": 1})
    b = await env.offer(
        **_request(11, "FADD_D", pdest=5,
                   bypass_delay=(0, 2, 2), bypass_source=(0, 0, 0))
    )
    await env.idle(2)
    env.set_levels("ex0RespFailLat1", {"in_ex0RespFailLat1_0": 0})
    await env.idle(4)

    assert _ex0_for(env, a.rob_key) == []
    assert _writebacks_for(env, a.rob_key) == []
    assert _writebacks_for(env, b.rob_key) == []

    fails = [e for e in env.response_events() if e.fail]
    assert any(e.stage == "is0" for e in fails)
    # Source cancel of source 0 is reported.
    assert any(e.src_cancel[0] for e in env.response_events())

    # Success control (not finalized: the two failed uops intentionally never
    # complete, so finish(require_complete=True) must not be used here).
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)
    c = await env.offer(**_request(12, "FADD_D", pdest=6))
    assert c.accepted is True
    await env.idle(10)
    assert len(_writebacks_for(env, c.rob_key)) == 1

    events = env.response_events()
    assert any(e.success for e in events)
    for event in events:
        assert not (event.success and event.fail), event
        if event.success:
            assert event.src_cancel == (0, 0, 0)


@pytest.mark.scenario("S-RESP-LAT1NEXT")
async def test_response_fail_lat1next_announces_failure(pipe_falu_fmul_fcvt_fcmp__env):
    """ex0FailLat1Next announces a latency=1 load-cancel failure one tick early.

    A latency=1 FADD.D whose source-0 bypass is load source 4 with delay 0 is
    cancelled by ``in_ldCancel_0_ld2Cancel`` while it is in is1.  The next-tick
    announcement ``out_ex0RespFailLat1Next`` must assert and the instruction
    must produce no success writeback.

    Note: in the accepted RTL the pending-fail announcement is driven by the
    is1 load-cancel source; the ``in_ex0RespFailLat1`` lanes instead cancel at
    is0 (exercised in S-RESP-FAIL).  This stimulus/observation split is
    recorded so the two mechanisms are not conflated.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    env.set_levels("ldCancel", {"in_ldCancel_0_ld2Cancel": 1})
    _set_operands(env, 0x3FF0000000000000, 0x3FF0000000000000)
    a = await env.offer(
        **_request(60, "FADD_D", pdest=60,
                   bypass_delay=(0, 2, 2), bypass_source=(4, 0, 0))
    )
    await env.idle(1)
    await env.idle(1)
    env.set_levels("ldCancel", {"in_ldCancel_0_ld2Cancel": 0})
    await env.idle(8)

    events = env.response_events()
    assert any(e.stage == "ex0-fail-lat1next" for e in events), (
        "out_ex0RespFailLat1Next must announce the pending failure")
    assert _writebacks_for(env, a.rob_key) == []
