"""Cycle-phase monitor and immutable snapshots for LoadPipe.

The monitor owns every exported output port (single observer per pin) and
captures one immutable snapshot after each rising clock edge. It never drives
pins and never returns live DUT references. Input pins are captured in the
same snapshot so the checker can build the independent expected values from
the producer inputs aligned to the same edge; all channel snapshots are taken
before any ledger state is updated.
"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Dict, Mapping

from .bundle import Bundle, PortOwnership
from transactions import (
    BankDataResponse,
    LoadRequest,
    MissControl,
    S1Response,
    S2Response,
    S3Delayed,
    TagMetaResponse,
)


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable snapshot of all exported pins after one rising edge."""

    cycle: int
    fields: Mapping[str, int]
    offered: LoadRequest | None = None

    def value(self, key: str) -> int:
        try:
            return self.fields[key]
        except KeyError:
            raise KeyError(f"snapshot has no field '{key}'") from None

    def inp(self, bundle: str, field: str) -> int:
        return self.value(f"{bundle}.{field}")

    def out(self, bundle: str, field: str) -> int:
        return self.value(f"{bundle}.{field}")

    def tag_meta(self) -> TagMetaResponse:
        tag_resp = tuple(
            self.inp("array_response", f"tag_resp_{w}") for w in range(4)
        )
        coh = tuple(
            self.inp("array_response", f"meta_resp_{w}_coh_state")
            for w in range(4)
        )
        denied = tuple(
            self.inp("array_response", f"extra_meta_resp_{w}_tl_denied")
            for w in range(4)
        )
        corrupt = tuple(
            self.inp("array_response", f"extra_meta_resp_{w}_tl_corrupt")
            for w in range(4)
        )
        prefetch = tuple(
            self.inp("array_response", f"extra_meta_resp_{w}_prefetch")
            for w in range(4)
        )
        return TagMetaResponse(tag_resp, coh, denied, corrupt, prefetch)

    def s1_response(self) -> S1Response:
        return S1Response(
            tag_meta=self.tag_meta(),
            s1_kill=self.inp("s1_control", "s1_kill"),
            banked_data_read_ready=self.inp(
                "s1_control", "banked_data_read_ready"
            ),
            specmiss=self.inp("spec", "specmiss"),
            mshr_full=self.inp("spec", "mshr_full"),
        )

    def bank_data(self) -> BankDataResponse:
        return BankDataResponse(
            tuple(
                self.inp("array_response", f"banked_data_resp_{b}_raw_data")
                for b in range(8)
            )
        )

    def miss_control(self) -> MissControl:
        return MissControl(
            miss_req_ready=self.inp("miss_channel", "miss_req_ready"),
            miss_resp_id=self.inp("miss_channel", "miss_resp_id"),
            miss_resp_handled=self.inp("miss_channel", "miss_resp_handled"),
            wbq_block_miss_req=self.inp(
                "miss_channel", "wbq_block_miss_req"
            ),
            occupy_fail=self.inp("miss_channel", "occupy_fail"),
        )

    def s2_response(self) -> S2Response:
        return S2Response(
            bank_data=self.bank_data(),
            miss=self.miss_control(),
            grant_valid=self.inp("spec", "grant_valid"),
            grant_bits=self.inp("spec", "grant_bits"),
            bank_conflict_slow=self.inp("conflict", "bank_conflict_slow"),
            rr_bank_conflict_slow=self.inp(
                "conflict", "rr_bank_conflict_slow"
            ),
            s2_kill=self.inp("s1_control", "s2_kill"),
        )

    def s3_delayed(self) -> S3Delayed:
        return S3Delayed(
            read_correctable_delayed=self.inp(
                "array_response", "read_correctable_delayed"
            ),
            read_uncorrectable_delayed=self.inp(
                "array_response", "read_uncorrectable_delayed"
            ),
        )


class LoadPipeMonitor:
    """Single observer for all output ports, producing per-edge snapshots."""

    OWNER = "monitor"

    def __init__(self, bundles: Mapping[str, Bundle], ownership: PortOwnership):
        self._bundles = dict(bundles)
        self._ownership = ownership
        self._execution = None
        self._claim_outputs()

    def start(self, execution):
        """Attach passive monitor to the single Execution (no polling loop)."""
        self._execution = execution
        return self

    async def aclose(self):
        self._execution = None

    def _claim_outputs(self):
        for bundle in self._bundles.values():
            output_fields = tuple(
                spec.field for spec in bundle.specs() if spec.direction == "out"
            )
            if output_fields:
                bundle.claim(self.OWNER, output_fields, role="observer")

    def capture(
        self, cycle: int, offered: LoadRequest | None = None
    ) -> CycleSnapshot:
        """Read every exported pin once into an immutable snapshot."""
        values: Dict[str, int] = {}
        for name, bundle in self._bundles.items():
            for field in bundle.fields:
                values[f"{name}.{field}"] = bundle.read(field)
        return CycleSnapshot(
            cycle=cycle,
            fields=MappingProxyType(values),
            offered=offered,
        )
