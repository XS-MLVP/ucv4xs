"""Positive and negative self-checks for the VirtualLoadQueue environment.

These nodes verify the facility chain only (port binding, unique drivers,
same-edge snapshot capture, valid-gated output comparison and per-identity
obligation tracking).  They are marked `selftest` + `envcheck` and do not
provide DUT functional coverage credit.
"""

import importlib.util
import pathlib

import pytest
from toffee import ScoreboardMismatch

from checker import (
    ObligationError,
    ObligationTracker,
    VirtualLoadQueueChecker,
    normalize_output_for_compare,
)
from env import (
    LegalDomainError,
    advance_lq_pointer,
    build_dispatch_request,
    build_redirect_request,
    build_writeback_request,
    minimal_completion_writeback,
    minimal_single_stream_dispatch,
    reset_baseline_expected_outputs,
    single_stream_release_expected,
)
from env.driver import (
    normalize_enq_request,
    normalize_ldin_request,
    normalize_redirect_request,
)


def _outputs(**overrides):
    base = {
        "ld_wb_ptr_flag": 0,
        "ld_wb_ptr_value": 5,
        "lq_deq_valid": 0,
        "lq_deq_bits": 3,
        "lq_redirect_valid": 0,
        "lq_redirect_flag": 1,
        "lq_redirect_value": 7,
        "lq_recover_stall": 0,
    }
    base.update(overrides)
    return base


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_monitor_captures_same_edge_snapshots(env):
    snap = await env.reset(cycles=6, settle_cycles=1)
    assert snap.reset == 0
    assert env.monitor.captured_count >= 7
    assert env.processed_count == env.monitor.captured_count
    assert any(edge.reset == 1 for edge in env.history)

    snap = await env.dispatch(
        {
            0: {
                "valid": 1,
                "rob_flag": 0,
                "rob_value": 1,
                "is_former": 0,
                "lq_flag": 0,
                "lq_value": 0,
                "num_ls_elem": 1,
            }
        }
    )
    assert snap.enq_valid_mask == 0x01
    assert snap.enq[0] == (1, 0, 1, 0, 0, 0, 1)

    snap = await env.cycle(
        dispatch={
            2: {
                "valid": 1,
                "rob_flag": 0,
                "rob_value": 3,
                "is_former": 0,
                "lq_flag": 0,
                "lq_value": 2,
                "num_ls_elem": 2,
            }
        },
        writeback={
            1: {
                "valid": 1,
                "lq_idx_value": 4,
                "update_addr_valid": 1,
                "need_rep": 0,
            }
        },
        redirect={
            "valid": 1,
            "level": 1,
            "rob_flag": 1,
            "rob_value": 7,
            "is_former": 1,
        },
    )
    # All channels are captured on the same rising edge, not in separate waits.
    assert snap.enq_valid_mask == (1 << 2)
    assert snap.ldin_valid_mask == (1 << 1)
    assert snap.redirect == (1, 1, 1, 7, 1)
    assert snap.enq[2][6] == 2
    assert snap.ldin[1][1] == 4
    assert env.processed_count == env.monitor.captured_count

    # Invalid payload is observed as toxic and still captured with valid=0.
    snap = await env.dispatch(
        {
            3: {
                "valid": 0,
                "rob_flag": 0,
                "rob_value": 0xAA,
                "is_former": 0,
                "lq_flag": 0,
                "lq_value": 0,
                "num_ls_elem": 5,
            }
        }
    )
    assert snap.enq_valid_mask == 0
    assert snap.toxic_invalid_payload is True

    before = env.monitor.captured_count
    await env.idle(2)
    assert env.monitor.captured_count == before + 2
    assert env.processed_count == env.monitor.captured_count
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_driver_rejects_bad_fields_and_widths():
    # Missing/unknown fields and out-of-width values fail at the driver boundary.
    with pytest.raises(KeyError, match="unknown lane fields"):
        normalize_enq_request({0: {"rob_value": 1, "bogus": 2}})
    with pytest.raises(ValueError, match="does not fit unsigned 8-bit"):
        normalize_enq_request({0: {"rob_value": 256}})
    with pytest.raises(ValueError, match="does not fit unsigned 5-bit"):
        normalize_enq_request({0: {"num_ls_elem": 32}})
    with pytest.raises(ValueError, match="exactly 8 lanes"):
        normalize_enq_request(({},))
    with pytest.raises(KeyError, match="unknown lane fields"):
        normalize_ldin_request({0: {"lq_idx_value": 0, "bad": 1}})
    with pytest.raises(ValueError, match="does not fit unsigned 7-bit"):
        normalize_ldin_request({0: {"lq_idx_value": 128}})
    with pytest.raises(KeyError, match="unknown lane fields"):
        normalize_redirect_request({"level": 0, "unknown": 1})
    with pytest.raises(ValueError, match="does not fit unsigned 8-bit"):
        normalize_redirect_request({"rob_value": 256})
    # Legal control passes and produces the requested values.
    legal = normalize_enq_request({0: {"rob_value": 255, "num_ls_elem": 16}})
    assert legal[0]["valid"] == 1
    assert legal[0]["rob_value"] == 255
    assert legal[0]["num_ls_elem"] == 16
    assert legal[1]["valid"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_checker_valid_gated_output_controls():
    checker = VirtualLoadQueueChecker()

    # Positive legal control: valid=0 payload differences are don't-care.
    expected = _outputs(lq_deq_valid=0, lq_deq_bits=3,
                        lq_redirect_valid=0, lq_redirect_flag=1,
                        lq_redirect_value=7)
    actual = _outputs(lq_deq_valid=0, lq_deq_bits=9,
                      lq_redirect_valid=0, lq_redirect_flag=0,
                      lq_redirect_value=0)
    checker.check_outputs(expected, actual)
    assert checker.checked == 1

    # Positive legal control: valid=1 payload must match exactly.
    expected_valid = _outputs(lq_deq_valid=1, lq_deq_bits=2,
                              lq_redirect_valid=1, lq_redirect_flag=1,
                              lq_redirect_value=4)
    actual_valid = _outputs(lq_deq_valid=1, lq_deq_bits=2,
                            lq_redirect_valid=1, lq_redirect_flag=1,
                            lq_redirect_value=4)
    checker.check_outputs(expected_valid, actual_valid)
    assert checker.checked == 2

    # Single-error controls are rejected at the comparison checkpoint.
    with pytest.raises(ScoreboardMismatch):
        checker.check_outputs(_outputs(), _outputs(ld_wb_ptr_value=6))
    with pytest.raises(ScoreboardMismatch):
        checker.check_outputs(_outputs(lq_recover_stall=0),
                              _outputs(lq_recover_stall=1))
    with pytest.raises(ScoreboardMismatch):
        checker.check_outputs(_outputs(lq_deq_valid=1, lq_deq_bits=2),
                              _outputs(lq_deq_valid=1, lq_deq_bits=3))
    with pytest.raises(ScoreboardMismatch):
        checker.check_outputs(_outputs(lq_deq_valid=1, lq_deq_bits=2),
                              _outputs(lq_deq_valid=0, lq_deq_bits=2))
    with pytest.raises(ScoreboardMismatch):
        checker.check_outputs(
            _outputs(lq_redirect_valid=1, lq_redirect_flag=1, lq_redirect_value=4),
            _outputs(lq_redirect_valid=1, lq_redirect_flag=1, lq_redirect_value=5),
        )

    normalized = normalize_output_for_compare(_outputs(lq_deq_valid=0, lq_deq_bits=9))
    assert normalized["lq_deq_bits"] == "<don't-care>"
    normalized_valid = normalize_output_for_compare(
        _outputs(lq_deq_valid=1, lq_deq_bits=9)
    )
    assert normalized_valid["lq_deq_bits"] == 9


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_obligation_completion_controls():
    # Legal complete path passes finish.
    tracker = ObligationTracker()
    tracker.offer("u0")
    tracker.accept("u0")
    tracker.complete("u0")
    counts = tracker.finish()
    assert counts["completed"] == 1
    assert counts["outstanding"] == 0

    # Legal cancel path also settles the obligation.
    tracker = ObligationTracker()
    tracker.offer("u1")
    tracker.accept("u1")
    tracker.cancel("u1")
    assert tracker.finish()["cancelled"] == 1

    # Zero accept: offered but never accepted is rejected at finish.
    tracker = ObligationTracker()
    tracker.offer("u2")
    with pytest.raises(ObligationError, match="zero accept"):
        tracker.finish()

    # Accept but not complete: missing response is rejected at finish.
    tracker = ObligationTracker()
    tracker.offer("u3")
    tracker.accept("u3")
    with pytest.raises(ObligationError, match="accepted but not completed"):
        tracker.finish()

    # Duplicate response is rejected at the completion checkpoint.
    tracker = ObligationTracker()
    tracker.offer("u4")
    tracker.accept("u4")
    tracker.complete("u4")
    with pytest.raises(ObligationError, match="duplicate completion"):
        tracker.complete("u4")

    # Wrong identity / unaccepted completion is rejected.
    tracker = ObligationTracker()
    tracker.offer("u5")
    with pytest.raises(ObligationError, match="cannot complete identity"):
        tracker.complete("u5")
    with pytest.raises(ObligationError, match="unknown obligation identity"):
        tracker.complete("missing")
    tracker.offer("u6")
    with pytest.raises(ObligationError, match="duplicate offer"):
        tracker.offer("u6")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_transaction_api_validates_domain_and_phases(env):
    # Unknown/missing fields are rejected at the transaction API boundary.
    with pytest.raises(KeyError, match="unknown dispatch lane 0 fields"):
        build_dispatch_request({0: {"valid": 1, "bogus": 1}})
    with pytest.raises(KeyError, match="missing dispatch lane 0 fields"):
        build_dispatch_request({0: {"valid": 1}})
    with pytest.raises(KeyError, match="unknown redirect fields"):
        build_redirect_request(
            {
                "valid": 1,
                "level": 0,
                "rob_flag": 0,
                "rob_value": 0,
                "is_former": 0,
                "extra": 1,
            }
        )
    with pytest.raises(KeyError, match="missing redirect fields"):
        build_redirect_request({"valid": 1})

    # Legal-domain boundaries: numLsElem<=16, physical slots<120, distinct WB.
    with pytest.raises(LegalDomainError, match="exceeds legal maximum 16"):
        build_dispatch_request(
            {
                0: {
                    "valid": 1,
                    "rob_flag": 0,
                    "rob_value": 0,
                    "is_former": 0,
                    "lq_flag": 0,
                    "lq_value": 0,
                    "num_ls_elem": 17,
                }
            }
        )
    with pytest.raises(LegalDomainError, match="outside 0..119"):
        build_dispatch_request(
            {
                0: {
                    "valid": 1,
                    "rob_flag": 0,
                    "rob_value": 0,
                    "is_former": 0,
                    "lq_flag": 0,
                    "lq_value": 120,
                    "num_ls_elem": 1,
                }
            }
        )
    with pytest.raises(LegalDomainError, match="both target lq_idx_value=4"):
        build_writeback_request(
            {
                0: {
                    "valid": 1,
                    "lq_idx_value": 4,
                    "update_addr_valid": 1,
                    "need_rep": 0,
                },
                1: {
                    "valid": 1,
                    "lq_idx_value": 4,
                    "update_addr_valid": 1,
                    "need_rep": 0,
                },
            }
        )
    # A valid=0 toxic payload is allowed (valid-gating scenario).
    toxic = build_dispatch_request(
        {
            3: {
                "valid": 0,
                "rob_flag": 0,
                "rob_value": 0xAA,
                "is_former": 0,
                "lq_flag": 0,
                "lq_value": 0,
                "num_ls_elem": 5,
            }
        }
    )
    assert toxic[3]["valid"] == 0 and toxic[3]["rob_value"] == 0xAA

    # Minimal legal transaction builders and independent criteria.
    dispatch_req = minimal_single_stream_dispatch()
    assert dispatch_req[0]["valid"] == 1
    assert dispatch_req[0]["num_ls_elem"] == 1
    assert all(lane["valid"] == 0 for lane in dispatch_req[1:])
    writeback_req = minimal_completion_writeback()
    assert writeback_req[0] == {
        "valid": 1,
        "lq_idx_value": 0,
        "update_addr_valid": 1,
        "need_rep": 0,
    }
    assert advance_lq_pointer(0, 119, 1) == (1, 0)
    assert advance_lq_pointer(1, 119, 1) == (0, 0)
    assert advance_lq_pointer(0, 0, 1) == (0, 1)
    baseline = reset_baseline_expected_outputs()
    assert baseline["ld_wb_ptr_flag"] == 0 and baseline["ld_wb_ptr_value"] == 0
    assert baseline["lq_deq_bits"] == "<don't-care>"
    release = single_stream_release_expected(0, 0)
    assert release == {
        "release_event_count": 1,
        "released_count": 1,
        "ld_wb_ptr_flag": 0,
        "ld_wb_ptr_value": 1,
        "lq_redirect_valid": 0,
        "lq_recover_stall": 0,
    }

    # Phase distinction on a real rising edge: emission, acceptance, response.
    await env.reset()
    outcome = await env.emit_dispatch(dispatch_req)
    assert outcome.emitted.dispatch is not None
    assert outcome.accepted.tick == outcome.tick
    assert outcome.accepted.dispatch_lanes == (0,)
    assert outcome.accepted.dispatch_streams == 1
    assert outcome.accepted.writeback_entries == ()
    assert outcome.response.to_mapping() == dict(
        zip(
            (
                "ld_wb_ptr_flag",
                "ld_wb_ptr_value",
                "lq_deq_valid",
                "lq_deq_bits",
                "lq_redirect_valid",
                "lq_redirect_flag",
                "lq_redirect_value",
                "lq_recover_stall",
            ),
            outcome.snapshot.out,
        )
    )
    # A valid=0 lane is emitted but not accepted.
    idle_outcome = await env.emit_dispatch(
        {
            0: {
                "valid": 0,
                "rob_flag": 0,
                "rob_value": 0,
                "is_former": 0,
                "lq_flag": 0,
                "lq_value": 0,
                "num_ls_elem": 0,
            }
        }
    )
    assert idle_outcome.emitted.dispatch is not None
    assert idle_outcome.accepted.dispatch_lanes == ()
    assert idle_outcome.accepted.dispatch_streams == 0
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_coverage_snapshot_keys_match_contract(env):
    snap = await env.reset()
    snapshot = snap.to_coverage_snapshot()
    coverage_path = pathlib.Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location("vlq_coverage_selftest", coverage_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert set(snapshot) == set(module.REQUIRED_SNAPSHOT_KEYS)
    assert module.validate_coverage_schema()["groups"] == 12
    assert env.processed_count == env.monitor.captured_count
    await env.finish()
