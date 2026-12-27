"""Minimal live CHI memory peer for one basic MMIO read.

The peer is stimulus infrastructure, not an oracle. Its flit layout follows the
public port packing in LinkMonitor and LCredit2Decoupled. The caller supplies
the independently derived response bytes.
"""

from dataclasses import dataclass


TX_REQ_PREFIX = "io_lcreditCHI_tx_req"
RX_RSP_PREFIX = "io_lcreditCHI_rx_rsp"
RX_DAT_PREFIX = "io_lcreditCHI_rx_dat"


def _odd_byte_parity(payload):
    parity = 0
    for lane in range(32):
        byte = (payload >> (8 * lane)) & 0xFF
        parity |= (1 ^ (byte.bit_count() & 1)) << lane
    return parity


@dataclass(frozen=True)
class CapturedMMIORequest:
    txn_id: int
    source_id: int
    opcode: int
    size: int
    address: int
    flit: int


class BasicChiReadPeer:
    """Return one ReadReceipt and one CompData beat for the first TX request."""

    def __init__(self, write, read, *, payload):
        if type(payload) is not int or not 0 <= payload < 1 << 256:
            raise ValueError("payload requires a 256-bit unsigned integer")
        self._write = write
        self._read = read
        self._payload = payload
        self._cycle = 0
        self._started = False
        self._request = None
        self._response_due = None
        self._data_due = None
        self._rsp_sent_cycle = None
        self._sent_rsp = False
        self._sent_data = False
        self._rsp_credit_seen = False
        self._data_credit_seen = False

    @property
    def request(self):
        return self._request

    def start_writes(self):
        if self._started:
            raise RuntimeError("CHI read peer was already started")
        self._started = True
        return {
            "io_lcreditCHI_rxsactive": 1,
            "io_lcreditCHI_syscoack": 1,
            "io_lcreditCHI_tx_linkactiveack": 1,
            "io_lcreditCHI_rx_linkactivereq": 1,
            "io_lcreditCHI_tx_req_lcrdv": 1,
            f"{RX_RSP_PREFIX}_flitpend": 0,
            f"{RX_RSP_PREFIX}_flitv": 0,
            f"{RX_RSP_PREFIX}_flit": 0,
            f"{RX_DAT_PREFIX}_flitpend": 0,
            f"{RX_DAT_PREFIX}_flitv": 0,
            f"{RX_DAT_PREFIX}_flit": 0,
        }

    def _capture_request(self, word):
        if self._read(f"{TX_REQ_PREFIX}_flitv") != 1:
            return
        if self._request is not None:
            raise AssertionError("CHI read peer observed a second TX request")
        request = CapturedMMIORequest(
            txn_id=(word >> 26) & 0xFFF,
            source_id=(word >> 15) & 0x7FF,
            opcode=(word >> 62) & 0x7F,
            size=(word >> 69) & 0x7,
            address=(word >> 72) & ((1 << 48) - 1),
            flit=word,
        )
        self._request = request
        self._response_due = self._cycle + 6
        self._data_due = self._cycle + 10

    def prepare_cycle(self):
        if not self._started:
            raise RuntimeError("CHI read peer is not started")
        self._cycle += 1
        if not self._sent_rsp:
            self._rsp_credit_seen |= self._read(f"{RX_RSP_PREFIX}_lcrdv") == 1
        if not self._sent_data:
            self._data_credit_seen |= self._read(f"{RX_DAT_PREFIX}_lcrdv") == 1

        if self._request is None:
            self._capture_request(self._read(f"{TX_REQ_PREFIX}_flit"))
        else:
            if self._read(f"{TX_REQ_PREFIX}_flitv") == 1:
                raise AssertionError("CHI read peer observed a repeated TX request")

        rsp_valid = 0
        data_valid = 0
        rsp_flit = 0
        data_flit = 0
        if self._request is not None:
            target = (self._request.source_id << 4) & ((1 << 26) - 1)
            endpoint = target | (2 << 15) | (self._request.txn_id << 26)
            if (
                not self._sent_rsp
                and self._cycle >= self._response_due
                and self._rsp_credit_seen
            ):
                rsp_valid = 1
                rsp_flit = endpoint | (8 << 38)
                self._sent_rsp = True
                self._rsp_sent_cycle = self._cycle
            if (
                self._sent_rsp
                and self._cycle > self._rsp_sent_cycle
                and not self._sent_data
                and self._cycle >= self._data_due
                and self._data_credit_seen
            ):
                segment = 2 * ((self._request.address % 64) // 32)
                data_valid = 1
                data_flit = (
                    endpoint
                    | (2 << 38)
                    | (4 << 49)
                    | (2 << 55)
                    | (segment << 77)
                    | (segment << 79)
                    | (0xFFFFFFFF << 98)
                    | (self._payload << 130)
                    | (_odd_byte_parity(self._payload) << 386)
                )
                self._sent_data = True

        # A few pulses establish the TX request credit after link activation.
        tx_credit = int(self._request is None and self._cycle <= 3)
        return {
            "io_lcreditCHI_rxsactive": 1,
            "io_lcreditCHI_syscoack": 1,
            "io_lcreditCHI_tx_linkactiveack": 1,
            "io_lcreditCHI_rx_linkactivereq": 1,
            "io_lcreditCHI_tx_req_lcrdv": tx_credit,
            f"{RX_RSP_PREFIX}_flitpend": rsp_valid,
            f"{RX_RSP_PREFIX}_flitv": rsp_valid,
            f"{RX_RSP_PREFIX}_flit": rsp_flit,
            f"{RX_DAT_PREFIX}_flitpend": data_valid,
            f"{RX_DAT_PREFIX}_flitv": data_valid,
            f"{RX_DAT_PREFIX}_flit": data_flit,
        }

    def check_completed(self):
        if self._request is None:
            raise AssertionError("CHI read peer did not observe a TX request")
        if not self._sent_rsp or not self._sent_data:
            raise AssertionError(
                "CHI read peer did not complete its response: "
                f"receipt={self._sent_rsp}, data={self._sent_data}"
            )
