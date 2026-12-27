"""Transaction-level input and API records for MbistPipeFrontend."""

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class MbistRequest:
    """One top-level MBIST request value driven before a rising clock edge."""

    array: int
    all_arrays: bool = False
    request: bool = True
    write_enable: bool = False
    byte_enable: int = 0
    address: int = 0
    write_data: int = 0
    read_enable: bool = False
    read_address: int = 0

    def __post_init__(self) -> None:
        bounds = {
            "array": (self.array, 8),
            "byte_enable": (self.byte_enable, 76),
            "address": (self.address, 10),
            "write_data": (self.write_data, 192),
            "read_address": (self.read_address, 10),
        }
        for name, (value, width) in bounds.items():
            if not isinstance(value, int) or value < 0 or value >= (1 << width):
                raise ValueError(f"{name} must be an unsigned {width}-bit integer")

    def to_input_values(self) -> dict[str, int]:
        return {
            "mbist_array": self.array,
            "mbist_all": int(self.all_arrays),
            "mbist_req": int(self.request),
            "mbist_writeen": int(self.write_enable),
            "mbist_be": self.byte_enable,
            "mbist_addr": self.address,
            "mbist_indata": self.write_data,
            "mbist_readen": int(self.read_enable),
            "mbist_addr_rd": self.read_address,
        }


@dataclass(frozen=True)
class DownstreamResponse:
    """Levels driven back into DUT downstream-input ports."""

    pipeline_ack_mask: int = 0
    sram_ack_mask: int = 0
    pipeline_outdata: tuple[int, ...] = (0,) * 15
    sram_rdata: tuple[int, ...] = (0,) * 16

    def __post_init__(self) -> None:
        if len(self.pipeline_outdata) != 15:
            raise ValueError("pipeline_outdata must contain 15 channel values")
        if len(self.sram_rdata) != 16:
            raise ValueError("sram_rdata must contain 16 channel values")
        if self.pipeline_ack_mask < 0 or self.pipeline_ack_mask >= (1 << 15):
            raise ValueError("pipeline_ack_mask must be a 15-bit value")
        if self.sram_ack_mask < 0 or self.sram_ack_mask >= (1 << 16):
            raise ValueError("sram_ack_mask must be a 16-bit value")

    def to_input_values(self) -> dict[str, int]:
        values = {
            f"pipeline_{index}_ack": (self.pipeline_ack_mask >> index) & 1
            for index in range(15)
        }
        values.update(
            {
                f"pipeline_{index}_outdata": self.pipeline_outdata[index]
                for index in range(15)
            }
        )
        values.update(
            {
                f"sram_{index}_rdata": self.sram_rdata[index]
                for index in range(16)
            }
        )
        return values


@dataclass(frozen=True)
class RequestHandle:
    """An offered transaction that has not yet crossed its acceptance edge."""

    uid: int
    request: MbistRequest


@dataclass(frozen=True)
class AcceptedTransfer:
    """A transaction observed on its first post-offer rising edge."""

    uid: int
    request: MbistRequest
    cycle: int
    snapshot: Any


@dataclass(frozen=True)
class ResponseObservation:
    """Bounded response result; response_cycle is None when ack was not seen."""

    uid: int
    request: MbistRequest
    accepted_cycle: int
    response_cycle: int | None
    snapshot: Any
    ack: int

    @property
    def completed(self) -> bool:
        return self.response_cycle is not None


@dataclass(frozen=True)
class ApiFinishSummary:
    """Ledger summary returned by finish without mutating DUT state."""

    offered: int
    accepted: int
    completed: Mapping[int, int]
    outstanding: tuple[int, ...]


class ResponseTimeout(RuntimeError):
    """Raised when a bounded wait ends without the requested ack."""


class TransactionApiError(RuntimeError):
    """Raised for invalid API ordering or missing/unknown transaction handles."""
