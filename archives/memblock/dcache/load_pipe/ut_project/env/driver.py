"""Single-owner pin drivers for the LoadPipe environment.

Driver responsibilities end at writing the declared input bundle fields; they
never read DUT outputs to decide requests and never mask or zero-fill missing
fields. Ownership is claimed once in the constructor, so duplicate driver or
role conflicts fail before any clock advance. All pin values come from typed
transactions or explicit legal idle values.
"""

from typing import Dict, Mapping, Optional, Tuple

from .bundle import Bundle, IN, PortOwnership
from transactions import (
    BankDataResponse,
    LoadRequest,
    MissControl,
    S1Response,
    S2Response,
    S3Delayed,
    TagMetaResponse,
    TransactionError,
)


class DriverError(RuntimeError):
    """Invalid driver usage or unowned input write."""


class LoadPipeDriver:
    """Owns every functional input pin through one explicit driver claim."""

    def __init__(self, bundles: Mapping[str, Bundle], ownership: PortOwnership):
        self._bundles = dict(bundles)
        self._ownership = ownership
        self._owners: Dict[Tuple[str, str], str] = {}
        self._paddr_lsu = 0
        self._paddr_dcache = 0
        self._claim_inputs()
        self._configure_immediate_writes()
        self.initialize_idle()

    def _configure_immediate_writes(self):
        """Apply input writes immediately before the next ClockCycles edge."""
        for bundle in self._bundles.values():
            for spec in bundle.specs():
                if spec.direction == IN:
                    bundle.pin(spec.field).AsImmWrite()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self.close()
        return False

    def close(self):
        return None

    def _claim_inputs(self):
        # clock/reset are already claimed by native_clock/env.reset.
        spec = {
            "request": ("driver.s0", None),
            "s1_control": ("driver.s1", None),
            "array_response": ("driver.array", None),
            "conflict": ("driver.s2_control", ("bank_conflict_slow", "rr_bank_conflict_slow")),
            "spec": ("driver.s1", ("specmiss", "mshr_full")),
            "miss_channel": ("driver.s2_control", None),
            "bypass": ("driver.bypass", None),
        }
        extra = {
            "spec": {
                "grant_valid": "driver.s2_control",
                "grant_bits": "driver.s2_control",
            }
        }
        for bundle_name, bundle in self._bundles.items():
            if bundle_name == "clock_reset":
                continue
            if bundle_name in spec:
                owner, subset = spec[bundle_name]
                fields = tuple(
                    s.field
                    for s in bundle.specs()
                    if s.direction == IN and (subset is None or s.field in subset)
                )
                if fields:
                    bundle.claim(owner, fields, role="driver")
                    for field in fields:
                        self._owners[(bundle_name, field)] = owner
            for field, owner in extra.get(bundle_name, {}).items():
                spec_obj = bundle.spec(field)
                if bundle.driver_of(field) is None:
                    bundle.claim(owner, (field,), role="driver")
                self._owners[(bundle_name, field)] = owner

    def _write(self, bundle_name: str, field: str, value: int) -> None:
        try:
            owner = self._owners[(bundle_name, field)]
        except KeyError:
            raise DriverError(
                f"input {bundle_name}.{field} is not owned by a driver"
            ) from None
        self._bundles[bundle_name].write(field, value, owner=owner)

    def initialize_idle(self):
        """Drive explicit legal idle values for every input pin."""
        # S0 request idle.
        for field in (
            "req_valid",
            "req_cmd",
            "req_vaddr",
            "req_vaddr_dup",
            "req_mask",
            "req_instrtype",
            "req_lqIdx_flag",
            "req_lqIdx_value",
            "load128Req",
            "tag_read_ready",
        ):
            self._write("request", field, 0)
        # S1 controls and duplicate paddr idle.
        for field in (
            "s1_kill",
            "s2_kill",
            "s1_paddr_dup_lsu",
            "s1_paddr_dup_dcache",
            "banked_data_read_ready",
        ):
            self._write("s1_control", field, 0)
        self._paddr_lsu = 0
        self._paddr_dcache = 0
        # Array responses: zeros are a legal even-parity tag codeword and
        # explicit idle bank data.
        for bundle_name, bundle in self._bundles.items():
            if bundle_name in ("array_response", "conflict", "miss_channel", "bypass"):
                for s in bundle.specs():
                    if s.direction == IN:
                        self._write(bundle_name, s.field, 0)
            if bundle_name == "spec":
                for s in bundle.specs():
                    if s.direction == IN:
                        self._write(bundle_name, s.field, 0)

    def _write_tag_meta(self, meta: TagMetaResponse):
        for way in range(4):
            self._write(
                "array_response", f"tag_resp_{way}", meta.tag_resp[way]
            )
            self._write(
                "array_response",
                f"meta_resp_{way}_coh_state",
                meta.coh_state[way],
            )
            self._write(
                "array_response",
                f"extra_meta_resp_{way}_tl_denied",
                meta.tl_denied[way],
            )
            self._write(
                "array_response",
                f"extra_meta_resp_{way}_tl_corrupt",
                meta.tl_corrupt[way],
            )
            self._write(
                "array_response",
                f"extra_meta_resp_{way}_prefetch",
                meta.prefetch[way],
            )

    def apply(
        self,
        req: Optional[LoadRequest],
        tag_read_ready: int,
        s1: S1Response,
        s2: S2Response,
        s3: S3Delayed,
    ):
        """Drive one complete edge-aligned cycle of legal inputs."""
        if not isinstance(tag_read_ready, int) or isinstance(tag_read_ready, bool):
            if isinstance(tag_read_ready, bool):
                tag_read_ready = int(tag_read_ready)
            else:
                raise DriverError("tag_read_ready must be int 0/1")
        if tag_read_ready not in (0, 1):
            raise DriverError("tag_read_ready must be 0 or 1")
        if not isinstance(s1, S1Response):
            raise DriverError("s1 must be S1Response")
        if not isinstance(s2, S2Response):
            raise DriverError("s2 must be S2Response")
        if not isinstance(s3, S3Delayed):
            raise DriverError("s3 must be S3Delayed")

        self._write("request", "tag_read_ready", tag_read_ready)
        if req is None:
            self._write("request", "req_valid", 0)
        else:
            if not isinstance(req, LoadRequest):
                raise DriverError("req must be LoadRequest or None")
            self._write("request", "req_valid", 1)
            self._write("request", "req_cmd", req.cmd)
            self._write("request", "req_vaddr", req.vaddr)
            self._write("request", "req_vaddr_dup", req.vaddr_dup)
            self._write("request", "req_mask", req.mask)
            self._write("request", "req_instrtype", req.instrtype)
            self._write("request", "req_lqIdx_flag", req.lqIdx_flag)
            self._write("request", "req_lqIdx_value", req.lqIdx_value)
            self._write("request", "load128Req", req.load128Req)
            self._paddr_lsu = req.paddr_dup_lsu
            self._paddr_dcache = req.paddr_dup_dcache

        # S1 duplicate paddr pins are held for the active S1 request; a new
        # request updates them only at its accept edge.
        self._write("s1_control", "s1_paddr_dup_lsu", self._paddr_lsu)
        self._write(
            "s1_control", "s1_paddr_dup_dcache", self._paddr_dcache
        )
        self._write("s1_control", "s1_kill", s1.s1_kill)
        self._write(
            "s1_control",
            "banked_data_read_ready",
            s1.banked_data_read_ready,
        )
        self._write("spec", "specmiss", s1.specmiss)
        self._write("spec", "mshr_full", s1.mshr_full)
        self._write_tag_meta(s1.tag_meta)

        # S2 response/control inputs.
        for bank, raw in enumerate(s2.bank_data.raw_data):
            self._write(
                "array_response", f"banked_data_resp_{bank}_raw_data", raw
            )
        self._write("miss_channel", "miss_req_ready", s2.miss.miss_req_ready)
        self._write("miss_channel", "miss_resp_id", s2.miss.miss_resp_id)
        self._write(
            "miss_channel", "miss_resp_handled", s2.miss.miss_resp_handled
        )
        self._write(
            "miss_channel",
            "wbq_block_miss_req",
            s2.miss.wbq_block_miss_req,
        )
        self._write("miss_channel", "occupy_fail", s2.miss.occupy_fail)
        self._write("spec", "grant_valid", s2.grant_valid)
        self._write("spec", "grant_bits", s2.grant_bits)
        self._write(
            "conflict", "bank_conflict_slow", s2.bank_conflict_slow
        )
        self._write(
            "conflict", "rr_bank_conflict_slow", s2.rr_bank_conflict_slow
        )
        self._write("s1_control", "s2_kill", s2.s2_kill)

        # S3 delayed error inputs.
        self._write(
            "array_response",
            "read_correctable_delayed",
            s3.read_correctable_delayed,
        )
        self._write(
            "array_response",
            "read_uncorrectable_delayed",
            s3.read_uncorrectable_delayed,
        )
