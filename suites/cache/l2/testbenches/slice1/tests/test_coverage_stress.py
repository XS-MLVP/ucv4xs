"""Coverage-directed legal idle-payload sweeps on the real slice1 DUT."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.slice1.env import INPUT_PORTS
from suites.cache.l2.testbenches.slice1.tests.scenario_support import (
    a_request,
    c_payload,
    collect_tx_req_handshakes,
    drain_d_responses,
    initialize,
    perform_miss,
    perform_prefetch_miss,
    send_compdata,
    start_miss,
)


QUIET_VALIDS = (
    "b_valid",
    "d_valid",
    "tx_req_valid",
    "tx_rsp_valid",
    "tx_dat_valid",
    "hint_valid",
    "prefetch_resp_valid",
    "prefetch_train_valid",
    "cdp_valid",
    "error_valid",
    "data_refill_valid",
    "l2_miss",
)


def _idle_payload_fields() -> tuple[str, ...]:
    """Return legal don't-care payload fields and ready inputs for an idle sweep."""
    excluded_prefixes = ("bore_control_", "credit_")
    excluded_exact = {
        "reset",
        "a_valid",
        "c_valid",
        "e_valid",
        "prefetch_req_valid",
        "rx_rsp_valid",
        "rx_dat_valid",
        "rx_snp_valid",
    }
    return tuple(
        name
        for name in INPUT_PORTS
        if name not in excluded_exact
        and not name.startswith(excluded_prefixes)
    )


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_idle_payload_toggle_sweep(slice1_env) -> None:
    """Toggle every legal idle payload/ready input and require a quiet DUT.

    Payload fields are don't-care while their valid is low, so all-zero,
    all-one, and alternating patterns are legal.  The independent expectation
    is that changing these inactive payloads cannot create any output valid.
    """
    await initialize(slice1_env)
    slice1_env.drive_idle()
    await slice1_env.drive_at_falling({})

    quiet_violations = 0
    before = slice1_env.sample_outputs()
    quiet_violations += sum(before[name].as_int() for name in QUIET_VALIDS)

    for name in _idle_payload_fields():
        width = slice1_env.input_widths[name]
        mask = (1 << width) - 1
        if width == 0:
            patterns = (0,)
        else:
            patterns = (mask, int("aa" * ((width + 7) // 8), 16) & mask, 0)
        if name.endswith("_ready"):
            patterns = (0, 1, 0, 1)
        for value in patterns:
            await slice1_env.drive_at_falling({name: value})
            snapshot = await slice1_env.advance_rising()
            quiet_violations += sum(
                snapshot[valid].as_int() for valid in QUIET_VALIDS
            )

    slice1_env.drive_idle()
    await slice1_env.drive_at_falling({})
    after = await slice1_env.advance_rising()
    quiet_violations += sum(after[name].as_int() for name in QUIET_VALIDS)
    assert quiet_violations == 0
    # A final reset covers reset-sensitive input and state toggle edges.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_multi_mshr_two_beat_sweep(slice1_env) -> None:
    """Exercise three rounds of concurrent MSHR ids and both refill beats.

    Each round offers sixteen aligned 64-byte misses with distinct sources and
    tags.  Three rounds drive every refill buffer through all-zero, all-one,
    and all-zero payloads so both toggle directions are covered.  The bounded
    invariant is that every D response source belongs to an accepted request
    and no request produces more than its two legal data beats; this is
    coverage-directed rather than a substitute for the unconfirmed CHI
    data-ownership oracle.
    """
    await initialize(slice1_env)
    slice1_env.drive_inputs(
        {
            "tx_req_ready": 0,
            "tx_rsp_ready": 0,
            "tx_dat_ready": 0,
            "d_ready": 1,
        }
    )
    all_started: list[dict[str, object]] = []
    source_patterns = (0x00, 0xFF, 0x55, 0xAA, 0x0F, 0xF0, 0x33, 0xCC)
    req_source_patterns = (0x00, 0x1F, 0x15, 0x0A, 0x0F, 0x10, 0x03, 0x1C)
    address_bits = tuple(bit for bit in range(12, 46) if bit != 17)
    sources: set[int] = set()
    all_responses = []
    flow_errors: list[str] = []
    for round_index in range(3):
        started: list[dict[str, object]] = []
        for index in range(16):
            flat_index = round_index * 16 + index
            source = (
                source_patterns[flat_index % len(source_patterns)]
                ^ 0x81
            ) & 0xFF
            sources.add(source)
            address_bit = address_bits[flat_index % len(address_bits)]
            address = (1 << address_bit) ^ (flat_index << 8)
            try:
                item = await start_miss(
                    slice1_env,
                    source=source,
                    address=address,
                    opcode=4,
                    size=6,
                    req_source=req_source_patterns[
                        flat_index % len(req_source_patterns)
                    ],
                    alias=(flat_index >> 1) & 0x3,
                    need_hint=flat_index & 1,
                    tx_timeout_cycles=80,
                    hold_cycles=1,
                )
                # TXREQ replaces address[7:6] with io_sliceId; Slice_1 binds slice 1.
                assert int(item["tx_fields"]["tx_req_addr"]) == (
                    address & ((1 << 46) - 1) & ~0x3F
                ) | 0x40, (hex(address), item["tx_fields"]["tx_req_addr"])
                started.append(item)
            except Exception as error:
                flow_errors.append(f"{type(error).__name__}: {error}")
                break

        for index, item in enumerate(started):
            tx_fields = item["tx_fields"]
            # Every MSHR refill buffer sees 0 -> 1 -> 0 to cover both toggle edges.
            data = (1 << 256) - 1 if round_index == 1 else 0
            flat_index = round_index * 16 + index
            await send_compdata(
                slice1_env,
                txn_id=int(tx_fields["tx_req_txn_id"]),
                data=data,
                size=6,
                src_id=(0x5A5 ^ (flat_index << 5)) & 0x7FF,
                home_nid=(0x2D3 ^ (flat_index << 3)) & 0x7FF,
                db_id=(0xA5A ^ (flat_index << 7)) & 0xFFF,
                credit_type=flat_index & 0xF,
                trace_tag=flat_index & 1,
            )

        round_responses = await drain_d_responses(
            slice1_env,
            max_responses=max(1, 2 * len(started) + 4),
            timeout_cycles=16,
        )
        all_responses.extend(round_responses)
        all_started.extend(started)

    slice1_env.drive_idle()
    await slice1_env.observe_cycles(4)

    assert all_started, f"no concurrent miss was accepted: {flow_errors}"
    assert all(response.source in sources for response in all_responses)
    assert len(all_responses) <= 2 * len(all_started)
    # A final reset covers the 1->0 edge of state touched by the refill rounds.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_inflight_grant_saturation(slice1_env) -> None:
    """Fill outstanding grant slots while TXREQ is held off, then drain."""
    await initialize(slice1_env)
    slice1_env.drive_inputs(
        {
            "tx_req_ready": 0,
            "tx_rsp_ready": 0,
            "tx_dat_ready": 0,
            "d_ready": 0,
        }
    )
    accepted: list[tuple[int, int]] = []
    for index in range(16):
        source = 0x60 + index
        address = 0xA000_0000 + (index << 13)
        offer = await slice1_env.offer_a(
            a_request(
                source=source,
                address=address,
                opcode=4,
                size=6,
                req_source=1,
            ),
            timeout_cycles=12,
            sample_fields=("tx_req_valid",),
        )
        if offer.accepted:
            accepted.append((source, address))

    handshakes = await collect_tx_req_handshakes(
        slice1_env,
        expected_count=len(accepted),
        timeout_cycles=300,
    )
    for index, handshake in enumerate(handshakes):
        data = (
            (1 << 256) - 1
            if index % 2
            else int("aa" * 32, 16)
        )
        await send_compdata(
            slice1_env,
            txn_id=int(handshake["txn_id"]),
            data=data,
            size=6,
        )

    await slice1_env.drive_at_falling({"d_ready": 1})
    responses = await drain_d_responses(
        slice1_env,
        max_responses=max(1, 2 * len(accepted) + 4),
        timeout_cycles=16,
    )
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(4)

    sources = {source for source, _ in accepted}
    assert accepted
    assert handshakes
    assert len(handshakes) <= len(accepted)
    assert all(response.source in sources for response in responses)
    assert len(responses) <= 2 * len(accepted)
    # A final reset covers the 1->0 edge of state touched by the miss batch.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_hit_inflight_grant_saturation(slice1_env) -> None:
    """Accumulate hit completions without E releases to fill grant slots."""
    await initialize(slice1_env)
    addresses = [0xB000_0000 + (index << 12) for index in range(16)]
    for index, address in enumerate(addresses):
        await perform_miss(
            slice1_env,
            source=0x70 + index,
            address=address,
            data=(1 << 256) - 1 if index % 2 else int("55" * 32, 16),
            opcode=4,
            req_source=1,
        )
    await drain_d_responses(slice1_env, max_responses=32, timeout_cycles=4)

    slice1_env.drive_inputs(
        {
            "tx_req_ready": 0,
            "tx_rsp_ready": 0,
            "tx_dat_ready": 0,
            "d_ready": 0,
        }
    )
    accepted_sources: list[int] = []
    for index, address in enumerate(addresses):
        source = 0xA0 + index
        offer = await slice1_env.offer_a(
            a_request(
                source=source,
                address=address,
                opcode=4,
                size=5,
                req_source=1,
            ),
            timeout_cycles=12,
            sample_fields=("d_valid",),
        )
        if offer.accepted:
            accepted_sources.append(source)

    await slice1_env.drive_at_falling({"d_ready": 1})
    responses = await drain_d_responses(
        slice1_env,
        max_responses=max(1, 2 * len(accepted_sources) + 4),
        timeout_cycles=20,
    )
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(4)

    assert accepted_sources
    assert len(accepted_sources) == 16, len(accepted_sources)
    assert all(response.source in set(accepted_sources) for response in responses)
    assert len(responses) <= 2 * len(accepted_sources)
    # A final reset covers the 1->0 edge of state touched by the hit batch.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_c_release_data_sweep(slice1_env) -> None:
    """Install sixteen lines, then issue legal C ReleaseData writes to each."""
    await initialize(slice1_env)
    addresses = [0xC000_0000 + (index << 12) for index in range(16)]
    for index, address in enumerate(addresses):
        await perform_miss(
            slice1_env,
            source=0x20 + index,
            address=address,
            data=int("33" * 32, 16),
            opcode=4,
            req_source=1,
        )
    await drain_d_responses(slice1_env, max_responses=32, timeout_cycles=4)

    c_sources: list[int] = []
    c_responses: list[int] = []
    for index, address in enumerate(addresses):
        source = 0xC0 + index
        data = (
            (1 << 256) - 1
            if index % 2
            else int("aa" * 32, 16)
        )
        offer = await slice1_env.offer_c(
            c_payload(
                source=source,
                address=address,
                data=data,
                opcode=6 + (index & 1),
                param=index & 0x7,
                size=5,
            ),
            timeout_cycles=40,
        )
        if offer.accepted:
            c_sources.append(source)
            try:
                response = await slice1_env.receive_d(timeout_cycles=80)
                c_responses.append(response.source)
            except TimeoutError:
                pass
    await drain_d_responses(slice1_env, max_responses=32, timeout_cycles=4)
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(4)

    assert c_sources
    assert all(source in set(c_sources) for source in c_responses)
    # A final reset covers the 1->0 edge of state touched by C release traffic.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_set_eviction_release_sweep(slice1_env) -> None:
    """Fill one set beyond associativity and dirty lines to exercise release buffers."""
    await initialize(slice1_env)
    accepted_c = 0
    observed_sources: list[int] = []
    for index in range(16):
        address = 0xE000_0000 + (index << 18)
        try:
            await perform_miss(
                slice1_env,
                source=0x10 + index,
                address=address,
                data=(1 << 256) - 1 if index % 2 else 0,
                opcode=4,
                req_source=1,
            )
            await drain_d_responses(slice1_env, max_responses=4, timeout_cycles=4)
            c_source = 0x30 + index
            offer = await slice1_env.offer_c(
                c_payload(
                    source=c_source,
                    address=address,
                    data=(1 << 256) - 1 if index % 2 else int("aa" * 32, 16),
                    opcode=7,
                    param=1,
                    size=5,
                ),
                timeout_cycles=40,
            )
            if offer.accepted:
                accepted_c += 1
                response = await slice1_env.receive_d(timeout_cycles=100)
                observed_sources.append(response.source)
            await drain_d_responses(slice1_env, max_responses=8, timeout_cycles=4)
        except (TimeoutError, AssertionError):
            await drain_d_responses(slice1_env, max_responses=8, timeout_cycles=2)
            continue
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(8)

    assert accepted_c
    assert all(source in set(range(0x30, 0x40)) for source in observed_sources)
    # A final reset covers the 1->0 edge of state touched by eviction traffic.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_c_probe_ack_data_sweep(slice1_env) -> None:
    """Send legal ProbeAckData C beats across cached-line identities."""
    await initialize(slice1_env)
    addresses = [0xF000_0000 + (index << 12) for index in range(16)]
    for index, address in enumerate(addresses):
        await perform_miss(
            slice1_env,
            source=0x50 + index,
            address=address,
            data=int("66" * 32, 16),
            opcode=4,
            req_source=1,
        )
    await drain_d_responses(slice1_env, max_responses=32, timeout_cycles=4)

    accepted_c = 0
    observed_sources: list[int] = []
    for index, address in enumerate(addresses):
        source = 0xD0 + index
        offer = await slice1_env.offer_c(
            c_payload(
                source=source,
                address=address,
                data=(1 << 256) - 1 if index % 2 else 0,
                opcode=4 + (index & 1),
                param=index & 0x7,
                size=5,
            ),
            timeout_cycles=20,
        )
        if not offer.accepted:
            continue
        accepted_c += 1
        try:
            response = await slice1_env.receive_d(timeout_cycles=40)
            observed_sources.append(response.source)
        except TimeoutError:
            pass
        await drain_d_responses(slice1_env, max_responses=4, timeout_cycles=2)
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(8)

    assert accepted_c
    assert all(source in set(range(0xD0, 0xE0)) for source in observed_sources)
    # A final reset covers the 1->0 edge of state touched by ProbeAckData.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_rx_snoop_sweep(slice1_env) -> None:
    """Send matching RX snoops across cached lines with all sinks drained."""
    await initialize(slice1_env)
    addresses = [0x1_0000_0000 + (index << 12) for index in range(16)]
    for index, address in enumerate(addresses):
        await perform_miss(
            slice1_env,
            source=0x30 + index,
            address=address,
            data=(1 << 256) - 1 if index % 2 else int("aa" * 32, 16),
            opcode=4,
            req_source=1,
        )
    await drain_d_responses(slice1_env, max_responses=32, timeout_cycles=4)

    slice1_env.drive_inputs(
        {
            "b_ready": 0,
            "tx_rsp_ready": 0,
            "tx_dat_ready": 0,
            "d_ready": 1,
        }
    )
    accepted = 0
    accepted_c = 0
    for index, address in enumerate(addresses):
        try:
            offer = await slice1_env.offer_rx_snoop(
                opcode=index % 6,
                address=address >> 3,
                txn_id=0x100 + index,
                src_id=0x20 + index,
                ret_to_src=1,
                ns=index & 1,
                do_not_go_to_sd=(index >> 1) & 1,
                trace_tag=(index >> 2) & 1,
                mpam_perf_group=index & 1,
                mpam_part_id=(index * 0x55) & 0x1FF,
                mpam_ns=(index >> 1) & 1,
                timeout_cycles=8,
            )
        except TimeoutError:
            break
        accepted += int(offer.accepted)
        if offer.accepted:
            try:
                c_offer = await slice1_env.offer_c(
                    c_payload(
                        source=0xE0 + index,
                        address=address,
                        data=(1 << 256) - 1 if index % 2 else 0,
                        opcode=5,
                        param=0,
                        size=5,
                    ),
                    timeout_cycles=8,
                )
                accepted_c += int(c_offer.accepted)
            except TimeoutError:
                pass
    slice1_env.drive_inputs(
        {
            "b_ready": 1,
            "tx_rsp_ready": 1,
            "tx_dat_ready": 1,
            "d_ready": 1,
        }
    )
    await slice1_env.observe_cycles(64)
    await drain_d_responses(slice1_env, max_responses=64, timeout_cycles=4)
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(8)

    assert accepted
    assert accepted_c >= 4, accepted_c
    # A final reset covers the 1->0 edge of state touched by snoop traffic.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_prefetch_attribute_sweep(slice1_env) -> None:
    """Exercise legal prefetch source/depth attributes across distinct lines."""
    await initialize(slice1_env)
    accepted = 0
    for index in range(16):
        address = 0x2_0000_0000 + (index << 12)
        try:
            result = await perform_prefetch_miss(
                slice1_env,
                address=address,
                data=(1 << 256) - 1 if index % 2 else 0,
                source=0x80 + index,
                need_t=index & 1,
                pf_source=index & 0xF,
                cdp_depth=index & 0x3,
                timeout_cycles=80,
            )
            accepted += int(result["offer"].accepted)
        except TimeoutError:
            pass
        await drain_d_responses(slice1_env, max_responses=8, timeout_cycles=4)
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(16)

    assert accepted
    # A final reset covers the 1->0 edge of state touched by prefetch traffic.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_acquire_hit_inflight_grant_saturation(slice1_env) -> None:
    """Fill all 16 GrantBuffer inflight slots with legal acquire-hit completions."""
    await initialize(slice1_env)
    addresses = [0xD000_0000 + (index << 12) for index in range(16)]
    for index, address in enumerate(addresses):
        await perform_miss(
            slice1_env,
            source=0x10 + index,
            address=address,
            data=(1 << 256) - 1 if index % 2 else int("5a" * 32, 16),
            opcode=4,
            req_source=1,
        )
    await drain_d_responses(slice1_env, max_responses=32, timeout_cycles=4)

    slice1_env.drive_inputs(
        {
            "d_ready": 0,
            "tx_req_ready": 0,
            "tx_rsp_ready": 0,
            "tx_dat_ready": 0,
            "e_valid": 0,
        }
    )
    accepted_sources: list[int] = []
    for index, address in enumerate(addresses):
        request = a_request(
            source=0x40 + index,
            address=address,
            opcode=6 + (index & 1),
            param=0,
            size=5,
            req_source=1,
        )
        offer = await slice1_env.offer_a(
            request,
            timeout_cycles=20,
            sample_fields=("d_valid",),
        )
        if offer.accepted:
            accepted_sources.append(request.source)

    await slice1_env.drive_at_falling({"d_ready": 1})
    responses = await drain_d_responses(
        slice1_env,
        max_responses=max(1, 2 * len(accepted_sources) + 8),
        timeout_cycles=120,
    )
    for response in responses:
        await slice1_env.pulse_inputs(
            "e_valid",
            {"e_sink": response.sink},
            cycles=1,
        )
    remaining = await drain_d_responses(
        slice1_env,
        max_responses=max(1, 2 * len(accepted_sources) - len(responses)),
        timeout_cycles=120,
    )
    responses.extend(remaining)
    for response in remaining:
        await slice1_env.pulse_inputs(
            "e_valid",
            {"e_sink": response.sink},
            cycles=1,
        )
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(4)

    assert len(accepted_sources) == len(addresses)
    assert {response.source for response in responses} == set(accepted_sources)
    assert len(responses) <= 2 * len(accepted_sources)
    # A final reset covers the 1->0 edge of state touched by acquire hits.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_c_buffer_full_sweep(slice1_env) -> None:
    """Hold D off while filling all four SinkC task-buffer slots."""
    await initialize(slice1_env)
    addresses = [0xE100_0000 + (index << 12) for index in range(16)]
    for index, address in enumerate(addresses):
        await perform_miss(
            slice1_env,
            source=0x50 + index,
            address=address,
            data=int("3c" * 32, 16),
            opcode=4,
            req_source=1,
        )
    await drain_d_responses(slice1_env, max_responses=32, timeout_cycles=4)

    slice1_env.drive_inputs(
        {
            "d_ready": 0,
            "tx_req_ready": 0,
            "tx_rsp_ready": 0,
            "tx_dat_ready": 0,
        }
    )
    accepted_sources: list[int] = []
    for index, address in enumerate(addresses):
        source = 0xC0 + index
        offer = await slice1_env.offer_c(
            c_payload(
                source=source,
                address=address,
                data=(1 << 256) - 1 if index % 2 else 0,
                opcode=7,
                param=index & 0x3,
                size=5,
            ),
            timeout_cycles=20,
        )
        if offer.accepted:
            accepted_sources.append(source)

    await slice1_env.drive_at_falling({"d_ready": 1})
    responses = await drain_d_responses(
        slice1_env,
        max_responses=32,
        timeout_cycles=120,
    )
    slice1_env.drive_idle()
    await slice1_env.observe_cycles(4)

    assert len(accepted_sources) >= 4
    assert {response.source for response in responses} == set(accepted_sources)
    assert len(responses) <= len(accepted_sources)
    # A final reset covers the 1->0 edge of state touched by the C buffer.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_release_buffer_toggle_sweep(slice1_env) -> None:
    """Exercise release-buffer writes through three cached-line snoop rounds."""
    await initialize(slice1_env)
    addresses = [0x1_1000_0000 + (index << 12) for index in range(15)]
    for index, address in enumerate(addresses):
        await perform_miss(
            slice1_env,
            source=0x40 + index,
            address=address,
            data=(1 << 256) - 1 if index % 2 else 0,
            opcode=4,
            req_source=1,
        )

    round_summaries: list[dict[str, int]] = []
    for round_index in range(3):
        slice1_env.drive_inputs(
            {
                "b_ready": 0,
                "tx_rsp_ready": 0,
                "tx_dat_ready": 0,
                "d_ready": 1,
            }
        )
        accepted_snoops = 0
        for batch_start in range(0, len(addresses), 4):
            batch = list(
                range(batch_start, min(batch_start + 4, len(addresses)))
            )
            for index in batch:
                address = addresses[index]
                offer = await slice1_env.offer_rx_snoop(
                    opcode=0x11,
                    address=address >> 3,
                    txn_id=0x300 + round_index * 16 + index,
                    src_id=0x20 + index,
                    ret_to_src=1,
                    timeout_cycles=40,
                    sample_fields=("b_valid",),
                )
                accepted_snoops += int(offer.accepted)
            await slice1_env.pulse_ready("b_ready", cycles=len(batch))
            await slice1_env.observe_cycles(4)
        await slice1_env.observe_cycles(8)

        accepted_c = 0
        for index, address in enumerate(addresses):
            data = (
                (1 << 256) - 1
                if (index + round_index) % 2
                else 0
            )
            offer = await slice1_env.offer_c(
                c_payload(
                    source=0x90 + index,
                    address=address,
                    data=data,
                    opcode=5,
                    param=0,
                    size=5,
                ),
                timeout_cycles=40,
            )
            accepted_c += int(offer.accepted)
        await slice1_env.observe_cycles(8)

        slice1_env.drive_inputs(
            {
                "b_ready": 1,
                "tx_rsp_ready": 1,
                "tx_dat_ready": 1,
                "d_ready": 1,
            }
        )
        tx_rsp_seen = 0
        tx_dat_seen = 0
        for _ in range(200):
            snapshot = await slice1_env.advance_rising()
            tx_rsp_seen += snapshot["tx_rsp_valid"].as_int()
            tx_dat_seen += snapshot["tx_dat_valid"].as_int()
            if tx_rsp_seen and tx_dat_seen:
                break
        responses = await drain_d_responses(
            slice1_env,
            max_responses=32,
            timeout_cycles=8,
        )
        for response in responses:
            await slice1_env.pulse_inputs(
                "e_valid",
                {"e_sink": response.sink},
                cycles=1,
            )
        round_summaries.append(
            {
                "snoops": accepted_snoops,
                "c": accepted_c,
                "tx_rsp": tx_rsp_seen,
                "tx_dat": tx_dat_seen,
            }
        )

    slice1_env.drive_idle()
    await slice1_env.observe_cycles(8)
    assert all(item["snoops"] == len(addresses) for item in round_summaries)
    assert all(item["c"] == len(addresses) for item in round_summaries)
    assert all(
        item["tx_rsp"] + item["tx_dat"] > 0
        for item in round_summaries
    )
    # A final reset covers the 1->0 edge of state touched by snoop rounds.
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)


@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_coverage_prefetch_merge_metadata_sweep(slice1_env) -> None:
    """Merge A requests into concurrent prefetch misses with varied metadata."""
    await initialize(slice1_env)
    slice1_env.drive_inputs(
        {
            "tx_req_ready": 0,
            "tx_rsp_ready": 0,
            "tx_dat_ready": 0,
            "d_ready": 1,
        }
    )
    address_bits = tuple(bit for bit in range(12, 46) if bit != 17)
    addresses = [
        (1 << address_bits[index]) ^ (index << 8)
        for index in range(4)
    ]
    prefetch_sources: list[int] = []
    for index, address in enumerate(addresses):
        request = a_request(
            source=0x80 + index,
            address=address,
            opcode=5,
            param=index & 1,
            size=6,
            req_source=(index * 3) & 0x1F,
            alias=index & 0x3,
            need_hint=(index >> 1) & 1,
        )
        offer = await slice1_env.offer_a(request, timeout_cycles=40)
        assert offer.accepted, (index, address)
        prefetch_sources.append(request.source)
        await slice1_env.observe_cycles(8)

    merged_sources: list[int] = []
    handshakes: list[dict[str, int]] = []
    for batch_start in range(0, len(addresses), 4):
        batch = list(
            range(batch_start, min(batch_start + 4, len(addresses)))
        )
        for index in batch:
            address = addresses[index]
            request = a_request(
                source=0x20 + index,
                address=address,
                opcode=6 + (index & 1),
                param=index & 0x7,
                size=6,
                req_source=(index * 5) & 0x1F,
                alias=(index >> 1) & 0x3,
                need_hint=index & 1,
            )
            offer = await slice1_env.offer_a(request, timeout_cycles=40)
            if offer.accepted:
                merged_sources.append(request.source)
            await slice1_env.observe_cycles(4)
        handshakes.extend(
            await collect_tx_req_handshakes(
                slice1_env,
                expected_count=len(batch),
                timeout_cycles=200,
            )
        )
        slice1_env.drive_inputs(
            {
                "tx_req_ready": 0,
                "tx_rsp_ready": 0,
                "tx_dat_ready": 0,
                "d_ready": 1,
            }
        )
        await slice1_env.observe_cycles(4)

    for index, handshake in enumerate(handshakes):
        flat_index = index
        await send_compdata(
            slice1_env,
            txn_id=int(handshake["txn_id"]),
            data=(1 << 256) - 1 if index % 2 else 0,
            size=6,
            src_id=(0x2AA ^ (flat_index << 5)) & 0x7FF,
            home_nid=(0x155 ^ (flat_index << 3)) & 0x7FF,
            db_id=(0xB33 ^ (flat_index << 7)) & 0xFFF,
            credit_type=flat_index & 0xF,
            trace_tag=flat_index & 1,
        )
    slice1_env.drive_idle()
    responses = await drain_d_responses(
        slice1_env,
        max_responses=96,
        timeout_cycles=120,
    )
    await slice1_env.observe_cycles(8)

    assert len(prefetch_sources) == len(addresses)
    assert len(merged_sources) == len(addresses)
    assert len(handshakes) == len(addresses), handshakes
    allowed_sources = set(prefetch_sources) | set(merged_sources)
    assert responses
    assert all(response.source in allowed_sources for response in responses)
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(4)
