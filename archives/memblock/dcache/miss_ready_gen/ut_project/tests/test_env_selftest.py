"""Environment facility self-checks: positive and single-error controls.

These tests validate the environment interaction and comparison chain
(driver -> CombStable -> SamplingMonitor -> independent model -> Scoreboard ->
coverage after compare, and completion via finish).  They are marked
@pytest.mark.selftest and @pytest.mark.envcheck and do not count as DUT
functional scenario credit.

Error controls cover the applicable combinational failure classes:
wrong field value, wrong valid/ready bit, channel-identity swap, missing /
unexpected output field, missing output channel, fabricated request while
valid=0, ready not returned, duplicate pin claim, payload schema omissions and
an unconsumed captured observation at finish.  Handshake acceptance /
duplicate-response controls do not apply because the DUT has no clock, reset or
acceptance state; the analogous missing-channel / unconsumed-observation
controls are used instead.
"""

from __future__ import annotations

import asyncio

import pytest
from toffee import ScoreboardMismatch

from checker import (
    TOTAL_COMPARED_BITS,
    TOTAL_PAYLOAD_FIELDS,
    MissReadyGenChecker,
    compare_expected_observation,
)
from coverage import (
    CoverageRecorder,
    new_aux_selftest_group,
    sample_aux_selftest,
    traceability_errors,
)
from env import (
    CHANNEL_COUNT,
    CHANNEL_FIELDS,
    ClaimConflictError,
    EnvironmentStateError,
    MissReadyGenInputDriver,
    PayloadShapeError,
    PortBindingError,
    PortDirectionError,
    make_stimulus,
    minimal_stimulus,
    predict,
    zero_payload,
)
from model import ChannelExpectation, ExpectedVector
from transactions import ChannelObservation, ObservationVector, OutputSnapshot

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _distinguishable_payloads():
    payloads = [zero_payload(channel) for channel in range(CHANNEL_COUNT)]
    payloads[0].update(
        {
            "source": 0xA,
            "pf_source": 0b101,
            "cmd": 0x12,
            "addr": 0x123456789ABC,
            "vaddr": (1 << 49) | 0x155,
            "vaddrAlias": 0b10,
            "vaddrSet": 0x5A,
            "full_overwrite": 1,
            "word_idx": 0b101,
            "amo_data": (1 << 127) | 0xAA,
            "amo_mask": 0xBEEF,
            "amo_cmp": (1 << 127) | 0x55,
            "req_coh_state": 0b10,
            "id": 0x2B,
            "isBtoT": 1,
            "occupy_way": 0b1010,
            "cancel": 1,
            "store_data": (1 << 511) | 0x1234,
            "store_mask": (1 << 63) | 0x5,
        }
    )
    payloads[1].update(
        {
            "source": 0x3,
            "cmd": 0x07,
            "addr": 0x111122223333,
            "vaddr": 0x44445555666,
            "vaddrAlias": 0b01,
            "vaddrSet": 0x11,
            "req_coh_state": 0b01,
            "id": 0x11,
            "isBtoT": 0,
            "occupy_way": 0b0011,
            "cancel": 0,
            "isSpecMiss": 1,
        }
    )
    payloads[2].update(
        {
            "source": 0x5,
            "cmd": 0x09,
            "addr": 0x222233334444,
            "vaddr": 0x55556666777,
            "vaddrAlias": 0b11,
            "vaddrSet": 0x22,
            "req_coh_state": 0b10,
            "id": 0x22,
            "isBtoT": 1,
            "occupy_way": 0b0101,
            "cancel": 1,
            "isSpecMiss": 0,
        }
    )
    payloads[3].update(
        {
            "source": 0x7,
            "cmd": 0x0B,
            "addr": 0x333344445555,
            "vaddr": 0x66667777888,
            "vaddrAlias": 0b00,
            "vaddrSet": 0x33,
            "req_coh_state": 0b11,
            "id": 0x33,
            "isBtoT": 0,
            "occupy_way": 0b0111,
            "cancel": 0,
            "isSpecMiss": 1,
        }
    )
    return payloads


def _snapshot_with_channels(obs: ObservationVector, channels) -> ObservationVector:
    return ObservationVector(
        stimulus=obs.stimulus,
        snapshot=OutputSnapshot(
            channels=tuple(channels),
            tick=obs.tick,
            delta=obs.delta,
            phase=obs.snapshot.phase,
        ),
    )


def _channel_with_payload(
    expected: ExpectedVector, target: int, source: int
) -> ChannelExpectation:
    source_expectation = expected.channel(source)
    return ChannelExpectation(
        channel=target,
        req_valid=source_expectation.req_valid,
        req_bits=dict(source_expectation.req_bits),
        in_ready=source_expectation.in_ready,
    )


def _assert_single_error(
    checker: MissReadyGenChecker,
    observation: ObservationVector,
    bad_expected: ExpectedVector,
    needle: str,
) -> None:
    with pytest.raises((ScoreboardMismatch, AssertionError)):
        checker.check(observation, bad_expected)
    with pytest.raises(AssertionError) as direct:
        compare_expected_observation(bad_expected, observation)
    assert needle in str(direct.value), (
        f"expected comparison error to mention {needle!r}, got: {direct.value}"
    )


async def test_envcheck_legal_vector_compare(env):
    payloads = _distinguishable_payloads()
    stimulus = make_stimulus(
        valid=0b1111,
        payloads=payloads,
        query_ready=0b1010,
        tag="envcheck-legal",
    )
    observation = await env.evaluate(stimulus)

    assert observation.tick == 0
    assert [item.channel for item in observation.channels] == [0, 1, 2, 3]
    assert [int(item.req_valid) for item in observation.channels] == [1, 1, 1, 1]
    assert [int(item.in_ready) for item in observation.channels] == [0, 1, 0, 1]
    assert int(observation.channel(0).req_bits["store_data"]) == payloads[0]["store_data"]
    assert int(observation.channel(0).req_bits["store_mask"]) == payloads[0]["store_mask"]
    assert int(observation.channel(0).req_bits["amo_data"]) == payloads[0]["amo_data"]
    assert int(observation.channel(0).req_bits["amo_cmp"]) == payloads[0]["amo_cmp"]
    assert int(observation.channel(0).req_bits["cancel"]) == 1
    assert int(observation.channel(1).req_bits["isSpecMiss"]) == 1
    assert int(observation.channel(2).req_bits["isSpecMiss"]) == 0
    assert int(observation.channel(2).req_bits["vaddr"]) == payloads[2]["vaddr"]
    assert int(observation.channel(3).req_bits["id"]) == 0x33

    summary = await env.finish()
    assert summary.evaluations == 1
    assert summary.compared_channels == CHANNEL_COUNT
    assert summary.compared_fields == TOTAL_PAYLOAD_FIELDS
    assert summary.compared_bits == TOTAL_COMPARED_BITS
    assert summary.checker_checked == 1
    assert summary.checker_passed == 1
    assert summary.checker_failed == 0

    # Formal capture=True groups are disabled by the runner during selftest
    # cases; use an explicit capture=False recorder for the local sampling
    # assertion (the same observation snapshot path used by env.evaluate).
    local_coverage = CoverageRecorder(capture=False)
    local_coverage.sample_verified_vector(observation.as_coverage_snapshot())
    assert local_coverage.channel_group.report()["samples"] == 4
    assert local_coverage.field_group.report()["samples"] == TOTAL_PAYLOAD_FIELDS
    assert local_coverage.independence_group.report()["samples"] == 1

    aux = new_aux_selftest_group()
    sample_aux_selftest(aux, 3, True)
    assert aux.report()["samples"] == 1
    assert traceability_errors() == []


async def test_envcheck_checker_single_error_controls(env):
    payloads = _distinguishable_payloads()
    stimulus = make_stimulus(
        valid=0b0101,
        payloads=payloads,
        query_ready=0b0110,
        tag="envcheck-errors",
    )
    observation = await env.evaluate(stimulus)
    expected = predict(stimulus)
    checker = MissReadyGenChecker()

    # Positive control for the exact same comparison path.
    report = checker.check(observation, expected)
    assert report.compared_channels == CHANNEL_COUNT
    assert report.compared_fields == TOTAL_PAYLOAD_FIELDS
    assert report.compared_bits == TOTAL_COMPARED_BITS

    # Wrong field value: flip the highest bit of the wide store_data field.
    bad_bits = dict(expected.channel(0).req_bits)
    bad_bits["store_data"] ^= 1 << 511
    _assert_single_error(
        checker,
        observation,
        expected.replace_channel(0, req_bits=bad_bits),
        "store_data",
    )

    # Wrong valid output (e.g. request gated by ready would look like this).
    wrong_valid = expected.replace_channel(
        1, req_valid=1 - int(expected.channel(1).req_valid)
    )
    _assert_single_error(checker, observation, wrong_valid, "io_queryMQ_1_req_valid")

    # Ready not returned / gated by valid.
    wrong_ready = expected.replace_channel(
        2, in_ready=1 - int(expected.channel(2).in_ready)
    )
    _assert_single_error(checker, observation, wrong_ready, "io_in_2_ready")

    # Channel identity swap between channels 1 and 2 with unique payloads.
    swapped = list(expected.channels)
    swapped[1] = _channel_with_payload(expected, 1, 2)
    swapped[2] = _channel_with_payload(expected, 2, 1)
    swapped_expected = ExpectedVector(channels=tuple(swapped), tag="swap")
    with pytest.raises(ScoreboardMismatch):
        checker.check(observation, swapped_expected)
    with pytest.raises(AssertionError) as swap_error:
        compare_expected_observation(swapped_expected, observation)
    assert "channel 1" in str(swap_error.value)
    assert "channel 2" in str(swap_error.value)

    # Missing output field in the captured observation, and an extra field on
    # channel 0 (isSpecMiss does not exist on channel 0).
    channel0 = observation.channel(0)
    missing_bits = dict(channel0.req_bits)
    missing_bits.pop("store_data")
    missing_channel0 = ChannelObservation(
        channel=0,
        req_valid=channel0.req_valid,
        req_bits=missing_bits,
        in_ready=channel0.in_ready,
    )
    missing_obs = _snapshot_with_channels(
        observation, [missing_channel0, *observation.channels[1:]]
    )
    _assert_single_error(checker, missing_obs, expected, "store_data")

    extra_bits = dict(channel0.req_bits)
    extra_bits["isSpecMiss"] = 1
    extra_channel0 = ChannelObservation(
        channel=0,
        req_valid=channel0.req_valid,
        req_bits=extra_bits,
        in_ready=channel0.in_ready,
    )
    extra_obs = _snapshot_with_channels(
        observation, [extra_channel0, *observation.channels[1:]]
    )
    _assert_single_error(checker, extra_obs, expected, "isSpecMiss")

    # Missing whole channel in the observation snapshot.
    missing_channel_obs = _snapshot_with_channels(
        observation, observation.channels[:3]
    )
    _assert_single_error(
        checker, missing_channel_obs, expected, "missing observed channel"
    )

    # Fabricated request where expected valid is 0: flip observed req_valid on
    # channel 1 (stimulus valid=0b0101 keeps channel 1 invalid).
    channel1 = observation.channel(1)
    fabricated_channel1 = ChannelObservation(
        channel=1,
        req_valid=1 - int(channel1.req_valid),
        req_bits=dict(channel1.req_bits),
        in_ready=channel1.in_ready,
    )
    fabricated_obs = _snapshot_with_channels(
        observation,
        [observation.channel(0), fabricated_channel1, *observation.channels[2:]],
    )
    _assert_single_error(
        checker, fabricated_obs, expected, "io_queryMQ_1_req_valid"
    )

    await env.finish()


async def test_envcheck_claim_and_payload_errors(env):
    # Environment is active: every exported pin has exactly one owner.
    assert env.binding.claims.unclaimed_pins() == ()
    assert env.binding.claims.owner_of("io_in_0_valid") is env.driver
    assert env.binding.claims.role_of("io_in_0_valid") == "drive"
    assert env.binding.claims.owner_of("io_queryMQ_0_req_valid") is env.monitor
    assert env.binding.claims.role_of("io_queryMQ_0_req_valid") == "observe"

    intruder = object()
    with pytest.raises(ClaimConflictError) as conflict:
        env.binding.claims.claim(intruder, ["io_in_0_valid"], role="drive")
    assert "io_in_0_valid" in str(conflict.value)
    with pytest.raises(PortDirectionError):
        env.binding.claims.claim(
            intruder, ["io_queryMQ_0_req_valid"], role="drive"
        )
    with pytest.raises(PortBindingError):
        env.binding.claims.claim(intruder, ["io_does_not_exist"], role="drive")

    # A second input driver must fail at the ownership boundary and must not
    # disturb the active driver's claims.
    second_driver = MissReadyGenInputDriver(env.binding)
    with pytest.raises(ClaimConflictError):
        await second_driver.__aenter__()
    assert env.binding.claims.owner_of("io_in_0_valid") is env.driver
    assert env.binding.claims.unclaimed_pins() == ()

    # Missing channels/fields and channel-asymmetric fields are rejected
    # before any DUT pin is driven; nothing is silently zero-filled.
    with pytest.raises(PayloadShapeError):
        make_stimulus(valid=0b0001, payloads={0: zero_payload(0)})

    missing_field_0 = zero_payload(0)
    missing_field_0.pop("store_data")
    with pytest.raises(PayloadShapeError):
        make_stimulus(
            valid=0b0001,
            payloads=[
                missing_field_0,
                zero_payload(1),
                zero_payload(2),
                zero_payload(3),
            ],
        )

    asymmetric_channel1 = zero_payload(1)
    asymmetric_channel1["store_data"] = 1
    with pytest.raises(PayloadShapeError):
        make_stimulus(
            valid=0b0010,
            payloads=[
                zero_payload(0),
                asymmetric_channel1,
                zero_payload(2),
                zero_payload(3),
            ],
        )

    out_of_range = zero_payload(0)
    out_of_range["source"] = 1 << 4
    with pytest.raises(PayloadShapeError):
        make_stimulus(
            valid=0b0001,
            payloads=[
                out_of_range,
                zero_payload(1),
                zero_payload(2),
                zero_payload(3),
            ],
        )

    with pytest.raises(TypeError):
        predict(object())

    await env.finish()


async def test_envcheck_hold_change_and_completion(env):
    payloads = _distinguishable_payloads()
    stimulus = make_stimulus(
        valid=0b0111,
        payloads=payloads,
        query_ready=0b0011,
        tag="envcheck-hold",
    )
    first = await env.evaluate(stimulus)
    second = await env.evaluate(stimulus)
    assert first is not second
    assert first.tick == second.tick == 0
    for channel in range(CHANNEL_COUNT):
        assert first.channel(channel).req_valid == second.channel(channel).req_valid
        assert first.channel(channel).in_ready == second.channel(channel).in_ready
        assert dict(first.channel(channel).req_bits) == dict(
            second.channel(channel).req_bits
        )

    changed_payloads = [dict(payload) for payload in payloads]
    changed_payloads[2]["source"] = 0x9
    changed_payloads[2]["isSpecMiss"] = 1
    changed = await env.evaluate(
        make_stimulus(
            valid=0b1011,
            payloads=changed_payloads,
            query_ready=0b1100,
            tag="envcheck-change",
        )
    )
    assert int(changed.channel(2).req_bits["source"]) == 0x9
    assert int(changed.channel(2).req_bits["isSpecMiss"]) == 1
    assert [int(item.in_ready) for item in changed.channels] == [0, 0, 1, 1]
    assert [int(item.req_valid) for item in changed.channels] == [1, 1, 0, 1]

    local_coverage = CoverageRecorder(capture=False)
    for item in (first, second, changed):
        local_coverage.sample_verified_vector(item.as_coverage_snapshot())
    assert local_coverage.channel_group.report()["samples"] == 3 * 4
    assert local_coverage.field_group.report()["samples"] == 3 * TOTAL_PAYLOAD_FIELDS
    assert local_coverage.independence_group.report()["samples"] == 3
    comb_counts = {
        point["name"]: point["counts"]
        for point in local_coverage.independence_group.report()["points"]
    }["comb_event"]
    assert comb_counts["first"] == 1
    assert comb_counts["hold"] == 1
    assert comb_counts["immediate_change"] == 1

    # Completion control: a captured observation that was never consumed must
    # be reported by finish, and finish must not clear it silently.
    pending_stimulus = make_stimulus(
        valid=0b0000,
        payloads=[zero_payload(channel) for channel in range(CHANNEL_COUNT)],
        query_ready=0b0000,
        tag="envcheck-pending",
    )
    await env.driver.send(pending_stimulus)
    await asyncio.sleep(0)
    assert env.monitor.pending() == 1
    with pytest.raises(EnvironmentStateError) as completion:
        await env.finish()
    assert "unconsumed" in str(completion.value)
    transfer = await env.monitor.recv()
    assert [int(item.req_valid) for item in transfer.value.channels] == [0, 0, 0, 0]

    summary = await env.finish()
    assert summary.checker_failed == 0
    assert summary.checker_checked == 3
    assert summary.compared_channels == 3 * CHANNEL_COUNT
    assert summary.compared_fields == 3 * TOTAL_PAYLOAD_FIELDS


async def test_envcheck_minimal_legal_transaction_api(env):
    """Stage-9 interface check: minimal legal vectors, stages and admission."""

    # Minimal all-zero legal transaction: explicit payloads on every channel.
    null_stimulus = minimal_stimulus(valid=0, query_ready=0, tag="api-null")
    assert len(null_stimulus.channels) == CHANNEL_COUNT
    for channel in range(CHANNEL_COUNT):
        assert set(null_stimulus.channel(channel).bits) == set(CHANNEL_FIELDS[channel])
        assert all(
            value == 0 for value in null_stimulus.channel(channel).bits.values()
        )
    null_expected = predict(null_stimulus)
    null_observation = await env.evaluate(null_stimulus)
    assert null_observation.request is null_stimulus
    assert null_observation.response is null_observation.snapshot
    assert null_observation.tick == 0
    for channel in range(CHANNEL_COUNT):
        assert int(null_observation.channel(channel).req_valid) == 0
        assert int(null_observation.channel(channel).in_ready) == 0
        assert all(
            int(value) == 0
            for value in null_observation.channel(channel).req_bits.values()
        )
        assert int(null_expected.channel(channel).req_valid) == 0
        assert int(null_expected.channel(channel).in_ready) == 0
        assert all(
            int(value) == 0
            for value in null_expected.channel(channel).req_bits.values()
        )

    # Minimal active single-channel transaction on channel 0.
    active_stimulus = minimal_stimulus(
        valid=0b0001, query_ready=0b0001, tag="api-ch0"
    )
    active_observation = await env.evaluate(active_stimulus)
    assert [int(item.req_valid) for item in active_observation.channels] == [1, 0, 0, 0]
    assert [int(item.in_ready) for item in active_observation.channels] == [1, 0, 0, 0]
    assert all(
        int(value) == 0
        for item in active_observation.channels
        for value in item.req_bits.values()
    )

    # Legal-domain admission rejects bad bitmaps and incomplete payloads before
    # any pin write; nothing is silently zero-filled.
    with pytest.raises(ValueError):
        minimal_stimulus(valid=0b10000)
    with pytest.raises(ValueError):
        minimal_stimulus(query_ready=0b10000)
    with pytest.raises(PayloadShapeError):
        make_stimulus(
            valid=0b0001,
            payloads=[zero_payload(0), zero_payload(1), zero_payload(2)],
        )
    with pytest.raises(PayloadShapeError):
        make_stimulus(valid=0b0001, payloads=None)

    summary = await env.finish()
    assert summary.evaluations == 2
    assert summary.checker_checked == 2
    assert summary.checker_failed == 0
