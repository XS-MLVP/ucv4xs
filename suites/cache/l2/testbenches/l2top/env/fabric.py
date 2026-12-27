"""Live TL routing peers and sideband operations for the registered L2Top."""

from ..checker import bind_same_set_comp_data
from ..transactions import PEER_DAT
from .mmio_bridge import OrderedMmioOverlapDriver


def drive_sideband(dut, hart, ack):
    dut.io_hartId_fromTile.AsImmWrite()
    dut.io_msiAck_fromCore.AsImmWrite()
    dut.io_hartId_fromTile.value = hart
    dut.io_msiAck_fromCore.value = ack


def read_sideband(dut, port):
    """Read a single observed output at the caller's scheduled phase."""
    signal = dut.GetXPort().Get(port)
    if signal is None or signal.IsInIO():
        raise ValueError(f"not an L2Top output: {port}")
    return int(signal.value)


def _drive_fields(pins, prefix, fields):
    for name, value in fields.items():
        pins[prefix + name].ImmSet(value)


def _xbar_signal_map(dut):
    prefix = "L2TopDut_top.L2Top.inner_xbar."
    registered = set(dut.GetInternalSignalList(prefix=prefix))
    names = (
        "auto_in_0_a_valid", "auto_in_0_a_ready",
        "auto_in_0_a_bits_opcode", "auto_in_0_a_bits_param",
        "auto_in_0_a_bits_size", "auto_in_0_a_bits_source",
        "auto_in_0_a_bits_address", "auto_in_0_a_bits_user_memBackType_MM",
        "auto_in_0_a_bits_user_memPageType_NC", "auto_in_0_a_bits_mask",
        "auto_in_0_a_bits_data", "auto_in_0_a_bits_corrupt",
        "auto_in_1_a_valid", "auto_in_1_a_ready", "auto_in_1_a_bits_source",
        "auto_in_1_a_bits_address", "auto_in_1_a_bits_user_memBackType_MM",
        "auto_in_1_a_bits_user_memPageType_NC",
    )
    for route in range(3):
        names += tuple(
            f"auto_out_{route}_a_{field}"
            for field in ("valid", "ready", "bits_source", "bits_address")
        )
    missing = [name for name in names if prefix + name not in registered]
    assert not missing, ("missing xbar signals", missing)
    return {name: dut.GetInternalSignal(prefix + name) for name in names}


class _BuffersPeer:
    """Serial public-buffer requests with legal RERI, out1 and CHI replies."""

    def __init__(self, dut, requests):
        self.dut = dut
        port = dut.GetXPort()
        self.port_pins = {name: getattr(dut, name) for name in port.GetKeys()}
        self.pins = {
            name: pin for name, pin in self.port_pins.items()
            if name != "clock" and pin.IsInIO()
        }
        self.requests = tuple(requests)
        self.xbar = _xbar_signal_map(dut)
        self.xbar_in = {}
        self.xbar_out = {}
        prefix = "L2TopDut_top.L2Top.inner_l2cache.auto_mmioBridge_mmio_in_a_"
        self.bridge_a = {
            name: dut.GetInternalSignal(prefix + name)
            for name in ("valid", "ready", "bits_source", "bits_address",
                         "bits_user_memBackType_MM", "bits_user_memPageType_NC")
        }
        missing = [name for name, pin in self.bridge_a.items() if pin is None]
        if missing:
            raise ValueError(f"missing MMIO bridge A signals: {missing}")
        self.bridge_requests = []
        self.out1_a_sources = []
        self.out1_d_sources = []
        self.responses = []
        self.backpressured = False
        self.stalled = False
        self.stall_left = 0
        self.index = 0
        self.accepted = False
        self.out1_pending = None
        self.tx_req_credit_due = False
        self.tx_rsp_credit_due = False
        self.initial_credit_sent = False
        self.dat_credit = 0
        self.rsp_credit = 0
        self.pending_dat = None
        self.pending_rsp = None
        self.dat_age = 0
        self.rsp_age = 0

    def run(self, max_cycles=2000):
        dut = self.dut
        pins = self.pins
        all_pins = self.port_pins
        for pin in pins.values():
            pin.ImmSet(0)
        pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
        pins["reset"].ImmSet(1)
        dut.Step(6)
        pins["reset"].ImmSet(0)
        dut.Step(6)
        quiet = 0
        for _ in range(max_cycles):
            if (not self.initial_credit_sent
                    and int(all_pins["io_chi_tx_linkactivereq"].value)
                    and int(pins["io_chi_tx_linkactiveack"].value)):
                self.tx_req_credit_due = True
                self.initial_credit_sent = True
            self.dat_credit += int(all_pins["io_chi_rx_dat_lcrdv"].value)
            self.rsp_credit += int(all_pins["io_chi_rx_rsp_lcrdv"].value)
            if int(all_pins["io_chi_tx_rsp_flitv"].value):
                self.tx_rsp_credit_due = True
            pins["io_chi_rx_linkactivereq"].ImmSet(1)
            pins["io_chi_rxsactive"].ImmSet(1)
            pins["io_chi_tx_linkactiveack"].ImmSet(int(all_pins["io_chi_tx_linkactivereq"].value))
            pins["io_chi_syscoack"].ImmSet(int(all_pins["io_chi_syscoreq"].value))
            pins["io_chi_tx_req_lcrdv"].ImmSet(int(self.tx_req_credit_due))
            pins["io_chi_tx_rsp_lcrdv"].ImmSet(int(self.tx_rsp_credit_due))
            self.tx_req_credit_due = False
            self.tx_rsp_credit_due = False

            request = self.requests[self.index] if self.index < len(self.requests) else None
            offering = request is not None and not self.accepted
            pins["auto_inner_buffers_in_a_valid"].ImmSet(int(offering))
            if offering:
                _drive_fields(pins, "auto_inner_buffers_in_a_bits_", {
                    "opcode": 4, "param": 0, "size": 3, "source": request["source"],
                    "address": request["address"],
                    "user_memBackType_MM": request["mm"],
                    "user_memPageType_NC": request["nc"],
                    "mask": 0xFF, "data": 0, "corrupt": 0,
                })
            pins["auto_inner_buffers_out_a_ready"].ImmSet(1)

            out1_d_driven = self.out1_pending is not None
            pins["auto_inner_buffers_out_d_valid"].ImmSet(int(out1_d_driven))
            if out1_d_driven:
                _drive_fields(pins, "auto_inner_buffers_out_d_bits_", {
                    "opcode": 1, "param": 0, "size": self.out1_pending["size"],
                    "source": self.out1_pending["source"], "sink": 0,
                    "denied": 0, "data": self.out1_pending["data"], "corrupt": 0,
                })

            dat_flitv = False
            rsp_flitv = False
            if self.pending_dat is not None:
                pins["io_chi_rx_dat_flitpend"].ImmSet(1)
                if self.dat_age >= 1 and self.dat_credit > 0:
                    pins["io_chi_rx_dat_flitv"].ImmSet(1)
                    pins["io_chi_rx_dat_flit"].ImmSet(self.pending_dat)
                    dat_flitv = True
                    self.dat_credit -= 1
                else:
                    pins["io_chi_rx_dat_flitv"].ImmSet(0)
                    pins["io_chi_rx_dat_flit"].ImmSet(0)
                self.dat_age += 1
            else:
                pins["io_chi_rx_dat_flitpend"].ImmSet(0)
                pins["io_chi_rx_dat_flitv"].ImmSet(0)
                pins["io_chi_rx_dat_flit"].ImmSet(0)

            if self.pending_dat is None and self.pending_rsp is not None:
                pins["io_chi_rx_rsp_flitpend"].ImmSet(1)
                if self.rsp_age >= 1 and self.rsp_credit > 0:
                    pins["io_chi_rx_rsp_flitv"].ImmSet(1)
                    pins["io_chi_rx_rsp_flit"].ImmSet(self.pending_rsp)
                    rsp_flitv = True
                    self.rsp_credit -= 1
                else:
                    pins["io_chi_rx_rsp_flitv"].ImmSet(0)
                    pins["io_chi_rx_rsp_flit"].ImmSet(0)
                self.rsp_age += 1
            else:
                pins["io_chi_rx_rsp_flitpend"].ImmSet(0)
                pins["io_chi_rx_rsp_flitv"].ImmSet(0)
                pins["io_chi_rx_rsp_flit"].ImmSet(0)

            if int(all_pins["auto_inner_buffers_in_d_valid"].value) and not self.stalled:
                self.stall_left = 2
                self.stalled = True
                self.backpressured = True
            d_ready = self.stall_left == 0
            if self.stall_left:
                self.stall_left -= 1
            pins["auto_inner_buffers_in_d_ready"].ImmSet(int(d_ready))
            dut.RefreshComb()

            if int(self.bridge_a["valid"].value) and int(self.bridge_a["ready"].value):
                self.bridge_requests.append(tuple(
                    int(self.bridge_a["bits_" + field].value)
                    for field in ("source", "address", "user_memBackType_MM",
                                  "user_memPageType_NC")
                ))
            if (request is not None and not self.accepted
                    and int(pins["auto_inner_buffers_in_a_valid"].value)
                    and int(all_pins["auto_inner_buffers_in_a_ready"].value)):
                self.accepted = True
            if (int(self.xbar["auto_in_1_a_valid"].value)
                    and int(self.xbar["auto_in_1_a_ready"].value)):
                source = int(self.xbar["auto_in_1_a_bits_source"].value)
                self.xbar_in[source] = (
                    int(self.xbar["auto_in_1_a_bits_user_memBackType_MM"].value),
                    int(self.xbar["auto_in_1_a_bits_user_memPageType_NC"].value),
                )
            for route in range(3):
                if (int(self.xbar[f"auto_out_{route}_a_valid"].value)
                        and int(self.xbar[f"auto_out_{route}_a_ready"].value)):
                    source = int(self.xbar[f"auto_out_{route}_a_bits_source"].value)
                    self.xbar_out[source] = (
                        route, source,
                        int(self.xbar[f"auto_out_{route}_a_bits_address"].value),
                    )
            if int(all_pins["auto_inner_buffers_out_a_valid"].value):
                source = int(all_pins["auto_inner_buffers_out_a_bits_source"].value)
                self.out1_a_sources.append(source)
                if self.out1_pending is None:
                    self.out1_pending = dict(
                        source=source,
                        size=int(all_pins["auto_inner_buffers_out_a_bits_size"].value),
                        data=0x8000000000000000 | source,
                    )
            if (int(all_pins["io_chi_tx_req_flitv"].value)
                    and self.pending_dat is None and self.pending_rsp is None):
                word = int(all_pins["io_chi_tx_req_flit"].value)
                txn = (word >> 26) & 0xFFF
                address = (word >> 72) & ((1 << 48) - 1)
                identity = (2 << 15) | (txn << 26)
                self.pending_dat = OrderedMmioOverlapDriver._comp_data(identity, address)
                self.pending_rsp = identity | (8 << 38)
                self.dat_age = 0
                self.rsp_age = 0
                self.tx_req_credit_due = True
            if (out1_d_driven
                    and int(all_pins["auto_inner_buffers_out_d_ready"].value)):
                self.out1_d_sources.append(self.out1_pending["source"])
                self.out1_pending = None
            response_handshake = (
                int(all_pins["auto_inner_buffers_in_d_valid"].value) and d_ready
            )
            if response_handshake:
                self.responses.append(int(all_pins["auto_inner_buffers_in_d_bits_source"].value))
            if dat_flitv:
                self.pending_dat = None
            if rsp_flitv:
                self.pending_rsp = None
            dut.Step(1)
            if self.accepted and response_handshake:
                self.index += 1
                self.accepted = False
                quiet = 0
            else:
                quiet += 1
            if self.index == len(self.requests) and quiet >= 6:
                break
        return self


class _HintPeer:
    """Drive serial DCache AcquireBlock requests and complete their CHI fills."""

    def __init__(self, dut, requests):
        self.dut = dut
        port = dut.GetXPort()
        self.port_pins = {name: getattr(dut, name) for name in port.GetKeys()}
        self.pins = {
            name: pin for name, pin in self.port_pins.items()
            if name != "clock" and pin.IsInIO()
        }
        self.requests = tuple(requests)
        prefix = "L2TopDut_top.L2Top.inner_l2cache."
        names = (
            "io_l2_hint_0_valid", "io_l2_hint_0_bits_sourceId",
            "io_l2_hint_0_bits_isKeyword", "io_l2_hint_1_valid",
            "io_l2_hint_1_bits_sourceId", "io_l2_hint_1_bits_isKeyword",
        )
        registered = set(dut.GetInternalSignalList(prefix=prefix))
        assert all(prefix + name in registered for name in names), "missing hint signals"
        self.internal = {name: dut.GetInternalSignal(prefix + name) for name in names}
        self.index = 0
        self.accepted = False
        self.d_count = 0
        self.e_pending = False
        self.e_sink = 0
        self.gap = 0
        self.tx_req_credit_due = False
        self.tx_rsp_credit_due = False
        self.initial_credit_sent = False
        self.dat_credit = 0
        self.pending_dats = []
        self.dat_age = 0
        self.chi_requested = False
        self.prev_txreq = False
        self.pass_expected = []
        self.pass_actual = []
        self.trunc_expected = []
        self.trunc_actual = []
        self.valid_by_lane = [False, False]
        self.low_by_lane = [set(), set()]
        self.high_nonzero = [False, False]
        self.keyword_by_lane = [set(), set()]
        self.completed = []
        self.chi_requests = []
        self.d_beats = []

    def _capture_hint(self, cycle):
        for lane in range(2):
            iv = int(self.internal[f"io_l2_hint_{lane}_valid"].value)
            isrc = int(self.internal[f"io_l2_hint_{lane}_bits_sourceId"].value)
            ikw = int(self.internal[f"io_l2_hint_{lane}_bits_isKeyword"].value)
            ov = int(self.port_pins[f"io_l2_hint_{lane}_valid"].value)
            osrc = int(self.port_pins[f"io_l2_hint_{lane}_bits_sourceId"].value)
            okw = int(self.port_pins[f"io_l2_hint_{lane}_bits_isKeyword"].value)
            self.pass_expected.append((cycle, lane, iv, ikw))
            self.pass_actual.append((cycle, lane, ov, okw))
            self.trunc_expected.append((cycle, lane, isrc & 0xF))
            self.trunc_actual.append((cycle, lane, osrc))
            if iv:
                self.valid_by_lane[lane] = True
                self.low_by_lane[lane].add(isrc & 0xF)
                self.high_nonzero[lane] |= bool(isrc >> 4)
                self.keyword_by_lane[lane].add(ikw)

    def run(self, max_cycles=1600):
        dut = self.dut
        pins = self.pins
        all_pins = self.port_pins
        for pin in pins.values():
            pin.ImmSet(0)
        pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
        pins["reset"].ImmSet(1)
        dut.Step(6)
        pins["reset"].ImmSet(0)
        dut.Step(6)

        quiet = 0
        base = "auto_inner_l1_l2_fabric_in_"
        for cycle in range(max_cycles):
            if (not self.initial_credit_sent
                    and int(all_pins["io_chi_tx_linkactivereq"].value)
                    and int(pins["io_chi_tx_linkactiveack"].value)):
                self.tx_req_credit_due = True
                self.initial_credit_sent = True
            self.dat_credit += int(all_pins["io_chi_rx_dat_lcrdv"].value)
            if int(all_pins["io_chi_tx_rsp_flitv"].value):
                self.tx_rsp_credit_due = True
            pins["io_chi_rx_linkactivereq"].ImmSet(1)
            pins["io_chi_rxsactive"].ImmSet(1)
            pins["io_chi_tx_linkactiveack"].ImmSet(int(all_pins["io_chi_tx_linkactivereq"].value))
            pins["io_chi_syscoack"].ImmSet(int(all_pins["io_chi_syscoreq"].value))
            pins["io_chi_tx_req_lcrdv"].ImmSet(int(self.tx_req_credit_due))
            pins["io_chi_tx_rsp_lcrdv"].ImmSet(int(self.tx_rsp_credit_due))
            self.tx_req_credit_due = False
            self.tx_rsp_credit_due = False

            for lane in (0, 1):
                pins[f"{base}{lane}_a_valid"].ImmSet(0)
                pins[f"{base}{lane}_b_ready"].ImmSet(1)
                pins[f"{base}{lane}_d_ready"].ImmSet(1)
                pins[f"{base}{lane}_c_valid"].ImmSet(0)
                pins[f"{base}{lane}_e_valid"].ImmSet(0)

            request = (
                self.requests[self.index]
                if self.index < len(self.requests) and self.gap == 0 else None
            )
            offering = request is not None and not self.accepted and not self.e_pending
            if offering:
                lane = request["lane"]
                pins[f"{base}{lane}_a_valid"].ImmSet(1)
                for name, value in request["fields"].items():
                    pins[f"{base}{lane}_a_bits_{name}"].ImmSet(value)

            if self.e_pending:
                lane = request["lane"]
                pins[f"{base}{lane}_e_valid"].ImmSet(1)
                pins[f"{base}{lane}_e_bits_sink"].ImmSet(self.e_sink)

            dat_flitv = False
            if self.pending_dats:
                pins["io_chi_rx_dat_flitpend"].ImmSet(1)
                if self.dat_age >= 1 and self.dat_credit > 0:
                    pins["io_chi_rx_dat_flitv"].ImmSet(1)
                    pins["io_chi_rx_dat_flit"].ImmSet(self.pending_dats[0])
                    dat_flitv = True
                    self.dat_credit -= 1
                else:
                    pins["io_chi_rx_dat_flitv"].ImmSet(0)
                    pins["io_chi_rx_dat_flit"].ImmSet(0)
                self.dat_age += 1
            else:
                pins["io_chi_rx_dat_flitpend"].ImmSet(0)
                pins["io_chi_rx_dat_flitv"].ImmSet(0)
                pins["io_chi_rx_dat_flit"].ImmSet(0)

            dut.RefreshComb()
            self._capture_hint(cycle)

            if offering:
                lane = request["lane"]
                if (int(all_pins[f"{base}{lane}_a_valid"].value)
                        and int(all_pins[f"{base}{lane}_a_ready"].value)):
                    self.accepted = True

            txreq_now = int(all_pins["io_chi_tx_req_flitv"].value)
            if txreq_now and not self.prev_txreq:
                word = int(all_pins["io_chi_tx_req_flit"].value)
                requester = (word >> 15) & 0x7FF
                txn = (word >> 26) & 0xFFF
                address = (word >> 72) & ((1 << 48) - 1)
                payload = tuple(
                    int.from_bytes(bytes(
                        ((address + beat * 64 + byte * 3) & 0xFF)
                        for byte in range(32)
                    ), "little")
                    for beat in range(2)
                )
                self.pending_dats.extend(
                    bind_same_set_comp_data(
                        template, requester, txn, dbid=(self.index % 8) + 1,
                        payload=payload[beat],
                    )
                    for beat, template in enumerate(PEER_DAT)
                )
                self.dat_age = 0
                self.chi_requested = True
                self.chi_requests.append((cycle, requester, txn, address))
                self.tx_req_credit_due = True
            self.prev_txreq = bool(txreq_now)

            d_fire = False
            if request is not None and self.accepted:
                lane = request["lane"]
                d_fire = (
                    int(all_pins[f"{base}{lane}_d_valid"].value)
                    and int(all_pins[f"{base}{lane}_d_ready"].value)
                )
                if d_fire:
                    sink = int(all_pins[f"{base}{lane}_d_bits_sink"].value)
                    self.e_sink = sink if self.d_count == 0 else self.e_sink
                    self.d_count += 1
                    self.d_beats.append((cycle, lane, self.d_count - 1, sink))

            e_fire = False
            if request is not None and self.e_pending:
                lane = request["lane"]
                e_fire = (
                    int(all_pins[f"{base}{lane}_e_valid"].value)
                    and int(all_pins[f"{base}{lane}_e_ready"].value)
                )
            if dat_flitv:
                self.pending_dats.pop(0)
                self.dat_age = 0
            dut.Step(1)

            if d_fire and self.d_count == 2:
                self.e_pending = True
            if e_fire:
                self.completed.append((self.index, cycle, self.e_sink))
                self.index += 1
                self.accepted = False
                self.d_count = 0
                self.e_pending = False
                self.e_sink = 0
                self.chi_requested = False
                self.gap = 8
                quiet = 0
            elif self.gap:
                self.gap -= 1
                quiet += 1
            else:
                quiet += 1
            if self.index == len(self.requests) and quiet >= 20:
                break
        return self


def _internal(dut, prefix, names):
    registered = set(dut.GetInternalSignalList(prefix=prefix))
    missing = [name for name in names if prefix + name not in registered]
    assert not missing, ("missing internal observations", missing)
    return {name: dut.GetInternalSignal(prefix + name) for name in names}


class _XbarPeer:
    """Drive both xbar ingress ports and complete RERI/out1/CHI responses."""

    def __init__(self, dut, requests):
        self.dut = dut
        port = dut.GetXPort()
        self.all_pins = {name: getattr(dut, name) for name in port.GetKeys()}
        self.pins = {
            name: pin for name, pin in self.all_pins.items()
            if name != "clock" and pin.IsInIO()
        }
        self.requests = tuple(requests)
        prefix = "L2TopDut_top.L2Top.inner_xbar."
        names = (
            "auto_in_0_a_valid", "auto_in_0_a_ready", "auto_in_0_a_bits_source",
            "auto_in_0_a_bits_address", "auto_in_0_a_bits_opcode",
            "auto_in_0_a_bits_param", "auto_in_0_a_bits_size",
            "auto_in_0_a_bits_mask", "auto_in_0_a_bits_data",
            "auto_in_0_a_bits_corrupt", "auto_in_0_a_bits_user_memBackType_MM",
            "auto_in_0_a_bits_user_memPageType_NC",
            "auto_in_1_a_valid", "auto_in_1_a_ready", "auto_in_1_a_bits_source",
            "auto_in_1_a_bits_address", "auto_in_1_a_bits_opcode",
            "auto_in_1_a_bits_param", "auto_in_1_a_bits_size",
            "auto_in_1_a_bits_mask", "auto_in_1_a_bits_data",
            "auto_in_1_a_bits_corrupt", "auto_in_1_a_bits_user_memBackType_MM",
            "auto_in_1_a_bits_user_memPageType_NC",
        )
        for route in range(3):
            names += tuple(
                f"auto_out_{route}_a_{field}"
                for field in ("valid", "ready", "bits_source", "bits_address")
            )
        self.xbar = _internal(dut, prefix, names)
        self.index = 0
        self.accepted = False
        self.stalled = False
        self.stall_left = 0
        self.backpressured = False
        self.out1_hold = 0
        self.out1_pending = None
        self.tx_req_credit_due = False
        self.tx_rsp_credit_due = False
        self.initial_credit_sent = False
        self.dat_credit = 0
        self.rsp_credit = 0
        self.pending_dat = None
        self.pending_rsp = None
        self.dat_age = 0
        self.rsp_age = 0
        self.in_capture = {}
        self.out_capture = {}
        self.route_records = {0: [], 1: [], 2: []}
        self.responses = {0: [], 1: []}

    def run(self, max_cycles=1800):
        dut = self.dut
        pins = self.pins
        all_pins = self.all_pins
        for pin in pins.values():
            pin.ImmSet(0)
        pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
        pins["reset"].ImmSet(1)
        dut.Step(6)
        pins["reset"].ImmSet(0)
        dut.Step(6)

        quiet = 0
        for _ in range(max_cycles):
            if (not self.initial_credit_sent
                    and int(all_pins["io_chi_tx_linkactivereq"].value)
                    and int(pins["io_chi_tx_linkactiveack"].value)):
                self.tx_req_credit_due = True
                self.initial_credit_sent = True
            self.dat_credit += int(all_pins["io_chi_rx_dat_lcrdv"].value)
            self.rsp_credit += int(all_pins["io_chi_rx_rsp_lcrdv"].value)
            if int(all_pins["io_chi_tx_rsp_flitv"].value):
                self.tx_rsp_credit_due = True
            pins["io_chi_rx_linkactivereq"].ImmSet(1)
            pins["io_chi_rxsactive"].ImmSet(1)
            pins["io_chi_tx_linkactiveack"].ImmSet(int(all_pins["io_chi_tx_linkactivereq"].value))
            pins["io_chi_syscoack"].ImmSet(int(all_pins["io_chi_syscoreq"].value))
            pins["io_chi_tx_req_lcrdv"].ImmSet(int(self.tx_req_credit_due))
            pins["io_chi_tx_rsp_lcrdv"].ImmSet(int(self.tx_rsp_credit_due))
            self.tx_req_credit_due = False
            self.tx_rsp_credit_due = False

            request = self.requests[self.index] if self.index < len(self.requests) else None
            offering = request is not None and not self.accepted
            pins["auto_inner_i_mmio_buffer_in_a_valid"].ImmSet(0)
            pins["auto_inner_buffers_in_a_valid"].ImmSet(0)
            if offering:
                if request["ingress"] == 0:
                    pins["auto_inner_i_mmio_buffer_in_a_valid"].ImmSet(1)
                    pins["auto_inner_i_mmio_buffer_in_a_bits_param"].ImmSet(0)
                    pins["auto_inner_i_mmio_buffer_in_a_bits_address"].ImmSet(request["address"])
                    pins["auto_inner_i_mmio_buffer_in_a_bits_user_memBackType_MM"].ImmSet(1)
                    pins["auto_inner_i_mmio_buffer_in_a_bits_user_memPageType_NC"].ImmSet(0)
                    pins["auto_inner_i_mmio_buffer_in_a_bits_corrupt"].ImmSet(0)
                else:
                    pins["auto_inner_buffers_in_a_valid"].ImmSet(1)
                    pins["auto_inner_buffers_in_a_bits_opcode"].ImmSet(4)
                    pins["auto_inner_buffers_in_a_bits_param"].ImmSet(0)
                    pins["auto_inner_buffers_in_a_bits_size"].ImmSet(3)
                    pins["auto_inner_buffers_in_a_bits_source"].ImmSet(request["source"])
                    pins["auto_inner_buffers_in_a_bits_address"].ImmSet(request["address"])
                    pins["auto_inner_buffers_in_a_bits_user_memBackType_MM"].ImmSet(1)
                    pins["auto_inner_buffers_in_a_bits_user_memPageType_NC"].ImmSet(0)
                    pins["auto_inner_buffers_in_a_bits_mask"].ImmSet(0xFF)
                    pins["auto_inner_buffers_in_a_bits_data"].ImmSet(0)
                    pins["auto_inner_buffers_in_a_bits_corrupt"].ImmSet(0)

            pins["auto_inner_buffers_out_a_ready"].ImmSet(int(self.out1_hold == 0))
            out1_d_driven = self.out1_pending is not None
            pins["auto_inner_buffers_out_d_valid"].ImmSet(int(out1_d_driven))
            if out1_d_driven:
                for name, value in {
                    "opcode": 1, "param": 0, "size": 3,
                    "source": self.out1_pending["source"], "sink": 0,
                    "denied": 0, "data": 0, "corrupt": 0,
                }.items():
                    pins["auto_inner_buffers_out_d_bits_" + name].ImmSet(value)

            dat_flitv = False
            rsp_flitv = False
            if self.pending_dat is not None:
                pins["io_chi_rx_dat_flitpend"].ImmSet(1)
                if self.dat_age >= 1 and self.dat_credit > 0:
                    pins["io_chi_rx_dat_flitv"].ImmSet(1)
                    pins["io_chi_rx_dat_flit"].ImmSet(self.pending_dat)
                    dat_flitv = True
                    self.dat_credit -= 1
                else:
                    pins["io_chi_rx_dat_flitv"].ImmSet(0)
                    pins["io_chi_rx_dat_flit"].ImmSet(0)
                self.dat_age += 1
            else:
                pins["io_chi_rx_dat_flitpend"].ImmSet(0)
                pins["io_chi_rx_dat_flitv"].ImmSet(0)
                pins["io_chi_rx_dat_flit"].ImmSet(0)
            if self.pending_dat is None and self.pending_rsp is not None:
                pins["io_chi_rx_rsp_flitpend"].ImmSet(1)
                if self.rsp_age >= 1 and self.rsp_credit > 0:
                    pins["io_chi_rx_rsp_flitv"].ImmSet(1)
                    pins["io_chi_rx_rsp_flit"].ImmSet(self.pending_rsp)
                    rsp_flitv = True
                    self.rsp_credit -= 1
                else:
                    pins["io_chi_rx_rsp_flitv"].ImmSet(0)
                    pins["io_chi_rx_rsp_flit"].ImmSet(0)
                self.rsp_age += 1
            else:
                pins["io_chi_rx_rsp_flitpend"].ImmSet(0)
                pins["io_chi_rx_rsp_flitv"].ImmSet(0)
                pins["io_chi_rx_rsp_flit"].ImmSet(0)

            ingress = request["ingress"] if request is not None else 0
            d_valid_name = (
                "auto_inner_i_mmio_buffer_in_d_valid"
                if ingress == 0 else "auto_inner_buffers_in_d_valid"
            )
            if int(all_pins[d_valid_name].value) and not self.stalled:
                self.stall_left = 2
                self.stalled = True
                self.backpressured = True
            d_ready = self.stall_left == 0
            if self.stall_left:
                self.stall_left -= 1
            pins["auto_inner_i_mmio_buffer_in_d_ready"].ImmSet(int(d_ready))
            pins["auto_inner_buffers_in_d_ready"].ImmSet(int(d_ready))
            dut.RefreshComb()

            if (request is not None and not self.accepted
                    and offering):
                if request["ingress"] == 0:
                    fired = (
                        int(all_pins["auto_inner_i_mmio_buffer_in_a_valid"].value)
                        and int(all_pins["auto_inner_i_mmio_buffer_in_a_ready"].value)
                    )
                else:
                    fired = (
                        int(all_pins["auto_inner_buffers_in_a_valid"].value)
                        and int(all_pins["auto_inner_buffers_in_a_ready"].value)
                    )
                if fired:
                    self.accepted = True
                    if request["route"] == 1:
                        self.out1_hold = 5

            for in_port in (0, 1):
                if (int(self.xbar[f"auto_in_{in_port}_a_valid"].value)
                        and int(self.xbar[f"auto_in_{in_port}_a_ready"].value)):
                    self.in_capture[self.index] = (
                        in_port,
                        int(self.xbar[f"auto_in_{in_port}_a_bits_source"].value),
                        int(self.xbar[f"auto_in_{in_port}_a_bits_address"].value),
                    )
            routed = None
            for route in range(3):
                xvalid = int(self.xbar[f"auto_out_{route}_a_valid"].value)
                xready = int(self.xbar[f"auto_out_{route}_a_ready"].value)
                if xvalid and not xready:
                    self.backpressured = True
                if xvalid and xready:
                    assert routed is None, ("xbar request hit multiple egresses", self.index)
                    routed = (
                        route,
                        int(self.xbar[f"auto_out_{route}_a_bits_source"].value),
                        int(self.xbar[f"auto_out_{route}_a_bits_address"].value),
                    )
            if routed is not None:
                route, out_source, out_address = routed
                self.out_capture[self.index] = routed
                self.route_records[route].append((request["ingress"], out_source, out_address))

            if (int(all_pins["auto_inner_buffers_out_a_valid"].value)
                    and int(pins["auto_inner_buffers_out_a_ready"].value)):
                source = int(all_pins["auto_inner_buffers_out_a_bits_source"].value)
                if self.out1_pending is None:
                    self.out1_pending = dict(source=source, size=3)
            if (int(all_pins["io_chi_tx_req_flitv"].value)
                    and self.pending_dat is None and self.pending_rsp is None):
                word = int(all_pins["io_chi_tx_req_flit"].value)
                txn = (word >> 26) & 0xFFF
                address = (word >> 72) & ((1 << 48) - 1)
                identity = (2 << 15) | (txn << 26)
                self.pending_dat = OrderedMmioOverlapDriver._comp_data(identity, address)
                self.pending_rsp = identity | (8 << 38)
                self.dat_age = 0
                self.rsp_age = 0
                self.tx_req_credit_due = True
            if out1_d_driven and int(all_pins["auto_inner_buffers_out_d_ready"].value):
                self.out1_pending = None

            d_valid = int(all_pins[d_valid_name].value)
            response_handshake = bool(d_valid and d_ready)
            if response_handshake:
                source = int(all_pins[
                    "auto_inner_i_mmio_buffer_in_d_bits_source"
                    if ingress == 0 else "auto_inner_buffers_in_d_bits_source"
                ].value)
                opcode = int(all_pins[
                    "auto_inner_i_mmio_buffer_in_d_bits_opcode"
                    if ingress == 0 else "auto_inner_buffers_in_d_bits_opcode"
                ].value)
                self.responses[ingress].append((source, opcode))

            if dat_flitv:
                self.pending_dat = None
            if rsp_flitv:
                self.pending_rsp = None
            dut.Step(1)

            if self.out1_hold:
                self.out1_hold -= 1
            if self.accepted and response_handshake:
                self.index += 1
                self.accepted = False
                self.stalled = False
                self.stall_left = 0
                quiet = 0
            else:
                quiet += 1
            if self.index == len(self.requests) and quiet >= 6:
                break
        return self
