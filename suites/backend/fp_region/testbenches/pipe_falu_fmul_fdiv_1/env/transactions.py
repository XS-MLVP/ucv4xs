"""Immutable per-cycle transaction values for ``IssuePipeFaluFmulFdiv_1``.

``CycleRequest`` is the full input vector for one clock cycle (every real input
pin except the clock). ``CycleSnapshot`` is the immutable output snapshot taken
at the same rising edge across all observed channels. Both are plain data: the
checker compares them field by field against an independently built expectation,
never against a live DUT read.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

__all__ = ["CycleRequest", "CycleSnapshot", "Resp", "Writeback"]


@dataclass(frozen=True)
class CycleRequest:
    """A complete input vector for a single clock cycle."""

    values: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))

    def get(self, pin: str, default: int = 0) -> int:
        return int(self.values.get(pin, default))


@dataclass(frozen=True)
class Resp:
    """One staged response lane (fail/success/srcCancel[3])."""

    fail: int
    success: int
    src_cancel: tuple[int, int, int]

    @classmethod
    def from_channel(cls, channel: Mapping[str, int], prefix: str) -> "Resp":
        return cls(
            fail=int(channel[f"{prefix}_fail"]),
            success=int(channel[f"{prefix}_success"]),
            src_cancel=(
                int(channel[f"{prefix}_srcCancel_0"]),
                int(channel[f"{prefix}_srcCancel_1"]),
                int(channel[f"{prefix}_srcCancel_2"]),
            ),
        )


@dataclass(frozen=True)
class Writeback:
    """The merged write-back lane of one cycle."""

    fp_wen: int
    fp_pdest: int
    fp_data: int
    rob_valid: int
    rob_idx_flag: int
    rob_idx_value: int
    rob_idx_isFormer: int
    fflags: int

    @classmethod
    def from_channel(cls, channel: Mapping[str, int]) -> "Writeback":
        return cls(
            fp_wen=int(channel["out_fpWbNext_wen"]),
            fp_pdest=int(channel["out_fpWbNext_pdest"]),
            fp_data=int(channel["out_fpWbNext_data"]),
            rob_valid=int(channel["out_robWbNext_valid"]),
            rob_idx_flag=int(channel["out_robWbNext_bits_robIdx_flag"]),
            rob_idx_value=int(channel["out_robWbNext_bits_robIdx_value"]),
            rob_idx_isFormer=int(channel["out_robWbNext_bits_robIdx_isFormer"]),
            fflags=int(channel["out_robWbNext_bits_fflags"]),
        )


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable output snapshot across all observed channels at one edge."""

    channels: Mapping[str, Mapping[str, int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        frozen = {
            name: MappingProxyType({k: int(v) for k, v in values.items()})
            for name, values in self.channels.items()
        }
        object.__setattr__(self, "channels", MappingProxyType(frozen))

    def channel(self, name: str) -> Mapping[str, int]:
        return self.channels[name]

    def get(self, name: str, pin: str) -> int:
        return int(self.channels[name][pin])

    # -- semantic views -----------------------------------------------------
    def resp(self, prefix: str) -> Resp:
        return Resp.from_channel(self.channels["response"], prefix)

    def writeback(self) -> Writeback:
        return Writeback.from_channel(self.channels["writeback"])

    def ex0_valid(self) -> int:
        return self.get("ex0", "out_ex0_valid")

    def ex0_ctrl(self) -> Mapping[str, int]:
        return MappingProxyType(
            {
                name: value
                for name, value in self.channels["ex0"].items()
                if name.startswith("out_ex0_bits_ctrl_")
            }
        )

    def ex0_src(self) -> tuple[int, int, int]:
        return (
            self.get("ex0", "out_ex0_bits_data_src_0"),
            self.get("ex0", "out_ex0_bits_data_src_1"),
            self.get("ex0", "out_ex0_bits_data_src_2"),
        )

    def wakeup_m2(self) -> tuple[int, int]:
        return (
            self.get("wakeup", "out_fpWbM2Wakeup_wen"),
            self.get("wakeup", "out_fpWbM2Wakeup_pdest"),
        )

    def wakeup_m4(self) -> tuple[int, int, int]:
        return (
            self.get("wakeup", "out_fpWbM4Wakeup_wen"),
            self.get("wakeup", "out_fpWbM4Wakeup_pdest"),
            self.get("wakeup", "out_fpWbM4Wakeup_isLoad"),
        )

    def read_requests(self) -> tuple[tuple[int, int, int, int, int, int], ...]:
        """Return ``(ren, addr, rob_flag, rob_value, isFormer, chanel)`` per port."""
        rd = self.channels["readaddr"]
        ports = []
        for i in range(3):
            ports.append(
                (
                    int(rd[f"out_is0FpRdAddr_{i}_ren"]),
                    int(rd[f"out_is0FpRdAddr_{i}_addr"]),
                    int(rd[f"out_is0FpRdAddr_{i}_robIdx_flag"]),
                    int(rd[f"out_is0FpRdAddr_{i}_robIdx_value"]),
                    int(rd[f"out_is0FpRdAddr_{i}_robIdx_isFormer"]),
                    int(rd[f"out_is0FpRdAddr_{i}_chanelIdx"]),
                )
            )
        return tuple(ports)
