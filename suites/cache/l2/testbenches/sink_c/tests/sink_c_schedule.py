"""Fixed input vectors and schedule bookkeeping for the native scenarios."""

from dataclasses import replace

from suites.cache.l2.testbenches.sink_c.env.transactions import CBeat, MshrLevel, Offer, Refill, Task, TransactionProgress


# O1: distinct address keys, source identities and 256-bit halves. The normal
# data candidate is two size=6 beats with identical control. Coordinates other
# than the aligned default are explicit leaf projection probes.
def beats(op, number, *, corrupt=0, address=None, source=None, param=1, size=6):
    address = (0x123 << 18) + ((0x100 + number) << 8) if address is None else address
    source = 0x20 + number if source is None else source
    first = CBeat(op, param, size, source, address,
                  (1 << 255) | ((0x31 + number) << 130) | number if op & 1 else 0,
                  corrupt)
    if op & 1:
        return first, replace(first, data=(1 << 247) | ((0x72 + number) << 65) | (0xA0 + number))
    return (first,)


IDLE_IMAGE = CBeat(5, 2, 6, 0xFD, 0xABC00, (1 << 253) | 0xF01, 1)


def match(lane, number):
    """O3 fixed key for beats()' default O1 coordinate."""
    return MshrLevel(lane, 1, 1, 0x100 + number, 0x123)


class Schedule:
    """Bookkeeping from a fixed plan. env owns driving, comparisons and debt."""

    def __init__(self, sink_c_env, budget):
        self.env = sink_c_env
        self.budget = budget
        self.cycle = 0
        self.generation = 0
        self.expected = {}
        self.fills = {}
        self.quiet = None

    async def edge(self, *, tx=None, pos=0, accept=True, selected=None, ready=False,
                   lane=None, **drive):
        self.cycle += 1
        assert self.cycle <= self.budget, "scenario exceeded fixed edge budget"
        offer = None
        if tx is not None:
            uid, values = tx
            offer = Offer(uid, values[pos], pos == len(values) - 1, accept)
        refill = None if lane is None else Refill(selected.uid, lane)
        image = await self.env.cycle(offer=offer, selected=selected, task_ready=ready,
                                     refill=refill, **drive)
        assert image.cycle == self.cycle
        if selected is not None and ready:
            key = self.generation, selected.uid
            last = self.expected[key]
            read = self.cycle + 1 if selected.last_beat.opcode & 1 else None
            self.expected[key] = replace(last, task_accepted=self.cycle,
                                         refill_notice=self.cycle if refill else None,
                                         read_observed=read, completed=True)
        if offer is not None:
            key = self.generation, offer.uid
            last = self.expected.get(key, TransactionProgress(*key, (), (), None, (), None,
                                                              None, None, False, False))
            bypass = accept and not offer.beat.opcode & 2
            self.expected[key] = replace(
                last, offered=last.offered + (self.cycle,),
                accepted=last.accepted + ((self.cycle,) if accept else ()),
                probe_notices=last.probe_notices + ((self.cycle,) if bypass else ()),
                release_notice=self.cycle if bypass and offer.last and offer.beat.opcode == 5
                else last.release_notice,
                completed=bypass and offer.last,
            )
        return image

    async def send(self, tx, *, selected=None):
        return tuple([await self.edge(tx=tx, pos=pos, selected=selected)
                      for pos in range(len(tx[1]))])

    async def take(self, selected, **drive):
        return await self.edge(selected=selected, ready=True, **drive)

    async def drain(self, tasks, order):
        return tuple([await self.take(tasks[slot]) for slot in order])

    async def fill(self, count, *, opcodes=None, prefer_high=True):
        """Reach a fresh 0..count-1 queue by real C accepts with T stopped."""
        tasks = {}
        for slot in range(count):
            tx = (f"old-{slot}", beats(2 if opcodes is None else opcodes[slot], slot))
            selected_slot = 2 if slot == 3 and prefer_high else 0
            self.fills[slot] = await self.send(tx, selected=tasks.get(selected_slot))
            tasks[slot] = task(tx, slot)
        return tasks

    async def reset(self):
        self.cycle += 1
        assert self.cycle <= self.budget
        image = await self.env.reset()
        assert image.cycle == self.cycle
        for key, item in self.expected.items():
            if key[0] == self.generation and (not item.completed or item.read_observed == self.cycle):
                self.expected[key] = replace(item, completed=False, cancelled=True, read_observed=None)
        self.generation += 1
        return image

    def cover(self, scenario, focus, *, expected, prior=None, follow=None, first=1,
              c_pair=None, other_c_pair=None, **fields):
        # Window indexes are relative to first. All anchors are from the plan.
        anchors = {name: tuple(edge.cycle - first for edge in pair)
                   for name, pair in (("c_pair", c_pair), ("other_c_pair", other_c_pair)) if pair}
        observed = self.env.sample_coverage(
            "S-SC-" + scenario, first=first, focus=focus.cycle,
            prior=prior.cycle if prior else None, follow=follow.cycle if follow else None,
            **anchors, **fields,
        )
        assert observed == expected, (scenario, focus.cycle, expected, observed)

    async def tail(self, *, read_due=False):
        if read_due:
            await self.edge(ready=True)
        self.quiet = await self.edge(ready=True)
        return self.quiet

    def finish(self):
        assert self.quiet is not None and self.quiet.cycle == self.cycle
        for (generation, uid), item in self.expected.items():
            assert item.completed or item.cancelled, (generation, uid, "plan left unresolved debt")
            assert self.env.progress(uid, generation=generation) == item
        self.env.finish(observe_cycles=1)
        print(f"SinkC compared through E{self.cycle}; quiet E{self.quiet.cycle}; "
              f"{len(self.expected)} UID ledgers matched")
        for item in self.expected.values():
            print(f"  g{item.generation}/{item.uid} offer={item.offered} C={item.accepted} "
                  f"T={item.task_accepted} probe={item.probe_notices} release={item.release_notice} "
                  f"refill={item.refill_notice} read={item.read_observed} "
                  f"completed={item.completed} cancelled={item.cancelled}")


def task(tx, slot):
    uid, values = tx
    return Task(uid, slot, values[-1])


def read_is(edge, tx):
    uid, values = tx
    expected = tuple(beat.data for beat in values)
    assert edge.post.read_halves == expected, (f"read at E{edge.cycle}+ for {uid}", expected,
                                                edge.post.read_halves)
