"""Check independent transaction obligations against the paired snapshots."""

from collections import deque

from toffee import Scoreboard

from dataclasses import replace

from suites.cache.l2.testbenches.p_best_offset_prefetch.model import DftWords, StudentSlot, decode_student_confidence, student_phase_update, student_rank
from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import TrainProgress


class PrefetchChecker:
    """O1 external transaction ledger and O6 isolated BORE return checks."""

    def __init__(self, coverage):
        self._board = Scoreboard("PBestOffsetPrefetch")
        self._coverage = coverage
        self._offered = None
        self._pending = deque()
        self._dft_words = DftWords()
        self._reads = {}
        self._known_returns = {}
        self._req_stalled = False
        self._checked = []
        self._required_retirements = set()
        self.offered = set()
        self._issued = {}
        self.accepted = {}
        self._first_req = {}
        self.completed = {}
        self.cancelled = set()

    @property
    def offer(self):
        return self._offered[1] if self._offered is not None else None

    def start(self, epoch, offer):
        identity = (epoch, offer.uid)
        if self.offer is not None:
            raise ValueError(f"TRAIN {self.offer.uid} is still waiting for acceptance")
        if identity in self.offered:
            raise ValueError(f"duplicate TRAIN identity {identity}")
        self._offered = (identity, offer)
        self.offered.add(identity)
        return identity

    def train_progress(self, identity):
        if identity not in self.offered:
            raise KeyError(identity)
        return TrainProgress(
            identity, self._issued.get(identity), self.accepted.get(identity),
            self._first_req.get(identity), self.completed.get(identity),
            identity in self.cancelled,
        )

    def validate_dft(self, access):
        self._dft_words.validate(access)

    def leave_isolated_dft(self):
        """Release the isolated BORE return assumptions after all reads settle."""
        self.assert_settled()
        self._known_returns.clear()

    def expect_post_reset_word(self, access, word):
        self._dft_words.expect_after_reset(access, word)

    def _compare(self, field, expected, actual):
        self._board.check(expected={field: expected}, actual={field: actual})

    def check(self, cycle, drive, *, sample_train):
        before, after = cycle.before, cycle.after
        edge = before.edge
        self._compare("TRAIN drive", drive.train, before.train)
        self._compare("REQ ready", bool(drive.req_ready), edge.req_ready)
        self._compare("reset", drive.reset, before.reset)
        self._compare("control", (bool(drive.control.enable), drive.control.delay,
                                 drive.control.feedback),
                      (edge.enable, before.delay, edge.feedback))
        for bank in before.banks:
            access = drive.dft if drive.dft is not None and drive.dft.bank == bank.bank else None
            fields = ("selected", "read", "write", "hold", "addr_rd", "addr",
                      "write_word", "write_mask", "selected_bit", "array")
            expected = (0,) * len(fields)
            if access is not None:
                expected = (access.selected, access.read, access.write, access.hold, access.addr_rd,
                            access.addr, access.word, access.mask, access.selected_oh, access.array)
            self._compare(f"BORE drive {bank.bank}", expected,
                          tuple(getattr(bank, field) for field in fields))
        if drive.reset:
            self._compare("REQ valid while reset", False, edge.req_valid)
            return
        self._check_request(edge)
        self._check_dft(cycle, drive.dft)
        self._check_train(before)
        if sample_train:
            self._checked.append(edge)

    def _check_train(self, before):
        edge = before.edge
        if self._offered is None:
            self._compare("TRAIN valid without an offer", False, edge.train_valid)
            return

        identity, offer = self._offered
        self._compare(f"TRAIN {identity} epoch", identity[0], edge.epoch)
        self._compare(f"TRAIN {identity} valid", True, edge.train_valid)
        self._compare(f"TRAIN {identity} payload", offer.payload, before.train)
        self._issued.setdefault(identity, edge)
        if edge.train_fire:
            self.accepted[identity] = edge
            if offer.response is not None:
                self._required_retirements.add(identity)
                deadline = edge.cycle + offer.response.within
                self._pending.append((identity, deadline, offer.response.payload))
            self._offered = None

    def _check_request(self, edge):
        # P-RETIRE guarantees a stalled REQ remains visible while the gate
        # stays open. OPEN-HANDSHAKE owns the outcome of a masked request.
        gate_open = edge.enable and edge.feedback != 0
        if self._req_stalled and gate_open:
            self._compare("stalled REQ valid", True, edge.req_valid)
        if edge.req_valid:
            if not self._pending:
                raise AssertionError(f"unexpected first REQ valid at edge {edge.cycle}")
            identity, deadline, expected = self._pending[0]
            if edge.cycle > deadline:
                raise AssertionError(f"late REQ for {identity} at edge {edge.cycle}")
            self._compare(f"REQ {identity}", expected, edge.req_payload)
            self._first_req.setdefault(identity, edge)
            if edge.req_fire:
                self.completed[identity] = edge
                self._pending.popleft()
        for identity, deadline, _ in self._pending:
            if edge.cycle >= deadline:
                raise AssertionError(f"missing REQ retirement for {identity} by edge {deadline}")
        self._req_stalled = gate_open and edge.req_valid and not edge.req_fire

    def _check_dft(self, cycle, access):
        edge = cycle.before.edge
        for bank, expected in self._known_returns.items():
            self._compare(f"BORE bank {bank} before edge {edge.cycle}",
                          expected, cycle.before.read_data[bank])
        due = dict(self._reads.pop(edge.cycle, ()))
        for bank, expected in (self._known_returns | due).items():
            phase = "E+1" if bank in due else f"after edge {edge.cycle}"
            self._compare(f"BORE bank {bank} {phase}", expected, cycle.after.read_data[bank])
        self._known_returns.update(due)
        if access is not None:
            word = self._dft_words.apply(access)
            if word is not None:
                self._reads.setdefault(edge.cycle + 1, []).append((access.bank, word))

    def reset(self, *, cancel=()):
        if self._offered is not None or self._reads:
            raise AssertionError("reset with an unaccepted TRAIN or unfinished BORE read")
        pending = {identity for identity, _, _ in self._pending}
        if pending != set(cancel):
            raise AssertionError(f"reset cancellation identities differ: {sorted(pending)}")
        self.cancelled.update(pending)
        self._pending.clear()
        self._req_stalled = False
        self._dft_words.clear()
        self._known_returns.clear()

    @property
    def waiting(self):
        return bool(self._offered is not None or self._pending or self._reads)

    def assert_settled(self):
        if self._offered is not None:
            raise AssertionError(f"unaccepted TRAIN {self.offer.uid}")
        if self._pending:
            raise AssertionError(f"unsettled REQ obligations: {[x[0] for x in self._pending]}")
        if self._reads:
            raise AssertionError(f"unsettled BORE reads at edges {sorted(self._reads)}")
        if self.offered != self._issued.keys() or self._issued.keys() != self.accepted.keys():
            raise AssertionError("TRAIN offered/issued/accepted identity mismatch")
        if self.completed.keys() & self.cancelled:
            raise AssertionError("REQ identity appears in both completed and cancelled")
        if (self.completed.keys() | self.cancelled) != self._required_retirements:
            raise AssertionError("REQ completed/cancelled identity mismatch")

    def finish(self):
        self.assert_settled()
        for edge in self._checked:
            self._coverage.sample_train(edge)
        self._checked.clear()


class HistoryRrtChecker:
    """O4 leaf-level FIFO and RRT ledger with a write-history-derived oracle."""

    PROBES = {
        "history_in": "delayQueue.io_in_valid",
        "head": "delayQueue.head",
        "tail": "delayQueue.tail",
        "last_valid": "delayQueue.valids_15",
        "history_valid": "delayQueue.io_out_valid",
        "history_ready": "delayQueue.io_out_ready",
        "history_addr": "delayQueue.io_out_bits",
        "teacher_send": "scoreTable.io_test_req_valid",
        "teacher_ptr": "scoreTable.ptr",
        "teacher_round": "scoreTable.round",
        "teacher_state": "scoreTable.state",
        "read_addr": "rrTable.io_r_req_bits_addr",
        # Sample actual RRT inputs. Temporary coverage state is not a signal source.
        "read_offset": "rrTable.io_r_req_bits_testOffset",
        "read_ptr": "rrTable.io_r_req_bits_ptr",
        "read_ready": "rrTable.rrTable.io_r_req_ready",
        "read_stage": "rrTable.s1_valid",
        "result": "rrTable.io_r_resp_valid",
        "result_hit": "rrTable.io_r_resp_bits_hit",
        "result_ptr": "rrTable.io_r_resp_bits_ptr",
        "sweep": "rrTable.rrTable._resetState",
        "ram_en": "rrTable.rrTable.array.RW0_en",
        "ram_write": "rrTable.rrTable.array.RW0_wmode",
        "ram_row": "rrTable.rrTable.array.RW0_addr",
        "ram_data": "rrTable.rrTable.array.RW0_wdata",
        "query": "student.filterTable.io_queryReq_valid",
        "query_ready": "student.filterTable.io_queryReq_ready",
        **{f"count_{index}": f"delayQueue.queue_{index}_cnt" for index in range(16)},
    }

    def __init__(self, coverage, released):
        self._coverage = coverage
        self._start = released.edge.cycle
        self._cycle = self._start
        self._epoch = released.edge.epoch
        self._queue = deque()
        self._writes = {}
        self._head = self._tail = 0
        self._next_result = self._result = None
        self._visit = 0
        self._last_delay = None
        self._events = []

    @staticmethod
    def _coordinate(block):
        row_hi, row_lo = divmod(block, 256)
        return row_lo ^ (row_hi % 256), row_hi % 4096

    def check(self, cycle):
        before, after = cycle.before, cycle.after
        edge = before.edge
        p, q = before.probes, after.probes
        assert (edge.epoch, edge.cycle) == (self._epoch, self._cycle)
        assert not before.reset and not any(bank.selected or bank.hold for bank in before.banks)
        self._cycle += 1
        count = len(self._queue)
        active = edge.train_fire
        assert (p["history_in"], p["teacher_send"], p["query"] and p["query_ready"]) == (active,) * 3
        assert (p["head"], p["tail"]) == (self._head, self._tail)

        sweep_index = edge.cycle - self._start
        sweeping = sweep_index < 256
        assert p["sweep"] == sweeping
        assert bool(p["result"]) == (self._result is not None)
        if self._result is not None:
            assert (p["result_ptr"], p["result_hit"]) == self._result[:2]
        assert bool(q["result"]) == (self._next_result is not None)
        if self._next_result is not None:
            assert (q["result_ptr"], q["result_hit"]) == self._next_result[:2]
            trigger, match = self._next_result[2:]
            self._events.append(("rrt", "rrt_match", match, trigger.edge))

        oldest = self._queue[0] if self._queue else None
        mature = oldest is not None and edge.cycle >= oldest[1]
        assert p["history_valid"] == mature
        assert p["history_ready"] == (not sweeping and not active)
        assert p["read_ready"] == (not sweeping and (active or not mature))
        assert q["read_stage"] == (active and not sweeping)
        if mature:
            assert p["history_addr"] == oldest[0] * 64
        if oldest is not None:
            assert p[f"count_{self._head}"] == max(0, oldest[1] - edge.cycle)
        dequeue = mature and bool(p["history_ready"])
        younger_ready = not mature and any(edge.cycle >= when for _, when in self._queue)
        if sweeping:
            assert (p["ram_en"], p["ram_write"], p["ram_row"], p["ram_data"]) == (1, 1, sweep_index, 0)
        elif dequeue:
            block, _ = oldest
            row, tag = self._coordinate(block)
            assert (p["ram_en"], p["ram_write"], p["ram_row"], p["ram_data"]) == (1, 1, row, 4096 + tag)
            self._writes[row] = block
        elif not active:
            assert not p["ram_en"] and not p["ram_write"]

        self._result, self._next_result = self._next_result, None
        if active:
            assert p["read_addr"] == edge.train_block * 64
            if not sweeping:
                # Offset is an observed teacher operand here. Candidate selection
                # and ordering are checked separately from the RRT address path.
                offset = p["read_offset"]
                displacement = offset if offset < 64 else offset - 128
                target = edge.train_block - displacement
                row, tag = self._coordinate(target)
                assert (p["ram_en"], p["ram_write"], p["ram_row"]) == (1, 0, row)
                written = self._writes.get(row)
                hit = written is not None and self._coordinate(written)[1] == tag
                if written is None:
                    match = "invalid"
                elif not hit:
                    match = "wrong_tag"
                else:
                    match = "hit" if written == target else "truncation_alias"
                self._next_result = (p["read_ptr"], hit, before, match)

        if dequeue:
            self._queue.popleft()
            self._head = (self._head + 1) % 16
        if active and count < 16:
            latency = before.delay or 300
            assert p[f"count_{self._tail}"] == 0
            assert q[f"count_{self._tail}"] == latency
            self._queue.append((edge.train_block, edge.cycle + latency + 1))
            self._tail = (self._tail + 1) % 16
        if oldest and not dequeue:
            assert q[f"count_{self._head}"] == max(0, oldest[1] - self._cycle)
        last_valid = self._head + len(self._queue) >= 16
        assert (q["head"], q["tail"], q["last_valid"]) == (self._head, self._tail, last_valid)

        # Count accepted training rather than read acknowledgements or clocks.
        if p["teacher_state"]:
            assert (p["teacher_ptr"], p["teacher_round"]) == (self._visit % 37, self._visit // 37)
            if active:
                assert p["read_ptr"] == self._visit % 37
                self._visit += 1
            assert (q["teacher_ptr"], q["teacher_round"]) == (self._visit % 37, self._visit // 37)
        else:
            assert not active
            self._visit = 0
            assert (q["teacher_ptr"], q["teacher_round"]) == (0, 0)

        self._events.extend(self._coverage.history_events(
            cycle, count=count, younger_ready=younger_ready, dequeue=dequeue,
            previous_delay=self._last_delay,
        ))
        self._last_delay = before.delay

    def finish(self):
        assert not self._queue, f"unretired history writes: {list(self._queue)}"
        assert self._result is self._next_result is None, "unreturned RRT reads"
        self._coverage.sample_checked_events(self._events)
        self._events.clear()


class TeacherPhaseChecker(HistoryRrtChecker):
    """Compare one phase against an O5 accumulator fed by the RRT reference."""

    ORDERS = ("best", "worst", "victim")
    TREES = {order: f"student.{order}Idx_{order}Select" for order in ORDERS}
    LEVELS = (((0, 1, 2), (3, 4, 5), (6, 7, 8), (9, 10, 11)), ((12, 13, 14), (15, 16, 17)))
    SELECTOR_PROBES = {
        f"{order}_input_{bank}": f"{tree}.io_sel_{bank}_conf"
        for order, tree in TREES.items()
        for bank in range(8)
    } | {f"{order}_chosen": f"{tree}.io_chosen_bits" for order, tree in TREES.items()}
    for _order, _tree in TREES.items():
        _coverage = "lastPhaseCov" if _order == "victim" else "curPhaseCov"
        for _level in LEVELS:
            for _valid, _index, _entry in _level:
                for _field, _register in (
                    ("valid", "REG" if _valid == 0 else f"REG_{_valid}"),
                    ("index", f"REG_{_index}"),
                    ("conf", f"REG_{_entry}_conf"),
                    ("abs", f"REG_{_entry}_absOffset"),
                    ("cov", f"REG_{_entry}_{_coverage}"),
                ):
                    SELECTOR_PROBES[f"{_order}_{_index}_{_field}"] = f"{_tree}.{_register}"
    del _order, _tree, _coverage, _level, _valid, _index, _entry, _field, _register

    # Current candidate list from the learning table described by C-TEACH-ROUND.
    CANDIDATES = (
        -32, -30, -27, -25, -24, -20, -18, -16, -15, -12, -10, -9, -8, -6,
        -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16, 18,
        20, 24, 25, 27, 30,
    )
    PROBES = HistoryRrtChecker.PROBES | {
        "best_score": "scoreTable.bestScore",
        "best_offset": "scoreTable.bestOffset",
        "commit": "scoreTable.io_phaseEndPulse",
        "committed_offset": "scoreTable.io_phaseBestOffsetCommitted",
        "committed_enable": "scoreTable.io_phaseIssueEnable",
        "public_offset": "scoreTable.io_prefetchOffset",
        "public_disable": "scoreTable.io_prefetchDisable",
        "student_end": "student.io_teacherPhaseEnd",
        "student_capture": "student.state",
        "student_enable": "student.io_selectedEnable",
        **{f"pool_valid_{bank}": f"student.pool_{bank}_valid" for bank in range(8)},
        **{f"pool_offset_{bank}": f"student.pool_{bank}_offset" for bank in range(8)},
        **{f"pool_abs_{bank}": f"student.pool_{bank}_absOffset" for bank in range(8)},
        "match": "student.endHasMatch",
        "student_end_issue": "student.endIssueEn",
        "student_end_offset": "student.endTeacherOffset",
        "free": "student.endHasFree",
        "free_index": "student.endFreeIdx",
        "rank_best": "student.endBestIdx",
        "rank_worst": "student.endWorstIdx",
        "rank_victim": "student.endVictimIdx",
        "selected_offset": "student.io_selectedOffset",
        **{f"current_cov_{bank}": f"student.pool_{bank}_curPhaseCov" for bank in range(8)},
        **{f"previous_cov_{bank}": f"student.pool_{bank}_lastPhaseCov" for bank in range(8)},
        **{f"pool_conf_{bank}": f"student.pool_{bank}_conf" for bank in range(8)},
        "student_train_count": "student.phaseTrainCount",
        "student_end_count": "student.endTrainCount",
        "student_clear": "student.filterTable.io_clear",
        **{f"score_{ptr}": f"scoreTable.st_{ptr}_score" for ptr in range(37)},
    }

    def __init__(self, coverage, released):
        super().__init__(coverage, released)
        self._winner = 2
        self._slots = (StudentSlot(),) * 8
        self._selector_generation = None
        self.published_offset = None
        self.selected_offset = None
        self._previous_edge = None
        self._previous_counts = None
        self.begin_phase()
        self.check_reset(released)

    @property
    def pool(self):
        return [slot.offset for slot in self._slots if slot.offset is not None]

    @property
    def committed(self):
        return self._commit is not None

    def begin_phase(self, *, bank_history=None):
        self._bank_history = bank_history
        self._scores = [0] * len(self.CANDIDATES)
        self._high_score = 0
        self._commit = None
        self._observed_publish = False
        self._rank_input = None
        self._ranked = None
        self.last_response_changed_rank = False
        self.closed_phase = False

    def check_reset(self, snapshot):
        self._check_pool(snapshot, (StudentSlot(),) * 8)
        p = snapshot.probes
        assert p["selected_offset"] == 1
        for key in (
            "student_enable", "student_capture", "student_end", "student_train_count",
            "student_end_count", "student_end_issue", "student_end_offset", "match",
            "free", "free_index", "rank_best", "rank_worst", "rank_victim",
        ):
            assert not p[key], f"student reset left {key}={p[key]}"
        if "best_input_0" in p:
            for order in self.ORDERS:
                assert all(p[f"{order}_input_{bank}"] == 0 for bank in range(8))
                assert all(not p[f"{order}_{index}_valid"]
                           for level in self.LEVELS for _, index, _ in level)

    @staticmethod
    def _counts(snapshot):
        return tuple(snapshot.probes[f"current_cov_{bank}"] for bank in range(8))

    def _operands(self, counts):
        return tuple(replace(slot, current=count) for slot, count in zip(self._slots, counts, strict=True))

    @staticmethod
    def _check_pool(snapshot, expected):
        p = snapshot.probes
        for bank, slot in enumerate(expected):
            offset = slot.offset or 0
            observed = (
                p[f"pool_valid_{bank}"], p[f"pool_offset_{bank}"], p[f"pool_abs_{bank}"],
                decode_student_confidence(p[f"pool_conf_{bank}"]),
                p[f"current_cov_{bank}"], p[f"previous_cov_{bank}"],
            )
            wanted = (slot.offset is not None, offset % 128, abs(offset),
                      slot.confidence, slot.current, slot.previous)
            assert observed == wanted, f"student pool slot {bank}: got {observed}, expected {wanted}"

    def _check_selector_inputs(self, snapshot, slots):
        p = snapshot.probes
        expected = tuple(slot.confidence for slot in slots)
        for order in self.ORDERS:
            observed = tuple(decode_student_confidence(p[f"{order}_input_{bank}"]) for bank in range(8))
            assert observed == expected, f"{order} selector input confidence {observed} != {expected}"

    def _check_selector_level(self, snapshot, slots, level):
        p = snapshot.probes
        width = 2 << level
        for order in self.ORDERS:
            for group, (_, index, _) in enumerate(self.LEVELS[level]):
                bank = student_rank(slots, order, range(group * width, (group + 1) * width))
                slot = slots[bank]
                valid = p[f"{order}_{index}_valid"]
                assert (valid, p[f"{order}_{index}_index"]) == (slot.offset is not None, bank)
                assert decode_student_confidence(p[f"{order}_{index}_conf"]) == slot.confidence
                assert p[f"{order}_{index}_abs"] == abs(slot.offset or 0)
                count = slot.previous if order == "victim" else slot.current
                assert p[f"{order}_{index}_cov"] == count

    def _check_selector_tail(self, cycle):
        if self._selector_generation is None:
            return
        at, old, new = self._selector_generation
        distance = cycle.before.edge.cycle - at
        assert distance in (1, 2)
        assert not cycle.before.edge.train_fire, "selector propagation requires two idle edges"
        self._check_selector_inputs(cycle.after, new)
        self._check_selector_level(cycle.after, new, 0)
        second_level = old if distance == 1 else new
        self._check_selector_level(cycle.after, second_level, 1)
        for order in self.ORDERS:
            assert cycle.after.probes[f"{order}_chosen"] == student_rank(second_level, order)
        if distance == 2:
            self._selector_generation = None

    def check(self, cycle):
        before, after = cycle.before, cycle.after
        p, q = before.probes, after.probes
        previous, self._previous_edge = self._previous_edge, before
        current_counts = tuple(self._bank_history.counts) if self._bank_history is not None else None
        prior_counts, self._previous_counts = self._previous_counts, current_counts
        visits = self._visit
        response = self._result
        super().check(cycle)
        if self.closed_phase:
            self._check_selector_tail(cycle)
            return
        if before.edge.train_fire:
            assert p["read_offset"] == self.CANDIDATES[visits % len(self.CANDIDATES)] % 128

        if self._commit is None:
            if not p["teacher_state"]:
                return  # The release edge establishes the first scoring phase.
            assert not p["commit"] and not p["student_end"]
            assert (p["best_score"], p["best_offset"]) == (self._high_score, self._winner % 128)
            old_winner = self._winner
            score = 0
            if response is not None:
                ptr, hit, _, _ = response
                self._scores[ptr] += int(hit)
                score = self._scores[ptr]
                assert q[f"score_{ptr}"] == score
                self._events.append(("rrt", "rrt_return", "return_consumed", before.edge))
                if hit and score == self._high_score and old_winner != self.CANDIDATES[ptr]:
                    self._events.append(("teacher", "teach_score", "tie_keeps_winner", before.edge))
                if score > self._high_score:
                    self._high_score = score
                    self._winner = self.CANDIDATES[ptr]
                    self._events.append(("teacher", "teach_score", "strict_overtake", before.edge))
            assert (q["best_score"], q["best_offset"]) == (self._high_score, self._winner % 128)
            commits = score == 31 or visits // len(self.CANDIDATES) == 50
            assert bool(q["commit"]) == commits
            if commits:
                assert (q["public_disable"], q["public_offset"]) == (p["public_disable"], p["public_offset"])
                assert (q["committed_enable"], q["committed_offset"]) == (bool(self._high_score), self._winner % 128)
                if score == 31:
                    self._events.append(("teacher", "teach_score", "early_limit", before.edge))
                if self._winner != old_winner:
                    self._events.append(("teacher", "teach_score", "last_response_changes_winner", before.edge))
                self._commit = before
                self._rank_input = previous
                self._rank_slots = self._operands(prior_counts if prior_counts is not None else self._counts(previous))
            return

        assert not before.edge.train_fire
        if not self._observed_publish:
            assert p["commit"] and p["student_end"] and not p["student_capture"]
            assert p["student_clear"] and not p["query"] and not p["query_ready"]
            slots = self._operands(current_counts if current_counts is not None else self._counts(before))
            self._check_pool(before, slots)
            if self._bank_history is not None:
                assert p["student_train_count"] == self._bank_history.train_count
            assert q["student_capture"] and not q["commit"]
            assert q["student_end_count"] == p["student_train_count"]
            assert q["student_train_count"] == p["student_train_count"]
            assert self._counts(after) == tuple(slot.current for slot in slots)
            self._ranked = tuple(student_rank(self._rank_slots, order) for order in self.ORDERS)
            assert tuple(q[f"rank_{name}"] for name in self.ORDERS) == self._ranked
            if "best_input_0" in p:
                self._check_selector_inputs(before, slots)
                assert tuple(p[f"{order}_chosen"] for order in self.ORDERS) == self._ranked
            issue = bool(self._high_score)
            assert (q["match"], q["free"], q["student_end_issue"], q["student_end_offset"]) == (
                issue and self._winner in self.pool, len(self.pool) < 8, issue, self._winner % 128,
            )
            if len(self.pool) < 8:
                assert q["free_index"] == len(self.pool)
            if len(self.pool) > 1:
                self._events.extend(("student", "stud_rank", name, self._rank_input.edge)
                                    for name in self.ORDERS)
                if tuple(student_rank(self._rank_slots, order, signed=False) for order in self.ORDERS) != self._ranked:
                    self._events.append(("student", "stud_rank", "signed_tie_break", self._rank_input.edge))
                if (sum(slot.current - old.current for slot, old in zip(slots, self._rank_slots, strict=True)) == 1
                        and tuple(student_rank(slots, order) for order in self.ORDERS) != self._ranked):
                    self.last_response_changed_rank = True
                    self._events.append((
                        "student", "stud_rank", "last_response_separates_generations", self._rank_input.edge,
                    ))
            self._phase_end_slots = slots
            self._end_count = p["student_train_count"]
            assert (q["public_disable"], q["public_offset"]) == (not self._high_score, self._winner % 128)
            if "confidence" in p:
                delta = 2 if p["public_disable"] else -1
                expected_confidence = max(0, min(15, p["confidence"] + delta))
                assert q["confidence"] == expected_confidence
            assert q["best_score"] == 0
            self.published_offset = self._winner if self._high_score else None
            if response is not None:
                ptr, hit, _, _ = response
                assert q[f"score_{ptr}"] == 0
                if hit:
                    self._events.append(("rrt", "rrt_return", "late_return", before.edge))
            self._observed_publish = True
            return

        assert p["student_capture"] and p["student_clear"]
        assert not p["query"] and not p["query_ready"] and not q["student_capture"] and not q["student_clear"]
        assert q["student_train_count"] == 0
        slots = self._phase_end_slots
        self._check_pool(before, slots)
        best = slots[self._ranked[0]]
        # The generated leaf exports offset/enable. Selection validity is the
        # winning old slot's membership, and is required for enabled selection.
        enabled = best.offset is not None and best.current >= self._end_count // 32
        assert (q["student_enable"], q["selected_offset"]) == (enabled, (best.offset or 0) % 128)
        self.selected_offset = best.offset if enabled else None

        teacher_offset = self._winner if self._high_score else None
        if teacher_offset is not None:
            if teacher_offset in self.pool:
                event = "matched_candidate"
            elif len(self.pool) < 8:
                if not self.pool:
                    self._events.append(("student", "stud_select", "old_pool_selection", before.edge))
                event = "first_free_slot"
            else:
                event = "full_pool_victim"
            self._events.append(("student", "stud_select", event, before.edge))
        self._slots = student_phase_update(slots, self._ranked, teacher_offset)
        self._check_pool(after, self._slots)
        if "best_input_0" in p:
            self._check_selector_inputs(after, self._slots)
            self._check_selector_level(after, slots, 0)
            self._selector_generation = (before.edge.cycle, slots, self._slots)
        self._events.append(("student", "stud_select", "cleanup", before.edge))
        self._events.extend((
            ("teacher", "teach_publish", "nonzero_score" if self._high_score else "all_zero", self._commit.edge),
            ("teacher", "teach_publish", "public_and_student_phases", self._commit.edge),
        ))
        self.closed_phase = True


STUDENT_FILTER = "student.filterTable"


class StudentWindowChecker:
    """O4/O5 bank-zero bitmap and query/consume/write phase comparisons."""

    PROBES = {
        "query": f"{STUDENT_FILTER}.io_queryReq_valid",
        "query_ready": f"{STUDENT_FILTER}.io_queryReq_ready",
        "query_valid": f"{STUDENT_FILTER}.io_queryResp_valid",
        "clear": f"{STUDENT_FILTER}.io_clear",
        "update_busy": f"{STUDENT_FILTER}.s2_writeEnable",
        "train_count": "student.phaseTrainCount",
        "coverage_0": "student.pool_0_curPhaseCov",
        "pool_0": "student.pool_0_valid",
        "pool_offset_0": "student.pool_0_offset",
        "rows_0": f"{STUDENT_FILTER}.entryValids_0",
        **{f"hit_{bank}": f"{STUDENT_FILTER}.io_queryResp_bits_{bank}" for bank in range(8)},
        **{
            f"bank_{bank}_{key}": f"{STUDENT_FILTER}.table_{bank}.array.RW0_{port}"
            for bank in range(8)
            for key, port in (("en", "en"), ("write", "wmode"), ("row", "addr"))
        },
        "write_bitmask_0": f"{STUDENT_FILTER}.table_0.array.RW0_wmask",
        "write_data_0": f"{STUDENT_FILTER}.table_0.array.RW0_wdata",
    }

    def __init__(self, coverage, *, displacement, stale_rows):
        self._coverage = coverage
        self._displacement = displacement
        self._rows = {}
        self._stale_rows = stale_rows
        self._first_write = None
        self._later_write = None
        self._events = []

    @staticmethod
    def _locate(block):
        return divmod((block & 0x7FF) ^ ((block >> 11) & 0x7FF), 64)

    def check(self, start, consume, update):
        p, q = start.before.probes, start.after.probes
        c, d = consume.before.probes, consume.after.probes
        w, z = update.before.probes, update.after.probes
        edge = start.before.edge
        assert edge.train_fire and not consume.before.edge.train_valid
        assert (consume.before.edge.cycle, update.before.edge.cycle) == (edge.cycle + 1, edge.cycle + 2)
        assert all(sample.before.edge.epoch == edge.epoch for sample in (consume, update))
        assert not p["clear"] and not c["clear"] and not w["clear"]
        assert p["query"] and p["query_ready"] and q["query_valid"] and c["query_valid"]
        assert not d["query_valid"] and not z["query_valid"]
        row, bit = self._locate(edge.train_block)
        assert p["pool_0"] == (self._displacement is not None)
        if self._displacement is not None:
            assert p["pool_offset_0"] == self._displacement % 128
        expected_hit = bool(self._rows.get(row, 0) & (1 << bit))
        assert tuple(c[f"hit_{bank}"] for bank in range(8)) == (int(expected_hit),) + (0,) * 7
        for bank in range(8):
            assert (p[f"bank_{bank}_en"], p[f"bank_{bank}_write"], p[f"bank_{bank}_row"]) == (1, 0, row)
        assert d["train_count"] == c["train_count"] + 1
        assert d["coverage_0"] == c["coverage_0"] + expected_hit
        assert (z["train_count"], z["coverage_0"]) == (d["train_count"], d["coverage_0"])
        if expected_hit:
            self._events.append(("student", "stud_query", "bank_0_hit", consume.before.edge))
        else:
            self._events.append(("student", "stud_query", "all_miss_consumed", consume.before.edge))
            if row not in self._rows:
                assert not (p["rows_0"] & (1 << row))
                if self._stale_rows.get(row, 0) & (1 << bit):
                    self._events.append(("student", "stud_query", "invalid_excluded", consume.before.edge))

        prediction = None if self._displacement is None else edge.train_block + self._displacement
        in_page = prediction is not None and edge.train_block // 64 == prediction // 64
        assert w["update_busy"] and not w["query_ready"] and not z["update_busy"]
        assert not update.before.edge.train_ready
        assert tuple(w[f"bank_{bank}_write"] for bank in range(8)) == (int(in_page),) + (0,) * 7
        assert tuple(w[f"bank_{bank}_en"] for bank in range(8)) == (int(in_page),) + (0,) * 7
        if in_page:
            target, bit = self._locate(prediction)
            bitmask = 1 << bit
            old_word = self._rows.get(target)
            assert w["bank_0_row"] == target
            assert w["write_data_0"] == bitmask
            assert w["write_bitmask_0"] == (bitmask if old_word is not None else (1 << 64) - 1)
            assert z["rows_0"] == (w["rows_0"] | (1 << target))
            self._rows[target] = (old_word or 0) | bitmask
            if old_word is None and self._first_write is None:
                self._first_write = update.before
            if old_word is not None and self._later_write is None:
                self._later_write = update.before
        else:
            assert z["rows_0"] == w["rows_0"]
            result = "no_candidate_busy" if prediction is None else "cross_page_busy"
            if update.before.edge.train_valid:
                self._events.append(("student", "stud_update", result, update.before.edge))

    def confirm_word(self, sample, *, first_bit, later_bit, stale_bit):
        """Credit first/later writes after reversibly distinguishing three read bits."""
        first, later, stale = sample
        for cycle, block in zip(sample, (first_bit, later_bit, stale_bit), strict=True):
            assert cycle.before.edge.train_fire and cycle.before.edge.train_block == block
        assert first.after.probes["hit_0"] and later.after.probes["hit_0"]
        assert not stale.after.probes["hit_0"]
        assert self._first_write and self._later_write
        self._events.extend((
            ("student", "stud_update", "first_write_clears_row", self._first_write.edge),
            ("student", "stud_update", "later_write_preserves_bits", self._later_write.edge),
        ))

    def finish(self):
        self._coverage.sample_checked_events(self._events)
        self._events.clear()


class BankHitChecker:
    """Check a known no-overlap write/query history across the whole bank pool."""

    PROBES = StudentWindowChecker.PROBES | {
        **{
            f"bank_{bank}_{key}": f"{STUDENT_FILTER}.table_{bank}.array.RW0_{port}"
            for bank in range(8)
            for key, port in (("mask", "wmask"), ("data", "wdata"))
        },
        **{f"bank_count_{bank}": f"student.pool_{bank}_curPhaseCov" for bank in range(8)},
        **{f"bank_rows_{bank}": f"{STUDENT_FILTER}.entryValids_{bank}" for bank in range(8)},
    }

    def __init__(self, coverage, offsets):
        assert len(offsets) == len(set(offsets)) == 8 and all(offsets)
        self._coverage = coverage
        self._offsets = offsets
        self._words = [{} for _ in offsets]
        self._valid_rows = [0] * len(offsets)
        self.counts = [0] * len(offsets)
        self.train_count = 0
        self._events = []

    def check(self, start, consume, update, *, terminal_clear=False):
        p, c, q = start.before.probes, consume.before.probes, consume.after.probes
        w, z = update.before.probes, update.after.probes
        edge = start.before.edge
        block = edge.train_block
        assert edge.train_fire and all(not step.before.edge.train_valid for step in (consume, update))
        assert edge.cycle + 1 == consume.before.edge.cycle and edge.cycle + 2 == update.before.edge.cycle
        assert not p["clear"] and p["query"] and p["query_ready"] and c["query_valid"]
        assert not c["clear"] and not q["query_valid"]
        assert c["train_count"] == self.train_count
        self.train_count += 1
        assert q["train_count"] == self.train_count
        assert bool(w["clear"]) == terminal_clear
        if terminal_clear:
            assert not w["query_ready"] and not w["query"] and not z["query_valid"]
            assert z["train_count"] == self.train_count
        row, query_bit = StudentWindowChecker._locate(block)
        for bank, offset in enumerate(self._offsets):
            words = self._words[bank]
            hit = bool(words.get(row, 0) & (1 << query_bit))
            assert c[f"hit_{bank}"] == hit
            assert c[f"bank_count_{bank}"] == self.counts[bank]
            self.counts[bank] += hit
            assert q[f"bank_count_{bank}"] == self.counts[bank]
            assert (p[f"bank_{bank}_en"], p[f"bank_{bank}_write"], p[f"bank_{bank}_row"]) == (1, 0, row)
            assert w[f"bank_rows_{bank}"] == self._valid_rows[bank]

            prediction = block + offset
            same_page = block // 64 == prediction // 64
            writes = same_page and not terminal_clear
            assert (w[f"bank_{bank}_en"], w[f"bank_{bank}_write"]) == (writes, writes)
            if terminal_clear:
                self._valid_rows[bank] = 0
                words.clear()
                assert z[f"bank_count_{bank}"] == self.counts[bank]
            if writes:
                target, bit_index = StudentWindowChecker._locate(prediction)
                bit = 1 << bit_index
                old_word = words.get(target, 0)
                expected_mask = bit if old_word else (1 << 64) - 1
                assert (w[f"bank_{bank}_row"], w[f"bank_{bank}_data"], w[f"bank_{bank}_mask"]) == (
                    target, bit, expected_mask,
                )
                words[target] = old_word | bit
                self._valid_rows[bank] |= 1 << target
            assert z[f"bank_rows_{bank}"] == self._valid_rows[bank]
            if hit:
                self._events.append(("student", "stud_query", f"bank_{bank}_hit", consume.before.edge))

    def finish(self):
        self._coverage.sample_checked_events(self._events)
        self._events.clear()
