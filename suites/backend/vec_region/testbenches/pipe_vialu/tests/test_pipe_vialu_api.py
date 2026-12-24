"""Real native-DUT basic transaction API functional tests for IssuePipeVialu.

Each case drives a legal transaction through the environment transaction API
(``env.reset / offer / step / receive / finish``) over the real picker-generated
DUT.  Expected values come only from the offered-request history and the
confirmed ``M-API-*`` minimal-transaction contracts in
``docs/spec/verification/IssuePipeVialu.md`` -- never from a DUT output.

The cases are the ``@pytest.mark.api`` functional selection, not self-check.
No physical pin or clock is touched here; the environment owns the single driver,
the single sampling monitor and the ``Execution``.

Contract reference (verification spec, "最小合法事务与独立判据"):

* M-API-RESET  - release with no request: ex0/writeback/wakeup idle, no spurious,
  ledger offer=accept=complete=0.
* M-API-SINGLE - one legal uop present for one edge: accepted, exactly one
  ``ex0.out.valid`` at the fixed four-stage latency with the request identity,
  ledger conserved ``outstanding=0``.
* M-API-HOLD   - single uop then N>=2 empty edges: no second completion, no
  duplicate identity, exactly one completion.
* M-API-DOMAIN - unknown/missing/over-width/illegal-encoding/mutually-exclusive
  requests are refused before any pin write; the offered counter is unchanged and
  a deliberate ``probe=True`` stays labelled out-of-domain.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu.env import StimulusDomainError, Uop


# Fixed is0 -> is1 -> is2 -> ex0 advance from confirmed ``#P-INGRESS``; the
# contract response is read inside a bounded window, not by scanning for a value.
PIPELINE_LATENCY = 4


async def _collect(env, cycles):
    """Advance ``cycles`` empty edges and return the per-edge snapshots in order."""

    snapshots = []
    for _ in range(cycles):
        snapshots.append(await env.step(1))
    return snapshots


@pytest.mark.api
@pytest.mark.scenario("S-RESET-RELEASE")
async def test_m_api_reset_release_is_idle(pipe_vialu__env):
    """M-API-RESET: reset release with no request leaves every output idle."""

    env = pipe_vialu__env
    snapshot = await env.reset()

    assert snapshot.ex0_valid == 0, "C-RESET: ex0.out.valid must be 0 after reset release"
    assert snapshot.is1_success == 0, "C-RESET: resp.is1.success must be 0 when no transaction is in flight"
    assert snapshot.is0_fail == 0, "C-RESET: resp.is0.fail must be 0 when no transaction is presented"
    assert snapshot.vpwb_wen == 0, "C-RESET: vpwb.out.wen must be 0 after reset release"
    assert snapshot.wakeup_wen == 0, "C-RESET: wakeup.wen must be 0 after reset release"
    env.check_constant_zero()

    for index in range(3):
        idle = await env.step(1)
        assert idle.is_idle(), (
            f"C-RESET: cycle {index} after reset release shows an active output "
            f"(ex0_valid={idle.ex0_valid}, is1_success={idle.is1_success}, "
            f"is0_fail={idle.is0_fail}, vpwb_wen={idle.vpwb_wen}, "
            f"wakeup_wen={idle.wakeup_wen})"
        )

    summary = await env.finish(observe_cycles=2)
    assert summary["offered"] == 0, f"C-RESET: offered must stay 0, got {summary['offered']}"
    assert summary["accepted"] == 0, f"C-RESET: accepted must stay 0, got {summary['accepted']}"
    assert summary["completed"] == 0, f"C-RESET: completed must stay 0, got {summary['completed']}"
    assert summary["cancelled"] == 0, f"C-RESET: cancelled must stay 0, got {summary['cancelled']}"
    assert summary["outstanding"] == 0, f"C-RESET: outstanding must stay 0, got {summary['outstanding']}"


@pytest.mark.api
@pytest.mark.scenario("S-INGRESS-SINGLE")
async def test_m_api_single_completes_once_with_request_identity(pipe_vialu__env):
    """M-API-SINGLE: one legal uop yields exactly one identity-correct completion."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0x5A, uopIdx=2, chanelIdx=1, pdest=0x10, latency=0)

    offer = await env.offer(uop)
    assert offer.presented is True, "M-API-SINGLE: the request must be presented for one edge"
    assert offer.accepted is True, "M-API-SINGLE: a valid, non-cancelled uop must be accepted into is0"
    assert offer.cancelled is False, "M-API-SINGLE: no is0 failure is driven, so the uop must not be cancelled"
    assert offer.is0_fail == 0, "M-API-SINGLE: resp.is0.fail must be 0 (only RdFail&LdCancel fails)"
    assert offer.snapshot.ex0_valid == 0, (
        "M-API-SINGLE: acceptance edge must not already be an ex0 completion"
    )

    snapshots = await _collect(env, PIPELINE_LATENCY + 2)
    ex0_cycles = [i for i, snapshot in enumerate(snapshots) if snapshot.ex0_valid]
    assert len(ex0_cycles) == 1, (
        f"M-API-SINGLE: ex0.out.valid must occur exactly once, observed on cycles {ex0_cycles}"
    )
    index = ex0_cycles[0]
    assert index <= PIPELINE_LATENCY, (
        f"M-API-SINGLE: first ex0 response must be within the fixed {PIPELINE_LATENCY}-stage "
        f"latency, observed at cycle {index}"
    )

    response = snapshots[index]
    assert response.ex0_identity() == (0, 0x5A, 0, 2), (
        "M-API-SINGLE: ex0 ctrl robIdx_flag/value/isFormer/uopIdx must match the request, "
        f"got {response.ex0_identity()}"
    )
    assert any(snapshot.is1_success for snapshot in snapshots), (
        "M-API-SINGLE: a real accepted uop must produce the is1 success progression pulse"
    )
    assert all(snapshot.get("out_is1Resp_fail") == 0 for snapshot in snapshots), (
        "M-API-SINGLE: resp.is1.fail is a contract constant 0"
    )

    summary = await env.finish(observe_cycles=2)
    assert summary["offered"] == 1, f"M-API-SINGLE: offered must be 1, got {summary['offered']}"
    assert summary["accepted"] == 1, f"M-API-SINGLE: accepted must be 1, got {summary['accepted']}"
    assert summary["completed"] == 1, f"M-API-SINGLE: completed must be 1, got {summary['completed']}"
    assert summary["cancelled"] == 0, f"M-API-SINGLE: cancelled must be 0, got {summary['cancelled']}"
    assert summary["outstanding"] == 0, f"M-API-SINGLE: outstanding must be 0, got {summary['outstanding']}"


@pytest.mark.api
@pytest.mark.scenario("S-INGRESS-HOLD")
async def test_m_api_hold_has_no_second_completion(pipe_vialu__env):
    """M-API-HOLD: empty edges after a single uop never create a second completion."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0x33, uopIdx=1, pdest=0x21, latency=0)
    offer = await env.offer(uop)
    assert offer.accepted is True, "M-API-HOLD: the single legal uop must be accepted"

    # Hold in_is0Next_valid=0 (the driver already de-asserted it) for N>=2 extra
    # edges beyond the fixed completion so a duplicate would be observed here.
    snapshots = await _collect(env, PIPELINE_LATENCY + 4)
    ex0_cycles = [i for i, snapshot in enumerate(snapshots) if snapshot.ex0_valid]
    assert len(ex0_cycles) == 1, (
        f"M-API-HOLD: exactly one ex0 completion expected while holding, observed on cycles {ex0_cycles}"
    )
    assert snapshots[ex0_cycles[0]].ex0_identity() == (0, 0x33, 0, 1), (
        "M-API-HOLD: the single completion must carry the request identity"
    )
    assert env.counts["completed"] == 1, (
        f"M-API-HOLD: exactly one completion expected, ledger reports {env.counts['completed']}"
    )
    assert env.ledger.duplicates == [], f"M-API-HOLD: duplicate completion identities {env.ledger.duplicates}"

    summary = await env.finish(observe_cycles=3)
    assert summary["offered"] == 1, f"M-API-HOLD: offered must be 1, got {summary['offered']}"
    assert summary["accepted"] == 1, f"M-API-HOLD: accepted must be 1, got {summary['accepted']}"
    assert summary["completed"] == 1, f"M-API-HOLD: completed must remain 1, got {summary['completed']}"
    assert summary["outstanding"] == 0, f"M-API-HOLD: outstanding must be 0, got {summary['outstanding']}"


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-ILLEGAL")
async def test_m_api_domain_rejects_out_of_domain_before_drive(pipe_vialu__env):
    """M-API-DOMAIN: out-of-domain requests are refused before any pin is driven."""

    env = pipe_vialu__env
    await env.reset()

    # Unknown producer field: refused by the dataclass constructor.
    with pytest.raises(TypeError):
        Uop(not_a_producer_field=1)
    # Missing required identity via the legal factory.
    with pytest.raises(TypeError):
        Uop.legal(uopIdx=0)
    # Over-width producer field.
    with pytest.raises(StimulusDomainError):
        Uop(robIdx_value=0x100, uopIdx=0)
    # Illegal vsew element-width encoding.
    with pytest.raises(StimulusDomainError):
        Uop(robIdx_value=1, uopIdx=0, vtype_vsew=5)
    # gp/fp/vp mutual exclusion on one source.
    with pytest.raises(StimulusDomainError):
        Uop(robIdx_value=1, uopIdx=0, gpRen_0=1, vpRen_0=1)
    # A non-Uop object is refused at the offer entry, before the driver writes.
    with pytest.raises(StimulusDomainError):
        await env.offer({"robIdx_value": 1, "uopIdx": 0})

    # The refused requests must not have reached the pins: nothing was offered.
    assert env.counts["offered"] == 0, (
        f"M-API-DOMAIN: refused requests must not be driven, offered={env.counts['offered']}"
    )

    # A deliberate out-of-domain probe is admitted only when explicitly labelled.
    probe = Uop(robIdx_value=1, uopIdx=0, gpRen_0=1, vpRen_0=1, probe=True)
    assert probe.probe is True, "M-API-DOMAIN: an explicit probe must stay labelled out-of-domain"

    # A legal request afterwards still works, proving no illegal drive occurred.
    legal = Uop.legal(robIdx_value=0x44, uopIdx=1, latency=0)
    offer = await env.offer(legal)
    assert offer.accepted is True, "M-API-DOMAIN: a legal request after the refusals must be accepted"
    response = await env.receive(timeout_cycles=PIPELINE_LATENCY + 4)
    assert response is not None, (
        "M-API-DOMAIN: the legal request must produce an ex0 response within the bounded window"
    )
    assert response.ex0_identity() == (0, 0x44, 0, 1), (
        f"M-API-DOMAIN: legal completion identity mismatch, got {response.ex0_identity()}"
    )

    assert env.counts["offered"] == 1, (
        f"M-API-DOMAIN: only the single legal request should count, offered={env.counts['offered']}"
    )
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 1, f"M-API-DOMAIN: completed must be 1, got {summary['completed']}"
    assert summary["outstanding"] == 0, f"M-API-DOMAIN: outstanding must be 0, got {summary['outstanding']}"
