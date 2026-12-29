"""Shared cycle-level helpers for real slice2 scenario tests."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from toffee import ClockCycles, CombStable, FallingEdge, RisingEdge

from suites.cache.l2.testbenches.slice2.model import expected_rx_data_check, split_address
from suites.cache.l2.testbenches.slice2.transactions import ARequest


@dataclass(frozen=True)
class CycleObservation:
    cycle: int
    channels: dict[str, dict[str, int]]


async def reset_dut(slice2_env, *, cycles: int = 2, settle_cycles: int = 1025) -> None:
    """Apply reset, release it on a falling edge, then complete initialization.

    RequestArb deliberately counts 1024 cycles after reset before accepting
    tasks.  Waiting for that declared initialization interval avoids mistaking
    the startup gate for request backpressure.
    """
    await FallingEdge(slice2_env.clock)
    slice2_env.drive("clock_reset", {"reset": 1})
    await ClockCycles(slice2_env.clock, cycles)
    await FallingEdge(slice2_env.clock)
    slice2_env.drive("clock_reset", {"reset": 0})
    await ClockCycles(slice2_env.clock, max(1, settle_cycles))
    await CombStable()


async def sample_after_comb(slice2_env, *channels: str) -> dict[str, dict[str, int]]:
    """Request convergence and return output snapshots plus input ready levels."""
    await CombStable()
    values = slice2_env.sample(*channels).values
    for channel_name in channels:
        if "ready" in values[channel_name]:
            continue
        try:
            input_values = slice2_env.sample(channel_name, direction="in").values[channel_name]
        except KeyError:
            continue
        if "ready" in input_values:
            values[channel_name]["ready"] = input_values["ready"]
    return values


async def offer_until_ready(
    slice2_env,
    channel: str,
    payload: Mapping[str, int],
    *,
    max_cycles: int = 64,
    ready_field: str = "ready",
    valid_field: str = "valid",
    leave_asserted: bool = False,
) -> tuple[int, dict[str, int]]:
    """Hold valid and payload stable until one sampled ready/valid handshake.

    The ready sample is taken after combinational convergence immediately
    before the rising edge that accepts the transaction.  The handshake is
    committed only after that edge.
    """
    await FallingEdge(slice2_env.clock)
    slice2_env.drive(channel, {valid_field: 1, **payload})
    for cycle in range(max_cycles):
        snapshot = await sample_after_comb(slice2_env, channel)
        ready = snapshot[channel][ready_field]
        await RisingEdge(slice2_env.clock)
        if ready:
            if not leave_asserted:
                await FallingEdge(slice2_env.clock)
                slice2_env.drive(channel, {valid_field: 0})
            return cycle, snapshot[channel]
        await FallingEdge(slice2_env.clock)
    slice2_env.drive(channel, {valid_field: 0})
    raise TimeoutError(
        f"{channel} was not accepted within {max_cycles} cycles; payload={dict(payload)!r}"
    )


async def send_beat(
    slice2_env,
    channel: str,
    payload: Mapping[str, int],
    *,
    max_cycles: int = 64,
) -> tuple[int, dict[str, int]]:
    """Offer one valid/ready beat and deassert valid after its handshake."""
    return await offer_until_ready(slice2_env, channel, payload, max_cycles=max_cycles)


async def send_valid_only(slice2_env, channel: str, payload: Mapping[str, int]) -> None:
    """Pulse a valid-only input for exactly one rising edge."""
    await FallingEdge(slice2_env.clock)
    slice2_env.drive(channel, {"valid": 1, **payload})
    await CombStable()
    await RisingEdge(slice2_env.clock)
    await FallingEdge(slice2_env.clock)
    slice2_env.drive(channel, {"valid": 0})


async def complete_mshr(
    slice2_env,
    txn_id: int,
    *,
    data: int = 0x5A5A_5A5A,
    second_data: int | None = None,
) -> None:
    """Return one matching CompData response pair so an MSHR can be released."""
    mshr_id = txn_id & 0xFF
    if mshr_id >= 16:
        raise ValueError(f"txnID {txn_id:#x} does not identify one of 16 MSHRs")
    first_data = data & ((1 << 256) - 1)
    last_data = first_data if second_data is None else second_data & ((1 << 256) - 1)

    async def send_beat(data_id: int, beat: int) -> None:
        await send_valid_only(
            slice2_env,
            "out_rx_dat",
            {
                "txnID": txn_id,
                "homeNID": 0x120 + mshr_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "dataID": data_id,
                "traceTag": 0,
                "data": beat,
                "dataCheck": expected_rx_data_check(beat),
                "poison": 0,
            },
        )

    await send_beat(0, first_data)
    await send_valid_only(
        slice2_env,
        "out_rx_rsp",
        {
            "srcID": 0x120 + mshr_id,
            "txnID": txn_id,
            "opcode": 4,
            "respErr": 0,
            "resp": 0,
            "dbID": 0x440 + mshr_id,
            "pCrdType": 0,
            "traceTag": 0,
        },
    )
    await send_beat(2, last_data)


async def acquire_and_fill_line(
    slice2_env,
    address: int,
    *,
    source: int,
    alias: int = 0,
    data: int = 0x1234,
) -> tuple[int, int]:
    """Install one clean line through a legal Acquire miss and E completion."""
    slice2_env.drive("out_tx_req", {"ready": 1})
    slice2_env.drive("in_d", {"ready": 1})
    request = ARequest(
        opcode=6,
        param=0,
        size=6,
        source=source,
        address=address,
        user_alias=alias,
    )
    await offer_until_ready(slice2_env, "in_a", request.bits())

    txn_id = None
    for _ in range(64):
        await FallingEdge(slice2_env.clock)
        tx = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
        if tx["valid"] == 1 and tx["ready"] == 1:
            txn_id = tx["txnID"]
            await RisingEdge(slice2_env.clock)
            break
        await RisingEdge(slice2_env.clock)
    if txn_id is None:
        raise TimeoutError("Acquire miss produced no tx_req handshake within 64 cycles")

    await complete_mshr(slice2_env, txn_id, data=data)

    d_sink = None
    for _ in range(32):
        await FallingEdge(slice2_env.clock)
        d_response = (await sample_after_comb(slice2_env, "in_d"))["in_d"]
        if d_response["valid"] == 1 and d_response["ready"] == 1:
            d_sink = d_response["sink"]
            await RisingEdge(slice2_env.clock)
            break
        await RisingEdge(slice2_env.clock)
    if d_sink is None:
        raise TimeoutError("completed Acquire produced no D handshake within 32 cycles")

    await send_valid_only(slice2_env, "in_e", {"sink": d_sink})
    for _ in range(3):
        await RisingEdge(slice2_env.clock)
    return txn_id, d_sink


async def fill_request_path_until_blocked(slice2_env, *, max_requests: int = 48) -> int:
    """Fill MSHR/request storage with legal misses until A ready is deasserted."""
    slice2_env.drive("out_tx_req", {"ready": 0})
    accepted = 0
    for index in range(max_requests):
        request = ARequest(
            opcode=4,
            param=0,
            size=6,
            source=(index + 1) & 0xFF,
            address=(index + 1) << 18,
        )
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_a", {"valid": 1, **request.bits()})
        ready = (await sample_after_comb(slice2_env, "in_a"))["in_a"]["ready"]
        if ready == 1:
            await RisingEdge(slice2_env.clock)
            accepted += 1
            continue
        slice2_env.drive("in_a", {"valid": 0})
        return accepted
    slice2_env.drive("in_a", {"valid": 0})
    raise TimeoutError(f"A request path did not block within {max_requests} requests")


async def observe_cycles(
    slice2_env,
    channels: tuple[str, ...],
    *,
    cycles: int,
    before_rising: Callable[[int], None] | None = None,
) -> list[CycleObservation]:
    """Observe output channels on each falling-to-rising cycle boundary.

    A valid&&ready pair sampled immediately before the rising edge is the
    handshake committed by that edge.  Callers therefore count these records
    as accepted output transfers.
    """
    observations: list[CycleObservation] = []
    for index in range(cycles):
        await FallingEdge(slice2_env.clock)
        if before_rising is not None:
            before_rising(index)
        values = await sample_after_comb(slice2_env, *channels)
        observations.append(CycleObservation(index, values))
        await RisingEdge(slice2_env.clock)
    return observations


async def observe_until(
    slice2_env,
    channels: tuple[str, ...],
    predicate: Callable[[dict[str, dict[str, int]]], bool],
    *,
    max_cycles: int = 64,
    before_rising: Callable[[int], None] | None = None,
) -> tuple[list[CycleObservation], bool]:
    """Collect boundary observations until predicate is true or budget expires."""
    observations: list[CycleObservation] = []
    for index in range(max_cycles):
        await FallingEdge(slice2_env.clock)
        if before_rising is not None:
            before_rising(index)
        values = await sample_after_comb(slice2_env, *channels)
        observation = CycleObservation(index, values)
        observations.append(observation)
        if predicate(values):
            await RisingEdge(slice2_env.clock)
            return observations, True
        await RisingEdge(slice2_env.clock)
    return observations, False


async def observe_until_with_credit_grants(
    slice2_env,
    channels: tuple[str, ...],
    predicate: Callable[[dict[str, dict[str, int]]], bool],
    *,
    max_cycles: int = 128,
    before_sample: Callable[[int], None] | None = None,
) -> tuple[list[CycleObservation], bool, list[list[int]]]:
    """Observe outputs while granting only currently queried credit ports."""
    observations: list[CycleObservation] = []
    granted_ports: list[list[int]] = []
    credit_channels = tuple(f"pCrd_{index}" for index in range(16))
    for index in range(max_cycles):
        await FallingEdge(slice2_env.clock)
        if before_sample is not None:
            before_sample(index)
        credit_values = await sample_after_comb(slice2_env, *credit_channels)
        active = [
            port_index
            for port_index in range(16)
            if credit_values[f"pCrd_{port_index}"]["query_valid"] == 1
        ]
        granted_ports.append(active)
        for port_index in range(16):
            slice2_env.drive(
                f"pCrd_{port_index}",
                {"grant": int(port_index in active)},
            )
        values = await sample_after_comb(slice2_env, *channels)
        observation = CycleObservation(index, values)
        observations.append(observation)
        await RisingEdge(slice2_env.clock)
        if predicate(values):
            return observations, True, granted_ports
    return observations, False, granted_ports


def output_handshakes(
    observations: list[CycleObservation],
    channel: str,
) -> list[dict[str, int]]:
    """Return payload snapshots for every observed valid&&ready event."""
    result: list[dict[str, int]] = []
    for observation in observations:
        values = observation.channels[channel]
        if values.get("valid") == 1 and values.get("ready") == 1:
            result.append(values)
    return result


def output_valids(
    observations: list[CycleObservation],
    channel: str,
) -> list[dict[str, int]]:
    """Return every cycle where an output channel asserted valid."""
    return [
        observation.channels[channel]
        for observation in observations
        if observation.channels[channel].get("valid") == 1
    ]


def prefetch_request_bits(
    address: int,
    *,
    source: int,
    pf_source: int,
    cdp_pf_depth: int = 0,
    need_t: int = 1,
    vaddr: int | None = None,
) -> dict[str, int]:
    """Map a byte address to the inferred prefetch-request interface fields."""
    fields = split_address(address)
    return {
        "tag": (fields.tag << 2) | (fields.set_index >> 8),
        "set": (fields.set_index & 0xFF) << 2,
        "vaddr": address if vaddr is None else vaddr,
        "needT": need_t,
        "source": source,
        "pfSource": pf_source,
        "cdpPfDepth": cdp_pf_depth,
    }


async def capture_tx_handshake(slice2_env, *, max_cycles: int = 80) -> dict[str, int]:
    """Wait for the next tx_req valid/ready transfer without skipping a cycle."""
    last = None
    for _ in range(max_cycles):
        last = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
        if last["valid"] == 1 and last["ready"] == 1:
            await RisingEdge(slice2_env.clock)
            return last
        await RisingEdge(slice2_env.clock)
        await FallingEdge(slice2_env.clock)
    raise TimeoutError(
        f"out_tx_req did not complete a handshake; last={last!r}"
    )


async def send_retry_response(
    slice2_env,
    txn_id: int,
    p_crd_type: int,
    *,
    src_id: int | None = None,
    db_id: int | None = None,
) -> None:
    """Inject the staged candidate RetryAck encoding with a credit type."""
    mshr_id = txn_id & 0xFF
    await send_valid_only(
        slice2_env,
        "out_rx_rsp",
        {
            "srcID": 0x120 + mshr_id if src_id is None else src_id,
            "txnID": txn_id,
            "opcode": 3,
            "respErr": 0,
            "resp": 0,
            "dbID": 0x440 + mshr_id if db_id is None else db_id,
            "pCrdType": p_crd_type,
            "traceTag": 0,
        },
    )


async def complete_and_drain_mshr(
    slice2_env,
    txn_id: int,
    *,
    source: int,
    data: int,
    second_data: int | None = None,
    max_cycles: int = 100,
) -> list[dict[str, int]]:
    """Complete one MSHR, collect its two D beats, and send the E release."""
    await complete_mshr(slice2_env, txn_id, data=data, second_data=second_data)
    seen = 0

    def two_beats(values: dict[str, dict[str, int]]) -> bool:
        nonlocal seen
        response = values["in_d"]
        if response["valid"] == 1 and response["ready"] == 1:
            seen += 1
        return seen >= 2

    observations, found = await observe_until(
        slice2_env,
        ("in_d",),
        two_beats,
        max_cycles=max_cycles,
        before_rising=lambda _index: slice2_env.drive("in_d", {"ready": 1}),
    )
    handshakes = output_handshakes(observations, "in_d")
    if not found or len(handshakes) < 2:
        raise TimeoutError(f"MSHR response for source {source:#x} produced fewer than two D beats")
    await send_valid_only(slice2_env, "in_e", {"sink": handshakes[0]["sink"]})
    for _ in range(3):
        await RisingEdge(slice2_env.clock)
    return handshakes


def pack_a_request(request) -> dict[str, int]:
    """Return the A payload mapping consumed by the direct pin environment."""
    return request.bits()
