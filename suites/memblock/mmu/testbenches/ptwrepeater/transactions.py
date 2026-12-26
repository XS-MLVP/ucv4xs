from dataclasses import dataclass


RESPONSE_BITS = 268


@dataclass(frozen=True)
class ResponseBits:
    value: int

    def __post_init__(self):
        if type(self.value) is not int or not 0 <= self.value < 1 << RESPONSE_BITS:
            raise ValueError("response must fit the 268-bit transport payload")
