"""Compatibility imports for the TXDAT reference model used by the environment."""

from suites.cache.l2.testbenches.txdat.model import (
    CAPACITY,
    POSITIONS,
    EdgePrediction,
    FifoState,
    format_beat,
    hints,
    predict_edge,
    ready_valid,
)

__all__ = (
    'CAPACITY', 'POSITIONS', 'EdgePrediction', 'FifoState', 'format_beat',
    'hints', 'predict_edge', 'ready_valid',
)
