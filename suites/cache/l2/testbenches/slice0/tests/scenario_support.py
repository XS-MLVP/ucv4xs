"""Reusable real-DUT stimulus and observation helpers for Slice scenarios."""

from __future__ import annotations

import asyncio

from collections.abc import Mapping
from typing import Any

from toffee import FallingEdge

from suites.cache.l2.testbenches.slice0.env import (
    ARequest,
    CRequest,
    PrefetchRequest,
    RxSnpRequest,
    SliceModelError,
    minimal_a_request,
)


def snapshot_int(snapshot: Mapping[str, Any], field: str) -> int | None:
    """Return an integer from a sampled LogicValue or an already decoded snapshot."""
    value = snapshot[field]
    if isinstance(value, int):
        return value
    try:
        return int(value.as_int())
    except (TypeError, ValueError):
        return None


def snapshot_dict(snapshot: Mapping[str, Any]) -> dict[str, int | None]:
    return {name: snapshot_int(snapshot, name) for name in snapshot}


async def set_ready_at_falling(slice0_env: Any, channel: str, enabled: bool) -> None:
    """Drive a level input on the low clock phase before the sampling edge."""
    await FallingEdge(slice0_env.ports.pin("clock"))
    slice0_env.set_ready(channel, enabled)


async def pulse_ready(
    slice0_env: Any,
    channel: str,
    *,
    cycles: int = 1,
) -> Any:
    """Drive ready high for one sampling edge and return the fire snapshot."""
    await set_ready_at_falling(slice0_env, channel, True)
    try:
        return await slice0_env.step(cycles)
    finally:
        slice0_env.set_ready(channel, False)


async def wait_channel_valid_or_none(
    slice0_env: Any,
    channel: str,
    *,
    after_tick: int = -1,
    timeout_cycles: int = 64,
) -> Any | None:
    """Wait for a valid level without enabling ready, then return its snapshot."""
    for attempt in range(timeout_cycles + 1):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and observation.tick > after_tick
            and snapshot_int(observation.channel(channel), "valid") == 1
        ):
            return observation
        if attempt == timeout_cycles:
            break
        await slice0_env.step(1)
    return None


def scan_channel_valid(
    slice0_env: Any,
    channel: str,
    *,
    after_tick: int = -1,
) -> list[dict[str, Any]]:
    events = []
    for observation in slice0_env.history:
        if observation.tick <= after_tick:
            continue
        snapshot = observation.channel(channel)
        if snapshot_int(snapshot, "valid") == 1:
            event = snapshot_dict(snapshot)
            event["tick"] = observation.tick
            events.append(event)
    return events


def scan_status_field(
    slice0_env: Any,
    field: str,
    *,
    after_tick: int = -1,
) -> list[dict[str, Any]]:
    events = []
    for observation in slice0_env.history:
        if observation.tick <= after_tick:
            continue
        snapshot = observation.channel("status_output")
        if snapshot_int(snapshot, field) == 1:
            event = snapshot_dict(snapshot)
            event["tick"] = observation.tick
            events.append(event)
    return events


def count_fires(slice0_env: Any, channel: str, *, after_tick: int = -1) -> int:
    return sum(
        1
        for observation in slice0_env.history
        if observation.tick > after_tick and channel in observation.fires
    )


async def wait_fire_or_none(
    slice0_env: Any,
    channel: str,
    *,
    timeout_cycles: int = 32,
    after_tick: int | None = None,
) -> Any | None:
    try:
        return await slice0_env.wait_for_fire(
            channel,
            timeout_cycles=timeout_cycles,
            after_tick=after_tick,
        )
    except TimeoutError:
        return None


async def wait_response_completion(
    slice0_env: Any,
    accepted: Any,
    *,
    timeout_cycles: int = 32,
) -> dict[str, int | None] | None:
    """Advance only until the accepted UID is completed, without hiding faults."""
    uid = accepted.uid
    for _ in range(timeout_cycles):
        record = slice0_env.model.offered[uid]
        if record.completed_tick is not None:
            break
        await slice0_env.step(1)
    else:
        return None
    record = slice0_env.model.offered[uid]
    if record.completed_tick is None:
        return None
    for observation in reversed(slice0_env.history):
        if observation.tick == record.completed_tick:
            if "d" in observation.fires:
                return snapshot_dict(observation.channel("d_output"))
            if "prefetch_resp" in observation.fires:
                return snapshot_dict(observation.channel("prefetch_resp"))
    return None


def rxdat_compdata_payload(
    tx_req: Mapping[str, Any],
    *,
    data_id: int,
    data: int,
    resp: int = 2,
    resp_err: int = 0,
) -> dict[str, int]:
    """Build the candidate CompData beat paired to an observed TXREQ."""
    return {
        "bits_txnID": snapshot_int(tx_req, "bits_txnID"),
        "bits_homeNID": snapshot_int(tx_req, "bits_returnNID"),
        "bits_opcode": 4,
        "bits_respErr": resp_err,
        "bits_resp": resp,
        "bits_dbID": snapshot_int(tx_req, "bits_returnTxnID"),
        "bits_dataID": data_id,
        "bits_traceTag": 0,
        "bits_data": data,
        "bits_dataCheck": 0xFFFFFFFF,
        "bits_poison": 0,
    }


async def send_rxdat_pair(
    slice0_env: Any,
    tx_req: Mapping[str, Any],
    *,
    first_data: int = int.from_bytes(b"\xAA" * 32, "little"),
    last_data: int = int.from_bytes(b"\x55" * 32, "little"),
    resp: int = 2,
    resp_err: int = 0,
) -> None:
    await slice0_env.send_rxdat(
        rxdat_compdata_payload(
            tx_req,
            data_id=0,
            data=first_data,
            resp=resp,
            resp_err=resp_err,
        )
    )
    await slice0_env.send_rxdat(
        rxdat_compdata_payload(
            tx_req,
            data_id=2,
            data=last_data,
            resp=resp,
            resp_err=resp_err,
        )
    )


async def wait_d_valid(
    slice0_env: Any,
    *,
    after_tick: int,
    timeout_cycles: int = 96,
    expected_source: int | None = None,
) -> Any | None:
    for attempt in range(timeout_cycles + 1):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and observation.tick > after_tick
            and snapshot_int(observation.channel("d_output"), "valid") == 1
            and (
                expected_source is None
                or snapshot_int(observation.channel("d_output"), "bits_source")
                == expected_source
            )
        ):
            return observation
        if attempt == timeout_cycles:
            break
        await slice0_env.step(1)
    return None


async def clear_prefetch_resp_valid(
    slice0_env: Any,
    *,
    timeout_cycles: int = 16,
) -> bool:
    slice0_env.set_ready("prefetch_resp", False)
    for _ in range(timeout_cycles):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and snapshot_int(observation.channel("prefetch_resp"), "valid") == 0
        ):
            return True
        await slice0_env.step(1)
    return False


async def complete_prefetch_request(
    slice0_env: Any,
    request: PrefetchRequest,
    *,
    from_l2pft: bool,
    tx_timeout: int = 48,
    response_timeout: int = 96,
    hold_cycles: int = 0,
    refill_resp: int = 2,
    first_data: int = int.from_bytes(b"\x11" * 32, "little"),
    last_data: int = int.from_bytes(b"\x22" * 32, "little"),
) -> dict[str, Any]:
    """Complete a legal prefetch on its independent D or prefetch_resp route."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("prefetch_resp", False)
    slice0_env.set_ready("tx_req", True)
    emission = slice0_env.emit_prefetch(request)
    accepted = await slice0_env.wait_accepted(emission)
    accepted_tick = int(accepted.record.accepted_tick)
    tx_observation = await wait_fire_or_none(
        slice0_env,
        "tx_req",
        timeout_cycles=tx_timeout,
        after_tick=accepted_tick,
    )
    if tx_observation is not None:
        await send_rxdat_pair(
            slice0_env,
            tx_observation.channel("tx_req"),
            first_data=first_data,
            last_data=last_data,
            resp=refill_resp,
        )

    route_channel = "prefetch_resp" if from_l2pft else "d_output"
    first_response = None
    stable = False
    if from_l2pft:
        for _ in range(response_timeout):
            observation = slice0_env.last_cycle
            if (
                observation is not None
                and observation.tick > accepted_tick
                and snapshot_int(observation.channel(route_channel), "valid") == 1
            ):
                first_response = snapshot_dict(observation.channel(route_channel))
                stable = True
                break
            await slice0_env.step(1)
        if first_response is not None:
            for _ in range(hold_cycles):
                await slice0_env.step(1)
                current = slice0_env.last_cycle
                if (
                    current is None
                    or snapshot_int(current.channel(route_channel), "valid") != 1
                    or snapshot_dict(current.channel(route_channel)) != first_response
                ):
                    stable = False
    else:
        observation = await wait_d_valid(
            slice0_env,
            after_tick=accepted_tick,
            timeout_cycles=response_timeout,
            expected_source=request.source,
        )
        if observation is not None:
            first_response = snapshot_dict(observation.channel("d_output"))
            stable = True
            for _ in range(hold_cycles):
                await slice0_env.step(1)
                current = slice0_env.last_cycle
                if (
                    current is None
                    or snapshot_int(current.channel("d_output"), "valid") != 1
                    or snapshot_dict(current.channel("d_output")) != first_response
                ):
                    stable = False

    completed = False
    response = None
    if first_response is not None:
        route_ready = "prefetch_resp" if from_l2pft else "d"
        await set_ready_at_falling(slice0_env, route_ready, True)
        try:
            response = await wait_response_completion(
                slice0_env,
                accepted,
                timeout_cycles=32,
            )
            completed = response is not None
        finally:
            slice0_env.set_ready(route_ready, False)
        if from_l2pft:
            await clear_prefetch_resp_valid(slice0_env)
        else:
            await clear_d_valid(slice0_env)

    return {
        "accepted": accepted,
        "accepted_tick": accepted_tick,
        "tx_observation": tx_observation,
        "first_response": first_response,
        "response": response,
        "stable": stable,
        "completed": completed,
    }


async def start_a_miss(
    slice0_env: Any,
    request: ARequest,
    *,
    tx_timeout: int = 48,
) -> dict[str, Any]:
    """Accept an A miss and leave its MSHR in flight after TXREQ."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", True)
    emission = slice0_env.emit_a(request)
    accepted = await slice0_env.wait_accepted(emission)
    accepted_tick = int(accepted.record.accepted_tick)
    tx_observation = await wait_fire_or_none(
        slice0_env,
        "tx_req",
        timeout_cycles=tx_timeout,
        after_tick=accepted_tick,
    )
    return {
        "emission": emission,
        "accepted": accepted,
        "accepted_tick": accepted_tick,
        "tx_observation": tx_observation,
    }


async def clear_d_valid(slice0_env: Any, *, timeout_cycles: int = 16) -> bool:
    """Keep D unready until the just-consumed response deasserts."""
    slice0_env.set_ready("d", False)
    for _ in range(timeout_cycles):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and snapshot_int(observation.channel("d_output"), "valid") == 0
        ):
            return True
        await slice0_env.step(1)
    return False


async def acknowledge_response_grant(slice0_env: Any, result: Mapping[str, Any]) -> None:
    """Return an E GrantAck for a completed D response when it carries a sink."""
    response = result.get("response") or {}
    sink = response.get("bits_sink") if hasattr(response, "get") else None
    if sink is not None:
        await slice0_env.send_e_ack(int(sink))


async def prepare_probe_line(
    slice0_env: Any,
    *,
    address: int,
    source: int = 0x21,
    snoop_opcode: int = 0,
    dirty: bool = False,
) -> dict[str, Any]:
    """Establish Branch state, then trigger and consume a local B probe."""
    warm_request = ARequest(
        uid="probe-line-warm",
        opcode=7,
        param=1,
        size=5,
        source=source,
        address=address,
        user_reqSource=0,
        user_alias=1,
        user_vaddr=0,
        user_needHint=0,
        corrupt=0,
    )
    warm = await complete_a_request(
        slice0_env,
        warm_request,
        refill_resp=6 if dirty else 2,
    )
    await acknowledge_response_grant(slice0_env, warm)
    trigger_request = ARequest(
        uid="probe-line-trigger",
        opcode=4,
        param=0,
        size=5,
        source=(source + 0x21) & 0xFF,
        address=address,
        user_reqSource=0,
        user_alias=1,
        user_vaddr=0,
        user_needHint=0,
        corrupt=0,
    )
    slice0_env.set_ready("b", True)
    trigger = await slice0_env.send_a(trigger_request)
    after_tick = int(trigger.record.accepted_tick)
    b_fire = await wait_fire_or_none(
        slice0_env,
        "b",
        timeout_cycles=96,
        after_tick=after_tick,
    )
    slice0_env.set_ready("b", False)
    return {
        "warm": warm,
        "snoop": trigger,
        "b_fire": b_fire,
        "probe_seen": b_fire is not None,
    }


async def complete_a_request(
    slice0_env: Any,
    request: ARequest,
    *,
    inject_refill: bool = True,
    refill_resp: int = 2,
    tx_timeout: int = 48,
    d_timeout: int = 96,
    hold_cycles: int = 0,
    first_data: int = int.from_bytes(b"\xAA" * 32, "little"),
    last_data: int = int.from_bytes(b"\x55" * 32, "little"),
) -> dict[str, Any]:
    """Offer/accept one A request, service a miss if observed, then sample D."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", True)
    emission = slice0_env.emit_a(request)
    accepted = await slice0_env.wait_accepted(emission)
    accepted_tick = int(accepted.record.accepted_tick)

    tx_observation = await wait_fire_or_none(
        slice0_env,
        "tx_req",
        timeout_cycles=tx_timeout,
        after_tick=accepted_tick,
    )
    if tx_observation is not None and inject_refill:
        await send_rxdat_pair(
            slice0_env,
            tx_observation.channel("tx_req"),
            first_data=first_data,
            last_data=last_data,
            resp=refill_resp,
        )

    d_observation = await wait_d_valid(
        slice0_env,
        after_tick=accepted_tick,
        timeout_cycles=d_timeout,
        expected_source=request.source,
    )
    first_d = None
    stable = d_observation is not None
    if d_observation is not None:
        first_d = snapshot_dict(d_observation.channel("d_output"))
        for _ in range(hold_cycles):
            await slice0_env.step(1)
            current = slice0_env.last_cycle
            if (
                current is None
                or snapshot_int(current.channel("d_output"), "valid") != 1
                or snapshot_dict(current.channel("d_output")) != first_d
            ):
                stable = False

    response = None
    if d_observation is not None:
        await set_ready_at_falling(slice0_env, "d", True)
        try:
            response = await wait_response_completion(
                slice0_env,
                accepted,
                timeout_cycles=32,
            )
        finally:
            slice0_env.set_ready("d", False)
        await clear_d_valid(slice0_env)

    return {
        "request": request,
        "emission": emission,
        "accepted": accepted,
        "accepted_tick": accepted_tick,
        "tx_observation": tx_observation,
        "first_d": first_d,
        "response": response,
        "stable": stable,
        "completed": response is not None,
    }


def make_a_requests(count: int, *, prefix: str, base_source: int = 0x20) -> list[ARequest]:
    requests: list[ARequest] = []
    for index in range(count):
        address = (0x1000 + index * 0x100) & ((1 << 48) - 1)
        requests.append(
            minimal_a_request(
                uid=f"{prefix}-{index}",
                source=(base_source + index) & 0xFF,
                address=address,
            )
        )
    return requests


async def fill_a_capacity(slice0_env: Any, *, count: int = 16) -> list[Any]:
    """Accept distinct A misses while TX and D are held off."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    accepted = []
    for request in make_a_requests(count, prefix="capacity"):
        emission = slice0_env.emit_a(request)
        accepted.append(await slice0_env.wait_accepted(emission))
    return accepted


async def fill_a_until_backpressure(
    slice0_env: Any,
    *,
    max_requests: int = 64,
    stall_cycles: int = 8,
) -> tuple[list[Any], Any | None, bool]:
    """Accept A misses until a real offered valid is held with ready low."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    requests = make_a_requests(max_requests, prefix="a-fill")
    accepted = []
    for request in requests:
        emission = slice0_env.emit_a(request)
        low_streak = 0
        for _ in range(64):
            if emission.state == "accepted":
                accepted.append(await emission.wait_accepted())
                break
            observation = slice0_env.last_cycle
            if (
                observation is not None
                and snapshot_int(observation.channel("a_input"), "valid") == 1
                and snapshot_int(observation.channel("a_ready"), "value") == 0
            ):
                low_streak += 1
                if low_streak >= stall_cycles:
                    return accepted, emission, True
            else:
                low_streak = 0
            await slice0_env.step(1)
        else:
            return accepted, emission, False
    return accepted, None, False


async def observe_backpressure(
    slice0_env: Any,
    *,
    channel: str,
    valid_channel: str,
    ready_channel: str,
    timeout_cycles: int = 24,
) -> dict[str, Any]:
    for _ in range(timeout_cycles):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and snapshot_int(observation.channel(valid_channel), "valid") == 1
            and snapshot_int(observation.channel(ready_channel), "value") == 0
        ):
            return {
                "backpressured": True,
                "valid": 1,
                "ready": 0,
                "tick": observation.tick,
            }
        await slice0_env.step(1)
    observation = slice0_env.last_cycle
    return {
        "backpressured": False,
        "valid": (
            snapshot_int(observation.channel(valid_channel), "valid")
            if observation is not None
            else None
        ),
        "ready": (
            snapshot_int(observation.channel(ready_channel), "value")
            if observation is not None
            else None
        ),
        "tick": observation.tick if observation is not None else None,
    }


def bist_payload(
    *,
    array: int,
    all_arrays: int = 0,
    req: int = 1,
    writeen: int = 1,
    readen: int = 1,
) -> dict[str, int]:
    return {
        "array": array,
        "all": all_arrays,
        "req": req,
        "writeen": writeen,
        "be": 0x5A,
        "addr": 0x155,
        "indata": 0x123456789ABCDEF0123456789ABCDEF01234567 & ((1 << 148) - 1),
        "readen": readen,
        "addr_rd": 0x2AA,
    }


async def bist_probe(slice0_env: Any, *, array: int, all_arrays: int = 0) -> dict[str, Any]:
    idle = bist_payload(array=0, all_arrays=0, req=0)

    async def clear_ack() -> bool:
        for _ in range(2):
            await slice0_env.send_bist(idle)
        zero_streak = 0
        for _ in range(32):
            observation = slice0_env.last_cycle
            if (
                observation is not None
                and snapshot_int(observation.channel("bore_children_output"), "ack")
                == 0
            ):
                zero_streak += 1
                if zero_streak >= 4:
                    return True
            else:
                zero_streak = 0
            await slice0_env.step(1)
        return False

    cleared_before = await clear_ack()
    payload = bist_payload(array=array, all_arrays=all_arrays)
    ack_trace: list[int | None] = []
    for _ in range(4):
        await slice0_env.send_bist(payload)
        observation = slice0_env.last_cycle
        ack_trace.append(
            snapshot_int(observation.channel("bore_children_output"), "ack")
            if observation is not None
            else None
        )
    for _ in range(16):
        observation = slice0_env.last_cycle
        ack_trace.append(
            snapshot_int(observation.channel("bore_children_output"), "ack")
            if observation is not None
            else None
        )
        await slice0_env.step(1)
    cleared_after = await clear_ack()
    return {
        "ack": 1 if 1 in ack_trace else 0,
        "ack_trace": ack_trace,
        "cleared_before": cleared_before,
        "cleared_after": cleared_after,
    }


def c_request(
    *,
    uid: str,
    opcode: int,
    source: int,
    address: int,
    data: int,
    size: int = 5,
    param: int = 0,
    corrupt: int = 0,
) -> CRequest:
    return CRequest(
        uid=uid,
        opcode=opcode,
        param=param,
        size=size,
        source=source,
        address=address,
        data=data,
        corrupt=corrupt,
    )


def repeated_byte(byte: int, *, width_bytes: int = 32) -> int:
    return int.from_bytes(bytes([byte]) * width_bytes, "little")


async def service_txreq_handshakes(
    slice0_env: Any,
    accepted: list[Any],
    *,
    timeout_cycles: int = 256,
) -> tuple[list[dict[str, int | None]], int]:
    """Pulse TXREQ ready once per expected request without supplying RX data."""
    payloads: list[dict[str, int | None]] = []
    last_tick = max(item.record.accepted_tick for item in accepted)
    slice0_env.set_ready("tx_req", False)
    for _ in accepted:
        valid_observation = await wait_channel_valid_or_none(
            slice0_env,
            "tx_req",
            after_tick=last_tick,
            timeout_cycles=timeout_cycles,
        )
        if valid_observation is None:
            break
        observation = await pulse_ready(slice0_env, "tx_req")
        if observation is None or "tx_req" not in observation.fires:
            break
        last_tick = observation.tick
        payloads.append(snapshot_dict(observation.channel("tx_req")))
    return payloads, last_tick


async def service_matrix_txreqs(
    slice0_env: Any,
    accepted: list[Any],
    *,
    first_byte: int = 0xAA,
    last_byte: int = 0x55,
) -> tuple[list[dict[str, int | None]], int | None, bool]:
    """Pulse TXREQ ready for one handshake at a time and return its beats."""
    tx_payloads: list[dict[str, int | None]] = []
    last_tick = max(item.record.accepted_tick for item in accepted)
    slice0_env.set_ready("tx_req", False)
    for index in range(len(accepted)):
        valid_observation = await wait_channel_valid_or_none(
            slice0_env,
            "tx_req",
            after_tick=last_tick,
            timeout_cycles=256,
        )
        if valid_observation is None:
            return tx_payloads, last_tick, False
        observation = await pulse_ready(slice0_env, "tx_req")
        if observation is None or "tx_req" not in observation.fires:
            return tx_payloads, last_tick, False
        last_tick = observation.tick
        tx_payload = snapshot_dict(observation.channel("tx_req"))
        tx_payloads.append(tx_payload)
        await send_rxdat_pair(
            slice0_env,
            observation.channel("tx_req"),
            first_data=repeated_byte(first_byte ^ index),
            last_data=repeated_byte(last_byte ^ index),
        )
    return tx_payloads, last_tick, True


async def await_model_completion_count(
    slice0_env: Any,
    target: int,
    *,
    timeout_cycles: int = 160,
) -> tuple[bool, str | None]:
    for _ in range(timeout_cycles):
        if slice0_env.model.status().completed >= target:
            return True, None
        try:
            await slice0_env.step(1)
        except SliceModelError as exc:
            return False, f"{type(exc).__name__}: {exc}"
    return slice0_env.model.status().completed >= target, None


async def service_d_responses_one_pulse_each(
    slice0_env: Any,
    target: int,
    *,
    timeout_cycles: int = 320,
) -> tuple[bool, str | None]:
    """Consume each pending D response with one isolated ready pulse."""
    slice0_env.set_ready("d", False)
    cycles = 0
    last_consumed_tick = -1
    while slice0_env.model.status().completed < target and cycles < timeout_cycles:
        outstanding_sources = {
            int(record.source)
            for record in slice0_env.model.offered.values()
            if record.accepted_tick is not None
            and record.completed_tick is None
            and record.source is not None
        }
        valid_observation = None
        while cycles < timeout_cycles:
            observation = slice0_env.last_cycle
            if observation is not None:
                valid = snapshot_int(observation.channel("d_output"), "valid")
                source = snapshot_int(
                    observation.channel("d_output"), "bits_source"
                )
                if valid == 1 and source in outstanding_sources:
                    valid_observation = observation
                    break
                if (
                    valid == 1
                    and observation.tick > last_consumed_tick
                    and source is not None
                ):
                    return (
                        False,
                        f"D_VALID_REMAINS_FOR_COMPLETED_SOURCE:{source:#x}",
                    )
            try:
                await slice0_env.step(1)
            except SliceModelError as exc:
                return False, f"{type(exc).__name__}: {exc}"
            cycles += 1
        if valid_observation is None:
            break

        completed_before = slice0_env.model.status().completed
        try:
            await pulse_ready(slice0_env, "d")
        except SliceModelError as exc:
            return False, f"{type(exc).__name__}: {exc}"
        cycles += 1
        last_consumed_tick = valid_observation.tick
        if slice0_env.model.status().completed != completed_before + 1:
            return False, "D_READY_PULSE_DID_NOT_COMPLETE_EXACTLY_ONE_RESPONSE"
    return slice0_env.model.status().completed >= target, None


async def probe_remote_snoop(
    slice0_env: Any,
    *,
    cached_address: int,
    opcode: int = 0,
    src_id: int = 0x35,
    txn_id: int = 0x123,
) -> Any:
    request = RxSnpRequest(
        uid="rxsnp-probe",
        qos=1,
        srcID=src_id,
        txnID=txn_id,
        fwdNID=0x22,
        fwdTxnID=0x456,
        opcode=opcode,
        addr=(
            ((cached_address >> 18) & ((1 << 30) - 1)) << 15
        )
        | (((cached_address >> 8) & 0x3FF) << 5),
        ns=0,
        doNotGoToSD=0,
        retToSrc=1,
        traceTag=1,
        mpam_perfMonGroup=0,
        mpam_partID=0,
        mpam_mpamNS=0,
    )
    return await slice0_env.send_rxsnp(request)


async def observe_pftrain_events(
    slice0_env: Any,
    *,
    opcode: int = 5,
    param: int = 1,
) -> dict[str, Any]:
    """Issue a needHint access and collect train/CDP output pulses."""
    address = 0x2400
    user_vaddr = 0x24000
    first_data = repeated_byte(0x61)
    last_data = repeated_byte(0x16)
    request = ARequest(
        uid="pftrain-access",
        opcode=opcode,
        param=param,
        size=5,
        source=0x31,
        address=address,
        user_reqSource=0,
        user_alias=0,
        user_vaddr=user_vaddr,
        user_needHint=1,
        corrupt=0,
    )
    result = await complete_a_request(
        slice0_env,
        request,
        first_data=first_data,
        last_data=last_data,
    )
    accepted_tick = int(result["accepted_tick"])
    return {
        "result": result,
        "prefetch_train_events": scan_channel_valid(
            slice0_env,
            "prefetch_train",
            after_tick=accepted_tick,
        ),
        "cdp_events": scan_channel_valid(
            slice0_env,
            "cdp_triggers",
            after_tick=accepted_tick,
        ),
        "expected_tag": (address >> 18) & ((1 << 30) - 1),
        "expected_set": (address >> 8) & 0x3FF,
        "expected_source": request.source,
        "expected_vaddr": user_vaddr,
        "expected_need_t": int(
            (opcode == 5 and param == 1)
            or (opcode in (6, 7) and param != 0)
        ),
        "expected_cdp_data": (last_data << 256) | first_data,
    }


async def observe_hint_event(
    slice0_env: Any,
    *,
    line_address: int = 0x940,
    source: int = 0x44,
) -> dict[str, Any]:
    """Warm a line and capture the hint from a subsequent hit request."""
    await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="hint-warm",
            source=0x21,
            address=line_address,
        ),
    )
    slice0_env.set_ready("l1hint", True)
    await slice0_env.step(16)
    slice0_env.set_ready("l1hint", False)
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    slice0_env.set_ready("l1hint", False)
    request = ARequest(
        uid="hint-hit",
        opcode=4,
        param=0,
        size=5,
        source=source,
        address=line_address,
        user_reqSource=0,
        user_alias=0,
        user_vaddr=0,
        user_needHint=1,
        corrupt=0,
    )
    emission = slice0_env.emit_a(request)
    accepted = await slice0_env.wait_accepted(emission)
    after_tick = int(accepted.record.accepted_tick)
    hint_observation = None
    for _ in range(96):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and observation.tick > after_tick
            and snapshot_int(observation.channel("l1hint_output"), "valid") == 1
        ):
            hint_observation = observation
            break
        await slice0_env.step(1)
    fields = {}
    stable = hint_observation is not None
    if hint_observation is not None:
        fields = snapshot_dict(hint_observation.channel("l1hint_output"))
        for _ in range(3):
            await slice0_env.step(1)
            current = slice0_env.last_cycle
            if (
                current is None
                or snapshot_int(current.channel("l1hint_output"), "valid") != 1
                or snapshot_dict(current.channel("l1hint_output")) != fields
            ):
                stable = False
        await set_ready_at_falling(slice0_env, "l1hint", True)
        await wait_fire_or_none(
            slice0_env,
            "l1hint",
            timeout_cycles=8,
            after_tick=after_tick,
        )
        slice0_env.set_ready("l1hint", False)
    return {
        "fields": fields,
        "stable": stable,
        "handshakes": count_fires(slice0_env, "l1hint", after_tick=after_tick),
    }


async def observe_local_probe(
    slice0_env: Any,
    *,
    line_address: int = 0x4C0,
) -> dict[str, Any]:
    """Warm Branch state and capture a second-client local probe response."""
    first = ARequest(
        uid="b-cache-owner",
        opcode=7,
        param=1,
        size=5,
        source=0x21,
        address=line_address,
        user_reqSource=0,
        user_alias=1,
        user_vaddr=0,
        user_needHint=0,
        corrupt=0,
    )
    first_result = await complete_a_request(
        slice0_env,
        first,
        first_data=repeated_byte(0x3C),
        last_data=repeated_byte(0xC3),
    )
    await acknowledge_response_grant(slice0_env, first_result)
    slice0_env.set_ready("b", False)
    slice0_env.set_ready("tx_req", False)
    trigger_request = ARequest(
        uid="b-probe-trigger",
        opcode=4,
        param=0,
        size=5,
        source=0x42,
        address=line_address,
        user_reqSource=0,
        user_alias=1,
        user_vaddr=0,
        user_needHint=0,
        corrupt=0,
    )
    trigger_accepted = await slice0_env.send_a(trigger_request)
    after_tick = int(trigger_accepted.record.accepted_tick)

    b_observation = None
    for _ in range(96):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and observation.tick > after_tick
            and snapshot_int(observation.channel("b_output"), "valid") == 1
        ):
            b_observation = observation
            break
        await slice0_env.step(1)

    b_fields: dict[str, int | None] = {}
    stable = b_observation is not None
    if b_observation is not None:
        b_fields = snapshot_dict(b_observation.channel("b_output"))
        for _ in range(3):
            await slice0_env.step(1)
            current = slice0_env.last_cycle
            if (
                current is None
                or snapshot_int(current.channel("b_output"), "valid") != 1
                or snapshot_dict(current.channel("b_output")) != b_fields
            ):
                stable = False
        await set_ready_at_falling(slice0_env, "b", True)
        fire = await wait_fire_or_none(
            slice0_env,
            "b",
            timeout_cycles=8,
            after_tick=after_tick,
        )
        slice0_env.set_ready("b", False)
        if fire is not None and not b_fields:
            b_fields = snapshot_dict(fire.channel("b_output"))

    expected_address = ((line_address >> 18) << 16) | (
        ((line_address >> 8) & 0x3FF) << 6
    )
    return {
        "first_completed": first_result["completed"],
        "trigger_accepted": trigger_accepted.uid == trigger_request.uid,
        "b_fields": b_fields,
        "stable": stable,
        "handshakes": count_fires(slice0_env, "b", after_tick=after_tick),
        "expected_address": expected_address,
    }


async def send_rxrsp_retry_ack(
    slice0_env: Any,
    tx_req: Mapping[str, Any],
    *,
    pcrd_type: int,
    src_id: int | None = None,
) -> int:
    def field_value(name: str) -> int:
        value = tx_req.get(name)
        if isinstance(value, int):
            return value
        return int(snapshot_int(tx_req, name))

    resolved_src = int(src_id) if src_id is not None else field_value("bits_returnNID")
    await slice0_env.send_rxrsp(
        {
            "bits_srcID": resolved_src,
            "bits_txnID": field_value("bits_txnID"),
            "bits_opcode": 3,
            "bits_respErr": 0,
            "bits_resp": 0,
            "bits_dbID": field_value("bits_returnTxnID"),
            "bits_pCrdType": pcrd_type & 0xF,
            "bits_traceTag": 0,
        }
    )
    return slice0_env.last_cycle.tick


def scan_pcrd_queries(
    slice0_env: Any,
    *,
    after_tick: int = -1,
) -> list[dict[str, int | None]]:
    queries = []
    for observation in slice0_env.history:
        if observation.tick <= after_tick:
            continue
        for index in range(16):
            snapshot = observation.channel(f"pcrd_{index}_query")
            if snapshot_int(snapshot, "valid") == 1:
                queries.append(
                    {
                        "tick": observation.tick,
                        "channel": index,
                        "pCrdType": snapshot_int(snapshot, "bits_pCrdType"),
                        "srcID": snapshot_int(snapshot, "bits_srcID"),
                    }
                )
    return queries


async def observe_txreq_fields(
    slice0_env: Any,
    *,
    address: int = 0x2AC0,
) -> dict[str, Any]:
    """Hold TXREQ unready, capture stable fields, then accept one handshake."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    request = minimal_a_request(
        uid="txreq-fields",
        source=0x31,
        address=address,
    )
    emission = slice0_env.emit_a(request)
    accepted = await slice0_env.wait_accepted(emission)
    accepted_tick = int(accepted.record.accepted_tick)
    observation = None
    for _ in range(96):
        current = slice0_env.last_cycle
        if (
            current is not None
            and current.tick > accepted_tick
            and snapshot_int(current.channel("tx_req"), "valid") == 1
        ):
            observation = current
            break
        await slice0_env.step(1)
    fields: dict[str, int | None] = {}
    stable = observation is not None
    if observation is not None:
        fields = snapshot_dict(observation.channel("tx_req"))
        for _ in range(3):
            await slice0_env.step(1)
            current = slice0_env.last_cycle
            if (
                current is None
                or snapshot_int(current.channel("tx_req"), "valid") != 1
                or snapshot_dict(current.channel("tx_req")) != fields
            ):
                stable = False
        await set_ready_at_falling(slice0_env, "tx_req", True)
        await slice0_env.step(1)
        slice0_env.set_ready("tx_req", False)
    return {
        "accepted": accepted,
        "accepted_tick": accepted_tick,
        "fields": fields,
        "stable": stable,
        "handshakes": count_fires(slice0_env, "tx_req", after_tick=accepted_tick),
        "expected_address": address & ~0xC0,
    }


async def observe_txrsp_from_snoop(
    slice0_env: Any,
    *,
    line_address: int = 0x9C0,
) -> dict[str, Any]:
    """Warm a line, snoop it, and hold any resulting TXRSP under backpressure."""
    await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="txrsp-warm",
            source=0x21,
            address=line_address,
        ),
    )
    slice0_env.set_ready("b", True)
    slice0_env.set_ready("tx_rsp", False)
    snoop = await probe_remote_snoop(slice0_env, cached_address=line_address)
    after_tick = int(snoop.record.accepted_tick)
    observation = None
    for _ in range(128):
        current = slice0_env.last_cycle
        if (
            current is not None
            and current.tick > after_tick
            and snapshot_int(current.channel("tx_rsp"), "valid") == 1
        ):
            observation = current
            break
        await slice0_env.step(1)
    fields: dict[str, int | None] = {}
    stable = observation is not None
    if observation is not None:
        fields = snapshot_dict(observation.channel("tx_rsp"))
        for _ in range(3):
            await slice0_env.step(1)
            current = slice0_env.last_cycle
            if (
                current is None
                or snapshot_int(current.channel("tx_rsp"), "valid") != 1
                or snapshot_dict(current.channel("tx_rsp")) != fields
            ):
                stable = False
        await set_ready_at_falling(slice0_env, "tx_rsp", True)
        await slice0_env.step(1)
        slice0_env.set_ready("tx_rsp", False)
    return {
        "snoop_accepted": snoop.uid == "rxsnp-probe",
        "fields": fields,
        "stable": stable,
        "handshakes": count_fires(slice0_env, "tx_rsp", after_tick=after_tick),
    }


async def observe_txdat_release(
    slice0_env: Any,
    *,
    line_address: int = 0x9C0,
) -> dict[str, Any]:
    """Create legal probe state, send a C release, and capture TXDAT."""
    probe_state = await prepare_probe_line(
        slice0_env,
        address=line_address,
        source=0x20,
        dirty=True,
    )
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", True)
    slice0_env.set_ready("tx_rsp", True)
    slice0_env.set_ready("tx_dat", False)
    first = c_request(
        uid="txdat-release-first",
        opcode=5,
        size=6,
        source=0x51,
        address=line_address,
        data=repeated_byte(0xD1),
    )
    last = c_request(
        uid="txdat-release-last",
        opcode=5,
        size=6,
        source=0x51,
        address=line_address,
        data=repeated_byte(0x2D),
    )
    await slice0_env.send_c(first)
    last_accepted = await slice0_env.send_c(last)
    after_tick = int(last_accepted.record.accepted_tick)
    observation = None
    for _ in range(128):
        current = slice0_env.last_cycle
        if (
            current is not None
            and current.tick > after_tick
            and snapshot_int(current.channel("tx_dat"), "valid") == 1
        ):
            observation = current
            break
        await slice0_env.step(1)
    fields: dict[str, int | None] = {}
    stable = observation is not None
    if observation is not None:
        fields = snapshot_dict(observation.channel("tx_dat"))
        for _ in range(3):
            await slice0_env.step(1)
            current = slice0_env.last_cycle
            if (
                current is None
                or snapshot_int(current.channel("tx_dat"), "valid") != 1
                or snapshot_dict(current.channel("tx_dat")) != fields
            ):
                stable = False
        await set_ready_at_falling(slice0_env, "tx_dat", True)
        await slice0_env.step(8)
        slice0_env.set_ready("tx_dat", False)
    beat_fields = [
        snapshot_dict(observation.channel("tx_dat"))
        for observation in slice0_env.history
        if observation.tick > after_tick and "tx_dat" in observation.fires
    ]
    return {
        "probe_seen": probe_state["probe_seen"],
        "fields": fields,
        "beats": beat_fields,
        "stable": stable,
        "handshakes": len(beat_fields),
        "expected_low_data": repeated_byte(0x2D),
    }


async def observe_l2miss_refill(slice0_env: Any) -> dict[str, Any]:
    """Hold a reqSource=2 miss active, then complete its refill."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    request = ARequest(
        uid="l2miss-refill",
        opcode=4,
        param=0,
        size=5,
        source=0x31,
        address=0x2C00,
        user_reqSource=2,
        user_alias=0,
        user_vaddr=0,
        user_needHint=0,
        corrupt=0,
    )
    emission = slice0_env.emit_a(request)
    accepted = await slice0_env.wait_accepted(emission)
    accepted_tick = int(accepted.record.accepted_tick)
    l2miss_seen = False
    for _ in range(96):
        current = slice0_env.last_cycle
        if (
            current is not None
            and current.tick > accepted_tick
            and snapshot_int(current.channel("status_output"), "l2miss") == 1
        ):
            l2miss_seen = True
            break
        await slice0_env.step(1)

    await set_ready_at_falling(slice0_env, "tx_req", True)
    tx_observation = await wait_fire_or_none(
        slice0_env,
        "tx_req",
        timeout_cycles=96,
        after_tick=accepted_tick,
    )
    slice0_env.set_ready("tx_req", False)
    completed = False
    if tx_observation is not None:
        await send_rxdat_pair(slice0_env, tx_observation.channel("tx_req"))
        completed, _error = await service_d_responses_one_pulse_each(
            slice0_env,
            1,
            timeout_cycles=160,
        )
    await slice0_env.step(24)
    current_l2miss = (
        snapshot_int(slice0_env.last_cycle.channel("status_output"), "l2miss")
        if slice0_env.last_cycle is not None
        else None
    )
    return {
        "l2miss_seen": l2miss_seen,
        "l2miss_cleared": current_l2miss == 0,
        "datarefill_events": scan_status_field(
            slice0_env,
            "datarefill_valid",
            after_tick=accepted_tick,
        ),
        "completed": completed,
    }


async def observe_pf_arbitration(slice0_env: Any) -> dict[str, Any]:
    """Offer A and prefetch together, then reconcile their downstream routes."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("prefetch_resp", False)
    slice0_env.set_ready("tx_req", False)
    a_request = ARequest(
        uid="pf-arb-a",
        opcode=4,
        param=0,
        size=5,
        source=0x35,
        address=0x2800,
        user_reqSource=1,
        user_alias=1,
        user_vaddr=0x28000,
        user_needHint=0,
        corrupt=0,
    )
    p_request = prefetch_request(
        uid="pf-arb-prefetch",
        source=0x55,
        pf_source=8,
        tag=0x123456,
        set_index=0x155,
        need_t=1,
    )
    a_emission = slice0_env.emit_a(a_request)
    p_emission = slice0_env.emit_prefetch(p_request)
    a_accepted, p_accepted = await asyncio.gather(
        slice0_env.wait_accepted(a_emission),
        slice0_env.wait_accepted(p_emission),
    )
    a_tick = int(a_accepted.record.accepted_tick)
    p_tick = int(p_accepted.record.accepted_tick)

    both_valid = False
    a_priority_observed = False
    both_fire = False
    prefetch_ready_violation = False
    for observation in slice0_env.history:
        a_snapshot = observation.channel("a_input")
        p_snapshot = observation.channel("prefetch_req")
        a_valid = snapshot_int(a_snapshot, "valid") == 1
        p_valid = snapshot_int(p_snapshot, "valid") == 1
        if a_valid and p_valid:
            both_valid = True
            if "a" in observation.fires and "prefetch_req" not in observation.fires:
                a_priority_observed = True
            if snapshot_int(
                observation.channel("prefetch_req_ready"), "value"
            ) == 1:
                prefetch_ready_violation = True
        if "a" in observation.fires and "prefetch_req" in observation.fires:
            both_fire = True

    tx_payloads, _last_tick, tx_stream_complete = await service_matrix_txreqs(
        slice0_env,
        [a_accepted, p_accepted],
    )
    await set_ready_at_falling(slice0_env, "prefetch_resp", True)
    for _ in range(96):
        record = slice0_env.model.offered[p_accepted.uid]
        if record.completed_tick is not None:
            break
        await slice0_env.step(1)
    slice0_env.set_ready("prefetch_resp", False)
    prefetch_completed = (
        slice0_env.model.offered[p_accepted.uid].completed_tick is not None
    )
    prefetch_fires = count_fires(slice0_env, "prefetch_resp", after_tick=p_tick)
    d_fires = count_fires(slice0_env, "d", after_tick=a_tick)

    return {
        "a_tick": a_tick,
        "p_tick": p_tick,
        "both_valid": both_valid,
        "a_priority_observed": a_priority_observed,
        "a_accepted_first": a_tick < p_tick,
        "both_never_fire_same_edge": not both_fire,
        "prefetch_ready_stays_low_while_a_valid": not prefetch_ready_violation,
        "txreq_handshakes": len(tx_payloads),
        "tx_stream_complete": tx_stream_complete,
        "prefetch_resp_handshakes": prefetch_fires,
        "prefetch_completed": prefetch_completed,
        "a_not_delivered_on_prefetch_resp": d_fires == 0,
    }


def prefetch_request(
    *,
    uid: str,
    source: int,
    pf_source: int,
    tag: int = 0x123,
    set_index: int = 0x45,
    need_t: int = 1,
) -> PrefetchRequest:
    return PrefetchRequest(
        uid=uid,
        tag=tag,
        set=set_index,
        vaddr=0x12340,
        needT=need_t,
        source=source,
        pfSource=pf_source,
        cdpPfDepth=2,
    )
