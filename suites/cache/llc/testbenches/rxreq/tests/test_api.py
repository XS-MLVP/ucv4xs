"""Check production witnesses, controlled leaf histories and electrical diagnostics."""

from dataclasses import replace

import pytest

from suites.cache.llc.testbenches.rxreq.env import open_environment
from suites.cache.llc.testbenches.rxreq.env.agent import RxreqMonitor
from suites.cache.llc.testbenches.rxreq.transactions import (
    AddressBit20Witness,
    AddressBit21Witness,
    ColdAcquireBlockNtoTReadUniqueWitness,
    ColdGetReadNotSharedDirtyWitness,
    DirtyFlushWriteBackWitness,
    DirtyReplacementWriteBackWitness,
    IsolatedOffer,
    OrdinaryStreamFirstWitness,
    OrdinaryStreamSecondWitness,
    PAYLOAD_WIDTHS,
    ReadNotSharedDirtyWitness,
    Request,
    RequestPayload,
)


@pytest.mark.api
@pytest.mark.scenario("RX-CHI-ID")
async def test_single_read_not_shared_dirty_identity(rxreq_env):
    """Compare the original qualified request on its real leaf acceptance edge."""
    handoff = await rxreq_env.offer(ReadNotSharedDirtyWitness(uid=41), ready=True)

    assert handoff is not None
    assert handoff.uid == 41
    await rxreq_env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("RX-CHI-ID")
async def test_adjacent_ordinary_read_identity_stream(rxreq_env):
    """Compare two source-bound requests on consecutive reset-low acceptance edges."""
    first = await rxreq_env.offer(OrdinaryStreamFirstWitness(uid=51), ready=True)
    second = await rxreq_env.offer(OrdinaryStreamSecondWitness(uid=52), ready=True)

    assert (first.uid, second.uid) == (51, 52)
    assert second.cycle == first.cycle + 1
    await rxreq_env.finish(observe_cycles=2)

# An unqualified fixed-bank sample for leaf timing, with a nonzero offset.
LEAF_SAMPLE = replace(ReadNotSharedDirtyWitness(uid=0).payload, addr=0x80000410)
DIAGNOSTIC_SAMPLE = RequestPayload(
    tgtID=0x405, srcID=0x627, txnID=0x833, opcode=0x7F, size=2,
    addr=(1 << 47) | (1 << 21) | 0xB5, allowRetry=1, order=2, pCrdType=9,
    memAttr_allocate=0, memAttr_cacheable=1, memAttr_device=0, memAttr_ewa=1,
    snpAttr=0, expCompAck=1,
)


def _assert_address(task, *, source_addr, segments):
    tag, set_index, bank, offset = segments
    assert (task["tag"], task["set"], task["bank"], task["off"]) == segments
    assert tag * (1 << 21) + set_index * 256 + bank * 64 + offset == source_addr
    assert task["reqID"] // 512 == bank


def _assert_attributes(task, payload):
    expected = payload.values()
    for field in ("addr", "tgtID", "srcID", "txnID"):
        del expected[field]
    expected["chiOpcode"] = expected.pop("opcode")
    assert {field: task[field] for field in expected} == expected


def _assert_levels(sample, *, valid, ready, reset):
    assert (sample.reset, sample.req_valid, sample.req_ready,
            sample.task_valid, sample.task_ready) == (reset, valid, ready, valid, ready)
    return sample.req_valid and sample.req_ready, sample.task_valid and sample.task_ready


def _assert_edge(edge, *, valid, ready, before, after, reset=False):
    assert (edge.pre.clock, edge.post.clock) == (0, 1)
    expected_fire = valid and ready
    for sample in (edge.pre, edge.post):
        assert _assert_levels(sample, valid=valid, ready=ready, reset=reset) == (
            expected_fire, expected_fire,
        ), f"cycle {edge.cycle}"
    assert (edge.pre.low_id, edge.post.low_id) == (before, after), f"cycle {edge.cycle}"


async def _check_adjacent_witnesses(rxreq_env):
    # Fixed answers from the source flits and routing, including the leaf
    # candidate count at the beginning of this reset window.
    requests = (OrdinaryStreamFirstWitness(uid=51), OrdinaryStreamSecondWitness(uid=52))
    edges = []
    for index, request in enumerate(requests):
        handoff = await rxreq_env.offer(request, ready=True)
        edge = rxreq_env.last_edge
        assert (handoff.uid, handoff.cycle) == (request.uid, edge.cycle)
        _assert_edge(edge, valid=True, ready=True, before=index, after=index + 1)
        _assert_address(
            handoff.task, source_addr=request.payload.addr, segments=(0x400, index, 0, 0),
        )
        _assert_attributes(handoff.task, request.payload)
        edges.append(edge)
    assert edges[0].cycle + 1 == edges[1].cycle
    assert edges[0].reset_window == edges[1].reset_window
    assert rxreq_env.delivered_uids == (51, 52)
    assert rxreq_env.identity_checked_uids == (51, 52)
    print(f"frozen pair cycles {[edge.cycle for edge in edges]}: UIDs 51/52, "
          "address bit 8 clear/set, bank-0 local ID 0->1 and 1->2")


@pytest.mark.api
@pytest.mark.scenario("RX-ACCEPT")
async def test_leaf_handoff_matches_both_channel_events(rxreq_env):
    await _check_adjacent_witnesses(rxreq_env)
    request = Request(53, LEAF_SAMPLE)
    for ready in (False, True):
        assert await rxreq_env.idle(ready=ready) is None
        _assert_edge(rxreq_env.last_edge, valid=False, ready=ready, before=2, after=2)
    assert await rxreq_env.offer(request, ready=False) is None
    _assert_edge(rxreq_env.last_edge, valid=True, ready=False, before=2, after=2)
    handoff = await rxreq_env.offer(request, ready=True)
    _assert_edge(rxreq_env.last_edge, valid=True, ready=True, before=2, after=3)
    assert (handoff.uid, handoff.cycle) == (53, rxreq_env.last_edge.cycle)
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == (51, 52, 53)
    assert rxreq_env.identity_checked_uids == (51, 52)
    print("drive 00/01/10: source/task fires 0/0; drive 11: 1/1, leaf UID 53")


@pytest.mark.api
@pytest.mark.scenario("RX-WAIT")
async def test_held_request_hands_off_once_after_release(rxreq_env):
    for ordinal, waits in enumerate((1, 3)):
        uid = 71 + ordinal
        request = Request(uid, replace(LEAF_SAMPLE, txnID=uid))
        assert await rxreq_env.idle(ready=bool(ordinal)) is None
        _assert_edge(rxreq_env.last_edge, valid=False, ready=bool(ordinal), before=ordinal, after=ordinal)
        for _ in range(waits):
            assert await rxreq_env.offer(request, ready=False) is None
            edge = rxreq_env.last_edge
            _assert_edge(edge, valid=True, ready=False, before=ordinal, after=ordinal)
            assert edge.pre.request == edge.post.request == request.payload
            assert edge.pre.task == edge.post.task
        wrong = replace(request, payload=replace(request.payload, txnID=uid + 1))
        with pytest.raises(ValueError, match=f"outstanding UID {uid} must hold"):
            await rxreq_env.offer(wrong, ready=True)
        assert rxreq_env.last_edge is edge
        handoff = await rxreq_env.offer(request, ready=True)
        _assert_edge(rxreq_env.last_edge, valid=True, ready=True, before=ordinal, after=ordinal + 1)
        assert handoff.uid == uid
        assert rxreq_env.last_edge.pre.request == request.payload
        assert handoff.task == edge.pre.task
        print(f"UID {uid}: {waits} waited edges at local ID {ordinal}, released at {handoff.cycle}")
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == (71, 72)
    assert rxreq_env.identity_checked_uids == ()


@pytest.mark.api
@pytest.mark.scenario("RX-ADDRESS")
async def test_fixed_bank_address_fields_reconstruct_source_byte_address(rxreq_env):
    await _check_adjacent_witnesses(rxreq_env)
    # Independent fixed field answers for the seven isolated address-bit probes.
    segments_per_bit = {
        5: (0, 0, 0, 32), 6: (0, 0, 1, 0), 7: (0, 0, 2, 0),
        8: (0, 1, 0, 0), 20: (0, 4096, 0, 0),
        21: (1, 0, 0, 0), 47: (1 << 26, 0, 0, 0),
    }
    snapshots = []
    for bit, segments in segments_per_bit.items():
        zero = await rxreq_env.diagnostic(replace(DIAGNOSTIC_SAMPLE, addr=0), ready=False)
        probe = await rxreq_env.diagnostic(replace(DIAGNOSTIC_SAMPLE, addr=1 << bit), ready=False)
        _assert_address(zero.task, source_addr=0, segments=(0, 0, 0, 0))
        _assert_address(probe.task, source_addr=1 << bit, segments=segments)
        assert zero.clock == probe.clock == 0
        assert zero.low_id == probe.low_id == 2
        snapshots.extend((zero, probe))
    ones_addr = (1 << 48) - 1
    ones = await rxreq_env.diagnostic(replace(DIAGNOSTIC_SAMPLE, addr=ones_addr), ready=True)
    _assert_address(ones.task, source_addr=ones_addr, segments=((1 << 27) - 1, 8191, 3, 63))
    snapshots.append(ones)
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.diagnostic_samples == tuple(snapshots)
    assert rxreq_env.diagnostic_edges == ()
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (51, 52)
    print("15 settled address snapshots: bits 5/6/7/8/20/21/47, four banks, zero and all ones")


async def _check_spaced_source_pair(rxreq_env, first, second, *, first_uid, second_uid):
    first_handoff = await rxreq_env.offer(first(uid=first_uid), ready=True)
    first_edge = rxreq_env.last_edge
    _assert_edge(first_edge, valid=True, ready=True, before=0, after=1)
    assert (first_handoff.uid, first_handoff.cycle) == (first_uid, first_edge.cycle)

    for _ in range(6):
        assert await rxreq_env.idle(ready=True) is None
        _assert_edge(rxreq_env.last_edge, valid=False, ready=True, before=1, after=1)

    second_handoff = await rxreq_env.offer(second(uid=second_uid), ready=True)
    second_edge = rxreq_env.last_edge
    _assert_edge(second_edge, valid=True, ready=True, before=1, after=2)
    assert (second_handoff.uid, second_handoff.cycle) == (second_uid, second_edge.cycle)
    assert second_edge.cycle == first_edge.cycle + 7
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == (first_uid, second_uid)
    assert rxreq_env.identity_checked_uids == (first_uid, second_uid)
    return first_handoff, second_handoff


@pytest.mark.api
@pytest.mark.scenario("RX-ADDRESS")
async def test_legal_replayed_address_bit20_and_bit21_vectors(rxreq_env):
    first, second = await _check_spaced_source_pair(
        rxreq_env, AddressBit20Witness, AddressBit21Witness,
        first_uid=91, second_uid=92,
    )

    _assert_address(first.task, source_addr=0x80100000, segments=(0x400, 0x1000, 0, 0))
    _assert_address(second.task, source_addr=0x80200000, segments=(0x401, 0, 0, 0))
    _assert_attributes(first.task, AddressBit20Witness(uid=91).payload)
    _assert_attributes(second.task, AddressBit21Witness(uid=92).payload)
    assert (first.task["tgtID"], first.task["srcID"], first.task["txnID"]) == (2, 0, 0)
    assert (second.task["tgtID"], second.task["srcID"], second.task["txnID"]) == (2, 0, 1)
    assert (first.task["reqID"], second.task["reqID"]) == (0, 1)


@pytest.mark.api
@pytest.mark.scenario("RX-PAYLOAD")
async def test_cold_acquireblock_ntot_and_get_opcode_vectors(rxreq_env):
    first, second = await _check_spaced_source_pair(
        rxreq_env, ColdGetReadNotSharedDirtyWitness, ColdAcquireBlockNtoTReadUniqueWitness,
        first_uid=93, second_uid=94,
    )

    _assert_address(first.task, source_addr=0x80100000, segments=(0x400, 0x1000, 0, 0))
    _assert_address(second.task, source_addr=0x80200000, segments=(0x401, 0, 0, 0))
    _assert_attributes(first.task, ColdGetReadNotSharedDirtyWitness(uid=93).payload)
    _assert_attributes(second.task, ColdAcquireBlockNtoTReadUniqueWitness(uid=94).payload)
    assert (first.task["chiOpcode"], second.task["chiOpcode"]) == (0x26, 0x07)
    assert {name for name in first.task if first.task[name] != second.task[name]} == {
        "chiOpcode", "txnID", "tag", "set", "reqID",
    }


async def _start_writeback_pair(rxreq_env):
    # Start the reset-low leaf history at the external receive cut's cycle 7.
    for _ in range(4):
        assert await rxreq_env.idle(ready=True) is None
        _assert_edge(rxreq_env.last_edge, valid=False, ready=True, before=0, after=0)

    request = DirtyReplacementWriteBackWitness(uid=95)
    assert request.routed_flit == 0x3A04000080200000C6C00000000000002E
    first = await rxreq_env.offer(request, ready=True)
    edge = rxreq_env.last_edge
    assert (first.uid, first.cycle, edge.cycle, edge.reset_window) == (95, 7, 7, 1)
    assert edge.pre.request == request.expected_payload
    _assert_edge(edge, valid=True, ready=True, before=0, after=1)
    _assert_address(first.task, source_addr=0x80200000, segments=(0x401, 0, 0, 0))
    _assert_attributes(first.task, request.expected_payload)
    assert tuple(first.task[name] for name in ("tgtID", "srcID", "txnID", "reqID")) == (2, 0, 0, 0)

    for cycle in range(8, 23):
        assert await rxreq_env.idle(ready=True) is None
        assert (rxreq_env.last_edge.cycle, rxreq_env.last_edge.reset_window) == (cycle, 1)
        _assert_edge(rxreq_env.last_edge, valid=False, ready=True, before=1, after=1)
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (95,)
    return first


@pytest.mark.api
@pytest.mark.scenario("RX-PAYLOAD")
async def test_writebackfull_replacement_and_cbo_flush_allocate(rxreq_env):
    first = await _start_writeback_pair(rxreq_env)
    request = DirtyFlushWriteBackWitness(uid=96)
    assert request.routed_flit == 0x2A04000080200100C6C00000000400002E
    second = await rxreq_env.offer(request, ready=True)
    edge = rxreq_env.last_edge
    assert (second.uid, second.cycle, edge.cycle, edge.reset_window) == (96, 23, 23, 1)
    assert edge.pre.request == request.expected_payload
    _assert_edge(edge, valid=True, ready=True, before=1, after=2)
    _assert_address(second.task, source_addr=0x80200100, segments=(0x401, 1, 0, 0))
    _assert_attributes(second.task, request.expected_payload)
    assert tuple(second.task[name] for name in ("tgtID", "srcID", "txnID", "reqID")) == (2, 0, 1, 1)
    assert (first.task["memAttr_allocate"], second.task["memAttr_allocate"]) == (1, 0)
    assert {name for name in first.task if first.task[name] != second.task[name]} == {
        "memAttr_allocate", "txnID", "set", "reqID",
    }

    await rxreq_env.finish(observe_cycles=2)
    assert (rxreq_env.last_edge.cycle, rxreq_env.last_edge.reset_window) == (25, 1)
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (95, 96)
    print("WriteBackFull UIDs 95/96: 15 fields checked at cycles 7/23, 15 idle edges, "
          "ReqID 0/1, Allocate 1/0, both UIDs drained at cycle 25")


@pytest.mark.selftest
async def test_writebackfull_second_source_allocate_flip_is_rejected(rxreq_native_dut, monkeypatch):
    capture = RxreqMonitor.capture
    observed = []

    def record(monitor):
        snapshot = capture(monitor)
        observed.append(snapshot)
        return snapshot

    with pytest.raises(AssertionError, match="candidate task fields for UID 96") as result:
        async with open_environment(rxreq_native_dut, capture=False) as rxreq_env:
            await _start_writeback_pair(rxreq_env)
            original = DirtyFlushWriteBackWitness(uid=96)
            monkeypatch.setattr(DirtyFlushWriteBackWitness, "source_flit", original.source_flit ^ (1 << 132))
            request = DirtyFlushWriteBackWitness(uid=96)
            assert request.routed_flit == 0x3A04000080200100C6C00000000400002E
            assert request.expected_payload == original.expected_payload
            assert request.payload == replace(original.payload, memAttr_allocate=1)
            monkeypatch.setattr(RxreqMonitor, "capture", record)

            mismatch = r"(?m)^ +candidate task fields for UID 96\.memAttr_allocate: expected 0, actual 1$"
            with pytest.raises(AssertionError, match=mismatch) as primary:
                await rxreq_env.offer(request, ready=True)
            pre, post = observed
            assert (pre.clock, post.clock, pre.low_id, post.low_id) == (0, 1, 1, 2)
            for snapshot in observed:
                assert _assert_levels(snapshot, valid=True, ready=True, reset=False) == (True, True)
                assert snapshot.request == request.payload
                assert snapshot.task["memAttr_allocate"] == 1
            assert rxreq_env.last_edge.cycle == 22
            assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (95,)
            raise primary.value

    assert result.value is primary.value
    print(result.value)


@pytest.mark.api
@pytest.mark.scenario("RX-PAYLOAD")
async def test_named_request_attributes_map_independently_of_address_offset(rxreq_env):
    request = ReadNotSharedDirtyWitness(uid=41)
    handoff = await rxreq_env.offer(request, ready=True)
    _assert_edge(rxreq_env.last_edge, valid=True, ready=True, before=0, after=1)
    assert (handoff.uid, handoff.cycle) == (41, rxreq_env.last_edge.cycle)
    _assert_attributes(handoff.task, request.payload)
    assert (handoff.task["size"], handoff.task["off"]) == (6, 0)

    # CASE-PAYLOAD contrasts after the sole qualified handoff. No further rise
    # is permitted during these probes, including when both levels are high.
    accepted_edge = rxreq_env.last_edge
    snapshots = []
    for size, offset in ([(value, 0) for value in range(8)]
                         + [(6, value) for value in range(64)]):
        payload = replace(request.payload, size=size, addr=0x80000000 + offset)
        sample = await rxreq_env.diagnostic(payload, ready=True)
        _assert_diagnostic(sample, payload, ready=True, reset=False,
                           segments=(0x400, 0, 0, offset))
        assert (sample.clock, sample.task["reqID"]) == (0, 1)
        assert (sample.task["size"], sample.task["off"]) == (size, offset)
        snapshots.append(sample)
    assert rxreq_env.last_edge is accepted_edge
    assert rxreq_env.diagnostic_samples == tuple(snapshots)
    assert rxreq_env.diagnostic_edges == ()
    await rxreq_env.finish(observe_cycles=2)
    _assert_edge(rxreq_env.last_edge, valid=False, ready=True, before=1, after=1)
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == (41,)
    print("UID 41: size/off = 6/0, 72 isolated size and offset probes including 0/0 and 6/6")


async def _controlled_wrap(rxreq_env, *, with_gap):
    inlet_uids = []
    boundary = []
    for uid in range(1, 514):
        # Unique test UIDs and varying mapped fields expose a stale handoff.
        # These are controlled leaf requests with no CHI/producer qualification.
        request = Request(uid, replace(LEAF_SAMPLE, txnID=uid))
        before = len(inlet_uids) % 512
        if with_gap and uid in (512, 513):
            assert await rxreq_env.idle(ready=True) is None
            _assert_edge(rxreq_env.last_edge, valid=False, ready=True, before=before, after=before)
            assert await rxreq_env.offer(request, ready=False) is None
            _assert_edge(rxreq_env.last_edge, valid=True, ready=False, before=before, after=before)
            assert rxreq_env.last_edge.pre.request == request.payload
        handoff = await rxreq_env.offer(request, ready=True)
        edge = rxreq_env.last_edge
        if edge.pre.req_valid and edge.pre.req_ready:
            inlet_uids.append(uid)
        _assert_edge(edge, valid=True, ready=True, before=before, after=len(inlet_uids) % 512)
        assert handoff.uid == uid and handoff.cycle == edge.cycle
        assert handoff.task["reqID"] == before
        assert handoff.task["txnID"] == request.payload.txnID
        if uid in (512, 513):
            boundary.append((handoff, edge))
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == tuple(inlet_uids) == tuple(range(1, 514))
    assert rxreq_env.identity_checked_uids == ()
    (older, before_wrap), (newer, after_wrap) = boundary
    assert (older.uid, newer.uid) == (512, 513)
    assert before_wrap.reset_window == after_wrap.reset_window
    assert older.task["bank"] == newer.task["bank"] == 0
    assert (before_wrap.pre.low_id, before_wrap.post.low_id) == (511, 0)
    assert (after_wrap.pre.low_id, after_wrap.post.low_id) == (0, 1)
    assert newer.cycle - older.cycle == (3 if with_gap else 1)
    print(f"513 controlled accepts, window {before_wrap.reset_window}, bank 0; "
          f"UIDs 512/513 at cycles {older.cycle}/{newer.cycle} checked 511->0 and 0->1")
    return older.cycle, newer.cycle


@pytest.mark.api
@pytest.mark.scenario("RX-LOCAL-ID")
@pytest.mark.parametrize("with_gap", [False, True], ids=["adjacent", "with-gap"])
async def test_local_request_id_counts_accepts_through_wrap(rxreq_env, with_gap):
    await _controlled_wrap(rxreq_env, with_gap=with_gap)


@pytest.mark.api
@pytest.mark.scenario("RX-RESET")
async def test_off_edge_reset_clears_local_id_and_restarts_accept_count(rxreq_env):
    first = await rxreq_env.offer(Request(81, LEAF_SAMPLE), ready=True)
    _assert_edge(rxreq_env.last_edge, valid=True, ready=True, before=0, after=1)
    prior = rxreq_env.last_edge
    assert first.uid == 81 and rxreq_env.delivered_uids == (81,)

    asserted = await rxreq_env.set_reset(True)
    assert rxreq_env.last_edge is prior
    assert (asserted.clock, asserted.reset, asserted.low_id) == (0, True, 0)
    await rxreq_env.diagnostic(None, ready=True, rising=True)
    quiet_edge = rxreq_env.last_edge
    _assert_edge(quiet_edge, valid=False, ready=True, before=0, after=0, reset=True)
    await rxreq_env.diagnostic(DIAGNOSTIC_SAMPLE, ready=True, rising=True)
    electrical_edge = rxreq_env.last_edge
    _assert_edge(electrical_edge, valid=True, ready=True, before=0, after=0, reset=True)
    assert quiet_edge.cycle == prior.cycle + 1
    assert electrical_edge.cycle == quiet_edge.cycle + 1
    assert quiet_edge.reset_window == electrical_edge.reset_window == prior.reset_window + 1
    assert rxreq_env.diagnostic_edges == (quiet_edge, electrical_edge)
    assert rxreq_env.diagnostic_samples == ()
    assert rxreq_env.delivered_uids == (81,)
    assert rxreq_env.identity_checked_uids == ()

    released = await rxreq_env.set_reset(False)
    assert rxreq_env.last_edge is electrical_edge
    assert (released.clock, released.reset, released.low_id) == (0, False, 0)
    recovered = await rxreq_env.offer(Request(82, LEAF_SAMPLE), ready=True)
    _assert_edge(rxreq_env.last_edge, valid=True, ready=True, before=0, after=1)
    assert recovered.uid == 82
    assert rxreq_env.last_edge.reset_window == electrical_edge.reset_window
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == (81, 82)
    assert rxreq_env.identity_checked_uids == ()
    print(f"off-edge reset after edge {prior.cycle}: ID 1->0; rising edges "
          f"{quiet_edge.cycle}/{electrical_edge.cycle} held 0 with zero/two fires; "
          f"off-edge release then UID 82 at {recovered.cycle}, ID 0->1")


def _assert_diagnostic(sample, payload, *, ready, reset, segments):
    assert _assert_levels(sample, valid=True, ready=ready, reset=reset) == (ready, ready)
    assert sample.request == payload
    _assert_address(sample.task, source_addr=payload.addr, segments=segments)
    _assert_attributes(sample.task, payload)
    for field in ("tgtID", "srcID", "txnID"):
        assert sample.task[field] == getattr(payload, field)


@pytest.mark.api
@pytest.mark.scenario("RX-RESET-INTERFACE")
async def test_reset_high_interface_tracks_settled_inputs_without_delivery(rxreq_env):
    await rxreq_env.set_reset(True)
    invalid = await rxreq_env.diagnostic(None, ready=True)
    assert _assert_levels(invalid, valid=False, ready=True, reset=True) == (False, False)
    first = DIAGNOSTIC_SAMPLE
    second = replace(first, addr=0x145, txnID=0x137, size=5, opcode=0x42)
    quiet = await rxreq_env.diagnostic(first, ready=False)
    live = await rxreq_env.diagnostic(second, ready=True)
    assert invalid.clock == quiet.clock == live.clock == 0
    assert invalid.low_id == quiet.low_id == live.low_id == 0
    _assert_diagnostic(quiet, first, ready=False, reset=True, segments=(0x4000001, 0, 2, 53))
    _assert_diagnostic(live, second, ready=True, reset=True, segments=(0, 1, 1, 5))
    await rxreq_env.diagnostic(second, ready=True, rising=True)
    edge = rxreq_env.last_edge
    _assert_edge(edge, valid=True, ready=True, before=0, after=0, reset=True)
    for sample in (edge.pre, edge.post):
        _assert_diagnostic(sample, second, ready=True, reset=True, segments=(0, 1, 1, 5))
    assert rxreq_env.diagnostic_samples == (invalid, quiet, live)
    assert rxreq_env.diagnostic_edges == (edge,)
    await rxreq_env.set_reset(False)
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == ()
    print(f"3 reset-high stable snapshots, both electrical fires at edge {edge.cycle}, "
          "zero ordinary deliveries and CHI credit")


@pytest.mark.api
@pytest.mark.scenario("RX-BITPATTERN")
async def test_isolated_bitpatterns_distinguish_field_swaps_and_truncation(rxreq_env):
    base = DIAGNOSTIC_SAMPLE
    snapshots = []
    base_segments = (0x4000001, 0, 2, 53)
    for field, bit in (("tgtID", 10), ("srcID", 10), ("txnID", 11)):
        control = await rxreq_env.diagnostic(base, ready=False)
        _assert_diagnostic(control, base, ready=False, reset=False, segments=base_segments)
        variant = replace(base, **{field: getattr(base, field) ^ (1 << bit)})
        changed = await rxreq_env.diagnostic(variant, ready=True)
        _assert_diagnostic(changed, variant, ready=True, reset=False, segments=base_segments)
        assert {name for name in control.task if control.task[name] != changed.task[name]} == {field}
        snapshots.extend((control, changed))
    alt = replace(base, addr=0x1CC, opcode=0x5A, memAttr_allocate=1, memAttr_cacheable=0,
                  memAttr_device=1, memAttr_ewa=0, snpAttr=1, expCompAck=0)
    crossed = await rxreq_env.diagnostic(alt, ready=False)
    _assert_diagnostic(crossed, alt, ready=False, reset=False, segments=(0, 1, 3, 12))
    snapshots.append(crossed)

    # P-PAYLOAD maps every non-address field by name except opcode. Keep
    # the background, bank and ready fixed within each contrast.
    prior_edge = rxreq_env.last_edge
    for field, width in PAYLOAD_WIDTHS.items():
        if field == "addr":
            continue
        output = "chiOpcode" if field == "opcode" else field
        probes = [1 << bit for bit in range(width)]
        if width > 1:
            probes.append((1 << width) - 1)
        for ready in (False, True):
            zero = replace(base, **{field: 0})
            reference = await rxreq_env.diagnostic(zero, ready=ready)
            _assert_diagnostic(reference, zero, ready=ready, reset=False, segments=base_segments)
            snapshots.append(reference)
            for value in probes:
                payload = replace(base, **{field: value})
                sample = await rxreq_env.diagnostic(payload, ready=ready)
                _assert_diagnostic(sample, payload, ready=ready, reset=False, segments=base_segments)
                differences = {key for key in reference.task if sample.task[key] != reference.task[key]}
                assert differences == {output}, (field, value, ready)
                snapshots.append(sample)
    assert rxreq_env.last_edge is prior_edge
    assert all(sample.clock == 0 and sample.low_id == 0 for sample in snapshots)
    await rxreq_env.finish(observe_cycles=2)
    assert rxreq_env.diagnostic_samples == tuple(snapshots)
    assert rxreq_env.diagnostic_edges == ()
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == ()
    _assert_edge(rxreq_env.last_edge, valid=False, ready=True, before=0, after=0)
    print(f"{len(snapshots)} settled patterns, 14 fields at zero, one-hot and all ones, "
          "bank 2/3, ready low/high, zero ordinary deliveries and CHI credit")


@pytest.mark.api
@pytest.mark.scenario("RX-COVER-WRAP")
@pytest.mark.parametrize("with_gap", [False, True], ids=["adjacent", "with-gap"])
async def test_checked_wrap_pairs_classify_adjacent_and_gapped_accepts(rxreq_env, with_gap):
    assert rxreq_env.wrap_counts() == {"adjacent": 0, "with_no_fire_gap": 0}
    older_cycle, newer_cycle = await _controlled_wrap(rxreq_env, with_gap=with_gap)
    adjacent = newer_cycle == older_cycle + 1
    expected = {"adjacent": int(adjacent), "with_no_fire_gap": int(not adjacent)}
    assert rxreq_env.wrap_counts() == expected


async def _isolated_history(rxreq_env, offers):
    """Audit every recorded edge against the schedule, including the quiet tail."""
    with pytest.raises(ValueError, match="require asserted reset"):
        await rxreq_env.diagnostic(offers[0].payload, ready=True, rising=True)
    accepted = await rxreq_env.isolated_sequence(offers)
    assert len(accepted) == len(offers)
    edges = iter(rxreq_env.diagnostic_edges)
    for index, offer in enumerate(offers):
        low = index % 512
        for _ in range(offer.idle_before):
            _assert_edge(next(edges), valid=False, ready=True, before=low, after=low)
        for _ in range(offer.stalls):
            stalled = next(edges)
            _assert_edge(stalled, valid=True, ready=False, before=low, after=low)
            assert stalled.pre.request == stalled.post.request == offer.payload
        edge = next(edges)
        assert edge is accepted[index]
        _assert_edge(edge, valid=True, ready=True, before=low, after=(index + 1) % 512)
        assert edge.pre.request == edge.post.request == offer.payload
        bank = (offer.payload.addr >> 6) & 3
        assert edge.pre.task["reqID"] == (bank << 9) | low
        assert edge.post.task["reqID"] == (bank << 9) | ((index + 1) % 512)
    last = len(offers) % 512
    for _ in range(2):
        _assert_edge(next(edges), valid=False, ready=True, before=last, after=last)
    assert next(edges, None) is None
    assert rxreq_env.delivered_uids == rxreq_env.identity_checked_uids == ()
    assert rxreq_env.wrap_counts() == {"adjacent": 0, "with_no_fire_gap": 0}
    with pytest.raises(ValueError, match="fresh initialization"):
        await rxreq_env.isolated_sequence(offers)
    await rxreq_env.finish()
    return accepted


@pytest.mark.api
@pytest.mark.scenario("RX-ADDRESS")
async def test_isolated_address_acceptance_edges(rxreq_isolated_env):
    # Literal tag/set/bank/off answers independent of the divmod model.
    vectors = {
        0: (0, 0, 0, 0), (1 << 48) - 1: (0x7FFFFFF, 8191, 3, 63),
        1 << 5: (0, 0, 0, 32), 1 << 6: (0, 0, 1, 0),
        1 << 7: (0, 0, 2, 0), 1 << 8: (0, 1, 0, 0),
        1 << 20: (0, 4096, 0, 0), 1 << 21: (1, 0, 0, 0),
        1 << 47: (1 << 26, 0, 0, 0), 192: (0, 0, 3, 0),
    }
    offers = tuple(IsolatedOffer(replace(DIAGNOSTIC_SAMPLE, addr=a)) for a in vectors)
    accepted = await _isolated_history(rxreq_isolated_env, offers)
    for edge, (address, segments) in zip(accepted, vectors.items(), strict=True):
        _assert_address(edge.pre.task, source_addr=address, segments=segments)
    assert {edge.pre.task["bank"] for edge in accepted} == set(range(4))


@pytest.mark.api
@pytest.mark.scenario("RX-LOCAL-ID", "RX-COVER-WRAP")
@pytest.mark.parametrize("last_bank", [3, 0], ids=["same-bank", "cross-bank"])
async def test_isolated_interleaved_wrap(rxreq_isolated_env, last_bank):
    offers = []
    for ordinal in range(1, 514):
        bank = (ordinal - 1) % 4 if ordinal < 513 else last_bank
        pattern = replace(DIAGNOSTIC_SAMPLE, addr=ordinal * 256 + bank * 64, txnID=ordinal)
        offers.append(IsolatedOffer(pattern, idle_before=int(ordinal in (6, 512)),
                                    stalls={6: 1, 512: 2}.get(ordinal, 0)))
    accepted = await _isolated_history(rxreq_isolated_env, tuple(offers))
    assert [e.pre.task["bank"] for e in accepted[:512]] == [0, 1, 2, 3] * 128
    assert [e.pre.task["txnID"] for e in accepted] == list(range(1, 514))
    older, newer = accepted[511:]
    assert older.reset_window == newer.reset_window == 1
    assert newer.cycle == older.cycle + 1
    assert (older.pre.task["bank"], newer.pre.task["bank"]) == (3, last_bank)
    assert (older.pre.task["reqID"], older.post.low_id) == (2047, 0)
    assert (newer.pre.task["reqID"], newer.post.low_id) == (last_bank * 512, 1)
    print(f"isolated 512/513 cycles {older.cycle}/{newer.cycle}, banks 3/{last_bank}")


@pytest.mark.api
@pytest.mark.scenario("RX-PAYLOAD")
async def test_isolated_payload_acceptance_edges(rxreq_isolated_env):
    base = replace(DIAGNOSTIC_SAMPLE, addr=0x80000000)
    offers, contrasts = [], []
    for field, width in PAYLOAD_WIDTHS.items():
        if field == "addr":
            continue
        reference = len(offers)
        offers.append(IsolatedOffer(replace(base, **{field: 0})))
        values = {1 << bit for bit in range(width)} | {(1 << width) - 1}
        for value in sorted(values):
            contrasts.append((reference, len(offers), "chiOpcode" if field == "opcode" else field))
            offers.append(IsolatedOffer(replace(base, **{field: value})))
    pairs = [(size, 0) for size in range(8)] + [(6, off) for off in range(64)]
    offers.extend(IsolatedOffer(replace(base, size=size, addr=base.addr + off)) for size, off in pairs)
    accepted = await _isolated_history(rxreq_isolated_env, tuple(offers))
    for edge, offer in zip(accepted, offers, strict=True):
        task = edge.pre.task
        _assert_attributes(task, offer.payload)
        for name in ("tgtID", "srcID", "txnID"):
            assert task[name] == getattr(offer.payload, name)
    for reference, probe, output in contrasts:
        a, b = accepted[reference].pre.task, accepted[probe].pre.task
        assert {key for key in a if a[key] != b[key]} == {output, "reqID"}
    assert [(e.pre.task["size"], e.pre.task["off"]) for e in accepted[-len(pairs):]] == pairs
    print(f"{len(accepted)} isolated accepts, {len(contrasts)} contrasts, {len(pairs)} size/off pairs")


@pytest.mark.api
@pytest.mark.scenario("RX-PAYLOAD", "RX-ADDRESS", "RX-LOCAL-ID")
async def test_isolated_fields_across_stalls_and_id_wrap(rxreq_isolated_env):
    """Cross one-field changes with stalls, bank-zero offsets and the 511/0 edge.

    No producer or CHI identity credit is attached to these raw offers.
    """
    base = replace(DIAGNOSTIC_SAMPLE, addr=0x80000000, size=6)
    fields = ("allowRetry", "expCompAck", "memAttr_cacheable", "memAttr_device",
              "memAttr_ewa", "order", "pCrdType", "size", "snpAttr")
    offers = [IsolatedOffer(base) for _ in range(510)]
    for name in fields + ("tgtID", "srcID", "txnID"):
        mask = 1 << (PAYLOAD_WIDTHS[name] - 1)
        probe = replace(base, **{name: getattr(base, name) ^ mask})
        offers.extend((IsolatedOffer(base, stalls=1), IsolatedOffer(probe, stalls=3)))
    for address in (base.addr + 6, base.addr | (1 << 5), base.addr | (1 << 47)):
        offers.append(IsolatedOffer(replace(base, addr=address), idle_before=1, stalls=2))
    edges = await _isolated_history(rxreq_isolated_env, tuple(offers))
    assert [e.pre.low_id for e in edges[510:514]] == [510, 511, 0, 1]
    for i, name in enumerate(fields + ("tgtID", "srcID", "txnID")):
        left, right = (e.pre.task for e in edges[510 + 2*i:512 + 2*i])
        assert {k for k in left if left[k] != right[k]} == {name, "reqID"}
        assert left[name] ^ right[name] == 1 << (PAYLOAD_WIDTHS[name] - 1)
    for edge, offer in zip(edges[-3:], offers[-3:], strict=True):
        task = edge.pre.task
        assert task["bank"] == 0
        address = (task["tag"] << 21) | (task["set"] << 8) | task["off"]
        assert address == offer.payload.addr
    assert edges[-3].pre.task["size"] == edges[-3].pre.task["off"] == 6
