"""Low-level CHI wire harness for directed native CoupledL2 scenarios.

The harness owns no expected values. It only applies legal pin levels, advances
one falling-edge-to-falling-edge step at a time, and exposes immutable samples
for test-local independent checks.
"""

from __future__ import annotations

from dataclasses import dataclass


LINK = "io_lcreditCHI_"
RSP_PREFIX = f"{LINK}rx_rsp_"
DAT_PREFIX = f"{LINK}rx_dat_"
SNP_PREFIX = f"{LINK}rx_snp_"


def bits(word: int, start: int, width: int) -> int:
    return (word >> start) & ((1 << width) - 1)


def rx_rsp_flit(
    *,
    txn_id: int,
    opcode: int = 1,
    src_id: int = 0,
    tgt_id: int = 0,
    resp: int = 0,
    resp_err: int = 0,
    db_id: int = 0,
    pcrd_type: int = 0,
) -> int:
    """Pack a 73-bit peer response flit using the public LinkMonitor layout."""
    return (
        (tgt_id << 4)
        | (src_id << 15)
        | (txn_id << 26)
        | ((opcode & 0x1F) << 38)
        | ((resp_err & 0x3) << 43)
        | ((resp & 0x7) << 45)
        | ((db_id & 0xFFF) << 54)
        | ((pcrd_type & 0xF) << 66)
    )


def rx_dat_flit(
    *,
    txn_id: int,
    opcode: int = 4,
    src_id: int = 0,
    tgt_id: int = 0,
    home_nid: int = 0,
    resp: int = 0,
    resp_err: int = 0,
    db_id: int = 0,
    data_id: int = 0,
    be: int = 0xFFFFFFFF,
    data: int = 0,
    data_check: int | None = None,
    poison: int = 0,
) -> int:
    """Pack a 422-bit peer data flit, deriving odd byte parity when omitted."""
    if data_check is None:
        data_check = 0
        for lane in range(32):
            byte = (data >> (8 * lane)) & 0xFF
            data_check |= (1 ^ (byte.bit_count() & 1)) << lane
    return (
        (tgt_id << 4)
        | (src_id << 15)
        | (txn_id << 26)
        | ((home_nid & 0x7FF) << 38)
        | ((opcode & 0xF) << 49)
        | ((resp_err & 0x3) << 53)
        | ((resp & 0x7) << 55)
        | ((db_id & 0xFFF) << 65)
        | ((data_id & 0x3) << 79)
        | ((be & 0xFFFFFFFF) << 98)
        | ((data & ((1 << 256) - 1)) << 130)
        | ((data_check & 0xFFFFFFFF) << 386)
        | ((poison & 0xF) << 418)
    )


def rx_snp_flit(
    *,
    address: int,
    opcode: int = 6,
    txn_id: int = 1,
    src_id: int = 2,
    fwd_nid: int = 0,
    fwd_txn_id: int = 0,
) -> int:
    """Pack a 115-bit peer snoop flit using the public LinkMonitor layout."""
    return (
        (src_id & 0x7FF) << 4
        | (txn_id & 0xFFF) << 15
        | (fwd_nid & 0x7FF) << 27
        | (fwd_txn_id & 0xFFF) << 38
        | ((opcode & 0x1F) << 50)
        | ((address & ((1 << 45) - 1)) << 55)
    )


@dataclass(frozen=True)
class CycleSample:
    before: dict[str, int]
    after: dict[str, int]


class ChiWireHarness:
    """Apply inputs only at the low phase and sample named public/internal pins."""

    def __init__(self, dut):
        self.dut = dut
        self.port = dut.GetXPort()
        self._names = set(self.port.GetKeys())
        self._inputs = {
            name for name in self._names
            if name != "clock" and self.port.Get(name).IsInIO()
        }
        self._internal = {}

    @property
    def cycle(self):
        return self.dut.GetXClock().GetHalfTick() // 2

    def value(self, name: str) -> int:
        if name not in self._names:
            raise KeyError(f"unknown public pin: {name}")
        return int(self.port.Get(name).value)

    def bind_internal(self, paths: dict[str, str]) -> None:
        for label, path in paths.items():
            pin = self.dut.GetInternalSignal(path)
            if pin is None:
                raise KeyError(f"internal signal unavailable: {path}")
            self._internal[label] = pin

    def internal(self, label: str) -> int:
        try:
            return int(self._internal[label].value)
        except KeyError as error:
            raise KeyError(f"internal signal not bound: {label}") from error

    def internal_value(self, path: str) -> int:
        pin = self.dut.GetInternalSignal(path)
        if pin is None:
            raise KeyError(f"internal signal unavailable: {path}")
        return int(pin.value)

    def write(self, values: dict[str, int]) -> None:
        for name, value in values.items():
            if name not in self._inputs:
                raise KeyError(f"{name} is not a public input")
            if type(value) is not int or value < 0:
                raise ValueError(f"{name}: expected nonnegative integer")
            self.port.Get(name).ImmSet(value)

    def refresh(self) -> None:
        self.dut.RefreshComb()

    def tick(self, values: dict[str, int] | None = None,
             *sample_names: str,
             internal_names: tuple[str, ...] = ()) -> CycleSample:
        if values:
            self.write(values)
        self.refresh()
        before = {name: self.value(name) for name in sample_names}
        before.update({f"internal:{name}": self.internal(name) for name in internal_names})
        self.dut.Step(1)
        self.refresh()
        after = {name: self.value(name) for name in sample_names}
        after.update({f"internal:{name}": self.internal(name) for name in internal_names})
        return CycleSample(before, after)

    def step(self, values: dict[str, int] | None = None) -> None:
        if values:
            self.write(values)
        self.refresh()
        self.dut.Step(1)
        self.refresh()

    def reset_local(self, cycles: int = 4) -> None:
        if self.dut.GetXClock().GetHalfTick() != 0:
            raise AssertionError("local reset requires the parent_reset fixture at tick zero")
        self.write({"reset": 1})
        self.refresh()
        for _ in range(cycles):
            self.dut.Step(1)
        self.write({"reset": 0})
        self.refresh()


def l1_get_writes(request) -> dict[str, int]:
    """Return all public L1 A fields for an accepted L1Request shape."""
    prefix = f"auto_in_{request.lane}_a_"
    fields = (
        "opcode", "param", "size", "source", "address", "user_reqSource",
        "user_alias", "user_vaddr", "user_needHint", "echo_isKeyword", "corrupt",
    )
    values = {prefix + "bits_" + field: getattr(request, field) for field in fields}
    values[prefix + "valid"] = 1
    for lane in range(4):
        values[f"auto_in_{lane}_b_ready"] = 1
        values[f"auto_in_{lane}_c_valid"] = 0
        values[f"auto_in_{lane}_e_valid"] = 0
    return values


def accept_l1_request(harness: ChiWireHarness, request, *, timeout_cycles: int = 20) -> int:
    """Hold one L1 A offer through its first real acceptance edge."""
    writes = l1_get_writes(request)
    ready_name = f"auto_in_{request.lane}_a_ready"
    for cycle in range(timeout_cycles):
        sample = harness.tick(writes, ready_name)
        if sample.before[ready_name] == 1:
            harness.write({f"auto_in_{request.lane}_a_valid": 0})
            return cycle
    raise TimeoutError(f"L1 A lane {request.lane} was not accepted in {timeout_cycles} cycles")


def activate_chi_link(
    harness: ChiWireHarness,
    *,
    node_id: int,
    ack_delay: int = 0,
    timeout_cycles: int = 24,
) -> dict[str, object]:
    """Complete the observed link-active handshake with a bounded peer delay."""
    harness.write({"io_nodeID": node_id})
    # One edge after reset exposes the DUT's local active request.
    harness.step()
    observed_request = harness.value(f"{LINK}tx_linkactivereq")
    inactive_flitv = 0
    for _ in range(ack_delay):
        sample = harness.tick({}, f"{LINK}tx_req_flitv", f"{LINK}tx_rsp_flitv",
                              f"{LINK}tx_dat_flitv")
        inactive_flitv += sum(sample.before.values())
    harness.write({
        f"{LINK}rxsactive": 1,
        f"{LINK}syscoack": 1,
        f"{LINK}tx_linkactiveack": 1,
        f"{LINK}rx_linkactivereq": 1,
    })
    terminal = False
    rx_ack = 0
    tx_active = 0
    premature = 0
    for _ in range(timeout_cycles):
        sample = harness.tick({}, f"{LINK}tx_linkactivereq",
                              f"{LINK}tx_linkactiveack",
                              f"{LINK}rx_linkactivereq",
                              f"{LINK}rx_linkactiveack",
                              f"{LINK}txsactive",
                              f"{LINK}tx_req_flitv",
                              f"{LINK}tx_rsp_flitv",
                              f"{LINK}tx_dat_flitv")
        if not (sample.before[f"{LINK}rx_linkactiveack"] == 1):
            premature += sum(sample.before[name] for name in (
                f"{LINK}tx_req_flitv", f"{LINK}tx_rsp_flitv", f"{LINK}tx_dat_flitv",
            ))
        rx_ack |= sample.before[f"{LINK}rx_linkactiveack"]
        tx_active |= (
            sample.before[f"{LINK}tx_linkactivereq"]
            & sample.before[f"{LINK}tx_linkactiveack"]
        )
        if (
            sample.before[f"{LINK}tx_linkactivereq"] == 1
            and sample.before[f"{LINK}rx_linkactiveack"] == 1
        ):
            terminal = True
            break
    return {
        "request": observed_request,
        "inactive_flitv": inactive_flitv + premature,
        "rx_ack": rx_ack,
        "tx_active": tx_active,
        "terminal": terminal,
        "txsactive": harness.value(f"{LINK}txsactive"),
    }
