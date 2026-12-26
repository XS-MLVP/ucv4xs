"""Environment self-checks: known-good and single-error sample controls.

These tests verify the interaction, sampling, comparison and completion chain
of the test environment itself.  They use real input/output port names and an
independent expected calculation from the design specification; they are not
DUT functional coverage credit.
"""

import pytest
from toffee import ScoreboardMismatch

from ut_project.env import (
    OUTPUT_WIDTHS,
    OutputFrame,
    Request,
    expected_exception_payload,
    expected_out_payload,
    expected_uncache_req_bits,
)


IDLE_ZERO_OUTPUTS = {
    "io_allocated": 0,
    "io_mmioSelect": 0,
    "io_slaveId_valid": 0,
    "io_mmioWakeup_valid": 0,
    "io_ncWakeup_valid": 0,
    "io_mmioOut_valid": 0,
    "io_ncOut_valid": 0,
    "io_uncache_req_valid": 0,
    "io_exception_valid": 0,
}


def _frame_from_values(values):
    return OutputFrame(values=values, widths={}, raw={})


def _nc_request():
    return Request(
        kind="nc",
        rob_idx_value=0x35,
        rob_idx_flag=1,
        rob_idx_is_former=1,
        lq_idx_value=77,
        lq_idx_flag=1,
        vaddr=0x2_ABCD_EF01,
        fullva=0x1122_3344_5566_7788,
        paddr=0x1234_5678_9ABC,
        gpaddr=0x8877_6655_4433_2211,
        mask=0xC3A5,
        mem_back_type_mm=1,
        is_hyper=1,
        is_for_vs_non_leaf_pte=1,
        reserved_exc=0b1011_0100,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_ports_widths_and_domain_controls(env):
    """Port metadata/width sampling and legal-domain rejection are real."""
    env.check_output_widths("ENV-WIDTH")
    frame = env.sample_outputs()
    assert set(frame.values) == set(OUTPUT_WIDTHS)
    assert all(frame.widths[name] == width for name, width in OUTPUT_WIDTHS.items())

    with pytest.raises(ValueError):
        env.driver.set({"clock": 1})
    with pytest.raises(KeyError):
        env.driver.set({"io_missing_port": 1})
    with pytest.raises(ValueError):
        env.driver.set({"io_req_bits_mask": 1 << 16})
    with pytest.raises(ValueError):
        Request(kind="both", rob_idx_value=1, lq_idx_value=1).validate()
    with pytest.raises(ValueError):
        Request(kind="nc", rob_idx_value=1, lq_idx_value=120).validate()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_nc_transaction_known_good_path(env):
    """One legal NC transaction: reset, request, ID, response, wakeup, Out, exception."""
    request = _nc_request()
    data = 0x0123_4567_89AB_CDEF
    error, nderr = 1, 0

    obs = await env.reset()
    env.compare_fields("ENV-RESET-ASSERTED", IDLE_ZERO_OUTPUTS, obs.asserted)
    env.compare_fields("ENV-RESET-HELD", IDLE_ZERO_OUTPUTS, obs.held)
    env.compare_fields("ENV-RESET-RELEASED", IDLE_ZERO_OUTPUTS, obs.released)

    env.ledger.offer("nc-1", request)
    post = await env.offer_request(request)
    env.ledger.accept("nc-1", request)
    env.compare_fields(
        "ENV-ALLOC",
        {"io_allocated": 1, "io_mmioSelect": 0, "io_uncache_req_valid": 0},
        post,
    )

    post = await env.step_frame()
    env.compare_fields(
        "ENV-ISSUE-VALID",
        {"io_allocated": 1, "io_mmioSelect": 0, "io_uncache_req_valid": 1},
        post,
    )
    env.check_uncache_req("ENV-REQ-BITS", request, post)

    env.set_ready(uncache_req=1)
    post = await env.step_frame()
    env.compare_fields(
        "ENV-REQ-HANDSHAKE",
        {"io_allocated": 1, "io_mmioSelect": 0, "io_uncache_req_valid": 0},
        post,
    )

    post = await env.offer_id_resp(sid=0xB, mid=1)
    env.compare_fields(
        "ENV-ID-BIND",
        {"io_slaveId_valid": 1, "io_slaveId_bits": 0xB, "io_allocated": 1},
        post,
    )

    post = await env.offer_response(data=data, error=error, nderr=nderr)
    env.compare_fields(
        "ENV-WAKE-VALID",
        {
            "io_allocated": 1,
            "io_mmioSelect": 0,
            "io_ncWakeup_valid": 1,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
        },
        post,
    )
    env.check_wakeup("ENV-WAKE-BITS", request, post)

    env.set_ready(nc_wakeup=1)
    post = await env.step_frame()
    env.compare_fields(
        "ENV-OUT-VALID",
        {
            "io_ncWakeup_valid": 0,
            "io_ncOut_valid": 1,
            "io_mmioOut_valid": 0,
            "io_mmioSelect": 0,
        },
        post,
    )
    env.check_out("ENV-OUT-PAYLOAD", request, post, data, error, nderr)

    env.set_ready(nc_wakeup=0, nc_out=1)
    post = await env.step_frame()
    env.compare_fields(
        "ENV-WRITEBACK",
        {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_ncOut_valid": 0,
            "io_exception_valid": 1,
        },
        post,
    )
    env.check_exception("ENV-EXC-PAYLOAD", request, post, error, nderr)
    env.ledger.complete("nc-1")

    env.set_ready(nc_out=0)
    post = await env.step_frame()
    env.compare_fields("ENV-EXC-ONE-CYCLE", IDLE_ZERO_OUTPUTS, post)

    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_comparator_positive_and_single_error(env):
    """The same comparison path accepts a compliant sample and rejects one-field errors."""
    request = _nc_request()
    data = 0xDEAD_BEEF_CAFE_1234
    error, nderr = 1, 0

    req_expected = expected_uncache_req_bits(request)
    req_actual = _frame_from_values(req_expected)
    env.check_uncache_req("ENV-SELF-REQ", request, req_actual)

    req_bad = dict(req_expected)
    req_bad["io_uncache_req_bits_mask"] ^= 0x01
    with pytest.raises(ScoreboardMismatch, match="ENV-SELF-REQ"):
        env.check_uncache_req("ENV-SELF-REQ", request, _frame_from_values(req_bad))

    out_expected = expected_out_payload(request, data, error, nderr)
    out_actual = _frame_from_values(out_expected)
    env.check_out("ENV-SELF-OUT", request, out_actual, data, error, nderr)

    out_bad = dict(out_expected)
    out_bad["io_ncOut_bits_data"] ^= 1 << 63
    with pytest.raises(ScoreboardMismatch, match="ENV-SELF-OUT"):
        env.check_out("ENV-SELF-OUT", request, _frame_from_values(out_bad), data, error, nderr)

    out_bad_err = dict(out_expected)
    out_bad_err["io_ncOut_bits_uop_exceptionVec_5"], out_bad_err["io_ncOut_bits_uop_exceptionVec_19"] = (
        out_bad_err["io_ncOut_bits_uop_exceptionVec_19"],
        out_bad_err["io_ncOut_bits_uop_exceptionVec_5"],
    )
    with pytest.raises(ScoreboardMismatch, match="ENV-SELF-OUT"):
        env.check_out("ENV-SELF-OUT", request, _frame_from_values(out_bad_err), data, error, nderr)

    exc_expected = expected_exception_payload(request, error, nderr)
    env.check_exception("ENV-SELF-EXC", request, _frame_from_values(exc_expected), error, nderr)
    exc_bad = dict(exc_expected)
    exc_bad["io_exception_bits_uop_exceptionVec_23"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="ENV-SELF-EXC"):
        env.check_exception("ENV-SELF-EXC", request, _frame_from_values(exc_bad), error, nderr)

    # Same total count, swapped identity: order/ownership error must be rejected.
    second = dict(out_expected)
    second["io_ncOut_bits_uop_lqIdx_value"] = 78
    expected_pair = [
        {"uid": "a", "payload": out_expected},
        {"uid": "b", "payload": second},
    ]
    swapped_pair = [
        {"uid": "b", "payload": second},
        {"uid": "a", "payload": out_expected},
    ]
    env.compare("ENV-SELF-ORDER", expected=expected_pair, actual=expected_pair)
    with pytest.raises(ScoreboardMismatch, match="ENV-SELF-ORDER"):
        env.compare("ENV-SELF-ORDER", expected=expected_pair, actual=swapped_pair)

    # Legal variation: an unrelated channel field may change without failing this check.
    out_legal_variation = dict(out_expected)
    out_legal_variation["io_mmioRawData_lqData"] = 0xFFFF_FFFF_FFFF_FFFF
    env.check_out("ENV-SELF-OUT-LEGAL", request, _frame_from_values(out_legal_variation), data, error, nderr)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_completion_and_bounded_wait(env):
    """Completion refuses outstanding accepted work and wait_event is bounded."""
    request = _nc_request()
    env.ledger.offer("outstanding-1", request)
    env.ledger.accept("outstanding-1", request)
    with pytest.raises(AssertionError, match="outstanding accepted transactions"):
        env.ledger.finish()
    env.ledger.cancel("outstanding-1")
    env.ledger.finish()

    await env.reset()
    with pytest.raises(TimeoutError, match="nc wakeup"):
        await env.wait_event(lambda frame: frame.nc_wakeup_valid, timeout_cycles=2, description="nc wakeup")
