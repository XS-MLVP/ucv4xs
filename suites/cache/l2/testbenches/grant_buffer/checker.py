"""Check sampled events against the input ledger and candidate leaf model.

For the bound public-292ba8ef6 / DefaultConfig leaf, accepted D history and
using its full sampled sink for E follow inputs/docs/grant_buffer.md:14–16.
UID and reset epoch originate in the input plan. The first accepted D record
also carries the observed complete 8-bit sink, cycle and allocation identity.
D field projection, slot prediction, H behavior and resource rules remain
inferred characterization unless their specification basis is upgraded.
This checker does not establish producer legality, parent E routing, Probe
completion or threshold requirements.
"""

from dataclasses import asdict, replace

from toffee import Scoreboard

from suites.cache.l2.testbenches.grant_buffer.model import GrantBufferModel
from suites.cache.l2.testbenches.grant_buffer.transactions import WITH_DATA, DeliveryToken, Opcode


class GrantBufferChecker:
    def __init__(self):
        self.model = GrantBufferModel()
        self._first = {}
        self._stalled = None
        self._scoreboard = Scoreboard("grant_buffer")
        self._last_cycle = -1

    def _compare(self, name, expected, actual):
        try:
            result = self._scoreboard.check(expected=expected, actual=actual)
        except AssertionError as exc:
            raise AssertionError(f"{name}: expected {expected!r}, got {actual!r}") from exc
        if result is False:
            raise AssertionError(f"{name}: expected {expected!r}, got {actual!r}")

    def first_delivery(self, uid):
        if type(uid) is not int or not 0 <= uid < 1 << 64:
            raise ValueError("grant acknowledgement UID must be an unsigned 64-bit value")
        if uid not in self._first:
            raise ValueError(f"UID {uid} has no eligible first accepted D grant")
        return self._first[uid]

    def validate_ack_intent(self, ack):
        if ack is None:
            return
        token = ack.token
        if token.epoch != self.model.epoch or self._first.get(token.uid) is not token:
            raise ValueError(f"E for UID {token.uid} needs its recorded D.fire history")
        if token.cycle >= self._last_cycle + 1:
            raise ValueError(f"E for UID {token.uid} needs an earlier D.fire cycle")
        slot = self.model.slots[token.sink]
        if slot is None or (slot.task.uid, slot.allocation) != (token.uid, token.allocation):
            raise ValueError(f"E for UID {token.uid} no longer owns sink {token.sink}")
        if self.model.held is slot and not ack.permit_early_candidate:
            raise ValueError(f"E for UID {token.uid} requires D completion or scoped first-beat permission")

    def _ack_slot(self, intent, obs):
        self._compare("E valid", intent.ack is not None, obs.e_valid)
        if not obs.e_fire:
            return None
        ack = intent.ack
        token = ack.token
        if token.epoch != self.model.epoch:
            raise AssertionError(f"E for UID {token.uid} belongs to an earlier reset epoch")
        if self._first.get(token.uid) is not token or token.cycle >= obs.cycle:
            raise AssertionError(f"E for UID {token.uid} requires its prior accepted first D record")
        self._compare(f"E UID {token.uid} full sink", token.sink, obs.e_sink)
        slot = self.model.slots[token.sink]
        if slot is None or (slot.task.uid, slot.allocation) != (token.uid, token.allocation):
            raise AssertionError(f"E UID {token.uid} does not own slot {token.sink} in this generation")
        if self.model.held is slot and not ack.permit_early_candidate:
            raise AssertionError(f"E UID {token.uid} requires D completion or scoped first-beat permission")
        return token.sink

    @staticmethod
    def _valid_fields(beat, delivery):
        fields = asdict(beat)
        if delivery.slot is None:
            del fields["sink"]
        if delivery.task.fields.opcode not in WITH_DATA:
            del fields["data"]
        return fields

    def check_inputs(self, intent, sample):
        pins = dict(sample.task_values)
        task = intent.task
        self._compare("MainPipe valid", task is not None, pins["task_valid"])
        if task is not None:
            base = task.response
            self._compare("accepted MainPipe task", (
                task.line, task.address.set_index, task.address.tag, base.opcode,
                base.param, base.source, base.keyword, task.denied, task.corrupt,
                task.from_local_prefetch, task.req_source, task.merge is not None,
            ), tuple(pins[name] for name in (
                "task_data", "task_set", "task_tag", "task_opcode",
                "task_param", "task_sourceId", "task_isKeyword", "task_denied",
                "task_corrupt", "task_fromL2pft", "task_reqSource", "task_mergeA",
            )))
            if base.opcode == Opcode.CBO_ACK:
                self._compare("MainPipe per-line CBO flag", 1, pins["task_cmoTask"])
            if task.merge is not None:
                merged = task.merge
                self._compare("accepted MainPipe merge", (
                    merged.opcode, merged.param, merged.source, merged.keyword,
                ), tuple(pins[name] for name in (
                    "task_aMergeTask_opcode", "task_aMergeTask_param",
                    "task_aMergeTask_sourceId", "task_aMergeTask_isKeyword",
                )))
        self._compare("ReqArb query", (intent.query.set_index, intent.query.tag), sample.query)
        self._compare("pipeline input", tuple((pipe.valid, pipe.channel) for pipe in intent.pipes),
                      sample.pipes)
        self.check_query(intent.query, sample.observation.feedback[1])
        self.check_resources(intent.pipes, sample.observation)

    def check_resources(self, pipes, obs):
        """Compare settled feedback before any arrival or retirement commits."""
        expected = self.model.resource_feedback(pipes)
        a, _, c, mshr = obs.feedback
        for name, want, actual in zip(("A", "C", "MSHR"), expected, (a, c, mshr), strict=True):
            if want is not None:
                self._compare(f"resource {name} cycle {obs.cycle} "
                              f"D/E/H={self.model.occupancies} pipes={pipes}", want, actual)

    def check_edge(self, intent, obs, slots_after):
        """Compare all sampled events. E is resolved before same-edge D is recorded."""
        if obs.cycle <= self._last_cycle:
            raise AssertionError(f"duplicate or out-of-order observation at cycle {obs.cycle}")
        arrival = self.model.plan(intent.task)
        self._compare("D ready", intent.d_ready, obs.d_ready)
        self._compare("H ready", intent.h_ready, obs.h_ready)
        self._check_slots(obs.slots, "pre-edge")
        e_slot = self._ack_slot(intent, obs)
        self._compare("H valid", bool(self.model.h_fifo or
                      (arrival is not None and arrival.task.from_local_prefetch)), obs.h_valid)
        next_d = self.model.expected_d
        self._compare("D valid", next_d is not None, obs.d is not None)
        associated = obs
        if next_d is not None:
            delivery, number = next_d
            uid = delivery.task.uid
            fields = self._valid_fields(obs.d, delivery)
            self._compare(f"D UID {uid} beat {number + 1}",
                          self._valid_fields(delivery.beats[number], delivery), fields)
            if self._stalled is not None:
                self._compare(f"D UID {uid} held payload", self._stalled, (uid, number, fields))
            self._stalled = None if obs.d_fire else (uid, number, fields)
            if obs.d_fire and number == 0 and delivery.slot is not None:
                self._first[uid] = DeliveryToken(uid, obs.d.sink, obs.cycle, delivery.epoch, delivery.allocation)
            associated = replace(obs, d_uid=uid, d_beat=number)
        if e_slot is not None:
            uid = intent.ack.token.uid
            del self._first[uid]
            associated = replace(associated, ack_uid=uid)
        self.model.commit(arrival, d_fire=obs.d_fire, ack_slot=e_slot, h_fire=obs.h_fire)
        if arrival is not None:
            associated = replace(
                associated, ingress_uid=arrival.task.uid, ingress_accepted=True,
            )
        self._check_slots(slots_after, "post-edge")
        self._last_cycle = obs.cycle
        return associated, next_d, arrival

    def _check_slots(self, actual, phase):
        self._compare(f"{phase} slot count", len(self.model.slots), len(actual))
        for index, (expected, slot) in enumerate(zip(self.model.slots, actual, strict=True)):
            self._compare(f"{phase} slot {index} valid", expected is not None, slot.valid)
            if expected is not None:
                address = expected.task.address
                self._compare(f"{phase} slot {index} address",
                              (address.set_index, address.tag), (slot.set_index, slot.tag))

    def check_query(self, address, actual):
        match = any(item is not None and item.task.address == address for item in self.model.slots)
        self._compare("B query", match, actual)

    def check_empty(self, obs):
        self._compare("reset quiet outputs", (False,) * 6, (
            obs.d is not None, obs.h_valid, *obs.feedback,
        ))
        self._compare("reset slot validity", (False,) * len(self.model.slots),
                      tuple(slot.valid for slot in obs.slots))

    def check_reset(self, obs):
        self.check_empty(obs)
        self.model.reset()
        self._first.clear()
        self._stalled = None
        self._check_slots(obs.slots, "reset")

    def check_complete(self):
        pending = {
            "D FIFO": tuple(item.task.uid for item in self.model.d_fifo),
            "D held": () if self.model.held is None else (self.model.held.task.uid,),
            "E slots": tuple((i, item.task.uid) for i, item in enumerate(self.model.slots) if item is not None),
            "E first D": tuple(self._first),
            "H queue": tuple(self.model.h_fifo),
        }
        if any(pending.values()):
            raise AssertionError(f"outstanding obligations: {pending}")
