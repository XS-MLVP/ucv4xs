"""Reusable real-DUT stimulus and observation helpers for scenario tests."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

try:
    from suites.cache.l2.testbenches.slice1.env import ARequest, DResponse, Slice1Env
except ImportError:
    from suites.cache.l2.testbenches.slice1.env import ARequest, DResponse, Slice1Env


PERF_FIELDS = ("perf_0", "perf_1", *[f"perf_{index}" for index in range(3, 17)])
HINT_FIELDS = (
    "hint_source_id",
    "hint_is_keyword",
    "hint_has_data",
    "hint_is_dcache",
)
TX_REQ_FIELDS = (
    "tx_req_txn_id",
    "tx_req_opcode",
    "tx_req_addr",
    "tx_req_credit_type",
)


def a_request(
    *,
    source: int,
    address: int,
    opcode: int = 0,
    param: int = 0,
    size: int = 5,
    need_hint: int = 0,
    req_source: int = 1,
    alias: int = 0,
    corrupt: int = 0,
) -> ARequest:
    """Build a complete aligned A payload from independent test intent."""
    if address & 0x3F:
        raise ValueError("slice1 requests use 64-byte aligned addresses")
    return ARequest(
        opcode=opcode,
        param=param,
        size=size,
        source=source,
        address=address,
        req_source=req_source,
        alias=alias,
        vaddr=(address >> 8) & ((1 << 44) - 1),
        need_hint=need_hint,
        corrupt=corrupt,
    )


def c_payload(
    *,
    source: int,
    address: int,
    data: int,
    opcode: int = 6,
    param: int = 0,
    size: int = 5,
    corrupt: int = 0,
) -> dict[str, int]:
    """Build a complete aligned C-channel payload."""
    if address & 0x3F:
        raise ValueError("slice1 requests use 64-byte aligned addresses")
    return {
        "c_opcode": opcode,
        "c_param": param,
        "c_size": size,
        "c_source": source,
        "c_address": address,
        "c_data": data,
        "c_corrupt": corrupt,
    }


async def initialize(slice1_env: Slice1Env, *, idle_cycles: int = 1024) -> None:
    """Reset and wait out the inferred 1024-cycle directory initialization."""
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(idle_cycles)


async def receive_responses(
    slice1_env: Slice1Env,
    count: int,
    *,
    timeout_cycles: int = 80,
) -> list[DResponse]:
    """Consume an exact number of real D handshakes within one cycle budget."""
    return [
        await slice1_env.receive_d(timeout_cycles=timeout_cycles)
        for _ in range(count)
    ]


def response_identity(response: DResponse) -> dict[str, int]:
    """Return the identity fields exposed by D for protocol matching."""
    return {
        "source": response.source,
        "opcode": response.opcode,
        "data": response.data,
    }


def changed_fields(
    before: Mapping[str, int],
    after: Mapping[str, int],
) -> list[str]:
    """Return sorted field names whose integer values changed."""
    return sorted(name for name in before if before[name] != after[name])


async def perform_miss(
    slice1_env: Slice1Env,
    *,
    source: int,
    address: int,
    data: int,
    opcode: int = 4,
    param: int = 0,
    need_hint: int = 0,
    req_source: int = 2,
    tx_timeout_cycles: int = 120,
    response_timeout_cycles: int = 160,
    watch_fields: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Drive one legal miss through TXREQ and a matching RX refill.

    TX ready is held low while the request is captured, then released for one
    handshake.  RX response is delivered before one 256-bit data beat, matching
    the staged RXDAT first-beat path and avoiding a duplicate refill pulse.
    """
    slice1_env.drive_inputs({"tx_req_ready": 0, "d_ready": 1})
    request = a_request(
        source=source,
        address=address,
        opcode=opcode,
        param=param,
        need_hint=need_hint,
        req_source=req_source,
    )
    offer = await slice1_env.offer_a(request, timeout_cycles=40)
    tx_cycle, tx_fields, miss_counts, tx_watch = await slice1_env.wait_for_output_counting(
        "tx_req_valid",
        count_fields=("l2_miss",),
        timeout_cycles=tx_timeout_cycles,
        fields=TX_REQ_FIELDS,
        watch_fields=watch_fields,
    )
    tx_hold: list[dict[str, int]] = []
    hold_watch: list[dict[str, int]] = []
    for _ in range(2):
        snapshot = await slice1_env.advance_rising()
        tx_hold.append(
            {
                "valid": snapshot["tx_req_valid"].as_int(),
                **{name: snapshot[name].as_int() for name in TX_REQ_FIELDS},
            }
        )
        if watch_fields:
            hold_watch.append(
                {name: snapshot[name].as_int() for name in watch_fields}
            )
    tx_ready_snapshot = await slice1_env.pulse_ready("tx_req_ready", cycles=1)
    txn_id = tx_fields["tx_req_txn_id"]
    rx_comp_snapshots = await slice1_env.pulse_rx_compdata(
        txn_id=txn_id,
        data=data,
        beats=1 if request.size <= 5 else 2,
    )
    response = await slice1_env.receive_d(timeout_cycles=response_timeout_cycles)
    watch_snapshots = list(tx_watch) + hold_watch
    for snapshot in (tx_ready_snapshot, *rx_comp_snapshots):
        if watch_fields:
            watch_snapshots.append(
                {name: snapshot[name].as_int() for name in watch_fields}
            )
    return {
        "offer": offer,
        "request": request,
        "tx_cycle": tx_cycle,
        "tx_fields": tx_fields,
        "tx_hold": tx_hold,
        "miss_counts": miss_counts,
        "rx_comp_snapshots": rx_comp_snapshots,
        "watch_snapshots": watch_snapshots,
        "response": response,
    }


async def start_miss(
    slice1_env: Slice1Env,
    *,
    source: int,
    address: int,
    opcode: int = 4,
    param: int = 0,
    size: int = 5,
    need_hint: int = 0,
    req_source: int = 1,
    alias: int = 0,
    tx_timeout_cycles: int = 120,
    hold_cycles: int = 2,
    watch_fields: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Issue a miss and handshake its TXREQ without supplying RX data yet."""
    slice1_env.drive_inputs({"tx_req_ready": 0, "d_ready": 1})
    request = a_request(
        source=source,
        address=address,
        opcode=opcode,
        param=param,
        size=size,
        need_hint=need_hint,
        req_source=req_source,
        alias=alias,
    )
    offer = await slice1_env.offer_a(request, timeout_cycles=40)
    tx_cycle, tx_fields, miss_counts, tx_watch = await slice1_env.wait_for_output_counting(
        "tx_req_valid",
        count_fields=("l2_miss",),
        timeout_cycles=tx_timeout_cycles,
        fields=TX_REQ_FIELDS,
        watch_fields=watch_fields,
    )
    tx_hold: list[dict[str, int]] = []
    hold_watch: list[dict[str, int]] = []
    for _ in range(hold_cycles):
        snapshot = await slice1_env.advance_rising()
        tx_hold.append(
            {
                "valid": snapshot["tx_req_valid"].as_int(),
                **{name: snapshot[name].as_int() for name in TX_REQ_FIELDS},
            }
        )
        if watch_fields:
            hold_watch.append(
                {name: snapshot[name].as_int() for name in watch_fields}
            )
    ready_snapshot = await slice1_env.pulse_ready("tx_req_ready", cycles=1)
    watch_snapshots = list(tx_watch) + hold_watch
    if watch_fields:
        watch_snapshots.append(
            {name: ready_snapshot[name].as_int() for name in watch_fields}
        )
    return {
        "offer": offer,
        "request": request,
        "tx_cycle": tx_cycle,
        "tx_fields": tx_fields,
        "tx_hold": tx_hold,
        "miss_counts": miss_counts,
        "watch_snapshots": watch_snapshots,
    }


async def send_compdata(
    slice1_env: Slice1Env,
    *,
    txn_id: int,
    data: int,
    size: int = 5,
    src_id: int = 0,
    home_nid: int = 0,
    db_id: int = 0,
    credit_type: int = 0,
    trace_tag: int = 0,
) -> tuple[Any, ...]:
    """Deliver the CompData response matching one already-handed TXREQ."""
    return await slice1_env.pulse_rx_compdata(
        txn_id=txn_id,
        data=data,
        beats=1 if size <= 5 else 2,
        src_id=src_id,
        home_nid=home_nid,
        db_id=db_id,
        credit_type=credit_type,
        trace_tag=trace_tag,
    )


async def drain_d_responses(
    slice1_env: Slice1Env,
    *,
    max_responses: int = 16,
    timeout_cycles: int = 30,
) -> list[DResponse]:
    """Consume all currently bounded D responses, stopping on quiet timeout."""
    responses: list[DResponse] = []
    for _ in range(max_responses):
        try:
            responses.append(await slice1_env.receive_d(timeout_cycles=timeout_cycles))
        except TimeoutError:
            break
    return responses


def prefetch_payload_for_address(
    address: int,
    *,
    source: int,
    need_t: int = 1,
    pf_source: int = 8,
    cdp_depth: int = 0,
) -> dict[str, int]:
    """Build a prefetch payload whose SinkA tag/set reconstructs ``address``."""
    task_tag = (address >> 18) & ((1 << 30) - 1)
    task_set = (address >> 8) & 0x3FF
    return {
        "prefetch_req_tag": (task_tag << 2) | (task_set >> 8),
        "prefetch_req_set": (task_set & 0xFF) << 2,
        "prefetch_req_vaddr": (address >> 8) & ((1 << 44) - 1),
        "prefetch_req_need_t": need_t,
        "prefetch_req_source": source,
        "prefetch_req_pf_source": pf_source,
        "prefetch_req_cdp_depth": cdp_depth,
    }


async def perform_prefetch_miss(
    slice1_env: Slice1Env,
    *,
    address: int,
    data: int,
    source: int = 0x7A,
    need_t: int = 1,
    pf_source: int = 8,
    cdp_depth: int = 0,
    timeout_cycles: int = 160,
) -> dict[str, Any]:
    """Offer a prefetch miss, return CompData to TXREQ, and observe completion."""
    payload = prefetch_payload_for_address(
        address,
        source=source,
        need_t=need_t,
        pf_source=pf_source,
        cdp_depth=cdp_depth,
    )
    slice1_env.drive_inputs(
        {"prefetch_resp_ready": 0, "tx_req_ready": 0, "d_ready": 1}
    )
    offer = await slice1_env.offer_prefetch(
        payload,
        timeout_cycles=40,
        sample_fields=("prefetch_train_valid", "prefetch_resp_valid"),
    )
    train_count = sum(item["prefetch_train_valid"] for item in offer.observed)
    resp_count = sum(item["prefetch_resp_valid"] for item in offer.observed)
    tx_seen = 0
    tx_fields: dict[str, int] = {}
    if not (train_count or resp_count):
        _, tx_fields, _, watched = await slice1_env.wait_for_output_counting(
            "tx_req_valid",
            count_fields=("prefetch_train_valid", "prefetch_resp_valid"),
            timeout_cycles=120,
            fields=TX_REQ_FIELDS,
            watch_fields=("prefetch_train_valid", "prefetch_resp_valid"),
        )
        tx_seen = 1
        train_count += sum(item["prefetch_train_valid"] for item in watched)
        resp_count += sum(item["prefetch_resp_valid"] for item in watched)
        await slice1_env.pulse_ready("tx_req_ready", cycles=1)
        await send_compdata(
            slice1_env,
            txn_id=tx_fields["tx_req_txn_id"],
            data=data,
            size=5,
        )
    for _ in range(timeout_cycles):
        snapshot = await slice1_env.advance_rising()
        train_count += snapshot["prefetch_train_valid"].as_int()
        resp_count += snapshot["prefetch_resp_valid"].as_int()
        if train_count or resp_count:
            break
    if resp_count:
        await slice1_env.pulse_ready("prefetch_resp_ready", cycles=1)
    for _ in range(8):
        snapshot = await slice1_env.advance_rising()
        train_count += snapshot["prefetch_train_valid"].as_int()
        resp_count += snapshot["prefetch_resp_valid"].as_int()
    return {
        "offer": offer,
        "tx_seen": tx_seen,
        "tx_fields": tx_fields,
        "train_count": train_count,
        "resp_count": resp_count,
    }


async def collect_tx_req_handshakes(
    slice1_env: Slice1Env,
    *,
    expected_count: int,
    timeout_cycles: int = 300,
) -> list[dict[str, int]]:
    """Release TXREQ ready and capture each real valid-and-ready handshake."""
    slice1_env.drive_inputs({"tx_req_ready": 1})
    await slice1_env.drive_at_falling({})
    handshakes: list[dict[str, int]] = []
    for _ in range(timeout_cycles):
        snapshot = slice1_env.sample_outputs()
        if snapshot["tx_req_valid"].as_int():
            handshakes.append(
                {
                    "txn_id": snapshot["tx_req_txn_id"].as_int(),
                    "credit_type": snapshot["tx_req_credit_type"].as_int(),
                    "opcode": snapshot["tx_req_opcode"].as_int(),
                    "addr": snapshot["tx_req_addr"].as_int(),
                }
            )
        await slice1_env.advance_rising()
        if len(handshakes) >= expected_count:
            break
        await slice1_env.drive_at_falling({})
    return handshakes


async def read_cached_line(
    slice1_env: Slice1Env,
    *,
    source: int,
    address: int,
    response_beats: int = 2,
    timeout_cycles: int = 100,
) -> dict[str, Any]:
    """Issue an A read with D held, count TXREQ, then release and collect D."""
    slice1_env.drive_inputs({"d_ready": 0, "tx_req_ready": 0})
    request = a_request(source=source, address=address, opcode=4, req_source=1)
    offer = await slice1_env.offer_a(
        request,
        timeout_cycles=40,
        sample_fields=("tx_req_valid", "d_valid"),
    )
    tx_req_seen = sum(item["tx_req_valid"] for item in offer.observed)
    d_observed = False
    try:
        _, _, counts, _ = await slice1_env.wait_for_output_counting(
            "d_valid",
            count_fields=("tx_req_valid",),
            timeout_cycles=timeout_cycles,
            fields=("d_valid",),
        )
        tx_req_seen += counts["tx_req_valid"]
        d_observed = True
    except TimeoutError:
        pass
    responses: list[DResponse] = []
    if d_observed:
        await slice1_env.drive_at_falling({"d_ready": 1})
        responses = await receive_responses(
            slice1_env,
            response_beats,
            timeout_cycles=timeout_cycles,
        )
    return {
        "offer": offer,
        "request": request,
        "tx_req_seen": tx_req_seen,
        "d_observed": d_observed,
        "responses": responses,
    }


def channel_property(
    offer: Any,
    *,
    target_source: int,
    responses: list[DResponse],
) -> dict[str, int]:
    """Summarize observable acceptance, backpressure, and completion facts."""
    matching = [response for response in responses if response.source == target_source]
    return {
        "stalled": int(offer.stalled_cycles > 0),
        "accepted_once": int(offer.accepted),
        "target_completed_once": int(len(matching) == 1),
    }


def check_all(ut_check: Any, checks: list[tuple[str, Any, Any]]) -> None:
    """Run every independent matrix comparison, preserving the first failure."""
    first_failure: Exception | None = None
    for cell, expected, actual in checks:
        try:
            ut_check(cell, expected=expected, actual=actual)
        except Exception as error:  # preserve the original pytest failure
            if first_failure is None:
                first_failure = error
    if first_failure is not None:
        raise first_failure
