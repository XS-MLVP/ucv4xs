"""Public cycle-level agent with explicit service and bounded obligations."""

from collections.abc import Mapping
from dataclasses import dataclass

from toffee import Agent, CombStable

from suites.cache.l2.testbenches.stash_prefetcher.checker import ContractViolation
from suites.cache.l2.testbenches.stash_prefetcher.coverage import Edge, Stable
from suites.cache.l2.testbenches.stash_prefetcher.transactions import Accepted, Cycle, Hint, ResponseProbe, SampledHint, uint, unique_uids


def _validate_budget(name, cycles):
    if type(cycles) is not int or cycles < 0:
        raise ValueError(f"{name} must be a nonnegative integer")


@dataclass(frozen=True, slots=True)
class CycleResult:
    before: Edge
    after: Stable
    accepted: Accepted | None
    completed: Accepted | None
    sampled: SampledHint | None = None


class StashPrefetchAgent(Agent):
    def __init__(self, driver, monitor, checker):
        super().__init__("stash_prefetcher", driver=driver, monitors={"leaf": monitor})
        self._monitor = monitor
        self._checker = checker
        self._cycle = 0
        self._reset = False
        self._reset_hint = None
        self._tx_ready = False

    @property
    def coverage(self):
        """Coverage consumers for already checked transaction observations."""
        return self._checker.coverage

    async def _snapshot(self, cycle):
        self._monitor.arm_checkpoint(cycle)
        await CombStable()
        transfer = await self.recv("leaf")
        snapshot = transfer.value
        self._checker.equal("monitor snapshot cycle", cycle, snapshot.cycle)
        return snapshot

    @staticmethod
    def _stable(snapshot):
        return Stable(snapshot.cycle, snapshot.reset, snapshot.tx, snapshot.rsp_id, snapshot.rsp_ready)

    async def assert_reset(self, *, cancel_uids=()):
        """Assert local reset between rising edges and verify propagation."""
        if self._reset:
            raise ContractViolation("reset is already asserted")
        if isinstance(cancel_uids, (str, bytes, Mapping)):
            raise TypeError("reset cancellations must be an iterable of UIDs")
        cancel_uids = tuple(cancel_uids)
        unique_uids("reset cancellation UID", cancel_uids)
        self._checker.equal("reset cancellation plan", frozenset(cancel_uids),
                            self._checker.ledger.outstanding)
        self.driver.drive(Cycle(tx_ready=False), reset=True)
        asserted = await self._snapshot(self._cycle)
        self._checker.verify_reset(cancel_uids, asserted)
        self._reset = True
        self._tx_ready = False
        return self._stable(asserted)

    async def release_reset(self, *, held_hint=None):
        """Release off-edge, optionally retaining the hint of the last reset edge."""
        if not self._reset:
            raise ContractViolation("reset is not asserted")
        if held_hint is not None and held_hint is not self._reset_hint:
            raise ContractViolation("held hint must be the vector checked on the last reset edge")
        stimulus = Cycle(hint=held_hint, tx_ready=False)
        self.driver.drive(stimulus, reset=False)
        released = await self._snapshot(self._cycle)
        self._checker.equal("reset release", False, released.reset)
        self._checker.equal("hint at reset release", (
            0 if held_hint is None else held_hint.addr,
            held_hint is not None and held_hint.valid,
            held_hint is not None and held_hint.enabled,
        ), (released.hint_addr, released.hint_valid, released.hint_enable))
        self._reset = False
        self._reset_hint = None
        return self._stable(released)

    async def reset(self, *, cancel_uids=(), deasserted_start=False):
        if deasserted_start:
            if self._cycle or self._reset:
                raise ContractViolation("deasserted startup requires a fresh agent")
            self.driver.drive(Cycle(tx_ready=False), reset=False)
            initial = await self._snapshot(self._cycle)
            self._checker.equal("deasserted startup input", False, initial.reset)
        await self.assert_reset(cancel_uids=cancel_uids)
        await self.cycle(Cycle(tx_ready=False))
        return await self.release_reset()

    async def cycle(self, stimulus=Cycle()):
        """Drive one predeclared vector and check precisely one rising edge."""
        if not isinstance(stimulus, Cycle):
            raise TypeError("stimulus must be Cycle")
        if self._reset and (stimulus.accept_uid is not None or stimulus.candidate_drops):
            raise ContractViolation("request acceptance and candidate drops require a non-reset edge")
        self._checker.validate_stimulus(stimulus)
        self.driver.drive(stimulus, reset=self._reset)
        before = await self._snapshot(self._cycle + 1)
        self._checker.equal("driven reset", self._reset, before.reset)
        await self.driver.send(stimulus)
        self._cycle += 1
        stable = self._stable(await self._snapshot(self._cycle))
        accepted, completed = self._checker.consume(before, stable, stimulus)
        self._tx_ready = stimulus.tx_ready
        if self._reset:
            self._reset_hint = stimulus.hint
        sampled = None
        if before.hint:
            sampled = SampledHint(
                stimulus.hint.uid, self._checker.ledger.epoch, before.cycle, before.hint_addr,
            )
        return CycleResult(before, stable, accepted, completed, sampled)

    async def offer(self, hint, *, tx_ready=True):
        """Submit an aligned leaf hint plan for one checked input edge."""
        if not isinstance(hint, Hint):
            raise TypeError("hint must be Hint")
        hint.validate_representative()
        if self._reset:
            raise ContractViolation("cannot offer a representative hint in reset")
        return await self.cycle(Cycle(hint=hint, tx_ready=tx_ready))

    async def respond(self, receipt, *, tx_ready=True):
        """Present the checked TxReq receipt once and return the checked edge."""
        if not isinstance(receipt, Accepted):
            raise TypeError("response requires an Accepted receipt")
        return await self.cycle(Cycle(response=receipt, tx_ready=tx_ready))

    async def wait_for_accept(self, uid, *, timeout_cycles):
        """Return the named UID's TxReq receipt, allowing bounded new TX edges."""
        uint("UID", uid, 64)
        _validate_budget("accept timeout", timeout_cycles)
        ledger = self._checker.ledger
        if uid not in ledger.pending and uid not in ledger.accepted:
            raise ContractViolation(f"UID {uid} was not offered or is no longer pending")
        for _ in range(timeout_cycles):
            if uid in ledger.accepted:
                return ledger.accepted[uid]
            await self.cycle()
        if uid in ledger.accepted:
            return ledger.accepted[uid]
        raise ContractViolation(f"UID {uid} did not reach request acceptance within {timeout_cycles} cycles")

    async def finish(self, *, timeout_cycles, observe_cycles=0):
        """Require explicit settlement, then check quiet with no new work."""
        _validate_budget("finish timeout", timeout_cycles)
        _validate_budget("finish observation window", observe_cycles)
        if observe_cycles > min(timeout_cycles, 1 << 12):
            raise ValueError("finish observation window is outside its budget")
        if self._reset:
            raise ContractViolation("cannot finish in reset")
        # All response permissions are caller-issued. Waiting cannot settle
        # missing work. Never manufacture a response or reset to empty debt.
        self._checker.assert_settled()
        for txn_id in range(observe_cycles):
            await self.cycle(Cycle(
                tx_ready=self._tx_ready, response=ResponseProbe(txn_id), forbid_tx=True,
            ))
        self._checker.assert_settled()
