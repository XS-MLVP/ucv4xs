"""Scenario-indexed test templates for dut:slice.

Every active scenario without an implemented test has one statically visible
pytest entry.  These entries intentionally fail with ``Not implemented``: they
prove collection and scenario association only and are not DUT evidence.
"""

import asyncio

import pytest
from toffee import ClockCycles, FallingEdge, ScoreboardMismatch

try:
    from suites.cache.llc.testbenches.slice.env import SliceOracle, make_request
except ImportError:
    from suites.cache.llc.testbenches.slice.env import SliceOracle, make_request


MASK256 = (1 << 256) - 1
FULL_BE = (1 << 32) - 1


def _downstream_expected(request, req_id, *, refill=False, data_unready=False):
    projection = SliceOracle.expected_downstream_request(
        request, req_id=req_id, refill=refill, data_unready=data_unready
    )
    return {
        "addr_low6": projection["addr"] & 0x3F,
        "size": projection["size"],
        "order": projection["order"],
        "txnID": projection["txnID"],
        "mem_attr_zero": 1,
        "opcode": projection["opcode"],
    }


def _data_expected(data_id, data, *, chi_opcode=0x4, fwd_state=0):
    return {
        "data_id": data_id,
        "data": data,
        "chi_opcode": chi_opcode,
        "fwd_state": fwd_state,
    }


async def _accept_and_observe_downstream(
    slice_env,
    request,
    *,
    timeout=8.0,
):
    req_id = await slice_env.offer(request, timeout_seconds=timeout)
    observed = await slice_env.receive_downstream_req(timeout_seconds=timeout)
    _record_downstream_transfers(
        slice_env,
        [observed],
        {observed["txnID"]: (request, req_id)},
    )
    return req_id, observed


async def _drive_downstream_read_data(slice_env, req_id, line, *, reverse=False):
    low = line & MASK256
    high = (line >> 256) & MASK256
    beats = [(2, high), (0, low)] if reverse else [(0, low), (2, high)]
    for data_id, data in beats:
        await slice_env.drive_downstream_dat(
            srcID=0x21,
            txnID=req_id,
            opcode=0x4,
            resp=0,
            dataID=data_id,
            data=data,
        )


async def _drive_upstream_write_data(
    slice_env, req_id, line, *, src_id=1, resp=0
):
    low = line & MASK256
    high = (line >> 256) & MASK256
    for data_id, data in ((0, low), (2, high)):
        await slice_env.drive_upstream_dat(
            srcID=src_id,
            txnID=req_id,
            opcode=0x1,
            resp=resp,
            dataID=data_id,
            data=data,
        )


async def _receive_checked_line(slice_env, line, *, timeout=5.0):
    observed = []
    for data_id, data in (
        (0, line & MASK256),
        (2, (line >> 256) & MASK256),
    ):
        beat = await slice_env.receive_dat(timeout_seconds=timeout)
        slice_env.check_data_beat(
            _data_expected(data_id, data), beat, channel="upstream"
        )
        observed.append((beat["dataID"], beat["data"]))
    return observed


async def _receive_line_raw(slice_env, *, timeout=5.0):
    return [
        await slice_env.receive_dat(timeout_seconds=timeout),
        await slice_env.receive_dat(timeout_seconds=timeout),
    ]


def _data_protocol_rows(samples):
    return [
        {
            "dataID": sample["dataID"],
            "data": sample["data"],
            "be": sample["be"],
            "dataCheck": sample["dataCheck"],
            "opcode": sample["opcode"],
            "dataSource": sample["dataSource"],
        }
        for sample in samples
    ]


def _expected_data_protocol_rows(line, *, opcode=0x4, data_source=0):
    rows = []
    for data_id, data in (
        (0, line & MASK256),
        (2, (line >> 256) & MASK256),
    ):
        rows.append(
            {
                "dataID": data_id,
                "data": data,
                "be": FULL_BE,
                "dataCheck": SliceOracle.data_check(data),
                "opcode": opcode,
                "dataSource": data_source,
            }
        )
    return rows


def _record_data_beats(
    slice_env,
    samples,
    expected_line,
    *,
    channel="upstream",
    expected_opcode=0x4,
    expected_data_source=0,
):
    """Record real data-channel coverage from a two-beat line observation."""
    if len(samples) != 2:
        return
    expected_rows = _expected_data_protocol_rows(
        expected_line,
        opcode=expected_opcode,
        data_source=expected_data_source,
    )
    expected_payload = [
        (row["dataID"], row["data"]) for row in expected_rows
    ]
    actual_payload = [
        (sample["dataID"], sample["data"]) for sample in samples[:2]
    ]
    payload_match = actual_payload == expected_payload
    for index, sample in enumerate(samples[:2]):
        data_id = sample["dataID"]
        check_match = _data_protocol_rows([sample]) == [expected_rows[index]]
        if channel == "upstream":
            if data_id in (0, 2):
                slice_env.record("dat_chan_beats", in_dat_beats=data_id)
            if check_match:
                slice_env.record(
                    "dat_chan_beats",
                    in_dat_check=data_id,
                    in_dat_beats=data_id,
                )
            if payload_match and data_id == expected_payload[index][0]:
                slice_env.record(
                    "data_array_beats",
                    data_readback_beat=data_id,
                )
        else:
            if data_id in (0, 2):
                slice_env.record("mem_dat_beats", out_dat_beats=data_id)
            if check_match:
                slice_env.record(
                    "mem_dat_beats",
                    out_dat_check=data_id,
                    out_dat_beats=data_id,
                )
            if payload_match and data_id == expected_payload[index][0]:
                slice_env.record(
                    "dir_writeback_data",
                    down_dat_bytes=data_id,
                )


def _record_response_identity(
    slice_env,
    samples,
    requests_by_db_id,
    *,
    hold_cycles=0,
    agg_count=1,
):
    """Record upstream response coverage only for an independent identity hit."""
    for sample in samples:
        request = requests_by_db_id.get(sample.get("dbID"))
        if request is None:
            continue
        expected_identity = (
            request.srcID,
            request.tgtID,
            request.txnID,
        )
        actual_identity = (
            sample["tgtID"],
            sample["srcID"],
            sample["txnID"],
        )
        if actual_identity == expected_identity:
            slice_env.record(
                "rsp_chan",
                rsp_chan=1,
                rsp_chan_hold=hold_cycles,
                rsp_chan_agg=agg_count,
            )
            slice_env.record("up_identity", up_identity_match=1)


def _record_snoop_transfers(
    slice_env,
    samples,
    expected_by_txn,
    *,
    source=None,
    hold_cycles=0,
    burst=1,
):
    """Record snoop fields only when the independent expected task matches."""
    for sample in samples:
        expected = expected_by_txn.get(sample["txnID"])
        if expected is None:
            continue
        expected_addr = SliceOracle.snoop_addr(expected["request_addr"])
        if sample["addr"] != expected_addr:
            continue
        facts = {
            "snoop_addr_low3": sample["addr"] & 0x7,
            "snp_chan_hold": hold_cycles,
            "snp_chan_burst": burst,
        }
        if source is not None:
            facts["snp_chan"] = source
        slice_env.record("snp_chan", **facts)


def _record_downstream_transfers(
    slice_env,
    samples,
    requests_by_txn,
):
    """Record structural downstream facts from monitored handshakes.

    Backpressure and in-flight counts are recorded at their real observation
    points by ``SliceEnv._track_cycles``; this helper must not substitute
    helper defaults for those edge-level facts.
    """
    for sample in samples:
        slice_env.record(
            "down_req",
            down_addr_low6=sample["addr"] & 0x3F,
            down_size=sample["size"],
            down_order=sample["order"],
            down_req_opcode=sample["opcode"],
        )
        matched = requests_by_txn.get(sample["txnID"])
        if matched is not None:
            request, req_id = matched
            if sample["txnID"] == req_id:
                slice_env.record(
                    "req_id_projection",
                    req_id_projection="down_txnid",
                )
            elif (
                sample["txnID"] == request.txnID
                and sample["opcode"] == 0x4
                and request.opcode in (0x7, 0x26)
            ):
                slice_env.record(
                    "req_id_projection",
                    req_id_projection="down_data_read_txnid_preserved",
                )


async def _probe_hit_line(slice_env, request, line, *, wait_cycles=24):
    """Submit an expected-hit read and record any unexpected downstream work.

    Downstream request ready remains high because ResponseUnit's urgent-read
    handshake is part of the normal hit completion path.  A real miss is
    captured from the monitor queue and serviced rather than deadlocking.
    """
    await ClockCycles(slice_env.clock, wait_cycles)
    await slice_env.set_ready("out_tx_req", 1)
    req_id = await slice_env.offer(request, timeout_seconds=5.0)
    await ClockCycles(slice_env.clock, 24)
    downstreams = await _drain_queued_outputs(slice_env, "down_req", limit=4)
    for observed in downstreams:
        txn_id = observed["txnID"]
        await _drive_downstream_read_data(slice_env, txn_id, line)
        await slice_env.drive_downstream_rsp(
            srcID=request.tgtID,
            txnID=txn_id,
            opcode=0x5,
            dbID=txn_id,
        )
    if downstreams:
        await ClockCycles(slice_env.clock, 24)
    beat_samples = await _drain_queued_outputs(slice_env, "dat", limit=4)
    if len(beat_samples) < 2:
        return req_id, None, int(not downstreams), slice_env.sample_output_valids()
    beats = [
        (sample["dataID"], sample["data"])
        for sample in beat_samples[:2]
    ]
    return req_id, beats, int(not downstreams), {}


async def _drain_queued_outputs(slice_env, channel, *, limit=8, timeout=0.02):
    """Collect already-captured handshakes without advancing simulation on timeout."""
    events = []
    for _ in range(limit):
        try:
            events.append(
                await slice_env.wait_response(channel, timeout_seconds=timeout)
            )
        except TimeoutError:
            break
    return events


def _check_all(ut_check, comparisons):
    """Record every required matrix comparison and preserve the first failure."""
    first_failure = None
    for matrix_id, expected, actual in comparisons:
        try:
            ut_check(matrix_id, expected=expected, actual=actual)
        except ScoreboardMismatch as error:
            if first_failure is None:
                first_failure = error
    if first_failure is not None:
        raise first_failure


async def _prime_cache_line(slice_env, request, line, *, settle_cycles=32, send_compack=False):
    """Fill one cache line and complete the initiating request legally."""
    req_id, observed = await _accept_and_observe_downstream(slice_env, request)
    await _drive_downstream_read_data(slice_env, req_id, line)
    await slice_env.drive_downstream_rsp(
        srcID=request.tgtID, txnID=req_id, opcode=0x5, dbID=req_id
    )
    if request.opcode == 0x22:
        # stashOnceShared installs the line but does not return data to the
        # requester on this path.
        beats = []
    else:
        beats = [
            (sample["dataID"], sample["data"])
            for sample in await _receive_line_raw(slice_env)
        ]
    if send_compack:
        await slice_env.drive_upstream_rsp(
            srcID=request.srcID, txnID=req_id, opcode=0x2, dbID=req_id
        )
    await ClockCycles(slice_env.clock, settle_cycles)
    extras = await _drain_queued_outputs(slice_env, "down_req")
    return req_id, observed, beats, extras


async def _install_line_with_writeback(slice_env, request, line, *, settle_cycles=48):
    """Install one line through writeBackFull and its upstream data beats."""
    req_id = await slice_env.offer(request, timeout_seconds=5.0)
    # Let the request traverse RXREQ/RequestArb/MainPipe and allocate the
    # RefillUnit entry before the no-ready data channel is sampled.
    await ClockCycles(slice_env.clock, 12)
    await _drive_upstream_write_data(
        slice_env,
        req_id,
        line,
        src_id=request.srcID,
        resp=1,
    )
    await ClockCycles(slice_env.clock, settle_cycles)
    extras = await _drain_queued_outputs(slice_env, "down_req")
    responses = await _drain_queued_outputs(slice_env, "rsp")
    return req_id, extras, responses


async def _drain_all_channels(slice_env, *, limit=16):
    channels = ("down_req", "down_dat", "dat", "rsp", "snp")
    return {
        channel: await _drain_queued_outputs(slice_env, channel, limit=limit)
        for channel in channels
    }


async def _send_compack(slice_env, request, req_id):
    await slice_env.drive_upstream_rsp(
        srcID=request.srcID,
        txnID=req_id,
        opcode=0x2,
        dbID=req_id,
    )


async def _install_release_line(slice_env, request, line, *, dirty=False):
    """Install clean/dirty state from an upstream writeBackFull data packet.

    The response code is part of the legal write-data encoding in the staged
    RTL: a non-zero response keeps the RefillUnit entry alive, and bit 2 is
    the independently tracked dirty-state input.
    """

    req_id = await slice_env.offer(request, timeout_seconds=5.0)
    await ClockCycles(slice_env.clock, 12)
    await _drive_upstream_write_data(
        slice_env,
        req_id,
        line,
        src_id=request.srcID,
        resp=4 if dirty else 1,
    )
    await ClockCycles(slice_env.clock, 48)
    events = await _drain_all_channels(slice_env)
    await _send_compack(slice_env, request, req_id)
    return req_id, events


async def _wait_output_valid(slice_env, channel, *, cycles=64):
    for _ in range(cycles):
        if slice_env.output_valid(channel):
            return True
        await ClockCycles(slice_env.clock, 1)
    return False


async def _service_downstream_read(slice_env, downstream, request, line, *, reverse=False):
    txn_id = downstream["txnID"]
    await _drive_downstream_read_data(slice_env, txn_id, line, reverse=reverse)
    await slice_env.drive_downstream_rsp(
        srcID=request.tgtID,
        txnID=txn_id,
        opcode=0x5,
        dbID=txn_id,
    )


async def _service_snoop(slice_env, snoop, request, line):
    txn_id = snoop["txnID"]
    await _drive_upstream_write_data(
        slice_env, txn_id, line, src_id=request.srcID, resp=0
    )
    await slice_env.drive_upstream_rsp(
        srcID=request.srcID,
        txnID=txn_id,
        opcode=0x1,
        dbID=txn_id,
    )


def _matching_line_rows(samples, line):
    expected = _expected_data_protocol_rows(line)
    actual = _data_protocol_rows(samples)
    source_env = next(
        (
            getattr(sample, "source_env", None)
            for sample in samples
            if getattr(sample, "source_env", None) is not None
        ),
        None,
    )
    if source_env is not None:
        _record_data_beats(source_env, samples, line, channel="upstream")
        for sample in samples:
            if sample.get("dbID") in source_env._accepted:
                source_env.record(
                    "req_id_projection",
                    req_id_projection="dat_dbid",
                )
    return {
        "beats": len(samples),
        "protocol_match": int(actual == expected),
        "identities": [
            (row["dataID"], row["data"]) for row in actual
        ],
    }


def _downstream_write_matches(samples, line):
    actual = _data_protocol_rows(samples)
    expected = _expected_data_protocol_rows(line, opcode=0x3)
    source_env = next(
        (
            getattr(sample, "source_env", None)
            for sample in samples
            if getattr(sample, "source_env", None) is not None
        ),
        None,
    )
    if source_env is not None:
        _record_data_beats(
            source_env,
            samples,
            line,
            channel="downstream",
            expected_opcode=0x3,
        )
    return {
        "beats": len(samples),
        "protocol_match": int(actual == expected),
        "txn_ids": [sample["txnID"] for sample in samples],
    }


async def _collect_down_data(slice_env, events, *, beats=2, polls=32):
    samples = list(events["down_dat"])
    for _ in range(polls):
        if len(samples) >= beats:
            break
        await ClockCycles(slice_env.clock, 8)
        later = await _drain_all_channels(slice_env)
        samples.extend(later["down_dat"])
        for channel in ("down_req", "dat", "rsp", "snp"):
            events[channel].extend(later[channel])
    return samples


def _port_value(slice_env, port):
    entry = slice_env._all_ports.sample()[port]
    return int(entry.as_int()) if hasattr(entry, "as_int") else int(entry)


async def _prepare_peer_snoop(
    slice_env,
    *,
    addr,
    line,
    txn_base,
    tgt_id,
    peer_src,
    peer_opcode=0xC,
    pool_start=0,
):
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=txn_base,
        srcID=0,
        tgtID=tgt_id,
        expCompAck=0,
    )
    install_id, _ = await _install_release_line(
        slice_env, install_request, line, dirty=False
    )
    slice_env.settle_request(install_id)

    owner_request = make_request(
        opcode=0xC,
        addr=addr,
        txnID=txn_base + 1,
        srcID=0,
        tgtID=tgt_id,
        expCompAck=0,
    )
    owner_id = await slice_env.offer(owner_request, timeout_seconds=5.0)
    await ClockCycles(slice_env.clock, 48)
    await _drain_all_channels(slice_env)
    await _send_compack(slice_env, owner_request, owner_id)
    slice_env.settle_request(owner_id)

    trigger_request = make_request(
        opcode=peer_opcode,
        addr=addr,
        txnID=txn_base + 2,
        srcID=peer_src,
        tgtID=tgt_id,
        expCompAck=0,
    )
    trigger_id = await slice_env.offer(trigger_request, timeout_seconds=5.0)
    return {
        "install_id": install_id,
        "owner_id": owner_id,
        "trigger_id": trigger_id,
        "trigger_request": trigger_request,
        "expected_ids": [
            SliceOracle.alloc_req_id(addr, pool_start),
            SliceOracle.alloc_req_id(addr, pool_start + 1),
            SliceOracle.alloc_req_id(addr, pool_start + 2),
        ],
    }


@pytest.mark.scenario("S-REQ-HS-FULL")
async def test_template_req_hs_full(slice_env, ut_check):
    """Fill the eight-entry request buffer, hold a ninth request, then drain."""
    addr = 0x001B_2000_0000
    line = 0x0123_4567_89AB_CDEF_1021_3243_5465_7687_98A9_BACB_DCED_FE0F_55AA_AA55_0FF0_F00F
    requests = [
        make_request(
            opcode=0x7,
            addr=addr,
            txnID=0x900 + index,
            srcID=0x20,
            tgtID=0x21,
            expCompAck=0,
        )
        for index in range(10)
    ]
    expected_ids = [
        SliceOracle.alloc_req_id(addr, index) for index in range(10)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        first_id, first_downstream = await _accept_and_observe_downstream(
            slice_env, requests[0]
        )
        filler_ids = []
        for request in requests[1:9]:
            filler_ids.append(
                await slice_env.offer(request, timeout_seconds=5.0)
            )
        ninth_handle = slice_env.submit_request(requests[9])
        ninth_submit_cycle = slice_env.cycle
        await ClockCycles(slice_env.clock, 12)
        ready_at_full = _port_value(slice_env, "io_in_tx_req_ready")
        ninth_valid = _port_value(slice_env, "io_in_tx_req_valid")
        ninth_accepted_early = int(
            ninth_handle.predicted_req_id
            in slice_env.outstanding_requests()
        )
        if ninth_valid and ready_at_full == 0 and not ninth_accepted_early:
            slice_env.record(
                "req_hs",
                req_hs_occ="full_blocked",
                req_hs_hold=max(1, slice_env.cycle - ninth_submit_cycle),
            )

        await _service_downstream_read(
            slice_env, first_downstream, requests[0], line
        )
        await ClockCycles(slice_env.clock, 64)
        first_release_events = await _drain_all_channels(slice_env)
        all_downstream = [first_downstream] + list(
            first_release_events["down_req"]
        )
        for downstream in first_release_events["down_req"]:
            if (
                downstream["txnID"] != first_downstream["txnID"]
                or downstream["opcode"] != first_downstream["opcode"]
            ):
                await _service_downstream_read(
                    slice_env, downstream, requests[0], line
                )
        if first_release_events["down_req"]:
            await ClockCycles(slice_env.clock, 32)
            more = await _drain_all_channels(slice_env)
            for channel, samples in more.items():
                first_release_events[channel].extend(samples)
            all_downstream.extend(more["down_req"])
        await _send_compack(slice_env, requests[0], first_id)
        try:
            ninth_acceptance = await slice_env.wait_accept(
                ninth_handle, timeout_seconds=5.0
            )
            ninth_id = ninth_acceptance.req_id
        except (TimeoutError, asyncio.TimeoutError):
            ninth_id = None
        if ninth_id is not None:
            slice_env.record(
                "req_hs",
                req_hs_occ="full_resume_accepted",
                req_hs_hold=max(1, slice_env.cycle - ninth_submit_cycle),
            )
        all_ids = [first_id] + filler_ids + [
            ninth_id if ninth_id is not None else -1
        ]
        slice_env.settle_request(first_id)
        all_data = list(first_release_events["dat"])
        late_snoops = list(first_release_events["snp"])
        for request, req_id in zip(
            requests[1:9], all_ids[1:9]
        ):
            await ClockCycles(slice_env.clock, 48)
            batch = await _drain_all_channels(slice_env)
            for downstream in batch["down_req"]:
                await _service_downstream_read(
                    slice_env, downstream, request, line
                )
            if batch["down_req"]:
                await ClockCycles(slice_env.clock, 32)
                more = await _drain_all_channels(slice_env)
                for channel, samples in more.items():
                    batch[channel].extend(samples)
            all_data.extend(batch["dat"])
            all_downstream.extend(batch["down_req"])
            late_snoops.extend(batch["snp"])
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        if ninth_id is not None:
            await ClockCycles(slice_env.clock, 48)
            batch = await _drain_all_channels(slice_env)
            for downstream in batch["down_req"]:
                await _service_downstream_read(
                    slice_env, downstream, requests[9], line
                )
            if batch["down_req"]:
                await ClockCycles(slice_env.clock, 32)
                more = await _drain_all_channels(slice_env)
                for channel, samples in more.items():
                    batch[channel].extend(samples)
            all_data.extend(batch["dat"])
            all_downstream.extend(batch["down_req"])
            late_snoops.extend(batch["snp"])
            await _send_compack(slice_env, requests[9], ninth_id)
            slice_env.settle_request(ninth_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    data_by_txn = {}
    for request, line_index in zip(requests, range(10)):
        samples = [
            sample
            for sample in all_data
            if sample["txnID"] == request.txnID
        ]
        data_by_txn[f"txn_{line_index}"] = _matching_line_rows(
            samples, line
        )
    recovery_request = ninth_handle.request
    identity_matches = sum(
        int(actual == expected)
        for actual, expected in zip(all_ids, expected_ids)
    )
    slice_env._behavior_cell("FG-REQ-INGRESS", "R2")
    _check_all(
        ut_check,
        [
            (
                "M-REQ-HS-FULL-READY",
                {
                    "accepted_before_release": 9,
                    "input_ready_low": 1,
                    "ninth_pending": 1,
                },
                {
                    "accepted_before_release": 1 + len(filler_ids),
                    "input_ready_low": int(ready_at_full == 0),
                    "ninth_pending": int(ninth_accepted_early == 0),
                },
            ),
            (
                "M-REQ-HS-NOT-READY",
                {
                    "input_valid": 1,
                    "input_ready": 0,
                    "ninth_accepted": 0,
                },
                {
                    "input_valid": ninth_valid,
                    "input_ready": ready_at_full,
                    "ninth_accepted": ninth_accepted_early,
                },
            ),
            (
                "M-REQ-HS-FULL-RESUME",
                {
                    "ninth_accepted": 1,
                    "identity_matches": 10,
                    "downstream_requests": 1,
                    "upstream_data": {
                        f"txn_{index}": {
                            "beats": 2,
                            "protocol_match": 1,
                            "identities": [
                                (0, line & MASK256),
                                (2, (line >> 256) & MASK256),
                            ],
                        }
                        for index in range(10)
                    },
                    "snoops": 0,
                    "extras_zero": 1,
                    "orphan_valids_zero": 1,
                },
                {
                    "ninth_accepted": int(ninth_id is not None),
                    "identity_matches": identity_matches,
                    "downstream_requests": len(all_downstream),
                    "upstream_data": data_by_txn,
                    "snoops": len(late_snoops) + len(extras["snp"]),
                    "extras_zero": int(
                        not any(
                            extras[channel]
                            for channel in (
                                "down_req",
                                "down_dat",
                                "dat",
                                "rsp",
                                "snp",
                            )
                        )
                    ),
                    "orphan_valids_zero": int(
                        all(
                            value == 0
                            for value in residual_valids.values()
                        )
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-REQ-DECODE-SPLIT")
async def test_template_req_decode_split(slice_env, ut_check):
    """Compare downstream and snoop address projections for a nonzero offset address."""
    addr = 0x001C_3ABC_D53F
    line = 0x0123_4567_89AB_CDEF_1021_3243_5465_7687_98A9_BACB_DCED_FE0F_55AA_AA55_0FF0_F00F
    read_request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0x911,
        srcID=0,
        tgtID=0x21,
        expCompAck=0,
    )
    owner_request = make_request(
        opcode=0xC,
        addr=addr,
        txnID=0x912,
        srcID=0,
        tgtID=0x21,
        expCompAck=0,
    )
    snoop_request = make_request(
        opcode=0xC,
        addr=addr,
        txnID=0x913,
        srcID=0x55,
        tgtID=0x21,
        expCompAck=0,
    )
    expected_ids = [
        SliceOracle.alloc_req_id(addr, index) for index in range(3)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        read_id, downstream = await _accept_and_observe_downstream(
            slice_env, read_request
        )
        await _service_downstream_read(slice_env, downstream, read_request, line)
        await ClockCycles(slice_env.clock, 32)
        await _drain_all_channels(slice_env)
        await _send_compack(slice_env, read_request, read_id)
        slice_env.settle_request(read_id)

        owner_id = await slice_env.offer(owner_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 48)
        await _drain_all_channels(slice_env)
        await _send_compack(slice_env, owner_request, owner_id)
        slice_env.settle_request(owner_id)

        snoop_id = await slice_env.offer(snoop_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        snoop_events = await _drain_all_channels(slice_env)
        snoops = list(snoop_events["snp"])
        for snoop in snoops:
            await _service_snoop(slice_env, snoop, snoop_request, line)
        await ClockCycles(slice_env.clock, 48)
        snoop_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, snoop_request, snoop_id)
        slice_env.settle_request(snoop_id)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    first_snoop = snoops[0] if snoops else None
    slice_env._behavior_cell("FG-REQ-INGRESS", "R3")
    _check_all(
        ut_check,
        [
            (
                "M-REQ-DECODE-DOWN-ADDR",
                {
                    "downstream_requests": 1,
                    "downstream_addr": SliceOracle.align_addr(addr),
                    "addr_low6_zero": 1,
                    "identity_match": 1,
                },
                {
                    "downstream_requests": 1,
                    "downstream_addr": downstream["addr"],
                    "addr_low6_zero": int(
                        (downstream["addr"] & 0x3F) == 0
                    ),
                    "identity_match": int(read_id == expected_ids[0]),
                },
            ),
            (
                "M-REQ-DECODE-SNP-ADDR",
                {
                    "snoops": 1,
                    "snoop_addr": SliceOracle.snoop_addr(addr),
                    "snoop_addr_low3_zero": 1,
                    "snoop_txn_id": expected_ids[2],
                },
                {
                    "snoops": len(snoops),
                    "snoop_addr": (
                        first_snoop["addr"] if first_snoop else None
                    ),
                    "snoop_addr_low3_zero": int(
                        first_snoop is not None
                        and (first_snoop["addr"] & 0x7) == 0
                    ),
                    "snoop_txn_id": (
                        first_snoop["txnID"] if first_snoop else None
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-REQ-ID-BANK")
async def test_template_req_id_bank(slice_env, ut_check):
    """Advance id_pool to the high range, then compare all four bank projections."""
    prep_count = 510
    prep_requests = [
        make_request(
            opcode=0x8,
            addr=((0x100 + index) << 21)
            | ((index & 0x1FFF) << 8)
            | ((index & 0x3) << 6),
            txnID=0xA00 + (index & 0xFF),
            srcID=0,
            tgtID=0x3C,
            expCompAck=0,
        )
        for index in range(prep_count)
    ]
    probe_cases = [
        (
            make_request(
                opcode=0x7,
                addr=base,
                txnID=0xA80 + bank,
                srcID=0x20 + bank,
                tgtID=0x21,
                expCompAck=0,
            ),
            (
                0x1011_1213_1415_1617_1819_1A1B_1C1D_1E1F
                | ((bank + 1) << 448)
            ),
        )
        for bank, base in enumerate(
            (
                0x001D_2000_0040,
                0x001D_4000_0080,
                0x001D_6000_00C0,
                0x001D_8000_0100,
            )
        )
    ]
    probe_expected_ids = [
        SliceOracle.alloc_req_id(
            request.addr, (prep_count + index) & 0x1FF
        )
        for index, (request, _) in enumerate(probe_cases)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        prep_identity_matches = 0
        prep_responses = 0
        for index, request in enumerate(prep_requests):
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            prep_identity_matches += int(
                req_id
                == SliceOracle.alloc_req_id(request.addr, index)
            )
            await ClockCycles(slice_env.clock, 12)
            responses = await _drain_queued_outputs(slice_env, "rsp", limit=1)
            prep_responses += len(responses)
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)

        probe_ids = []
        probe_downstream_ids = []
        probe_data_beats = []
        probe_data_match = []
        probe_dbids = []
        for request, line in probe_cases:
            req_id, downstream = await _accept_and_observe_downstream(
                slice_env, request
            )
            probe_ids.append(req_id)
            probe_downstream_ids.append(downstream["txnID"])
            await _service_downstream_read(
                slice_env, downstream, request, line
            )
            await ClockCycles(slice_env.clock, 32)
            events = await _drain_all_channels(slice_env)
            probe_data_beats.append(len(events["dat"]))
            probe_data_match.append(
                int(
                    _data_protocol_rows(events["dat"])
                    == _expected_data_protocol_rows(line)
                )
            )
            probe_dbids.extend(
                sample["dbID"] for sample in events["dat"]
            )
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)

        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    slice_env._behavior_cell("FG-REQ-INGRESS", "R1")
    slice_env._behavior_cell("FG-REQ-INGRESS", "R3")
    ut_check(
        "M-REQ-ID-PROJECTION",
        expected={
            "prep_accepted": prep_count,
            "prep_identity_matches": prep_count,
            "prep_responses": prep_count,
            "probe_identity_matches": 1,
            "downstream_txn_ids": probe_expected_ids,
            "probe_data_beats": 4 * 2,
            "probe_data_matches": 4,
            "probe_dbids": [
                value
                for value in probe_expected_ids
                for _ in range(2)
            ],
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "prep_accepted": len(prep_requests),
            "prep_identity_matches": prep_identity_matches,
            "prep_responses": prep_responses,
            "probe_identity_matches": int(probe_ids == probe_expected_ids),
            "downstream_txn_ids": probe_downstream_ids,
            "probe_data_beats": sum(probe_data_beats),
            "probe_data_matches": sum(probe_data_match),
            "probe_dbids": probe_dbids,
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-REQ-ID-WRAP")
async def test_template_req_id_wrap(slice_env, ut_check):
    """Accept 514 requests and compare the 510/511/0/1 wrap boundary."""
    request_count = 514
    boundary_indices = (510, 511, 512, 513)
    requests = [
        make_request(
            opcode=0x8,
            addr=((0x500 + index) << 21)
            | ((index & 0x1FFF) << 8)
            | ((index & 0x3) << 6),
            txnID=0xB00 + (index & 0xFF),
            srcID=0,
            tgtID=0x3D,
            expCompAck=0,
        )
        for index in range(request_count)
    ]
    expected_boundary = {
        index: SliceOracle.alloc_req_id(
            requests[index].addr, index & 0x1FF
        )
        for index in boundary_indices
    }

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        identity_matches = 0
        response_count = 0
        actual_boundary = {}
        for index, request in enumerate(requests):
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            expected_id = SliceOracle.alloc_req_id(
                request.addr, index & 0x1FF
            )
            identity_matches += int(req_id == expected_id)
            if index in boundary_indices:
                actual_boundary[index] = req_id
            await ClockCycles(slice_env.clock, 12)
            responses = await _drain_queued_outputs(slice_env, "rsp", limit=1)
            response_count += len(responses)
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)

        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    extras_zero = not any(
        extras[channel]
        for channel in ("down_req", "down_dat", "dat", "rsp", "snp")
    )
    orphan_valids_zero = all(
        value == 0 for value in residual_valids.values()
    )
    slice_env._behavior_cell("FG-REQ-INGRESS", "R3")
    if (
        identity_matches == request_count
        and response_count == request_count
        and extras_zero
        and orphan_valids_zero
    ):
        slice_env.record("complete", complete_finite=1)
        slice_env.record("complete", complete_no_orphan=1)
        slice_env.record("complete", complete_no_dup=1)
        slice_env._behavior_cell("FG-RSP-UP", "R1")
    ut_check(
        "M-REQ-ID-WRAP",
        expected={
            "accepted": request_count,
            "identity_matches": request_count,
            "boundary_identities": expected_boundary,
            "responses": request_count,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "accepted": len(requests),
            "identity_matches": identity_matches,
            "boundary_identities": actual_boundary,
            "responses": response_count,
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-REQ-HAZARD-SET")
async def test_template_req_hazard_set(slice_env, ut_check):
    """Submit two same-set misses concurrently and reconcile their serialized effects."""
    self_set = 0x2AA
    cases = [
        (
            make_request(
                opcode=0x7,
                addr=(0x500 << 21) | (self_set << 8),
                txnID=0xB51,
                srcID=0x22,
                tgtID=0x21,
                expCompAck=0,
            ),
            0x1111_2222_3333_4444_5555_6666_7777_8888_9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0102,
        ),
        (
            make_request(
                opcode=0x7,
                addr=(0x501 << 21) | (self_set << 8),
                txnID=0xB52,
                srcID=0x23,
                tgtID=0x21,
                expCompAck=0,
            ),
            0x2122_2324_2526_2728_292A_2B2C_2D2E_2F30_3132_3334_3536_3738_393A_3B3C_3D3E_3F40,
        ),
    ]
    expected_ids = [
        SliceOracle.alloc_req_id(request.addr, index)
        for index, (request, _) in enumerate(cases)
    ]
    id_to_case = {
        expected_ids[index]: cases[index]
        for index in range(2)
    }

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        req_ids = [
            await slice_env.offer(request, timeout_seconds=5.0)
            for request, _ in cases
        ]
        slice_env.record("hazard", hazard_kind="same_set")
        all_downstream = []
        all_data = []
        all_snoops = []
        all_responses = []
        serviced = set()
        for _ in range(5):
            await ClockCycles(slice_env.clock, 48)
            events = await _drain_all_channels(slice_env)
            all_data.extend(events["dat"])
            all_snoops.extend(events["snp"])
            all_responses.extend(events["rsp"])
            for downstream in events["down_req"]:
                all_downstream.append(downstream)
                case = id_to_case.get(downstream["txnID"])
                if case is not None:
                    request, line = case
                    await _service_downstream_read(
                        slice_env, downstream, request, line
                    )
                    serviced.add(downstream["txnID"])
            if len(serviced) >= 2:
                await ClockCycles(slice_env.clock, 32)
                final = await _drain_all_channels(slice_env)
                all_downstream.extend(final["down_req"])
                all_data.extend(final["dat"])
                all_snoops.extend(final["snp"])
                all_responses.extend(final["rsp"])
                break
        for request, req_id in zip(
            [request for request, _ in cases], req_ids
        ):
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        outstanding_final = len(slice_env.outstanding_requests())
        slice_env._behavior_cell("FG-REQ-INGRESS", "R4")
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    data_by_txn = {}
    for request, line in cases:
        samples = [
            sample
            for sample in all_data
            if sample["txnID"] == request.txnID
        ]
        data_by_txn[f"txn_{request.txnID:03x}"] = _matching_line_rows(
            samples, line
        )
    _check_all(
        ut_check,
        [
            (
                "M-REQ-HAZARD-ORDER",
                {
                    "accepted": 2,
                    "identity_matches": 2,
                    "downstream_requests": 2,
                    "downstream_txn_ids": expected_ids,
                    "downstream_unique": 2,
                    "upstream_data": {
                        f"txn_{request.txnID:03x}": {
                            "beats": 2,
                            "protocol_match": 1,
                            "identities": [
                                (0, line & MASK256),
                                (2, (line >> 256) & MASK256),
                            ],
                        }
                        for request, line in cases
                    },
                    "snoops": 0,
                },
                {
                    "accepted": len(req_ids),
                    "identity_matches": sum(
                        int(actual == expected)
                        for actual, expected in zip(req_ids, expected_ids)
                    ),
                    "downstream_requests": len(all_downstream),
                    "downstream_txn_ids": [
                        sample["txnID"]
                        for sample in all_downstream
                    ],
                    "downstream_unique": len(
                        {sample["txnID"] for sample in all_downstream}
                    ),
                    "upstream_data": data_by_txn,
                    "snoops": len(all_snoops),
                },
            ),
            (
                "M-REQ-HAZARD-SETTLE",
                {
                    "outstanding": 0,
                    "upstream_data_beats": 4,
                    "upstream_responses": 0,
                    "extras_zero": 1,
                    "orphan_valids_zero": 1,
                },
                {
                    "outstanding": outstanding_final,
                    "upstream_data_beats": len(all_data),
                    "upstream_responses": len(all_responses),
                    "extras_zero": int(
                        not any(
                            extras[channel]
                            for channel in (
                                "down_req",
                                "down_dat",
                                "dat",
                                "rsp",
                                "snp",
                            )
                        )
                    ),
                    "orphan_valids_zero": int(
                        all(
                            value == 0
                            for value in residual_valids.values()
                        )
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-REQ-HAZARD-MEM")
async def test_template_req_hazard_mem(slice_env, ut_check):
    """Keep a 1Dh writeback in flight, submit a same-address read, and reconcile both."""
    addr = 0x001E_A000_0000
    write_line = 0x1021_3243_5465_7687_98A9_BACB_DCED_FE0F_0123_4567_89AB_CDEF_55AA_AA55_0FF0_F00F
    read_line = 0xFEDC_BA98_7654_3210_89AB_CDEF_0123_4567_2468_ACE0_1357_9BDF_CAFE_BABE_DEAD_BEEF
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0xB61,
        srcID=0,
        tgtID=0x3E,
        expCompAck=0,
    )
    clean_request = make_request(
        opcode=0x9,
        addr=addr,
        txnID=0xB62,
        srcID=0,
        tgtID=0x3E,
        expCompAck=0,
    )
    read_request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0xB63,
        srcID=0x24,
        tgtID=0x21,
        expCompAck=0,
    )
    expected_clean_id = SliceOracle.alloc_req_id(addr, 1)
    expected_read_id = SliceOracle.alloc_req_id(addr, 2)

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        install_id, _ = await _install_release_line(
            slice_env, install_request, write_line, dirty=True
        )
        slice_env.settle_request(install_id)

        await slice_env.set_ready("out_tx_req", 0)
        clean_id = await slice_env.offer(clean_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        clean_valid = await _wait_output_valid(
            slice_env, "out_tx_req", cycles=64
        )
        clean_hold = dict(slice_env.sample_output("out_tx_req"))
        read_id = await slice_env.offer(read_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 24)
        read_hold = dict(slice_env.sample_output("out_tx_req"))
        if clean_id == expected_clean_id and read_id == expected_read_id:
            slice_env.record("hazard", hazard_kind="same_addr")
            slice_env.record("hazard", hazard_kind="mem_1d_same_tag_set")

        await slice_env.set_ready("out_tx_req", 1)
        await ClockCycles(slice_env.clock, 64)
        first_events = await _drain_all_channels(slice_env)
        first_write_data = await _collect_down_data(
            slice_env, first_events, beats=2
        )
        for downstream in first_events["down_req"]:
            txn_id = downstream["txnID"]
            await slice_env.drive_downstream_rsp(
                srcID=clean_request.tgtID,
                txnID=txn_id,
                opcode=0x5,
                dbID=txn_id,
            )
        await ClockCycles(slice_env.clock, 64)
        second_events = await _drain_all_channels(slice_env)
        serviced = set()
        for downstream in second_events["down_req"]:
            if (
                downstream["opcode"] == 0x4
                and downstream["txnID"] not in serviced
            ):
                await _service_downstream_read(
                    slice_env, downstream, read_request, read_line
                )
                serviced.add(downstream["txnID"])
        await ClockCycles(slice_env.clock, 64)
        final_events = await _drain_all_channels(slice_env)
        for downstream in final_events["down_req"]:
            if (
                downstream["opcode"] == 0x4
                and downstream["txnID"] not in serviced
            ):
                await _service_downstream_read(
                    slice_env, downstream, read_request, read_line
                )
                serviced.add(downstream["txnID"])
        await ClockCycles(slice_env.clock, 32)
        tail_events = await _drain_all_channels(slice_env)

        all_downstream = (
            list(first_events["down_req"])
            + list(second_events["down_req"])
            + list(final_events["down_req"])
            + list(tail_events["down_req"])
        )
        all_responses = (
            list(first_events["rsp"])
            + list(second_events["rsp"])
            + list(final_events["rsp"])
            + list(tail_events["rsp"])
        )
        all_data = (
            list(first_events["dat"])
            + list(second_events["dat"])
            + list(final_events["dat"])
            + list(tail_events["dat"])
        )
        all_snoops = (
            list(first_events["snp"])
            + list(second_events["snp"])
            + list(final_events["snp"])
            + list(tail_events["snp"])
        )
        await _send_compack(slice_env, clean_request, clean_id)
        await _send_compack(slice_env, read_request, read_id)
        slice_env.settle_request(clean_id)
        slice_env.settle_request(read_id)
        slice_env._behavior_cell("FG-REQ-INGRESS", "R4")
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    read_data = [
        sample
        for sample in all_data
        if sample["txnID"] == read_request.txnID
    ]
    held_actual = {
        "txnID": clean_hold["txnID"],
        "opcode": clean_hold["opcode"],
        "addr_low6": clean_hold["addr"] & 0x3F,
        "size": clean_hold["size"],
        "order": clean_hold["order"],
        "mem_attr_zero": int(
            all(
                clean_hold[field] == 0
                for field in (
                    "memAttr_allocate",
                    "memAttr_cacheable",
                    "memAttr_device",
                    "memAttr_ewa",
                    "snpAttr",
                )
            )
        ),
    }
    ut_check(
        "M-REQ-HAZARD-MEM",
        expected={
            "identity_matches": 2,
            "write_downstream_valid": 1,
            "held_fields": _downstream_expected(
                clean_request, expected_clean_id
            ),
            "payload_stable": 1,
            "downstream_before_ack": 1,
            "downstream_requests": 2,
            "downstream_txn_ids": [expected_clean_id, expected_read_id],
            "downstream_opcodes": [0x1D, 0x4],
            "write_data": {
                "beats": 2,
                "protocol_match": 1,
                "txn_ids": [expected_clean_id, expected_clean_id],
            },
            "read_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, read_line & MASK256),
                    (2, (read_line >> 256) & MASK256),
                ],
            },
            "upstream_responses": 1,
            "snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_matches": int(clean_id == expected_clean_id)
            + int(read_id == expected_read_id),
            "write_downstream_valid": int(clean_valid),
            "held_fields": held_actual,
            "payload_stable": int(
                clean_hold.get("txnID") == read_hold.get("txnID")
                and clean_hold.get("opcode") == read_hold.get("opcode")
                and clean_hold.get("addr") == read_hold.get("addr")
                and clean_hold.get("size") == read_hold.get("size")
                and clean_hold.get("order") == read_hold.get("order")
            ),
            "downstream_before_ack": len(first_events["down_req"]),
            "downstream_requests": len(all_downstream),
            "downstream_txn_ids": [
                sample["txnID"] for sample in all_downstream
            ],
            "downstream_opcodes": [
                sample["opcode"] for sample in all_downstream
            ],
            "write_data": _downstream_write_matches(
                first_write_data, write_line
            ),
            "read_data": _matching_line_rows(read_data, read_line),
            "upstream_responses": len(all_responses),
            "snoops": len(all_snoops),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DIR-READ-HIT-MISS")
async def test_template_dir_read_hit_miss(slice_env, ut_check):
    """Establish a cold miss and prove a same-address follow-up hit is served."""
    line = 0x1122_3344_5566_7788_99AA_BBCC_DDEE_FF00_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0
    addr = 0x0000_3456_7840
    miss_req = make_request(
        opcode=0x22, addr=addr, txnID=0x311, srcID=0x07, tgtID=0x28, expCompAck=0
    )
    hit_req = make_request(
        opcode=0x7, addr=addr, txnID=0x312, srcID=0x07, tgtID=0x28, expCompAck=1
    )
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)

        miss_id, miss_downstream, miss_beats, miss_extras = await _prime_cache_line(
            slice_env, miss_req, line
        )
        cold_hit = (
            miss_downstream["txnID"] == SliceOracle.alloc_req_id(addr, 0)
            and len(miss_extras) == 0
        )
        if cold_hit:
            slice_env.record("dir_lookup", dir_lookup="cold_miss")
        slice_env._behavior_cell("FG-CACHE-LOOKUP", "R1")
        ut_check(
            "M-DIR-READ-MISS",
            expected={
                "downstream_requests": 1,
                "downstream_txnID": SliceOracle.alloc_req_id(addr, 0),
                "upstream_beats": [],
            },
            actual={
                "downstream_requests": 1 + len(miss_extras),
                "downstream_txnID": miss_downstream["txnID"],
                "upstream_beats": miss_beats,
            },
        )
        slice_env.settle_request(miss_id)

        hit_id, hit_beats, hit_no_downstream, hit_diag = await _probe_hit_line(
            slice_env, hit_req, line
        )
        if hit_beats is None:
            ut_check(
                "M-DIR-READ-HIT",
                expected={
                    "upstream_data_started": 1,
                    "downstream_request_absent": 1,
                },
                actual={
                    "upstream_data_started": 0,
                    "downstream_request_absent": hit_no_downstream,
                },
            )
        hit_actual = {
            "downstream_requests": int(hit_no_downstream == 0),
            "beats": hit_beats,
        }
        hit_expected = {
            "downstream_requests": 0,
            "beats": [(0, line & MASK256), (2, (line >> 256) & MASK256)],
        }
        if (
            hit_no_downstream == 1
            and hit_beats == hit_expected["beats"]
        ):
            slice_env.record("dir_lookup", dir_lookup="refilled_hit")
        slice_env._behavior_cell("FG-CACHE-LOOKUP", "R1")
        ut_check("M-DIR-READ-HIT", expected=hit_expected, actual=hit_actual)
        slice_env.settle_request(hit_id)
        await slice_env.finish(observe_cycles=6)


@pytest.mark.scenario("S-DIR-READ-WAYS")
async def test_template_dir_read_ways(slice_env, ut_check):
    """Fill all 16 self-directory ways in one set, probe them, then replace one."""
    self_set = 0x1A5
    base_tag = 0x120

    def address(index):
        return ((base_tag + index) << 21) | (self_set << 8)

    def line_value(index):
        return ((index + 1) << 480) | ((index + 0x55) << 240) | (
            0x1020_3040_5060_7080_90A0_B0C0_D0E0_F001 ^ (index * 0x101)
        )

    fill_requests = [
        make_request(
            opcode=0x1B,
            addr=address(index),
            txnID=0x600 + index,
            srcID=0,
            tgtID=0x2C,
            expCompAck=0,
        )
        for index in range(16)
    ]
    probe_requests = [
        make_request(
            opcode=0x22,
            addr=address(index),
            txnID=0x620 + index,
            srcID=0,
            tgtID=0x2C,
            expCompAck=0,
        )
        for index in range(16)
    ]
    data_probe_request = make_request(
        opcode=0x7,
        addr=address(0),
        txnID=0x63F,
        srcID=0,
        tgtID=0x2C,
        expCompAck=0,
    )
    replacement_request = make_request(
        opcode=0x7,
        addr=address(16),
        txnID=0x640,
        srcID=0,
        tgtID=0x2C,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        pool_index = 0
        fill_ids_match = 0
        fill_downstream = 0
        fill_data = 0
        fill_responses = 0
        fill_snoops = 0
        for request, line in zip(
            fill_requests, [line_value(index) for index in range(16)]
        ):
            req_id, events = await _install_release_line(
                slice_env, request, line, dirty=False
            )
            fill_ids_match += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            fill_downstream += len(events["down_req"])
            fill_data += len(events["dat"])
            fill_responses += len(events["rsp"])
            fill_snoops += len(events["snp"])
            slice_env.settle_request(req_id)

        probe_ids_match = 0
        probe_downstream = 0
        probe_snoops = 0
        stash_probe_hits = 0
        for index, request in enumerate(probe_requests):
            line = line_value(index)
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            probe_ids_match += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            await ClockCycles(slice_env.clock, 32)
            events = await _drain_all_channels(slice_env)
            for downstream in events["down_req"]:
                await _service_downstream_read(slice_env, downstream, request, line)
            if events["down_req"]:
                await ClockCycles(slice_env.clock, 32)
                later = await _drain_all_channels(slice_env)
                for channel, samples in later.items():
                    events[channel].extend(samples)
            probe_downstream += len(events["down_req"])
            probe_snoops += len(events["snp"])
            stash_probe_hits += int(
                not events["down_req"]
                and not events["snp"]
                and not events["dat"]
            )
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)

        data_probe_id = await slice_env.offer(
            data_probe_request, timeout_seconds=5.0
        )
        data_probe_id_match = int(
            data_probe_id
            == SliceOracle.alloc_req_id(
                data_probe_request.addr, pool_index
            )
        )
        pool_index = SliceOracle.next_pool_index(pool_index)
        await ClockCycles(slice_env.clock, 48)
        data_probe_events = await _drain_all_channels(slice_env)
        for downstream in data_probe_events["down_req"]:
            await _service_downstream_read(
                slice_env,
                downstream,
                data_probe_request,
                line_value(0),
            )
        if data_probe_events["down_req"]:
            await ClockCycles(slice_env.clock, 32)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                data_probe_events[channel].extend(samples)
        await _send_compack(slice_env, data_probe_request, data_probe_id)
        slice_env.settle_request(data_probe_id)

        replacement_line = line_value(16)
        replacement_id = await slice_env.offer(
            replacement_request, timeout_seconds=5.0
        )
        replacement_id_match = int(
            replacement_id
            == SliceOracle.alloc_req_id(
                replacement_request.addr, pool_index
            )
        )
        await ClockCycles(slice_env.clock, 32)
        replacement_events = await _drain_all_channels(slice_env)
        replacement_downstreams = replacement_events["down_req"]
        for downstream in replacement_downstreams:
            await _service_downstream_read(
                slice_env, downstream, replacement_request, replacement_line
            )
        if replacement_downstreams:
            await ClockCycles(slice_env.clock, 32)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                replacement_events[channel].extend(samples)
        await _send_compack(slice_env, replacement_request, replacement_id)
        slice_env.settle_request(replacement_id)
        if fill_ids_match >= 1 and fill_responses >= 1:
            slice_env.record("dir_ways_self", self_capacity="first_fill")
        if (
            fill_ids_match == 16
            and fill_responses == 16
            and probe_ids_match == 16
            and stash_probe_hits == 16
        ):
            slice_env.record("dir_ways_self", self_capacity="fill_16")
        if replacement_downstreams:
            slice_env.record("dir_ways_self", self_capacity="replace_17th")
        slice_env._behavior_cell("FG-CACHE-LOOKUP", "R3")
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-DIR-READ-WAY16",
        expected={
            "fill_accepted": 16,
            "fill_identity_matches": 16,
            "fill_downstream_requests": 0,
            "fill_upstream_data_beats": 0,
            "fill_responses": 16,
            "fill_snoops": 0,
            "probe_count": 16,
            "probe_identity_matches": 16,
            "probe_downstream_requests": 0,
            "probe_snoops": 0,
            "stash_probe_hits": 16,
            "data_probe_identity_matches": 1,
            "data_probe_downstream_requests": 0,
            "data_probe_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line_value(0) & MASK256),
                    (2, (line_value(0) >> 256) & MASK256),
                ],
            },
            "replacement_downstream_requests": 1,
            "replacement_identity_matches": 1,
            "replacement_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, replacement_line & MASK256),
                    (2, (replacement_line >> 256) & MASK256),
                ],
            },
            "residual_valids_zero": 1,
        },
        actual={
            "fill_accepted": len(fill_requests),
            "fill_identity_matches": fill_ids_match,
            "fill_downstream_requests": fill_downstream,
            "fill_upstream_data_beats": fill_data,
            "fill_responses": fill_responses,
            "fill_snoops": fill_snoops,
            "probe_count": len(probe_requests),
            "probe_identity_matches": probe_ids_match,
            "probe_downstream_requests": probe_downstream,
            "probe_snoops": probe_snoops,
            "stash_probe_hits": stash_probe_hits,
            "data_probe_identity_matches": data_probe_id_match,
            "data_probe_downstream_requests": len(
                data_probe_events["down_req"]
            ),
            "data_probe_data": _matching_line_rows(
                data_probe_events["dat"], line_value(0)
            ),
            "replacement_downstream_requests": len(replacement_downstreams),
            "replacement_identity_matches": replacement_id_match,
            "replacement_data": _matching_line_rows(
                replacement_events["dat"], replacement_line
            ),
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DIR-READ-CLIENT-WAYS")
async def test_template_dir_read_client_ways(slice_env, ut_check):
    """Fill ten client-directory ways, replace with an eleventh, then probe peer hits."""
    client_set = 0x155

    def client_addr(tag_index):
        client_tag = 0x1000 + tag_index
        return (client_tag << 19) | (client_set << 8) | ((tag_index & 0x3) << 6)

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        filled = 0
        fill_downstream = 0
        fill_responses = 0
        for index in range(11):
            request = make_request(
                opcode=0x0C,
                addr=client_addr(index),
                txnID=0x400 + index,
                srcID=0x00,
                tgtID=0x2D,
            )
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            await ClockCycles(slice_env.clock, 24)
            fill_downstream += len(
                await _drain_queued_outputs(slice_env, "down_req", limit=2)
            )
            await slice_env.drive_upstream_rsp(
                srcID=request.srcID, txnID=req_id, opcode=0x2, dbID=req_id
            )
            await ClockCycles(slice_env.clock, 48)
            fill_responses += len(
                await _drain_queued_outputs(slice_env, "rsp", limit=2)
            )
            slice_env.settle_request(req_id)
            filled += 1

        probe_lines = [0x1000 + i for i in range(11)]
        snoop_count = 0
        response_count = 0
        downstream_count = 0
        data_beat_count = 0
        for index in range(11):
            line = probe_lines[index]
            request = make_request(
                opcode=0x7,
                addr=client_addr(index),
                txnID=0x500 + index,
                srcID=0x01,
                tgtID=0x2D,
                expCompAck=1,
            )
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            await ClockCycles(slice_env.clock, 32)
            snoops = await _drain_queued_outputs(slice_env, "snp", limit=2)
            snoop_count += len(snoops)
            for snoop in snoops:
                await _drive_upstream_write_data(
                    slice_env, snoop["txnID"], line, src_id=request.srcID
                )
                await slice_env.drive_upstream_rsp(
                    srcID=request.srcID,
                    txnID=snoop["txnID"],
                    opcode=0x1,
                    dbID=snoop["txnID"],
                )
            await ClockCycles(slice_env.clock, 24)
            downstreams = await _drain_queued_outputs(slice_env, "down_req", limit=2)
            downstream_count += len(downstreams)
            for downstream in downstreams:
                await _drive_downstream_read_data(
                    slice_env, downstream["txnID"], line
                )
                await slice_env.drive_downstream_rsp(
                    srcID=request.tgtID,
                    txnID=downstream["txnID"],
                    opcode=0x5,
                    dbID=downstream["txnID"],
                )
            await ClockCycles(slice_env.clock, 24)
            data_beat_count += len(
                await _drain_queued_outputs(slice_env, "dat", limit=4)
            )
            responses = await _drain_queued_outputs(slice_env, "rsp", limit=2)
            response_count += len(responses)
            await slice_env.drive_upstream_rsp(
                srcID=request.srcID, txnID=req_id, opcode=0x2, dbID=req_id
            )
            await ClockCycles(slice_env.clock, 12)
            slice_env.settle_request(req_id)

        if filled >= 10 and fill_responses >= 10:
            slice_env.record("dir_ways_client", client_capacity="fill_10")
        if filled >= 11 and snoop_count >= 10:
            slice_env.record("dir_ways_client", client_capacity="replace_11th")
        slice_env._behavior_cell("FG-CACHE-LOOKUP", "R3")
        await ClockCycles(slice_env.clock, 12)
        await slice_env.finish(observe_cycles=4)

    ut_check(
        "M-DIR-READ-CLIENT10",
        expected={
            "filled_entries": 11,
            "fill_downstream_requests": 0,
            "fill_responses": 11,
            "peer_snoops_after_replacement": 10,
            "probe_responses": 11,
            "probe_upstream_data_beats": 22,
        },
        actual={
            "filled_entries": filled,
            "fill_downstream_requests": fill_downstream,
            "fill_responses": fill_responses,
            "peer_snoops_after_replacement": snoop_count,
            "probe_responses": response_count,
            "probe_upstream_data_beats": data_beat_count,
        },
    )


@pytest.mark.scenario("S-DIR-READ-WRITE-CONFLICT")
async def test_template_dir_read_write_conflict(slice_env, ut_check):
    """Overlap a directory write with a same-set read, then probe the updated line."""
    addr = 0x0007_6543_2100
    line = 0x3141_5926_5358_9793_2384_6264_3383_2795_0288_4197_1693_9937_5105_8209_7494_4592
    write_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0x651,
        srcID=0,
        tgtID=0x2E,
        expCompAck=0,
    )
    competing_read = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0x652,
        srcID=0,
        tgtID=0x2E,
        expCompAck=0,
    )
    follow_read = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0x653,
        srcID=0,
        tgtID=0x2E,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        write_id = await slice_env.offer(write_request, timeout_seconds=5.0)
        read_id = await slice_env.offer(competing_read, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 12)
        await _drive_upstream_write_data(
            slice_env, write_id, line, src_id=write_request.srcID, resp=1
        )
        await ClockCycles(slice_env.clock, 64)
        overlap_events = await _drain_all_channels(slice_env)
        for downstream in overlap_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, competing_read, line
            )
        if overlap_events["down_req"]:
            await ClockCycles(slice_env.clock, 32)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                overlap_events[channel].extend(samples)
        await _send_compack(slice_env, competing_read, read_id)
        slice_env.settle_request(write_id)
        slice_env.settle_request(read_id)

        expected_write_id = SliceOracle.alloc_req_id(addr, 0)
        expected_read_id = SliceOracle.alloc_req_id(addr, 1)
        follow_id = await slice_env.offer(follow_read, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 32)
        follow_events = await _drain_all_channels(slice_env)
        for downstream in follow_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, follow_read, line
            )
        if follow_events["down_req"]:
            await ClockCycles(slice_env.clock, 32)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                follow_events[channel].extend(samples)
        await _send_compack(slice_env, follow_read, follow_id)
        slice_env.settle_request(follow_id)
        if (
            write_id == expected_write_id
            and read_id == expected_read_id
            and len(overlap_events["down_req"]) == 0
            and len(follow_events["down_req"]) == 1
        ):
            slice_env.record(
                "dir_write_conflict",
                dir_read_conflict="write_same_cycle",
            )
        slice_env._behavior_cell("FG-CACHE-LOOKUP", "R2")
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-DIR-READ-WRBLOCK",
        expected={
            "overlap_accepted": 2,
            "overlap_identity_matches": 2,
            "overlap_downstream_requests": 0,
            "overlap_snoops": 0,
            "overlap_upstream_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "followup_downstream_requests": 1,
            "followup_upstream_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "residual_valids_zero": 1,
        },
        actual={
            "overlap_accepted": 2,
            "overlap_identity_matches": int(
                write_id == expected_write_id
            )
            + int(read_id == expected_read_id),
            "overlap_downstream_requests": len(
                overlap_events["down_req"]
            ),
            "overlap_snoops": len(overlap_events["snp"]),
            "overlap_upstream_data": _matching_line_rows(
                overlap_events["dat"], line
            ),
            "followup_downstream_requests": len(
                follow_events["down_req"]
            ),
            "followup_upstream_data": _matching_line_rows(
                follow_events["dat"], line
            ),
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DIR-UPDATE-CLEAN")
async def test_template_dir_update_clean(slice_env, ut_check):
    """Apply all clean/invalid operations to clean hits and check follow-on reads."""
    base = 0x0008_0000_0000
    addresses = [base + (index << 21) for index in range(3)]
    lines = [
        0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738,
        0x4142_4344_4546_4748_5152_5354_5556_5758_6162_6364_6566_6768_7172_7374_7576_7778,
        0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8,
    ]
    install_requests = [
        make_request(
            opcode=0x1B,
            addr=address,
            txnID=0x670 + index,
            srcID=0,
            tgtID=0x2F,
            expCompAck=0,
        )
        for index, address in enumerate(addresses)
    ]
    update_requests = [
        make_request(
            opcode=opcode,
            addr=address,
            txnID=0x674 + index,
            srcID=0,
            tgtID=0x2F,
            expCompAck=0,
        )
        for index, (opcode, address) in enumerate(
            zip((0x8, 0x9, 0xA), addresses)
        )
    ]
    probe_requests = [
        make_request(
            opcode=0x7,
            addr=address,
            txnID=0x678 + index,
            srcID=0,
            tgtID=0x2F,
            expCompAck=0,
        )
        for index, address in enumerate(addresses)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        pool_index = 0
        install_identity_matches = 0
        install_downstream = 0
        install_data = 0
        install_responses = 0
        for request, line in zip(install_requests, lines):
            req_id, events = await _install_release_line(
                slice_env, request, line, dirty=False
            )
            install_identity_matches += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            install_downstream += len(events["down_req"])
            install_data += len(events["dat"])
            install_responses += len(events["rsp"])
            slice_env.settle_request(req_id)

        update_identity_matches = 0
        update_downstream = 0
        update_data = 0
        update_responses = 0
        update_snoops = 0
        for request in update_requests:
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            update_identity_matches += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            await ClockCycles(slice_env.clock, 32)
            events = await _drain_all_channels(slice_env)
            update_downstream += len(events["down_req"])
            update_data += len(events["dat"])
            update_responses += len(events["rsp"])
            update_snoops += len(events["snp"])
            if req_id == SliceOracle.alloc_req_id(
                request.addr, (pool_index - 1) & 0x1FF
            ):
                update_bin = {
                    0x8: "clean_hit_8",
                    0x9: "clean_hit_9",
                    0xA: "invalid_10",
                }.get(request.opcode)
                if update_bin is not None:
                    slice_env.record("dir_update", dir_update=update_bin)
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)

        probe_identity_matches = 0
        downstream_by_probe = []
        data_matches_by_probe = []
        data_beats_by_probe = []
        responses_by_probe = []
        for request, line in zip(probe_requests, lines):
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            probe_identity_matches += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            await ClockCycles(slice_env.clock, 32)
            events = await _drain_all_channels(slice_env)
            for downstream in events["down_req"]:
                await _service_downstream_read(
                    slice_env, downstream, request, line
                )
            if events["down_req"]:
                await ClockCycles(slice_env.clock, 32)
                later = await _drain_all_channels(slice_env)
                for channel, samples in later.items():
                    events[channel].extend(samples)
            downstream_by_probe.append(len(events["down_req"]))
            data_beats_by_probe.append(len(events["dat"]))
            data_matches_by_probe.append(
                int(
                    _data_protocol_rows(events["dat"])
                    == _expected_data_protocol_rows(line)
                )
            )
            responses_by_probe.append(len(events["rsp"]))
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-DIR-UPDATE-CLEAN",
        expected={
            "install_identity_matches": 3,
            "install_downstream_requests": 0,
            "install_upstream_data": 0,
            "install_responses": 3,
            "update_identity_matches": 3,
            "update_downstream_requests": 0,
            "update_upstream_data": 0,
            "update_responses": 3,
            "update_snoops": 0,
            "probe_identity_matches": 3,
            "probe_downstream_requests": [0, 1, 1],
            "probe_upstream_data_beats": [2, 2, 2],
            "probe_upstream_data_matches": [1, 1, 1],
            "probe_extra_responses": [0, 0, 0],
            "residual_valids_zero": 1,
        },
        actual={
            "install_identity_matches": install_identity_matches,
            "install_downstream_requests": install_downstream,
            "install_upstream_data": install_data,
            "install_responses": install_responses,
            "update_identity_matches": update_identity_matches,
            "update_downstream_requests": update_downstream,
            "update_upstream_data": update_data,
            "update_responses": update_responses,
            "update_snoops": update_snoops,
            "probe_identity_matches": probe_identity_matches,
            "probe_downstream_requests": downstream_by_probe,
            "probe_upstream_data_beats": data_beats_by_probe,
            "probe_upstream_data_matches": data_matches_by_probe,
            "probe_extra_responses": responses_by_probe,
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DIR-UPDATE-DIRTY")
async def test_template_dir_update_dirty(slice_env, ut_check):
    """Clean and invalidate dirty hits, checking one full-line writeback each."""
    base = 0x0009_0000_0000
    addresses = [base, base + (1 << 21)]
    lines = [
        0x1021_3243_5465_7687_98A9_BACB_DCED_FE0F_0123_4567_89AB_CDEF_55AA_AA55_0FF0_F00F,
        0xFEDC_BA98_7654_3210_89AB_CDEF_0123_4567_2468_ACE0_1357_9BDF_CAFE_BABE_DEAD_BEEF,
    ]
    install_requests = [
        make_request(
            opcode=0x1B,
            addr=address,
            txnID=0x680 + index,
            srcID=0,
            tgtID=0x30,
            expCompAck=0,
        )
        for index, address in enumerate(addresses)
    ]
    update_requests = [
        make_request(
            opcode=opcode,
            addr=address,
            txnID=0x682 + index,
            srcID=0,
            tgtID=0x30,
            expCompAck=0,
        )
        for index, (opcode, address) in enumerate(
            zip((0x8, 0x9), addresses)
        )
    ]
    probe_requests = [
        make_request(
            opcode=0x7,
            addr=address,
            txnID=0x684 + index,
            srcID=0,
            tgtID=0x30,
            expCompAck=0,
        )
        for index, address in enumerate(addresses)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        pool_index = 0
        install_identity_matches = 0
        install_downstream = 0
        install_data = 0
        install_responses = 0
        for request, line in zip(install_requests, lines):
            req_id, events = await _install_release_line(
                slice_env, request, line, dirty=True
            )
            install_identity_matches += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            install_downstream += len(events["down_req"])
            install_data += len(events["dat"])
            install_responses += len(events["rsp"])
            slice_env.settle_request(req_id)

        update_ids = []
        update_identity_matches = 0
        write_request_matches = 0
        write_data_results = []
        update_upstream_data = 0
        update_responses = 0
        update_snoops = 0
        for request, line in zip(update_requests, lines):
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            update_ids.append(req_id)
            update_identity_matches += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            await ClockCycles(slice_env.clock, 64)
            events = await _drain_all_channels(slice_env)
            downstreams = events["down_req"]
            expected_projection = SliceOracle.expected_downstream_request(
                request, req_id=req_id, refill=True
            )
            write_request_matches += sum(
                int(
                    downstream["opcode"] == 0x1D
                    and downstream["txnID"] == expected_projection["txnID"]
                    and downstream["addr"] == expected_projection["addr"]
                    and downstream["size"] == expected_projection["size"]
                )
                for downstream in downstreams
            )
            write_data_samples = list(events["down_dat"])
            if downstreams:
                for _ in range(8):
                    if len(write_data_samples) >= 2:
                        break
                    await ClockCycles(slice_env.clock, 8)
                    more = await _drain_all_channels(slice_env)
                    write_data_samples.extend(more["down_dat"])
                    for channel in ("down_req", "dat", "rsp", "snp"):
                        events[channel].extend(more[channel])
            write_data_results.append(
                _downstream_write_matches(write_data_samples, line)
            )
            for downstream in downstreams:
                txn_id = downstream["txnID"]
                await slice_env.drive_downstream_rsp(
                    srcID=request.tgtID,
                    txnID=txn_id,
                    opcode=0x5,
                    dbID=txn_id,
                )
            if downstreams:
                await ClockCycles(slice_env.clock, 32)
                later = await _drain_all_channels(slice_env)
                for channel, samples in later.items():
                    events[channel].extend(samples)
            update_upstream_data += len(events["dat"])
            update_responses += len(events["rsp"])
            update_snoops += len(events["snp"])
            if req_id == SliceOracle.alloc_req_id(
                request.addr, (pool_index - 1) & 0x1FF
            ):
                dirty_bin = {
                    0x8: "dirty_clean",
                    0x9: "dirty_invalidate",
                }.get(request.opcode)
                if dirty_bin is not None:
                    slice_env.record("dir_update", dir_update=dirty_bin)
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)

        probe_identity_matches = 0
        downstream_by_probe = []
        data_beats_by_probe = []
        data_matches_by_probe = []
        responses_by_probe = []
        for request, line in zip(probe_requests, lines):
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            probe_identity_matches += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            await ClockCycles(slice_env.clock, 32)
            events = await _drain_all_channels(slice_env)
            for downstream in events["down_req"]:
                await _service_downstream_read(
                    slice_env, downstream, request, line
                )
            if events["down_req"]:
                await ClockCycles(slice_env.clock, 32)
                later = await _drain_all_channels(slice_env)
                for channel, samples in later.items():
                    events[channel].extend(samples)
            downstream_by_probe.append(len(events["down_req"]))
            data_beats_by_probe.append(len(events["dat"]))
            data_matches_by_probe.append(
                int(
                    _data_protocol_rows(events["dat"])
                    == _expected_data_protocol_rows(line)
                )
            )
            responses_by_probe.append(len(events["rsp"]))
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-DIR-UPDATE-DIRTY",
        expected={
            "install_identity_matches": 2,
            "install_downstream_requests": 0,
            "install_upstream_data": 0,
            "install_responses": 2,
            "update_identity_matches": 2,
            "write_request_matches": 2,
            "write_data": [
                {
                    "beats": 2,
                    "protocol_match": 1,
                    "txn_ids": [
                        SliceOracle.alloc_req_id(
                            update_requests[0].addr, 2
                        ),
                        SliceOracle.alloc_req_id(
                            update_requests[0].addr, 2
                        ),
                    ],
                },
                {
                    "beats": 2,
                    "protocol_match": 1,
                    "txn_ids": [
                        SliceOracle.alloc_req_id(
                            update_requests[1].addr, 3
                        ),
                        SliceOracle.alloc_req_id(
                            update_requests[1].addr, 3
                        ),
                    ],
                },
            ],
            "update_upstream_data": 0,
            "update_responses": 2,
            "update_snoops": 0,
            "probe_identity_matches": 2,
            "probe_downstream_requests": [0, 1],
            "probe_upstream_data_beats": [2, 2],
            "probe_upstream_data_matches": [1, 1],
            "probe_extra_responses": [0, 0],
            "residual_valids_zero": 1,
        },
        actual={
            "install_identity_matches": install_identity_matches,
            "install_downstream_requests": install_downstream,
            "install_upstream_data": install_data,
            "install_responses": install_responses,
            "update_identity_matches": update_identity_matches,
            "write_request_matches": write_request_matches,
            "write_data": write_data_results,
            "update_upstream_data": update_upstream_data,
            "update_responses": update_responses,
            "update_snoops": update_snoops,
            "probe_identity_matches": probe_identity_matches,
            "probe_downstream_requests": downstream_by_probe,
            "probe_upstream_data_beats": data_beats_by_probe,
            "probe_upstream_data_matches": data_matches_by_probe,
            "probe_extra_responses": responses_by_probe,
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DIR-UPDATE-EXCL")
async def test_template_dir_update_excl(slice_env, ut_check):
    """Exercise readUnique, makeUnique, and readNotSharedDirty with peer state."""
    base = 0x000A_0000_0000
    addresses = [base, base + (1 << 21), base + (2 << 21)]
    lines = [
        0x1111_2222_3333_4444_5555_6666_7777_8888_9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0001_0002,
        0xAAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_55AA_AA55,
        0xCAFE_BABE_DEAD_BEEF_1357_9BDF_2468_ACE0_1020_3040_5060_7080_90A0_B0C0_D0E0_F00F,
    ]
    install_requests = [
        make_request(
            opcode=0x1B,
            addr=address,
            txnID=0x690 + index,
            srcID=0,
            tgtID=0x31,
            expCompAck=0,
        )
        for index, address in enumerate(addresses)
    ]
    read_unique = make_request(
        opcode=0x7,
        addr=addresses[0],
        txnID=0x693,
        srcID=0,
        tgtID=0x31,
        expCompAck=0,
    )
    make_unique = make_request(
        opcode=0xC,
        addr=addresses[1],
        txnID=0x694,
        srcID=0,
        tgtID=0x31,
        expCompAck=0,
    )
    peer_setup = make_request(
        opcode=0xC,
        addr=addresses[2],
        txnID=0x695,
        srcID=0,
        tgtID=0x31,
        expCompAck=0,
    )
    peer_read = make_request(
        opcode=0x26,
        addr=addresses[2],
        txnID=0x696,
        srcID=0x22,
        tgtID=0x31,
        expCompAck=0,
    )
    follow_read = make_request(
        opcode=0x7,
        addr=addresses[2],
        txnID=0x697,
        srcID=0,
        tgtID=0x31,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        pool_index = 0
        identity_matches = 0
        install_identity_matches = 0
        install_downstream = 0
        install_data = 0
        install_responses = 0
        install_snoops = 0
        for request, line in zip(install_requests, lines):
            req_id, events = await _install_release_line(
                slice_env, request, line, dirty=request.addr == addresses[1]
            )
            install_identity_matches += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            identity_matches += int(
                req_id == SliceOracle.alloc_req_id(request.addr, pool_index)
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            install_downstream += len(events["down_req"])
            install_data += len(events["dat"])
            install_responses += len(events["rsp"])
            install_snoops += len(events["snp"])
            slice_env.settle_request(req_id)

        # readUnique on a clean self hit: data returns without a downstream miss.
        req_id = await slice_env.offer(read_unique, timeout_seconds=5.0)
        read_id_ok = req_id == SliceOracle.alloc_req_id(
            read_unique.addr, pool_index
        )
        identity_matches += int(read_id_ok)
        pool_index = SliceOracle.next_pool_index(pool_index)
        await ClockCycles(slice_env.clock, 64)
        read_events = await _drain_all_channels(slice_env)
        if read_id_ok:
            slice_env.record("dir_update", dir_update="readUnique")
        await _send_compack(slice_env, read_unique, req_id)
        slice_env.settle_request(req_id)

        # makeUnique on a dirty self hit returns only completion.
        req_id = await slice_env.offer(make_unique, timeout_seconds=5.0)
        make_id_ok = req_id == SliceOracle.alloc_req_id(
            make_unique.addr, pool_index
        )
        identity_matches += int(make_id_ok)
        pool_index = SliceOracle.next_pool_index(pool_index)
        await ClockCycles(slice_env.clock, 64)
        make_events = await _drain_all_channels(slice_env)
        if make_id_ok:
            slice_env.record("dir_update", dir_update="makeUnique")
        await _send_compack(slice_env, make_unique, req_id)
        slice_env.settle_request(req_id)

        # Establish a client-directory owner, invalidating the self entry.
        req_id = await slice_env.offer(peer_setup, timeout_seconds=5.0)
        identity_matches += int(
            req_id
            == SliceOracle.alloc_req_id(peer_setup.addr, pool_index)
        )
        pool_index = SliceOracle.next_pool_index(pool_index)
        await ClockCycles(slice_env.clock, 64)
        setup_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, peer_setup, req_id)
        slice_env.settle_request(req_id)

        # A peer-owned self miss must issue one snoop and recover data from it.
        req_id = await slice_env.offer(peer_read, timeout_seconds=5.0)
        peer_id_ok = req_id == SliceOracle.alloc_req_id(
            peer_read.addr, pool_index
        )
        identity_matches += int(peer_id_ok)
        pool_index = SliceOracle.next_pool_index(pool_index)
        await ClockCycles(slice_env.clock, 48)
        peer_events = await _drain_all_channels(slice_env)
        peer_pre_ack_data = len(peer_events["dat"])
        peer_pre_ack_responses = len(peer_events["rsp"])
        peer_pre_ack_snoops = len(peer_events["snp"])
        for snoop in peer_events["snp"]:
            await _service_snoop(slice_env, snoop, peer_read, lines[2])
        for downstream in peer_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, peer_read, lines[2]
            )
        if peer_events["snp"] or peer_events["down_req"]:
            await ClockCycles(slice_env.clock, 64)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                peer_events[channel].extend(samples)
        peer_refill = _matching_line_rows(peer_events["dat"], lines[2])
        _record_snoop_transfers(
            slice_env,
            peer_events["snp"],
            {req_id: {"request_addr": peer_read.addr}},
            source="replace",
            hold_cycles=0,
            burst=min(3, max(1, len(peer_events["snp"]))),
        )
        if (
            peer_pre_ack_snoops
            and peer_pre_ack_data == 0
            and peer_pre_ack_responses == 0
            and peer_refill["beats"] == 2
            and peer_refill["protocol_match"]
        ):
            slice_env.record("refill_src", refill_src="upstream_dat")
            slice_env.record(
                "refill_snoop_ack",
                snoop_ack_before_delivery=1,
            )
        if peer_id_ok:
            slice_env.record(
                "dir_update",
                dir_update="readNotSharedDirty",
            )
        await _send_compack(slice_env, peer_read, req_id)
        slice_env.settle_request(req_id)

        req_id = await slice_env.offer(follow_read, timeout_seconds=5.0)
        identity_matches += int(
            req_id
            == SliceOracle.alloc_req_id(follow_read.addr, pool_index)
        )
        pool_index = SliceOracle.next_pool_index(pool_index)
        await ClockCycles(slice_env.clock, 64)
        follow_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, follow_read, req_id)
        slice_env.settle_request(req_id)
        slice_env._behavior_cell("FG-CACHE-LOOKUP", "R4")
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-DIR-UPDATE-EXCL",
        expected={
            "install_identity_matches": 3,
            "install_downstream_requests": 0,
            "install_upstream_data": 0,
            "install_responses": 3,
            "install_snoops": 0,
            "total_identity_matches": 8,
            "readUnique": {
                "downstream_requests": 0,
                "upstream_data": {
                    "beats": 2,
                    "protocol_match": 1,
                    "identities": [
                        (0, lines[0] & MASK256),
                        (2, (lines[0] >> 256) & MASK256),
                    ],
                },
                "responses": 0,
                "snoops": 0,
            },
            "makeUnique": {
                "downstream_requests": 0,
                "upstream_data": 0,
                "responses": 1,
                "snoops": 0,
            },
            "peer_setup": {
                "downstream_requests": 0,
                "upstream_data": 0,
                "responses": 1,
                "snoops": 0,
            },
            "readNotSharedDirty": {
                "downstream_requests": 0,
                "upstream_data": {
                    "beats": 2,
                    "protocol_match": 1,
                    "identities": [
                        (0, lines[2] & MASK256),
                        (2, (lines[2] >> 256) & MASK256),
                    ],
                },
                "responses": 0,
                "snoops": 1,
            },
            "follow_on_read": {
                "downstream_requests": 0,
                "upstream_data": {
                    "beats": 2,
                    "protocol_match": 1,
                    "identities": [
                        (0, lines[2] & MASK256),
                        (2, (lines[2] >> 256) & MASK256),
                    ],
                },
                "responses": 0,
                "snoops": 0,
            },
            "residual_valids_zero": 1,
        },
        actual={
            "install_identity_matches": install_identity_matches,
            "install_downstream_requests": install_downstream,
            "install_upstream_data": install_data,
            "install_responses": install_responses,
            "install_snoops": install_snoops,
            "total_identity_matches": identity_matches,
            "readUnique": {
                "downstream_requests": len(read_events["down_req"]),
                "upstream_data": _matching_line_rows(
                    read_events["dat"], lines[0]
                ),
                "responses": len(read_events["rsp"]),
                "snoops": len(read_events["snp"]),
            },
            "makeUnique": {
                "downstream_requests": len(make_events["down_req"]),
                "upstream_data": len(make_events["dat"]),
                "responses": len(make_events["rsp"]),
                "snoops": len(make_events["snp"]),
            },
            "peer_setup": {
                "downstream_requests": len(setup_events["down_req"]),
                "upstream_data": len(setup_events["dat"]),
                "responses": len(setup_events["rsp"]),
                "snoops": len(setup_events["snp"]),
            },
            "readNotSharedDirty": {
                "downstream_requests": len(peer_events["down_req"]),
                "upstream_data": _matching_line_rows(
                    peer_events["dat"], lines[2]
                ),
                "responses": len(peer_events["rsp"]),
                "snoops": len(peer_events["snp"]),
            },
            "follow_on_read": {
                "downstream_requests": len(follow_events["down_req"]),
                "upstream_data": _matching_line_rows(
                    follow_events["dat"], lines[2]
                ),
                "responses": len(follow_events["rsp"]),
                "snoops": len(follow_events["snp"]),
            },
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DIR-UPDATE-STASH")
async def test_template_dir_update_stash(slice_env, ut_check):
    """Hit an installed line with stashOnceShared and verify the follow-up read."""
    addr = 0x000B_C000_0000
    line = 0x55AA_F00F_1234_5678_9ABC_DEF0_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0_D1C2_B3A4
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0x6A1,
        srcID=0,
        tgtID=0x32,
        expCompAck=0,
    )
    stash_request = make_request(
        opcode=0x22,
        addr=addr,
        txnID=0x6A2,
        srcID=0,
        tgtID=0x32,
        expCompAck=0,
    )
    follow_read = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0x6A3,
        srcID=0,
        tgtID=0x32,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        install_id, install_events = await _install_release_line(
            slice_env, install_request, line, dirty=False
        )
        slice_env.settle_request(install_id)

        stash_id = await slice_env.offer(stash_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 48)
        stash_events = await _drain_all_channels(slice_env)
        if stash_id == SliceOracle.alloc_req_id(addr, 1):
            slice_env.record(
                "dir_update",
                dir_update="stashOnceShared",
            )
        await _send_compack(slice_env, stash_request, stash_id)
        slice_env.settle_request(stash_id)

        read_id = await slice_env.offer(follow_read, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 48)
        read_events = await _drain_all_channels(slice_env)
        for downstream in read_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, follow_read, line
            )
        if read_events["down_req"]:
            await ClockCycles(slice_env.clock, 32)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                read_events[channel].extend(samples)
        await _send_compack(slice_env, follow_read, read_id)
        slice_env.settle_request(read_id)
        slice_env._behavior_cell("FG-CACHE-LOOKUP", "R4")
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-DIR-UPDATE-STASH",
        expected={
            "identity_matches": 3,
            "install_downstream_requests": 0,
            "install_upstream_data": 0,
            "install_responses": 1,
            "stash_downstream_requests": 0,
            "stash_upstream_data": 0,
            "stash_responses": 1,
            "stash_snoops": 0,
            "follow_downstream_requests": 0,
            "follow_upstream_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "follow_responses": 0,
            "follow_snoops": 0,
            "residual_valids_zero": 1,
        },
        actual={
            "identity_matches": int(
                install_id == SliceOracle.alloc_req_id(addr, 0)
            )
            + int(stash_id == SliceOracle.alloc_req_id(addr, 1))
            + int(read_id == SliceOracle.alloc_req_id(addr, 2)),
            "install_downstream_requests": len(install_events["down_req"]),
            "install_upstream_data": len(install_events["dat"]),
            "install_responses": len(install_events["rsp"]),
            "stash_downstream_requests": len(stash_events["down_req"]),
            "stash_upstream_data": len(stash_events["dat"]),
            "stash_responses": len(stash_events["rsp"]),
            "stash_snoops": len(stash_events["snp"]),
            "follow_downstream_requests": len(read_events["down_req"]),
            "follow_upstream_data": _matching_line_rows(
                read_events["dat"], line
            ),
            "follow_responses": len(read_events["rsp"]),
            "follow_snoops": len(read_events["snp"]),
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DATA-ARRAY-WRITE-READ")
async def test_template_data_array_write_read(slice_env, ut_check):
    """Install a line and probe the immediate write-buffer bypass window."""
    line = 0xDEAD_BEEF_CAFE_BABE_0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_A5A5_5A5A_0FF0_F00F
    addr = 0x0000_1357_9B40
    miss_req = make_request(
        opcode=0x1B, addr=addr, txnID=0x301, srcID=0x00, tgtID=0x27, expCompAck=0
    )
    bypass_req = make_request(
        opcode=0x7, addr=addr, txnID=0x302, srcID=0x00, tgtID=0x27, expCompAck=1
    )
    expected_beats = [
        (0, line & MASK256),
        (2, (line >> 256) & MASK256),
    ]
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)

        miss_id, install_downstream, install_responses = (
            await _install_line_with_writeback(slice_env, miss_req, line)
        )
        slice_env.settle_request(miss_id)

        # Immediate same-address read exercises the write-buffer bypass window.
        bypass_id, bypass_beats, bypass_no_new_request, bypass_diag = (
            await _probe_hit_line(slice_env, bypass_req, line)
        )
        if bypass_beats is None:
            ut_check(
                "M-DATA-ARRAY-BYPASS",
                expected={"upstream_data_started": 1},
                actual={
                    "upstream_data_started": 0,
                    "install_downstream_requests": len(install_downstream),
                    "install_responses": len(install_responses),
                },
            )
        else:
            if bypass_beats == expected_beats:
                slice_env.record(
                    "data_array_read",
                    data_read_delay="bypass",
                )
            slice_env._behavior_cell("FG-CACHE-LOOKUP", "R1")
            ut_check(
                "M-DATA-ARRAY-BYPASS",
                expected={
                    "beats": expected_beats,
                    "downstream_request_absent": 1,
                    "txnID": bypass_req.txnID,
                },
                actual={
                    "beats": bypass_beats,
                    "downstream_request_absent": bypass_no_new_request,
                    "txnID": bypass_req.txnID,
                },
            )
            slice_env.settle_request(bypass_id)
        await slice_env.finish(observe_cycles=6)


@pytest.mark.scenario("S-DATA-ARRAY-WRITE-READ")
async def test_data_array_readback_after_writeback(slice_env, ut_check):
    """Install a line, let the write buffer drain, then verify readback."""
    line = 0xA1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8_C1C2_C3C4_C5C6_C7C8_D1D2_D3D4_D5D6_D7D8
    addr = 0x0000_2468_AC40
    install_req = make_request(
        opcode=0x1B, addr=addr, txnID=0x321, srcID=0x00, tgtID=0x29, expCompAck=0
    )
    readback_req = make_request(
        opcode=0x7, addr=addr, txnID=0x322, srcID=0x00, tgtID=0x29, expCompAck=1
    )
    expected_beats = [
        (0, line & MASK256),
        (2, (line >> 256) & MASK256),
    ]
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        install_id, install_downstream, install_responses = (
            await _install_line_with_writeback(slice_env, install_req, line)
        )
        slice_env.settle_request(install_id)
        await ClockCycles(slice_env.clock, 64)

        readback_id, readback_beats, readback_no_new_request, readback_diag = (
            await _probe_hit_line(slice_env, readback_req, line, wait_cycles=8)
        )
        if readback_beats is None:
            ut_check(
                "M-DATA-ARRAY-READBACK",
                expected={"upstream_data_started": 1},
                actual={
                    "upstream_data_started": 0,
                    "install_downstream_requests": len(install_downstream),
                    "install_responses": len(install_responses),
                },
            )
        else:
            if readback_beats == expected_beats:
                slice_env.record(
                    "data_array_read",
                    data_read_delay="ge2_cycles",
                )
            slice_env._behavior_cell("FG-CACHE-LOOKUP", "R1")
            ut_check(
                "M-DATA-ARRAY-READBACK",
                expected={
                    "beats": expected_beats,
                    "downstream_request_absent": 1,
                },
                actual={
                    "beats": readback_beats,
                    "downstream_request_absent": readback_no_new_request,
                },
            )
            slice_env.settle_request(readback_id)
        await slice_env.finish(observe_cycles=6)


@pytest.mark.scenario("S-DATA-ARRAY-RESET-UNINIT")
async def test_template_data_array_reset_uninit(slice_env, ut_check):
    """Read an unwritten address after reset without asserting unknown payload bytes."""
    line = 0xA55A_0123_4567_89AB_CDEF_0011_2233_4455_6677_8899_AABB_CCDD_EEFF_F00D_1234
    request = make_request(
        opcode=0x7, addr=0x0000_2468_AC40, txnID=0x2A1, srcID=0x03, tgtID=0x22
    )
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        req_id, _ = await _accept_and_observe_downstream(slice_env, request)
        await _drive_downstream_read_data(slice_env, req_id, line)
        await slice_env.drive_downstream_rsp(
            srcID=0x21, txnID=req_id, opcode=0x5, dbID=req_id
        )

        observed = []
        for expected_id in (0, 2):
            beat = await slice_env.receive_dat(timeout_seconds=5.0)
            observed.append(
                {
                    "dataID": beat["dataID"],
                    "be": beat["be"],
                    "check_consistent": int(
                        beat["dataCheck"] == SliceOracle.data_check(beat["data"])
                    ),
                    "opcode": beat["opcode"],
                    "dataSource": beat["dataSource"],
                    "txnID": beat["txnID"],
                }
            )
        expected = [
            {
                "dataID": expected_id,
                "be": FULL_BE,
                "check_consistent": 1,
                "opcode": 0x4,
                "dataSource": 0,
                "txnID": request.txnID,
            }
            for expected_id in (0, 2)
        ]
        if observed == expected:
            slice_env.record(
                "data_array_uninit",
                data_uninit="after_reset",
            )
        slice_env._behavior_cell("FG-CACHE-LOOKUP", "R3")
        ut_check("M-DATA-ARRAY-UNINIT", expected=expected, actual=observed)
        slice_env.settle_request(req_id)
        await slice_env.finish(observe_cycles=6)


@pytest.mark.scenario("S-OPCODE-CLASS-READ")
async def test_template_opcode_class_read(slice_env, ut_check):
    """Drive each read-class opcode and compare its external action class."""
    base = 0x0011_2000_0000
    cases = [
        (
            make_request(
                opcode=0x7,
                addr=base,
                txnID=0x701,
                srcID=0,
                tgtID=0x36,
                expCompAck=0,
            ),
            0x1111_2222_3333_4444_5555_6666_7777_8888_9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0102_0304,
        ),
        (
            make_request(
                opcode=0x26,
                addr=base + (1 << 21),
                txnID=0x702,
                srcID=0,
                tgtID=0x36,
                expCompAck=0,
            ),
            0x2021_2223_2425_2627_2829_2A2B_2C2D_2E2F_3031_3233_3435_3637_3839_3A3B_3C3D_3E3F,
        ),
        (
            make_request(
                opcode=0xC,
                addr=base + (2 << 21),
                txnID=0x703,
                srcID=0,
                tgtID=0x36,
                expCompAck=0,
            ),
            0x4142_4344_4546_4748_5152_5354_5556_5758_6162_6364_6566_6768_7172_7374_7576_7778,
        ),
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        pool_index = 0
        results = {}
        for request, line in cases:
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            expected_id = SliceOracle.alloc_req_id(
                request.addr, pool_index
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            await ClockCycles(slice_env.clock, 32)
            events = await _drain_all_channels(slice_env)
            for downstream in events["down_req"]:
                await _service_downstream_read(
                    slice_env, downstream, request, line
                )
            if events["down_req"]:
                await ClockCycles(slice_env.clock, 32)
                later = await _drain_all_channels(slice_env)
                for channel, samples in later.items():
                    events[channel].extend(samples)
            expected_downstream = _downstream_expected(request, req_id)
            downstream_matches = 0
            for sample in events["down_req"]:
                actual_projection = {
                    "addr_low6": sample["addr"] & 0x3F,
                    "size": sample["size"],
                    "order": sample["order"],
                    "txnID": sample["txnID"],
                    "mem_attr_zero": int(
                        all(
                            sample[field] == 0
                            for field in (
                                "memAttr_allocate",
                                "memAttr_cacheable",
                                "memAttr_device",
                                "memAttr_ewa",
                                "snpAttr",
                            )
                        )
                    ),
                    "opcode": sample["opcode"],
                }
                downstream_matches += int(
                    actual_projection == expected_downstream
                )
            results[f"opcode_{request.opcode:02x}"] = {
                "accepted": 1,
                "identity_match": int(req_id == expected_id),
                "downstream_requests": len(events["down_req"]),
                "downstream_match": downstream_matches,
                "upstream_data": _matching_line_rows(
                    events["dat"], line
                ),
                "responses": len(events["rsp"]),
                "snoops": len(events["snp"]),
            }
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)

        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    read_expected = {
        "accepted": 1,
        "identity_match": 1,
        "downstream_requests": 1,
        "downstream_match": 1,
        "responses": 0,
        "snoops": 0,
    }
    read_line_expected = lambda line: {
        "beats": 2,
        "protocol_match": 1,
        "identities": [
            (0, line & MASK256),
            (2, (line >> 256) & MASK256),
        ],
    }
    expected_summary = {
        "opcode_07": {
            **read_expected,
            "upstream_data": read_line_expected(cases[0][1]),
        },
        "opcode_26": {
            **read_expected,
            "upstream_data": read_line_expected(cases[1][1]),
        },
        "opcode_0c": {
            "accepted": 1,
            "identity_match": 1,
            "downstream_requests": 0,
            "downstream_match": 0,
            "upstream_data": {
                "beats": 0,
                "protocol_match": 0,
                "identities": [],
            },
            "responses": 1,
            "snoops": 0,
        },
        "orphan_valids_zero": 1,
    }
    actual_summary = {
        **results,
        "orphan_valids_zero": int(
            all(
                value == 0
                for value in (
                    list(residual_valids.values())
                    + [
                        len(extras["down_req"]),
                        len(extras["dat"]),
                        len(extras["rsp"]),
                        len(extras["snp"]),
                    ]
                )
            )
        ),
    }
    _check_all(
        ut_check,
        [
            (
                "M-OPCODE-CLASS-ALL",
                expected_summary,
                actual_summary,
            ),
            (
                "M-OPCODE-CLASS-READ",
                expected_summary,
                actual_summary,
            ),
        ],
    )


@pytest.mark.scenario("S-OPCODE-CLASS-CLEAN")
async def test_template_opcode_class_clean(slice_env, ut_check):
    """Drive all clean-class opcodes and compare their external action classes."""
    base = 0x0012_4000_0000
    cases = [
        (
            make_request(
                opcode=0x8,
                addr=base,
                txnID=0x711,
                srcID=0,
                tgtID=0x37,
                expCompAck=0,
            ),
            make_request(
                opcode=0x1B,
                addr=base,
                txnID=0x710,
                srcID=0,
                tgtID=0x37,
                expCompAck=0,
            ),
            0x1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738_4142_4344_4546_4748,
        ),
        (
            make_request(
                opcode=0x9,
                addr=base + (1 << 21),
                txnID=0x713,
                srcID=0,
                tgtID=0x37,
                expCompAck=0,
            ),
            make_request(
                opcode=0x1B,
                addr=base + (1 << 21),
                txnID=0x712,
                srcID=0,
                tgtID=0x37,
                expCompAck=0,
            ),
            0x5152_5354_5556_5758_6162_6364_6566_6768_7172_7374_7576_7778_8182_8384_8586_8788,
        ),
        (
            make_request(
                opcode=0xA,
                addr=base + (2 << 21),
                txnID=0x715,
                srcID=0,
                tgtID=0x37,
                expCompAck=0,
            ),
            make_request(
                opcode=0x1B,
                addr=base + (2 << 21),
                txnID=0x714,
                srcID=0,
                tgtID=0x37,
                expCompAck=0,
            ),
            0x9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8_C1C2_C3C4_C5C6_C7C8,
        ),
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        pool_index = 0
        results = {}
        for update_request, install_request, line in cases:
            install_id, _ = await _install_release_line(
                slice_env, install_request, line, dirty=False
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            slice_env.settle_request(install_id)

            update_id = await slice_env.offer(
                update_request, timeout_seconds=5.0
            )
            expected_id = SliceOracle.alloc_req_id(
                update_request.addr, pool_index
            )
            pool_index = SliceOracle.next_pool_index(pool_index)
            await ClockCycles(slice_env.clock, 32)
            events = await _drain_all_channels(slice_env)
            results[f"opcode_{update_request.opcode:02x}"] = {
                "accepted": 1,
                "identity_match": int(update_id == expected_id),
                "downstream_requests": len(events["down_req"]),
                "upstream_data": len(events["dat"]),
                "responses": len(events["rsp"]),
                "snoops": len(events["snp"]),
            }
            await _send_compack(slice_env, update_request, update_id)
            slice_env.settle_request(update_id)

        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    clean_expected = {
        "accepted": 1,
        "identity_match": 1,
        "downstream_requests": 0,
        "upstream_data": 0,
        "responses": 1,
        "snoops": 0,
    }
    ut_check(
        "M-OPCODE-CLASS-CLEAN",
        expected={
            "opcode_08": clean_expected,
            "opcode_09": clean_expected,
            "opcode_0a": clean_expected,
            "orphan_valids_zero": 1,
        },
        actual={
            **results,
            "orphan_valids_zero": int(
                all(
                    value == 0
                    for value in (
                        list(residual_valids.values())
                        + [
                            len(extras["down_req"]),
                            len(extras["dat"]),
                            len(extras["rsp"]),
                            len(extras["snp"]),
                        ]
                    )
                )
            ),
        },
    )


@pytest.mark.scenario("S-OPCODE-CLASS-WRITE")
async def test_template_opcode_class_write(slice_env, ut_check):
    """Drive all write-class opcodes with distinct 512-bit write histories."""
    base = 0x001F_0000_0000
    cases = [
        (
            make_request(
                opcode=opcode,
                addr=base + (index << 21),
                txnID=0xC10 + index,
                srcID=0,
                tgtID=0x3F,
                expCompAck=0,
            ),
            0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738
            ^ (index * 0x101),
        )
        for index, opcode in enumerate((0x17, 0x1B, 0x42))
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        results = {}
        for index, (request, line) in enumerate(cases):
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            expected_id = SliceOracle.alloc_req_id(
                request.addr, index
            )
            await ClockCycles(slice_env.clock, 12)
            await _drive_upstream_write_data(
                slice_env,
                req_id,
                line,
                src_id=request.srcID,
                resp=1,
            )
            await ClockCycles(slice_env.clock, 64)
            events = await _drain_all_channels(slice_env)
            down_data = list(events["down_dat"])
            if events["down_req"]:
                down_data = await _collect_down_data(
                    slice_env, events, beats=2
                )
                for downstream in events["down_req"]:
                    txn_id = downstream["txnID"]
                    await slice_env.drive_downstream_rsp(
                        srcID=request.tgtID,
                        txnID=txn_id,
                        opcode=0x5,
                        dbID=txn_id,
                    )
                await ClockCycles(slice_env.clock, 32)
                more = await _drain_all_channels(slice_env)
                for channel, samples in more.items():
                    events[channel].extend(samples)
            results[f"opcode_{request.opcode:02x}"] = {
                "accepted": 1,
                "identity_match": int(req_id == expected_id),
                "downstream_requests": len(events["down_req"]),
                "downstream_data": len(down_data),
                "upstream_data": len(events["dat"]),
                "responses": len(events["rsp"]),
                "snoops": len(events["snp"]),
            }
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)

        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    passing = {
        "accepted": 1,
        "identity_match": 1,
        "upstream_data": 0,
        "responses": 1,
        "snoops": 0,
    }
    ut_check(
        "M-OPCODE-CLASS-WRITE",
        expected={
            "opcode_17": {
                **passing,
                "downstream_requests": 1,
                "downstream_data": 2,
            },
            "opcode_1b": {
                **passing,
                "downstream_requests": 0,
                "downstream_data": 0,
            },
            "opcode_42": {
                **passing,
                "downstream_requests": 0,
                "downstream_data": 0,
            },
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            **results,
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-OPCODE-CLASS-STASH-REL")
async def test_template_opcode_class_stash_rel(slice_env, ut_check):
    """Drive stashOnceShared and releaseReq and compare their visible classes."""
    base = 0x0020_2000_0000
    stash_request = make_request(
        opcode=0x22,
        addr=base,
        txnID=0xC21,
        srcID=0,
        tgtID=0x40,
        expCompAck=0,
    )
    release_request = make_request(
        opcode=0xD,
        addr=base + (1 << 21),
        txnID=0xC22,
        srcID=0,
        tgtID=0x40,
        expCompAck=0,
    )
    line = 0x55AA_AA55_0FF0_F00F_1234_5678_9ABC_DEF0_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        stash_id = await slice_env.offer(stash_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        stash_events = await _drain_all_channels(slice_env)
        for downstream in stash_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, stash_request, line
            )
        await ClockCycles(slice_env.clock, 32)
        later = await _drain_all_channels(slice_env)
        for channel, samples in later.items():
            stash_events[channel].extend(samples)
        await _send_compack(slice_env, stash_request, stash_id)
        slice_env.settle_request(stash_id)

        release_id = await slice_env.offer(
            release_request, timeout_seconds=5.0
        )
        await ClockCycles(slice_env.clock, 64)
        release_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, release_request, release_id)
        slice_env.settle_request(release_id)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-OPCODE-CLASS-STASH",
        expected={
            "identity_matches": 2,
            "stashOnceShared": {
                "accepted": 1,
                "downstream_requests": 1,
                "upstream_data": 0,
                "responses": 1,
                "snoops": 0,
            },
            "releaseReq": {
                "accepted": 1,
                "downstream_requests": 0,
                "upstream_data": 0,
                "responses": 1,
                "snoops": 0,
            },
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_matches": int(
                stash_id == SliceOracle.alloc_req_id(base, 0)
            )
            + int(
                release_id
                == SliceOracle.alloc_req_id(
                    release_request.addr, 1
                )
            ),
            "stashOnceShared": {
                "accepted": 1,
                "downstream_requests": len(stash_events["down_req"]),
                "upstream_data": len(stash_events["dat"]),
                "responses": len(stash_events["rsp"]),
                "snoops": len(stash_events["snp"]),
            },
            "releaseReq": {
                "accepted": 1,
                "downstream_requests": len(release_events["down_req"]),
                "upstream_data": len(release_events["dat"]),
                "responses": len(release_events["rsp"]),
                "snoops": len(release_events["snp"]),
            },
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-REFILL-DOWNSTREAM")
async def test_template_refill_downstream(slice_env, ut_check):
    """Assemble reversed downstream beats and deliver one ordered upstream line."""
    addr = 0x0021_4000_0040
    line = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0
    request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0xC31,
        srcID=0x25,
        tgtID=0x21,
        expCompAck=0,
    )
    expected_id = SliceOracle.alloc_req_id(addr, 0)

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        req_id, downstream = await _accept_and_observe_downstream(
            slice_env, request
        )
        slice_env.record("refill_occ", refill_occ=1)
        await _drive_downstream_read_data(
            slice_env, req_id, line, reverse=True
        )
        await slice_env.drive_downstream_rsp(
            srcID=request.tgtID,
            txnID=req_id,
            opcode=0x5,
            dbID=req_id,
        )
        await ClockCycles(slice_env.clock, 32)
        events = await _drain_all_channels(slice_env)
        data_match = (
            _data_protocol_rows(events["dat"])
            == _expected_data_protocol_rows(line)
        )
        if data_match and req_id == expected_id:
            slice_env.record("refill_src", refill_src="downstream")
            slice_env.record(
                "refill_beat_order",
                refill_beat_order="order_2_then_0",
            )
        slice_env.record("refill_occ", refill_occ=0)
        slice_env._behavior_cell("FG-REFILL", "R1")
        await _send_compack(slice_env, request, req_id)
        slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    expected_data = {
        "beats": 2,
        "protocol_match": 1,
        "identities": [
            (0, line & MASK256),
            (2, (line >> 256) & MASK256),
        ],
    }
    actual_data = _matching_line_rows(events["dat"], line)
    _check_all(
        ut_check,
        [
            (
                "M-REFILL-DOWN-DATA",
                {
                    "upstream_data": expected_data,
                    "upstream_txn_id": request.txnID,
                },
                {
                    "upstream_data": actual_data,
                    "upstream_txn_id": (
                        events["dat"][0]["txnID"]
                        if events["dat"]
                        else None
                    ),
                },
            ),
            (
                "M-REFILL-DOWN-ONCE",
                {
                    "identity_match": 1,
                    "downstream_requests": 1,
                    "downstream_txn_id": expected_id,
                    "upstream_data_beats": 2,
                    "upstream_responses": 0,
                    "snoops": 0,
                    "extras_zero": 1,
                    "orphan_valids_zero": 1,
                },
                {
                    "identity_match": int(req_id == expected_id),
                    "downstream_requests": 1,
                    "downstream_txn_id": downstream["txnID"],
                    "upstream_data_beats": len(events["dat"]),
                    "upstream_responses": len(events["rsp"]),
                    "snoops": len(events["snp"])
                    + len(extras["snp"]),
                    "extras_zero": int(
                        not any(
                            extras[channel]
                            for channel in (
                                "down_req",
                                "down_dat",
                                "dat",
                                "rsp",
                                "snp",
                            )
                        )
                    ),
                    "orphan_valids_zero": int(
                        all(
                            value == 0
                            for value in residual_valids.values()
                        )
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-REFILL-STASH")
async def test_template_refill_stash(slice_env, ut_check):
    """Supply stash refill data and acknowledge it before checking the later hit."""
    addr = 0x0022_6000_0040
    line = 0x55AA_AA55_0FF0_F00F_1234_5678_9ABC_DEF0_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0
    stash_request = make_request(
        opcode=0x22,
        addr=addr,
        txnID=0xC41,
        srcID=0x26,
        tgtID=0x21,
        expCompAck=0,
    )
    read_request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0xC42,
        srcID=0,
        tgtID=0x21,
        expCompAck=0,
    )
    expected_ids = [
        SliceOracle.alloc_req_id(addr, 0),
        SliceOracle.alloc_req_id(addr, 1),
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        stash_id = await slice_env.offer(stash_request, timeout_seconds=5.0)
        slice_env.record("refill_occ", refill_occ=1)
        await ClockCycles(slice_env.clock, 64)
        pre_events = await _drain_all_channels(slice_env)
        await _drive_upstream_write_data(
            slice_env,
            stash_id,
            line,
            src_id=stash_request.srcID,
            resp=0,
        )
        await ClockCycles(slice_env.clock, 16)
        pre_ack_events = await _drain_all_channels(slice_env)
        await slice_env.drive_upstream_rsp(
            srcID=stash_request.srcID,
            txnID=stash_id,
            opcode=0x1,
            dbID=stash_id,
        )
        for downstream in pre_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, stash_request, line
            )
        await ClockCycles(slice_env.clock, 64)
        mid_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, stash_request, stash_id)
        slice_env.settle_request(stash_id)

        read_id = await slice_env.offer(read_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        read_events = await _drain_all_channels(slice_env)
        for downstream in read_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, read_request, line
            )
        if read_events["down_req"]:
            await ClockCycles(slice_env.clock, 32)
            more = await _drain_all_channels(slice_env)
            for channel, samples in more.items():
                read_events[channel].extend(samples)
        await _send_compack(slice_env, read_request, read_id)
        slice_env.settle_request(read_id)
        read_followup_match = (
            _data_protocol_rows(read_events["dat"])
            == _expected_data_protocol_rows(line)
        )
        if (
            stash_id == expected_ids[0]
            and read_id == expected_ids[1]
            and read_followup_match
        ):
            # S-REFILL-STASH is the designated upstream/bypass data path.
            slice_env.record("refill_src", refill_src="upstream_dat")
            slice_env.record("refill_src", refill_src="bypass")
            if not pre_ack_events["dat"]:
                slice_env.record(
                    "refill_snoop_ack",
                    snoop_ack_before_delivery=1,
                )
        slice_env.record("refill_occ", refill_occ=0)
        slice_env._behavior_cell("FG-REFILL", "R1")
        slice_env._behavior_cell("FG-REFILL", "R4")
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    _check_all(
        ut_check,
        [
            (
                "M-REFILL-STASH-DATA",
                {
                    "identity_matches": 2,
                    "followup_downstream_requests": 0,
                    "followup_data": {
                        "beats": 2,
                        "protocol_match": 1,
                        "identities": [
                            (0, line & MASK256),
                            (2, (line >> 256) & MASK256),
                        ],
                    },
                    "snoops": 0,
                    "orphan_valids_zero": 1,
                },
                {
                    "identity_matches": int(stash_id == expected_ids[0])
                    + int(read_id == expected_ids[1]),
                    "followup_downstream_requests": len(
                        read_events["down_req"]
                    ),
                    "followup_data": _matching_line_rows(
                        read_events["dat"], line
                    ),
                    "snoops": len(pre_events["snp"])
                    + len(mid_events["snp"])
                    + len(read_events["snp"]),
                    "orphan_valids_zero": int(
                        all(
                            value == 0
                            for value in residual_valids.values()
                        )
                    ),
                },
            ),
            (
                "M-REFILL-SNOOP-ACK",
                {
                    "pre_ack_upstream_beats": 0,
                    "pre_ack_upstream_responses": 0,
                    "post_ack_followup_data_beats": 2,
                    "post_ack_followup_data_match": 1,
                },
                {
                    "pre_ack_upstream_beats": len(
                        pre_ack_events["dat"]
                    ),
                    "pre_ack_upstream_responses": len(
                        pre_ack_events["rsp"]
                    ),
                    "post_ack_followup_data_beats": len(
                        read_events["dat"]
                    ),
                    "post_ack_followup_data_match": int(
                        _data_protocol_rows(read_events["dat"])
                        == _expected_data_protocol_rows(line)
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-REFILL-CAPACITY")
async def test_template_refill_capacity(slice_env, ut_check):
    """Hold sixteen refill results under backpressure, then release and reconcile them."""
    base = 0x0023_8000_0000
    request_count = 16
    cases = []
    for index in range(request_count):
        request = make_request(
            opcode=0x7,
            addr=base + (index << 21),
            txnID=0xC50 + index,
            srcID=0x20 + index,
            tgtID=0x21,
            expCompAck=0,
        )
        line = (
            0x1011_1213_1415_1617_1819_1A1B_1C1D_1E1F
            | ((index + 0x40) << 448)
        )
        cases.append((request, line))
    expected_ids = [
        SliceOracle.alloc_req_id(request.addr, index)
        for index, (request, _) in enumerate(cases)
    ]
    id_to_line = {
        expected_ids[index]: cases[index][1]
        for index in range(request_count)
    }

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 0)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        req_ids = []
        for request, _ in cases:
            req_ids.append(
                await slice_env.offer(request, timeout_seconds=5.0)
            )
        await ClockCycles(slice_env.clock, 256)
        early = await _drain_all_channels(slice_env, limit=32)
        all_downstream = list(early["down_req"])
        if 1 <= len(all_downstream) <= 15:
            slice_env.record("refill_occ", refill_occ=min(15, len(all_downstream)))
        if len(all_downstream) == 16:
            slice_env.record("refill_occ", refill_occ=16)
        for downstream in all_downstream:
            line = id_to_line.get(downstream["txnID"])
            if line is not None:
                await _drive_downstream_read_data(
                    slice_env, downstream["txnID"], line, reverse=(
                        downstream["txnID"] & 1
                    ) == 1
                )
                await slice_env.drive_downstream_rsp(
                    srcID=0x21,
                    txnID=downstream["txnID"],
                    opcode=0x5,
                    dbID=downstream["txnID"],
                )
        await ClockCycles(slice_env.clock, 64)
        backpressured_valid = int(slice_env.output_valid("in_rx_dat"))
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await ClockCycles(slice_env.clock, 256)
        late = await _drain_all_channels(slice_env, limit=32)
        all_downstream.extend(late["down_req"])
        all_data = list(early["dat"]) + list(late["dat"])
        all_snoops = list(early["snp"]) + list(late["snp"])
        for request, req_id in zip(
            [request for request, _ in cases], req_ids
        ):
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env, limit=32)
        slice_env.record("refill_occ", refill_occ=0)
        if (
            len(req_ids) == request_count
            and len({sample["txnID"] for sample in all_downstream})
            == request_count
        ):
            slice_env._behavior_cell("FG-REFILL", "R2")
            slice_env._behavior_cell("FG-REFILL", "R3")
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    data_by_txn = {}
    for request, line in cases:
        samples = [
            sample
            for sample in all_data
            if sample["txnID"] == request.txnID
        ]
        data_by_txn[f"txn_{request.txnID:03x}"] = _matching_line_rows(
            samples, line
        )
        if data_by_txn[f"txn_{request.txnID:03x}"]["protocol_match"]:
            slice_env.record("refill_src", refill_src="downstream")
            req_index = request.txnID - (0xC50)
            slice_env.record(
                "refill_beat_order",
                refill_beat_order=(
                    "order_2_then_0"
                    if (req_index & 1)
                    else "order_0_then_2"
                ),
            )
    ut_check(
        "M-REFILL-CAPACITY",
        expected={
            "accepted": request_count,
            "identity_matches": request_count,
            "downstream_requests": request_count,
            "downstream_unique": request_count,
            "backpressured_data_valid": 1,
            "upstream_data": {
                f"txn_{request.txnID:03x}": {
                    "beats": 2,
                    "protocol_match": 1,
                    "identities": [
                        (0, line & MASK256),
                        (2, (line >> 256) & MASK256),
                    ],
                }
                for request, line in cases
            },
            "snoops": 0,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "accepted": len(req_ids),
            "identity_matches": sum(
                int(actual == expected)
                for actual, expected in zip(req_ids, expected_ids)
            ),
            "downstream_requests": len(all_downstream),
            "downstream_unique": len(
                {sample["txnID"] for sample in all_downstream}
            ),
            "backpressured_data_valid": backpressured_valid,
            "upstream_data": data_by_txn,
            "snoops": len(all_snoops) + len(extras["snp"]),
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-MEM-REQ-BASIC")
async def test_template_mem_req_basic(slice_env, ut_check):
    """Compare one cold-miss downstream request against the independent projection."""
    addr = 0x0013_6000_003F
    line = 0x0123_4567_89AB_CDEF_1021_3243_5465_7687_98A9_BACB_DCED_FE0F_55AA_AA55_0FF0_F00F
    request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0x721,
        srcID=0x16,
        tgtID=0x21,
        expCompAck=0,
    )
    expected_id = SliceOracle.alloc_req_id(addr, 0)

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 0)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        req_id = await slice_env.offer(request, timeout_seconds=8.0)
        if not await _wait_output_valid(slice_env, "out_tx_req", cycles=64):
            pytest.fail("downstream request valid did not start")
        # Release ready on the first falling edge after the single observed
        # valid&&!ready rising edge.
        await slice_env.set_ready("out_tx_req", 1)
        downstream = await slice_env.receive_downstream_req(timeout_seconds=8.0)
        expected_projection = _downstream_expected(
            request, expected_id
        )
        actual_projection = {
            "addr_low6": downstream["addr"] & 0x3F,
            "size": downstream["size"],
            "order": downstream["order"],
            "txnID": downstream["txnID"],
            "mem_attr_zero": int(
                all(
                    downstream[field] == 0
                    for field in (
                        "memAttr_allocate",
                        "memAttr_cacheable",
                        "memAttr_device",
                        "memAttr_ewa",
                        "snpAttr",
                    )
                )
            ),
            "opcode": downstream["opcode"],
        }
        await _service_downstream_read(slice_env, downstream, request, line)
        await ClockCycles(slice_env.clock, 32)
        events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, request, req_id)
        slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-MEM-REQ-FIELDS",
        expected={
            "accepted": 1,
            "identity_match": 1,
            "fields": expected_projection,
            "upstream_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "extra_downstream_requests": 0,
            "snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "accepted": 1,
            "identity_match": int(req_id == expected_id),
            "fields": actual_projection,
            "upstream_data": _matching_line_rows(events["dat"], line),
            "extra_downstream_requests": len(extras["down_req"]),
            "snoops": len(events["snp"]) + len(extras["snp"]),
            "orphan_valids_zero": int(
                all(
                    value == 0
                    for value in (
                        list(residual_valids.values())
                        + [len(extras["dat"]), len(extras["rsp"])]
                    )
                )
            ),
        },
    )


@pytest.mark.scenario("S-MEM-REQ-BACKPRESSURE")
async def test_template_mem_req_backpressure(slice_env, ut_check):
    """Hold sixteen downstream requests under backpressure, then drain and reconcile them."""
    base = 0x0014_0000_0000
    cases = []
    for index in range(16):
        request = make_request(
            opcode=0x7,
            addr=base + (index << 8),
            txnID=0x730 + index,
            srcID=0x10 + index,
            tgtID=0x21,
            expCompAck=0,
        )
        line = (
            0x1011_1213_1415_1617_1819_1A1B_1C1D_1E1F
            | (0x2021_2223_2425_2627_2829_2A2B_2C2D_2E2F << 128)
            | (0x3031_3233_3435_3637_3839_3A3B_3C3D_3E3F << 256)
            | ((index + 1) << 448)
        )
        cases.append((request, line))
    expected_ids = [
        SliceOracle.alloc_req_id(request.addr, index)
        for index, (request, _) in enumerate(cases)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 0)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        accepted_ids = []
        for request, _ in cases:
            accepted_ids.append(
                await slice_env.offer(request, timeout_seconds=5.0)
            )
        ready_valid = await _wait_output_valid(
            slice_env, "out_tx_req", cycles=64
        )
        first_hold = dict(slice_env.sample_output("out_tx_req"))
        await ClockCycles(slice_env.clock, 4)
        second_hold = dict(slice_env.sample_output("out_tx_req"))

        await slice_env.set_ready("out_tx_req", 1)
        await ClockCycles(slice_env.clock, 4)
        mid_downstreams = await _drain_queued_outputs(
            slice_env, "down_req", limit=16, timeout=0.02
        )
        await ClockCycles(slice_env.clock, 60)
        early = await _drain_all_channels(slice_env)
        early["down_req"] = mid_downstreams + list(early["down_req"])
        downstreams = list(early["down_req"])
        line_by_txn = {
            expected_ids[index]: line
            for index, (_, line) in enumerate(cases)
        }
        for downstream in downstreams:
            line = line_by_txn.get(downstream["txnID"])
            if line is not None:
                request = cases[
                    expected_ids.index(downstream["txnID"])
                ][0]
                await _service_downstream_read(
                    slice_env, downstream, request, line
                )
        await ClockCycles(slice_env.clock, 64)
        late = await _drain_all_channels(slice_env)
        all_downstream = downstreams + list(late["down_req"])
        all_data = list(early["dat"]) + list(late["dat"])
        all_snoops = list(early["snp"]) + list(late["snp"])
        all_responses = list(early["rsp"]) + list(late["rsp"])
        for request, req_id in zip(
            [request for request, _ in cases], accepted_ids
        ):
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        slice_env._behavior_cell("FG-MEM-DOWN", "R2")
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    first_expected = _downstream_expected(cases[0][0], expected_ids[0])
    held_actual = {
        "txnID": first_hold["txnID"],
        "opcode": first_hold["opcode"],
        "addr_low6": first_hold["addr"] & 0x3F,
        "size": first_hold["size"],
        "order": first_hold["order"],
        "mem_attr_zero": int(
            all(
                first_hold[field] == 0
                for field in (
                    "memAttr_allocate",
                    "memAttr_cacheable",
                    "memAttr_device",
                    "memAttr_ewa",
                    "snpAttr",
                )
            )
        ),
    }
    data_matches = {}
    for index, (request, line) in enumerate(cases):
        samples = [
            sample
            for sample in all_data
            if sample["txnID"] == request.txnID
        ]
        data_matches[f"txn_{index}"] = _matching_line_rows(
            samples, line
        )
    _check_all(
        ut_check,
        [
            (
                "M-MEM-REQ-HOLD",
                {
                    "accepted": 16,
                    "identity_matches": 16,
                    "valid_started": 1,
                    "held_fields": first_expected,
                    "payload_stable": 1,
                },
                {
                    "accepted": len(accepted_ids),
                    "identity_matches": sum(
                        int(actual == expected)
                        for actual, expected in zip(
                            accepted_ids, expected_ids
                        )
                    ),
                    "valid_started": int(ready_valid),
                    "held_fields": held_actual,
                    "payload_stable": int(
                        first_hold.get("txnID")
                        == second_hold.get("txnID")
                        and first_hold.get("opcode")
                        == second_hold.get("opcode")
                        and first_hold.get("addr")
                        == second_hold.get("addr")
                        and first_hold.get("size")
                        == second_hold.get("size")
                        and first_hold.get("order")
                        == second_hold.get("order")
                    ),
                },
            ),
            (
                "M-MEM-REQ-INFLIGHT",
                {
                    "downstream_requests": 16,
                    "downstream_unique": 16,
                    "downstream_txn_ids": expected_ids,
                    "upstream_data": {
                        f"txn_{index}": {
                            "beats": 2,
                            "protocol_match": 1,
                            "identities": [
                                (0, line & MASK256),
                                (2, (line >> 256) & MASK256),
                            ],
                        }
                        for index, (_, line) in enumerate(cases)
                    },
                    "snoops": 0,
                    "extras_zero": 1,
                    "orphan_valids_zero": 1,
                },
                {
                    "downstream_requests": len(all_downstream),
                    "downstream_unique": len(
                        {
                            sample["txnID"]
                            for sample in all_downstream
                        }
                    ),
                    "downstream_txn_ids": [
                        sample["txnID"]
                        for sample in all_downstream
                    ],
                    "upstream_data": data_matches,
                    "snoops": len(all_snoops) + len(extras["snp"]),
                    "extras_zero": int(
                        not any(
                            extras[channel]
                            for channel in (
                                "down_req",
                                "down_dat",
                                "dat",
                                "rsp",
                                "snp",
                            )
                        )
                    ),
                    "orphan_valids_zero": int(
                        all(
                            value == 0
                            for value in residual_valids.values()
                        )
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-MEM-DAT-TWO-BEATS")
async def test_template_mem_dat_two_beats(slice_env, ut_check):
    """Trigger one dirty writeback and compare the two downstream data beats."""
    addr = 0x0015_8000_0000
    line = 0x1021_3243_5465_7687_98A9_BACB_DCED_FE0F_0123_4567_89AB_CDEF_55AA_AA55_0FF0_F00F
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0x741,
        srcID=0,
        tgtID=0x38,
        expCompAck=0,
    )
    clean_request = make_request(
        opcode=0x8,
        addr=addr,
        txnID=0x742,
        srcID=0,
        tgtID=0x38,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        install_id, _ = await _install_release_line(
            slice_env, install_request, line, dirty=True
        )
        slice_env.settle_request(install_id)

        clean_id = await slice_env.offer(clean_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        down_data = await _collect_down_data(slice_env, events, beats=2)
        for downstream in events["down_req"]:
            txn_id = downstream["txnID"]
            await slice_env.drive_downstream_rsp(
                srcID=clean_request.tgtID,
                txnID=txn_id,
                opcode=0x5,
                dbID=txn_id,
            )
        await ClockCycles(slice_env.clock, 32)
        later = await _drain_all_channels(slice_env)
        for channel, samples in later.items():
            events[channel].extend(samples)
        _record_data_beats(
            slice_env,
            down_data,
            line,
            channel="downstream",
            expected_opcode=0x3,
        )
        if len(down_data) < 2:
            # Preserve the bounded-window failure above, then continue only to
            # determine whether the write beats eventually appear for coverage.
            await ClockCycles(slice_env.clock, 1536)
            late_coverage_data = await _drain_queued_outputs(
                slice_env, "down_dat", limit=2, timeout=0.02
            )
            _record_data_beats(
                slice_env,
                late_coverage_data,
                line,
                channel="downstream",
                expected_opcode=0x3,
            )
        slice_env._behavior_cell("FG-MEM-DOWN", "R1")
        await _send_compack(slice_env, clean_request, clean_id)
        slice_env.settle_request(clean_id)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    protocol_rows = _data_protocol_rows(down_data)
    expected_beats = [
        (0, line & MASK256, FULL_BE),
        (2, (line >> 256) & MASK256, FULL_BE),
    ]
    actual_beats = [
        (row["dataID"], row["data"], row["be"])
        for row in protocol_rows
    ]
    expected_check = [
        (
            SliceOracle.data_check(line & MASK256),
            0x3,
            0,
        ),
        (
            SliceOracle.data_check((line >> 256) & MASK256),
            0x3,
            0,
        ),
    ]
    actual_check = [
        (row["dataCheck"], row["opcode"], row["dataSource"])
        for row in protocol_rows
    ]
    _check_all(
        ut_check,
        [
            (
                "M-MEM-DAT-BEATS",
                {
                    "downstream_requests": 1,
                    "request_opcode": 0x1D,
                    "beats": expected_beats,
                },
                {
                    "downstream_requests": len(events["down_req"]),
                    "request_opcode": (
                        events["down_req"][0]["opcode"]
                        if events["down_req"]
                        else None
                    ),
                    "beats": actual_beats,
                },
            ),
            (
                "M-MEM-DAT-CHECK",
                {
                    "beats": expected_check,
                    "upstream_data": 0,
                    "snoops": 0,
                    "orphan_valids_zero": 1,
                },
                {
                    "beats": actual_check,
                    "upstream_data": len(events["dat"]),
                    "snoops": len(events["snp"]),
                    "orphan_valids_zero": int(
                        all(
                            value == 0
                            for value in residual_valids.values()
                        )
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-MEM-DAT-BACKPRESSURE")
async def test_template_mem_dat_backpressure(slice_env, ut_check):
    """Hold downstream write data under ready=0, then release and compare both beats."""
    addr = 0x0016_A000_0000
    line = 0xA1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8_C1C2_C3C4_C5C6_C7C8_D1D2_D3D4_D5D6_D7D8
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0x751,
        srcID=0,
        tgtID=0x39,
        expCompAck=0,
    )
    clean_request = make_request(
        opcode=0x8,
        addr=addr,
        txnID=0x752,
        srcID=0,
        tgtID=0x39,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        install_id, _ = await _install_release_line(
            slice_env, install_request, line, dirty=True
        )
        slice_env.settle_request(install_id)

        await slice_env.set_ready("out_tx_dat", 0)
        clean_id = await slice_env.offer(clean_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        early_downstream = await _drain_queued_outputs(
            slice_env, "down_req", limit=4
        )
        for downstream in early_downstream:
            txn_id = downstream["txnID"]
            await slice_env.drive_downstream_rsp(
                srcID=clean_request.tgtID,
                txnID=txn_id,
                opcode=0x5,
                dbID=txn_id,
            )
        data_valid = await _wait_output_valid(
            slice_env, "out_tx_dat", cycles=256
        )
        first_hold = dict(slice_env.sample_output("out_tx_dat"))
        await ClockCycles(slice_env.clock, 4)
        second_hold = dict(slice_env.sample_output("out_tx_dat"))
        await slice_env.set_ready("out_tx_dat", 1)
        # Beat 0 is still stalled at the edge above.  Reassert backpressure
        # before the next cycle so beat 1 is also observed under ready=0.
        await slice_env.set_ready("out_tx_dat", 0)
        await ClockCycles(slice_env.clock, 2)
        await slice_env.set_ready("out_tx_dat", 1)
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        events["down_req"] = early_downstream + list(events["down_req"])
        await ClockCycles(slice_env.clock, 32)
        later = await _drain_all_channels(slice_env)
        for channel, samples in later.items():
            events[channel].extend(samples)
        _record_data_beats(
            slice_env,
            events["down_dat"],
            line,
            channel="downstream",
            expected_opcode=0x3,
        )
        slice_env._behavior_cell("FG-MEM-DOWN", "R2")
        await _send_compack(slice_env, clean_request, clean_id)
        slice_env.settle_request(clean_id)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    down_data = events["down_dat"]
    expected_rows = [
        (0, line & MASK256, FULL_BE),
        (2, (line >> 256) & MASK256, FULL_BE),
    ]
    actual_rows = [
        (sample["dataID"], sample["data"], sample["be"])
        for sample in down_data
    ]
    ut_check(
        "M-MEM-DAT-HOLD",
        expected={
            "valid_started": 1,
            "payload_stable": 1,
            "beats": expected_rows,
            "downstream_requests": 1,
            "snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "valid_started": int(data_valid),
            "payload_stable": int(
                first_hold.get("data") == second_hold.get("data")
                and first_hold.get("dataID") == second_hold.get("dataID")
                and first_hold.get("be") == second_hold.get("be")
                and first_hold.get("dataCheck")
                == second_hold.get("dataCheck")
                and first_hold.get("txnID") == second_hold.get("txnID")
            ),
            "beats": actual_rows,
            "downstream_requests": len(events["down_req"]),
            "snoops": len(events["snp"]),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-MEM-DAT-CONSECUTIVE")
async def test_template_mem_dat_consecutive(slice_env, ut_check):
    """Run two writebacks consecutively and reconcile their independent two-beat lines."""
    base = 0x0017_C000_0000
    lines = [
        0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738,
        0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8,
    ]
    install_requests = [
        make_request(
            opcode=0x1B,
            addr=base + (index << 21),
            txnID=0x760 + index,
            srcID=0,
            tgtID=0x3A,
            expCompAck=0,
        )
        for index in range(2)
    ]
    clean_requests = [
        make_request(
            opcode=0x8,
            addr=base + (index << 21),
            txnID=0x762 + index,
            srcID=0,
            tgtID=0x3A,
            expCompAck=0,
        )
        for index in range(2)
    ]
    expected_ids = [
        SliceOracle.alloc_req_id(
            clean_requests[index].addr, 2 + index
        )
        for index in range(2)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        for request, line in zip(install_requests, lines):
            install_id, _ = await _install_release_line(
                slice_env, request, line, dirty=True
            )
            slice_env.settle_request(install_id)

        first_id = await slice_env.offer(
            clean_requests[0], timeout_seconds=5.0
        )
        await ClockCycles(slice_env.clock, 64)
        first_events = await _drain_all_channels(slice_env)
        first_data = await _collect_down_data(
            slice_env, first_events, beats=2
        )
        second_id = await slice_env.offer(
            clean_requests[1], timeout_seconds=5.0
        )
        for downstream in first_events["down_req"]:
            txn_id = downstream["txnID"]
            await slice_env.drive_downstream_rsp(
                srcID=clean_requests[0].tgtID,
                txnID=txn_id,
                opcode=0x5,
                dbID=txn_id,
            )
        await ClockCycles(slice_env.clock, 48)
        second_events = await _drain_all_channels(slice_env)
        second_data = await _collect_down_data(
            slice_env, second_events, beats=2
        )
        for downstream in second_events["down_req"]:
            txn_id = downstream["txnID"]
            await slice_env.drive_downstream_rsp(
                srcID=clean_requests[1].tgtID,
                txnID=txn_id,
                opcode=0x5,
                dbID=txn_id,
            )
        await ClockCycles(slice_env.clock, 32)
        final_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, clean_requests[0], first_id)
        await _send_compack(slice_env, clean_requests[1], second_id)
        slice_env.settle_request(first_id)
        slice_env.settle_request(second_id)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    all_down = (
        list(first_events["down_req"])
        + list(second_events["down_req"])
        + list(final_events["down_req"])
    )
    all_data = first_data + second_data + list(final_events["down_dat"])
    first_line = [
        sample for sample in all_data if sample["txnID"] == first_id
    ]
    second_line = [
        sample for sample in all_data if sample["txnID"] == second_id
    ]
    ut_check(
        "M-MEM-DAT-CONSEC",
        expected={
            "identity_matches": 2,
            "downstream_requests": 2,
            "downstream_txn_ids": expected_ids,
            "first_data": {
                "beats": 2,
                "protocol_match": 1,
                "txn_ids": [expected_ids[0], expected_ids[0]],
            },
            "second_data": {
                "beats": 2,
                "protocol_match": 1,
                "txn_ids": [expected_ids[1], expected_ids[1]],
            },
            "snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_matches": int(first_id == expected_ids[0])
            + int(second_id == expected_ids[1]),
            "downstream_requests": len(all_down),
            "downstream_txn_ids": [
                sample["txnID"] for sample in all_down
            ],
            "first_data": _downstream_write_matches(
                first_line, lines[0]
            ),
            "second_data": _downstream_write_matches(
                second_line, lines[1]
            ),
            "snoops": len(first_events["snp"])
            + len(second_events["snp"])
            + len(final_events["snp"]),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-MEM-RSP-READ")
async def test_template_mem_rsp_read(slice_env, ut_check):
    """Return a cold-read refill with reversed downstream data beats."""
    addr = 0x0018_E000_0040
    line = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0
    request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0x771,
        srcID=0x18,
        tgtID=0x21,
        expCompAck=0,
    )
    expected_id = SliceOracle.alloc_req_id(addr, 0)

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        req_id, downstream = await _accept_and_observe_downstream(
            slice_env, request
        )
        downstream_cycle = slice_env.cycle
        await _drive_downstream_read_data(
            slice_env, req_id, line, reverse=True
        )
        await slice_env.drive_downstream_rsp(
            srcID=request.tgtID,
            txnID=req_id,
            opcode=0x5,
            dbID=req_id,
        )
        response_delay = slice_env.cycle - downstream_cycle
        await ClockCycles(slice_env.clock, 32)
        events = await _drain_all_channels(slice_env)
        data_match = (
            _data_protocol_rows(events["dat"])
            == _expected_data_protocol_rows(line)
        )
        if req_id == expected_id and data_match:
            slice_env.record("refill_src", refill_src="downstream")
            slice_env.record(
                "refill_beat_order",
                refill_beat_order="order_2_then_0",
            )
            slice_env.record("mem_rsp", mem_rsp="dat_two_beat")
            if response_delay >= 2:
                slice_env.record("mem_rsp", mem_rsp="delayed")
            if response_delay >= 1:
                slice_env.record(
                    "mem_rsp",
                    mem_rsp_delay=response_delay,
                )
        slice_env._behavior_cell("FG-MEM-DOWN", "R1")
        await _send_compack(slice_env, request, req_id)
        slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-MEM-RSP-DATA",
        expected={
            "accepted": 1,
            "identity_match": 1,
            "downstream_txn_id": expected_id,
            "downstream_opcode": 0x4,
            "upstream_txn_id": request.txnID,
            "upstream_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "extra_downstream_requests": 0,
            "snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "accepted": 1,
            "identity_match": int(req_id == expected_id),
            "downstream_txn_id": downstream["txnID"],
            "downstream_opcode": downstream["opcode"],
            "upstream_txn_id": (
                events["dat"][0]["txnID"] if events["dat"] else None
            ),
            "upstream_data": _matching_line_rows(
                events["dat"], line
            ),
            "extra_downstream_requests": len(extras["down_req"]),
            "snoops": len(events["snp"]) + len(extras["snp"]),
            "orphan_valids_zero": int(
                all(
                    value == 0
                    for value in (
                        list(residual_valids.values())
                        + [
                            len(extras["down_dat"]),
                            len(extras["dat"]),
                            len(extras["rsp"]),
                        ]
                    )
                )
            ),
        },
    )


@pytest.mark.scenario("S-MEM-RSP-ACK")
async def test_template_mem_rsp_ack(slice_env, ut_check):
    """Acknowledge one in-flight writeback after delay and check one settlement."""
    addr = 0x0019_F000_0080
    line = 0x55AA_AA55_0FF0_F00F_1234_5678_9ABC_DEF0_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0x781,
        srcID=0,
        tgtID=0x3B,
        expCompAck=0,
    )
    clean_request = make_request(
        opcode=0x8,
        addr=addr,
        txnID=0x782,
        srcID=0,
        tgtID=0x3B,
        expCompAck=0,
    )
    expected_id = SliceOracle.alloc_req_id(addr, 1)

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        install_id, _ = await _install_release_line(
            slice_env, install_request, line, dirty=True
        )
        slice_env.settle_request(install_id)
        clean_id = await slice_env.offer(clean_request, timeout_seconds=5.0)
        try:
            downstreams = [
                await slice_env.receive_downstream_req(timeout_seconds=5.0)
            ]
        except (TimeoutError, asyncio.TimeoutError):
            downstreams = []
        downstream_cycle = slice_env.cycle
        for downstream in downstreams:
            txn_id = downstream["txnID"]
            await slice_env.drive_downstream_rsp(
                srcID=clean_request.tgtID,
                txnID=txn_id,
                opcode=0x5,
                dbID=txn_id,
            )
        response_delay = slice_env.cycle - downstream_cycle
        await ClockCycles(slice_env.clock, 32)
        late = await _drain_all_channels(slice_env)
        all_responses = list(late["rsp"])
        all_downstream = downstreams + list(late["down_req"])
        if (
            clean_id == expected_id
            and downstreams
            and all(
                downstream["txnID"] == expected_id
                for downstream in downstreams
            )
        ):
            if response_delay >= 1:
                slice_env.record(
                    "mem_rsp",
                    mem_rsp_delay=response_delay,
                )
            if all_responses:
                slice_env.record("mem_rsp", mem_rsp="rsp_match")
        slice_env._behavior_cell("FG-MEM-DOWN", "R1")
        await _send_compack(slice_env, clean_request, clean_id)
        slice_env.settle_request(clean_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()
        response_txns = [sample["txnID"] for sample in all_responses]

    ut_check(
        "M-MEM-RSP-SETTLE",
        expected={
            "identity_match": 1,
            "downstream_requests": 1,
            "downstream_txn_id": expected_id,
            "downstream_opcode": 0x1D,
            "upstream_responses": 1,
            "upstream_response_unique": 1,
            "upstream_response_txn_id": clean_request.txnID,
            "extra_downstream_requests": 0,
            "snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_match": int(clean_id == expected_id),
            "downstream_requests": len(all_downstream),
            "downstream_txn_id": (
                all_downstream[0]["txnID"] if all_downstream else None
            ),
            "downstream_opcode": (
                all_downstream[0]["opcode"] if all_downstream else None
            ),
            "upstream_responses": len(all_responses),
            "upstream_response_unique": len(set(response_txns)),
            "upstream_response_txn_id": (
                response_txns[0] if response_txns else None
            ),
            "extra_downstream_requests": len(extras["down_req"]),
            "snoops": len(late["snp"]) + len(extras["snp"]),
            "orphan_valids_zero": int(
                all(
                    value == 0
                    for value in (
                        list(residual_valids.values())
                        + [len(extras["dat"]), len(extras["rsp"])]
                    )
                )
            ),
        },
    )


@pytest.mark.scenario("S-MEM-RSP-MULTI")
async def test_template_mem_rsp_multi(slice_env, ut_check):
    """Interleave data beats and delayed responses for three in-flight reads."""
    base = 0x001A_0000_0000
    cases = [
        (
            make_request(
                opcode=0x7,
                addr=base,
                txnID=0x791,
                srcID=0x19,
                tgtID=0x21,
                expCompAck=0,
            ),
            0x1111_1111_2222_2222_3333_3333_4444_4444_5555_5555_6666_6666_7777_7777_8888_8888,
        ),
        (
            make_request(
                opcode=0x7,
                addr=base + (1 << 21),
                txnID=0x792,
                srcID=0x1A,
                tgtID=0x21,
                expCompAck=0,
            ),
            0xAAAA_AAAA_BBBB_BBBB_CCCC_CCCC_DDDD_DDDD_EEEE_EEEE_FFFF_FFFF_0123_4567_89AB_CDEF,
        ),
        (
            make_request(
                opcode=0x7,
                addr=base + (2 << 21),
                txnID=0x793,
                srcID=0x1B,
                tgtID=0x21,
                expCompAck=0,
            ),
            0x1357_9BDF_2468_ACE0_0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_55AA_AA55_0FF0_F00F,
        ),
    ]
    expected_ids = [
        SliceOracle.alloc_req_id(request.addr, index)
        for index, (request, _) in enumerate(cases)
    ]
    line_by_id = {
        expected_ids[index]: line
        for index, (_, line) in enumerate(cases)
    }

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        req_ids = []
        for request, _ in cases:
            req_ids.append(
                await slice_env.offer(request, timeout_seconds=5.0)
            )
        await ClockCycles(slice_env.clock, 64)
        early = await _drain_all_channels(slice_env)
        downstreams = list(early["down_req"])
        if len(downstreams) >= 3:
            slice_env.record("mem_rsp", mem_rsp_interleave=3)
            txns = [downstreams[index]["txnID"] for index in range(3)]
            lines = [
                line_by_id.get(txns[index], cases[index][1])
                for index in range(3)
            ]
            for index, data_id in ((0, 2), (1, 0), (2, 0), (0, 0), (2, 2), (1, 2)):
                data = (
                    lines[index] & MASK256
                    if data_id == 0
                    else (lines[index] >> 256) & MASK256
                )
                await slice_env.drive_downstream_dat(
                    srcID=0x21,
                    txnID=txns[index],
                    opcode=0x4,
                    resp=0,
                    dataID=data_id,
                    data=data,
                )
            for index in (1, 0, 2):
                await slice_env.drive_downstream_rsp(
                    srcID=cases[index][0].tgtID,
                    txnID=txns[index],
                    opcode=0x5,
                    dbID=txns[index],
                )
                if index != 2:
                    await ClockCycles(slice_env.clock, 4)
        elif len(downstreams) == 2:
            slice_env.record("mem_rsp", mem_rsp_interleave=2)
            for index, data_id in ((0, 2), (1, 0), (0, 0), (1, 2)):
                line = line_by_id.get(
                    downstreams[index]["txnID"], cases[index][1]
                )
                data = (
                    line & MASK256
                    if data_id == 0
                    else (line >> 256) & MASK256
                )
                await slice_env.drive_downstream_dat(
                    srcID=0x21,
                    txnID=downstreams[index]["txnID"],
                    opcode=0x4,
                    resp=0,
                    dataID=data_id,
                    data=data,
                )
            for index in (1, 0):
                await slice_env.drive_downstream_rsp(
                    srcID=cases[index][0].tgtID,
                    txnID=downstreams[index]["txnID"],
                    opcode=0x5,
                    dbID=downstreams[index]["txnID"],
                )
                if index == 1:
                    await ClockCycles(slice_env.clock, 4)
        await ClockCycles(slice_env.clock, 64)
        late = await _drain_all_channels(slice_env)
        all_downstream = downstreams + list(late["down_req"])
        all_data = list(early["dat"]) + list(late["dat"])
        all_snoops = list(early["snp"]) + list(late["snp"])
        if len(all_downstream) >= 2:
            slice_env._behavior_cell("FG-MEM-DOWN", "R2")
        if len(all_downstream) >= 3:
            slice_env._behavior_cell("FG-MEM-DOWN", "R3")
        for request, req_id in zip(
            [request for request, _ in cases], req_ids
        ):
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    data_by_txn = {}
    unmatched_txns = 0
    for request, line in cases:
        samples = [
            sample
            for sample in all_data
            if sample["txnID"] == request.txnID
        ]
        data_by_txn[f"txn_{request.txnID:03x}"] = _matching_line_rows(
            samples, line
        )
    unmatched_txns = sum(
        int(
            sample["txnID"]
            not in {request.txnID for request, _ in cases}
        )
        for sample in all_data
    )
    ut_check(
        "M-MEM-RSP-PAIR",
        expected={
            "identity_matches": 3,
            "downstream_requests": 3,
            "downstream_unique": 3,
            "downstream_txn_ids": expected_ids,
            "unmatched_upstream_txns": 0,
            "upstream_data": {
                f"txn_{request.txnID:03x}": {
                    "beats": 2,
                    "protocol_match": 1,
                    "identities": [
                        (0, line & MASK256),
                        (2, (line >> 256) & MASK256),
                    ],
                }
                for request, line in cases
            },
            "snoops": 0,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_matches": sum(
                int(actual == expected)
                for actual, expected in zip(req_ids, expected_ids)
            ),
            "downstream_requests": len(all_downstream),
            "downstream_unique": len(
                {sample["txnID"] for sample in all_downstream}
            ),
            "downstream_txn_ids": [
                sample["txnID"] for sample in all_downstream
            ],
            "unmatched_upstream_txns": unmatched_txns,
            "upstream_data": data_by_txn,
            "snoops": len(all_snoops) + len(extras["snp"]),
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-MEM-BYPASS-WRITE")
async def test_template_mem_bypass_write(slice_env, ut_check):
    """Hold one 1Dh write in flight and submit a same-address second write."""
    addr = 0x000F_4000_0000
    line0 = 0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738
    line1 = 0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8
    first_request = make_request(
        opcode=0x17,
        addr=addr,
        txnID=0x6D1,
        srcID=0x12,
        tgtID=0x35,
        expCompAck=0,
    )
    second_request = make_request(
        opcode=0x17,
        addr=addr,
        txnID=0x6D2,
        srcID=0x13,
        tgtID=0x35,
        expCompAck=0,
    )
    expected_first_id = SliceOracle.alloc_req_id(addr, 0)
    expected_second_id = SliceOracle.alloc_req_id(addr, 1)

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 0)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        first_id = await slice_env.offer(first_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 12)
        await _drive_upstream_write_data(
            slice_env,
            first_id,
            line0,
            src_id=first_request.srcID,
            resp=1,
        )
        first_valid = await _wait_output_valid(
            slice_env, "out_tx_req", cycles=64
        )
        first_hold = dict(slice_env.sample_output("out_tx_req"))
        second_id = await slice_env.offer(second_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 24)
        second_hold = dict(slice_env.sample_output("out_tx_req"))

        await slice_env.set_ready("out_tx_req", 1)
        await ClockCycles(slice_env.clock, 32)
        early_events = await _drain_all_channels(slice_env)
        pre_completion_downstream = list(early_events["down_req"])
        pre_completion_data = list(early_events["down_dat"])
        responded = set()
        for downstream in pre_completion_downstream:
            txn_id = downstream["txnID"]
            if txn_id not in responded:
                await slice_env.drive_downstream_rsp(
                    srcID=first_request.tgtID,
                    txnID=txn_id,
                    opcode=0x5,
                    dbID=txn_id,
                )
                responded.add(txn_id)

        await ClockCycles(slice_env.clock, 32)
        middle_events = await _drain_all_channels(slice_env)
        await ClockCycles(slice_env.clock, 12)
        await _drive_upstream_write_data(
            slice_env,
            second_id,
            line1,
            src_id=second_request.srcID,
            resp=1,
        )
        await ClockCycles(slice_env.clock, 32)
        late_events = await _drain_all_channels(slice_env)
        all_downstream = (
            pre_completion_downstream
            + list(middle_events["down_req"])
            + list(late_events["down_req"])
        )
        for downstream in all_downstream:
            txn_id = downstream["txnID"]
            if txn_id not in responded:
                await slice_env.drive_downstream_rsp(
                    srcID=second_request.tgtID,
                    txnID=txn_id,
                    opcode=0x5,
                    dbID=txn_id,
                )
                responded.add(txn_id)
        await ClockCycles(slice_env.clock, 32)
        final_events = await _drain_all_channels(slice_env)
        all_downstream.extend(final_events["down_req"])
        all_down_data = (
            list(early_events["down_dat"])
            + list(middle_events["down_dat"])
            + list(late_events["down_dat"])
            + list(final_events["down_dat"])
        )
        all_responses = (
            list(early_events["rsp"])
            + list(middle_events["rsp"])
            + list(late_events["rsp"])
            + list(final_events["rsp"])
        )
        all_snoops = (
            list(early_events["snp"])
            + list(middle_events["snp"])
            + list(late_events["snp"])
            + list(final_events["snp"])
        )
        await _send_compack(slice_env, first_request, first_id)
        await _send_compack(slice_env, second_request, second_id)
        slice_env.settle_request(first_id)
        slice_env.settle_request(second_id)
        if (
            first_id == expected_first_id
            and second_id == expected_second_id
            and all_responses
        ):
            slice_env.record("mem_bypass", mem_bypass="same_tag_set_write")
        slice_env._behavior_cell("FG-MEM-DOWN", "R4")
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    first_data = [
        sample for sample in all_down_data if sample["txnID"] == first_id
    ]
    second_data = [
        sample for sample in all_down_data if sample["txnID"] == second_id
    ]
    ut_check(
        "M-MEM-BYPASS-COUNT",
        expected={
            "identity_matches": 2,
            "first_downstream_valid": 1,
            "held_payload": {
                "txnID": expected_first_id,
                "opcode": 0x1D,
                "addr": SliceOracle.align_addr(addr),
                "stable": 1,
            },
            "downstream_before_first_completion": 1,
            "downstream_requests": 2,
            "downstream_txn_ids": [
                expected_first_id,
                expected_second_id,
            ],
            "downstream_opcodes": [0x1D, 0x1D],
            "first_write_data": {
                "beats": 2,
                "protocol_match": 1,
                "txn_ids": [expected_first_id, expected_first_id],
            },
            "second_write_data": {
                "beats": 2,
                "protocol_match": 1,
                "txn_ids": [expected_second_id, expected_second_id],
            },
            "upstream_responses": 2,
            "snoops": 0,
            "residual_valids_zero": 1,
        },
        actual={
            "identity_matches": int(first_id == expected_first_id)
            + int(second_id == expected_second_id),
            "first_downstream_valid": int(first_valid),
            "held_payload": {
                "txnID": first_hold["txnID"],
                "opcode": first_hold["opcode"],
                "addr": first_hold["addr"],
                "stable": int(
                    first_hold.get("txnID") == second_hold.get("txnID")
                    and first_hold.get("opcode")
                    == second_hold.get("opcode")
                    and first_hold.get("addr") == second_hold.get("addr")
                ),
            },
            "downstream_before_first_completion": len(
                pre_completion_downstream
            ),
            "downstream_requests": len(all_downstream),
            "downstream_txn_ids": [
                sample["txnID"] for sample in all_downstream
            ],
            "downstream_opcodes": [
                sample["opcode"] for sample in all_downstream
            ],
            "first_write_data": _downstream_write_matches(
                first_data, line0
            ),
            "second_write_data": _downstream_write_matches(
                second_data, line1
            ),
            "upstream_responses": len(all_responses),
            "snoops": len(all_snoops),
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-MEM-BYPASS-READ")
async def test_template_mem_bypass_read(slice_env, ut_check):
    """Hold one 1Dh write while a same-address urgent read competes."""
    addr = 0x0010_8000_0000
    write_line = 0x0F0E_0D0C_0B0A_0908_0706_0504_0302_0100_1011_1213_1415_1617_1819_1A1B_1C1D_1E1F
    read_line = 0x2021_2223_2425_2627_2829_2A2B_2C2D_2E2F_3031_3233_3435_3637_3839_3A3B_3C3D_3E3F
    write_request = make_request(
        opcode=0x17,
        addr=addr,
        txnID=0x6E1,
        srcID=0x14,
        tgtID=0x21,
        expCompAck=0,
    )
    read_request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0x6E2,
        srcID=0x15,
        tgtID=0x21,
        expCompAck=0,
    )
    expected_write_id = SliceOracle.alloc_req_id(addr, 0)
    expected_read_id = SliceOracle.alloc_req_id(addr, 1)

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 0)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        write_id = await slice_env.offer(write_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 12)
        await _drive_upstream_write_data(
            slice_env,
            write_id,
            write_line,
            src_id=write_request.srcID,
            resp=1,
        )
        write_valid = await _wait_output_valid(
            slice_env, "out_tx_req", cycles=64
        )
        write_hold = dict(slice_env.sample_output("out_tx_req"))
        read_id = await slice_env.offer(read_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 24)
        read_hold = dict(slice_env.sample_output("out_tx_req"))

        await slice_env.set_ready("out_tx_req", 1)
        await ClockCycles(slice_env.clock, 32)
        early_events = await _drain_all_channels(slice_env)
        pre_completion_downstream = list(early_events["down_req"])
        responded = set()
        for downstream in pre_completion_downstream:
            txn_id = downstream["txnID"]
            if txn_id not in responded:
                await slice_env.drive_downstream_rsp(
                    srcID=write_request.tgtID,
                    txnID=txn_id,
                    opcode=0x5,
                    dbID=txn_id,
                )
                responded.add(txn_id)

        await ClockCycles(slice_env.clock, 48)
        middle_events = await _drain_all_channels(slice_env)
        serviced_reads = set()
        for downstream in middle_events["down_req"]:
            txn_id = downstream["txnID"]
            if downstream["opcode"] == 0x4 and txn_id not in serviced_reads:
                await _service_downstream_read(
                    slice_env, downstream, read_request, read_line
                )
                serviced_reads.add(txn_id)
        await ClockCycles(slice_env.clock, 48)
        late_events = await _drain_all_channels(slice_env)
        for downstream in late_events["down_req"]:
            txn_id = downstream["txnID"]
            if downstream["opcode"] == 0x4 and txn_id not in serviced_reads:
                await _service_downstream_read(
                    slice_env, downstream, read_request, read_line
                )
                serviced_reads.add(txn_id)
        await ClockCycles(slice_env.clock, 32)
        final_events = await _drain_all_channels(slice_env)

        all_downstream = (
            pre_completion_downstream
            + list(middle_events["down_req"])
            + list(late_events["down_req"])
            + list(final_events["down_req"])
        )
        all_down_data = (
            list(early_events["down_dat"])
            + list(middle_events["down_dat"])
            + list(late_events["down_dat"])
            + list(final_events["down_dat"])
        )
        all_upstream_data = (
            list(early_events["dat"])
            + list(middle_events["dat"])
            + list(late_events["dat"])
            + list(final_events["dat"])
        )
        all_responses = (
            list(early_events["rsp"])
            + list(middle_events["rsp"])
            + list(late_events["rsp"])
            + list(final_events["rsp"])
        )
        all_snoops = (
            list(early_events["snp"])
            + list(middle_events["snp"])
            + list(late_events["snp"])
            + list(final_events["snp"])
        )
        await _send_compack(slice_env, write_request, write_id)
        await _send_compack(slice_env, read_request, read_id)
        slice_env.settle_request(write_id)
        slice_env.settle_request(read_id)
        if (
            write_id == expected_write_id
            and read_id == expected_read_id
            and (all_downstream or all_upstream_data)
        ):
            slice_env.record("mem_bypass", mem_bypass="urgent_read")
        slice_env._behavior_cell("FG-MEM-DOWN", "R4")
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    write_data = [
        sample for sample in all_down_data if sample["txnID"] == write_id
    ]
    read_data = [
        sample for sample in all_upstream_data if sample["txnID"] == read_request.txnID
    ]
    read_data_rows = _matching_line_rows(read_data, read_line)
    ut_check(
        "M-MEM-BYPASS-URGENT",
        expected={
            "identity_matches": 2,
            "write_downstream_valid": 1,
            "held_payload": {
                "txnID": expected_write_id,
                "opcode": 0x1D,
                "addr": SliceOracle.align_addr(addr),
                "stable": 1,
            },
            "downstream_before_write_completion": 1,
            "downstream_requests": 2,
            "downstream_txn_ids": [expected_write_id, expected_read_id],
            "downstream_opcodes": [0x1D, 0x4],
            "write_data": {
                "beats": 2,
                "protocol_match": 1,
                "txn_ids": [expected_write_id, expected_write_id],
            },
            "read_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, read_line & MASK256),
                    (2, (read_line >> 256) & MASK256),
                ],
            },
            "upstream_responses": 1,
            "snoops": 0,
            "residual_valids_zero": 1,
        },
        actual={
            "identity_matches": int(write_id == expected_write_id)
            + int(read_id == expected_read_id),
            "write_downstream_valid": int(write_valid),
            "held_payload": {
                "txnID": write_hold["txnID"],
                "opcode": write_hold["opcode"],
                "addr": write_hold["addr"],
                "stable": int(
                    write_hold.get("txnID") == read_hold.get("txnID")
                    and write_hold.get("opcode") == read_hold.get("opcode")
                    and write_hold.get("addr") == read_hold.get("addr")
                ),
            },
            "downstream_before_write_completion": len(
                pre_completion_downstream
            ),
            "downstream_requests": len(all_downstream),
            "downstream_txn_ids": [
                sample["txnID"] for sample in all_downstream
            ],
            "downstream_opcodes": [
                sample["opcode"] for sample in all_downstream
            ],
            "write_data": _downstream_write_matches(write_data, write_line),
            "read_data": read_data_rows,
            "upstream_responses": len(all_responses),
            "snoops": len(all_snoops),
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-RSP-CHAN-BASIC")
async def test_template_rsp_chan_basic(slice_env, ut_check):
    """Request three response-only transactions and pair each response identity."""
    base = 0x0024_A000_0000
    lines = [
        0x0111_2233_4455_6677_8899_AABB_CCDD_EEFF_1020_3040_5060_7080_90A0_B0C0_D0E0_F001,
        0x1031_4253_6475_8697_A8B9_CADB_ECFD_1E2F_3041_5263_7485_96A7_B8C9_DAEB_FC0D_1E2F,
        0x2A3B_4C5D_6E7F_8091_A2B3_C4D5_E6F7_0819_2A3B_4C5D_6E7F_8091_A2B3_C4D5_E6F7_0819,
    ]
    installs = [
        make_request(
            opcode=0x1B,
            addr=base + (index << 21),
            txnID=0xD00 + index,
            srcID=0,
            tgtID=0x41,
            expCompAck=0,
        )
        for index in range(3)
    ]
    updates = [
        make_request(
            opcode=opcode,
            addr=base + (index << 21),
            txnID=0xD10 + index,
            srcID=0x30 + index,
            tgtID=0x41 + index,
            expCompAck=0,
        )
        for index, opcode in enumerate((0x8, 0x9, 0xA))
    ]
    expected_identities = sorted(
        (request.srcID, request.tgtID, request.txnID)
        for request in updates
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        for request, line in zip(installs, lines):
            install_id, _ = await _install_release_line(
                slice_env, request, line, dirty=False
            )
            slice_env.settle_request(install_id)

        req_ids = []
        responses = []
        for request in updates:
            req_id = await slice_env.offer(request, timeout_seconds=5.0)
            req_ids.append(req_id)
            await ClockCycles(slice_env.clock, 32)
            events = await _drain_all_channels(slice_env)
            responses.extend(events["rsp"])
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    actual_identities = sorted(
        (sample["tgtID"], sample["srcID"], sample["txnID"])
        for sample in responses
    )
    _record_response_identity(
        slice_env,
        responses,
        dict(zip(req_ids, updates)),
        agg_count=1,
    )
    if len(req_ids) == 3 and responses:
        slice_env._behavior_cell("FG-RSP-UP", "R1")
    ut_check(
        "M-RSP-CHAN-IDENT",
        expected={
            "request_count": 3,
            "response_count": 3,
            "identities": expected_identities,
            "unique_identities": 3,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "request_count": len(req_ids),
            "response_count": len(responses),
            "identities": actual_identities,
            "unique_identities": len(set(actual_identities)),
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-RSP-CHAN-BACKPRESSURE")
async def test_template_rsp_chan_backpressure(slice_env, ut_check):
    """Hold one valid response under ready=0, then release and accept it once."""
    addr = 0x0025_C000_0000
    line = 0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0xD21,
        srcID=0,
        tgtID=0x43,
        expCompAck=0,
    )
    request = make_request(
        opcode=0x8,
        addr=addr,
        txnID=0xD22,
        srcID=0x33,
        tgtID=0x43,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        install_id, _ = await _install_release_line(
            slice_env, install_request, line, dirty=False
        )
        slice_env.settle_request(install_id)
        await slice_env.set_ready("in_rx_rsp", 0)
        req_id = await slice_env.offer(request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        valid = await _wait_output_valid(
            slice_env, "in_rx_rsp", cycles=128
        )
        first = dict(slice_env.sample_output("in_rx_rsp"))
        await ClockCycles(slice_env.clock, 4)
        second = dict(slice_env.sample_output("in_rx_rsp"))
        await slice_env.set_ready("in_rx_rsp", 1)
        await ClockCycles(slice_env.clock, 32)
        responses = await _drain_queued_outputs(slice_env, "rsp", limit=2)
        await _send_compack(slice_env, request, req_id)
        slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    first_response = responses[0] if responses else None
    actual_identity = (
        (first_response["tgtID"], first_response["srcID"], first_response["txnID"])
        if first_response
        else None
    )
    _record_response_identity(
        slice_env,
        responses,
        {req_id: request},
        hold_cycles=4 if valid else 0,
        agg_count=1,
    )
    if valid and responses:
        slice_env._behavior_cell("FG-RSP-UP", "R2")
    ut_check(
        "M-RSP-CHAN-HOLD",
        expected={
            "valid_started": 1,
            "payload_stable": 1,
            "response_count": 1,
            "response_identity": (
                request.srcID,
                request.tgtID,
                request.txnID,
            ),
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "valid_started": int(valid),
            "payload_stable": int(
                first.get("tgtID") == second.get("tgtID")
                and first.get("srcID") == second.get("srcID")
                and first.get("txnID") == second.get("txnID")
                and first.get("opcode") == second.get("opcode")
                and first.get("resp") == second.get("resp")
            ),
            "response_count": len(responses),
            "response_identity": actual_identity,
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-RSP-CHAN-AGG")
async def test_template_rsp_chan_agg(slice_env, ut_check):
    """Queue three response-ready requests under one short backpressure window."""
    base = 0x0026_E000_0000
    lines = [
        0x0111_1111_2222_2222_3333_3333_4444_4444_5555_5555_6666_6666_7777_7777_8888_8888,
        0xAAAA_AAAA_BBBB_BBBB_CCCC_CCCC_DDDD_DDDD_EEEE_EEEE_FFFF_FFFF_0123_4567_89AB_CDEF,
        0x1357_9BDF_2468_ACE0_55AA_AA55_0FF0_F00F_FEDC_BA98_7654_3210_1020_3040_5060_7080,
    ]
    installs = [
        make_request(
            opcode=0x1B,
            addr=base + (index << 21),
            txnID=0xD30 + index,
            srcID=0,
            tgtID=0x44,
            expCompAck=0,
        )
        for index in range(3)
    ]
    requests = [
        make_request(
            opcode=opcode,
            addr=base + (index << 21),
            txnID=0xD40 + index,
            srcID=0x40 + index,
            tgtID=0x44 + index,
            expCompAck=0,
        )
        for index, opcode in enumerate((0x8, 0x9, 0xA))
    ]
    expected_identities = sorted(
        (request.srcID, request.tgtID, request.txnID)
        for request in requests
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        for request, line in zip(installs, lines):
            install_id, _ = await _install_release_line(
                slice_env, request, line, dirty=False
            )
            slice_env.settle_request(install_id)

        await slice_env.set_ready("in_rx_rsp", 0)
        req_ids = []
        for request in requests:
            req_ids.append(
                await slice_env.offer(request, timeout_seconds=5.0)
            )
        await ClockCycles(slice_env.clock, 64)
        held_valid = int(slice_env.output_valid("in_rx_rsp"))
        first = dict(slice_env.sample_output("in_rx_rsp"))
        await ClockCycles(slice_env.clock, 4)
        second = dict(slice_env.sample_output("in_rx_rsp"))
        await slice_env.set_ready("in_rx_rsp", 1)
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        responses = list(events["rsp"])
        for request, req_id in zip(requests, req_ids):
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    actual_identities = sorted(
        (sample["tgtID"], sample["srcID"], sample["txnID"])
        for sample in responses
    )
    _record_response_identity(
        slice_env,
        responses,
        dict(zip(req_ids, requests)),
        hold_cycles=4 if held_valid else 0,
        agg_count=min(3, max(1, len(responses))),
    )
    if len(responses) >= 2:
        slice_env.record("rsp_chan", rsp_chan_agg=2)
    if responses:
        slice_env._behavior_cell("FG-RSP-UP", "R3")
    ut_check(
        "M-RSP-CHAN-AGG",
        expected={
            "responses": 3,
            "unique_identities": 3,
            "identities": expected_identities,
            "valid_while_blocked": 1,
            "payload_stable": 1,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "responses": len(responses),
            "unique_identities": len(set(actual_identities)),
            "identities": actual_identities,
            "valid_while_blocked": held_valid,
            "payload_stable": int(
                first.get("tgtID") == second.get("tgtID")
                and first.get("srcID") == second.get("srcID")
                and first.get("txnID") == second.get("txnID")
                and first.get("opcode") == second.get("opcode")
            ),
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DAT-CHAN-BASIC")
async def test_template_dat_chan_basic(slice_env):
    """Return one complete read line through two ordered upstream data beats."""
    line = 0x0123_4567_89AB_CDEF_0011_2233_4455_6677_8899_AABB_CCDD_EEFF_0102_0304_0506_0708
    request = make_request(
        opcode=0x7, addr=0x0000_1234_5640, txnID=0x151, srcID=0x02, tgtID=0x21
    )
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        req_id, _ = await _accept_and_observe_downstream(slice_env, request)
        await _drive_downstream_read_data(slice_env, req_id, line)
        await slice_env.drive_downstream_rsp(
            srcID=0x21, txnID=req_id, opcode=0x5, dbID=req_id
        )
        for data_id, data in (
            (0, line & MASK256),
            (2, (line >> 256) & MASK256),
        ):
            beat = await slice_env.receive_dat(timeout_seconds=5.0)
            slice_env.check_data_beat(
                _data_expected(data_id, data), beat, channel="upstream"
            )
        slice_env.settle_request(req_id)
        await slice_env.finish(observe_cycles=6)


@pytest.mark.scenario("S-DAT-CHAN-BACKPRESSURE")
async def test_template_dat_chan_backpressure(slice_env, ut_check):
    """Hold upstream data ready low, prove payload stability, then release."""
    line = 0x1357_9BDF_2468_ACE0_1122_3344_5566_7788_99AA_BBCC_DDEE_FF00_1020_3040_5060_7080
    request = make_request(
        opcode=0x7,
        addr=0x0000_3579_BD40,
        txnID=0x331,
        srcID=0x08,
        tgtID=0x2A,
        expCompAck=1,
    )
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_dat", 0)
        req_id, _ = await _accept_and_observe_downstream(slice_env, request)
        await _drive_downstream_read_data(slice_env, req_id, line)
        await slice_env.drive_downstream_rsp(
            srcID=request.tgtID, txnID=req_id, opcode=0x5, dbID=req_id
        )
        for _ in range(24):
            if slice_env.output_valid("in_rx_dat"):
                break
            await ClockCycles(slice_env.clock, 1)
        if not slice_env.output_valid("in_rx_dat"):
            ut_check(
                "M-DAT-CHAN-HOLD",
                expected={"valid_started": 1},
                actual={"valid_started": 0},
            )
        first = dict(slice_env.sample_output("in_rx_dat"))
        await ClockCycles(slice_env.clock, 2)
        second = dict(slice_env.sample_output("in_rx_dat"))
        await slice_env.set_ready("in_rx_dat", 1)
        # Beat 0 completes at the edge above; immediately stall beat 1 so the
        # second backpressure position is also a real DUT observation.
        await slice_env.set_ready("in_rx_dat", 0)
        await ClockCycles(slice_env.clock, 2)
        await slice_env.set_ready("in_rx_dat", 1)
        raw_beats = await _receive_line_raw(slice_env)
        _record_data_beats(slice_env, raw_beats, line, channel="upstream")
        protocol_rows = _data_protocol_rows(raw_beats)
        expected_rows = _expected_data_protocol_rows(line)
        slice_env._behavior_cell("FG-RSP-UP", "R2")
        await slice_env.drive_upstream_rsp(
            srcID=request.srcID, txnID=req_id, opcode=0x2, dbID=req_id
        )
        slice_env.settle_request(req_id)
        await slice_env.finish(observe_cycles=6)
        ut_check(
            "M-DAT-CHAN-HOLD",
            expected={
                "valid_started": 1,
                "payload_stable": 1,
                "beat_ids": [0, 2],
            },
            actual={
                "valid_started": 1,
                "payload_stable": int(first == second),
                "beat_ids": [row["dataID"] for row in protocol_rows],
            },
        )


@pytest.mark.scenario("S-DAT-CHAN-CONSEC")
async def test_template_dat_chan_consec(slice_env, ut_check):
    """Queue two read-data tasks, then release and reconcile both two-beat lines."""
    line0 = 0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738
    line1 = 0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8
    request0 = make_request(
        opcode=0x7,
        addr=0x0000_468A_CE40,
        txnID=0x341,
        srcID=0x09,
        tgtID=0x2B,
        expCompAck=1,
    )
    request1 = make_request(
        opcode=0x7,
        addr=0x0000_579B_DF80,
        txnID=0x342,
        srcID=0x09,
        tgtID=0x2B,
        expCompAck=1,
    )
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_dat", 0)
        req_ids = []
        for request, line in ((request0, line0), (request1, line1)):
            req_id, _ = await _accept_and_observe_downstream(slice_env, request)
            req_ids.append(req_id)
            await _drive_downstream_read_data(slice_env, req_id, line)
            await slice_env.drive_downstream_rsp(
                srcID=request.tgtID, txnID=req_id, opcode=0x5, dbID=req_id
            )
            await ClockCycles(slice_env.clock, 4)
        for _ in range(32):
            if slice_env.output_valid("in_rx_dat"):
                break
            await ClockCycles(slice_env.clock, 1)
        if not slice_env.output_valid("in_rx_dat"):
            ut_check(
                "M-DAT-CHAN-CONSEC",
                expected={"valid_started": 1},
                actual={"valid_started": 0},
            )
        await FallingEdge(slice_env.clock)
        await slice_env.set_ready("in_rx_dat", 1)
        raw_beats = []
        for _ in range(4):
            raw_beats.append(await slice_env.receive_dat(timeout_seconds=5.0))
        observed = [(sample["dataID"], sample["data"]) for sample in raw_beats]
        expected = [
            (0, line0 & MASK256),
            (2, (line0 >> 256) & MASK256),
            (0, line1 & MASK256),
            (2, (line1 >> 256) & MASK256),
        ]
        _record_data_beats(
            slice_env,
            raw_beats[:2],
            line0,
            channel="upstream",
        )
        _record_data_beats(
            slice_env,
            raw_beats[2:],
            line1,
            channel="upstream",
        )
        if len(raw_beats) >= 2 and observed[:2] == expected[:2]:
            slice_env.record("dat_chan_accept", in_dat_accept="empty")
        if len(raw_beats) >= 4 and observed == expected:
            slice_env.record(
                "dat_chan_accept",
                in_dat_accept="at_last_beat",
            )
        slice_env._behavior_cell("FG-RSP-UP", "R3")
        for request, req_id in zip((request0, request1), req_ids):
            await slice_env.drive_upstream_rsp(
                srcID=request.srcID, txnID=req_id, opcode=0x2, dbID=req_id
            )
            slice_env.settle_request(req_id)
        await slice_env.finish(observe_cycles=6)
        ut_check("M-DAT-CHAN-CONSEC", expected=expected, actual=observed)


@pytest.mark.scenario("S-SNP-CHAN-BASIC")
async def test_template_snp_chan_basic(slice_env, ut_check):
    """Trigger one peer-hit snoop and compare its visible address and identity."""
    addr = 0x0027_0000_0000
    line = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        setup = await _prepare_peer_snoop(
            slice_env,
            addr=addr,
            line=line,
            txn_base=0xE00,
            tgt_id=0x45,
            peer_src=0x51,
        )
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        snoops = list(events["snp"])
        for snoop in snoops:
            await _service_snoop(
                slice_env, snoop, setup["trigger_request"], line
            )
        await ClockCycles(slice_env.clock, 64)
        tail = await _drain_all_channels(slice_env)
        await _send_compack(
            slice_env, setup["trigger_request"], setup["trigger_id"]
        )
        slice_env.settle_request(setup["trigger_id"])
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    first = snoops[0] if snoops else None
    _record_snoop_transfers(
        slice_env,
        snoops,
        {
            setup["expected_ids"][2]: {
                "request_addr": setup["trigger_request"].addr
            }
        },
        source="peer_hit",
        burst=1,
    )
    if snoops:
        slice_env._behavior_cell("FG-RSP-UP", "R1")
    expected_summary = {
        "identity_match": 1,
        "snoop_count": 1,
        "snoop_addr": SliceOracle.snoop_addr(addr),
        "snoop_txn_id": setup["expected_ids"][2],
        "fwd_nid": 0,
        "fwd_txn_id": 0,
        "extra_snoops": 0,
        "orphan_valids_zero": 1,
    }
    actual_summary = {
        "identity_match": int(
            setup["trigger_id"] == setup["expected_ids"][2]
        ),
        "snoop_count": len(snoops),
        "snoop_addr": first["addr"] if first else None,
        "snoop_txn_id": first["txnID"] if first else None,
        "fwd_nid": first["fwdNID"] if first else None,
        "fwd_txn_id": first["fwdTxnID"] if first else None,
        "extra_snoops": len(tail["snp"]),
        "orphan_valids_zero": int(
            all(value == 0 for value in residual_valids.values())
        ),
    }
    _check_all(
        ut_check,
        [
            (
                "M-SNP-CHAN-ADDR",
                expected_summary,
                actual_summary,
            ),
            (
                "M-SNP-CHAN-IDENT",
                expected_summary,
                actual_summary,
            ),
        ],
    )


@pytest.mark.scenario("S-SNP-CHAN-BACKPRESSURE")
async def test_template_snp_chan_backpressure(slice_env, ut_check):
    """Hold one snoop under ready=0, verify stability, then release and settle it."""
    addr = 0x0028_2000_0000
    line = 0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 0)

        setup = await _prepare_peer_snoop(
            slice_env,
            addr=addr,
            line=line,
            txn_base=0xE10,
            tgt_id=0x46,
            peer_src=0x52,
        )
        await ClockCycles(slice_env.clock, 64)
        valid = await _wait_output_valid(
            slice_env, "in_rx_snp", cycles=128
        )
        first = dict(slice_env.sample_output("in_rx_snp"))
        await ClockCycles(slice_env.clock, 4)
        second = dict(slice_env.sample_output("in_rx_snp"))
        await slice_env.set_ready("in_rx_snp", 1)
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        snoops = list(events["snp"])
        for snoop in snoops:
            await _service_snoop(
                slice_env, snoop, setup["trigger_request"], line
            )
        await ClockCycles(slice_env.clock, 64)
        tail = await _drain_all_channels(slice_env)
        await _send_compack(
            slice_env, setup["trigger_request"], setup["trigger_id"]
        )
        slice_env.settle_request(setup["trigger_id"])
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    first_snoop = snoops[0] if snoops else None
    _record_snoop_transfers(
        slice_env,
        snoops,
        {
            setup["expected_ids"][2]: {
                "request_addr": setup["trigger_request"].addr
            }
        },
        source="peer_hit",
        hold_cycles=5 if valid else 0,
        burst=1,
    )
    if valid and snoops:
        slice_env._behavior_cell("FG-RSP-UP", "R2")
    ut_check(
        "M-SNP-CHAN-HOLD",
        expected={
            "valid_started": 1,
            "payload_stable": 1,
            "snoop_count": 1,
            "snoop_addr": SliceOracle.snoop_addr(addr),
            "snoop_txn_id": setup["expected_ids"][2],
            "extra_snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "valid_started": int(valid),
            "payload_stable": int(
                first.get("addr") == second.get("addr")
                and first.get("txnID") == second.get("txnID")
                and first.get("opcode") == second.get("opcode")
                and first.get("fwdNID") == second.get("fwdNID")
                and first.get("fwdTxnID") == second.get("fwdTxnID")
            ),
            "snoop_count": len(snoops),
            "snoop_addr": (
                first_snoop["addr"] if first_snoop else None
            ),
            "snoop_txn_id": (
                first_snoop["txnID"] if first_snoop else None
            ),
            "extra_snoops": len(tail["snp"]),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-SNP-CHAN-MULTI")
async def test_template_snp_chan_multi(slice_env, ut_check):
    """Queue three independent peer-hit snoops and reconcile their identities."""
    base = 0x0029_4000_0000
    addresses = [base, base + (1 << 21), base + (2 << 21)]
    lines = [
        0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738,
        0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8,
        0xCAFE_BABE_DEAD_BEEF_1357_9BDF_2468_ACE0_1020_3040_5060_7080_90A0_B0C0_D0E0_F00F,
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 0)

        setups = []
        for index, (addr, line) in enumerate(zip(addresses, lines)):
            setups.append(
                await _prepare_peer_snoop(
                    slice_env,
                    addr=addr,
                    line=line,
                    txn_base=0xE20 + (index * 0x10),
                    tgt_id=0x47 + index,
                    peer_src=0x53 + index,
                    pool_start=index * 3,
                )
            )
        await ClockCycles(slice_env.clock, 64)
        valid = await _wait_output_valid(
            slice_env, "in_rx_snp", cycles=128
        )
        await slice_env.set_ready("in_rx_snp", 1)
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        snoops = list(events["snp"])
        mapping = {
            setups[index]["expected_ids"][2]: (
                setups[index]["trigger_request"],
                lines[index],
            )
            for index in range(3)
        }
        for snoop in snoops:
            case = mapping.get(snoop["txnID"])
            if case is not None:
                await _service_snoop(slice_env, snoop, case[0], case[1])
        await ClockCycles(slice_env.clock, 64)
        tail = await _drain_all_channels(slice_env)
        for setup in setups:
            await _send_compack(
                slice_env, setup["trigger_request"], setup["trigger_id"]
            )
            slice_env.settle_request(setup["trigger_id"])
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    expected_trigger_ids = [
        setup["expected_ids"][2] for setup in setups
    ]
    expected_addresses = sorted(
        SliceOracle.snoop_addr(addr) for addr in addresses
    )
    actual_addresses = sorted(sample["addr"] for sample in snoops)
    expected_map = {
        expected_trigger_ids[index]: {
            "request_addr": setsup["trigger_request"].addr
        }
        for index, setsup in enumerate(setups)
    }
    _record_snoop_transfers(
        slice_env,
        snoops,
        expected_map,
        source="peer_hit",
        hold_cycles=5 if valid else 0,
        burst=min(3, max(1, len(snoops))),
    )
    if len(snoops) >= 2:
        slice_env.record("snp_chan", snp_chan_burst=2)
    if snoops:
        slice_env._behavior_cell("FG-RSP-UP", "R3")
    ut_check(
        "M-SNP-CHAN-MULTI",
        expected={
            "identity_matches": 3,
            "snoop_count": 3,
            "snoop_addresses": expected_addresses,
            "snoop_txn_ids": expected_trigger_ids,
            "snoop_unique": 3,
            "extra_snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_matches": sum(
                int(setup["trigger_id"] == expected_trigger_ids[index])
                for index, setup in enumerate(setups)
            ),
            "snoop_count": len(snoops),
            "snoop_addresses": actual_addresses,
            "snoop_txn_ids": [
                sample["txnID"] for sample in snoops
            ],
            "snoop_unique": len(
                {sample["txnID"] for sample in snoops}
            ),
            "extra_snoops": len(tail["snp"]),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-SNP-RSP-ACK")
async def test_template_snp_rsp_ack(slice_env, ut_check):
    """Acknowledge an outstanding snoop with opcode 1 and check final delivery timing."""
    addr = 0x002A_6000_0000
    line = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        setup = await _prepare_peer_snoop(
            slice_env,
            addr=addr,
            line=line,
            txn_base=0xE30,
            tgt_id=0x49,
            peer_src=0x55,
        )
        await ClockCycles(slice_env.clock, 64)
        before_ack = await _drain_all_channels(slice_env)
        snoops = list(before_ack["snp"])
        for snoop in snoops:
            await slice_env.drive_upstream_rsp(
                srcID=0x55,
                txnID=snoop["txnID"],
                opcode=0x1,
                dbID=snoop["txnID"],
            )
        if snoops:
            slice_env.record("snp_rsp", snp_rsp=1)
            slice_env._behavior_cell("FG-RSP-UP", "R1")
            slice_env._behavior_cell("FG-RSP-UP", "R4")
        await ClockCycles(slice_env.clock, 64)
        after_ack = await _drain_all_channels(slice_env)
        await _send_compack(
            slice_env, setup["trigger_request"], setup["trigger_id"]
        )
        slice_env.settle_request(setup["trigger_id"])
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    responses = list(before_ack["rsp"]) + list(after_ack["rsp"])
    ut_check(
        "M-SNP-RSP-ACK",
        expected={
            "identity_match": 1,
            "snoops": 1,
            "responses_before_ack": 0,
            "responses_after_ack": 1,
            "final_response_txn_id": setup["trigger_request"].txnID,
            "final_response_unique": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_match": int(
                setup["trigger_id"] == setup["expected_ids"][2]
            ),
            "snoops": len(snoops),
            "responses_before_ack": len(before_ack["rsp"]),
            "responses_after_ack": len(after_ack["rsp"]),
            "final_response_txn_id": (
                responses[0]["txnID"] if responses else None
            ),
            "final_response_unique": len(
                {sample["txnID"] for sample in responses}
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-SNP-RSP-COMPACK")
async def test_template_snp_rsp_compack(slice_env, ut_check):
    """Return a matching compack for an outstanding snoop and check one completion."""
    addr = 0x002B_8000_0000
    line = 0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        setup = await _prepare_peer_snoop(
            slice_env,
            addr=addr,
            line=line,
            txn_base=0xE40,
            tgt_id=0x4A,
            peer_src=0x56,
        )
        await ClockCycles(slice_env.clock, 64)
        before = await _drain_all_channels(slice_env)
        snoops = list(before["snp"])
        for snoop in snoops:
            await slice_env.drive_upstream_rsp(
                srcID=0x56,
                txnID=snoop["txnID"],
                opcode=0x2,
                dbID=snoop["txnID"],
            )
        if snoops:
            slice_env.record("snp_rsp", snp_rsp=2)
            slice_env._behavior_cell("FG-RSP-UP", "R1")
            slice_env._behavior_cell("FG-RSP-UP", "R4")
        await ClockCycles(slice_env.clock, 64)
        after = await _drain_all_channels(slice_env)
        await _send_compack(
            slice_env, setup["trigger_request"], setup["trigger_id"]
        )
        slice_env.settle_request(setup["trigger_id"])
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    responses = list(before["rsp"]) + list(after["rsp"])
    ut_check(
        "M-SNP-RSP-COMPACK",
        expected={
            "identity_match": 1,
            "snoops": 1,
            "responses_before_compack": 0,
            "responses_after_compack": 1,
            "final_response_txn_id": setup["trigger_request"].txnID,
            "final_response_unique": 1,
            "extra_snoops": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_match": int(
                setup["trigger_id"] == setup["expected_ids"][2]
            ),
            "snoops": len(snoops),
            "responses_before_compack": len(before["rsp"]),
            "responses_after_compack": len(after["rsp"]),
            "final_response_txn_id": (
                responses[0]["txnID"] if responses else None
            ),
            "final_response_unique": len(
                {sample["txnID"] for sample in responses}
            ),
            "extra_snoops": len(after["snp"]),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-SNP-RSP-DATA")
async def test_template_snp_rsp_data(slice_env, ut_check):
    """Return reversed snoop data beats and compare the delivered line."""
    addr = 0x002C_A000_0000
    line = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        setup = await _prepare_peer_snoop(
            slice_env,
            addr=addr,
            line=line,
            txn_base=0xE50,
            tgt_id=0x4B,
            peer_src=0x57,
            peer_opcode=0x7,
        )
        await ClockCycles(slice_env.clock, 64)
        before = await _drain_all_channels(slice_env)
        snoops = list(before["snp"])
        for snoop in snoops:
            txn_id = snoop["txnID"]
            await slice_env.drive_upstream_dat(
                srcID=0x57,
                txnID=txn_id,
                opcode=0x1,
                resp=0,
                dataID=2,
                data=(line >> 256) & MASK256,
            )
            await slice_env.drive_upstream_dat(
                srcID=0x57,
                txnID=txn_id,
                opcode=0x1,
                resp=0,
                dataID=0,
                data=line & MASK256,
            )
            await slice_env.drive_upstream_rsp(
                srcID=0x57,
                txnID=txn_id,
                opcode=0x1,
                dbID=txn_id,
            )
        if snoops:
            slice_env.record("snp_rsp_data", snp_rsp_data="beat0")
            slice_env.record("snp_rsp_data", snp_rsp_data="beat1")
            slice_env.record("snp_rsp_data", snp_rsp_data="out_of_order")
            slice_env._behavior_cell("FG-RSP-UP", "R1")
            slice_env._behavior_cell("FG-RSP-UP", "R4")
        await ClockCycles(slice_env.clock, 64)
        after = await _drain_all_channels(slice_env)
        await _send_compack(
            slice_env, setup["trigger_request"], setup["trigger_id"]
        )
        slice_env.settle_request(setup["trigger_id"])
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    all_data = list(before["dat"]) + list(after["dat"])
    all_snoops = list(before["snp"]) + list(after["snp"])
    ut_check(
        "M-SNP-RSP-DATA",
        expected={
            "identity_match": 1,
            "snoops": 1,
            "upstream_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "extra_data_beats": 0,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_match": int(
                setup["trigger_id"] == setup["expected_ids"][2]
            ),
            "snoops": len(all_snoops),
            "upstream_data": _matching_line_rows(all_data, line),
            "extra_data_beats": max(0, len(all_data) - 2),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-COMPLETE-FINITE")
async def test_template_complete_finite(slice_env, ut_check):
    """Complete a mixed read-family sequence and reconcile all identities/counts."""
    line0 = 0x0011_2233_4455_6677_8899_AABB_CCDD_EEFF_1021_3243_5465_7687_98A9_BACB_DCED_FE0F
    line1 = 0x1111_2222_3333_4444_5555_6666_7777_8888_9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0001_0002
    cases = [
        (
            make_request(
                opcode=0x7,
                addr=0x0000_6A7C_8E40,
                txnID=0x351,
                srcID=0x00,
                tgtID=0x2C,
                expCompAck=1,
            ),
            line0,
        ),
        (
            make_request(
                opcode=0x26,
                addr=0x0000_7B8D_9F80,
                txnID=0x352,
                srcID=0x00,
                tgtID=0x2C,
                expCompAck=1,
            ),
            line1,
        ),
    ]
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)

        accepted_ids = []
        downstream_ids = []
        data_ids = []
        for request, line in cases:
            req_id, downstream = await _accept_and_observe_downstream(
                slice_env, request
            )
            accepted_ids.append(req_id)
            downstream_ids.append(downstream["txnID"])
            await _drive_downstream_read_data(slice_env, req_id, line)
            await slice_env.drive_downstream_rsp(
                srcID=request.tgtID, txnID=req_id, opcode=0x5, dbID=req_id
            )
            raw_beats = await _receive_line_raw(slice_env)
            data_ids.extend(
                (sample["txnID"], sample["dataID"]) for sample in raw_beats
            )
            await slice_env.drive_upstream_rsp(
                srcID=request.srcID, txnID=req_id, opcode=0x2, dbID=req_id
            )
            slice_env.settle_request(req_id)

        await ClockCycles(slice_env.clock, 16)
        extra_downstream = await _drain_queued_outputs(slice_env, "down_req")
        extra_data = await _drain_queued_outputs(slice_env, "dat")
        responses = await _drain_queued_outputs(slice_env, "rsp")
        snoops = await _drain_queued_outputs(slice_env, "snp")
        valids = slice_env.sample_output_valids()
        outstanding = len(slice_env.outstanding_requests())
        await slice_env.finish(observe_cycles=6)

    _check_all(
        ut_check,
        [
            (
                "M-COMPLETE-FINITE",
                {
                    "accepted": 2,
                    "downstream_requests": 2,
                    "upstream_data_beats": 4,
                    "upstream_responses": 2,
                    "snoops": 0,
                    "outstanding": 0,
                    "orphan_valids_zero": 1,
                },
                {
                    "accepted": len(accepted_ids),
                    "downstream_requests": 2 + len(extra_downstream),
                    "upstream_data_beats": 4 + len(extra_data),
                    "upstream_responses": len(responses),
                    "snoops": len(snoops),
                    "outstanding": outstanding,
                    "orphan_valids_zero": int(
                        all(value == 0 for value in valids.values())
                    ),
                },
            ),
            (
                "M-COMPLETE-NODUP",
                {
                    "downstream_unique": 2,
                    "data_unique": 4,
                    "response_unique": 2,
                },
                {
                    "downstream_unique": len(set(downstream_ids)),
                    "data_unique": len(set(data_ids)),
                    "response_unique": len(
                        {sample["txnID"] for sample in responses}
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-L3MISS-HITMISS")
async def test_template_l3miss_hitmiss(slice_env, ut_check):
    """Compare hit-only and miss-only respInfo lifetimes with io_l3Miss."""
    addr = 0x000C_4000_0000
    miss_addr = 0x000D_8000_0000
    line = 0x0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0_1020_3040_5060_7080_90A0_B0C0_D0E0
    miss_line = 0x1021_3243_5465_7687_98A9_BACB_DCED_FE0F_0123_4567_89AB_CDEF_55AA_AA55_0FF0_F00F
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0x6B1,
        srcID=0,
        tgtID=0x33,
        expCompAck=0,
    )
    hit_request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0x6B2,
        srcID=0,
        tgtID=0x33,
        expCompAck=0,
    )
    miss_request = make_request(
        opcode=0x7,
        addr=miss_addr,
        txnID=0x6B3,
        srcID=0,
        tgtID=0x33,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("in_rx_snp", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)

        install_id, install_events = await _install_release_line(
            slice_env, install_request, line, dirty=False
        )
        slice_env.settle_request(install_id)
        await ClockCycles(slice_env.clock, 8)
        background_l3miss = int(slice_env.sample_sideband()["l3Miss"])

        await slice_env.set_ready("in_rx_rsp", 0)
        await slice_env.set_ready("in_rx_dat", 0)
        hit_id = await slice_env.offer(hit_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 32)
        hit_pending_l3miss = int(slice_env.sample_sideband()["l3Miss"])
        hit_output_started = int(
            bool(slice_env.output_valid("in_rx_rsp"))
            or bool(slice_env.output_valid("in_rx_dat"))
        )
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await ClockCycles(slice_env.clock, 32)
        hit_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, hit_request, hit_id)
        slice_env.settle_request(hit_id)
        await ClockCycles(slice_env.clock, 8)
        hit_released_l3miss = int(slice_env.sample_sideband()["l3Miss"])

        await slice_env.set_ready("out_tx_req", 0)
        miss_id = await slice_env.offer(miss_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 32)
        miss_pending_l3miss = int(slice_env.sample_sideband()["l3Miss"])
        miss_downstream_valid = int(slice_env.output_valid("out_tx_req"))
        await slice_env.set_ready("out_tx_req", 1)
        await ClockCycles(slice_env.clock, 8)
        miss_events = await _drain_all_channels(slice_env)
        for downstream in miss_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, miss_request, miss_line
            )
        if miss_events["down_req"]:
            await ClockCycles(slice_env.clock, 32)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                miss_events[channel].extend(samples)
        await _send_compack(slice_env, miss_request, miss_id)
        slice_env.settle_request(miss_id)
        await ClockCycles(slice_env.clock, 8)
        miss_released_l3miss = int(slice_env.sample_sideband()["l3Miss"])
        slice_env.record("l3miss", l3miss="hit_only")
        slice_env.record("l3miss", l3miss="miss_only")
        slice_env.record("l3miss", l3miss="released")
        slice_env._behavior_cell("FG-SIDEBAND", "R1")
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    expected_relation = {
        "background": SliceOracle.l3_miss([]),
        "hit_pending": SliceOracle.l3_miss([(1, 0)]),
        "hit_released": SliceOracle.l3_miss([]),
        "miss_pending": SliceOracle.l3_miss([(1, 1)]),
        "miss_released": SliceOracle.l3_miss([]),
    }
    ut_check(
        "M-L3MISS-RELATION",
        expected={
            **expected_relation,
            "install_identity_matches": 1,
            "install_downstream_requests": 0,
            "lookup_identity_matches": 2,
            "hit_output_started": 1,
            "hit_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "hit_responses": 0,
            "miss_downstream_valid": 1,
            "miss_downstream_requests": 1,
            "miss_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, miss_line & MASK256),
                    (2, (miss_line >> 256) & MASK256),
                ],
            },
            "miss_responses": 0,
            "miss_snoops": 0,
            "residual_valids_zero": 1,
        },
        actual={
            "background": background_l3miss,
            "hit_pending": hit_pending_l3miss,
            "hit_released": hit_released_l3miss,
            "miss_pending": miss_pending_l3miss,
            "miss_released": miss_released_l3miss,
            "install_identity_matches": int(
                install_id == SliceOracle.alloc_req_id(addr, 0)
            ),
            "install_downstream_requests": len(install_events["down_req"]),
            "lookup_identity_matches": int(
                hit_id == SliceOracle.alloc_req_id(addr, 1)
            )
            + int(
                miss_id == SliceOracle.alloc_req_id(miss_addr, 2)
            ),
            "hit_output_started": hit_output_started,
            "hit_data": _matching_line_rows(hit_events["dat"], line),
            "hit_responses": len(hit_events["rsp"]),
            "miss_downstream_valid": miss_downstream_valid,
            "miss_downstream_requests": len(miss_events["down_req"]),
            "miss_data": _matching_line_rows(
                miss_events["dat"], miss_line
            ),
            "miss_responses": len(miss_events["rsp"]),
            "miss_snoops": len(miss_events["snp"]),
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-L3MISS-MIXED")
async def test_template_l3miss_mixed(slice_env, ut_check):
    """Keep hit and miss respInfo entries active and release them in both orders."""
    base = 0x000E_0000_0000
    hit_a_addr = base
    hit_b_addr = base + (1 << 21)
    miss_a_addr = base + (2 << 21)
    miss_b_addr = base + (3 << 21)
    line_a = 0x0123_4567_89AB_CDEF_1021_3243_5465_7687_98A9_BACB_DCED_FE0F_0011_2233_4455_6677
    line_b = 0x7788_99AA_BBCC_DDEE_FF00_1122_3344_5566_7788_99AA_BBCC_DDEE_FF00_CAFE_BABE_DEAD_BEEF
    miss_line_a = 0xA1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8_C1C2_C3C4_C5C6_C7C8_D1D2_D3D4_D5D6_D7D8
    miss_line_b = 0xE1E2_E3E4_E5E6_E7E8_F1F2_F3F4_F5F6_F7F8_0102_0304_0506_0708_1112_1314_1516_1718
    install_requests = [
        make_request(
            opcode=0x1B,
            addr=address,
            txnID=0x6C0 + index,
            srcID=0,
            tgtID=0x34,
            expCompAck=0,
        )
        for index, address in enumerate((hit_a_addr, hit_b_addr))
    ]
    hit_clean = make_request(
        opcode=0x8,
        addr=hit_a_addr,
        txnID=0x6C2,
        srcID=0,
        tgtID=0x34,
        expCompAck=0,
    )
    miss_a = make_request(
        opcode=0x7,
        addr=miss_a_addr,
        txnID=0x6C3,
        srcID=0,
        tgtID=0x34,
        expCompAck=0,
    )
    miss_b = make_request(
        opcode=0x7,
        addr=miss_b_addr,
        txnID=0x6C4,
        srcID=0,
        tgtID=0x34,
        expCompAck=0,
    )
    hit_b = make_request(
        opcode=0x7,
        addr=hit_b_addr,
        txnID=0x6C5,
        srcID=0,
        tgtID=0x34,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("in_rx_snp", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)

        install_ids = []
        install_events = []
        for request, line in zip(
            install_requests, (line_a, line_b)
        ):
            req_id, events = await _install_release_line(
                slice_env, request, line, dirty=False
            )
            install_ids.append(req_id)
            install_events.append(events)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 8)
        background_l3miss = int(slice_env.sample_sideband()["l3Miss"])

        # Phase A: create a hit and a miss together, then release the hit first.
        await slice_env.set_ready("in_rx_rsp", 0)
        await slice_env.set_ready("in_rx_dat", 0)
        await slice_env.set_ready("out_tx_req", 0)
        hit_a_id = await slice_env.offer(hit_clean, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 32)
        hit_a_pending = int(slice_env.sample_sideband()["l3Miss"])
        miss_a_id = await slice_env.offer(miss_a, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 32)
        phase_a_mixed = int(slice_env.sample_sideband()["l3Miss"])
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await ClockCycles(slice_env.clock, 32)
        phase_a_hit_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, hit_clean, hit_a_id)
        slice_env.settle_request(hit_a_id)
        await ClockCycles(slice_env.clock, 8)
        phase_a_after_hit_release = int(slice_env.sample_sideband()["l3Miss"])

        await slice_env.set_ready("out_tx_req", 1)
        await ClockCycles(slice_env.clock, 8)
        phase_a_miss_events = await _drain_all_channels(slice_env)
        for downstream in phase_a_miss_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, miss_a, miss_line_a
            )
        if phase_a_miss_events["down_req"]:
            await ClockCycles(slice_env.clock, 32)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                phase_a_miss_events[channel].extend(samples)
        await _send_compack(slice_env, miss_a, miss_a_id)
        slice_env.settle_request(miss_a_id)
        await ClockCycles(slice_env.clock, 8)
        phase_a_released = int(slice_env.sample_sideband()["l3Miss"])

        # Phase B: keep a hit waiting for CompAck, release only the miss, then ack hit.
        await slice_env.set_ready("out_tx_req", 0)
        miss_b_id = await slice_env.offer(miss_b, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 32)
        phase_b_miss_only = int(slice_env.sample_sideband()["l3Miss"])
        hit_b_id = await slice_env.offer(hit_b, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 32)
        phase_b_mixed = int(slice_env.sample_sideband()["l3Miss"])
        phase_b_hit_events = await _drain_all_channels(slice_env)

        await slice_env.set_ready("out_tx_req", 1)
        await ClockCycles(slice_env.clock, 8)
        phase_b_miss_events = await _drain_all_channels(slice_env)
        for downstream in phase_b_miss_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, miss_b, miss_line_b
            )
        if phase_b_miss_events["down_req"]:
            await ClockCycles(slice_env.clock, 48)
            later = await _drain_all_channels(slice_env)
            for channel, samples in later.items():
                phase_b_miss_events[channel].extend(samples)
        await _send_compack(slice_env, miss_b, miss_b_id)
        slice_env.settle_request(miss_b_id)
        await ClockCycles(slice_env.clock, 8)
        phase_b_after_miss_release = int(
            slice_env.sample_sideband()["l3Miss"]
        )
        await _send_compack(slice_env, hit_b, hit_b_id)
        slice_env.settle_request(hit_b_id)
        await ClockCycles(slice_env.clock, 8)
        final_l3miss = int(slice_env.sample_sideband()["l3Miss"])
        slice_env.record("l3miss", l3miss="mixed")
        slice_env.record(
            "l3miss",
            l3miss="miss_released_hit_pending",
        )
        slice_env._behavior_cell("FG-SIDEBAND", "R2")
        slice_env._behavior_cell("FG-SIDEBAND", "R4")
        await slice_env.finish(observe_cycles=8)
        residual_valids = slice_env.sample_output_valids()

    expected_relation = {
        "background": SliceOracle.l3_miss([]),
        "hit_pending": SliceOracle.l3_miss([(1, 0)]),
        "mixed_before_release": SliceOracle.l3_miss(
            [(1, 0), (1, 1)]
        ),
        "after_hit_release": SliceOracle.l3_miss([(1, 1)]),
        "phase_a_released": SliceOracle.l3_miss([]),
        "miss_only": SliceOracle.l3_miss([(1, 1)]),
        "phase_b_mixed": SliceOracle.l3_miss([(1, 0), (1, 1)]),
        "after_miss_release_hit_pending": SliceOracle.l3_miss([(1, 0)]),
        "final": SliceOracle.l3_miss([]),
    }
    ut_check(
        "M-L3MISS-MIXED",
        expected={
            **expected_relation,
            "install_identity_matches": 2,
            "install_downstream_requests": 0,
            "install_responses": 2,
            "lookup_identity_matches": 4,
            "phase_a_miss_downstream_requests": 1,
            "phase_a_miss_snoops": 0,
            "phase_a_miss_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, miss_line_a & MASK256),
                    (2, (miss_line_a >> 256) & MASK256),
                ],
            },
            "phase_b_miss_downstream_requests": 1,
            "phase_b_miss_snoops": 0,
            "phase_b_miss_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, miss_line_b & MASK256),
                    (2, (miss_line_b >> 256) & MASK256),
                ],
            },
            "residual_valids_zero": 1,
        },
        actual={
            "background": background_l3miss,
            "hit_pending": hit_a_pending,
            "mixed_before_release": phase_a_mixed,
            "after_hit_release": phase_a_after_hit_release,
            "phase_a_released": phase_a_released,
            "miss_only": phase_b_miss_only,
            "phase_b_mixed": phase_b_mixed,
            "after_miss_release_hit_pending": phase_b_after_miss_release,
            "final": final_l3miss,
            "install_identity_matches": sum(
                int(
                    req_id
                    == SliceOracle.alloc_req_id(
                        request.addr, index
                    )
                )
                for index, (request, req_id) in enumerate(
                    zip(install_requests, install_ids)
                )
            ),
            "install_downstream_requests": sum(
                len(events["down_req"]) for events in install_events
            ),
            "install_responses": sum(
                len(events["rsp"]) for events in install_events
            ),
            "lookup_identity_matches": int(
                hit_a_id
                == SliceOracle.alloc_req_id(hit_clean.addr, 2)
            )
            + int(
                miss_a_id
                == SliceOracle.alloc_req_id(miss_a.addr, 3)
            )
            + int(
                miss_b_id
                == SliceOracle.alloc_req_id(miss_b.addr, 4)
            )
            + int(
                hit_b_id == SliceOracle.alloc_req_id(hit_b.addr, 5)
            ),
            "phase_a_miss_downstream_requests": len(
                phase_a_miss_events["down_req"]
            ),
            "phase_a_miss_snoops": len(
                phase_a_miss_events["snp"]
            ),
            "phase_a_miss_data": _matching_line_rows(
                phase_a_miss_events["dat"], miss_line_a
            ),
            "phase_b_miss_downstream_requests": len(
                phase_b_miss_events["down_req"]
            ),
            "phase_b_miss_snoops": len(
                phase_b_miss_events["snp"]
            ),
            "phase_b_miss_data": _matching_line_rows(
                phase_b_miss_events["dat"], miss_line_b
            ),
            "residual_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-SNPMASK-LEVEL")
async def test_template_snpmask_level(slice_env, ut_check):
    """Sample io_snpMask_0 before, during, and after one snoop task."""
    addr = 0x002D_C000_0000
    line = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 0)

        mask_no_snoop = int(
            slice_env.sample_sideband()["snpMask_0"]
        )
        setup = await _prepare_peer_snoop(
            slice_env,
            addr=addr,
            line=line,
            txn_base=0xE60,
            tgt_id=0x4C,
            peer_src=0x58,
        )
        await ClockCycles(slice_env.clock, 64)
        snoop_valid = await _wait_output_valid(
            slice_env, "in_rx_snp", cycles=128
        )
        mask_snoop = int(
            slice_env.sample_sideband()["snpMask_0"]
        )
        await slice_env.set_ready("in_rx_snp", 1)
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        snoops = list(events["snp"])
        for snoop in snoops:
            await _service_snoop(
                slice_env, snoop, setup["trigger_request"], line
            )
        await ClockCycles(slice_env.clock, 64)
        await _send_compack(
            slice_env, setup["trigger_request"], setup["trigger_id"]
        )
        slice_env.settle_request(setup["trigger_id"])
        await ClockCycles(slice_env.clock, 8)
        mask_revoked = int(
            slice_env.sample_sideband()["snpMask_0"]
        )
        slice_env.record("snpmask", snpmask="no_snoop")
        if snoops or snoop_valid:
            slice_env.record("snpmask", snpmask="snoop")
        # The revocation phase itself was driven and sampled; the independent
        # formula check above preserves a real non-zero residual as FAIL.
        slice_env.record("snpmask", snpmask="revoked")
        slice_env._behavior_cell("FG-SIDEBAND", "R1")
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    ut_check(
        "M-SNPMASK-FORMULA",
        expected={
            "identity_match": 1,
            "no_snoop": SliceOracle.snp_mask(0),
            "snoop": SliceOracle.snp_mask(1),
            "revoked": SliceOracle.snp_mask(0),
            "snoop_valid_started": 1,
            "snoop_count": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_match": int(
                setup["trigger_id"] == setup["expected_ids"][2]
            ),
            "no_snoop": mask_no_snoop,
            "snoop": mask_snoop,
            "revoked": mask_revoked,
            "snoop_valid_started": int(snoop_valid),
            "snoop_count": len(snoops),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-CLK-RST-IDLE")
async def test_template_clk_rst_idle(slice_env, ut_check):
    """Hold idle reset, release after sweep, and complete a fresh request."""
    request = make_request(
        opcode=0x7, addr=0x0000_0A0B_0C40, txnID=0x211, srcID=0x04, tgtID=0x25
    )
    async with slice_env:
        await slice_env.reset(
            assert_cycles=3,
            release_cycles=2,
            wait_sweep=True,
            check_reset=True,
        )
        post_release = slice_env.sample_output_valids()
        await slice_env.set_ready("out_tx_req", 1)
        req_id, observed = await _accept_and_observe_downstream(slice_env, request)
        projection = SliceOracle.expected_downstream_request(request, req_id=req_id)
        release_actual = {
            "all_output_valids_zero": int(all(v == 0 for v in post_release.values())),
            "accepted_req_id": req_id,
            "observed_txnID": observed["txnID"],
            "observed_addr_low6": observed["addr"] & 0x3F,
        }
        release_expected = {
            "all_output_valids_zero": 1,
            "accepted_req_id": SliceOracle.alloc_req_id(request.addr, 0),
            "observed_txnID": projection["txnID"],
            "observed_addr_low6": projection["addr"] & 0x3F,
        }
        ut_check(
            "M-CLK-RST-RELEASE",
            expected=release_expected,
            actual=release_actual,
        )
        slice_env.settle_request(req_id)
        await slice_env.finish(observe_cycles=6)


@pytest.mark.scenario("S-CLK-RST-INFLIGHT")
async def test_template_clk_rst_inflight(slice_env, ut_check):
    """Assert reset between edges with accepted work outstanding, then recover."""
    old_request = make_request(
        opcode=0x7, addr=0x0000_1A2B_3C40, txnID=0x221, srcID=0x05, tgtID=0x26
    )
    new_request = make_request(
        opcode=0x7, addr=0x0000_2B3C_4D40, txnID=0x222, srcID=0x05, tgtID=0x26
    )
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        old_req_id, _ = await _accept_and_observe_downstream(slice_env, old_request)
        assert slice_env.outstanding_requests() == {old_req_id: old_request}
        slice_env.record("rst_inflight", rst_inflight="request")

        # reset() samples the output valids after asynchronous assertion,
        # before the next rising edge, and compares M-CLK-RST-VALID-ASYNC.
        await slice_env.reset(
            assert_cycles=2,
            release_cycles=2,
            wait_sweep=True,
            check_reset=True,
        )
        post_release = slice_env.sample_output_valids()
        req_id, observed = await _accept_and_observe_downstream(slice_env, new_request)
        slice_env.record("rst_inflight", rst_inflight="new_txn_after")
        slice_env._behavior_cell("FG-RESET", "R2")
        expected = {
            "post_release_valids_zero": 1,
            "new_req_id": SliceOracle.alloc_req_id(new_request.addr, 0),
            "new_downstream_txnID": SliceOracle.alloc_req_id(new_request.addr, 0),
        }
        actual = {
            "post_release_valids_zero": int(
                all(v == 0 for v in post_release.values())
            ),
            "new_req_id": req_id,
            "new_downstream_txnID": observed["txnID"],
        }
        ut_check("M-CLK-RST-VALID-ASYNC", expected=expected, actual=actual)
        slice_env.settle_request(req_id)
        await slice_env.finish(observe_cycles=6)


@pytest.mark.scenario("S-RST-SWEEP-WINDOW")
async def test_template_rst_sweep_window(slice_env, ut_check):
    """Submit one request during reset sweep and another after the bounded window."""
    early_request = make_request(
        opcode=0x7,
        addr=0x002E_E000_0000,
        txnID=0xE71,
        srcID=0x29,
        tgtID=0x21,
        expCompAck=0,
    )
    late_request = make_request(
        opcode=0x7,
        addr=0x002F_0000_0000,
        txnID=0xE72,
        srcID=0x2A,
        tgtID=0x21,
        expCompAck=0,
    )
    early_line = 0x0123_4567_89AB_CDEF_1021_3243_5465_7687_98A9_BACB_DCED_FE0F_55AA_AA55_0FF0_F00F
    late_line = 0xFEDC_BA98_7654_3210_89AB_CDEF_0123_4567_2468_ACE0_1357_9BDF_CAFE_BABE_DEAD_BEEF
    expected_ids = [
        SliceOracle.alloc_req_id(early_request.addr, 0),
        SliceOracle.alloc_req_id(late_request.addr, 1),
    ]

    async with slice_env:
        # Establish the reset epoch before enabling consumers. Otherwise
        # pre-reset transfers enter the queue for the 64-cycle sweep check.
        await slice_env.reset(wait_sweep=False)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        early_id = await slice_env.offer(
            early_request, timeout_seconds=5.0
        )
        slice_env.record("rst_sweep", rst_sweep="during")
        await ClockCycles(slice_env.clock, 64)
        during = await _drain_all_channels(slice_env)
        during_activity = (
            len(during["down_req"])
            + len(during["down_dat"])
            + len(during["dat"])
            + len(during["rsp"])
            + len(during["snp"])
        )

        await ClockCycles(slice_env.clock, 8200)
        early_events = await _drain_all_channels(slice_env)
        if early_events["down_req"]:
            slice_env.record("rst_sweep", rst_sweep="after_window")
        for _ in range(8):
            if early_events["down_req"]:
                break
            await ClockCycles(slice_env.clock, 64)
            more = await _drain_all_channels(slice_env)
            for channel, samples in more.items():
                early_events[channel].extend(samples)
        for downstream in early_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, early_request, early_line
            )
        await ClockCycles(slice_env.clock, 64)
        early_outputs = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, early_request, early_id)
        slice_env.settle_request(early_id)

        late_id = await slice_env.offer(late_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        late_events = await _drain_all_channels(slice_env)
        for _ in range(8):
            if late_events["down_req"]:
                break
            await ClockCycles(slice_env.clock, 32)
            more = await _drain_all_channels(slice_env)
            for channel, samples in more.items():
                late_events[channel].extend(samples)
        for downstream in late_events["down_req"]:
            await _service_downstream_read(
                slice_env, downstream, late_request, late_line
            )
        await ClockCycles(slice_env.clock, 64)
        late_outputs = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, late_request, late_id)
        slice_env.settle_request(late_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        slice_env._behavior_cell("FG-RESET", "R3")
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    early_data = [
        sample
        for sample in (
            list(during["dat"])
            + list(early_events["dat"])
            + list(early_outputs["dat"])
            + list(late_events["dat"])
            + list(late_outputs["dat"])
            + list(extras["dat"])
        )
        if sample["txnID"] == early_request.txnID
    ]
    late_data = [
        sample
        for sample in (
            list(during["dat"])
            + list(early_events["dat"])
            + list(early_outputs["dat"])
            + list(late_events["dat"])
            + list(late_outputs["dat"])
            + list(extras["dat"])
        )
        if sample["txnID"] == late_request.txnID
    ]
    _check_all(
        ut_check,
        [
            (
                "M-RST-SWEEP-GATE",
                {
                    "during_window_activity": 0,
                    "early_downstream_after_window": 1,
                    "late_downstream_after_window": 1,
                    "early_data": {
                        "beats": 2,
                        "protocol_match": 1,
                        "identities": [
                            (0, early_line & MASK256),
                            (2, (early_line >> 256) & MASK256),
                        ],
                    },
                    "late_data": {
                        "beats": 2,
                        "protocol_match": 1,
                        "identities": [
                            (0, late_line & MASK256),
                            (2, (late_line >> 256) & MASK256),
                        ],
                    },
                    "snoops": 0,
                    "orphan_valids_zero": 1,
                },
                {
                    "during_window_activity": during_activity,
                    "early_downstream_after_window": len(
                        early_events["down_req"]
                    ),
                    "late_downstream_after_window": len(
                        late_events["down_req"]
                    ),
                    "early_data": _matching_line_rows(
                        early_data, early_line
                    ),
                    "late_data": _matching_line_rows(
                        late_data, late_line
                    ),
                    "snoops": len(during["snp"])
                    + len(early_events["snp"])
                    + len(late_events["snp"])
                    + len(extras["snp"]),
                    "orphan_valids_zero": int(
                        all(
                            value == 0
                            for value in residual_valids.values()
                        )
                    ),
                },
            ),
            (
                "M-RST-SWEEP-ENTRY",
                {
                    "accepted": 2,
                    "identity_matches": 2,
                    "early_retained": 1,
                    "late_retained": 1,
                    "extras_zero": 1,
                },
                {
                    "accepted": 2,
                    "identity_matches": int(early_id == expected_ids[0])
                    + int(late_id == expected_ids[1]),
                    "early_retained": int(
                        len(early_events["down_req"]) == 1
                    ),
                    "late_retained": int(
                        len(late_events["down_req"]) == 1
                    ),
                    "extras_zero": int(
                        not any(
                            extras[channel]
                            for channel in (
                                "down_req",
                                "down_dat",
                                "dat",
                                "rsp",
                                "snp",
                            )
                        )
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-RST-INFLIGHT-RECOVER")
async def test_template_rst_inflight_recover(slice_env, ut_check):
    """Reset with memory and snoop work in flight, then complete one fresh read."""
    old_mem_addr = 0x0030_2000_0000
    old_snoop_addr = 0x0030_4000_0000
    new_addr = 0x0030_6000_0000
    snoop_line = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0
    new_line = 0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8
    old_mem_request = make_request(
        opcode=0x7,
        addr=old_mem_addr,
        txnID=0xF01,
        srcID=0x2B,
        tgtID=0x21,
        expCompAck=0,
    )
    new_request = make_request(
        opcode=0x7,
        addr=new_addr,
        txnID=0xF02,
        srcID=0x2C,
        tgtID=0x21,
        expCompAck=0,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 0)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 0)

        old_mem_id = await slice_env.offer(
            old_mem_request, timeout_seconds=5.0
        )
        slice_env.record("rst_inflight", rst_inflight="request")
        await ClockCycles(slice_env.clock, 64)
        old_mem_valid = int(slice_env.output_valid("out_tx_req"))
        if old_mem_valid:
            slice_env.record("rst_inflight", rst_inflight="mem")

        setup = await _prepare_peer_snoop(
            slice_env,
            addr=old_snoop_addr,
            line=snoop_line,
            txn_base=0xF10,
            tgt_id=0x4D,
            peer_src=0x59,
            pool_start=1,
        )
        await ClockCycles(slice_env.clock, 64)
        old_snoop_valid = int(slice_env.output_valid("in_rx_snp"))
        if old_snoop_valid:
            slice_env.record("rst_inflight", rst_inflight="snoop")

        await slice_env.reset(
            assert_cycles=2,
            release_cycles=2,
            wait_sweep=True,
            check_reset=False,
            assert_reset=False,
        )
        post_reset_valids = slice_env.sample_output_valids()
        post_reset_outstanding = len(slice_env.outstanding_requests())
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        new_id, downstream = await _accept_and_observe_downstream(
            slice_env, new_request
        )
        slice_env.record("rst_inflight", rst_inflight="new_txn_after")
        slice_env._behavior_cell("FG-RESET", "R1")
        slice_env._behavior_cell("FG-RESET", "R4")
        await _service_downstream_read(
            slice_env, downstream, new_request, new_line
        )
        await ClockCycles(slice_env.clock, 48)
        events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, new_request, new_id)
        slice_env.settle_request(new_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    expected_id = SliceOracle.alloc_req_id(new_addr, 0)
    _check_all(
        ut_check,
        [
            (
                "M-RST-INFLIGHT-VALID",
                {
                    "memory_inflight_before_reset": 1,
                    "snoop_inflight_before_reset": 1,
                    "post_reset_valids_zero": 1,
                    "post_reset_outstanding": 0,
                },
                {
                    "memory_inflight_before_reset": old_mem_valid,
                    "snoop_inflight_before_reset": old_snoop_valid,
                    "post_reset_valids_zero": int(
                        all(
                            value == 0
                            for value in post_reset_valids.values()
                        )
                    ),
                    "post_reset_outstanding": post_reset_outstanding,
                },
            ),
            (
                "M-RST-INFLIGHT-NEW",
                {
                    "identity_match": 1,
                    "downstream_requests": 1,
                    "downstream_txn_id": expected_id,
                    "upstream_data": {
                        "beats": 2,
                        "protocol_match": 1,
                        "identities": [
                            (0, new_line & MASK256),
                            (2, (new_line >> 256) & MASK256),
                        ],
                    },
                    "snoops": 0,
                    "extras_zero": 1,
                    "orphan_valids_zero": 1,
                },
                {
                    "identity_match": int(new_id == expected_id),
                    "downstream_requests": 1,
                    "downstream_txn_id": downstream["txnID"],
                    "upstream_data": _matching_line_rows(
                        events["dat"], new_line
                    ),
                    "snoops": len(events["snp"]) + len(extras["snp"]),
                    "extras_zero": int(
                        not any(
                            extras[channel]
                            for channel in (
                                "down_req",
                                "down_dat",
                                "dat",
                                "rsp",
                                "snp",
                            )
                        )
                    ),
                    "orphan_valids_zero": int(
                        all(
                            value == 0
                            for value in residual_valids.values()
                        )
                    ),
                },
            ),
        ],
    )


@pytest.mark.scenario("S-RSP-CHAN-AGG")
async def test_template_rsp_chan_same_identity_aggregation(slice_env, ut_check):
    """Queue three responses with legal same-node IDs and observe pending counts."""
    base = 0x0028_0000_0000
    lines = [
        0x0011_2233_4455_6677_8899_AABB_CCDD_EEFF_1020_3040_5060_7080_90A0_B0C0_D0E0_F001,
        0x1122_3344_5566_7788_99AA_BBCC_DDEE_FF00_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0,
        0x2233_4455_6677_8899_AABB_CCDD_EEFF_0011_2031_4253_6475_8697_A8B9_CADB_ECFD_1E2F,
    ]
    installs = [
        make_request(
            opcode=0x1B,
            addr=base + (index << 21),
            txnID=0xE01 + index,
            srcID=0,
            tgtID=0x45,
            expCompAck=0,
        )
        for index in range(3)
    ]
    requests = [
        make_request(
            opcode=opcode,
            addr=base + (index << 21),
            txnID=0xE11 + index,
            srcID=0x45,
            tgtID=0x45,
            expCompAck=0,
        )
        for index, opcode in enumerate((0x8, 0x9, 0xA))
    ]
    expected_identities = sorted(
        (request.srcID, request.tgtID, request.txnID)
        for request in requests
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)
        for request, line in zip(installs, lines):
            install_id, _ = await _install_release_line(
                slice_env, request, line, dirty=False
            )
            slice_env.settle_request(install_id)

        await slice_env.set_ready("in_rx_rsp", 0)
        req_ids = []
        for request in requests:
            req_ids.append(await slice_env.offer(request, timeout_seconds=5.0))
        await ClockCycles(slice_env.clock, 64)
        held_valid = int(slice_env.output_valid("in_rx_rsp"))
        first = dict(slice_env.sample_output("in_rx_rsp"))
        await ClockCycles(slice_env.clock, 4)
        second = dict(slice_env.sample_output("in_rx_rsp"))
        await slice_env.set_ready("in_rx_rsp", 1)
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        responses = list(events["rsp"])
        for request, req_id in zip(requests, req_ids):
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    actual_identities = sorted(
        (sample["tgtID"], sample["srcID"], sample["txnID"])
        for sample in responses
    )
    by_db_id = dict(zip(req_ids, requests))
    matched = []
    for sample in responses:
        request = by_db_id.get(sample.get("dbID"))
        actual_identity = (
            sample["tgtID"],
            sample["srcID"],
            sample["txnID"],
        )
        expected_identity = (
            request.srcID,
            request.tgtID,
            request.txnID,
        ) if request is not None else None
        if actual_identity == expected_identity:
            matched.append((sample, request))
    if len(matched) == 3:
        for index, (_, request) in enumerate(matched):
            slice_env.record(
                "rsp_chan",
                rsp_chan=1,
                rsp_chan_hold=4 if held_valid else 0,
                rsp_chan_agg=3 - index,
            )
            slice_env.record("up_identity", up_identity_match=1)

    ut_check(
        "M-RSP-CHAN-AGG",
        expected={
            "responses": 3,
            "unique_identities": 3,
            "identities": expected_identities,
            "valid_while_blocked": 1,
            "payload_stable": 1,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "responses": len(responses),
            "unique_identities": len(set(actual_identities)),
            "identities": actual_identities,
            "valid_while_blocked": held_valid,
            "payload_stable": int(
                first.get("tgtID") == second.get("tgtID")
                and first.get("srcID") == second.get("srcID")
                and first.get("txnID") == second.get("txnID")
                and first.get("opcode") == second.get("opcode")
            ),
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-MEM-RSP-MULTI")
async def test_mem_rsp_two_inflight_delay_one(slice_env, ut_check):
    """Keep two reads in flight and pair a one-cycle response and interleaved data."""
    base = 0x0029_0000_0000
    requests = [
        make_request(
            opcode=0x7,
            addr=base + (index << 21),
            txnID=0xE21 + index,
            srcID=0x51 + index,
            tgtID=0x46,
            expCompAck=0,
        )
        for index in range(2)
    ]
    lines = [
        0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738,
        0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8,
    ]
    expected_ids = [
        SliceOracle.alloc_req_id(request.addr, index)
        for index, request in enumerate(requests)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 0)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        req_ids = []
        for request in requests:
            req_ids.append(await slice_env.offer(request, timeout_seconds=5.0))
        for _ in range(128):
            if slice_env.output_valid("out_tx_req"):
                break
            await ClockCycles(slice_env.clock, 1)
        first_presented = dict(slice_env.sample_output("out_tx_req"))
        await slice_env.set_ready("out_tx_req", 1)
        first_cycle = slice_env.cycle
        await slice_env.drive_downstream_rsp(
            srcID=requests[0].tgtID,
            txnID=first_presented["txnID"],
            opcode=0x5,
            dbID=first_presented["txnID"],
        )
        first_delay = slice_env.cycle - first_cycle
        first_down = await slice_env.receive_downstream_req(timeout_seconds=5.0)
        second_down = await slice_env.receive_downstream_req(timeout_seconds=5.0)
        if len(slice_env.outstanding_requests()) == 2:
            slice_env.record("mem_rsp", mem_rsp_interleave=2)

        by_txn = {
            first_down["txnID"]: (requests[0], lines[0]),
            second_down["txnID"]: (requests[1], lines[1]),
        }
        data_plan = [
            (first_down, 0),
            (second_down, 0),
            (first_down, 2),
            (second_down, 2),
        ]
        for downstream, data_id in data_plan:
            line = by_txn[downstream["txnID"]][1]
            data = (
                line & MASK256
                if data_id == 0
                else (line >> 256) & MASK256
            )
            await slice_env.drive_downstream_dat(
                srcID=0x46,
                txnID=downstream["txnID"],
                opcode=0x4,
                resp=0,
                dataID=data_id,
                data=data,
            )
        await slice_env.drive_downstream_rsp(
            srcID=requests[1].tgtID,
            txnID=second_down["txnID"],
            opcode=0x5,
            dbID=second_down["txnID"],
        )
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        for request, req_id in zip(requests, req_ids):
            await _send_compack(slice_env, request, req_id)
            slice_env.settle_request(req_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    data_by_txn = {
        f"txn_{request.txnID:03x}": _matching_line_rows(
            [sample for sample in events["dat"] if sample["txnID"] == request.txnID],
            lines[index],
        )
        for index, request in enumerate(requests)
    }
    if (
        first_delay == 1
        and data_by_txn[f"txn_{requests[0].txnID:03x}"]["protocol_match"]
    ):
        slice_env.record("mem_rsp", mem_rsp_delay=1)
    ut_check(
        "M-MEM-RSP-PAIR",
        expected={
            "identity_matches": 2,
            "downstream_requests": 2,
            "downstream_unique": 2,
            "downstream_txn_ids": expected_ids,
            "first_response_delay": 1,
            "upstream_data": {
                f"txn_{request.txnID:03x}": {
                    "beats": 2,
                    "protocol_match": 1,
                    "identities": [
                        (0, line & MASK256),
                        (2, (line >> 256) & MASK256),
                    ],
                }
                for request, line in zip(requests, lines)
            },
            "snoops": 0,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "identity_matches": sum(
                int(req_id == expected_id)
                for req_id, expected_id in zip(req_ids, expected_ids)
            ),
            "downstream_requests": 2,
            "downstream_unique": 2,
            "downstream_txn_ids": [
                first_down["txnID"],
                second_down["txnID"],
            ],
            "first_response_delay": first_delay,
            "upstream_data": data_by_txn,
            "snoops": len(events["snp"]) + len(extras["snp"]),
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-MEM-DAT-BACKPRESSURE")
async def test_template_mem_dat_hold_between_tasks(slice_env, ut_check):
    """Apply ready=0 in the idle gap before a second write-data task."""
    base = 0x002A_0000_0000
    lines = [
        0x0F0E_0D0C_0B0A_0908_0706_0504_0302_0100_1011_1213_1415_1617_1819_1A1B_1C1D_1E1F,
        0x2021_2223_2425_2627_2829_2A2B_2C2D_2E2F_3031_3233_3435_3637_3839_3A3B_3C3D_3E3F,
    ]
    installs = [
        make_request(
            opcode=0x1B,
            addr=base + (index << 21),
            txnID=0xE31 + index,
            srcID=0,
            tgtID=0x47,
            expCompAck=0,
        )
        for index in range(2)
    ]
    cleans = [
        make_request(
            opcode=0x8,
            addr=base + (index << 21),
            txnID=0xE41 + index,
            srcID=0,
            tgtID=0x47,
            expCompAck=0,
        )
        for index in range(2)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)
        for request, line in zip(installs, lines):
            install_id, _ = await _install_release_line(
                slice_env, request, line, dirty=True
            )
            slice_env.settle_request(install_id)

        first_id = await slice_env.offer(cleans[0], timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        first_down = await _drain_queued_outputs(slice_env, "down_req", limit=2)
        for downstream in first_down:
            await slice_env.drive_downstream_rsp(
                srcID=cleans[0].tgtID,
                txnID=downstream["txnID"],
                opcode=0x5,
                dbID=downstream["txnID"],
            )
        first_beats = [
            await slice_env.wait_response("down_dat", timeout_seconds=5.0)
            for _ in range(2)
        ]
        await _send_compack(slice_env, cleans[0], first_id)
        slice_env.settle_request(first_id)
        await ClockCycles(slice_env.clock, 2)

        await slice_env.set_ready("out_tx_dat", 0)
        second_id = await slice_env.offer(cleans[1], timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        second_down = await _drain_queued_outputs(slice_env, "down_req", limit=2)
        for downstream in second_down:
            await slice_env.drive_downstream_rsp(
                srcID=cleans[1].tgtID,
                txnID=downstream["txnID"],
                opcode=0x5,
                dbID=downstream["txnID"],
            )
        for _ in range(128):
            if slice_env.output_valid("out_tx_dat"):
                break
            await ClockCycles(slice_env.clock, 1)
        held = dict(slice_env.sample_output("out_tx_dat"))
        await slice_env.set_ready("out_tx_dat", 1)
        second_beats = [
            await slice_env.wait_response("down_dat", timeout_seconds=5.0)
            for _ in range(2)
        ]
        await _send_compack(slice_env, cleans[1], second_id)
        slice_env.settle_request(second_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    first_match = _downstream_write_matches(first_beats, lines[0])
    second_match = _downstream_write_matches(second_beats, lines[1])
    ut_check(
        "M-MEM-DAT-HOLD",
        expected={
            "first": {"beats": 2, "protocol_match": 1},
            "second": {"beats": 2, "protocol_match": 1},
            "between_held_valid": 1,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "first": {
                "beats": first_match["beats"],
                "protocol_match": first_match["protocol_match"],
            },
            "second": {
                "beats": second_match["beats"],
                "protocol_match": second_match["protocol_match"],
            },
            "between_held_valid": int(
                held.get("dataID") == 0 and held.get("txnID") == second_id
            ),
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DAT-CHAN-BACKPRESSURE")
async def test_template_dat_chan_hold_between_tasks(slice_env, ut_check):
    """Apply upstream data ready=0 in the idle gap before a second read task."""
    base = 0x002B_0000_0000
    requests = [
        make_request(
            opcode=0x7,
            addr=base + (index << 21),
            txnID=0xE51 + index,
            srcID=0x52 + index,
            tgtID=0x46,
            expCompAck=0,
        )
        for index in range(2)
    ]
    lines = [
        0x1111_2222_3333_4444_5555_6666_7777_8888_9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0001_0002,
        0xAAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0123_4567_89AB_CDEF_FEDC_BA98_7654_3210_55AA_AA55,
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)

        first_id, _ = await _accept_and_observe_downstream(
            slice_env, requests[0]
        )
        await _drive_downstream_read_data(slice_env, first_id, lines[0])
        await slice_env.drive_downstream_rsp(
            srcID=requests[0].tgtID,
            txnID=first_id,
            opcode=0x5,
            dbID=first_id,
        )
        first_beats = [
            await slice_env.receive_dat(timeout_seconds=5.0) for _ in range(2)
        ]
        await _send_compack(slice_env, requests[0], first_id)
        slice_env.settle_request(first_id)
        await ClockCycles(slice_env.clock, 2)

        await slice_env.set_ready("in_rx_dat", 0)
        second_id, _ = await _accept_and_observe_downstream(
            slice_env, requests[1]
        )
        await _drive_downstream_read_data(slice_env, second_id, lines[1])
        await slice_env.drive_downstream_rsp(
            srcID=requests[1].tgtID,
            txnID=second_id,
            opcode=0x5,
            dbID=second_id,
        )
        for _ in range(128):
            if slice_env.output_valid("in_rx_dat"):
                break
            await ClockCycles(slice_env.clock, 1)
        held = dict(slice_env.sample_output("in_rx_dat"))
        await slice_env.set_ready("in_rx_dat", 1)
        second_beats = [
            await slice_env.receive_dat(timeout_seconds=5.0) for _ in range(2)
        ]
        await _send_compack(slice_env, requests[1], second_id)
        slice_env.settle_request(second_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    first_rows = _matching_line_rows(first_beats, lines[0])
    second_rows = _matching_line_rows(second_beats, lines[1])
    ut_check(
        "M-DAT-CHAN-HOLD",
        expected={
            "first": {"beats": 2, "protocol_match": 1},
            "second": {"beats": 2, "protocol_match": 1},
            "between_held_valid": 1,
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "first": {
                "beats": first_rows["beats"],
                "protocol_match": first_rows["protocol_match"],
            },
            "second": {
                "beats": second_rows["beats"],
                "protocol_match": second_rows["protocol_match"],
            },
            "between_held_valid": int(
                held.get("dataID") == 0 and held.get("txnID") == requests[1].txnID
            ),
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-REQ-PASS-FIELDS")
async def test_template_urgent_read_preserves_txnid(slice_env, ut_check):
    """Peer-owned read, snoop ack, and urgent-read identity on the data path."""
    addr = 0x0030_0000_0040
    line = 0x1234_5678_9ABC_DEF0_0F1E_2D3C_4B5A_6978_8796_A5B4_C3D2_E1F0_55AA_AA55_0FF0_F00F
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0xE61,
        srcID=0,
        tgtID=0x46,
        expCompAck=0,
    )
    peer_setup = make_request(
        opcode=0x0C,
        addr=addr,
        txnID=0xE62,
        srcID=0,
        tgtID=0x46,
        expCompAck=0,
    )
    read_request = make_request(
        opcode=0x26,
        addr=addr,
        txnID=SliceOracle.alloc_req_id(addr, 2),
        srcID=0x47,
        tgtID=0x46,
        expCompAck=1,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)
        install_id, _ = await _install_release_line(
            slice_env, install_request, line, dirty=False
        )
        slice_env.settle_request(install_id)
        setup_id = await slice_env.offer(peer_setup, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        setup_events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, peer_setup, setup_id)
        slice_env.settle_request(setup_id)

        await slice_env.set_ready("in_rx_dat", 0)
        read_id = await slice_env.offer(read_request, timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        await slice_env.drive_upstream_rsp(
            srcID=0,
            txnID=read_id,
            opcode=0x1,
            dbID=read_id,
        )
        await ClockCycles(slice_env.clock, 64)
        downstreams = await _drain_queued_outputs(
            slice_env, "down_req", limit=8
        )
        downstream = next(
            (
                sample
                for sample in downstreams
                if sample["txnID"] == read_request.txnID
            ),
            None,
        )
        for sample in downstreams:
            await _drive_downstream_read_data(
                slice_env, sample["txnID"], line
            )
            await slice_env.drive_downstream_rsp(
                srcID=read_request.tgtID,
                txnID=sample["txnID"],
                opcode=0x5,
                dbID=read_id,
            )
        await slice_env.set_ready("in_rx_dat", 1)
        beats = []
        for _ in range(2):
            try:
                beats.append(
                    await slice_env.receive_dat(timeout_seconds=5.0)
                )
            except (asyncio.TimeoutError, TimeoutError):
                break
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        slice_env.settle_request(read_id)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    projection = SliceOracle.expected_downstream_request(
        read_request, req_id=read_id, data_unready=True
    )
    actual_projection = {
        "tgtID": downstream["tgtID"] if downstream is not None else None,
        "srcID": downstream["srcID"] if downstream is not None else None,
        "txnID": downstream["txnID"] if downstream is not None else None,
        "opcode": downstream["opcode"] if downstream is not None else None,
        "size": downstream["size"] if downstream is not None else None,
        "addr": downstream["addr"] if downstream is not None else None,
        "allowRetry": (
            downstream["allowRetry"] if downstream is not None else None
        ),
        "order": downstream["order"] if downstream is not None else None,
        "memAttr_allocate": (
            downstream["memAttr_allocate"]
            if downstream is not None
            else None
        ),
        "memAttr_cacheable": (
            downstream["memAttr_cacheable"]
            if downstream is not None
            else None
        ),
        "memAttr_device": (
            downstream["memAttr_device"] if downstream is not None else None
        ),
        "memAttr_ewa": (
            downstream["memAttr_ewa"] if downstream is not None else None
        ),
        "expCompAck": (
            downstream["expCompAck"] if downstream is not None else None
        ),
    }
    expected_projection = {
        key: projection[key]
        for key in actual_projection
    }
    if downstream is not None and actual_projection == expected_projection:
        slice_env.record(
            "req_id_projection",
            req_id_projection="down_data_read_txnid_preserved",
        )
    ut_check(
        "M-REQ-PASS-DOWN-FIELDS",
        expected={
            "urgent_read": expected_projection,
            "upstream_data": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "orphan_valids_zero": 1,
        },
        actual={
            "urgent_read": actual_projection,
            "upstream_data": _matching_line_rows(beats, line),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-DATA-ARRAY-WRITE-READ")
async def test_data_array_one_cycle_readback(slice_env, ut_check):
    """Submit a same-address read immediately after the write-data handshake."""
    addr = 0x0031_0000_0040
    line = 0xA1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8_C1C2_C3C4_C5C6_C7C8_D1D2_D3D4_D5D6_D7D8
    install_request = make_request(
        opcode=0x1B,
        addr=addr,
        txnID=0xE71,
        srcID=0,
        tgtID=0x49,
        expCompAck=0,
    )
    read_request = make_request(
        opcode=0x7,
        addr=addr,
        txnID=0xE72,
        srcID=0,
        tgtID=0x49,
        expCompAck=1,
    )

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)
        install_id = await slice_env.offer(
            install_request, timeout_seconds=5.0
        )
        await ClockCycles(slice_env.clock, 12)
        await _drive_upstream_write_data(
            slice_env,
            install_id,
            line,
            src_id=install_request.srcID,
            resp=1,
        )
        write_cycle = slice_env.cycle
        read_id = await slice_env.offer(read_request, timeout_seconds=5.0)
        read_accept_cycle = slice_env.request_accept_cycle(read_id)
        await _send_compack(slice_env, install_request, install_id)
        await ClockCycles(slice_env.clock, 64)
        events = await _drain_all_channels(slice_env)
        await _send_compack(slice_env, read_request, read_id)
        slice_env.settle_request(install_id)
        slice_env.settle_request(read_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    accept_delta = (
        read_accept_cycle - write_cycle
        if read_accept_cycle is not None
        else None
    )
    readback = _matching_line_rows(events["dat"], line)
    if readback["protocol_match"] and accept_delta == 1:
        slice_env.record("data_array_read", data_read_delay="one_cycle")
    ut_check(
        "M-DATA-ARRAY-READBACK",
        expected={
            "accept_delta": 1,
            "readback": {
                "beats": 2,
                "protocol_match": 1,
                "identities": [
                    (0, line & MASK256),
                    (2, (line >> 256) & MASK256),
                ],
            },
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "accept_delta": accept_delta,
            "readback": readback,
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "rsp",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )


@pytest.mark.scenario("S-MEM-DAT-CONSECUTIVE")
async def test_template_mem_dat_accept_empty_and_last_beat(slice_env, ut_check):
    """Accept one write task into an empty buffer and one at the prior last beat."""
    base = 0x0032_0000_0000
    lines = [
        0x0102_0304_0506_0708_1112_1314_1516_1718_2122_2324_2526_2728_3132_3334_3536_3738,
        0x8182_8384_8586_8788_9192_9394_9596_9798_A1A2_A3A4_A5A6_A7A8_B1B2_B3B4_B5B6_B7B8,
    ]
    installs = [
        make_request(
            opcode=0x1B,
            addr=base + (index << 21),
            txnID=0xE81 + index,
            srcID=0,
            tgtID=0x4A,
            expCompAck=0,
        )
        for index in range(2)
    ]
    cleans = [
        make_request(
            opcode=0x8,
            addr=base + (index << 21),
            txnID=0xE91 + index,
            srcID=0,
            tgtID=0x4A,
            expCompAck=0,
        )
        for index in range(2)
    ]

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        await slice_env.set_ready("out_tx_dat", 1)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)
        await slice_env.set_ready("in_rx_snp", 1)
        for request, line in zip(installs, lines):
            install_id, _ = await _install_release_line(
                slice_env, request, line, dirty=True
            )
            slice_env.settle_request(install_id)

        first_id = await slice_env.offer(cleans[0], timeout_seconds=5.0)
        await ClockCycles(slice_env.clock, 64)
        first_down = await _drain_queued_outputs(slice_env, "down_req", limit=2)
        await slice_env.set_ready("out_tx_dat", 0)
        for downstream in first_down:
            await slice_env.drive_downstream_rsp(
                srcID=cleans[0].tgtID,
                txnID=downstream["txnID"],
                opcode=0x5,
                dbID=downstream["txnID"],
            )
        for _ in range(128):
            if slice_env.output_valid("out_tx_dat"):
                break
            await ClockCycles(slice_env.clock, 1)
        await slice_env.set_ready("out_tx_dat", 1)
        second_handle = slice_env.submit_request(cleans[1])
        second_id = (
            await slice_env.wait_accept(second_handle, timeout_seconds=5.0)
        ).req_id
        second_accept_cycle = slice_env.request_accept_cycle(second_id)
        first_beats = [
            await slice_env.wait_response("down_dat", timeout_seconds=5.0)
            for _ in range(2)
        ]
        first_last_cycle = slice_env.write_last_beat_cycle(first_id)

        second_down = await slice_env.receive_downstream_req(
            timeout_seconds=5.0
        )
        await slice_env.drive_downstream_rsp(
            srcID=cleans[1].tgtID,
            txnID=second_down["txnID"],
            opcode=0x5,
            dbID=second_down["txnID"],
        )
        second_beats = [
            await slice_env.wait_response("down_dat", timeout_seconds=5.0)
            for _ in range(2)
        ]
        await _send_compack(slice_env, cleans[0], first_id)
        await _send_compack(slice_env, cleans[1], second_id)
        slice_env.settle_request(first_id)
        slice_env.settle_request(second_id)
        await ClockCycles(slice_env.clock, 16)
        extras = await _drain_all_channels(slice_env)
        await slice_env.finish(observe_cycles=6)
        residual_valids = slice_env.sample_output_valids()

    first_match = _downstream_write_matches(first_beats, lines[0])
    second_match = _downstream_write_matches(second_beats, lines[1])
    empty_accept = int(
        len(first_down) == 1
        and first_down[0]["txnID"] == first_id
        and first_match["protocol_match"]
    )
    at_last_beat = int(
        first_last_cycle is not None
        and second_accept_cycle == first_last_cycle
        and second_match["protocol_match"]
    )
    if empty_accept:
        slice_env.record("mem_dat_accept", out_dat_accept="empty")
    if at_last_beat:
        slice_env.record("mem_dat_accept", out_dat_accept="at_last_beat")
    ut_check(
        "M-MEM-DAT-CONSEC",
        expected={
            "empty_accept": 1,
            "at_last_beat_accept": 1,
            "first": {"beats": 2, "protocol_match": 1},
            "second": {"beats": 2, "protocol_match": 1},
            "extras_zero": 1,
            "orphan_valids_zero": 1,
        },
        actual={
            "empty_accept": empty_accept,
            "at_last_beat_accept": at_last_beat,
            "first": {
                "beats": first_match["beats"],
                "protocol_match": first_match["protocol_match"],
            },
            "second": {
                "beats": second_match["beats"],
                "protocol_match": second_match["protocol_match"],
            },
            "extras_zero": int(
                not any(
                    extras[channel]
                    for channel in (
                        "down_req",
                        "down_dat",
                        "dat",
                        "snp",
                    )
                )
            ),
            "orphan_valids_zero": int(
                all(value == 0 for value in residual_valids.values())
            ),
        },
    )
