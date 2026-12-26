"""MainPipe transaction environment bound to the real compiled DUT.

The environment owns one XCommClockBackend/Execution, drives every public
input from a single input Bundle, captures pre-edge immutable output snapshots
at each clock cycle, and exposes transaction-level request helpers.  Tests
never touch DUT pins directly.
"""

from toffee import CombStable, Execution, FallingEdge, RisingEdge, XCommClockBackend

from suites.memblock.dcache.testbenches.main_pipe.model import ucagent as model
from suites.memblock.dcache.testbenches.main_pipe.coverage.ucagent import sample_checked
from suites.memblock.dcache.testbenches.main_pipe.env.ucagent.bundle import (
    build_inputs,
    build_outputs,
    default_inputs,
    flat_snapshot,
)
from suites.memblock.dcache.testbenches.main_pipe.transactions.ucagent import (
    AtomicRequest,
    PrefetchRequest,
    ProbeRequest,
    RefillInfo,
    RefillRequest,
    StoreRequest,
    WayState,
)


class MainPipeEnv:
    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.ut_check = ut_check
        self.inputs = build_inputs(dut)
        self.outputs = build_outputs(dut)
        self._values = default_inputs()
        self.backend = None
        self.execution = None
        self.cycle = 0
        self.history = []
        self.mem = {}
        self._data_line = None
        self._data_ecc = {}
        self._active_full_index = None
        self._active_full = False
        self._started = False

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    async def _ensure_started(self):
        if self._started:
            return
        for name in self._values:
            getattr(self.dut, name).AsImmWrite()
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(self.backend)
        await self.execution.__aenter__()
        self._started = True

    async def reset(self):
        await self._ensure_started()
        self._values = default_inputs()
        self._values["reset"] = 1
        for _ in range(3):
            await self._step()
        self._values["reset"] = 0
        for _ in range(2):
            await self._step()
        self.history.clear()
        self.cycle = 0

    async def close(self):
        if self.execution is not None:
            await self.execution.__aexit__(None, None, None)
            self.execution = None
        if self.backend is not None:
            self.backend.close()
            self.backend = None
        self._started = False

    # ------------------------------------------------------------------
    # memory view / responses
    # ------------------------------------------------------------------
    def configure_set(self, idx: int, ways):
        rows = list(ways)
        while len(rows) < 4:
            rows.append(WayState())
        if len(rows) != 4:
            raise ValueError("configure_set expects at most 4 way states")
        self.mem[idx & 0xFF] = rows[:4]

    def set_data_line(self, line: int | None):
        self._data_line = None if line is None else (line & ((1 << 512) - 1))

    def set_data_ecc(self, bank: int, error_mask: int = 0, correctable: int = 0, uncorrectable: int = 0):
        self._data_ecc[bank] = (error_mask & 0xFFFF, int(bool(correctable)), int(bool(uncorrectable)))

    def clear_data_ecc(self):
        self._data_ecc.clear()

    def _drive_set_view(self, idx: int):
        rows = self.mem.get(idx & 0xFF, [WayState() for _ in range(4)])
        for way in range(4):
            w = rows[way]
            self._values[f"io_meta_resp_{way}_coh_state"] = w.coh & 0x3
            self._values[f"io_extra_meta_resp_{way}_error_tl_denied"] = w.error_tl_denied & 1
            self._values[f"io_extra_meta_resp_{way}_error_tl_corrupt"] = w.error_tl_corrupt & 1
            self._values[f"io_extra_meta_resp_{way}_prefetch"] = w.prefetch & 0x7
            self._values[f"io_extra_meta_resp_{way}_access"] = w.access & 1
            self._values[f"io_extra_meta_resp_{way}_latency"] = w.latency & 0xFFFF
            if w.tag_raw is not None:
                tag_code = w.tag_raw & ((1 << 43) - 1)
            else:
                tag_code = model.secded_tag_encode(w.tag & ((1 << 36) - 1))
            self._values[f"io_tag_resp_{way}"] = tag_code
        if self._data_line is not None:
            line = self._data_line
        else:
            line = 0
            for w in rows:
                if w.coh != 0:
                    line = w.line
                    break
        for bank in range(32):
            self._values[f"io_data_resp_{bank}_raw_data"] = (line >> (16 * bank)) & 0xFFFF
            mask, corr, uncorr = self._data_ecc.get(bank, (0, 0, 0))
            self._values[f"io_data_ecc_{bank}_errorMask"] = mask
            self._values[f"io_data_ecc_{bank}_correctable"] = corr
            self._values[f"io_data_ecc_{bank}_uncorrectable"] = uncorr

    def _drive_idx_for_vaddr(self, vaddr: int):
        self._drive_set_view(model.dcache_idx(vaddr))

    # ------------------------------------------------------------------
    # cycle stepping / sampling
    # ------------------------------------------------------------------
    async def _step(self):
        await FallingEdge(self.dut.clock)
        self.inputs.drive(self._values)
        await CombStable()
        value = flat_snapshot(self.outputs.sample())
        self.cycle += 1
        value["_cycle"] = self.cycle
        value["_inputs"] = dict(self._values)
        self.history.append(value)
        await RisingEdge(self.dut.clock)
        return value

    async def step(self, count: int = 1):
        snapshots = []
        for _ in range(count):
            snapshots.append(await self._step())
        return snapshots

    async def wait_accept(self, valid_key: str, ready_key: str, max_cycles: int = 12):
        for _ in range(max_cycles):
            snap = await self._step()
            if snap[ready_key] and self._values[valid_key]:
                self._values[valid_key] = 0
                return snap
        raise TimeoutError(f"request not accepted on {valid_key}/{ready_key}")

    async def wait_for(self, predicate, max_cycles: int = 24):
        """Step until predicate(snapshot) is true; return matching snapshot."""
        for _ in range(max_cycles):
            snap = await self._step()
            if predicate(snap):
                return snap
        raise TimeoutError("expected DUT response not observed within budget")

    async def observe(self, cycles: int = 8):
        """Step cycles and return the new history slice."""
        start = len(self.history)
        await self.step(cycles)
        return self.history[start:]

    # ------------------------------------------------------------------
    # request helpers
    # ------------------------------------------------------------------
    def _clear_request_valid(self):
        for key in (
            "io_store_req_valid",
            "io_atomic_req_valid",
            "io_probe_req_valid",
            "io_refill_req_valid",
            "io_prefetch_req_valid",
        ):
            self._values[key] = 0

    async def submit_store(self, req: StoreRequest):
        self._clear_request_valid()
        self._drive_idx_for_vaddr(req.vaddr)
        self._values.update(
            {
                "io_store_req_valid": 1,
                "io_store_req_bits_vaddr": req.vaddr & ((1 << 50) - 1),
                "io_store_req_bits_addr": req.addr & ((1 << 48) - 1),
                "io_store_req_bits_data": req.data & ((1 << 512) - 1),
                "io_store_req_bits_mask": req.mask & ((1 << 64) - 1),
                "io_store_req_bits_id": req.id & 0x3F,
            }
        )
        return await self.wait_accept("io_store_req_valid", "io_store_req_ready")

    async def submit_atomic(self, req: AtomicRequest):
        self._clear_request_valid()
        self._drive_idx_for_vaddr(req.vaddr)
        self._values.update(
            {
                "io_atomic_req_valid": 1,
                "io_atomic_req_bits_cmd": req.cmd & 0x1F,
                "io_atomic_req_bits_vaddr": req.vaddr & ((1 << 50) - 1),
                "io_atomic_req_bits_addr": req.addr & ((1 << 48) - 1),
                "io_atomic_req_bits_word_idx": req.word_idx & 0x7,
                "io_atomic_req_bits_amo_data": req.amo_data & ((1 << 128) - 1),
                "io_atomic_req_bits_amo_mask": req.amo_mask & 0xFFFF,
                "io_atomic_req_bits_amo_cmp": req.amo_cmp & ((1 << 128) - 1),
            }
        )
        return await self.wait_accept("io_atomic_req_valid", "io_atomic_req_ready")

    async def submit_probe(self, req: ProbeRequest):
        self._clear_request_valid()
        self._drive_idx_for_vaddr(req.vaddr)
        self._values.update(
            {
                "io_probe_req_valid": 1,
                "io_probe_req_bits_miss": req.miss & 1,
                "io_probe_req_bits_miss_id": req.miss_id & 0xF,
                "io_probe_req_bits_occupy_way": req.occupy_way & 0xF,
                "io_probe_req_bits_miss_fail_cause_evict_btot": req.miss_fail_cause_evict_btot & 1,
                "io_probe_req_bits_probe": req.probe & 1,
                "io_probe_req_bits_local_evict": req.local_evict & 1,
                "io_probe_req_bits_local_evict_tag": req.local_evict_tag & 1,
                "io_probe_req_bits_local_evict_clean_only": req.local_evict_clean_only & 1,
                "io_probe_req_bits_local_evict_way_en": req.local_evict_way_en & 0xF,
                "io_probe_req_bits_probe_param": req.probe_param & 0x3,
                "io_probe_req_bits_probe_need_data": req.probe_need_data & 1,
                "io_probe_req_bits_source": req.source & 0xF,
                "io_probe_req_bits_cmd": req.cmd & 0x1F,
                "io_probe_req_bits_vaddr": req.vaddr & ((1 << 50) - 1),
                "io_probe_req_bits_addr": req.addr & ((1 << 48) - 1),
                "io_probe_req_bits_store_data": req.store_data & ((1 << 512) - 1),
                "io_probe_req_bits_store_mask": req.store_mask & ((1 << 64) - 1),
                "io_probe_req_bits_word_idx": req.word_idx & 0x7,
                "io_probe_req_bits_amo_data": req.amo_data & ((1 << 128) - 1),
                "io_probe_req_bits_amo_mask": req.amo_mask & 0xFFFF,
                "io_probe_req_bits_amo_cmp": req.amo_cmp & ((1 << 128) - 1),
                "io_probe_req_bits_replace": req.replace & 1,
                "io_probe_req_bits_pf_source": req.pf_source & 0x7,
                "io_probe_req_bits_access": req.access & 1,
                "io_probe_req_bits_id": req.id & 0x3F,
            }
        )
        return await self.wait_accept("io_probe_req_valid", "io_probe_req_ready")

    async def submit_refill(self, req: RefillRequest, info: RefillInfo):
        self._clear_request_valid()
        self._drive_idx_for_vaddr(req.vaddr)
        self._values.update(
            {
                "io_refill_req_valid": 1,
                "io_refill_req_bits_miss_id": req.miss_id & 0xF,
                "io_refill_req_bits_occupy_way": req.occupy_way & 0xF,
                "io_refill_req_bits_miss_fail_cause_evict_btot": req.miss_fail_cause_evict_btot & 1,
                "io_refill_req_bits_source": req.source & 0xF,
                "io_refill_req_bits_cmd": req.cmd & 0x1F,
                "io_refill_req_bits_vaddr": req.vaddr & ((1 << 50) - 1),
                "io_refill_req_bits_addr": req.addr & ((1 << 48) - 1),
                "io_refill_req_bits_word_idx": req.word_idx & 0x7,
                "io_refill_req_bits_amo_data": req.amo_data & ((1 << 128) - 1),
                "io_refill_req_bits_amo_mask": req.amo_mask & 0xFFFF,
                "io_refill_req_bits_amo_cmp": req.amo_cmp & ((1 << 128) - 1),
                "io_refill_req_bits_pf_source": req.pf_source & 0x7,
                "io_refill_req_bits_access": req.access & 1,
                "io_refill_req_bits_id": req.id & 0x3F,
                "io_refill_info_valid": 1,
                "io_refill_info_bits_store_data": info.store_data & ((1 << 512) - 1),
                "io_refill_info_bits_store_mask": info.store_mask & ((1 << 64) - 1),
                "io_refill_info_bits_miss_param": info.miss_param & 0x3,
                "io_refill_info_bits_error_tl_denied": info.error_tl_denied & 1,
                "io_refill_info_bits_error_tl_corrupt": info.error_tl_corrupt & 1,
                "io_refill_info_bits_refill_latency": info.refill_latency & 0xFFFF,
            }
        )
        snap = await self.wait_accept("io_refill_req_valid", "io_refill_req_ready")
        return snap

    async def submit_prefetch(self, req: PrefetchRequest):
        self._clear_request_valid()
        self._drive_idx_for_vaddr(req.vaddr)
        self._values.update(
            {
                "io_prefetch_req_valid": 1,
                "io_prefetch_req_bits_paddr": req.paddr & ((1 << 48) - 1),
                "io_prefetch_req_bits_vaddr": req.vaddr & ((1 << 50) - 1),
                "io_prefetch_req_bits_pf_source_value": req.pf_source & 0x7,
            }
        )
        return await self.wait_accept("io_prefetch_req_valid", "io_prefetch_req_ready")

    # ------------------------------------------------------------------
    # response helpers (request acceptance is separate from response)
    # ------------------------------------------------------------------
    async def wait_store_hit(self, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get("io_store_hit_resp_valid")), max_cycles)

    async def wait_store_replay(self, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get("io_store_replay_resp_valid")), max_cycles)

    async def wait_atomic_resp(self, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get("io_atomic_resp_valid")), max_cycles)

    async def wait_miss_req(self, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get("io_miss_req_valid")), max_cycles)

    async def wait_wb(self, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get("io_wb_valid")), max_cycles)

    async def wait_probe_resp(self, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get("io_probe_resp_valid")), max_cycles)

    async def wait_evict_done(self, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get("io_evict_done_valid")), max_cycles)

    async def wait_error(self, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get("io_error_valid")), max_cycles)

    async def wait_flag(self, flag_name: str, max_cycles: int = 24):
        return await self.wait_for(lambda s: bool(s.get(flag_name)), max_cycles)

    def flag_snapshots(self, flag_name: str):
        return [s for s in self.history if s.get(flag_name)]

    async def settle(self, cycles: int = 4):
        """Observe a finite tail window without clearing or synthesizing debts."""
        return await self.observe(cycles)

    # ------------------------------------------------------------------
    # direct environment controls (transactions still own all DUT driving)
    # ------------------------------------------------------------------
    def set_input(self, name: str, value: int):
        if name not in self._values:
            raise KeyError(f"unknown input pin field: {name}")
        self._values[name] = int(value)

    def clear_refill_info(self):
        self._values["io_refill_info_valid"] = 0

    def set_ready(self, **kwargs):
        mapping = {
            "tag_read": "io_tag_read_ready",
            "data_readline": "io_data_readline_ready",
            "miss_req": "io_miss_req_ready",
            "wb": "io_wb_ready",
            "tag_evict": "io_tag_evict_ready",
            "data_evict": "io_data_evict_ready",
        }
        for key, value in kwargs.items():
            self._values[mapping[key]] = int(bool(value))

    def outputs_written(self, snapshot) -> dict:
        banks = [snapshot.get(f"io_data_write_bits_data_{i}") for i in range(32)]
        return {
            "valid": snapshot.get("io_data_write_valid"),
            "wmask": snapshot.get("io_data_write_bits_wmask"),
            "banks": banks,
        }

    # ------------------------------------------------------------------
    # coverage
    # ------------------------------------------------------------------
    def sample_coverage(self, group_name: str, sample: dict):
        sample_checked(group_name, sample)
