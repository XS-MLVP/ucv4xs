"""The single Tile-side writer for ordinary non-handshaked IRQ levels."""

from toffee import CombStable, SignalDriver

from suites.cache.l2.testbenches.l2top.coverage import IRQ_LANE_NAMES
from suites.cache.l2.testbenches.l2top.transactions import CHI_TXN_ID_MASK, CHI_TXN_ID_SHIFT, IrqLevels


class IrqDriver(SignalDriver):
    def __init__(self, signals, clock):
        super().__init__(signals, name="l2top IRQ driver")
        self._pins = signals
        self._clock = clock

    async def send(self, command: IrqLevels):
        if not isinstance(command, IrqLevels):
            raise TypeError("IRQ driver requires IrqLevels")
        tick = self._clock.GetHalfTick()
        for lane, pin in zip(IRQ_LANE_NAMES, self._pins, strict=True):
            pin.AsImmWrite()
            pin.value = int(lane in command.asserted)
        await CombStable()
        if self._clock.GetHalfTick() != tick:
            raise AssertionError("IRQ level transition was not sampled in its drive half-tick")



class ColdDriver(SignalDriver):
    """Drive one Tile command and a finite credit-controlled OpenLLC replay."""

    def __init__(self, pins):
        super().__init__(tuple(pins.values()), name="ICache and RN0 peer")
        self.pins = pins
        for pin in pins.values():
            pin.AsImmWrite()

    async def send(self, request, offer, previous, credit, pend, dat, *, d_ready):
        values = {k: 0 for k in self.pins}
        values.update({"a_" + k: v for k, v in request.fields.items()})
        values.update(a_valid=int(offer), d_ready=int(d_ready), rxsactive=1, rx_linkactivereq=1,
                      syscoack=previous.get("syscoreq", 0),
                      tx_linkactiveack=previous.get("tx_linkactivereq", 0),
                      tx_req_lcrdv=int(credit), tx_rsp_lcrdv=int(credit),
                      tx_dat_lcrdv=int(credit), rx_dat_flitpend=int(pend),
                      rx_dat_flitv=int(dat is not None), rx_dat_flit=dat or 0)
        for key, value in values.items():
            self.pins[key].value = value
        await CombStable()
        return values


class SameSetDriver:
    """Hold offered TL beats and serve CHI reads from the address ledger."""

    def __init__(self, ledger, start):
        self.ledger = ledger
        self.start = start

    def prepare(self, edge, read):
        if edge < self.start:
            return {}

        ledger = self.ledger
        signals = {}
        self._drive_tl(edge, signals)
        self._drive_chi(edge, read, signals)
        return signals

    def _drive_tl(self, edge, signals):
        ledger = self.ledger
        get_x = ledger.accepted.get("get_x")
        y_ready = False
        if ledger.overlap and ledger.get_offered_d is not None:
            y_ready = edge > ledger.get_offered_d
        elif not ledger.overlap and ledger.e_edge is not None:
            y_ready = len(ledger.d_beats["get_x"]) == 2 and edge >= ledger.e_edge + 32

        offers = {
            "get_x": True,
            "acquire_x": get_x is not None and edge >= get_x + 16,
            "get_y": y_ready,
        }
        prefix = "auto_inner_l1_l2_fabric_in_"
        for lane in (2, 0):
            signals[f"{prefix}{lane}_a_valid"] = 0
        for uid, ready in offers.items():
            if ready and uid not in ledger.accepted:
                request = ledger.requests[uid]
                a = f"{prefix}{request.lane}_a_"
                assert not signals[a + "valid"], (edge, "multiple offers on one lane")
                signals[a + "valid"] = 1
                for name, value in request.fields.items():
                    signals[a + "bits_" + name] = value

        signals[prefix + "2_d_ready"] = int(not ledger.overlap or "get_y" in ledger.accepted)
        ack = ledger.grant is not None and len(ledger.d_beats["acquire_x"]) == 2 and ledger.e_edge is None
        signals[prefix + "0_e_valid"] = int(ack)
        if ack:
            signals[prefix + "0_e_bits_sink"] = ledger.grant[0]

    def _drive_chi(self, edge, read, signals, *, enable_data=True):
        ledger = self.ledger
        prefix = "io_chi_"
        active = read(prefix + "tx_linkactivereq")
        signals[prefix + "tx_linkactiveack"] = active
        signals[prefix + "syscoack"] = read(prefix + "syscoreq")
        for channel in ("tx_req", "tx_rsp"):
            signals[prefix + channel + "_lcrdv"] = int(active and ledger.credits[channel] < 4)

        due, flit = ledger.replies[0] if ledger.replies else (0, 0)
        pending = enable_data and bool(ledger.replies)
        if ledger.first_response_delay is not None:
            acquire = ledger.accepted.get("acquire_x")
            pending = pending and acquire is not None and edge > acquire and edge + 1 >= due
        fire = (
            pending and ledger.dat_pending and edge >= due
            and ledger.credits["rx_dat"] > 0 and read(prefix + "rx_linkactiveack")
        )
        signals[prefix + "rx_dat_flitpend"] = int(pending)
        signals[prefix + "rx_dat_flitv"] = int(bool(fire))
        signals[prefix + "rx_dat_flit"] = flit if fire else 0


class RequestBufferDriver(SameSetDriver):
    """Offer dual-client misses and delay the controlled Home's fills."""

    def __init__(self, ledger, start, wait_edges, last_address):
        super().__init__(ledger, start)
        self.wait_edges = wait_edges
        self.last_address = last_address
        self.response_edge = None

    def prepare(self, edge, read):
        if edge < self.start:
            return {}
        ledger = self.ledger
        base = "auto_inner_l1_l2_fabric_in_"
        signals = {base + "2_a_valid": 0, base + "0_a_valid": 0, base + "2_d_ready": 1}
        for prefix, lane in (("get_", 2), ("acquire_", 0)):
            if lane == 0 and len(ledger.requests_seen) != len(ledger.payloads):
                continue
            for uid, request in ledger.requests.items():
                if uid.startswith(prefix) and uid not in ledger.accepted:
                    a = f"{base}{lane}_a_"
                    signals[a + "valid"] = 1
                    signals.update({a + "bits_" + key: value for key, value in request.fields.items()})
                    break

        ack = next((sink for uid, (sink, _) in ledger.grants.items()
                    if len(ledger.d_beats[uid]) == 2 and uid not in ledger.e_edges), None)
        signals[base + "0_e_valid"] = int(ack is not None)
        if ack is not None:
            signals[base + "0_e_bits_sink"] = ack

        if self.response_edge is None and self.last_address in ledger.requests_seen:
            request_edge, txn = ledger.requests_seen[self.last_address]
            self.response_edge = request_edge + self.wait_edges
            # The controlled Home may respond to an independent read first so
            # all dependent Acquires can reach the request buffer.
            encoded_txn = txn << CHI_TXN_ID_SHIFT
            last_beats = [(self.response_edge + beat, word)
                          for beat, (_, word) in enumerate(
                              reply for reply in ledger.replies if (reply[1] & CHI_TXN_ID_MASK) == encoded_txn
                          )]
            assert len(last_beats) == 2
            ledger.replies[:] = last_beats + [reply for reply in ledger.replies
                                             if (reply[1] & CHI_TXN_ID_MASK) != encoded_txn]
        self._drive_chi(edge, read, signals, enable_data=self.response_edge is not None and edge >= self.response_edge)
        return signals
