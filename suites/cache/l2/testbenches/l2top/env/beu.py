"""Read the historical ICache report addresses used as RERI stimuli."""

from bisect import bisect_left
from hashlib import file_digest

HISTORY_SHA = "027c39b9dd9169e72a8c09bebb85341eae1becdfdd7ec05ff2d4b723849f1c1b"

def icache_report_history(path):
    """Project qualified reset-low reports through the three forwarding stages."""
    from pywellen import Waveform

    with path.open("rb") as stream:
        assert file_digest(stream, "sha256").hexdigest() == HISTORY_SHA
    waveform = Waveform(str(path))
    scope = "TOP.ICacheDut_top."
    pins = {
        pin.full_name.removeprefix(scope): pin
        for pin in waveform.all_vars()
        if pin.full_name.startswith(scope) and pin.full_name.count(".") == 2
    }

    def before(signal):
        times, values = zip(*pins[signal].signal)
        return lambda tick: values[bisect_left(times, tick) - 1] if tick > times[0] else None

    in_reset = before("reset")
    valid = before("io_error_valid")
    to_beu = before("io_error_bits_report_to_beu")
    address = before("io_error_bits_paddr")
    edges = [tick for tick, level in pins["clock"].signal if level == 1]
    reports = [
        (number, address(tick)) for number, tick in enumerate(edges)
        if in_reset(tick) == 0 and valid(tick) and to_beu(tick)
    ]
    assert [payload for _, payload in reports] == [0xD000, 0xD020, 0xD020, 0xD000, 0xD040]
    relative = [(number - reports[0][0], payload) for number, payload in reports]
    assert [offset for offset, _ in relative] == [0, 9, 18, 27, 36]
    return {1100 + 3 + delay: payload for delay, payload in relative}


TOP = "auto_inner_buffers_in_"
A_COMMON = ("opcode", "size", "source", "address", "mask", "data")
A_CONTROL = ("param", "corrupt")
A_ATTRS = ("user_memBackType_MM", "user_memPageType_NC")
D_COMMON = ("opcode", "size", "source", "data")
D_CONTROL = ("param", "sink", "denied", "corrupt")


def _value(pin):
    return int(pin.value)


class _Channel:
    """Pre-edge valid/ready and payload from one public or internal channel."""

    def __init__(self, locate, prefix, fields):
        self.valid = locate(prefix + "valid")
        self.ready = locate(prefix + "ready")
        self.fields = {key: locate(prefix + "bits_" + key) for key in fields}

    def sample(self):
        if not _value(self.valid):
            return False, None
        return bool(_value(self.ready)), {key: _value(pin) for key, pin in self.fields.items()}
