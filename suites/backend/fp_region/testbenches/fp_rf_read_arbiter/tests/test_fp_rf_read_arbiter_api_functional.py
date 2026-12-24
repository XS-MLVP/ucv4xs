"""Basic transaction-API functional scenarios on the real FpRFReadArbiter DUT.

Every node drives the real native DUT through the environment transaction API,
compares the same-cycle output against an expectation computed only from the
offered request history and the confirmed spec rules, and settles the run with
``finish()``.  Scenario tags reference
``docs/spec/verification/FpRFReadArbiter.md``.

Scope: passthrough equality, arbitration idle/single/dual-distinct, entry
``ready`` and unconnected channels.  Age ordering, tie, reset ordering and
producer-hold semantics stay open/deferred and are not claimed here.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import (
    ReadRequest,
    expected_arb_single,
    expected_arb_valid,
    expected_pass_output,
)

# Confirmed channel map from docs/spec/design/FpRFReadArbiter.md (bare channel
# names as exposed by the environment).  Cross-checked against
# ``env.checker.pass_routes``/``arb_groups`` so a map drift fails loudly.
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


def _request(**overrides):
    """Build one legal read request (valid=1 unless overridden)."""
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


def _idle():
    return ReadRequest()


def _used_channels():
    used = {source for source, _ in PASS_ROUTES}
    for _, ch0, ch1, _ in ARB_GROUPS:
        used.update((ch0, ch1))
    return used


@pytest.mark.api
@pytest.mark.scenario("S-PASS-ROUTE")
async def test_pass_through_equality(fp_rf_read_arbiter__env):
    """All 12 single-source routes carry valid and every payload field."""
    env = fp_rf_read_arbiter__env
    assert tuple(env.checker.pass_routes) == PASS_ROUTES

    cycles = 0
    for index, (source, sink) in enumerate(PASS_ROUTES):
        request = _request(
            addr=(index * 19 + 1) & 0xFF,
            robIdx_flag=index & 1,
            robIdx_value=(0x10 + index) & 0xFF,
            robIdx_isFormer=(index >> 1) & 1,
            chanelIdx=index % 8,
            issueValid=(index + 1) & 1,
        )
        result = await env.cycle({source: request})
        cycles += 1

        accepted = result.accepted_on(source)
        assert accepted is not None, f"no accept on in_{source}"
        assert accepted.request == request
        assert result.snapshot.input_ready(source) == 1

        observed = result.output_of(sink)
        assert observed is not None, f"no valid output on out_{sink}"
        assert observed.request.as_fields() == expected_pass_output(request)

        for other in env.output_channels:
            if other == sink:
                continue
            assert (
                result.snapshot.output_fields(other)["valid"] == 0
            ), f"unexpected activity on out_{other} while driving in_{source}"

    summary = env.finish()
    assert summary["cycles"] == cycles
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-PASS-BOUNDARY", "S-PASS-ROUTE")
async def test_pass_through_boundary_values(fp_rf_read_arbiter__env):
    """Configured addr and chanelIdx boundaries pass through bit-exactly."""
    env = fp_rf_read_arbiter__env
    source, sink = "13_0_0", "0"
    samples = (
        _request(
            addr=0x00,
            robIdx_flag=0,
            robIdx_value=0x00,
            robIdx_isFormer=0,
            chanelIdx=0,
            issueValid=0,
        ),
        _request(
            addr=0xFF,
            robIdx_flag=1,
            robIdx_value=0xFF,
            robIdx_isFormer=1,
            chanelIdx=7,
            issueValid=1,
        ),
    )

    cycles = 0
    for request in samples:
        result = await env.cycle({source: request})
        cycles += 1
        assert result.accepted_on(source) is not None
        observed = result.output_of(sink)
        assert observed is not None
        assert observed.request.as_fields() == expected_pass_output(request)

    summary = env.finish()
    assert summary["cycles"] == cycles
    assert summary["txn_pending"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-PASS-DEVALID")
async def test_pass_through_valid_withdrawal(fp_rf_read_arbiter__env):
    """Output valid follows the same-cycle input valid (combinational revoke)."""
    env = fp_rf_read_arbiter__env
    source, sink = "13_0_0", "0"

    first = await env.cycle({source: _request(addr=0xA5, chanelIdx=3)})
    assert first.accepted_on(source) is not None
    assert first.output_of(sink) is not None
    assert first.output_of(sink).request.as_fields() == expected_pass_output(
        _request(addr=0xA5, chanelIdx=3)
    )

    withdrawn = _request(valid=0, addr=0x5A, chanelIdx=4)
    second = await env.cycle({source: withdrawn})
    assert second.accepted_on(source) is None
    assert second.output_of(sink) is None
    assert second.snapshot.output_fields(sink)["valid"] == 0

    third_request = _request(addr=0x3C, chanelIdx=6, issueValid=1)
    third = await env.cycle({source: third_request})
    assert third.accepted_on(source) is not None
    assert third.output_of(sink) is not None
    assert third.output_of(sink).request.as_fields() == expected_pass_output(
        third_request
    )

    summary = env.finish()
    assert summary["cycles"] == 3
    assert summary["txn_pending"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ARB-OR-VALID", "S-ACCEPT-READY")
async def test_arbitration_idle_and_entry_ready(fp_rf_read_arbiter__env):
    """Idle arbitration outputs stay low and every entry ready is asserted."""
    env = fp_rf_read_arbiter__env
    result = await env.cycle({})
    assert result.accepted == ()
    for channel in env.input_channels:
        assert result.snapshot.input_ready(channel) == 1

    for _group, _ch0, _ch1, sink in ARB_GROUPS:
        assert expected_arb_valid(_idle(), _idle()) == 0
        assert result.output_of(sink) is None
        assert result.snapshot.output_fields(sink)["valid"] == 0

    for channel in env.output_channels:
        assert result.snapshot.output_fields(channel)["valid"] == 0

    summary = env.finish()
    assert summary["cycles"] == 1
    assert summary["txn_pending"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ARB-SINGLE", "S-ARB-OR-VALID", "S-ACCEPT-READY")
async def test_arbitration_single_input(fp_rf_read_arbiter__env):
    """A sole valid arbitration input is selected and both readies are high."""
    env = fp_rf_read_arbiter__env
    assert tuple(env.checker.arb_groups) == ARB_GROUPS

    cycles = 0
    for group, ch0, ch1, sink in ARB_GROUPS:
        for active, other, index in ((ch0, ch1, 0), (ch1, ch0, 1)):
            request = _request(
                addr=(0x30 + index * 5) & 0xFF,
                robIdx_value=(0x20 + index * 7) & 0xFF,
                robIdx_flag=index & 1,
                chanelIdx=index + 2,
                issueValid=index & 1,
            )
            result = await env.cycle({active: request})
            cycles += 1

            selected = expected_arb_single(request, _idle())
            assert selected == request
            assert expected_arb_valid(request, _idle()) == 1
            assert len(result.accepted) == 1
            assert result.accepted_on(active) is not None
            assert result.accepted_on(other) is None
            assert result.snapshot.input_ready(active) == 1
            assert result.snapshot.input_ready(other) == 1

            observed = result.output_of(sink)
            assert observed is not None
            assert observed.request.as_fields() == expected_pass_output(selected)

            for other_group, g_ch0, g_ch1, g_sink in ARB_GROUPS:
                if other_group == group:
                    continue
                assert result.snapshot.output_fields(g_sink)["valid"] == 0
                assert result.snapshot.input_ready(g_ch0) == 1
                assert result.snapshot.input_ready(g_ch1) == 1

    summary = env.finish()
    assert summary["cycles"] == cycles
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


@pytest.mark.api
@pytest.mark.scenario(
    "S-ARB-DUAL-DISTINCT", "S-ACCEPT-WAIT", "S-ARB-OR-VALID"
)
async def test_arbitration_dual_distinct_wait_then_settle(fp_rf_read_arbiter__env):
    """Distinct dual-valid: one ready, consistent output, then the other settles."""
    env = fp_rf_read_arbiter__env
    cycles = 0
    for group, ch0, ch1, sink in ARB_GROUPS:
        req0 = _request(
            addr=0x11,
            robIdx_flag=0,
            robIdx_value=0x10,
            robIdx_isFormer=0,
            chanelIdx=0,
            issueValid=1,
        )
        req1 = _request(
            addr=0x22,
            robIdx_flag=0,
            robIdx_value=0x20,
            robIdx_isFormer=0,
            chanelIdx=1,
            issueValid=0,
        )

        result = await env.cycle({ch0: req0, ch1: req1})
        cycles += 1
        assert expected_arb_valid(req0, req1) == 1
        assert result.snapshot.output_fields(sink)["valid"] == 1

        ready0 = result.snapshot.input_ready(ch0)
        ready1 = result.snapshot.input_ready(ch1)
        assert ready0 + ready1 == 1, "dual-valid must assert exactly one ready"
        assert len(result.accepted) == 1

        selected_channel = ch0 if ready0 else ch1
        selected_request = req0 if ready0 else req1
        assert result.accepted_on(selected_channel) is not None
        observed = result.output_of(sink)
        assert observed is not None
        assert observed.request.as_fields() == expected_pass_output(selected_request)

        # Hold the unselected request (legal producer behaviour) and settle it.
        unselected_channel = ch1 if ready0 else ch0
        unselected_request = req1 if ready0 else req0
        follow = await env.cycle({unselected_channel: unselected_request})
        cycles += 1
        assert follow.accepted_on(unselected_channel) is not None
        assert follow.snapshot.input_ready(unselected_channel) == 1
        assert len(follow.accepted) == 1
        follow_observed = follow.output_of(sink)
        assert follow_observed is not None
        assert follow_observed.request.as_fields() == expected_pass_output(
            unselected_request
        )

    summary = env.finish()
    assert summary["cycles"] == cycles
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-UNUSED-SINGLE", "S-UNUSED-MULTI")
async def test_unused_channels_have_no_side_effect(fp_rf_read_arbiter__env):
    """Every unconnected input is accepted but never changes any output."""
    env = fp_rf_read_arbiter__env
    baseline = await env.cycle({})
    baseline_outputs = {
        channel: dict(baseline.snapshot.output_fields(channel))
        for channel in env.output_channels
    }

    used = _used_channels()
    unused = tuple(sorted(set(env.input_channels) - used))
    assert len(unused) == 35
    assert set(unused) == set(env.checker.unused_inputs)

    cycles = 1
    for index, channel in enumerate(unused):
        request = _request(
            addr=(0x80 + index) & 0xFF,
            robIdx_flag=index & 1,
            robIdx_value=index & 0xFF,
            robIdx_isFormer=(index >> 1) & 1,
            chanelIdx=index % 8,
            issueValid=index & 1,
        )
        result = await env.cycle({channel: request})
        cycles += 1

        assert result.snapshot.input_ready(channel) == 1
        assert result.accepted_on(channel) is not None
        for sink in env.output_channels:
            assert result.snapshot.output_fields(sink) == baseline_outputs[sink]

    multi = {
        unused[0]: _request(addr=0xAA, robIdx_value=0x55, chanelIdx=2),
        unused[1]: _request(addr=0x55, robIdx_value=0xAA, chanelIdx=5),
    }
    multi_result = await env.cycle(multi)
    cycles += 1
    for channel in multi:
        assert multi_result.snapshot.input_ready(channel) == 1
        assert multi_result.accepted_on(channel) is not None
    for sink in env.output_channels:
        assert multi_result.snapshot.output_fields(sink) == baseline_outputs[sink]

    summary = env.finish()
    assert summary["cycles"] == cycles
    assert summary["txn_pending"] == 0
    assert summary["txn_abandoned"] == 0
