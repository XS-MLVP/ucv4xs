from toffee import Bundle


class MachineFilePorts:
    def __init__(self, dut):
        self.control = Bundle.bind(dut, {
            "reset": "reset",
        })
        self.request = Bundle.bind(dut, {
            "select": "fromCSR_addr_bits_addr",
            "valid": "fromCSR_addr_valid",
            "priv": "fromCSR_addr_bits_priv",
            "virt": "fromCSR_addr_bits_virt",
            "guest": "fromCSR_vgein",
            "write": "fromCSR_wdata_valid",
            "op": "fromCSR_wdata_bits_op",
            "data": "fromCSR_wdata_bits_data",
        })
        self.claim = Bundle.bind(dut, {
            "file0": "fromCSR_claims_0",
            "file1": "fromCSR_claims_1",
            "guest": "fromCSR_claims_2",
        })
        self.msi_request = Bundle.bind(dut, {
            "req": "msiio_vld_req",
            "data": "msiio_data",
        })
        self.msi_response = Bundle.bind(dut, {
            "ack": "msiio_vld_ack",
        })
        self.response = Bundle.bind(dut, {
            "valid": "toCSR_rdata_valid",
            "data": "toCSR_rdata_bits",
            "illegal": "toCSR_illegal",
            "pending": "toCSR_pendings",
            "topei": "toCSR_topeis_0",
            "topei0": "toCSR_topeis_0",
            "topei1": "toCSR_topeis_1",
            "topei2": "toCSR_topeis_2",
        })


from toffee import RisingEdge
from suites.soc.aia.testbenches.imsic_wrap.checker import check_readback, machine_topei
from suites.soc.aia.testbenches.imsic_wrap.coverage import PriorityCoverage


class MachineFileEnv:
    def __init__(self, dut):
        self.ports = MachineFilePorts(dut)
        self.clock = dut.clock
        self.coverage = PriorityCoverage()

    async def tick(self):
        await RisingEdge(self.clock)
        return self.ports.response.sample()

    async def msi_tick(self):
        await RisingEdge(self.clock)
        return self.ports.msi_response.sample()

    def idle(self):
        self.ports.request.drive(dict(select=0, valid=0, priv=0, virt=0,
                                      guest=0, write=0, op=0, data=0))
        self.ports.claim.drive(dict(file0=0, file1=0, guest=0))
        self.ports.msi_request.drive(dict(req=0, data=0))

    @staticmethod
    def _file_fields(file):
        if file == 0:
            return 3, 0, 0
        if file == 1:
            return 1, 0, 0
        if 2 <= file <= 8:
            return 1, 1, file - 1
        raise ValueError(f"Unsupported machine file {file}")

    async def access(self, selector, data=None, *, file=0, priv=None, virt=None,
                     guest=None, op=None, expect_illegal=False):
        if not 0 <= selector < 1 << 12:
            raise ValueError(f"CSR selector must fit 12 bits: {selector:#x}")
        if data is not None and not 0 <= data < 1 << 64:
            raise ValueError("CSR data must fit XLEN")
        default_priv, default_virt, default_guest = self._file_fields(file)
        priv_value = default_priv if priv is None else priv
        virt_value = default_virt if virt is None else virt
        guest_value = default_guest if guest is None else guest
        write = op is not None or data is not None
        op_value = op if op is not None else int(write)
        data_value = (data or 0) if write else 0
        self.ports.request.drive(dict(select=selector, valid=1,
                                      priv=priv_value, virt=virt_value,
                                      guest=guest_value, write=int(write),
                                      op=op_value, data=data_value))
        sample = await self.tick()
        self.ports.request.drive(dict(select=0, valid=0, priv=0, virt=0,
                                      guest=0, write=0, op=0, data=0))
        for _ in range(16):
            if sample["valid"].as_int():
                illegal = sample["illegal"].as_int()
                assert bool(illegal) == bool(expect_illegal), (
                    f"selector {selector:#x} illegal={illegal}, expected {int(expect_illegal)}")
                result = sample["data"].as_int()
                await self.tick()
                return result
            sample = await self.tick()
        raise AssertionError(f"No CSR response for selector {selector:#x}")

    async def read(self, selector, **kwargs):
        return await self.access(selector, **kwargs)

    async def write(self, selector, data, op=1, **kwargs):
        return await self.access(selector, data, op=op, **kwargs)

    async def configure(self, selector, data, **kwargs):
        await self.write(selector, data, **kwargs)
        observed = await self.read(selector, **kwargs)
        check_readback(selector, data, observed)
        return observed

    async def claim_interrupt(self, file):
        priv, virt, guest = self._file_fields(file)
        self.ports.request.drive(dict(select=0, valid=0, priv=priv, virt=virt,
                                      guest=guest, write=0, op=0, data=0))
        self.ports.claim.drive(dict(file0=int(file == 0),
                                    file1=int(file == 1),
                                    guest=int(2 <= file <= 8)))
        sample = await self.tick()
        self.idle()
        return sample

    async def send_msi(self, payload, timeout=24):
        self.ports.msi_request.drive(dict(req=1, data=payload))
        timeline = []
        for _ in range(timeout):
            ack = (await self.msi_tick())["ack"].as_int()
            timeline.append(ack)
            if ack:
                self.ports.msi_request.drive(dict(req=0, data=0))
                for _ in range(timeout):
                    ack = (await self.msi_tick())["ack"].as_int()
                    timeline.append(ack)
                    if not ack:
                        return timeline
                raise AssertionError(f"MSI ack did not deassert for payload {payload:#x}")
        self.ports.msi_request.drive(dict(req=0, data=0))
        raise AssertionError(f"No MSI ack for payload {payload:#x}: {timeline}")

    async def reset_pulse(self, cycles=2):
        self.idle()
        self.ports.control.drive({"reset": 1})
        for _ in range(cycles):
            await self.tick()
        self.ports.control.drive({"reset": 0})
        return await self.tick()

    def drive_msi_request(self, payload, *, valid=True):
        """Drive one MSI request payload on the wrapper input pins."""
        self.ports.msi_request.drive(
            {"req": int(bool(valid)), "data": int(payload)}
        )

    def drive_reset(self, value):
        """Drive the wrapper reset input for the next clock edge."""
        self.ports.control.drive({"reset": int(bool(value))})

    def sample_msi_ack(self):
        """Sample the current MSI acknowledgement output without advancing."""
        return self.ports.msi_response.sample()["ack"].as_int()

    async def observe_topei(self, file):
        if file in (0, 1):
            sample = await self.tick()
            return sample[f"topei{file}"].as_int()
        priv, virt, guest = self._file_fields(file)
        self.ports.request.drive(dict(select=0, valid=0, priv=priv, virt=virt,
                                      guest=guest, write=0, op=0, data=0))
        sample = await self.tick()
        return sample["topei2"].as_int()

    async def observe_priority(self, enabled, pending, file=0):
        expected = machine_topei(enabled, pending)
        for _ in range(16):
            sample = await self.tick()
        key = f"topei{file}" if file in (0, 1) else "topei2"
        actual = sample[key].as_int()
        stable = (await self.tick())[key].as_int()
        assert stable == actual, (actual, stable)
        if file == 0:
            self.coverage.sample(actual)
        return expected, actual


from contextlib import asynccontextmanager
from toffee import Execution, XCommClockBackend


@asynccontextmanager
async def machine_file_session(dut):
    backend = XCommClockBackend(dut.GetXClock())
    try:
        async with Execution(backend):
            yield MachineFileEnv(dut)
    finally:
        backend.close()
