"""Real-native controls for CDP transaction environment diagnostics."""

from dataclasses import FrozenInstanceError

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import CompletionError, TransactionError
from suites.cache.l2.testbenches.cdp_prefetcher.env import CDPAgent, EdgeCaptureError, PortClaimError
from suites.cache.l2.testbenches.cdp_prefetcher.env.monitor import CDPMonitor
from suites.cache.l2.testbenches.cdp_prefetcher.model import OracleDomainError, SRAMHistory
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import (
    CycleInputs, Detection, Mbist, PmpResponse, TlbRequest, TlbResponse, Training,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

META = 0xA1234567890ABCDEF01234567
COUNTS = 0xD3210BAD_FEDCBA98_12345678_90ABCDEF << 128 | 0x9551
REVERSE = ((1 << 256) - 1) ^ COUNTS


async def _write_and_read(cdp_prefetcher_env):
    await cdp_prefetcher_env.advance(64)
    writes = tuple(Mbist(f"write{i}", i, 9, False, data, 15)
                   for i, data in enumerate((META, COUNTS, REVERSE)))
    write = await cdp_prefetcher_env.cycle(CycleInputs(mbist=writes))
    assert tuple(channel for channel, _ in write.before.offered) == ("mbist0", "mbist1", "mbist2")
    reads = tuple(Mbist(f"read{i}", i, 9, True) for i in range(3))
    return await cdp_prefetcher_env.cycle(CycleInputs(mbist=reads))


async def test_same_edge_native_readback_and_completion(cdp_prefetcher_env):
    read = await _write_and_read(cdp_prefetcher_env)
    before = cdp_prefetcher_env.history()
    with pytest.raises(OracleDomainError, match=r"unknown-row.*unwritten"):
        await cdp_prefetcher_env.cycle(CycleInputs(mbist=(Mbist("unknown-row", 0, 10, True),)))
    with pytest.raises(ValueError, match=r"duplicate transaction identity .*read0"):
        await cdp_prefetcher_env.cycle(CycleInputs(mbist=(Mbist("read0", 0, 9, True),)))
    assert cdp_prefetcher_env.history() == before
    settled = await cdp_prefetcher_env.cycle()
    assert settled.edge == read.edge + 1
    assert settled.native_tick == read.native_tick + 2
    assert settled.before.offered == ()
    assert settled.mbist_readback == (META, COUNTS, REVERSE)
    assert all(before != after for before, after in zip(read.mbist_readback, settled.mbist_readback))
    assert tuple(channel for channel, _ in read.before.offered) == ("mbist0", "mbist1", "mbist2")
    with pytest.raises(FrozenInstanceError):
        read.edge = settled.edge
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert [(item.uid, edge) for item, edge in report["completed"]] == [
        ("read0", settled.edge), ("read1", settled.edge), ("read2", settled.edge),
    ]
    assert report["responses"] == report["completed"]
    assert report["accepted"] == report["outstanding"] == ()


async def test_missing_sample_at_expected_edge(cdp_prefetcher_env, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(CDPMonitor, "prepare", lambda self, edge: None)
        with pytest.raises(EdgeCaptureError, match="edge 1: missing or out-of-order pre-edge sample"):
            await cdp_prefetcher_env.cycle()
    assert cdp_prefetcher_env.history()["completed"] == ()


async def test_wrong_expected_data_fails_at_readback(cdp_prefetcher_env, monkeypatch):
    correct = SRAMHistory.apply

    def wrong_data(self, command):
        result = correct(self, command)
        return result ^ (1 << 177) if command.read and command.bank == 1 else result

    monkeypatch.setattr(SRAMHistory, "apply", wrong_data)
    read = await _write_and_read(cdp_prefetcher_env)
    with pytest.raises(TransactionError, match=rf"CP-CDP-SRAM-ACCESS edge {read.edge + 1} .*read1"):
        await cdp_prefetcher_env.cycle()
    assert [identity.uid for identity, _ in cdp_prefetcher_env.history()["completed"]] == ["read0"]


async def test_pending_readback_cannot_finish_without_its_edge(cdp_prefetcher_env):
    await _write_and_read(cdp_prefetcher_env)
    with pytest.raises(CompletionError, match="outstanding .*read0.*readback due"):
        await cdp_prefetcher_env.finish(timeout_cycles=0)
    assert cdp_prefetcher_env.history()["completed"] == ()


async def test_planned_tlb_without_acceptance_is_distinct(cdp_prefetcher_env):
    planned = cdp_prefetcher_env.expect_tlb("planned-only", TlbRequest(0x3040))
    assert cdp_prefetcher_env.history()["planned"] == ((planned, 0),)
    with pytest.raises(CompletionError, match="planned-only.*no acceptance"):
        await cdp_prefetcher_env.finish(timeout_cycles=2)
    report = cdp_prefetcher_env.history()
    assert report["offered"] == report["accepted"] == report["responses"] == ()
    assert report["outstanding"] == (planned,)


VADDR = 0x3040
PADDR = 0xCAFE3000


def _training(uid):
    return Training(
        uid=uid, tag=0, set=0, vaddr=VADDR // 64, need_t=False, source=0, hit=True,
        prefetched=True, pf_source=9, req_source=0, evict_tag=0, evict_set=0,
        vpn_valid=True, filter_hit=False, filter_evict=False, is_cdp=True, is_other=False,
    )


async def _accept_tlb(cdp_prefetcher_env):
    # Build a hot local model entry through the real training port.
    await cdp_prefetcher_env.advance(128)
    # The local refresh counter advances on training commits, not elapsed edges.
    for i in range(136):
        await cdp_prefetcher_env.cycle(CycleInputs(enable=True, vpn=_training(f"train{i}")))
        await cdp_prefetcher_env.advance(5)
    await cdp_prefetcher_env.advance(24)
    request = TlbRequest(VADDR)
    identity = cdp_prefetcher_env.expect_tlb("translation0", request)
    line = VADDR.to_bytes(8, "little") + bytes(56)
    detection = Detection("detect0", 0, line, 0, 0, False)
    await cdp_prefetcher_env.cycle(CycleInputs(enable=True, detections=(detection,)))
    for _ in range(48):
        sample = await cdp_prefetcher_env.cycle()
        if sample.before.tlb_request is not None:
            assert not sample.tlb_fire
            break
    else:
        pytest.fail("local training/detection plan produced no TLB offer within 48 edges")
    accepted = await cdp_prefetcher_env.cycle(CycleInputs(tlb_ready=True))
    assert accepted.tlb_fire
    assert accepted.before.tlb_request == request
    assert cdp_prefetcher_env.history()["accepted"] == ((identity, accepted.edge),)
    return identity, accepted


async def test_native_tlb_acceptance_and_response_phase(cdp_prefetcher_env):
    identity, accepted = await _accept_tlb(cdp_prefetcher_env)
    response = await cdp_prefetcher_env.cycle(CycleInputs(translation=TlbResponse(identity.uid, PADDR)))
    assert response.edge == accepted.edge + 1
    assert response.before.tlb_response == (PADDR, 0, False, False, False, False)
    assert cdp_prefetcher_env.history()["completed"] == ()
    pmp = PmpResponse(mmio=True)
    observed = await cdp_prefetcher_env.cycle(CycleInputs(pmp=pmp))
    assert observed.edge == accepted.edge + 2
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2)
    assert report["completed"] == ((identity, observed.edge),)
    assert report["pmp_phases"] == ((identity, (observed.edge, pmp)),)
    points = cdp_prefetcher_env.coverage_report("G-CDP-TRANSLATE")["points"]
    counts = next(point["counts"] for point in points if point["name"] == "request_accept")
    assert counts == {
        "stalled": 1, "no_stall": 0, "after_one_stall": 1,
        "after_multiple_stalls": 0, "accept_with_reload": 0,
    }


async def test_wrong_response_uid_at_native_acceptance_phase(cdp_prefetcher_env):
    identity, accepted = await _accept_tlb(cdp_prefetcher_env)
    before = cdp_prefetcher_env.history()
    with pytest.raises(TransactionError, match=rf"edge {accepted.edge + 1}.*wrong-attempt.*{identity.uid}"):
        await cdp_prefetcher_env.cycle(CycleInputs(translation=TlbResponse("wrong-attempt", PADDR)))
    assert cdp_prefetcher_env.history() == before
    assert before["accepted"] == ((identity, accepted.edge),)
    assert before["responses"] == before["completed"] == ()

    response = await cdp_prefetcher_env.cycle(CycleInputs(translation=TlbResponse(identity.uid, PADDR)))
    assert response.edge == accepted.edge + 1
    assert response.native_tick == accepted.native_tick + 2
    pmp = await cdp_prefetcher_env.cycle(CycleInputs(pmp=PmpResponse(mmio=True)))
    report = await cdp_prefetcher_env.finish(timeout_cycles=0)
    assert report["responses"] == ((identity, response.edge),)
    assert report["completed"] == ((identity, pmp.edge),)


async def test_accepted_native_tlb_without_response_cannot_finish(cdp_prefetcher_env):
    identity, accepted = await _accept_tlb(cdp_prefetcher_env)
    with pytest.raises(CompletionError, match=f"{identity.uid}.*accepted; completion due"):
        await cdp_prefetcher_env.finish(timeout_cycles=0)
    assert cdp_prefetcher_env.history()["accepted"] == ((identity, accepted.edge),)
    assert cdp_prefetcher_env.history()["completed"] == ()


async def test_claim_and_monitor_release_after_exception(cdp_prefetcher_native_dut, cdp_prefetcher_execution):
    class BodyError(RuntimeError):
        pass

    first = CDPAgent(cdp_prefetcher_native_dut, capture=False)
    second = CDPAgent(cdp_prefetcher_native_dut, capture=False)
    with pytest.raises(BodyError, match="first failure"):
        async with first.activate(cdp_prefetcher_execution):
            original = await first.cycle()
            with pytest.raises(PortClaimError, match="already have a driver"):
                async with second.activate(cdp_prefetcher_execution):
                    pytest.fail("the competing driver acquired native inputs")
            raise BodyError("first failure")

    async with second.activate(cdp_prefetcher_execution):
        recovered = await second.cycle()
        assert recovered.native_tick == original.native_tick + 2
        await second.finish(timeout_cycles=0)


async def test_simultaneous_ingress_snapshot_keeps_both_training_channels(cdp_prefetcher_env):
    detects = (
        Detection("lane0", 0, b"\x01" + bytes(63), 0, 0, False),
        Detection("lane2", 2, bytes(63) + b"\x80", 1, 9, True),
    )
    frame = CycleInputs(detections=detects, vpn=_training("vpn"), filtering=_training("filter"))
    sample = await cdp_prefetcher_env.cycle(frame)
    assert not sample.before.enable
    offered = dict(sample.before.offered)
    assert tuple(offered) == ("detect0", "detect2", "vpn", "filter")
    assert offered["detect0"] == (1, 0, 0, 0)
    assert offered["detect2"] == (1 << 511, 1, 9, 1)
    assert (await cdp_prefetcher_env.cycle()).before.offered == ()
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert report["accepted"] == ()
    assert all(edge == sample.edge for _, edge in report["offered"])


async def test_explicit_reset_cancels_local_pending_identity(cdp_prefetcher_env):
    identity, accepted = await _accept_tlb(cdp_prefetcher_env)
    released = await cdp_prefetcher_env.reset()
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert report["accepted"] == ((identity, accepted.edge),)
    assert report["cancelled"] == ((identity, accepted.edge + 1),)
    assert report["completed"] == ()
    assert released.edge == accepted.edge + 3
