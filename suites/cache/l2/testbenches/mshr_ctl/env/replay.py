"""Replay hash-bound producer histories on dedicated native sessions."""

import hashlib
import json
from pathlib import Path

from ucv.runtime import historical_path

from suites.cache.l2.testbenches.mshr_ctl.checker import CapacityChecker, CleanProbeChecker

from .bundle import DRIVE_FIELDS, MSHRCtlBundle
from .monitor import CapacityMonitor, CleanProbeMonitor


_DIGESTS = {
    ("fast", "inner"): "f50ce88acc6d5eaecdfbda9794a0901e2b33f167bb272f99ed5a355f32223693",
    ("fast", "outer"): "f2cb283356a37050ac0b0651b37d29e94b89ffbb056ef06b0b74e84e84d602cf",
    ("slow", "inner"): "12b7a8573f5c7f93334f16e954d44d8477804630e6bf67f0d430dc5c6aabf198",
    ("slow", "outer"): "b2f4853d7690e489c0b450f6ff7a6bf7f48044cc39a21ecd16c1e8e8ef8a00e7",
}
_SOURCE_ROOT = historical_path("l2", "mshr_ctl") / "operator_inputs"


_CAPACITY_DIGESTS = {
    "14-outer": "3dad3ec22bc9c941908ee4ff72d67e009c4996a4845e59eaba376a657fed2dfa",
    "14-inner": "73e48d5d355690475b012d5825709d6c436a5408c2c2b9af569c10f7199b6507",
    "15-outer": "4770b1f29f5251e9b6d9353b8c88480fff80673ebe666fd9d2daa240b6fc7934",
    "15-inner": "563e49082340b1a24a2f35ce8697fe6df452fbc33a3a6e51a99af7958e6b9b18",
}


def _load_trace(path, digest, length):
    payload = path.read_bytes()
    actual_digest = hashlib.sha256(payload).hexdigest()
    if actual_digest != digest:
        raise ValueError(f"replay source changed: {path}, got {actual_digest}")
    trace = json.loads(payload)
    changes = {int(edge): vector for edge, vector in trace["changes"].items()}
    # Hash-locked traces were recorded before the keyword input existed.
    keyword = "io_aMergeTask_bits_task_isKeyword"
    if trace["length"] != length or changes[0].keys() != set(DRIVE_FIELDS) - {keyword}:
        raise ValueError("trace does not match the full leaf input schema")
    changes[0][keyword] = 0
    if any(edge < 0 or edge >= length for edge in changes):
        raise ValueError("trace contains an out-of-window drive")
    print(f"Replay source: {path.parent.name} sha256={digest}; "
          f"parent FST sha256={trace['source_sha']}")
    return changes


class _ProducerReplayAgent:
    """Own the driver and run the low-phase schedule once on a fresh DUT."""

    def __init__(self, dut):
        self._dut = dut
        self._bundle = MSHRCtlBundle(dut)
        self._used = False

    def _run(self, changes, length, monitor, checker, *, before_edge=None):
        if self._used:
            raise RuntimeError("producer replay requires a fresh native session")
        self._used = True
        self._bundle.claim(self, DRIVE_FIELDS)
        try:
            self._dut.GetXPort().Get("clock").ImmSet(0)
            self._dut.InitClock("clock")
            self._dut.GetXClock().default_stop_on_rise(False)
            vector = {}
            for edge in range(length):
                if before_edge is not None:
                    before_edge(edge)
                delta = changes.get(edge, {})
                vector.update(delta)
                self._bundle.drive(self, delta)
                self._dut.RefreshComb()
                monitor.verify_inputs(edge, vector)
                if edge >= 12:
                    checker.compare(edge, monitor.capture())
                self._dut.Step(1)
            checker.finish()
        finally:
            self._bundle.release(self)


class CleanProbeAgent(_ProducerReplayAgent):
    """Replay the single-slot probe timing contrast."""

    def run(self, replay):
        key = (replay.timing, replay.projection)
        path = _SOURCE_ROOT / "mshr-clean-probe-20261222" / "-".join(key) / "input.json"
        changes = _load_trace(path, _DIGESTS[key], replay.length)
        wait = replay.probe_wait_edges
        if wait:
            ready = "io_toSourceB_ready"
            assert max((edge, delta[ready]) for edge, delta in changes.items()
                       if edge < wait.start and ready in delta)[1] == 1
            assert all(ready not in changes.get(edge, {}) for edge in range(wait.start, wait.stop + 1))
            changes.setdefault(wait.start, {})[ready] = 0
            changes.setdefault(wait.stop, {})[ready] = 1
        monitor = CleanProbeMonitor(self._dut, self._bundle)
        checker = CleanProbeChecker(replay)
        self._run(changes, replay.length, monitor, checker, before_edge=checker.before_response)
        print(f"Clean-probe checked {replay.length - 12} of {replay.length} rising windows; "
              f"{len(DRIVE_FIELDS) * replay.length} input readbacks; "
              f"enqueue {checker.probe_enqueued}, B blocked {checker.probe_blocked}, "
              f"B accepted {checker.probe_accepted}, C edge {replay.ack_edge}; "
              f"retired {checker.retired}")


class CapacityAgent(_ProducerReplayAgent):
    """Replay the near-full contrast without exposing physical fields to tests."""

    def run(self, replay):
        key = f"{replay.concurrent_reads}-{replay.projection}"
        path = _SOURCE_ROOT / "mshr-capacity-20261222" / key / "input.json"
        changes = _load_trace(path, _CAPACITY_DIGESTS[key], replay.length)
        checker = CapacityChecker(replay)
        ledger = checker.ledger
        wait = ledger.wait_edges
        if wait:
            ready = "io_toTXREQ_ready"
            # In the fixed projection the real TXREQ consumer was ready
            # throughout this window. Replace only that leaf permission.
            assert changes[0][ready] == 1
            assert all(ready not in changes.get(edge, {}) for edge in range(1, wait.stop + 2))
            changes.setdefault(wait.start, {})[ready] = 0
            changes.setdefault(wait.stop, {})[ready] = 1
        if replay.txrsp_wait:
            self._apply_ack_window(changes, ledger)
        if ledger.mainpipe_dat_move is not None:
            self._move_mainpipe_data(changes, *ledger.mainpipe_dat_move)
        if replay.distinct_dbids or replay.last_read_dbid is not None:
            self._assign_peer_dbids(changes, ledger)
        for read, (ack, grant, credit) in ledger.retries.items():
            self._apply_read_retry(changes, read.slot, ledger.retry_home, ack, grant, credit)
        paired_feedback = {}
        if ledger.delayed_grant_read:
            self._apply_mainpipe_window(changes, ledger.delayed_grant_read)
        if ledger.paired_grant_reads:
            paired_feedback = self._prepare_paired_mainpipe(changes, ledger)
        monitor = CapacityMonitor(self._dut, self._bundle, observe_txreq=replay.track_txreq,
                                  observe_txrsp=replay.track_compack,
                                  observe_retry=replay.read_retry,
                                  observe_mainpipe=bool(ledger.paired_grant_reads),
                                  observe_feedback=replay.track_read_feedback)

        def before_edge(edge):
            checker.before_response(edge)
            read = checker.grant_read_accepted_at(edge - 2)
            if read in paired_feedback:
                for delay, delta in paired_feedback[read].items():
                    destination = changes.setdefault(edge - 2 + delay, {})
                    assert not destination.keys() & delta.keys()
                    destination.update(delta)

        self._run(changes, replay.length, monitor, checker,
                  before_edge=before_edge if replay.track_txreq else None)
        print(f"Capacity {key} checked {replay.length - 12} of {replay.length} rising windows; "
              f"{len(DRIVE_FIELDS) * replay.length} input readbacks")
        print(f"Reservation windows (live slots, S2/S3, A/B block, candidate): "
              f"{checker.reservation_windows}")

    @staticmethod
    def _prepare_paired_mainpipe(changes, ledger):
        """Remove stale feedback and retain inputs for each independently owned read."""
        ready = "io_mshrTask_ready"
        grant_valid = "io_grantStatus_0_valid"
        prefixes = ("io_pipeStatusVec_", "io_fromMainPipe_mshr_alloc_s3_bits_",
                    "io_nestedwb_", "io_replResp_", "io_grantStatus_0_")
        feedback = {}
        for read in ledger.paired_grant_reads:
            offer = read.first_data + 3
            assert changes[offer + 1].pop(ready) == 0
            assert changes[offer + 2].pop(ready) == 1
            feedback[read] = {}
            for delay in (2, 3, 4):
                source = changes[offer + delay]
                feedback[read][delay] = {
                    pin: source.pop(pin) for pin in tuple(source) if pin.startswith(prefixes)
                }
                assert feedback[read][delay]
            assert changes[offer + 9].pop(grant_valid) == 0
            feedback[read][9] = {grant_valid: 0}
        # The paired tasks have separate refill identities. The consumer
        # admits one at a time with space for its replacement and grant.
        first, second = ledger.mainpipe_accepts
        start = ledger.mainpipe_start
        for edge, value in ((start, 0), (first, 1), (first + 1, 0),
                            (second, 1), (second + 1, 0), (second + 2, 1)):
            assert ready not in changes.get(edge, {})
            changes.setdefault(edge, {})[ready] = value
        return feedback

    @staticmethod
    def _move_mainpipe_data(changes, original, early, slot):
        """Move two complete DAT beats, preserving other inputs and the idle vector."""
        prefix = "io_resps_rxdat_"
        valid = prefix + "valid"
        vectors = {}
        dat = {}
        observed = (early, early + 1, early + 2, original, original + 1)
        for edge in range(original + 2):
            dat.update((pin, value) for pin, value in changes.get(edge, {}).items()
                       if pin.startswith(prefix))
            if edge in observed:
                vectors[edge] = dict(dat)
        assert all(not vectors[edge][valid] for edge in observed[:3])
        for beat in (0, 1):
            source = original + beat
            payload = vectors[source]
            assert payload[valid] and payload[prefix + "mshrId"] == slot
            assert payload[prefix + "respInfo_last"] == beat
            changes.setdefault(early + beat, {}).update(payload)
            changes[source][valid] = 0
        changes.setdefault(early + 2, {}).update(vectors[early + 2])

    @staticmethod
    def _apply_mainpipe_window(changes, read):
        offer = read.first_data + 3
        ready = "io_mshrTask_ready"
        grant_valid = "io_grantStatus_0_valid"
        prior = max((edge, delta[ready]) for edge, delta in changes.items()
                    if edge < offer and ready in delta)
        assert prior[1] == 1 and ready not in changes[offer]
        assert changes[offer + 1].pop(ready) == 0
        assert changes[offer + 2].pop(ready) == 1
        changes[offer][ready] = 0
        changes[offer + 1][ready] = 1
        changes[offer + 2][ready] = 0
        changes[offer + 3][ready] = 1

        # S2, S3/replacement, and the matching GrantBuffer insertion
        # follow acceptance. Preserve concurrent DAT and the next read.
        feedback_prefixes = ("io_pipeStatusVec_", "io_fromMainPipe_mshr_alloc_s3_bits_",
                             "io_nestedwb_", "io_replResp_", "io_grantStatus_0_")
        for edge in range(offer + 4, offer + 1, -1):
            source = changes[edge]
            moved = {pin: value for pin, value in source.items()
                     if pin.startswith(feedback_prefixes)}
            assert moved
            destination = changes.setdefault(edge + 1, {})
            assert not moved.keys() & destination.keys()
            for pin in moved:
                del source[pin]
            destination.update(moved)
        assert changes[offer + 9].pop(grant_valid) == 0
        assert grant_valid not in changes[offer + 10]
        changes[offer + 10][grant_valid] = 0

    @staticmethod
    def _apply_ack_window(changes, ledger):
        ready = "io_toTXRSP_ready"
        wait = ledger.ack_wait_edges
        prior = [(edge, delta[ready]) for edge, delta in changes.items()
                 if edge < wait.start and ready in delta]
        assert max(prior)[1] == 1
        assert all(ready not in changes.get(edge, {}) for edge in range(wait.start, wait.stop + 1))
        changes.setdefault(wait.start, {})[ready] = 0
        changes.setdefault(wait.stop, {})[ready] = 1
        if ledger.ack_dat_move is None:
            return

        # Move the entire first beat into an idle window after the other
        # read's last beat. Keep both last beats and all non-DAT drives.
        original_edge, early_edge, moved_slot = ledger.ack_dat_move
        prefix = "io_resps_rxdat_"
        valid = prefix + "valid"
        vectors = {}
        dat = {}
        for edge in range(original_edge + 1):
            dat.update((name, value) for name, value in changes.get(edge, {}).items()
                       if name.startswith(prefix))
            if edge in (early_edge - 1, early_edge, early_edge + 1, original_edge):
                vectors[edge] = dict(dat)
        assert vectors[early_edge - 1][prefix + "respInfo_last"] == 1
        assert not vectors[early_edge][valid] and not vectors[early_edge + 1][valid]
        assert vectors[original_edge][valid]
        assert vectors[original_edge][prefix + "mshrId"] == moved_slot
        assert vectors[original_edge][prefix + "respInfo_last"] == 0
        changes[early_edge].update(vectors[original_edge])
        changes.setdefault(early_edge + 1, {}).update(vectors[early_edge + 1])
        changes[original_edge].pop(valid)
        changes[original_edge + 1][valid] = 1

    @staticmethod
    def _apply_read_retry(changes, slot, home, edge, grant_edge, credit):
        prefix = "io_resps_rxrsp_"
        valid = prefix + "valid"
        original = {}
        for tick in range(edge + 2):
            original.update((key, value) for key, value in changes.get(tick, {}).items()
                            if key.startswith(prefix))
            if tick >= edge:
                assert not original[valid]
        ack = {
            "valid": 1, "mshrId": slot, "respInfo_chiOpcode": 3,
            "respInfo_srcID": home, "respInfo_pCrdType": credit,
            "respInfo_dbID": 0, "respInfo_resp": 0, "respInfo_respErr": 0,
            "respInfo_traceTag": 0,
        }
        changes.setdefault(edge, {}).update({prefix + field: value for field, value in ack.items()})
        changes.setdefault(edge + 1, {}).update(original)
        grant = f"io_pCrd_{slot}_grant"
        assert all(delta.get(grant, 0) == 0 for delta in changes.values())
        changes.setdefault(grant_edge, {})[grant] = 1
        changes.setdefault(grant_edge + 1, {})[grant] = 0

    @staticmethod
    def _assign_peer_dbids(changes, ledger):
        dbid = "io_resps_rxdat_respInfo_dbID"
        original_dbid = changes[0][dbid]
        overrides = {
            edge: ledger.dbid(read) for edge, read in ledger.responses.items()
        }
        # Keep even the invalid payload in its original state outside each
        # two-beat response, since the trace otherwise uses sparse updates.
        for edge in range(ledger.replay.length):
            delta = changes.get(edge, {})
            original_dbid = delta.get(dbid, original_dbid)
            if edge in overrides:
                changes.setdefault(edge, {})[dbid] = overrides[edge]
            elif edge - 1 in overrides:
                changes.setdefault(edge, {})[dbid] = original_dbid


_BURST_DIGESTS = {
    (60, "inner"): "0dc48cbb0b593601b336c5df0700bf029eb2daa43c32fbbe37639f54ef19d4c7",
    (0, "inner"): "47c29b0714c44a23434b45b54e8de8a339d1d2dff6fc9cbe1c0f5645dc69a84e",
    (60, "outer"): "96d408af84c4bb31bd415f0eb1cf9546921ca420c6243c8640619e64c6bc6937",
    (0, "outer"): "4368ca0b97c9d49401076c80116047f5397ff826de559f17610b433423496a9b",
}


class SourceBBurstAgent(_ProducerReplayAgent):
    """Replay a fixed producer projection with optional leaf consumer control."""

    @staticmethod
    def load(replay):
        name = f"burst{replay.delay}-{replay.projection}"
        source = _SOURCE_ROOT / "mshr-sourceb-burst-20261224" / f"{name}.json"
        return _load_trace(source, _BURST_DIGESTS[replay.delay, replay.projection], replay.length)

    def run(self, replay):
        from suites.cache.l2.testbenches.mshr_ctl.checker import SourceBBurstChecker
        from .monitor import SourceBBurstMonitor

        name = f"burst{replay.delay}-{replay.projection}"
        changes = self.load(replay)
        checker = SourceBBurstChecker(replay)
        if replay.hold_four:
            self._hold_b_until_full(changes, replay, min(checker.ledger.c_beats))
            name += "-full-hold"
        before_edge = checker.before_response
        window = replay.mixed_window
        if window is not None:
            before_edge = self._prepare_mixed_mainpipe(changes, checker)
            name += f"-mixed-mainpipe-{replay.mixed_snoops}"
        monitor = SourceBBurstMonitor(self._dut, self._bundle, observe_mainpipe=window is not None)
        self._run(changes, replay.length, monitor, checker, before_edge=before_edge)
        if window is not None:
            print(f"Mixed MainPipe overlap: {checker.mixed_overlap}")
            for line in checker.ledger.mixed_pair:
                print(f"set {line.set_index}: MainPipe blocked {checker.mixed_waits[line]}, "
                      f"accepted {checker.replied[line]}, retired before {window.release_deadline}")
        if replay.hold_four:
            print(f"SourceB full before drain at edges {checker.full_edges}")
        print(f"SourceB {name}: {replay.length - 12} compared windows, "
              f"{len(DRIVE_FIELDS) * replay.length} input readbacks")
        for line in checker.ledger.lines:
            print(f"set {line.set_index}: enqueue {checker.enqueued[line]}, "
                  f"blocked {len(checker.blocked.get(line, ()))}, B {checker.probed[line]}, "
                  f"reply {checker.replied[line]}, {'dirty' if line.dirty else 'clean'}")
        print(f"Retired {len(checker.retired)} owners, including {len(checker.read_task)} read tasks")


    @staticmethod
    def _prepare_mixed_mainpipe(changes, checker):
        """Retime the two isolated feedback sequences from observed acceptances."""
        window = checker.ledger.replay.mixed_window
        ready = "io_mshrTask_ready"
        rsp_ready = "io_toTXRSP_ready"
        s2 = "io_pipeStatusVec_0_valid"
        nested_set = "io_nestedwb_set"
        nested_to_n = "io_nestedwb_b_toN"
        nested_clean = "io_nestedwb_b_toClean"
        first, second = window.accepts
        start, stop = window.start, window.release_deadline
        dirty_source, clean_source = window.source_accepts
        dirty, clean = checker.ledger.mixed_pair

        stale_feedback = {
            dirty_source + 2: {s2: 1},
            dirty_source + 3: {s2: 0, nested_set: dirty.set_index, nested_to_n: 1, nested_clean: 1},
            dirty_source + 4: {nested_to_n: 0, nested_clean: 0},
            clean_source + 2: {s2: 1},
            clean_source + 3: {s2: 0, nested_set: clean.set_index, nested_to_n: 1, nested_clean: 1, rsp_ready: 0},
            clean_source + 4: {nested_to_n: 0, nested_clean: 0, rsp_ready: 1},
        }
        fields = {ready, rsp_ready, s2, nested_set, nested_to_n, nested_clean}
        previous = {}
        for edge in range(start):
            previous.update(changes.get(edge, {}))
        assert (previous[ready], previous[rsp_ready], previous[s2], previous[nested_to_n],
                previous[nested_clean]) == (1, 1, 0, 0, 0)
        for edge in range(start, stop):
            delta = changes.get(edge, {})
            expected = stale_feedback.get(edge, {})
            assert {pin: delta[pin] for pin in fields & delta.keys()} == expected
            for pin in expected:
                del delta[pin]

        # Give each accepted task space to reach S2/S3 and its own route.
        for edge, value in ((start, 0), (first, 1), (first + 1, 0), (second, 1)):
            changes.setdefault(edge, {})[ready] = value
        # Preserve the original idle nested address at the end of the window.
        changes.setdefault(stop - 1, {})[nested_set] = clean.set_index

        def before_edge(edge):
            checker.before_response(edge)
            if line := checker.mixed_accepts.get(edge - 2):
                changes.setdefault(edge, {})[s2] = 1
                feedback = {s2: 0, nested_set: line.set_index, nested_to_n: 1, nested_clean: 1}
                clear = {nested_to_n: 0, nested_clean: 0}
                if not line.dirty:
                    feedback[rsp_ready] = 0
                    clear[rsp_ready] = 1
                changes.setdefault(edge + 1, {}).update(feedback)
                changes.setdefault(edge + 2, {}).update(clear)

        return before_edge

    @staticmethod
    def _hold_b_until_full(changes, replay, first_c_edge):
        ready = "io_toSourceB_ready"
        hold, drain = replay.full_hold, replay.drain_window
        assert hold.stop == drain.start and drain.stop < first_c_edge
        old = {edge: delta[ready] for edge, delta in changes.items()
               if ready in delta and hold.start <= edge <= drain.stop}
        assert old == {1237: 0}
        assert max((edge, delta[ready]) for edge, delta in changes.items()
                   if edge < hold.start and ready in delta)[1] == 1
        changes[1237].pop(ready)
        for edge, value in ((hold.start, 0), (drain.start, 1), (drain.stop, 0)):
            changes.setdefault(edge, {})[ready] = value


def audit_burst_projections(delay):
    """Compare the two raw streams in their enabled input domains."""

    from suites.cache.l2.testbenches.mshr_ctl.transactions import SourceBBurstReplay

    def ignored(pin, vector):
        for channel in ("io_aMergeTask_", "io_resps_rxdat_", "io_resps_rxrsp_", "io_replResp_"):
            if pin.startswith(channel) and pin != channel + "valid":
                if not vector[channel + "valid"]:
                    return True
        if pin in (
            "io_fromMainPipe_mshr_alloc_s3_bits_dirResult_tag",
            "io_fromMainPipe_mshr_alloc_s3_bits_dirResult_way",
        ):
            # These are candidate victim fields on a cold miss. Live
            # replacements and their resulting tasks are checked separately.
            return not (vector["io_fromMainPipe_mshr_alloc_s3_valid"]
                        and vector["io_fromMainPipe_mshr_alloc_s3_bits_dirResult_hit"])
        if pin == "io_replResp_bits_tag":
            # In this history a valid replacement can select an empty way.
            return not vector["io_replResp_bits_meta_state"]
        return False

    outer = SourceBBurstReplay(delay, "outer")
    inner = SourceBBurstAgent.load(SourceBBurstReplay(delay, "inner"))
    outer_changes = SourceBBurstAgent.load(outer)
    a, b = {}, {}
    differing_changes = []
    for edge in range(outer.length):
        da, db = inner.get(edge, {}), outer_changes.get(edge, {})
        if da != db:
            differing_changes.append(edge)
        a.update(da)
        b.update(db)
        meaningful = [pin for pin in DRIVE_FIELDS if a[pin] != b[pin]
                      and not (ignored(pin, a) and ignored(pin, b))]
        assert not meaningful, f"burst{delay} edge {edge} live projection mismatch: {meaningful}"
    return tuple(differing_changes)


_PENDING_PROBE_VECTORS = {
    True: (0, "8b1d4a8d3e6530037b441a9996d87588ad9a9e23a05ea0d91c0ff82e344c60f0",
           "3c40af2cfcb9add21498fe7bb43544107fa9b60069a3e4b3aedd46a7cc886a80"),
    False: (1, "35fb9b57bf62b17668d9aa15dcfc939fc3a43c5eac8eb241dfac369410bf4145",
            "1391b4a4d808053df4925f125d0190ea0b68f8294a70721bc4e000cb4eff3fa8"),
}


class PendingProbeAgent(_ProducerReplayAgent):
    """Replay both qualified parent histories with the registered leaf clock."""

    def run(self, replay):
        from suites.cache.l2.testbenches.mshr_ctl.checker import PendingProbeChecker
        from suites.cache.l2.testbenches.mshr_ctl.model import PendingProbeLedger

        from .monitor import PendingProbeParentMonitor, SourceBBurstMonitor

        index, digest, wave_digest = _PENDING_PROBE_VECTORS[replay.held]
        root = _SOURCE_ROOT / "mshr-pending-probes-363-20261224"
        projection = root / f"dut-{index}-inputs.json"
        wave = root / f"dut-{index}.fst"
        assert hashlib.sha256(wave.read_bytes()).hexdigest() == wave_digest
        assert json.loads(projection.read_bytes())["source_sha"] == wave_digest
        changes = _load_trace(projection, digest, replay.length)
        assert len(DRIVE_FIELDS) == 199
        assert [(edge, delta["reset"]) for edge, delta in changes.items() if "reset" in delta] == [(0, 1), (10, 0)]
        parent = PendingProbeParentMonitor(wave, replay.length)
        # Only the 198 original pins exist in the archived parent waveform.
        # Verify them all before adding the new input to the leaf readback.
        keyword = "io_aMergeTask_bits_task_isKeyword"
        initial_keyword = changes[0].pop(keyword)
        assert initial_keyword == 0
        assert len(changes[0]) == 198
        changes = parent.bind_leaf_inputs(changes)
        changes[0][keyword] = 0
        ledger = PendingProbeLedger(replay)
        checker = PendingProbeChecker(replay, ledger)
        monitor = SourceBBurstMonitor(self._dut, self._bundle, observe_sourceb=True, observe_feedback=True)
        self._run(changes, replay.length, monitor, checker, before_edge=checker.before_response)
        print(f"Pending probe pre-Step windows: {checker.pending_windows}")
        print(f"Pending probe {len(DRIVE_FIELDS)} x {replay.length} exact input readbacks, "
              f"peak queue/same-half {checker.peak_depth}/{checker.peak_half}")
        checker.check_parent(*parent.traffic())
