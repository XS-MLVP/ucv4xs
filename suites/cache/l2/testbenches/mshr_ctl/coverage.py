"""MSHRCtl functional coverage derived from the managed verification contract.

Only the six active Q (empty history) cases have executable coverage bins.
All samples must originate in the Monitor's actual, simultaneous snapshots.
The independent checker owns comparisons and end-of-window obligations.
Coverage reports reached input/observation combinations, not checker verdicts.

Monitor integration:
* sample_reset_window: stable reset assertion before the first rising edge.
* sample_cycle: pre-edge valid/ready/payload and settled post-edge state.
* quiet_history is established from the independent producer/UID ledger,
  including the reset and stop-issue history. An observed idle DUT is not
  sufficient to establish Q.
* Formal instances use capture=True (default). Synthetic checker/coverage
  selftests must instantiate with capture=False.
"""

from collections.abc import Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef


# The active portions of P-RESET, P-ARB, P-RSP, P-RETRY, P-BYPASS and
# P-TELEMETRY only claim the Q projections in the verification specification.
# Targets are Toffee defaults (100% for positive-weight points and groups).
# Finite crosses below are encoded as composite integer points so that only
# contract-selected combinations are required, not an unrestricted product
# containing illegal histories.

RESET = CoverGroupDef("G-RESET", (
    CoverPointDef("reset_phase", {
        "asserted_before_first_edge": Bin.values(0),
        "held_first_edge": Bin.values(1),
        "held_second_edge": Bin.values(2),
        "released": Bin.values(3),
    }, description="P-RESET CASE-RESET-QUIET COV-RESET CK-RESET: actual reset history"),
    CoverPointDef("phase_x_empty", {
        "asserted_empty": Bin.values(0),
        "first_edge_empty": Bin.values(2),
        "second_edge_empty": Bin.values(4),
        "released_empty": Bin.values(6),
    }, description="P-RESET CASE-RESET-QUIET COV-RESET CK-RESET: phase x actual zero slot/send valids and handshakes"),
))

READY_MASKS = {
    "none": 0, "all": 15, "txreq_only": 8, "txrsp_only": 4,
    "mainpipe_only": 2, "probe_only": 1,
}

DISPATCH = CoverGroupDef("G-DISPATCH", (
    CoverPointDef("ready_mask", {
        name: Bin.values(value) for name, value in READY_MASKS.items()
    }, description="P-ARB CASE-WAIT-EMPTY COV-WAIT CK-ARB CK-WAIT: consumer ready in Q, TXREQ/TXRSP/MainPipe/probe"),
    CoverPointDef("ready_x_no_delivery", {
        name: Bin.values(value * 2) for name, value in READY_MASKS.items()
    }, description="P-ARB CASE-WAIT-EMPTY COV-WAIT CK-ARB CK-WAIT: actual no valid/no fire for each ready pattern at both phases"),
))

# Each field listed by the active stimulus has an explicit zero/nonzero
# observation as well as the family cross. Raw invalid payload is never
# interpreted as a legal response opcode or a consumed transaction.
RESP_FIELDS = {
    "rxrsp_id": ("io_resps_rxrsp_mshrId",),
    "rxrsp_opcode": ("io_resps_rxrsp_respInfo_chiOpcode",),
    "rxrsp_dbid": ("io_resps_rxrsp_respInfo_dbID",),
    "rxdat_id": ("io_resps_rxdat_mshrId",),
    "rxdat_opcode": ("io_resps_rxdat_respInfo_chiOpcode",),
    "rxdat_dbid": ("io_resps_rxdat_respInfo_dbID",),
    "rxdat_last": ("io_resps_rxdat_respInfo_last",),
    "sinkc_set": ("io_resps_sinkC_set",),
    "sinkc_tag": ("io_resps_sinkC_tag",),
    "sinkc_last": ("io_resps_sinkC_respInfo_last",),
}


def _payload_points(fields, description):
    return tuple(CoverPointDef(name, {
        "zero": Bin.values(0), "nonzero": Bin.values(1),
    }, description=f"{description}: actual invalid {name}") for name in fields)


RESP_MASKS = {"zero": 0, "rxrsp_only": 4, "rxdat_only": 2, "sinkc_only": 1, "combined": 7}
RESPONSE = CoverGroupDef("G-RESP", (
    CoverPointDef("invalid_payload_mask", {
        name: Bin.values(value) for name, value in RESP_MASKS.items()
    }, description="P-RSP CASE-RSP-INVALID-IDLE COV-RSP CK-RSP CK-SINKC CK-REFILL: actual invalid response family perturbations"),
    CoverPointDef("payload_x_no_effect", {
        name: Bin.values(value * 2) for name, value in RESP_MASKS.items()
    }, description="P-RSP CASE-RSP-INVALID-IDLE COV-RSP CK-RSP CK-SINKC CK-REFILL: no refill, TXRSP valid/fire or active slots, pre/post"),
    *_payload_points(RESP_FIELDS, "P-RSP CASE-RSP-INVALID-IDLE COV-RSP CK-RSP CK-SINKC CK-REFILL"),
))

CREDIT_FIELDS = {
    "retry_srcid": ("io_resps_rxrsp_respInfo_srcID",),
    "retry_credit_type": ("io_resps_rxrsp_respInfo_pCrdType",),
}
CREDIT = CoverGroupDef("G-CREDIT", (
    CoverPointDef("invalid_ack_payload", {
        "zero": Bin.values(0),
        "opcode_three": Bin.values(1),
        "other_nonzero": Bin.values(2),
    }, description="P-RETRY CASE-RETRY-INVALID-IDLE COV-RETRY CK-RETRY: invalid RXRSP payload, grants absent"),
    CoverPointDef("ack_x_no_query_or_send", {
        "zero": Bin.values(0),
        "opcode_three": Bin.values(2),
        "other_nonzero": Bin.values(4),
    }, description="P-RETRY CASE-RETRY-INVALID-IDLE COV-RETRY CK-RETRY: actual zero per-slot query and TXREQ/MainPipe valid/fire"),
    *_payload_points(CREDIT_FIELDS, "P-RETRY CASE-RETRY-INVALID-IDLE COV-RETRY CK-RETRY"),
))

FEEDBACK_MASKS = {
    "zero": 0, "rxrsp_only": 4, "replacement_only": 2,
    "merge_only": 1, "combined": 7,
}
FEEDBACK_FIELDS = {
    "replacement_retry": ("io_replResp_bits_retry",),
    "replacement_id": ("io_replResp_bits_mshrId",),
    "merge_idoh": ("io_aMergeTask_bits_idOH",),
    "merge_payload": tuple("io_aMergeTask_bits_task_" + field for field in (
        "off", "alias", "vaddr", "opcode", "param", "sourceId"
    )),
}
PIPE_FEEDBACK = CoverGroupDef("G-PIPE-FEEDBACK", (
    CoverPointDef("invalid_feedback_mask", {
        name: Bin.values(value) for name, value in FEEDBACK_MASKS.items()
    }, description="P-RETRY CASE-RETRY-INVALID-IDLE COV-RETRY CK-REPLACE CK-MERGE: invalid RXRSP/replacement/merge payload"),
    CoverPointDef("feedback_x_no_effect", {
        name: Bin.values(value * 2) for name, value in FEEDBACK_MASKS.items()
    }, description="P-RETRY CASE-RETRY-INVALID-IDLE COV-RETRY CK-REPLACE CK-MERGE CK-RETRY: no query or task delivery in Q"),
    *_payload_points(FEEDBACK_FIELDS, "P-RETRY CASE-RETRY-INVALID-IDLE COV-RETRY CK-REPLACE CK-MERGE"),
))

DATA_SOURCE = CoverGroupDef("G-DATA-SOURCE", (
    CoverPointDef("noop_address_history", {
        "first_address": Bin.values(0),
        "different_address": Bin.values(1),
    }, description="P-BYPASS CASE-BYPASS-NOOP-IDLE COV-BYPASS CK-NESTED: actual no-op set/tag and a distinct address"),
    CoverPointDef("address_x_no_notification", {
        "first_address": Bin.values(0),
        "different_address": Bin.values(2),
    }, description="P-BYPASS CASE-BYPASS-NOOP-IDLE COV-BYPASS CK-NESTED: zero nested index valid, slots and MainPipe task pre/post"),
))

TELEMETRY = CoverGroupDef("G-MONITOR", (
    CoverPointDef("invalid_last", {
        "zero": Bin.values(0), "one": Bin.values(1),
    }, description="P-TELEMETRY CASE-TELEMETRY-IDLE COV-TELEMETRY CK-REFILL CK-MISS CK-TELEMETRY: RXDAT invalid, raw last"),
    CoverPointDef("last_x_zero_events", {
        "zero": Bin.values(0), "one": Bin.values(2),
    }, description="P-TELEMETRY CASE-TELEMETRY-IDLE COV-TELEMETRY CK-REFILL CK-MISS CK-TELEMETRY: refill/miss pre/post and initialized perf post-edge"),
))

GROUP_DEFINITIONS = (RESET, DISPATCH, RESPONSE, CREDIT, PIPE_FEEDBACK, DATA_SOURCE, TELEMETRY)

# Actual sample-cycle entry and independent checker obligations. Checkpoint
# entries are separate literal IDs so exact identity survives tooling lookup.
# Each tuple references the active CASE contract; the checker implementation
# and actual Monitor invocation will be audited in the later environment steps.
ACTIVE_CHECKPOINTS = {
    "CASE-RESET-QUIET": ("CK-RESET",),
    "CASE-WAIT-EMPTY": ("CK-ARB", "CK-WAIT"),
    "CASE-RSP-INVALID-IDLE": ("CK-RSP", "CK-SINKC", "CK-REFILL"),
    "CASE-RETRY-INVALID-IDLE": ("CK-RETRY", "CK-REPLACE", "CK-MERGE"),
    "CASE-BYPASS-NOOP-IDLE": ("CK-NESTED",),
    "CASE-TELEMETRY-IDLE": ("CK-REFILL", "CK-MISS", "CK-TELEMETRY"),
}


# Deferred obligations retain the exact original traceability and gap owner.
# No bins are generated for these items until legal histories and observations
# have independent support. See the behavior_matrix of docs/spec/verification/
# mshr_ctl.md for each outcome and closure condition.
DEFERRED = (
    # behavior group, requirement, case, coverage, checkpoints, missing evidence
    ("G-ALLOC", "P-ALLOC", "CASE-ALLOC", "COV-ALLOC", ("CK-ALLOC",), "legal requests, selector order and empty-slot history"),
    ("G-ALLOC", "P-ALLOC", "CASE-ALLOC-CAPACITY", "COV-ALLOC", ("CK-CAPACITY",), "producer admission and threshold policy"),
    ("G-LIFETIME", "P-FREE", "CASE-FREE", "COV-ALLOC", ("CK-FREE", "CK-ENTRY-GUARDS"), "end conditions and generation identity"),
    ("G-DISPATCH", "P-ARB", "CASE-ARB", "COV-ARB", ("CK-ARB", "CK-TX-FIELDS"), "task field and candidate contracts"),
    ("G-DISPATCH G-PROBE", "P-ARB", "CASE-WAIT", "COV-WAIT", ("CK-WAIT", "CK-PROBE-GRANT"), "real candidates, stalls and recovery"),
    ("G-PROBE", "P-PROBE", "CASE-PROBE", "COV-PROBE", ("CK-PROBE",), "SourceB occupancy and TL delivery"),
    ("G-PROBE", "P-PROBE", "CASE-PROBE-GRANT", "COV-PROBE COV-WAIT", ("CK-PROBE-GRANT",), "grant lifetime and internal binding"),
    ("G-RESP", "P-RSP", "CASE-RSP", "COV-RSP", ("CK-RSP", "CK-RSP-FIELDS"), "full CHI ID, fields and beat legality"),
    ("G-RESP", "P-RSP", "CASE-SINKC", "COV-RSP", ("CK-SINKC",), "single target and C-beat contract"),
    ("G-CREDIT", "P-RETRY", "CASE-RETRY", "COV-RETRY", ("CK-RETRY",), "credit legality and reissue"),
    ("G-PIPE-FEEDBACK", "P-RETRY", "CASE-REPLACE", "COV-RETRY", ("CK-REPLACE",), "retry timing and observation"),
    ("G-PIPE-FEEDBACK", "P-RETRY", "CASE-MERGE", "COV-RETRY", ("CK-MERGE",), "merge target and consumer encoding"),
    ("G-DATA-SOURCE", "P-BYPASS", "CASE-BYPASS", "COV-BYPASS", ("CK-BYPASS",), "independent data source priority"),
    ("G-DATA-SOURCE", "P-BYPASS", "CASE-NESTED", "COV-BYPASS", ("CK-NESTED",), "legal operation and priority"),
    ("G-RESET", "P-RESET", "CASE-RESET", "COV-RESET", ("CK-RESET",), "in-flight reset cancellation and recovery"),
    ("G-ERROR", "P-ERROR", "CASE-ERROR", "COV-ERROR", ("CK-ERROR",), "error matrix and consumer writes"),
    ("G-MONITOR", "P-TELEMETRY", "CASE-REFILL", "COV-TELEMETRY", ("CK-REFILL",), "beat qualification and latency units"),
    ("G-MONITOR", "P-TELEMETRY", "CASE-MISS", "COV-TELEMETRY", ("CK-MISS",), "independent miss classification"),
    ("G-MONITOR", "P-TELEMETRY", "CASE-TELEMETRY", "COV-TELEMETRY", ("CK-TELEMETRY",), "threshold, truncation and phase"),
    ("G-ALLOC", "OPEN-ALLOC-ENV", "CASE-NORMAL", "COV-NORMAL COV-ALLOC", ("CK-ENV",), "parent admission/S1-S3 proof"),
    ("G-LIFETIME G-RESP G-CREDIT G-PIPE-FEEDBACK G-RESET", "OPEN-RSP-ENV", "CASE-RSP-ENV", "COV-NORMAL COV-RSP COV-RETRY", ("CK-OPEN-RSP",), "producer valid response and generation"),
    ("G-PROBE", "OPEN-PROBE-ENV", "CASE-PROBE-ENV", "COV-NORMAL COV-PROBE COV-WAIT", ("CK-OPEN-PROBE",), "GrantBuffer and TL contract"),
    ("G-DISPATCH G-RESET", "OPEN-STALL-RESET", "CASE-STALL-RESET", "COV-WAIT COV-RESET", ("CK-OPEN-STALL",), "fairness and reset isolation"),
    ("G-DATA-SOURCE", "OPEN-BYPASS-ENV", "CASE-BYPASS-PARENT", "COV-BYPASS", ("CK-OPEN-BYPASS",), "actual parent data transactions"),
    ("G-ERROR", "OPEN-ERROR-ENV", "CASE-ERROR-PARENT", "COV-ERROR", ("CK-OPEN-ERROR",), "parent error disposition"),
    ("G-DISPATCH G-PROBE G-PIPE-FEEDBACK G-ERROR", "OPEN-OBSERVE", "CASE-OBSERVE", "COV-ARB COV-PROBE COV-WAIT COV-RETRY COV-ERROR", ("CK-OPEN-OBSERVE",), "read-only internal observation"),
    ("G-MONITOR", "OPEN-TELEMETRY", "CASE-TELEMETRY-ENV", "COV-TELEMETRY", ("CK-OPEN-TELEMETRY",), "consumer time and count semantics"),
    ("G-EVIDENCE", "OPEN-EXECUTION", "CASE-EXECUTION", "execution evidence", ("CK-OPEN-EXECUTION",), "current signed build and real regression"),
)
OUT_OF_DOMAIN = ("CASE-OTHER-SLICE", "OPEN-EXECUTION", "MSHRCtl_1 independent execution")


def validate_traceability(*, active_cases, deferred_cases, out_of_domain_cases, checkpoints):
    """Compare declarations against IDs parsed from the managed specifications.

    Intended for the later environment consistency selftest. This is a
    bookkeeping check and gives no simulation or checker credit.
    """
    deferred = {row[2]: row[4] for row in DEFERRED}
    actual_cases = (set(ACTIVE_CHECKPOINTS), set(deferred), {OUT_OF_DOMAIN[0]})
    expected_cases = (set(active_cases), set(deferred_cases), set(out_of_domain_cases))
    if actual_cases != expected_cases:
        raise ValueError(f"Coverage case mapping differs: {actual_cases!r} vs {expected_cases!r}")
    actual_checkpoints = {
        checkpoint for ids in (*ACTIVE_CHECKPOINTS.values(), *deferred.values())
        for checkpoint in ids
    }
    if actual_checkpoints != set(checkpoints):
        raise ValueError(f"Coverage checkpoint mapping differs: {actual_checkpoints ^ set(checkpoints)}")



SEND_CHANNELS = ("io_toTXREQ", "io_toTXRSP", "io_mshrTask", "io_toSourceB")
SLOT_VALIDS = tuple(f"io_msInfo_{n}_valid" for n in range(16))
QUERY_VALIDS = tuple(f"io_pCrd_{n}_query_valid" for n in range(16))
QUIET_INPUTS = (
    "io_fromMainPipe_mshr_alloc_s3_valid", "io_pipeStatusVec_0_valid",
    "io_pipeStatusVec_1_valid", "io_resps_rxrsp_valid", "io_resps_rxdat_valid",
    "io_resps_sinkC_valid", "io_replResp_valid", "io_aMergeTask_valid",
    *(f"io_pCrd_{n}_grant" for n in range(16)),
    *(f"io_grantStatus_{n}_valid" for n in range(16)),
    *(f"io_nestedwb_{op}" for op in (
        "c_set_dirty", "c_set_tip", "b_inv_dirty", "b_toB", "b_toN", "b_toClean"
    )),
)

RXRSP_PAYLOAD = tuple("io_resps_rxrsp_" + field for field in (
    "mshrId", "respInfo_chiOpcode", "respInfo_dbID", "respInfo_srcID", "respInfo_pCrdType"
))
RXDAT_PAYLOAD = tuple("io_resps_rxdat_" + field for field in (
    "mshrId", "respInfo_chiOpcode", "respInfo_dbID", "respInfo_last"
))
SINKC_PAYLOAD = tuple("io_resps_sinkC_" + field for field in (
    "set", "tag", "respInfo_last"
))
REPLACEMENT_PAYLOAD = ("io_replResp_bits_retry", "io_replResp_bits_mshrId")
MERGE_PAYLOAD = tuple("io_aMergeTask_bits_" + field for field in (
    "idOH", "task_off", "task_alias", "task_vaddr", "task_opcode", "task_param", "task_sourceId"
))
PERF_OUTPUTS = ("io_perf_0_value", "io_perf_1_value", "io_perf_3_value")
READY_PINS = tuple(channel + "_ready" for channel in SEND_CHANNELS)
SEND_VALIDS = tuple(channel + "_valid" for channel in SEND_CHANNELS)

# Monitor may include these fields in its common immutable snapshot along
# with additional checker-required fields. These are exported pin names only.
SAMPLE_FIELDS = frozenset((
    "reset", *QUIET_INPUTS, *READY_PINS, *SEND_VALIDS, *SLOT_VALIDS,
    *QUERY_VALIDS, *RXRSP_PAYLOAD, *RXDAT_PAYLOAD, *SINKC_PAYLOAD,
    *REPLACEMENT_PAYLOAD, *MERGE_PAYLOAD, *PERF_OUTPUTS,
    "io_nestedwb_set", "io_nestedwb_tag", "io_nestedwbDataId_valid",
    "io_dataRefill_valid", "io_l2Miss",
))


def _any(snapshot: Mapping[str, int], names) -> bool:
    # Read every member even after a one so a missing observed field is an error.
    return any([snapshot[name] != 0 for name in names])


def _mask(snapshot, names):
    value = 0
    for name in names:
        value = (value << 1) | snapshot[name]
    return value


def _has_effect(pre, post, names):
    return _any(pre, names) | _any(post, names)


def _sample_pair(group, input_name, cross_name, input_class, effect, *, fields=None, actual=None):
    values = {input_name: input_class, cross_name: input_class * 2 + int(effect)}
    if fields is not None:
        values.update({name: int(_any(actual, pins)) for name, pins in fields.items()})
    group.sample(values)


class MSHRCtlCoverage:
    """Per-environment Monitor coverage; one instance per test.

    The Monitor supplies complete actual pin snapshots, before and after the
    same rising edge, and its independent quiet-history eligibility. It must
    compare those snapshots and check the planned completion window separately.
    These methods have no pin writes or clock advances.
    """

    def __init__(self, *, capture=True):
        self.reset = RESET.instantiate("mshr_ctl.reset", capture=capture)
        self.dispatch = DISPATCH.instantiate("mshr_ctl.dispatch", capture=capture)
        self.response = RESPONSE.instantiate("mshr_ctl.response", capture=capture)
        self.credit = CREDIT.instantiate("mshr_ctl.credit", capture=capture)
        self.feedback = PIPE_FEEDBACK.instantiate("mshr_ctl.pipe_feedback", capture=capture)
        self.data_source = DATA_SOURCE.instantiate("mshr_ctl.data_source", capture=capture)
        self.telemetry = TELEMETRY.instantiate("mshr_ctl.telemetry", capture=capture)
        self.groups = (self.reset, self.dispatch, self.response, self.credit,
                       self.feedback, self.data_source, self.telemetry)
        self._reset_edges = 0
        self._quiet_edges = 0
        self._reset_window_seen = False
        self._first_noop_address = None

    def sample_reset_window(self, actual, *, quiet_history):
        """Observe reset asserted and settled before its first rising edge."""
        if not quiet_history or actual["reset"] != 1 or _any(actual, QUIET_INPUTS):
            return
        # CASE-RESET-QUIET calls for all four consumers ready. The fixture's
        # setup-only reset (ready=0) does not count toward that scenario.
        if _mask(actual, READY_PINS) != 15:
            return
        self._reset_window_seen = True
        self._reset_edges = 0
        self._quiet_edges = 0
        self._first_noop_address = None
        effect = _any(actual, SLOT_VALIDS + SEND_VALIDS)
        _sample_pair(self.reset, "reset_phase", "phase_x_empty", 0, effect)

    def sample_cycle(self, pre, post, *, quiet_history):
        """Monitor call after a real full rising-edge sample pair.

        Every pre and post field is actual. A non-Q producer event invalidates
        Q sampling; an unexpected DUT output remains visible in the observation
        class and must independently fail the owning checker.
        """
        if not quiet_history or _any(pre, QUIET_INPUTS) or _any(post, QUIET_INPUTS):
            self._quiet_edges = 0
            self._reset_edges = 0
            self._reset_window_seen = False
            self._first_noop_address = None
            return
        empty_effect = _has_effect(pre, post, SLOT_VALIDS + SEND_VALIDS)
        if pre["reset"] == 1 and post["reset"] == 1:
            self._quiet_edges = 0
            self._reset_edges += 1
            if _mask(pre, READY_PINS) != 15 or _mask(post, READY_PINS) != 15:
                self._reset_window_seen = False
            if self._reset_window_seen and self._reset_edges <= 2:
                _sample_pair(self.reset, "reset_phase", "phase_x_empty", self._reset_edges, empty_effect)
            return
        if pre["reset"] or post["reset"]:
            return
        self._quiet_edges += 1
        if self._reset_window_seen and self._reset_edges >= 2 and _mask(pre, READY_PINS) == 15:
            _sample_pair(self.reset, "reset_phase", "phase_x_empty", 3, empty_effect)

        ready = _mask(pre, READY_PINS)
        dispatch_effect = _has_effect(pre, post, SEND_VALIDS)
        _sample_pair(self.dispatch, "ready_mask", "ready_x_no_delivery", ready, dispatch_effect)

        response_mask = (4 * _any(pre, RXRSP_PAYLOAD)
                         + 2 * _any(pre, RXDAT_PAYLOAD)
                         + _any(pre, SINKC_PAYLOAD))
        response_effect = _has_effect(pre, post, SLOT_VALIDS + ("io_dataRefill_valid", "io_toTXRSP_valid"))
        _sample_pair(self.response, "invalid_payload_mask", "payload_x_no_effect",
                     response_mask, response_effect, fields=RESP_FIELDS, actual=pre)

        opcode = pre["io_resps_rxrsp_respInfo_chiOpcode"]
        ack_class = 1 if opcode == 3 else 2 if _any(pre, RXRSP_PAYLOAD) else 0
        feedback_effect = _has_effect(pre, post, QUERY_VALIDS + ("io_toTXREQ_valid", "io_mshrTask_valid"))
        _sample_pair(self.credit, "invalid_ack_payload", "ack_x_no_query_or_send",
                     ack_class, feedback_effect, fields=CREDIT_FIELDS, actual=pre)
        feedback_mask = (4 * _any(pre, RXRSP_PAYLOAD)
                         + 2 * _any(pre, REPLACEMENT_PAYLOAD)
                         + _any(pre, MERGE_PAYLOAD))
        _sample_pair(self.feedback, "invalid_feedback_mask", "feedback_x_no_effect",
                     feedback_mask, feedback_effect, fields=FEEDBACK_FIELDS, actual=pre)

        address = (pre["io_nestedwb_set"], pre["io_nestedwb_tag"])
        if self._first_noop_address is None:
            self._first_noop_address = address
        address_class = int(address != self._first_noop_address)
        nested_effect = _has_effect(pre, post, SLOT_VALIDS + ("io_nestedwbDataId_valid", "io_mshrTask_valid"))
        _sample_pair(self.data_source, "noop_address_history", "address_x_no_notification", address_class, nested_effect)

        # Perf is an initialized-history observation only. Never sample its
        # arbitrary power-on/reset contents as a functional zero.
        if self._quiet_edges >= 2:
            last = pre["io_resps_rxdat_respInfo_last"]
            event_effect = (_has_effect(pre, post, ("io_dataRefill_valid", "io_l2Miss"))
                            | _any(post, PERF_OUTPUTS))
            _sample_pair(self.telemetry, "invalid_last", "last_x_zero_events", last, event_effect)
