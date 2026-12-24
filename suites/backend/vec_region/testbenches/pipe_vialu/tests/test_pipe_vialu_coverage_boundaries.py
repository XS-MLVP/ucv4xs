"""Legal boundary stimuli that exercise the remaining functional equivalence classes.

Every case drives a legal producer request through the transaction API and checks
an independent expectation derived from the request history / documented rules:

* request ``ren``/``addr``/``robIdx``/``chanelIdx`` equal the driven ``psrc`` /
  identity fields (VP read address contract);
* ex0 / writeback identity fields equal the offered identity;
* writeback data equals the independent ALU/bypass model in :mod:`model`;
* a flush with a matching ``robIdx`` boundary cancels the in-flight uop.

These cases exist to reach the equivalence-class boundaries named by the
verification spec (address 0/mid/max, immType representatives, bypass delay and
index boundaries, pdest/pdestV0 boundaries, flush age flags/values).  They do
not claim any behaviour that is still open (``OPEN-SRC-01`` 128-bit immediate for
non-default ``immType``, ``OPEN-VXSAT-01`` vxsat semantics); where a value's
semantics is open the case asserts only the confirmed observable (raw passthrough
or valid/identity) and merely samples the open field.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu.env import FlushBoundary, Uop
from suites.backend.vec_region.testbenches.pipe_vialu.model import OPC, OPC_VMAX64, alu_logic


CH_M1 = {i: int.from_bytes(bytes([0xE0 | i]) * 16, "big") for i in range(7)}
CH_W0 = {i: int.from_bytes(bytes([0xD0 | i]) * 16, "big") for i in range(7)}
CH_W1 = {i: int.from_bytes(bytes([0xB0 | i]) * 16, "big") for i in range(7)}
RD = [
    int.from_bytes(bytes([0x70]) * 16, "big"),
    int.from_bytes(bytes([0x60]) * 16, "big"),
    int.from_bytes(bytes([0x50]) * 16, "big"),
]


async def _collect(env, cycles):
    snaps = []
    for _ in range(cycles):
        snaps.append(await env.step(1))
    return snaps


def _ex0_identities(snaps):
    return [snapshot.ex0_identity() for snapshot in snaps if snapshot.ex0_valid]


def _ex0_snapshot(snaps, identity):
    for snapshot in snaps:
        if snapshot.ex0_valid and snapshot.ex0_identity() == identity:
            return snapshot
    return None


def _robwb_index(snaps):
    for index, snapshot in enumerate(snaps):
        if snapshot.get("out_robWbNext_valid"):
            return index
    return None


async def _program_channels(env, *, vl=0x10):
    pins = {
        "in_is2VpRdDataNext_0_data": RD[0],
        "in_is2VpRdDataNext_1_data": RD[1],
        "in_is2VpRdDataNext_2_data": RD[2],
        "in_is2VlRdDataNext_0_data": vl,
    }
    for i in range(7):
        pins[f"in_vpWbM1_{i}"] = CH_M1[i]
        pins[f"in_vpWb0_{i}"] = CH_W0[i]
        pins[f"in_vpWb1_{i}"] = CH_W1[i]
    await env.set_levels(**pins)


# (robIdx, source, psrc, chanelIdx, psrcV0, psrcVl) covering request identity and
# address boundaries: source address 0x00/0x40/0x7F for each source, V0/VL
# 0x00/0x10/0x1F, source-0 robIdx 0x00/0x80/0xFF and chanelIdx 0/3/7.
_READ_CASES = (
    (0x00, 0, 0x00, 0, 0x00, 0x00),
    (0x80, 0, 0x40, 3, 0x10, 0x10),
    (0xFF, 0, 0x7F, 7, 0x1F, 0x1F),
    (0x01, 0, 0x05, 0, 0x10, 0x10),
    (0x02, 1, 0x00, 0, 0x10, 0x10),
    (0x03, 1, 0x40, 0, 0x10, 0x10),
    (0x04, 1, 0x7F, 0, 0x10, 0x10),
    (0x05, 2, 0x00, 0, 0x10, 0x10),
    (0x06, 2, 0x40, 0, 0x10, 0x10),
    (0x07, 2, 0x7F, 0, 0x10, 0x10),
)


@pytest.mark.scenario("S-VPREAD-ADDR-BOUND")
async def test_cov_read_identity_boundaries(pipe_vialu__env):
    """Per-source address/identity boundaries and V0/VL address boundaries."""

    env = pipe_vialu__env
    await env.reset()
    for rob, source, addr, chan, v0, vl in _READ_CASES:
        fields = {
            f"vpRen_{source}": 1,
            f"psrc_{source}": addr,
            "chanelIdx": chan,
            "psrcV0_valid": 1,
            "psrcV0_bits": v0,
            "psrcVl_valid": 1,
            "psrcVl_bits": vl,
        }
        uop = Uop.legal(robIdx_value=rob, uopIdx=0, latency=0, **fields)
        await env.offer(uop)
        snaps = await _collect(env, 6)
        req = snaps[0]
        assert req.get(f"out_is1VpRdAddrNext_{source}_ren") == 1
        assert req.get(f"out_is1VpRdAddrNext_{source}_addr") == addr & 0x7F
        assert req.get(f"out_is1VpRdAddrNext_{source}_robIdx_value") == rob
        assert req.get(f"out_is1VpRdAddrNext_{source}_chanelIdx") == chan & 0x7
        assert req.get("out_is1V0RdAddrNext_0_addr") == v0 & 0x1F
        assert req.get("out_is1VlRdAddrNext_0_addr") == vl & 0x1F
        assert _ex0_snapshot(snaps, (0, rob, 0, 0)) is not None
    assert (await env.finish(observe_cycles=2))["completed"] == len(_READ_CASES)


@pytest.mark.scenario("S-WB-PDEST")
async def test_cov_writeback_identity_boundaries(pipe_vialu__env):
    """pdest bit7 / max, pdestV0 mid, robwb robIdx max and VL max boundaries."""

    env = pipe_vialu__env
    await _program_channels(env, vl=0xFF)
    await env.reset()
    expected_data = alu_logic("and", CH_M1[0], CH_M1[3])
    for rob, v0_dest in ((0x80, 0x10), (0xFF, 0x10)):
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
            bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=3,
            vpWen=1, v0Wen=1, pdest=rob, pdestV0=v0_dest,
            fuType=1 << 21, opcode=OPC["and"], vm=1,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        index = _robwb_index(snaps)
        assert index is not None
        snap = snaps[index]
        assert snap.get("out_ex0_bits_ctrl_pdest") == rob
        assert snap.get("out_ex0_bits_ctrl_pdestV0") == v0_dest
        assert snap.get("out_vpWbNext_pdest") == rob & 0x7F
        assert snap.get("out_v0WbNext_pdest") == v0_dest & 0x1F
        assert snap.get("out_robWbNext_bits_robIdx_value") == rob
        assert snap.get("out_ex0_bits_data_vl") == 0xFF
        assert snap.get("out_vpWbNext_data") == expected_data
    assert (await env.finish(observe_cycles=2))["completed"] == 2


@pytest.mark.scenario("S-BYPASS-DELAY2")
async def test_cov_bypass_control_boundaries(pipe_vialu__env):
    """bypassDelay_2 1..3 and bypassSource idx 6/3 boundaries are transported."""

    env = pipe_vialu__env
    await _program_channels(env, vl=0x10)
    await env.reset()
    control_cases = (
        (0x81, 1, 3, 3),
        (0x82, 2, 6, 6),
        (0x83, 3, 6, 0),
    )
    for rob, delay2, idx0, idx2 in control_cases:
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1, vpRen_2=1,
            bypassDelay_0=0, bypassDelay_1=0, bypassDelay_2=delay2,
            bypassSource_0=idx0, bypassSource_1=idx0, bypassSource_2=idx2,
            vpWen=1, pdest=0x33, fuType=1 << 21, opcode=OPC["and"], vm=1,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        index = _robwb_index(snaps)
        assert index is not None
        snap = snaps[index]
        assert snap.get("out_ex0_bits_bypassCtrl_bypassDelay_2") == delay2
        assert snap.get("out_ex0_bits_bypassCtrl_bypassSource_0_idx") == idx0
        assert snap.get("out_ex0_bits_bypassCtrl_bypassSource_1_idx") == idx0
        assert snap.get("out_ex0_bits_bypassCtrl_bypassSource_2_idx") == idx2
        assert snap.get("out_vpWbNext_data") == CH_M1[idx0]
    assert (await env.finish(observe_cycles=2))["completed"] == len(control_cases)


@pytest.mark.scenario("S-IMM-IMM")
async def test_cov_immtype_representatives(pipe_vialu__env):
    """immType representative encodings drive raw imm passthrough and completion.

    For immType families outside the supported ``immType[3:1]==4'b100`` group the
    128-bit expansion stays OPEN-SRC-01; only the confirmed raw ``data_imm``
    passthrough and identity are compared here.
    """

    env = pipe_vialu__env
    await env.reset()
    cases = ((1, 0x05), (2, 0x0A), (3, 0x11), (15, 0x1F))
    for index, (imm_type, imm) in enumerate(cases):
        rob = 0x60 + index
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0,
            imm=imm, immType=imm_type, vtype_vsew=0,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        response = _ex0_snapshot(snaps, (0, rob, 0, 0))
        assert response is not None
        assert response.get("out_ex0_bits_data_imm") == imm
    assert (await env.finish(observe_cycles=2))["completed"] == len(cases)


@pytest.mark.scenario("S-IS0FAIL-SINGLE")
async def test_cov_wtfail_high_does_not_fail(pipe_vialu__env):
    """in_is0WtFail=1 on the is0 cycle must not raise resp.is0.fail (no reader)."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0xC8, uopIdx=0, latency=0)
    assert (await env.offer(uop)).accepted is True
    fail_snap = await env.fail_edge(wt_fail=1)
    assert fail_snap.is0_fail == 0
    snaps = await _collect(env, 8)
    assert _ex0_snapshot(snaps, (0, 0xC8, 0, 0)) is not None
    assert all(snapshot.is0_fail == 0 for snapshot in snaps)
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-FLUSH-SAME")
async def test_cov_flush_flag_former_boundaries(pipe_vialu__env):
    """Flush boundary robIdx value/flag/isFormer boundaries cancel a match."""

    env = pipe_vialu__env
    await env.reset()
    for value in (0x00, 0x80, 0xFF):
        boundary = FlushBoundary(
            robIdx_flag=1, robIdx_value=value, robIdx_isFormer=1, level=1
        )
        uop = Uop.legal(
            robIdx_flag=1, robIdx_value=value, robIdx_isFormer=1,
            uopIdx=0, latency=0,
        )
        await env.offer(uop)
        await env.flush_edge(boundary)
        env.ledger.record_cancel(uop.identity())
        snaps = await _collect(env, 8)
        assert (1, value, 1, 0) not in _ex0_identities(snaps)
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 0 and summary["cancelled"] == 3


@pytest.mark.scenario("S-WAKEUP-FUTYPE")
async def test_cov_wakeup_futype_lsb(pipe_vialu__env):
    """fuType=1 still meets the zero-mask wakeup condition and is transported."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(
        robIdx_value=0x77, uopIdx=0, latency=0, vpWen=1, pdest=0x30, fuType=1
    )
    await env.offer(uop)
    snaps = await _collect(env, 7)
    assert snaps[0].wakeup_wen == 1
    assert snaps[0].get("out_vpWbM3Wakeup_pdest") == 0x30
    assert any(
        snapshot.ex0_valid and snapshot.get("out_ex0_bits_ctrl_fuType") == 1
        for snapshot in snaps
    )
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-WB-LAT1")
async def test_cov_vxsat_observation_both_values(pipe_vialu__env):
    """Sample robwb.vxsat for active vs empty merge lanes (open semantics).

    OPEN-VXSAT-01: the meaning of vxsat is not confirmed, so only robwb.valid and
    identity are compared; the two cases merely make both observed values legal.
    """

    env = pipe_vialu__env
    await env.reset()
    for index, vl in enumerate((0x10, 0x00)):
        await _program_channels(env, vl=vl)
        rob = 0x90 + index
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=1, vpRen_0=1, vpRen_1=1,
            bypassDelay_0=3, bypassDelay_1=3,
            vpWen=1, pdest=0x20, fuType=1 << 21, opcode=OPC_VMAX64, vm=1,
        )
        await env.offer(uop)
        snaps = await _collect(env, 8)
        idx = _robwb_index(snaps)
        assert idx is not None, "C-EXEC-WB: latency=1 must produce a writeback"
        assert snaps[idx].get("out_robWbNext_bits_robIdx_value") == rob
    assert (await env.finish(observe_cycles=2))["completed"] == 2
