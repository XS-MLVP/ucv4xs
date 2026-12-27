"""Canonical independent oracle for ``v_best_offset_prefetch``.

This module is the project's canonical ``model`` responsibility.  It surfaces
the recovered, substantive reference oracle unchanged through a stable public
API while keeping ``model.reference_model`` as a backward-compatible
implementation path.  The model computes expectations only from validated
inputs and independent state; observed DUT values are accepted solely by its
comparison methods.

Applicable configuration: public ``9b0eeb0a5``, ``DefaultConfig``, fixed
``VBestOffsetPrefetch`` interface.  Because this task started in ``derive``
mode with no independent design document, all semantics remain inferred/open
characterization rather than confirmed hardware correctness claims.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Any, Mapping

from suites.cache.l2.testbenches.v_best_offset_prefetch.model import reference_model as _reference_model
from suites.cache.l2.testbenches.v_best_offset_prefetch.model.reference_model import LINE_BITS as LINE_BITS


# Re-export the complete recovered independent-oracle surface unchanged.
for _public_name in _reference_model.__all__:
    globals()[_public_name] = getattr(_reference_model, _public_name)


MODEL_PROVENANCE: Mapping[str, str] = MappingProxyType(
    {
        "configuration": "public-9b0eeb0a5 DefaultConfig, VBestOffsetPrefetch",
        "source_status": "inferred/open characterization; no startup independent design document",
        "expected_inputs": "validated specification inputs and independently established identities only",
        "actual_usage": "comparison methods only; never used to construct expected values",
        "legacy_import": "model.reference_model remains available without semantic changes",
    }
)


class IndependentPrefetchOracle(
    _reference_model.IndependentPrefetchOracle
):
    """Canonical oracle entry point with explicit provenance metadata."""

    provenance = MODEL_PROVENANCE

    def provenance_summary(self) -> Mapping[str, Any]:
        """Return immutable provenance and the inherited oracle's live summary."""

        return MappingProxyType(
            {
                **dict(MODEL_PROVENANCE),
                "summary": self.summary(),
            }
        )


__all__ = [
    *(_reference_model.__all__),
    "LINE_BITS",
    "MODEL_PROVENANCE",
]
