"""Transaction-level agent for the PipelineConnectPipe environment."""

from toffee import ClockCycles, CombStable

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.checker import CheckError, PipelineChecker
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.env.driver import PipelineDriver
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.env.monitor import PipelineMonitor
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import (
    InTransaction,
    OfferReceipt,
    OutTransaction,
    TransactionError,
    mixed,
)


class PipelineAgent:
    """Expose acceptance, presentation, hold, consumption and recovery APIs."""

    def __init__(self, bundle, execution):
        self.bundle = bundle
        self.execution = execution
        self.checker = PipelineChecker()
        self.driver = PipelineDriver(bundle)
        self.monitor = PipelineMonitor(bundle, self.checker)
        self.clock = bundle.dut.clock
        self._next_uid = 0

    def new_transaction(self, payload_class="mixed"):
        if payload_class == "zero":
            from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import all_zero

            transaction = all_zero(self._next_uid)
        elif payload_class == "ones":
            from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import all_ones

            transaction = all_ones(self._next_uid)
        elif payload_class == "mixed":
            transaction = mixed(self._next_uid)
        else:
            raise TransactionError(
                "unknown payload_class %r; expected 'mixed', 'zero' or 'ones'"
                % (payload_class,)
            )
        self._next_uid += 1
        return transaction

    async def initialize(self):
        self.driver.initialize()
        await CombStable()

    async def tick(self, cycles=1):
        await ClockCycles(self.clock, cycles)

    async def reset(self, cycles=2):
        self.driver.drive(None, out_ready=0, right_out_fire=0, is_flush=0)
        self.driver.set_reset(1)
        await self.tick(1)
        asserted = self.monitor.observe(offered=None)
        if asserted.out_valid:
            raise CheckError(
                "reset assertion did not clear io_out_valid: io_out_valid=1"
            )
        if cycles > 1:
            await self.tick(cycles - 1)
        self.driver.set_reset(0)
        await CombStable()
        self.driver.drive(None, out_ready=0)
        await self.tick(1)
        snapshot = self.monitor.observe(offered=None)
        if snapshot.out_valid:
            raise CheckError(
                "reset release did not start from an empty pipeline: io_out_valid=1"
            )
        return snapshot

    async def offer_receipt(
        self, transaction, *, out_ready=1, right_out_fire=0, is_flush=0, keep=False
    ):
        """Issue one request and report the actual input-handshake fire.

        ``accepted`` is the sampled accept event only: it does not mean the
        request has been presented on ``io_out_valid`` and it does not mean the
        transaction is finished.  Use ``receive``/``consume``/``finish`` for
        those later phases.
        """
        if not isinstance(transaction, InTransaction):
            raise TransactionError(
                "offer expects an InTransaction, got %r" % (transaction,)
            )
        if self.checker.was_accepted(transaction.uid):
            raise TransactionError(
                "uid=%d was already accepted; request a new transaction identity"
                % transaction.uid
            )
        self.driver.drive(
            transaction,
            out_ready=out_ready,
            right_out_fire=right_out_fire,
            is_flush=is_flush,
        )
        await self.tick(1)
        snapshot = self.monitor.observe(offered=transaction)
        accepted = bool(
            snapshot.in_valid
            and snapshot.in_ready
            and not snapshot.is_flush
            and not snapshot.reset
        )
        if accepted and not keep:
            self.driver.stop_offer()
        return OfferReceipt(
            transaction=transaction, accepted=accepted, snapshot=snapshot
        )

    async def offer(self, transaction, **kwargs):
        """Backward-compatible form returning only the accept (fire) boolean."""
        receipt = await self.offer_receipt(transaction, **kwargs)
        return receipt.accepted

    async def step(
        self,
        *,
        out_ready=None,
        right_out_fire=None,
        is_flush=None,
        keep_offer=True,
    ):
        transaction = self.driver.offered
        self.driver.drive(
            transaction,
            out_ready=out_ready,
            right_out_fire=right_out_fire,
            is_flush=is_flush,
        )
        await self.tick(1)
        snapshot = self.monitor.observe(offered=transaction)
        if (
            keep_offer
            and transaction is not None
            and snapshot.in_valid
            and snapshot.out_ready
            and not snapshot.is_flush
            and not snapshot.reset
        ):
            self.driver.stop_offer()
        return snapshot

    async def idle(self, cycles=1, *, out_ready=None, right_out_fire=None, is_flush=None):
        snapshots = []
        for _ in range(cycles):
            snapshots.append(
                await self.step(
                    out_ready=out_ready,
                    right_out_fire=right_out_fire,
                    is_flush=is_flush,
                )
            )
        return snapshots

    async def receive(self, *, timeout_cycles=6, out_ready=1):
        for _ in range(timeout_cycles):
            snapshot = await self.step(out_ready=out_ready, right_out_fire=0)
            if snapshot.out_valid:
                return OutTransaction(
                    valid=snapshot.out_valid,
                    fields=snapshot.out_fields,
                    x_mask=snapshot.out_xmask,
                )
        raise CheckError(
            "expected a presented transaction within %d cycles" % timeout_cycles
        )

    async def consume(self, *, timeout_cycles=6):
        if self.monitor.last_snapshot is None or not self.monitor.last_snapshot.out_valid:
            await self.receive(timeout_cycles=timeout_cycles)
        snapshot = await self.step(out_ready=1, right_out_fire=1)
        if not snapshot.out_valid:
            raise CheckError("right_out_fire sampled while io_out_valid=0")
        self.driver.drive(self.driver.offered, out_ready=1, right_out_fire=0)
        drained = await self.step(out_ready=1, right_out_fire=0)
        if drained.out_valid:
            raise CheckError("io_out_valid did not drain after consumption")
        return snapshot

    async def flush(self, *, out_ready=0):
        snapshot = await self.step(out_ready=out_ready, is_flush=1)
        cleared = await self.step(out_ready=out_ready, is_flush=0)
        if cleared.out_valid:
            raise CheckError("io_out_valid did not clear after io_isFlush")
        return snapshot

    async def peek(self, *, out_ready=None, right_out_fire=None, is_flush=None):
        """Settle combinational inputs and sample the current pins without a clock edge.

        Used to observe the stable state just before a posedge and to prove that
        driving an input does not combinationally change the registered output.
        The observation is not fed to the checker (no edge has occurred).
        """
        self.driver.drive(
            self.driver.offered,
            out_ready=out_ready,
            right_out_fire=right_out_fire,
            is_flush=is_flush,
        )
        await CombStable()
        return self.monitor.snapshot(offered=self.driver.offered)

    async def assert_reset_async(self):
        """Assert reset between clock edges and sample the asynchronous clear.

        No clock cycle is advanced: ``CombStable`` only forces the asynchronous
        reset sensitivity path to settle.  The reset sample cancels any accepted
        but unfinished identities in the checker.
        """
        self.driver.drive(None)
        self.driver.set_reset(1)
        await CombStable()
        self.execution.backend.refresh_comb()
        return self.monitor.observe_reset(offered=None)

    async def release_reset_async(self, *, out_ready=0):
        """Release reset without a clock edge; the pipeline stays empty."""
        self.driver.set_reset(0)
        await CombStable()
        return self.monitor.snapshot(offered=None)

    def finish(self):
        return self.checker.finish()

    def status(self):
        return self.checker.status()


__all__ = ["PipelineAgent"]
