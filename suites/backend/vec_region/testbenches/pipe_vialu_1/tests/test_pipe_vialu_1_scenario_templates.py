"""Real-DUT per-scenario cases for IssuePipeVialu_1 (stage 14.1).

Each active verification scenario not already covered by ``test_api_functional``
is implemented here against the frozen native DUT (RTL a0c2a26cb). Cases use the
transaction API in ``env`` only; no test advances the clock outside the
environment. Every case drives a legal producer uop, compares the real sampled
response against an independent expectation derived from the input history, and
settles the accepted/completed/cancelled obligation.

The environment is the single clock advancer. A value written by ``Bundle.drive``
is sampled one rising edge later, so the sequences below place the uop with
``offer()`` + ``read_request()`` (is0), then ``cycle(1)`` per stage. Internal
``isX_valid`` signals are read only as same-cycle *observation* of the real DUT
state where the stage valid is not exported; they never form an expected value.

Deferred (gap) scenarios remain absent because they have no active status:
S-RDADDR-PSRC7, S-OPERAND-V0, S-EX0-DROPPED-FIELDS, S-WAKEUP-MULTI,
S-FLUSH-SEMANTICS, S-RDFAIL-WTFAIL, S-RESET-PAYLOAD.

The immediate-extension selector is the 7-bit ``{vsew[2:0], immType[3:0]}``
concat consumed by ``VecImmExtractor``; the encodings 8/9/18/19/28/29/38/39 are
that concat. ``_expected_imm`` recomputes the extension from the accepted spec,
never from the RTL mux.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_1.env import minimal_legal_uop

pytestmark = [pytest.mark.api]

_INTERNAL_PREFIX = "IssuePipeVialu_1_top.IssuePipeVialu_1."


def _has_internal_signals(dut):
    """Return True only when the native DUT was built with mem_direct or VPI."""
    raw = getattr(dut, "dut", None)
    if raw is None:
        return False
    cfg_ptr = getattr(raw, "GetXSignalCFGBasePtr", None)
    if callable(cfg_ptr) and cfg_ptr() != 0:
        return True
    vpi_ptr = getattr(raw, "GetVPIFuncPtr", None)
    if callable(vpi_ptr) and vpi_ptr("vpi_get") != 0:
        return True
    return False


def _stage_valids(env):
    """Observe the real is0/is1/is2/ex0 valid bits on this cycle, or None if unavailable."""
    if not _has_internal_signals(getattr(env, "dut")):
        return None
    values = []
    for name in ("is0_valid", "is1_valid", "is2_valid", "ex0_valid"):
        node = getattr(env, "dut").GetInternalSignal(_INTERNAL_PREFIX + name)
        assert node is not None, f"internal signal {name} unavailable for stage observation"
        values.append(int(node.value))
    return tuple(values)


def _assert_stage_valids(env, expected):
    valids = _stage_valids(env)
    if valids is not None:
        assert valids == expected
    else:
        assert env.snapshot().ex0_valid == expected[3]


def _assert_stage_valid(env, idx, expected):
    valids = _stage_valids(env)
    if valids is not None:
        assert valids[idx] == expected
    elif idx == 3:
        assert env.snapshot().ex0_valid == expected


# {vsew, immType} concat -> (lane width, signed) per the accepted spec.
_IMM_ENCODINGS = {
    0x08: (8, True),
    0x09: (8, False),
    0x18: (16, True),
    0x19: (16, False),
    0x28: (32, True),
    0x29: (32, False),
    0x38: (64, True),
    0x39: (64, False),
}


def _expected_imm(imm, imm_type, vsew):
    """Independent 128-bit immediate-extension result for {vsew,immType}."""
    selector = ((int(vsew) & 0x7) << 4) | (int(imm_type) & 0xF)
    if selector not in _IMM_ENCODINGS:
        return 0
    width, signed = _IMM_ENCODINGS[selector]
    element = int(imm) & 0x1F
    if signed and (element & 0x10):
        element -= 0x20
    element &= (1 << width) - 1
    repeats = 128 // width
    result = 0
    for index in range(repeats):
        result |= element << (width * index)
    return result


def _identity(uop):
    return (int(uop.robIdx_flag) & 1, int(uop.robIdx_value) & 0xFF)


def _drive_to_ex0(env, uop, *, rf=None, vl_data=0):
    """Offer, check the is1 read request, drive RF data, and reach ex0."""
    result = env.offer(uop)
    assert result.presented is True
    assert result.blocked_by_rdfail is False
    assert result.expected_accepted is True
    assert env.outstanding(), "accepted uop must stay an outstanding obligation"
    env.read_request()
    if rf is not None:
        env.set_read_data(rf, vl_data=vl_data)
    done = env.wait_completion(identity=_identity(uop), timeout_cycles=10)
    assert int(done.ex0_valid) == 1
    return done


# ---------------------------------------------------------------------------
# S-ADMIT family
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-ADMIT-IDLE")
def test_admit_idle_holds_every_stage_invalid(pipe_vialu_1__env):
    """Hold dispatch.is0.valid=0 for several cycles and prove nothing advances.

    Expected: is0/is1/is2/ex0 valid stay 0, no read request, no response fail and
    no wakeup; the accepted-obligation ledger stays empty. Oracle: R-ADMIT
    "payload registers do not update while valid=0" (inferred).
    """
    env = pipe_vialu_1__env
    samples = 0
    for _ in range(4):
        env.idle(1)
        observation = env.snapshot()
        _assert_stage_valids(env, (0, 0, 0, 0))
        assert observation.vp_rd_ren == (0, 0, 0)
        assert observation.v0_rd_ren == 0
        assert observation.vl_rd_ren == 0
        assert observation.is0_success == 0
        assert observation.is0_fail == 0
        assert observation.is1_success == 0
        assert observation.is1_fail == 0
        assert observation.wakeup_wen == 0
        assert observation.ex0_valid == 0
        samples += 1
    assert samples == 4
    summary = env.finish(timeout_cycles=0, observe_cycles=1)
    assert summary["offered"] == 0
    assert summary["accepted"] == 0
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-ADMIT-FLUSH-MISS")
def test_admit_flush_miss_keeps_accepted_uop_alive(pipe_vialu_1__env):
    """A non-matching flush during acceptance must not clear the uop.

    Legal stimulus: accept robIdx (1,0x71,isFormer=1) while applying flush
    (1,0x72,level=0). That robIdx pair is a miss: level=0 disables the same-entry
    term, flag is equal so the flag/value term is 0, and the values differ.
    Expected: the uop is still admitted (read request present) and reaches ex0;
    a miss never cancels. Oracle: R-ADMIT/R-FLUSH miss rule (inferred).
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1,
        robIdx_value=0x71,
        robIdx_isFormer=1,
        psrc=(0x21, 0x22, 0x23),
        vpRen=(1, 0, 1),
        pdest=0x41,
        latency=1,
        vpWen=1,
    )
    env.offer(uop)
    env.set_flush(valid=1, robIdx_flag=1, robIdx_value=0x72, robIdx_isFormer=1, level=0)
    observation = env.read_request()
    assert observation.vp_rd_ren == (1, 0, 1)
    env.set_flush(valid=0)
    done = env.wait_completion(identity=_identity(uop), timeout_cycles=10)
    assert done.ex0_valid == 1
    assert done.ex0_robIdx_value == 0x71
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["accepted"] == 1
    assert summary["completed"] >= 1
    assert summary["cancelled"] == 0
    assert summary["outstanding"] == 0
    assert summary["violations"] == []


# ---------------------------------------------------------------------------
# S-OPERAND family
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-OPERAND-RF")
def test_operand_rf_selects_read_data_on_all_sources(pipe_vialu_1__env):
    """vpRen=(1,1,1) takes the supplied RF data on every lane.

    Independent expected: data_src_i equals the lane-i RF return supplied by the
    environment; data_v0=0 and data_vl follows the supplied VL return. Oracle:
    R-OPERAND vpRen=1 rule (inferred) plus the independent RF inputs.
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_value=0x42,
        vpRen=(1, 1, 1),
        psrc=(0x21, 0x22, 0x23),
        psrcVl_valid=1,
        psrcVl_bits=0x05,
        pdest=0x42,
        latency=2,
    )
    rf = (0x1111, 0x2222, 0x3333)
    done = _drive_to_ex0(env, uop, rf=rf, vl_data=0xAA)
    assert done.ex0_data_src == rf
    assert done.ex0_data_v0 == 0
    assert done.ex0_data_vl == 0xAA
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["accepted"] == 1
    assert summary["completed"] >= 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-OPERAND-IMM")
def test_operand_imm_sign_extends_matching_encoding(pipe_vialu_1__env):
    """vpRen=(0,0,0) with {vsew=0,immType=8} takes the sign-extended immediate.

    Selector 0x08 selects 8-bit signed elements; imm=0b10101 sign-extends to
    0xF5 per 8-bit lane across the full 128 bits. RF data is supplied as a
    distractor and must be ignored. Oracle: R-OPERAND extension rule (inferred)
    and an independent bit-extension calculation.
    """
    env = pipe_vialu_1__env
    imm = 0b10101
    uop = minimal_legal_uop(
        robIdx_value=0x43,
        vpRen=(0, 0, 0),
        psrc=(0, 0, 0),
        psrcV0_valid=0,
        psrcVl_valid=0,
        imm=imm,
        immType=8,
        vtype_vsew=0,
        pdest=0x43,
        latency=1,
    )
    expected = _expected_imm(imm, 8, 0)
    assert expected == int("F5" * 16, 16)
    done = _drive_to_ex0(env, uop, rf=(0xDEAD, 0xBEEF, 0xCAFE), vl_data=0x55)
    assert done.ex0_data_src == (expected, expected, expected)
    assert done.ex0_data_v0 == 0
    assert done.ex0_data_imm == imm
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] >= 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-OPERAND-MIX")
def test_operand_mix_selects_each_source_independently(pipe_vialu_1__env):
    """Mixed vpRen=(1,0,1) resolves each lane by its own select.

    Enabled lanes 0 and 2 take their RF returns; disabled lane 1 takes the
    0x09 (8-bit zero-extend) immediate. Oracle: R-OPERAND per-source selection
    (inferred) and an independent extension calculation.
    """
    env = pipe_vialu_1__env
    imm = 0b01010
    uop = minimal_legal_uop(
        robIdx_value=0x44,
        vpRen=(1, 0, 1),
        psrc=(0x31, 0x32, 0x33),
        psrcVl_valid=1,
        psrcVl_bits=0x0C,
        imm=imm,
        immType=9,
        vtype_vsew=0,
        pdest=0x44,
        latency=2,
    )
    rf = (0xAAAA, 0xBBBB, 0xCCCC)
    imm_expected = _expected_imm(imm, 9, 0)
    assert imm_expected == int("0A" * 16, 16)
    done = _drive_to_ex0(env, uop, rf=rf, vl_data=0x33)
    assert done.ex0_data_src == (rf[0], imm_expected, rf[2])
    assert done.ex0_data_v0 == 0
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] >= 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-OPERAND-IMM-MISS")
def test_operand_imm_miss_returns_zero(pipe_vialu_1__env):
    """An unmatched {vsew,immType} concat makes every immediate lane 0.

    Selector (vsew=2, immType=0) = 0x20 is outside the supported set, so each
    data_src_i is 0. Oracle: R-OPERAND "no match yields 0" (inferred).
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_value=0x45,
        vpRen=(0, 0, 0),
        psrc=(0, 0, 0),
        imm=0b11111,
        immType=0,
        vtype_vsew=2,
        pdest=0x45,
        latency=1,
    )
    assert _expected_imm(0b11111, 0, 2) == 0
    done = _drive_to_ex0(env, uop, rf=(0x1, 0x2, 0x3), vl_data=0x0F)
    assert done.ex0_data_src == (0, 0, 0)
    assert done.ex0_data_v0 == 0
    assert done.ex0_data_imm == 0b11111
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] >= 1
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# S-EX0 family
# ---------------------------------------------------------------------------

_EX0_CTRL_FIELDS = (
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "uopIdx",
    "fuType",
    "opcode",
    "latency",
    "vpWen",
    "pdest",
    "v0Wen",
    "pdestV0",
    "vxsatWen",
    "vm",
    "src12Rev",
    "vtype_illegal",
    "vtype_vma",
    "vtype_vta",
    "vtype_vsew",
    "vtype_vlmul",
)


@pytest.mark.scenario("S-EX0-LAUNCH")
def test_ex0_launch_forwards_fields_at_registered_phase(pipe_vialu_1__env):
    """Forward a legal uop to the registered ex0 launch and compare every field.

    Phase: the VFEX3 is2->ex0 sample happens before out_ex0; ex0_valid must stay
    0 during the is1 and is2 cycles and only appear on the following edge.
    Expected: every ctrl field equals the offered uop, data_src equals the RF
    lanes, data_v0=0, data_vl/data_imm follow the inputs, and the wback v0 data /
    exceptionVec_2 constants are 0. Oracle: R-EX0 delivery/phase rule (inferred).
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1,
        robIdx_value=0x73,
        robIdx_isFormer=1,
        chanelIdx=5,
        uopIdx=3,
        fuType=0x00123456,
        opcode=0x123,
        vpRen=(1, 1, 1),
        psrc=(0x41, 0x42, 0x43),
        psrcV0_valid=1,
        psrcV0_bits=0x0A,
        psrcVl_valid=1,
        psrcVl_bits=0x0B,
        imm=0b10011,
        immType=9,
        vtype_vsew=0,
        pdest=0x46,
        v0Wen=1,
        vlWen=1,
        pdestV0=0x1E,
        vxsatWen=1,
        latency=1,
        vm=1,
        src12Rev=1,
        vtype_illegal=1,
        vtype_vma=1,
        vtype_vta=1,
        vtype_vlmul=5,
        vpWen=1,
    )
    rf = (0x1234, 0x5678, 0x9ABC)
    result = env.offer(uop)
    assert result.expected_accepted is True
    env.read_request()
    env.set_read_data(rf, vl_data=0x5A)
    env.cycle(1)  # uop now in is1
    assert env.snapshot().ex0_valid == 0
    env.cycle(1)  # uop now in is2
    assert env.snapshot().ex0_valid == 0
    done = env.wait_completion(identity=_identity(uop), timeout_cycles=6)
    assert int(done.ex0_valid) == 1
    raw = done.raw["ex0"]
    for name in _EX0_CTRL_FIELDS:
        assert raw[name] == int(getattr(uop, name)), f"ex0 ctrl {name}"
    assert done.ex0_data_src == rf
    assert done.ex0_data_v0 == 0
    assert done.ex0_data_vl == 0x5A
    assert done.ex0_data_imm == uop.imm
    assert done.raw["wb"]["v0_data"] == 0
    assert done.raw["wb"]["rob_exceptionVec_2"] == 0
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] == 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-EX0-FLUSH-IS2")
def test_ex0_flush_is2_cancels_launch(pipe_vialu_1__env):
    """A matching flush while the uop is in is2 cancels the ex0 launch.

    The uop is advanced to is1, a matching flush is asserted, then one edge
    moves it to is2 (flush not yet sampled) and the next edge samples the hit
    and blocks ex0Next. Expected: is2 is cleared, out_ex0 never goes valid, and
    a flush-free control uop still launches. Oracle: R-EX0/R-FLUSH hit rule.
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1, robIdx_value=0x74, robIdx_isFormer=0, pdest=0x47, latency=0, vpWen=1
    )
    env.offer(uop)
    env.read_request()  # uop in is0
    env.cycle(1)  # uop in is1
    _assert_stage_valid(env, 1, 1)
    env.set_flush(valid=1, robIdx_flag=1, robIdx_value=0x74, robIdx_isFormer=0, level=1)
    env.cycle(1)  # uop in is2, flush not yet sampled
    _assert_stage_valid(env, 2, 1)
    assert env.snapshot().ex0_valid == 0
    env.cycle(1)  # flush sampled: is2 -> ex0 blocked
    _assert_stage_valids(env, (0, 0, 0, 0))
    assert env.snapshot().ex0_valid == 0
    env.set_flush(valid=0)
    env.cycle(2)
    assert env.snapshot().ex0_valid == 0
    env.checker.record_cancel(_identity(uop))

    control = minimal_legal_uop(
        robIdx_flag=1, robIdx_value=0x75, robIdx_isFormer=0, pdest=0x48, latency=1, vpWen=1
    )
    env.offer(control)
    env.read_request()
    done = env.wait_completion(identity=_identity(control), timeout_cycles=10)
    assert done.ex0_valid == 1
    assert done.ex0_robIdx_value == 0x75
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] >= 1
    assert summary["cancelled"] >= 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-EX0-FLUSH-EX0")
def test_ex0_flush_ex0_clears_output_valid(pipe_vialu_1__env):
    """A uop already at ex0 clears on the next edge; no second launch occurs.

    A flush matching the ex0 robIdx is asserted while out_ex0 is valid. Expected:
    after one edge out_ex0_valid is 0 and the identity never appears again, so
    the checker records exactly one completion. Oracle: R-FLUSH hit-clears rule.
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=0, robIdx_value=0x76, robIdx_isFormer=0, pdest=0x49, latency=0, vpWen=1
    )
    env.offer(uop)
    env.read_request()
    done = env.wait_completion(identity=_identity(uop), timeout_cycles=10)
    assert done.ex0_valid == 1
    assert done.ex0_robIdx_value == 0x76
    env.set_flush(valid=1, robIdx_flag=0, robIdx_value=0x76, robIdx_isFormer=0, level=1)
    env.cycle(1)
    assert env.snapshot().ex0_valid == 0
    env.cycle(2)
    assert env.snapshot().ex0_valid == 0
    env.set_flush(valid=0)
    env.cycle(1)
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] == 1
    assert summary["outstanding"] == 0
    assert summary["violations"] == []


# ---------------------------------------------------------------------------
# S-WAKEUP family
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WAKEUP-LATENCY")
def test_wakeup_latency_matches_level_index(pipe_vialu_1__env):
    """Only the stage whose index equals latency drives the wakeup.

    For latency 0/1/2/3 the uop is observed at is0/is1/is2/ex0 respectively.
    Expected: wakeup_wen is 1 only at that stage, wakeup_pdest equals pdest[6:0],
    delay is 0, and every non-matching stage reports wen=0.
    Oracle: R-WAKEUP latency->stage mapping (inferred).
    """
    env = pipe_vialu_1__env
    for latency in (0, 1, 2, 3):
        uop = minimal_legal_uop(
            robIdx_flag=0,
            robIdx_value=0x30 + latency,
            vpRen=(1, 0, 1),
            fuType=0,
            pdest=0x50 + latency,
            latency=latency,
            vpWen=1,
        )
        env.offer(uop)
        env.read_request()  # uop in is0
        observed = [env.snapshot()]
        for _ in range(2):
            env.cycle(1)
            observed.append(env.snapshot())  # is1, is2
        done = env.wait_completion(identity=_identity(uop), timeout_cycles=10)
        observed.append(done)  # ex0
        for stage, obs in enumerate(observed):
            expected_wen = 1 if stage == latency else 0
            assert obs.wakeup_wen == expected_wen, (
                f"latency={latency} stage={stage} wen={obs.wakeup_wen}"
            )
            if expected_wen:
                assert obs.wakeup_pdest == (uop.pdest & 0x7F)
            assert obs.wakeup_delay == 0
        summary = env.finish(timeout_cycles=2, observe_cycles=1)
        assert summary["completed"] >= 1
        assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-FUTYPE-EXCLUDE")
def test_wakeup_futype_exclude_blocks_broadcast(pipe_vialu_1__env):
    """fuType[23] or [25] set suppresses the wakeup at the matching stage.

    Each uop uses latency=1 and is observed in is1. The control (fuType=0)
    produces wen=1; the three exclude variants must produce wen=0 while still
    completing normally. Oracle: R-WAKEUP fuType exclusion (inferred).
    """
    env = pipe_vialu_1__env
    variants = {
        "control": 0,
        "exclude23": 1 << 23,
        "exclude25": 1 << 25,
        "exclude_both": (1 << 23) | (1 << 25),
    }
    for index, (label, fu_type) in enumerate(variants.items()):
        uop = minimal_legal_uop(
            robIdx_flag=0,
            robIdx_value=0x60 + index,
            vpRen=(1, 0, 1),
            fuType=fu_type,
            pdest=0x54,
            latency=1,
            vpWen=1,
        )
        env.offer(uop)
        env.read_request()
        env.cycle(1)  # uop in is1, latency matches is1
        obs = env.snapshot()
        expected_wen = 1 if label == "control" else 0
        assert obs.wakeup_wen == expected_wen, f"{label} wen={obs.wakeup_wen}"
        if expected_wen:
            assert obs.wakeup_pdest == (uop.pdest & 0x7F)
        done = env.wait_completion(identity=_identity(uop), timeout_cycles=10)
        assert done.ex0_valid == 1
        summary = env.finish(timeout_cycles=2, observe_cycles=1)
        assert summary["completed"] >= 1
        assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-VPWEN-OFF")
def test_wakeup_vpwen_off_produces_no_broadcast(pipe_vialu_1__env):
    """vpWen=0 suppresses the wakeup at every stage, including a matching one.

    A latency=0 uop with vpWen=0 is observed at is0/is1/is2/ex0; wakeup_wen must
    stay 0 throughout and the uop still completes. Oracle: R-WAKEUP vpWen gate.
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=0,
        robIdx_value=0x2E,
        vpRen=(1, 0, 1),
        fuType=0,
        pdest=0x55,
        latency=0,
        vpWen=0,
    )
    env.offer(uop)
    env.read_request()  # is0, latency matches is0 but vpWen=0
    assert env.snapshot().wakeup_wen == 0
    env.cycle(1)  # is1
    assert env.snapshot().wakeup_wen == 0
    env.cycle(1)  # is2
    assert env.snapshot().wakeup_wen == 0
    done = env.wait_completion(identity=_identity(uop), timeout_cycles=10)
    assert done.wakeup_wen == 0
    env.idle(2)
    assert env.snapshot().wakeup_wen == 0
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] >= 1
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# S-FLUSH family
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-FLUSH-HIT")
def test_flush_hit_clears_inflight_valid(pipe_vialu_1__env):
    """A matching flush clears an in-flight is1 uop before it reaches the output.

    The uop is admitted to is0, the matching flush is asserted, then the next
    two edges move it to is1 and block the is1->is2 transition. Expected: the
    stage valids clear and no ex0 completion appears. Oracle: R-FLUSH hit rule.
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1, robIdx_value=0x77, robIdx_isFormer=0, psrc=(0x51, 0x52, 0x53),
        vpRen=(1, 0, 1), pdest=0x4A, latency=0, vpWen=1,
    )
    env.offer(uop)
    env.read_request()  # is0
    env.set_flush(valid=1, robIdx_flag=1, robIdx_value=0x77, robIdx_isFormer=0, level=1)
    env.cycle(1)  # is0 -> is1
    _assert_stage_valid(env, 1, 1)
    env.cycle(1)  # flush sampled: is1 -> is2 blocked
    _assert_stage_valids(env, (0, 0, 0, 0))
    assert env.snapshot().ex0_valid == 0
    env.set_flush(valid=0)
    env.cycle(2)
    assert env.snapshot().ex0_valid == 0
    env.checker.record_cancel(_identity(uop))
    summary = env.finish(timeout_cycles=0, observe_cycles=1)
    assert summary["cancelled"] == 1
    assert summary["completed"] == 0
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-FLUSH-MISS")
def test_flush_miss_preserves_inflight_uop(pipe_vialu_1__env):
    """A non-matching flush leaves an in-flight uop to complete to ex0.

    The uop (0,0x78) is in flight while flush (0,0xFF,level=0) is asserted; the
    values differ and level=0, so this is a miss. Expected: the uop reaches ex0.
    Oracle: R-FLUSH miss-preserves rule (inferred).
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=0, robIdx_value=0x78, robIdx_isFormer=0, psrc=(0x54, 0x55, 0x56),
        vpRen=(1, 0, 1), pdest=0x4B, latency=1, vpWen=1,
    )
    env.offer(uop)
    env.read_request()  # is0
    env.set_flush(valid=1, robIdx_flag=0, robIdx_value=0xFF, robIdx_isFormer=0, level=0)
    env.cycle(1)  # is1
    env.cycle(1)  # is2, flush sampled but miss
    _assert_stage_valid(env, 2, 1)
    env.set_flush(valid=0)
    done = env.wait_completion(identity=_identity(uop), timeout_cycles=10)
    assert done.ex0_valid == 1
    assert done.ex0_robIdx_value == 0x78
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["accepted"] == 1
    assert summary["completed"] >= 1
    assert summary["cancelled"] == 0
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-FLUSH-MISS")
def test_flush_same_identity_level_miss_preserves_ex0(pipe_vialu_1__env):
    """A same-identity flush with level=0 must not cancel an in-flight former uop.

    The uop robIdx (0,0x7A,isFormer=1) equals the flush robIdx, but level=0
    disables the same-entry term and the flag/value term needs value>flush_value
    (equal here), so this is a legal miss despite the coincident identity.
    Expected: the uop still reaches ex0 and stays valid through the holding flush
    edge; identity coincidence alone never cancels. Oracle: R-FLUSH hit/miss rule
    (inferred). Other level/isFormer combinations remain OPEN-FLUSH-01.
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=0, robIdx_value=0x7A, robIdx_isFormer=1,
        psrc=(0x6A, 0x6B, 0x6C), vpRen=(1, 0, 1), pdest=0x4D, latency=1, vpWen=1,
    )
    env.offer(uop)
    env.read_request()  # uop resident in is0
    env.set_flush(valid=1, robIdx_flag=0, robIdx_value=0x7A, robIdx_isFormer=1, level=0)
    env.cycle(1)  # is0 -> is1: level-0 same-identity flush is a miss
    _assert_stage_valid(env, 1, 1)
    env.cycle(1)  # is1 -> is2: still a miss
    _assert_stage_valid(env, 2, 1)
    env.cycle(1)  # is2 -> ex0 while the coincident flush is held
    observation = env.snapshot()
    assert observation.ex0_valid == 1
    assert observation.ex0_robIdx_value == 0x7A
    env.set_flush(valid=0)
    env.cycle(2)
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] == 1
    assert summary["cancelled"] == 0
    assert summary["outstanding"] == 0
    assert summary["violations"] == []


@pytest.mark.scenario("S-FLUSH-LEVELS")
@pytest.mark.parametrize("stage", ("is0", "is1", "is2", "ex0"))
def test_flush_levels_clear_only_the_hit_stage(pipe_vialu_1__env, stage):
    """Hit the in-flight uop at one stage and prove no launch escapes.

    The flush is held while the uop advances so the hit is sampled at the target
    transition: is0 blocks admission, is1 blocks is0->is1->is2, and is2 blocks
    is2->ex0. For ex0 the uop is launched first, then the matching flush is
    applied and out_ex0 clears on the next edge. Oracle: R-FLUSH per-stage rule.
    """
    env = pipe_vialu_1__env
    base = dict(
        robIdx_flag=1, robIdx_value=0x79, robIdx_isFormer=0,
        psrc=(0x57, 0x58, 0x59), vpRen=(1, 0, 1), pdest=0x4C, latency=1, vpWen=1,
    )
    uop = minimal_legal_uop(**base)
    flush = dict(valid=1, robIdx_flag=1, robIdx_value=0x79, robIdx_isFormer=0, level=1)

    if stage == "is0":
        env.offer(uop)
        env.set_flush(**flush)
        env.cycle(1)  # admission edge: is0 holds the uop, flush suppresses is1
        _assert_stage_valid(env, 0, 1)
        assert env.snapshot().vp_rd_ren == (0, 0, 0)
        env.cycle(1)  # flush sampled: is0 -> is1 blocked, is0 cleared
        _assert_stage_valids(env, (0, 0, 0, 0))
        assert env.snapshot().vp_rd_ren == (0, 0, 0)
        env.set_flush(valid=0)
        env.cycle(2)
        assert env.snapshot().ex0_valid == 0
        env.checker.record_cancel(_identity(uop))
        summary = env.finish(timeout_cycles=0, observe_cycles=1)
        assert summary["cancelled"] == 1
        assert summary["completed"] == 0
        assert summary["outstanding"] == 0
        return

    if stage == "is1":
        env.offer(uop)
        env.read_request()  # is0
        env.set_flush(**flush)
        env.cycle(1)  # is1
        _assert_stage_valid(env, 1, 1)
        env.cycle(1)  # is1 -> is2 blocked
    elif stage == "is2":
        env.offer(uop)
        env.read_request()  # is0
        env.cycle(1)  # is1
        env.set_flush(**flush)
        env.cycle(1)  # is2
        _assert_stage_valid(env, 2, 1)
        env.cycle(1)  # is2 -> ex0 blocked
    else:  # ex0
        env.offer(uop)
        env.read_request()
        done = env.wait_completion(identity=_identity(uop), timeout_cycles=10)
        assert done.ex0_valid == 1
        env.set_flush(**flush)
        env.cycle(1)
        assert env.snapshot().ex0_valid == 0
        env.cycle(2)
        assert env.snapshot().ex0_valid == 0
        env.set_flush(valid=0)
        env.cycle(1)
        summary = env.finish(timeout_cycles=2, observe_cycles=1)
        assert summary["completed"] == 1
        assert summary["outstanding"] == 0
        return

    _assert_stage_valids(env, (0, 0, 0, 0))
    assert env.snapshot().ex0_valid == 0
    env.set_flush(valid=0)
    env.cycle(2)
    assert env.snapshot().ex0_valid == 0
    env.checker.record_cancel(_identity(uop))
    summary = env.finish(timeout_cycles=0, observe_cycles=1)
    assert summary["cancelled"] == 1
    assert summary["completed"] == 0
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# S-RESPONSE family
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RESPONSE-LEVELS")
def test_response_levels_across_progress_idle_and_fail(pipe_vialu_1__env):
    """Compare all four response levels on idle, progress and is0-fail cycles.

    Expected: is0.success=0 and is1.fail=0 always; is1.success=is2Next_valid
    (1 when the uop is in is1); is0.fail=is0_valid & (RdFail & LdCancel).
    Oracle: R-RESPONSE assignment facts (inferred); protocol intent stays open
    under OPEN-INTENT-01.
    """
    env = pipe_vialu_1__env
    idle = env.snapshot()
    assert (idle.is0_success, idle.is0_fail, idle.is1_success, idle.is1_fail) == (0, 0, 0, 0)

    progress = minimal_legal_uop(
        robIdx_flag=0, robIdx_value=0x7C, robIdx_isFormer=0,
        psrc=(0x5A, 0x5B, 0x5C), vpRen=(1, 0, 1), pdest=0x5C, latency=1, vpWen=1,
    )
    env.offer(progress)
    at_is0 = env.read_request()
    assert at_is0.is0_success == 0
    assert at_is0.is1_fail == 0
    assert at_is0.is0_fail == 0
    assert at_is0.is1_success == 0  # is2Next_valid is 0 while the uop is in is0
    env.cycle(1)  # uop in is1 -> is2Next_valid = 1
    at_is1 = env.snapshot()
    assert at_is1.is0_success == 0
    assert at_is1.is1_fail == 0
    assert at_is1.is1_success == 1
    env.wait_completion(identity=_identity(progress), timeout_cycles=10)
    env.cycle(1)  # let ex0 clear

    fail = minimal_legal_uop(
        robIdx_flag=0, robIdx_value=0x7D, robIdx_isFormer=0,
        psrc=(0x5D, 0x5E, 0x5F), vpRen=(1, 0, 1), pdest=0x5D, latency=1, vpWen=1,
    )
    env.offer(fail, rd_fail=1, ld_cancel=1)
    at_fail = env.read_request()
    assert at_fail.is0_fail == 1  # is0_valid & is0Failed
    assert at_fail.is0_success == 0
    assert at_fail.is1_fail == 0
    assert at_fail.is1_success == 0
    summary = env.finish(timeout_cycles=0, observe_cycles=1)
    assert summary["accepted"] == 1
    assert summary["cancelled"] == 1
    assert summary["completed"] >= 1
    assert summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# S-RESET family
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RESET-INFLIGHT")
def test_reset_inflight_clears_valid_without_phantom_advance(pipe_vialu_1__env):
    """Reset with a uop in flight clears all stage valids and advances nothing.

    Expected: is0/is1/is2/ex0 valid are 0 after the reset pulse, no read request
    or wakeup survives, and idle edges produce no ghost transaction. Oracle:
    R-RESET "clears only stage valids" (inferred); payload is not judged.
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1, robIdx_value=0x7E, robIdx_isFormer=0,
        psrc=(0x60, 0x61, 0x62), vpRen=(1, 0, 1), pdest=0x5E, latency=1, vpWen=1,
    )
    env.offer(uop)
    env.read_request()  # is0
    env.cycle(1)  # is1
    _assert_stage_valid(env, 1, 1)
    env.reset()
    _assert_stage_valids(env, (0, 0, 0, 0))
    after = env.snapshot()
    assert after.vp_rd_ren == (0, 0, 0)
    assert after.ex0_valid == 0
    assert after.is1_success == 0
    assert after.wakeup_wen == 0
    for _ in range(3):
        env.idle(1)
        _assert_stage_valids(env, (0, 0, 0, 0))
        assert env.snapshot().ex0_valid == 0
    env.checker.record_cancel(_identity(uop))
    summary = env.finish(timeout_cycles=0, observe_cycles=1)
    assert summary["cancelled"] == 1
    assert summary["completed"] == 0
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RESET-RELEASE")
def test_reset_release_accepts_fresh_uop(pipe_vialu_1__env):
    """After reset a fresh uop is accepted and advances with no stale state.

    An old uop is put in flight, reset clears it, then a fresh uop is admitted
    and tracked to ex0. Expected: the fresh read request/identity is correct and
    exactly the fresh identity completes. Oracle: R-RESET release rule.
    """
    env = pipe_vialu_1__env
    old = minimal_legal_uop(
        robIdx_flag=0, robIdx_value=0x7F, robIdx_isFormer=0,
        psrc=(0x63, 0x64, 0x65), vpRen=(1, 0, 1), pdest=0x5F, latency=1, vpWen=1,
    )
    env.offer(old)
    env.read_request()
    env.cycle(1)
    env.reset()
    env.checker.record_cancel(_identity(old))

    fresh = minimal_legal_uop(
        robIdx_flag=1, robIdx_value=0x20, robIdx_isFormer=0,
        psrc=(0x66, 0x67, 0x68), vpRen=(1, 0, 1), pdest=0x60, latency=1, vpWen=1,
    )
    env.offer(fresh)
    observation = env.read_request()
    assert observation.vp_rd_ren == (1, 0, 1)
    assert observation.vp_rd_identity[0] == (1, 0x20, 0)
    done = env.wait_completion(identity=_identity(fresh), timeout_cycles=10)
    assert done.ex0_valid == 1
    assert done.ex0_robIdx_value == 0x20
    summary = env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary["completed"] >= 1
    assert summary["cancelled"] >= 1
    assert summary["outstanding"] == 0
    assert summary["violations"] == []
