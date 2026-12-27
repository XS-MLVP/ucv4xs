"""Compare independently supplied per-edge obligations and track UID history.

Contract: ut_project/docs/spec/design/request_arb.md CK-PIPE-CAPTURE,
CK-SINK, CK-MSHR, CK-HINT-EVENT, CK-RESET. The scenarios supply expected
acceptance and emission identities; this checker never chooses a winner based
on DUT data. Parent protocol legality and final consumption remain OPEN.
"""

from toffee import Scoreboard
from suites.cache.l2.testbenches.request_arb.coverage import CycleObservation, ResetObservation, FeedbackPair, addresses, payload, fire, output_signature
from suites.cache.l2.testbenches.request_arb.env.bundle import SOURCE_PREFIX


class RequestArbChecker:
    def __init__(self):
        self.scoreboard = Scoreboard("request_arb")
        self.offered = {}
        self.pending = {}
        self.accepted = {}
        self.completed = {}
        self.cancelled = {}
        self.last_cycle = None

    def compare(self, label, expected, actual):
        # Compare in the same consumer before coverage. The message gives the
        # logical comparison point even when many fields differ.
        try:
            self.scoreboard.check(expected=expected, actual=actual)
        except AssertionError as exc:
            raise AssertionError(f"{label}: expected={expected!r}, actual={actual!r}") from exc

    def offer(self, source, task):
        if task.uid in self.offered:
            raise ValueError(f"UID already presented: {task.uid!r}")
        self.offered[task.uid] = (source, task)
        self.pending[task.uid] = (source, task)

    def compare_offer(self, source, task, observed_uid, observed_fields):
        self.compare(f"{source} presented UID", task.uid, observed_uid)
        self.compare(f"{source} presented payload", dict(task.fields), observed_fields)

    def compare_phase(self, pre_clock, post_clock):
        self.compare("low-to-high snapshot phase", (0, 1), (pre_clock, post_clock))

    def compare_status(self, snapshot, index, task):
        normal = f"io_status_vec_{index}"
        tx = f"io_status_vec_toTX_{index}"
        for prefix in (normal, tx):
            self.compare(f"{prefix} valid", task is not None, bool(snapshot[prefix + "_valid"]))
        if task is not None:
            self.compare(f"{normal} channel", task.fields["channel"], snapshot[normal + "_bits_channel"])
            expected_tx = {field: task.fields[field] for field in ("channel", "txChannel", "mshrTask")}
            self.compare(f"{tx} payload", expected_tx, payload(snapshot, tx))

    def compare_sidebands(self, pre, post, sidebands, task):
        self.compare("directory valid", sidebands.directory_valid, bool(pre["io_dirRead_s1_valid"]))
        if sidebands.directory_set is not None:
            self.compare("directory set", sidebands.directory_set, pre["io_dirRead_s1_bits_set"])
        entrance = "io_s1Entrance"
        self.compare("entrance valid", sidebands.entrance_set is not None, bool(pre[entrance + "_valid"]))
        if sidebands.entrance_set is not None:
            self.compare("entrance set", sidebands.entrance_set, pre[entrance + "_bits_set"])
        if sidebands.addresses is not None:
            self.compare("status addresses", sidebands.addresses, addresses(pre))
        self.compare_status(pre, 0, sidebands.candidate)
        self.compare_status(post, 1, task)

    def consume(self, observation: CycleObservation, expectation):
        pre, post = observation.pre, observation.post
        self.compare_phase(pre["clock"], post["clock"])
        cycle = observation.cycle
        if self.last_cycle is not None:
            assert cycle == self.last_cycle + 1, "missing or duplicate cycle observation"
        self.last_cycle = cycle
        actual_offers = {s for s, p in SOURCE_PREFIX.items() if pre[p + "_valid"]}
        self.compare("presented sources", set(observation.uids), actual_offers)
        for source, prefix in SOURCE_PREFIX.items():
            if source in actual_offers:
                uid = observation.uids[source]
                assert uid in self.pending, f"unoffered or repeated UID {uid!r}"
                origin, task = self.pending[uid]
                self.compare("presented identity", origin, source)
                self.compare_offer(source, task, uid, payload(pre, prefix))
        actual_accepts = frozenset(s for s, p in SOURCE_PREFIX.items()
                                   if not pre["reset"] and fire(pre, p))
        self.compare("accepted sources", expectation.accepted, actual_accepts)
        assert len(actual_accepts & {"A", "B", "C"}) <= 1, "multiple Sink accepts"
        for source in actual_accepts:
            uid = observation.uids[source]
            self.accepted[uid] = self.pending.pop(uid)
        uid = expectation.emitted
        self.compare("pipe valid", uid is not None, bool(post["io_taskToPipe_s2_valid"]))
        completed = None
        if uid is not None:
            assert uid in self.accepted, f"emission identity has no acceptance: {uid!r}"
            assert uid not in self.completed and uid not in self.cancelled, f"duplicate or cancelled completion: {uid!r}"
            origin, task = self.accepted[uid]
            self.compare("emitted payload", dict(task.fields), payload(post, "io_taskToPipe_s2"))
            if origin == "M":
                assert "M" not in actual_accepts or observation.uids["M"] != uid, "same-edge MSHR bypass"
            else:
                assert origin in actual_accepts and observation.uids[origin] == uid, "Sink emission identity/edge"
            completed = (uid, task)
        if expectation.directory_fire is not None:
            self.compare("directory fire", expectation.directory_fire, fire(pre, "io_dirRead_s1"))
        if expectation.directory is not None:
            self.compare("directory valid", True, bool(pre["io_dirRead_s1_valid"]))
            self.compare("directory payload", dict(expectation.directory), payload(pre, "io_dirRead_s1"))
        # Hints are valid-only events at the same pre-edge as the relevant
        # local handoff. Their payload is the independent input record.
        for source, prefix in (("C", "io_sinkCHintQInfo"), ("M", "io_mshrHintQInfo")):
            event_uid = (observation.uids["C"] if "C" in expectation.accepted else None) if source == "C" else (
                uid if completed and self.accepted[uid][0] == "M" else None)
            self.compare(f"{source} hint valid", event_uid is not None, bool(pre[prefix + "_valid"]))
            if event_uid is not None:
                self.compare(f"{source} hint payload", dict(self.offered[event_uid][1].fields), payload(pre, prefix))
        for name, wanted in (("refill", expectation.refill_id), ("release", expectation.release_id)):
            prefix = f"io_{name}BufRead_s2"
            if expectation.check_buffers or uid is None:
                self.compare(f"{name} read valid", wanted is not None, bool(post[prefix + "_valid"]))
                if wanted is not None:
                    self.compare(f"{name} read id", wanted, post[prefix + "_bits_id"])
        if expectation.sidebands is not None:
            self.compare_sidebands(pre, post, expectation.sidebands, completed[1] if completed else None)
        if completed:
            self.completed[uid] = cycle
        return actual_accepts

    def reset(self, observation: ResetObservation):
        self.compare("reset assertion before", 0, observation.before["reset"])
        self.compare("reset assertion after", 1, observation.after["reset"])
        after = observation.after
        for name in ("io_taskToPipe_s2_valid", "io_mshrHintQInfo_valid",
                     "io_refillBufRead_s2_valid", "io_releaseBufRead_s2_valid",
                     "io_sinkA_ready", "io_sinkB_ready", "io_sinkC_ready"):
            self.compare(f"reset clears {name}", 0, after[name])
        self.compare("asynchronously cleared MSHR address", (0, 0), addresses(after)[3])
        for label, prefix in (("pipe", "io_taskToPipe_s2"), ("MSHR slot", "io_mshrHintQInfo")):
            cleared = payload(after, prefix)
            self.compare(f"asynchronously cleared {label} payload", dict.fromkeys(cleared, 0), cleared)
        self.compare_status(after, 1, None)
        self.cancel_all()

    def cancel_all(self):
        self.cancelled.update(self.pending)
        self.pending.clear()
        self.cancelled.update({uid: item for uid, item in self.accepted.items() if uid not in self.completed})

    def feedback_pair(self, pair: FeedbackPair, *, equivalent=True):
        before, after = output_signature(pair.baseline), output_signature(pair.changed)
        self.compare("paired output equivalence", equivalent, before == after)

    def finish(self):
        outstanding = self.accepted.keys() - self.completed.keys() - self.cancelled.keys()
        assert not self.pending, f"unaccepted offers: {list(self.pending)}"
        assert not outstanding, f"uncompleted accepted UIDs: {list(outstanding)}"
        assert self.offered.keys() == self.completed.keys() | self.cancelled.keys(), "UID accounting mismatch"
