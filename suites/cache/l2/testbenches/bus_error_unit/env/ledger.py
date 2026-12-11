"""Load the registered coverage ledger even when pytest loaded coverage.py's namesake."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


_NAME = "_bus_error_unit_functional_coverage"
_spec = spec_from_file_location(_NAME, Path(__file__).resolve().parents[1] / "coverage.py")
cov = module_from_spec(_spec)
sys.modules[_NAME] = cov
try:
    _spec.loader.exec_module(cov)
except BaseException:
    del sys.modules[_NAME]
    raise
