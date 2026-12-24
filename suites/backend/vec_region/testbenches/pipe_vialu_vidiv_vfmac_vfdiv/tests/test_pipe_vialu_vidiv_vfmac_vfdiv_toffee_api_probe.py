"""Availability self-check for the Toffee coverage/sampling API.

This guards the coverage model against an environment whose installed Toffee
does not expose the declarative coverage and execution classes it relies on.
It does not run the DUT or claim functional coverage.
"""

import pytest

import toffee


@pytest.mark.selftest
def test_coverage_api_available():
    required = (
        "Bin",
        "CoverGroupDef",
        "CoverPointDef",
        "CrossDef",
        "CoverGroup",
        "CoverageDatabase",
        "Execution",
        "RisingEdge",
        "XCommClockBackend",
    )
    missing = [name for name in required if not hasattr(toffee, name)]
    assert not missing, f"installed toffee is missing coverage API: {missing}"
