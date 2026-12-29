"""Capture all public effect channels under one clock phase."""

from suites.cache.l2.testbenches.mshr_ctl.coverage import PERF_OUTPUTS, QUERY_VALIDS, SAMPLE_FIELDS, SEND_CHANNELS, SLOT_VALIDS
from suites.cache.l2.testbenches.mshr_ctl.transactions import CycleObservation, SendObservation

from .bundle import DRIVE_FIELDS, PORT_SCHEMA


_SENDS = tuple(zip(("tx.req", "tx.rsp", "pipe.task", "probe.out"), SEND_CHANNELS, strict=True))
_PAYLOADS = {
    prefix: tuple(
        (name.removeprefix(prefix + "_bits_"), name)
        for name in PORT_SCHEMA if name.startswith(prefix + "_bits_")
    )
    for _, prefix in _SENDS
}
_FIELDS = tuple(sorted(SAMPLE_FIELDS.union(
    DRIVE_FIELDS, ("clock", "io_dataRefill_bits_latency", "io_nestedwbDataId_bits"),
    (name for group in _PAYLOADS.values() for _, name in group),
)))


class MSHRCtlMonitor:
    """Take a synchronous immutable sample without advancing time."""

    def __init__(self, bundle):
        self._bundle = bundle

    def capture(self):
        return self._bundle.snapshot(_FIELDS)


def decode(sample, *, cycle, perf_defined):
    sends = []
    for channel, prefix in _SENDS:
        valid = bool(sample[prefix + "_valid"])
        payload = tuple((field, sample[pin]) for field, pin in _PAYLOADS[prefix]) if valid else ()
        sends.append(SendObservation(channel, valid, bool(sample[prefix + "_ready"]), payload))
    return CycleObservation(
        cycle=cycle,
        reset=bool(sample["reset"]),
        active_slots=tuple(i for i, pin in enumerate(SLOT_VALIDS) if sample[pin]),
        credit_queries=tuple(i for i, pin in enumerate(QUERY_VALIDS) if sample[pin]),
        sends=tuple(sends),
        refill_latency=sample["io_dataRefill_bits_latency"] if sample["io_dataRefill_valid"] else None,
        nested_index=sample["io_nestedwbDataId_bits"] if sample["io_nestedwbDataId_valid"] else None,
        miss=bool(sample["io_l2Miss"]),
        perf=tuple(sample[pin] for pin in PERF_OUTPUTS) if perf_defined else None,
    )


_REPLAY_HANDSHAKES = {
    "allocation": ("io_fromMainPipe_mshr_alloc_s3_", "bits_task_set bits_task_tag "
                   "bits_task_opcode bits_task_sourceId"),
    "data_response": ("io_resps_rxdat_", "mshrId respInfo_last respInfo_chiOpcode "
                      "respInfo_homeNID respInfo_dbID respInfo_resp"),
    "completion_response": ("io_resps_rxrsp_", "mshrId respInfo_chiOpcode respInfo_srcID"),
    "probe_ack": ("io_resps_sinkC_", "set tag respInfo_opcode respInfo_param respInfo_last"),
    "probe_send": ("io_toSourceB_", "ready bits_opcode bits_param bits_address"),
    "txreq": ("io_toTXREQ_", "ready bits_txnID bits_opcode bits_addr bits_allowRetry bits_expCompAck"),
    "txrsp": ("io_toTXRSP_", "ready bits_tgtID bits_txnID bits_opcode"),
    "pipe_task": ("io_mshrTask_", "ready bits_mshrId bits_set bits_tag bits_opcode "
                  "bits_sourceId bits_cmoTask bits_metaWen"),
    "refill": ("io_dataRefill_", "bits_latency"),
}
_REPLAY_FIELDS = tuple(
    prefix + suffix
    for prefix, fields in _REPLAY_HANDSHAKES.values()
    for suffix in ("valid", *fields.split())
)
_SLOT0_FIELDS = tuple(
    "io_msInfo_0_bits_" + suffix
    for suffix in (
        "set", "reqTag", "willFree", "dirHit", "w_rprobeacklast",
        "s_cmometaw", "s_release", "meta_state",
    )
)
_ENQUEUE_FIELDS = ("valid", "ready", "bits_set", "bits_tag", "bits_opcode", "bits_param")


class CleanProbeMonitor:
    """Read the leaf inputs, public effects and internal SourceB acceptance."""

    def __init__(self, dut, bundle):
        self._bundle = bundle
        catalog = dut.GetInternalSignalList()
        names = [catalog[index] for index in range(len(catalog))]
        self._enqueue = []
        for suffix in _ENQUEUE_FIELDS:
            path = "sourceB.io_task_" + suffix
            matches = [name for name in names if name == path or name.endswith("." + path)]
            if len(matches) != 1:
                raise RuntimeError(f"SourceB monitor requires one {path}, found {matches!r}")
            pin = dut.GetInternalSignal(matches[0])
            if pin is None:
                raise RuntimeError(f"SourceB monitor cannot bind {matches[0]}")
            self._enqueue.append(pin)

    def verify_inputs(self, edge, expected):
        got = self._bundle.snapshot(("clock", *DRIVE_FIELDS))
        assert got["clock"] == 0, f"clean-probe edge {edge} sampled outside the low phase"
        for name, value in expected.items():
            assert got[name] == value, (
                f"clean-probe edge {edge} input {name}: expected {value}, got {got[name]}"
            )

    def capture(self):
        from suites.cache.l2.testbenches.mshr_ctl.transactions import CleanProbeSample

        # No writes or advances occur between these reads.
        sample = self._bundle.snapshot((*SLOT_VALIDS, *_SLOT0_FIELDS,
                                        "io_toMainPipe_mshr_alloc_ptr", *_REPLAY_FIELDS,
                                        "io_toSourceB_bits_data"))
        active = tuple(index for index, pin in enumerate(SLOT_VALIDS) if sample[pin])
        line = tuple(sample[pin] for pin in _SLOT0_FIELDS[:4]) if 0 in active else None
        wait = tuple(sample[pin] for pin in _SLOT0_FIELDS[4:]) if line and line[3] else None
        valid, ready, *payload = (int(pin.value) for pin in self._enqueue)
        observed = {}
        for channel, (prefix, fields) in _REPLAY_HANDSHAKES.items():
            observed[channel] = (
                tuple(sample[prefix + suffix] for suffix in fields.split())
                if sample[prefix + "valid"] else None
            )
        probe = observed["probe_send"]
        if probe is not None:
            observed["probe_send"] = (*probe, sample["io_toSourceB_bits_data"])
        refill = observed.pop("refill")
        return CleanProbeSample(
            active_slots=active,
            next_slot=sample["io_toMainPipe_mshr_alloc_ptr"],
            active_line=line,
            cmo_wait=wait,
            probe_enqueue=tuple(payload) if valid and ready else None,
            refill_latency=refill[0] if refill else None,
            **observed,
        )


_CAPACITY_SLOT_FIELDS = tuple(
    tuple(f"io_msInfo_{slot}_bits_{field}" for field in ("channel", "set", "reqTag", "willFree"))
    for slot in range(16)
)
_PIPELINE = ("io_pipeStatusVec_0_valid", "io_pipeStatusVec_1_valid")
_BLOCK = ("io_toReqArb_blockA_s1", "io_toReqArb_blockB_s1")
_POINTER = "io_toMainPipe_mshr_alloc_ptr"
_CAPACITY_HANDSHAKES = {
    **_REPLAY_HANDSHAKES,
    "allocation": ("io_fromMainPipe_mshr_alloc_s3_", "bits_task_set bits_task_tag "
                   "bits_task_opcode bits_task_sourceId bits_task_channel "
                   "bits_task_chiOpcode bits_task_txnID"),
}
del _CAPACITY_HANDSHAKES["refill"]
_SNOOP_RESPONSE = tuple("io_mshrTask_bits_" + name
                        for name in ("tgtID", "txnID", "dbID", "chiOpcode", "resp"))
_DATA_STATUS = ("io_resps_rxdat_respInfo_corrupt", "io_resps_rxdat_respInfo_respErr",
                "io_resps_rxdat_respInfo_traceTag")
_GRANT_STATUS = ("io_mshrTask_bits_param", "io_mshrTask_bits_denied",
                 "io_mshrTask_bits_corrupt")
_PROBE_ERRORS = ("io_resps_sinkC_respInfo_denied", "io_resps_sinkC_respInfo_corrupt")
_CAPACITY_FIELDS = tuple(
    prefix + suffix
    for prefix, fields in _CAPACITY_HANDSHAKES.values()
    for suffix in ("valid", *fields.split())
) + ("io_mshrTask_bits_channel", "io_toSourceB_bits_data", *_SNOOP_RESPONSE,
     *_DATA_STATUS, *_GRANT_STATUS, *_PROBE_ERRORS)


class CapacityMonitor(CleanProbeMonitor):
    """Capture comparable fields for the bounded capacity history."""

    def __init__(self, dut, bundle, *, observe_txreq=False, observe_txrsp=False,
                 observe_retry=False, observe_mainpipe=False, observe_feedback=False,
                 observe_sourceb=False):
        super().__init__(dut, bundle)
        self._observe_retry = observe_retry
        self._observe_feedback = observe_feedback
        self._arb_ports = {}
        self._queue_valids = ()
        if observe_txreq or observe_txrsp or observe_mainpipe or observe_sourceb:
            catalog = dut.GetInternalSignalList()
            names = [catalog[index] for index in range(len(catalog))]
            if observe_sourceb:
                self._queue_valids = tuple(
                    self._arb_pin(dut, names, f"MshrCtlDut_top.MSHRCtl.sourceB.probes_{slot}_valid") for slot in range(4)
                )
            for channel, arbiter, observe in (
                ("sourceb", "source_b_arb", observe_sourceb),
                ("txreq", "txreq_arb", observe_txreq),
                ("txrsp", "txrsp_arb", observe_txrsp),
                ("mainpipe", "mshr_task_arb", observe_mainpipe),
            ):
                if observe:
                    self._arb_ports[channel] = tuple(
                        tuple(self._arb_pin(dut, names, f"{arbiter}.io_in_{slot}_{suffix}")
                              for suffix in ("valid", "ready"))
                        for slot in range(16)
                    )

    @staticmethod
    def _arb_pin(dut, names, path):
        matches = [name for name in names if name == path or name.endswith("." + path)]
        if len(matches) != 1:
            raise RuntimeError(f"arbiter monitor requires one {path}, found {matches!r}")
        pin = dut.GetInternalSignal(matches[0])
        if pin is None:
            raise RuntimeError(f"arbiter monitor cannot bind {matches[0]}")
        return pin

    def _capture_arbiter(self, channel):
        ports = self._arb_ports.get(channel)
        if ports is None:
            return None
        candidates = []
        accepted = []
        for slot, (valid_pin, ready_pin) in enumerate(ports):
            if int(valid_pin.value):
                candidates.append(slot)
                if int(ready_pin.value):
                    accepted.append(slot)
        return tuple(candidates), tuple(accepted)

    def capture(self):
        from suites.cache.l2.testbenches.mshr_ctl.transactions import CapacitySample, CapacitySlot

        got = self._bundle.snapshot((*SLOT_VALIDS, *_PIPELINE, *_BLOCK, _POINTER,
                                     *_CAPACITY_FIELDS))
        slots = tuple(
            CapacitySlot(slot, *self._bundle.snapshot(_CAPACITY_SLOT_FIELDS[slot]).values())
            for slot, valid in enumerate(SLOT_VALIDS) if got[valid]
        )
        valid, ready, *payload = (int(pin.value) for pin in self._enqueue)
        channels = {
            name: tuple(got[prefix + suffix] for suffix in fields.split())
            if got[prefix + "valid"] else None
            for name, (prefix, fields) in _CAPACITY_HANDSHAKES.items()
        }
        txrsp_inputs = self._capture_arbiter("txrsp")
        refill_latency = None
        txrsp_trace = None
        if txrsp_inputs is not None:
            extra = self._bundle.snapshot(("io_toTXRSP_bits_traceTag", "io_dataRefill_valid",
                                           "io_dataRefill_bits_latency"))
            if channels["txrsp"] is not None:
                txrsp_trace = extra["io_toTXRSP_bits_traceTag"]
            if extra["io_dataRefill_valid"]:
                refill_latency = extra["io_dataRefill_bits_latency"]
        queries = ()
        grants = ()
        request_credit = None
        if self._observe_retry:
            fields = ("query_valid", "query_bits_srcID", "query_bits_pCrdType", "grant")
            credit = tuple(tuple(f"io_pCrd_{slot}_{suffix}" for suffix in fields)
                           for slot in range(16))
            pins = self._bundle.snapshot(pin for group in credit for pin in group)
            queries = tuple((slot, pins[source], pins[kind])
                            for slot, (valid, source, kind, _) in enumerate(credit) if pins[valid])
            grants = tuple(slot for slot, (_, _, _, grant) in enumerate(credit) if pins[grant])
            if channels["txreq"] is not None:
                values = self._bundle.snapshot(("io_toTXREQ_bits_tgtID",
                                                "io_toTXREQ_bits_pCrdType", "io_toTXREQ_bits_size"))
                request_credit = tuple(values.values())
        replacement_feedback = grant_buffer = None
        if self._observe_feedback:
            repl_valid, slot, retry, grant_valid, set_index, tag = self._bundle.snapshot((
                "io_replResp_valid", "io_replResp_bits_mshrId", "io_replResp_bits_retry",
                "io_grantStatus_0_valid", "io_grantStatus_0_set", "io_grantStatus_0_tag",
            )).values()
            if repl_valid:
                replacement_feedback = (slot, retry)
            if grant_valid:
                grant_buffer = (set_index, tag)
        task = channels["pipe_task"]
        return CapacitySample(
            slots=slots,
            pipeline=tuple(bool(got[pin]) for pin in _PIPELINE),
            block=tuple(bool(got[pin]) for pin in _BLOCK),
            next_slot=got[_POINTER],
            probe_enqueue=tuple(payload) if valid and ready else None,
            snoop_response=(tuple(got[pin] for pin in _SNOOP_RESPONSE)
                            if task and got["io_mshrTask_bits_channel"] == 2 else None),
            data_status=(tuple(got[pin] for pin in _DATA_STATUS)
                         if channels["data_response"] else None),
            grant_status=(tuple(got[pin] for pin in _GRANT_STATUS)
                          if task and got["io_mshrTask_bits_channel"] == 1 and task[4] == 5
                          else None),
            probe_data=got["io_toSourceB_bits_data"] if channels["probe_send"] else None,
            probe_ack_errors=(tuple(got[pin] for pin in _PROBE_ERRORS)
                              if channels["probe_ack"] else None),
            txreq_inputs=self._capture_arbiter("txreq"),
            txrsp_inputs=txrsp_inputs,
            txrsp_trace=txrsp_trace,
            refill_latency=refill_latency,
            credit_queries=queries,
            credit_grants=grants,
            request_credit=request_credit,
            mainpipe_inputs=self._capture_arbiter("mainpipe"),
            replacement_feedback=replacement_feedback,
            grant_buffer=grant_buffer,
            **channels,
        )


class SourceBBurstMonitor(CapacityMonitor):
    """Read the burst's accepted tasks and protocol fields in one low phase."""

    def capture(self):
        from suites.cache.l2.testbenches.mshr_ctl.transactions import SourceBBurstSample

        channels = super().capture()
        allocation_details = None
        if channels.allocation:
            allocation_details = tuple(self._bundle.snapshot((
                "io_fromMainPipe_mshr_alloc_s3_bits_task_param",
                "io_fromMainPipe_mshr_alloc_s3_bits_task_srcID",
                "io_fromMainPipe_mshr_alloc_s3_bits_dirResult_hit",
                "io_fromMainPipe_mshr_alloc_s3_bits_dirResult_meta_state",
                "io_fromMainPipe_mshr_alloc_s3_bits_dirResult_meta_clients",
            )).values())
        route = None
        if channels.snoop_response:
            route = self._bundle.snapshot(("io_mshrTask_bits_txChannel",))["io_mshrTask_bits_txChannel"]
        status = None
        if channels.pipe_task:
            status = tuple(self._bundle.snapshot((
                "io_mshrTask_bits_channel", "io_mshrTask_bits_size",
                "io_mshrTask_bits_denied", "io_mshrTask_bits_corrupt",
            )).values())
        ready = self._bundle.snapshot(("io_toSourceB_ready", "io_mshrTask_ready"))
        return SourceBBurstSample(
            channels, allocation_details, route, status, bool(ready["io_toSourceB_ready"]),
            bool(self._enqueue[1].value), bool(ready["io_mshrTask_ready"]),
            self._capture_arbiter("sourceb"),
            sum(int(pin.value) for pin in self._queue_valids) if self._queue_valids else None,
        )


class PendingProbeParentMonitor:
    """Read public drive and registered observation phases of the signed parent FST."""

    _top = "TOP.coupled_l2_top.CoupledL2."
    _tl_fields = {
        "a": ("opcode", "param", "size", "source", "address", "corrupt"),
        "b": ("opcode", "param", "address", "data"),
        "c": ("opcode", "param", "size", "source", "address", "corrupt", "data"),
        "d": ("opcode", "param", "source", "sink", "denied", "corrupt", "data"),
        "e": ("sink",),
    }
    _chi_channels = ("tx_req", "tx_rsp", "tx_dat", "rx_dat", "rx_rsp", "rx_snp")

    def __init__(self, path, length):
        from pywellen import Waveform

        self.wave = Waveform(str(path))
        self.refs = {var.full_name: var for var in self.wave.all_vars()}
        self.length = length
        self.leaf = self._top + "slices_0.mshrCtl."
        self.ticks = tuple(tick for tick, value in self.refs[self.leaf + "clock"].signal if value)
        assert self.ticks == tuple(range(0, 2 * length, 2)), self.ticks[:20]

    def _signal(self, name):
        from bisect import bisect_left, bisect_right

        full_name = next((key for key in (name, self._top + name, "TOP." + name)
                          if key in self.refs), None)
        assert full_name is not None, f"unbound parent waveform field {name}"
        times, values = zip(*self.refs[full_name].signal, strict=True)

        def read(edge, drive=False):
            locate = bisect_right if drive else bisect_left
            return values[max(0, locate(times, self.ticks[edge]) - 1)]

        return read

    def bind_leaf_inputs(self, changes):
        """Check every original value and align B ready with its public drive."""
        public_b = self._signal("auto_in_0_b_ready")
        leaf_ready = "io_toSourceB_ready"
        signals = {name: self._signal(self.leaf + name) for name in changes[0]}
        levels = {}
        aligned = {}
        prior_ready = None
        for edge in range(self.length):
            levels.update(changes.get(edge, {}))
            for name, read in signals.items():
                assert read(edge) == levels[name], (edge, name, "original parent projection mismatch")
            ready = public_b(edge, drive=True)
            assert ready == signals[leaf_ready](edge, drive=True), (edge, "B ready producer phase")
            delta = {name: value for name, value in changes.get(edge, {}).items() if name != leaf_ready}
            if ready != prior_ready:
                delta[leaf_ready] = ready
            if delta:
                aligned[edge] = delta
            prior_ready = ready
        return aligned

    def traffic(self):
        """Return accepted public TL/CHI events with a six-channel credit audit."""
        tl = {}
        for channel, fields in self._tl_fields.items():
            read = self._public("auto_in_0_" + channel + "_")
            host = channel in "ace"
            valid = read("valid")
            ready = read("ready") if channel != "e" else lambda *_: 1
            payload = tuple(read("bits_" + name) for name in fields)
            # A valid and ready depend on the current drive and combinational
            # evaluation. B and D are registered outputs. C ready is sampled
            # from the stable consumer side, E has no ready.
            tl[channel] = [
                (edge, *(pin(edge, host) for pin in payload)) for edge in range(10, self.length)
                if valid(edge, host) and ready(edge, channel == "a" or not host)
            ]
        chi = {}
        for channel in self._chi_channels:
            read = self._public("io_lcreditCHI_" + channel + "_")
            host = channel.startswith("rx")
            valid, word, pend, returned = map(read, ("flitv", "flit", "flitpend", "lcrdv"))
            credits = previous_pend = 0
            initial = None
            events = chi[channel] = []
            for edge in range(10, self.length):
                if valid(edge, host):
                    assert previous_pend and credits > 0, (edge, channel, "credit/FLITPEND")
                    if initial is None:
                        initial = credits
                    credits -= 1
                    events.append((edge, word(edge, host)))
                previous_pend = pend(edge, host)
                credits += returned(edge, not host)
                assert credits <= 15, (edge, channel, "link credit overflow")
            if initial is not None:
                assert credits == initial, (channel, "terminal link credit", credits, initial)
        return tl, chi

    def _public(self, prefix):
        return lambda name: self._signal(prefix + name)
