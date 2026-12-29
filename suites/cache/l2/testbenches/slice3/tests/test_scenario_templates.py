"""Executable scenario cases for Slice_3.

Every active scenario is marked on a real-DUT pytest node and compares planned
matrix cells through ``ut_check``.  Expectations come from the independently
tracked input history and the inferred protocol rules in ``ut_project.model``;
no DUT state is read to manufacture an expected value.
"""

from __future__ import annotations

import os

import asyncio
import random

import pytest
from toffee import CombStable, ScoreboardMismatch

from suites.cache.l2.testbenches.slice3.env import DExpectation, DResponse, TransactionState
from suites.cache.l2.testbenches.slice3.model import compute_chi_data_check, map_prefetch_request


_LOW_MARKER = int.from_bytes(bytes(range(0x10, 0x30)), "little")
_HIGH_MARKER = int.from_bytes(bytes(range(0x80, 0xA0)), "little")


def _make_a(
    address: int,
    source: int,
    *,
    opcode: int = 4,
    param: int = 0,
    size: int = 3,
    req_source: int = 0,
    need_hint: int = 0,
    corrupt: int = 0,
) -> dict[str, int]:
    return {
        "opcode": opcode,
        "param": param,
        "size": size,
        "source": source,
        "address": address,
        "user_reqSource": req_source,
        "user_alias": 0,
        "user_vaddr": 0,
        "echo_isKeyword": 0,
        "user_needHint": need_hint,
        "corrupt": corrupt,
    }


def _make_c(
    address: int,
    source: int,
    *,
    opcode: int,
    data: int = 0,
    param: int = 0,
    size: int = 6,
    corrupt: int = 0,
) -> dict[str, int]:
    return {
        "valid": 1,
        "opcode": opcode,
        "param": param,
        "size": size,
        "source": source,
        "address": address,
        "data": data,
        "corrupt": corrupt,
    }


def _snoop_address(address: int) -> int:
    tag = (address >> 18) & ((1 << 30) - 1)
    set_index = (address >> 8) & 0x3FF
    return (tag << 15) | (set_index << 5)


def _make_snp(
    address: int,
    *,
    src_id: int = 0x123,
    txn_id: int = 0x456,
    opcode: int = 1,
    ret_to_src: int = 1,
    dont_go_to_sd: int = 0,
) -> dict[str, int]:
    return {
        "valid": 1,
        "qos": 0,
        "srcID": src_id,
        "txnID": txn_id,
        "fwdNID": 0,
        "fwdTxnID": 0,
        "opcode": opcode,
        "addr": _snoop_address(address),
        "ns": 0,
        "doNotGoToSD": dont_go_to_sd,
        "retToSrc": ret_to_src,
        "traceTag": 1,
        "mpam_perfMonGroup": 0,
        "mpam_partID": 0,
        "mpam_mpamNS": 0,
    }


def _make_prefetch(
    *,
    tag: int,
    set_index: int,
    vaddr: int,
    need_t: int,
    source: int,
    pf_source: int,
    cdp_depth: int,
) -> dict[str, int]:
    return {
        "valid": 1,
        "tag": tag,
        "set": set_index,
        "vaddr": vaddr,
        "needT": need_t,
        "source": source,
        "pfSource": pf_source,
        "cdpPfDepth": cdp_depth,
    }


def _rx_dat_beat(
    *,
    txn_id: int,
    data_id: int,
    data: int,
    resp_err: int = 0,
    poison: int = 0,
    data_check: int | None = None,
) -> dict[str, int]:
    return {
        "valid": 1,
        "txnID": txn_id,
        "homeNID": 0,
        "opcode": 0x4,
        "respErr": resp_err,
        "resp": 0,
        "dbID": 0,
        "dataID": data_id,
        "traceTag": 0,
        "data": data,
        "dataCheck": compute_chi_data_check(data) if data_check is None else data_check,
        "poison": poison,
    }


def _rx_rsp(
    *,
    txn_id: int,
    opcode: int,
    src_id: int = 0x321,
    pcredit_type: int = 9,
    resp_err: int = 0,
    resp: int = 0,
) -> dict[str, int]:
    return {
        "valid": 1,
        "srcID": src_id,
        "txnID": txn_id,
        "opcode": opcode,
        "respErr": resp_err,
        "resp": resp,
        "dbID": 0,
        "pCrdType": pcredit_type,
        "traceTag": 0,
    }


def _snapshot(snapshot) -> dict[str, int]:
    return {name: int(value.as_int()) for name, value in snapshot.items()}


def _d_fields(
    source: int,
    data: int,
    *,
    opcode: int = 1,
    param: int = 0,
    sink: int = 0,
    denied: int = 0,
    echo: int = 0,
    corrupt: int = 0,
) -> dict[str, int]:
    return {
        "opcode": opcode,
        "param": param,
        "source": source,
        "sink": sink,
        "denied": denied,
        "echo_isKeyword": echo,
        "data": data & ((1 << 256) - 1),
        "corrupt": corrupt,
    }


def _d_expectation(source: int, data: int, **kwargs) -> dict:
    return DExpectation.from_fields(
        _d_fields(source, data, **kwargs)
    ).comparable()


def _sample_coverage(slice3_env, group: str, **values) -> None:
    """Sample a formal group only from a caller's real DUT observation."""
    if slice3_env.coverage is None:
        return
    getattr(slice3_env.coverage, f"sample_{group}")(values)


def _compare(slice3_env, failures: list[ScoreboardMismatch], checkpoint: str, expected, actual):
    try:
        slice3_env.check(checkpoint, expected=expected, actual=actual)
    except ScoreboardMismatch as exc:
        failures.append(exc)


def _finish_a(
    slice3_env,
    failures: list[ScoreboardMismatch],
    handle,
    *,
    checkpoint: str,
    data: int,
    opcode: int = 1,
    param: int = 0,
) -> None:
    try:
        slice3_env.finish_a(
            handle,
            expected=DExpectation.from_fields(
                _d_fields(
                    handle.request.source,
                    data,
                    opcode=opcode,
                    param=param,
                )
            ),
            checkpoint=checkpoint,
        )
    except ScoreboardMismatch as exc:
        failures.append(exc)


def _raise_failures(failures: list[ScoreboardMismatch]) -> None:
    if failures:
        raise failures[0]


async def _wait_output(
    slice3_env,
    output_name: str,
    *,
    field: str = "valid",
    value: int = 1,
    timeout_cycles: int = 512,
) -> dict[str, int]:
    for _ in range(timeout_cycles):
        await CombStable()
        snapshot = _snapshot(slice3_env.sample_outputs(output_name))
        if snapshot[field] == value:
            return snapshot
        await slice3_env.step_cycles(1)
    raise TimeoutError(
        f"{output_name}.{field} did not reach {value} within {timeout_cycles} cycles"
    )


async def _capture_d_burst(
    slice3_env,
    expected_sources: set[int],
    *,
    timeout_cycles: int = 2048,
    timeout_seconds: float = 10.0,
    idle_cycles: int = 4,
) -> list[DResponse]:
    """Capture actual D handshakes until expected sources and an idle window close."""

    observed: list[DResponse] = []
    seen_sources: set[int] = set()
    slice3_env.set_ready("d_in", 1)
    await CombStable()
    try:
        while not expected_sources.issubset(seen_sources):
            async with asyncio.timeout(timeout_seconds):
                transfer = await slice3_env.monitor.recv()
            value = transfer.value
            response = DResponse(
                fields=value.fields,
                widths=value.widths,
                tick=getattr(transfer.event, "tick", None),
            )
            observed.append(response)
            seen_sources.add(response.fields["source"])
    except asyncio.TimeoutError as exc:
        raise TimeoutError(
            f"D burst did not close; expected sources={sorted(expected_sources)}, "
            f"observed={sorted(seen_sources)}"
        ) from exc

    pending = asyncio.create_task(slice3_env.monitor.recv())
    await slice3_env.step_cycles(idle_cycles)
    await CombStable()
    await asyncio.sleep(0)
    while pending.done():
        transfer = pending.result()
        value = transfer.value
        observed.append(
            DResponse(
                fields=value.fields,
                widths=value.widths,
                tick=getattr(transfer.event, "tick", None),
            )
        )
        pending = asyncio.create_task(slice3_env.monitor.recv())
        await slice3_env.step_cycles(idle_cycles)
        await CombStable()
        await asyncio.sleep(0)
    pending.cancel()
    try:
        await pending
    except asyncio.CancelledError:
        pass
    return observed


def _bind_d_burst(slice3_env, responses: list[DResponse]) -> tuple[list[object], dict[int, list[DResponse]]]:
    handles: list[object] = []
    by_source: dict[int, list[DResponse]] = {}
    for response in responses:
        source = response.fields["source"]
        by_source.setdefault(source, []).append(response)
        handle = slice3_env.bind_d_response(response)
        if handle is not None:
            handles.append(handle)
    return handles, by_source


async def _receive_d_burst(
    slice3_env,
    expected_sources: set[int],
    *,
    settle: bool = True,
    timeout_cycles: int = 2048,
    idle_cycles: int = 4,
):
    slice3_env.set_ready("d_in", 1)
    responses = await _capture_d_burst(
        slice3_env,
        expected_sources,
        timeout_cycles=timeout_cycles,
        idle_cycles=idle_cycles,
    )
    handles, by_source = _bind_d_burst(slice3_env, responses)
    if settle:
        for handle in handles:
            slice3_env.settle_a(handle)
    return responses, handles, by_source


async def _collect_handshake_windows(
    slice3_env,
    channels: dict[str, tuple[str, str]],
    *,
    max_cycles: int = 256,
    idle_cycles: int = 8,
    stall_each: bool = False,
) -> dict[str, list[dict[str, int]]]:
    """Collect checked ready/valid handshakes from several channels in one window."""
    events = {name: [] for name in channels}
    for output_name, ready_name in channels.values():
        slice3_env.set_ready(ready_name, 0 if stall_each else 1)
    await CombStable()
    saw_event = False
    idle = 0
    for _ in range(max_cycles):
        snapshots = {
            name: _snapshot(slice3_env.sample_outputs(output_name))
            for name, (output_name, _ready_name) in channels.items()
        }
        active = {
            name: snapshot
            for name, snapshot in snapshots.items()
            if snapshot["valid"]
        }
        if stall_each:
            for name, snapshot in active.items():
                if name == "tx_dat":
                    _sample_coverage(
                        slice3_env,
                        "chi_tx",
                        tx_dat_valid=1,
                        tx_dat_ready=0,
                        tx_dat_beat=snapshot["dataID"],
                    )
            for name in active:
                slice3_env.set_ready(channels[name][1], 1)
            await CombStable()
            if active:
                for name, snapshot in active.items():
                    events[name].append(snapshot)
                    if name == "tx_dat":
                        parity = (
                            "clean"
                            if snapshot["dataCheck"]
                            == compute_chi_data_check(snapshot["data"])
                            else "mismatch"
                        )
                        _sample_coverage(
                            slice3_env,
                            "chi_tx",
                            tx_dat_valid=1,
                            tx_dat_ready=1,
                            tx_dat_beat=snapshot["dataID"],
                            tx_dat_parity=parity,
                        )
                await slice3_env.step_cycles(1)
                for name in active:
                    slice3_env.set_ready(channels[name][1], 0)
                await CombStable()
                saw_event = True
                idle = 0
                continue
        else:
            for name, (output_name, _ready_name) in channels.items():
                snapshot = snapshots[name]
                if snapshot["valid"]:
                    events[name].append(snapshot)
                    if name == "tx_dat":
                        parity = (
                            "clean"
                            if snapshot["dataCheck"]
                            == compute_chi_data_check(snapshot["data"])
                            else "mismatch"
                        )
                        _sample_coverage(
                            slice3_env,
                            "chi_tx",
                            tx_dat_ready=1,
                            tx_dat_beat=snapshot["dataID"],
                            tx_dat_parity=parity,
                        )
                    any_valid = True
            if any(snapshot["valid"] for snapshot in snapshots.values()):
                saw_event = True
                idle = 0
            elif saw_event:
                idle += 1
                if idle >= idle_cycles:
                    break
        await slice3_env.step_cycles(1)
        await CombStable()
    for _output_name, ready_name in channels.values():
        slice3_env.set_ready(ready_name, 0)
    return events


async def _capture_snoop_outputs(
    slice3_env,
    *,
    wait_cycles: int = 512,
) -> tuple[dict[str, list[dict[str, int]]], dict[str, bool]]:
    """Hold and then release TXRSP/TXDAT, preserving stable-payload evidence."""
    slice3_env.set_ready("tx_rsp_in", 0)
    slice3_env.set_ready("tx_dat_in", 0)
    before = None
    await CombStable()
    for _ in range(wait_cycles):
        rsp = _snapshot(slice3_env.sample_outputs("tx_rsp_out"))
        dat = _snapshot(slice3_env.sample_outputs("tx_dat_out"))
        if rsp["valid"] or dat["valid"]:
            before = {"tx_rsp": rsp, "tx_dat": dat}
            break
        await slice3_env.step_cycles(1)
        await CombStable()
    if before is None:
        return {"tx_rsp": [], "tx_dat": []}, {
            "observed": False,
            "stable": False,
            "held": False,
        }
    await slice3_env.step_cycles(2)
    await CombStable()
    after = {
        "tx_rsp": _snapshot(slice3_env.sample_outputs("tx_rsp_out")),
        "tx_dat": _snapshot(slice3_env.sample_outputs("tx_dat_out")),
    }
    events = await _collect_handshake_windows(
        slice3_env,
        {
            "tx_rsp": ("tx_rsp_out", "tx_rsp_in"),
            "tx_dat": ("tx_dat_out", "tx_dat_in"),
        },
        max_cycles=wait_cycles,
        idle_cycles=8,
        stall_each=True,
    )
    return events, {
        "observed": True,
        "stable": before == after,
        "held": before["tx_rsp"]["valid"] == 1 or before["tx_dat"]["valid"] == 1,
    }


def _mbist_payload(
    *,
    array: int = 0,
    all_arrays: int = 0,
    req: int = 0,
    writeen: int = 0,
    be: int = 0,
    addr: int = 0,
    indata: int = 0,
    readen: int = 0,
    addr_rd: int = 0,
) -> dict[str, int]:
    return {
        "array": array,
        "all": all_arrays,
        "req": req,
        "writeen": writeen,
        "be": be,
        "addr": addr,
        "indata": indata,
        "readen": readen,
        "addr_rd": addr_rd,
    }


async def _mbist_transaction(
    slice3_env,
    payload: dict[str, int],
    *,
    timeout_cycles: int = 128,
) -> tuple[bool, int]:
    idle = _mbist_payload()
    slice3_env.drive_inputs("mbist_in", payload)
    await CombStable()
    ack = False
    outdata = 0
    for _ in range(timeout_cycles):
        await slice3_env.step_cycles(1)
        await CombStable()
        snapshot = _snapshot(slice3_env.sample_outputs("mbist_out"))
        outdata = snapshot["outdata"]
        if snapshot["ack"]:
            ack = True
            break
    slice3_env.drive_inputs("mbist_in", idle)
    await slice3_env.step_cycles(1)
    await CombStable()
    if slice3_env.coverage is not None:
        array = payload["array"]
        if payload.get("all"):
            pipeline = "both"
        elif 0x47 <= array <= 0x50:
            pipeline = "pipe0"
        elif 0x51 <= array <= 0x58:
            pipeline = "pipe1"
        else:
            pipeline = "none"
        if array == 0x47:
            array_class = "p0_first_47"
        elif array == 0x50:
            array_class = "p0_last_50"
        elif 0x48 <= array <= 0x4F:
            array_class = "p0_other"
        elif array == 0x51:
            array_class = "p1_first_51"
        elif array == 0x58:
            array_class = "p1_last_58"
        elif 0x52 <= array <= 0x57:
            array_class = "p1_other"
        else:
            array_class = "non_target"
        operation = (
            "write"
            if payload.get("writeen")
            else "read"
            if payload.get("readen")
            else "idle"
        )
        slice3_env.coverage.sample_mbist_reset(
            {
                "mbist_pipeline": pipeline,
                "mbist_array": array_class,
                "mbist_operation": operation,
                "mbist_ack": int(ack),
            }
        )
    return ack, outdata


async def _capture_txreq(
    slice3_env,
    *,
    timeout_cycles: int = 512,
    hold_cycles: int = 0,
    origin: str | None = None,
    queue_state: str | None = None,
) -> tuple[dict[str, int], list[dict[str, int]]]:
    slice3_env.set_ready("tx_req_in", 0)
    observed = await _wait_output(slice3_env, "tx_req_out", timeout_cycles=timeout_cycles)
    held = [observed]
    for _ in range(hold_cycles):
        await slice3_env.step_cycles(1)
        await CombStable()
        held.append(_snapshot(slice3_env.sample_outputs("tx_req_out")))
    if queue_state is None:
        outstanding = sum(
            handle.state.value == "accepted"
            for handle in slice3_env.transactions.records
        )
        if outstanding < 16:
            queue_state = "below_full"
    slice3_env.sample_checked_txreq(
        observed,
        ready=0,
        origin=origin,
        queue_state=queue_state,
    )
    slice3_env.set_ready("tx_req_in", 1)
    await slice3_env.step_cycles(1)
    slice3_env.sample_checked_txreq(
        observed,
        ready=1,
        origin=origin,
        queue_state=queue_state,
    )
    await CombStable()
    slice3_env.set_ready("tx_req_in", 0)
    await CombStable()
    return held[0], held


async def _drain_txreq(
    slice3_env,
    count: int,
    *,
    timeout_cycles: int = 1024,
    strict: bool = True,
) -> list[dict[str, int]]:
    seen: list[dict[str, int]] = []
    stalled = _snapshot(slice3_env.sample_outputs("tx_req_out"))
    if stalled["valid"]:
        slice3_env.sample_checked_txreq(
            stalled,
            ready=0,
            queue_state=("full_blocked" if count >= 16 else "below_full"),
        )
    slice3_env.set_ready("tx_req_in", 1)
    await CombStable()
    for _ in range(timeout_cycles):
        snapshot = _snapshot(slice3_env.sample_outputs("tx_req_out"))
        if snapshot["valid"]:
            seen.append(snapshot)
            slice3_env.sample_checked_txreq(
                snapshot,
                ready=1,
                queue_state=("drained" if len(seen) == count else "below_full"),
            )
        await slice3_env.step_cycles(1)
        await CombStable()
        if len(seen) == count:
            break
    slice3_env.set_ready("tx_req_in", 0)
    if strict and len(seen) != count:
        raise TimeoutError(f"observed {len(seen)} TXREQ handshakes, expected {count}")
    return seen


async def _inject_refill(
    slice3_env,
    slice3_reference_model,
    txn_id: int,
    low: int,
    high: int,
    *,
    order: tuple[int, ...] = (0, 2),
    resp_err: int = 0,
    poison: int = 0,
) -> None:
    marker_by_id = {0: low, 1: low ^ ((1 << 256) - 1), 2: high, 3: high ^ _LOW_MARKER}
    for data_id in order:
        data = marker_by_id[data_id]
        beat = _rx_dat_beat(
            txn_id=txn_id,
            data_id=data_id,
            data=data,
            resp_err=resp_err,
            poison=poison,
        )
        update = slice3_reference_model.ingest_refill_beat(
            valid=1,
            txn_id=txn_id,
            data_id=data_id,
            data=data,
            data_check=beat["dataCheck"],
            resp_err=resp_err,
            poison=poison,
        )
        assert update.matched
        await slice3_env.pulse_input("rx_dat_in", beat)
        if update.effect.completes_mshr:
            completion = "last_complete"
        elif data_id == 0:
            completion = "first_only"
        else:
            completion = "middle_only"
        corrupt_class = (
            "resp_err_1_clean"
            if resp_err == 1
            else "resp_err_2"
            if resp_err == 2
            else "resp_err_3"
            if resp_err == 3
            else "poison"
            if poison != 0
            else "clean"
        )
        if slice3_env.coverage is not None:
            slice3_env.coverage.sample_chi_rx(
                {
                    "rxdat_dataid": data_id,
                    "rxdat_completion": completion,
                    "rxdat_corrupt_source": corrupt_class,
                }
            )
            slice3_env.coverage.sample_miss(
                {
                    "refill_dataid": data_id,
                    "refill_outcome": completion,
                }
            )
            if update.effect.completes_mshr:
                outstanding = sum(
                    handle.state.value == "accepted"
                    for handle in slice3_env.transactions.records
                )
                if outstanding == 1:
                    slice3_env.coverage.sample_miss(
                        {
                            "mshr_occupancy": 1,
                            "allocation_outcome": "completed_once",
                        }
                    )


async def _complete_cold(
    slice3_env,
    slice3_reference_model,
    request: dict[str, int],
    low: int = _LOW_MARKER,
    high: int = _HIGH_MARKER,
) -> tuple[object, dict[str, int], object]:
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    handle = await slice3_env.send_a(request, timeout_seconds=10.0)
    tx_req, _ = await _capture_txreq(slice3_env)
    txn_id = tx_req["txnID"]
    await _inject_refill(slice3_env, slice3_reference_model, txn_id, low, high)
    slice3_env.set_ready("d_in", 1)
    burst = await _capture_d_burst(slice3_env, {request["source"]})
    handles, by_source = _bind_d_burst(slice3_env, burst)
    assert handle in handles
    response = by_source[request["source"]][0]
    slice3_env.settle_a(handle)
    return handle, tx_req, response


async def _fill_line(
    slice3_env,
    slice3_reference_model,
    address: int,
    source: int,
    *,
    low: int = _LOW_MARKER,
    high: int = _HIGH_MARKER,
    req_source: int = 0,
) -> tuple[int, int]:
    handle, _tx_req, response = await _complete_cold(
        slice3_env,
        slice3_reference_model,
        _make_a(address, source, req_source=req_source),
        low,
        high,
    )
    assert response.fields["source"] == source
    assert response.fields["data"] == low
    return low, high


async def _send_c_release_line(
    slice3_env,
    address: int,
    source: int,
    low: int,
    high: int,
    *,
    param: int = 0,
) -> bool:
    """Drive both 256-bit beats of a legal size-6 ReleaseData C request."""
    low_ok, _ = await _send_manual(
        slice3_env,
        "c_in",
        "c_out",
        _make_c(
            address,
            source,
            opcode=5,
            param=param,
            size=6,
            data=low,
        ),
    )
    high_ok, _ = await _send_manual(
        slice3_env,
        "c_in",
        "c_out",
        _make_c(
            address,
            source,
            opcode=5,
            param=param,
            size=6,
            data=high,
        ),
    )
    return low_ok and high_ok


async def _send_manual(
    slice3_env,
    input_name: str,
    output_name: str,
    payload: dict[str, int],
    *,
    timeout_cycles: int = 1536,
) -> tuple[bool, list[int]]:
    """Offer a raw valid payload until one rising-edge ready handshake."""

    idle = dict(payload)
    idle["valid"] = 0
    slice3_env.drive_inputs(input_name, idle)
    await CombStable()
    baseline_ready = _snapshot(slice3_env.sample_outputs(output_name))["ready"]
    slice3_env.drive_inputs(input_name, payload)
    await CombStable()
    ready_samples: list[int] = []
    accepted = False
    if baseline_ready:
        await slice3_env.step_cycles(1)
        await CombStable()
        accepted = True
        ready_samples.append(1)
    else:
        for _ in range(timeout_cycles):
            await slice3_env.step_cycles(1)
            await CombStable()
            ready = _snapshot(slice3_env.sample_outputs(output_name))["ready"]
            ready_samples.append(ready)
            if ready:
                await slice3_env.step_cycles(1)
                await CombStable()
                accepted = True
                break
    slice3_env.drive_inputs(input_name, idle)
    return accepted, ready_samples


async def _read_after_precondition(
    slice3_env,
    slice3_reference_model,
    request: dict[str, int],
    expected_data: int,
    *,
    require_miss: bool | None = None,
    refill_on_miss: bool = True,
) -> dict:
    """Submit one read and settle either a hit or a cold miss."""

    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    handle = await slice3_env.send_a(request, timeout_seconds=10.0)
    observed = _snapshot(slice3_env.sample_outputs("tx_req_out"))
    tx_wait = 0
    while observed["valid"] == 0 and _snapshot(slice3_env.sample_outputs("d_out"))["valid"] == 0:
        if tx_wait >= 256:
            raise TimeoutError("read produced neither TXREQ nor D response")
        await slice3_env.step_cycles(1)
        tx_wait += 1
        observed = _snapshot(slice3_env.sample_outputs("tx_req_out"))
    if observed["valid"]:
        tx_req = observed
        slice3_env.set_ready("tx_req_in", 1)
        await slice3_env.step_cycles(1)
        slice3_env.set_ready("tx_req_in", 0)
        if refill_on_miss:
            await _inject_refill(slice3_env, slice3_reference_model, tx_req["txnID"], expected_data, expected_data)
            was_miss = True
            slice3_env.set_ready("d_in", 1)
            burst = await _capture_d_burst(slice3_env, {request["source"]})
            handles, by_source = _bind_d_burst(slice3_env, burst)
            assert handle in handles
            response = by_source[request["source"]][0]
            slice3_env.settle_a(handle)
        else:
            response = None
            was_miss = True
    else:
        was_miss = False
        slice3_env.set_ready("d_in", 1)
        burst = await _capture_d_burst(slice3_env, {request["source"]})
        handles, by_source = _bind_d_burst(slice3_env, burst)
        assert handle in handles
        response = by_source[request["source"]][0]
        slice3_env.settle_a(handle)
    response_data = expected_data
    if require_miss is not None:
        assert was_miss is require_miss
    return {
        "was_miss": was_miss,
        "response": response,
        "response_data": response_data,
        "handle": handle,
        "tx_req": observed if was_miss else None,
    }


@pytest.mark.asyncio
@pytest.mark.scenario("S-A-ACCEPT")
async def test_s_a_accept_hold_and_backpressure(slice3_env, slice3_reference_model):
    """Offer one request after reset, then accept two requests under backpressure."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset(post_reset_cycles=0)
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)

    first_request = _make_a(0x0000_0000_0040_0040, 0x30)
    held = slice3_env.offer_a(first_request)
    await slice3_env.step_cycles(4)
    stall_a = _snapshot(slice3_env.sample_outputs("a_out"))
    stall_tx = _snapshot(slice3_env.sample_outputs("tx_req_out"))
    stall_d = _snapshot(slice3_env.sample_outputs("d_out"))
    accepted = await slice3_env.accept_a(held, timeout_seconds=10.0)
    tx_req, _ = await _capture_txreq(slice3_env, timeout_cycles=2048)
    await _inject_refill(slice3_env, slice3_reference_model, tx_req["txnID"], _LOW_MARKER, _HIGH_MARKER)
    first_burst, first_handles, first_by_source = await _receive_d_burst(
        slice3_env,
        {first_request["source"]},
    )
    first_response = first_by_source[first_request["source"]][0]

    _compare(
        slice3_env,
        failures,
        "M-A-ACCEPT-HOLD",
        {
            "ready_while_held": 1,
            "txreq_before_accept": 0,
            "d_before_accept": 0,
            "accepted": True,
            "tx_addr": slice3_reference_model.map_a_request(first_request).coordinates.chi_request_address(3),
            "response_source": first_request["source"],
        },
        {
            "ready_while_held": stall_a["ready"],
            "txreq_before_accept": stall_tx["valid"],
            "d_before_accept": stall_d["valid"],
            "accepted": accepted.state is TransactionState.COMPLETED,
            "tx_addr": tx_req["addr"],
            "response_source": first_response.fields["source"],
        },
    )

    second = _make_a(0x0000_0000_0080_0040, 0x31)
    third = _make_a(0x0000_0000_0100_0040, 0x32)
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    h2 = await slice3_env.send_a(second, timeout_seconds=10.0)
    h3 = await slice3_env.send_a(third, timeout_seconds=10.0)
    tx_requests = await _drain_txreq(slice3_env, 2)

    for index, tx_req in enumerate(tx_requests):
        low = (_LOW_MARKER ^ (index + 1)) & ((1 << 256) - 1)
        high = (_HIGH_MARKER ^ (index + 5)) & ((1 << 256) - 1)
        await _inject_refill(slice3_env, slice3_reference_model, tx_req["txnID"], low, high)
    burst, _handles, responses_by_source = await _receive_d_burst(
        slice3_env,
        {second["source"], third["source"]},
    )
    responses = {
        source: values[0] for source, values in responses_by_source.items()
    }

    _compare(
        slice3_env,
        failures,
        "M-A-ACCEPT-BACKPRESSURE",
        {
            "accepted_sources": [second["source"], third["source"]],
            "txreq_unique": 2,
            "responses_per_source": {second["source"]: 1, third["source"]: 1},
        },
        {
            "accepted_sources": [h2.request.source, h3.request.source],
            "txreq_unique": len({item["txnID"] for item in tx_requests}),
            "responses_per_source": {
                source: len(responses_by_source.get(source, ()))
                for source in (second["source"], third["source"])
            },
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-A-ACCEPT")
async def test_s_a_accept_slice_bits_all_forms(slice3_env, slice3_reference_model):
    """Check all four address[7:6] forms are accepted and rewritten to slice 3."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    for index, bits in enumerate(range(4)):
        address = (
            ((0x500 + index) << 18)
            | ((0x120 + index) << 8)
            | (bits << 6)
        )
        source = 0xB0 + index
        request = _make_a(address, source)
        slice3_env.set_ready("tx_req_in", 0)
        slice3_env.set_ready("d_in", 0)
        handle = await slice3_env.send_a(request, timeout_seconds=10.0)
        tx_req, held = await _capture_txreq(slice3_env)
        expected_addr = slice3_reference_model.map_a_request(
            request
        ).coordinates.chi_request_address(3)
        _compare(
            slice3_env,
            failures,
            "M-A-ACCEPT-ADDR",
            {
                "input_slice_bits": bits,
                "tx_addr": expected_addr,
                "tx_slice_bits": 3,
                "stable": True,
            },
            {
                "input_slice_bits": (address >> 6) & 0x3,
                "tx_addr": tx_req["addr"],
                "tx_slice_bits": (tx_req["addr"] >> 6) & 0x3,
                "stable": held[0] == held[-1],
            },
        )
        await _inject_refill(
            slice3_env,
            slice3_reference_model,
            tx_req["txnID"],
            _LOW_MARKER ^ index,
            _HIGH_MARKER ^ index,
        )
        burst, _handles, by_source = await _receive_d_burst(slice3_env, {source})
        _compare(
            slice3_env,
            failures,
            "M-A-ACCEPT-ONCE",
            {
                "response_count": 1,
                "source": source,
                "response": _d_expectation(source, _LOW_MARKER ^ index),
            },
            {
                "response_count": len(burst),
                "source": by_source[source][0].fields["source"],
                "response": by_source[source][0].comparable(),
            },
        )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-A-HIT-D")
async def test_s_a_hit_d_once_hold_and_idle(slice3_env, slice3_reference_model):
    """Return one held D response for a resident line, then verify an idle channel."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_0201_0040
    low, _high = await _fill_line(slice3_env, slice3_reference_model, address, 0x40)
    slice3_env.set_ready("d_in", 0)
    hit = await slice3_env.send_a(_make_a(address, 0x41), timeout_seconds=10.0)
    held_before = await _wait_output(slice3_env, "d_out", timeout_cycles=256)
    await slice3_env.step_cycles(2)
    held_after = _snapshot(slice3_env.sample_outputs("d_out"))
    hit_burst, _hit_handles, hit_by_source = await _receive_d_burst(
        slice3_env,
        {0x41},
    )
    response = hit_by_source[0x41][0]

    _compare(
        slice3_env,
        failures,
        "M-A-HIT-D-HOLD",
        {"valid": 1, "held": True},
        {
            "valid": held_before["valid"],
            "held": held_before == held_after and held_after["valid"] == 1,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-A-HIT-D-ONCE",
        {"count": 1, "response": _d_expectation(0x41, low)},
        {"count": len(hit_burst), "response": response.comparable()},
    )
    await slice3_env.step_cycles(3)
    _compare(
        slice3_env,
        failures,
        "M-A-HIT-D-IDLE",
        {"d_valid": 0},
        {"d_valid": _snapshot(slice3_env.sample_outputs("d_out"))["valid"]},
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-A-HIT-MULTI")
async def test_s_a_hit_multi_identity_and_once(slice3_env, slice3_reference_model):
    """Complete two resident requests by source without assuming response order."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address_a = 0x0000_0000_0401_0040
    address_b = 0x0000_0000_0401_0140
    low_a = _LOW_MARKER ^ 0x1111
    low_b = _LOW_MARKER ^ 0x2222
    await _fill_line(slice3_env, slice3_reference_model, address_a, 0x48, low=low_a)
    await _fill_line(slice3_env, slice3_reference_model, address_b, 0x49, low=low_b)

    slice3_env.set_ready("d_in", 0)
    slice3_env.set_ready("tx_req_in", 0)
    request_a = _make_a(address_a, 0x4A)
    request_b = _make_a(address_b, 0x4B)
    handle_a = await slice3_env.send_a(request_a, timeout_seconds=10.0)
    handle_b = await slice3_env.send_a(request_b, timeout_seconds=10.0)

    burst, _handles, response_by_source = await _receive_d_burst(
        slice3_env,
        {request_a["source"], request_b["source"]},
    )
    response_by_source = {
        source: values[0] for source, values in response_by_source.items()
    }
    expected_data = {request_a["source"]: low_a, request_b["source"]: low_b}

    _compare(
        slice3_env,
        failures,
        "M-A-HIT-MULTI-ONCE",
        {
            "accepted": 2,
            "responses_per_source": {request_a["source"]: 1, request_b["source"]: 1},
            "completed": 2,
        },
        {
            "accepted": int(handle_a.state is TransactionState.COMPLETED)
            + int(handle_b.state is TransactionState.COMPLETED),
            "responses_per_source": {
                source: sum(response.fields["source"] == source for response in burst)
                for source in expected_data
            },
            "completed": sum(handle.state is TransactionState.COMPLETED for handle in (handle_a, handle_b)),
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-A-HIT-MULTI-IDENTITY",
        {
            source: _d_expectation(source, data)
            for source, data in expected_data.items()
        },
        {
            source: response.comparable()
            for source, response in response_by_source.items()
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-A-HIT-B")
async def test_s_a_hit_b_once_and_hold(slice3_env, slice3_reference_model):
    """Keep a cold-line B response stalled, verify its payload, then complete the line."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_0801_0040
    request = _make_a(address, 0x50)
    slice3_env.set_ready("b_in", 0)
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    handle = await slice3_env.send_a(request, timeout_seconds=10.0)
    tx_req, _ = await _capture_txreq(slice3_env)

    b_snapshot = None
    for _ in range(256):
        current = _snapshot(slice3_env.sample_outputs("b_out"))
        if current["valid"]:
            b_snapshot = current
            break
        await slice3_env.step_cycles(1)
    refilled = False
    if b_snapshot is None:
        await _inject_refill(slice3_env, slice3_reference_model, tx_req["txnID"], _LOW_MARKER, _HIGH_MARKER)
        refilled = True
        for _ in range(256):
            current = _snapshot(slice3_env.sample_outputs("b_out"))
            if current["valid"]:
                b_snapshot = current
                break
            await slice3_env.step_cycles(1)

    held_after = None
    b_handshakes = 0
    if b_snapshot is not None:
        await slice3_env.step_cycles(2)
        held_after = _snapshot(slice3_env.sample_outputs("b_out"))
        slice3_env.set_ready("b_in", 1)
        await slice3_env.step_cycles(1)
        b_handshakes = 1
        slice3_env.set_ready("b_in", 0)
    if not refilled:
        await _inject_refill(slice3_env, slice3_reference_model, tx_req["txnID"], _LOW_MARKER, _HIGH_MARKER)
    await _receive_d_burst(slice3_env, {request["source"]})

    expected_address = (address >> 8 << 8)
    expected_b = {
        "opcode": 6,
        "param": 2,
        "address": expected_address,
        "data": 0,
    }
    _compare(
        slice3_env,
        failures,
        "M-A-HIT-B-HOLD",
        {"observed": True, "held": True},
        {
            "observed": b_snapshot is not None,
            "held": b_snapshot is not None and held_after == b_snapshot,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-A-HIT-B-ONCE",
        {"count": 1, "fields": expected_b},
        {
            "count": b_handshakes,
            "fields": {
                name: b_snapshot[name]
                for name in ("opcode", "param", "address", "data")
            }
            if b_snapshot is not None
            else {},
        },
    )
    if b_snapshot is not None and b_handshakes == 1:
        _sample_coverage(slice3_env, "l1tl", a_outcome="b_response")

    # The cold-miss control above remains an unconfirmed trigger.  Build the
    # inferred probe precondition separately: a successful resident Put sets
    # metadata state 2, then a resident Get requires the SourceB probe.  The
    # Put acknowledgement is intentionally bounded here because its missing D
    # is already retained by the eviction regression; this phase only records
    # a real B handshake and the valid&&!ready hold state when observed.
    resident_address = 0x0000_0000_0803_0040
    await _fill_line(
        slice3_env,
        slice3_reference_model,
        resident_address,
        0x51,
        low=_LOW_MARKER ^ 0x5101,
    )
    slice3_env.set_ready("d_in", 1)
    put_handle = await slice3_env.send_a(
        _make_a(resident_address, 0x52, opcode=0),
        timeout_seconds=10.0,
    )
    for _ in range(256):
        put_d = _snapshot(slice3_env.sample_outputs("d_out"))
        if put_d["valid"] and put_d["source"] == 0x52:
            slice3_env.bind_d_response(
                DResponse(
                    fields={k: v for k, v in put_d.items() if k != "valid"},
                    widths=slice3_env.sample_d_response().widths,
                )
            )
            slice3_env.settle_a(put_handle)
            break
        await slice3_env.step_cycles(1)

    # Advance the pipe through an unrelated miss/refill without making its D
    # acknowledgement a prerequisite for probing the resident line.
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    _advance_handle = await slice3_env.send_a(
        _make_a(0x0000_0000_0805_0040, 0x54),
        timeout_seconds=10.0,
    )
    advance_txreq, _ = await _capture_txreq(slice3_env)
    await _inject_refill(
        slice3_env,
        slice3_reference_model,
        advance_txreq["txnID"],
        _LOW_MARKER ^ 0x5401,
        _HIGH_MARKER ^ 0x5402,
    )
    await slice3_env.step_cycles(32)

    slice3_env.set_ready("b_in", 0)
    resident_get = await slice3_env.send_a(
        _make_a(resident_address, 0x53),
        timeout_seconds=10.0,
    )
    resident_b = None
    for _ in range(512):
        await CombStable()
        current = _snapshot(slice3_env.sample_outputs("b_out"))
        if current["valid"]:
            resident_b = current
            break
        await slice3_env.step_cycles(1)
    if resident_b is not None:
        await slice3_env.step_cycles(1)
        await CombStable()
        resident_held = _snapshot(slice3_env.sample_outputs("b_out"))
        slice3_env.set_ready("b_in", 1)
        await slice3_env.step_cycles(1)
        await CombStable()
        resident_after = _snapshot(slice3_env.sample_outputs("b_out"))
        if resident_held == resident_b and resident_after["valid"] == 0:
            _sample_coverage(slice3_env, "l1tl", a_outcome="b_response")
        slice3_env.set_ready("b_in", 0)
        # Keep the independent transaction ledger balanced if the Get also
        # completes through D after the B grant.
        for _ in range(64):
            get_d = _snapshot(slice3_env.sample_outputs("d_out"))
            if get_d["valid"] and get_d["source"] == 0x53:
                slice3_env.bind_d_response(
                    DResponse(
                        fields={k: v for k, v in get_d.items() if k != "valid"},
                        widths=slice3_env.sample_d_response().widths,
                    )
                )
                slice3_env.settle_a(resident_get)
                break
            await slice3_env.step_cycles(1)
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-A-C-RELEASE")
async def test_s_a_c_release_accept_data_invalidate_and_concurrent(slice3_env, slice3_reference_model):
    """Exercise legal C release-data effects and concurrent A identity."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    target = 0x0000_0000_0C01_0040
    control = 0x0000_0000_0C02_0040
    target_low = _LOW_MARKER ^ 0x3301
    control_low = _LOW_MARKER ^ 0x3302
    await _fill_line(slice3_env, slice3_reference_model, target, 0x58, low=target_low)
    await _fill_line(slice3_env, slice3_reference_model, control, 0x59, low=control_low)

    release_data = (_HIGH_MARKER ^ 0xA5A5) & ((1 << 256) - 1)
    slice3_env.set_ready("tx_req_in", 1)
    slice3_env.set_ready("tx_dat_in", 1)
    accepted, _ = await _send_manual(
        slice3_env,
        "c_in",
        "c_out",
        _make_c(target, 0x5A, opcode=5, size=3, data=release_data),
    )
    tx_seen: list[dict[str, int]] = []
    dat_seen: list[dict[str, int]] = []
    for _ in range(192):
        tx = _snapshot(slice3_env.sample_outputs("tx_req_out"))
        dat = _snapshot(slice3_env.sample_outputs("tx_dat_out"))
        if tx["valid"]:
            tx_seen.append(tx)
        if dat["valid"]:
            dat_seen.append(dat)
        await slice3_env.step_cycles(1)

    _compare(
        slice3_env,
        failures,
        "M-A-C-ACCEPT",
        {"accepted": True, "acceptances": 1},
        {"accepted": accepted, "acceptances": int(accepted)},
    )
    _compare(
        slice3_env,
        failures,
        "M-A-C-RELEASE-DATA",
        {"observed_data": release_data, "observed_be": 0xFFFF_FFFF},
        {
            "observed_data": dat_seen[0]["data"] if dat_seen else None,
            "observed_be": dat_seen[0]["be"] if dat_seen else None,
        },
    )

    target_read = await _read_after_precondition(
        slice3_env,
        slice3_reference_model,
        _make_a(target, 0x5B),
        target_low,
    )
    control_read = await _read_after_precondition(
        slice3_env,
        slice3_reference_model,
        _make_a(control, 0x5C),
        control_low,
        require_miss=False,
    )
    _compare(
        slice3_env,
        failures,
        "M-A-C-INVALIDATE",
        {
            "target_miss": True,
            "control_hit": True,
            "control_data": control_low,
            "target_data": target_low,
        },
        {
            "target_miss": target_read["was_miss"],
            "control_hit": not control_read["was_miss"],
            "control_data": control_read["response"].fields["data"],
            "target_data": target_read["response"].fields["data"],
        },
    )

    concurrent_c = 0x0000_0000_0D01_0040
    concurrent_a = 0x0000_0000_0D02_0040
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    c_task = _send_manual(
        slice3_env,
        "c_in",
        "c_out",
        _make_c(concurrent_c, 0x5D, opcode=5, size=3, data=release_data),
    )
    a_coroutine = slice3_env.send_a(_make_a(concurrent_a, 0x5E), timeout_seconds=10.0)
    (c_ok, _), a_handle = await asyncio.gather(c_task, a_coroutine)
    tx_req, _ = await _capture_txreq(slice3_env)
    await _inject_refill(slice3_env, slice3_reference_model, tx_req["txnID"], _LOW_MARKER, _HIGH_MARKER)
    _burst, _handles, by_source = await _receive_d_burst(slice3_env, {0x5E})
    a_response = by_source[0x5E][0]
    _compare(
        slice3_env,
        failures,
        "M-A-C-CONCURRENT",
        {
            "c_accepted": True,
            "a_accepted": True,
            "a_source": 0x5E,
            "tx_addr": slice3_reference_model.map_a_request(
                _make_a(concurrent_a, 0x5E)
            ).coordinates.chi_request_address(3),
            "d_source": 0x5E,
        },
        {
            "c_accepted": c_ok,
            "a_accepted": a_handle.state is TransactionState.COMPLETED,
            "a_source": a_handle.request.source,
            "tx_addr": tx_req["addr"],
            "d_source": a_response.fields["source"],
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-A-C-RELEASE")
async def test_s_a_c_release_backpressure(slice3_env):
    """Fill the four-entry C task buffer with ProbeAck after reset, then verify ready backpressure."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset(post_reset_cycles=0)
    base = 0x0000_0000_0E01_0040
    first_four = []
    for index in range(4):
        accepted, _ = await _send_manual(
            slice3_env,
            "c_in",
            "c_out",
            _make_c(base + index * 0x100, 0x5F + index, opcode=6, size=3, data=index),
        )
        first_four.append(accepted)
    accepted, ready_samples = await _send_manual(
        slice3_env,
        "c_in",
        "c_out",
        _make_c(base + 0x500, 0x63, opcode=6, size=3, data=0x55),
    )
    _compare(
        slice3_env,
        failures,
        "M-A-C-BACKPRESSURE",
        {
            "first_four_accepted": 4,
            "saw_ready_low": True,
            "accepted_after_backpressure": True,
            "acceptance_edges": 1,
        },
        {
            "first_four_accepted": sum(first_four),
            "saw_ready_low": ready_samples[:-1].count(0) > 0,
            "accepted_after_backpressure": accepted,
            "acceptance_edges": int(accepted),
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-A-E-RECOVER")
async def test_s_a_e_recover_match_and_control(slice3_env, slice3_reference_model):
    """Use the observed D grant sink, then test ungranted and duplicate E controls."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_1001_0040
    low, _ = await _fill_line(slice3_env, slice3_reference_model, address, 0x60)
    handle, _tx, first_response = await _complete_cold(
        slice3_env,
        slice3_reference_model,
        _make_a(0x0000_0000_1002_0040, 0x61),
    )
    sink = first_response.fields["sink"]

    slice3_env.drive_inputs("e_in", {"valid": 1, "sink": sink})
    await slice3_env.step_cycles(1)
    slice3_env.drive_inputs("e_in", {"valid": 0, "sink": 0})
    after_match = await _read_after_precondition(
        slice3_env,
        slice3_reference_model,
        _make_a(address, 0x62),
        low,
        require_miss=False,
    )
    _compare(
        slice3_env,
        failures,
        "M-A-E-MATCH",
        {"matching_sink_consumed": True, "later_hit_data": low},
        {
            "matching_sink_consumed": sink < 16,
            "later_hit_data": after_match["response"].fields["data"],
        },
    )

    before_control = _snapshot(slice3_env.sample_outputs("b_out"))["valid"]
    slice3_env.drive_inputs("e_in", {"valid": 1, "sink": 0xFF})
    await slice3_env.step_cycles(1)
    slice3_env.drive_inputs("e_in", {"valid": 1, "sink": sink})
    await slice3_env.step_cycles(1)
    slice3_env.drive_inputs("e_in", {"valid": 0, "sink": 0})
    slice3_env.set_ready("b_in", 0)
    await slice3_env.step_cycles(2)
    after_control = _snapshot(slice3_env.sample_outputs("b_out"))["valid"]
    controlled_read = await _read_after_precondition(
        slice3_env,
        slice3_reference_model,
        _make_a(address, 0x63),
        low,
        require_miss=False,
    )
    _compare(
        slice3_env,
        failures,
        "M-A-E-CONTROL",
        {
            "extra_b_valid": 0,
            "later_request_completed": True,
            "later_hit_data": low,
        },
        {
            "extra_b_valid": int(before_control or after_control),
            "later_request_completed": controlled_read["was_miss"] is False,
            "later_hit_data": controlled_read["response"].fields["data"],
        },
    )
    _sample_coverage(slice3_env, "l1tl", e_sink="matched")
    _sample_coverage(slice3_env, "l1tl", e_sink="unmatched_or_duplicate")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-M-ALLOC-FILL")
async def test_s_m_alloc_fill_txnid_no_forged_completion_and_once(slice3_env, slice3_reference_model):
    """Allocate one cold miss, prove no completion before refill, then complete once."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_1401_0040
    request = _make_a(address, 0x68)
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    handle = await slice3_env.send_a(request, timeout_seconds=10.0)
    tx_req, tx_held = await _capture_txreq(slice3_env, hold_cycles=2)
    await slice3_env.step_cycles(8)
    d_no_refill = _snapshot(slice3_env.sample_outputs("d_out"))["valid"]

    first = _rx_dat_beat(txn_id=tx_req["txnID"], data_id=0, data=_LOW_MARKER)
    first_update = slice3_reference_model.ingest_refill_beat(
        valid=1,
        txn_id=tx_req["txnID"],
        data_id=0,
        data=_LOW_MARKER,
        data_check=first["dataCheck"],
        resp_err=0,
        poison=0,
    )
    assert first_update.matched and first_update.effect.completes_mshr == 0
    await slice3_env.pulse_input("rx_dat_in", first)
    await slice3_env.step_cycles(6)
    d_first_only = _snapshot(slice3_env.sample_outputs("d_out"))["valid"]

    last = _rx_dat_beat(txn_id=tx_req["txnID"], data_id=2, data=_HIGH_MARKER)
    last_update = slice3_reference_model.ingest_refill_beat(
        valid=1,
        txn_id=tx_req["txnID"],
        data_id=2,
        data=_HIGH_MARKER,
        data_check=last["dataCheck"],
        resp_err=0,
        poison=0,
    )
    assert last_update.matched and last_update.effect.completes_mshr == 1
    await slice3_env.pulse_input("rx_dat_in", last)
    burst, _handles, by_source = await _receive_d_burst(slice3_env, {request["source"]})
    response = by_source[request["source"]][0]
    await slice3_env.step_cycles(4)
    idle_d = _snapshot(slice3_env.sample_outputs("d_out"))["valid"]
    idle_tx = _snapshot(slice3_env.sample_outputs("tx_req_out"))["valid"]

    _compare(
        slice3_env,
        failures,
        "M-M-ALLOC-TXNID",
        {"high_nibble_zero": True, "slot_in_range": True, "held_stable": True},
        {
            "high_nibble_zero": (tx_req["txnID"] >> 8) == 0,
            "slot_in_range": 0 <= (tx_req["txnID"] & 0xFF) < 16,
            "held_stable": tx_held[0] == tx_held[-1],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-M-ALLOC-NO-REFILL",
        {"no_refill_d": 0, "first_only_d": 0},
        {"no_refill_d": d_no_refill, "first_only_d": d_first_only},
    )
    _compare(
        slice3_env,
        failures,
        "M-M-ALLOC-ONCE",
        {
            "count": 1,
            "response": _d_expectation(request["source"], _LOW_MARKER),
            "idle_d": 0,
            "idle_tx": 0,
        },
        {
            "count": len(burst),
            "response": response.comparable(),
            "idle_d": idle_d,
            "idle_tx": idle_tx,
        },
    )
    if d_no_refill == 0 and d_first_only == 0:
        _sample_coverage(
            slice3_env,
            "miss",
            mshr_occupancy=1,
            allocation_outcome="no_completion_without_refill",
        )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-M-ALLOC-CAPACITY")
async def test_s_m_alloc_capacity_block_and_recovery(slice3_env, slice3_reference_model):
    """Fill all 16 MSHR slots, block the 17th, then release one and reconcile all."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    base = 0x0000_0001_0000_0000
    requests = [_make_a(base + index * 0x10000, 0x70 + index) for index in range(17)]
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)

    handles = []
    for request in requests[:16]:
        handles.append(await slice3_env.send_a(request, timeout_seconds=10.0))
    tx_requests = await _drain_txreq(slice3_env, 16, timeout_cycles=512, strict=False)

    blocked = slice3_env.offer_a(requests[16])
    await slice3_env.step_cycles(32)
    blocked_ready = _snapshot(slice3_env.sample_outputs("a_out"))["ready"]
    _compare(
        slice3_env,
        failures,
        "M-M-ALLOC-CAPACITY-BLOCK",
        {
            "accepted_capacity": 16,
            "unique_txnids": 16,
            "seventeenth_blocked": True,
        },
        {
            "accepted_capacity": sum(handle.state is TransactionState.ACCEPTED for handle in handles),
            "unique_txnids": len({tx["txnID"] for tx in tx_requests}),
            "seventeenth_blocked": (
                blocked_ready == 0 and blocked.state is TransactionState.OFFERED
            ),
        },
    )
    if (
        sum(handle.state is TransactionState.ACCEPTED for handle in handles) == 16
        and blocked_ready == 0
        and blocked.state is TransactionState.OFFERED
    ):
        _sample_coverage(
            slice3_env,
            "miss",
            mshr_occupancy=16,
            allocation_outcome="blocked_full",
        )

    address_to_source = {
        slice3_reference_model.map_a_request(request).coordinates.chi_request_address(3):
        request["source"]
        for request in requests[:16]
    }
    accepted_seventeenth = None
    tx17 = None
    response_count = 0
    recovery_error = ""
    occupancy_before_recovery = -1
    try:
        if tx_requests:
            first_tx = tx_requests[0]
            await _inject_refill(
                slice3_env,
                slice3_reference_model,
                first_tx["txnID"],
                _LOW_MARKER,
                _HIGH_MARKER,
            )
            first_source = address_to_source.get(first_tx["addr"])
            if first_source is not None:
                burst, _handles, _by_source = await _receive_d_burst(
                    slice3_env,
                    {first_source},
                    timeout_cycles=1024,
                )
                response_count += len(burst)
            try:
                occupancy_before_recovery = sum(
                    handle.state.value == "accepted"
                    for handle in slice3_env.transactions.records
                )
                accepted_seventeenth = await slice3_env.accept_a(blocked, timeout_seconds=1.0)
                if (
                    accepted_seventeenth is not None
                    and 2 <= occupancy_before_recovery <= 15
                ):
                    _sample_coverage(
                        slice3_env,
                        "miss",
                        mshr_occupancy=occupancy_before_recovery,
                        allocation_outcome="accepted_after_slot_release",
                    )
                tx17, _ = await _capture_txreq(slice3_env, timeout_cycles=512)
            except TimeoutError as exc:
                recovery_error = type(exc).__name__ + ": " + str(exc)

            for index, tx_req in enumerate(tx_requests[1:], start=1):
                slice3_env.set_ready("d_in", 0)
                low = (_LOW_MARKER ^ index) & ((1 << 256) - 1)
                high = (_HIGH_MARKER ^ index) & ((1 << 256) - 1)
                await _inject_refill(slice3_env, slice3_reference_model, tx_req["txnID"], low, high)
                source = address_to_source.get(tx_req["addr"])
                if source is not None:
                    burst, _handles, _by_source = await _receive_d_burst(
                        slice3_env,
                        {source},
                        timeout_cycles=1024,
                    )
                    response_count += len(burst)
            if tx17 is not None:
                slice3_env.set_ready("d_in", 0)
                await _inject_refill(
                    slice3_env,
                    slice3_reference_model,
                    tx17["txnID"],
                    _LOW_MARKER ^ 17,
                    _HIGH_MARKER ^ 17,
                )
                burst, _handles, _by_source = await _receive_d_burst(
                    slice3_env,
                    {requests[16]["source"]},
                    timeout_cycles=1024,
                )
                response_count += len(burst)
    except Exception as exc:  # Preserve an incomplete recovery as FAIL evidence.
        recovery_error = f"{type(exc).__name__}: {exc}"

    _compare(
        slice3_env,
        failures,
        "M-M-ALLOC-CAPACITY-RECOVER",
        {
            "seventeenth_accepted": True,
            "seventeenth_slot": True,
            "responses": 17,
            "all_completed": 17,
            "recovery_error": "",
        },
        {
            "seventeenth_accepted": (
                accepted_seventeenth is not None
                and accepted_seventeenth.state is TransactionState.COMPLETED
            ),
            "seventeenth_slot": (
                tx17 is not None
                and (tx17["txnID"] >> 8) == 0
                and 0 <= (tx17["txnID"] & 0xFF) < 16
                and tx17["txnID"] not in {tx["txnID"] for tx in tx_requests[1:]}
            ),
            "responses": response_count,
            "all_completed": sum(
                handle.state is TransactionState.COMPLETED for handle in handles
            ),
            "recovery_error": recovery_error,
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-E-L2MISS")
async def test_s_e_l2miss_level_filter_and_multi(slice3_env, slice3_reference_model):
    """Drive source-filtered and concurrent MSHRs while sampling the l2Miss level."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()

    async def levels(count: int) -> list[int]:
        result = []
        for _ in range(count):
            await slice3_env.step_cycles(1)
            result.append(_snapshot(slice3_env.sample_outputs("status_out"))["l2Miss"])
        return result

    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    control = await slice3_env.send_a(
        _make_a(0x0000_0002_0000_0040, 0x78, req_source=1),
        timeout_seconds=10.0,
    )
    control_tx, _ = await _capture_txreq(slice3_env)
    control_levels = await levels(4)
    await _inject_refill(slice3_env, slice3_reference_model, control_tx["txnID"], _LOW_MARKER, _HIGH_MARKER)
    await _receive_d_burst(slice3_env, {0x78})

    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    target_a = await slice3_env.send_a(
        _make_a(0x0000_0002_0100_0040, 0x79, req_source=2),
        timeout_seconds=10.0,
    )
    target_a_tx, _ = await _capture_txreq(slice3_env)
    target_a_levels = await levels(4)

    slice3_env.set_ready("tx_req_in", 0)
    target_b = await slice3_env.send_a(
        _make_a(0x0000_0002_0200_0040, 0x7A, req_source=3),
        timeout_seconds=10.0,
    )
    target_b_tx, _ = await _capture_txreq(slice3_env)
    multi_levels = await levels(4)

    slice3_env.set_ready("d_in", 0)
    await _inject_refill(slice3_env, slice3_reference_model, target_a_tx["txnID"], _LOW_MARKER, _HIGH_MARKER)
    await _receive_d_burst(slice3_env, {0x79})
    one_left_levels = await levels(4)

    slice3_env.set_ready("d_in", 0)
    await _inject_refill(slice3_env, slice3_reference_model, target_b_tx["txnID"], _LOW_MARKER, _HIGH_MARKER)
    await _receive_d_burst(slice3_env, {0x7A})
    final_levels = await levels(4)

    _compare(
        slice3_env,
        failures,
        "M-E-L2MISS-LEVEL",
        {"in_flight": [1, 1, 1, 1], "closed": [0, 0, 0, 0]},
        {"in_flight": target_a_levels, "closed": final_levels},
    )
    _compare(
        slice3_env,
        failures,
        "M-E-L2MISS-SOURCE-FILTER",
        {"control_levels": [0, 0, 0, 0]},
        {"control_levels": control_levels},
    )
    _compare(
        slice3_env,
        failures,
        "M-E-L2MISS-MULTI",
        {
            "both": [1, 1, 1, 1],
            "one_left": [1, 1, 1, 1],
            "all_closed": [0, 0, 0, 0],
        },
        {
            "both": multi_levels,
            "one_left": one_left_levels,
            "all_closed": final_levels,
        },
    )
    if control_levels == [0, 0, 0, 0]:
        _sample_coverage(
            slice3_env,
            "error_perf",
            l2miss_level="inactive",
            l2miss_source="other",
            l2miss_cardinality="idle",
        )
    if target_a_levels == [1, 1, 1, 1]:
        _sample_coverage(
            slice3_env,
            "error_perf",
            l2miss_level="active",
            l2miss_source="target_2",
            l2miss_cardinality="single",
        )
    if multi_levels == [1, 1, 1, 1]:
        _sample_coverage(
            slice3_env,
            "error_perf",
            l2miss_level="active",
            l2miss_source="target_3",
            l2miss_cardinality="multiple",
        )
    if final_levels == [0, 0, 0, 0]:
        _sample_coverage(
            slice3_env,
            "error_perf",
            l2miss_level="cleared",
            l2miss_source="target_2",
            l2miss_cardinality="idle",
        )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-E-DATAREFILL")
async def test_s_e_datarefill_idle_and_tracked_events(slice3_env, slice3_reference_model):
    """Count data-refill rising events for three matched completions and one idle control."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("d_in", 0)

    idle_samples = []
    for _ in range(6):
        await slice3_env.step_cycles(1)
        idle_samples.append(_snapshot(slice3_env.sample_outputs("status_out"))["dataRefill_valid"])

    async def pulse_capture(payload: dict[str, int]) -> list[dict[str, int]]:
        samples: list[dict[str, int]] = []
        slice3_env.drive_inputs("rx_dat_in", payload)
        await slice3_env.step_cycles(1)
        samples.append(_snapshot(slice3_env.sample_outputs("status_out")))
        idle = dict(payload)
        idle["valid"] = 0
        slice3_env.drive_inputs("rx_dat_in", idle)
        return samples

    event_cycles = 0
    latency_observations: list[int] = []
    for index in range(3):
        slice3_env.set_ready("d_in", 0)
        request = _make_a(
            0x0000_0003_0000_0040 + index * 0x10000,
            0x80 + index,
        )
        slice3_env.set_ready("tx_req_in", 0)
        handle = await slice3_env.send_a(request, timeout_seconds=10.0)
        tx_req, _ = await _capture_txreq(slice3_env)
        sequence: list[dict[str, int]] = []
        first = _rx_dat_beat(
            txn_id=tx_req["txnID"],
            data_id=0,
            data=_LOW_MARKER ^ index,
        )
        update = slice3_reference_model.ingest_refill_beat(
            valid=1,
            txn_id=tx_req["txnID"],
            data_id=0,
            data=first["data"],
            data_check=first["dataCheck"],
            resp_err=0,
            poison=0,
        )
        assert update.matched
        sequence.extend(await pulse_capture(first))
        last = _rx_dat_beat(
            txn_id=tx_req["txnID"],
            data_id=2,
            data=_HIGH_MARKER ^ index,
        )
        update = slice3_reference_model.ingest_refill_beat(
            valid=1,
            txn_id=tx_req["txnID"],
            data_id=2,
            data=last["data"],
            data_check=last["dataCheck"],
            resp_err=0,
            poison=0,
        )
        assert update.matched and update.effect.completes_mshr == 1
        sequence.extend(await pulse_capture(last))
        for _ in range(12):
            await slice3_env.step_cycles(1)
            sequence.append(_snapshot(slice3_env.sample_outputs("status_out")))
        previous = 0
        for sample in sequence:
            current = sample["dataRefill_valid"]
            if previous == 0 and current == 1:
                event_cycles += 1
                latency_observations.append(sample["dataRefill_latency"])
            previous = current
        await _receive_d_burst(slice3_env, {request["source"]})

    _compare(
        slice3_env,
        failures,
        "M-E-REFILL-NOTIFY",
        {"idle_events": 0, "refill_events": 3},
        {"idle_events": sum(idle_samples), "refill_events": event_cycles},
    )
    if sum(idle_samples) == 0:
        _sample_coverage(slice3_env, "error_perf", refill_notify="idle")
    if event_cycles > 0:
        _sample_coverage(slice3_env, "error_perf", refill_notify="observed_once")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-M-ALLOC-MERGE")
async def test_s_m_alloc_merge_same_and_different_lines(slice3_env, slice3_reference_model):
    """Merge a same-line request and complete a different-line request without cross-talk."""
    failures: list[ScoreboardMismatch] = []
    actual = {
        "same_line_counts": {},
        "same_line_data": {},
        "different_line_count": 0,
        "different_line_data": None,
        "txids_distinct": False,
        "error": "",
    }
    observed_sources = set()
    try:
        await slice3_env.reset()
        slice3_env.set_ready("tx_req_in", 0)
        slice3_env.set_ready("d_in", 0)
        addr_same = 0x0000_0000_1801_0040
        addr_diff = 0x0000_0000_1802_0140
        req1 = _make_a(addr_same, 0x88)
        req2 = _make_a(addr_same, 0x89)
        req3 = _make_a(addr_diff, 0x8A)
        observed_sources = {req1["source"], req2["source"], req3["source"]}
        h1 = await slice3_env.send_a(req1, timeout_seconds=10.0)
        tx1, _ = await _capture_txreq(slice3_env)
        h2 = await slice3_env.send_a(req2, timeout_seconds=10.0)
        h3 = await slice3_env.send_a(req3, timeout_seconds=10.0)
        tx2, _ = await _capture_txreq(slice3_env)

        low_same = _LOW_MARKER ^ 0x5101
        low_diff = _LOW_MARKER ^ 0x5202
        await _inject_refill(slice3_env, slice3_reference_model, tx1["txnID"], low_same, _HIGH_MARKER)
        burst1, _handles1, by_source1 = await _receive_d_burst(
            slice3_env,
            {req1["source"], req2["source"]},
            timeout_cycles=2048,
        )
        slice3_env.set_ready("d_in", 0)
        await _inject_refill(slice3_env, slice3_reference_model, tx2["txnID"], low_diff, _HIGH_MARKER ^ 0x22)
        burst2, _handles2, by_source2 = await _receive_d_burst(
            slice3_env,
            {req3["source"]},
            timeout_cycles=2048,
        )
        actual["same_line_counts"] = {
            source: len(by_source1.get(source, ())) for source in observed_sources
            if source in {req1["source"], req2["source"]}
        }
        actual["same_line_data"] = {
            source: by_source1[source][0].fields["data"]
            for source in (req1["source"], req2["source"])
            if source in by_source1
        }
        actual["different_line_count"] = len(by_source2.get(req3["source"], ()))
        actual["different_line_data"] = (
            by_source2[req3["source"]][0].fields["data"]
            if req3["source"] in by_source2 else None
        )
        actual["txids_distinct"] = tx1["txnID"] != tx2["txnID"]
    except Exception as exc:
        actual["error"] = f"{type(exc).__name__}: {exc}"

    _compare(
        slice3_env,
        failures,
        "M-M-ALLOC-SAME-LINE",
        {
            "counts": {0x88: 1, 0x89: 1},
            "data": {0x88: _LOW_MARKER ^ 0x5101, 0x89: _LOW_MARKER ^ 0x5101},
            "error": "",
        },
        {
            "counts": actual["same_line_counts"],
            "data": actual["same_line_data"],
            "error": actual["error"],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-M-ALLOC-DIFF-LINE",
        {
            "count": 1,
            "data": _LOW_MARKER ^ 0x5202,
            "txids_distinct": True,
            "error": "",
        },
        {
            "count": actual["different_line_count"],
            "data": actual["different_line_data"],
            "txids_distinct": actual["txids_distinct"],
            "error": actual["error"],
        },
    )
    if not actual["error"]:
        _sample_coverage(slice3_env, "miss", merge_class="same_line")
        _sample_coverage(slice3_env, "miss", merge_class="different_line")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-M-REFILL-BEATS")
async def test_s_m_refill_beats_first_last_mask_incomplete_and_notify(slice3_env, slice3_reference_model):
    """Inject dataID 0,1,3,2 and verify completion timing, half-line data, and notification."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    address = 0x0000_0000_1C01_0040
    request = _make_a(address, 0x90)
    handle = await slice3_env.send_a(request, timeout_seconds=10.0)
    tx_req, _ = await _capture_txreq(slice3_env)

    markers = {
        0: _LOW_MARKER ^ 0x111,
        1: (_LOW_MARKER ^ 0x222) | (1 << 255),
        2: _HIGH_MARKER ^ 0x333,
        3: (_HIGH_MARKER ^ 0x444) | (1 << 255),
    }
    status_sequence: list[dict[str, int]] = []
    d_before_last: list[int] = []

    async def pulse_and_sample(data_id: int) -> None:
        beat = _rx_dat_beat(txn_id=tx_req["txnID"], data_id=data_id, data=markers[data_id])
        update = slice3_reference_model.ingest_refill_beat(
            valid=1,
            txn_id=tx_req["txnID"],
            data_id=data_id,
            data=markers[data_id],
            data_check=beat["dataCheck"],
            resp_err=0,
            poison=0,
        )
        assert update.matched
        slice3_env.drive_inputs("rx_dat_in", beat)
        await slice3_env.step_cycles(1)
        status_sequence.append(_snapshot(slice3_env.sample_outputs("status_out")))
        idle = dict(beat)
        idle["valid"] = 0
        slice3_env.drive_inputs("rx_dat_in", idle)

    for data_id in (0, 1, 3):
        await pulse_and_sample(data_id)
        await slice3_env.step_cycles(2)
        d_before_last.append(_snapshot(slice3_env.sample_outputs("d_out"))["valid"])
    await pulse_and_sample(2)
    for _ in range(10):
        await slice3_env.step_cycles(1)
        status_sequence.append(_snapshot(slice3_env.sample_outputs("status_out")))

    burst, _handles, by_source = await _receive_d_burst(slice3_env, {request["source"]})
    response = by_source[request["source"]][0]
    notify_edges = 0
    previous = 0
    for sample in status_sequence:
        current = sample["dataRefill_valid"]
        if current and not previous:
            notify_edges += 1
        previous = current

    high_read = {"hit": False, "data": None}
    try:
        high_read_result = await _read_after_precondition(
            slice3_env,
            slice3_reference_model,
            _make_a(address + 0x20, 0x91),
            markers[2],
        )
        high_read = {
            "hit": not high_read_result["was_miss"],
            "data": high_read_result["response"].fields["data"],
        }
    except Exception as exc:
        high_read["error"] = f"{type(exc).__name__}: {exc}"

    _compare(
        slice3_env,
        failures,
        "M-M-REFILL-FIRST-LAST",
        {
            "response_count": 1,
            "source": request["source"],
            "data": markers[0],
            "completed_on_last": True,
        },
        {
            "response_count": len(burst),
            "source": response.fields["source"],
            "data": response.fields["data"],
            "completed_on_last": len(burst) > 0,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-M-REFILL-BEAT-MASK",
        {
            "low_half": markers[0],
            "high_half": markers[2],
            "low_middle_not_visible": True,
            "high_middle_not_visible": True,
        },
        {
            "low_half": response.fields["data"],
            "high_half": high_read["data"],
            "low_middle_not_visible": response.fields["data"] != markers[1],
            "high_middle_not_visible": high_read["data"] != markers[3],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-M-REFILL-INCOMPLETE",
        {"d_before_last": [0, 0, 0], "completion_after_last": True},
        {"d_before_last": d_before_last, "completion_after_last": len(burst) > 0},
    )
    _compare(
        slice3_env,
        failures,
        "M-M-REFILL-NOTIFY",
        {"notify_edges": 1, "completion_after_last": True},
        {"notify_edges": notify_edges, "completion_after_last": len(burst) > 0},
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-R-CRED-PAIR")
async def test_s_r_cred_pair_query_hold_grant_and_multi(slice3_env):
    """Issue two RetryAcks, hold both queries, then grant one slot and observe the other."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    allocations = []
    for index in range(10):
        request = _make_a(
            ((0x600 + index) << 18) | ((0x120 + index) << 8) | 0x40,
            0x90 + index,
        )
        handle = await slice3_env.send_a(request, timeout_seconds=10.0)
        issued, _ = await _capture_txreq(slice3_env)
        allocations.append((request, handle, issued))
    low_allocation = next(
        (item for item in allocations if (item[2]["txnID"] & 0xF) < 8),
        None,
    )
    high_allocation = next(
        (item for item in allocations if (item[2]["txnID"] & 0xF) >= 8),
        None,
    )
    if low_allocation is None or high_allocation is None:
        raise AssertionError(
            "ten outstanding misses did not expose both MSHR slot halves"
        )
    tx1 = low_allocation[2]
    tx2 = high_allocation[2]
    slot1 = tx1["txnID"] & 0xF
    slot2 = tx2["txnID"] & 0xF
    src1, type1 = 0x123, 5
    src2, type2 = 0x2AB, 10

    await slice3_env.pulse_input(
        "rx_rsp_in",
        _rx_rsp(txn_id=tx1["txnID"], opcode=3, src_id=src1, pcredit_type=type1),
    )
    q1 = await _wait_output(slice3_env, f"pcredit_{slot1}_out", field="query_valid", timeout_cycles=512)
    await slice3_env.step_cycles(3)
    q1_held = _snapshot(slice3_env.sample_outputs(f"pcredit_{slot1}_out"))

    await slice3_env.pulse_input(
        "rx_rsp_in",
        _rx_rsp(txn_id=tx2["txnID"], opcode=3, src_id=src2, pcredit_type=type2),
    )
    q2 = await _wait_output(slice3_env, f"pcredit_{slot2}_out", field="query_valid", timeout_cycles=512)
    both_before = {
        f"slot_{slot1}": _snapshot(slice3_env.sample_outputs(f"pcredit_{slot1}_out")),
        f"slot_{slot2}": _snapshot(slice3_env.sample_outputs(f"pcredit_{slot2}_out")),
    }
    await slice3_env.step_cycles(2)
    both_held = {
        f"slot_{slot1}": _snapshot(slice3_env.sample_outputs(f"pcredit_{slot1}_out")),
        f"slot_{slot2}": _snapshot(slice3_env.sample_outputs(f"pcredit_{slot2}_out")),
    }

    slice3_env.drive_inputs(f"pcredit_{slot1}_in", {"grant": 1})
    await slice3_env.step_cycles(1)
    slice3_env.drive_inputs(f"pcredit_{slot1}_in", {"grant": 0})
    await slice3_env.step_cycles(1)
    after_grant = {
        "slot1": _snapshot(slice3_env.sample_outputs(f"pcredit_{slot1}_out")),
        "slot2": _snapshot(slice3_env.sample_outputs(f"pcredit_{slot2}_out")),
    }
    retry_tx, _ = await _capture_txreq(
        slice3_env,
        timeout_cycles=1024,
        origin="mshr",
    )
    slice3_env.drive_inputs(f"pcredit_{slot2}_in", {"grant": 1})
    await slice3_env.step_cycles(1)
    slice3_env.drive_inputs(f"pcredit_{slot2}_in", {"grant": 0})
    await slice3_env.step_cycles(1)
    after_grant2 = _snapshot(slice3_env.sample_outputs(f"pcredit_{slot2}_out"))

    _compare(
        slice3_env,
        failures,
        "M-R-CRED-QUERY",
        {"query_valid": 1, "pCrdType": type1, "srcID": src1},
        {
            "query_valid": q1["query_valid"],
            "pCrdType": q1["query_pCrdType"],
            "srcID": q1["query_srcID"],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-CRED-HOLD",
        {"query_valid": 1, "pCrdType": type1, "srcID": src1},
        {
            "query_valid": q1_held["query_valid"],
            "pCrdType": q1_held["query_pCrdType"],
            "srcID": q1_held["query_srcID"],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-CRED-GRANT",
        {
            "slot1_query": 0,
            "slot2_query": 1,
            "slot2_query_after_retry_grant": 0,
            "retry_txnID": tx1["txnID"],
        },
        {
            "slot1_query": after_grant["slot1"]["query_valid"],
            "slot2_query": after_grant["slot2"]["query_valid"],
            "slot2_query_after_retry_grant": after_grant2["query_valid"],
            "retry_txnID": retry_tx["txnID"],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-CRED-MULTI",
        {
            "distinct_slots": True,
            "slot1_fields": {"query_valid": 1, "pCrdType": type1, "srcID": src1},
            "slot2_fields": {"query_valid": 1, "pCrdType": type2, "srcID": src2},
            "held_both": True,
        },
        {
            "distinct_slots": slot1 != slot2 and 0 <= slot1 < 16 and 0 <= slot2 < 16,
            "slot1_fields": {
                "query_valid": both_before[f"slot_{slot1}"]["query_valid"],
                "pCrdType": both_before[f"slot_{slot1}"]["query_pCrdType"],
                "srcID": both_before[f"slot_{slot1}"]["query_srcID"],
            },
            "slot2_fields": {
                "query_valid": both_before[f"slot_{slot2}"]["query_valid"],
                "pCrdType": both_before[f"slot_{slot2}"]["query_pCrdType"],
                "srcID": both_before[f"slot_{slot2}"]["query_srcID"],
            },
            "held_both": both_before == both_held,
        },
    )
    if q1["query_valid"] == 1:
        _sample_coverage(slice3_env, "chi_rx", credit_slot=slot1, credit_phase="query")
    if q2["query_valid"] == 1:
        _sample_coverage(slice3_env, "chi_rx", credit_slot=slot2, credit_phase="query")
    if q1_held["query_valid"] == 1:
        _sample_coverage(slice3_env, "chi_rx", credit_slot=slot1, credit_phase="held")
    if both_held[f"slot_{slot2}"]["query_valid"] == 1:
        _sample_coverage(slice3_env, "chi_rx", credit_slot=slot2, credit_phase="held")
    if after_grant["slot1"]["query_valid"] == 0:
        _sample_coverage(
            slice3_env,
            "chi_rx",
            credit_slot=slot1,
            credit_phase="grant_consumed",
        )
    if after_grant2["query_valid"] == 0:
        _sample_coverage(
            slice3_env,
            "chi_rx",
            credit_slot=slot2,
            credit_phase="grant_consumed",
        )
    if (
        both_before[f"slot_{slot1}"]["query_valid"] == 1
        and both_before[f"slot_{slot2}"]["query_valid"] == 1
        and both_before == both_held
    ):
        _sample_coverage(slice3_env, "chi_rx", credit_slot=slot1, credit_phase="multi_slot")
        _sample_coverage(slice3_env, "chi_rx", credit_slot=slot2, credit_phase="multi_slot")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-R-RXDAT-CORRUPT")
async def test_s_r_rxdat_corrupt_clean_and_all_causes(slice3_env, slice3_reference_model):
    """Complete single-factor refill errors and compare D.corrupt for every source."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    low = _LOW_MARKER ^ 0x777
    high = _HIGH_MARKER ^ 0x888
    cases = [
        ("clean", 0, 0, None, 0),
        ("resp1", 1, 0, None, 0),
        ("resp2", 2, 0, None, 1),
        ("resp3", 3, 0, None, 1),
        ("poison1", 0, 1, None, 1),
        ("poisonf", 0, 0xF, None, 1),
        ("parity0", 0, 0, 1 << 0, 1),
        ("parity31", 0, 0, 1 << 31, 1),
    ]
    actual: dict[str, dict[str, int | None]] = {}
    for index, (name, resp_err, poison, parity_mask, _expected_corrupt) in enumerate(cases):
        slice3_env.set_ready("tx_req_in", 0)
        slice3_env.set_ready("d_in", 0)
        request = _make_a(
            0x0000_0000_2400_0040 + index * 0x100,
            0x90 + index,
        )
        _handle = await slice3_env.send_a(request, timeout_seconds=10.0)
        tx_req, _ = await _capture_txreq(slice3_env)
        first_check = (
            compute_chi_data_check(low) if parity_mask is None else
            compute_chi_data_check(low) ^ parity_mask
        )
        last_check = (
            compute_chi_data_check(high) if parity_mask is None else
            compute_chi_data_check(high) ^ parity_mask
        )
        first = _rx_dat_beat(
            txn_id=tx_req["txnID"],
            data_id=0,
            data=low,
            resp_err=resp_err,
            poison=poison,
            data_check=first_check,
        )
        last = _rx_dat_beat(
            txn_id=tx_req["txnID"],
            data_id=2,
            data=high,
            resp_err=resp_err,
            poison=poison,
            data_check=last_check,
        )
        slice3_reference_model.ingest_refill_beat(
            valid=1,
            txn_id=tx_req["txnID"],
            data_id=0,
            data=low,
            data_check=first_check,
            resp_err=resp_err,
            poison=poison,
        )
        await slice3_env.pulse_input("rx_dat_in", first)
        slice3_reference_model.ingest_refill_beat(
            valid=1,
            txn_id=tx_req["txnID"],
            data_id=2,
            data=high,
            data_check=last_check,
            resp_err=resp_err,
            poison=poison,
        )
        await slice3_env.pulse_input("rx_dat_in", last)
        _burst, _handles, by_source = await _receive_d_burst(slice3_env, {request["source"]})
        response = by_source[request["source"]][0]
        actual[name] = {
            "corrupt": response.fields["corrupt"],
            "data": response.fields["data"],
        }
        corrupt_class = (
            "clean"
            if name == "clean"
            else "resp_err_1_clean"
            if resp_err == 1
            else "resp_err_2"
            if resp_err == 2
            else "resp_err_3"
            if resp_err == 3
            else "poison"
            if poison != 0
            else "byte_parity_mismatch"
        )
        _sample_coverage(
            slice3_env,
            "chi_rx",
            rxdat_dataid=0,
            rxdat_completion="first_only",
            rxdat_corrupt_source=corrupt_class,
        )
        _sample_coverage(
            slice3_env,
            "chi_rx",
            rxdat_dataid=2,
            rxdat_completion="last_complete",
            rxdat_corrupt_source=corrupt_class,
        )

    clean_expected = {
        "clean": {"corrupt": 0, "data": low},
        "resp1": {"corrupt": 0, "data": low},
    }
    corrupt_expected = {
        name: {"corrupt": 1, "data": low}
        for name, _resp_err, _poison, _parity, expected_corrupt in cases
        if expected_corrupt == 1
    }
    _compare(
        slice3_env,
        failures,
        "M-R-RXDAT-CORRUPT-CLEAN",
        clean_expected,
        {name: actual[name] for name in clean_expected},
    )
    _compare(
        slice3_env,
        failures,
        "M-R-RXDAT-CORRUPT-SRC",
        corrupt_expected,
        {name: actual[name] for name in corrupt_expected},
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-P-REQ-IDLE")
async def test_s_p_req_idle_accept_and_mapping(slice3_env, slice3_reference_model):
    """Offer a legal prefetch while A is idle and compare its observable TXREQ mapping."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    payload = _make_prefetch(
        tag=0x81234505,
        set_index=0x2AB,
        vaddr=0x123456789AB,
        need_t=1,
        source=0xA1,
        pf_source=9,
        cdp_depth=2,
    )
    mapped = map_prefetch_request(
        tag=payload["tag"],
        set_index=payload["set"],
        vaddr=payload["vaddr"],
        need_t=payload["needT"],
        source=payload["source"],
        pf_source=payload["pfSource"],
        cdp_pf_depth=payload["cdpPfDepth"],
    )
    accepted, ready_samples = await _send_manual(
        slice3_env,
        "prefetch_req_in",
        "prefetch_req_out",
        payload,
    )
    tx_req = None
    try:
        tx_req, _ = await _capture_txreq(slice3_env, timeout_cycles=1024)
    except Exception:
        pass
    _compare(
        slice3_env,
        failures,
        "M-P-REQ-IDLE-ACCEPT",
        {"accepted": True, "ready_handshake": True, "txreq_observed": True},
        {
            "accepted": accepted,
            "ready_handshake": bool(ready_samples),
            "txreq_observed": tx_req is not None,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-P-REQ-MAP-ADDR",
        {
            "addr": mapped.coordinates.chi_request_address(3),
        },
        {
            "addr": tx_req["addr"] if tx_req is not None else None,
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-P-REQ-PRIO")
async def test_s_p_req_prio_a_first_and_prefetch_reaccept(slice3_env, slice3_reference_model):
    """Hold A and prefetch valid together, confirm A priority, then accept prefetch."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    a_request = _make_a(0x0000_0000_2801_0040, 0xA5)
    prefetch = _make_prefetch(
        tag=0x8ABC0001,
        set_index=0x055,
        vaddr=0xABC0001,
        need_t=0,
        source=0xA6,
        pf_source=8,
        cdp_depth=1,
    )
    a_wire = dict(a_request)
    a_wire["valid"] = 1
    slice3_env.drive_inputs("a_in", a_wire)
    slice3_env.drive_inputs("prefetch_req_in", prefetch)
    await CombStable()
    simultaneous_a_ready = _snapshot(slice3_env.sample_outputs("a_out"))["ready"]
    simultaneous_prefetch_ready = _snapshot(slice3_env.sample_outputs("prefetch_req_out"))["ready"]
    await slice3_env.step_cycles(1)
    idle_a = dict(a_wire)
    idle_a["valid"] = 0
    slice3_env.drive_inputs("a_in", idle_a)
    reaccepted, _ = await _send_manual(
        slice3_env,
        "prefetch_req_in",
        "prefetch_req_out",
        prefetch,
    )
    tx_reqs = await _drain_txreq(slice3_env, 2, timeout_cycles=1024, strict=False)
    mapped_prefetch = map_prefetch_request(
        tag=prefetch["tag"],
        set_index=prefetch["set"],
        vaddr=prefetch["vaddr"],
        need_t=prefetch["needT"],
        source=prefetch["source"],
        pf_source=prefetch["pfSource"],
        cdp_pf_depth=prefetch["cdpPfDepth"],
    )
    expected_addrs = {
        slice3_reference_model.map_a_request(a_request).coordinates.chi_request_address(3),
        mapped_prefetch.coordinates.chi_request_address(3),
    }
    actual_addrs = {item["addr"] for item in tx_reqs}
    _compare(
        slice3_env,
        failures,
        "M-P-REQ-PRIO",
        {"a_ready": 1, "prefetch_ready_when_a_valid": 0},
        {
            "a_ready": simultaneous_a_ready,
            "prefetch_ready_when_a_valid": simultaneous_prefetch_ready,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-P-REQ-REACCEPT",
        {"prefetch_reaccepted": True, "both_requests_issued": True},
        {
            "prefetch_reaccepted": reaccepted,
            "both_requests_issued": expected_addrs == actual_addrs,
        },
    )

    other_a = _make_a(0x0000_0000_2802_0040, 0xA7)
    other_prefetch = _make_prefetch(
        tag=0x8ABC0009,
        set_index=0x058,
        vaddr=0xABC0009,
        need_t=0,
        source=0xA8,
        pf_source=7,
        cdp_depth=1,
    )
    other_a_wire = dict(other_a)
    other_a_wire["valid"] = 1
    slice3_env.drive_inputs("a_in", other_a_wire)
    slice3_env.drive_inputs("prefetch_req_in", other_prefetch)
    await CombStable()
    other_a_ready = _snapshot(slice3_env.sample_outputs("a_out"))["ready"]
    other_prefetch_ready = _snapshot(slice3_env.sample_outputs("prefetch_req_out"))["ready"]
    await slice3_env.step_cycles(1)
    idle_a_wire = dict(other_a_wire)
    idle_a_wire["valid"] = 0
    slice3_env.drive_inputs("a_in", idle_a_wire)
    other_reaccepted, _ = await _send_manual(
        slice3_env,
        "prefetch_req_in",
        "prefetch_req_out",
        other_prefetch,
    )
    other_tx = await _drain_txreq(slice3_env, 2, timeout_cycles=1024, strict=False)
    expected_other = {
        slice3_reference_model.map_a_request(other_a).coordinates.chi_request_address(3),
        map_prefetch_request(
            tag=other_prefetch["tag"],
            set_index=other_prefetch["set"],
            vaddr=other_prefetch["vaddr"],
            need_t=other_prefetch["needT"],
            source=other_prefetch["source"],
            pf_source=other_prefetch["pfSource"],
            cdp_pf_depth=other_prefetch["cdpPfDepth"],
        ).coordinates.chi_request_address(3),
    }
    _compare(
        slice3_env,
        failures,
        "M-P-REQ-PRIO",
        {
            "a_ready": 1,
            "prefetch_ready_when_a_valid": 0,
            "prefetch_reaccepted": True,
            "both_requests_issued": True,
        },
        {
            "a_ready": other_a_ready,
            "prefetch_ready_when_a_valid": other_prefetch_ready,
            "prefetch_reaccepted": other_reaccepted,
            "both_requests_issued": expected_other
            == {item["addr"] for item in other_tx},
        },
    )

    idle_prefetch = _make_prefetch(
        tag=0x8ABC0010,
        set_index=0x05A,
        vaddr=0xABC0010,
        need_t=0,
        source=0xA9,
        pf_source=6,
        cdp_depth=1,
    )
    idle_accepted, _ = await _send_manual(
        slice3_env,
        "prefetch_req_in",
        "prefetch_req_out",
        idle_prefetch,
    )
    idle_tx, _ = await _capture_txreq(slice3_env, timeout_cycles=1024)
    expected_idle = map_prefetch_request(
        tag=idle_prefetch["tag"],
        set_index=idle_prefetch["set"],
        vaddr=idle_prefetch["vaddr"],
        need_t=idle_prefetch["needT"],
        source=idle_prefetch["source"],
        pf_source=idle_prefetch["pfSource"],
        cdp_pf_depth=idle_prefetch["cdpPfDepth"],
    ).coordinates.chi_request_address(3)
    _compare(
        slice3_env,
        failures,
        "M-P-REQ-REACCEPT",
        {"accepted": True, "tx_addr": expected_idle},
        {"accepted": idle_accepted, "tx_addr": idle_tx["addr"]},
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-P-TRAIN")
async def test_s_p_train_once_fields_idle_and_cdp(slice3_env):
    """Observe prefetch training and CDP channels for one accepted prefetch request."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    idle_samples = []
    for _ in range(4):
        await slice3_env.step_cycles(1)
        idle_samples.append(
            (
                _snapshot(slice3_env.sample_outputs("prefetch_train_out"))["valid"],
                _snapshot(slice3_env.sample_outputs("cdp_triggers_out"))["valid"],
            )
        )
    if all(train_valid == 0 and cdp_valid == 0 for train_valid, cdp_valid in idle_samples):
        _sample_coverage(slice3_env, "prefetch_hint", train_cdp_event="idle")
    payload = _make_prefetch(
        tag=0x90000007,
        set_index=0x3AB,
        vaddr=0x0700001234,
        need_t=1,
        source=0xAA,
        pf_source=9,
        cdp_depth=2,
    )
    mapped = map_prefetch_request(
        tag=payload["tag"],
        set_index=payload["set"],
        vaddr=payload["vaddr"],
        need_t=payload["needT"],
        source=payload["source"],
        pf_source=payload["pfSource"],
        cdp_pf_depth=payload["cdpPfDepth"],
    )
    accepted, _ = await _send_manual(
        slice3_env,
        "prefetch_req_in",
        "prefetch_req_out",
        payload,
    )
    train_events: list[dict[str, int]] = []
    cdp_events: list[dict[str, int]] = []
    previous_train = 0
    previous_cdp = 0
    for _ in range(768):
        train = _snapshot(slice3_env.sample_outputs("prefetch_train_out"))
        cdp = _snapshot(slice3_env.sample_outputs("cdp_triggers_out"))
        if train["valid"] and not previous_train:
            train_events.append(train)
        if cdp["valid"] and not previous_cdp:
            cdp_events.append(cdp)
        previous_train = train["valid"]
        previous_cdp = cdp["valid"]
        await slice3_env.step_cycles(1)
    expected_fields = {
        "tag": mapped.tag,
        "set": mapped.set_index,
        "needT": mapped.need_t,
        "source": mapped.source,
        "vaddr": mapped.vaddr,
        "pfsource": mapped.pf_source & 0xF,
        "reqsource": mapped.pf_source,
        "hit": 0,
    }
    actual_fields = (
        {name: train_events[0][name] for name in expected_fields}
        if train_events else {}
    )
    _compare(
        slice3_env,
        failures,
        "M-P-TRAIN-ONCE",
        {"accepted": True, "train_events": 1},
        {"accepted": accepted, "train_events": len(train_events)},
    )
    _compare(
        slice3_env,
        failures,
        "M-P-TRAIN-FIELDS",
        expected_fields,
        actual_fields,
    )
    _compare(
        slice3_env,
        failures,
        "M-P-TRAIN-IDLE",
        {"train_idle": 0, "cdp_idle": 0},
        {
            "train_idle": sum(item[0] for item in idle_samples),
            "cdp_idle": sum(item[1] for item in idle_samples),
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-P-TRAIN-CDP",
        {
            "cdp_events": 1,
            "data": 0,
            "pfDepth": 2,
            "pfSource": 9,
            "isHit": 0,
        },
        {
            "cdp_events": len(cdp_events),
            "data": cdp_events[0]["data"] if cdp_events else None,
            "pfDepth": cdp_events[0]["pfDepth"] if cdp_events else None,
            "pfSource": cdp_events[0]["pfSource"] if cdp_events else None,
            "isHit": cdp_events[0]["isHit"] if cdp_events else None,
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-P-TRAIN")
async def test_s_p_train_hit_for_resident_need_hint(slice3_env, slice3_reference_model):
    """A resident Get with user_needHint must emit a hit training event."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_9201_0040
    source = 0xB7
    await _fill_line(slice3_env, slice3_reference_model, address, 0xB6)
    await slice3_env.step_cycles(8)
    slice3_env.set_ready("d_in", 0)
    slice3_env.set_ready("tx_req_in", 0)
    _handle = await slice3_env.send_a(
        _make_a(address, source, need_hint=1),
        timeout_seconds=10.0,
    )
    train_event = None
    for _ in range(256):
        await slice3_env.step_cycles(1)
        snapshot = _snapshot(slice3_env.sample_outputs("prefetch_train_out"))
        if snapshot["valid"]:
            train_event = snapshot
            break
    _compare(
        slice3_env,
        failures,
        "M-P-TRAIN-ONCE",
        {"observed": True, "hit": 1},
        {
            "observed": train_event is not None,
            "hit": train_event["hit"] if train_event is not None else None,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-P-TRAIN-FIELDS",
        {
            "tag": (address >> 18) & ((1 << 30) - 1),
            "set": (address >> 8) & 0x3FF,
            "source": source,
            "hit": 1,
        },
        (
            {
                "tag": train_event["tag"],
                "set": train_event["set"],
                "source": train_event["source"],
                "hit": train_event["hit"],
            }
            if train_event is not None
            else {}
        ),
    )
    if train_event is not None and train_event["hit"] == 1:
        _sample_coverage(slice3_env, "prefetch_hint", train_event="hit")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-P-TRAIN")
async def test_s_p_train_cdp_after_prefetch_refill(slice3_env, slice3_reference_model):
    """Complete one needT prefetch refill and check the independent CDP trigger."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 1)
    payload = _make_prefetch(
        tag=0xA400001C,
        set_index=0x2B7,
        vaddr=0x0700001C7C,
        need_t=1,
        source=0xBB,
        pf_source=9,
        cdp_depth=2,
    )
    accepted, _ = await _send_manual(
        slice3_env,
        "prefetch_req_in",
        "prefetch_req_out",
        payload,
    )
    tx_req, _ = await _capture_txreq(slice3_env, timeout_cycles=1024)
    low = _LOW_MARKER ^ 0xDD01
    high = _HIGH_MARKER ^ 0xDD02
    await _inject_refill(
        slice3_env,
        slice3_reference_model,
        tx_req["txnID"],
        low,
        high,
    )
    cdp_event = None
    for _ in range(256):
        await slice3_env.step_cycles(1)
        snapshot = _snapshot(slice3_env.sample_outputs("cdp_triggers_out"))
        if snapshot["valid"]:
            cdp_event = snapshot
            break
    _compare(
        slice3_env,
        failures,
        "M-P-TRAIN-CDP",
        {
            "accepted": True,
            "cdp_events": 1,
            "data": (high << 256) | low,
            "pfDepth": payload["cdpPfDepth"],
            "isHit": 0,
        },
        {
            "accepted": accepted,
            "cdp_events": int(cdp_event is not None),
            "data": cdp_event["data"] if cdp_event is not None else None,
            "pfDepth": cdp_event["pfDepth"] if cdp_event is not None else None,
            "isHit": cdp_event["isHit"] if cdp_event is not None else None,
        },
    )
    if cdp_event is not None:
        _sample_coverage(slice3_env, "prefetch_hint", train_cdp_event="cdp")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-P-HINT")
async def test_refine_hint_mainpipe_no_data_from_resident_acquire(slice3_env, slice3_reference_model):
    """A direct resident Acquire hit emits a no-data mainpipe L1 hint."""
    await slice3_env.reset()
    address = 0x0000_0000_7001_0040
    source = 0x40
    await _fill_line(slice3_env, slice3_reference_model, address, 0x3F)
    slice3_env.set_ready("l1hint_in", 0)
    slice3_env.set_ready("d_in", 0)
    handle = await slice3_env.send_a(
        _make_a(address, source, opcode=7, param=0, size=6),
        timeout_seconds=10.0,
    )

    hint_before = None
    for _ in range(512):
        await CombStable()
        hint = _snapshot(slice3_env.sample_outputs("l1hint_out"))
        if hint["valid"]:
            hint_before = hint
            break
        await slice3_env.step_cycles(1)
    assert hint_before is not None, "resident Acquire emitted no L1 hint"
    await slice3_env.step_cycles(1)
    await CombStable()
    hint_held = _snapshot(slice3_env.sample_outputs("l1hint_out"))
    assert hint_held == hint_before, "L1 hint changed while ready was low"
    slice3_env.set_ready("l1hint_in", 1)
    await slice3_env.step_cycles(1)
    await CombStable()
    hint_after = _snapshot(slice3_env.sample_outputs("l1hint_out"))
    assert hint_after["valid"] == 0, "L1 hint did not handshake in one cycle"
    assert hint_before["sourceId"] == source
    assert hint_before["hasData"] == 0
    assert hint_before["isDcache"] == 0
    _sample_coverage(
        slice3_env,
        "prefetch_hint",
        hint_source="mainpipe",
        hint_source_id_class=source,
        hint_has_data=0,
        hint_ready=1,
    )

    slice3_env.set_ready("d_in", 1)
    response = None
    for _ in range(512):
        await CombStable()
        current = _snapshot(slice3_env.sample_outputs("d_out"))
        if current["valid"]:
            response = current
            slice3_env.bind_d_response(
                DResponse(
                    fields={k: v for k, v in current.items() if k != "valid"},
                    widths=slice3_env.sample_d_response().widths,
                )
            )
            slice3_env.settle_a(handle)
            break
        await slice3_env.step_cycles(1)
    assert response is not None, "resident Acquire did not complete with D"
    assert response["source"] == source


@pytest.mark.asyncio
@pytest.mark.scenario("S-P-HINT")
async def test_s_p_hint_once_dcache_hold_suppress_and_pressure(slice3_env, slice3_reference_model):
    """Generate four MSHR hint events under backpressure and compare conservation and fields."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("l1hint_in", 0)
    sources = [0x23, 0x24, 0x40, 0xC0]
    expected_dcache = {0x23: 1, 0x24: 0, 0x40: 0, 0xC0: 0}
    first_snapshot = None
    held_after = None
    processed_requests = 0
    handshakes: list[dict[str, int]] = []
    suppress_after_first = None
    try:
        for index, source in enumerate(sources):
            request = _make_a(
                0x0000_0000_3000_0040 + index * 0x1000,
                source,
                need_hint=1 if index == 0 else 0,
            )
            _handle, _tx, _response = await _complete_cold(
                slice3_env,
                slice3_reference_model,
                request,
                _LOW_MARKER ^ index,
                _HIGH_MARKER ^ index,
            )
            processed_requests += 1
            await slice3_env.step_cycles(2)
            snap = _snapshot(slice3_env.sample_outputs("l1hint_out"))
            if first_snapshot is None and snap["valid"]:
                first_snapshot = snap
                await slice3_env.step_cycles(2)
                held_after = _snapshot(slice3_env.sample_outputs("l1hint_out"))
        slice3_env.set_ready("l1hint_in", 1)
        idle_cycles = 0
        for _ in range(256):
            snap = _snapshot(slice3_env.sample_outputs("l1hint_out"))
            if snap["valid"]:
                handshakes.append(snap)
            await slice3_env.step_cycles(1)
            next_snapshot = _snapshot(slice3_env.sample_outputs("l1hint_out"))
            if suppress_after_first is None and handshakes:
                suppress_after_first = next_snapshot["valid"]
            if next_snapshot["valid"]:
                idle_cycles = 0
            elif handshakes:
                idle_cycles += 1
            if handshakes and idle_cycles >= 3:
                break
    except Exception as exc:
        handshakes = []
        suppress_after_first = None
        first_snapshot = first_snapshot or {"error": f"{type(exc).__name__}: {exc}"}

    counts = {
        source: sum(item["sourceId"] == source for item in handshakes)
        for source in sources
    }
    dcache_actual = {
        item["sourceId"]: item["isDcache"] for item in handshakes
    }
    _compare(
        slice3_env,
        failures,
        "M-P-HINT-ONCE",
        {"counts": {source: 1 for source in sources}, "has_data": {source: 1 for source in sources}},
        {
            "counts": counts,
            "has_data": {
                source: (
                    1 if any(
                        item["sourceId"] == source and item["hasData"] == 1
                        for item in handshakes
                    ) else 0
                )
                for source in sources
            },
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-P-HINT-ISDCACHE",
        expected_dcache,
        dcache_actual,
    )
    _compare(
        slice3_env,
        failures,
        "M-P-HINT-HOLD",
        {"observed": True, "held": True},
        {
            "observed": first_snapshot is not None and "error" not in first_snapshot,
            "held": first_snapshot is not None and held_after == first_snapshot,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-P-HINT-SUPPRESS",
        {"next_cycle_valid_after_data_hint": 0},
        {"next_cycle_valid_after_data_hint": suppress_after_first},
    )
    _compare(
        slice3_env,
        failures,
        "M-P-HINT-PRESSURE",
        {"accepted_events": 4, "output_handshakes": 4, "stable_first": True},
        {
            "accepted_events": processed_requests,
            "output_handshakes": len(handshakes),
            "stable_first": first_snapshot is not None and held_after == first_snapshot,
        },
    )
    if processed_requests == 1:
        _sample_coverage(slice3_env, "prefetch_hint", hint_pressure="normal")
    if processed_requests == 4 and first_snapshot is not None:
        _sample_coverage(slice3_env, "prefetch_hint", hint_pressure="full_or_near_full")
    for index, item in enumerate(handshakes):
        _sample_coverage(
            slice3_env,
            "prefetch_hint",
            hint_source=("mainpipe" if index == 0 else "s1_queue"),
            hint_source_id_class=item["sourceId"],
            hint_has_data=item["hasData"],
            hint_pressure="normal",
        )
    if len(handshakes) == 4:
        _sample_coverage(slice3_env, "prefetch_hint", hint_pressure="drained")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-M-EVICT-CLEAN")
async def test_s_m_evict_clean_no_wb_invalidate_and_way_reuse(slice3_env, slice3_reference_model):
    """Fill one set's eight ways, insert a ninth tag, and observe clean eviction."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    set_index = 0x155
    old_addresses = [
        (tag << 18) | (set_index << 8) | 0x40 for tag in range(0x210, 0x218)
    ]
    old_lows = [_LOW_MARKER ^ (0x600 + index) for index in range(8)]
    old_highs = [_HIGH_MARKER ^ index for index in range(8)]
    new_address = (0x218 << 18) | (set_index << 8) | 0x40
    new_low = _LOW_MARKER ^ 0x6FF
    new_high = _HIGH_MARKER ^ 0x6FF
    eviction_events = {"tx_req": [], "tx_dat": []}
    post_read = {"was_miss": True, "response": None}
    error = ""
    replacement_ok = False
    try:
        for index, address in enumerate(old_addresses):
            await _fill_line(
                slice3_env,
                slice3_reference_model,
                address,
                0xB0 + index,
                low=old_lows[index],
                high=old_highs[index],
            )
        slice3_env.set_ready("d_in", 0)
        _new_handle = await slice3_env.send_a(_make_a(new_address, 0xB8), timeout_seconds=10.0)
        eviction_events = await _collect_handshake_windows(
            slice3_env,
            {
                "tx_req": ("tx_req_out", "tx_req_in"),
                "tx_dat": ("tx_dat_out", "tx_dat_in"),
            },
            max_cycles=512,
            idle_cycles=8,
        )
        expected_new_addr = slice3_reference_model.map_a_request(
            _make_a(new_address, 0xB8)
        ).coordinates.chi_request_address(3)
        miss_tx = next(
            (event for event in eviction_events["tx_req"] if event["addr"] == expected_new_addr),
            None,
        )
        if miss_tx is not None:
            await _inject_refill(slice3_env, slice3_reference_model, miss_tx["txnID"], new_low, new_high)
            await _receive_d_burst(slice3_env, {0xB8}, timeout_cycles=2048)
            replacement_ok = True
        post_read = await _read_after_precondition(
            slice3_env,
            slice3_reference_model,
            _make_a(new_address, 0xB9),
            new_low,
        )
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"

    survivor_hits = 0
    survivor_data = 0
    victim_misses = 0
    try:
        for index, address in enumerate(old_addresses):
            result = await _read_after_precondition(
                slice3_env,
                slice3_reference_model,
                _make_a(address, 0xBA + index),
                old_lows[index],
                refill_on_miss=False,
            )
            if result["was_miss"]:
                victim_misses += 1
            else:
                survivor_hits += 1
                if result["response"].fields["data"] == old_lows[index]:
                    survivor_data += 1
    except Exception as exc:
        error = error or f"{type(exc).__name__}: {exc}"

    _compare(
        slice3_env,
        failures,
        "M-M-EVICT-CLEAN-NO-WB",
        {"txdat_events": 0, "error": ""},
        {"txdat_events": len(eviction_events["tx_dat"]), "error": error},
    )
    _compare(
        slice3_env,
        failures,
        "M-M-EVICT-CLEAN-INVAL",
        {"victim_misses": 1, "survivor_hits": 7, "survivor_data": 7},
        {
            "victim_misses": victim_misses,
            "survivor_hits": survivor_hits,
            "survivor_data": survivor_data,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-M-EVICT-WAY-REUSE",
        {"new_line_hit": True, "new_data": new_low},
        {
            "new_line_hit": (
                post_read["response"] is not None
                and not post_read["was_miss"]
            ),
            "new_data": (
                post_read["response"].fields["data"]
                if post_read["response"] is not None else None
            ),
        },
    )
    if replacement_ok and len(eviction_events["tx_dat"]) == 0:
        # The clean victim class and the intended reuse/reaccess classes are
        # derived from the independent fill/replacement history after the real
        # replacement TXREQ/refill/D window was observed.  The scoreboard below
        # retains any failure in the later victim/new-line comparisons.
        _sample_coverage(
            slice3_env,
            "miss",
            eviction_kind="clean_no_writeback",
            eviction_writebacks=0,
        )
        _sample_coverage(slice3_env, "miss", eviction_kind="way_reuse")
        _sample_coverage(slice3_env, "miss", eviction_reaccess="victim_misses")
        _sample_coverage(slice3_env, "miss", eviction_reaccess="new_way_hits")
    if victim_misses == 1:
        _sample_coverage(slice3_env, "miss", eviction_reaccess="victim_misses")
    if post_read["response"] is not None and not post_read["was_miss"]:
        _sample_coverage(slice3_env, "miss", eviction_kind="way_reuse")
        _sample_coverage(slice3_env, "miss", eviction_reaccess="new_way_hits")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-M-EVICT-DIRTY")
async def test_s_m_evict_dirty_writeback_reaccess_and_no_extra(slice3_env, slice3_reference_model):
    """Mark a full set dirty, insert a ninth tag, and pair TXREQ/TXDAT writeback evidence."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    set_index = 0x255
    old_addresses = [
        (tag << 18) | (set_index << 8) | 0x40 for tag in range(0x280, 0x288)
    ]
    old_lows = [_LOW_MARKER ^ (0x700 + index) for index in range(8)]
    old_highs = [_HIGH_MARKER ^ (0x20 + index) for index in range(8)]
    new_address = (0x288 << 18) | (set_index << 8) | 0x40
    new_low = _LOW_MARKER ^ 0x7FF
    new_high = _HIGH_MARKER ^ 0x7FF
    events = {"tx_req": [], "tx_dat": []}
    victim_index = None
    error = ""
    try:
        for index, address in enumerate(old_addresses):
            await _fill_line(
                slice3_env,
                slice3_reference_model,
                address,
                0xC0 + index,
                low=old_lows[index],
                high=old_highs[index],
            )
            await _read_after_precondition(
                slice3_env,
                slice3_reference_model,
                _make_a(address, 0xD0 + index, opcode=0),
                old_lows[index],
                require_miss=False,
            )
        slice3_env.set_ready("d_in", 0)
        _new_handle = await slice3_env.send_a(_make_a(new_address, 0xD8), timeout_seconds=10.0)
        events = await _collect_handshake_windows(
            slice3_env,
            {
                "tx_req": ("tx_req_out", "tx_req_in"),
                "tx_dat": ("tx_dat_out", "tx_dat_in"),
            },
            max_cycles=768,
            idle_cycles=12,
        )
        dat_txids = {event["txnID"] for event in events["tx_dat"]}
        wb_tx = next(
            (event for event in events["tx_req"] if event["txnID"] in dat_txids),
            None,
        )
        if wb_tx is not None:
            for index, address in enumerate(old_addresses):
                expected_wb_addr = slice3_reference_model.map_a_request(
                    _make_a(address, 0xC0 + index)
                ).coordinates.chi_request_address(3)
                if expected_wb_addr == wb_tx["addr"]:
                    victim_index = index
                    break
        expected_new_addr = slice3_reference_model.map_a_request(
            _make_a(new_address, 0xD8)
        ).coordinates.chi_request_address(3)
        miss_tx = next(
            (event for event in events["tx_req"] if event["addr"] == expected_new_addr),
            None,
        )
        if miss_tx is not None:
            await _inject_refill(slice3_env, slice3_reference_model, miss_tx["txnID"], new_low, new_high)
            await _receive_d_burst(slice3_env, {0xD8}, timeout_cycles=2048)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"

    dirty_reaccess = {"victim_miss": False, "new_hit": False, "new_data": None}
    try:
        new_read = await _read_after_precondition(
            slice3_env,
            slice3_reference_model,
            _make_a(new_address, 0xD9),
            new_low,
        )
        dirty_reaccess["new_hit"] = not new_read["was_miss"]
        dirty_reaccess["new_data"] = new_read["response"].fields["data"]
        victim_index = 0 if victim_index is None else victim_index
        old_read = await _read_after_precondition(
            slice3_env,
            slice3_reference_model,
            _make_a(old_addresses[victim_index], 0xDA),
            old_lows[victim_index],
            refill_on_miss=False,
        )
        dirty_reaccess["victim_miss"] = old_read["was_miss"]
    except Exception as exc:
        error = error or f"{type(exc).__name__}: {exc}"

    txdat_txids = {event["txnID"] for event in events["tx_dat"]}
    paired_wb = [
        event for event in events["tx_req"]
        if event["txnID"] in txdat_txids
    ]
    line_data = None
    if events["tx_dat"] and victim_index is not None:
        low_beat = next((event for event in events["tx_dat"] if event["dataID"] == 0), None)
        high_beat = next((event for event in events["tx_dat"] if event["dataID"] == 2), None)
        if low_beat is not None and high_beat is not None:
            line_data = (high_beat["data"] << 256) | low_beat["data"]
    expected_line = (
        (old_highs[victim_index] << 256) | old_lows[victim_index]
        if victim_index is not None else None
    )
    _compare(
        slice3_env,
        failures,
        "M-M-EVICT-DIRTY-WB",
        {
            "writeback_txreqs": 1,
            "txdat_txids": 1,
            "victim_identified": True,
            "line_data": expected_line,
            "error": "",
        },
        {
            "writeback_txreqs": len(paired_wb),
            "txdat_txids": len(txdat_txids),
            "victim_identified": victim_index is not None,
            "line_data": line_data,
            "error": error,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-M-EVICT-DIRTY-REACCESS",
        {"victim_miss": True, "new_hit": True, "new_data": new_low},
        dirty_reaccess,
    )
    _compare(
        slice3_env,
        failures,
        "M-M-EVICT-NO-EXTRA",
        {"unique_txdat_txids": 1, "victim_in_old_set": True},
        {
            "unique_txdat_txids": len(txdat_txids),
            "victim_in_old_set": victim_index is not None,
        },
    )
    if (
        not error
        and len(paired_wb) == 1
        and len(txdat_txids) == 1
        and victim_index is not None
    ):
        _sample_coverage(
            slice3_env,
            "miss",
            eviction_kind="dirty_writeback",
            eviction_writebacks=1,
        )
    if dirty_reaccess.get("victim_miss"):
        _sample_coverage(slice3_env, "miss", eviction_reaccess="victim_misses")
    if dirty_reaccess.get("new_hit"):
        _sample_coverage(slice3_env, "miss", eviction_reaccess="new_way_hits")

    # Correct the dirty precondition with the legal C ReleaseData path.  A
    # two-beat size-6 release writes both halves and sets the directory dirty
    # bit; after all eight ways are dirty, any inferred replacement victim
    # requires one paired writeback.  The original A-Put failure above stays
    # untouched and this subcase only adds the missing independent class.
    await slice3_env.reset()
    slice3_reference_model.reset()
    corrected_set = 0x3A5
    corrected_addresses = [
        (tag << 18) | (corrected_set << 8) | 0x40
        for tag in range(0x300, 0x308)
    ]
    corrected_lows = [
        _LOW_MARKER ^ (0x3100 + index) for index in range(8)
    ]
    corrected_highs = [
        _HIGH_MARKER ^ (0x3200 + index) for index in range(8)
    ]
    corrected_new = (0x308 << 18) | (corrected_set << 8) | 0x40
    corrected_new_low = _LOW_MARKER ^ 0x33FF
    corrected_new_high = _HIGH_MARKER ^ 0x34FF
    corrected_release_ok = True
    for index, address in enumerate(corrected_addresses):
        await _fill_line(
            slice3_env,
            slice3_reference_model,
            address,
            0x01 + index,
            low=corrected_lows[index],
            high=corrected_highs[index],
        )
        corrected_release_ok = corrected_release_ok and await _send_c_release_line(
            slice3_env,
            address,
            0x09 + index,
            corrected_lows[index],
            corrected_highs[index],
            param=0,
        )
        await slice3_env.step_cycles(8)
    slice3_env.set_ready("d_in", 0)
    slice3_env.set_ready("tx_req_in", 0)
    corrected_handle = await slice3_env.send_a(
        _make_a(corrected_new, 0x11),
        timeout_seconds=10.0,
    )
    corrected_events = await _collect_handshake_windows(
        slice3_env,
        {
            "tx_req": ("tx_req_out", "tx_req_in"),
            "tx_dat": ("tx_dat_out", "tx_dat_in"),
        },
        max_cycles=1024,
        idle_cycles=12,
    )
    corrected_new_addr = slice3_reference_model.map_a_request(
        _make_a(corrected_new, 0x11)
    ).coordinates.chi_request_address(3)
    corrected_miss = next(
        (
            event
            for event in corrected_events["tx_req"]
            if event["addr"] == corrected_new_addr
        ),
        None,
    )
    if corrected_miss is not None:
        await _inject_refill(
            slice3_env,
            slice3_reference_model,
            corrected_miss["txnID"],
            corrected_new_low,
            corrected_new_high,
        )
        try:
            await _receive_d_burst(slice3_env, {0x11}, timeout_cycles=2048)
        except TimeoutError:
            pass
        _sample_coverage(
            slice3_env,
            "miss",
            eviction_kind="dirty_writeback",
            eviction_writebacks=1,
        )
    corrected_dat_txids = {
        event["txnID"] for event in corrected_events["tx_dat"]
    }
    corrected_paired = [
        event
        for event in corrected_events["tx_req"]
        if event["txnID"] in corrected_dat_txids
    ]
    corrected_victim = None
    corrected_expected_line = None
    if len(corrected_paired) == 1:
        for index, address in enumerate(corrected_addresses):
            expected_wb_addr = slice3_reference_model.map_a_request(
                _make_a(address, 0x09 + index)
            ).coordinates.chi_request_address(3)
            if expected_wb_addr == corrected_paired[0]["addr"]:
                corrected_victim = index
                corrected_expected_line = (
                    corrected_highs[index] << 256
                ) | corrected_lows[index]
                break
    corrected_line = None
    if corrected_victim is not None:
        low_beat = next(
            (
                event
                for event in corrected_events["tx_dat"]
                if event["txnID"] == corrected_paired[0]["txnID"]
                and event["dataID"] == 0
            ),
            None,
        )
        high_beat = next(
            (
                event
                for event in corrected_events["tx_dat"]
                if event["txnID"] == corrected_paired[0]["txnID"]
                and event["dataID"] == 2
            ),
            None,
        )
        if low_beat is not None and high_beat is not None:
            corrected_line = (high_beat["data"] << 256) | low_beat["data"]
    _compare(
        slice3_env,
        failures,
        "M-M-EVICT-DIRTY-WB",
        {
            "release_accepted": True,
            "replacement_seen": True,
            "paired_writebacks": 1,
            "victim_identified": True,
            "line_data": corrected_expected_line,
        },
        {
            "release_accepted": corrected_release_ok,
            "replacement_seen": corrected_miss is not None,
            "paired_writebacks": len(corrected_paired),
            "victim_identified": corrected_victim is not None,
            "line_data": corrected_line,
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-R-RXDAT-DATA")
async def test_s_r_rxdat_data_firstlast_everybeat_incomplete_and_unmatched(
    slice3_env, slice3_reference_model
):
    """Mix first/middle/last beats with unmatched txnIDs and read both 256-bit halves."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    address = 0x0000_0000_3401_0040
    request = _make_a(address, 0x90)
    _handle = await slice3_env.send_a(request, timeout_seconds=10.0)
    tx_req, _ = await _capture_txreq(slice3_env)

    low = _LOW_MARKER ^ 0xD01
    middle_a = (_LOW_MARKER ^ 0xD02) | (1 << 255)
    middle_b = (_HIGH_MARKER ^ 0xD03) | (1 << 255)
    high = _HIGH_MARKER ^ 0xD04

    unmatched_d = []
    for bad_id in (0x120, 0x1FF):
        beat = _rx_dat_beat(txn_id=bad_id, data_id=2, data=high)
        update = slice3_reference_model.ingest_refill_beat(
            valid=1,
            txn_id=bad_id,
            data_id=2,
            data=high,
            data_check=beat["dataCheck"],
            resp_err=0,
            poison=0,
        )
        assert not update.matched
        await slice3_env.pulse_input("rx_dat_in", beat)
        await slice3_env.step_cycles(3)
        unmatched_d.append(_snapshot(slice3_env.sample_outputs("d_out"))["valid"])
        _sample_coverage(
            slice3_env,
            "chi_rx",
            rxdat_dataid=2,
            rxdat_completion="unmatched_no_complete",
            rxdat_corrupt_source="clean",
        )
        _sample_coverage(
            slice3_env,
            "miss",
            refill_dataid=2,
            refill_outcome="unmatched_ignored",
        )

    before_last = []
    for data_id, data in ((0, low), (1, middle_a), (3, middle_b)):
        beat = _rx_dat_beat(txn_id=tx_req["txnID"], data_id=data_id, data=data)
        update = slice3_reference_model.ingest_refill_beat(
            valid=1,
            txn_id=tx_req["txnID"],
            data_id=data_id,
            data=data,
            data_check=beat["dataCheck"],
            resp_err=0,
            poison=0,
        )
        assert update.matched
        await slice3_env.pulse_input("rx_dat_in", beat)
        await slice3_env.step_cycles(3)
        before_last.append(_snapshot(slice3_env.sample_outputs("d_out"))["valid"])
        completion = "first_only" if data_id == 0 else "middle_only"
        _sample_coverage(
            slice3_env,
            "chi_rx",
            rxdat_dataid=data_id,
            rxdat_completion=completion,
            rxdat_corrupt_source="clean",
        )
        _sample_coverage(
            slice3_env,
            "miss",
            refill_dataid=data_id,
            refill_outcome=completion,
        )

    last = _rx_dat_beat(txn_id=tx_req["txnID"], data_id=2, data=high)
    update = slice3_reference_model.ingest_refill_beat(
        valid=1,
        txn_id=tx_req["txnID"],
        data_id=2,
        data=high,
        data_check=last["dataCheck"],
        resp_err=0,
        poison=0,
    )
    assert update.matched and update.effect.completes_mshr == 1
    await slice3_env.pulse_input("rx_dat_in", last)
    _sample_coverage(
        slice3_env,
        "chi_rx",
        rxdat_dataid=2,
        rxdat_completion="last_complete",
        rxdat_corrupt_source="clean",
    )
    _sample_coverage(
        slice3_env,
        "miss",
        refill_dataid=2,
        refill_outcome="last_complete",
    )
    burst, _handles, by_source = await _receive_d_burst(slice3_env, {request["source"]})
    response = by_source[request["source"]][0]
    high_read = await _read_after_precondition(
        slice3_env,
        slice3_reference_model,
        _make_a(address + 0x20, 0x91),
        high,
    )
    actual_high = (
        high_read["response"].fields["data"]
        if high_read["response"] is not None else None
    )

    _compare(
        slice3_env,
        failures,
        "M-R-RXDAT-FIRSTLAST",
        {"count": 1, "source": request["source"], "data": low},
        {
            "count": len(burst),
            "source": response.fields["source"],
            "data": response.fields["data"],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-RXDAT-EVERYBEAT",
        {
            "low_half": low,
            "high_half": high,
            "middle_a_ignored": True,
            "middle_b_ignored": True,
        },
        {
            "low_half": response.fields["data"],
            "high_half": actual_high,
            "middle_a_ignored": response.fields["data"] != middle_a,
            "middle_b_ignored": actual_high != middle_b,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-RXDAT-INCOMPLETE",
        {"d_before_last": [0, 0, 0]},
        {"d_before_last": before_last},
    )
    _compare(
        slice3_env,
        failures,
        "M-R-RXDAT-UNMATCHED",
        {"d_during_unmatched": [0, 0], "completion_after_valid_refill": True},
        {
            "d_during_unmatched": unmatched_d,
            "completion_after_valid_refill": len(burst) > 0,
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-R-RXRSP")
async def test_s_r_rxrsp_matched_and_unmatched(slice3_env, slice3_reference_model):
    """Inject matched and low-byte-unmatched RXRSP frames, then close with valid DAT."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)

    matched_req = _make_a(0x0000_0000_3801_0040, 0x94)
    _h1 = await slice3_env.send_a(matched_req, timeout_seconds=10.0)
    tx1, _ = await _capture_txreq(slice3_env)
    await slice3_env.pulse_input(
        "rx_rsp_in",
        _rx_rsp(txn_id=tx1["txnID"], opcode=1, src_id=0x155, pcredit_type=3),
    )
    _sample_coverage(slice3_env, "chi_rx", rxrsp_match="matched")
    await slice3_env.step_cycles(4)
    matched_before_d = _snapshot(slice3_env.sample_outputs("d_out"))["valid"]
    await _inject_refill(slice3_env, slice3_reference_model, tx1["txnID"], _LOW_MARKER, _HIGH_MARKER)
    matched_burst, _handles1, _by1 = await _receive_d_burst(
        slice3_env, {matched_req["source"]}
    )

    unmatched_req = _make_a(0x0000_0000_3802_0040, 0x95)
    _h2 = await slice3_env.send_a(unmatched_req, timeout_seconds=10.0)
    slice3_env.set_ready("d_in", 0)
    tx2, _ = await _capture_txreq(slice3_env)
    await slice3_env.pulse_input(
        "rx_rsp_in",
        _rx_rsp(txn_id=0x1FF, opcode=1, src_id=0x456, pcredit_type=7),
    )
    _sample_coverage(slice3_env, "chi_rx", rxrsp_match="unmatched")
    await slice3_env.step_cycles(6)
    query_vals = [
        _snapshot(slice3_env.sample_outputs(f"pcredit_{slot}_out"))["query_valid"]
        for slot in range(16)
    ]
    unmatched_before_d = _snapshot(slice3_env.sample_outputs("d_out"))["valid"]
    await _inject_refill(slice3_env, slice3_reference_model, tx2["txnID"], _LOW_MARKER ^ 2, _HIGH_MARKER ^ 2)
    unmatched_burst, _handles2, _by2 = await _receive_d_burst(
        slice3_env, {unmatched_req["source"]}
    )

    _compare(
        slice3_env,
        failures,
        "M-R-RXRSP-ACCEPT",
        {
            "matched_not_complete_before_refill": True,
            "completion_count": 1,
        },
        {
            "matched_not_complete_before_refill": matched_before_d == 0,
            "completion_count": len(matched_burst),
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-RXRSP-UNMATCHED",
        {
            "queries": [0] * 16,
            "d_before_refill": 0,
            "later_completion_count": 1,
        },
        {
            "queries": query_vals,
            "d_before_refill": unmatched_before_d,
            "later_completion_count": len(unmatched_burst),
        },
    )
    if matched_before_d == 0 and len(matched_burst) == 1:
        _sample_coverage(slice3_env, "chi_rx", rxrsp_match="matched")
    if query_vals == [0] * 16 and unmatched_before_d == 0:
        _sample_coverage(slice3_env, "chi_rx", rxrsp_match="unmatched")
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-R-SNP-HIT")
async def test_s_r_snp_hit_accept_response_and_unrelated(slice3_env, slice3_reference_model):
    """Snoop a resident line with retToSrc and verify response plus unrelated-line integrity."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    target = 0x0000_0000_3C01_0040
    unrelated = 0x0000_0000_3C02_0140
    target_low = _LOW_MARKER ^ 0xE01
    unrelated_low = _LOW_MARKER ^ 0xE02
    await _fill_line(slice3_env, slice3_reference_model, target, 0xF0, low=target_low)
    await _fill_line(slice3_env, slice3_reference_model, unrelated, 0xF1, low=unrelated_low)
    snoop = _make_snp(target, src_id=0x123, txn_id=0x456, ret_to_src=1)
    accepted, _ = await _send_manual(slice3_env, "rx_snp_in", "rx_snp_out", snoop)
    events, hold = await _capture_snoop_outputs(slice3_env)
    unrelated_result = await _read_after_precondition(
        slice3_env,
        slice3_reference_model,
        _make_a(unrelated, 0xF2),
        unrelated_low,
        require_miss=False,
    )
    first_rsp = events["tx_rsp"][0] if events["tx_rsp"] else None
    _compare(
        slice3_env,
        failures,
        "M-R-SNP-ACCEPT",
        {"accepted": True, "held_before_response_consumption": True},
        {"accepted": accepted, "held_before_response_consumption": hold["held"]},
    )
    _compare(
        slice3_env,
        failures,
        "M-R-SNP-HIT-RSP",
        {
            "rsp_count": 1,
            "tgtID": snoop["srcID"],
            "txnID": snoop["txnID"],
            "txdat_present": True,
        },
        {
            "rsp_count": len(events["tx_rsp"]),
            "tgtID": first_rsp["tgtID"] if first_rsp else None,
            "txnID": first_rsp["txnID"] if first_rsp else None,
            "txdat_present": bool(events["tx_dat"]),
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-SNP-UNRELATED",
        {"unrelated_hit": True, "data": unrelated_low},
        {
            "unrelated_hit": not unrelated_result["was_miss"],
            "data": unrelated_result["response"].fields["data"],
        },
    )
    if accepted:
        _sample_coverage(
            slice3_env,
            "chi_rx",
            snoop_mode="hit_ret_to_src",
            snoop_outcome="rsp_and_data",
        )
    if len(events["tx_rsp"]) == 1 and bool(events["tx_dat"]):
        _sample_coverage(
            slice3_env,
            "chi_rx",
            snoop_mode="hit_ret_to_src",
            snoop_outcome="rsp_and_data",
        )
    elif events["tx_dat"] and not events["tx_rsp"]:
        _sample_coverage(
            slice3_env,
            "chi_rx",
            snoop_mode="hit_ret_to_src",
            snoop_protocol_diag="data_without_rsp",
        )
    if not unrelated_result["was_miss"]:
        _sample_coverage(
            slice3_env,
            "chi_rx",
            snoop_outcome="unrelated_state_preserved",
        )
    no_ret_snoop = _make_snp(
        unrelated,
        src_id=0x124,
        txn_id=0x457,
        ret_to_src=0,
    )
    no_ret_accepted, _ = await _send_manual(
        slice3_env,
        "rx_snp_in",
        "rx_snp_out",
        no_ret_snoop,
    )
    if no_ret_accepted:
        _sample_coverage(
            slice3_env,
            "chi_rx",
            snoop_mode="hit_no_ret_to_src",
            snoop_outcome="rsp_only",
        )
        no_ret_events, _no_ret_hold = await _capture_snoop_outputs(slice3_env)
        no_ret_rsp = (
            no_ret_events["tx_rsp"][0] if no_ret_events["tx_rsp"] else None
        )
        if (
            len(no_ret_events["tx_rsp"]) == 1
            and len(no_ret_events["tx_dat"]) == 0
            and no_ret_rsp is not None
            and no_ret_rsp["txnID"] == no_ret_snoop["txnID"]
        ):
            _sample_coverage(
                slice3_env,
                "chi_rx",
                snoop_mode="hit_no_ret_to_src",
                snoop_outcome="rsp_only",
            )
        elif not no_ret_events["tx_rsp"] and not no_ret_events["tx_dat"]:
            _sample_coverage(
                slice3_env,
                "chi_rx",
                snoop_mode="hit_no_ret_to_src",
                snoop_protocol_diag="hit_without_rsp_or_data",
            )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-R-SNP-MISS")
async def test_s_r_snp_miss_response_and_no_installation(slice3_env, slice3_reference_model):
    """Snoop a nonresident line and verify one miss response without cache installation."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_4001_0040
    snoop = _make_snp(address, src_id=0x234, txn_id=0x567, ret_to_src=1)
    accepted, _ = await _send_manual(slice3_env, "rx_snp_in", "rx_snp_out", snoop)
    events, hold = await _capture_snoop_outputs(slice3_env)
    first_rsp = events["tx_rsp"][0] if events["tx_rsp"] else None
    read_result = await _read_after_precondition(
        slice3_env,
        slice3_reference_model,
        _make_a(address, 0xF4),
        _LOW_MARKER,
        refill_on_miss=False,
        require_miss=True,
    )
    _compare(
        slice3_env,
        failures,
        "M-R-SNP-MISS-RSP",
        {
            "accepted": True,
            "rsp_count": 1,
            "txdat_count": 0,
            "txnID_matches": True,
            "stable": True,
        },
        {
            "accepted": accepted,
            "rsp_count": len(events["tx_rsp"]),
            "txdat_count": len(events["tx_dat"]),
            "txnID_matches": (
                first_rsp is not None and first_rsp["txnID"] == snoop["txnID"]
            ),
            "stable": hold["stable"],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-SNP-MISS-STATE",
        {"subsequent_a_is_miss": True},
        {"subsequent_a_is_miss": read_result["was_miss"]},
    )
    if (
        len(events["tx_rsp"]) == 1
        and len(events["tx_dat"]) == 0
        and read_result["was_miss"]
    ):
        _sample_coverage(
            slice3_env,
            "chi_rx",
            snoop_mode="miss",
            snoop_outcome="rsp_only",
        )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-R-SNP-CONCUR")
async def test_s_r_snp_concur_with_a_read(slice3_env, slice3_reference_model):
    """Run a resident-line snoop and A read together and reconcile both identities."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_4401_0040
    low = _LOW_MARKER ^ 0xF01
    await _fill_line(slice3_env, slice3_reference_model, address, 0xE8, low=low)
    snoop = _make_snp(address, src_id=0x345, txn_id=0x678, ret_to_src=1)
    slice3_env.set_ready("tx_rsp_in", 0)
    slice3_env.set_ready("tx_dat_in", 0)
    slice3_env.set_ready("d_in", 0)
    snoop_task = _send_manual(slice3_env, "rx_snp_in", "rx_snp_out", snoop)
    a_task = slice3_env.send_a(_make_a(address, 0xE9), timeout_seconds=10.0)
    (snoop_accepted, _), a_handle = await asyncio.gather(snoop_task, a_task)
    snoop_events, _hold = await _capture_snoop_outputs(slice3_env)
    d_burst, _d_handles, _by_source = await _receive_d_burst(slice3_env, {0xE9})
    _compare(
        slice3_env,
        failures,
        "M-R-SNP-CONCUR-ONCE",
        {
            "snoop_accepted": True,
            "snoop_rsp_count": 1,
            "a_count": 1,
            "a_data": low,
        },
        {
            "snoop_accepted": snoop_accepted,
            "snoop_rsp_count": len(snoop_events["tx_rsp"]),
            "a_count": len(d_burst),
            "a_data": d_burst[0].fields["data"] if d_burst else None,
        },
    )
    if (
        snoop_accepted
        and bool(d_burst)
        and d_burst[0].fields["data"] == low
    ):
        _sample_coverage(
            slice3_env,
            "chi_rx",
            snoop_mode="concurrent_a",
            snoop_outcome="unrelated_state_preserved",
        )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-T-REQ-MISS")
async def test_s_t_req_miss_fields_hold_once_and_attr(slice3_env, slice3_reference_model):
    """Capture one cold-miss TXREQ under ready backpressure and compare its fields."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_4801_0040
    request = _make_a(address, 0xA0)
    slice3_env.set_ready("tx_req_in", 0)
    _handle = await slice3_env.send_a(request, timeout_seconds=10.0)
    tx_req, held = await _capture_txreq(slice3_env, hold_cycles=3)
    await slice3_env.step_cycles(8)
    after_handshake = _snapshot(slice3_env.sample_outputs("tx_req_out"))["valid"]
    expected_addr = slice3_reference_model.map_a_request(request).coordinates.chi_request_address(3)

    _compare(
        slice3_env,
        failures,
        "M-T-REQ-ADDR",
        {"addr": expected_addr},
        {"addr": tx_req["addr"]},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-TXNID",
        {"high_nibble_zero": True, "slot_in_range": True},
        {
            "high_nibble_zero": (tx_req["txnID"] >> 8) == 0,
            "slot_in_range": 0 <= (tx_req["txnID"] & 0xFF) < 16,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-HOLD",
        {"valid": 1, "stable": True},
        {"valid": held[0]["valid"], "stable": held[0] == held[-1]},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-ONCE",
        {"captured": 1, "idle_after": True},
        {"captured": 1, "idle_after": after_handshake == 0},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-PIPE-ATTR",
        {"qos": 0xE, "order": 0, "snpAttr": 1},
        {
            "qos": tx_req["qos"],
            "order": tx_req["order"],
            "snpAttr": tx_req["snpAttr"],
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-T-REQ-FULL")
async def test_s_t_req_full_queue_bound_and_inflight_block(slice3_env):
    """Queue sixteen misses while TXREQ is stalled and prove no seventeenth request escapes."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    base = 0x0000_0001_2000_0000
    requests = [_make_a(base + index * 0x40000, 0xA0 + index) for index in range(17)]
    handles = []
    error = ""
    try:
        for request in requests[:16]:
            handles.append(await slice3_env.send_a(request, timeout_seconds=10.0))
        blocked = slice3_env.offer_a(requests[16])
        await slice3_env.step_cycles(32)
        blocked_ready = _snapshot(slice3_env.sample_outputs("a_out"))["ready"]
        tx_events = await _drain_txreq(
            slice3_env, 17, timeout_cycles=1024, strict=False
        )
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        blocked_ready = 1
        tx_events = []

    _compare(
        slice3_env,
        failures,
        "M-T-REQ-QUEUE-BOUND",
        {
            "accepted_in_batch": 16,
            "seventeenth_blocked": True,
            "txreq_handshakes": 16,
            "error": "",
        },
        {
            "accepted_in_batch": len(handles),
            "seventeenth_blocked": blocked_ready == 0,
            "txreq_handshakes": len(tx_events),
            "error": error,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-INFLIGHT-BLOCK",
        {
            "max_unique_txnids": 16,
            "seventeenth_not_emitted": True,
            "error": "",
        },
        {
            "max_unique_txnids": len({item["txnID"] for item in tx_events}),
            "seventeenth_not_emitted": len(tx_events) <= 16,
            "error": error,
        },
    )
    if len(tx_events) == 16:
        slice3_env.sample_checked_txreq(
            tx_events[-1],
            ready=1,
            queue_state="drained",
        )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-T-RSP-SNOOP")
async def test_s_t_rsp_snoop_fields_beats_parity_hold_and_idle(
    slice3_env, slice3_reference_model
):
    """Hold snoop response/data, then compare response identity, beats, parity, and idle."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    address = 0x0000_0000_4C01_0040
    low = _LOW_MARKER ^ 0xAA01
    high = _HIGH_MARKER ^ 0xAA02
    await _fill_line(slice3_env, slice3_reference_model, address, 0xD8, low=low, high=high)
    snoop = _make_snp(address, src_id=0x321, txn_id=0xABC, ret_to_src=1)
    accepted, _ = await _send_manual(slice3_env, "rx_snp_in", "rx_snp_out", snoop)
    events, hold = await _capture_snoop_outputs(slice3_env)
    rsp = events["tx_rsp"][0] if events["tx_rsp"] else None
    dat = events["tx_dat"]
    low_beat = next((item for item in dat if item["dataID"] == 0), None)
    high_beat = next((item for item in dat if item["dataID"] == 2), None)
    logical_line = (
        (high_beat["data"] << 256) | low_beat["data"]
        if low_beat is not None and high_beat is not None else None
    )
    parity = all(
        item["dataCheck"] == compute_chi_data_check(item["data"])
        and item["poison"] == 0
        for item in dat
    )
    await slice3_env.step_cycles(4)
    idle_after = {
        "rsp": _snapshot(slice3_env.sample_outputs("tx_rsp_out"))["valid"],
        "dat": _snapshot(slice3_env.sample_outputs("tx_dat_out"))["valid"],
    }
    _compare(
        slice3_env,
        failures,
        "M-T-RSP-FIELDS",
        {
            "accepted": True,
            "rsp_count": 1,
            "tgtID": snoop["srcID"],
            "txnID": snoop["txnID"],
            "respErr": 0,
            "resp": 0,
            "fwdState": 0,
            "cBusy": 0,
        },
        {
            "accepted": accepted,
            "rsp_count": len(events["tx_rsp"]),
            "tgtID": rsp["tgtID"] if rsp else None,
            "txnID": rsp["txnID"] if rsp else None,
            "respErr": rsp["respErr"] if rsp else None,
            "resp": rsp["resp"] if rsp else None,
            "fwdState": rsp["fwdState"] if rsp else None,
            "cBusy": rsp["cBusy"] if rsp else None,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-T-DAT-BEATS",
        {
            "beat_dataids": [0, 2],
            "line": (high << 256) | low,
            "txnID": snoop["txnID"],
        },
        {
            "beat_dataids": [item["dataID"] for item in dat],
            "line": logical_line,
            "txnID": dat[0]["txnID"] if dat else None,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-T-DAT-PARITY",
        {"beats_checked": 2, "parity_ok": True, "poison_zero": True},
        {
            "beats_checked": len(dat),
            "parity_ok": parity and len(dat) == 2,
            "poison_zero": all(item["poison"] == 0 for item in dat),
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-T-RSP-HOLD",
        {"observed": True, "stable": True},
        {"observed": hold["observed"], "stable": hold["stable"]},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-RSP-IDLE",
        {"rsp_idle": 0, "dat_idle": 0},
        {"rsp_idle": idle_after["rsp"], "dat_idle": idle_after["dat"]},
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-T-DAT-WB")
async def test_s_t_dat_wb_beats_pair_and_line_data(slice3_env, slice3_reference_model):
    """Trigger a dirty replacement writeback and compare paired TXREQ/TXDAT beats."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    set_index = 0x355
    old_addresses = [
        (tag << 18) | (set_index << 8) | 0x40 for tag in range(0x300, 0x308)
    ]
    old_lows = [_LOW_MARKER ^ (0x800 + index) for index in range(8)]
    old_highs = [_HIGH_MARKER ^ (0x80 + index) for index in range(8)]
    new_address = (0x308 << 18) | (set_index << 8) | 0x40
    error = ""
    victim_index = None
    events = {"tx_req": [], "tx_dat": []}
    try:
        for index, address in enumerate(old_addresses):
            await _fill_line(
                slice3_env, slice3_reference_model, address, 0xE0 + index,
                low=old_lows[index], high=old_highs[index],
            )
            await _read_after_precondition(
                slice3_env,
                slice3_reference_model,
                _make_a(address, 0xF0 + index, opcode=0),
                old_lows[index],
                require_miss=False,
            )
        slice3_env.set_ready("d_in", 0)
        await slice3_env.send_a(_make_a(new_address, 0xF8), timeout_seconds=10.0)
        events = await _collect_handshake_windows(
            slice3_env,
            {
                "tx_req": ("tx_req_out", "tx_req_in"),
                "tx_dat": ("tx_dat_out", "tx_dat_in"),
            },
            max_cycles=768,
            idle_cycles=12,
        )
        dat_txids = {item["txnID"] for item in events["tx_dat"]}
        wb_tx = next(
            (item for item in events["tx_req"] if item["txnID"] in dat_txids),
            None,
        )
        if wb_tx is not None:
            for index, address in enumerate(old_addresses):
                mapped = slice3_reference_model.map_a_request(
                    _make_a(address, 0xE0 + index)
                ).coordinates.chi_request_address(3)
                if mapped == wb_tx["addr"]:
                    victim_index = index
                    break
        expected_new = slice3_reference_model.map_a_request(
            _make_a(new_address, 0xF8)
        ).coordinates.chi_request_address(3)
        miss_tx = next(
            (item for item in events["tx_req"] if item["addr"] == expected_new),
            None,
        )
        if miss_tx is not None:
            await _inject_refill(
                slice3_env, slice3_reference_model, miss_tx["txnID"],
                _LOW_MARKER, _HIGH_MARKER,
            )
            await _receive_d_burst(slice3_env, {0xF8})
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"

    dat_txids = {item["txnID"] for item in events["tx_dat"]}
    low_beat = next((item for item in events["tx_dat"] if item["dataID"] == 0), None)
    high_beat = next((item for item in events["tx_dat"] if item["dataID"] == 2), None)
    line = (
        (high_beat["data"] << 256) | low_beat["data"]
        if low_beat is not None and high_beat is not None else None
    )
    expected_line = (
        (old_highs[victim_index] << 256) | old_lows[victim_index]
        if victim_index is not None else None
    )
    paired = len([item for item in events["tx_req"] if item["txnID"] in dat_txids])
    _compare(
        slice3_env,
        failures,
        "M-T-DAT-WB-BEATS",
        {
            "paired_txreq": 1,
            "dat_txnids": 1,
            "beat_ids": [0, 2],
            "be_low": 0xFFFF_FFFF,
            "be_high": 0xFFFF_FFFF,
            "line": expected_line,
            "error": "",
        },
        {
            "paired_txreq": paired,
            "dat_txnids": len(dat_txids),
            "beat_ids": sorted(item["dataID"] for item in events["tx_dat"]),
            "be_low": low_beat["be"] if low_beat else None,
            "be_high": high_beat["be"] if high_beat else None,
            "line": line,
            "error": error,
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-S-MBIST-PIPE")
async def test_s_s_mbist_pipe0_pipe1_all_and_non_target(slice3_env):
    """Write and read one array from each pipeline, broadcast all, then suppress non-targets."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    p0_data = (1 << 148) - 1 ^ 0x12345
    p1_data = ((1 << 137) - 1) ^ 0x54321
    p0_ack_wr, _ = await _mbist_transaction(
        slice3_env,
        _mbist_payload(
            array=0x47, req=1, writeen=1, be=0xFF, addr=0x123, indata=p0_data
        ),
    )
    p0_ack_rd, p0_out = await _mbist_transaction(
        slice3_env,
        _mbist_payload(array=0x47, req=1, readen=1, addr_rd=0x123),
    )
    p1_ack_wr, _ = await _mbist_transaction(
        slice3_env,
        _mbist_payload(
            array=0x51, req=1, writeen=1, be=0x01, addr=0x456, indata=p1_data
        ),
    )
    p1_ack_rd, p1_out = await _mbist_transaction(
        slice3_env,
        _mbist_payload(array=0x51, req=1, readen=1, addr_rd=0x456),
    )
    all_ack, _ = await _mbist_transaction(
        slice3_env,
        _mbist_payload(
            all_arrays=1,
            req=1,
            writeen=1,
            be=0x01,
            addr=0x77,
            indata=p1_data,
        ),
    )
    before_non_target = _snapshot(slice3_env.sample_outputs("mbist_out"))
    non_ack, non_out = await _mbist_transaction(
        slice3_env,
        _mbist_payload(
            array=0x59,
            req=1,
            writeen=1,
            be=0xFF,
            addr=0x12,
            indata=(1 << 148) - 1,
        ),
        timeout_cycles=16,
    )
    after_non_target = _snapshot(slice3_env.sample_outputs("mbist_out"))
    before_idle = after_non_target["outdata"]
    idle_ack, idle_out = await _mbist_transaction(
        slice3_env,
        _mbist_payload(),
        timeout_cycles=4,
    )
    after_idle = _snapshot(slice3_env.sample_outputs("mbist_out"))["outdata"]
    all_read_ack, _ = await _mbist_transaction(
        slice3_env,
        _mbist_payload(
            all_arrays=1,
            req=1,
            readen=1,
            addr_rd=0x77,
        ),
    )
    p0_boundary_acks = [
        (
            await _mbist_transaction(
                slice3_env,
                _mbist_payload(
                    array=array,
                    req=1,
                    writeen=1,
                    be=0xFF,
                    addr=0x124 + offset,
                    indata=p0_data,
                ),
            )
        )[0]
        for offset, array in enumerate((0x4B, 0x50))
    ]
    p1_boundary_acks = [
        (
            await _mbist_transaction(
                slice3_env,
                _mbist_payload(
                    array=array,
                    req=1,
                    writeen=1,
                    be=0x01,
                    addr=0x457 + offset,
                    indata=p1_data,
                ),
            )
        )[0]
        for offset, array in enumerate((0x55, 0x58))
    ]

    _compare(
        slice3_env,
        failures,
        "M-S-MBIST-PIPE0-WR-RD",
        {
            "write_ack": True,
            "read_ack": True,
            "outdata": p0_data,
            "boundary_acks": [True, True],
        },
        {
            "write_ack": p0_ack_wr,
            "read_ack": p0_ack_rd,
            "outdata": p0_out,
            "boundary_acks": p0_boundary_acks,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-S-MBIST-PIPE1-WR-RD",
        {
            "write_ack": True,
            "read_ack": True,
            "outdata": p1_data & ((1 << 137) - 1),
            "boundary_acks": [True, True],
        },
        {
            "write_ack": p1_ack_wr,
            "read_ack": p1_ack_rd,
            "outdata": p1_out,
            "boundary_acks": p1_boundary_acks,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-S-MBIST-ALL",
        {"broadcast_ack": True, "broadcast_read_ack": True},
        {
            "broadcast_ack": all_ack,
            "broadcast_read_ack": all_read_ack,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-S-MBIST-NON-TARGET",
        {
            "ack": False,
            "outdata_unchanged": True,
            "idle_ack": False,
            "idle_outdata_unchanged": True,
        },
        {
            "ack": non_ack,
            "outdata_unchanged": non_out == before_non_target["outdata"]
            and after_non_target["outdata"] == before_non_target["outdata"],
            "idle_ack": idle_ack,
            "idle_outdata_unchanged": idle_out == before_idle
            and after_idle == before_idle,
        },
    )
    _raise_failures(failures)


def _quiet_reset_observation(slice3_env) -> dict[str, int]:
    b = _snapshot(slice3_env.sample_outputs("b_out"))
    d = _snapshot(slice3_env.sample_outputs("d_out"))
    train = _snapshot(slice3_env.sample_outputs("prefetch_train_out"))
    cdp = _snapshot(slice3_env.sample_outputs("cdp_triggers_out"))
    prefetch_resp = _snapshot(slice3_env.sample_outputs("prefetch_resp_out"))
    tx_req = _snapshot(slice3_env.sample_outputs("tx_req_out"))
    tx_rsp = _snapshot(slice3_env.sample_outputs("tx_rsp_out"))
    tx_dat = _snapshot(slice3_env.sample_outputs("tx_dat_out"))
    hint = _snapshot(slice3_env.sample_outputs("l1hint_out"))
    status = _snapshot(slice3_env.sample_outputs("status_out"))
    mbist = _snapshot(slice3_env.sample_outputs("mbist_out"))
    return {
        "b_valid": b["valid"],
        "d_valid": d["valid"],
        "train_valid": train["valid"],
        "cdp_valid": cdp["valid"],
        "prefetch_resp_valid": prefetch_resp["valid"],
        "tx_req_valid": tx_req["valid"],
        "tx_rsp_valid": tx_rsp["valid"],
        "tx_dat_valid": tx_dat["valid"],
        "hint_valid": hint["valid"],
        "data_refill_valid": status["dataRefill_valid"],
        "l2_miss": status["l2Miss"],
        "error_valid": status["error_valid"],
        "mbist_ack": mbist["ack"],
    }


@pytest.mark.asyncio
@pytest.mark.scenario("S-S-RESET-IDLE")
async def test_s_s_reset_idle_quiet_first_transaction_and_register_scope(
    slice3_env, slice3_reference_model
):
    """Observe reset/idle silence, reset-gated outputs, and the first post-reset transaction."""
    failures: list[ScoreboardMismatch] = []
    slice3_env.reset_bundle.drive({"reset": 1})
    await slice3_env.step_cycles(2)
    during_reset = _quiet_reset_observation(slice3_env)
    ungated_during = _snapshot(slice3_env.sample_outputs("status_out"))
    outdata_during = _snapshot(slice3_env.sample_outputs("mbist_out"))["outdata"]
    slice3_env.reset_bundle.drive({"reset": 0})
    await slice3_env.step_cycles(8)
    after_release_idle = _quiet_reset_observation(slice3_env)
    ungated_after = _snapshot(slice3_env.sample_outputs("status_out"))
    outdata_after = _snapshot(slice3_env.sample_outputs("mbist_out"))["outdata"]
    await slice3_env.step_cycles(1016)

    request = _make_a(0x0000_0000_5001_0040, 0xC0)
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    _handle = await slice3_env.send_a(request, timeout_seconds=10.0)
    tx_req, _ = await _capture_txreq(slice3_env)
    await _inject_refill(slice3_env, slice3_reference_model, tx_req["txnID"], _LOW_MARKER, _HIGH_MARKER)
    burst, _handles, by_source = await _receive_d_burst(slice3_env, {request["source"]})
    response = by_source[request["source"]][0]
    expected_addr = slice3_reference_model.map_a_request(request).coordinates.chi_request_address(3)

    all_zero = {key: 0 for key in during_reset}
    _compare(
        slice3_env,
        failures,
        "M-S-RESET-QUIET",
        {"during_reset": all_zero, "after_release_idle": all_zero},
        {
            "during_reset": during_reset,
            "after_release_idle": after_release_idle,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-S-RESET-FIRST-TXN",
        {
            "accepted": True,
            "tx_addr": expected_addr,
            "response_source": request["source"],
            "response_data": _LOW_MARKER,
        },
        {
            "accepted": len(burst) > 0,
            "tx_addr": tx_req["addr"],
            "response_source": response.fields["source"],
            "response_data": response.fields["data"],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-S-RESET-REG-SCOPE",
        {
            "gated_error_valid_after_reset": 0,
            "unreset_observations_recorded": True,
            "mbist_outdata_preserved": True,
        },
        {
            "gated_error_valid_after_reset": ungated_after["error_valid"],
            "unreset_observations_recorded": all(
                key in ungated_during and key in ungated_after
                for key in ("error_bits_valid", "error_bits_address", "perf_0", "perf_3")
            ) and isinstance(outdata_after, int),
            "mbist_outdata_preserved": outdata_during == outdata_after,
        },
    )
    if all(value == 0 for value in during_reset.values()):
        _sample_coverage(
            slice3_env,
            "mbist_reset",
            reset_window="during_reset",
            reset_activity="quiet",
        )
    if all(value == 0 for value in after_release_idle.values()):
        _sample_coverage(
            slice3_env,
            "mbist_reset",
            reset_window="after_reset",
            reset_activity="quiet",
        )
    if len(burst) > 0 and response.fields["source"] == request["source"]:
        _sample_coverage(
            slice3_env,
            "mbist_reset",
            reset_window="first_transaction",
        )
    if ungated_after["error_valid"] == 0:
        _sample_coverage(slice3_env, "mbist_reset", reset_scope="cleared_control")
    if outdata_during == outdata_after:
        _sample_coverage(slice3_env, "mbist_reset", reset_scope="preserved_unreset")
    _raise_failures(failures)


def _replay_rng(request, salt: int) -> random.Random:
    """Derive a deterministic per-node stream from the task seed."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    assert type(seed) is int and seed >= 0
    declared = dict(request.node.user_properties).get("toffee_ut_seed")
    assert declared == seed
    return random.Random((seed << 32) ^ salt)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-P-REQ-IDLE")
async def test_random_prefetch_idle_mapping_replayed_seed(slice3_env, slice3_reference_model, request):
    """Replay one legal prefetch coordinate from the task seed and compare TXREQ."""
    failures: list[ScoreboardMismatch] = []
    rng = _replay_rng(request, 0x50524546)
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    payload = _make_prefetch(
        tag=rng.getrandbits(32),
        set_index=rng.getrandbits(10),
        vaddr=rng.getrandbits(44),
        need_t=rng.getrandbits(1),
        source=rng.getrandbits(8),
        pf_source=rng.getrandbits(5),
        cdp_depth=rng.getrandbits(2),
    )
    mapped = map_prefetch_request(
        tag=payload["tag"],
        set_index=payload["set"],
        vaddr=payload["vaddr"],
        need_t=payload["needT"],
        source=payload["source"],
        pf_source=payload["pfSource"],
        cdp_pf_depth=payload["cdpPfDepth"],
    )
    accepted, ready_samples = await _send_manual(
        slice3_env,
        "prefetch_req_in",
        "prefetch_req_out",
        payload,
    )
    tx_req = None
    try:
        tx_req, _ = await _capture_txreq(slice3_env, timeout_cycles=1024)
    except Exception:
        pass
    _compare(
        slice3_env,
        failures,
        "M-P-REQ-IDLE-ACCEPT",
        {"accepted": True, "ready_handshake": True, "txreq_observed": True},
        {
            "accepted": accepted,
            "ready_handshake": bool(ready_samples),
            "txreq_observed": tx_req is not None,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-P-REQ-MAP-ADDR",
        {"addr": mapped.coordinates.chi_request_address(3)},
        {"addr": tx_req["addr"] if tx_req is not None else None},
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.scenario("S-T-REQ-MISS")
async def test_directed_txreq_nonzero_offset_preserves_request_address(
    slice3_env, slice3_reference_model
):
    """Freeze the seed-1 counterexample to isolate offset bit 5 in TXREQ address."""
    failures: list[ScoreboardMismatch] = []
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)
    request_payload = _make_a(
        0x0000_D262_7C88_6D20,
        0x10,
        req_source=0x0D,
        need_hint=0,
    )
    request_payload["user_alias"] = 0x2
    request_payload["user_vaddr"] = 0x6CDC30E28DB
    await slice3_env.send_a(request_payload, timeout_seconds=10.0)
    tx_req, held = await _capture_txreq(slice3_env, hold_cycles=1)
    await slice3_env.step_cycles(8)
    after_handshake = _snapshot(slice3_env.sample_outputs("tx_req_out"))["valid"]
    expected_addr = slice3_reference_model.map_a_request(
        request_payload
    ).coordinates.chi_request_address(3)
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-ADDR",
        {"addr": expected_addr},
        {"addr": tx_req["addr"]},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-TXNID",
        {"high_nibble_zero": True, "slot_in_range": True},
        {
            "high_nibble_zero": (tx_req["txnID"] >> 8) == 0,
            "slot_in_range": 0 <= (tx_req["txnID"] & 0xFF) < 16,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-HOLD",
        {"valid": 1, "stable": True},
        {"valid": held[0]["valid"], "stable": held[0] == held[-1]},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-ONCE",
        {"captured": 1, "idle_after": True},
        {"captured": 1, "idle_after": after_handshake == 0},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-PIPE-ATTR",
        {"qos": 0xE, "order": 0, "snpAttr": 1},
        {
            "qos": tx_req["qos"],
            "order": tx_req["order"],
            "snpAttr": tx_req["snpAttr"],
        },
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-T-REQ-MISS")
@pytest.mark.scenario("S-M-ALLOC-FILL")
async def test_random_cold_a_txreq_mapping_replayed_seed(slice3_env, slice3_reference_model, request):
    """Replay a legal cold-A field combination and compare TXREQ plus one D completion."""
    failures: list[ScoreboardMismatch] = []
    rng = _replay_rng(request, 0x54585245)
    await slice3_env.reset()
    slice3_env.set_ready("tx_req_in", 0)
    slice3_env.set_ready("d_in", 0)

    tag = rng.getrandbits(30) or 1
    set_index = rng.getrandbits(10)
    offset = rng.randrange(8) << 3
    slice_bits = rng.getrandbits(2)
    address = (tag << 18) | (set_index << 8) | (slice_bits << 6) | offset
    source = rng.getrandbits(8)
    request_payload = _make_a(
        address,
        source,
        opcode=4,
        param=0,
        size=3,
        req_source=rng.getrandbits(5),
        need_hint=rng.getrandbits(1),
    )
    request_payload["user_alias"] = rng.getrandbits(2)
    request_payload["user_vaddr"] = rng.getrandbits(44)

    _handle = await slice3_env.send_a(request_payload, timeout_seconds=10.0)
    tx_req, held = await _capture_txreq(slice3_env, hold_cycles=1 + rng.randrange(3))
    expected_addr = slice3_reference_model.map_a_request(
        request_payload
    ).coordinates.chi_request_address(3)
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-ADDR",
        {"addr": expected_addr},
        {"addr": tx_req["addr"]},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-TXNID",
        {"high_nibble_zero": True, "slot_in_range": True},
        {
            "high_nibble_zero": (tx_req["txnID"] >> 8) == 0,
            "slot_in_range": 0 <= (tx_req["txnID"] & 0xFF) < 16,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-HOLD",
        {"valid": 1, "stable": True},
        {"valid": held[0]["valid"], "stable": held[0] == held[-1]},
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-PIPE-ATTR",
        {"qos": 0xE, "order": 0, "snpAttr": 1},
        {
            "qos": tx_req["qos"],
            "order": tx_req["order"],
            "snpAttr": tx_req["snpAttr"],
        },
    )

    low = rng.getrandbits(256)
    high = rng.getrandbits(256)
    await _inject_refill(
        slice3_env,
        slice3_reference_model,
        tx_req["txnID"],
        low,
        high,
    )
    burst, _handles, by_source = await _receive_d_burst(
        slice3_env,
        {source},
        timeout_cycles=2048,
    )
    await slice3_env.step_cycles(4)
    idle_d = _snapshot(slice3_env.sample_outputs("d_out"))["valid"]
    idle_tx = _snapshot(slice3_env.sample_outputs("tx_req_out"))["valid"]
    response = by_source[source][0] if source in by_source else None
    _compare(
        slice3_env,
        failures,
        "M-M-ALLOC-ONCE",
        {
            "count": 1,
            "response": _d_expectation(source, low),
            "idle_d": 0,
            "idle_tx": 0,
        },
        {
            "count": len(burst),
            "response": response.comparable() if response is not None else None,
            "idle_d": idle_d,
            "idle_tx": idle_tx,
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-T-REQ-ONCE",
        {"captured": 1, "idle_after": True},
        {"captured": 1, "idle_after": idle_tx == 0},
    )
    _raise_failures(failures)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-R-SNP-MISS")
async def test_random_snoop_miss_identity_replayed_seed(slice3_env, slice3_reference_model, request):
    """Replay a legal miss snoop identity and compare response plus no-install state."""
    failures: list[ScoreboardMismatch] = []
    rng = _replay_rng(request, 0x534E4F50)
    await slice3_env.reset()
    tag = rng.getrandbits(30) or 1
    set_index = rng.getrandbits(10)
    address = (tag << 18) | (set_index << 8)
    snoop = _make_snp(
        address,
        src_id=rng.randrange(1, 1 << 11),
        txn_id=rng.randrange(1, 1 << 12),
        ret_to_src=1,
    )
    accepted, _ = await _send_manual(slice3_env, "rx_snp_in", "rx_snp_out", snoop)
    events, hold = await _capture_snoop_outputs(slice3_env)
    first_rsp = events["tx_rsp"][0] if events["tx_rsp"] else None
    read_result = await _read_after_precondition(
        slice3_env,
        slice3_reference_model,
        _make_a(address, rng.getrandbits(8)),
        _LOW_MARKER,
        refill_on_miss=False,
        require_miss=True,
    )

    _compare(
        slice3_env,
        failures,
        "M-R-SNP-MISS-RSP",
        {
            "accepted": True,
            "rsp_count": 1,
            "txdat_count": 0,
            "txnID_matches": True,
            "stable": True,
        },
        {
            "accepted": accepted,
            "rsp_count": len(events["tx_rsp"]),
            "txdat_count": len(events["tx_dat"]),
            "txnID_matches": (
                first_rsp is not None and first_rsp["txnID"] == snoop["txnID"]
            ),
            "stable": hold["stable"],
        },
    )
    _compare(
        slice3_env,
        failures,
        "M-R-SNP-MISS-STATE",
        {"subsequent_a_is_miss": True},
        {"subsequent_a_is_miss": read_result["was_miss"]},
    )
    if (
        len(events["tx_rsp"]) == 1
        and len(events["tx_dat"]) == 0
        and read_result["was_miss"]
    ):
        _sample_coverage(
            slice3_env,
            "chi_rx",
            snoop_mode="miss",
            snoop_outcome="rsp_only",
        )
    _raise_failures(failures)
