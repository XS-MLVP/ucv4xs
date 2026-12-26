"""Pytest entry templates for StoreQueue verification scenarios.

Every test below reserves a collectable pytest node for one active scenario in
`ut_project/docs/spec/verification/StoreQueue.md` and attaches the real
scenario id with `@pytest.mark.scenario`.  These are entry templates only: the
body is an explicit failure placeholder so an unimplemented scenario can never
be recorded as PASS.  Implementing a scenario means replacing the placeholder
with legal stimulus through the transaction environment, independent expected
comparison through `ut_check`, and the stated completion obligation.  The
template failure itself is not DUT functional evidence.
"""

import pytest

