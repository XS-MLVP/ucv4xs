from toffee import Bundle, ClockCycles, CombStable, SyncDriver
from toffee.data import drive_data
from toffee.signals import sample_signal

from .checker import check_step
from .coverage import checked_routes
from .model import single_message
from .transactions import Snapshot


class Driver(SyncDriver):
    def __init__(self, dut):
        self.clock = dut.clock
        self.inputs = Bundle(
            reset=dut.reset, addr_valid=dut.fromCSR_addr_valid, selector=dut.fromCSR_addr_bits_addr,
            privilege=dut.fromCSR_addr_bits_priv, virtual=dut.fromCSR_addr_bits_virt, guest=dut.fromCSR_vgein,
            write_valid=dut.fromCSR_wdata_valid, operation=dut.fromCSR_wdata_bits_op,
            payload=dut.fromCSR_wdata_bits_data, machine_claim=dut.fromCSR_claims_0,
            supervisor_claim=dut.fromCSR_claims_1, guest_claim=dut.fromCSR_claims_2,
            request=dut.msiio_vld_req, message=dut.msiio_data,
        )
        self.outputs = Bundle(
            read_valid=dut.toCSR_rdata_valid, data=dut.toCSR_rdata_bits, illegal=dut.toCSR_illegal,
            ack=dut.msiio_vld_ack, pending=dut.toCSR_pendings, machine=dut.toCSR_topeis_0,
            supervisor=dut.toCSR_topeis_1, guest=dut.toCSR_topeis_2,
        )
        for pin in self.inputs.values():
            pin.AsImmWrite()
        super().__init__(self.inputs.values(), name="imsic_wrap.trace")

    async def _drive_one(self, transfer):
        slot = transfer.slot
        values = dict(
            reset=int(transfer.reset), addr_valid=int(transfer.select is not None), selector=transfer.select or 0,
            privilege=3 if slot == 0 else 1, virtual=int(slot >= 2), guest=max(0, slot - 1),
            write_valid=int(transfer.write is not None), operation=transfer.opcode, payload=transfer.write or 0,
            machine_claim=int(transfer.claim and slot == 0), supervisor_claim=int(transfer.claim and slot == 1),
            guest_claim=int(transfer.claim and slot >= 2), request=int(transfer.identity is not None),
            message=(slot << 8) | (transfer.identity or 0),
        )
        drive_data(self.inputs, values, self.name)
        await CombStable()
        return await ClockCycles(self.clock, 1)

    def read(self):
        return Snapshot(**{key: sample_signal(pin).as_int() for key, pin in self.outputs.items()})


class Environment:
    def __init__(self, driver: Driver):
        self._driver = driver
        self._coverage = checked_routes()
        self._edge = 0

    async def step(self, transfer, expected):
        await self._driver.send(transfer)
        self._edge += 1
        check_step(self._edge, transfer, expected, self._driver.read())

    async def route(self, slot, identity):
        for transfer, expected in single_message(slot, identity):
            await self.step(transfer, expected)
        self._coverage.sample({"route": (slot << 8) | identity})

    def require_matrix(self):
        self._coverage.assert_coverage(100)
