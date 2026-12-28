"""Async transaction environment for VecExcpDataMergeModule."""

from __future__ import annotations

from copy import deepcopy
from typing import Mapping, Sequence

from toffee import Execution, FallingEdge, RisingEdge, XCommClockBackend

from ..checker import check_reset, check_transaction
from ..coverage import FunctionalCoverage
from ..model import build_expected, layout_class
from ..transactions import (
    ExceptionTxn,
    ObservedTransaction,
    ReadChannel,
    RegMapEntry,
    TransactionResult,
    WriteChannel,
    validate_regmaps,
)
from .bundle import bind_inputs, bind_outputs


def _as_int(value):
    if hasattr(value, "as_int"):
        return value.as_int()
    return value


def _plain(value):
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    return _as_int(value)


class VecExcpEnv:
    """Own the single clocked execution and provide transaction-level methods."""

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.inputs = bind_inputs(dut)
        self.outputs = bind_outputs(dut)
        self.ut_check = ut_check
        self.coverage = FunctionalCoverage()
        self._clock = dut.clock
        self._backend = None
        self._execution = None
        self._last_idle_quiet = False

    async def __aenter__(self):
        self.dut.InitClock("clock")
        self._backend = XCommClockBackend(self.dut)
        self._execution = Execution(self._backend)
        await self._execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, tb)
        finally:
            if self._backend is not None:
                self._backend.close()

    def _base_payload(self, reset: int = 0):
        payload = {
            "reset": int(reset),
            "ex": {
                "valid": 0,
                "vstart": 0,
                "vsew": 0,
                "veew": 0,
                "vlmul": 0,
                "nf": 0,
                "is_stride": 0,
                "is_indexed": 0,
                "is_whole": 0,
                "is_vlm": 0,
            },
            "rab": {},
            "rat": {},
            "rdata": {},
        }
        for idx in range(8):
            payload["rab"][f"m{idx}"] = {"valid": 0, "lreg": 0, "preg": 0}
            payload["rat"][f"m{idx}"] = {"valid": 0, "bits": 0}
            rdata_item = {"bits": 0}
            if idx < 4:
                rdata_item["valid"] = 0
            payload["rdata"][f"p{idx}"] = rdata_item
        return payload

    @staticmethod
    def _ex_payload(txn: ExceptionTxn, valid: int = 1):
        return {
            "valid": int(valid),
            "vstart": txn.vstart,
            "vsew": txn.vsew,
            "veew": txn.veew,
            "vlmul": txn.vlmul,
            "nf": txn.nf,
            "is_stride": int(txn.is_stride),
            "is_indexed": int(txn.is_indexed),
            "is_whole": int(txn.is_whole),
            "is_vlm": int(txn.is_vlm),
        }

    @staticmethod
    def _map_batches(
        txn: ExceptionTxn,
        regmaps: Sequence[RegMapEntry],
        *,
        partial_maps: bool = False,
    ):
        if len(regmaps) != 8:
            raise ValueError(f"regmaps must contain 8 entries, got {len(regmaps)}")
        prefix = 2 if txn.is_stride else 1
        b0_rab = [{"valid": 0, "lreg": 0, "preg": 0} for _ in range(8)]
        b0_rat = [{"valid": 0, "bits": 0} for _ in range(8)]
        b1_rab = [{"valid": 0, "lreg": 0, "preg": 0} for _ in range(8)]
        b1_rat = [{"valid": 0, "bits": 0} for _ in range(8)]
        if partial_maps:
            dvemul = (
                txn.vlmul
                if txn.is_indexed
                else ((txn.vlmul + txn.veew - txn.vsew) & 0x7)
            )
            dv_noless = 0 if (dvemul & 0b100) else (dvemul & 0b11)
            if txn.is_vlm:
                needed_vd = 1
            elif txn.is_whole:
                needed_vd = txn.nf + 1
            else:
                needed_vd = (txn.nf + 1) << dv_noless
            if txn.is_indexed and txn.nf == 0:
                ivemul = (txn.vlmul + txn.veew - txn.vsew) & 0x7
                iv_noless = 0 if (ivemul & 0b100) else (ivemul & 0b11)
                delta = iv_noless - dv_noless
                if delta > 0:
                    needed_vd = max(needed_vd, 1 << delta)
        else:
            needed_vd = 8
        for pos in range(prefix):
            b0_rab[pos] = {"valid": 1, "lreg": 0, "preg": 0}
            b0_rat[pos] = {"valid": 1, "bits": 0}
        for vd_idx, entry in enumerate(regmaps[:needed_vd]):
            pos = prefix + vd_idx
            target_rab = b0_rab if pos < 8 else b1_rab
            target_rat = b0_rat if pos < 8 else b1_rat
            slot = pos if pos < 8 else pos - 8
            target_rab[slot] = {
                "valid": 1,
                "lreg": entry.lreg,
                "preg": entry.new_preg,
            }
            target_rat[slot] = {"valid": 1, "bits": entry.old_preg}
        return (
            {f"m{i}": b0_rab[i] for i in range(8)},
            {f"m{i}": b0_rat[i] for i in range(8)},
            {f"m{i}": b1_rab[i] for i in range(8)},
            {f"m{i}": b1_rat[i] for i in range(8)},
        )

    def _drive(self, payload):
        self.inputs.drive(payload)

    def _sample(self):
        return _plain(self.outputs.sample().as_dict())

    @staticmethod
    def _read_batch(snapshot):
        entries = []
        for lane in range(8):
            item = snapshot["r"][f"p{lane}"]
            valid = bool(item["valid"])
            source = "old" if lane < 4 else "new"
            is_v0 = None
            if valid and "is_v0" in item:
                is_v0 = bool(item["is_v0"])
            entries.append(
                ReadChannel(
                    lane=lane,
                    source=source,
                    valid=valid,
                    addr=item["addr"] if valid else None,
                    is_v0=is_v0,
                )
            )
        return tuple(entries)

    @staticmethod
    def _write_batch(snapshot):
        entries = []
        for lane in range(4):
            item = snapshot["w"][f"p{lane}"]
            valid = bool(item["valid"])
            is_v0 = None
            if valid and lane == 0:
                is_v0 = bool(item["is_v0"])
            entries.append(
                WriteChannel(
                    lane=lane,
                    valid=valid,
                    addr=item["addr"] if valid else None,
                    data=item["data"] if valid else None,
                    is_v0=is_v0,
                )
            )
        return tuple(entries)

    @staticmethod
    def _rdata_payload(read_batch, vprf: Mapping[int, int]):
        payload = {}
        for idx in range(8):
            item = {"bits": 0}
            if idx < 4:
                item["valid"] = 0
            payload[f"p{idx}"] = item
        for channel in read_batch:
            if not channel.valid:
                continue
            if channel.addr not in vprf:
                raise KeyError(f"VPRF read address {channel.addr} has no supplied data")
            item = payload[f"p{channel.lane}"]
            item["bits"] = vprf[channel.addr]
            if channel.lane < 4:
                item["valid"] = 1
        return payload

    @staticmethod
    def _idle_quiet(snapshot) -> bool:
        if snapshot["busy"]:
            return False
        return not any(ch.valid for ch in VecExcpEnv._read_batch(snapshot)) and not any(
            ch.valid for ch in VecExcpEnv._write_batch(snapshot)
        )

    async def reset(self, reset_cycles: int = 2, idle_cycles: int = 2):
        await FallingEdge(self._clock)
        self._drive(self._base_payload(reset=1))
        for _ in range(reset_cycles):
            await RisingEdge(self._clock)
        await FallingEdge(self._clock)
        self._drive(self._base_payload(reset=0))
        snapshots = []
        for _ in range(idle_cycles):
            await RisingEdge(self._clock)
            snapshots.append(self._sample())
        quiet = all(self._idle_quiet(snapshot) for snapshot in snapshots)
        self._last_idle_quiet = quiet
        if quiet:
            self.coverage.sample_reset(True)
            self.coverage.sample_spurious("idle_quiet")
        return {"quiet": quiet, "snapshots": snapshots}

    async def run_transaction(
        self,
        txn: ExceptionTxn,
        regmaps: Sequence[RegMapEntry],
        vprf: Mapping[int, int],
        *,
        active_override: ExceptionTxn | None = None,
        active_override_valid: int = 0,
        partial_maps: bool = False,
        max_cycles: int = 40,
    ) -> TransactionResult:
        """Drive one transaction and collect all observed read/write batches."""
        if isinstance(txn, dict):
            txn = ExceptionTxn.from_mapping(txn)
        if not isinstance(txn, ExceptionTxn):
            raise TypeError("txn must be ExceptionTxn or a complete mapping")
        txn.validate()
        validate_regmaps(regmaps)
        expected = build_expected(txn, regmaps, vprf)
        observed = ObservedTransaction(
            idle_before_quiet=self._last_idle_quiet,
            offered=True,
        )
        b0_rab, b0_rat, b1_rab, b1_rat = self._map_batches(
            txn, regmaps, partial_maps=partial_maps
        )

        await FallingEdge(self._clock)
        trigger_payload = self._base_payload()
        trigger_payload["ex"] = self._ex_payload(txn, valid=1)
        self._drive(trigger_payload)
        await RisingEdge(self._clock)
        self._sample()

        await FallingEdge(self._clock)
        map0_payload = self._base_payload()
        map0_payload["rab"] = deepcopy(b0_rab)
        map0_payload["rat"] = deepcopy(b0_rat)
        if active_override is not None:
            map0_payload["ex"] = self._ex_payload(
                active_override, valid=active_override_valid
            )
        self._drive(map0_payload)
        await RisingEdge(self._clock)
        snapshot = self._sample()

        pending_rdata = None
        map1_sent = False
        quiet_cycles = 0
        cycles = 0

        while cycles < max_cycles:
            read_batch = self._read_batch(snapshot)
            if any(ch.valid for ch in read_batch):
                observed.read_batches.append(read_batch)
                pending_rdata = self._rdata_payload(read_batch, vprf)
            write_batch = self._write_batch(snapshot)
            if any(ch.valid for ch in write_batch):
                observed.write_batches.append(write_batch)

            busy = int(snapshot["busy"])
            observed.busy_trace.append(busy)
            observed.saw_busy = observed.saw_busy or bool(busy)

            active = any(ch.valid for ch in read_batch) or any(
                ch.valid for ch in write_batch
            )
            if active or busy:
                quiet_cycles = 0
            else:
                quiet_cycles += 1
            cycles += 1

            if map1_sent and observed.saw_busy and quiet_cycles >= 3:
                break

            await FallingEdge(self._clock)
            next_payload = self._base_payload()
            if not map1_sent:
                next_payload["rab"] = deepcopy(b1_rab)
                next_payload["rat"] = deepcopy(b1_rat)
                if active_override is not None:
                    next_payload["ex"] = self._ex_payload(
                        active_override, valid=active_override_valid
                    )
                map1_sent = True
            if pending_rdata is not None:
                next_payload["rdata"] = pending_rdata
                pending_rdata = None
            self._drive(next_payload)
            await RisingEdge(self._clock)
            snapshot = self._sample()

        observed.cycles = cycles
        observed.accepted = bool(
            observed.saw_busy
            or observed.read_batches
            or observed.write_batches
        )
        observed.completed = bool(
            observed.saw_busy and quiet_cycles >= 3 and cycles < max_cycles
        )

        for _ in range(2):
            await FallingEdge(self._clock)
            self._drive(self._base_payload())
            await RisingEdge(self._clock)
            tail = self._sample()
            if not self._idle_quiet(tail):
                observed.idle_after_quiet = False

        return TransactionResult(expected=expected, observed=observed)

    async def transact(
        self,
        txn: ExceptionTxn,
        regmaps: Sequence[RegMapEntry],
        vprf: Mapping[int, int],
        **kwargs,
    ) -> TransactionResult:
        """Public API: offer one transaction and wait for bounded completion."""
        return await self.run_transaction(txn, regmaps, vprf, **kwargs)

    def finish_transaction(self, result: TransactionResult, matrix_id: str) -> None:
        """Public API: compare all observed read/write obligations for one matrix cell."""
        self.check_transaction(result, matrix_id)

    def check_transaction(self, result: TransactionResult, matrix_id: str) -> None:
        if self.ut_check is None:
            raise RuntimeError("ut_check fixture was not supplied to VecExcpEnv")
        check_transaction(self.ut_check, result, matrix_id)

    def check_reset(self, reset_result, matrix_id: str = "M-RESET") -> None:
        if self.ut_check is None:
            raise RuntimeError("ut_check fixture was not supplied to VecExcpEnv")
        check_reset(self.ut_check, reset_result["quiet"], matrix_id)

    def sample_coverage(
        self,
        txn: ExceptionTxn,
        result: TransactionResult,
        *,
        partial_scope: str | None = None,
    ) -> None:
        """Sample coverage only after the caller's ut_check comparison succeeded."""
        exp = result.expected
        obs = result.observed
        self.coverage.sample_trigger(1)
        self.coverage.sample_mapping(layout_class(txn))
        if partial_scope is not None:
            self.coverage.sample_partial_merge(partial_scope)
        offset_class = "zero" if exp.e8_offset == 0 else "partial"
        self.coverage.sample_byte_merge(txn.veew, offset_class)
        if txn.is_indexed and txn.nf == 0:
            delta = exp.ivemul - exp.dvemul
            if delta <= 0:
                self.coverage.sample_indexed_remap("equal")
            elif delta == 1:
                self.coverage.sample_indexed_remap("plus1")
            elif delta == 2:
                self.coverage.sample_indexed_remap("plus2")

        has_merge = False
        has_move = False
        for batch in obs.read_batches:
            old_valid = any(ch.valid and ch.source == "old" for ch in batch)
            new_valid = any(ch.valid and ch.source == "new" for ch in batch)
            if not old_valid:
                continue
            if new_valid:
                has_merge = True
                request = "merge_pair"
            else:
                has_move = True
                request = "move_old"
            exported_isv0 = [
                ch.is_v0
                for ch in batch
                if ch.valid and ch.lane in (0, 4) and ch.is_v0 is not None
            ]
            self.coverage.sample_read(request, any(exported_isv0))

        for batch in exp.write_batches:
            for ch in batch:
                if ch.valid:
                    self.coverage.sample_write(ch.kind)
        if obs.completed:
            self.coverage.sample_busy_complete()
        if obs.idle_before_quiet and obs.idle_after_quiet:
            self.coverage.sample_spurious("idle_quiet")
            self.coverage.sample_spurious("post_quiet")
        if obs.completed:
            self.coverage.sample_spurious("active_clean")
