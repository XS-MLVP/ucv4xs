"""Transaction environment for FltRegionModule (real native DUT).

Public transaction API:
- write_fp_reg / write_vec_reg: write a known value into FpRegFile.
- offer / offer_many / send: validated dispatch transaction, accepted at a
  real rising edge when canAccept is high; acceptance and completion tracked
  separately.
- wait_identity / finish: bounded completion by robIdx identity, no
  polling for expected data and no implicit reset/replay during finish.
- flush/loadcancel/int/vec helpers: legal control stimuli with range checks.
"""

from toffee import ClockCycles, Execution, FallingEdge, RisingEdge, XCommClockBackend

from suites.backend.fp_region.testbenches.region.coverage import CoverageSampler, build_coverage
from suites.backend.fp_region.testbenches.region.env import bundle as port_bundle
from suites.backend.fp_region.testbenches.region.transactions import Uop, Writeback


class FltRegionEnv:
    """Drive legal dispatch/cross-domain transactions and observe writebacks."""

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.check = ut_check
        self.dispatch = {
            (g, s): port_bundle.bind_dispatch(dut, g, s)
            for g in range(4)
            for s in range(2)
        }
        self.flush = port_bundle.bind_flush(dut)
        self.int_preload = port_bundle.bind_int_preload(dut)
        self.vec = port_bundle.bind_vec(dut)
        self.loadcancel = port_bundle.bind_loadcancel(dut)
        self.outputs = port_bundle.bind_outputs(dut)
        self.coverage_groups = build_coverage()
        self.coverage = CoverageSampler(self.coverage_groups)
        self.backend = None
        self._exec = None
        self._phase = "rising"
        self.cycle = 0
        self.events = []
        self.snapshots = []
        self._reset_tracking()

    def _reset_tracking(self):
        self.obligations = {}
        self.known_rob = set()
        self.unexpected_events = []

    async def start(self):
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self._exec = Execution(self.backend)
        await self._exec.__aenter__()
        await self.reset()

    async def close(self):
        try:
            if self._exec is not None:
                await self._exec.__aexit__(None, None, None)
        finally:
            if self.backend is not None:
                self.backend.close()

    def _idle_payloads(self):
        zero_dispatch = {name: 0 for name in port_bundle.DISPATCH_FIELDS}
        zero_preload = {name: 0 for name in port_bundle.INT_PRELOAD_FIELDS}
        zero_vec = {name: 0 for name in port_bundle.VEC_FIELDS}
        zero_flush = {name: 0 for name in port_bundle.FLUSH_FIELDS}
        zero_ld = {name: 0 for name in port_bundle.LOADCANCEL_FIELDS}
        return zero_dispatch, zero_preload, zero_vec, zero_flush, zero_ld

    async def reset(self):
        """Synchronously reset the DUT and clear all driven inputs."""
        zd, zp, zv, zf, zl = self._idle_payloads()
        await self._to_falling()
        self.dut.reset.Set(1)
        for b in self.dispatch.values():
            b.drive(zd)
        self.int_preload.drive(zp)
        self.vec.drive(zv)
        self.flush.drive(zf)
        self.loadcancel.drive(zl)
        self.dut.in_fromCSR_frm.Set(0)
        self.dut.in_fromIntRegion_wakeupFromI2F_wen.Set(0)
        self.dut.in_fromIntRegion_busyTableI2F.Set(0)
        await self.cycles(4)
        await self._to_falling()
        self.dut.reset.Set(0)
        await self.cycles(2)
        self.cycle = 0
        self.events = []
        self.snapshots = []
        self._reset_tracking()

    async def _to_falling(self):
        """Move to a falling half-step without skipping a rising edge."""
        if self._phase != "falling":
            await FallingEdge(self.dut.clock)
            self._phase = "falling"

    async def _to_rising(self):
        """Advance exactly one rising edge, count it and capture outputs."""
        await RisingEdge(self.dut.clock)
        self._phase = "rising"
        self.cycle += 1
        self._capture()

    async def cycles(self, n: int):
        """Advance n rising edges and sample outputs after each edge."""
        for _ in range(n):
            await self._to_rising()

    def _capture(self):
        snap = self.outputs.sample()
        values = {name: snap[name].as_int() for name in port_bundle.OUTPUT_PINS}
        self.snapshots.append((self.cycle, values))
        for pipe in range(4):
            if values[f"out_fpWbNext_{pipe}_0_wen"]:
                ev = Writeback(
                    cycle=self.cycle,
                    pipe=pipe,
                    kind="fpWbNext",
                    pdest=values[f"out_fpWbNext_{pipe}_0_pdest"],
                    data=values[f"out_fpWbNext_{pipe}_0_data"],
                    fflags=values[f"out_toRob_writeback_{pipe}_0_bits_fflags"],
                    rob_value=values[f"out_toRob_writeback_{pipe}_0_bits_robIdx_value"],
                    rob_flag=values[f"out_toRob_writeback_{pipe}_0_bits_robIdx_flag"],
                    rob_is_former=values[f"out_toRob_writeback_{pipe}_0_bits_robIdx_isFormer"],
                )
                self._record_event(ev)
        if values["out_gpWbNext_0_0_wen"]:
            ev = Writeback(
                cycle=self.cycle,
                pipe=0,
                kind="gpWbNext",
                pdest=values["out_gpWbNext_0_0_pdest"],
                data=values["out_gpWbNext_0_0_data"],
                fflags=values["out_toRob_writeback_0_0_bits_fflags"],
                rob_value=values["out_toRob_writeback_0_0_bits_robIdx_value"],
                rob_flag=values["out_toRob_writeback_0_0_bits_robIdx_flag"],
                rob_is_former=values["out_toRob_writeback_0_0_bits_robIdx_isFormer"],
            )
            self._record_event(ev)
        return values

    def _record_event(self, ev):
        self.events.append(ev)
        key = (ev.rob_flag, ev.rob_value)
        if key not in self.known_rob:
            self.unexpected_events.append(ev)
            return
        if key not in self.obligations:
            self.unexpected_events.append(ev)
            return
        rec = self.obligations[key]
        if ev.cycle < rec["accepted_cycle"] - 1:
            self.unexpected_events.append(ev)
            return
        rec["completed"] += 1
        if rec["completed"] == 1:
            rec["first_event"] = ev

    def snapshot_at(self, cycle: int):
        for snap_cycle, values in reversed(self.snapshots):
            if snap_cycle == cycle:
                return values
        return None

    def latest_snapshot(self):
        return self.snapshots[-1][1] if self.snapshots else None

    def _snap(self, name):
        return self.outputs.sample()[name].as_int()

    def can_accept(self, group: int, sub: int = 0) -> int:
        if not 0 <= group <= 3 or not 0 <= sub <= 1:
            raise ValueError("dispatch slot out of range")
        return self._snap(f"out_toDispatch_canAccept_{group}_{sub}")

    async def wait_can_accept(self, group: int, sub: int = 0, max_cycles: int = 80):
        for _ in range(max_cycles):
            if self.can_accept(group, sub):
                return True
            await self.cycles(1)
        return False

    def _register_obligation(self, uop: Uop, group: int, sub: int, accepted_cycle: int):
        key = (uop.rob_flag, uop.rob_value)
        if key in self.known_rob:
            raise ValueError(f"duplicate robIdx identity {key} reused within one transaction session")
        self.known_rob.add(key)
        self.obligations[key] = {
            "key": key,
            "kind": uop.result_kind,
            "pdest": uop.pdest,
            "group": group,
            "sub": sub,
            "accepted_cycle": accepted_cycle,
            "completed": 0,
            "first_event": None,
        }

    async def offer(self, uop: Uop, group: int = 0, sub: int = 0, *,
                    wait_accept: bool = True, timeout_cycles: int = 80) -> bool:
        """Offer one uop for one cycle; only drive valid when canAccept=1."""
        uop.validate()
        if not wait_accept:
            if not self.can_accept(group, sub):
                return False
        else:
            if not await self.wait_can_accept(group, sub, timeout_cycles):
                raise TimeoutError(f"IQ{group} slot {sub} canAccept stayed 0")
        b = self.dispatch[(group, sub)]
        payload = uop.to_payload()
        await self._to_falling()
        b.drive(payload)
        accepted_cycle = self.cycle + 1
        self._register_obligation(uop, group, sub, accepted_cycle)
        await self._to_rising()
        await self._to_falling()
        b.drive({name: 0 for name in port_bundle.DISPATCH_FIELDS})
        return True

    async def offer_many(self, entries, *, wait_accept: bool = True,
                         timeout_cycles: int = 80) -> bool:
        """Drive multiple dispatch slots in the same cycle when all accept."""
        checked = []
        seen_slots = set()
        for item in entries:
            uop, group, sub = item
            uop.validate()
            if (group, sub) in seen_slots:
                raise ValueError("duplicate dispatch slot in offer_many")
            seen_slots.add((group, sub))
            checked.append((uop, group, sub))
        if wait_accept:
            for _ in range(timeout_cycles):
                if all(self.can_accept(g, s) for _, g, s in checked):
                    break
                await self.cycles(1)
            else:
                raise TimeoutError("offer_many canAccept stayed 0")
        else:
            if not all(self.can_accept(g, s) for _, g, s in checked):
                return False
        await self._to_falling()
        for uop, group, sub in checked:
            self.dispatch[(group, sub)].drive(uop.to_payload())
        accepted_cycle = self.cycle + 1
        for uop, group, sub in checked:
            self._register_obligation(uop, group, sub, accepted_cycle)
        await self._to_rising()
        await self._to_falling()
        for _, group, sub in checked:
            self.dispatch[(group, sub)].drive({name: 0 for name in port_bundle.DISPATCH_FIELDS})
        return True

    async def dispatch_uop(self, group: int, sub: int, uop: Uop, *, wait_accept: bool = True):
        """Compatibility alias for offer; present one uop on one slot."""
        return await self.offer(uop, group, sub, wait_accept=wait_accept)

    async def wait_identity(self, rob_value: int, rob_flag: int = 0, *,
                            timeout_cycles: int = 80) -> Writeback:
        """Wait for the first writeback with this robIdx identity (no data match)."""
        key = (rob_flag, rob_value)
        if key not in self.obligations:
            raise KeyError(f"no accepted obligation for robIdx {key}")
        for _ in range(timeout_cycles):
            rec = self.obligations[key]
            if rec["completed"] >= 1:
                return rec["first_event"]
            await self.cycles(1)
        raise TimeoutError(f"no writeback for robIdx {key} within {timeout_cycles} cycles")

    async def send(self, uop: Uop, group: int = 0, sub: int = 0, *,
                   timeout_cycles: int = 80) -> Writeback:
        """Offer one uop and return its first identity-matched writeback snapshot."""
        await self.offer(uop, group, sub, wait_accept=True, timeout_cycles=timeout_cycles)
        return await self.wait_identity(uop.rob_value, uop.rob_flag, timeout_cycles=timeout_cycles)

    def expect_no_writeback(self, rob_values):
        """Record contract-authorized cancellations (flush/load cancel).

        The identities stay known so any late writeback is still reported as
        an unexpected event by finish().
        """
        for rob_value in rob_values:
            key = (0, rob_value)
            if key not in self.obligations:
                raise KeyError(f"no accepted obligation for robIdx {key}")
            if self.obligations[key]["completed"]:
                raise AssertionError(f"obligation {key} already completed before cancellation")
            del self.obligations[key]

    def outstanding(self):
        return [rec for rec in self.obligations.values() if rec["completed"] == 0]

    async def finish(self, *, timeout_cycles: int = 80, observe_cycles: int = 4):
        """Settle every accepted obligation and check no extra/duplicate events."""
        for _ in range(timeout_cycles):
            if not self.outstanding():
                break
            await self.cycles(1)
        pending = [rec["key"] for rec in self.outstanding()]
        if pending:
            raise AssertionError(f"unfinished writeback obligations: {pending}")
        await self.cycles(observe_cycles)
        duplicates = [rec["key"] for rec in self.obligations.values() if rec["completed"] > 1]
        if duplicates:
            raise AssertionError(f"duplicate writebacks for identities: {duplicates}")
        if self.unexpected_events:
            raise AssertionError(
                "unexpected writeback events: "
                + ", ".join(
                    f"rob=({e.rob_flag},{e.rob_value}) kind={e.kind} pdest={e.pdest} data=0x{e.data:x}"
                    for e in self.unexpected_events
                )
            )

    def _validate_addr(self, addr: int, value: int):
        if not 0 <= addr <= 0xFF:
            raise ValueError(f"register address out of range: {addr}")
        if not 0 <= value <= (1 << 64) - 1:
            raise ValueError("register value must be 64-bit unsigned")

    async def preload_reg(self, addr: int, value: int, port: int = 6):
        """Write one 64-bit value into FpRegFile through int-region fpWbNext."""
        if port not in (2, 6, 7, 8):
            raise ValueError("preload port must be 2, 6, 7, or 8")
        self._validate_addr(addr, value)
        payload = {name: 0 for name in port_bundle.INT_PRELOAD_FIELDS}
        payload[f"in_fromIntRegion_fpWbNext_{port}_0_wen"] = 1
        payload[f"in_fromIntRegion_fpWbNext_{port}_0_pdest"] = addr & 0xFF
        payload[f"in_fromIntRegion_fpWbNext_{port}_0_data"] = value
        await self._to_falling()
        self.int_preload.drive(payload)
        await self._to_rising()
        await self._to_falling()
        payload[f"in_fromIntRegion_fpWbNext_{port}_0_wen"] = 0
        payload[f"in_fromIntRegion_fpWbNext_{port}_0_pdest"] = 0
        payload[f"in_fromIntRegion_fpWbNext_{port}_0_data"] = 0
        self.int_preload.drive(payload)
        await self.cycles(3)

    async def write_fp_reg(self, addr: int, value: int, port: int = 6):
        await self.preload_reg(addr, value, port=port)

    async def write_fp_regs_many(self, entries, ports=(2, 6, 7, 8)):
        """Write several FP registers in one legal int-region writeback cycle.

        Each entry is (addr, value); one entry is driven on each writeback
        port in `ports` for a single rising edge, then all ports are cleared.
        """
        if len(entries) > len(ports):
            raise ValueError("more entries than available writeback ports")
        payload = {name: 0 for name in port_bundle.INT_PRELOAD_FIELDS}
        for port, (addr, value) in zip(ports, entries):
            if port not in (2, 6, 7, 8):
                raise ValueError("preload port must be 2, 6, 7, or 8")
            self._validate_addr(addr, value)
            payload[f"in_fromIntRegion_fpWbNext_{port}_0_wen"] = 1
            payload[f"in_fromIntRegion_fpWbNext_{port}_0_pdest"] = addr & 0xFF
            payload[f"in_fromIntRegion_fpWbNext_{port}_0_data"] = value
        await self._to_falling()
        self.int_preload.drive(payload)
        await self._to_rising()
        await self._to_falling()
        for port, _ in zip(ports, entries):
            payload[f"in_fromIntRegion_fpWbNext_{port}_0_wen"] = 0
            payload[f"in_fromIntRegion_fpWbNext_{port}_0_pdest"] = 0
            payload[f"in_fromIntRegion_fpWbNext_{port}_0_data"] = 0
        self.int_preload.drive(payload)

    async def set_busy_i2f(self, value: int):
        if not 0 <= value <= 7:
            raise ValueError("busyTableI2F is 3 bits")
        await self._to_falling()
        self.dut.in_fromIntRegion_busyTableI2F.Set(value)

    async def drive_int_wakeup(self, pdest: int, delay: int = 0, cycles: int = 1):
        if not 0 <= pdest <= 0xFF or not 0 <= delay <= 3 or cycles < 1:
            raise ValueError("invalid int wakeup arguments")
        await self._to_falling()
        self.dut.in_fromIntRegion_wakeupFromI2F_wen.Set(1)
        self.dut.in_fromIntRegion_wakeupFromI2F_pdest.Set(pdest)
        self.dut.in_fromIntRegion_wakeupFromI2F_delay.Set(delay)
        await self.cycles(cycles)
        await self._to_falling()
        self.dut.in_fromIntRegion_wakeupFromI2F_wen.Set(0)
        self.dut.in_fromIntRegion_wakeupFromI2F_pdest.Set(0)
        self.dut.in_fromIntRegion_wakeupFromI2F_delay.Set(0)

    async def write_vec_reg(self, addr: int, value: int, *, slot: int = 0):
        if slot != 0:
            raise ValueError("only vec wbNext slot 0 is exposed in this bundle")
        self._validate_addr(addr, value)
        payload = {name: 0 for name in port_bundle.VEC_FIELDS}
        payload["in_fromVecRegion_wbNext_0_0_wen"] = 1
        payload["in_fromVecRegion_wbNext_0_0_pdest"] = addr
        payload["in_fromVecRegion_wbNext_0_0_data"] = value
        await self._to_falling()
        self.vec.drive(payload)
        await self.cycles(1)
        await self._to_falling()
        payload["in_fromVecRegion_wbNext_0_0_wen"] = 0
        payload["in_fromVecRegion_wbNext_0_0_pdest"] = 0
        payload["in_fromVecRegion_wbNext_0_0_data"] = 0
        self.vec.drive(payload)

    async def drive_vec_wakeup(self, pdest: int, *, delay: int = 0, load_dep=(0, 0, 0),
                               cycles: int = 1):
        if not 0 <= pdest <= 0xFF or not 0 <= delay <= 3:
            raise ValueError("invalid vec wakeup arguments")
        payload = {name: 0 for name in port_bundle.VEC_FIELDS}
        payload["in_fromVecRegion_wbM3Wakeup_0_wen"] = 1
        payload["in_fromVecRegion_wbM3Wakeup_0_pdest"] = pdest
        for i, dep in enumerate(load_dep):
            if not 0 <= dep <= 3:
                raise ValueError("loadDependency must be 2-bit")
            payload[f"in_fromVecRegion_wbM3Wakeup_0_loadDependency_{i}"] = dep
        await self._to_falling()
        self.vec.drive(payload)
        await self.cycles(cycles)
        await self._to_falling()
        payload["in_fromVecRegion_wbM3Wakeup_0_wen"] = 0
        self.vec.drive(payload)

    async def vec_read_request(self, addr: int, *, slot: int = 0, rob_value: int = 0,
                               rob_flag: int = 0, rob_is_former: int = 0,
                               chanel: int = 0, cycles: int = 1):
        if slot not in (0, 1):
            raise ValueError("vec read slot must be 0 or 1")
        self._validate_addr(addr, 0)
        payload = {name: 0 for name in port_bundle.VEC_FIELDS}
        p = f"in_fromVecRegion_is1RdAddrNext_{slot}_0_0_"
        payload[p + "ren"] = 1
        payload[p + "addr"] = addr
        payload[p + "robIdx_flag"] = rob_flag
        payload[p + "robIdx_value"] = rob_value & 0xFF
        payload[p + "robIdx_isFormer"] = rob_is_former
        payload[p + "chanelIdx"] = chanel
        await self._to_falling()
        self.vec.drive(payload)
        await self.cycles(cycles)
        values = self.latest_snapshot()
        await self._to_falling()
        payload[p + "ren"] = 0
        payload[p + "addr"] = 0
        self.vec.drive(payload)
        return values

    async def vec_read_multi(self, requests, *, cycles: int = 1):
        """Drive multiple vec read slots in the same cycle and return snapshot.

        Each request is (slot, addr[, rob_value[, rob_flag[, rob_is_former[, chanel]]]]).
        """
        payload = {name: 0 for name in port_bundle.VEC_FIELDS}
        for req in requests:
            slot, addr = req[0], req[1]
            rob_value = req[2] if len(req) > 2 else 0
            rob_flag = req[3] if len(req) > 3 else 0
            rob_is_former = req[4] if len(req) > 4 else 0
            chanel = req[5] if len(req) > 5 else 0
            if slot not in (0, 1):
                raise ValueError("vec read slot must be 0 or 1")
            self._validate_addr(addr, 0)
            p = f"in_fromVecRegion_is1RdAddrNext_{slot}_0_0_"
            payload[p + "ren"] = 1
            payload[p + "addr"] = addr
            payload[p + "robIdx_flag"] = rob_flag
            payload[p + "robIdx_value"] = rob_value & 0xFF
            payload[p + "robIdx_isFormer"] = rob_is_former
            payload[p + "chanelIdx"] = chanel
        await self._to_falling()
        self.vec.drive(payload)
        await self.cycles(cycles)
        values = self.latest_snapshot()
        await self._to_falling()
        for slot in (0, 1):
            p = f"in_fromVecRegion_is1RdAddrNext_{slot}_0_0_"
            payload[p + "ren"] = 0
            payload[p + "addr"] = 0
        self.vec.drive(payload)
        return values

    async def set_flush(self, *, valid: int = 1, level: int = 0, rob_value: int = 0,
                        rob_flag: int = 0, rob_is_former: int = 0):
        if valid not in (0, 1) or level not in (0, 1):
            raise ValueError("flush valid/level must be 0 or 1")
        if not 0 <= rob_value <= 0xFF:
            raise ValueError("flush robIdx out of range")
        payload = {name: 0 for name in port_bundle.FLUSH_FIELDS}
        payload.update({
            "in_flush_valid": valid,
            "in_flush_bits_level": level,
            "in_flush_bits_robIdx_flag": rob_flag,
            "in_flush_bits_robIdx_value": rob_value & 0xFF,
            "in_flush_bits_robIdx_isFormer": rob_is_former,
        })
        await self._to_falling()
        self.flush.drive(payload)

    async def clear_flush(self):
        payload = {name: 0 for name in port_bundle.FLUSH_FIELDS}
        await self._to_falling()
        self.flush.drive(payload)

    async def pulse_flush(self, *, level: int = 0, rob_value: int = 0, rob_flag: int = 0,
                          rob_is_former: int = 0, cycles: int = 1):
        await self.set_flush(valid=1, level=level, rob_value=rob_value, rob_flag=rob_flag,
                             rob_is_former=rob_is_former)
        await self.cycles(cycles)
        await self.clear_flush()

    def _ldcancel_payload(self, ld1, ld2):
        if len(ld1) != 3 or len(ld2) != 3:
            raise ValueError("ldCancel vectors must have 3 entries")
        if any(v not in (0, 1) for v in (*ld1, *ld2)):
            raise ValueError("ldCancel values must be 0/1")
        payload = {}
        for i in range(3):
            payload[f"in_fromMem_ldCancel_{i}_ld1Cancel"] = ld1[i]
            payload[f"in_fromMem_ldCancel_{i}_ld2Cancel"] = ld2[i]
        return payload

    async def assert_ldcancel(self, *, ld1=(0, 0, 0), ld2=(0, 0, 0)):
        payload = self._ldcancel_payload(ld1, ld2)
        await self._to_falling()
        self.loadcancel.drive(payload)

    async def clear_ldcancel(self):
        payload = {name: 0 for name in port_bundle.LOADCANCEL_FIELDS}
        await self._to_falling()
        self.loadcancel.drive(payload)

    async def pulse_ldcancel(self, *, ld1=(0, 0, 0), ld2=(0, 0, 0), cycles: int = 1):
        if cycles < 1:
            raise ValueError("cycles must be >= 1")
        payload = self._ldcancel_payload(ld1, ld2)
        await self._to_falling()
        self.loadcancel.drive(payload)
        await self.cycles(cycles)
        await self._to_falling()
        for name in port_bundle.LOADCANCEL_FIELDS:
            payload[name] = 0
        self.loadcancel.drive(payload)

    async def drive_int_m3_wakeup(self, *, pdest: int, slot: int = 0,
                                  load_dep=(0, 0, 0), cycles: int = 1):
        if slot not in range(4) or not 0 <= pdest <= 0xFF or cycles < 1:
            raise ValueError("invalid int M3 wakeup arguments")
        payload = {name: 0 for name in port_bundle.INT_PRELOAD_FIELDS}
        payload[f"in_fromIntRegion_fpWbM3Wakeup_{slot}_wen"] = 1
        payload[f"in_fromIntRegion_fpWbM3Wakeup_{slot}_pdest"] = pdest
        for i, dep in enumerate(load_dep):
            payload[f"in_fromIntRegion_fpWbM3Wakeup_{slot}_loadDependency_{i}"] = dep
        await self._to_falling()
        self.int_preload.drive(payload)
        await self.cycles(cycles)
        await self._to_falling()
        self.int_preload.drive({name: 0 for name in port_bundle.INT_PRELOAD_FIELDS})

    async def drive_int_m4_wakeup(self, *, pdest: int, slot: int = 0, cycles: int = 1):
        if slot not in range(7) or not 0 <= pdest <= 0xFF or cycles < 1:
            raise ValueError("invalid int M4 wakeup arguments")
        payload = {name: 0 for name in port_bundle.INT_PRELOAD_FIELDS}
        payload[f"in_fromIntRegion_loadFpWbM4Wakeup_{slot}_valid"] = 1
        payload[f"in_fromIntRegion_loadFpWbM4Wakeup_{slot}_bits"] = pdest
        await self._to_falling()
        self.int_preload.drive(payload)
        await self.cycles(cycles)
        await self._to_falling()
        self.int_preload.drive({name: 0 for name in port_bundle.INT_PRELOAD_FIELDS})

    async def set_csr_frm(self, frm: int):
        if not 0 <= frm <= 7:
            raise ValueError("frm must be 0..7")
        await self._to_falling()
        self.dut.in_fromCSR_frm.Set(frm & 0x7)

    async def wait_writeback(self, *, rob_value=None, pdest=None, kind="fpWbNext", max_cycles=80):
        if rob_value is not None:
            return await self.wait_identity(rob_value, timeout_cycles=max_cycles)
        for _ in range(max_cycles):
            for ev in self.events:
                if ev.kind != kind:
                    continue
                if pdest is not None and ev.pdest != pdest:
                    continue
                return ev
            await self.cycles(1)
        return None
