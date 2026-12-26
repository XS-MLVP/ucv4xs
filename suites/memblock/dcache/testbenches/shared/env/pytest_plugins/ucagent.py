"""Pytest support for imported ToffeeUT cases."""
import pytest
from toffee import Scoreboard
from ..dut import native_seed
from ..ucagent_native import native_binding


def pytest_addoption(parser):
    parser.addoption("--toffee-ut-seed", type=int, default=None,
                     help="Override the UCV seed for imported ToffeeUT cases")


def pytest_configure(config):
    config.option.toffee_ut_seed = native_seed(config.option.toffee_ut_seed)
    markers = {
        "scenario(*ids)": "verification specification scenario identifiers",
        "api": "transaction API case", "random": "seeded random case",
        "envcheck": "environment self-check", "modelcheck": "model self-check",
        "mockcheck": "protocol self-check", "coverage": "coverage target",
        "characterization": "inferred interface characterization",
    }
    for name, description in markers.items():
        config.addinivalue_line("markers", f"{name}: {description}")


@pytest.fixture
def ut_check():
    def compare(cell, *, expected, actual):
        if not isinstance(cell, str) or not cell.strip():
            raise ValueError("Matrix cell must be a nonempty string")
        Scoreboard(cell).check(expected=expected, actual=actual)
    return compare


@pytest.fixture
def toffee_ut_sim_args():
    def arguments(dut_class, *args):
        return (native_binding(dut_class).StringVector(args),)
    return arguments
