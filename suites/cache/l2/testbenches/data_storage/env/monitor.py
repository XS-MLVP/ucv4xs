"""Same-phase immutable snapshots and input-side observations."""

from toffee import SamplingMonitor
from toffee.triggers import FallingEdge, RisingEdge

from suites.cache.l2.testbenches.data_storage.coverage import Dispatch, Ingress, MbistCommand, Stamp
from suites.cache.l2.testbenches.data_storage.transactions import BankState, FabricState, ReadResponse, SliceState, Snapshot


class NativeObservation:
    """Bind read-only native signals used for transaction observations."""

    _ROOT = "DataStorageDut_top.DataStorage"

    def __init__(self, dut):
        self._dut = dut
        self.settle = None
        names = set(dut.GetInternalSignalList())

        def bind(fields):
            signals = {}
            for field, (name, width) in fields.items():
                path = f"{self._ROOT}.{name}"
                if path not in names:
                    raise RuntimeError(f"native observation requires {path}")
                pin = dut.GetInternalSignal(path)
                if pin is not None and (pin.W() or 1) == width:
                    signals[field] = (pin, width)
                else:
                    raise RuntimeError(f"native observation requires {path} at width {width}")
            return signals

        self._tags = bind({
            "pending_read_mask": ("readBankOH_s4", 2),
            "response_mask": ("readBankOH_s5", 2),
            "selected_array": ("mbistPl.arrayReg", 6),
            "read_stretch": ("mbistPl.renStretched", 2),
            "write_stretch": ("mbistPl.wenStretched", 2),
        })
        self._banks = tuple(bind({
            "accepting": ("bankAccept" if bank == 0 else "bankAccept_1", 1),
            "holding": (f"bankReqHold_{bank}", 1),
            "read": (f"arrays_{bank}.io_r_req_valid", 1),
            "write": (f"arrays_{bank}.io_w_req_valid", 1),
            "address": (f"arrays_{bank}.io_w_req_bits_setIdx", 12),
            "wdata": (f"arrays_{bank}.io_w_req_bits_data_0_data", 548),
        }) for bank in range(2))
        self._slices = []
        self._memories = []
        for index in range(8):
            leaf = f"arrays_{index // 4}.array_0_0_{index % 4}"
            path = f"{self._ROOT}.{leaf}.array.array_ext.Memory"
            memory = dut.GetInternalSignal(path, is_array=True)
            if memory is None or memory.Size() != 4096 or memory.Data(0).W() != 137:
                raise RuntimeError(f"native observation requires 4096 x 137 bit read-only view of {path}")
            self._memories.append(memory)
            self._slices.append(bind({
                "clock": (f"{leaf}.array.RW0_clk", 1),
                "enabled": (f"{leaf}.array.RW0_en", 1),
                "write": (f"{leaf}.array.RW0_wmode", 1),
                "address": (f"{leaf}.array.RW0_addr", 12),
                "wdata": (f"{leaf}.array.RW0_wdata", 137),
                "latched_address": (f"{leaf}.array.array_ext._RW0_raddr_d0", 12),
                "acknowledge": (f"{leaf}.boreChildrenBd_bore_ack", 1),
                "selected": (f"{leaf}.boreChildrenBd_bore_selectedOH", 1),
                "dispatch_array": (f"{leaf}.boreChildrenBd_bore_array", 5 if index < 5 else 6),
                "dispatch_address": (f"{leaf}.boreChildrenBd_bore_addr", 13),
                "dispatch_read_address": (f"{leaf}.boreChildrenBd_bore_addr_rd", 13),
                "dispatch_data": (f"{leaf}.boreChildrenBd_bore_wdata", 137),
                "dispatch_mask": (f"{leaf}.boreChildrenBd_bore_wmask", 1),
                "dispatch_read": (f"{leaf}.boreChildrenBd_bore_re", 1),
                "dispatch_write": (f"{leaf}.boreChildrenBd_bore_we", 1),
                "read_qualified": (f"{leaf}.ramRen", 1),
                "write_qualified": (f"{leaf}.ramWen", 1),
                "read_start": (f"{leaf}.rckEn", 1),
                "write_start": (f"{leaf}.wckEn", 1),
                "capture_pipe": (f"{leaf}.respReg", 2),
                "captured": (f"{leaf}.rdataReg", 137),
                "bypass": (f"{leaf}.array.mbist_dft_ram_bypass", 1),
                "bypass_clock_enable": (f"{leaf}.array.mbist_dft_ram_bp_clken", 1),
            }))

    @staticmethod
    def _read(signals):
        return {name: bool(pin.value) if width == 1 else int(pin.value)
                for name, (pin, width) in signals.items()}

    def settle_at(self, tick, main_clock):
        clock = self._dut.GetXClock()
        if clock.GetHalfTick() != tick or bool(self._dut.clock.value) != main_clock:
            raise AssertionError(f"native settle expected clock={int(main_clock)} at half tick {tick}")
        self.settle()
        if clock.GetHalfTick() != tick:
            raise AssertionError("native combinational refresh advanced the clock")

    def sample(self, main_clock):
        slices = []
        for signals, memory in zip(self._slices, self._memories, strict=True):
            fields = self._read(signals)
            word = memory.Data(fields["latched_address"])
            slices.append(SliceState(latched_word=int(word.value), **fields))
        return FabricState(
            main_clock=main_clock,
            banks=tuple(BankState(**self._read(bank)) for bank in self._banks),
            slices=tuple(slices),
            **self._read(self._tags),
        )


class DataStorageMonitor:
    """Samples every exported field together on both main-clock edges."""

    def __init__(self, bundle, coverage, native=None):
        self.bundle = bundle
        self.native = native
        self.before = None
        self._falling_tick = None
        self._low_substep = 0
        self._high_substep = 0
        self.coverage = coverage
        self._cycle = 0
        self._epoch = 0
        self._reset_asserted = False
        self._previous_dispatch = None
        self._read_offer = self._write_offer = None
        self.rising = SamplingMonitor(
            RisingEdge(bundle["clock"]),
            capture=lambda event: self._capture(event, "rising"),
        )
        self.falling = SamplingMonitor(
            FallingEdge(bundle["clock"]),
            capture=lambda event: self._capture(event, "falling"),
        )

    def _capture(self, event, phase):
        values = self.bundle.snapshot_values()
        if phase == "rising":
            self._cycle += 1
            self._high_substep = 0
        if phase == "falling":
            self._falling_tick = event.tick
            self._low_substep = 0
        return self._sample(values, event.tick, phase)

    def _sample(self, values, tick, phase, substep=0):
        fields = dict(values)
        reset_asserted = bool(fields["reset"])
        if reset_asserted and not self._reset_asserted:
            self._epoch += 1
        self._reset_asserted = reset_asserted
        return Snapshot(
            epoch=self._epoch,
            cycle=self._cycle,
            tick=tick,
            phase=phase,
            values=values,
            fabric=self.native.sample(bool(fields["clock"])) if self.native else None,
            substep=substep,
        )

    def settled_low(self):
        if self._falling_tick is None or self.native is None:
            raise ValueError("settled low sample requires a bound observer and a falling edge")
        self.native.settle_at(self._falling_tick, False)
        self._low_substep += 1
        return self._sample(self.bundle.snapshot_values(), self._falling_tick, "low", self._low_substep)

    def settled_high(self, rising):
        if rising.phase != "rising" or self.native is None:
            raise ValueError("post-rise settle requires a bound rising sample")
        self.native.settle_at(rising.tick, True)
        self._high_substep += 1
        return self._sample(self.bundle.snapshot_values(), rising.tick, "high", self._high_substep)

    def prepare_edge(self):
        # The first observed rise may follow the fixture's final high phase.
        if self._falling_tick is not None and self.native is not None:
            self.before = self.settled_low()

    @staticmethod
    async def _snapshot(monitor):
        transfer = await monitor.recv()
        return transfer.value

    async def rising_snapshot(self):
        return await self._snapshot(self.rising)

    async def falling_snapshot(self, rising, *, expected_epoch=None):
        falling = await self._snapshot(self.falling)
        if expected_epoch is None:
            expected_epoch = rising.epoch
        # Native reset may finish high, so the first falling sample can precede
        # the first monitored rise. All subsequent samples must pair in order.
        if falling.cycle == 0 and falling.tick < rising.tick:
            falling = await self._snapshot(self.falling)
        if (
            falling.cycle != rising.cycle
            or falling.epoch != expected_epoch
            or falling.tick != rising.tick + 1
        ):
            raise AssertionError(
                f"unpaired clock samples: rise ({rising.epoch}, {rising.cycle}, {rising.tick}), "
                f"fall ({falling.epoch}, {falling.cycle}, {falling.tick})"
            )
        return falling

    @staticmethod
    def stamp(uid, snapshot):
        return Stamp(
            epoch=snapshot.epoch,
            uid=uid,
            cycle=snapshot.cycle,
            tick=snapshot.tick,
            substep=snapshot.substep,
        )

    def record_ingress(self, uid, snapshot):
        if snapshot.phase != "rising":
            raise ValueError("ordinary ingress must use a rising-edge snapshot")
        observation = self.ingress(uid, snapshot)
        self.coverage.sample(observation)
        return observation

    def ingress(self, uid, snapshot):
        en = bool(snapshot["io_en"])
        valid = bool(snapshot["io_req_valid"])
        reset = bool(snapshot["reset"])
        way = snapshot["io_req_bits_way"]
        set_index = snapshot["io_req_bits_set"]
        accepted_banks = 0
        if snapshot.fabric is not None:
            accepted_banks = sum(int(bank.accepting) << index
                                 for index, bank in enumerate(snapshot.fabric.banks))
        elif en and valid and not reset:
            accepted_banks = 1 << (set_index & 1)

        return Ingress(
            stamp=self.stamp(uid, snapshot),
            en=en,
            valid=valid,
            write=bool(snapshot["io_req_bits_wen"]),
            way=way,
            set_index=set_index,
            accepted_banks=accepted_banks,
        )

    def record_dispatch(self, snapshot, uid, before=None):
        """Observe command levels, ACK, and bound leaf dispatch fields."""
        prefix = "boreChildrenBd_bore_"
        command = MbistCommand(
            req=bool(snapshot[prefix + "req"]),
            all_slices=bool(snapshot[prefix + "all"]),
            array=snapshot[prefix + "array"],
            read=bool(snapshot[prefix + "readen"]),
            write=bool(snapshot[prefix + "writeen"]),
            addr=snapshot[prefix + "addr"],
            addr_rd=snapshot[prefix + "addr_rd"],
            be=bool(snapshot[prefix + "be"]),
            indata=snapshot[prefix + "indata"],
        )
        previous = self._previous_dispatch
        self._previous_dispatch = (snapshot.epoch, snapshot.cycle, command)
        if previous is None or previous[:2] != (snapshot.epoch, snapshot.cycle - 1):
            self._read_offer = self._write_offer = None
            return
        state = snapshot.fabric
        read_select = write_select = None
        if state is not None:
            read_select = sum(int(leaf.dispatch_read) << index for index, leaf in enumerate(state.slices))
            write_select = sum(int(leaf.dispatch_write) << index for index, leaf in enumerate(state.slices))
            if command.read and read_select and state.read_stretch == 3:
                self._read_offer = snapshot.cycle
            if command.write and write_select and state.write_stretch == 3:
                self._write_offer = snapshot.cycle
        self.sample(Dispatch(
            stamp=self.stamp(uid if uid is not None else f"edge-{snapshot.cycle}", snapshot),
            command=command,
            previous=previous[2],
            ack=snapshot.outputs.mbist_ack,
            read_select=read_select,
            write_select=write_select,
            selected_before=before.fabric.selected_array if before and before.fabric else None,
            selected_after=state.selected_array if state else None,
            read_start_cycle=self._read_offer,
            write_start_cycle=self._write_offer,
        ))

    @staticmethod
    def read_response(uid, snapshot):
        """Decode a settled rising-edge snapshot for an input-side read UID."""
        if snapshot.phase != "rising":
            raise ValueError("ordinary read response must use a rising-edge snapshot")
        return ReadResponse(
            uid=uid,
            epoch=snapshot.epoch,
            cycle=snapshot.cycle,
            tick=snapshot.tick,
            payload=snapshot["io_rdata_data"],
            error=bool(snapshot["io_error"]),
        )

    def sample(self, observation):
        """Forward a real semantic observation to the registered coverage API."""
        return self.coverage.sample(observation)
