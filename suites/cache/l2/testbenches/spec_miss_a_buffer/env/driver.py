"""The single transaction-level writer for all non-clock inputs."""

from contextlib import ExitStack

from toffee import CombStable, SignalDriver

from .bundle import DRIVEN_PINS, PAYLOAD_FIELDS, idle_values


class CycleDriver(SignalDriver):
    """Present a whole interface cycle, then request its settled sample."""

    def __init__(self, bundle):
        super().__init__(bundle.driver_signals(), name="spec_miss_a_buffer.inputs")
        self._bundle = bundle
        self._claim_stack = ExitStack()

    async def __aenter__(self):
        await super().__aenter__()
        try:
            self._claim_stack.enter_context(self._bundle.claim(self, DRIVEN_PINS))
        except BaseException:
            self.close()
            raise
        return self

    def close(self):
        try:
            self._claim_stack.close()
        finally:
            super().close()

    async def send(self, drive):
        values = idle_values(reset=drive.reset)
        values["deq.ready"] = drive.ready
        if drive.offer is not None:
            entry = drive.offer.enq
            values.update({
                "enq.valid": True,
                "enq.speculative": entry.speculative,
                "enq.committed": entry.committed,
                "enq.owner": entry.reservation.owner,
                "enq.id": entry.reservation.reservation_id,
            })
            for field, _, _ in PAYLOAD_FIELDS:
                values[f"enq.{field}"] = getattr(entry.payload, field)
        for owner, slot in enumerate(drive.resolve):
            values[f"resolve.{owner}.valid"] = slot.valid
            values[f"resolve.{owner}.id"] = slot.reservation_id
            values[f"resolve.{owner}.commit"] = slot.commit
        self._bundle.write(self, values)
        return await CombStable()
