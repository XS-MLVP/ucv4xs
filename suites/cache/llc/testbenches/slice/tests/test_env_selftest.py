"""Environment self-checks: paired known-correct and single-deviation controls.

These are ``selftest``/``envcheck`` controls for the transaction environment,
the independent oracle, the ``ut_check`` comparison path, the coverage
classifier and the completion obligation.  They are not DUT functional credit;
controlled snapshots must never be counted as real DUT coverage.
"""

import pytest
from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    ScoreboardMismatch,
)

try:
    from suites.cache.llc.testbenches.slice.env import (
        REQUEST_FIELDS,
        SliceEnv,
        SliceOracle,
        make_request,
    )
except ImportError:
    from suites.cache.llc.testbenches.slice.env import REQUEST_FIELDS, SliceEnv, SliceOracle, make_request


# ---------------------------------------------------------------------------
# Spec-width controlled snapshot builders (independent of live DUT values)
# ---------------------------------------------------------------------------


def rsp_snapshot(**overrides):
    snapshot = {
        "tgtID": 0x21,
        "srcID": 0x01,
        "txnID": 0x101,
        "opcode": 0x02,
        "resp": 0x0,
        "fwdState": 0x0,
        "dbID": 0x000,
        "pCrdType": 0x0,
    }
    snapshot.update(overrides)
    return snapshot


def dat_snapshot(data_id, data, chi_opcode, fwd_state, **overrides):
    snapshot = {
        "tgtID": 0x21,
        "srcID": 0x01,
        "txnID": 0x101,
        "homeNID": 0x11,
        "opcode": chi_opcode & 0xF,
        "resp": 0x0,
        "dataSource": fwd_state & 0x7,
        "dbID": 0x000,
        "dataID": data_id,
        "be": 0xFFFFFFFF,
        "data": data,
        "dataCheck": SliceOracle.data_check(data),
    }
    snapshot.update(overrides)
    return snapshot


def down_req_snapshot(req_id, **overrides):
    snapshot = {
        "tgtID": 0x21,
        "srcID": 0x01,
        "txnID": req_id,
        "opcode": 0x4,
        "size": 6,
        "addr": 0x0000_1234_5600,
        "allowRetry": 1,
        "order": 0,
        "pCrdType": 0,
        "memAttr_allocate": 0,
        "memAttr_cacheable": 0,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
        "expCompAck": 0,
    }
    snapshot.update(overrides)
    return snapshot


def snp_snapshot(request_addr, **overrides):
    snapshot = {
        "txnID": 0x101,
        "fwdNID": 0x11,
        "fwdTxnID": 0x201,
        "opcode": 0x4,
        "addr": SliceOracle.snoop_addr(request_addr),
        "doNotGoToSD": 0,
        "retToSrc": 0,
    }
    snapshot.update(overrides)
    return snapshot


# ---------------------------------------------------------------------------
# Comparison-path controls: positive sample passes, single deviation fails at
# the promised matrix comparison id.
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
def test_response_identity_control_and_single_deviation(slice_env):
    """Same total count; only the transaction identity is swapped."""
    expected = {"tgtID": 0x21, "srcID": 0x01, "txnID": 0x101}
    slice_env.check_response(expected, rsp_snapshot(), record_matrix=False)
    wrong = rsp_snapshot(txnID=0x102)
    with pytest.raises(ScoreboardMismatch, match="M-RSP-CHAN-IDENT"):
        slice_env.check_response(expected, wrong, record_matrix=False)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_data_beat_control_and_single_deviation(slice_env):
    """Check both beats and the derived dataCheck field separately."""
    data = 0x0123_4567_89AB_CDEF_0011_2233_4455_6677_8899_AABB_CCDD_EEFF_0102_0304_0506_0708
    expected = {"data_id": 0, "data": data, "chi_opcode": 0x4, "fwd_state": 0x1}

    slice_env.check_data_beat(
        expected,
        dat_snapshot(0, data, 0x4, 0x1),
        channel="upstream",
        record_matrix=False,
    )

    # Single deviation in the payload beats while the check field stays valid.
    bad_data = data ^ 0x1
    with pytest.raises(ScoreboardMismatch, match="M-DAT-CHAN-BEATS"):
        slice_env.check_data_beat(
            expected,
            dat_snapshot(0, bad_data, 0x4, 0x1),
            channel="upstream",
            record_matrix=False,
        )

    # Single deviation in dataCheck only.
    bad_check = SliceOracle.data_check(data) ^ 0x1
    with pytest.raises(ScoreboardMismatch, match="M-DAT-CHAN-CHECK"):
        slice_env.check_data_beat(
            expected,
            dat_snapshot(0, data, 0x4, 0x1, dataCheck=bad_check),
            channel="upstream",
            record_matrix=False,
        )

    # Same count, swapped beat attribution (dataID 0 <-> 2).
    with pytest.raises(ScoreboardMismatch, match="M-DAT-CHAN-BEATS"):
        slice_env.check_data_beat(
            {"data_id": 2, "data": data, "chi_opcode": 0x4, "fwd_state": 0x1},
            dat_snapshot(0, data, 0x4, 0x1),
            channel="upstream",
            record_matrix=False,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_downstream_request_control_and_single_deviation(slice_env):
    """Downstream projection compares fields and opcode independently."""
    request = make_request()
    req_id = SliceOracle.alloc_req_id(request.addr, 0)
    projection = SliceOracle.expected_downstream_request(request, req_id=req_id)
    expected = {
        "addr_low6": projection["addr"] & 0x3F,
        "size": projection["size"],
        "order": projection["order"],
        "txnID": projection["txnID"],
        "mem_attr_zero": 1,
        "opcode": projection["opcode"],
    }

    slice_env.check_downstream_request(
        expected, down_req_snapshot(req_id), record_matrix=False
    )

    # Same fields, swapped transaction attribution.
    with pytest.raises(ScoreboardMismatch, match="M-REQ-PASS-DOWN-FIELDS"):
        slice_env.check_downstream_request(
            expected,
            down_req_snapshot(req_id, txnID=req_id ^ 0x1),
            record_matrix=False,
        )

    # Only the downstream opcode is wrong (expected 7'h4, observed 7'h1D).
    with pytest.raises(ScoreboardMismatch, match="M-REQ-PASS-DOWN-OPCODE"):
        slice_env.check_downstream_request(
            expected,
            down_req_snapshot(req_id, opcode=0x1D),
            record_matrix=False,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_snoop_control_and_single_deviation(slice_env):
    """Snoop address projection and identity are compared independently."""
    request_addr = 0x0000_1234_5600
    expected = {
        "request_addr": request_addr,
        "txnID": 0x101,
        "fwdNID": 0x11,
        "fwdTxnID": 0x201,
    }

    slice_env.check_snoop(
        expected, snp_snapshot(request_addr), record_matrix=False
    )

    # Keep the request address low bits that must be forced to zero.
    with pytest.raises(ScoreboardMismatch, match="M-SNP-CHAN-ADDR"):
        slice_env.check_snoop(
            expected,
            snp_snapshot(request_addr, addr=request_addr & 0x3F),
            record_matrix=False,
        )

    # Same address, swapped forwarded transaction identity.
    with pytest.raises(ScoreboardMismatch, match="M-SNP-CHAN-IDENT"):
        slice_env.check_snoop(
            expected,
            snp_snapshot(request_addr, fwdTxnID=0x202),
            record_matrix=False,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_sideband_spec_width_control_and_restored_bit_deviation(slice_env):
    """Spec-width 1-bit control passes; flipping a restored bit is detected.

    The live Picker package currently trims some 1-bit sideband/request ports;
    this control uses a spec-width snapshot and does not assert that the real
    DUT must keep the gap.  Once a port is restored the same comparison path
    reads and compares the restored bit.
    """
    expected = {"l3Miss": 0, "snpMask_0": 0}

    slice_env.check_sideband(
        expected, {"l3Miss": 0, "snpMask_0": 0}, record_matrix=False
    )

    with pytest.raises(ScoreboardMismatch, match="M-L3MISS-RELATION"):
        slice_env.check_sideband(
            expected,
            {"l3Miss": 1, "snpMask_0": 0},
            record_matrix=False,
        )

    with pytest.raises(ScoreboardMismatch, match="M-SNPMASK-FORMULA"):
        slice_env.check_sideband(
            expected,
            {"l3Miss": 0, "snpMask_0": 1},
            record_matrix=False,
        )


# ---------------------------------------------------------------------------
# Sampling/coverage routing control (no formal DUT coverage captured)
# ---------------------------------------------------------------------------


class _RecordingCoverage:
    """Capture coverage sampler calls without touching formal DUT coverage."""

    def __init__(self):
        self.calls = []

    def sample_rsp_chan(self, **kwargs):
        self.calls.append(("sample_rsp_chan", kwargs))

    def sample_behavior_cell(self, **kwargs):
        self.calls.append(("sample_behavior_cell", kwargs))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_sampling_uses_observed_value(slice_native_dut, ut_check):
    """The single consumer path samples the observed comparison result."""
    recording = _RecordingCoverage()
    slice_env = SliceEnv(slice_native_dut, ut_check, recording)
    expected = {"tgtID": 0x21, "srcID": 0x01, "txnID": 0x101}

    slice_env.check_response(expected, rsp_snapshot(), record_matrix=False)
    rsp_calls = [kwargs for name, kwargs in recording.calls if name == "sample_rsp_chan"]
    assert rsp_calls[-1] == {
        "rsp_chan": 1,
        "rsp_chan_hold": 0,
        "rsp_chan_agg": 1,
    }

    with pytest.raises(ScoreboardMismatch, match="M-RSP-CHAN-IDENT"):
        slice_env.check_response(
            expected, rsp_snapshot(txnID=0x102), record_matrix=False
        )
    rsp_calls = [kwargs for name, kwargs in recording.calls if name == "sample_rsp_chan"]
    assert rsp_calls[-1]["rsp_chan"] == 0

    # Auxiliary capture=False group: local bin hit can be asserted directly.
    aux_def = CoverGroupDef(
        "env_selftest_aux",
        (
            CoverPointDef(
                "rsp_chan", {"basic_identity_match": Bin.values(1)}
            ),
        ),
    )
    aux = aux_def.instantiate("env_selftest_aux.rsp", capture=False)
    aux.sample({"rsp_chan": 1})
    assert aux.point_coverage("rsp_chan") == 100.0


# ---------------------------------------------------------------------------
# Real DUT interaction and completion obligation
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_real_request_acceptance_and_finish_obligation(slice_env):
    """Drive one legal request through the real DUT and check completion."""
    async with slice_env:
        await slice_env.reset()
        # No accepted obligations yet: finish succeeds.
        await slice_env.finish()

        req_id = await slice_env.offer(make_request())
        assert req_id == SliceOracle.alloc_req_id(0x0000_1234_5600, 0)

        # An accepted request still has an outstanding response obligation.
        with pytest.raises(AssertionError, match="unfinished accepted transactions"):
            await slice_env.finish()

        # Reset clears the outstanding obligation; finish is clean again.
        await slice_env.reset()
        await slice_env.finish()

    # Leaving the async context verifies normal Execution/driver/monitor
    # teardown without reporting an incomplete driver transfer.
    assert slice_env._closed is True


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_real_downstream_request_sampling_and_oracle_control(slice_env):
    """Observe the first real downstream request and compare with the oracle."""
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 1)
        request = make_request()
        req_id = await slice_env.offer(request, timeout_seconds=5.0)

        observed = await slice_env.receive_downstream_req(timeout_seconds=5.0)
        assert set(observed) == set(REQUEST_FIELDS)

        projection = SliceOracle.expected_downstream_request(request, req_id=req_id)
        expected = {
            "addr_low6": projection["addr"] & 0x3F,
            "size": projection["size"],
            "order": projection["order"],
            "txnID": projection["txnID"],
            "mem_attr_zero": 1,
            "opcode": projection["opcode"],
        }
        slice_env.check_downstream_request(
            expected, observed, record_matrix=False
        )

        # Same field set and count; only the transaction attribution is swapped.
        deviated = dict(observed)
        deviated["txnID"] = observed["txnID"] ^ 0x1
        with pytest.raises(ScoreboardMismatch, match="M-REQ-PASS-DOWN-FIELDS"):
            slice_env.check_downstream_request(
                expected, deviated, record_matrix=False
            )

        # Reset clears the outstanding response obligation; finish is clean.
        await slice_env.reset()
        await slice_env.finish()

    assert slice_env._closed is True
