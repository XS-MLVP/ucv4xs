"""Constrained-random functional cases on the real native MissReadyGen DUT.

Random stimulus is seeded from the same requested native seed (`toffee_ut_seed`
option, default 1) that `conftest.py` declares for the DUT, so targeted runs
and full runs with the same requested seed reproduce the same vectors and
reconcile with the signed receipts.

Every case drives only the transaction environment (`make_stimulus` +
`env.evaluate`), compares the frozen output snapshot against the independent
`model.predict` expectation and settles completion through `env.finish()`.
Random sampling is used only where it widens the input/combination space
(wide payload fields and multi-channel combinations); exhaustively enumerated
or static scenarios stay in the directed suite and are recorded as
`not-applicable` in the stage evidence.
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
    predict,
)

CH0_UNIQUE_FIELDS = (
    "pf_source",
    "word_idx",
    "full_overwrite",
    "amo_mask",
    "amo_data",
    "amo_cmp",
    "store_data",
    "store_mask",
)


def _requested_seed(pytestconfig) -> int:
    try:
        return int(pytestconfig.getoption("toffee_ut_seed"))
    except (AttributeError, TypeError, ValueError):
        return 1


def _rng(pytestconfig, salt: int) -> random.Random:
    return random.Random((_requested_seed(pytestconfig) * 1_000_003) ^ salt)


def _random_payloads(rng: random.Random):
    return [
        {
            field: rng.getrandbits(FIELD_WIDTHS[field])
            for field in CHANNEL_FIELDS[channel]
        }
        for channel in range(CHANNEL_COUNT)
    ]


def _copy_payloads(payloads):
    return [dict(payload) for payload in payloads]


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


def _assert_contract(observation):
    """Check emission/response/contract for one evaluation against model.predict."""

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


@pytest.mark.random
@pytest.mark.scenario("S-PASS-VALID-PAYLOAD")
async def test_random_pass_valid_payload(env, pytestconfig):
    """Seeded random valid bitmaps with wide random payloads pass through."""

    rng = _rng(pytestconfig, 0x1A01)
    evaluations = 0
    # First vector is the valid=0 null-suppression boundary with random payload.
    valid_bitmaps = [0x0] + [rng.randrange(1 << CHANNEL_COUNT) for _ in range(23)]
    for index, valid in enumerate(valid_bitmaps):
        payloads = _random_payloads(rng)
        ready = rng.randrange(1 << CHANNEL_COUNT)
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"rand-pass-{index}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        assert [int(item.req_valid) for item in observation.channels] == [
            (valid >> channel) & 1 for channel in range(CHANNEL_COUNT)
        ]
        assert [int(item.in_ready) for item in observation.channels] == [
            (ready >> channel) & 1 for channel in range(CHANNEL_COUNT)
        ]
        for channel in range(CHANNEL_COUNT):
            assert dict(observation.channel(channel).req_bits) == dict(payloads[channel])
        if valid == 0:
            assert all(int(item.req_valid) == 0 for item in observation.channels)
        evaluations += 1
    await _finish(env, evaluations)


@pytest.mark.random
@pytest.mark.scenario("S-PASS-NO-READY-GATING")
async def test_random_pass_no_ready_gating(env, pytestconfig):
    """Random requests under ready=0/1 backgrounds: requests are never gated."""

    rng = _rng(pytestconfig, 0x1A02)
    evaluations = 0
    for index in range(12):
        valid = 0 if index == 0 else rng.randrange(1 << CHANNEL_COUNT)
        payloads = _random_payloads(rng)
        snapshots = {}
        for ready in (0x0, 0xF):
            stimulus = make_stimulus(
                valid=valid,
                payloads=payloads,
                query_ready=ready,
                tag=f"rand-nogate-{index}-r{ready:x}",
            )
            observation = await env.evaluate(stimulus)
            _assert_contract(observation)
            evaluations += 1
            snapshots[ready] = observation
        reference = snapshots[0x0]
        for ready, observation in snapshots.items():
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
        if valid == 0:
            assert all(int(item.req_valid) == 0 for item in reference.channels)
    await _finish(env, evaluations)


@pytest.mark.random
@pytest.mark.scenario("S-INDEP-SINGLE")
async def test_random_indep_single(env, pytestconfig):
    """Random baselines with single-channel valid/payload/ready perturbations."""

    rng = _rng(pytestconfig, 0x1A03)
    evaluations = 0
    for trial in range(2):
        baseline_payloads = _random_payloads(rng)
        base_valid = rng.randrange(1 << CHANNEL_COUNT)
        base_ready = rng.randrange(1 << CHANNEL_COUNT)
        for channel in range(CHANNEL_COUNT):
            for kind in ("valid", "payload", "ready"):
                base_stimulus = make_stimulus(
                    valid=base_valid,
                    payloads=baseline_payloads,
                    query_ready=base_ready,
                    tag=f"rand-indep-single-base-t{trial}-ch{channel}-{kind}",
                )
                before = await env.evaluate(base_stimulus)
                _assert_contract(before)
                evaluations += 1

                payloads = _copy_payloads(baseline_payloads)
                valid = base_valid
                ready = base_ready
                if kind == "valid":
                    valid ^= 1 << channel
                elif kind == "ready":
                    ready ^= 1 << channel
                else:
                    while True:
                        candidate = _random_payloads(rng)[channel]
                        if candidate != baseline_payloads[channel]:
                            break
                    payloads[channel] = candidate

                perturbed = make_stimulus(
                    valid=valid,
                    payloads=payloads,
                    query_ready=ready,
                    tag=f"rand-indep-single-perturb-t{trial}-ch{channel}-{kind}",
                )
                after = await env.evaluate(perturbed)
                _assert_contract(after)
                evaluations += 1

                for other in range(CHANNEL_COUNT):
                    if other != channel:
                        assert _channel_output(after.channel(other)) == _channel_output(
                            before.channel(other)
                        )
                assert _channel_output(after.channel(channel)) != _channel_output(
                    before.channel(channel)
                )
    await _finish(env, evaluations)


@pytest.mark.random
@pytest.mark.scenario("S-INDEP-MULTI")
async def test_random_indep_multi(env, pytestconfig):
    """Seeded random concurrent multi-channel change sequences stay independent."""

    rng = _rng(pytestconfig, 0x1A04)
    payloads = _random_payloads(rng)
    valid = rng.randrange(1 << CHANNEL_COUNT)
    ready = rng.randrange(1 << CHANNEL_COUNT)
    previous_stimulus = make_stimulus(
        valid=valid, payloads=payloads, query_ready=ready, tag="rand-indep-multi-0"
    )
    previous_observation = await env.evaluate(previous_stimulus)
    _assert_contract(previous_observation)
    evaluations = 1

    fixed_masks = (0xF, 0x3, 0x1, 0xC)
    for step in range(1, 13):
        target_mask = (
            fixed_masks[step % len(fixed_masks)]
            if step % 4 == 0
            else rng.randrange(1, 1 << CHANNEL_COUNT)
        )
        changed = []
        for channel in range(CHANNEL_COUNT):
            if not (target_mask >> channel) & 1:
                continue
            kind = rng.choice(("valid", "ready", "payload"))
            if kind == "valid":
                valid ^= 1 << channel
            elif kind == "ready":
                ready ^= 1 << channel
            else:
                while True:
                    candidate = _random_payloads(rng)[channel]
                    if candidate != payloads[channel]:
                        break
                payloads[channel] = candidate
            changed.append(channel)
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"rand-indep-multi-{step}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        evaluations += 1
        changed_set = set(changed)
        assert changed_set
        for channel in range(CHANNEL_COUNT):
            if channel in changed_set:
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


@pytest.mark.random
@pytest.mark.scenario("S-INDEP-DISTINGUISH")
async def test_random_indep_distinguish(env, pytestconfig):
    """Random four-channel unique signatures distinguish swaps and sharing."""

    rng = _rng(pytestconfig, 0x1A05)
    common_fields = [
        field
        for field in CHANNEL_FIELDS[0]
        if all(field in CHANNEL_FIELDS[channel] for channel in range(CHANNEL_COUNT))
    ]
    evaluations = 0
    for trial in range(8):
        pairs = [(v, r) for v in (0, 1) for r in (0, 1)]
        rng.shuffle(pairs)
        valid = sum(pairs[channel][0] << channel for channel in range(CHANNEL_COUNT))
        ready = sum(pairs[channel][1] << channel for channel in range(CHANNEL_COUNT))
        payloads = _random_payloads(rng)
        for field in common_fields:
            width = FIELD_WIDTHS[field]
            if width < 2:
                continue
            mask = (1 << width) - 1
            used = set()
            for channel in range(CHANNEL_COUNT):
                value = payloads[channel][field] & mask
                while value in used:
                    value = (value + 1) & mask
                used.add(value)
                payloads[channel][field] = value
        for channel in range(1, CHANNEL_COUNT):
            payloads[channel]["isSpecMiss"] = rng.randrange(2)
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"rand-distinguish-{trial}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        evaluations += 1

        observed_pairs = [
            (int(observation.channel(ch).req_valid), int(observation.channel(ch).in_ready))
            for ch in range(CHANNEL_COUNT)
        ]
        assert len(set(observed_pairs)) == CHANNEL_COUNT
        for channel in range(CHANNEL_COUNT):
            assert int(observation.channel(channel).req_valid) == pairs[channel][0]
            assert int(observation.channel(channel).in_ready) == pairs[channel][1]
        for field in common_fields:
            if FIELD_WIDTHS[field] < 2:
                continue
            values = [
                int(observation.channel(ch).req_bits[field])
                for ch in range(CHANNEL_COUNT)
            ]
            assert values == [int(payloads[ch][field]) for ch in range(CHANNEL_COUNT)]
            assert len(set(values)) == CHANNEL_COUNT
        assert "isSpecMiss" not in observation.channel(0).req_bits
        for channel in range(1, CHANNEL_COUNT):
            assert int(observation.channel(channel).req_bits["isSpecMiss"]) == int(
                payloads[channel]["isSpecMiss"]
            )
        max_ch13_value = (
            1
            << max(
                FIELD_WIDTHS[field]
                for channel in range(1, CHANNEL_COUNT)
                for field in CHANNEL_FIELDS[channel]
            )
        ) - 1
        for channel in range(1, CHANNEL_COUNT):
            bits = observation.channel(channel).req_bits
            assert not (set(CH0_UNIQUE_FIELDS) & set(bits))
            observed_values = {int(value) for value in bits.values()}
            for field in CH0_UNIQUE_FIELDS:
                value = int(payloads[0][field])
                # Only values wider than every channel 1..3 field can prove
                # the unique wide channel-0 field did not leak/alias.
                if value > max_ch13_value:
                    assert value not in observed_values
    await _finish(env, evaluations)


async def _run_random_field_shapes(env, pytestconfig, channel, salt):
    rng = _rng(pytestconfig, salt)
    evaluations = 0
    wide_fields = [
        field for field in CHANNEL_FIELDS[channel] if FIELD_WIDTHS[field] >= 48
    ]
    for index in range(16):
        payloads = _random_payloads(rng)
        if index % 4 == 0:
            for field in wide_fields:
                payloads[channel][field] |= 1 << (FIELD_WIDTHS[field] - 1)
        valid = 0 if index == 1 else rng.randrange(1 << CHANNEL_COUNT)
        ready = rng.randrange(1 << CHANNEL_COUNT)
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"rand-field-ch{channel}-{index}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        assert set(observation.channel(channel).req_bits) == set(CHANNEL_FIELDS[channel])
        for field in CHANNEL_FIELDS[channel]:
            assert int(observation.channel(channel).req_bits[field]) == int(
                payloads[channel][field]
            )
        evaluations += 1
    await _finish(env, evaluations)


@pytest.mark.random
@pytest.mark.scenario("S-FIELD-CH0-SHAPES")
async def test_random_field_ch0_shapes(env, pytestconfig):
    """Seeded random whole-channel channel-0 vectors keep every field bit-faithful."""

    await _run_random_field_shapes(env, pytestconfig, 0, 0x1A10)


@pytest.mark.random
@pytest.mark.scenario("S-FIELD-CH1-SHAPES")
async def test_random_field_ch1_shapes(env, pytestconfig):
    """Seeded random whole-channel channel-1 vectors keep every field bit-faithful."""

    await _run_random_field_shapes(env, pytestconfig, 1, 0x1A11)


@pytest.mark.random
@pytest.mark.scenario("S-FIELD-CH2-SHAPES")
async def test_random_field_ch2_shapes(env, pytestconfig):
    """Seeded random whole-channel channel-2 vectors keep every field bit-faithful."""

    await _run_random_field_shapes(env, pytestconfig, 2, 0x1A12)


@pytest.mark.random
@pytest.mark.scenario("S-FIELD-CH3-SHAPES")
async def test_random_field_ch3_shapes(env, pytestconfig):
    """Seeded random whole-channel channel-3 vectors keep every field bit-faithful."""

    await _run_random_field_shapes(env, pytestconfig, 3, 0x1A13)


@pytest.mark.random
@pytest.mark.scenario("S-FIELD-ASYMMETRY")
async def test_random_field_asymmetry(env, pytestconfig):
    """Random channel-0 unique fields vs channel 1..3 fields: no zero-fill/aliasing."""

    rng = _rng(pytestconfig, 0x1A20)
    common_fields = [
        field
        for field in CHANNEL_FIELDS[0]
        if all(field in CHANNEL_FIELDS[channel] for channel in range(1, CHANNEL_COUNT))
    ]
    evaluations = 0
    for index in range(6):
        payloads = _random_payloads(rng)
        for field in CH0_UNIQUE_FIELDS:
            width = FIELD_WIDTHS[field]
            value = rng.getrandbits(width)
            if width >= 16:
                value |= 1 << (width - 1)
            else:
                value = value or 1
            payloads[0][field] = value
        for channel in range(1, CHANNEL_COUNT):
            payloads[channel]["isSpecMiss"] = rng.randrange(2)
        for field in common_fields:
            width = FIELD_WIDTHS[field]
            if width < 2:
                continue
            mask = (1 << width) - 1
            ch0_value = payloads[0][field] & mask
            for channel in range(1, CHANNEL_COUNT):
                value = payloads[channel][field] & mask
                while value == ch0_value:
                    value = (value + 1) & mask
                payloads[channel][field] = value
        valid = rng.randrange(1 << CHANNEL_COUNT)
        ready = rng.randrange(1 << CHANNEL_COUNT)
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"rand-asymmetry-{index}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        evaluations += 1

        assert set(observation.channel(0).req_bits) == set(CHANNEL_FIELDS[0])
        assert "isSpecMiss" not in observation.channel(0).req_bits
        for field in CH0_UNIQUE_FIELDS:
            assert int(observation.channel(0).req_bits[field]) == int(
                payloads[0][field]
            )
            for channel in range(1, CHANNEL_COUNT):
                assert field not in observation.channel(channel).req_bits
        for channel in range(1, CHANNEL_COUNT):
            bits = observation.channel(channel).req_bits
            assert set(bits) == set(CHANNEL_FIELDS[channel])
            assert int(bits["isSpecMiss"]) == int(payloads[channel]["isSpecMiss"])
            for field in CHANNEL_FIELDS[channel]:
                assert int(bits[field]) == int(payloads[channel][field])
            observed_values = {int(value) for value in bits.values()}
            for field in ("amo_data", "amo_cmp", "store_data", "store_mask"):
                assert int(payloads[0][field]) > (1 << 50) - 1
                assert int(payloads[0][field]) not in observed_values
    await _finish(env, evaluations)


@pytest.mark.random
@pytest.mark.scenario("S-COMB-CHANGE")
async def test_random_comb_change(env, pytestconfig):
    """Random single/multi/all-channel input changes show up at the next evaluation."""

    rng = _rng(pytestconfig, 0x1A30)
    payloads = _random_payloads(rng)
    valid = rng.randrange(1 << CHANNEL_COUNT)
    ready = rng.randrange(1 << CHANNEL_COUNT)
    previous_stimulus = make_stimulus(
        valid=valid, payloads=payloads, query_ready=ready, tag="rand-comb-0"
    )
    previous_observation = await env.evaluate(previous_stimulus)
    _assert_contract(previous_observation)
    evaluations = 1

    modes = ("single-bit", "single-channel", "multi-channel", "all-channel")
    for step in range(1, 17):
        mode = modes[step % len(modes)]
        if mode == "single-bit":
            if rng.randrange(2):
                valid ^= 1 << rng.randrange(CHANNEL_COUNT)
            else:
                ready ^= 1 << rng.randrange(CHANNEL_COUNT)
        elif mode == "single-channel":
            channel = rng.randrange(CHANNEL_COUNT)
            while True:
                candidate = _random_payloads(rng)[channel]
                if candidate != payloads[channel]:
                    break
            payloads[channel] = candidate
        elif mode == "multi-channel":
            channels = rng.sample(range(CHANNEL_COUNT), 2)
            for channel in channels:
                while True:
                    candidate = _random_payloads(rng)[channel]
                    if candidate != payloads[channel]:
                        break
                payloads[channel] = candidate
        else:
            payloads = _random_payloads(rng)
        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=ready,
            tag=f"rand-comb-{step}-{mode}",
        )
        observation = await env.evaluate(stimulus)
        _assert_contract(observation)
        evaluations += 1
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
