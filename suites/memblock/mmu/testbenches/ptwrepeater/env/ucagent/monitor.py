"""Immutable output snapshots for PTWRepeaterNB.

The generic SamplingMonitor is trigger driven and does not atomically couple a
pre-edge handshake snapshot with the simultaneously driven sink ready inputs.
This monitor therefore snapshots the whole output bundle synchronously in the
same cycle engine that drives inputs; every snapshot is an immutable BundleValue.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .bundle import OUTPUT_WIDTHS, RESPONSE_FIELDS, RESPONSE_WIDTHS


@dataclass(frozen=True)
class Observation:
    """One immutable sample of all DUT outputs."""

    raw: Any

    @staticmethod
    def _int(value, path: str) -> int:
        try:
            return value.as_int()
        except Exception as exc:
            raise ValueError(f"output {path} contains X/Z or cannot be read: {exc}") from exc

    @property
    def qi_ready(self) -> int:
        return self._int(self.raw["qi_ready"], "qi_ready")

    @property
    def ri_ready(self) -> int:
        return self._int(self.raw["ri_ready"], "ri_ready")

    @property
    def qo_valid(self) -> int:
        return self._int(self.raw["qo"]["valid"], "qo.valid")

    @property
    def ro_valid(self) -> int:
        return self._int(self.raw["ro"]["valid"], "ro.valid")

    def qo_payload(self) -> dict[str, int]:
        return {
            "vpn": self._int(self.raw["qo"]["vpn"], "qo.vpn"),
            "s2xlate": self._int(self.raw["qo"]["s2xlate"], "qo.s2xlate"),
        }

    def ro_payload(self) -> dict[str, int]:
        return {
            name: self._int(self.raw["ro"][name], f"ro.{name}")
            for name, _ in RESPONSE_FIELDS
        }

    def state(self) -> dict[str, int]:
        return {
            "qi_ready": self.qi_ready,
            "qo_valid": self.qo_valid,
            "ri_ready": self.ri_ready,
            "ro_valid": self.ro_valid,
        }

    def qo_word(self) -> tuple[int, int, int]:
        payload = self.qo_payload()
        return (self.qo_valid, payload["vpn"], payload["s2xlate"])

    def ro_record(self) -> dict[str, int]:
        return {"valid": self.ro_valid, **self.ro_payload()}

    def observed_widths(self) -> dict[str, tuple[int, ...]]:
        widths = {
            "qi_ready": (self.raw["qi_ready"].width,),
            "qo.valid": (self.raw["qo"]["valid"].width,),
            "qo.vpn": (self.raw["qo"]["vpn"].width,),
            "qo.s2xlate": (self.raw["qo"]["s2xlate"].width,),
            "ri_ready": (self.raw["ri_ready"].width,),
            "ro.valid": (self.raw["ro"]["valid"].width,),
        }
        for name, _ in RESPONSE_FIELDS:
            widths[f"ro.{name}"] = (self.raw["ro"][name].width,)
        return widths

    def width_map(self) -> dict[str, int]:
        return {path: widths[0] for path, widths in self.observed_widths().items()}

    def qo_widths(self) -> tuple[tuple[str, int], ...]:
        return (
            ("valid", self.raw["qo"]["valid"].width),
            ("vpn", self.raw["qo"]["vpn"].width),
            ("s2xlate", self.raw["qo"]["s2xlate"].width),
        )

    def ro_widths(self) -> tuple[tuple[str, int], ...]:
        return (
            ("valid", self.raw["ro"]["valid"].width),
            *((name, self.raw["ro"][name].width) for name in RESPONSE_WIDTHS),
        )


SPEC_OUTPUT_WIDTHS = {
    "qi_ready": OUTPUT_WIDTHS["io_tlb_req_0_ready"],
    "qo.valid": OUTPUT_WIDTHS["io_ptw_req_0_valid"],
    "qo.vpn": OUTPUT_WIDTHS["io_ptw_req_0_bits_vpn"],
    "qo.s2xlate": OUTPUT_WIDTHS["io_ptw_req_0_bits_s2xlate"],
    "ri_ready": OUTPUT_WIDTHS["io_ptw_resp_ready"],
    "ro.valid": OUTPUT_WIDTHS["io_tlb_resp_valid"],
}
for _name, _width in RESPONSE_FIELDS:
    SPEC_OUTPUT_WIDTHS[f"ro.{_name}"] = _width


class PTWRepeaterMonitor:
    """Capture immutable output snapshots and report width gaps separately."""

    def __init__(self, pins):
        self.pins = pins

    def sample(self) -> Observation:
        return Observation(self.pins.outputs.sample())

    def width_mismatches(self, observation: Observation | None = None) -> dict[str, tuple[int, int]]:
        obs = observation or self.sample()
        observed = obs.observed_widths()
        gaps = {}
        for path, expected in SPEC_OUTPUT_WIDTHS.items():
            actual = observed[path][0]
            if actual != expected:
                gaps[path] = (expected, actual)
        return gaps
