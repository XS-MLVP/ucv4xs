from dataclasses import dataclass


@dataclass(frozen=True)
class Cycle:
    integer: int = 0
    floating: int = 0
    no_store: int = 1
    replay: int = 0
    full: int = 0
    misses: int = 0

    @property
    def total(self):
        return self.integer + self.floating

    def pins(self):
        for value, top in zip((self.integer, self.floating, self.no_store, self.replay,
                               self.full, self.misses), (32, 32, 2, 2, 4, 8)):
            if not isinstance(value, int) or value not in range(top):
                raise ValueError(self)
        return dict(integer=self.integer, floating=self.floating,
                    int_valid=int(bool(self.integer)), fp_valid=int(bool(self.floating)),
                    no_store=self.no_store, replay=self.replay, sq=self.full & 1,
                    sb=self.full >> 1, l1=self.misses & 1,
                    l2=(self.misses >> 1) & 1, l3=self.misses >> 2)


QUIET = Cycle(integer=4)


@dataclass(frozen=True)
class Response:
    edge: int
    widths: tuple
    values: tuple


async def exercise(env, cycles):
    """Validate the entire stream before offering the first sample."""
    stream = tuple(cycles)
    if not stream:
        raise ValueError("empty stream")
    for item in stream:
        if not isinstance(item, Cycle):
            raise TypeError("expected Cycle")
        item.pins()
    samples = await env.run(stream)
    return [Response(i, env.ports.widths[-6:], values)
            for i, values in enumerate(samples)]
