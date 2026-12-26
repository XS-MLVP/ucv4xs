from dataclasses import dataclass

from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent.bundle import channel_bits


def validate_channel_bits(channel, bits):
    if type(channel) is not int or not 0 <= channel < 4:
        raise ValueError("channel must be an int in 0..3")
    if not isinstance(bits, dict):
        raise ValueError("bits must be a mapping")
    widths = channel_bits(channel)
    if set(bits) != set(widths):
        raise ValueError(f"ch{channel} bits fields mismatch")
    validated = {}
    for name, width in widths.items():
        value = bits[name]
        if type(value) is not int or not 0 <= value < (1 << width):
            raise ValueError(f"ch{channel}.bits.{name} out of range")
        validated[name] = value
    return validated


@dataclass(frozen=True)
class ChannelRequest:
    channel: int
    valid: int
    bits: dict
    downstream_ready: int

    def __post_init__(self):
        if type(self.channel) is not int or not 0 <= self.channel < 4:
            raise ValueError("channel must be an int in 0..3")
        if type(self.valid) is not int or self.valid not in (0, 1):
            raise ValueError("valid must be 0 or 1")
        if type(self.downstream_ready) is not int or self.downstream_ready not in (0, 1):
            raise ValueError("downstream_ready must be 0 or 1")
        object.__setattr__(
            self,
            "bits",
            validate_channel_bits(self.channel, self.bits),
        )


@dataclass(frozen=True)
class ChannelResponse:
    channel: int
    offered: bool
    accepted: bool
    responded: bool
    in_ready: int
    queryMQ_valid: int
    bits: dict
