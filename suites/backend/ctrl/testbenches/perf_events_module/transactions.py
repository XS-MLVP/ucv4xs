from dataclasses import dataclass


@dataclass(frozen=True)
class Write:
    reset: int
    wen: int
    data: int

    def __post_init__(self):
        for value, bits in ((self.reset, 1), (self.wen, 1), (self.data, 64)):
            if type(value) is not int or not 0 <= value < 1 << bits:
                raise ValueError((value, bits))

    async def send(self, env, expected):
        return await env.cycle(self.reset, self.wen, self.data, expected)
