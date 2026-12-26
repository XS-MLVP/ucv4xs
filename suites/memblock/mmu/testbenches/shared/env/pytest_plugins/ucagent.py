"""Pytest support for MMU scenarios migrated from ToffeeUT workspaces."""

import pytest
from toffee import Scoreboard

from ..native import native_seed
from ..ucagent_native import native_binding


def pytest_addoption(parser):
    parser.addoption(
        "--toffee-ut-seed",
        type=int,
        default=None,
        help="Override the UCV seed for MMU ToffeeUT scenarios.",
    )


def pytest_configure(config):
    config.option.toffee_ut_seed = native_seed(config.option.toffee_ut_seed)
    descriptions = {
        "scenario(*ids)": "verification-specification scenario identifiers",
        "api": "real DUT transaction API case",
        "random": "constrained random scenario with a reproducible seed",
        "envcheck": "validation environment self-check",
        "modelcheck": "reference model self-check",
        "mockcheck": "protocol substitute self-check",
        "coverage": "explicit functional coverage target",
    }
    for marker, description in descriptions.items():
        config.addinivalue_line("markers", f"{marker}: {description}")


@pytest.fixture
def ut_check():
    """Compare one named verification matrix cell with Toffee."""
    def compare(cell, *, expected, actual):
        if not isinstance(cell, str) or not cell.strip():
            raise ValueError("verification matrix cell must be a nonempty string")
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare


@pytest.fixture
def toffee_ut_sim_args():
    """Keep Verilator arguments together in Picker's native string vector."""
    def arguments(dut_class, *args):
        return (native_binding(dut_class).StringVector(args),)

    return arguments
