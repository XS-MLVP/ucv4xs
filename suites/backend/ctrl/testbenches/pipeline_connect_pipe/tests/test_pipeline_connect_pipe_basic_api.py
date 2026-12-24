"""Real-DUT functional checks for the basic transaction API.

These ``@pytest.mark.api`` cases drive the real native DUT only through the
environment transaction API.  They keep four phases distinct:

* request issue (``offer_receipt`` drives the request);
* actual accept (the sampled ``io_in_valid & io_in_ready`` fire);
* response presentation (``out_valid`` snapshot returned by ``present``);
* finish (``consume`` plus checker conservation in ``finish``).

Expected payloads come from the immutable request built before driving
(``OfferReceipt.transaction`` / ``InTransaction``), never from a DUT internal
register and never from the observed output.  Every accepted identity is
consumed before ``finish`` so the transfer obligation is explicit.

Declared verification scenarios exercised here (see
``docs/spec/verification/PipelineConnectPipe.md``):

* ``S-ACCEPT-EMPTY`` / ``S-LATENCY-EMPTY`` -- accept into an empty pipeline,
  no same-cycle bypass, exactly one-cycle presentation, then hold.
* ``S-READY-COUPLE`` -- ``io_in_ready`` follows ``io_out_ready``.
* ``S-ACCEPT-FULL-BLOCKED`` -- a full pipeline rejects a new offer and keeps the
  resident transaction.
* ``S-RELEASE-DRAIN`` -- consuming without a same-cycle accept empties the
  pipeline on the next sample.
* ``S-B2B-SINGLE`` -- one edge consumes the resident transaction and accepts a
  new one without a bubble.
* ``S-PAYLOAD-ALL0`` / ``S-PAYLOAD-ALL1`` / ``S-PAYLOAD-MIXED`` -- every one of
  the 65 payload fields is transparent field-by-field.
"""

import pytest

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.checker import compare_payload
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.env.driver import DriverError
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import (
    InTransaction,
    OfferReceipt,
    PAYLOAD_NAMES,
    TransactionError,
)

pytestmark = pytest.mark.api


def _complete_fields(**overrides):
    fields = {name: 0 for name in PAYLOAD_NAMES}
    fields.update(overrides)
    return fields


def _assert_conserved(env, accepted, completed, cancelled=0):
    """Bounded close-out: every accepted identity is completed or cancelled."""
    status = env.finish()
    assert status.accepted == accepted
    assert status.completed == completed
    assert status.cancelled == cancelled
    assert status.outstanding == 0
    assert status.accepted == status.completed + status.cancelled
    return status


@pytest.mark.scenario("S-ACCEPT-EMPTY", "S-LATENCY-EMPTY")
async def test_api_issue_accept_present_consume_are_distinct(pipeline_connect_pipe__env):
    """Scenarios S-ACCEPT-EMPTY, S-LATENCY-EMPTY.

    The accept sample must show ``io_out_valid=0`` (no same-cycle bypass); the
    very next sample must present the request with exactly the accepted
    payload, and that same transaction must still be present one sample later.
    """
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction("mixed")

    receipt = await env.offer_receipt(transaction)
    assert isinstance(receipt, OfferReceipt)
    assert receipt.transaction is transaction
    assert receipt.accepted is True
    # S-ACCEPT-EMPTY: fired at the input, not bypassed to the output same cycle.
    assert receipt.snapshot.in_valid == 1
    assert receipt.snapshot.in_ready == 1
    assert receipt.snapshot.out_valid == 0

    status = env.status()
    assert status.accepted == 1
    assert status.completed == 0
    assert status.outstanding == 1

    presented = await env.present()
    assert presented.valid == 1
    compare_payload(
        transaction.fields, presented.fields, presented.x_mask, "api-present"
    )

    # S-LATENCY-EMPTY: one sample later the same transaction is still resident
    # (it is not a second, independently presented transaction).
    held = await env.step(out_ready=0)
    assert held.out_valid == 1
    compare_payload(transaction.fields, held.out_fields, held.out_xmask, "api-hold")

    await env.consume()
    _assert_conserved(env, 1, 1)


@pytest.mark.scenario("S-READY-COUPLE")
async def test_api_blocked_issue_is_not_accept(pipeline_connect_pipe__env):
    """Scenario S-READY-COUPLE.

    With ``io_out_ready=0`` the coupled ``io_in_ready`` must be 0, so the held
    request is not accepted while blocked; relaxing ready then fires it.
    """
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction("ones")

    receipt = await env.offer_receipt(transaction, out_ready=0, keep=True)
    assert receipt.accepted is False
    assert receipt.snapshot.in_ready == 0
    assert receipt.snapshot.out_ready == 0
    assert env.status().accepted == 0

    snapshot = await env.step(out_ready=1)
    assert snapshot.in_valid == 1
    assert snapshot.in_ready == 1
    assert env.status().accepted == 1

    presented = await env.present()
    compare_payload(
        transaction.fields, presented.fields, presented.x_mask, "api-blocked-present"
    )
    await env.consume()
    _assert_conserved(env, 1, 1)


@pytest.mark.scenario("S-ACCEPT-FULL-BLOCKED")
async def test_api_full_pipeline_blocks_new_offer(pipeline_connect_pipe__env):
    """Scenario S-ACCEPT-FULL-BLOCKED.

    The resident transaction A is presented while ``io_out_ready=0``.  A new
    offer B must not fire and must not overwrite A.  A is then released legally
    by consuming it coincident with accepting B (the only legal way out of a
    held blocked offer).
    """
    env = pipeline_connect_pipe__env
    held_txn = env.new_transaction("mixed")
    assert (await env.offer_receipt(held_txn, out_ready=1)).accepted is True

    hold = await env.step(out_ready=0)
    assert hold.out_valid == 1
    assert hold.in_ready == 0
    compare_payload(held_txn.fields, hold.out_fields, hold.out_xmask, "full-hold-A")

    blocked_txn = env.new_transaction("ones")
    assert dict(blocked_txn.fields) != dict(held_txn.fields)

    receipt = await env.offer_receipt(blocked_txn, out_ready=0, keep=True)
    assert receipt.accepted is False
    assert receipt.snapshot.in_valid == 1
    assert receipt.snapshot.in_ready == 0
    assert receipt.snapshot.out_valid == 1
    compare_payload(
        held_txn.fields,
        receipt.snapshot.out_fields,
        receipt.snapshot.out_xmask,
        "full-blocked-A",
    )

    again = await env.step(out_ready=0)
    assert again.in_ready == 0
    assert again.out_valid == 1
    compare_payload(
        held_txn.fields, again.out_fields, again.out_xmask, "full-blocked-A-hold"
    )
    assert env.status().accepted == 1

    # Release: consume A and accept the still-held B on the same edge.
    replaced = await env.offer_receipt(blocked_txn, out_ready=1, right_out_fire=1)
    assert replaced.accepted is True
    assert replaced.snapshot.out_valid == 1
    compare_payload(
        held_txn.fields,
        replaced.snapshot.out_fields,
        replaced.snapshot.out_xmask,
        "full-release-A",
    )

    presented = await env.present()
    compare_payload(
        blocked_txn.fields, presented.fields, presented.x_mask, "full-release-B"
    )
    await env.consume()
    _assert_conserved(env, 2, 2)


@pytest.mark.scenario("S-RELEASE-DRAIN")
async def test_api_release_drain_clears_valid(pipeline_connect_pipe__env):
    """Scenario S-RELEASE-DRAIN.

    Consuming A with no same-cycle accept must drop ``io_out_valid`` on the
    next sample, and A must not be re-presented.
    """
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction("mixed")
    assert (await env.offer_receipt(transaction, out_ready=1)).accepted is True

    presented = await env.present()
    compare_payload(
        transaction.fields, presented.fields, presented.x_mask, "drain-present"
    )

    fire = await env.step(out_ready=1, right_out_fire=1)
    assert fire.out_valid == 1
    drained = await env.step(out_ready=1, right_out_fire=0)
    assert drained.out_valid == 0
    assert env.status().completed == 1

    _assert_conserved(env, 1, 1)


@pytest.mark.scenario("S-B2B-SINGLE")
async def test_api_b2b_single_replaces_without_bubble(pipeline_connect_pipe__env):
    """Scenario S-B2B-SINGLE.

    A single edge consumes resident A and accepts B; the immediately following
    sample must be B (no empty cycle) and A must not repeat.
    """
    env = pipeline_connect_pipe__env
    first = env.new_transaction("mixed")
    assert (await env.offer_receipt(first, out_ready=1)).accepted is True
    held = await env.step(out_ready=0)
    assert held.out_valid == 1
    compare_payload(first.fields, held.out_fields, held.out_xmask, "b2b-hold-A")

    second = env.new_transaction("ones")
    assert dict(second.fields) != dict(first.fields)

    replace = await env.offer_receipt(second, out_ready=1, right_out_fire=1)
    assert replace.accepted is True
    assert replace.snapshot.out_valid == 1
    compare_payload(
        first.fields, replace.snapshot.out_fields, replace.snapshot.out_xmask, "b2b-consume-A"
    )
    status = env.status()
    assert status.accepted == 2
    assert status.completed == 1
    assert status.outstanding == 1

    presented = await env.present()
    assert presented.valid == 1
    compare_payload(second.fields, presented.fields, presented.x_mask, "b2b-present-B")
    await env.consume()
    _assert_conserved(env, 2, 2)


@pytest.mark.scenario("S-PAYLOAD-ALL0", "S-PAYLOAD-ALL1", "S-PAYLOAD-MIXED")
@pytest.mark.parametrize(
    "payload_class",
    [
        pytest.param("zero", id="all0"),
        pytest.param("ones", id="all1"),
        pytest.param("mixed", id="mixed"),
    ],
)
async def test_api_payload_transparency(pipeline_connect_pipe__env, payload_class):
    """Scenarios S-PAYLOAD-ALL0, S-PAYLOAD-ALL1, S-PAYLOAD-MIXED (one per param).

    The independent expected value is the request snapshot built before
    driving; all 65 fields are compared on the presented output.  All-zero, all
    per-width-ones and per-field mixed patterns expose truncation, masks and
    field cross-talk.
    """
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction(payload_class)
    assert set(transaction.fields) == set(PAYLOAD_NAMES)
    assert len(PAYLOAD_NAMES) == 66

    receipt = await env.offer_receipt(transaction, out_ready=1)
    assert receipt.accepted is True
    assert receipt.snapshot.out_valid == 0

    presented = await env.present()
    assert presented.valid == 1
    compare_payload(
        transaction.fields,
        presented.fields,
        presented.x_mask,
        "payload-%s" % payload_class,
    )
    await env.consume()
    _assert_conserved(env, 1, 1)


async def test_api_rejects_illegal_domain_at_boundaries(pipeline_connect_pipe__env):
    """API legal-domain gate (precondition for later legal scenarios).

    Not a DUT functional scenario and not credited as one: it only proves that
    invalid transactions and non-0/1 control levels are rejected before any pin
    is driven, so valid scenarios are not silently coerced from illegal input.
    """
    env = pipeline_connect_pipe__env
    with pytest.raises(TransactionError, match="payload_class"):
        env.new_transaction("bogus")

    transaction = env.new_transaction("mixed")
    with pytest.raises(TransactionError, match="out_ready"):
        await env.offer_receipt(transaction, out_ready=2)

    with pytest.raises(DriverError):
        env.driver.drive(object())

    fields = _complete_fields(instr=0)
    fields["unknown_field"] = 1
    with pytest.raises(TransactionError, match="unknown"):
        InTransaction(uid=0, fields=fields)

    with pytest.raises(TransactionError, match="missing"):
        InTransaction(uid=0, fields={"instr": 0})

    with pytest.raises(TransactionError, match="does not fit"):
        InTransaction(uid=1, fields=_complete_fields(instr=1 << 32))

    with pytest.raises(TransactionError, match="uid"):
        InTransaction(uid=-1, fields=_complete_fields())
