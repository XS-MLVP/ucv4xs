from toffee import Bundle, Scoreboard


class InterruptFileEnv:
    """Cycle-level adapter for the IMSIC CSR, claim, MSI and reset pins."""

    def __init__(self, dut):
        self.dut = dut
        self.readback = Scoreboard("Interrupt-file configuration readback")
        self.address = Bundle.bind(dut, {
            "valid": "fromCSR_addr_valid",
            "selector": "fromCSR_addr_bits_addr",
            "priv": "fromCSR_addr_bits_priv",
            "virt": "fromCSR_addr_bits_virt",
            "guest": "fromCSR_vgein",
        })
        self.write = Bundle.bind(dut, {
            "valid": "fromCSR_wdata_valid",
            "operation": "fromCSR_wdata_bits_op",
            "data": "fromCSR_wdata_bits_data",
        })
        self.claim = Bundle.bind(dut, {
            "m": "fromCSR_claims_0",
            "s": "fromCSR_claims_1",
            "vs": "fromCSR_claims_2",
        })
        self.msi = Bundle.bind(dut, {
            "req": "msiio_vld_req",
            "data": "msiio_data",
        })
        self.reset = Bundle.bind(dut, {"value": "reset"})
        self.outputs = Bundle.bind(dut, {
            "valid": "toCSR_rdata_valid",
            "data": "toCSR_rdata_bits",
            "illegal": "toCSR_illegal",
            "mtopei": "toCSR_topeis_0",
            "stopei": "toCSR_topeis_1",
            "vstopei": "toCSR_topeis_2",
            "pending": "toCSR_pendings",
            "ack": "msiio_vld_ack",
        })
        self.idle()

    def idle(self):
        self.address.drive(dict(valid=0, priv=0, virt=0, guest=0, selector=0))
        self.write.drive(dict(valid=0, operation=0, data=0))
        self.claim.drive(dict(m=0, s=0, vs=0))
        self.msi.drive(dict(req=0, data=0))

    def edge(self):
        self.dut.Step(1)
        return self.outputs.sample()

    @staticmethod
    def _claim_fields(mode):
        if mode is None:
            return dict(m=0, s=0, vs=0)
        if mode not in ("m", "s", "vs"):
            raise ValueError(f"unsupported claim mode: {mode}")
        return dict(m=int(mode == "m"), s=int(mode == "s"), vs=int(mode == "vs"))

    def csr_transaction(
        self,
        selector,
        *,
        data=0,
        write=False,
        operation=0,
        priv=3,
        virt=0,
        guest=0,
        claim=None,
        observe_cycles=4,
    ):
        """Drive one address/write phase and return all sampled response cycles."""
        self.address.drive(dict(
            valid=1,
            priv=priv,
            virt=virt,
            guest=guest,
            selector=selector,
        ))
        self.write.drive(dict(
            valid=int(write),
            operation=operation,
            data=data,
        ))
        self.claim.drive(self._claim_fields(claim))
        samples = [self.edge()]
        self.address.drive(dict(valid=0, priv=priv, virt=virt, guest=guest, selector=selector))
        self.write.drive(dict(valid=0, operation=operation, data=data))
        self.claim.drive(self._claim_fields(None))
        samples.extend(self.edge() for _ in range(observe_cycles))
        return samples

    def csr_read(self, selector, *, priv=3, virt=0, guest=0, observe_cycles=4):
        samples = self.csr_transaction(
            selector,
            priv=priv,
            virt=virt,
            guest=guest,
            observe_cycles=observe_cycles,
        )
        responses = [sample for sample in samples if sample["valid"].as_int()]
        assert len(responses) == 1, (selector, len(responses))
        assert not any(sample["illegal"].as_int() for sample in samples), selector
        return responses[0]["data"].as_int()

    def csr_write(
        self,
        selector,
        data,
        *,
        operation=1,
        priv=3,
        virt=0,
        guest=0,
        observe_cycles=4,
    ):
        samples = self.csr_transaction(
            selector,
            data=data,
            write=True,
            operation=operation,
            priv=priv,
            virt=virt,
            guest=guest,
            observe_cycles=observe_cycles,
        )
        assert not any(sample["illegal"].as_int() for sample in samples), selector
        return samples

    def access(self, selector, value=None):
        """Compatibility wrapper for the original machine-file tests."""
        if value is None:
            return self.csr_read(selector)
        self.csr_write(selector, value)
        return None

    def program(self, selector, value):
        self.csr_write(selector, value)
        observed = self.csr_read(selector)
        self.readback.check(expected=(selector, value), actual=(selector, observed))

    def settled_priority(self):
        values = [self.edge()["mtopei"].as_int() for _ in range(8)]
        assert values[-1] == values[-2], values
        return values[-1]

    def select_context(self, priv, virt, guest):
        """Set the virtual-context inputs and settle combinational outputs."""
        self.address.drive(dict(
            valid=0,
            priv=priv,
            virt=virt,
            guest=guest,
            selector=0,
        ))
        return self.edge()

    def claim_top(self, mode, *, guest=0):
        """Pulse one claim channel and return before/after top and pending state."""
        if mode == "m":
            before = self.select_context(3, 0, 0)
        elif mode == "s":
            before = self.select_context(1, 0, 0)
        elif mode == "vs":
            before = self.select_context(1, 1, guest)
        else:
            raise ValueError(f"unsupported claim mode: {mode}")
        self.claim.drive(self._claim_fields(mode))
        accepted = self.edge()
        self.claim.drive(self._claim_fields(None))
        settled = [self.edge(), self.edge()]
        return before, accepted, settled[-1]

    def msi_send(self, file_index, identity, *, timeout_cycles=16):
        """Hold one MSI request until ack, withdraw it, and wait for ack to clear."""
        if not 0 <= file_index <= 8:
            raise ValueError(f"MSI target file out of range: {file_index}")
        if not 1 <= identity <= 255:
            raise ValueError(f"MSI identity out of range: {identity}")
        self.msi.drive(dict(req=1, data=(file_index << 8) | identity))
        ack_cycles = None
        for cycle in range(1, timeout_cycles + 1):
            sample = self.edge()
            if sample["ack"].as_int():
                ack_cycles = cycle
                break
        assert ack_cycles is not None, (file_index, identity, timeout_cycles)
        self.msi.drive(dict(req=0, data=(file_index << 8) | identity))
        release_cycles = None
        for cycle in range(1, timeout_cycles + 1):
            sample = self.edge()
            if not sample["ack"].as_int():
                release_cycles = cycle
                break
        self.msi.drive(dict(req=0, data=0))
        assert release_cycles is not None, (file_index, identity, timeout_cycles)
        return ack_cycles, release_cycles

    def functional_reset(
        self,
        *,
        assert_cycles=3,
        release_cycles=4,
        msi_req=None,
        pre_assert_cycles=0,
    ):
        """Assert reset, optionally with an in-flight MSI request, then release it."""
        self.address.drive(dict(valid=0, priv=0, virt=0, guest=0, selector=0))
        self.write.drive(dict(valid=0, operation=0, data=0))
        self.claim.drive(self._claim_fields(None))
        if msi_req is None:
            self.msi.drive(dict(req=0, data=0))
        else:
            self.msi.drive(dict(req=1, data=msi_req))
        for _ in range(pre_assert_cycles):
            self.edge()
        self.reset.drive(dict(value=1))
        asserted = [self.edge() for _ in range(assert_cycles)]
        self.reset.drive(dict(value=0))
        self.msi.drive(dict(req=0, data=0))
        released = [self.edge() for _ in range(release_cycles)]
        return asserted, released
