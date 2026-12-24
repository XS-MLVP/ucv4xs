"""Constrained-random scenarios on the real IssuePipeVialuVidivVfmacVfdiv DUT.

These entries exist only for behaviour families whose legal input space is too
large to enumerate: the 128-bit vp read data, the 8-bit ROB identity / psrc
addresses, the bypass control fields, the read-request ren combinations, the
fixed-latency functional-unit selection and the multi-stage wakeup pdest merge.
Small finite domains (the 8 fail-status combinations, the 4 legal is1 response
branches, the 16 src_1/src_2 ren crosses, the 32 immediate values, the 64
ren-gate combinations, ...) are already exhaustively swept by the directed
tests and are not re-randomised here.

Every iteration derives the expected observation from the *input history* and
the documented ``#P-*`` contracts, not from a DUT read-back:

* acceptance follows the independent input history at the driven rising edge;
* read-request ren/addr follow ``fpRen_0 & bypassDelay_0[1]``, ``vpRen_n``,
  ``psrcV0/Vl_valid`` and the documented 8/7/5-bit address truncation;
* the ex0 pre-bypass operand selection follows ``vpRen_n``/``fpRen_n`` (vp read
  data wins, fp src_0 suppresses the immediate to 0); the exact immediate
  expansion and the post-bypass selection remain documented gaps;
* the fixed-latency writeback identity follows ``fuType[21]`` (VIALU latency
  0/1) or ``fuType[24]`` (VFMAC latency 0..3) at ``present + 4 + latency``;
* the multi-stage wakeup pdest is the bit-OR of the firing stages' pdest[6:0]
  with ``delay=0`` for the fixed path.

Numeric functional-unit results, the post-bypass source operands, the exact
non-fixed wakeup delay and the external integration protocols stay
gap/deferred in the verification spec; they are not claimed here.  The native
fixture declares the requested seed on the DUT object and the Python stream is
derived from that declared value so a targeted run and the full regression use
the same reproducible stimulus.
"""

import random

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import make_uop

_READ_RENS = (
    "out_is1FpRdAddrNext_0_ren",
    "out_is1VpRdAddrNext_0_ren",
    "out_is1VpRdAddrNext_1_ren",
    "out_is1VpRdAddrNext_2_ren",
    "out_is1V0RdAddrNext_0_ren",
    "out_is1VlRdAddrNext_0_ren",
)


def _declared_rng(env):
    """Return a reproducible RNG seeded by the fixture-declared native seed."""
    seed = getattr(getattr(env, "dut"), "requested_seed", None)
    if seed is None:
        seed = getattr(getattr(env, "dut"), "seed", None)
    assert isinstance(seed, int), (
        "native_dut fixture did not declare an integer seed; random evidence "
        "cannot be bound to the requested seed")
    print(f"constrained-random declared seed={seed}")
    return random.Random(seed), seed


async def _present_cycle(env, uop):
    result = await env.present(uop)
    assert result.accepted is True
    return result


def _check_read_requests(snap, fields):
    """Compare the six exported read-request channels with the input history."""
    fp_ren = fields["in_is0Next_bits_fpRen_0"] & (
        (fields["in_is0Next_bits_bypassDelay_0"] >> 1) & 1)
    assert snap.get("out_is1FpRdAddrNext_0_ren") == fp_ren
    if fp_ren:
        assert snap.get("out_is1FpRdAddrNext_0_addr") == (
            fields["in_is0Next_bits_psrc_0"] & 0xFF)
    for index in range(3):
        ren = fields[f"in_is0Next_bits_vpRen_{index}"]
        assert snap.get(f"out_is1VpRdAddrNext_{index}_ren") == ren
        if ren:
            assert snap.get(f"out_is1VpRdAddrNext_{index}_addr") == (
                fields[f"in_is0Next_bits_psrc_{index}"] & 0x7F)
    for channel, valid, bits in (
        ("V0", "psrcV0_valid", "psrcV0_bits"),
        ("Vl", "psrcVl_valid", "psrcVl_bits"),
    ):
        ren = fields[f"in_is0Next_bits_{valid}"]
        assert snap.get(f"out_is1{channel}RdAddrNext_0_ren") == ren
        if ren:
            assert snap.get(f"out_is1{channel}RdAddrNext_0_addr") == (
                fields[f"in_is0Next_bits_{bits}"] & 0x1F)


def _check_ex0_entry(snap, fields, vp_data, vl_data):
    """Compare the ex0 pre-bypass payload with the independent input history."""
    assert snap.get("out_ex0_valid") == 1
    assert snap.get("out_ex0_bits_ctrl_robIdx_value") == (
        fields["in_is0Next_bits_robIdx_value"])
    assert snap.get("out_ex0_bits_ctrl_robIdx_flag") == (
        fields["in_is0Next_bits_robIdx_flag"])
    assert snap.get("out_ex0_bits_ctrl_robIdx_isFormer") == (
        fields["in_is0Next_bits_robIdx_isFormer"])
    assert snap.get("out_ex0_bits_ctrl_latency") == (
        fields["in_is0Next_bits_latency"])
    assert snap.get("out_ex0_bits_ctrl_fuType") == (
        fields["in_is0Next_bits_fuType"])
    # src_0: vp read data wins; fpRen_0 suppresses the immediate to 0; the
    # all-zero ren immediate path is a documented expansion gap and is not
    # compared.
    if fields["in_is0Next_bits_vpRen_0"]:
        assert snap.get("out_ex0_bits_data_src_0") == vp_data[0]
    elif fields["in_is0Next_bits_fpRen_0"]:
        assert snap.get("out_ex0_bits_data_src_0") == 0
    # src_1/src_2: vp read data when vpRen_n=1; the immediate path is not
    # compared because its exact expansion needs the missing immType table.
    for index in (1, 2):
        if fields[f"in_is0Next_bits_vpRen_{index}"]:
            assert snap.get(f"out_ex0_bits_data_src_{index}") == vp_data[index]
    assert snap.get("out_ex0_bits_data_vl") == vl_data
    assert snap.get("out_ex0_bits_data_imm") == fields["in_is0Next_bits_imm"]
    assert snap.get("out_ex0_bits_data_v0") == 0


def _random_payload(rng, rob):
    """Build one legal-domain uop and its same-cycle read data."""
    vp_data = tuple(rng.getrandbits(128) for _ in range(3))
    vl_data = rng.randrange(1 << 8)
    gp_wb0 = rng.getrandbits(64)
    if rng.randrange(2):
        fu = 1 << 21  # VIALU fixed latency 0/1
        latency = rng.randrange(2)
    else:
        fu = 1 << 24  # VFMAC fixed latency 0..3
        latency = rng.randrange(4)
    fields = {
        "in_is0Next_bits_robIdx_flag": rng.randrange(2),
        "in_is0Next_bits_robIdx_value": rob,
        "in_is0Next_bits_robIdx_isFormer": rng.randrange(2),
        "in_is0Next_bits_fuType": fu,
        "in_is0Next_bits_uopIdx": rng.randrange(1 << 3),
        "in_is0Next_bits_chanelIdx": rng.randrange(1 << 3),
        "in_is0Next_bits_gpRen_0": 0,
        "in_is0Next_bits_gpRen_1": 0,
        "in_is0Next_bits_gpRen_2": 0,
        "in_is0Next_bits_fpRen_0": rng.randrange(2),
        "in_is0Next_bits_fpRen_1": 0,
        "in_is0Next_bits_fpRen_2": 0,
        "in_is0Next_bits_vpRen_0": rng.randrange(2),
        "in_is0Next_bits_vpRen_1": rng.randrange(2),
        "in_is0Next_bits_vpRen_2": rng.randrange(2),
        "in_is0Next_bits_psrc_0": rng.randrange(1 << 8),
        "in_is0Next_bits_psrc_1": rng.randrange(1 << 8),
        "in_is0Next_bits_psrc_2": rng.randrange(1 << 8),
        "in_is0Next_bits_psrcV0_valid": rng.randrange(2),
        "in_is0Next_bits_psrcV0_bits": rng.randrange(1 << 5),
        "in_is0Next_bits_psrcVl_valid": rng.randrange(2),
        "in_is0Next_bits_psrcVl_bits": rng.randrange(1 << 5),
        "in_is0Next_bits_imm": rng.randrange(1 << 5),
        "in_is0Next_bits_immType": 8,
        "in_is0Next_bits_vtype_vsew": 2,
        "in_is0Next_bits_bypassDelay_0": rng.randrange(4),
        "in_is0Next_bits_bypassDelay_1": rng.randrange(4),
        "in_is0Next_bits_bypassDelay_2": rng.randrange(4),
        "in_is0Next_bits_bypassSource_0_idx": rng.randrange(1 << 4),
        "in_is0Next_bits_bypassSource_1_idx": rng.randrange(1 << 4),
        "in_is0Next_bits_bypassSource_2_idx": rng.randrange(1 << 4),
        "in_is0Next_bits_vpWen": rng.randrange(2),
        "in_is0Next_bits_v0Wen": rng.randrange(2),
        "in_is0Next_bits_vlWen": rng.randrange(2),
        "in_is0Next_bits_pdest": rng.randrange(1 << 8),
        "in_is0Next_bits_pdestV0": rng.randrange(1 << 5),
        "in_is0Next_bits_fflagsWen": rng.randrange(2),
        "in_is0Next_bits_vxsatWen": rng.randrange(2),
        "in_is0Next_bits_latency": latency,
        "in_is0Next_bits_vm": 0,
        "in_is0Next_bits_src12Rev": rng.randrange(2),
        "in_is0Next_bits_frm": 0,
        "in_is0Next_bits_vtype_illegal": 0,
        "in_is0Next_bits_vtype_vma": 0,
        "in_is0Next_bits_vtype_vta": 0,
        "in_is0Next_bits_vtype_vlmul": 0,
    }
    return fields, vp_data, vl_data, gp_wb0


@pytest.mark.random
@pytest.mark.scenario(
    "S-IS0-ACCEPT",
    "S-IS1-FORWARD-PASS",
    "S-READREQ-ISSUE",
    "S-READREQ-GATE",
    "S-OPERAND-VP-SELECT",
    "S-OPERAND-SRC0-IMM",
    "S-OPERAND-SRC12-IMM",
    "S-OPERAND-VL-V0-IMM",
    "S-EXEC-ENTRY-PAYLOAD",
    "S-EXEC-WB-FIXED",
    "S-BYPASS-PREBYPASS",
    "S-INPUT-LEGAL",
    "S-CONST-OUT",
)
async def test_random_legal_payload_stream(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Random legal uop payloads across the large data/address/control space.

    Each iteration drives one legal-domain uop (gpRen/fpRen_1/2=0) with random
    128-bit vp read data, psrc addresses, ren controls, bypass controls, ROB
    identity, destination and fixed-latency FU selection, then compares
    acceptance, the six read-request channels, the ex0 pre-bypass payload and
    the fixed-latency writeback identity.  A non-zero gpWb0 is presented in the
    assembly cycle to prove it does not leak into the vp-selected operands.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rng, _seed = _declared_rng(env)
    for iteration in range(10):
        rob = 0x20 + iteration
        fields, vp_data, vl_data, gp_wb0 = _random_payload(rng, rob)
        uop = make_uop(**fields)

        result = await _present_cycle(env, uop)
        present_cycle = result.cycle

        request_snap = await env.idle_cycle()
        _check_read_requests(request_snap, fields)
        assert request_snap.get("out_is0Resp_fail") == 0
        assert request_snap.get("out_is0Resp_success") == 0

        assembly_snap = await env.cycle({
            "in_is2VpRdDataNext_0_data": vp_data[0],
            "in_is2VpRdDataNext_1_data": vp_data[1],
            "in_is2VpRdDataNext_2_data": vp_data[2],
            "in_is2VlRdDataNext_0_data": vl_data,
            "in_gpWb0_0": gp_wb0,
        })
        assert assembly_snap.get("out_is1Resp_success") == 1
        assert assembly_snap.get("out_is1Resp_fail") == 0

        ex0_snap = None
        writeback_snap = None
        latency = fields["in_is0Next_bits_latency"]
        for _ in range(latency + 4):
            snap = await env.idle_cycle()
            if (snap.get("out_ex0_valid")
                    and snap.get("out_ex0_bits_ctrl_robIdx_value") == rob):
                ex0_snap = snap
            if (snap.get("out_robWbNext_valid")
                    and snap.get("out_robWbNext_bits_robIdx_value") == rob):
                writeback_snap = snap

        assert ex0_snap is not None, iteration
        assert ex0_snap.cycle == present_cycle + 4, (
            iteration, ex0_snap.cycle, present_cycle)
        _check_ex0_entry(ex0_snap, fields, vp_data, vl_data)

        assert writeback_snap is not None, iteration
        assert writeback_snap.cycle == present_cycle + 4 + latency, (
            iteration, writeback_snap.cycle, present_cycle, latency)
        assert writeback_snap.get("out_robWbNext_bits_robIdx_value") == rob
        assert writeback_snap.get("out_robWbNext_bits_robIdx_flag") == (
            fields["in_is0Next_bits_robIdx_flag"])
        assert writeback_snap.get("out_robWbNext_bits_robIdx_isFormer") == (
            fields["in_is0Next_bits_robIdx_isFormer"])
        assert writeback_snap.get("out_vpWbNext_wen") == (
            fields["in_is0Next_bits_vpWen"])
        assert writeback_snap.get("out_vpWbNext_pdest") == (
            fields["in_is0Next_bits_pdest"] & 0x7F)
        assert writeback_snap.get("out_outFuLat_1_bits") == 0x1F

        # Constants are documented to hold independent of the transaction.
        assert writeback_snap.get("out_v0WbNext_data") == 0
        assert writeback_snap.get("out_robWbNext_bits_exceptionVec_2") == 0
        assert writeback_snap.get("out_is0Resp_success") == 0

        for _ in range(2):
            await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


def _status_uop(rng, rob):
    """A legal uop that requests vp0 so a suppressed read request is visible."""
    return make_uop(
        in_is0Next_bits_robIdx_value=rob,
        in_is0Next_bits_fuType=1 << 21,
        in_is0Next_bits_latency=0,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_psrc_0=rng.randrange(1 << 8),
        in_is0Next_bits_imm=rng.randrange(1 << 5),
        in_is0Next_bits_immType=8,
        in_is0Next_bits_vtype_vsew=2,
    )


@pytest.mark.random
@pytest.mark.scenario(
    "S-IS0-FAIL-BRANCHES",
    "S-IS1-RESP-BRANCHES",
    "S-IS1-FORWARD-FAIL",
    "S-READREQ-GATE",
)
async def test_random_status_branches(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Random legal payloads crossed with the fail/block status result domains.

    Modes: an is0 rdFail&ldCancel block (with random wtFail), a wtFail-only
    control, an is1 fp-read-failure block, and a clean success.  The expected
    responses and the absence of forwarded read requests / ex0 / writeback on
    the blocked branches are derived from ``#P-IS1-FORWARD``,
    ``#P-IS2-OPERAND`` and the input history, never from a DUT read-back.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rng, _seed = _declared_rng(env)
    modes = ("is0_fail", "wt_only", "fp_fail", "success")
    for iteration in range(12):
        mode = modes[iteration % len(modes)]
        rob = 0x60 + iteration
        uop = _status_uop(rng, rob)
        result = await _present_cycle(env, uop)

        if mode == "is0_fail":
            wt_fail = rng.randrange(2)
            snap = await env.cycle({
                "in_is0RdFail": 1,
                "in_is0LdCancel": 1,
                "in_is0WtFail": wt_fail,
            })
            assert snap.get("out_is0Resp_fail") == 1, (iteration, wt_fail)
            assert snap.get("out_is0Resp_success") == 0
            assert snap.get("out_is1Resp_fail") == 0
            assert snap.get("out_is1Resp_success") == 0
            for name in _READ_RENS:
                assert snap.get(name) == 0, (iteration, name)
            for _ in range(4):
                s = await env.idle_cycle()
                assert s.get("out_ex0_valid") == 0
                assert s.get("out_robWbNext_valid") == 0
            continue

        if mode == "wt_only":
            snap = await env.cycle({"in_is0WtFail": 1})
            assert snap.get("out_is0Resp_fail") == 0, iteration
            assert snap.get("out_is0Resp_success") == 0
            assert snap.get("out_is1VpRdAddrNext_0_ren") == 1, iteration
            assert snap.get("out_is1VpRdAddrNext_0_addr") == (
                uop.fields["in_is0Next_bits_psrc_0"] & 0x7F)
            for _ in range(6):
                await env.idle_cycle()
            continue

        if mode == "fp_fail":
            await env.idle_cycle()  # is0 resident
            snap = await env.cycle({"in_is2FpRdFailNext_0": 1})  # is1 resident
            assert snap.get("out_is1Resp_fail") == 1, iteration
            assert snap.get("out_is1Resp_success") == 0
            assert snap.get("out_is0Resp_fail") == 0
            for _ in range(4):
                s = await env.idle_cycle()
                assert s.get("out_ex0_valid") == 0
                assert s.get("out_robWbNext_valid") == 0
            continue

        # success: is0 -> is1 -> is2 accept, then a bounded writeback window.
        await env.idle_cycle()  # is0 resident
        snap = await env.idle_cycle()  # is1 resident, is2 accepts
        assert snap.get("out_is1Resp_success") == 1, iteration
        assert snap.get("out_is1Resp_fail") == 0
        assert snap.get("out_is0Resp_fail") == 0
        saw_writeback = False
        for _ in range(8):
            s = await env.idle_cycle()
            if (s.get("out_robWbNext_valid")
                    and s.get("out_robWbNext_bits_robIdx_value") == rob):
                saw_writeback = True
        assert saw_writeback, iteration

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.random
@pytest.mark.scenario("S-WAKEUP-FIXED", "S-WAKEUP-MERGE")
async def test_random_wakeup_merge(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Random pdest merge of the four fixed-latency wakeup stages.

    Four legal uops are presented on consecutive cycles with latencies 3/2/1/0
    so that, one cycle later, is0/is1/is2/ex0 each hold a uop whose latency
    equals its stage index and ``vpWen=1``/``fuType[23]=fuType[25]=0``.  The
    expected ``wakeup.vp.wen`` is 1, ``pdest`` is the bit-OR of the four random
    ``pdest[6:0]`` values and ``delay`` is 0, per ``#P-WAKEUP``.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rng, _seed = _declared_rng(env)
    for iteration in range(8):
        pdests = [rng.randrange(1 << 8) for _ in range(4)]
        base = 0x10 + iteration * 4
        for offset, stage in enumerate((3, 2, 1, 0)):
            uop = make_uop(
                in_is0Next_bits_robIdx_value=base + offset,
                in_is0Next_bits_fuType=0,
                in_is0Next_bits_latency=stage,
                in_is0Next_bits_vpWen=1,
                in_is0Next_bits_pdest=pdests[stage],
            )
            assert (await env.present(uop)).accepted is True, (iteration, stage)

        snap = await env.idle_cycle()
        expected_pdest = 0
        for pdest in pdests:
            expected_pdest |= pdest & 0x7F
        assert snap.get("out_vpWbM3Wakeup_wen") == 1, iteration
        assert snap.get("out_vpWbM3Wakeup_pdest") == expected_pdest, (
            iteration, snap.get("out_vpWbM3Wakeup_pdest"), expected_pdest)
        assert snap.get("out_vpWbM3Wakeup_delay") == 0

        for _ in range(5):
            await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
