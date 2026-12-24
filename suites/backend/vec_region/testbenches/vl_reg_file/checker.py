"""Independent oracle and checker for the VlRegFile native Toffee UT.

The expected values come from a 32x8 write-input history array maintained only
from legal writes observed at the transaction API, plus the documented partial
reset rule (only ``mem_0`` is asynchronously cleared). It never reads the DUT
internal ``mem_*`` state or the read address registers as an answer.

Comparisons use Toffee ``Scoreboard.check(expected=..., actual=...)`` so a wrong
value produces the framework's contextual mismatch with a structural diff.
"""

from toffee import Scoreboard

# Shape constants are fixed by the accepted design spec
# (docs/spec/design/VlRegFile.md: 32 entries x 8 bits, 5-bit address, 4 read
# ports). The checker intentionally does not import the environment package.
REG_COUNT = 32
ADDR_WIDTH = 5
DATA_WIDTH = 8
DATA_MASK = (1 << DATA_WIDTH) - 1
READ_PORT_COUNT = 4

UNKNOWN = None


class VlRegFileReference:
    """Independent 32x8 register file model driven by the write input history."""

    def __init__(self):
        self.mem = [UNKNOWN] * REG_COUNT

    def is_known(self, addr):
        self._check_addr(addr)
        return self.mem[addr] is not UNKNOWN

    def initialize(self, addr, value):
        """Record a legal write observed on the DUT write port."""
        self._check_addr(addr)
        self.mem[addr] = int(value) & DATA_MASK
        return self.mem[addr]

    write = initialize

    def async_reset(self):
        """Apply the documented partial reset: only ``mem_0`` clears."""
        self.mem[0] = 0
        return self.mem[0]

    def value(self, addr):
        self._check_addr(addr)
        if self.mem[addr] is UNKNOWN:
            raise LookupError(
                "mem_{} is uninitialized; the DUT does not guarantee a value".format(
                    addr
                )
            )
        return self.mem[addr]

    def snapshot(self):
        """Copy of the current independent reference (``None`` means unknown)."""
        return list(self.mem)

    def _check_addr(self, addr):
        addr = int(addr)
        if addr < 0 or addr > (1 << ADDR_WIDTH) - 1:
            raise ValueError(
                "address {!r} outside legal {}..{}".format(
                    addr, 0, (1 << ADDR_WIDTH) - 1
                )
            )


class VlRegFileChecker:
    """Compare observed DUT values against the independent reference model."""

    def __init__(self, reference=None, name="vlregfile"):
        self.reference = reference if reference is not None else VlRegFileReference()
        self.scoreboard = Scoreboard(name)

    def note_write(self, addr, value):
        return self.reference.write(addr, value)

    def note_reset(self):
        return self.reference.async_reset()

    def check_read(self, port, addr, actual):
        if not 0 <= port < READ_PORT_COUNT:
            raise ValueError("read port index out of range: {}".format(port))
        expected = self.reference.value(addr)
        self.scoreboard.check(
            expected=("read", port, int(addr), expected),
            actual=("read", port, int(addr), int(actual) & DATA_MASK),
        )

    def check_debug(self, addr, actual):
        expected = self.reference.value(addr)
        self.scoreboard.check(
            expected=("debug", int(addr), expected),
            actual=("debug", int(addr), int(actual) & DATA_MASK),
        )

    def check_entry(self, addr, actual, label="entry"):
        expected = self.reference.value(addr)
        self.scoreboard.check(
            expected=(label, int(addr), expected),
            actual=(label, int(addr), int(actual) & DATA_MASK),
        )

    def check_unchanged(self, snapshot, before):
        """Compare known entries against an independent pre-edge snapshot."""
        for addr in range(REG_COUNT):
            if before.get(addr) is None:
                continue
            self.scoreboard.check(
                expected=("hold", addr, before[addr]),
                actual=("hold", addr, snapshot[addr]),
            )


__all__ = [
    "VlRegFileReference",
    "VlRegFileChecker",
]
