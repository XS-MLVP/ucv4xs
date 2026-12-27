"""Drive the frozen external DCache/ICache history and a credited CHI peer."""

from suites.cache.l2.testbenches.l2top.model import dcache_store_after_zero_fill
from suites.cache.l2.testbenches.l2top.transactions import CHI_TXN_ID_MASK, CHI_TXN_ID_SHIFT, PEER_DAT, trunk_acquire_fields, trunk_get_fields


class TrunkGetDriver:
    """Drive stable inputs until the ledger sees the corresponding transfer."""

    RESET_EDGES = 12
    ACQUIRE_EDGE = RESET_EDGES + 1050
    _LANE = "auto_inner_l1_l2_fabric_in_"

    def __init__(self, ledger):
        self.ledger = ledger
        self.store = dcache_store_after_zero_fill()

    @classmethod
    def fields(cls, lane, channel, values):
        return {f"{cls._LANE}{lane}_{channel}_bits_{name}": value
                for name, value in values.items()}

    @staticmethod
    def reset_inputs(dut):
        port = dut.GetXPort()
        initial = {name: 0 for name in port.GetKeys()
                   if name != "clock" and port.Get(name).IsInIO()}
        initial.update(reset=1, io_dft_reset_lgc_rst_n=1)
        return {0: initial, 6: {"reset": 0}}

    def prepare(self, edge, read):
        if edge < self.RESET_EDGES:
            return {}
        ledger = self.ledger
        lane0, lane2 = f"{self._LANE}0_", f"{self._LANE}2_"
        tx_link = read("io_chi_tx_linkactivereq")
        pins = {
            "io_chi_rx_linkactivereq": 1,
            "io_chi_rxsactive": 1,
            "io_chi_tx_linkactiveack": tx_link,
            "io_chi_syscoack": read("io_chi_syscoreq"),
            "io_chi_tx_req_lcrdv": int(tx_link and ledger.credits["tx_req"] < 4),
            "io_chi_tx_rsp_lcrdv": int(tx_link and ledger.credits["tx_rsp"] < 4),
            lane0 + "d_ready": 1,
            lane2 + "d_ready": 1,
        }

        acquire = edge >= self.ACQUIRE_EDGE and ledger.acquire is None
        pins[lane0 + "a_valid"] = int(acquire)
        if acquire:
            pins.update(self.fields(0, "a", trunk_acquire_fields(ledger.address)))

        ack = len(ledger.grants) == 2 and ledger.grant_ack is None
        pins[lane0 + "e_valid"] = int(ack)
        if ack:
            pins.update(self.fields(0, "e", {"sink": ledger.grant_sink}))

        get = ledger.grant_ack is not None and edge >= ledger.grant_ack + 20 and ledger.get is None
        pins[lane2 + "a_valid"] = int(get)
        if get:
            pins.update(self.fields(2, "a", trunk_get_fields(ledger.address)))

        waiting_for_b = ledger.get is not None and ledger.b_accept is None
        pins[lane0 + "b_ready"] = int(not waiting_for_b or len(ledger.b_valid) >= ledger.hold)

        beat = len(ledger.c_data)
        reply = ledger.b_accept is not None and edge >= ledger.b_accept + 12 and beat < 2
        pins[lane0 + "c_valid"] = int(reply)
        if reply:
            pins.update(self.fields(0, "c", dict(
                opcode=5, param=0, size=6, source=17, address=ledger.address,
                data=self.store[beat], corrupt=0,
            )))

        pins.update(self.comp_data(edge, read))
        return pins

    def comp_data(self, edge, read):
        ledger = self.ledger
        beat = len(ledger.chi_data.completed_beats)
        pending = ledger.req is not None and beat < 2
        word = 0
        if pending:
            req_edge, requester, txn = ledger.req
            if edge >= req_edge + 6 + beat and ledger.credits["rx_dat"] and read("io_chi_rx_linkactiveack"):
                # Keep opcode, responder and home IDs, DBID, DataID, byte enables
                # and poison from the approved peer. Substitute the zero fill and parity.
                template = PEER_DAT[beat]
                mask = (0x7ff << 4) | CHI_TXN_ID_MASK | (((1 << 288) - 1) << 130)
                word = ((template & ~mask) | (requester << 4) | (txn << CHI_TXN_ID_SHIFT)
                        | (0xffffffff << 386))
        return {"io_chi_rx_dat_flitpend": int(pending),
                "io_chi_rx_dat_flitv": int(bool(word)), "io_chi_rx_dat_flit": word}
