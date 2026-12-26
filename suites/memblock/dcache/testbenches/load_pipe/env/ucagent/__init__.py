"""Timing-level environment for LoadPipe.

The environment drives the public request/response ports through a Toffee
Bundle, advances the native clock phase-by-phase under a single Execution and
captures immutable output snapshots at S0, S1, S2, S3, S4 and the following
idle cycle. Expected values are computed independently by model.expected().
"""
from __future__ import annotations

from toffee import ClockCycles, CombStable, Execution, XCommClockBackend

from suites.memblock.dcache.testbenches.load_pipe.model import ucagent as model
from suites.memblock.dcache.testbenches.load_pipe.env.ucagent.bundle import INPUT_FIELDS, OUTPUT_FIELDS, bind_inputs, bind_outputs


class LoadPipeEnv:
    def __init__(self, dut, coverage=None, backend=None) -> None:
        self.dut = dut
        self.coverage = coverage
        self.backend = backend
        self.inputs = bind_inputs(dut)
        self.outputs = bind_outputs(dut)
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.dut.reset.AsImmWrite()
        self._vals = self._default_inputs()
        self.transactions = 0

    @staticmethod
    def _default_inputs() -> dict:
        vals = {name: 0 for name in INPUT_FIELDS}
        vals.update(
            {
                "tag_ready": 1,
                "bdata_ready": 1,
                "miss_req_ready": 1,
                "miss_resp_handled": 1,
                "miss_resp_id": 0,
            }
        )
        return vals

    def _drive(self, vals: dict) -> None:
        self._vals = dict(self._default_inputs())
        self._vals.update(vals)
        self.inputs.drive(self._vals)

    def _drive_current(self) -> None:
        self.inputs.drive(self._vals)

    def sample(self) -> dict:
        snap = self.outputs.sample()
        return {name: snap[name].as_int() for name in OUTPUT_FIELDS}

    def _new_backend(self):
        return XCommClockBackend(self.dut)

    async def _with_execution(self, body):
        backend = self.backend
        own = backend is None
        if own:
            backend = self._new_backend()
        try:
            async with Execution(backend):
                return await body()
        finally:
            if own:
                backend.close()

    async def reset(self, cycles: int = 3, settle: int = 2) -> None:
        async def body():
            self._drive({})
            self.dut.reset.Set(1)
            await ClockCycles(self.dut.clock, cycles)
            self.dut.reset.Set(0)
            await ClockCycles(self.dut.clock, settle)
            await CombStable()
        await self._with_execution(body)

    async def idle(self, cycles: int = 1) -> list[dict]:
        async def body():
            self._drive({})
            out = []
            for _ in range(cycles):
                await CombStable()
                out.append(self.sample())
                await ClockCycles(self.dut.clock, 1)
            return out
        return await self._with_execution(body)

    _STIM_KEYS = {
        "vaddr", "vaddr_dup", "paddr", "paddr_lsu", "paddr_dc", "mask", "cmd",
        "instrtype", "lqidx_flag", "lqidx_value", "load128", "tag_ways",
        "tag_multi", "tag_match", "tag_way", "coh", "meta_coh", "extra_meta",
        "raw_tag_resp", "tag_error_way", "tag_error_kind", "banks", "tag_ready",
        "banked_ready", "s1_kill", "s2_kill", "specmiss", "mshr_full",
        "grant_valid", "grant_bits", "occupy_fail", "wbq_block",
        "miss_req_ready", "miss_resp_id", "miss_resp_handled",
        "bank_conflict", "rr_bank_conflict", "read_correctable",
        "read_uncorrectable", "cf_query_resp",
    }

    def build_stimulus(self, **kw) -> tuple[dict, dict]:
        unknown = set(kw) - self._STIM_KEYS
        if unknown:
            raise ValueError(f"unknown transaction fields: {sorted(unknown)}")
        vaddr = kw.get("vaddr", 0x1000)
        vaddr_dup = kw.get("vaddr_dup", vaddr)
        paddr = kw.get("paddr", 0x8000)
        base_paddr = (paddr & ~0xFFF) | (vaddr & 0xFFF)
        paddr_lsu = kw.get("paddr_lsu", base_paddr)
        paddr_dc = kw.get("paddr_dc", base_paddr)
        mask = kw.get("mask", 0xFF)
        cmd = kw.get("cmd", 0)
        instrtype = kw.get("instrtype", 0)
        lqidx_flag = kw.get("lqidx_flag", 0)
        lqidx_value = kw.get("lqidx_value", 1)
        load128 = bool(kw.get("load128", False))

        tag_ways = kw.get("tag_ways")
        if tag_ways is None:
            if kw.get("tag_multi") is not None:
                tag_ways = list(kw["tag_multi"])
            elif kw.get("tag_match", True):
                tag_ways = [kw.get("tag_way", 0)]
            else:
                tag_ways = []
        tag_ways = list(tag_ways)
        coh = kw.get("coh", 3)
        meta_coh = kw.get("meta_coh")
        if meta_coh is None:
            meta_coh = [coh if way in tag_ways else 0 for way in range(4)]
        else:
            meta_coh = list(meta_coh)
        extra_meta = kw.get("extra_meta")
        if extra_meta is None:
            extra_meta = [{"denied": 0, "corrupt": 0, "prefetch": 0} for _ in range(4)]
        else:
            extra_meta = [
                {
                    "denied": int(item.get("denied", 0)),
                    "corrupt": int(item.get("corrupt", 0)),
                    "prefetch": int(item.get("prefetch", 0)),
                }
                for item in extra_meta
            ]

        if not 0 <= vaddr < (1 << 50):
            raise ValueError("vaddr out of range")
        if not 0 <= vaddr_dup < (1 << 50):
            raise ValueError("vaddr_dup out of range")
        if not 0 <= paddr_lsu < (1 << 48) or not 0 <= paddr_dc < (1 << 48):
            raise ValueError("paddr out of range")
        if not 0 <= mask < (1 << 16):
            raise ValueError("mask out of range")
        if not 0 <= cmd < (1 << 5):
            raise ValueError("cmd out of range")
        if not 0 <= instrtype < (1 << 4):
            raise ValueError("instrtype out of range")
        if not 0 <= lqidx_value < (1 << 7):
            raise ValueError("lqidx_value out of range")
        if load128 and (vaddr & 0xF):
            raise ValueError("load128 requires 16-byte aligned vaddr")
        if any(way not in range(4) for way in tag_ways):
            raise ValueError("tag_ways out of range")

        ptag_dc = (paddr_dc >> 12) & model.MASK36
        raw_tag = kw.get("raw_tag_resp")
        if raw_tag is None:
            tag_resp = []
            for way in range(4):
                if way in tag_ways:
                    tag_resp.append(model.encode_tag(ptag_dc))
                else:
                    tag_resp.append(model.encode_tag((ptag_dc + 1 + way) & model.MASK36))
        else:
            tag_resp = [int(x) for x in raw_tag]
        err_way = kw.get("tag_error_way")
        err_kind = kw.get("tag_error_kind")
        if err_way is not None and err_way not in range(4):
            raise ValueError("tag_error_way out of range")
        if err_way is not None and err_kind:
            if err_kind == "single":
                tag_resp[err_way] ^= 1 << 0
            elif err_kind == "double":
                tag_resp[err_way] ^= (1 << 0) | (1 << 1)
            else:
                raise ValueError(f"unknown tag_error_kind {err_kind}")

        banks = list(kw.get("banks", [0x100 + i for i in range(8)]))
        if len(banks) != 8:
            raise ValueError("banks must have 8 entries")

        stim = {
            "vaddr": vaddr,
            "vaddr_dup": vaddr_dup,
            "paddr_lsu": paddr_lsu,
            "paddr_dc": paddr_dc,
            "mask": mask,
            "cmd": cmd,
            "instrtype": instrtype,
            "lqidx_flag": lqidx_flag,
            "lqidx_value": lqidx_value,
            "load128": load128,
            "tag_resp": tag_resp,
            "meta_coh": meta_coh,
            "extra_meta": extra_meta,
            "banks": banks,
            "tag_ready": bool(kw.get("tag_ready", True)),
            "banked_ready": bool(kw.get("banked_ready", True)),
            "s1_kill": bool(kw.get("s1_kill", False)),
            "s2_kill": bool(kw.get("s2_kill", False)),
            "specmiss": bool(kw.get("specmiss", False)),
            "mshr_full": bool(kw.get("mshr_full", False)),
            "grant_valid": bool(kw.get("grant_valid", False)),
            "grant_bits": kw.get("grant_bits", 0),
            "occupy_fail": bool(kw.get("occupy_fail", False)),
            "wbq_block": bool(kw.get("wbq_block", False)),
            "miss_req_ready": bool(kw.get("miss_req_ready", True)),
            "miss_resp_id": kw.get("miss_resp_id", 0),
            "miss_resp_handled": bool(kw.get("miss_resp_handled", True)),
            "bank_conflict": bool(kw.get("bank_conflict", False)),
            "rr_bank_conflict": bool(kw.get("rr_bank_conflict", False)),
            "read_correctable": bool(kw.get("read_correctable", False)),
            "read_uncorrectable": bool(kw.get("read_uncorrectable", False)),
            "cf_query_resp": bool(kw.get("cf_query_resp", False)),
        }
        vals = {
            "req_valid": 1,
            "cmd": cmd,
            "vaddr": vaddr,
            "vaddr_dup": vaddr_dup,
            "mask": mask,
            "instrtype": instrtype,
            "lqidx_flag": lqidx_flag,
            "lqidx_value": lqidx_value,
            "s1_kill": int(stim["s1_kill"]),
            "s2_kill": int(stim["s2_kill"]),
            "paddr_lsu": paddr_lsu,
            "paddr_dc": paddr_dc,
            "specmiss": int(stim["specmiss"]),
            "mshr_full": int(stim["mshr_full"]),
            "grant_valid": int(stim["grant_valid"]),
            "grant_bits": stim["grant_bits"],
            "load128": int(load128),
            "tag_ready": int(stim["tag_ready"]),
            "bdata_ready": int(stim["banked_ready"]),
            "read_correctable": int(stim["read_correctable"]),
            "read_uncorrectable": int(stim["read_uncorrectable"]),
            "bank_conflict": int(stim["bank_conflict"]),
            "rr_bank_conflict": int(stim["rr_bank_conflict"]),
            "miss_req_ready": int(stim["miss_req_ready"]),
            "miss_resp_id": stim["miss_resp_id"],
            "miss_resp_handled": int(stim["miss_resp_handled"]),
            "wbq_block": int(stim["wbq_block"]),
            "occupy_fail": int(stim["occupy_fail"]),
            "cf_query_resp": int(stim["cf_query_resp"]),
        }
        for way in range(4):
            vals[f"meta_coh_{way}"] = meta_coh[way]
            vals[f"tag_resp_{way}"] = tag_resp[way]
            vals[f"extra_denied_{way}"] = extra_meta[way]["denied"]
            vals[f"extra_corrupt_{way}"] = extra_meta[way]["corrupt"]
            vals[f"extra_prefetch_{way}"] = extra_meta[way]["prefetch"]
        for bank in range(8):
            vals[f"bank_data_{bank}"] = banks[bank]
        return stim, vals

    async def run_tx(self, **kw) -> dict:
        stim, vals = self.build_stimulus(**kw)
        exp = model.expected(stim)

        async def body():
            self._drive(vals)
            await CombStable()
            s0 = self.sample()
            await ClockCycles(self.dut.clock, 1)
            self._vals["req_valid"] = 0
            self._drive_current()
            await CombStable()
            s1 = self.sample()
            await ClockCycles(self.dut.clock, 1)
            await CombStable()
            s2 = self.sample()
            await ClockCycles(self.dut.clock, 1)
            await CombStable()
            s3 = self.sample()
            await ClockCycles(self.dut.clock, 1)
            await CombStable()
            s4 = self.sample()
            await ClockCycles(self.dut.clock, 1)
            await CombStable()
            s5 = self.sample()
            return {
                "stim": stim,
                "expected": exp,
                "s0": s0,
                "s1": s1,
                "s2": s2,
                "s3": s3,
                "s4": s4,
                "s5": s5,
            }

        result = await self._with_execution(body)
        self.transactions += 1
        return result

    async def reset_mid_tx(self, reset_phase: str = "s1", **kw) -> dict:
        stim, vals = self.build_stimulus(**kw)

        async def body():
            self._drive(vals)
            await CombStable()
            s0 = self.sample()
            await ClockCycles(self.dut.clock, 1)
            self._vals["req_valid"] = 0
            self._drive_current()
            await CombStable()
            s1 = self.sample()
            if reset_phase == "s1":
                self.dut.reset.Set(1)
                await CombStable()
                during = self.sample()
            else:
                await ClockCycles(self.dut.clock, 1)
                await CombStable()
                s2 = self.sample()
                if reset_phase == "s2":
                    self.dut.reset.Set(1)
                    await CombStable()
                    during = self.sample()
                else:
                    await ClockCycles(self.dut.clock, 1)
                    await CombStable()
                    s3 = self.sample()
                    self.dut.reset.Set(1)
                    await CombStable()
                    during = self.sample()
            await ClockCycles(self.dut.clock, 2)
            self.dut.reset.Set(0)
            self._drive({})
            await ClockCycles(self.dut.clock, 2)
            await CombStable()
            after = self.sample()
            return {
                "stim": stim,
                "s0": s0,
                "s1": s1,
                "during": during,
                "after": after,
            }

        result = await self._with_execution(body)
        self.transactions += 1
        return result
