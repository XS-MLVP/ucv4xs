"""Toffee driver for the real combinational input ports."""

from __future__ import annotations

from typing import Any

from toffee import CombStable, SignalDriver

from transactions import EccRequest
from env.bundle import DCacheEccBundle


class EccInputDriver(SignalDriver[EccRequest]):
    """Sole driver for io_valid and io_encoded.

    Claiming happens through both the bundle PortOwnership registry (explicit
    input-only exclusivity) and Toffee's reactor claim (signal identity
    ownership). Writing uses the validated input bundle; both fields must be
    present and no zero fill is performed. After the immediate write,
    awaiting CombStable() requests the combinational evaluation; there is no
    clock to step.
    """

    def __init__(self, bundle: DCacheEccBundle) -> None:
        super().__init__(
            [bundle["io_valid"], bundle["io_encoded"]], name="ecc_input"
        )
        self.bundle = bundle

    async def __aenter__(self) -> "EccInputDriver":
        self.bundle.claim_input_driver(self)
        try:
            await super().__aenter__()
            for signal in self._driven_signals:
                as_imm_write = getattr(signal, "AsImmWrite", None)
                if callable(as_imm_write):
                    as_imm_write()
        except BaseException:
            self.bundle.release_input_driver(self)
            raise
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        try:
            await super().__aexit__(exc_type, exc, traceback)
        finally:
            self.bundle.release_input_driver(self)

    async def send(self, transaction: EccRequest) -> Any:
        if not isinstance(transaction, EccRequest):
            raise TypeError(
                f"EccInputDriver.send requires EccRequest, got {type(transaction).__name__}"
            )
        if not self._claimed:
            raise RuntimeError("EccInputDriver.send requires an active Execution")
        self.bundle.drive_inputs(
            io_valid=transaction.valid,
            io_encoded=transaction.encoded,
        )
        return await CombStable()

    def close(self) -> None:
        try:
            super().close()
        finally:
            self.bundle.release_input_driver(self)
