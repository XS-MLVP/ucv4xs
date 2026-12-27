"""RequestArb leaf-level functional coverage.

Six groups follow docs/spec/verification/request_arb.md. All positive-weight
points have the default 100% goal. The joint points below encode constrained
crosses as explicit reachable tuples (rather than an unrestricted Cartesian
product). They record observed inputs, events and identities only.

The consumer is fed once per complete monitor observation, after the checker
has compared that observation. The checker and its per-UID completion ledger
remain separate evidence. Leaf-level characterization, including encoding
and index pressure, cannot close the independent producer/consumer gaps.
"""

from dataclasses import dataclass
from itertools import product
from typing import Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef


# Static association and scope for the five deferred checkpoints. These are
# unobservable at this leaf and have no synthetic hit or zero-weight bin.
PARENT_GAPS = {
    "CK-PARENT-BOUNDARY": ("S-PARENT-BOUNDARY", "OPEN-PARENT-01",
                           "producer legality, s3, actual storage and retirement"),
    "CK-DIR-CONSUMER": ("S-DIR-CONSUMER", "OPEN-DIR-01",
                        "directory return, initialization, retry and CMO"),
    "CK-HINT-CONSUMER": ("S-HINT-CONSUMER", "OPEN-BUF-01",
                         "real s1/main queues, retry, arbitration and consumption"),
    "CK-BUF-CONSUMER": ("S-BUF-CONSUMER", "OPEN-BUF-01",
                        "resource allocation, read response and release"),
    "CK-RESET-CONSUMER": ("S-RESET-CONSUMER", "OPEN-RESET-01",
                          "system reset isolation and in-flight disposition"),
}
OBSERVATION_GAPS = {
    "CK-HINT-STALL": "C full while directory busy or Sink closed: cannot independently observe shared permission",
    "CK-INPUT-STABLE": "controlled hold assumption; real producer legality is OPEN-PARENT-01",
}
SOURCE_PREFIX = {"A": "io_sinkA", "B": "io_sinkB", "C": "io_sinkC", "M": "io_mshrTask"}
SINKS = ("A", "B", "C")
SINK_BLOCKS = {
    s: (f"io_fromMSHRCtl_block{s}_s1", f"io_fromMainPipe_block{s}_s1",
        f"io_fromGrantBuffer_blockSinkReqEntrance_block{s}_s1")
    + (("io_fromTXDAT_blockSinkBReqEntrance", "io_fromTXRSP_blockSinkBReqEntrance")
       if s == "B" else ())
    for s in SINKS
}
MSHR_BLOCKS = tuple(f"io_from{s}_blockMSHRReqEntrance"
                    for s in ("GrantBuffer", "TXDAT", "TXRSP", "TXREQ"))
UNUSED_FIELDS = ("io_fromMSHRCtl_blockG_s1",
                 "io_fromGrantBuffer_blockSinkReqEntrance_blockG_s1") + tuple(
    f"io_msInfo_{i}_{field}"
    for i in range(16)
    for field in (
        "valid", "bits_channel", "bits_set", "bits_way", "bits_reqTag",
        "bits_reqSource", "bits_reqTimer", "bits_willFree", "bits_aliasTask",
        "bits_needRelease", "bits_blockRefill", "bits_meta_dirty",
        "bits_meta_state", "bits_meta_clients", "bits_meta_alias",
        "bits_meta_prefetch", "bits_meta_prefetchSrc", "bits_meta_accessed",
        "bits_meta_tagErr", "bits_meta_dataErr", "bits_meta_cdpPfDepth",
        "bits_metaTag", "bits_dirHit", "bits_isAcqOrPrefetch", "bits_isPrefetch",
        "bits_param", "bits_mergeA", "bits_w_grantfirst", "bits_w_grantlast",
        "bits_w_grant", "bits_s_release", "bits_s_refill", "bits_s_cmoresp",
        "bits_s_cmometaw", "bits_w_releaseack", "bits_w_replResp",
        "bits_w_rprobeacklast", "bits_replaceData", "bits_releaseToClean",
    )
)
# Encode categorical bins to integers so the native API receives scalar
# values. Each point's descriptive bin names retain the exact joint identity.
BIN_CODES = {}


def point(name, description, labels):
    labels = tuple(labels)
    assert len(labels) == len(set(labels)), name
    BIN_CODES[name] = {label: index for index, label in enumerate(labels)}
    return CoverPointDef(name, {str(label): Bin.values(index)
                                for label, index in BIN_CODES[name].items()},
                         description=description)


def joint(*axes):
    return (".".join(str(v) for v in values) for values in product(*axes))


# CK-SINK: presented valid mask and actual accepting source. Lower priority
# winners have a legal history with higher inputs individually disqualified.
G_SINK = CoverGroupDef("G-SINK", (
    point("idle_ready", "CK-SINK S-SINK-SELECT: pre-edge ready with no valid",
          ("open", "closed")),
    point("competition_winner", "CK-SINK S-SINK-SELECT: joint offered mask x actual handshake",
          (f"{mask}.{s}" for mask in range(1, 8) for i, s in enumerate(SINKS)
           if mask & (1 << i))),
    point("sink_block", "CK-SINK S-SINK-SELECT: single feedback x actual refusal and lower-source acceptance",
          (f"{gate}.{outcome}" for i, source in enumerate(SINKS)
           for gate in SINK_BLOCKS[source] for outcome in ("none", *SINKS[:i]))),
    point("tx_other_source", "CK-SINK: B-only TX feedback x observed non-B acceptance",
          joint(("TXDAT", "TXRSP"), ("A", "C"))),
    point("sink_wait", "CK-SINK-WAIT S-SINK-WAIT: pre-edge candidate/handshakes, post-edge pipe",
          ("shared_no_fallback", "directory_busy", "all_disqualified",
           "no_offer", "old_wait", "old_release", "dual_accept")),
    point("feedback_pair", "CK-FEEDBACK-UNUSED S-FEEDBACK-UNUSED: differential actual snapshots",
          (*UNUSED_FIELDS, "combined", "used_feedback_control")),
    point("held_source", "CK-INPUT-STABLE S-INPUT-STABLE: prior unaccepted UID, pre-edge bits and subsequent handshake",
          joint(SOURCE_PREFIX, ("hold", "accept", "reset"))),
    point("source_transition", "CK-INPUT-STABLE: inactive payload change or new UID after accept",
          joint(SOURCE_PREFIX, ("invalid_change", "next_uid"))),
))
G_MSHR = CoverGroupDef("G-MSHR", (
    point("slot_cross", "CK-MSHR CK-MSHR-REPL: old slot kind x actual new accept and old emit",
          ("empty.0.0", "empty.1.0", "ordinary.0.0", "ordinary.0.1",
           "ordinary.1.1", "replacement.0.0", "replacement.0.1")),
    point("entry_block", "CK-MSHR: single entrance feedback x old occupancy and actual refusal/emit",
          joint(MSHR_BLOCKS, ("empty", "ordinary_emit"))),
    point("mshr_event", "CK-MSHR: directory busy accept, old hint and UID-matched commit",
          ("empty_dir_busy", "hold", "release", "replace", "same_id_new_uid",
           "ordinary_dir_busy", "ordinary_g_blocked")),
    point("replacement_wait", "CK-MSHR-REPL S-MSHR-REPL: query event, G/shared feedback, new entrance",
          ("dir_wait", "g_block", "shared_block", "release_refuse_new",
           "new_after_release", "ordinary_control")),
))
G_STALL = CoverGroupDef("G-STALL", (
    point("bank_pair", "CK-STALL S-STALL-BANK: previous actual pipe set x current candidate set x observed result",
          ("0.0.wait", "1.1.wait", "0.1.emit", "1.0.emit")),
    point("bank_exception", "CK-STALL: previous A handshake or current candidate attributes, actual adjacent outcome",
          ("previous_hint_emit", "previous_non_a_wait", "current_hint_emit",
           "current_mshr_wait", "current_channel_wait", "current_opcode_wait",
           "empty_then_emit")),
    point("bank_full_cross", "CK-HINT-STALL S-STALL-HINT: actual adjacent history x full-match input x pipe outcome",
          ("0.0.emit", "1.0.wait", "0.1.wait", "1.1.wait")),
    point("hint_main", "CK-HINT-STALL: old accepted task main opcode x channel predicate x observed emit/wait",
          (*joint((1, 4, 5, 8), ("match_wait", "channel_emit")), "opcode_emit")),
    point("hint_merge", "CK-HINT-STALL: merge opcode x merge/channel controls x actual result",
          (*joint((4, 5), ("match_wait", "channel_emit", "merge_emit")), "opcode_emit")),
    point("hint_c", "CK-HINT-STALL: C valid/qualification, full and observable candidate result",
          ("eligible_wait", "disqualified_lower_emit", "invalid_other_emit",
           "dir_busy_no_emit", "closed_no_emit")),
    point("double_recovery", "CK-HINT-STALL: dual wait, continuing full wait, then same UID emit",
          ("full_remains", "release")),
    point("pipe_source", "CK-PIPE-CAPTURE S-PIPE-CAPTURE: actual source accept or old UID then all task fields at post-edge",
          (*SOURCE_PREFIX, "empty", "candidate_wait")),
    point("pipe_history", "CK-PIPE-CAPTURE: post-edge task identity and previous observed commit",
          ("adjacent_distinct", "empty_after_commit")),
    point("wait_sample", "CK-WAIT-SAMPLE S-WAIT-SAMPLE: pre-edge candidate and directory, no handshake required",
          ("shared", "directory_busy", "replacement_wait", "empty", "recovered")),
))
G_DIR = CoverGroupDef("G-DIR", (
    point("dir_control_cross", "CK-DIR S-DIR-ACCEPT: query class x ready x G x actual directory/pipe event",
          (f'sink.{ready}.{g}.{"query_emit" if ready else "no_query"}'
           for ready in (0, 1) for g in (0, 1))),
    point("old_dir_control", "CK-DIR: actual old slot class x ready x G x query/pipe state",
          (f"{kind}.{ready}.{g}.{outcome}"
           for kind in ("replacement", "ordinary") for ready in (0, 1) for g in (0, 1)
           for outcome in (("emit" if kind == "ordinary" else
                            "blocked" if g else "query_emit" if ready else "query_wait"),))),
    point("dir_shared", "CK-DIR: shared restriction x candidate class x observed no query/emit",
          ("sink", "replacement", "ordinary")),
    point("replacement_attr", "CK-DIR: old input opcode/attribute x actual query or ordinary emit",
          ("opcode1", "opcode2", "opcode4", "opcode5",
           "opcode_negative", "channel_negative", "repl_negative")),
    point("retry_way_cross", "CK-DIR-FIELDS S-DIR-FIELDS: old retry x way x actual query mask",
          (f"{retry}.{way}.{255 if not retry else 255 ^ (1 << way)}"
           for retry in (0, 1) for way in range(8))),
    point("default_mask", "CK-DIR-FIELDS: effective Sink query has 8-bit all-way mask", ("255",)),
    point("prefetch", "CK-DIR-FIELDS: old opcode/dsWen x observed prefetch qualification",
          ("op2_write", "op2_no_write", "other_opcode")),
    point("query_source", "CK-DIR-FIELDS: actual query acceptance and uid-matched payload",
          SOURCE_PREFIX),
    point("opcode_width", "CK-DIR-FIELDS: full observed pipe opcode x query low3 (leaf width pressure)",
          (f"{opcode}.{opcode & 7}" for opcode in range(16))),
    point("maintenance_cross", "CK-DIR-FIELDS: real-time A cmoAll/way x selected non-A or A source",
          joint(SOURCE_PREFIX, (0, 1), range(8))),
    point("maintenance_wait", "CK-DIR-FIELDS: query wait with actual changed A fields", ("changed",)),
    point("entrance", "CK-ENTRANCE S-ENTRANCE: pre-edge notification valid/set vs actual events",
          ("old_meta", "old_shared_off", "old_dir_wait", "repeat_wait", "B", "C",
           "A_no_notice", "unaccepted_no_notice", "invalid_set")),
))
G_BUFFER = CoverGroupDef("G-BUFFER", (
    point("refill_chi", "CK-BUFFER S-BUFFER-READ: post-edge CHI opcode x actual Refill and isolated attributes",
          ("op27", "op21", "op66", "op13", "opcode_negative", "type_negative",
           "repl_negative", "tx_negative")),
    point("refill_up", "CK-BUFFER: post-edge A-up opcode x read output, dsWen/channel/type controls",
          (*joint((1, 2, 4, 5), ("refill", "probe")), "ds_negative",
           "channel_negative", "opcode_negative", "type_negative")),
    point("release_branch", "CK-BUFFER: post-edge Release valid x independent attribute branches",
          ("mshr_down", "mshr_down_negative", "mshr_up", "mshr_up_negative",
           "non_mshr_data", "non_mshr_data_negative", "non_mshr_channel_negative")),
    point("read_pair", "CK-BUFFER: post-edge valid task x actual Refill/Release valid pair",
          ("0.0", "0.1", "1.0", "1.1")),
    point("read_index_cross", "CK-BUFFER: actual valid pair x Release index source, with distinct input indices",
          ("01.mshr", "01.hit", "11.mshr", "11.hit")),
    point("refill_endpoint", "CK-BUFFER: valid actual Refill id (leaf index pressure)", (0, 255)),
    point("release_endpoint", "CK-BUFFER: valid actual Release id x selector (leaf index pressure)",
          joint(("mshr", "hit"), (0, 255))),
    point("source_task_bit", "CK-BUFFER: committed physical source x observed task mshrTask bit (leaf pressure)",
          joint(SOURCE_PREFIX, (0, 1))),
    point("no_stale_reads", "CK-BUFFER: empty post-edge or async reset has no read requests",
          ("empty", "reset")),
    point("hint_c_event", "CK-HINT-EVENT S-HINT-EVENT: pre-edge C event vs source accepted",
          ("C_accept", "C_wait", "A", "B")),
    point("hint_old_event", "CK-HINT-EVENT: old UID with pre-edge event, separate new input",
          ("old_commit", "old_wait", "old_replace", "new_next")),
    point("addresses", "CK-STATUS S-STATUS: four observed addresses, independent A, valid-independent propagation",
          ("distinct", "invalid_update", "old_wait", "old_replace")),
    point("status_phases", "CK-STATUS: pre vec[0]/TX and post vec[1]/TX actual valid combination",
          ("candidate_emit", "candidate_wait", "dir_busy", "empty")),
))
G_RESET = CoverGroupDef("G-RESET", (
    point("reset_prestate", "CK-RESET S-RESET-CLEAR: async assertion after actual entry/pipe history and cleared outputs",
          ("empty", "slot", "pipe", "both")),
    point("reset_probe", "CK-RESET: actual MSHR valid&&ready during reset, post-edge no capture", ("double_high",)),
    point("reset_recovery", "CK-RESET: new observed UID after reset, local cancelled UID ledger", ("new_uid",)),
    point("open_boundary", "CK-RESET-OPEN S-RESET-OPEN: independent release-edge count x actual Sink handshake/ready",
          joint(SINKS, ("1023_closed", "1024_open", "1025_accept"))),
    point("early_mshr", "CK-RESET-OPEN: actual entry and later commit before Sink opens", ("accept", "commit")),
    point("repeat_open", "CK-RESET-OPEN: repeated reset with new independent count and real Sink acceptance",
          ("reopened",)),
))

GROUP_DEFINITIONS = (G_SINK, G_MSHR, G_STALL, G_DIR, G_BUFFER, G_RESET)


# The monitor supplies immutable copies of the complete flat pin snapshots.
# Only this layer (and the environment) knows physical pin names. Test APIs
# describe logical transactions. UIDs are allocated by the driver; the
# checker must compare each observation and match actual events before
# forwarding it here. These records carry no expected values or case labels.
@dataclass(frozen=True)
class CycleObservation:
    cycle: int
    pre: Mapping[str, int]    # stable just before the active rising edge
    post: Mapping[str, int]   # stable following that same edge
    uids: Mapping[str, object]  # A/B/C/M presented UID for each valid source


@dataclass(frozen=True)
class ResetObservation:
    before: Mapping[str, int]  # immediately before asynchronous assertion
    after: Mapping[str, int]   # stable after assertion, before any rising edge


@dataclass(frozen=True)
class FeedbackPair:
    # Paired real captures from independently established identical histories.
    # The checker compares every valid-qualified output and verifies that the
    # histories match except for the intended feedback change.
    baseline: CycleObservation
    changed: CycleObservation


def payload(snapshot, prefix):
    start = prefix + "_bits_"
    return {key[len(start):]: value for key, value in snapshot.items()
            if key.startswith(start)}


def fire(snapshot, prefix):
    return bool(snapshot[prefix + "_valid"] and snapshot[prefix + "_ready"])


def replacement(bits):
    return bool(bits["channel"] & 1 and bits["replTask"]
                and bits["opcode"] in (1, 2, 4, 5))


def hint_main(bits):
    return bool(bits["channel"] & 1 and bits["opcode"] in (1, 4, 5, 8))


def hint_merge(bits):
    return bool(bits["channel"] & 1 and bits["mergeA"]
                and bits["aMergeTask_opcode"] in (4, 5))


def addresses(snapshot):
    return tuple((snapshot[f"io_status_s1_tags_{i}"],
                  snapshot[f"io_status_s1_sets_{i}"]) for i in range(4))


def output_signature(observation):
    """Compare actual qualified output pairs; ignore invalid payloads."""
    result = []
    for snapshot, prefixes in (
        (observation.pre, ("io_dirRead_s1", "io_s1Entrance", "io_mshrHintQInfo",
                           "io_sinkCHintQInfo", "io_status_vec_0", "io_status_vec_toTX_0")),
        (observation.post, ("io_taskToPipe_s2", "io_refillBufRead_s2",
                            "io_releaseBufRead_s2", "io_status_vec_1",
                            "io_status_vec_toTX_1")),
    ):
        for prefix in prefixes:
            valid = snapshot[prefix + "_valid"]
            result.append((prefix, valid, payload(snapshot, prefix) if valid else {}))
        result.append(addresses(snapshot))
        result.append(tuple(snapshot[p + "_ready"] for p in SOURCE_PREFIX.values()))
        result.append(tuple(snapshot["io_dirRead_s1_bits_" + field]
                            for field in ("set", "cmoAll", "cmoWay")))
    return result


# Partition points by the actual definition order. All groups receive at most
# one sample per record. Absent points use the out-of-bin sentinel -1.
_GROUP_NAMES = ("G-SINK", "G-MSHR", "G-STALL", "G-DIR", "G-BUFFER", "G-RESET")
_FIRST_POINTS = ("idle_ready", "slot_cross", "bank_pair", "dir_control_cross",
                 "refill_chi", "reset_prestate")
_point_names = list(BIN_CODES)
_boundaries = [_point_names.index(name) for name in _FIRST_POINTS] + [len(_point_names)]
GROUP_POINTS = {name: tuple(_point_names[a:b])
                for name, a, b in zip(_GROUP_NAMES, _boundaries, _boundaries[1:])}


class RequestArbCoverage:
    """One instance per test environment; do not additionally bind to a clock.

    Call consume(CycleObservation) exactly once after the same-edge DUT
    comparison. Call consume(ResetObservation) at asynchronous assertion
    and consume(FeedbackPair) after a real paired replay comparison.
    Use capture=False for isolated selfchecks. No formal hit is obtained
    merely by constructing a transaction or declaring a scenario.
    """

    def __init__(self, *, capture=True):
        self.groups = {
            name: definition.instantiate(name, capture=capture)
            for name, definition in zip(_GROUP_NAMES, GROUP_DEFINITIONS)
        }
        self.old = None            # (UID, actual accepted input bits)
        self.previous = None       # (source, UID, actual post-edge pipe bits)
        self.last_cycle = None
        self.last_pre = None
        self.last_uids = {}
        self.held = {}
        self.cancelled = set()
        self.emitted = set()
        self.release_edges = 0
        self.reset_count = 0
        self.saw_reset = False
        self.paired_cycles = set()
        self.waiting = set()
        self.double_wait = None
        self.released_replacement = False
        self.replaced_uid = None
        self.last_notice_wait = False
        self.last_candidate = None
        self.last_query_wait = False
        self.last_empty_bank = None

    def consume(self, observation):
        marks = {}
        if isinstance(observation, CycleObservation):
            self._cycle(observation, marks)
        elif isinstance(observation, ResetObservation):
            self._reset(observation, marks)
        elif isinstance(observation, FeedbackPair):
            self._pair(observation, marks)
        else:
            raise TypeError("coverage requires a monitor observation")
        for name, group in self.groups.items():
            points = GROUP_POINTS[name]
            if any(point in marks for point in points):
                values = {point: BIN_CODES[point][marks[point]] if point in marks else -1
                          for point in points}
                group.sample(values)

    @staticmethod
    def _mark(marks, point_name, label):
        # Multiple simultaneously eligible observations for the same category
        # are sampled as separate directed histories, so each point takes a
        # single value at this phase (the first matching bin).
        if label in BIN_CODES[point_name]:
            marks.setdefault(point_name, label)

    def _reset(self, observation, marks):
        before, after = observation.before, observation.after
        if before["reset"] or not after["reset"]:
            raise ValueError("ResetObservation requires low-to-high reset assertion")
        active_pipe = bool(before["io_taskToPipe_s2_valid"])
        prestate = ("both" if self.old and active_pipe else "slot" if self.old
                    else "pipe" if active_pipe else "empty")
        cleared = (not after["io_taskToPipe_s2_valid"]
                   and not after["io_mshrHintQInfo_valid"]
                   and not after["io_refillBufRead_s2_valid"]
                   and not after["io_releaseBufRead_s2_valid"]
                   and not any(after[SOURCE_PREFIX[s] + "_ready"] for s in SINKS))
        if cleared:
            self._mark(marks, "reset_prestate", prestate)
            self._mark(marks, "no_stale_reads", "reset")
        for source in self.held:
            self._mark(marks, "held_source", f"{source}.reset")
        self.cancelled.update(uid for uid, _ in self.held.values())
        if self.old:
            self.cancelled.add(self.old[0])
        self.old = self.previous = None
        self.held.clear()
        self.waiting.clear()
        self.release_edges = 0
        self.reset_count += 1
        self.saw_reset = True
        self.double_wait = self.replaced_uid = self.last_empty_bank = None
        self.released_replacement = self.last_notice_wait = self.last_query_wait = False
        self.last_candidate = self.last_pre = None
        self.last_uids = {}

    def _pair(self, observation, marks):
        baseline, changed = observation.baseline, observation.changed
        pair_id = (baseline.cycle, changed.cycle)
        if baseline.cycle == changed.cycle or pair_id in self.paired_cycles:
            raise ValueError("feedback comparison requires two distinct, previously unpaired captures")
        self.paired_cycles.add(pair_id)
        # Compare actual applied input fields. Equality with an empty
        # history carries no coverage hit.
        if baseline.pre.keys() != changed.pre.keys():
            raise ValueError("feedback captures use different observation sets")
        differing = {key for key in baseline.pre if baseline.pre[key] != changed.pre[key]}
        used = {g for gates in SINK_BLOCKS.values() for g in gates}
        unused = set(UNUSED_FIELDS)
        controls = used | unused | set(MSHR_BLOCKS) | {
            "reset", "io_fromMainPipe_blockG_s1", "io_hint_s1QueueFull",
            "io_dirRead_s1_ready", "io_ATag", "io_ASet",
        }
        inputs = controls | {key for key in baseline.pre
                             if any(key == p + "_valid" or key.startswith(p + "_bits_")
                                    for p in SOURCE_PREFIX.values())}
        if (differing & inputs) - (used | unused):
            return
        active = baseline.post["io_taskToPipe_s2_valid"] or any(
            fire(baseline.pre, prefix) for prefix in SOURCE_PREFIX.values())
        # Inputs known to be the same except feedback are checked by the
        # caller's paired replay ledger. Restrict changed INPUT fields here;
        # output differences are classified by output_signature.
        changed_inputs = differing & (used | unused)
        if not active:
            return
        if changed_inputs and changed_inputs <= unused and output_signature(baseline) == output_signature(changed):
            if len(changed_inputs) == 1:
                self._mark(marks, "feedback_pair", next(iter(changed_inputs)))
            else:
                self._mark(marks, "feedback_pair", "combined")
        elif len(changed_inputs) == 1 and changed_inputs <= used:
            pre_winners = tuple(s for s in SINKS if fire(baseline.pre, SOURCE_PREFIX[s]))
            post_winners = tuple(s for s in SINKS if fire(changed.pre, SOURCE_PREFIX[s]))
            if pre_winners != post_winners:
                self._mark(marks, "feedback_pair", "used_feedback_control")

    def _cycle(self, observation, marks):
        if self.last_cycle is not None and observation.cycle <= self.last_cycle:
            raise ValueError("duplicate or out-of-order coverage edge")
        self.last_cycle = observation.cycle
        pre, post, uids = observation.pre, observation.post, observation.uids
        if pre["reset"]:
            if fire(pre, SOURCE_PREFIX["M"]) and not post["io_taskToPipe_s2_valid"]:
                self._mark(marks, "reset_probe", "double_high")
            if not post["io_refillBufRead_s2_valid"] and not post["io_releaseBufRead_s2_valid"]:
                self._mark(marks, "no_stale_reads", "reset")
            self.previous = None
            return

        self.release_edges += 1
        valid = {s for s, p in SOURCE_PREFIX.items() if pre[p + "_valid"]}
        accepted = {s for s, p in SOURCE_PREFIX.items() if fire(pre, p)}
        bits = {s: payload(pre, p) for s, p in SOURCE_PREFIX.items()}
        for source in valid:
            if source not in uids or len(bits[source]) != 98:
                raise ValueError(f"missing presented UID or task fields for {source}")

        # CK-INPUT-STABLE: use the real preceding refusal and current capture.
        for source, (uid, held_bits) in self.held.items():
            if source in valid and uids[source] == uid and bits[source] == held_bits:
                label = "accept" if source in accepted else "hold"
                self._mark(marks, "held_source", f"{source}.{label}")
        if self.last_pre is not None:
            for source, prefix in SOURCE_PREFIX.items():
                if (source not in valid and not self.last_pre[prefix + "_valid"]
                        and bits[source] != payload(self.last_pre, prefix)):
                    self._mark(marks, "source_transition", f"{source}.invalid_change")
                if (source in valid and fire(self.last_pre, prefix)
                        and uids[source] != self.last_uids.get(source)):
                    self._mark(marks, "source_transition", f"{source}.next_uid")
        self.held = {s: (uids[s], bits[s]) for s in valid - accepted}

        sink_accept = accepted.intersection(SINKS)
        winner = next(iter(sink_accept)) if len(sink_accept) == 1 else None
        is_mshr_accept = "M" in accepted
        old = self.old
        old_kind = "empty" if old is None else "replacement" if replacement(old[1]) else "ordinary"
        pipe_valid = bool(post["io_taskToPipe_s2_valid"])
        pipe_bits = payload(post, "io_taskToPipe_s2")
        old_emit = bool(old and pipe_valid and pre["io_mshrHintQInfo_valid"]
                        and pipe_bits == old[1])
        # Bind actual post-edge data to an actual accepted source or old slot.
        # Unmatched, ambiguous or repeated commits cannot count as UID hits.
        commit = None
        if pipe_valid and len(pipe_bits) == 98:
            if old_emit and not winner:
                commit = ("M", old[0], pipe_bits)
            elif not old and winner and pipe_bits == bits[winner]:
                commit = (winner, uids[winner], pipe_bits)
            if commit and (commit[1] in self.emitted or commit[1] in self.cancelled):
                commit = None
        if commit:
            self.emitted.add(commit[1])

        # Derive the local candidate class from observed presentations and
        # real feedback, never from a testcase name, expected winner or DUT
        # private state. Wait classes require actual absence of commit.
        blocked = {s: [gate for gate in SINK_BLOCKS[s] if pre[gate]] for s in SINKS}
        qualified = [s for s in SINKS if s in valid and not blocked[s]]
        selected = "M" if old else qualified[-1] if qualified else None
        candidate = old[1] if old else bits[selected] if selected else None
        candidate_uid = old[0] if old else uids.get(selected)
        candidate_valid = bool(pre["io_status_vec_0_valid"])
        dir_valid = bool(pre["io_dirRead_s1_valid"])
        dir_ready = int(pre["io_dirRead_s1_ready"])
        dir_fire = dir_valid and dir_ready
        g = int(pre["io_fromMainPipe_blockG_s1"])
        full = bool(pre["io_hint_s1QueueFull"])
        prev = self.previous
        prev_hint = bool(prev and prev[0] == "A" and prev[2]["opcode"] == 5)
        current_hint = bool(candidate and not candidate["mshrTask"] and
                            candidate["channel"] & 1 and candidate["opcode"] == 5)
        same_bank = bool(prev and candidate and
                         (prev[2]["set"] & 1) == (candidate["set"] & 1))
        bank = bool(candidate_valid and same_bank and not prev_hint and not current_hint)
        full_match = bool(full and ((old and (hint_main(old[1]) or hint_merge(old[1])))
                                   or (not old and "C" in qualified)))
        shared = bank or full_match
        open_window = self.release_edges >= 1025
        offer_mask = sum(1 << i for i, s in enumerate(SINKS) if s in valid)

        self._sink(marks, pre, valid, candidate_valid, pipe_valid, qualified,
                   blocked, offer_mask, winner, commit, old, old_emit,
                   dir_ready, dir_fire, open_window, shared, is_mshr_accept)
        self._mshr(marks, pre, old, old_kind, old_emit, is_mshr_accept,
                   valid, bits["M"], uids.get("M"), dir_ready, dir_valid,
                   dir_fire, g, shared, pipe_valid)
        self._stall(marks, old, candidate, candidate_uid, candidate_valid, prev,
                    prev_hint, current_hint, same_bank, bank, full_match, full,
                    qualified, valid, winner, commit, pipe_valid, dir_ready,
                    dir_valid, old_kind, open_window, shared, selected, g)
        self._directory(marks, pre, old, old_kind, candidate, selected, winner,
                        commit, pipe_valid, open_window, shared, dir_ready,
                        dir_valid, dir_fire, g, valid)
        self._buffer(marks, pre, post, old, old_emit, winner, valid, commit,
                     pipe_valid, candidate_valid, is_mshr_accept, dir_ready,
                     qualified, dir_fire)
        self._release(marks, pre, post, valid, accepted, commit)

        if commit and commit[1] in self.waiting:
            self._mark(marks, "wait_sample", "recovered")
            self.waiting.remove(commit[1])
        if candidate_uid is not None and not pipe_valid:
            self.waiting.add(candidate_uid)
        self.released_replacement = bool(old_kind == "replacement" and old_emit)
        if commit and commit[1] == self.replaced_uid:
            self.replaced_uid = None
        if old_emit and is_mshr_accept:
            self.replaced_uid = uids["M"]
        if old_emit:
            self.old = None
        if is_mshr_accept:
            # The independent checker separately rejects overwrites on refusal.
            self.old = (uids["M"], bits["M"])
        self.last_empty_bank = prev[2]["set"] & 1 if prev and not pipe_valid else None
        self.previous = commit
        self.last_query_wait = bool(dir_valid and not dir_ready)
        self.last_candidate = candidate_uid
        self.last_pre = dict(pre)
        self.last_uids = dict(uids)

    def _sink(self, marks, pre, valid, candidate_valid, pipe_valid, qualified,
              blocked, mask, winner, commit, old, old_emit, dir_ready, dir_fire,
              open_window, shared, mshr_accept):
        mark = self._mark
        if not mask and not old:
            mark(marks, "idle_ready", "open" if any(pre[SOURCE_PREFIX[s] + "_ready"] for s in SINKS) else "closed")
            if not pipe_valid:
                mark(marks, "sink_wait", "no_offer")
        if winner and commit and dir_fire:
            mark(marks, "competition_winner", f"{mask}.{winner}")
            if winner != "B":
                for tx in ("TXDAT", "TXRSP"):
                    if pre[f"io_from{tx}_blockSinkBReqEntrance"]:
                        mark(marks, "tx_other_source", f"{tx}.{winner}")
            if mshr_accept:
                mark(marks, "sink_wait", "dual_accept")
        if old and mask and not winner:
            mark(marks, "sink_wait", "old_release" if old_emit else "old_wait")
        if not old and open_window and not winner and not pipe_valid:
            if len(qualified) >= 2 and shared and candidate_valid and dir_ready:
                mark(marks, "sink_wait", "shared_no_fallback")
            elif qualified and not dir_ready and not candidate_valid:
                mark(marks, "sink_wait", "directory_busy")
            elif mask and not qualified and not candidate_valid:
                mark(marks, "sink_wait", "all_disqualified")
        if not old and open_window and dir_ready and not shared:
            all_active = [g for gates in blocked.values() for g in gates]
            if len(all_active) == 1:
                for source in SINKS:
                    if source in valid and blocked[source] and not pre[SOURCE_PREFIX[source] + "_ready"]:
                        outcome = winner if winner and commit and dir_fire else "none"
                        if outcome == "none" and (qualified or pipe_valid):
                            continue
                        mark(marks, "sink_block", f"{all_active[0]}.{outcome}")

    def _mshr(self, marks, pre, old, kind, emitted, accepted, valid, new_bits,
              new_uid, dir_ready, dir_valid, dir_fire, g, shared, pipe_valid):
        mark = self._mark
        mark(marks, "slot_cross", f"{kind}.{int(accepted)}.{int(emitted)}")
        entry_blocks = [gate for gate in MSHR_BLOCKS if pre[gate]]
        if "M" in valid and not accepted and len(entry_blocks) == 1:
            if not old:
                mark(marks, "entry_block", f"{entry_blocks[0]}.empty")
            elif kind == "ordinary" and emitted:
                mark(marks, "entry_block", f"{entry_blocks[0]}.ordinary_emit")
        if old is None and accepted and not dir_ready and not pipe_valid:
            mark(marks, "mshr_event", "empty_dir_busy")
        elif old and emitted and accepted and new_uid != old[0]:
            if old[1]["mshrId"] == new_bits["mshrId"]:
                mark(marks, "mshr_event", "same_id_new_uid")
            else:
                mark(marks, "mshr_event", "replace")
        elif old and emitted:
            if kind == "ordinary" and not dir_ready:
                mark(marks, "mshr_event", "ordinary_dir_busy")
            elif kind == "ordinary" and g:
                mark(marks, "mshr_event", "ordinary_g_blocked")
            else:
                mark(marks, "mshr_event", "release")
        elif old and not pipe_valid and shared:
            mark(marks, "mshr_event", "hold")

        if kind == "replacement":
            if dir_fire and emitted and "M" in valid and not accepted:
                mark(marks, "replacement_wait", "release_refuse_new")
            elif not pipe_valid and not accepted:
                if dir_valid and not dir_ready:
                    mark(marks, "replacement_wait", "dir_wait")
                elif g and not shared and not dir_valid:
                    mark(marks, "replacement_wait", "g_block")
                elif shared and not g and not dir_valid:
                    mark(marks, "replacement_wait", "shared_block")
        elif self.released_replacement and accepted:
            mark(marks, "replacement_wait", "new_after_release")
        elif kind == "ordinary" and emitted and (not dir_ready or g) and not dir_fire:
            mark(marks, "replacement_wait", "ordinary_control")

    def _stall(self, marks, old, candidate, uid, candidate_valid, prev,
               prev_hint, current_hint, same_bank, bank, full_match, full,
               qualified, valid, winner, commit, pipe_valid, dir_ready,
               dir_valid, old_kind, open_window, shared, selected, g):
        mark = self._mark
        emit = bool(commit and commit[1] == uid)
        wait = not pipe_valid
        isolated_dir = old_kind == "ordinary" or (dir_ready and not (old_kind == "replacement" and g))
        if candidate and candidate_valid and isolated_dir:
            curr_bank = candidate["set"] & 1
            if prev and not full_match and not prev_hint and not current_hint:
                if (same_bank and wait and prev[2]["set"] != candidate["set"]) or (not same_bank and emit):
                    mark(marks, "bank_pair", f'{prev[2]["set"] & 1}.{curr_bank}.{"emit" if emit else "wait"}')
            if same_bank and not full_match:
                if prev_hint and not current_hint and emit:
                    mark(marks, "bank_exception", "previous_hint_emit")
                elif current_hint and not prev_hint and emit:
                    mark(marks, "bank_exception", "current_hint_emit")
                elif wait and not prev_hint and not current_hint:
                    if prev[0] != "A" and prev[2]["opcode"] == 5:
                        mark(marks, "bank_exception", "previous_non_a_wait")
                    elif candidate["opcode"] == 5 and candidate["mshrTask"] and candidate["channel"] & 1:
                        mark(marks, "bank_exception", "current_mshr_wait")
                    elif candidate["opcode"] == 5 and not candidate["mshrTask"] and not candidate["channel"] & 1:
                        mark(marks, "bank_exception", "current_channel_wait")
                    elif candidate["opcode"] != 5 and not candidate["mshrTask"] and candidate["channel"] & 1:
                        mark(marks, "bank_exception", "current_opcode_wait")
            if prev is None and self.last_empty_bank == curr_bank and emit:
                mark(marks, "bank_exception", "empty_then_emit")
            if (shared and wait) or (not shared and emit):
                mark(marks, "bank_full_cross", f'{int(bank)}.{int(full_match)}.{"emit" if emit else "wait"}')
        if old and candidate_valid and full and not bank and isolated_dir:
            b = old[1]
            op, mop = b["opcode"], b["aMergeTask_opcode"]
            ch = bool(b["channel"] & 1)
            if op in (1, 4, 5, 8) and not b["mergeA"]:
                if ch and wait:
                    mark(marks, "hint_main", f"{op}.match_wait")
                elif not ch and emit:
                    mark(marks, "hint_main", f"{op}.channel_emit")
            elif op not in (1, 4, 5, 8) and not b["mergeA"] and ch and emit:
                mark(marks, "hint_main", "opcode_emit")
            if op not in (1, 4, 5, 8) and mop in (4, 5):
                if ch and b["mergeA"] and wait:
                    mark(marks, "hint_merge", f"{mop}.match_wait")
                elif not ch and b["mergeA"] and emit:
                    mark(marks, "hint_merge", f"{mop}.channel_emit")
                elif ch and not b["mergeA"] and emit:
                    mark(marks, "hint_merge", f"{mop}.merge_emit")
            elif op not in (1, 4, 5, 8) and ch and b["mergeA"] and emit:
                mark(marks, "hint_merge", "opcode_emit")
        if not old and full:
            if "C" in qualified and wait:
                if not open_window:
                    mark(marks, "hint_c", "closed_no_emit")
                elif not dir_ready:
                    mark(marks, "hint_c", "dir_busy_no_emit")
                elif candidate_valid and not bank:
                    mark(marks, "hint_c", "eligible_wait")
            elif winner in ("A", "B") and emit:
                mark(marks, "hint_c", "disqualified_lower_emit" if "C" in valid else "invalid_other_emit")
        if bank and full_match and wait and uid is not None:
            self.double_wait = (uid, False)
        elif self.double_wait and uid == self.double_wait[0]:
            if full_match and not bank and wait:
                mark(marks, "double_recovery", "full_remains")
                self.double_wait = (uid, True)
            elif emit and self.double_wait[1]:
                mark(marks, "double_recovery", "release")
                self.double_wait = None
        if commit:
            mark(marks, "pipe_source", commit[0])
            if prev and prev[1] != commit[1]:
                mark(marks, "pipe_history", "adjacent_distinct")
        elif wait:
            mark(marks, "pipe_source", "candidate_wait" if candidate_valid else "empty")
            if prev:
                mark(marks, "pipe_history", "empty_after_commit")
            if candidate_valid and shared:
                mark(marks, "wait_sample", "shared")
            elif old_kind == "replacement" and dir_valid and not dir_ready:
                mark(marks, "wait_sample", "replacement_wait")
            elif not old and qualified and not dir_ready and not candidate_valid and open_window:
                mark(marks, "wait_sample", "directory_busy")
            elif not selected and not candidate_valid:
                mark(marks, "wait_sample", "empty")


    def _directory(self, marks, pre, old, kind, candidate, selected, winner,
                   commit, pipe_valid, open_window, shared, ready, valid, fire_dir,
                   g, valid_sources):
        mark = self._mark
        if candidate and (open_window or old):
            if shared and not valid and not pipe_valid:
                mark(marks, "dir_shared", "sink" if not old else kind)
            elif not shared:
                if not old:
                    event = "query_emit" if fire_dir and commit else "no_query" if not valid and not pipe_valid else "other"
                    mark(marks, "dir_control_cross", f"sink.{ready}.{g}.{event}")
                else:
                    event = ("query_emit" if fire_dir and commit else "emit" if commit and not valid
                             else "query_wait" if valid and not ready and not pipe_valid
                             else "blocked" if not valid and not pipe_valid else "other")
                    mark(marks, "old_dir_control", f"{kind}.{ready}.{g}.{event}")
        if old and not shared:
            b = old[1]
            if kind == "replacement" and fire_dir and commit:
                mark(marks, "replacement_attr", f'opcode{b["opcode"]}')
            elif kind == "ordinary" and commit and not valid:
                if b["channel"] & 1 and b["replTask"] and b["opcode"] not in (1, 2, 4, 5):
                    mark(marks, "replacement_attr", "opcode_negative")
                elif not b["channel"] & 1 and b["replTask"] and b["opcode"] in (1, 2, 4, 5):
                    mark(marks, "replacement_attr", "channel_negative")
                elif b["channel"] & 1 and not b["replTask"] and b["opcode"] in (1, 2, 4, 5):
                    mark(marks, "replacement_attr", "repl_negative")
        if valid and old:
            mask = pre["io_dirRead_s1_bits_wayMask"]
            b = old[1]
            mark(marks, "retry_way_cross", f'{b["mshrRetry"]}.{b["way"]}.{mask}')
            pf = bool(pre["io_dirRead_s1_bits_replacerInfo_refill_prefetch"])
            if kind == "replacement":
                if b["opcode"] == 2 and b["dsWen"] and pf:
                    mark(marks, "prefetch", "op2_write")
                elif b["opcode"] == 2 and not b["dsWen"] and not pf:
                    mark(marks, "prefetch", "op2_no_write")
                elif b["opcode"] != 2 and not pf:
                    mark(marks, "prefetch", "other_opcode")
        if fire_dir and commit:
            mark(marks, "query_source", commit[0])
            if not old:
                mark(marks, "default_mask", str(pre["io_dirRead_s1_bits_wayMask"]))
            mark(marks, "opcode_width",
                 f'{commit[2]["opcode"]}.{pre["io_dirRead_s1_bits_replacerInfo_opcode"]}')
        # Actual realtime maintenance propagation is observable even when
        # directory valid is low. Use an actually selected candidate and
        # output values, preserving the independent A input comparison.
        a = SOURCE_PREFIX["A"]
        all_way = pre["io_dirRead_s1_bits_cmoAll"]
        way = pre["io_dirRead_s1_bits_cmoWay"]
        if candidate and selected and (valid or winner or old):
            if all_way == pre[a + "_bits_cmoAll"] and way == pre[a + "_bits_way"]:
                mark(marks, "maintenance_cross", f"{selected}.{all_way}.{way}")
        if valid and not ready and self.last_query_wait and self.last_pre is not None:
            if (all_way, way) != (self.last_pre["io_dirRead_s1_bits_cmoAll"],
                                   self.last_pre["io_dirRead_s1_bits_cmoWay"]):
                mark(marks, "maintenance_wait", "changed")

        notification = bool(pre["io_s1Entrance_valid"])
        nset = pre["io_s1Entrance_bits_set"]
        if old and old[1]["metaWen"] and nset == old[1]["set"]:
            if notification:
                mark(marks, "entrance", "old_meta" if fire_dir or kind == "ordinary"
                     else "repeat_wait" if self.last_notice_wait else "old_dir_wait")
            elif shared:
                mark(marks, "entrance", "old_shared_off")
        elif winner in ("B", "C") and notification and nset == pre[SOURCE_PREFIX[winner] + "_bits_set"]:
            mark(marks, "entrance", winner)
        elif not notification:
            if winner == "A":
                mark(marks, "entrance", "A_no_notice")
            elif valid_sources.intersection(("B", "C")) and not winner:
                mark(marks, "entrance", "unaccepted_no_notice")
            elif nset == pre[SOURCE_PREFIX["B"] + "_bits_set"]:
                mark(marks, "entrance", "invalid_set")
        self.last_notice_wait = bool(old and notification and not fire_dir and not pipe_valid)

    def _buffer(self, marks, pre, post, old, old_emit, winner, valid,
                commit, pipe_valid, candidate_valid, new_accept, dir_ready,
                qualified, dir_fire):
        mark = self._mark
        refill = int(post["io_refillBufRead_s2_valid"])
        release = int(post["io_releaseBufRead_s2_valid"])
        if commit:
            source, uid, b = commit
            self._read_classes(marks, b, refill, release)
            mark(marks, "source_task_bit", f'{source}.{b["mshrTask"]}')
            mark(marks, "read_pair", f"{refill}.{release}")
            refill_id = post["io_refillBufRead_s2_bits_id"]
            release_id = post["io_releaseBufRead_s2_bits_id"]
            if refill and refill_id == b["mshrId"]:
                mark(marks, "refill_endpoint", refill_id)
            if release:
                index_source = "hit" if b["snpHitRelease"] else "mshr"
                if b["snpHitReleaseIdx"] != b["mshrId"]:
                    if release_id == b["snpHitReleaseIdx" if index_source == "hit" else "mshrId"]:
                        mark(marks, "read_index_cross", f"{refill}{release}.{index_source}")
                        mark(marks, "release_endpoint", f"{index_source}.{release_id}")
        elif not pipe_valid and not refill and not release:
            mark(marks, "no_stale_reads", "empty")

        c_hint = bool(pre["io_sinkCHintQInfo_valid"])
        m_hint = bool(pre["io_mshrHintQInfo_valid"])
        if winner == "C" and c_hint and commit and payload(pre, "io_sinkCHintQInfo") == commit[2]:
            mark(marks, "hint_c_event", "C_accept")
        elif not c_hint:
            if winner in ("A", "B"):
                mark(marks, "hint_c_event", winner)
            elif "C" in valid and winner is None:
                mark(marks, "hint_c_event", "C_wait")
        if old and not m_hint and not pipe_valid:
            mark(marks, "hint_old_event", "old_wait")
        elif old_emit and commit and payload(pre, "io_mshrHintQInfo") == old[1]:
            if new_accept:
                mark(marks, "hint_old_event", "old_replace")
            elif commit[1] == self.replaced_uid:
                mark(marks, "hint_old_event", "new_next")
            else:
                mark(marks, "hint_old_event", "old_commit")

        addrs = addresses(pre)
        independent = (pre["io_ATag"], pre["io_ASet"])
        a = SOURCE_PREFIX["A"]
        if len(set(addrs)) == 4 and addrs[2] == independent and independent != (pre[a + "_bits_tag"], pre[a + "_bits_set"]):
            mark(marks, "addresses", "distinct")
        elif self.last_pre is not None and not valid and addresses(self.last_pre) != addrs:
            mark(marks, "addresses", "invalid_update")
        elif old and new_accept and old_emit and addresses(post)[3] != addrs[3]:
            mark(marks, "addresses", "old_replace")
        elif old and not pipe_valid:
            mark(marks, "addresses", "old_wait")

        if (bool(pre["io_status_vec_toTX_0_valid"]) == candidate_valid
                and bool(post["io_status_vec_toTX_1_valid"]) == pipe_valid
                and bool(post["io_status_vec_1_valid"]) == pipe_valid):
            if candidate_valid and commit:
                mark(marks, "status_phases", "candidate_emit")
            elif candidate_valid and not pipe_valid:
                mark(marks, "status_phases", "candidate_wait")
            elif qualified and not dir_ready and not candidate_valid and not pipe_valid and not old:
                mark(marks, "status_phases", "dir_busy")
            elif not candidate_valid and not pipe_valid:
                mark(marks, "status_phases", "empty")

    def _read_classes(self, marks, b, refill, release):
        """Leaf data-attribute equivalence classes, actual observed read bits."""
        mark = self._mark
        typ = bool(b["mshrTask"])
        a = bool(b["channel"] & 1)
        bchannel = bool(b["channel"] & 2)
        op = b["opcode"]
        op_up = op in (1, 5) or (op in (2, 4) and b["dsWen"])
        a_up = a and op_up
        probe = bool(b["useProbeData"])
        down = bool(b["readProbeDataDown"])
        tx = bool(b["txChannel"] & 1)
        repl = bool(b["replTask"])
        chi = b["chiOpcode"]
        chi_match = chi in (0x1B, 0x15, 0x42, 0x0D)

        # Isolate each Refill branch; other branch must be unable to create a
        # false hit. Negative classes require actual no-read.
        if not (a_up and not probe):
            if typ and repl and tx and chi_match and refill:
                mark(marks, "refill_chi", f"op{chi}")
            elif not refill:
                if typ and repl and tx and not chi_match:
                    mark(marks, "refill_chi", "opcode_negative")
                elif not typ and repl and tx and chi_match:
                    mark(marks, "refill_chi", "type_negative")
                elif typ and not repl and tx and chi_match:
                    mark(marks, "refill_chi", "repl_negative")
                elif typ and repl and not tx and chi_match:
                    mark(marks, "refill_chi", "tx_negative")
        if not (repl and tx and chi_match):
            if typ and a_up and not probe and refill:
                mark(marks, "refill_up", f"{op}.refill")
            elif typ and a_up and probe and not refill and release and not down:
                mark(marks, "refill_up", f"{op}.probe")
            elif not refill and not probe:
                if typ and a and op in (2, 4) and not b["dsWen"]:
                    mark(marks, "refill_up", "ds_negative")
                elif typ and not a and op_up:
                    mark(marks, "refill_up", "channel_negative")
                elif typ and a and op not in (1, 2, 4, 5):
                    mark(marks, "refill_up", "opcode_negative")
                elif not typ and a_up:
                    mark(marks, "refill_up", "type_negative")

        hit_data = bool(b["snpHitReleaseWithData"])
        if typ:
            if down and not (a_up and probe) and release:
                mark(marks, "release_branch", "mshr_down")
            elif a_up and probe and not down and release:
                mark(marks, "release_branch", "mshr_up")
            elif not release and not down:
                if a_up and not probe:
                    mark(marks, "release_branch", "mshr_up_negative")
                elif not a_up and not probe:
                    mark(marks, "release_branch", "mshr_down_negative")
        elif release and bchannel and hit_data:
            mark(marks, "release_branch", "non_mshr_data")
        elif not release:
            if bchannel and not hit_data:
                mark(marks, "release_branch", "non_mshr_data_negative")
            elif not bchannel and hit_data:
                mark(marks, "release_branch", "non_mshr_channel_negative")

    def _release(self, marks, pre, post, valid, accepted, commit):
        mark = self._mark
        edge = self.release_edges
        if edge < 1025:
            if "M" in accepted:
                mark(marks, "early_mshr", "accept")
            elif commit and commit[0] == "M":
                mark(marks, "early_mshr", "commit")
        if self.saw_reset and commit and commit[1] not in self.cancelled:
            mark(marks, "reset_recovery", "new_uid")
        for source in SINKS:
            # Isolate each source with other permits open and no slot/history.
            if (valid != {source} or self.old is not None or self.previous is not None
                    or not pre["io_dirRead_s1_ready"] or pre["io_hint_s1QueueFull"]
                    or any(pre[gate] for gate in SINK_BLOCKS[source])):
                continue
            prefix = SOURCE_PREFIX[source]
            before = bool(pre[prefix + "_ready"])
            after = bool(post[prefix + "_ready"])
            if edge == 1023 and not before and not after:
                mark(marks, "open_boundary", f"{source}.1023_closed")
            elif edge == 1024 and not before and after:
                mark(marks, "open_boundary", f"{source}.1024_open")
            elif edge == 1025 and source in accepted and commit and commit[0] == source:
                mark(marks, "open_boundary", f"{source}.1025_accept")
                if self.reset_count >= 1:
                    mark(marks, "repeat_open", "reopened")


# Exact IDs used by stage audits and later coverage/collection consistency
# selftests. The named points above carry sampled values; deferred IDs have
# an explicit reason in PARENT_GAPS, no sampling entry.
CHECKPOINT_POINTS = {
    "CK-SINK": ("idle_ready", "competition_winner", "sink_block", "tx_other_source"),
    "CK-SINK-WAIT": ("sink_wait",),
    "CK-FEEDBACK-UNUSED": ("feedback_pair",),
    "CK-INPUT-STABLE": ("held_source", "source_transition"),
    "CK-MSHR": ("slot_cross", "entry_block", "mshr_event"),
    "CK-MSHR-REPL": ("slot_cross", "replacement_wait"),
    "CK-STALL": ("bank_pair", "bank_exception"),
    "CK-HINT-STALL": ("bank_full_cross", "hint_main", "hint_merge", "hint_c", "double_recovery"),
    "CK-PIPE-CAPTURE": ("pipe_source", "pipe_history"),
    "CK-WAIT-SAMPLE": ("wait_sample",),
    "CK-DIR": ("dir_control_cross", "old_dir_control", "dir_shared", "replacement_attr"),
    "CK-DIR-FIELDS": ("retry_way_cross", "default_mask", "prefetch", "query_source",
                      "opcode_width", "maintenance_cross", "maintenance_wait"),
    "CK-ENTRANCE": ("entrance",),
    "CK-BUFFER": ("refill_chi", "refill_up", "release_branch", "read_pair",
                  "read_index_cross", "refill_endpoint", "release_endpoint",
                  "source_task_bit", "no_stale_reads"),
    "CK-HINT-EVENT": ("hint_c_event", "hint_old_event"),
    "CK-STATUS": ("addresses", "status_phases"),
    "CK-RESET": ("reset_prestate", "reset_probe", "reset_recovery"),
    "CK-RESET-OPEN": ("open_boundary", "early_mshr", "repeat_open"),
}


def check_definition_consistency():
    """Local definition-only selfcheck, callable by a later facility test."""
    assert len(UNUSED_FIELDS) == len(set(UNUSED_FIELDS)) == 626
    assert len(GROUP_DEFINITIONS) == len(GROUP_POINTS) == 6
    assert not CHECKPOINT_POINTS.keys() & PARENT_GAPS.keys()
    assert len(CHECKPOINT_POINTS) + len(PARENT_GAPS) == 23
    actual = {point for points in CHECKPOINT_POINTS.values() for point in points}
    assert actual == set(BIN_CODES)
    assert all(BIN_CODES.values())
    return RequestArbCoverage(capture=False)


# Each accepted scenario and matrix row is mapped to the actual observation
# points or an explicit independent checker/facility obligation. Gap rows
# refer to their unchanged reason in the verification behavior_matrix.
SCENARIO_CHECKPOINTS = {
    "S-SINK-SELECT": "CK-SINK",
    "S-SINK-WAIT": "CK-SINK-WAIT",
    "S-FEEDBACK-UNUSED": "CK-FEEDBACK-UNUSED",
    "S-INPUT-STABLE": "CK-INPUT-STABLE",
    "S-MSHR-SLOT": "CK-MSHR",
    "S-MSHR-REPL": "CK-MSHR-REPL",
    "S-STALL-BANK": "CK-STALL",
    "S-STALL-HINT": "CK-HINT-STALL",
    "S-PIPE-CAPTURE": "CK-PIPE-CAPTURE",
    "S-WAIT-SAMPLE": "CK-WAIT-SAMPLE",
    "S-DIR-ACCEPT": "CK-DIR",
    "S-DIR-FIELDS": "CK-DIR-FIELDS",
    "S-ENTRANCE": "CK-ENTRANCE",
    "S-BUFFER-READ": "CK-BUFFER",
    "S-HINT-EVENT": "CK-HINT-EVENT",
    "S-STATUS": "CK-STATUS",
    "S-RESET-CLEAR": "CK-RESET",
    "S-RESET-OPEN": "CK-RESET-OPEN",
    "S-PARENT-BOUNDARY": "CK-PARENT-BOUNDARY",
    "S-DIR-CONSUMER": "CK-DIR-CONSUMER",
    "S-HINT-CONSUMER": "CK-HINT-CONSUMER",
    "S-BUF-CONSUMER": "CK-BUF-CONSUMER",
    "S-RESET-CONSUMER": "CK-RESET-CONSUMER",
}

MATRIX_OUTCOME_EVIDENCE = {
    ("S-SINK-SELECT", "空闲 ready 与有效分离"): ("idle_ready",),
    ("S-SINK-SELECT", "三种单源普通目录与提交"): ("competition_winner", "query_source", "pipe_source"),
    ("S-SINK-SELECT", "三组双源和三源竞争"): ("competition_winner",),
    ("S-SINK-SELECT", "逐路九项反馈失格及递补"): ("sink_block",),
    ("S-SINK-SELECT", "B 专属两项 TX 阻塞及反向非 B 对照"): ("sink_block", "tx_other_source"),
    ("S-SINK-SELECT", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-SINK-WAIT", "共享阻塞胜者不得递补"): ("sink_wait",),
    ("S-SINK-WAIT", "目录忙等待"): ("sink_wait", "wait_sample"),
    ("S-SINK-WAIT", "全部失格与无有效空选择"): ("sink_wait", "wait_sample"),
    ("S-SINK-WAIT", "旧项优先及释放沿仍禁 Sink"): ("sink_wait", "slot_cross"),
    ("S-SINK-WAIT", "无旧项时双入口接受和先后提交"): ("sink_wait", "slot_cross", "pipe_source"),
    ("S-SINK-WAIT", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-FEEDBACK-UNUSED", "两路未读 G 独立扰动"): ("feedback_pair",),
    ("S-FEEDBACK-UNUSED", "16组×39字段逐字段及组合差分"): ("feedback_pair",),
    ("S-FEEDBACK-UNUSED", "已用反馈正对照产生可区分胜者"): ("feedback_pair",),
    ("S-FEEDBACK-UNUSED", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-INPUT-STABLE", "四源持续未接受保持"): ("held_source",),
    ("S-INPUT-STABLE", "无效字段变化及合法换 UID"): ("source_transition",),
    ("S-INPUT-STABLE", "接受/复位结束持有"): ("held_source",),
    ("S-INPUT-STABLE", "设施提前撤回和改字段负对照"): ("facility:hold_checker_wrong_uid_or_payload",),
    ("S-INPUT-STABLE", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-MSHR-SLOT", "空项目录忙准入而无旁路"): ("slot_cross", "mshr_event"),
    ("S-MSHR-SLOT", "普通旧项共享等待保持"): ("slot_cross", "mshr_event"),
    ("S-MSHR-SLOT", "四项入口独立拒绝而旧项推进"): ("entry_block",),
    ("S-MSHR-SLOT", "普通旧新同沿换入"): ("slot_cross", "mshr_event"),
    ("S-MSHR-SLOT", "无后继释放及重复ID不同UID"): ("mshr_event",),
    ("S-MSHR-SLOT", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-MSHR-REPL", "替换目录有效等待"): ("replacement_wait", "old_dir_control"),
    ("S-MSHR-REPL", "G 或共享许可阻止查询/提交"): ("replacement_wait", "dir_shared"),
    ("S-MSHR-REPL", "查询接受沿禁换入"): ("replacement_wait", "slot_cross"),
    ("S-MSHR-REPL", "释放后新项捕获及推进"): ("replacement_wait", "pipe_source"),
    ("S-MSHR-REPL", "非替换旧项对照"): ("replacement_wait", "old_dir_control"),
    ("S-MSHR-REPL", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-STALL-BANK", "偶 bank 同组"): ("bank_pair",),
    ("S-STALL-BANK", "奇 bank 同组"): ("bank_pair",),
    ("S-STALL-BANK", "跨 bank 相邻推进"): ("bank_pair",),
    ("S-STALL-BANK", "前 SinkA Hint 建史例外与非A对照"): ("bank_exception",),
    ("S-STALL-BANK", "当前候选 Hint 三属性例外及单属性否定"): ("bank_exception",),
    ("S-STALL-BANK", "空沿清历史"): ("bank_exception",),
    ("S-STALL-BANK", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-STALL-HINT", "主 opcode 四个提示类与公共通道否定"): ("hint_main",),
    ("S-STALL-HINT", "mergeA 两类与单因子否定"): ("hint_merge",),
    ("S-STALL-HINT", "C 合格/失格/无效"): ("hint_c",),
    ("S-STALL-HINT", "仅银行与仅满"): ("bank_full_cross",),
    ("S-STALL-HINT", "双阻塞持续满后恢复"): ("bank_full_cross", "double_recovery"),
    ("S-STALL-HINT", "均开放正常提交"): ("bank_full_cross",),
    ("S-STALL-HINT", "C 目录忙或未开放的外部观察"): ("hint_c",),
    ("S-STALL-HINT", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-STALL-HINT", "目录忙或未开放时 C 满对内部共享许可的独立因果观察"): ("gap:verification.behavior_matrix",),
    ("S-PIPE-CAPTURE", "四源有效载荷逐字段转发"): ("pipe_source",),
    ("S-PIPE-CAPTURE", "不同源/不同UID相邻沿与空拍"): ("pipe_history",),
    ("S-PIPE-CAPTURE", "候选但无提交"): ("pipe_source", "wait_sample"),
    ("S-PIPE-CAPTURE", "字段宽度及属性定向压力"): ("pipe_source", "checker:compare_98_fields_on_directed_bit_patterns"),
    ("S-PIPE-CAPTURE", "错字段/错相位/陈旧有效设施对照"): ("facility:mutated_phase_valid_and_payload",),
    ("S-PIPE-CAPTURE", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-WAIT-SAMPLE", "共享等待候选有效"): ("wait_sample",),
    ("S-WAIT-SAMPLE", "目录忙 Sink 候选无效但有有效输入"): ("wait_sample",),
    ("S-WAIT-SAMPLE", "旧 MSHR 替换等待候选"): ("wait_sample",),
    ("S-WAIT-SAMPLE", "真空选择"): ("wait_sample",),
    ("S-WAIT-SAMPLE", "等待解除后提交"): ("wait_sample",),
    ("S-WAIT-SAMPLE", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-DIR-ACCEPT", "普通三源目录接受"): ("query_source", "dir_control_cross"),
    ("S-DIR-ACCEPT", "普通 ready 低无有效"): ("dir_control_cross",),
    ("S-DIR-ACCEPT", "替换 opcode四值有效"): ("replacement_attr",),
    ("S-DIR-ACCEPT", "替换条件逐项反例"): ("replacement_attr",),
    ("S-DIR-ACCEPT", "替换 ready低有效等待"): ("old_dir_control",),
    ("S-DIR-ACCEPT", "MainPipe G及共享许可门控"): ("old_dir_control", "dir_shared"),
    ("S-DIR-ACCEPT", "非替换旧项独立推进"): ("old_dir_control",),
    ("S-DIR-ACCEPT", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-DIR-FIELDS", "默认全掩码与8个retry清位"): ("default_mask", "retry_way_cross"),
    ("S-DIR-FIELDS", "替换预取dsWen正反"): ("prefetch",),
    ("S-DIR-FIELDS", "完整opcode与目录low3别名压力"): ("opcode_width",),
    ("S-DIR-FIELDS", "查询地址/身份/源字段"): ("query_source", "checker:compare_all_11_fields"),
    ("S-DIR-FIELDS", "实时A维护字段且选源非A"): ("maintenance_cross",),
    ("S-DIR-FIELDS", "查询等待时实时字段组合观察"): ("maintenance_wait",),
    ("S-DIR-FIELDS", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-ENTRANCE", "旧metaWen通知及共享关闭"): ("entrance",),
    ("S-ENTRANCE", "替换等待中重复通知而不提交"): ("entrance",),
    ("S-ENTRANCE", "B/C各自接受通知"): ("entrance",),
    ("S-ENTRANCE", "A或未接受源无通知"): ("entrance",),
    ("S-ENTRANCE", "通知set的独立优先/无效字段资格"): ("entrance",),
    ("S-ENTRANCE", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-BUFFER-READ", "Refill CHI替换四opcode及逐属性否定"): ("refill_chi",),
    ("S-BUFFER-READ", "Refill A向上四opcode含dsWen与通道否定"): ("refill_up",),
    ("S-BUFFER-READ", "Release MSHR向下探测"): ("release_branch",),
    ("S-BUFFER-READ", "Release A向上使用探测数据"): ("release_branch",),
    ("S-BUFFER-READ", "Release非MSHR命中带数据与通道否定"): ("release_branch",),
    ("S-BUFFER-READ", "任务mshrTask位和物理源区分压力"): ("source_task_bit",),
    ("S-BUFFER-READ", "Release独立索引选择并含0/255"): ("read_index_cross", "refill_endpoint", "release_endpoint"),
    ("S-BUFFER-READ", "两路同时有效"): ("read_pair", "read_index_cross"),
    ("S-BUFFER-READ", "有效任务无读"): ("read_pair",),
    ("S-BUFFER-READ", "空沿/复位无陈旧读"): ("no_stale_reads",),
    ("S-BUFFER-READ", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-HINT-EVENT", "C接受与未接受提示对照"): ("hint_c_event",),
    ("S-HINT-EVENT", "A/B无C提示"): ("hint_c_event",),
    ("S-HINT-EVENT", "旧MSHR推进与保持"): ("hint_old_event",),
    ("S-HINT-EVENT", "普通换入沿旧X提示/次沿Y"): ("hint_old_event",),
    ("S-HINT-EVENT", "沿前事件与沿后组合采样分离"): ("hint_old_event", "checker:compare_pre_and_post_phases"),
    ("S-HINT-EVENT", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-STATUS", "四地址排列及独立A地址"): ("addresses",),
    ("S-STATUS", "无效时地址组合传播"): ("addresses",),
    ("S-STATUS", "旧暂存等待和换入地址"): ("addresses",),
    ("S-STATUS", "共享等待候选与提交差异"): ("status_phases",),
    ("S-STATUS", "目录忙候选无效"): ("status_phases",),
    ("S-STATUS", "普通/TX两相字段及空沿"): ("status_phases", "checker:compare_channel_txchannel_task_type"),
    ("S-STATUS", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-RESET-CLEAR", "空前态异步断言"): ("reset_prestate",),
    ("S-RESET-CLEAR", "单暂存等待取消"): ("reset_prestate",),
    ("S-RESET-CLEAR", "单流水线有效清除"): ("reset_prestate",),
    ("S-RESET-CLEAR", "暂存与流水线并存"): ("reset_prestate",),
    ("S-RESET-CLEAR", "复位内MSHR双高无捕获"): ("reset_probe",),
    ("S-RESET-CLEAR", "释放后新UID与旧UID隔离"): ("reset_recovery", "checker:cancelled_uid_absent"),
    ("S-RESET-CLEAR", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-RESET-OPEN", "第1023沿后仍禁入"): ("open_boundary",),
    ("S-RESET-OPEN", "第1024沿前禁入/沿后ready"): ("open_boundary",),
    ("S-RESET-OPEN", "第1025沿最早Sink接受"): ("open_boundary",),
    ("S-RESET-OPEN", "释放后MSHR先行"): ("early_mshr",),
    ("S-RESET-OPEN", "再次复位重新计数"): ("repeat_open",),
    ("S-RESET-OPEN", "独立语义与生产可达性确认"): ("gap:verification.behavior_matrix",),
    ("S-PARENT-BOUNDARY", "真实生产者字段/合法域与反馈连接"): ("gap:verification.behavior_matrix",),
    ("S-PARENT-BOUNDARY", "持有/撤回/公平与端到端时限"): ("gap:verification.behavior_matrix",),
    ("S-PARENT-BOUNDARY", "s3合格访问与DataStorage实际MCP2"): ("gap:verification.behavior_matrix",),
    ("S-PARENT-BOUNDARY", "合法响应及逐UID退役"): ("gap:verification.behavior_matrix",),
    ("S-DIR-CONSUMER", "目录初始化和等待稳定规则"): ("gap:verification.behavior_matrix",),
    ("S-DIR-CONSUMER", "合法opcode高位充分性及CMO消费"): ("gap:verification.behavior_matrix",),
    ("S-DIR-CONSUMER", "合法分配/替换/重试掩码及实际way"): ("gap:verification.behavior_matrix",),
    ("S-DIR-CONSUMER", "返回响应与原请求重发/退役"): ("gap:verification.behavior_matrix",),
    ("S-HINT-CONSUMER", "真实s1暂存0/1/2与主队列占用交叉"): ("gap:verification.behavior_matrix",),
    ("S-HINT-CONSUMER", "合法MSHR/mergeA/C/S3提示源"): ("gap:verification.behavior_matrix",),
    ("S-HINT-CONSUMER", "有效retry正确身份弹出不呈递"): ("gap:verification.behavior_matrix",),
    ("S-HINT-CONSUMER", "无retry正常呈递"): ("gap:verification.behavior_matrix",),
    ("S-HINT-CONSUMER", "无效s2的retry不单独弹出"): ("gap:verification.behavior_matrix",),
    ("S-HINT-CONSUMER", "真实仲裁与最终消费/取消"): ("gap:verification.behavior_matrix",),
    ("S-BUF-CONSUMER", "合法ID域与资源分配"): ("gap:verification.behavior_matrix",),
    ("S-BUF-CONSUMER", "Refill/Release实际读及双读数据"): ("gap:verification.behavior_matrix",),
    ("S-BUF-CONSUMER", "实际数据消费、释放与错索引/无响应"): ("gap:verification.behavior_matrix",),
    ("S-RESET-CONSUMER", "父级复位同步与入口隔离"): ("gap:verification.behavior_matrix",),
    ("S-RESET-CONSUMER", "目录初始化前后合法接受"): ("gap:verification.behavior_matrix",),
    ("S-RESET-CONSUMER", "旧外部UID取消/重送/完成"): ("gap:verification.behavior_matrix",),
    ("S-RESET-CONSUMER", "新旧响应与资源终态"): ("gap:verification.behavior_matrix",),
}


def verify_contract_mapping(design, verification):
    """Verify accepted YAML contract identities and all category/outcome rows.

    Pass the parsed design and verification spec YAML mappings. This checks
    traceability only. Later selftests must additionally compare collected
    nodeids, actual execution/comparison evidence and positive/negative
    checker controls.
    """
    assert {item["id"] for item in design["behavior_groups"]} == set(_GROUP_NAMES)
    assert {item["id"] for item in design["checkpoints"]} == set(CHECKPOINT_POINTS) | set(PARENT_GAPS)
    assert {item["id"] for item in verification["scenarios"]} == set(SCENARIO_CHECKPOINTS)
    expected = {(row["scenario"], row["outcome"]): row for row in verification["behavior_matrix"]}
    assert len(expected) == len(verification["behavior_matrix"])
    assert set(expected) == set(MATRIX_OUTCOME_EVIDENCE)
    for key, references in MATRIX_OUTCOME_EVIDENCE.items():
        row = expected[key]
        if references == ("gap:verification.behavior_matrix",):
            assert row["status"] == "gap" and row["reason"]
        else:
            assert row["status"] in ("planned", "pass", "fail")
            assert all(ref in BIN_CODES or ref.startswith(("facility:", "checker:"))
                       for ref in references)
    assert len(design["requirements"]) == 10
    return check_definition_consistency()
