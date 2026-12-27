"""Exercise the minimum legal GrantBuffer transaction through the public agent API."""

import pytest

from suites.cache.l2.testbenches.grant_buffer.transactions import (
    Address,
    CycleIntent,
    DeliveryToken,
    GrantAck,
    MainPipeTask,
    Opcode,
    ResponseFields,
)

pytestmark = pytest.mark.api


def _minimum_grant(uid=1):
    return MainPipeTask(
        uid=uid,
        address=Address(3, 0x51),
        response=ResponseFields(
            Opcode.GRANT, source=0x35, param=0, keyword=False,
        ),
        line=0,
    )


def test_transaction_api_rejects_malformed_inputs(grant_buffer_native_dut):
    with pytest.raises(TypeError):
        ResponseFields(opcode=Opcode.GRANT, source=0x35, param=0)

    with pytest.raises(TypeError):
        ResponseFields(
            Opcode.GRANT, source=0x35, param=0, keyword=False, unexpected=1,
        )

    with pytest.raises(ValueError, match="supported Opcode"):
        ResponseFields(3, source=0x35, param=0, keyword=False)

    with pytest.raises(ValueError, match="unsigned 10-bit"):
        Address(1 << 10, 0)

    with pytest.raises(ValueError, match="unsigned 512-bit"):
        MainPipeTask(
            uid=1,
            address=Address(3, 0x51),
            response=ResponseFields(
                Opcode.GRANT, source=0x35, param=0, keyword=False,
            ),
            line=1 << 512,
        )

    with pytest.raises(ValueError, match="four PipeStage"):
        CycleIntent(pipes=())


@pytest.mark.scenario("GB-D-FIRE", "GB-E-AFTER-D")
async def test_minimum_legal_grant_and_obligation_settlement(grant_buffer_env):
    """Check leaf ingress, accepted D, E eligibility and bounded settlement."""
    task = _minimum_grant()

    # One isolated MainPipe Grant is below the stated D/E budgets and has no
    # merge, prefetch, duplicate UID, or concurrent producer history.
    ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
    assert ingress.ingress_accepted
    assert ingress.ingress_uid == task.uid
    assert ingress.d is None

    with pytest.raises(ValueError, match="no eligible first accepted D grant"):
        grant_buffer_env.grant_ack(task.uid)

    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first.d_fire
    assert first.d_uid == task.uid
    assert first.d_beat == 0
    assert (
        first.d.opcode,
        first.d.param,
        first.d.source,
        first.d.denied,
        first.d.keyword,
        first.d.data,
        first.d.corrupt,
    ) == (int(Opcode.GRANT), 0, 0x35, False, False, 0, False)

    ack = grant_buffer_env.grant_ack(task.uid)
    copied_token = DeliveryToken(
        uid=ack.token.uid,
        sink=ack.token.sink,
        cycle=ack.token.cycle,
        epoch=ack.token.epoch,
        allocation=ack.token.allocation,
    )
    assert copied_token == ack.token
    assert copied_token is not ack.token

    # An equal-looking caller-created record is rejected before the API emits
    # E or advances the sole Execution.
    forged_ack = GrantAck(copied_token)
    with pytest.raises(ValueError, match="recorded D.fire history"):
        await grant_buffer_env.cycle(CycleIntent(ack=forged_ack))

    # Finish checks debt immediately and never creates a response or resets.
    with pytest.raises(AssertionError, match="outstanding obligations"):
        await grant_buffer_env.finish()

    e_accept = await grant_buffer_env.cycle(CycleIntent(ack=ack))
    assert e_accept.cycle == first.cycle + 1
    assert e_accept.e_fire
    assert e_accept.e_sink == first.d.sink
    assert e_accept.ack_uid == task.uid

    await grant_buffer_env.finish(observe_cycles=2)
