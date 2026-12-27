"""Public transaction interface, with one Toffee execution and one observer."""

from toffee import CombStable

from suites.cache.l2.testbenches.grant_buffer.coverage import DBeat, GrantBufferCoverage, Identity, Ingress, Slot, WorkEdge
from suites.cache.l2.testbenches.grant_buffer.transactions import CycleIntent, GrantAck



def _identity(delivery):
    return Identity(delivery.epoch, delivery.task.uid, delivery.allocation)


def _slots(slots):
    return tuple(Slot(slot.valid, slot.set_index, slot.tag) for slot in slots)


class GrantBufferAgent:
    """One intent and one immutable observation per non-reset rising edge."""

    def __init__(self, driver, monitor, checker, settled_slots, *, capture):
        self._driver = driver
        self._monitor = monitor
        self._checker = checker
        self._settled_slots = settled_slots
        self._coverage = GrantBufferCoverage(capture=capture)
        self._cycle = 0
        self._finished = False

    async def cycle(self, intent=CycleIntent()):
        """Emit one cycle of transaction intent and return its checked edge snapshot."""
        if self._finished:
            raise RuntimeError("GrantBuffer agent is finished")
        self._checker.validate_ack_intent(intent.ack)
        occupancies = self._checker.model.occupancies
        self._checker.model.plan(intent.task)
        self._driver.drive(intent)
        await CombStable()
        sampled = self._monitor.capture(self._cycle)
        if sampled.reset:
            raise AssertionError("work edge entered while reset is asserted")
        self._checker.check_inputs(intent, sampled)
        after = (await self._settled_slots.recv()).value
        observation, delivery, arrival = self._checker.check_edge(intent, sampled.observation, after)
        self._sample_coverage(sampled, observation, after, delivery, arrival, intent, occupancies)
        self._cycle += 1
        return observation

    def _sample_coverage(self, sampled, observation, after, delivery, arrival, intent, occupancies):
        actual = observation.d
        beat = None
        if actual is not None:
            beat = DBeat(
                _identity(delivery[0]), actual.opcode, actual.param, actual.source, actual.sink,
                actual.denied, actual.keyword, actual.data, actual.corrupt,
            )
        ingress = None
        if arrival is not None:
            pins = dict(sampled.task_values)
            ingress = Ingress(
                _identity(arrival), arrival.task.makes_d, arrival.task.tracks_e,
                arrival.task.from_local_prefetch, bool(pins["task_mergeA"]), pins["task_data"],
            )
        route = None
        if observation.e_fire:
            token = intent.ack.token
            route = Identity(token.epoch, token.uid, token.allocation)
        before = _slots(observation.slots)
        self._coverage.observe_edge(WorkEdge(
            observation.cycle, actual is not None, observation.d_ready, beat,
            observation.e_valid, observation.e_sink, observation.h_valid, observation.h_ready,
            before, _slots(after), bool(dict(sampled.task_values)["task_valid"]), ingress, route,
            bool(intent.ack and intent.ack.permit_early_candidate),
        ))
        block_a, block_b, block_c, block_mshr = observation.feedback
        self._coverage.observe_query(
            set_index=sampled.query[0], tag=sampled.query[1], block_b=block_b, slots=before,
        )
        self._coverage.observe_resources(
            pipes=sampled.pipes, occupancies=occupancies, block_a=block_a,
            block_c=block_c, block_mshr=block_mshr,
        )

    def grant_ack(self, uid, *, permit_early_candidate=False):
        """Route E from the exact recorded first D.fire, never from a predicted sink."""
        return GrantAck(self._checker.first_delivery(uid), permit_early_candidate)

    async def reset(self, *, query=None):
        """Observe isolated controls on both sides of asynchronous assertion."""
        if self._finished:
            raise RuntimeError("GrantBuffer agent is finished")
        idle = CycleIntent() if query is None else CycleIntent(query=query)
        self._driver.drive(idle)
        await CombStable()
        before = self._monitor.capture(self._cycle)
        self._checker.check_inputs(idle, before)
        if before.reset or before.observation.e_valid:
            raise AssertionError("expected isolated inputs before assertion")

        self._driver.reset(True)
        # No rising-edge wait between assertion and the first comparison.
        await CombStable()
        sample = self._monitor.capture(self._cycle)
        observed = sample.observation
        self._check_isolation(sample, idle)
        self._checker.check_reset(observed)
        isolated = not (dict(sample.task_values)["task_valid"] or observed.e_valid
                        or any(valid for valid, _ in sample.pipes))
        self._coverage.observe_reset(
            reset=sample.reset, isolated=isolated, d_valid=observed.d is not None,
            h_valid=observed.h_valid, slots=_slots(observed.slots), feedback=observed.feedback,
        )
        for _ in range(2):
            await self._settled_slots.recv()
            await CombStable()
            held = self._monitor.capture(self._cycle)
            self._check_isolation(held, idle)
            self._checker.check_empty(held.observation)
        self._driver.reset(False)
        released = await self.cycle(idle)
        self._checker.check_empty(released)
        return before.observation, observed

    @staticmethod
    def _check_isolation(sample, idle):
        if (not sample.reset or dict(sample.task_values)["task_valid"]
                or sample.observation.e_valid or any(valid for valid, _ in sample.pipes)
                or sample.query != (idle.query.set_index, idle.query.tag)):
            raise AssertionError("reset sampling requires asserted reset and isolated producers")

    async def finish(self, *, observe_cycles=2):
        """Reject outstanding work, then watch for unsolicited responses."""
        if observe_cycles < 1:
            raise ValueError("finish requires a positive observation window")
        self._checker.check_complete()
        for _ in range(observe_cycles):
            await self.cycle(CycleIntent(d_ready=True, h_ready=True))
        self._checker.check_complete()
        self._finished = True

    def require_finished(self):
        if not self._finished:
            self._checker.check_complete()
            raise AssertionError("call env.finish() to check the final quiet observation window")

    def coverage_report(self, group):
        return self._coverage.groups[group].report()
