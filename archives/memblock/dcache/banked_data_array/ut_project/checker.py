"""Independent comparison chain for BankedDataArray.

The checker consumes one immutable per-rising-edge Bundle snapshot (captured by
the Toffee SamplingMonitor) and never reads live DUT signals.  From the snapshot
inputs it decodes accepted transactions, updates the independent model
(`model.py`), and compares observable outputs at the contract phases:

- load read: request accepted at valid&&ready beat T, 8-slot response checked at
  beat T+1; selected banks compared against the independent row model, unselected
  slots recorded as open shared-bank hold (C-READ-HOLD deferred);
- write: valid beat T sampled, commit applied at edge T+1 after T's read response
  has been compared (same-cycle read sees old value);
- ready: combinational at each beat against previous-beat write mask;
- conflict slow flags: same-cycle conflict computed at T, registered slow outputs
  compared at T+1;
- readline: accepted request data computed at T, typical can_go/can_resp/stall
  capture/hold compared at the beat after can_resp; clean ECC checked for
  selected banks;
- delayed load ECC flags: compared at beat T+2 for the read accepted at T.

First mismatch raises `CheckerMismatch` immediately (fail-fast propagation).
Coverage sampling happens in the same consumer path from the same snapshot.
"""

from __future__ import annotations

from typing import Any, Optional

from model import (
    BankedDataArrayModel,
    ConflictResult,
    LineExpectation,
    OpenSemanticsError,
    SlotExpectation,
    conflict_expectation,
    read_ready_expected,
    readline_ready_expected,
    set_index,
)
from transactions import (
    BANK_MASK_ALL,
    NUM_BANKS,
    NUM_READ_PORTS,
    NUM_SLOTS,
    ReadResponse,
    ReadlineControl,
    ReadlineRequest,
    ReadlineResponse,
    ReadRequest,
    WriteRequest,
    one_hot_way,
)


class CheckerMismatch(AssertionError):
    """Observed DUT output differs from the independent expected value."""


def _u(node: Any) -> int:
    value = node.value if hasattr(node, "value") else node
    return int(value)


class BankedDataArrayChecker:
    """Per-edge independent checker and transaction ledger."""

    def __init__(self, model: BankedDataArrayModel, coverage: Any = None) -> None:
        self.model = model
        self.coverage = coverage
        self.cycle = 0
        # Previous-beat write state (write_valid_reg / write_bank_mask_reg).
        self._prev_write_valid = False
        self._prev_write_mask = 0
        self._pending_commit: Optional[WriteRequest] = None
        # Last committed write rows and commit cycle for C-WRITE-TIMING.
        self._last_commit_cycle = -1
        self._last_commit_rows: dict[tuple[int, int, int], int] = {}
        # Write-block recovery flags for C-CONFLICT-WR.
        self._wr_read_blocked_pending = False
        self._wr_line_blocked_pending = False
        # Expected load responses computed at beat T, compared at T+1.
        self._pending_read_expect: list[Optional[list[SlotExpectation]]] = [None] * NUM_READ_PORTS
        self._pending_read_req: list[Optional[ReadRequest]] = [None] * NUM_READ_PORTS
        # Expected slow flags computed at T, compared at T+1.
        self._pending_slow: Optional[dict[str, Any]] = None
        # Delayed ECC history: per beat, per port: None=no accepted read,
        # True=accepted with all selected rows primed clean, False=unprimed.
        self._read_accept_history: list[list[Optional[bool]]] = []
        # Readline state.
        self._line_next_data: Optional[tuple[int, list[LineExpectation], ReadlineRequest]] = None
        self._line_current: Optional[tuple[list[LineExpectation], ReadlineRequest]] = None
        self._line_hold: Optional[tuple[list[LineExpectation], ReadlineRequest]] = None
        self._line_last_request: Optional[ReadlineRequest] = None
        self._pending_line_compare: Optional[tuple[list[LineExpectation], str]] = None
        self._last_slow_any: list[bool] = [False, False, False]
        # Counters and ledgers (for env selftest / reports).
        self.counts = {
            "snapshots": 0,
            "read_accepts": 0,
            "read_slots_compared": 0,
            "read_slots_skipped_slow": 0,
            "read_unprimed_slots": 0,
            "write_beats": 0,
            "write_commits": 0,
            "ready_checks": 0,
            "slow_checks": 0,
            "line_accepts": 0,
            "line_compared_banks": 0,
            "delayed_ecc_checks": 0,
            "line_ecc_checks": 0,
        }
        self.open_observations: list[str] = []
        self.unprimed_observations: list[str] = []
        # Latest immutable observed responses (read by env response API).
        self.last_read_response: list[Optional[ReadResponse]] = [None] * NUM_READ_PORTS
        self.last_read_response_cycle: list[Optional[int]] = [None] * NUM_READ_PORTS
        self.last_line_response: Optional[ReadlineResponse] = None
        # Latest observed per-beat outputs for test-level assertions.
        self.last_ready = [False, False, False]
        self.last_line_ready = False
        self.last_slow_bank = [False, False, False]
        self.last_slow_rr = [False, False, False]
        self.last_delayed_correctable = [0, 0, 0]
        self.last_delayed_uncorrectable = [0, 0, 0]

    # ------------------------------------------------------------------
    # Decoding current snapshot inputs
    # ------------------------------------------------------------------
    def _decode_read_requests(self, snap: Any) -> list[Optional[ReadRequest]]:
        requests: list[Optional[ReadRequest]] = [None, None, None]
        for port in range(NUM_READ_PORTS):
            p = snap.read[port]
            if _u(p.valid) != 1:
                continue
            requests[port] = ReadRequest(
                port=port,
                addr=_u(p.addr),
                addr_dup=_u(p.addr_dup),
                way_en=_u(p.way_en),
                bank_mask=_u(p.bank_mask),
                lqidx_flag=_u(p.lqidx_flag),
                lqidx_value=_u(p.lqidx_value),
            )
        return requests

    def _decode_write(self, snap: Any) -> WriteRequest:
        w = snap.write
        dup_valid = 0
        way_en = []
        addr = []
        for bank in range(NUM_BANKS):
            dup = snap.write_dup[bank]
            if _u(dup.valid):
                dup_valid |= 1 << bank
            way_en.append(_u(dup.way_en))
            addr.append(_u(dup.addr))
        return WriteRequest(
            wmask=_u(w.wmask),
            data=tuple(_u(w.data[bank]) for bank in range(NUM_BANKS)),
            dup_valid=dup_valid,
            way_en=tuple(way_en),
            addr=tuple(addr),
            valid=_u(w.valid) == 1,
        )

    def _decode_readline(self, snap: Any) -> Optional[ReadlineRequest]:
        rl = snap.readline
        if _u(rl.valid) != 1:
            return None
        return ReadlineRequest(addr=_u(rl.addr), rmask=_u(rl.rmask), way=_u(rl.way))

    def _decode_control(self, snap: Any) -> ReadlineControl:
        rl = snap.readline
        return ReadlineControl(
            can_go=_u(rl.can_go) == 1,
            stall=_u(rl.stall) == 1,
            can_resp=_u(rl.can_resp) == 1,
        )

    # ------------------------------------------------------------------
    # Comparisons
    # ------------------------------------------------------------------
    def _mismatch(self, message: str) -> None:
        raise CheckerMismatch(message)

    def _compare_read_responses(self, snap: Any, cycle: int) -> None:
        pending_slow = self._pending_slow
        for port in range(NUM_READ_PORTS):
            expectations = self._pending_read_expect[port]
            request = self._pending_read_req[port]
            if expectations is None:
                continue
            slots = [_u(snap.read_resp[port][slot]) for slot in range(NUM_SLOTS)]
            self.last_read_response[port] = ReadResponse(port=port, slots=tuple(slots))
            self.last_read_response_cycle[port] = cycle
            if pending_slow is not None:
                slow_expected = pending_slow["expected"][port]
                if slow_expected is not None and slow_expected[0]:
                    # bank_conflict_slow is active on this response beat: the
                    # port's read enable was suppressed, so its data is not a
                    # legal comparison target (O-CONFLICT).
                    self.counts["read_slots_skipped_slow"] += sum(
                        1 for exp in expectations if exp.selected
                    )
                    continue
            for exp in expectations:
                if not exp.selected:
                    continue
                observed = slots[exp.slot]
                if not exp.primed:
                    self.counts["read_unprimed_slots"] += 1
                    self.unprimed_observations.append(
                        f"cycle={cycle} port={port} slot={exp.slot} bank={exp.bank} "
                        f"observed={observed:#06x} (unprimed row; no expectation)"
                    )
                    if self.coverage is not None:
                        self.coverage.sample_init(observation="nonprimed_recorded")
                    continue
                self.counts["read_slots_compared"] += 1
                if observed != exp.expected:
                    self._mismatch(
                        f"cycle={cycle} port={port} slot={exp.slot} bank={exp.bank} "
                        f"request={request} expected={exp.expected:#06x} observed={observed:#06x}"
                    )
                if self.coverage is not None:
                    self.coverage.sample_ecc_roundtrip(data=exp.expected, path=f"load_{port}")
                    self.coverage.sample_init(observation="primed_consistent")

    def _compare_line_output(self, snap: Any, cycle: int) -> None:
        pending = self._pending_line_compare
        self._pending_line_compare = None
        if pending is None:
            return
        expectations, phase = pending
        self.last_line_response = ReadlineResponse(
            raw_data=tuple(_u(snap.readline_resp[bank]) for bank in range(NUM_BANKS)),
            error_mask=tuple(
                _u(snap.readline_ecc[bank].error_mask) for bank in range(NUM_BANKS)
            ),
            correctable=tuple(
                _u(snap.readline_ecc[bank].correctable) for bank in range(NUM_BANKS)
            ),
            uncorrectable=tuple(
                _u(snap.readline_ecc[bank].uncorrectable) for bank in range(NUM_BANKS)
            ),
        )
        selected_primed = [e for e in expectations if e.selected and e.primed]
        selected_unprimed = [e for e in expectations if e.selected and not e.primed]
        for exp in selected_unprimed:
            self.unprimed_observations.append(
                f"cycle={cycle} readline bank={exp.bank} (unprimed row; no expectation)"
            )
        if not selected_primed:
            return
        clean_zero = True
        for exp in selected_primed:
            observed = _u(snap.readline_resp[exp.bank])
            self.counts["line_compared_banks"] += 1
            if observed != exp.expected:
                self._mismatch(
                    f"cycle={cycle} readline bank={exp.bank} phase={phase} "
                    f"expected={exp.expected:#06x} observed={observed:#06x}"
                )
            ecc = snap.readline_ecc[exp.bank]
            error_mask = _u(ecc.error_mask)
            correctable = _u(ecc.correctable)
            uncorrectable = _u(ecc.uncorrectable)
            self.counts["line_ecc_checks"] += 1
            if error_mask != 0 or correctable != 0 or uncorrectable != 0:
                clean_zero = False
                self._mismatch(
                    f"cycle={cycle} readline bank={exp.bank} phase={phase} clean row ECC "
                    f"errorMask={error_mask:#06x} correctable={correctable} uncorrectable={uncorrectable}"
                )
            if self.coverage is not None:
                self.coverage.sample_ecc_roundtrip(data=exp.expected, path="readline")
        if self.coverage is not None:
            self.coverage.sample_ecc_line(phase=phase, clean_zero=clean_zero)

    def _check_delayed_ecc(self, snap: Any, cycle: int) -> None:
        if cycle < 2 or len(self._read_accept_history) < cycle - 1:
            return
        history = self._read_accept_history[cycle - 2]
        for port in range(NUM_READ_PORTS):
            record = history[port]
            if record is False:
                # selected unprimed rows: error flags unknown, skip assertion
                continue
            observed_corr = _u(snap.read_ecc[port].correctable_delayed)
            observed_uncorr = _u(snap.read_ecc[port].uncorrectable_delayed)
            self.counts["delayed_ecc_checks"] += 1
            if observed_corr != 0 or observed_uncorr != 0:
                self._mismatch(
                    f"cycle={cycle} port={port} delayed ECC expected 0/0 "
                    f"observed correctable={observed_corr} uncorrectable={observed_uncorr}"
                )
            if self.coverage is not None:
                self.coverage.sample_ecc_load_flags(
                    port=port, slow_suppressed=self._last_slow_any[port]
                )

    def _overlap_matches_pending_write(self, req: ReadRequest, overlap_mask: int) -> bool:
        """Classify whether an overlap-blocked read targets the same set/way row
        as the previous-beat write (overlap_block) or a different set/way
        (set_way_diff_block).  Banks without a committed row update are treated
        as mask-only overlap_block."""
        if self._pending_commit is None:
            return True
        updates = {
            bank: (set_i, way)
            for bank, set_i, way, _ in self.model.write_updates(self._pending_commit)
        }
        for bank in range(NUM_BANKS):
            if not ((overlap_mask >> bank) & 1):
                continue
            if bank not in updates:
                continue
            effective = req.addr_dup if bank < 16 else req.addr
            if updates[bank] != (set_index(effective), req.way):
                return False
        return True

    def _check_ready(self, snap: Any, cycle: int, read_reqs: list[Optional[ReadRequest]]) -> None:
        self.last_ready = [
            _u(snap.read[port].ready) == 1 for port in range(NUM_READ_PORTS)
        ]
        self.last_line_ready = _u(snap.readline.ready) == 1
        if cycle < 1:
            return
        for port in range(NUM_READ_PORTS):
            req = read_reqs[port]
            valid = req is not None
            bank_mask = req.bank_mask if req is not None else 0
            expected = read_ready_expected(
                self._prev_write_valid, self._prev_write_mask, bank_mask, valid
            )
            observed = _u(snap.read[port].ready) == 1
            self.counts["ready_checks"] += 1
            if observed != expected:
                self._mismatch(
                    f"cycle={cycle} port={port} read ready expected={int(expected)} "
                    f"observed={int(observed)} prev_write_valid={self._prev_write_valid} "
                    f"prev_write_mask={self._prev_write_mask:#x} bank_mask={bank_mask:#x} valid={valid}"
                )
            if self.coverage is not None and valid:
                overlap_mask = (
                    self._prev_write_mask & bank_mask & BANK_MASK_ALL
                    if self._prev_write_valid
                    else 0
                )
                if self._prev_write_valid and overlap_mask:
                    pattern = (
                        "overlap_block"
                        if self._overlap_matches_pending_write(req, overlap_mask)
                        else "set_way_diff_block"
                    )
                    self.coverage.sample_conflict_wr_read(pattern=pattern)
                    if observed is False:
                        self._wr_read_blocked_pending = True
                        self.coverage.sample_write_timing(
                            timing_class="next_cycle_blocked"
                        )
                elif self._prev_write_valid and not overlap_mask:
                    self.coverage.sample_conflict_wr_read(pattern="disjoint_allow")
                elif not self._prev_write_valid and _u(snap.write.valid) == 1:
                    self.coverage.sample_conflict_wr_read(pattern="samecycle_not_block")
                elif (
                    not self._prev_write_valid
                    and observed
                    and self._wr_read_blocked_pending
                ):
                    self.coverage.sample_conflict_wr_read(pattern="recovery_allow")
                    self._wr_read_blocked_pending = False
        rl = snap.readline
        rl_valid = _u(rl.valid) == 1
        rmask = _u(rl.rmask) if rl_valid else 0
        expected_rl = readline_ready_expected(
            self._prev_write_valid, self._prev_write_mask, rmask, rl_valid
        )
        observed_rl = _u(rl.ready) == 1
        self.counts["ready_checks"] += 1
        if observed_rl != expected_rl:
            self._mismatch(
                f"cycle={cycle} readline ready expected={int(expected_rl)} observed={int(observed_rl)} "
                f"prev_write_valid={self._prev_write_valid} prev_write_mask={self._prev_write_mask:#x} "
                f"rmask={rmask:#x} valid={rl_valid}"
            )
        if self.coverage is not None and rl_valid:
            overlap = bool(self._prev_write_mask & rmask & BANK_MASK_ALL)
            if self._prev_write_valid and overlap:
                self.coverage.sample_conflict_wr_line(pattern="overlap_block")
                if observed_rl is False:
                    self._wr_line_blocked_pending = True
            elif self._prev_write_valid and not overlap:
                self.coverage.sample_conflict_wr_line(pattern="disjoint_allow")
            elif (
                not self._prev_write_valid
                and observed_rl
                and self._wr_line_blocked_pending
            ):
                self.coverage.sample_conflict_wr_line(pattern="recovery_allow")
                self._wr_line_blocked_pending = False

    def _check_slow(self, snap: Any, cycle: int) -> None:
        self.last_slow_bank = [
            _u(snap.conflict[port].bank_conflict_slow) == 1
            for port in range(NUM_READ_PORTS)
        ]
        self.last_slow_rr = [
            _u(snap.conflict[port].rr_bank_conflict_slow) == 1
            for port in range(NUM_READ_PORTS)
        ]
        pending = self._pending_slow
        self._pending_slow = None
        if cycle < 2 or pending is None:
            return
        observed_any = [False, False, False]
        for port in range(NUM_READ_PORTS):
            exp = pending["expected"][port]
            if exp is None:
                continue
            exp_bank, exp_rr = exp
            obs_bank = self.last_slow_bank[port]
            obs_rr = self.last_slow_rr[port]
            observed_any[port] = obs_bank
            self.counts["slow_checks"] += 1
            if obs_bank != exp_bank or obs_rr != exp_rr:
                self._mismatch(
                    f"cycle={cycle} port={port} slow expected bank={int(exp_bank)} rr={int(exp_rr)} "
                    f"observed bank={int(obs_bank)} rr={int(obs_rr)} pattern={pending['rr_pattern']} "
                    f"line_pattern={pending['line_pattern']}"
                )
        self._last_slow_any = observed_any
        if self.coverage is not None:
            rr_pattern = pending["rr_pattern"]
            if rr_pattern.startswith("conflict"):
                for port in range(NUM_READ_PORTS):
                    if pending["expected"][port] is not None:
                        slow_class = (
                            "loser_slow"
                            if _u(snap.conflict[port].rr_bank_conflict_slow) == 1
                            else "winner_ready"
                        )
                        self.coverage.sample_conflict_rr(pattern=rr_pattern, slow_class=slow_class)
            else:
                self.coverage.sample_conflict_rr(pattern=rr_pattern, slow_class="winner_ready")
            line_pattern = pending["line_pattern"]
            slow_set = any(
                _u(snap.conflict[port].bank_conflict_slow) == 1 for port in range(NUM_READ_PORTS)
            )
            self.coverage.sample_conflict_line(pattern=line_pattern, slow_set=slow_set)

    # ------------------------------------------------------------------
    # Main per-snapshot processing
    # ------------------------------------------------------------------
    def process_snapshot(self, snap: Any) -> None:
        cycle = self.cycle
        self.counts["snapshots"] += 1
        self.last_delayed_correctable = [
            _u(snap.read_ecc[port].correctable_delayed)
            for port in range(NUM_READ_PORTS)
        ]
        self.last_delayed_uncorrectable = [
            _u(snap.read_ecc[port].uncorrectable_delayed)
            for port in range(NUM_READ_PORTS)
        ]

        # 1. Compare previous-beat pending outputs BEFORE applying this edge's
        #    write commit (same-cycle read must see the old value).
        self._compare_read_responses(snap, cycle)
        self._compare_line_output(snap, cycle)
        self._check_delayed_ecc(snap, cycle)

        # 2. Decode current inputs and compare combinational ready outputs.
        read_reqs = self._decode_read_requests(snap)
        write_req = self._decode_write(snap)
        line_req = self._decode_readline(snap)
        control = self._decode_control(snap)
        self._check_ready(snap, cycle, read_reqs)
        self._check_slow(snap, cycle)

        # 3. Apply previous-beat write commit at this edge.
        if self._pending_commit is not None:
            updates = self.model.apply_write(self._pending_commit)
            self.counts["write_commits"] += len(updates)
            self._last_commit_cycle = cycle
            self._last_commit_rows = {
                (set_i, way, bank): data for bank, set_i, way, data in updates
            }
            if self.coverage is not None:
                for bank, _set_i, way, _data in updates:
                    self.coverage.sample_write_commit(bank=bank, way=way)
            self._pending_commit = None

        # 4. Promote readline data that became available at this snapshot from
        #    a request accepted at the previous beat.
        if self._line_next_data is not None:
            ready_cycle, expectations, request = self._line_next_data
            if cycle >= ready_cycle:
                self._line_current = (expectations, request)
                self._line_next_data = None

        # 5. Compute expected slow flags for the next beat from current inputs
        #    and the previous-beat write state.
        rr_conflict, rr_loser, line_ports, rr_pattern, line_pattern = self._slow_inputs(
            read_reqs, line_req
        )
        expected_slow: list[Optional[tuple[bool, bool]]] = []
        for port in range(NUM_READ_PORTS):
            req = read_reqs[port]
            if req is None:
                expected_slow.append((False, False))
                continue
            wr = bool(
                self._prev_write_valid
                and (self._prev_write_mask & req.bank_mask & BANK_MASK_ALL)
            )
            rr_loser_port = rr_loser[port] if rr_loser is not None else None
            line_hit = line_ports[port]
            if rr_conflict[port] and rr_loser_port is None:
                expected_slow.append(None)  # open lqIdx ordering
            else:
                rr_hit = bool(rr_loser_port)
                expected_slow.append((bool(wr or line_hit or rr_hit), rr_hit))
        self._pending_slow = {
            "rr_pattern": rr_pattern,
            "line_pattern": line_pattern,
            "expected": expected_slow,
        }

        # 6. Process accepted load reads at this beat.
        history: list[Optional[bool]] = [None, None, None]
        active_reads = sum(1 for req in read_reqs if req is not None)
        samecycle_old = False
        post_commit_new = False
        unblocked_read = False
        for port in range(NUM_READ_PORTS):
            req = read_reqs[port]
            ready = _u(snap.read[port].ready) == 1
            accepted = req is not None and ready
            if not accepted:
                self._pending_read_expect[port] = None
                self._pending_read_req[port] = None
                continue
            self.counts["read_accepts"] += 1
            expectations = self.model.read_window(req)
            self._pending_read_expect[port] = expectations
            self._pending_read_req[port] = req
            selected = [e for e in expectations if e.selected]
            if any(not e.primed for e in selected):
                history[port] = False
            else:
                history[port] = True
            for exp in selected:
                if not exp.primed:
                    continue
                effective = req.addr_dup if exp.bank < 16 else req.addr
                set_i = set_index(effective)
                key = (set_i, req.way, exp.bank)
                if write_req.valid:
                    wway = one_hot_way(write_req.way_en[exp.bank], allow_zero=True)
                    if (
                        wway == req.way
                        and ((write_req.wmask >> exp.bank) & 1)
                        and ((write_req.dup_valid >> exp.bank) & 1)
                        and set_index(write_req.addr[exp.bank]) == set_i
                    ):
                        samecycle_old = True
                elif (
                    self._last_commit_cycle >= 0
                    and cycle > self._last_commit_cycle
                    and key in self._last_commit_rows
                    and self._last_commit_rows[key] == exp.expected
                ):
                    post_commit_new = True
                else:
                    unblocked_read = True
            if self.coverage is not None:
                self.coverage.sample_read(
                    port=port,
                    addr=req.addr,
                    addr_dup=req.addr_dup,
                    bank_mask=req.bank_mask,
                    way=req.way,
                    active_ports=active_reads,
                )
        if self.coverage is not None:
            if samecycle_old:
                self.coverage.sample_write_timing(timing_class="samecycle_old")
            if post_commit_new:
                self.coverage.sample_write_timing(timing_class="post_commit_new")
            if unblocked_read:
                self.coverage.sample_write_timing(timing_class="unblocked_read")
        self._read_accept_history.append(history)

        # 7. Process readline acceptance and control updates.
        line_ready = _u(snap.readline.ready) == 1
        if line_req is not None and line_ready:
            self.counts["line_accepts"] += 1
            line_exp = self.model.readline(line_req)
            self._line_next_data = (cycle + 1, line_exp, line_req)
            self._line_last_request = line_req
        # Current data available for the response mux at this snapshot:
        line_for_mux = self._line_current
        if control.stall and control.can_go:
            if line_for_mux is not None:
                self._line_hold = line_for_mux
        if control.can_resp:
            data_for_resp = line_for_mux if control.can_go else self._line_hold
            if data_for_resp is not None:
                phase = "can_resp_capture" if control.can_go else "hold"
                self._pending_line_compare = (data_for_resp[0], phase)
            else:
                self._pending_line_compare = None
        else:
            self._pending_line_compare = None
        if self.coverage is not None:
            self._sample_line_coverage(snap, line_req, control, line_ready)

        # 8. Process write valid beat: schedule commit for next edge and update
        #    previous-write state for next-beat ready/conflict.
        if write_req.valid:
            self.counts["write_beats"] += 1
            self._pending_commit = write_req
        else:
            self._pending_commit = None
        if self.coverage is not None:
            self._sample_write_gate_coverage(write_req)
        self._prev_write_valid = bool(write_req.valid)
        self._prev_write_mask = write_req.wmask if write_req.valid else 0

        if self.coverage is not None and cycle == 0 and all(
            req is None for req in read_reqs
        ) and not write_req.valid and line_req is None:
            self.coverage.sample_init(observation="reset_idle_baseline")

        self.cycle += 1

    def assert_settled(self) -> None:
        """Fail if any accepted transaction still has an unobserved obligation."""
        outstanding: list[str] = []
        for port, exp in enumerate(self._pending_read_expect):
            if exp is not None:
                outstanding.append(f"load read port {port} response not observed")
        if self._pending_commit is not None:
            outstanding.append("write commit not settled")
        if self._pending_line_compare is not None:
            outstanding.append("readline response not observed")
        if self._line_next_data is not None:
            outstanding.append("readline data not available for capture")
        if outstanding:
            raise CheckerMismatch("; ".join(outstanding))

    # ------------------------------------------------------------------
    # Conflict expectation helper
    # ------------------------------------------------------------------
    def _slow_inputs(
        self,
        read_reqs: list[Optional[ReadRequest]],
        line_req: Optional[ReadlineRequest],
    ) -> tuple[
        tuple[bool, bool, bool],
        Optional[tuple[bool, bool, bool]],
        tuple[bool, bool, bool],
        str,
        str,
    ]:
        try:
            result = conflict_expectation(read_reqs, line_req, allow_open=True)
        except OpenSemanticsError:
            result = conflict_expectation(read_reqs, line_req, allow_open=True)
        # Determine whether rr loser identity is known: if any conflict port has
        # differing lqIdx flags or tied values, mark loser unknown.
        conflicting = [
            read_reqs[p]
            for p in range(NUM_READ_PORTS)
            if result.rr_conflict_ports[p] and read_reqs[p] is not None
        ]
        loser_known = True
        if conflicting:
            flags = {req.lqidx_flag for req in conflicting}
            values = [req.lqidx_value for req in conflicting]
            if len(flags) > 1 or len(set(values)) != len(values):
                loser_known = False
        loser = result.rr_loser_ports if loser_known else None
        if not loser_known and any(result.rr_conflict_ports):
            self.open_observations.append(
                f"cycle={self.cycle} read-read lqIdx ordering open "
                f"(flags={[r.lqidx_flag for r in conflicting]}, "
                f"values={[r.lqidx_value for r in conflicting]})"
            )
        line_pattern = "readline_inactive"
        if line_req is not None:
            any_overlap = False
            any_same_set = False
            line_set = set_index(line_req.addr)
            for req in read_reqs:
                if req is None:
                    continue
                if req.bank_mask & line_req.rmask:
                    any_overlap = True
                    if set_index(req.addr) == line_set:
                        any_same_set = True
            if any(result.line_conflict_ports):
                line_pattern = "conflict_diff_set"
            elif any_overlap and any_same_set:
                line_pattern = "same_set"
            elif not any_overlap:
                line_pattern = "no_overlap"
            else:
                line_pattern = "same_set"
        return (
            result.rr_conflict_ports,
            loser,
            result.line_conflict_ports,
            result.pattern,
            line_pattern,
        )

    # ------------------------------------------------------------------
    # Coverage sampling helpers (same consumer path / same snapshot)
    # ------------------------------------------------------------------
    def _sample_write_gate_coverage(self, req: WriteRequest) -> None:
        if self.coverage is None:
            return
        if not (req.valid or req.wmask or req.dup_valid):
            return  # idle beat: no write transaction driven
        dup_count = bin(req.dup_valid).count("1")
        if req.wmask:
            probe_banks = [
                bank for bank in range(NUM_BANKS) if (req.wmask >> bank) & 1
            ]
        else:
            # wmask selects no bank: bank 0 is the explicit non-written probe
            # for the wmask=none gate cross cells.
            probe_banks = [0]
        for bank in probe_banks:
            self.coverage.sample_write_gate(
                wmask=req.wmask,
                dup_valid_count=dup_count,
                probe_bank=bank,
                probe_dup_selected=bool((req.dup_valid >> bank) & 1),
                valid=req.valid,
            )

    def _sample_line_coverage(
        self,
        snap: Any,
        line_req: Optional[ReadlineRequest],
        control: ReadlineControl,
        line_ready: bool,
    ) -> None:
        if self.coverage is None:
            return
        if line_req is not None:
            way = line_req.way
            rmask = line_req.rmask
        elif self._line_last_request is not None:
            way = self._line_last_request.way
            rmask = self._line_last_request.rmask
        else:
            return
        if control.can_go and control.can_resp:
            ctrl_class = "capture"
        elif control.can_go and control.stall:
            ctrl_class = "hold_update"
        elif control.can_resp and not control.can_go:
            ctrl_class = "hold_read"
        elif not control.can_go and not control.stall and not control.can_resp:
            ctrl_class = "output_hold"
        else:
            ctrl_class = "capture"
        accepted = line_req is not None and line_ready
        if line_req is not None:
            self.coverage.sample_readline(
                way=way, rmask=rmask, accepted=accepted, ctrl_class=ctrl_class
            )
        elif self._line_current is not None or self._line_hold is not None:
            self.coverage.sample_readline(
                way=way, rmask=rmask, accepted=False, ctrl_class=ctrl_class
            )
