"""Per-scenario functional entries for the IssuePipeVialuVidivVfmacVfdiv issue
pipeline.

Every active scenario in ``docs/spec/verification/IssuePipeVialuVidivVfmacVfdiv.md``
now has a real-DUT entry here.  The entries drive legal producer transactions
through :class:`env.Env`, derive the expected observation from the independent
input history and the documented ``#P-*`` contracts, compare it on the actual
exported ports, and close with a bounded completion ledger.  Numeric functional
unit results, the post-bypass operand selection, the exact ``immType`` expansion
table and the external integration protocols stay gaps/deferred in the
verification spec; they are not claimed here.

The scenarios that already had a proven implementation in ``tests/test_api.py``
are exercised through thin wrappers so the same real assertions are reused
instead of being rewritten.  The wrapper bodies are real DUT execution, not
empty templates.
"""

import ast
from pathlib import Path

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv import coverage

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import FlushRequest, make_minimal_uop, make_uop

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.tests.test_pipe_vialu_vidiv_vfmac_vfdiv_api import (
    test_api_accept_and_is0_first_response as _api_is0_accept,
    test_api_constant_outputs_hold_across_transaction as _api_constants,
    test_api_forward_and_read_requests as _api_forward_readreq,
    test_api_is0_fail_blocks_forward as _api_is0_fail,
    test_api_is0_wtfail_alone_does_not_fail as _api_is0_wtfail,
    test_api_operand_src0_immediate_suppressed_by_fp_ren as _api_operand_src0,
    test_api_operand_vp_select_and_ex0_entry as _api_operand_vp,
)

_TESTS_DIR = Path(__file__).resolve().parent

_READ_RENS = (
    "out_is1FpRdAddrNext_0_ren",
    "out_is1VpRdAddrNext_0_ren",
    "out_is1VpRdAddrNext_1_ren",
    "out_is1VpRdAddrNext_2_ren",
    "out_is1V0RdAddrNext_0_ren",
    "out_is1VlRdAddrNext_0_ren",
)


def _uop_id(value, flag=0, is_former=0):
    return (flag, value, is_former)


async def _drain(env, cycles=5):
    """Drive idle cycles to let the pipeline settle before the next transaction."""
    for _ in range(cycles):
        await env.idle_cycle()


def _declared_scenario_ids():
    """Collect every ``@pytest.mark.scenario(...)`` id in the test path.

    This is a source-level bookkeeping scan; it does not execute any DUT and
    does not prove that a tagged case really drives or compares anything.
    """
    declared = set()
    for path in sorted(_TESTS_DIR.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                func = decorator.func
                if not (
                    isinstance(func, ast.Attribute)
                    and func.attr == "scenario"
                    and isinstance(func.value, ast.Attribute)
                    and func.value.attr == "mark"
                    and isinstance(func.value.value, ast.Name)
                    and func.value.value.id == "pytest"
                ):
                    continue
                for arg in decorator.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        declared.add(arg.value)
    return declared


@pytest.mark.selftest
def test_active_scenario_entries():
    """Every active scenario has an entry; gap/out-of-domain ids are not claimed.

    This test proves bookkeeping only.
    """
    declared = _declared_scenario_ids()
    active = {
        scenario
        for scenario, group in coverage.SCENARIO_GROUPS.items()
        if group is not None
    }
    unproven = {
        scenario
        for scenario, group in coverage.SCENARIO_GROUPS.items()
        if group is None
    }
    missing = sorted(active - declared)
    assert not missing, (
        "active scenarios without a registered test entry: " + ", ".join(missing)
    )
    leaked = sorted(unproven & declared)
    assert not leaked, (
        "gap/out-of-domain scenarios must not be claimed by a functional test: "
        + ", ".join(leaked)
    )


# ---------------------------------------------------------------------------
# Scenarios already proven in tests/test_api.py: reuse the real DUT assertions.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-IS0-ACCEPT")
async def test_scenario_is0_accept(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-IS0-ACCEPT: reuse the proven accept / first-response / ex0 test."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_is0_accept(env)


@pytest.mark.scenario("S-IS1-FORWARD-PASS")
async def test_scenario_is1_forward_pass(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-IS1-FORWARD-PASS: reuse the proven forward + read-request test."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_forward_readreq(env)


@pytest.mark.scenario("S-READREQ-ISSUE")
async def test_scenario_readreq_issue(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-READREQ-ISSUE: reuse the proven fp/vp/v0/vl read-request test."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_forward_readreq(env)


@pytest.mark.scenario("S-IS1-FORWARD-FAIL")
async def test_scenario_is1_forward_fail(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-IS1-FORWARD-FAIL: reuse the proven is0Failed forwarding block test."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_is0_fail(env)


@pytest.mark.scenario("S-IS0-FAIL-BRANCHES")
async def test_scenario_is0_fail_branches(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-IS0-FAIL-BRANCHES: reuse the proven rdFail&ldCancel fail branch test."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_is0_fail(env)


@pytest.mark.scenario("S-IS0-FAIL-BRANCHES")
async def test_scenario_is0_fail_branches_wtfail(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-IS0-FAIL-BRANCHES: reuse the proven wtFail-only no-fail control."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_is0_wtfail(env)


@pytest.mark.scenario("S-OPERAND-VP-SELECT")
async def test_scenario_operand_vp_select(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-OPERAND-VP-SELECT: reuse the proven three-vp-source selection test."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_operand_vp(env)


@pytest.mark.scenario("S-EXEC-ENTRY-PAYLOAD")
async def test_scenario_exec_entry_payload(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-EXEC-ENTRY-PAYLOAD: reuse the proven ex0 pre-bypass payload test."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_operand_vp(env)


@pytest.mark.scenario("S-OPERAND-SRC0-IMM")
async def test_scenario_operand_src0_imm(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-OPERAND-SRC0-IMM: reuse the proven src_0 fp-ren immediate suppression."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_operand_src0(env)


@pytest.mark.scenario("S-CONST-OUT")
async def test_scenario_const_out(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """S-CONST-OUT: reuse the proven constant-output transaction test."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await _api_constants(env)


# ---------------------------------------------------------------------------
# Newly implemented active scenarios.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-IS0-VALID-LOW")
async def test_scenario_is0_valid_low(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-IS0-ACCEPT / C-IS0-ACCEPT: valid=0 idle and recovery.

    Independent expected: an idle ``in_is0Next_valid=0`` cycle produces no new
    read request, response or writeback (the shadow of is0 stays empty); after
    recovery a legal uop enters is0, is forwarded and reaches ex0.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x31
    for _ in range(3):
        snap = await env.idle_cycle()
        for name in _READ_RENS:
            assert snap.get(name) == 0, name
        assert snap.get("out_is0Resp_fail") == 0
        assert snap.get("out_is1Resp_success") == 0
        assert snap.get("out_is1Resp_fail") == 0
        assert snap.get("out_robWbNext_valid") == 0

    uop = make_minimal_uop(rob_idx_value=rob, latency=0)
    result = await env.present(uop)
    assert result.accepted is True
    assert env.acceptance(_uop_id(rob)) == result.cycle

    saw_is1 = False
    ex0 = None
    for _ in range(6):
        snap = await env.idle_cycle()
        if snap.get("out_is1Resp_success"):
            saw_is1 = True
            assert snap.get("out_is1Resp_fail") == 0
        if snap.get("out_ex0_valid"):
            ex0 = snap
            break
    assert saw_is1, "recovered uop never produced an is1 success"
    assert ex0 is not None, "recovered uop never reached ex0"
    assert ex0.get("out_ex0_bits_ctrl_robIdx_value") == rob

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
    assert summary["offered"] == 1
    assert summary["accepted"] == 1


@pytest.mark.scenario("S-READREQ-GATE")
async def test_scenario_readreq_gate(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-IS1-READREQ / C-IS1-READREQ: ren gating.

    Independent expected: an all-zero-ren uop emits no read request; a
    vpRen_0-only uop emits only the vp0 request with the 7-bit psrc truncation;
    fpRen_0 is gated by ``bypassDelay_0[1]``.
    """
    # All-zero ren: no read request of any kind.
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x41,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    snap = await env.idle_cycle()
    for name in _READ_RENS:
        assert snap.get(name) == 0, name
    await _drain(env, 4)

    # Partial request: only vp0.
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x42,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_psrc_0=0x85,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    snap = await env.idle_cycle()
    assert snap.get("out_is1VpRdAddrNext_0_ren") == 1
    assert snap.get("out_is1VpRdAddrNext_0_addr") == 0x85 & 0x7F
    for name in _READ_RENS:
        if name != "out_is1VpRdAddrNext_0_ren":
            assert snap.get(name) == 0, name
    await _drain(env, 4)

    # fp request gated off by bypassDelay_0[1]=0.
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x43,
        in_is0Next_bits_fpRen_0=1,
        in_is0Next_bits_psrc_0=0x9A,
        in_is0Next_bits_bypassDelay_0=0,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    snap = await env.idle_cycle()
    assert snap.get("out_is1FpRdAddrNext_0_ren") == 0
    await _drain(env, 4)

    # fp request allowed when bypassDelay_0[1]=1.
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x44,
        in_is0Next_bits_fpRen_0=1,
        in_is0Next_bits_psrc_0=0x9A,
        in_is0Next_bits_bypassDelay_0=2,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    snap = await env.idle_cycle()
    assert snap.get("out_is1FpRdAddrNext_0_ren") == 1
    assert snap.get("out_is1FpRdAddrNext_0_addr") == 0x9A

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-IS1-RESP-BRANCHES")
async def test_scenario_is1_response_branches(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-IS1-RESP / C-IS1-RESP: success vs fp-read-failure.

    Independent expected: ``success=is2Next_valid`` (1 with fp fail 0) and
    ``fail=is1_valid & fpRdFail`` (1 and success 0 when fp fails).  The two
    channels are never high together.
    """
    # Success branch.
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x51,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    await env.idle_cycle()  # is0 resident
    snap = await env.idle_cycle()  # is1 resident
    assert snap.get("out_is1Resp_success") == 1
    assert snap.get("out_is1Resp_fail") == 0
    await _drain(env, 4)

    # Failure branch: fp read failure blocks is2 and raises is1 fail.
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x52,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    await env.idle_cycle()  # is0 resident
    snap = await env.cycle({"in_is2FpRdFailNext_0": 1})  # is1 resident
    assert snap.get("out_is1Resp_fail") == 1
    assert snap.get("out_is1Resp_success") == 0
    await env.idle_cycle()
    assert (await env.idle_cycle()).get("out_ex0_valid") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-OPERAND-SRC12-IMM")
async def test_scenario_operand_src12_immediate(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-IS2-OPERAND / C-IS2-OPERAND: src_1/src_2 immediate selection.

    Independent expected from ``#P-IS2-OPERAND``: when ``vpRen_n=0`` src_n is the
    immediate path and does not depend on ``fpRen_n``; when ``vpRen_n=1`` src_n is
    the matching vp read data.  The exact 128-bit immediate expansion is a
    documented gap, so the immediate path is compared by equality across the
    ``fpRen_n`` variants and by difference from the vp read sentinel.

    The ``fpRen_1/fpRen_2=1`` variant is a control-field probe: these bits have
    no read-data port in this layer (S-INPUT-FP12 is out-of-domain), so it is
    explicitly marked out-of-domain and is never used as an fp1/fp2 data claim.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    imm = 0x1C
    vp1 = 0xAAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0000_1111
    vp2 = 0x0123_4567_89AB_CDEF_0123_4567_89AB_CDEF

    # Immediate path with fpRen_n=0.
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x61,
        in_is0Next_bits_imm=imm,
        in_is0Next_bits_immType=8,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    await env.idle_cycle()
    await env.cycle({
        "in_is2VpRdDataNext_1_data": vp1,
        "in_is2VpRdDataNext_2_data": vp2,
    })
    await env.idle_cycle()
    ex0 = await env.idle_cycle()
    assert ex0.get("out_ex0_valid") == 1
    src1_imm = ex0.get("out_ex0_bits_data_src_1")
    src2_imm = ex0.get("out_ex0_bits_data_src_2")
    assert src1_imm == src2_imm
    assert src1_imm != vp1
    assert src2_imm != vp2
    await _drain(env, 4)

    # Immediate path with fpRen_n=1: same value, fpRen_n must not suppress it.
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x62,
        in_is0Next_bits_fpRen_1=1,
        in_is0Next_bits_fpRen_2=1,
        in_is0Next_bits_imm=imm,
        in_is0Next_bits_immType=8,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop, allow_out_of_domain=True)
    assert result.accepted is True
    await env.idle_cycle()
    await env.cycle({
        "in_is2VpRdDataNext_1_data": vp1,
        "in_is2VpRdDataNext_2_data": vp2,
    })
    await env.idle_cycle()
    ex0 = await env.idle_cycle()
    assert ex0.get("out_ex0_valid") == 1
    assert ex0.get("out_ex0_bits_data_src_1") == src1_imm
    assert ex0.get("out_ex0_bits_data_src_2") == src2_imm
    await _drain(env, 4)

    # vp read path.
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x63,
        in_is0Next_bits_vpRen_1=1,
        in_is0Next_bits_vpRen_2=1,
        in_is0Next_bits_imm=imm,
        in_is0Next_bits_immType=8,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    await env.idle_cycle()
    await env.cycle({
        "in_is2VpRdDataNext_1_data": vp1,
        "in_is2VpRdDataNext_2_data": vp2,
    })
    await env.idle_cycle()
    ex0 = await env.idle_cycle()
    assert ex0.get("out_ex0_valid") == 1
    assert ex0.get("out_ex0_bits_data_src_1") == vp1
    assert ex0.get("out_ex0_bits_data_src_2") == vp2

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-OPERAND-VL-V0-IMM")
async def test_scenario_operand_vl_v0_imm(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-IS2-OPERAND / C-IS2-OPERAND: vl/v0/imm assembly.

    Independent expected: ``data_vl`` equals the VL read data, ``data_v0`` is 0,
    ``data_imm`` equals the 5-bit is1 imm.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x71
    imm = 0x0B
    vl = 0x3C
    uop = make_uop(
        in_is0Next_bits_robIdx_value=rob,
        in_is0Next_bits_imm=imm,
        in_is0Next_bits_immType=8,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    await env.idle_cycle()
    await env.cycle({"in_is2VlRdDataNext_0_data": vl})
    await env.idle_cycle()
    ex0 = await env.idle_cycle()
    assert ex0.get("out_ex0_valid") == 1
    assert ex0.get("out_ex0_bits_data_vl") == vl
    assert ex0.get("out_ex0_bits_data_v0") == 0
    assert ex0.get("out_ex0_bits_data_imm") == imm

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-EXEC-WB-FIXED")
async def test_scenario_exec_writeback_fixed(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-EX0-EXEC-WB / C-EX0-EXEC-WB: fixed-latency writeback valid.

    Independent expected: VIALU ``latency=0/1`` writes back on ex_0/ex_1 and
    VFMAC ``latency=0..3`` on ex_0..ex_3, i.e. four cycles after the is2
    acceptance edge plus the selected latency.  ``outFuLat_1_bits`` is the
    documented constant 5'h1F and vp wen/pdest follow the uop destination.
    Numeric data is not compared.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    cases = (
        ("VIALU", 1 << 21, 0),
        ("VIALU", 1 << 21, 1),
        ("VFMAC", 1 << 24, 0),
        ("VFMAC", 1 << 24, 1),
        ("VFMAC", 1 << 24, 2),
        ("VFMAC", 1 << 24, 3),
    )
    rob = 0x80
    for label, fu, latency in cases:
        rob += 1
        pdest = 0x40 + latency
        uop = make_uop(
            in_is0Next_bits_robIdx_value=rob,
            in_is0Next_bits_fuType=fu,
            in_is0Next_bits_latency=latency,
            in_is0Next_bits_vpWen=1,
            in_is0Next_bits_pdest=pdest,
            in_is0Next_bits_imm=0x05,
            in_is0Next_bits_immType=8,
            in_is0Next_bits_vtype_vsew=2,
        )
        result = await env.present(uop)
        assert result.accepted is True, label
        expected_cycle = result.cycle + 4 + latency
        writebacks = []
        for _ in range(8):
            snap = await env.idle_cycle()
            if snap.get("out_robWbNext_valid"):
                writebacks.append(snap)
        assert len(writebacks) == 1, (label, latency, [w.cycle for w in writebacks])
        wb = writebacks[0]
        assert wb.cycle == expected_cycle, (label, latency, wb.cycle, expected_cycle)
        assert wb.get("out_robWbNext_bits_robIdx_value") == rob
        assert wb.get("out_vpWbNext_wen") == 1
        assert wb.get("out_vpWbNext_pdest") == pdest & 0x7F
        assert wb.get("out_outFuLat_1_bits") == 0x1F

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-EXEC-WB-NONFIXED")
async def test_scenario_exec_writeback_nonfixed(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-EX0-EXEC-WB / C-EX0-EXEC-WB: non-fixed-latency writeback valid.

    Independent expected: VIDiv/VFDiv do not select an ex_* stage from
    ``latency``; their internal completion handshake makes ``writeback.rob.valid``
    and ``writeback.vp.wen`` effective.  The test drives legal vp operands and
    waits a bounded window for the matching ROB identity to write back.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    cases = (
        ("VIDiv", 1 << 23, 0x91,
         0x02020202020202020202020202020202,
         0x01010101010101010101010101010101),
        ("VFDiv", 1 << 25, 0x92,
         0x40000000400000004000000040000000,
         0x3F8000003F8000003F8000003F800000),
    )
    for label, fu, rob, vp0, vp1 in cases:
        uop = make_uop(
            in_is0Next_bits_robIdx_value=rob,
            in_is0Next_bits_fuType=fu,
            in_is0Next_bits_latency=0,
            in_is0Next_bits_vpWen=1,
            in_is0Next_bits_pdest=0x30,
            in_is0Next_bits_vpRen_0=1,
            in_is0Next_bits_vpRen_1=1,
            in_is0Next_bits_psrc_0=0x01,
            in_is0Next_bits_psrc_1=0x02,
            in_is0Next_bits_vtype_vsew=2,
        )
        result = await env.present(uop)
        assert result.accepted is True, label
        await env.idle_cycle()  # is0 resident
        await env.cycle({  # is2 assembly cycle
            "in_is2VpRdDataNext_0_data": vp0,
            "in_is2VpRdDataNext_1_data": vp1,
        })
        writeback = None
        for _ in range(200):
            snap = await env.idle_cycle()
            if (snap.get("out_robWbNext_valid")
                    and snap.get("out_robWbNext_bits_robIdx_value") == rob):
                writeback = snap
                break
        assert writeback is not None, (
            f"{label}: internal completion never wrote back robIdx 0x{rob:02X}")
        assert writeback.get("out_vpWbNext_wen") == 1, label
        await _drain(env, 4)

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-BYPASS-PREBYPASS")
async def test_scenario_bypass_prebypass(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-BYPASS / C-BYPASS: execute.entry pre-bypass export.

    Independent expected from ``#P-BYPASS``: ``execute.entry`` (the exported
    ``out_ex0_bits_data_src_*``) is the pre-bypass is2 assembly value and is not
    changed by ``bypassSource_n_idx`` / ``bypassDelay_n`` even when the writeback
    bus is valid in the same ex0-accept cycle.  The internal post-bypass
    selection has no direct export (S-BYPASS-SELECT gap), so it is not claimed.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    vp0 = 0x1111_2222_3333_4444_5555_6666_7777_8888
    vp1 = 0x9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0000
    vp2 = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210
    wb_sentinel = 0xDEAD_BEEF_DEAD_BEEF

    async def _run(rob, source_idx, delay):
        uop = make_uop(
            in_is0Next_bits_robIdx_value=rob,
            in_is0Next_bits_vpRen_0=1,
            in_is0Next_bits_vpRen_1=1,
            in_is0Next_bits_vpRen_2=1,
            in_is0Next_bits_bypassSource_0_idx=source_idx,
            in_is0Next_bits_bypassSource_1_idx=source_idx,
            in_is0Next_bits_bypassSource_2_idx=source_idx,
            in_is0Next_bits_bypassDelay_0=delay,
            in_is0Next_bits_bypassDelay_1=delay,
            in_is0Next_bits_bypassDelay_2=delay,
            in_is0Next_bits_latency=0,
        )
        result = await env.present(uop)
        assert result.accepted is True
        await env.idle_cycle()  # is0
        await env.cycle({  # is2 assembly
            "in_is2VpRdDataNext_0_data": vp0,
            "in_is2VpRdDataNext_1_data": vp1,
            "in_is2VpRdDataNext_2_data": vp2,
        })
        await env.cycle({  # ex0 accept cycle with a valid writeback bus
            "in_vpWb0_0": wb_sentinel,
            "in_vpWb1_0": wb_sentinel,
            "in_vpWbM1_0": wb_sentinel,
            "in_fpWb0_0": wb_sentinel,
        })
        ex0 = await env.idle_cycle()
        assert ex0.get("out_ex0_valid") == 1
        return (
            ex0.get("out_ex0_bits_data_src_0"),
            ex0.get("out_ex0_bits_data_src_1"),
            ex0.get("out_ex0_bits_data_src_2"),
        )

    miss = await _run(0xA1, source_idx=0, delay=0)
    assert miss == (vp0, vp1, vp2)
    await _drain(env, 4)

    hit_control = await _run(0xA2, source_idx=7, delay=3)
    assert hit_control == miss
    assert hit_control == (vp0, vp1, vp2)

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-FLUSH-FILTER")
async def test_scenario_flush_filter(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-FLUSH / C-FLUSH: per-stage flush filtering.

    Independent expected from ``#P-FLUSH``: a level-1 same-entry matching
    isFormer request discards the resident uop; a level-0 younger robIdx
    (same flag, larger value) discards it; a level-0 older robIdx survives.
    The environment checker marks the shadow stale on a flush cycle, so the
    post-flush survival set is read from the same-cycle and next-cycle exported
    response / read-request / ex0 ports directly.
    """
    # (1) level=1 same entry with matching isFormer is discarded at is1.
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x20,
        in_is0Next_bits_robIdx_isFormer=1,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    await env.idle_cycle()  # is0 resident
    snap = (await env.flush(FlushRequest(fields={
        "in_flush_bits_level": 1,
        "in_flush_bits_robIdx_flag": 0,
        "in_flush_bits_robIdx_value": 0x20,
        "in_flush_bits_robIdx_isFormer": 1,
    }))).snapshot
    assert snap.get("out_is1Resp_success") == 0
    assert snap.get("out_is1Resp_fail") == 0
    for name in _READ_RENS:
        assert snap.get(name) == 0, name
    for _ in range(3):
        s = await env.idle_cycle()
        assert s.get("out_ex0_valid") == 0
        assert s.get("out_robWbNext_valid") == 0

    # (2) level=0 younger robIdx is discarded at is0 (no is1 forward/requests).
    await env.reset()
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x30,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    snap = (await env.flush(FlushRequest(fields={
        "in_flush_bits_level": 0,
        "in_flush_bits_robIdx_flag": 0,
        "in_flush_bits_robIdx_value": 0x20,
        "in_flush_bits_robIdx_isFormer": 0,
    }))).snapshot
    for name in _READ_RENS:
        assert snap.get(name) == 0, name
    assert snap.get("out_is0Resp_fail") == 0
    s = await env.idle_cycle()
    assert s.get("out_is1Resp_success") == 0
    for _ in range(2):
        s = await env.idle_cycle()
        assert s.get("out_ex0_valid") == 0

    # (3) level=0 older robIdx survives to ex0 while the younger is discarded.
    await env.reset()
    older = make_uop(
        in_is0Next_bits_robIdx_value=0x10,
        in_is0Next_bits_latency=0,
    )
    younger = make_uop(
        in_is0Next_bits_robIdx_value=0x20,
        in_is0Next_bits_latency=0,
    )
    assert (await env.present(older)).accepted is True
    await env.idle_cycle()  # is0=older
    assert (await env.present(younger)).accepted is True
    snap = (await env.flush(FlushRequest(fields={
        "in_flush_bits_level": 0,
        "in_flush_bits_robIdx_flag": 0,
        "in_flush_bits_robIdx_value": 0x20,
        "in_flush_bits_robIdx_isFormer": 0,
    }))).snapshot
    assert snap.get("out_is0Resp_fail") == 0
    survived = await env.idle_cycle()
    assert survived.get("out_ex0_valid") == 1
    assert survived.get("out_ex0_bits_ctrl_robIdx_value") == 0x10

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-FLUSH-SAMECYCLE")
async def test_scenario_flush_samecycle(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-FLUSH / C-FLUSH: flush has priority over same-cycle acceptance.

    Independent expected: a same-cycle ``in_is0Next_valid=1`` uop hit by a
    level-1 same-entry flush is not accepted and produces no read request,
    response or writeback.  A paired control without the flush is accepted.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0x40,
        in_is0Next_bits_latency=0,
    )
    flush = FlushRequest(fields={
        "in_flush_bits_level": 1,
        "in_flush_bits_robIdx_flag": 0,
        "in_flush_bits_robIdx_value": 0x40,
        "in_flush_bits_robIdx_isFormer": 0,
    })
    result = await env.present(uop, flush=flush)
    assert result.accepted is None  # flush makes same-edge acceptance unobservable

    snap = await env.idle_cycle()
    for name in _READ_RENS:
        assert snap.get(name) == 0, name
    assert snap.get("out_is0Resp_fail") == 0
    assert snap.get("out_is1Resp_success") == 0
    for _ in range(3):
        s = await env.idle_cycle()
        assert s.get("out_is1Resp_success") == 0
        assert s.get("out_ex0_valid") == 0
        assert s.get("out_robWbNext_valid") == 0

    # Paired control: the same uop is accepted when no flush is present.
    await env.reset()
    control = await env.present(uop)
    assert control.accepted is True
    assert env.acceptance(_uop_id(0x40)) == control.cycle

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-WAKEUP-FIXED")
async def test_scenario_wakeup_fixed(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-WAKEUP / C-WAKEUP: per-stage fixed-latency wakeup.

    Independent expected from ``#P-WAKEUP``: a stage with ``vpWen=1``,
    ``fuType[23]=fuType[25]=0`` and ``latency`` equal to the stage index raises
    ``wen=1``, ``pdest`` = that stage pdest[6:0] and ``delay=0``.  fuType bit
    23/25 and a latency mismatch suppress the fixed wakeup.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    for stage in range(4):
        rob = 0xD0 + stage
        pdest = 0x20 + stage
        uop = make_uop(
            in_is0Next_bits_robIdx_value=rob,
            in_is0Next_bits_fuType=0,
            in_is0Next_bits_latency=stage,
            in_is0Next_bits_vpWen=1,
            in_is0Next_bits_pdest=pdest,
        )
        result = await env.present(uop)
        assert result.accepted is True
        target_cycle = result.cycle + 1 + stage
        seen = False
        for _ in range(stage + 2):
            snap = await env.idle_cycle()
            if snap.cycle == target_cycle:
                assert snap.get("out_vpWbM3Wakeup_wen") == 1, (stage, snap.cycle)
                assert snap.get("out_vpWbM3Wakeup_pdest") == pdest & 0x7F
                assert snap.get("out_vpWbM3Wakeup_delay") == 0
                seen = True
        assert seen, f"latency {stage} fixed wakeup missing at cycle {target_cycle}"
        await _drain(env, 4)

    # fuType[23] exclusion (div class) at the matching is0 stage.
    await env.reset()
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0xDA,
        in_is0Next_bits_fuType=1 << 23,
        in_is0Next_bits_latency=0,
        in_is0Next_bits_vpWen=1,
        in_is0Next_bits_pdest=0x2A,
    )
    assert (await env.present(uop)).accepted is True
    snap = await env.idle_cycle()
    assert snap.get("out_vpWbM3Wakeup_wen") == 0

    # fuType[25] exclusion (fp-div class).
    await env.reset()
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0xDB,
        in_is0Next_bits_fuType=1 << 25,
        in_is0Next_bits_latency=0,
        in_is0Next_bits_vpWen=1,
        in_is0Next_bits_pdest=0x2B,
    )
    assert (await env.present(uop)).accepted is True
    snap = await env.idle_cycle()
    assert snap.get("out_vpWbM3Wakeup_wen") == 0

    # latency mismatch: latency 0 in is1 (requires latency 1) must not wake.
    await env.reset()
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0xDC,
        in_is0Next_bits_fuType=0,
        in_is0Next_bits_latency=0,
        in_is0Next_bits_vpWen=1,
        in_is0Next_bits_pdest=0x2C,
    )
    assert (await env.present(uop)).accepted is True
    is0 = await env.idle_cycle()
    assert is0.get("out_vpWbM3Wakeup_wen") == 1
    is1 = await env.idle_cycle()
    assert is1.get("out_vpWbM3Wakeup_wen") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-WAKEUP-MERGE")
async def test_scenario_wakeup_merge(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-WAKEUP / C-WAKEUP: multi-stage same-cycle pdest merge.

    Independent expected from ``#P-WAKEUP``: simultaneous fixed-latency wakeups
    from is0 (latency 0) and is1 (latency 1) give ``wen=1``, ``delay=0`` and a
    ``pdest`` that is the bitwise OR of the participating stage pdests.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    younger = make_uop(
        in_is0Next_bits_robIdx_value=0xD8,
        in_is0Next_bits_fuType=0,
        in_is0Next_bits_latency=1,
        in_is0Next_bits_vpWen=1,
        in_is0Next_bits_pdest=0x02,
    )
    older = make_uop(
        in_is0Next_bits_robIdx_value=0xD9,
        in_is0Next_bits_fuType=0,
        in_is0Next_bits_latency=0,
        in_is0Next_bits_vpWen=1,
        in_is0Next_bits_pdest=0x01,
    )
    assert (await env.present(younger)).accepted is True  # t0
    assert (await env.present(older)).accepted is True  # t1
    snap = await env.idle_cycle()  # t2: is0=older(lat0), is1=younger(lat1)
    assert snap.get("out_vpWbM3Wakeup_wen") == 1
    assert snap.get("out_vpWbM3Wakeup_pdest") == 0x03
    assert snap.get("out_vpWbM3Wakeup_delay") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-WAKEUP-NONFIXED-WEN")
async def test_scenario_wakeup_nonfixed_wen(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-WAKEUP / C-WAKEUP: non-fixed wakeup priority.

    Independent expected from ``#P-WAKEUP``: the execution-unit non-fixed
    completion wakeup takes priority over a same-cycle fixed-latency wakeup and
    reports the execution-unit pdest.  A VIDiv transaction is started and is0 is
    kept filled with fixed-latency (latency 0) uops whose pdest differs; the
    first wakeup carrying the div uop's pdest is the non-fixed priority event.
    The exact non-fixed delay stays the separate S-WAKEUP-NONFIXED-DELAY gap.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    div_rob = 0xE1
    div_pdest = 0x15
    vp0 = 0x02020202020202020202020202020202
    vp1 = 0x01010101010101010101010101010101
    div_uop = make_uop(
        in_is0Next_bits_robIdx_value=div_rob,
        in_is0Next_bits_fuType=1 << 23,
        in_is0Next_bits_latency=0,
        in_is0Next_bits_vpWen=1,
        in_is0Next_bits_pdest=div_pdest,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_vpRen_1=1,
        in_is0Next_bits_psrc_0=0x01,
        in_is0Next_bits_psrc_1=0x02,
        in_is0Next_bits_vtype_vsew=2,
    )
    assert (await env.present(div_uop)).accepted is True  # t0

    fixed_rob = 0xE2

    def _fixed(rob):
        return make_uop(
            in_is0Next_bits_robIdx_value=rob,
            in_is0Next_bits_fuType=0,
            in_is0Next_bits_latency=0,
            in_is0Next_bits_vpWen=1,
            in_is0Next_bits_pdest=0x7F,
        )

    assert (await env.present(_fixed(fixed_rob))).accepted is True  # t1
    fixed_rob += 1
    await env.present(_fixed(fixed_rob), vp_rd_data=(vp0, vp1, 0))  # t2 assembly

    found = None
    for _ in range(200):
        fixed_rob += 1
        snap = (await env.present(_fixed(fixed_rob))).snapshot
        if (snap.get("out_vpWbM3Wakeup_wen") == 1
                and snap.get("out_vpWbM3Wakeup_pdest") == div_pdest):
            found = snap
            break
    assert found is not None, (
        "non-fixed div wakeup with pdest 0x%02X was never observed over a "
        "same-cycle fixed-latency wakeup" % div_pdest)

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-RESET-ASYNC")
async def test_scenario_reset_async(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-RESET / C-RESET: asynchronous reset and post-release new transaction.

    Independent expected from ``#P-RESET``: reset clears the pipeline valids, so
    no read request/response/writeback is produced while reset is high; after
    release the first valid input re-enters is0 and advances with no residual.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    first = make_uop(
        in_is0Next_bits_robIdx_value=0xC1,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_psrc_0=0x11,
        in_is0Next_bits_latency=0,
    )
    second = make_uop(
        in_is0Next_bits_robIdx_value=0xC2,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_psrc_0=0x12,
        in_is0Next_bits_latency=0,
    )
    assert (await env.present(first)).accepted is True
    await env.idle_cycle()
    assert (await env.present(second)).accepted is True

    snap = await env.reset()
    for name in _READ_RENS:
        assert snap.get(name) == 0, name
    assert snap.get("out_is1Resp_success") == 0
    assert snap.get("out_is1Resp_fail") == 0
    assert snap.get("out_ex0_valid") == 0
    assert snap.get("out_robWbNext_valid") == 0

    third = make_uop(
        in_is0Next_bits_robIdx_value=0xC3,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_psrc_0=0x13,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(third)
    assert result.accepted is True
    assert env.acceptance(_uop_id(0xC3)) == result.cycle

    req = await env.idle_cycle()
    assert req.get("out_is1VpRdAddrNext_0_ren") == 1
    assert req.get("out_is1VpRdAddrNext_0_addr") == 0x13 & 0x7F
    saw_is1 = False
    ex0 = None
    for _ in range(6):
        s = await env.idle_cycle()
        if s.get("out_is1Resp_success"):
            saw_is1 = True
        if s.get("out_ex0_valid"):
            ex0 = s
            break
    assert saw_is1, "post-release uop never produced an is1 success"
    assert ex0 is not None, "post-release uop never reached ex0"
    assert ex0.get("out_ex0_bits_ctrl_robIdx_value") == 0xC3

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-INPUT-LEGAL")
async def test_scenario_input_legal_domain(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """R-INPUT-DOMAIN / C-INPUT-DOMAIN: legal operand domain.

    Independent expected from ``#P-IS2-OPERAND``: only vp/fp0/vl/imm sources are
    assembled in the legal domain (gpRen_0..2=0, fpRen_1=fpRen_2=0).  A non-zero
    ``in_gpWb0_*`` does not enter the assembled source; an fp0-ren uop suppresses
    src_0 to 0 while carrying fpRen_0 in bypassCtrl.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    vp0 = 0x1111_2222_3333_4444_5555_6666_7777_8888
    vp1 = 0x9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0000
    vl = 0x5A
    imm = 0x0E
    gp_sentinel = 0x0123_4567_89AB_CDEF

    uop = make_uop(
        in_is0Next_bits_robIdx_value=0xB1,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_vpRen_1=1,
        in_is0Next_bits_psrc_0=0x21,
        in_is0Next_bits_psrc_1=0x22,
        in_is0Next_bits_psrcVl_valid=1,
        in_is0Next_bits_psrcVl_bits=0x15,
        in_is0Next_bits_imm=imm,
        in_is0Next_bits_immType=8,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    await env.idle_cycle()  # is0
    await env.cycle({  # is2 assembly
        "in_is2VpRdDataNext_0_data": vp0,
        "in_is2VpRdDataNext_1_data": vp1,
        "in_is2VlRdDataNext_0_data": vl,
    })
    await env.cycle({  # ex0 accept cycle: gpWb0 non-zero, must not be consumed
        "in_gpWb0_0": gp_sentinel,
        "in_gpWb0_1": gp_sentinel,
        "in_gpWb0_2": gp_sentinel,
    })
    ex0 = await env.idle_cycle()
    assert ex0.get("out_ex0_valid") == 1
    assert ex0.get("out_ex0_bits_data_src_0") == vp0
    assert ex0.get("out_ex0_bits_data_src_1") == vp1
    assert ex0.get("out_ex0_bits_data_src_0") != gp_sentinel
    assert ex0.get("out_ex0_bits_data_src_1") != gp_sentinel
    assert ex0.get("out_ex0_bits_data_src_2") != gp_sentinel
    assert ex0.get("out_ex0_bits_data_vl") == vl
    assert ex0.get("out_ex0_bits_data_v0") == 0
    assert ex0.get("out_ex0_bits_data_imm") == imm
    await _drain(env, 4)

    # fp0 source: src_0 is suppressed to 0 (immediate disabled) and fpRen_0 is
    # carried in the exported bypassCtrl; gpWb0 still does not enter src.
    uop = make_uop(
        in_is0Next_bits_robIdx_value=0xB2,
        in_is0Next_bits_fpRen_0=1,
        in_is0Next_bits_latency=0,
    )
    result = await env.present(uop)
    assert result.accepted is True
    await env.idle_cycle()
    await env.cycle({"in_ex0FpRdDataNext_0_data": gp_sentinel})
    await env.cycle({"in_gpWb0_0": gp_sentinel})
    ex0 = await env.idle_cycle()
    assert ex0.get("out_ex0_valid") == 1
    assert ex0.get("out_ex0_bits_data_src_0") == 0
    assert ex0.get("out_ex0_bits_data_src_0") != gp_sentinel
    assert ex0.get("out_ex0_bits_bypassCtrl_fpRen_0") == 1
    assert ex0.get("out_ex0_bits_bypassCtrl_gpRen_0") == 0
    assert ex0.get("out_ex0_bits_bypassCtrl_gpRen_1") == 0
    assert ex0.get("out_ex0_bits_bypassCtrl_gpRen_2") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
