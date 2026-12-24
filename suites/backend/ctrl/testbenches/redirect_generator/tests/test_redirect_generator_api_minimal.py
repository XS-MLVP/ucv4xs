"""Basic transaction API positive case (Stage 9, phase=api).

The case uses only the stable logical API in env/api.py. It never writes a
physical io_* pin and never adds a Step inside Execution; each emit/accept is
exactly one driver edge.

The expected stage2 mapping is derived from the request bytes by
expected_stage2_for_exu (verification ORACLE-GATING / ORACLE-PIPE: with replay
inactive, no flushAfter window and no output-cycle robFlush, the EXU source is
the only candidate and passes every field through with isFromLoad=0,
debugIsMemVio=0). It is never read back from the DUT snapshot.
"""

import pytest

from suites.backend.ctrl.testbenches.redirect_generator.env.api import (
    expected_stage2_for_exu,
    minimal_exu_payload,
)


@pytest.mark.api
async def test_minimal_legal_exu_transaction(redirect_generator__env):
    env = redirect_generator__env
    api = env.api

    reset = await api.reset()
    assert reset and all(observation.valid == 0 for observation in reset)

    payload = minimal_exu_payload()
    emission = await api.emit(exu=payload)
    assert emission.request.active_sources == ("exu",)
    assert emission.request.has_rob_flush is False
    assert emission.settled is False

    acceptance = await api.accept(emission)
    assert emission.settled is True
    # Written only to prove the observed response exists; it is not the oracle.
    assert acceptance.presented is True
    assert acceptance.output_flush is False

    snapshot = api.response(emission)
    expected = expected_stage2_for_exu(payload)
    env.checker.check_fields(expected, snapshot)

    idle = await api.observe(1)
    assert [observation.valid for observation in idle] == [0]

    await api.finish()
    assert api.counts() == {
        "offered": 1,
        "accepted": 1,
        "presented": 1,
        "received": 1,
        "outstanding": 0,
        "pending": 0,
    }
