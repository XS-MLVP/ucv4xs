"""LqPAddrModule unit-test environment package.

The root conftest.py owns native DUT creation, registration and teardown and
registers the async env fixture.  LqPAddrEnv binds every exported pin through
the verified Toffee Bundle, registers a single owner per channel, and runs
one Toffee Execution over XCommClockBackend(dut.GetXClock()) so the Execution
is the only clock advancer.  Scenario tests call the public transaction methods
instead of touching physical pins.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from toffee import Bundle, CombStable, Execution, XCommClockBackend

from checker import MaskChecker
from dut.LqPAddrModule import DUTLqPAddrModule
from model import LqPAddrModel
from transactions import (
    AcceptedWriteSnapshot,
    OutputSnapshot,
    ProtocolError,
    QueryKeys,
    WriteCycle,
    QUERY_FIELD_NAMES,
    WRITE_FIELD_NAMES,
)

from .bundle import (
    EXPECTED_PORT_NAMES,
    NUM_SLOTS,
    LqPAddrBundle,
    OwnershipError,
    PortBindingError,
    PortOwnership,
    ROLE_EXECUTION_BACKEND,
    ROLE_MONITOR,
    ROLE_QUERY_DRIVER,
    ROLE_WRITE_DRIVER,
    decode_mask,
)
from .driver import LqPAddrQueryDriver, LqPAddrWriteDriver
from .monitor import make_output_monitor, make_write_monitor


def _load_local_coverage_module():
    """Load ut_project/coverage.py by path (avoid the installed coverage pkg)."""
    path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location("lqpaddrmodule_coverage", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load local coverage module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_COV = _load_local_coverage_module()

__all__ = [
    "EXPECTED_PORT_NAMES",
    "LqPAddrBundle",
    "LqPAddrEnv",
    "NUM_SLOTS",
    "OwnershipError",
    "PortBindingError",
    "PortOwnership",
    "ProtocolError",
    "QueryKeys",
    "WriteCycle",
    "decode_mask",
]


class LqPAddrEnv:
    """Toffee execution environment bound to one real native LqPAddrModule."""

    def __init__(self, dut: DUTLqPAddrModule):
        self.dut = dut
        self.bundle = LqPAddrBundle.bind_dut(dut)
        self.ownership = PortOwnership()
        self.model = LqPAddrModel()
        self.checker = MaskChecker()
        self._current_keys = QueryKeys.uniform(0)
        self._entered = False
        self._execution: Execution | None = None
        self._backend: XCommClockBackend | None = None
        self._pending_edges = 0
        self._pending_comb = 0
        self._staged_cycle: WriteCycle | None = None
        self.accepted_writes = 0

        write_fields = {name: self.bundle[name] for name in WRITE_FIELD_NAMES}
        query_fields = {name: self.bundle[name] for name in QUERY_FIELD_NAMES}
        self.write_bits = Bundle(write_fields, path="lq_paddr.write")
        self.query_bits = Bundle(query_fields, path="lq_paddr.query")
        self._write_idle = WriteCycle.idle().as_field_values()
        self._query_idle = QueryKeys.uniform(0).as_field_values()

        # Apply driven inputs immediately so a staged write/query is visible to
        # the DUT before the trigger evaluation (the generated default rise
        # write mode would defer the pin update until after the sampling edge).
        for name in WRITE_FIELD_NAMES + QUERY_FIELD_NAMES:
            signal = getattr(dut, name)
            signal.SetWriteMode(signal.Imme)

        self.write_driver = LqPAddrWriteDriver(
            dut.clock, self.write_bits, idle=self._write_idle
        )
        self.query_driver = LqPAddrQueryDriver(
            self.query_bits, idle=self._query_idle
        )
        self.output_monitor = make_output_monitor(self.bundle)
        self.write_monitor = make_write_monitor(self.bundle, clock=dut.clock)

        # Formal functional coverage facade (captured from the real
        # comparison path only after checker.check passes) plus the
        # bookkeeping needed to classify observed transaction effects.
        self.coverage = _COV.LqPAddrCoverage(capture=True)
        self._coverage_cycle: dict[str, Any] | None = None
        self._prev_cycle_targets: set[int] = set()
        self._slot_writer: list[int | None] = [None] * NUM_SLOTS
        self._stale_keys: set[int] = set()
        self._reuse_records: list[dict[str, Any]] = []
        self._timing_hold_pending: list[tuple[int, int | None, int]] = []

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def _require_entered(self) -> None:
        if not self._entered or self._execution is None:
            raise RuntimeError("LqPAddrEnv requires its active async-with context")

    async def __aenter__(self) -> "LqPAddrEnv":
        if self._entered:
            raise RuntimeError("LqPAddrEnv is already entered")
        if not getattr(self.dut, "_lq_paddr_clock_initialized", False):
            self.dut.InitClock("clock")
            setattr(self.dut, "_lq_paddr_clock_initialized", True)

        self._backend = XCommClockBackend(self.dut.GetXClock())
        claimed_owners = [
            (ROLE_EXECUTION_BACKEND, self._backend, "xcomm-clock-backend"),
            (ROLE_WRITE_DRIVER, self.write_driver, "lq-paddr-write-driver"),
            (ROLE_QUERY_DRIVER, self.query_driver, "lq-paddr-query-driver"),
            (ROLE_MONITOR, self.output_monitor, "lq-paddr-output-monitor"),
        ]
        try:
            for role, owner, label in claimed_owners:
                self.ownership.claim_role(role, owner, label=label)
            self.ownership.ensure_complete()
            self._execution = Execution(
                self._backend,
                drivers=[self.write_driver, self.query_driver],
                monitors=[self.output_monitor, self.write_monitor],
            )
            await self._execution.__aenter__()
        except BaseException:
            for _, owner, _ in claimed_owners:
                self.ownership.release(owner)
            if self._execution is not None:
                try:
                    await self._execution.__aexit__(None, None, None)
                except BaseException:
                    pass
                self._execution = None
            if self._backend is not None:
                try:
                    self._backend.close()
                except BaseException:
                    pass
                self._backend = None
            raise
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        errors: list[BaseException] = []
        if self._execution is not None:
            try:
                await self._execution.__aexit__(exc_type, exc, traceback)
            except BaseException as error:
                errors.append(error)
            self._execution = None
        if self._backend is not None:
            try:
                self._backend.close()
            except BaseException as error:
                errors.append(error)
            self._backend = None
        for owner in (self.output_monitor, self.write_driver, self.query_driver):
            self.ownership.release(owner)
        self._entered = False
        if errors:
            if exc is not None:
                exc.add_note(f"LqPAddrEnv cleanup error: {errors[0]!r}")
            else:
                raise errors[0]

    # ------------------------------------------------------------------
    # Sampling and checking helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _validate_keys(
        observed: QueryKeys, intended: QueryKeys, *, context: str
    ) -> None:
        if observed != intended:
            raise ProtocolError(
                f"query key mismatch at {context}: intended={intended.as_dict()} "
                f"observed={observed.as_dict()}"
            )

    async def _consume_output_snapshot(self) -> OutputSnapshot:
        transfer = await self.output_monitor.recv()
        self._pending_comb -= 1
        snapshot = transfer.value
        if not isinstance(snapshot, OutputSnapshot):
            raise ProtocolError(
                f"output monitor delivered {type(snapshot).__name__}, expected OutputSnapshot"
            )
        return snapshot

    async def _request_comb_sample(self) -> OutputSnapshot:
        before = self._pending_comb
        self._pending_comb += 1
        try:
            await CombStable()
            return await self._consume_output_snapshot()
        except BaseException:
            # Restore the obligation count if the comb response was never
            # delivered so finish() reports only real outstanding work.
            self._pending_comb = before
            raise

    async def _consume_write_snapshot(
        self, expected_cycle: WriteCycle
    ) -> AcceptedWriteSnapshot:
        transfer = await self.write_monitor.recv()
        self._pending_edges -= 1
        snapshot = transfer.value
        if not isinstance(snapshot, AcceptedWriteSnapshot):
            raise ProtocolError(
                "write monitor delivered "
                f"{type(snapshot).__name__}, expected AcceptedWriteSnapshot"
            )
        if snapshot.cycle != expected_cycle:
            raise ProtocolError(
                "write cycle did not reach the accepting edge as driven: "
                f"expected={expected_cycle} observed={snapshot.cycle}"
            )
        return snapshot

    def _check_snapshot(
        self,
        snapshot: OutputSnapshot,
        *,
        tag: str,
        expected: Any = None,
        written_mask: int | None = None,
    ) -> None:
        if expected is None:
            expected = self.model.expected_masks(snapshot.keys)
        if written_mask is None:
            written_mask = self.model.written_bitmask()
        self.checker.check(
            keys=snapshot.keys,
            expected=expected,
            actual=snapshot.masks,
            written_mask=written_mask,
            tag=tag,
        )
        self._sample_coverage(snapshot, written_mask=written_mask)

    def _sample_coverage(self, snapshot: OutputSnapshot, *, written_mask: int) -> None:
        cov = _COV
        keys = snapshot.keys.as_dict()
        slots = self.model.slots
        slot_keys = {slot: value for slot, value in enumerate(slots) if value is not None}
        expected_masks = self.model.expected_masks(snapshot.keys).as_dict()
        port_names = ("viol0", "viol1", "viol2", "release2")

        # MATCH group: full 16-bit equality classification for every exported
        # query port, sampled only after checker.check confirmed the snapshot.
        for port_name in port_names:
            key = keys[port_name]
            self.coverage.sample_match(
                port=port_name,
                result_class=cov.classify_match_result(key, slot_keys),
                key_boundary=cov.classify_key_boundary(key, slot_keys),
            )

        # PORTS group: one stable combinational window always checks all four
        # exported ports against their own keys.
        key_values = [keys[p] for p in port_names]
        all_distinct = len(set(key_values)) == 4
        query_set = (
            cov.PORTS_SET_ALL_FOUR_DISTINCT
            if all_distinct
            else cov.PORTS_SET_SHARED_OR_PARTIAL
        )
        self.coverage.sample_ports(
            query_set=query_set,
            ports_checked=cov.PORTS_CHECKED_ALL_FOUR,
            isolation_property=cov.PORTS_PROP_SAME_WINDOW,
        )
        self.coverage.sample_ports(
            query_set=query_set,
            ports_checked=cov.PORTS_CHECKED_ALL_FOUR,
            isolation_property=cov.PORTS_PROP_EACH_OWN_KEY,
        )
        if all_distinct:
            expected_values = [expected_masks[p] for p in port_names]
            if len(set(expected_values)) == 4:
                self.coverage.sample_ports(
                    query_set=query_set,
                    ports_checked=cov.PORTS_CHECKED_ALL_FOUR,
                    isolation_property=cov.PORTS_PROP_DISTINCT_MASKS,
                )
                self.coverage.sample_ports(
                    query_set=query_set,
                    ports_checked=cov.PORTS_CHECKED_ALL_FOUR,
                    isolation_property=cov.PORTS_PROP_NO_CROSS_KEY,
                )

        # INIT group: every comparison is restricted to legally written slots.
        written_count = self.model.written_count()
        self.coverage.sample_init(
            stage=cov.INIT_STAGE_COMPARE_WRITTEN_ONLY,
            written_count=written_count,
        )

        # REUSE results: records created at overwrite acceptance, observed on
        # any later compared snapshot that queries the old or new key.
        for record in self._reuse_records:
            addr = record["addr"]
            old_key = record["old_key"]
            new_key = record["new_key"]
            old_queried = any(keys[p] == old_key for p in port_names)
            new_queried = any(keys[p] == new_key for p in port_names)
            if old_queried and old_key != new_key:
                old_miss = all(
                    not (keys[p] == old_key and ((expected_masks[p] >> addr) & 1))
                    for p in port_names
                )
                if old_miss:
                    for result in (
                        cov.REUSE_RESULT_OLD_EXPIRED,
                        cov.REUSE_RESULT_NO_STALE_RESIDUE,
                    ):
                        self.coverage.sample_reuse(
                            pattern=record["pattern"],
                            port_relation=record["port_relation"],
                            result=result,
                            bank=record["bank"],
                        )
            if new_queried:
                new_hit = any(
                    keys[p] == new_key and ((expected_masks[p] >> addr) & 1)
                    for p in port_names
                )
                if new_hit:
                    self.coverage.sample_reuse(
                        pattern=record["pattern"],
                        port_relation=record["port_relation"],
                        result=cov.REUSE_RESULT_NEW_ACTIVE,
                        bank=record["bank"],
                    )

        # Accepted-cycle coverage (write/domain/hold/init stages/reuse records).
        if self._coverage_cycle is not None:
            self._sample_cycle_coverage(
                snapshot=snapshot,
                slot_keys=slot_keys,
                expected_masks=expected_masks,
            )
            self._coverage_cycle = None

        # TIMING next-window hold for a preceding pre/post-edge observation.
        if self._timing_hold_pending:
            for addr, old_key, new_key in self._timing_hold_pending:
                if self.model.slot_value(addr) != new_key:
                    continue
                new_hit = any(
                    keys[p] == new_key and ((expected_masks[p] >> addr) & 1)
                    for p in port_names
                )
                old_miss = old_key is None or all(
                    not (keys[p] == old_key and ((expected_masks[p] >> addr) & 1))
                    for p in port_names
                )
                if new_hit and old_miss:
                    self.coverage.sample_timing(
                        phase=cov.TIMING_PHASE_NEXT_HOLD,
                        observation=cov.TIMING_OBS_NEXT_HOLD_NEW_HIT,
                    )
            self._timing_hold_pending = []

    def _sample_cycle_coverage(
        self,
        *,
        snapshot: OutputSnapshot,
        slot_keys: dict[int, int],
        expected_masks: dict[str, int],
    ) -> None:
        cov = _COV
        info = self._coverage_cycle
        assert info is not None
        enabled = info["enabled"]
        enabled_ports = [port for port, _, _ in enabled]
        prev_values = info["prev_values"]
        disabled_poison = info["disabled_poison"]
        keys = snapshot.keys.as_dict()
        port_names = ("viol0", "viol1", "viol2", "release2")

        def queried_hit(value: int, addr: int) -> bool:
            return any(
                keys[p] == value and ((expected_masks[p] >> addr) & 1)
                for p in port_names
            )

        def queried_miss(value: int, addr: int) -> bool:
            return any(
                keys[p] == value and not ((expected_masks[p] >> addr) & 1)
                for p in port_names
            )

        # --- WRITE group: accepted address/port observations ---
        if not enabled_ports:
            # No write was accepted on this edge: record only the port-enable
            # shape, never credit addr_class/slot_written for a phantom slot 0.
            self.coverage.sample_write(
                enabled_ports=[], address=None, effect=None, slot=None
            )
            if disabled_poison:
                self.coverage.sample_write(
                    enabled_ports=[],
                    address=None,
                    effect=cov.WRITE_EFFECT_DISABLED_NO_EFFECT,
                    slot=None,
                )
        else:
            target_addrs = {addr for _, addr, _ in enabled}
            for port, addr, data in enabled:
                self.coverage.sample_write(
                    enabled_ports=enabled_ports,
                    address=addr,
                    effect=None,
                    slot=addr,
                )
                if queried_hit(data, addr):
                    self.coverage.sample_write(
                        enabled_ports=enabled_ports,
                        address=addr,
                        effect=cov.WRITE_EFFECT_TARGET_NEW_HIT,
                        slot=addr,
                    )
                old_value = prev_values[addr]
                if (
                    old_value is not None
                    and old_value != data
                    and queried_miss(old_value, addr)
                ):
                    self.coverage.sample_write(
                        enabled_ports=enabled_ports,
                        address=addr,
                        effect=cov.WRITE_EFFECT_OLD_KEY_EXPIRED,
                        slot=addr,
                    )
            neighbor_hold = any(
                slot not in target_addrs
                and any(
                    keys[p] == value and ((expected_masks[p] >> slot) & 1)
                    for p in port_names
                )
                for slot, value in slot_keys.items()
            )
            if neighbor_hold:
                self.coverage.sample_write(
                    enabled_ports=enabled_ports,
                    address=enabled[0][1],
                    effect=cov.WRITE_EFFECT_NEIGHBOR_HOLD,
                    slot=enabled[0][1],
                )
            if disabled_poison:
                # Only credit disabled-port no-effect when a disabled port
                # actually carried a non-idle poison payload on this edge.
                self.coverage.sample_write(
                    enabled_ports=enabled_ports,
                    address=enabled[0][1],
                    effect=cov.WRITE_EFFECT_DISABLED_NO_EFFECT,
                    slot=enabled[0][1],
                )

        # --- DOMAIN group: legal address classes and concurrent port counts ---
        if enabled_ports:
            for _port, addr, _data in enabled:
                self.coverage.sample_domain(
                    address=addr, enabled_ports=enabled_ports
                )

        # --- HOLD group: idle / poisoned-disabled cycles ---
        has_enabled = bool(enabled_ports)
        poison = bool(disabled_poison)
        hold_mode: int | None
        if not has_enabled and not poison:
            hold_mode = cov.HOLD_MODE_IDLE_DISABLED
        elif not has_enabled and poison:
            hold_mode = cov.HOLD_MODE_POISON_DISABLED
        elif has_enabled and poison:
            hold_mode = cov.HOLD_MODE_POISON_WITH_ENABLED
        else:
            hold_mode = None
        if hold_mode is not None:
            query_classes = set()
            for key in keys.values():
                hits = [s for s, v in slot_keys.items() if v == key]
                if not hits:
                    query_classes.add(cov.HOLD_QUERY_MISS)
                elif len(hits) > 1:
                    query_classes.add(cov.HOLD_QUERY_MULTI_HIT)
                else:
                    query_classes.add(cov.HOLD_QUERY_HIT)
            effects = set()
            if not has_enabled:
                effects.add(cov.HOLD_EFFECT_HELD_UNCHANGED)
            if poison:
                effects.add(cov.HOLD_EFFECT_DISABLED_IGNORED)
            if has_enabled:
                effects.add(cov.HOLD_EFFECT_ENABLED_UPDATED)
            for query_class in query_classes:
                for effect in effects:
                    self.coverage.sample_hold(
                        mode=hold_mode,
                        query_class=query_class,
                        observed_effect=effect,
                    )

        # --- INIT stage bookkeeping ---
        written_count = self.model.written_count()
        if not has_enabled and written_count == 0:
            self.coverage.sample_init(
                stage=cov.INIT_STAGE_EMPTY_IDLE, written_count=0
            )
        if enabled_ports and written_count == 96:
            self.coverage.sample_init(
                stage=cov.INIT_STAGE_FULL_POOL_WRITE, written_count=96
            )

        # --- REUSE records for overwritten slots ---
        overwritten = [
            (port, addr, data, prev_values[addr], info["prev_writers"][addr])
            for port, addr, data in enabled
            if prev_values[addr] is not None and prev_values[addr] != data
        ]
        if overwritten:
            banks = {addr // 12 for _, addr, _, _, _ in overwritten}
            prev_targets = info["prev_targets"]
            if len(overwritten) == 1 and overwritten[0][1] in prev_targets:
                pattern = cov.REUSE_PATTERN_SAME_SLOT_CONSECUTIVE
            elif len(overwritten) > 1 and len(banks) == 1:
                pattern = cov.REUSE_PATTERN_SAME_BANK_REWRITE
            else:
                pattern = cov.REUSE_PATTERN_CROSS_BANK_INTERLEAVED
            for port, addr, data, old_value, prev_port in overwritten:
                port_relation = (
                    cov.REUSE_PORT_SAME
                    if prev_port == port
                    else cov.REUSE_PORT_DIFFERENT
                )
                self._reuse_records.append({
                    "old_key": old_value,
                    "new_key": data,
                    "addr": addr,
                    "pattern": pattern,
                    "port_relation": port_relation,
                    "bank": addr // 12,
                })

    def _sample_timing_pre(self, snapshot: OutputSnapshot, cycle: WriteCycle) -> None:
        cov = _COV
        keys = snapshot.keys.as_dict()
        expected_masks = self.model.expected_masks(snapshot.keys).as_dict()
        port_names = ("viol0", "viol1", "viol2", "release2")
        pre_slots = self.model.slots
        for _port, addr, data in cycle.enabled_ports():
            old_value = pre_slots[addr]
            if old_value is not None and any(
                keys[p] == old_value and ((expected_masks[p] >> addr) & 1)
                for p in port_names
            ):
                self.coverage.sample_timing(
                    phase=cov.TIMING_PHASE_PRE_EDGE,
                    observation=cov.TIMING_OBS_PRE_OLD_HIT,
                )
            if any(
                keys[p] == data and not ((expected_masks[p] >> addr) & 1)
                for p in port_names
            ):
                self.coverage.sample_timing(
                    phase=cov.TIMING_PHASE_PRE_EDGE,
                    observation=cov.TIMING_OBS_PRE_NEW_MISS,
                )

    def _sample_timing_post(
        self,
        snapshot: OutputSnapshot,
        cycle: WriteCycle,
        pre_slots: tuple[int | None, ...],
    ) -> None:
        cov = _COV
        keys = snapshot.keys.as_dict()
        expected_masks = self.model.expected_masks(snapshot.keys).as_dict()
        port_names = ("viol0", "viol1", "viol2", "release2")
        pending: list[tuple[int, int | None, int]] = []
        for _port, addr, data in cycle.enabled_ports():
            old_value = pre_slots[addr]
            if old_value is not None and any(
                keys[p] == old_value and not ((expected_masks[p] >> addr) & 1)
                for p in port_names
            ):
                self.coverage.sample_timing(
                    phase=cov.TIMING_PHASE_POST_EDGE,
                    observation=cov.TIMING_OBS_POST_OLD_MISS,
                )
            if any(
                keys[p] == data and ((expected_masks[p] >> addr) & 1)
                for p in port_names
            ):
                self.coverage.sample_timing(
                    phase=cov.TIMING_PHASE_POST_EDGE,
                    observation=cov.TIMING_OBS_POST_NEW_HIT,
                )
            if old_value is not None and old_value != data:
                pending.append((addr, old_value, data))
        self._timing_hold_pending = pending

    # ------------------------------------------------------------------
    # Public transaction API
    #
    # The API keeps four distinct phases:
    #   1. request issue: drive_query_keys / stage_write  (no clock edge)
    #   2. acceptance:    accept_write                    (one rising edge)
    #   3. response:      sample / set_query_keys         (comb-stable snapshot)
    #   4. completion:    finish                          (obligations only)
    # Tests call these methods instead of touching physical pins or stepping
    # the Execution themselves.
    # ------------------------------------------------------------------
    def pending_obligations(self) -> dict[str, Any]:
        """Report unresolved issue/accept/response obligations read-only."""
        self._require_entered()
        return {
            "staged_write": self._staged_cycle is not None,
            "pending_edges": self._pending_edges,
            "pending_comb": self._pending_comb,
        }

    def drive_query_keys(self, keys: QueryKeys) -> None:
        """Issue the four query keys without requesting a sampled response."""
        self._require_entered()
        if not isinstance(keys, QueryKeys):
            raise TypeError(f"expected QueryKeys, got {type(keys).__name__}")
        self.query_driver.drive(keys)
        self._current_keys = keys

    async def set_query_keys(self, keys: QueryKeys) -> OutputSnapshot:
        """Issue query keys, request one comb response and compare it."""
        self.drive_query_keys(keys)
        snapshot = await self._request_comb_sample()
        self._validate_keys(snapshot.keys, keys, context="set_query_keys")
        self._check_snapshot(snapshot, tag="set_query_keys")
        return snapshot

    async def sample(self, *, check: bool = True) -> OutputSnapshot:
        """Request one combinational-stable response with the current keys."""
        self._require_entered()
        snapshot = await self._request_comb_sample()
        self._validate_keys(snapshot.keys, self._current_keys, context="sample")
        if check:
            self._check_snapshot(snapshot, tag="sample")
        return snapshot

    def stage_write(self, cycle: WriteCycle) -> None:
        """Issue one write request onto the write channel without an edge."""
        self._require_entered()
        if not isinstance(cycle, WriteCycle):
            raise TypeError(f"expected WriteCycle, got {type(cycle).__name__}")
        if self._staged_cycle is not None or self.write_driver.is_staged():
            raise ProtocolError(
                "a write cycle is already staged; accept or quiesce it first"
            )
        self.write_driver.stage(cycle)
        self._staged_cycle = cycle

    async def accept_write(self) -> AcceptedWriteSnapshot:
        """Accept the staged write cycle at exactly one rising clock edge."""
        self._require_entered()
        staged = self._staged_cycle
        if staged is None or not self.write_driver.is_staged():
            self._staged_cycle = None
            raise ProtocolError("no staged write cycle is waiting for acceptance")
        before = self._pending_edges
        self._pending_edges += 1
        try:
            await self.write_driver.accept()
            self._staged_cycle = None
            accepted = await self._consume_write_snapshot(staged)
        except BaseException:
            self._pending_edges = before
            self._staged_cycle = None
            raise
        self._validate_keys(accepted.keys, self._current_keys, context="accepting edge")
        cycle = accepted.cycle
        enabled = cycle.enabled_ports()
        prev_values = {
            addr: self.model.slot_value(addr) for _port, addr, _data in enabled
        }
        prev_writers = {
            addr: self._slot_writer[addr] for _port, addr, _data in enabled
        }
        disabled_poison = [
            (port, command.waddr, command.wdata)
            for port, command in enumerate(cycle.ports)
            if not command.wen and (command.waddr != 0 or command.wdata != 0)
        ]
        self.model.apply_write_cycle(cycle)
        for port, addr, data in enabled:
            old_value = prev_values[addr]
            if old_value is not None and old_value != data:
                self._stale_keys.add(old_value)
            self._slot_writer[addr] = port
        self._coverage_cycle = {
            "cycle": cycle,
            "enabled": enabled,
            "prev_values": prev_values,
            "prev_writers": prev_writers,
            "prev_targets": set(self._prev_cycle_targets),
            "disabled_poison": disabled_poison,
        }
        self._prev_cycle_targets = {addr for _port, addr, _data in enabled}
        self.accepted_writes += 1
        return accepted

    def quiesce_write(self) -> None:
        """Drop an unaccepted staged write request without advancing time."""
        self._require_entered()
        self.write_driver.quiesce()
        self._staged_cycle = None

    async def write_cycle(self, cycle: WriteCycle) -> OutputSnapshot:
        """Issue and accept one legal write, then sample and compare response."""
        self.stage_write(cycle)
        try:
            await self.accept_write()
        except BaseException:
            if self.write_driver.is_staged():
                self.write_driver.quiesce()
            self._staged_cycle = None
            raise
        snapshot = await self._request_comb_sample()
        self._validate_keys(
            snapshot.keys, self._current_keys, context="post-write comb sample"
        )
        self._check_snapshot(snapshot, tag="write_cycle")
        return snapshot

    async def idle_cycle(self) -> OutputSnapshot:
        """Apply one clock cycle with all write ports disabled."""
        return await self.write_cycle(WriteCycle.idle())

    async def write_cycle_with_edge_samples(
        self, cycle: WriteCycle
    ) -> tuple[OutputSnapshot, OutputSnapshot]:
        """Issue a write, check pre-edge response, accept, check post-edge."""
        self._require_entered()
        if not isinstance(cycle, WriteCycle):
            raise TypeError(f"expected WriteCycle, got {type(cycle).__name__}")
        if self._staged_cycle is not None or self.write_driver.is_staged():
            raise ProtocolError("a write cycle is already staged")
        pre_expected = self.model.expected_masks(self._current_keys)
        pre_written_mask = self.model.written_bitmask()
        pre_slots = self.model.slots
        self.stage_write(cycle)
        try:
            pre = await self._request_comb_sample()
            self._validate_keys(
                pre.keys, self._current_keys, context="pre-edge comb sample"
            )
            self._check_snapshot(
                pre,
                tag="pre-edge",
                expected=pre_expected,
                written_mask=pre_written_mask,
            )
            self._sample_timing_pre(pre, cycle)
            await self.accept_write()
        except BaseException:
            self.quiesce_write()
            raise
        post = await self._request_comb_sample()
        self._validate_keys(
            post.keys, self._current_keys, context="post-edge comb sample"
        )
        self._check_snapshot(post, tag="post-edge")
        self._sample_timing_post(post, cycle, pre_slots)
        return pre, post

    async def finish(
        self, *, timeout_cycles: int = 1, observe_cycles: int = 0
    ) -> dict[str, Any]:
        """Verify no unresolved obligations; never inject new traffic or reset."""
        self._require_entered()
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        if self._staged_cycle is not None or self.write_driver.is_staged():
            raise ProtocolError(
                "a write cycle is staged but was never accepted at a rising edge"
            )
        if self._pending_edges or self._pending_comb:
            raise ProtocolError(
                "unresolved monitor obligations: "
                f"pending_edges={self._pending_edges}, pending_comb={self._pending_comb}"
            )
        self.ownership.ensure_complete()
        status = self.checker.scoreboard.status
        return {
            "accepted_writes": self.accepted_writes,
            "mask_checks": self.checker.checks,
            "checker_checked": status.checked,
            "checker_passed": status.passed,
            "checker_failed": status.failed,
        }
