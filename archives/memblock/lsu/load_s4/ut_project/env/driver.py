"""Toffee SyncDriver for the combinational LoadUnitS4 input bundle."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from toffee import CombStable, SyncDriver

from .bundle import LoadUnitS4Bundle


class LoadUnitS4InputDriver(SyncDriver[Mapping[str, Any]]):
    """Claim all 44 real input pins once and write complete vectors.

    The DUT has no clock or ready pin, so acceptance/evaluation is the
    explicit `CombStable` event requested after the full input vector is
    driven.  `Bundle.drive` validates the entire shape before writing any
    pin, so a missing/extra field cannot silently become zero.
    """

    def __init__(self, bundle: LoadUnitS4Bundle, *, name: str = "LoadUnitS4.pipeInDriver"):
        self.bundle = bundle
        super().__init__(bundle.input_signals(), name=name, max_active=1)
        for pin in bundle.input_signals():
            pin.AsImmWrite()

    async def _drive_one(self, request: Mapping[str, Any]):
        if not isinstance(request, Mapping):
            raise TypeError(
                "LoadUnitS4InputDriver requires a mapping with valid and bits"
            )
        self.bundle.pipe_in.drive(request)
        return await CombStable()
