"""Exercise the registered empty-history scenarios through the transaction API."""

import random

import pytest

from suites.cache.l2.testbenches.mshr_ctl.transactions import (
    ConsumerReady,
    CycleObservation,
    InvalidMerge,
    InvalidReplacement,
    InvalidRXDAT,
    InvalidRXRSP,
    InvalidSinkC,
    LineAddress,
    QuietCycle,
)


async def _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, plan):
    """Compare both windows of each non-reset edge and close the ledger."""
    for request in plan:
        expected = mshr_ctl_quiet_model.advance(request)
        # cycle verifies the complete driven vector in both windows. All
        # producers are disabled, so this verified vector accepts no input.
        observed = await mshr_ctl_env.cycle(request)
        for phase, actual, window in (
            ("pre", observed.pre, expected.pre),
            ("post", observed.post, expected.post),
        ):
            effects = window.effects
            expected_observation = CycleObservation(
                cycle=window.cycle,
                reset=window.reset,
                active_slots=window.active_slots,
                credit_queries=effects.credit_queries,
                sends=window.sends,
                refill_latency=effects.refill_latency,
                nested_index=effects.nested_index,
                miss=effects.miss,
                perf=effects.perf,
            )
            assert actual == expected_observation, f"edge {window.cycle} {phase}: {request!r}"

        deliveries = tuple(send.channel for send in observed.accepted_sends)
        assert deliveries == expected.accepted_sends, f"edge {expected.pre.cycle} delivery"

    await mshr_ctl_env.finish()


@pytest.mark.scenario("CASE-RSP-INVALID-IDLE")
async def test_rsp_invalid_idle(mshr_ctl_env, mshr_ctl_quiet_model):
    """Isolate three invalid response buses, combine them, then watch four edges."""
    ready = ConsumerReady(tx_rsp=True)
    quiet = QuietCycle(ready=ready)
    rxrsp = InvalidRXRSP(mshr_id=0xA5, opcode=0x22, dbid=0x345)
    rxdat = InvalidRXDAT(mshr_id=0x72, opcode=0x37, dbid=0x981, last=True)
    sinkc = InvalidSinkC(line=LineAddress(set_index=0x135, tag=0x12345), last=True)

    await _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, (
        quiet,
        QuietCycle(ready=ready, rxrsp=rxrsp),
        quiet,
        QuietCycle(ready=ready, rxdat=rxdat),
        quiet,
        QuietCycle(ready=ready, sinkc=sinkc),
        QuietCycle(ready=ready, rxrsp=rxrsp, rxdat=rxdat, sinkc=sinkc),
        *(quiet,) * 4,
    ))


@pytest.mark.scenario("CASE-RETRY-INVALID-IDLE")
async def test_retry_invalid_idle(mshr_ctl_env, mshr_ctl_quiet_model):
    """Vary invalid retry, replacement and merge payloads with no credit grant."""
    ready = ConsumerReady(tx_req=True, pipe_task=True)
    quiet = QuietCycle(ready=ready)
    ack = InvalidRXRSP(opcode=0x3, source_id=0x151, credit_type=0x2)
    other = InvalidRXRSP(opcode=0x26, source_id=0x317, credit_type=0xB)
    replacement = InvalidReplacement(retry=True, mshr_id=0x6F)
    merge = InvalidMerge(
        targets=0x8020, keyword=1, offset=0x19, alias=2, vaddr=0x123456,
        opcode=0x5, param=0x3, source_id=0x62,
    )

    await _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, (
        quiet,
        QuietCycle(ready=ready, rxrsp=ack),
        QuietCycle(ready=ready, rxrsp=other),
        QuietCycle(ready=ready, replacement=replacement),
        QuietCycle(ready=ready, merge=merge),
        QuietCycle(ready=ready, rxrsp=ack, replacement=replacement, merge=merge),
        *(quiet,) * 4,
    ))


@pytest.mark.scenario("CASE-BYPASS-NOOP-IDLE")
async def test_bypass_noop_idle(mshr_ctl_env, mshr_ctl_quiet_model):
    """Present two distinct nested addresses with all operation bits low."""
    ready = ConsumerReady(pipe_task=True)
    first = LineAddress(set_index=0x35, tag=0x12345)
    second = LineAddress(set_index=0x21A, tag=0x45678)

    await _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, (
        QuietCycle(ready=ready, nested_address=first),
        QuietCycle(ready=ready, nested_address=second),
        QuietCycle(ready=ready),
    ))


@pytest.mark.scenario("CASE-TELEMETRY-IDLE")
async def test_telemetry_idle(mshr_ctl_env, mshr_ctl_quiet_model):
    """Change only invalid RXDAT last after two edges initialize performance history."""
    quiet = QuietCycle()
    await _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, (
        quiet,  # First known non-reset edge.
        quiet,  # Performance becomes defined at the post sample.
        quiet,  # Initialized last-low baseline.
        QuietCycle(rxdat=InvalidRXDAT(last=True)),
        *(quiet,) * 4,
    ))


def _payload_bits(rng, width, *, high_bit):
    """Include full-width patterns as well as unrestricted unsigned samples."""
    if high_bit:
        return (1 << (width - 1)) | rng.getrandbits(width - 1)
    return rng.getrandbits(width)


@pytest.mark.random
@pytest.mark.scenario("CASE-RSP-INVALID-IDLE")
async def test_random_rsp_invalid_idle(mshr_ctl_env, mshr_ctl_quiet_model, mshr_ctl_native_seed):
    """Shuffle isolated and simultaneous invalid response payloads within Q."""
    rng = random.Random(mshr_ctl_native_seed)
    ready = ConsumerReady(tx_rsp=True)
    quiet = QuietCycle(ready=ready)
    plan = [quiet, quiet]
    for round_index in range(12):
        def bits(width):
            return _payload_bits(rng, width, high_bit=round_index == 0)

        rxrsp = InvalidRXRSP(
            mshr_id=bits(8), opcode=bits(7), dbid=bits(12),
            source_id=bits(11), credit_type=bits(4),
        )
        rxdat = InvalidRXDAT(
            mshr_id=bits(8), opcode=bits(7), dbid=bits(12), last=bool(bits(1)),
        )
        sinkc = InvalidSinkC(
            line=LineAddress(set_index=bits(10), tag=bits(30)), last=bool(bits(1)),
        )
        samples = [
            QuietCycle(ready=ready, rxrsp=rxrsp),
            QuietCycle(ready=ready, rxdat=rxdat),
            QuietCycle(ready=ready, sinkc=sinkc),
            QuietCycle(ready=ready, rxrsp=rxrsp, rxdat=rxdat, sinkc=sinkc),
        ]
        rng.shuffle(samples)
        plan.extend(samples)
    # Isolate the additional inactive fields, then combine them. Each
    # preceding zero baseline and the tail return exercise both directions.
    rxrsp = InvalidRXRSP(response=7, response_error=3, trace_tag=True)
    rxdat = InvalidRXDAT(home_node=0x7FF, response=7, response_error=3,
                         corrupt=True, trace_tag=True)
    sinkc = InvalidSinkC(opcode=7, param=7, denied=True, corrupt=True)
    plan.extend((
        quiet,
        QuietCycle(ready=ready, rxrsp=rxrsp),
        QuietCycle(ready=ready, rxdat=rxdat),
        QuietCycle(ready=ready, sinkc=sinkc),
        QuietCycle(ready=ready, rxrsp=rxrsp, rxdat=rxdat, sinkc=sinkc),
        *([quiet] * 4),
    ))

    print(f"Q response generator seed={mshr_ctl_native_seed}, edges={len(plan)}")
    await _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, plan)


@pytest.mark.random
@pytest.mark.scenario("CASE-RETRY-INVALID-IDLE")
async def test_random_retry_invalid_idle(mshr_ctl_env, mshr_ctl_quiet_model, mshr_ctl_native_seed):
    """Vary invalid Ack, replacement and merge fields with all grants off."""
    rng = random.Random(mshr_ctl_native_seed)
    ready = ConsumerReady(tx_req=True, pipe_task=True)
    quiet = QuietCycle(ready=ready)
    plan = [quiet, quiet]
    for round_index in range(12):
        def bits(width):
            return _payload_bits(rng, width, high_bit=round_index < 2)

        opcode = 3 if round_index % 2 == 0 else rng.randrange(4, 128)
        rsp = InvalidRXRSP(
            mshr_id=bits(8), opcode=opcode, dbid=bits(12),
            source_id=bits(11), credit_type=bits(4),
        )
        replacement = InvalidReplacement(retry=bool(bits(1)), mshr_id=bits(8))
        merge = InvalidMerge(
            targets=bits(16), offset=bits(6), alias=bits(2), vaddr=bits(44),
            opcode=bits(4), param=bits(3), source_id=bits(8),
        )
        samples = [
            QuietCycle(ready=ready, rxrsp=rsp),
            QuietCycle(ready=ready, replacement=replacement),
            QuietCycle(ready=ready, merge=merge),
            QuietCycle(ready=ready, rxrsp=rsp, replacement=replacement, merge=merge),
        ]
        rng.shuffle(samples)
        plan.extend(samples)
    # The feedback producer remains inactive while the held payload changes.
    plan.extend((
        quiet,
        QuietCycle(ready=ready, replacement=InvalidReplacement(
            tag=0x3FFFFFFF, way=7, dirty=True, state=3, clients=True, alias=3,
            prefetch=True, prefetch_source=15, accessed=True, tag_error=True,
            data_error=True, prefetch_depth=3,
        )),
        *([quiet] * 4),
    ))

    print(f"Q retry generator seed={mshr_ctl_native_seed}, edges={len(plan)}")
    await _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, plan)


@pytest.mark.random
@pytest.mark.scenario("CASE-BYPASS-NOOP-IDLE")
async def test_random_bypass_noop_idle(mshr_ctl_env, mshr_ctl_quiet_model, mshr_ctl_native_seed):
    """Repeat and perturb set/tag independently with all nested operations off."""
    rng = random.Random(mshr_ctl_native_seed)
    ready = ConsumerReady(pipe_task=True)
    quiet = QuietCycle(ready=ready)
    plan = [quiet, quiet]
    for round_index in range(12):
        address = LineAddress(
            set_index=_payload_bits(rng, 10, high_bit=round_index == 0),
            tag=_payload_bits(rng, 30, high_bit=round_index == 0),
        )
        alternatives = [
            address,
            LineAddress(set_index=address.set_index ^ (1 << rng.randrange(10)), tag=address.tag),
            LineAddress(set_index=address.set_index, tag=address.tag ^ (1 << rng.randrange(30))),
        ]
        rng.shuffle(alternatives)
        for sample in [address, *alternatives, address]:
            plan.append(QuietCycle(ready=ready, nested_address=sample))
    plan.extend([quiet] * 4)

    print(f"Q nested address generator seed={mshr_ctl_native_seed}, edges={len(plan)}")
    await _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, plan)


@pytest.mark.random
@pytest.mark.scenario("CASE-TELEMETRY-IDLE")
async def test_random_telemetry_idle(mshr_ctl_env, mshr_ctl_quiet_model, mshr_ctl_native_seed):
    """Exercise sequences of invalid last pulses, gaps and consecutive highs."""
    rng = random.Random(mshr_ctl_native_seed)
    quiet = QuietCycle()
    # Include adjacent highs and transitions, then sample varying pulse lengths.
    last_sequence = [False, True, True, False]
    for _ in range(8):
        last_sequence.extend([True] * rng.randint(1, 4))
        last_sequence.extend([False] * rng.randint(1, 4))

    plan = [quiet, quiet]
    plan.extend(QuietCycle(rxdat=InvalidRXDAT(last=last)) for last in last_sequence)
    plan.extend([quiet] * 4)

    print(f"Q last generator seed={mshr_ctl_native_seed}, edges={len(plan)}")
    await _check_quiet_plan(mshr_ctl_env, mshr_ctl_quiet_model, plan)
