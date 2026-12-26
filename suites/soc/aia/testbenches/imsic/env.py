from toffee import ClockCycles, CombStable, SyncDriver
from toffee.signals import sample_signal, signal_width

from .checker import check_response
from .coverage import checked_accesses
from .model import ADDRESSES, InterruptFiles, selected_file
from .transactions import Access, Response


class Driver(SyncDriver):
    def __init__(self, dut):
        self.dut = dut
        self.inputs = (dut.reset, dut.fromCSR_addr_valid, dut.fromCSR_addr_bits_addr,
                       dut.fromCSR_addr_bits_priv, dut.fromCSR_addr_bits_virt, dut.fromCSR_vgein,
                       dut.fromCSR_wdata_valid, dut.fromCSR_wdata_bits_op, dut.fromCSR_wdata_bits_data,
                       dut.fromCSR_claims_0, dut.fromCSR_claims_1, dut.fromCSR_claims_2,
                       dut.msiio_vld_req, dut.msiio_data)
        self.outputs = (dut.toCSR_rdata_valid, dut.toCSR_rdata_bits, dut.toCSR_illegal,
                        dut.toCSR_pendings, dut.toCSR_topeis_0, dut.toCSR_topeis_1,
                        dut.toCSR_topeis_2, dut.msiio_vld_ack)
        if tuple(map(signal_width, self.inputs)) != (1, 1, 12, 2, 1, 6, 1, 2, 64, 1, 1, 1, 1, 12):
            raise ValueError("unexpected IMSIC input layout")
        if tuple(map(signal_width, self.outputs)) != (1, 64, 1, 9, 32, 32, 32, 1):
            raise ValueError("unexpected IMSIC output layout")
        for pin in self.inputs:
            pin.AsImmWrite()
        super().__init__(self.inputs, name="imsic.access")

    async def _drive_one(self, access):
        values = (access.reset, access.address is not None, access.address or 0,
                  access.privilege, access.virtual, access.guest, access.operation is not None,
                  access.operation or 0, access.data, *((access.claims >> bit) & 1 for bit in range(3)),
                  access.message is not None, access.message or 0)
        for pin, value in zip(self.inputs, values, strict=True):
            pin.value = int(value)
        await CombStable()
        return await ClockCycles(self.dut.clock, 1)

    def read(self):
        valid, data, illegal, pending, machine, supervisor, guest, ack = (
            sample_signal(pin).as_int() for pin in self.outputs
        )
        return Response(valid, data, illegal, pending, (machine, supervisor, guest), ack)


class Environment:
    def __init__(self, driver: Driver):
        self._driver = driver
        self._model = InterruptFiles()
        self._coverage = checked_accesses()

    async def cycle(self, access: Access = Access()):
        expected = self._model.cycle(access)
        await self._driver.send(access)
        result = self._driver.read()
        check_response(access, expected, result)
        if access.address in ADDRESSES and result.valid and not result.illegal:
            self._coverage.sample({"access": f"file{selected_file(access)}_{access.address:x}_{access.operation or 'read'}"})
        return result

    async def notify(self, slot, identity):
        if slot not in range(9) or identity not in range(1, 256):
            raise ValueError("invalid MSI destination or identity")
        for _ in range(6):
            await self.cycle(Access(message=(slot << 8) | identity))
        for _ in range(4):
            await self.cycle()

    def require_matrix(self):
        self._coverage.assert_coverage(100)
