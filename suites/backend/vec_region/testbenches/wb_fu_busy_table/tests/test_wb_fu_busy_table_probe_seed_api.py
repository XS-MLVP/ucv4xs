"""Self-check that the fixture declares the requested native seed to evidence.

The declared ``toffee_ut_seed`` property is what the ToffeeUT case evidence
records as ``declared_native_seed``; the random-stage checker requires it to
equal the signed run's requested seed.  This is infrastructure evidence, not
DUT functional credit.
"""

import pytest


@pytest.mark.selftest
def test_native_seed_declared_to_case_evidence(request, wb_fu_busy_table__native_seed):
    native_seed = wb_fu_busy_table__native_seed
    assert native_seed is not None
    assert native_seed == request.config.getoption("toffee_ut_seed")
    declared = [
        value
        for key, value in request.node.user_properties
        if key == "toffee_ut_seed"
    ]
    assert declared == [native_seed]
