"""Scenario entry templates for the active AtomicsUnit verification scenarios.

Each test below is collected by pytest and statically bound to one active
scenario from docs/spec/verification/AtomicsUnit.md through the literal
`@pytest.mark.scenario(...)` marker.  The docstring records the legal
stimulus, independent expected result, oracle and completion obligation from
the verification specification; the body intentionally fails with
"Not implemented" until the batch implementation stage replaces it with real
DUT stimulus, sampling and `ut_check` comparisons.

S-ACCEPT-IN-IDLE is already implemented in tests/test_basic_api.py and is not
duplicated here.
"""

import pytest
































































