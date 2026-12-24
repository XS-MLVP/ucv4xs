"""Coverage-closing legal stimulus for FpRFReadArbiter functional groups.

The earlier scenario and API cases prove the arbitration ordering, reset and
unused-channel obligations but leave several *input-domain* coverage bins
unobserved (per-lane pass-through payload boundaries, the four age-key
observation grids, the reset active/release phases and the simultaneous unused
toggle).  These nodes add legal, independently compared stimulus for exactly
those bins.

Every edge still runs the shared environment checker (pass-through equality,
constant pass/unused ready, arbitration ``valid``=OR and exactly-one
acceptance).  The explicit assertions compare the same-edge output against an
expectation computed only from the offered requests and the confirmed spec
rules (``expected_pass_output`` for pass-through, the single-valid selection
for each age-key grid edge, and the reset default-first priority), never from
DUT internals or the actual output.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import ReadRequest, expected_pass_output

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

# Representative values for the age-key bins defined in coverage.py.
VALUE_REPS = (0x00, 0x01, 0x80, 0xFF)  # zero / low / high / max
FLAG_REPS = (0, 1)
FORMER_REPS = (0, 1)
CHANEL_REPS = (0, 3, 7)  # c0 / cMid / c7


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


@pytest.mark.api
@pytest.mark.scenario("S-PASS-BOUNDARY", "S-PASS-ROUTE")
async def test_pass_payload_boundary_all_lanes(fp_rf_read_arbiter__env):
    """Every pass-through lane carries the zero, max and interior payloads.

    Three edges drive all 12 lanes with the same boundary payload: the all-zero
    sample, the all-max sample and an interior sample.  Each lane therefore
    observes ``addr``/``robIdx_value`` zero+max+mid, both ``robIdx_flag`` and
    ``robIdx_isFormer`` levels, ``chanelIdx`` 0/7/mid and both ``issueValid``
    levels.  The expected output is the same-cycle input payload per P-PASS.
    """
    env = fp_rf_read_arbiter__env
    edge_payloads = (
        dict(
            addr=0x00,
            robIdx_flag=0,
            robIdx_value=0x00,
            robIdx_isFormer=0,
            chanelIdx=0,
            issueValid=0,
        ),
        dict(
            addr=0xFF,
            robIdx_flag=1,
            robIdx_value=0xFF,
            robIdx_isFormer=1,
            chanelIdx=7,
            issueValid=1,
        ),
        dict(
            addr=0x40,
            robIdx_flag=0,
            robIdx_value=0x40,
            robIdx_isFormer=0,
            chanelIdx=3,
            issueValid=0,
        ),
    )

    cycles = 0
    for payload in edge_payloads:
        offers = {}
        requests = {}
        for source, sink in PASS_ROUTES:
            request = _request(**payload)
            offers[source] = request
            requests[sink] = request
        result = await env.cycle(offers)
        cycles += 1
        for source, sink in PASS_ROUTES:
            assert result.snapshot.input_ready(source) == 1
            assert result.accepted_on(source) is not None
            observed = result.output_of(sink)
            assert observed is not None, f"no valid output on out_{sink}"
            assert observed.request.as_fields() == expected_pass_output(
                requests[sink]
            ), f"out_{sink} boundary payload mismatch"

    summary = env.finish()
    assert summary["cycles"] == cycles
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


async def _observe_age_pair(env, ch0, ch1, sink, ch0_fields, ch1_fields, cycles):
    """Drive ch0 valid / ch1 idle with both payloads set; compare the output.

    The idle second channel keeps its chosen payload (a legal don't-care value)
    so the age-key pins on both inputs are observed without ever forming a
    dual-valid pair; the single-valid output must equal the first input request.
    """
    req0 = _request(valid=1, **ch0_fields)
    req1 = _request(valid=0, **ch1_fields)
    result = await env.cycle({ch0: req0, ch1: req1})
    cycles[0] += 1
    assert result.snapshot.input_ready(ch0) == 1
    assert result.snapshot.input_ready(ch1) == 1
    assert result.accepted_on(ch0) is not None
    assert result.accepted_on(ch1) is None
    observed = result.output_of(sink)
    assert observed is not None, f"no valid output on out_{sink}"
    assert observed.request.as_fields() == expected_pass_output(req0)


@pytest.mark.api
@pytest.mark.scenario(
    "S-AGE-FLAG", "S-AGE-VALUE", "S-AGE-ISFORMER", "S-AGE-CHANEL"
)
async def test_age_key_input_domain_grid(fp_rf_read_arbiter__env):
    """Exercise every age-key input bin and relation for both arbitration groups.

    This is coverage-domain stimulus, not a replacement for the age-ordering
    proofs in ``test_scenarios.py``: each edge holds only the first input valid,
    so the only DUT promise used here is the single-valid direct selection.
    Sweeping the value, flag, ``isFormer`` and ``chanelIdx`` grids with both
    input payloads set observes every bin and every cross of the age-key
    observation group on the real pins.
    """
    env = fp_rf_read_arbiter__env
    cycles = [0]
    for _group, ch0, ch1, sink in ARB_GROUPS:
        # robIdx_value magnitude grid: 4 x 4 bins.
        for value0 in VALUE_REPS:
            for value1 in VALUE_REPS:
                await _observe_age_pair(
                    env,
                    ch0,
                    ch1,
                    sink,
                    dict(addr=0x10, robIdx_value=value0),
                    dict(addr=0x20, robIdx_value=value1),
                    cycles,
                )
        # robIdx_flag relation grid: 2 x 2 bins.
        for flag0 in FLAG_REPS:
            for flag1 in FLAG_REPS:
                await _observe_age_pair(
                    env,
                    ch0,
                    ch1,
                    sink,
                    dict(addr=0x30, robIdx_flag=flag0, robIdx_value=0x22),
                    dict(addr=0x40, robIdx_flag=flag1, robIdx_value=0x55),
                    cycles,
                )
        # robIdx_isFormer relation grid: 2 x 2 bins.
        for former0 in FORMER_REPS:
            for former1 in FORMER_REPS:
                await _observe_age_pair(
                    env,
                    ch0,
                    ch1,
                    sink,
                    dict(
                        addr=0x50,
                        robIdx_value=0x33,
                        robIdx_isFormer=former0,
                    ),
                    dict(
                        addr=0x60,
                        robIdx_value=0x66,
                        robIdx_isFormer=former1,
                    ),
                    cycles,
                )
        # chanelIdx relation grid: 3 x 3 bins.
        for chanel0 in CHANEL_REPS:
            for chanel1 in CHANEL_REPS:
                await _observe_age_pair(
                    env,
                    ch0,
                    ch1,
                    sink,
                    dict(addr=0x70, robIdx_value=0x44, chanelIdx=chanel0),
                    dict(addr=0x80, robIdx_value=0x77, chanelIdx=chanel1),
                    cycles,
                )

    await env.cycle({})
    summary = env.finish()
    assert summary["cycles"] == cycles[0] + 1
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


ADDR_REPS = (0x00, 0x40, 0xFF)


@pytest.mark.api
async def test_arb_address_domain_observations(fp_rf_read_arbiter__env):
    """Sweep both arbitration inputs' ``addr`` bins on legal single requests.

    The first input stays valid with an interior address while both inputs'
    ``addr`` cover 0x00 / interior / 0xFF in all 3x3 combinations.  This
    observes the output and input address points of the tie/stable observation
    domains and the both-channel payload-pair cross; each edge's expectation is
    still the single-valid direct selection, never a DUT-internal value.
    """
    env = fp_rf_read_arbiter__env
    cycles = [0]
    for _group, ch0, ch1, sink in ARB_GROUPS:
        for addr0 in ADDR_REPS:
            for addr1 in ADDR_REPS:
                await _observe_age_pair(
                    env,
                    ch0,
                    ch1,
                    sink,
                    dict(addr=addr0),
                    dict(addr=addr1),
                    cycles,
                )
    await env.cycle({})
    summary = env.finish()
    assert summary["cycles"] == cycles[0] + 1
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ACTIVE", "S-RESET-ROB")
async def test_reset_active_idle_and_pass_phases(fp_rf_read_arbiter__env):
    """Observe reset-active and release phases with idle and pass-through drive.

    With reset active and all inputs idle the pass-through and both arbitration
    outputs are 0 while every entry ready is 1 (``#P-RESET`` / ``#P-ACCEPT``).
    A pass-through request stays equal to its input while reset is active
    (``#P-PASS``).  After release the idle and valid pass-through phases are
    sampled again.  These edges fill the reset level x output/ready coverage
    bins without asserting any request cancellation or replay.
    """
    # Reset active, all inputs idle: pass and arbitration outputs are 0, entry
    # ready stays 1 (the arbitration default first priority keeps ready=1).
    env = fp_rf_read_arbiter__env
    env.set_reset(1)
    assert env.reset_level == 1
    idle = await env.cycle({})
    assert idle.snapshot.output_fields(PASS_SINK)["valid"] == 0
    for _group, ch0, ch1, sink in ARB_GROUPS:
        assert idle.snapshot.output_fields(sink)["valid"] == 0
        assert idle.snapshot.input_ready(ch0) == 1
        assert idle.snapshot.input_ready(ch1) == 1

    # Reset active with a pass-through request: combinational equality holds.
    during = _request(addr=0x3C, robIdx_value=0x12, chanelIdx=2, issueValid=1)
    active = await env.cycle({PASS_SOURCE: during})
    assert active.snapshot.input_ready(PASS_SOURCE) == 1
    assert active.accepted_on(PASS_SOURCE) is not None
    active_out = active.output_of(PASS_SINK)
    assert active_out is not None
    assert active_out.request.as_fields() == expected_pass_output(during)
    for _group, _ch0, _ch1, sink in ARB_GROUPS:
        assert active.snapshot.output_fields(sink)["valid"] == 0

    env.set_reset(0)
    assert env.reset_level == 0

    # Release first edge with idle inputs, then with a valid pass-through.
    released = await env.cycle({})
    assert released.snapshot.output_fields(PASS_SINK)["valid"] == 0
    after = _request(addr=0x5A, robIdx_value=0x34, chanelIdx=5, issueValid=0)
    released_valid = await env.cycle({PASS_SOURCE: after})
    assert released_valid.accepted_on(PASS_SOURCE) is not None
    released_out = released_valid.output_of(PASS_SINK)
    assert released_out is not None
    assert released_out.request.as_fields() == expected_pass_output(after)

    await env.cycle({})
    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-UNUSED-SINGLE", "S-UNUSED-MULTI")
async def test_unused_simultaneous_three_channel_toggle(fp_rf_read_arbiter__env):
    """All three multi-toggle coverage channels are driven valid together.

    The first three channels of the unconnected set are driven with non-zero
    payload in the same edge while the arbitration groups are idle.  Every
    unconnected ready stays 1 and all 14 outputs stay identical to the idle
    baseline (``#P-UNUSED`` no side effect).
    """
    env = fp_rf_read_arbiter__env
    baseline = await env.cycle({})
    baseline_outputs = {
        channel: dict(baseline.snapshot.output_fields(channel))
        for channel in env.output_channels
    }

    channels = ("22_0_0", "21_0_0", "20_0_2")
    for channel in channels:
        assert channel in env.checker.unused_inputs

    offers = {
        channels[0]: _request(addr=0x11, robIdx_value=0x01, chanelIdx=1),
        channels[1]: _request(addr=0x22, robIdx_value=0x80, chanelIdx=3),
        channels[2]: _request(addr=0x33, robIdx_value=0xFF, chanelIdx=7),
    }
    result = await env.cycle(offers)
    for channel in channels:
        assert result.snapshot.input_ready(channel) == 1
        assert result.accepted_on(channel) is not None
    for sink in env.output_channels:
        assert result.snapshot.output_fields(sink) == baseline_outputs[sink]

    # The first, middle and last members of the unconnected set are the
    # representative channels of the open tie-off-intent observation group; all
    # three valid together must still leave every output unchanged.
    intent_channels = ("22_0_0", "5_0_1", "0_0_0")
    for channel in intent_channels:
        assert channel in env.checker.unused_inputs
    intent_offers = {
        intent_channels[0]: _request(addr=0x44, robIdx_value=0x11, chanelIdx=2),
        intent_channels[1]: _request(addr=0x55, robIdx_value=0x22, chanelIdx=5),
        intent_channels[2]: _request(addr=0x66, robIdx_value=0x33, chanelIdx=7),
    }
    intent_result = await env.cycle(intent_offers)
    for channel in intent_channels:
        assert intent_result.snapshot.input_ready(channel) == 1
        assert intent_result.accepted_on(channel) is not None
    for sink in env.output_channels:
        assert intent_result.snapshot.output_fields(sink) == baseline_outputs[sink]

    await env.cycle({})
    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


def _bit_pattern_payload(bits: int, valid: int) -> "ReadRequest":
    """Build one request whose fields toggle every bit of ``bits``.

    ``addr`` and ``robIdx_value`` carry the full byte; ``robIdx_flag``,
    ``robIdx_isFormer``, ``chanelIdx`` and ``issueValid`` carry distinct bit
    slices so a 0xAA -> 0x55 -> 0x00 sweep drives both transition directions of
    every payload bit on the pins.
    """
    return ReadRequest(
        valid=valid,
        addr=bits & 0xFF,
        robIdx_flag=bits & 1,
        robIdx_value=bits & 0xFF,
        robIdx_isFormer=(bits >> 1) & 1,
        chanelIdx=(bits >> 2) & 7,
        issueValid=(bits >> 3) & 1,
    )


@pytest.mark.api
@pytest.mark.scenario("S-UNUSED-SINGLE", "S-UNUSED-MULTI")
async def test_unused_all_channel_bit_toggle_domain(fp_rf_read_arbiter__env):
    """Toggle every payload bit of all 35 unconnected channels both ways.

    The unconnected inputs are legal pins whose payload is not connected to any
    logic and whose ready is contractually constant 1 (``#P-UNUSED``).  Driving
    the complementary full-byte patterns with ``valid`` set and then cleared
    observes both native toggle directions of every payload bit while every one
    of the 14 outputs stays at the idle baseline and every unused ready stays 1.
    This is coverage-domain stimulus; the functional no-side-effect obligation is
    still checked against the same-cycle idle baseline, not inferred from bins.
    """
    env = fp_rf_read_arbiter__env
    unused = list(env.checker.unused_inputs)
    assert len(unused) == 35, f"expected 35 unconnected channels, got {len(unused)}"

    baseline = await env.cycle({})
    baseline_outputs = {
        channel: dict(baseline.snapshot.output_fields(channel))
        for channel in env.output_channels
    }

    edges = (
        (_bit_pattern_payload(0xAA, valid=1), "0xAA valid"),
        (_bit_pattern_payload(0x55, valid=1), "0x55 valid"),
        (_bit_pattern_payload(0x00, valid=0), "0x00 idle"),
    )
    for request, label in edges:
        offers = {channel: request for channel in unused}
        result = await env.cycle(offers)
        for channel in unused:
            assert result.snapshot.input_ready(channel) == 1, (
                f"{label}: unconnected in_{channel} ready must stay 1"
            )
        if request.valid:
            for channel in unused:
                assert result.accepted_on(channel) is not None, (
                    f"{label}: unconnected in_{channel} must accept while valid"
                )
        for sink in env.output_channels:
            assert result.snapshot.output_fields(sink) == baseline_outputs[sink], (
                f"{label}: out_{sink} changed on an unconnected-channel sweep"
            )

    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


@pytest.mark.api
@pytest.mark.scenario(
    "S-PASS-ROUTE", "S-PASS-BOUNDARY", "S-ARB-SINGLE", "S-ARB-OR-VALID"
)
async def test_used_channel_payload_and_output_bit_toggle(fp_rf_read_arbiter__env):
    """Toggle every payload/output bit of the 16 used channels both ways.

    The 12 pass-through and 4 arbitration inputs are legal single-source
    requests (in each arbitration group only one input is valid at a time, so no
    unconfirmed same-age pair is formed).  Complementary full-byte patterns drive
    both native toggle directions of every input payload bit and, through the
    same-cycle point-to-point / single-valid selection, of every output payload
    bit.  Every edge is still compared against the independent request payload.
    """
    env = fp_rf_read_arbiter__env
    patterns = ((0xAA, 1), (0x55, 1), (0x00, 0))
    for bits, valid in patterns:
        for arb_select in (0, 1):
            offers = {}
            for source, _sink in PASS_ROUTES:
                offers[source] = _bit_pattern_payload(bits, valid)
            for _group, ch0, ch1, _sink in ARB_GROUPS:
                offers[ch0 if arb_select == 0 else ch1] = _bit_pattern_payload(
                    bits, valid
                )
            result = await env.cycle(offers)
            for source, sink in PASS_ROUTES:
                assert result.snapshot.input_ready(source) == 1
                expected = expected_pass_output(offers[source])
                observed = result.output_of(sink)
                if valid:
                    assert observed is not None, f"no valid output on out_{sink}"
                    assert observed.request.as_fields() == expected
                else:
                    assert observed is None
            for _group, ch0, ch1, sink in ARB_GROUPS:
                chosen = ch0 if arb_select == 0 else ch1
                observed = result.output_of(sink)
                if valid:
                    assert observed is not None, f"no valid arbitration output on out_{sink}"
                    assert observed.request.as_fields() == expected_pass_output(
                        offers[chosen]
                    )
                else:
                    assert observed is None

    await env.cycle({})
    summary = env.finish()
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0
