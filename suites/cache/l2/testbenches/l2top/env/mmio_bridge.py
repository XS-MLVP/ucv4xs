"""Sample public MMIO and the actual selected bridge entry."""

from .beu import A_ATTRS, A_COMMON, A_CONTROL, D_COMMON, D_CONTROL, TOP, _Channel
from .cache_stream import CacheStreamMonitor, _registered_pins


class OrderedMmioMonitor(CacheStreamMonitor):
    def __init__(self, dut):
        super().__init__(dut, all_chi_channels=True)
        scope = "L2TopDut_top.L2Top.inner_l2cache."
        port = dut.GetXPort()
        self.inputs = []
        self.responses = {}
        self.occupancy = {}
        self.external_accesses = []
        self.entry = _registered_pins(dut, scope + "mmioBridge.", (
            "entries_0.io_req_ready", "entries_0.w_readreceipt", "entries_0.io_waitOnReadReceipt",
            *(f"entries_{index}.io_req_valid" for index in range(16)),
        ))

        def local(name):
            return _registered_pins(dut, scope, (name,))[name]

        for side, locate, prefix in (
            ("outer", port.Get, TOP), ("local", local, "auto_mmioBridge_mmio_in_"),
        ):
            self.inputs.append((side, _Channel(locate, prefix + "a_", A_COMMON + A_CONTROL + A_ATTRS)))
            self.responses[side] = (_Channel(locate, prefix + "d_", D_COMMON + D_CONTROL), [])
        self.requests = {side: [] for side, _ in self.inputs}

    def sample(self, edge, read):
        super().sample(edge, read)
        for side, channel in self.inputs:
            ready, payload = channel.sample()
            if payload is not None:
                self.requests[side].append((edge, ready, payload))
        for side, (channel, observations) in self.responses.items():
            ready, payload = channel.sample()
            if payload is not None:
                observations.append((edge, ready, payload))
        if read("auto_inner_buffers_out_a_valid"):
            self.external_accesses.append(edge)
        if edge >= 1060:
            self.occupancy[edge] = (
                *(int(self.entry["entries_0." + name].value)
                  for name in ("io_req_ready", "w_readreceipt", "io_waitOnReadReceipt")),
                tuple(index for index in range(16) if int(self.entry[f"entries_{index}.io_req_valid"].value)),
            )


class OrderedMmioOverlapMonitor(OrderedMmioMonitor):
    """Trace the two bridge entries through request and return handshakes."""

    def __init__(self, dut):
        super().__init__(dut)
        self.leases = {}
        self.entry_links = _registered_pins(
            dut, "L2TopDut_top.L2Top.inner_l2cache.mmioBridge.", (
                *(f"entries_{index}.io_req_ready" for index in range(16)),
                *(f"entries_{index}.io_{field}" for index in range(2) for field in (
                    "waitOnReadReceipt", "chi_tx_req_valid", "chi_tx_req_ready",
                    "chi_tx_req_bits_txnID", "chi_rx_rsp_valid", "chi_rx_rsp_bits_opcode",
                    "chi_rx_dat_valid", "chi_rx_dat_ready",
                )),
            ),
        )

    def sample(self, edge, read):
        super().sample(edge, read)
        if edge not in self.occupancy:
            return

        def entry(index, field):
            return int(self.entry_links[f"entries_{index}.io_{field}"].value)

        self.leases[edge] = (
            tuple(index for index in range(16) if not entry(index, "req_ready")),
            tuple(index for index in range(2) if entry(index, "waitOnReadReceipt")),
            tuple(index for index in range(2) if entry(index, "chi_tx_req_valid")),
            tuple((index, entry(index, "chi_tx_req_bits_txnID")) for index in range(2)
                  if entry(index, "chi_tx_req_valid") and entry(index, "chi_tx_req_ready")),
            tuple((index, entry(index, "chi_rx_rsp_bits_opcode")) for index in range(2)
                  if entry(index, "chi_rx_rsp_valid")),
            tuple(index for index in range(2)
                  if entry(index, "chi_rx_dat_valid") and entry(index, "chi_rx_dat_ready")),
        )


class OrderedMmioOverlapDriver:
    """Issue serial Gets and route Home responses using actual wire identities."""

    def __init__(
        self, monitor, addresses, *, back_to_back=False, hold_outer_d=None,
        unique_sources=False, overflow_immio=False,
    ):
        self.monitor = monitor
        self.addresses = addresses
        self.back_to_back = back_to_back
        self.hold_outer_d = hold_outer_d
        self.unique_sources = unique_sources
        self.overflow_immio = overflow_immio
        self._immio_pending = False
        self._immio_accepted = False

    def prepare(self, edge, read):
        if edge < 1062:
            return {}

        monitor = self.monitor
        accepted = [fields for _, ready, fields in monitor.requests["outer"] if ready]
        returned = [fields for _, ready, fields in monitor.responses["outer"][1] if ready]
        values = {
            TOP + "a_valid": 0,
            "auto_inner_i_mmio_buffer_in_a_valid": 0,
        }
        if self.overflow_immio:
            values["auto_inner_i_mmio_buffer_in_d_ready"] = 1
        primary_limit = (
            min(len(self.addresses), 16)
            if self.overflow_immio else len(self.addresses)
        )
        offer_next = (
            not accepted
            or (self.back_to_back and len(accepted) < primary_limit)
            or (len(accepted) == 1 and edge >= 1122 and bool(returned))
        )
        if offer_next:
            source = len(accepted) if self.unique_sources else 0
            fields = dict(opcode=4, size=3, source=source, address=self.addresses[len(accepted)],
                          mask=255, data=0, param=0, corrupt=0,
                          user_memBackType_MM=1, user_memPageType_NC=1)
            values.update({TOP + "a_bits_" + name: value for name, value in fields.items()})
            values[TOP + "a_valid"] = 1
        if self.overflow_immio and len(accepted) == primary_limit:
            if self._immio_pending and read("auto_inner_i_mmio_buffer_in_a_ready"):
                self._immio_accepted = True
                self._immio_pending = False
            if not self._immio_accepted:
                self._immio_pending = True
                fields = dict(
                    opcode=4, size=3, source=0, address=self.addresses[primary_limit],
                    mask=255, data=0, param=0, corrupt=0,
                    user_memBackType_MM=1, user_memPageType_NC=1,
                )
                immio_fields = {
                    "param": fields["param"],
                    "address": fields["address"],
                    "user_memBackType_MM": fields["user_memBackType_MM"],
                    "user_memPageType_NC": fields["user_memPageType_NC"],
                    "corrupt": fields["corrupt"],
                }
                values.update({
                    "auto_inner_i_mmio_buffer_in_a_bits_" + name: value
                    for name, value in immio_fields.items()
                })
                values["auto_inner_i_mmio_buffer_in_a_valid"] = 1
        if self.hold_outer_d is not None:
            first, last = self.hold_outer_d
            values["auto_inner_buffers_in_d_ready"] = int(not (first <= edge < last))

        local = [sample for sample, ready, _ in monitor.requests["local"] if ready]
        requests = [(sample, word) for sample, channel, word in monitor.chi if channel == "tx_req"]
        values["io_chi_tx_req_lcrdv"] = int(any(sample == edge - 1 for sample, _ in requests))
        responses = {"dat": [], "rsp": []}
        for sample, word in requests:
            address = (word >> 72) & ((1 << 48) - 1)
            if address not in self.addresses:
                continue
            txn_id = (word >> 26) & 0xFFF
            identity = (2 << 15) | (txn_id << 26)
            responses["dat"].append((sample + 10, self._comp_data(identity, address)))
            if self.back_to_back:
                responses["rsp"].append((sample + 15, identity | (8 << 38)))
            elif address == self.addresses[1]:
                responses["rsp"].append((sample + 19, identity | (8 << 38)))
            elif len(local) >= 2:
                responses["rsp"].append((local[1] + 4, identity | (8 << 38)))

        for channel, flits in responses.items():
            prefix = "io_chi_rx_" + channel
            due = [flit for sample, flit in flits if sample == edge]
            assert len(due) <= 1, ("MMIO Home replies collide", channel, edge)
            values[prefix + "_flitpend"] = int(any(edge <= sample <= edge + 2 for sample, _ in flits))
            values[prefix + "_flitv"] = int(bool(due))
            values[prefix + "_flit"] = due[0] if due else 0
        return values

    @staticmethod
    def _comp_data(identity, address):
        base = address & ~31
        data = bytes((19 * absolute + 37) & 255 for absolute in range(base, base + 32))
        parity = sum((1 - (value.bit_count() % 2)) << offset for offset, value in enumerate(data))
        chunk_id = (address >> 4) & 3
        return (identity | (4 << 49) | (2 << 55) | (2 << 38) | (chunk_id << 77)
                | (chunk_id << 79) | (0xFFFFFFFF << 98) | (int.from_bytes(data, "little") << 130)
                | (parity << 386))
