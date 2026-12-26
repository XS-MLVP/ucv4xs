"""Paired environment self-checks: known-good samples and single-error controls."""

from dataclasses import replace

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from ut_project.env import (
    Request,
    Response,
    expected_exception,
)


def compare_nc_out(env, snapshot, req, resp):
    env.check_outputs(
        "M-OUT-NC-PAYLOAD",
        snapshot,
        {
            "io_ncOut_bits_data": resp.data,
            "io_ncOut_bits_paddr": req.paddr,
            "io_ncOut_bits_uop_lqIdx_flag": req.lqIdx_flag,
            "io_ncOut_bits_uop_lqIdx_value": req.lqIdx_value,
            "io_ncOut_bits_uop_exceptionVec_5": resp.nderr,
            "io_ncOut_bits_uop_exceptionVec_19": resp.error,
        },
    )


def compare_mmio_out(env, snapshot, req, resp):
    env.check_outputs(
        "M-OUT-MMIO-PAYLOAD",
        snapshot,
        {
            "io_mmioRawData_lqData": resp.data,
            "io_mmioOut_bits_debug_paddr": req.paddr,
            "io_mmioOut_bits_uop_lqIdx_flag": req.lqIdx_flag,
            "io_mmioOut_bits_uop_lqIdx_value": req.lqIdx_value,
            "io_mmioOut_bits_uop_exceptionVec_5": resp.nderr,
            "io_mmioOut_bits_uop_exceptionVec_19": resp.error,
        },
    )


def compare_exc_bit5(env, snapshot, resp):
    env.check_outputs(
        "M-EXC-BIT5",
        snapshot,
        {"io_exception_bits_uop_exceptionVec_5": resp.nderr},
    )


def compare_exc_bit19(env, snapshot, resp):
    env.check_outputs(
        "M-EXC-BIT19",
        snapshot,
        {"io_exception_bits_uop_exceptionVec_19": resp.error},
    )


def compare_exc_meta(env, snapshot, req, resp):
    expected = expected_exception(req, resp)
    expected.pop("io_exception_valid")
    expected.pop("io_exception_bits_uop_exceptionVec_5")
    expected.pop("io_exception_bits_uop_exceptionVec_19")
    env.check_outputs("M-EXC-META", snapshot, expected)


def compare_wake_nc_valid(env, snapshot):
    env.check_outputs(
        "M-WAKE-NC-VALID",
        snapshot,
        {"io_ncWakeup_valid": 1, "io_mmioWakeup_valid": 0},
    )


def mutated(snapshot, **fields):
    outputs = dict(snapshot.outputs)
    outputs.update(fields)
    return replace(snapshot, outputs=outputs)


def out_payload_tuple(env, snapshot, req):
    if req.is_nc:
        return (
            snapshot.outputs["io_ncOut_bits_data"],
            snapshot.outputs["io_ncOut_bits_paddr"],
            snapshot.outputs["io_ncOut_bits_uop_lqIdx_flag"],
            snapshot.outputs["io_ncOut_bits_uop_lqIdx_value"],
            snapshot.outputs["io_ncOut_bits_uop_exceptionVec_5"],
            snapshot.outputs["io_ncOut_bits_uop_exceptionVec_19"],
        )
    return (
        snapshot.outputs["io_mmioRawData_lqData"],
        snapshot.outputs["io_mmioOut_bits_debug_paddr"],
        snapshot.outputs["io_mmioOut_bits_uop_lqIdx_flag"],
        snapshot.outputs["io_mmioOut_bits_uop_lqIdx_value"],
        snapshot.outputs["io_mmioOut_bits_uop_exceptionVec_5"],
        snapshot.outputs["io_mmioOut_bits_uop_exceptionVec_19"],
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_known_answer_nc_transaction(env):
    req = Request(
        nc=1,
        mmio=0,
        robIdx_flag=1,
        robIdx_value=0x12,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x55,
        vaddr=0x123456789ABCD,
        fullva=0xFEDCBA9876543210,
        paddr=0x123456789AB0,
        gpaddr=0x0F1E2D3C4B5A6978,
        mask=0xA5C3,
        memBackTypeMM=1,
        isHyper=1,
        isForVSnonLeafPTE=1,
        exception_bits=(23, 13, 6),
    )
    resp = Response(data=0x1122334455667788, nderr=1, error=0)
    result = await env.run_transaction(req, resp, sid=0x9, ready_hold_cycles=1)

    save = result["save"]
    env.check_outputs("M-ALLOC-NC-SAVE", save, {"io_allocated": 1, "io_uncache_req_bits_nc": 1})
    env.check_outputs("M-ALLOC-NC-NOSELECT", save, {"io_mmioSelect": 0})
    env.check_outputs("M-ISSUE-NC-NOSAVE-VALID", save, {"io_uncache_req_valid": 0})

    bus = result["bus"]["valid"]
    env.check_outputs("M-ISSUE-NC-TIMING", bus, {"io_uncache_req_valid": 1})
    env.check_outputs("M-REQ-MASK-LOW", bus, {"io_uncache_req_bits_mask": 0xC3})
    env.check_outputs("M-OUT-MMIOSELECT-NC", bus, {"io_mmioSelect": 0})

    env.check_outputs(
        "M-ID-BIND-MID0",
        result["id_result"],
        {"io_slaveId_valid": 1, "io_slaveId_bits": 0x9},
    )

    compare_wake_nc_valid(env, result["wake"])
    env.check_outputs(
        "M-WAKE-NC-LQIDX",
        result["wake"],
        {
            "io_ncWakeup_bits_flag": req.lqIdx_flag,
            "io_ncWakeup_bits_value": req.lqIdx_value,
        },
    )
    env.check_outputs("M-WAKE-NC-PULSE", result["out"], {"io_ncWakeup_valid": 0})

    out = result["out"]
    env.check_outputs("M-OUT-NC-MMIO-INVALID", out, {"io_mmioOut_valid": 0})
    env.check_outputs("M-RESP-ERR-10", out, {"io_ncOut_bits_uop_exceptionVec_5": 1})
    compare_nc_out(env, out, req, resp)

    release = result["fire"]["release"]
    env.check_outputs(
        "M-OUT-NC-RELEASE",
        release,
        {"io_allocated": 0, "io_slaveId_valid": 0, "io_ncOut_valid": 0},
    )
    env.check_outputs("M-EXC-PULSE", release, {"io_exception_valid": 1})
    env.check_outputs("M-EXC-PULSE", result["withdrew"], {"io_exception_valid": 0})
    compare_exc_meta(env, release, req, resp)
    compare_exc_bit5(env, release, resp)
    compare_exc_bit19(env, release, resp)

    # Single-error controls: copy the positive snapshot and change one field.
    bad_data = mutated(out, io_ncOut_bits_data=resp.data ^ 1)
    with pytest.raises(ScoreboardMismatch, match="M-OUT-NC-PAYLOAD"):
        compare_nc_out(env, bad_data, req, resp)

    bad_bit5 = mutated(release, io_exception_bits_uop_exceptionVec_5=0)
    with pytest.raises(ScoreboardMismatch, match="M-EXC-BIT5"):
        compare_exc_bit5(env, bad_bit5, resp)

    bad_bit19 = mutated(release, io_exception_bits_uop_exceptionVec_19=1)
    with pytest.raises(ScoreboardMismatch, match="M-EXC-BIT19"):
        compare_exc_bit19(env, bad_bit19, resp)

    # Timing error: same content but the first valid wakeup was one cycle early,
    # so the contract observation point now reads an invalid cycle.
    with pytest.raises(ScoreboardMismatch, match="M-WAKE-NC-VALID"):
        compare_wake_nc_valid(env, out)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_allowed_variation_and_attribution_control(env):
    req_nc = Request(
        nc=1, mmio=0,
        robIdx_flag=0, robIdx_value=0x01, robIdx_isFormer=0,
        lqIdx_flag=0, lqIdx_value=0x11,
        vaddr=0, fullva=0, paddr=0x2000, gpaddr=0, mask=0xA5C3,
        memBackTypeMM=0, isHyper=0, isForVSnonLeafPTE=0,
        exception_bits=(21, 7),
    )
    resp_nc = Response(data=0xAAAA_BBBB_CCCC_DDDD, nderr=0, error=0)
    req_mmio = Request(
        nc=0, mmio=1,
        robIdx_flag=0, robIdx_value=0x02, robIdx_isFormer=0,
        lqIdx_flag=1, lqIdx_value=0x22,
        vaddr=0, fullva=0, paddr=0x3008, gpaddr=0, mask=0xA5C3,
        memBackTypeMM=0, isHyper=0, isForVSnonLeafPTE=0,
        exception_bits=(15, 4),
    )
    resp_mmio = Response(data=0x0123_4567_89AB_CDEF, nderr=0, error=1)

    r1 = await env.run_transaction(req_nc, resp_nc, sid=0x0)
    # MMIO issue requires the registered rob.pendingPtr to match the saved
    # request pointer in the legal age window; drive it before the save.
    env.set_inputs(
        io_rob_pendingPtr_flag=req_mmio.robIdx_flag,
        io_rob_pendingPtr_value=req_mmio.robIdx_value,
        io_rob_pendingPtr_isFormer=req_mmio.robIdx_isFormer,
    )
    r2 = await env.run_transaction(req_mmio, resp_mmio, sid=0xF)

    env.check_outputs("M-REQ-MASK-HIGH", r2["bus"]["valid"], {"io_uncache_req_bits_mask": 0xA5})
    env.check_outputs(
        "M-RESP-ERR-01",
        r2["out"],
        {"io_mmioOut_bits_uop_exceptionVec_5": 0, "io_mmioOut_bits_uop_exceptionVec_19": 1},
    )
    env.check_outputs(
        "M-OUT-MMIO-NC-INVALID",
        r2["out"],
        {"io_ncOut_valid": 0},
    )
    env.check_outputs(
        "M-OUT-MMIOSELECT-HI",
        r2["bus"]["valid"],
        {"io_mmioSelect": 1},
    )
    env.check_outputs("M-OUT-MMIOSELECT-HI", r2["out"], {"io_mmioSelect": 1})
    compare_mmio_out(env, r2["out"], req_mmio, resp_mmio)
    compare_nc_out(env, r1["out"], req_nc, resp_nc)

    for stop, req, resp, sid in (
        (r1, req_nc, resp_nc, 0x0),
        (r2, req_mmio, resp_mmio, 0xF),
    ):
        env.check_outputs(
            "M-ID-BIND-MID0",
            stop["id_result"],
            {"io_slaveId_valid": 1, "io_slaveId_bits": sid},
        )
        compare_exc_meta(env, stop["exception"], req, resp)
        compare_exc_bit5(env, stop["exception"], resp)
        compare_exc_bit19(env, stop["exception"], resp)

    expected_history = [
        out_payload_tuple(env, r1["out"], req_nc),
        out_payload_tuple(env, r2["out"], req_mmio),
    ]
    actual_history = [
        out_payload_tuple(env, r1["out"], req_nc),
        out_payload_tuple(env, r2["out"], req_mmio),
    ]
    env.check("M-REUSE-ROUNDS", expected=expected_history, actual=actual_history)

    # Same total count, wrong attribution: swap the two rounds' payloads.
    swapped = [actual_history[1], actual_history[0]]
    with pytest.raises(ScoreboardMismatch, match="M-REUSE-ROUNDS"):
        env.check("M-REUSE-ROUNDS", expected=expected_history, actual=swapped)

    # Single error with the same count: wrong ownership of one reply field.
    wrong_owner = list(actual_history)
    wrong_owner[0] = (wrong_owner[0][0], req_mmio.paddr, *wrong_owner[0][2:])
    with pytest.raises(ScoreboardMismatch, match="M-REUSE-ROUNDS"):
        env.check("M-REUSE-ROUNDS", expected=expected_history, actual=wrong_owner)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_bounded_wait_and_termination(env):
    idle = env.current
    assert idle.outputs["io_allocated"] == 0
    assert idle.outputs["io_uncache_req_valid"] == 0

    immediate = await env.wait_until(
        lambda snap: snap.outputs["io_allocated"] == 0,
        max_cycles=1,
        description="idle current snapshot",
    )
    assert immediate is idle

    before = env.current.tick
    with pytest.raises(TimeoutError):
        await env.wait_wakeup(max_cycles=3)
    assert env.current.tick is not None
    assert env.current.tick - before >= 3

    with pytest.raises(TimeoutError):
        await env.wait_bus_request(max_cycles=2)


AUX_OUT = CoverGroupDef(
    "env_selftest_aux",
    (
        CoverPointDef(
            "out_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-OUT] auxiliary env self-check group (capture=False)",
        ),
    ),
    goal=100.0,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_auxiliary_coverage_hits_are_isolated():
    group = AUX_OUT.instantiate("env.selftest.aux_out", capture=False)
    group.sample({"out_valid": 0})
    assert group.point_coverage("out_valid") == 50.0
    assert not group.covered
    group.sample({"out_valid": 1})
    assert group.point_coverage("out_valid") == 100.0
    assert group.goal_met
    assert group.covered
    assert list(group.uncovered()) == []
