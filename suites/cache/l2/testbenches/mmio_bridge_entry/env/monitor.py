"""Freeze all public channels at the stable pre-edge and post-edge phases."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from toffee import RisingEdge

from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    CreditQuery,
    Handshake,
    Outputs,
    Response,
    TxData,
    TxRequest,
)

from .bundle import PORTS


@dataclass(frozen=True)
class Sample:
    pins: Mapping[str, int]

    def accepted(self):
        if self.pins["reset"]:
            return frozenset()
        channels = {
            Handshake.REQUEST: "io_req",
            Handshake.TX_REQUEST: "io_chi_tx_req",
            Handshake.TX_DATA: "io_chi_tx_dat",
            Handshake.RX_DATA: "io_chi_rx_dat",
            Handshake.RESPONSE: "io_resp",
        }
        return frozenset(
            event
            for event, channel in channels.items()
            if (
                self.pins[channel + "_valid"]
                and self.pins[channel + "_ready"]
            )
        )

    def outputs(self):
        pin = self.pins.__getitem__
        req = "io_chi_tx_req_bits_"
        dat = "io_chi_tx_dat_bits_"
        resp = "io_resp_bits_"
        is_read = bool(pin("io_isRead"))
        return Outputs(
            request_ready=bool(pin("io_req_ready")),
            rx_data_ready=bool(pin("io_chi_rx_dat_ready")),
            waiting_for_receipt=bool(pin("io_waitOnReadReceipt")),
            is_read=is_read,
            tx_request=TxRequest(
                txn_id=pin(req + "txnID"),
                opcode=pin(req + "opcode"),
                size=pin(req + "size"),
                address=pin(req + "addr"),
                allow_retry=bool(pin(req + "allowRetry")),
                order=pin(req + "order"),
                credit_type=pin(req + "pCrdType"),
                device=bool(pin(req + "memAttr_device")),
                ewa=bool(pin(req + "memAttr_ewa")),
            ) if pin("io_chi_tx_req_valid") else None,
            tx_data=TxData(
                target=pin(dat + "tgtID"),
                txn_id=pin(dat + "txnID"),
                error=pin(dat + "respErr"),
                cc_id=pin(dat + "ccID"),
                data_id=pin(dat + "dataID"),
                trace=bool(pin(dat + "traceTag")),
                byte_enable=pin(dat + "be"),
                data=pin(dat + "data"),
                data_check=pin(dat + "dataCheck"),
                poison=pin(dat + "poison"),
            ) if pin("io_chi_tx_dat_valid") else None,
            response=Response(
                opcode=pin(resp + "opcode"),
                size=pin(resp + "size"),
                source=pin(resp + "source"),
                denied=bool(pin(resp + "denied")),
                data=pin(resp + "data") if is_read else None,
                corrupt=bool(pin(resp + "corrupt")),
            ) if pin("io_resp_valid") else None,
            credit_query=CreditQuery(
                credit_type=pin("io_pCrd_query_bits_pCrdType"),
                source=pin("io_pCrd_query_bits_srcID"),
            ) if pin("io_pCrd_query_valid") else None,
        )


class EdgeMonitor:
    """Capture one complete immutable image for all channels at an edge.

    A separate ReadyValidMonitor per channel would either race on the same
    advancing clock or hand checkers and coverage different samples. This
    passive helper is therefore called by the one Execution driver path.
    """

    def __init__(self, ports):
        self._ports = ports
        self.clock = ports["clock"]

    def _capture(self):
        values = self._ports.sample()
        return Sample(
            MappingProxyType({
                name: int(values[name])
                for name in PORTS
            })
        )

    def before_rise(self):
        """Called after CombStable and before the single Execution advances."""
        return self._capture()

    async def after_rise(self):
        """Use a one-shot SDK trigger: no subscription can advance idle edges."""
        event = await RisingEdge(self.clock)
        return event, self._capture()
