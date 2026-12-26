from toffee import Bundle, Execution, FallingEdge, RisingEdge, XCommClockBackend

from suites.memblock.dcache.testbenches.banked_data_array.coverage.ucagent import (
    sample_conflict,
    sample_ecc_roundtrip,
    sample_line,
    sample_read,
    sample_write,
)


def _read_input_map(port):
    return {
        "valid": f"io_read_{port}_valid",
        "way_en": f"io_read_{port}_bits_way_en",
        "addr": f"io_read_{port}_bits_addr",
        "addr_dup": f"io_read_{port}_bits_addr_dup",
        "bank_mask": f"io_read_{port}_bits_bankMask",
        "lq_idx_flag": f"io_read_{port}_bits_lqIdx_flag",
        "lq_idx_value": f"io_read_{port}_bits_lqIdx_value",
    }


def _read_output_map(port):
    mapping = {
        "ready": f"io_read_{port}_ready",
        "correctable": f"io_read_correctable_delayed_{port}",
        "uncorrectable": f"io_read_uncorrectable_delayed_{port}",
        "bank_conflict_slow": f"io_bank_conflict_slow_{port}",
        "rr_bank_conflict_slow": f"io_rr_bank_conflict_slow_{port}",
    }
    for slot in range(8):
        mapping[f"resp_{slot}"] = f"io_read_resp_{port}_{slot}_raw_data"
    return mapping


def _line_input_map():
    return {
        "valid": "io_readline_valid",
        "addr": "io_readline_bits_addr",
        "rmask": "io_readline_bits_rmask",
        "way": "io_readline_bits_way",
        "can_go": "io_readline_can_go",
        "stall": "io_readline_stall",
        "can_resp": "io_readline_can_resp",
    }


def _line_output_map():
    mapping = {"ready": "io_readline_ready"}
    for bank in range(32):
        mapping[f"resp_{bank}"] = f"io_readline_resp_{bank}_raw_data"
        mapping[f"ecc_{bank}_error_mask"] = f"io_readline_ecc_{bank}_errorMask"
        mapping[f"ecc_{bank}_correctable"] = f"io_readline_ecc_{bank}_correctable"
        mapping[f"ecc_{bank}_uncorrectable"] = f"io_readline_ecc_{bank}_uncorrectable"
    return mapping


def _write_input_map():
    mapping = {
        "valid": "io_write_valid",
        "wmask": "io_write_bits_wmask",
    }
    for bank in range(32):
        mapping[f"data_{bank}"] = f"io_write_bits_data_{bank}"
        mapping[f"dup_{bank}_valid"] = f"io_write_dup_{bank}_valid"
        mapping[f"dup_{bank}_way_en"] = f"io_write_dup_{bank}_bits_way_en"
        mapping[f"dup_{bank}_addr"] = f"io_write_dup_{bank}_bits_addr"
    return mapping


def _mbist_input_map():
    return {
        "array": "boreChildrenBd_bore_array",
        "all": "boreChildrenBd_bore_all",
        "req": "boreChildrenBd_bore_req",
        "writeen": "boreChildrenBd_bore_writeen",
        "be": "boreChildrenBd_bore_be",
        "addr": "boreChildrenBd_bore_addr",
        "indata": "boreChildrenBd_bore_indata",
        "readen": "boreChildrenBd_bore_readen",
        "addr_rd": "boreChildrenBd_bore_addr_rd",
    }


def _mbist_output_map():
    return {
        "ack": "boreChildrenBd_bore_ack",
        "outdata": "boreChildrenBd_bore_outdata",
    }


def _dft_input_map():
    mapping = {}
    for bank in range(32):
        prefix = "sigFromSrams_bore" if bank == 0 else f"sigFromSrams_bore_{bank}"
        for field in (
            "ram_hold",
            "ram_bypass",
            "ram_bp_clken",
            "ram_aux_clk",
            "ram_aux_ckbp",
            "ram_mcp_hold",
            "cgen",
        ):
            mapping[f"bank_{bank}_{field}"] = f"{prefix}_{field}"
    return mapping


def _one_hot_index(way_en):
    if way_en == 0 or way_en & (way_en - 1):
        raise ValueError(f"way_en must be one-hot, got {way_en:#x}")
    return way_en.bit_length() - 1


def _write_payload(wmask, data, dup_valid, dup_way_en, dup_addr):
    payload = {"valid": 1, "wmask": wmask}
    for bank in range(32):
        payload[f"data_{bank}"] = data.get(bank, 0)
        payload[f"dup_{bank}_valid"] = dup_valid.get(bank, 0)
        payload[f"dup_{bank}_way_en"] = dup_way_en.get(bank, 0)
        payload[f"dup_{bank}_addr"] = dup_addr.get(bank, 0)
    return payload


class BankedDataArrayEnv:
    def __init__(self, dut, ut_check=None, coverage=None):
        self.dut = dut
        self.check = ut_check
        self.coverage = coverage or {}
        self._last_write = None
        self._line_held = False
        self._read_conflict_pending = False
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut)
        self.memory = {}
        self._outstanding = 0
        self._last_line = {
            "addr": 0,
            "way": 0,
            "rmask": 0xFFFFFFFF,
            "can_go": 0,
            "stall": 0,
            "can_resp": 0,
        }
        self.timing = Bundle.bind(dut, {"clock": "clock", "reset": "reset"})
        self.control = Bundle.bind(dut, {"reset": "reset"})
        self.read_inputs = tuple(
            Bundle.bind(dut, _read_input_map(port)) for port in range(3)
        )
        self.read_outputs = tuple(
            Bundle.bind(dut, _read_output_map(port)) for port in range(3)
        )
        self.readline_inputs = Bundle.bind(dut, _line_input_map())
        self.readline_outputs = Bundle.bind(dut, _line_output_map())
        self.write_inputs = Bundle.bind(dut, _write_input_map())
        self.mbist_inputs = Bundle.bind(dut, _mbist_input_map())
        self.mbist_outputs = Bundle.bind(dut, _mbist_output_map())
        self.dft_inputs = Bundle.bind(dut, _dft_input_map())

    def close(self):
        self.backend.close()

    def _group(self, name):
        return self.coverage.get(name) if self.coverage else None

    def _sample_conflict(self, **kwargs):
        group = self._group("bda.conflict")
        if group is not None:
            sample_conflict(group, **kwargs)

    def _sample_read_observation(
        self, *, port, addr, addr_dup, way, bank_mask, actual, expected
    ):
        base = ((addr >> 1) & 0x1F) & ~7
        group = self._group("bda.read")
        if group is not None:
            sample_read(
                group,
                port=port,
                bank_mask=bank_mask,
                bank_base=base,
                way=way,
                addr_source_region=0 if base < 16 else 1,
                addr_dup_differs=self._model_set(addr)
                != self._model_set(addr_dup),
            )
        ecc = self._group("bda.ecc")
        if ecc is not None and expected is not None:
            for slot in range(8):
                if expected[slot] is not None:
                    sample_ecc_roundtrip(
                        ecc,
                        path=0,
                        value=actual[slot],
                        bank=base + slot,
                        way=way,
                    )

    def _sample_write_observation(
        self,
        *,
        wmask,
        dup_valid,
        dup_way_en,
        dup_addr,
        visibility=0,
        visibility_observed=False,
    ):
        group = self._group("bda.write")
        if group is None:
            return
        dup_valid_mask = 0
        for bank in range(32):
            if dup_valid.get(bank, 0):
                dup_valid_mask |= 1 << bank
        dup_addr_differs = (
            len(
                {
                    self._model_set(dup_addr.get(bank, 0))
                    for bank in range(32)
                }
            )
            > 1
        )
        for bank in range(32):
            way_en = dup_way_en.get(bank, 0)
            if way_en == 0 or way_en & (way_en - 1):
                continue
            way = way_en.bit_length() - 1
            if way > 3:
                continue
            sample_write(
                group,
                wmask=wmask,
                dup_valid_mask=dup_valid_mask,
                bank=bank,
                way=way,
                dup_addr_differs=dup_addr_differs,
                visibility=visibility,
                visibility_observed=visibility_observed,
            )

    def _remember_write(self, *, wmask, data, dup_valid, dup_way_en, dup_addr):
        self._last_write = {
            "wmask": wmask,
            "data": dict(data),
            "dup_valid": dict(dup_valid),
            "dup_way_en": dict(dup_way_en),
            "dup_addr": dict(dup_addr),
        }

    def _sample_last_write_visibility(self, visibility):
        if self._last_write is None:
            return
        last = self._last_write
        self._sample_write_observation(
            wmask=last["wmask"],
            dup_valid=last["dup_valid"],
            dup_way_en=last["dup_way_en"],
            dup_addr=last["dup_addr"],
            visibility=visibility,
            visibility_observed=True,
        )

    def _sample_line_observation(self, *, way, rmask, ctrl_mode, resp, addr):
        group = self._group("bda.line")
        if group is not None and ctrl_mode is not None:
            sample_line(group, way=way, rmask=rmask, ctrl_mode=ctrl_mode)
        ecc = self._group("bda.ecc")
        if ecc is not None and ctrl_mode in (0, 2):
            set_index = self._model_set(addr)
            for bank in range(32):
                if not ((rmask >> bank) & 1):
                    continue
                if (bank, way, set_index) in self.memory:
                    sample_ecc_roundtrip(
                        ecc,
                        path=1,
                        value=resp[bank],
                        bank=bank,
                        way=way,
                    )

    @staticmethod
    def _require_int(name, value, width=None, minimum=None, maximum=None):
        if type(value) is not int:
            raise TypeError(f"{name} must be int, got {type(value).__name__}")
        if width is not None and not 0 <= value < (1 << width):
            raise ValueError(f"{name} must fit in {width} bits, got {value:#x}")
        if minimum is not None and value < minimum:
            raise ValueError(f"{name} must be >= {minimum}, got {value}")
        if maximum is not None and value > maximum:
            raise ValueError(f"{name} must be <= {maximum}, got {value}")
        return value

    @staticmethod
    def _require_bank_map(name, mapping):
        if not isinstance(mapping, dict):
            raise TypeError(f"{name} must be a dict keyed by bank 0..31")
        keys = set(mapping)
        expected = set(range(32))
        unknown = sorted(keys - expected)
        missing = sorted(expected - keys)
        if unknown:
            raise ValueError(f"{name} has unknown bank keys {unknown}")
        if missing:
            raise ValueError(f"{name} is missing bank keys {missing}")
        return mapping

    @staticmethod
    def _write_idle(payload):
        idle = dict(payload)
        idle["valid"] = 0
        for bank in range(32):
            idle[f"dup_{bank}_valid"] = 0
        return idle

    def _read_payload(
        self, *, valid, addr, addr_dup, way_en, bank_mask, lq_idx_flag, lq_idx_value
    ):
        return {
            "valid": valid,
            "way_en": way_en,
            "addr": addr,
            "addr_dup": addr_dup,
            "bank_mask": bank_mask,
            "lq_idx_flag": lq_idx_flag,
            "lq_idx_value": lq_idx_value,
        }

    def _line_payload(
        self, *, valid, addr, rmask, way, can_go, stall, can_resp
    ):
        return {
            "valid": valid,
            "addr": addr,
            "rmask": rmask,
            "way": way,
            "can_go": can_go,
            "stall": stall,
            "can_resp": can_resp,
        }

    def _drive_functional_idle(self):
        read_idle = self._read_payload(
            valid=0,
            addr=0,
            addr_dup=0,
            way_en=0,
            bank_mask=0,
            lq_idx_flag=0,
            lq_idx_value=0,
        )
        for port in range(3):
            self.read_inputs[port].drive(read_idle)
        self.readline_inputs.drive(
            self._line_payload(
                valid=0,
                addr=0,
                rmask=0,
                way=0,
                can_go=0,
                stall=0,
                can_resp=0,
            )
        )
        write_idle = {"valid": 0, "wmask": 0}
        for bank in range(32):
            write_idle[f"data_{bank}"] = 0
            write_idle[f"dup_{bank}_valid"] = 0
            write_idle[f"dup_{bank}_way_en"] = 0
            write_idle[f"dup_{bank}_addr"] = 0
        self.write_inputs.drive(write_idle)
        self.dft_inputs.drive({key: 0 for key in _dft_input_map()})

    def _mbist_payload(
        self,
        *,
        array,
        all_value,
        req,
        writeen,
        readen,
        be,
        addr,
        addr_rd,
        indata,
    ):
        return {
            "array": array,
            "all": all_value,
            "req": req,
            "writeen": writeen,
            "be": be,
            "addr": addr,
            "indata": indata,
            "readen": readen,
            "addr_rd": addr_rd,
        }

    def _model_set(self, addr):
        hi = 0
        for bit in range(12, 48, 2):
            hi ^= (addr >> bit) & 0x3
        low = (addr >> 6) & 0x3F
        return ((hi & 0x3) << 6) | low

    def _model_write(self, wmask, data, dup_valid, dup_way_en, dup_addr):
        for bank in range(32):
            if ((wmask >> bank) & 1) and dup_valid.get(bank, 0):
                way = _one_hot_index(dup_way_en.get(bank, 0))
                set_index = self._model_set(dup_addr.get(bank, 0))
                self.memory[(bank, way, set_index)] = data.get(bank, 0) & 0xFFFF

    def expected_read(self, *, addr, addr_dup, way_en, bank_mask):
        way = _one_hot_index(way_en)
        bank = (addr >> 1) & 0x1F
        base = bank & ~7
        values = []
        for slot in range(8):
            bank_index = base + slot
            if not ((bank_mask >> bank_index) & 1):
                values.append(None)
                continue
            source_addr = addr_dup if bank_index < 16 else addr
            values.append(
                self.memory.get((bank_index, way, self._model_set(source_addr)))
            )
        return values

    async def reset(self, cycles=2):
        async with Execution(self.backend):
            await FallingEdge(self.dut.clock)
            self.control.drive({"reset": 1})
            await RisingEdge(self.dut.clock)
            await FallingEdge(self.dut.clock)
            self.control.drive({"reset": 0})
            await RisingEdge(self.dut.clock)
            for _ in range(max(0, cycles - 1)):
                await RisingEdge(self.dut.clock)

    async def write(
        self,
        *,
        wmask,
        data,
        dup_valid,
        dup_way_en,
        dup_addr,
        update_model=True,
    ):
        self._require_int("wmask", wmask, width=32)
        for name, mapping in (
            ("data", data),
            ("dup_valid", dup_valid),
            ("dup_way_en", dup_way_en),
            ("dup_addr", dup_addr),
        ):
            self._require_bank_map(name, mapping)
        for bank in range(32):
            self._require_int(f"data[{bank}]", data[bank], width=16)
            self._require_int(f"dup_valid[{bank}]", dup_valid[bank], width=1)
            way_en = self._require_int(f"dup_way_en[{bank}]", dup_way_en[bank], width=4)
            if dup_valid[bank]:
                _one_hot_index(way_en)
            self._require_int(f"dup_addr[{bank}]", dup_addr[bank], width=48)
        payload = _write_payload(wmask, data, dup_valid, dup_way_en, dup_addr)
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.write_inputs.drive(payload)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                self.write_inputs.drive(self._write_idle(payload))
                await RisingEdge(self.dut.clock)
            if update_model:
                self._model_write(wmask, data, dup_valid, dup_way_en, dup_addr)
        finally:
            self._outstanding -= 1
        self._remember_write(
            wmask=wmask,
            data=data,
            dup_valid=dup_valid,
            dup_way_en=dup_way_en,
            dup_addr=dup_addr,
        )
        self._sample_write_observation(
            wmask=wmask,
            dup_valid=dup_valid,
            dup_way_en=dup_way_en,
            dup_addr=dup_addr,
            visibility=0,
            visibility_observed=False,
        )
        return {
            "offered": True,
            "accepted": True,
            "committed": True,
            "model_updated": bool(update_model),
        }

    async def read(
        self,
        *,
        port=0,
        addr,
        addr_dup=None,
        way=0,
        bank_mask=0xFFFFFFFF,
        lq_idx_flag=0,
        lq_idx_value=0,
        response_cycles=1,
        matrix_id=None,
        write_visibility=None,
    ):
        self._require_int("port", port, minimum=0, maximum=2)
        self._require_int("addr", addr, width=48)
        if addr_dup is None:
            addr_dup = addr
        self._require_int("addr_dup", addr_dup, width=48)
        self._require_int("way", way, minimum=0, maximum=3)
        self._require_int("bank_mask", bank_mask, width=32)
        self._require_int("lq_idx_flag", lq_idx_flag, width=1)
        self._require_int("lq_idx_value", lq_idx_value, width=7)
        self._require_int("response_cycles", response_cycles, minimum=1)
        if matrix_id is not None and not isinstance(matrix_id, str):
            raise TypeError("matrix_id must be str or None")
        visibility_index = None
        if write_visibility is not None:
            if isinstance(write_visibility, str):
                visibility_map = {"old": 0, "new": 1, "same_cycle": 2}
                if write_visibility not in visibility_map:
                    raise ValueError(
                        f"invalid write_visibility {write_visibility!r}"
                    )
                visibility_index = visibility_map[write_visibility]
            else:
                visibility_index = self._require_int(
                    "write_visibility", write_visibility, minimum=0, maximum=2
                )
        way_en = 1 << way
        active = self._read_payload(
            valid=1,
            addr=addr,
            addr_dup=addr_dup,
            way_en=way_en,
            bank_mask=bank_mask,
            lq_idx_flag=lq_idx_flag,
            lq_idx_value=lq_idx_value,
        )
        idle = dict(active)
        idle["valid"] = 0
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.read_inputs[port].drive(active)
                await RisingEdge(self.dut.clock)
                accept_snap = self.read_outputs[port].sample()
                if accept_snap["ready"].as_int() != 1:
                    await FallingEdge(self.dut.clock)
                    self.read_inputs[port].drive(idle)
                    raise RuntimeError(
                        f"read port {port} was not accepted (ready=0)"
                    )
                await FallingEdge(self.dut.clock)
                self.read_inputs[port].drive(idle)
                for _ in range(response_cycles):
                    await RisingEdge(self.dut.clock)
                snap = self.read_outputs[port].sample()
                await FallingEdge(self.dut.clock)
                snap_flags = self.read_outputs[port].sample()
        finally:
            self._outstanding -= 1
        actual = tuple(snap[f"resp_{slot}"].as_int() for slot in range(8))
        expected = self.expected_read(
            addr=addr, addr_dup=addr_dup, way_en=way_en, bank_mask=bank_mask
        )
        known = tuple(
            actual[slot] if expected[slot] is not None else None
            for slot in range(8)
        )
        self._sample_read_observation(
            port=port,
            addr=addr,
            addr_dup=addr_dup,
            way=way,
            bank_mask=bank_mask,
            actual=actual,
            expected=expected,
        )
        if visibility_index is not None:
            self._sample_last_write_visibility(visibility_index)
        if self._read_conflict_pending and accept_snap["ready"].as_int() == 1:
            self._sample_conflict(
                kind=4, wr_rd_condition=4, read_port=port
            )
            self._read_conflict_pending = False
        if self.check is not None and matrix_id is not None:
            self.check(
                matrix_id,
                expected=tuple(
                    expected[slot] for slot in range(8) if expected[slot] is not None
                ),
                actual=tuple(
                    actual[slot] for slot in range(8) if expected[slot] is not None
                ),
            )
        return {
            "offered": True,
            "accepted": True,
            "response_cycles": response_cycles,
            "actual": actual,
            "expected": expected,
            "known_actual": known,
            "ready": snap["ready"].as_int(),
            "accept_ready": accept_snap["ready"].as_int(),
            "correctable": snap["correctable"].as_int(),
            "uncorrectable": snap["uncorrectable"].as_int(),
            "bank_conflict_slow": snap_flags["bank_conflict_slow"].as_int(),
            "rr_bank_conflict_slow": snap_flags[
                "rr_bank_conflict_slow"
            ].as_int(),
        }

    async def readline(
        self,
        *,
        addr,
        way=0,
        rmask=0xFFFFFFFF,
        can_go=1,
        stall=0,
        can_resp=1,
        response_cycles=1,
    ):
        self._require_int("addr", addr, width=48)
        self._require_int("way", way, minimum=0, maximum=3)
        self._require_int("rmask", rmask, width=32)
        self._require_int("can_go", can_go, width=1)
        self._require_int("stall", stall, width=1)
        self._require_int("can_resp", can_resp, width=1)
        self._require_int("response_cycles", response_cycles, minimum=1)
        self._last_line = {
            "addr": addr,
            "way": way,
            "rmask": rmask,
            "can_go": can_go,
            "stall": stall,
            "can_resp": can_resp,
        }
        fire = self._line_payload(
            valid=1,
            addr=addr,
            rmask=rmask,
            way=way,
            can_go=0,
            stall=0,
            can_resp=0,
        )
        response = self._line_payload(
            valid=0,
            addr=addr,
            rmask=rmask,
            way=way,
            can_go=can_go,
            stall=stall,
            can_resp=can_resp,
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.readline_inputs.drive(fire)
                await RisingEdge(self.dut.clock)
                accept_snap = self.readline_outputs.sample()
                accept_ready = accept_snap["ready"].as_int()
                if accept_ready != 1:
                    await FallingEdge(self.dut.clock)
                    self.readline_inputs.drive(response)
                    raise RuntimeError("readline was not accepted (ready=0)")
                await FallingEdge(self.dut.clock)
                self.readline_inputs.drive(response)
                for _ in range(response_cycles + 1):
                    await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                snap = self.readline_outputs.sample()
        finally:
            self._outstanding -= 1
        result = self._line_result(snap, response_cycles=response_cycles)
        result["accept_ready"] = accept_ready
        ctrl_mode = None
        if can_go == 1 and can_resp == 1:
            ctrl_mode = 2 if self._line_held else 0
            self._line_held = False
        elif can_go == 0 and stall == 1:
            ctrl_mode = 1
            self._line_held = True
        self._sample_line_observation(
            way=way,
            rmask=rmask,
            ctrl_mode=ctrl_mode,
            resp=result["resp"],
            addr=addr,
        )
        self._sample_conflict(kind=3, rl_wr_condition=2, read_port=0)
        return result

    def _line_result(self, snap, *, response_cycles=None, offered=True, accepted=True):
        result = {
            "offered": offered,
            "accepted": accepted,
            "ready": snap["ready"].as_int(),
            "resp": tuple(snap[f"resp_{bank}"].as_int() for bank in range(32)),
            "ecc_error_mask": tuple(
                snap[f"ecc_{bank}_error_mask"].as_int() for bank in range(32)
            ),
            "ecc_correctable": tuple(
                snap[f"ecc_{bank}_correctable"].as_int() for bank in range(32)
            ),
            "ecc_uncorrectable": tuple(
                snap[f"ecc_{bank}_uncorrectable"].as_int() for bank in range(32)
            ),
        }
        if response_cycles is not None:
            result["response_cycles"] = response_cycles
        return result

    async def readline_controls(
        self,
        *,
        can_go,
        stall,
        can_resp,
        cycles=1,
        addr=None,
        way=None,
        rmask=None,
    ):
        self._require_int("can_go", can_go, width=1)
        self._require_int("stall", stall, width=1)
        self._require_int("can_resp", can_resp, width=1)
        self._require_int("cycles", cycles, minimum=1)
        line = dict(self._last_line)
        if addr is not None:
            line["addr"] = self._require_int("addr", addr, width=48)
        if way is not None:
            line["way"] = self._require_int("way", way, minimum=0, maximum=3)
        if rmask is not None:
            line["rmask"] = self._require_int("rmask", rmask, width=32)
        payload = self._line_payload(
            valid=0,
            addr=line["addr"],
            rmask=line["rmask"],
            way=line["way"],
            can_go=can_go,
            stall=stall,
            can_resp=can_resp,
        )
        self._last_line.update(
            {"can_go": can_go, "stall": stall, "can_resp": can_resp}
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.readline_inputs.drive(payload)
                for _ in range(cycles):
                    await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                snap = self.readline_outputs.sample()
        finally:
            self._outstanding -= 1
        result = self._line_result(snap)
        ctrl_mode = None
        if can_go == 0 and stall == 1:
            ctrl_mode = 1
            self._line_held = True
        elif can_go == 1 and can_resp == 1:
            ctrl_mode = 2 if self._line_held else 0
            self._line_held = False
        if ctrl_mode is not None:
            line = self._last_line
            self._sample_line_observation(
                way=line["way"],
                rmask=line["rmask"],
                ctrl_mode=ctrl_mode,
                resp=result["resp"],
                addr=line["addr"],
            )
        return result

    async def read_ports(self, requests, *, response_cycles=1):
        if not isinstance(requests, (list, tuple)) or not 1 <= len(requests) <= 3:
            raise ValueError("read_ports requires 1..3 request dicts")
        self._require_int("response_cycles", response_cycles, minimum=1)
        allowed = {
            "port",
            "addr",
            "addr_dup",
            "way",
            "bank_mask",
            "lq_idx_flag",
            "lq_idx_value",
        }
        required = {"port", "addr", "way", "bank_mask"}
        validated = []
        seen_ports = set()
        for request in requests:
            if not isinstance(request, dict):
                raise TypeError("each read request must be a dict")
            unknown = sorted(set(request) - allowed)
            missing = sorted(required - set(request))
            if unknown:
                raise ValueError(f"read request has unknown keys {unknown}")
            if missing:
                raise ValueError(f"read request is missing keys {missing}")
            port = self._require_int("port", request["port"], minimum=0, maximum=2)
            if port in seen_ports:
                raise ValueError(f"duplicate read port {port}")
            seen_ports.add(port)
            addr = self._require_int("addr", request["addr"], width=48)
            addr_dup = request.get("addr_dup", addr)
            addr_dup = self._require_int("addr_dup", addr_dup, width=48)
            way = self._require_int("way", request["way"], minimum=0, maximum=3)
            bank_mask = self._require_int(
                "bank_mask", request["bank_mask"], width=32
            )
            lq_flag = self._require_int(
                "lq_idx_flag", request.get("lq_idx_flag", 0), width=1
            )
            lq_value = self._require_int(
                "lq_idx_value", request.get("lq_idx_value", 0), width=7
            )
            validated.append(
                (port, addr, addr_dup, way, bank_mask, lq_flag, lq_value)
            )
        active = {}
        for port, addr, addr_dup, way, bank_mask, lq_flag, lq_value in validated:
            active[port] = self._read_payload(
                valid=1,
                addr=addr,
                addr_dup=addr_dup,
                way_en=1 << way,
                bank_mask=bank_mask,
                lq_idx_flag=lq_flag,
                lq_idx_value=lq_value,
            )
        idle = self._read_payload(
            valid=0,
            addr=0,
            addr_dup=0,
            way_en=0,
            bank_mask=0,
            lq_idx_flag=0,
            lq_idx_value=0,
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                for port in range(3):
                    self.read_inputs[port].drive(active.get(port, idle))
                await RisingEdge(self.dut.clock)
                snap_accept = tuple(
                    self.read_outputs[port].sample() for port in range(3)
                )
                await FallingEdge(self.dut.clock)
                for port in range(3):
                    self.read_inputs[port].drive(idle)
                for _ in range(response_cycles):
                    await RisingEdge(self.dut.clock)
                snap_response = tuple(
                    self.read_outputs[port].sample() for port in range(3)
                )
                await FallingEdge(self.dut.clock)
                snap_flags = tuple(
                    self.read_outputs[port].sample() for port in range(3)
                )
        finally:
            self._outstanding -= 1
        results = {}
        for port, addr, addr_dup, way, bank_mask, lq_flag, lq_value in validated:
            actual = tuple(
                snap_response[port][f"resp_{slot}"].as_int() for slot in range(8)
            )
            results[port] = {
                "offered": True,
                "ready": snap_accept[port]["ready"].as_int(),
                "accepted": bool(snap_accept[port]["ready"].as_int()),
                "actual": actual,
                "expected": self.expected_read(
                    addr=addr,
                    addr_dup=addr_dup,
                    way_en=1 << way,
                    bank_mask=bank_mask,
                ),
                "bank_conflict_slow": snap_flags[port][
                    "bank_conflict_slow"
                ].as_int(),
                "rr_bank_conflict_slow": snap_flags[port][
                    "rr_bank_conflict_slow"
                ].as_int(),
                "correctable": snap_response[port]["correctable"].as_int(),
                "uncorrectable": snap_response[port]["uncorrectable"].as_int(),
            }
        for port, addr, addr_dup, way, bank_mask, lq_flag, lq_value in validated:
            if results[port]["accepted"]:
                self._sample_read_observation(
                    port=port,
                    addr=addr,
                    addr_dup=addr_dup,
                    way=way,
                    bank_mask=bank_mask,
                    actual=results[port]["actual"],
                    expected=results[port]["expected"],
                )
        if len(validated) == 2:
            p0, a0, ad0, w0, m0, f0, v0 = validated[0]
            p1, a1, ad1, w1, m1, f1, v1 = validated[1]
            intersects = (m0 & m1) != 0
            same_set = self._model_set(a0) == self._model_set(a1)
            same_lq = (f0, v0) == (f1, v1)
            if not intersects:
                rr_cond = 1
            elif same_set:
                rr_cond = 2
            elif same_lq:
                rr_cond = 3
            else:
                rr_cond = 0
            self._sample_conflict(kind=0, rr_condition=rr_cond)
            if (
                intersects
                and not same_set
                and not same_lq
                and {p0, p1} <= {0, 1}
            ):
                lq0 = (f0 << 7) | v0
                lq1 = (f1 << 7) | v1
                winner_port = p0 if lq0 < lq1 else p1
                self._sample_conflict(
                    kind=1, rr_age_winner=winner_port, rr_age_role=0
                )
                self._sample_conflict(
                    kind=1, rr_age_winner=winner_port, rr_age_role=1
                )
        return results

    async def readline_with_read(
        self,
        *,
        line_addr,
        line_way,
        line_rmask,
        read_port,
        read_addr,
        read_way,
        read_bank_mask,
        read_addr_dup=None,
        read_lq_idx_flag=0,
        read_lq_idx_value=0,
        line_can_go=1,
        line_stall=0,
        line_can_resp=1,
        response_cycles=1,
    ):
        self._require_int("line_addr", line_addr, width=48)
        self._require_int("line_way", line_way, minimum=0, maximum=3)
        self._require_int("line_rmask", line_rmask, width=32)
        self._require_int("line_can_go", line_can_go, width=1)
        self._require_int("line_stall", line_stall, width=1)
        self._require_int("line_can_resp", line_can_resp, width=1)
        port = self._require_int("read_port", read_port, minimum=0, maximum=2)
        addr = self._require_int("read_addr", read_addr, width=48)
        if read_addr_dup is None:
            read_addr_dup = addr
        addr_dup = self._require_int("read_addr_dup", read_addr_dup, width=48)
        way = self._require_int("read_way", read_way, minimum=0, maximum=3)
        bank_mask = self._require_int("read_bank_mask", read_bank_mask, width=32)
        lq_flag = self._require_int("read_lq_idx_flag", read_lq_idx_flag, width=1)
        lq_value = self._require_int(
            "read_lq_idx_value", read_lq_idx_value, width=7
        )
        self._require_int("response_cycles", response_cycles, minimum=1)
        line_fire = self._line_payload(
            valid=1,
            addr=line_addr,
            rmask=line_rmask,
            way=line_way,
            can_go=0,
            stall=0,
            can_resp=0,
        )
        line_response = self._line_payload(
            valid=0,
            addr=line_addr,
            rmask=line_rmask,
            way=line_way,
            can_go=line_can_go,
            stall=line_stall,
            can_resp=line_can_resp,
        )
        read_active = self._read_payload(
            valid=1,
            addr=addr,
            addr_dup=addr_dup,
            way_en=1 << way,
            bank_mask=bank_mask,
            lq_idx_flag=lq_flag,
            lq_idx_value=lq_value,
        )
        read_idle = self._read_payload(
            valid=0,
            addr=0,
            addr_dup=0,
            way_en=0,
            bank_mask=0,
            lq_idx_flag=0,
            lq_idx_value=0,
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.readline_inputs.drive(line_fire)
                for p in range(3):
                    self.read_inputs[p].drive(
                        read_active if p == port else read_idle
                    )
                await RisingEdge(self.dut.clock)
                snap_line = self.readline_outputs.sample()
                snap_read = self.read_outputs[port].sample()
                await FallingEdge(self.dut.clock)
                self.readline_inputs.drive(line_response)
                for p in range(3):
                    self.read_inputs[p].drive(read_idle)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                snap_flags = self.read_outputs[port].sample()
                for _ in range(response_cycles):
                    await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                snap_line_next = self.readline_outputs.sample()
                snap_read_next = self.read_outputs[port].sample()
        finally:
            self._outstanding -= 1
        result = {
            "line_ready": snap_line["ready"].as_int(),
            "read_ready": snap_read["ready"].as_int(),
            "read_accepted": bool(snap_read["ready"].as_int()),
            "read_actual": tuple(
                snap_read_next[f"resp_{slot}"].as_int() for slot in range(8)
            ),
            "read_expected": self.expected_read(
                addr=addr,
                addr_dup=addr_dup,
                way_en=1 << way,
                bank_mask=bank_mask,
            ),
            "bank_conflict_slow": snap_flags["bank_conflict_slow"].as_int(),
            "rr_bank_conflict_slow": snap_flags[
                "rr_bank_conflict_slow"
            ].as_int(),
            "line_resp": tuple(
                snap_line_next[f"resp_{bank}"].as_int() for bank in range(32)
            ),
        }
        line_set = self._model_set(line_addr)
        read_base = ((addr >> 1) & 0x1F) & ~7
        read_source = addr_dup if read_base < 16 else addr
        read_set = self._model_set(read_source)
        if (line_rmask & bank_mask) == 0:
            rl_rd_cond = 1
        elif line_set == read_set:
            rl_rd_cond = 2
        else:
            rl_rd_cond = 0
        self._sample_conflict(
            kind=2, rl_rd_condition=rl_rd_cond, read_port=port
        )
        return result

    async def write_then_readline(
        self,
        *,
        wmask,
        data,
        dup_valid,
        dup_way_en,
        dup_addr,
        line_addr,
        line_way,
        line_rmask,
        line_can_go=1,
        line_stall=0,
        line_can_resp=1,
        update_model=True,
    ):
        self._require_int("wmask", wmask, width=32)
        for name, mapping in (
            ("data", data),
            ("dup_valid", dup_valid),
            ("dup_way_en", dup_way_en),
            ("dup_addr", dup_addr),
        ):
            self._require_bank_map(name, mapping)
        for bank in range(32):
            self._require_int(f"data[{bank}]", data[bank], width=16)
            self._require_int(f"dup_valid[{bank}]", dup_valid[bank], width=1)
            way_en = self._require_int(
                f"dup_way_en[{bank}]", dup_way_en[bank], width=4
            )
            if dup_valid[bank]:
                _one_hot_index(way_en)
            self._require_int(f"dup_addr[{bank}]", dup_addr[bank], width=48)
        self._require_int("line_addr", line_addr, width=48)
        self._require_int("line_way", line_way, minimum=0, maximum=3)
        self._require_int("line_rmask", line_rmask, width=32)
        self._require_int("line_can_go", line_can_go, width=1)
        self._require_int("line_stall", line_stall, width=1)
        self._require_int("line_can_resp", line_can_resp, width=1)
        write_active = _write_payload(
            wmask, data, dup_valid, dup_way_en, dup_addr
        )
        line_fire = self._line_payload(
            valid=1,
            addr=line_addr,
            rmask=line_rmask,
            way=line_way,
            can_go=0,
            stall=0,
            can_resp=0,
        )
        line_response = self._line_payload(
            valid=0,
            addr=line_addr,
            rmask=line_rmask,
            way=line_way,
            can_go=line_can_go,
            stall=line_stall,
            can_resp=line_can_resp,
        )
        line_no_valid = self._line_payload(
            valid=0,
            addr=line_addr,
            rmask=line_rmask,
            way=line_way,
            can_go=0,
            stall=0,
            can_resp=0,
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.write_inputs.drive(write_active)
                self.readline_inputs.drive(line_no_valid)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                self.write_inputs.drive(self._write_idle(write_active))
                previous_line = self.readline_outputs.sample()
                self.readline_inputs.drive(line_fire)
                await RisingEdge(self.dut.clock)
                line_ready = self.readline_outputs.sample()["ready"].as_int()
                await FallingEdge(self.dut.clock)
                self.readline_inputs.drive(line_response)
                for _ in range(2):
                    await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                snap_line = self.readline_outputs.sample()
            if update_model:
                self._model_write(wmask, data, dup_valid, dup_way_en, dup_addr)
        finally:
            self._outstanding -= 1
        self._remember_write(
            wmask=wmask,
            data=data,
            dup_valid=dup_valid,
            dup_way_en=dup_way_en,
            dup_addr=dup_addr,
        )
        self._sample_write_observation(
            wmask=wmask,
            dup_valid=dup_valid,
            dup_way_en=dup_way_en,
            dup_addr=dup_addr,
            visibility=0,
            visibility_observed=False,
        )
        self._sample_conflict(
            kind=3,
            rl_wr_condition=0 if (wmask & line_rmask) else 1,
            read_port=0,
        )
        return {
            "write_accepted": True,
            "line_ready": line_ready,
            "line_accepted": bool(line_ready),
            "line_resp_before": tuple(
                previous_line[f"resp_{bank}"].as_int() for bank in range(32)
            ),
            "line_resp": tuple(
                snap_line[f"resp_{bank}"].as_int() for bank in range(32)
            ),
        }

    async def write_read_same_cycle(
        self,
        *,
        wmask,
        data,
        dup_valid,
        dup_way_en,
        dup_addr,
        read_port,
        read_addr,
        read_way,
        read_bank_mask,
        read_addr_dup=None,
        read_lq_idx_flag=0,
        read_lq_idx_value=0,
        response_cycles=1,
        update_model=True,
    ):
        self._require_int("wmask", wmask, width=32)
        for name, mapping in (
            ("data", data),
            ("dup_valid", dup_valid),
            ("dup_way_en", dup_way_en),
            ("dup_addr", dup_addr),
        ):
            self._require_bank_map(name, mapping)
        for bank in range(32):
            self._require_int(f"data[{bank}]", data[bank], width=16)
            self._require_int(f"dup_valid[{bank}]", dup_valid[bank], width=1)
            way_en = self._require_int(
                f"dup_way_en[{bank}]", dup_way_en[bank], width=4
            )
            if dup_valid[bank]:
                _one_hot_index(way_en)
            self._require_int(f"dup_addr[{bank}]", dup_addr[bank], width=48)
        port = self._require_int("read_port", read_port, minimum=0, maximum=2)
        addr = self._require_int("read_addr", read_addr, width=48)
        if read_addr_dup is None:
            read_addr_dup = addr
        addr_dup = self._require_int("read_addr_dup", read_addr_dup, width=48)
        way = self._require_int("read_way", read_way, minimum=0, maximum=3)
        bank_mask = self._require_int(
            "read_bank_mask", read_bank_mask, width=32
        )
        lq_flag = self._require_int(
            "read_lq_idx_flag", read_lq_idx_flag, width=1
        )
        lq_value = self._require_int(
            "read_lq_idx_value", read_lq_idx_value, width=7
        )
        self._require_int("response_cycles", response_cycles, minimum=1)
        write_active = _write_payload(
            wmask, data, dup_valid, dup_way_en, dup_addr
        )
        read_active = self._read_payload(
            valid=1,
            addr=addr,
            addr_dup=addr_dup,
            way_en=1 << way,
            bank_mask=bank_mask,
            lq_idx_flag=lq_flag,
            lq_idx_value=lq_value,
        )
        read_idle = self._read_payload(
            valid=0,
            addr=0,
            addr_dup=0,
            way_en=0,
            bank_mask=0,
            lq_idx_flag=0,
            lq_idx_value=0,
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.write_inputs.drive(write_active)
                self.read_inputs[port].drive(read_active)
                await RisingEdge(self.dut.clock)
                ready_snap = self.read_outputs[port].sample()
                ready = ready_snap["ready"].as_int()
                actual_at_ready = tuple(
                    ready_snap[f"resp_{slot}"].as_int() for slot in range(8)
                )
                await FallingEdge(self.dut.clock)
                self.write_inputs.drive(self._write_idle(write_active))
                self.read_inputs[port].drive(read_idle)
                for _ in range(response_cycles):
                    await RisingEdge(self.dut.clock)
                snap = self.read_outputs[port].sample()
            if update_model:
                self._model_write(wmask, data, dup_valid, dup_way_en, dup_addr)
        finally:
            self._outstanding -= 1
        self._remember_write(
            wmask=wmask,
            data=data,
            dup_valid=dup_valid,
            dup_way_en=dup_way_en,
            dup_addr=dup_addr,
        )
        self._sample_write_observation(
            wmask=wmask,
            dup_valid=dup_valid,
            dup_way_en=dup_way_en,
            dup_addr=dup_addr,
            visibility=0,
            visibility_observed=True,
        )
        return {
            "write_accepted": True,
            "read_ready": ready,
            "read_accepted": bool(ready),
            "actual_at_ready": actual_at_ready,
            "actual": tuple(
                snap[f"resp_{slot}"].as_int() for slot in range(8)
            ),
        }

    async def write_then_read(
        self,
        *,
        wmask,
        data,
        dup_valid,
        dup_way_en,
        dup_addr,
        read_port,
        read_addr,
        read_way,
        read_bank_mask,
        read_addr_dup=None,
        read_lq_idx_flag=0,
        read_lq_idx_value=0,
        response_cycles=1,
        update_model=True,
    ):
        self._require_int("wmask", wmask, width=32)
        for name, mapping in (
            ("data", data),
            ("dup_valid", dup_valid),
            ("dup_way_en", dup_way_en),
            ("dup_addr", dup_addr),
        ):
            self._require_bank_map(name, mapping)
        for bank in range(32):
            self._require_int(f"data[{bank}]", data[bank], width=16)
            self._require_int(f"dup_valid[{bank}]", dup_valid[bank], width=1)
            way_en = self._require_int(
                f"dup_way_en[{bank}]", dup_way_en[bank], width=4
            )
            if dup_valid[bank]:
                _one_hot_index(way_en)
            self._require_int(f"dup_addr[{bank}]", dup_addr[bank], width=48)
        port = self._require_int("read_port", read_port, minimum=0, maximum=2)
        addr = self._require_int("read_addr", read_addr, width=48)
        if read_addr_dup is None:
            read_addr_dup = addr
        addr_dup = self._require_int("read_addr_dup", read_addr_dup, width=48)
        way = self._require_int("read_way", read_way, minimum=0, maximum=3)
        bank_mask = self._require_int(
            "read_bank_mask", read_bank_mask, width=32
        )
        lq_flag = self._require_int(
            "read_lq_idx_flag", read_lq_idx_flag, width=1
        )
        lq_value = self._require_int(
            "read_lq_idx_value", read_lq_idx_value, width=7
        )
        self._require_int("response_cycles", response_cycles, minimum=1)
        write_active = _write_payload(
            wmask, data, dup_valid, dup_way_en, dup_addr
        )
        read_active = self._read_payload(
            valid=1,
            addr=addr,
            addr_dup=addr_dup,
            way_en=1 << way,
            bank_mask=bank_mask,
            lq_idx_flag=lq_flag,
            lq_idx_value=lq_value,
        )
        read_idle = self._read_payload(
            valid=0,
            addr=0,
            addr_dup=0,
            way_en=0,
            bank_mask=0,
            lq_idx_flag=0,
            lq_idx_value=0,
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.write_inputs.drive(write_active)
                self.read_inputs[port].drive(read_idle)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                self.write_inputs.drive(self._write_idle(write_active))
                self.read_inputs[port].drive(read_active)
                await RisingEdge(self.dut.clock)
                ready_snap = self.read_outputs[port].sample()
                ready = ready_snap["ready"].as_int()
                actual_at_ready = tuple(
                    ready_snap[f"resp_{slot}"].as_int() for slot in range(8)
                )
                await FallingEdge(self.dut.clock)
                self.read_inputs[port].drive(read_idle)
                for _ in range(response_cycles):
                    await RisingEdge(self.dut.clock)
                snap = self.read_outputs[port].sample()
            if update_model:
                self._model_write(wmask, data, dup_valid, dup_way_en, dup_addr)
        finally:
            self._outstanding -= 1
        wr_rd_cond = (
            0
            if wmask != 0 and (wmask & bank_mask) != 0
            else (2 if wmask == 0 else 1)
        )
        self._sample_conflict(
            kind=4, wr_rd_condition=wr_rd_cond, read_port=port
        )
        if wr_rd_cond == 0:
            self._sample_conflict(
                kind=4, wr_rd_condition=3, read_port=port
            )
            self._read_conflict_pending = True
        self._remember_write(
            wmask=wmask,
            data=data,
            dup_valid=dup_valid,
            dup_way_en=dup_way_en,
            dup_addr=dup_addr,
        )
        self._sample_write_observation(
            wmask=wmask,
            dup_valid=dup_valid,
            dup_way_en=dup_way_en,
            dup_addr=dup_addr,
            visibility=2 if wr_rd_cond == 0 else 0,
            visibility_observed=wr_rd_cond == 0,
        )
        return {
            "write_accepted": True,
            "read_ready": ready,
            "read_accepted": bool(ready),
            "actual_at_ready": actual_at_ready,
            "actual": tuple(
                snap[f"resp_{slot}"].as_int() for slot in range(8)
            ),
        }

    async def dft_characterization_control(self, field, enabled):
        """Exercise one candidate DFT control under the behavioral SRAM model."""
        allowed = {"ram_bypass", "ram_bp_clken", "ram_aux_clk",
                   "ram_aux_ckbp", "ram_mcp_hold", "cgen"}
        if field not in allowed:
            raise ValueError(f"Unsupported DFT characterization control {field}")
        self._require_int("enabled", enabled, width=1)
        payload = {key: 0 for key in _dft_input_map()}
        for bank in range(32):
            payload[f"bank_{bank}_{field}"] = enabled
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.dft_inputs.drive(payload)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
        finally:
            self._outstanding -= 1

    async def dft_hold_all(self, enabled):
        """Drive only the SRAM hold control for inferred DFT characterization."""
        self._require_int("enabled", enabled, width=1)
        payload = {key: 0 for key in _dft_input_map()}
        for bank in range(32):
            payload[f"bank_{bank}_ram_hold"] = enabled
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self.dft_inputs.drive(payload)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
        finally:
            self._outstanding -= 1

    async def mbist_write(self, *, array, addr, data, be=(1 << 88) - 1):
        """Inferred MBIST single-array write characterization.

        Expected timing and mask mapping are justified from the actual SRAM RTL:
        SRAMTemplate uses bore_addr_rd[7:0] on the ack cycle, RW0_wmask maps
        one-to-one onto the 88-bit word, and array_256x88 commits on that edge.
        """
        self._require_int("array", array, minimum=0, maximum=31)
        self._require_int("addr", addr, width=9)
        self._require_int("data", data, width=88)
        self._require_int("be", be, width=88)
        active = self._mbist_payload(
            array=array,
            all_value=0,
            req=1,
            writeen=1,
            readen=0,
            be=be,
            addr=addr,
            addr_rd=addr,
            indata=data,
        )
        idle = self._mbist_payload(
            array=0,
            all_value=0,
            req=0,
            writeen=0,
            readen=0,
            be=0,
            addr=0,
            addr_rd=0,
            indata=0,
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self._drive_functional_idle()
                self.mbist_inputs.drive(active)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                self.mbist_inputs.drive(idle)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                ack_capture = self.mbist_outputs.sample()["ack"].as_int()
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                ack_release = self.mbist_outputs.sample()["ack"].as_int()
        finally:
            self._outstanding -= 1
        return {
            "array": array,
            "addr": addr,
            "ack_capture": ack_capture,
            "ack_release": ack_release,
        }

    async def mbist_read(self, *, array, addr):
        """Inferred MBIST single-array read characterization.

        The public drive is applied after the first rising edge; request capture
        is the second rising edge, the SRAM gated read address is captured on
        the next rising edge, and the public outdata pipeline captures on the
        following edge. Holding the request for one additional cycle keeps ack
        asserted through that final capture edge.
        """
        self._require_int("array", array, minimum=0, maximum=31)
        self._require_int("addr", addr, width=9)
        active = self._mbist_payload(
            array=array,
            all_value=0,
            req=1,
            writeen=0,
            readen=1,
            be=0,
            addr=addr,
            addr_rd=addr,
            indata=0,
        )
        idle = self._mbist_payload(
            array=0,
            all_value=0,
            req=0,
            writeen=0,
            readen=0,
            be=0,
            addr=0,
            addr_rd=0,
            indata=0,
        )
        self._outstanding += 1
        try:
            async with Execution(self.backend):
                await FallingEdge(self.dut.clock)
                self._drive_functional_idle()
                self.mbist_inputs.drive(active)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                ack_capture = self.mbist_outputs.sample()["ack"].as_int()
                self.mbist_inputs.drive(idle)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                snap = self.mbist_outputs.sample()
                ack_release = snap["ack"].as_int()
                ack_final = snap["ack"].as_int()
                outdata = snap["outdata"].as_int()
        finally:
            self._outstanding -= 1
        return {
            "array": array,
            "addr": addr,
            "ack_capture": ack_capture,
            "ack_release": ack_release,
            "ack_final": ack_final,
            "outdata": outdata,
        }

    async def finish(self, *, timeout_cycles=0, observe_cycles=0):
        self._require_int("timeout_cycles", timeout_cycles, minimum=0)
        self._require_int("observe_cycles", observe_cycles, minimum=0)
        if self._outstanding:
            raise RuntimeError(
                f"cannot finish with {self._outstanding} outstanding transaction(s)"
            )
        if observe_cycles:
            async with Execution(self.backend):
                for _ in range(observe_cycles):
                    await RisingEdge(self.dut.clock)
        return {
            "outstanding": 0,
            "observed_cycles": observe_cycles,
            "timed_out": False,
        }
