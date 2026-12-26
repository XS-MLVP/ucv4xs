"""Environment infrastructure selftests for LoadPipe.

These tests prove the current bundle mapping, single-owner claims, cycle-phase
sampling, independent comparison and completion-obligation chain on the real
native DUT. They do not provide DUT functional scenario credit; legal controls
and single-error controls run through the same monitor/snapshot/checker path.
"""

from types import MappingProxyType

import pytest

from checker import CheckError, LoadPipeChecker
from env import CyclePlan
from env.bundle import (
    DirectionMismatchError,
    MissingPortError,
    OwnershipError,
    UnknownFieldError,
    WidthMismatchError,
    RequestBundle,
)
from env.monitor import CycleSnapshot
from transactions import (
    BankDataResponse,
    LoadRequest,
    MissControl,
    S1Response,
    S2Response,
    S3Delayed,
    TagMetaResponse,
    encode_tag_ecc,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _hit_request(uid=1, vaddr=0x000123456740, tag36=0x12345):
    paddr = (tag36 << 12) | (vaddr & 0xFFF)
    return LoadRequest(
        uid=uid,
        cmd=0,
        vaddr=vaddr,
        vaddr_dup=vaddr ^ (0x40 << 12),
        mask=0x00F0,
        instrtype=0,
        lqIdx_flag=1,
        lqIdx_value=0x2A,
        load128Req=0,
        paddr_dup_lsu=paddr,
        paddr_dup_dcache=paddr,
    )


def _hit_tag_meta(req: LoadRequest, way: int = 1):
    tags = [encode_tag_ecc(0x20000 + w) for w in range(4)]
    coh = [0, 0, 0, 0]
    tag36 = (req.paddr_dup_dcache >> 12) & ((1 << 36) - 1)
    tags[way] = encode_tag_ecc(tag36)
    coh[way] = 1
    return TagMetaResponse(tuple(tags), tuple(coh))


def _miss_tag_meta(req: LoadRequest):
    tags = [encode_tag_ecc(0x30000 + w) for w in range(4)]
    coh = (1, 1, 1, 1)
    return TagMetaResponse(tuple(tags), coh)


def _bank_data():
    return BankDataResponse(tuple(0xA000 + i * 0x111 for i in range(8)))


def _hit_exchange(req):
    s1 = S1Response(
        tag_meta=_hit_tag_meta(req),
        s1_kill=0,
        banked_data_read_ready=1,
        specmiss=0,
        mshr_full=0,
    )
    s2 = S2Response(
        bank_data=_bank_data(),
        miss=MissControl(
            miss_req_ready=1,
            miss_resp_id=0x5,
            miss_resp_handled=1,
            wbq_block_miss_req=0,
            occupy_fail=0,
        ),
        grant_valid=0,
        grant_bits=0,
        bank_conflict_slow=0,
        rr_bank_conflict_slow=0,
        s2_kill=0,
    )
    return s1, s2, S3Delayed(0, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_bundle_mapping_and_ownership_controls(env):
    assert env.port_count() == 146
    assert env.assert_all_claimed()
    request = env.bundles["request"]
    with pytest.raises(OwnershipError):
        request.claim("intruder", ("req_valid",))
    with pytest.raises(DirectionMismatchError):
        env.bundles["s0_read"].write("req_ready", 0)
    with pytest.raises(UnknownFieldError):
        request.read("not_a_real_field")
    with pytest.raises(OwnershipError):
        request.write(
            "req_cmd", 0, owner="wrong.owner"
        )
    with pytest.raises(WidthMismatchError):
        request.write(
            "req_cmd", 1 << 5, owner=request.driver_of("req_cmd")
        )
    with pytest.raises(OwnershipError):
        env.bundles["response"].claim("intruder", ("data",), role="driver")
    with pytest.raises(OwnershipError):
        env.bundles["response"].claim("second", ("data",), role="observer")

    class MissingDut:
        pass

    with pytest.raises(MissingPortError):
        RequestBundle(MissingDut())


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_legal_hit_environment_chain(env):
    await env.reset()
    req = _hit_request(uid=10)
    s1, s2, s3 = _hit_exchange(req)
    await env.offer(req, s1, s2, s3)
    ledger = await env.finish(observe_cycles=1)
    assert ledger["offered"] == 1
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert {"S0.meta_read_idx", "S1.bankMask", "S2.resp_miss", "S3.error_delayed"} <= env.checker.checked_fields


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_legal_miss_environment_chain(env):
    await env.reset()
    req = _hit_request(uid=11)
    s1 = S1Response(
        tag_meta=_miss_tag_meta(req),
        banked_data_read_ready=1,
    )
    s2 = S2Response(
        bank_data=_bank_data(),
        miss=MissControl(
            miss_req_ready=1,
            miss_resp_id=0xA,
            miss_resp_handled=1,
            wbq_block_miss_req=0,
            occupy_fail=0,
        ),
        grant_valid=0,
        grant_bits=0x7,
        bank_conflict_slow=1,
        rr_bank_conflict_slow=0,
        s2_kill=0,
    )
    await env.offer(req, s1, s2)
    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["outstanding"] == 0
    assert {"S2.miss_req_valid", "S2.miss_addr", "S2.s2_bank_conflict"} <= env.checker.checked_fields


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_legal_back_to_back_stream_environment(env):
    await env.reset()
    req1 = _hit_request(uid=21)
    req2 = _hit_request(uid=22, vaddr=0x000123557740)
    # Same paddr and S1 response inputs across adjacent accepts.
    req2 = LoadRequest(
        uid=22,
        cmd=req2.cmd,
        vaddr=req2.vaddr,
        vaddr_dup=req2.vaddr_dup,
        mask=req2.mask,
        instrtype=req2.instrtype,
        lqIdx_flag=req2.lqIdx_flag,
        lqIdx_value=req2.lqIdx_value,
        load128Req=req2.load128Req,
        paddr_dup_lsu=req1.paddr_dup_lsu,
        paddr_dup_dcache=req1.paddr_dup_dcache,
    )
    s1 = S1Response(tag_meta=_hit_tag_meta(req1), banked_data_read_ready=1)
    s2 = S2Response(
        bank_data=_bank_data(),
        miss=MissControl(
            miss_req_ready=1,
            miss_resp_id=0x3,
            miss_resp_handled=1,
        ),
    )
    await env.offer_many(
        ((req1, s1, s2), (req2, s1, s2))
    )
    ledger = await env.finish(observe_cycles=1)
    assert ledger["offered"] == 2
    assert ledger["accepted"] == 2
    assert ledger["completed"] == 2
    assert ledger["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_single_field_mismatch_is_caught(env):
    await env.reset()
    req = _hit_request(uid=31)
    s1, s2, s3 = _hit_exchange(req)
    snapshots = await env.offer(req, s1, s2, s3)

    # Legal replay through a fresh checker passes.
    replay = LoadPipeChecker()
    for snapshot in snapshots:
        replay.process(snapshot)
    assert replay.finish()["completed"] == 1

    # Corrupt exactly one S2 output field and replay through same comparison path.
    bad_fields = dict(snapshots[1].fields)
    bad_fields["response.miss"] ^= 1
    bad_s2 = CycleSnapshot(
        cycle=snapshots[1].cycle,
        fields=MappingProxyType(bad_fields),
        offered=snapshots[1].offered,
    )
    bad_checker = LoadPipeChecker()
    captured = None
    for index, snapshot in enumerate(snapshots):
        if index == 1:
            snapshot = bad_s2
        try:
            bad_checker.process(snapshot)
        except CheckError as exc:
            captured = exc
            break
    assert captured is not None
    assert "S2.resp_miss" in str(captured)
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_zero_accept_completion_is_rejected(env):
    await env.reset()
    req = _hit_request(uid=41)
    s1, _, _ = _hit_exchange(req)
    await env.run_plan(
        [CyclePlan(req, 0, s1, env.idle_s2(), env.idle_s3())]
    )
    with pytest.raises(CheckError) as excinfo:
        await env.finish(require_requests=True)
    text = str(excinfo.value)
    assert "never accepted" in text or "zero accepted" in text
    assert env.checker.accepted_count == 0
