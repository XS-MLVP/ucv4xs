"""Facility self-checks for the AgeDetector_36 transaction environment.

These cases validate the current interaction, sampling, comparison and
coverage-consumption chain with positive and single-error controls.  They are
marked selftest+envcheck and are NOT DUT functional scenario evidence.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from env import DRIVER_FIELDS
from transactions import (
    BeatRequest,
    FacilityError,
    IllegalStimulusError,
    TransactionPhase,
    bitmask,
    onehot,
)


def _enq(*ports: int, ready: int = 0, deq: int = 0, reset: int = 0) -> BeatRequest:
    return BeatRequest(enq_ports=tuple(ports), deq=deq, ready=ready, reset=reset)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_control_chain(env):
    """Legal interaction chain: reset, multi-enq order, ready, delete, reuse."""
    assert set(env.driver.bits.keys()) == set(DRIVER_FIELDS)
    assert "clock" not in env.driver.bits

    await env.reset()
    obs = []
    obs.append(await env.apply(_enq(onehot(5), onehot(2), 0)))
    assert obs[-1].pre_io_out == 0
    assert obs[-1].post_io_out == 0
    assert obs[-1].post_order == (5, 2)

    obs.append(await env.apply(BeatRequest.idle(ready=bitmask(5, 2))))
    assert obs[-1].pre_io_out == onehot(5)
    assert obs[-1].post_io_out == onehot(5)

    obs.append(await env.apply(BeatRequest.idle(ready=bitmask(2))))
    assert obs[-1].pre_io_out == onehot(2)
    assert obs[-1].post_io_out == onehot(2)

    obs.append(await env.apply(BeatRequest.idle(ready=0)))
    assert obs[-1].pre_io_out == 0
    assert obs[-1].post_io_out == 0

    # Delete oldest while stale ready still contains it: pre is compared,
    # post-edge is documented out-of-domain and must not be compared/sampled.
    obs.append(
        await env.apply(
            BeatRequest(enq_ports=(0, 0, 0), deq=onehot(5), ready=bitmask(5, 2), reset=0)
        )
    )
    assert obs[-1].pre_io_out == onehot(5)
    assert obs[-1].post_legal is False
    assert obs[-1].post_compared is False
    assert obs[-1].post_alive == onehot(2)

    obs.append(await env.apply(BeatRequest.idle(ready=bitmask(2))))
    assert obs[-1].pre_io_out == onehot(2)

    obs.append(
        await env.apply(
            BeatRequest(enq_ports=(0, 0, 0), deq=onehot(2), ready=bitmask(2), reset=0)
        )
    )
    assert obs[-1].post_legal is False
    assert obs[-1].post_alive == 0

    obs.append(await env.apply(BeatRequest.idle(ready=0)))
    assert obs[-1].pre_io_out == 0
    assert obs[-1].post_alive == 0

    # Reuse deleted ID 2 as a new young item.
    obs.append(await env.apply(_enq(0, onehot(2), 0)))
    assert obs[-1].post_order == (2,)
    obs.append(await env.apply(BeatRequest.idle(ready=bitmask(2))))
    assert obs[-1].pre_io_out == onehot(2)
    assert obs[-1].post_io_out == onehot(2)

    summary = await env.finish()
    assert summary["failures"] == 0
    assert summary["scoreboard_failed"] == 0
    assert summary["pre_compared"] == 12
    assert summary["post_compared"] == 10
    assert summary["post_out_of_domain"] == 2
    assert summary["compared_beats"] == 12
    assert summary["selected_ids"] == (2, 5)
    assert summary["model_alive"] == onehot(2)
    assert summary["model_order"] == (2,)
    assert summary["offered_beats"] == 12
    assert summary["launched_beats"] == 12
    assert summary["accepted_beats"] == 12
    assert summary["observed_beats"] == 12
    assert summary["completed_beats"] == 12
    assert summary["outstanding"] == 0
    assert summary["rejected_requests"] == 0
    assert summary["cancelled_lifecycles"] == 0
    assert summary["conservation_ok"] is True

    order_report = env.coverage.groups["G-ORDER"].report()
    assert order_report["schema"]["name"] == "agedetector36_order"
    # Selftest runs are gated by the runner: they must not add official
    # functional coverage credit.
    assert order_report["samples"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_transaction_lifecycle_phases(env):
    """Launch, acceptance, observation and completion are distinct API points."""
    await env.reset()
    request = BeatRequest.idle(ready=0)

    txn = await env.launch(request)
    assert txn.phase is TransactionPhase.LAUNCHED
    assert txn.launched is True
    assert txn.accepted is False
    assert txn.completed is False
    assert txn.pre_snapshot is not None
    assert txn.post_snapshot is None
    assert env.outstanding == 1
    assert env.active_transaction is txn

    with pytest.raises(FacilityError) as excinfo:
        await env.launch(BeatRequest.idle(ready=0))
    assert "transaction already active" in str(excinfo.value)

    await env.accept(txn)
    assert txn.phase is TransactionPhase.ACCEPTED
    assert txn.accepted is True
    assert txn.post_snapshot is None

    obs = await env.observe(txn)
    assert txn.phase is TransactionPhase.OBSERVED
    assert txn.observation is obs
    assert obs.pre_compared is True
    assert obs.post_compared is True

    with pytest.raises(FacilityError) as excinfo:
        await env.finish()
    assert "outstanding transaction" in str(excinfo.value)

    completed = await env.complete(txn)
    assert completed is txn
    assert txn.phase is TransactionPhase.COMPLETED
    assert txn.completed is True
    assert env.outstanding == 0
    assert env.active_transaction is None

    summary = await env.finish()
    assert summary["offered_beats"] == 3
    assert summary["launched_beats"] == 3
    assert summary["accepted_beats"] == 3
    assert summary["observed_beats"] == 3
    assert summary["completed_beats"] == 3
    assert summary["conservation_ok"] is True


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_cancels_lifecycles_accounting(env):
    """Reset records cancelled lifecycles without claiming reset output proves them."""
    await env.reset()
    await env.apply(BeatRequest.enqueue((5, 2), deq=0, ready=0, reset=0))
    assert env.summary()["cancelled_lifecycles"] == 0

    await env.reset()
    summary = await env.finish()
    assert summary["cancelled_lifecycles"] == 2
    assert summary["model_alive"] == 0
    assert summary["model_order"] == ()
    assert summary["conservation_ok"] is True


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_error_wrong_expected(env):
    """A wrong numeric-min oracle must fail at the io_out Scoreboard checkpoint."""
    await env.reset()
    await env.apply(_enq(onehot(5), onehot(2), 0))

    before = env.summary()

    def wrong_numeric_min(ready, order):
        for uid in sorted(order):
            if ready & (1 << uid):
                return 1 << uid
        return 0

    env.checker.model.expected_output = wrong_numeric_min
    with pytest.raises(ScoreboardMismatch) as excinfo:
        await env.apply(BeatRequest.idle(ready=bitmask(5, 2)))

    error = excinfo.value
    assert error.name == "agedetector36.io_out"
    assert error.expected == onehot(2)
    assert error.actual == onehot(5)

    after = env.summary()
    assert after["failures"] == before["failures"] + 1
    assert after["scoreboard_failed"] == before["scoreboard_failed"] + 1
    assert after["compared_beats"] == before["compared_beats"]
    assert after["failed_beats"] == before["failed_beats"] + 1
    assert after["conservation_ok"] is False


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_error_illegal_domain_rejected(env):
    """Illegal ready subset and duplicate alive enqueue must be rejected pre-drive."""
    await env.reset()
    baseline = env.summary()

    with pytest.raises(IllegalStimulusError) as excinfo:
        await env.apply(BeatRequest.idle(ready=onehot(3)))
    assert "not a subset of alive" in str(excinfo.value)
    assert env.summary()["compared_beats"] == baseline["compared_beats"]
    assert env.summary()["rejected_requests"] == baseline["rejected_requests"] + 1

    await env.apply(_enq(onehot(5), 0, 0))
    with pytest.raises(IllegalStimulusError) as excinfo:
        await env.apply(_enq(onehot(5), 0, 0))
    assert "duplicate enqueue of alive" in str(excinfo.value)

    with pytest.raises(IllegalStimulusError) as excinfo:
        BeatRequest(enq_ports=(onehot(1), onehot(1), 0), deq=0, ready=0, reset=0)
    assert "distinct IDs" in str(excinfo.value)

    with pytest.raises(IllegalStimulusError) as excinfo:
        BeatRequest(enq_ports=(0, 0, 0), deq=0, ready=onehot(0), reset=1)
    assert "reset=1 requires" in str(excinfo.value)

    # Missing and unknown fields are rejected at construction, not defaulted.
    with pytest.raises(IllegalStimulusError) as excinfo:
        BeatRequest(enq_ports=(0, 0, 0), deq=0, ready=0)
    assert "missing BeatRequest field" in str(excinfo.value)

    with pytest.raises(IllegalStimulusError) as excinfo:
        BeatRequest(enq_ports=(0, 0, 0), deq=0, ready=0, reset=0, clock=1)
    assert "unknown BeatRequest field" in str(excinfo.value)

    with pytest.raises(IllegalStimulusError) as excinfo:
        BeatRequest.from_mapping({"enq_ports": (0, 0, 0), "deq": 0, "ready": 0})
    assert "missing BeatRequest field" in str(excinfo.value)

    mapping = {"enq_ports": (0, 0, 0), "deq": 0, "ready": 0, "reset": 0}
    assert BeatRequest.from_mapping(mapping) == BeatRequest.idle(0)
    assert BeatRequest.from_mapping(mapping).as_fields() == mapping


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_error_snapshot_consistency(env):
    """Corrupted/missing snapshot fields must raise FacilityError, not compare."""
    await env.reset()
    request = BeatRequest.idle(ready=0)
    good = env.ports.sample().as_dict()

    bad_input = dict(good)
    bad_input["io_ready"] = onehot(0)
    with pytest.raises(FacilityError) as excinfo:
        env.checker.observe(request, bad_input, good, scenario="selftest")
    assert "differs from driven" in str(excinfo.value)

    missing_output = dict(good)
    del missing_output["io_out"]
    with pytest.raises(FacilityError) as excinfo:
        env.checker.observe(request, missing_output, good, scenario="selftest")
    assert "missing public output io_out" in str(excinfo.value)

    assert env.summary()["failures"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_aux_selfcheck_group_isolated(env):
    """Auxiliary capture=False coverage group works locally and stays separate."""
    env.coverage.sample_selfcheck(0, 0)
    report = env.coverage.aux_report()
    assert report["instance"] == "agedetector36.aux_selfcheck"
    assert report["samples"] >= 1
    assert env.coverage.aux_group not in env.coverage.groups.values()
