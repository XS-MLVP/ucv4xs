"""Constrained-random real-DUT scenarios for PipelineConnectPipe.

Only the two active scenarios whose legal space is genuinely too large to
enumerate exhaustively are randomised here:

* ``S-PAYLOAD-MIXED`` -- the payload value space is ``2 ** sum(widths)`` over
  the 65 fields.  The directed tests pin the all-zero, per-width all-ones and
  walking-one boundaries; a seeded sweep of distinct random payloads adds many
  more input values while still comparing every field bit-exactly.
* ``S-B2B-MULTI`` -- the length of a same-cycle consume/accept run and the
  payload of each accepted transaction form an unbounded history.  A seeded
  random run length (and random payloads) exercises that history beyond the
  fixed three-cycle directed template.

Every expected value is the immutable request snapshot built before driving,
never a DUT internal register or the observed output.  The 65-field comparison,
the same-edge consumption check and the ``accepted == completed + cancelled``
completion obligation are identical to the directed tests.

The stimulus RNG is seeded with the same request seed the fixture passes to the
native DUT constructor (``conftest.py`` builds ``+verilator+seed+<seed>`` from
``--toffee_ut_seed``), so reruns with the planned full-run seed 20261203 are
reproducible.
"""

import random

import pytest

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.checker import compare_payload
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import InTransaction, PAYLOAD_NAMES, PAYLOAD_WIDTHS


RANDOM_SEED = 20261203
PAYLOAD_SWEEP = 24
B2B_RUN_MIN = 6
B2B_RUN_MAX = 12


def _random_fields(rng):
    return {name: rng.randrange(1 << PAYLOAD_WIDTHS[name]) for name in PAYLOAD_NAMES}


def _random_transaction(rng, uid):
    return InTransaction(uid=uid, fields=_random_fields(rng))


def _conserved(env, accepted, completed):
    status = env.finish()
    assert status.accepted == accepted
    assert status.completed == completed
    assert status.cancelled == 0
    assert status.outstanding == 0
    assert status.accepted == status.completed + status.cancelled
    return status


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD-MIXED")
async def test_random_payload_sweep(pipeline_connect_pipe__env):
    """S-PAYLOAD-MIXED: seeded random payloads are transparent field-by-field.

    Each iteration builds a fresh random 65-field request before driving, checks
    that the accept edge does not bypass to the output, compares all 65 output
    fields against that snapshot on the next posedge, consumes it and requires
    the pipe to drain.  ``env.finish()`` then proves every accepted identity was
    completed with none outstanding.
    """
    env = pipeline_connect_pipe__env
    rng = random.Random(RANDOM_SEED)
    for index in range(PAYLOAD_SWEEP):
        transaction = _random_transaction(rng, index)
        receipt = await env.offer_receipt(transaction, out_ready=1)
        assert receipt.accepted is True
        assert receipt.snapshot.out_valid == 0

        presented = await env.present()
        assert presented.valid == 1
        compare_payload(
            transaction.fields,
            presented.fields,
            presented.x_mask,
            "random-payload-%d" % index,
        )
        await env.consume()

    _conserved(env, PAYLOAD_SWEEP, PAYLOAD_SWEEP)


@pytest.mark.random
@pytest.mark.scenario("S-B2B-MULTI")
async def test_random_b2b_history(pipeline_connect_pipe__env):
    """S-B2B-MULTI: a seeded random-length replacement run keeps 1/cycle.

    A random resident transaction is presented, then ``count`` consecutive
    same-cycle consume/accept edges each carry a fresh random payload.  Every
    edge consumes the previous transaction and the next sample must present the
    newly accepted one with all 65 fields equal to its pre-drive snapshot; no
    bubble, duplicate or loss is allowed.  The final consume drains the pipe and
    ``env.finish()`` reconciles the accepted versus completed identities.
    """
    env = pipeline_connect_pipe__env
    rng = random.Random(RANDOM_SEED + 1)

    resident = _random_transaction(rng, 0)
    assert (await env.offer_receipt(resident, out_ready=1)).accepted is True
    held = await env.present()
    compare_payload(resident.fields, held.fields, held.x_mask, "random-b2b-resident")

    count = rng.randint(B2B_RUN_MIN, B2B_RUN_MAX)
    previous = resident
    accepted = 1
    completed = 0
    for index in range(count):
        transaction = _random_transaction(rng, index + 1)
        while dict(transaction.fields) == dict(previous.fields):
            transaction = _random_transaction(rng, index + 1)

        replace = await env.offer_receipt(transaction, out_ready=1, right_out_fire=1)
        assert replace.accepted is True
        assert replace.snapshot.out_valid == 1
        compare_payload(
            previous.fields,
            replace.snapshot.out_fields,
            replace.snapshot.out_xmask,
            "random-b2b-consume-%d" % index,
        )

        presented = await env.present()
        assert presented.valid == 1
        compare_payload(
            transaction.fields,
            presented.fields,
            presented.x_mask,
            "random-b2b-present-%d" % index,
        )
        previous = transaction
        accepted += 1
        completed += 1

    await env.consume()
    completed += 1
    _conserved(env, accepted, completed)
