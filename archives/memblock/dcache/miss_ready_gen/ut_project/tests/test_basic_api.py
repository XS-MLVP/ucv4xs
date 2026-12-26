"""Basic transaction API functional cases on the real native MissReadyGen DUT.

Every case drives the DUT only through the transaction environment
(`MissReadyGenEnv.apply` / `evaluate`), which performs one `CombStable`
evaluation per emitted four-channel stimulus vector and captures the frozen
output snapshot at the same evaluation point.  There is no clock, reset or
handshake acceptance in this combinational DUT, so no test fabricates clock
edges, holds or retry obligations.

Each case is tagged with an existing scenario ID from
`ut_project/docs/spec/verification/MissReadyGen.md`, compares the real output
snapshot against the independent `model.predict` expectation (wired through
the environment checker) and settles completion through `env.finish()`.
"""

from __future__ import annotations

import random

import pytest

from checker import TOTAL_COMPARED_BITS, TOTAL_PAYLOAD_FIELDS
from env import (
    CHANNEL_COUNT,
    CHANNEL_FIELDS,
    FIELD_WIDTHS,
    make_stimulus,
    minimal_stimulus,
    predict,
    zero_payload,
)


def _zero_payloads():
    return [zero_payload(channel) for channel in range(CHANNEL_COUNT)]


def _copy_payloads(payloads):
    return [dict(payload) for payload in payloads]


def _make_unique_payloads(salt: int = 0):
    """Deterministic distinguishable payloads across the four channels.

    Common fields get pairwise distinct values wherever the field width allows
    more than two values; channel-asymmetric fields are generated only for the
    channel whose schema owns them (never zero-filled onto other channels).
    """

    payloads = [dict() for _ in range(CHANNEL_COUNT)]
    for channel in range(CHANNEL_COUNT):
        for index, field in enumerate(CHANNEL_FIELDS[channel]):
            width = FIELD_WIDTHS[field]
            mask = (1 << width) - 1
            value = (
                (channel + 1) * 0x9E3779B97F4A7C15
                + (index + 1) * 0xBF58476D1CE4E5B9
                + salt
            ) & mask
            payloads[channel][field] = value

    for field in CHANNEL_FIELDS[0]:
        if not all(field in payloads[channel] for channel in range(CHANNEL_COUNT)):
            continue
        width = FIELD_WIDTHS[field]
        mask = (1 << width) - 1
        used = set()
        for channel in range(CHANNEL_COUNT):
            value = payloads[channel][field]
            if width >= 2:
                while value in used:
                    value = (value + 1) & mask
                used.add(value)
                payloads[channel][field] = value
            else:
                payloads[channel][field] = channel & 1
    return payloads


def _assert_contract(observation):
    """Check emission/response/first-response contract for one evaluation."""

    assert observation.request is observation.stimulus
    assert observation.response is observation.snapshot
    assert observation.tick == 0
    assert observation.delta == observation.snapshot.delta
    assert [item.channel for item in observation.channels] == [0, 1, 2, 3]
    expected = predict(observation.stimulus)
    for channel in range(CHANNEL_COUNT):
        obs = observation.channel(channel)
        exp = expected.channel(channel)
        request = observation.stimulus.channel(channel)
        assert int(obs.req_valid) == int(exp.req_valid) == int(request.valid)
        assert int(obs.in_ready) == int(exp.in_ready) == observation.stimulus.ready_for(channel)
        assert set(obs.req_bits) == set(CHANNEL_FIELDS[channel])
        assert dict(obs.req_bits) == dict(exp.req_bits) == dict(request.bits)


def _channel_output(obs_channel):
    return (
        int(obs_channel.req_valid),
        int(obs_channel.in_ready),
        dict(obs_channel.req_bits),
    )


def _changed_channels(previous_stimulus, current_stimulus):
    changed = set()
    for channel in range(CHANNEL_COUNT):
        prev = previous_stimulus.channel(channel)
        cur = current_stimulus.channel(channel)
        if int(prev.valid) != int(cur.valid):
            changed.add(channel)
        elif previous_stimulus.ready_for(channel) != current_stimulus.ready_for(channel):
            changed.add(channel)
        elif dict(prev.bits) != dict(cur.bits):
            changed.add(channel)
    return changed


async def _finish(env, evaluations):
    summary = await env.finish()
    assert summary.evaluations == evaluations
    assert summary.checker_checked == evaluations
    assert summary.checker_passed == evaluations
    assert summary.checker_failed == 0
    assert summary.compared_channels == evaluations * CHANNEL_COUNT
    assert summary.compared_fields == evaluations * TOTAL_PAYLOAD_FIELDS
    assert summary.compared_bits == evaluations * TOTAL_COMPARED_BITS
    return summary


@pytest.mark.api
@pytest.mark.scenario("S-PASS-VALID-PAYLOAD")
async def test_api_pass_valid_payload(env):
    """Valid/payload pass-through across all valid bitmaps and null suppression."""

    evaluations = 0
    ready_patterns = [0x0, 0xF, 0x1, 0x2, 0x4, 0x8, 0x5, 0xA]

    # Minimal legal transactions: all-zero null vector and single active channel.
    for valid, ready in ((0x0, 0x0), (0x1, 0x1)):
        stimulus = minimal_stimulus(
            valid=valid, query_ready=ready, tag=f"api-minimal-{valid:x}-{ready:x}"
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        evaluations += 1

    # All 16 valid bitmaps with distinguishable nonzero payloads.
    for valid in range(16):
        payloads = _make_unique_payloads(salt=0x100 + valid)
        ready = ready_patterns[valid % len(ready_patterns)]
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"api-pass-{valid:04b}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        assert [
            int(item.req_valid) for item in observation.channels
        ] == [(valid >> channel) & 1 for channel in range(CHANNEL_COUNT)]
        assert [
            int(item.in_ready) for item in observation.channels
        ] == [(ready >> channel) & 1 for channel in range(CHANNEL_COUNT)]
        for channel in range(CHANNEL_COUNT):
            assert dict(observation.channel(channel).req_bits) == dict(payloads[channel])
        if valid == 0:
            # valid=0 must not fabricate requests even with nonzero payloads.
            assert all(int(item.req_valid) == 0 for item in observation.channels)
        evaluations += 1

    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-PASS-NO-READY-GATING")
async def test_api_pass_no_ready_gating(env):
    """Ready=0 backpressure must not gate requests or alter payloads."""

    valid_patterns = [0x0, 0xF, 0x1, 0x2, 0x4, 0x8, 0x5, 0xA]
    ready_patterns = [0x0, 0xF, 0x1, 0x2, 0x4, 0x8, 0x5, 0xA]
    payloads = _make_unique_payloads(salt=0x200)
    evaluations = 0
    snapshots_by_ready = {}

    for valid in valid_patterns:
        for ready in ready_patterns:
            stimulus = make_stimulus(
                valid=valid,
                payloads=payloads,
                query_ready=ready,
                tag=f"api-nogate-v{valid:x}-r{ready:x}",
            )
            observation = await env.evaluate(stimulus)
            _assert_contract(observation)
            assert [
                int(item.req_valid) for item in observation.channels
            ] == [(valid >> channel) & 1 for channel in range(CHANNEL_COUNT)]
            assert [
                int(item.in_ready) for item in observation.channels
            ] == [(ready >> channel) & 1 for channel in range(CHANNEL_COUNT)]
            for channel in range(CHANNEL_COUNT):
                assert dict(observation.channel(channel).req_bits) == dict(payloads[channel])
            if valid == 0xF:
                snapshots_by_ready[ready] = observation
            evaluations += 1

    # Same request under every ready background must give identical req_valid
    # and payload snapshots; only in_ready follows the ready bitmap.
    reference = snapshots_by_ready[0x0]
    for ready, observation in snapshots_by_ready.items():
        for channel in range(CHANNEL_COUNT):
            assert int(observation.channel(channel).req_valid) == int(
                reference.channel(channel).req_valid
            )
            assert dict(observation.channel(channel).req_bits) == dict(
                reference.channel(channel).req_bits
            )
            assert int(observation.channel(channel).in_ready) == (
                (ready >> channel) & 1
            )
    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-READY-BITMAP")
async def test_api_ready_bitmap(env):
    """Exhaustive 16x16 ready x valid bitmap cross for io_in_i_ready."""

    payloads = _make_unique_payloads(salt=0x300)
    evaluations = 0
    for valid in range(16):
        for ready in range(16):
            stimulus = make_stimulus(
                valid=valid,
                payloads=payloads,
                query_ready=ready,
                tag=f"api-ready-v{valid:04b}-r{ready:04b}",
            )
            observation = await env.evaluate(stimulus)
            _assert_contract(observation)
            assert [
                int(item.in_ready) for item in observation.channels
            ] == [(ready >> channel) & 1 for channel in range(CHANNEL_COUNT)]
            assert [
                int(item.req_valid) for item in observation.channels
            ] == [(valid >> channel) & 1 for channel in range(CHANNEL_COUNT)]
            evaluations += 1

    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-INDEP-SINGLE")
async def test_api_indep_single(env):
    """Single-channel valid/payload/ready perturbations leave others unchanged."""

    baseline_payloads = _make_unique_payloads(salt=0x400)
    base_valid = 0b1010
    base_ready = 0b0110
    evaluations = 0

    for channel in range(CHANNEL_COUNT):
        for kind in ("valid", "payload", "ready"):
            base_stimulus = make_stimulus(
                valid=base_valid,
                payloads=baseline_payloads,
                query_ready=base_ready,
                tag=f"api-indep-base-ch{channel}-{kind}",
            )
            before = await env.evaluate(base_stimulus)
            _assert_contract(before)
            evaluations += 1

            perturbed_payloads = _copy_payloads(baseline_payloads)
            valid = base_valid
            ready = base_ready
            if kind == "valid":
                valid ^= 1 << channel
            elif kind == "payload":
                for field in CHANNEL_FIELDS[channel]:
                    width = FIELD_WIDTHS[field]
                    mask = (1 << width) - 1
                    perturbed_payloads[channel][field] = (
                        perturbed_payloads[channel][field] + 1
                    ) & mask
            else:
                ready ^= 1 << channel

            perturbed_stimulus = make_stimulus(
                valid=valid,
                payloads=perturbed_payloads,
                query_ready=ready,
                tag=f"api-indep-perturb-ch{channel}-{kind}",
            )
            after = await env.evaluate(perturbed_stimulus)
            _assert_contract(after)
            evaluations += 1

            for other in range(CHANNEL_COUNT):
                if other == channel:
                    continue
                assert _channel_output(after.channel(other)) == _channel_output(
                    before.channel(other)
                )

            if kind == "valid":
                assert int(after.channel(channel).req_valid) != int(
                    before.channel(channel).req_valid
                )
                assert dict(after.channel(channel).req_bits) == dict(
                    before.channel(channel).req_bits
                )
                assert int(after.channel(channel).in_ready) == int(
                    before.channel(channel).in_ready
                )
            elif kind == "payload":
                assert dict(after.channel(channel).req_bits) == dict(
                    perturbed_payloads[channel]
                )
                assert dict(after.channel(channel).req_bits) != dict(
                    before.channel(channel).req_bits
                )
                assert int(after.channel(channel).req_valid) == int(
                    before.channel(channel).req_valid
                )
                assert int(after.channel(channel).in_ready) == int(
                    before.channel(channel).in_ready
                )
            else:
                assert int(after.channel(channel).in_ready) != int(
                    before.channel(channel).in_ready
                )
                assert int(after.channel(channel).req_valid) == int(
                    before.channel(channel).req_valid
                )
                assert dict(after.channel(channel).req_bits) == dict(
                    before.channel(channel).req_bits
                )

    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-INDEP-MULTI")
async def test_api_indep_multi(env):
    """Concurrent multi-channel changes keep per-channel expectations independent."""

    p0 = _make_unique_payloads(salt=0x500)
    p1 = _make_unique_payloads(salt=0x501)
    p2 = _make_unique_payloads(salt=0x502)
    p3 = _make_unique_payloads(salt=0x503)
    p4 = _make_unique_payloads(salt=0x504)
    p5 = _make_unique_payloads(salt=0x505)

    # Build a sequence with all-channel, paired, complementary and partial
    # changes.  For each step, only the changed channels may change outputs.
    steps = [
        (0b0000, 0b0000, p0),
        (0b1111, 0b1111, p1),
        (0b0011, 0b1111, p1),
        (0b1111, 0b0011, p2),
        (0b0101, 0b1010, p3),
        (0b0101, 0b1010, p4),
        (0b1010, 0b0101, p5),
    ]
    # Pair change: only channels 0 and 1 differ from step 3 onward.
    pair_payloads = _copy_payloads(p2)
    pair_payloads[0] = dict(p3[0])
    pair_payloads[1] = dict(p3[1])
    steps.append((0b1111, 0b0011, pair_payloads))

    # Ensure the "single channel only" step really changes one channel.
    single_payloads = _copy_payloads(p4)
    single_payloads[1] = dict(p5[1])
    steps.append((0b0101, 0b1010, single_payloads))

    evaluations = 0
    previous_stimulus = None
    previous_observation = None
    for index, (valid, ready, payloads) in enumerate(steps):
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"api-indep-multi-{index}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        evaluations += 1
        if previous_stimulus is not None:
            changed = _changed_channels(previous_stimulus, stimulus)
            assert changed, "step must change at least one channel"
            for channel in range(CHANNEL_COUNT):
                if channel in changed:
                    assert _channel_output(observation.channel(channel)) != _channel_output(
                        previous_observation.channel(channel)
                    )
                else:
                    assert _channel_output(observation.channel(channel)) == _channel_output(
                        previous_observation.channel(channel)
                    )
        previous_stimulus = stimulus
        previous_observation = observation

    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-INDEP-DISTINGUISH")
async def test_api_indep_distinguish(env):
    """Four unique channel signatures distinguish identity swaps and sharing."""

    payloads = _make_unique_payloads(salt=0x600)
    payloads[1]["isSpecMiss"] = 0
    payloads[2]["isSpecMiss"] = 1
    payloads[3]["isSpecMiss"] = 0

    valid = 0b0101
    ready = 0b0011
    # Per-channel (valid, ready) pairs are all different.
    pairs = [
        ((valid >> channel) & 1, (ready >> channel) & 1)
        for channel in range(CHANNEL_COUNT)
    ]
    assert len(set(pairs)) == CHANNEL_COUNT

    # Common wide fields are pairwise distinct across channels.
    common_fields = [
        field
        for field in CHANNEL_FIELDS[0]
        if all(field in payloads[channel] for channel in range(CHANNEL_COUNT))
    ]
    for field in common_fields:
        if FIELD_WIDTHS[field] >= 2:
            values = [payloads[channel][field] for channel in range(CHANNEL_COUNT)]
            assert len(set(values)) == CHANNEL_COUNT

    stimulus = make_stimulus(
        valid=valid, payloads=payloads, query_ready=ready, tag="api-distinguish"
    )
    observation = await env.evaluate(stimulus)
    _assert_contract(observation)

    ch0_unique = (
        "pf_source",
        "word_idx",
        "full_overwrite",
        "amo_data",
        "amo_mask",
        "amo_cmp",
        "store_data",
        "store_mask",
    )
    for field in ch0_unique:
        assert field in observation.channel(0).req_bits
        assert int(observation.channel(0).req_bits[field]) == int(payloads[0][field])
    for channel in range(1, CHANNEL_COUNT):
        assert set(observation.channel(channel).req_bits) == set(
            CHANNEL_FIELDS[channel]
        )
        assert "isSpecMiss" in observation.channel(channel).req_bits
        assert int(observation.channel(channel).req_bits["isSpecMiss"]) == int(
            payloads[channel]["isSpecMiss"]
        )
        for field in ch0_unique:
            assert field not in observation.channel(channel).req_bits

    for field in common_fields:
        if FIELD_WIDTHS[field] < 2:
            continue
        for channel in range(CHANNEL_COUNT):
            value = int(observation.channel(channel).req_bits[field])
            assert value == int(payloads[channel][field])
            for other in range(CHANNEL_COUNT):
                if other != channel:
                    assert value != int(payloads[other][field])

    await _finish(env, 1)


async def _run_field_shapes(env, channel):
    rng = random.Random(0xC0FFEE + channel)
    background_valid = [0x0, 0xF, 0x1, 0xE, 0x5, 0xA, 0x2, 0x4]
    background_ready = [0x0, 0xF, 0x8, 0x7, 0x3, 0xC, 0x6, 0x9]
    evaluations = 0

    async def evaluate_payloads(payloads, tag):
        nonlocal evaluations
        index = evaluations
        stimulus = make_stimulus(
            valid=background_valid[index % len(background_valid)],
            payloads=payloads,
            query_ready=background_ready[index % len(background_ready)],
            tag=tag,
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        for field in CHANNEL_FIELDS[channel]:
            assert int(observation.channel(channel).req_bits[field]) == int(
                payloads[channel][field]
            )
        evaluations += 1
        return observation

    # All-zero payload (shape zero) and all-ones payload (shape all_ones).
    await evaluate_payloads(_zero_payloads(), f"api-ch{channel}-zero")
    ones = _zero_payloads()
    for field in CHANNEL_FIELDS[channel]:
        ones[channel][field] = (1 << FIELD_WIDTHS[field]) - 1
    await evaluate_payloads(ones, f"api-ch{channel}-ones")

    # Deterministic random mixed whole-channel vector.
    random_payloads = _zero_payloads()
    for field in CHANNEL_FIELDS[channel]:
        random_payloads[channel][field] = rng.getrandbits(FIELD_WIDTHS[field])
    await evaluate_payloads(random_payloads, f"api-ch{channel}-random")

    # Per-field zero, ones, every walking bit (including the top bit) and a
    # deterministic random value, deduplicated per field.
    for field in CHANNEL_FIELDS[channel]:
        width = FIELD_WIDTHS[field]
        mask = (1 << width) - 1
        candidates = [0, mask]
        candidates.extend(1 << bit for bit in range(width))
        candidates.append(rng.getrandbits(width))
        candidates.append(
            (rng.getrandbits(width) | 1) if width > 1 else rng.getrandbits(1)
        )
        seen = set()
        for value_index, value in enumerate(candidates):
            if value in seen:
                continue
            seen.add(value)
            payloads = _zero_payloads()
            payloads[channel][field] = value
            await evaluate_payloads(
                payloads, f"api-ch{channel}-{field}-{value_index}"
            )

    return evaluations


@pytest.mark.api
@pytest.mark.scenario("S-FIELD-CH0-SHAPES")
async def test_api_field_ch0_shapes(env):
    """Channel 0 all 19 exported fields: zero/ones/walking/random bit fidelity."""

    evaluations = await _run_field_shapes(env, 0)
    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-FIELD-CH1-SHAPES")
async def test_api_field_ch1_shapes(env):
    """Channel 1 all 12 exported fields (including isSpecMiss) bit fidelity."""

    evaluations = await _run_field_shapes(env, 1)
    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-FIELD-CH2-SHAPES")
async def test_api_field_ch2_shapes(env):
    """Channel 2 all 12 exported fields (including isSpecMiss) bit fidelity."""

    evaluations = await _run_field_shapes(env, 2)
    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-FIELD-CH3-SHAPES")
async def test_api_field_ch3_shapes(env):
    """Channel 3 all 12 exported fields (including isSpecMiss) bit fidelity."""

    evaluations = await _run_field_shapes(env, 3)
    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-FIELD-ASYMMETRY")
async def test_api_field_asymmetry(env):
    """Channel-0 unique fields vs channel 1..3 fields: no zero-fill or aliasing."""

    payloads = _make_unique_payloads(salt=0x700)
    ch0_unique_values = {
        "pf_source": 0b101,
        "word_idx": 0b110,
        "full_overwrite": 1,
        "amo_data": (1 << 127) | 0x123456789ABCDEF0,
        "amo_mask": 0xA5A5,
        "amo_cmp": (1 << 127) | 0x0F0F0F0F,
        "store_data": (1 << 511) | (1 << 300) | 0xDEADBEEF,
        "store_mask": (1 << 63) | 0x123456789ABCDEF0,
    }
    payloads[0].update(ch0_unique_values)
    payloads[1]["isSpecMiss"] = 0
    payloads[2]["isSpecMiss"] = 1
    payloads[3]["isSpecMiss"] = 1

    stimulus = make_stimulus(
        valid=0b1111, payloads=payloads, query_ready=0b0101, tag="api-asymmetry"
    )
    observation = await env.evaluate(stimulus)
    _assert_contract(observation)

    assert set(observation.channel(0).req_bits) == set(CHANNEL_FIELDS[0])
    assert "isSpecMiss" not in observation.channel(0).req_bits
    for field, value in ch0_unique_values.items():
        assert value != 0
        assert int(observation.channel(0).req_bits[field]) == value

    ch0_unique_fields = set(ch0_unique_values)
    for channel in range(1, CHANNEL_COUNT):
        obs_bits = observation.channel(channel).req_bits
        assert set(obs_bits) == set(CHANNEL_FIELDS[channel])
        assert not (ch0_unique_fields & set(obs_bits))
        assert int(obs_bits["isSpecMiss"]) == int(payloads[channel]["isSpecMiss"])
        assert any(int(value) != 0 for value in obs_bits.values())
        for field in CHANNEL_FIELDS[channel]:
            assert int(obs_bits[field]) == int(payloads[channel][field])
        # Wide channel-0 unique values must not leak into channel 1..3 outputs.
        ch13_values = {int(value) for value in obs_bits.values()}
        for field in ("amo_data", "amo_cmp", "store_data", "store_mask", "amo_mask"):
            assert int(ch0_unique_values[field]) not in ch13_values

    await _finish(env, 1)


@pytest.mark.api
@pytest.mark.scenario("S-COMB-HOLD")
async def test_api_comb_hold(env):
    """Holding a fixed input vector gives identical snapshots on repeated evaluations."""

    payloads = _make_unique_payloads(salt=0x800)
    vectors = [
        make_stimulus(
            valid=0b1010,
            payloads=payloads,
            query_ready=0b0110,
            tag="api-hold-mixed",
        ),
        make_stimulus(
            valid=0b0000,
            payloads=payloads,
            query_ready=0b1010,
            tag="api-hold-null-valid",
        ),
    ]
    evaluations = 0
    for stimulus in vectors:
        first = None
        for repeat in range(5):
            observation = await env.evaluate(stimulus)
            _assert_contract(observation)
            evaluations += 1
            assert env.evaluations == evaluations
            assert observation.tick == 0
            if first is None:
                first = observation
            else:
                for channel in range(CHANNEL_COUNT):
                    assert _channel_output(observation.channel(channel)) == _channel_output(
                        first.channel(channel)
                    )
        assert [int(item.req_valid) for item in first.channels] == [
            (stimulus.valid_bitmap() >> channel) & 1 for channel in range(CHANNEL_COUNT)
        ]

    await _finish(env, evaluations)


@pytest.mark.api
@pytest.mark.scenario("S-COMB-CHANGE")
async def test_api_comb_change(env):
    """Changing inputs is reflected immediately at the next evaluation point."""

    p0 = _make_unique_payloads(salt=0x900)
    p1 = _make_unique_payloads(salt=0x901)
    p2 = _make_unique_payloads(salt=0x902)
    p3 = _make_unique_payloads(salt=0x903)
    p4 = _make_unique_payloads(salt=0x904)

    steps = [
        (0b0000, 0b0000, p0),
        (0b0000, 0b0000, p1),  # payload change only
        (0b1111, 0b0000, p1),  # valid change
        (0b1111, 0b1111, p1),  # ready change
        (0b0101, 0b1010, p2),  # valid/ready/payload change
        (0b1010, 0b0101, p3),  # complementary change
        (0b0000, 0b0000, p4),  # deassert all
    ]

    evaluations = 0
    previous_stimulus = None
    previous_observation = None
    for index, (valid, ready, payloads) in enumerate(steps):
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"api-comb-change-{index}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        evaluations += 1
        assert observation.tick == 0
        if previous_stimulus is not None:
            changed = _changed_channels(previous_stimulus, stimulus)
            assert changed
            for channel in range(CHANNEL_COUNT):
                if channel in changed:
                    assert _channel_output(observation.channel(channel)) != _channel_output(
                        previous_observation.channel(channel)
                    )
                else:
                    assert _channel_output(observation.channel(channel)) == _channel_output(
                        previous_observation.channel(channel)
                    )
        previous_stimulus = stimulus
        previous_observation = observation

    await _finish(env, evaluations)
