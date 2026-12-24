"""Constrained-random legal stimulus for FpRFReadArbiter.

The seed fixture applies the requested run seed to the native xspcomm RNG and
declares it in the signed case metadata.  Stimulus below is drawn from a Python
RNG with the same seed; expectations are still computed independently from the
offered requests and the confirmed specification rules (``#P-PASS``, ``#P-ARB``,
``#P-ACCEPT``, ``#P-UNUSED``).  Random stimulus never supplies an expected value
and never replaces the directed boundary, pipeline, reset or open-item cases.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import (
    ReadRequest,
    age_key_older,
    expected_arb_single,
    expected_arb_valid,
    expected_pass_output,
)

PASS_ROUTES = (
    ("13_0_0", "0"),
    ("13_0_1", "1"),
    ("13_0_2", "2"),
    ("14_0_0", "3"),
    ("14_0_1", "4"),
    ("14_0_2", "5"),
    ("15_0_0", "6"),
    ("15_0_1", "7"),
    ("15_0_2", "8"),
    ("16_0_0", "9"),
    ("16_0_1", "10"),
    ("16_0_2", "11"),
)

ARB_GROUPS = (
    ("arbA", "11_0_0", "17_0_0", "12"),
    ("arbB", "12_0_0", "18_0_0", "13"),
)

PASS_SOURCE = "13_0_0"
PASS_SINK = "0"
AGE_KINDS = ("flag", "value", "isformer", "chanel")


def _request(**overrides):
    """Build one legal read request (``valid=1`` unless overridden)."""
    fields = dict(
        valid=1,
        addr=0x00,
        robIdx_flag=0,
        robIdx_value=0x00,
        robIdx_isFormer=0,
        chanelIdx=0,
        issueValid=0,
    )
    fields.update(overrides)
    return ReadRequest(**fields)


def _random_request(rng):
    """Draw one legal full-payload request."""
    return _request(
        addr=rng.randrange(256),
        robIdx_flag=rng.randrange(2),
        robIdx_value=rng.randrange(256),
        robIdx_isFormer=rng.randrange(2),
        chanelIdx=rng.randrange(8),
        issueValid=rng.randrange(2),
    )


def _ensure_changed(request, previous):
    """Keep a re-driven valid request a genuinely new UID after an accept."""
    if previous is None or previous.as_fields() != request.as_fields():
        return request
    fields = request.as_fields()
    fields["addr"] = (fields["addr"] + 1) & 0xFF
    return ReadRequest.from_fields(fields)


def _fresh_payload(request, step):
    """Preserve the age keys but change ``addr`` so the UID is new."""
    fields = request.as_fields()
    fields["addr"] = (fields["addr"] + 1 + step) & 0xFF
    return ReadRequest.from_fields(fields)


def _selected(result, ch0, ch1):
    """Return the channel a dual-valid edge accepted, requiring exactly one."""
    ready0 = result.snapshot.input_ready(ch0)
    ready1 = result.snapshot.input_ready(ch1)
    assert ready0 + ready1 == 1, (
        f"dual-valid must assert exactly one ready, got ({ready0},{ready1})"
    )
    return ch0 if ready0 else ch1


def _assert_output(result, sink, request):
    """Compare the full 7-field output against an independently offered request."""
    observed = result.output_of(sink)
    assert observed is not None, f"no valid output on out_{sink}"
    assert observed.request.as_fields() == request.as_fields(), (
        f"out_{sink} payload mismatch: expected={request.as_fields()} "
        f"actual={observed.request.as_fields()}"
    )


def _random_age_pair(rng, kind):
    """Return ``(older, newer)`` with the requested age-key discriminant.

    All values are legal payload draws; the pair is only accepted when the
    independent ``age_key_older`` oracle says the two requests are
    distinguishable and the first is older.
    """
    addr_a = rng.randrange(256)
    addr_b = rng.randrange(256)
    flag = rng.randrange(2)
    value = rng.randrange(256)
    former = rng.randrange(2)
    chanel = rng.randrange(8)

    if kind == "flag":
        a = _request(
            addr=addr_a,
            robIdx_flag=0,
            robIdx_value=rng.randrange(256),
            robIdx_isFormer=rng.randrange(2),
            chanelIdx=rng.randrange(8),
            issueValid=rng.randrange(2),
        )
        b = _request(
            addr=addr_b,
            robIdx_flag=1,
            robIdx_value=rng.randrange(256),
            robIdx_isFormer=rng.randrange(2),
            chanelIdx=rng.randrange(8),
            issueValid=rng.randrange(2),
        )
    elif kind == "value":
        other = (value + 1 + rng.randrange(255)) & 0xFF
        a = _request(
            addr=addr_a,
            robIdx_flag=flag,
            robIdx_value=value,
            robIdx_isFormer=rng.randrange(2),
            chanelIdx=rng.randrange(8),
            issueValid=rng.randrange(2),
        )
        b = _request(
            addr=addr_b,
            robIdx_flag=flag,
            robIdx_value=other,
            robIdx_isFormer=rng.randrange(2),
            chanelIdx=rng.randrange(8),
            issueValid=rng.randrange(2),
        )
    elif kind == "isformer":
        a = _request(
            addr=addr_a,
            robIdx_flag=flag,
            robIdx_value=value,
            robIdx_isFormer=0,
            chanelIdx=rng.randrange(8),
            issueValid=rng.randrange(2),
        )
        b = _request(
            addr=addr_b,
            robIdx_flag=flag,
            robIdx_value=value,
            robIdx_isFormer=1,
            chanelIdx=rng.randrange(8),
            issueValid=rng.randrange(2),
        )
    elif kind == "chanel":
        other = (chanel + 1 + rng.randrange(7)) & 0x7
        a = _request(
            addr=addr_a,
            robIdx_flag=flag,
            robIdx_value=value,
            robIdx_isFormer=former,
            chanelIdx=chanel,
            issueValid=rng.randrange(2),
        )
        b = _request(
            addr=addr_b,
            robIdx_flag=flag,
            robIdx_value=value,
            robIdx_isFormer=former,
            chanelIdx=other,
            issueValid=rng.randrange(2),
        )
    else:
        raise ValueError(f"unknown age key kind {kind!r}")

    relation = age_key_older(a, b)
    assert relation is not None, "random age pair must be distinguishable"
    return (a, b) if relation else (b, a)


@pytest.mark.random
@pytest.mark.scenario("S-PASS-ROUTE")
async def test_random_pass_through_payload_stream(fp_rf_read_arbiter__env, fp_rf_read_arbiter__rng):
    """Random legal payloads and valid masks across all 12 pass-through lanes."""
    env = fp_rf_read_arbiter__env
    rng = fp_rf_read_arbiter__rng
    edges = 8
    previous = {}
    for edge in range(edges):
        offers = {}
        expected = {}
        for source, sink in PASS_ROUTES:
            valid = rng.random() < 0.7
            if valid:
                request = _ensure_changed(_random_request(rng), previous.get(source))
                offers[source] = request
                expected[sink] = request
                previous[source] = request
            else:
                offers[source] = _request(valid=0)
                previous.pop(source, None)

        if not expected:
            source, sink = PASS_ROUTES[edge % len(PASS_ROUTES)]
            request = _ensure_changed(_random_request(rng), previous.get(source))
            offers[source] = request
            expected[sink] = request
            previous[source] = request

        result = await env.cycle(offers)
        for source, sink in PASS_ROUTES:
            assert result.snapshot.input_ready(source) == 1
            if sink in expected:
                assert result.accepted_on(source) is not None
                _assert_output(result, sink, expected[sink])
            else:
                assert result.accepted_on(source) is None
                assert result.output_of(sink) is None

    await env.cycle({})
    summary = env.finish()
    assert summary["cycles"] == edges + 1
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0
    assert summary["txn_duplicate_accepts"] == 0


@pytest.mark.random
@pytest.mark.scenario(
    "S-ARB-DUAL-DISTINCT",
    "S-ACCEPT-WAIT",
    "S-AGE-FLAG",
    "S-AGE-VALUE",
    "S-AGE-ISFORMER",
    "S-AGE-CHANEL",
)
async def test_random_age_ordered_dual_pairs(fp_rf_read_arbiter__env, fp_rf_read_arbiter__rng):
    """Random distinguishable dual-valid pairs on both age-key layers.

    Each round selects one age-key discriminant (flag, value, ``isFormer`` or
    ``chanelIdx``), draws random legal payload pairs and randomizes which
    channel holds the older request.  After the two-edge warm-up the older
    request must be selected; the unselected request is held (a waited
    ``valid=1 & ready=0`` edge) and then settled exactly once.
    """
    env = fp_rf_read_arbiter__env
    rng = fp_rf_read_arbiter__rng
    rounds = len(AGE_KINDS)
    for round_index in range(rounds):
        kind = AGE_KINDS[round_index]
        await env.cycle({})
        await env.cycle({})

        payloads = {}
        cases = []
        for group, ch0, ch1, sink in ARB_GROUPS:
            older, newer = _random_age_pair(rng, kind)
            older_on_ch0 = rng.randrange(2) == 0
            older_ch = ch0 if older_on_ch0 else ch1
            newer_ch = ch1 if older_on_ch0 else ch0
            payloads[ch0] = older if older_ch == ch0 else newer
            payloads[ch1] = older if older_ch == ch1 else newer
            cases.append((group, ch0, ch1, sink, older_ch, newer_ch))

        selected_by_group = {}
        for step in range(3):
            result = await env.cycle(dict(payloads))
            for group, ch0, ch1, sink, older_ch, newer_ch in cases:
                assert expected_arb_valid(payloads[ch0], payloads[ch1]) == 1
                selected = _selected(result, ch0, ch1)
                selected_by_group[group] = selected
                if step == 0:
                    assert selected == ch0, (
                        f"{group}: first dual-valid edge must use the default first input"
                    )
                if step == 2:
                    assert selected == older_ch, (
                        f"{group}: {kind} older request must win after the age history"
                    )
                _assert_output(result, sink, payloads[selected])

            if step < 2:
                for group, ch0, ch1, _sink, _older_ch, _newer_ch in cases:
                    channel = selected_by_group[group]
                    payloads[channel] = _fresh_payload(payloads[channel], step)

        settled = await env.cycle(
            {newer_ch: payloads[newer_ch] for _g, _c0, _c1, _s, _o, newer_ch in cases}
        )
        for group, ch0, ch1, sink, older_ch, newer_ch in cases:
            assert settled.accepted_on(newer_ch) is not None, (
                f"{group}: withdrawn older request must let the newer request settle"
            )
            assert settled.accepted_on(older_ch) is None
            _assert_output(settled, sink, payloads[newer_ch])

        await env.cycle({})

    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0
    assert summary["txn_duplicate_accepts"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-UNUSED-SINGLE", "S-UNUSED-MULTI")
async def test_random_unused_channel_combinations(fp_rf_read_arbiter__env, fp_rf_read_arbiter__rng):
    """Random unused-channel subsets with idle and active output baselines."""
    env = fp_rf_read_arbiter__env
    rng = fp_rf_read_arbiter__rng
    unused = tuple(env.checker.unused_inputs)
    assert len(unused) == 35

    baseline = await env.cycle({})
    baseline_outputs = {
        channel: dict(baseline.snapshot.output_fields(channel))
        for channel in env.output_channels
    }

    for round_index in range(4):
        size = 1 if round_index % 2 == 0 else rng.randint(2, 6)
        channels = rng.sample(unused, size)
        offers = {}
        for channel in channels:
            request = _random_request(rng)
            if request.addr == 0:
                fields = request.as_fields()
                fields["addr"] = 1 + rng.randrange(255)
                request = ReadRequest.from_fields(fields)
            offers[channel] = request

        result = await env.cycle(offers)
        for channel in channels:
            assert result.snapshot.input_ready(channel) == 1
            assert result.accepted_on(channel) is not None
        for sink in env.output_channels:
            assert result.snapshot.output_fields(sink) == baseline_outputs[sink], (
                f"unused channels changed output {sink}"
            )
        await env.cycle({})

    previous = {}
    for round_index in range(4):
        pass_request = _ensure_changed(
            _random_request(rng), previous.get(PASS_SOURCE)
        )
        arb_a = _ensure_changed(
            _random_request(rng), previous.get(ARB_GROUPS[0][1])
        )
        arb_b = _ensure_changed(
            _random_request(rng), previous.get(ARB_GROUPS[1][1])
        )
        previous[PASS_SOURCE] = pass_request
        previous[ARB_GROUPS[0][1]] = arb_a
        previous[ARB_GROUPS[1][1]] = arb_b
        offers = {
            PASS_SOURCE: pass_request,
            ARB_GROUPS[0][1]: arb_a,
            ARB_GROUPS[1][1]: arb_b,
        }
        unused_channels = rng.sample(unused, rng.randint(1, 5))
        for channel in unused_channels:
            offers[channel] = _random_request(rng)

        result = await env.cycle(offers)
        assert result.snapshot.input_ready(PASS_SOURCE) == 1
        _assert_output(result, PASS_SINK, pass_request)
        _assert_output(result, ARB_GROUPS[0][3], arb_a)
        _assert_output(result, ARB_GROUPS[1][3], arb_b)
        for _group, ch0, ch1, _sink in ARB_GROUPS:
            assert expected_arb_single(
                offers[ch0], _request(valid=0)
            ) == offers[ch0]
            assert result.snapshot.input_ready(ch0) == 1
            assert result.snapshot.input_ready(ch1) == 1
        for channel in unused_channels:
            assert result.snapshot.input_ready(channel) == 1
            assert result.accepted_on(channel) is not None
        for sink in env.output_channels:
            if sink in (PASS_SINK, ARB_GROUPS[0][3], ARB_GROUPS[1][3]):
                continue
            assert result.snapshot.output_fields(sink)["valid"] == 0, (
                f"unexpected valid output on out_{sink}"
            )

    await env.cycle({})
    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0
    assert summary["txn_duplicate_accepts"] == 0
