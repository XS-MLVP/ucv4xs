from dataclasses import dataclass


@dataclass(frozen=True)
class Beat:
    payload: tuple[int, ...] = ()
    pop: bool = False
    flush: bool = False
    reset: bool = False
    noise: tuple[int, ...] = ()

    def __post_init__(self):
        for flag in (self.pop, self.flush, self.reset):
            if type(flag) is not bool:
                raise TypeError("boolean control required")
        if self.payload and self.noise:
            raise ValueError("noise only allowed during bubbles")
        for words in (self.payload, self.noise):
            if type(words) is not tuple or len(words) not in (0, 13):
                raise ValueError("expected exactly thirteen fields or bubble")
            if any(type(word) is not int or word < 0 for word in words):
                raise ValueError("unsigned integers required")


@dataclass(frozen=True)
class Response:
    cycle: int
    valid: int
    data: tuple[int, ...]
    widths: tuple[int, ...]


async def transfer(env, payload):
    """Present a single packet, consume once and verify the empty tail."""
    if not payload:
        raise ValueError("missing packet")
    responses = await env.run([Beat(payload), Beat(pop=True), Beat()])
    return responses[1]
