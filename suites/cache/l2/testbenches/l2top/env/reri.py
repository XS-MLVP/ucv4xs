"""L2Top RERI aperture, public TileLink request/response and error stimulus."""


class ReriPort:
    BASE = 0x38010000
    TL = "auto_inner_buffers_in_"
    IRQ = "auto_inner_reri_extern_interrupt_source_out_0"

    def __init__(self, dut):
        self._dut = dut
        port = dut.GetXPort()
        names = port.GetKeys()
        self._pins = {names[i]: port.Get(names[i]) for i in range(len(names))}
        for pin in self._pins.values():
            if pin.IsInIO():
                pin.ImmSet(0)
        self.put("io_dft_reset_lgc_rst_n", 1)
        self.put("reset", 1)
        dut.Step(6)
        self.put("reset", 0)
        dut.Step(12)
        self._source = 0
        assert not self.irq

    def put(self, name, value):
        self._pins[name].ImmSet(int(value))

    def get(self, name):
        return int(self._pins[name].value)

    @property
    def irq(self):
        return self.get(self.IRQ)

    def wait(self, count):
        for _ in range(count):
            self._dut.RefreshComb()
            assert not self.get(self.TL + "d_valid"), "extra RERI response"
            self._dut.Step(1)

    def report(self, lane, selector, address, severity=1):
        """One accepted producer pulse. The L2-generated source 2 is not driven."""
        if lane not in (0, 1, 3):
            raise ValueError(lane)
        base = f"io_reri_errors_source_{lane}_"
        for field, value in (("errorPaddr", address), ("severity", severity),
                             ("errorSource", selector)):
            self.put(base + "bits_" + field, value)
        self.put(base + "valid", 1)
        self.wait(1)
        self.put(base + "valid", 0)
        self.wait(3)

    def transfer(self, offset, data=None, *, mask=255, stalls=0):
        """Issue one 64-bit access. Require a single stable response in 96 cycles."""
        source = self._source
        self._source = (source + 1) & 15
        fields = dict(opcode=4 if data is None else 1, address=self.BASE + offset,
                      size=3, source=source, mask=mask, data=data or 0, param=0,
                      user_memBackType_MM=0, user_memPageType_NC=0, corrupt=0)
        for name, value in fields.items():
            self.put(self.TL + "a_bits_" + name, value)
        offered = True
        held = None
        for cycle in range(96):
            self.put(self.TL + "a_valid", offered)
            self.put(self.TL + "d_ready", not stalls)
            self._dut.RefreshComb()
            assert not self.get("auto_inner_buffers_out_a_valid"), "RERI routed outside its window"
            assert not self.get("io_chi_tx_req_flitv"), "unexpected CHI request"
            if offered and self.get(self.TL + "a_ready"):
                offered = False
            valid = self.get(self.TL + "d_valid")
            if held is not None:
                assert valid, (cycle, "D withdrawn")
            if valid:
                assert not offered, "unmatched RERI response"
                snapshot = tuple(self.get(self.TL + "d_bits_" + name) for name in
                                 ("opcode", "source", "size", "denied", "corrupt", "data"))
                assert snapshot[:5] == (int(data is None), source, 3, 0, 0), snapshot
                if held is not None:
                    assert snapshot == held
                if not stalls:
                    self._dut.Step(1)
                    self.put(self.TL + "a_valid", 0)
                    self.wait(2)
                    return snapshot[-1]
                held = snapshot
                stalls -= 1
            self._dut.Step(1)
        raise AssertionError(("RERI timeout", offset, source, offered, held))

    def check_record(self, lane, selector, addr, *, enabled=True, notify=False,
                     stalls=0, severity=1, quiet=False):
        slot = {(0, 1): 0, (0, 0): 1, (1, 1): 2,
                (1, 0): 3, (3, 0): 6, (3, 1): 7}[lane, selector]
        base = 0x40 * (slot + 1)
        assert self.transfer(0) == 0x86F
        assert not self.transfer(base + 8) & 1
        control = int(enabled) | (int(notify) << (2 * severity))
        self.transfer(base, control, mask=1, stalls=stalls)
        assert self.transfer(base) & 0xFF == control
        if not quiet:
            self.report(lane, selector, addr, severity)
        expected = int(enabled and not quiet)
        status = self.transfer(base + 8, stalls=stalls)
        assert status & 1 == expected, (slot, status, expected)
        if expected:
            assert status & (1 << severity)
            assert self.transfer(base + 16) == addr
        assert self.irq == int(expected and notify), (slot, status, self.irq)
        peer = 0x40 * ((slot ^ 1) + 1)
        assert not self.transfer(peer + 8) & 1
