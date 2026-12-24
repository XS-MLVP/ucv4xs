"""Load the project functional-coverage model for the transaction environment.

The coverage model lives in the project-root ``coverage.py`` as required by the
ToffeeUT layout.  It is loaded by file path so importing the environment never
depends on (or shadows) another installed package named ``coverage``.  The
classes and classifiers re-exported here are the single definitions used by the
environment and the tests, so the formal groups registered into ``Execution``
are exactly the groups that are sampled.
"""

from __future__ import annotations

from importlib import util
from pathlib import Path

_COVERAGE_PATH = Path(__file__).resolve().parent.parent / "coverage.py"


def _load_model():
    spec = util.spec_from_file_location(
        "vfregfile_functional_coverage", _COVERAGE_PATH
    )
    if spec is None or spec.loader is None:
        raise ImportError(
            f"cannot load functional coverage model from {_COVERAGE_PATH}"
        )
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_MODEL = _load_model()

FunctionalCoverage = _MODEL.FunctionalCoverage
classify_write_activity = _MODEL.classify_write_activity
classify_write_payload = _MODEL.classify_write_payload
classify_read_port_count = _MODEL.classify_read_port_count
classify_read_write_relation = _MODEL.classify_read_write_relation
classify_read_addr_sequence = _MODEL.classify_read_addr_sequence
classify_debug_write_scope = _MODEL.classify_debug_write_scope
classify_debug_index_coverage = _MODEL.classify_debug_index_coverage
classify_address = _MODEL.classify_address
classify_hold_span = _MODEL.classify_hold_span
classify_read_init_state = _MODEL.classify_read_init_state
verify_traceability = _MODEL.verify_traceability

__all__ = [
    "FunctionalCoverage",
    "classify_write_activity",
    "classify_write_payload",
    "classify_read_port_count",
    "classify_read_write_relation",
    "classify_read_addr_sequence",
    "classify_debug_write_scope",
    "classify_debug_index_coverage",
    "classify_address",
    "classify_hold_span",
    "classify_read_init_state",
    "verify_traceability",
]
