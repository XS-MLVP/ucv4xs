"""Strict native port binding and ownership for SpecMissABuffer."""

from contextlib import contextmanager
from dataclasses import dataclass

from toffee import Bundle

from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import PAYLOAD_WIDTHS


# Both buses use this mapping, including the full source and user addresses.
PAYLOAD_FIELDS = tuple(
    (field, suffix, PAYLOAD_WIDTHS[field])
    for field, suffix in (
        ("opcode", "opcode"),
        ("param", "param"),
        ("size", "size"),
        ("source", "source"),
        ("address", "address"),
        ("req_source", "user_reqSource"),
        ("alias", "user_alias"),
        ("vaddr", "user_vaddr"),
        ("need_hint", "user_needHint"),
        ("corrupt", "corrupt"),
    )
)


@dataclass(frozen=True)
class Port:
    name: str
    direction: str
    width: int


PORTS = {
    "clock": Port("clock", "In", 1),
    "reset": Port("reset", "In", 1),
    "enq.ready": Port("io_enq_ready", "Out", 1),
    "enq.valid": Port("io_enq_valid", "In", 1),
    **{
        f"enq.{field}": Port(f"io_enq_bits_data_{suffix}", "In", width)
        for field, suffix, width in PAYLOAD_FIELDS
    },
    "enq.speculative": Port("io_enq_bits_speculative", "In", 1),
    "enq.committed": Port("io_enq_bits_committed", "In", 1),
    "enq.owner": Port("io_enq_bits_owner", "In", 2),
    "enq.id": Port("io_enq_bits_id", "In", 4),
    "deq.ready": Port("io_deq_ready", "In", 1),
    "deq.valid": Port("io_deq_valid", "Out", 1),
    **{
        f"deq.{field}": Port(f"io_deq_bits_{suffix}", "Out", width)
        for field, suffix, width in PAYLOAD_FIELDS
    },
    **{
        f"resolve.{owner}.{field}": Port(f"io_resolve_{owner}_{suffix}", "In", width)
        for owner in range(3)
        for field, suffix, width in (
            ("valid", "valid", 1), ("id", "bits_id", 4), ("commit", "bits_commit", 1)
        )
    },
    "deq.keyword": Port("io_deq_bits_echo_isKeyword", "Out", 1),
}
DRIVEN_PINS = tuple(key for key, port in PORTS.items() if port.direction == "In" and key != "clock")


def idle_values(*, reset=False):
    """Return the complete inactive drive, with no-winner 01 metadata."""
    values = dict.fromkeys(DRIVEN_PINS, 0)
    values["reset"] = reset
    values["enq.committed"] = 1
    return values


class PortBundle:
    """One binding and one writer registry for each native DUT instance."""

    def __init__(self, dut):
        if getattr(dut, "_specmiss_ports", None) is not None:
            raise RuntimeError("SpecMissABuffer port bundle is already bound")

        port = dut.GetXPort()
        keys = port.GetKeys()
        exported = {keys[index] for index in range(len(keys))}
        names = {spec.name for spec in PORTS.values()}
        if len(names) != len(PORTS):
            raise RuntimeError("duplicate physical name in SpecMissABuffer port contract")
        if exported != names:
            raise ValueError(
                f"SpecMissABuffer port set mismatch: missing={sorted(names - exported)}, "
                f"unexpected={sorted(exported - names)}"
            )

        self._bundle = Bundle.bind(dut, {spec.name: spec.name for spec in PORTS.values()})
        self._pins = {}
        addresses = set()
        for key, spec in PORTS.items():
            pin = self._bundle[spec.name]
            # Picker represents scalar ports as XData(0, direction).
            width = max(1, pin.mWidth)
            if width != spec.width or pin.mIOType != getattr(type(pin), spec.direction):
                raise ValueError(
                    f"{spec.name}: expected {spec.direction}/{spec.width}, "
                    f"got native direction {pin.mIOType}/{width}"
                )
            address = pin.CSelf()
            if address in addresses:
                raise ValueError(f"{spec.name}: duplicate native port binding")
            addresses.add(address)
            self._pins[key] = pin
        # The new top has no io_committed_* outputs. Observe the actual
        # per-entry resolve matches separately from the transaction model.
        self._matches = tuple(
            tuple(dut.GetInternalSignal(
                f"SpecMissABufferDut_top.SpecMissABuffer.resolveMatches_{entry}_{owner}"
            ) for entry in range(2))
            for owner in range(3)
        )
        if any(pin is None for pair in self._matches for pin in pair):
            raise RuntimeError("missing native resolve-match observation")
        self._writers = {}
        dut._specmiss_ports = self

    @contextmanager
    def claim(self, owner, keys):
        """Claim the exact input set for a single writer during its lifetime."""
        keys = tuple(keys)
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate drive claim in the requested input set")
        for key in keys:
            if key not in DRIVEN_PINS:
                raise ValueError(f"{key}: cannot claim a non-driver input")
            if key in self._writers:
                raise RuntimeError(f"{key}: drive claim conflicts with {self._writers[key]}")
        for key in keys:
            self._writers[key] = owner
        try:
            yield
        finally:
            for key in keys:
                del self._writers[key]

    def write(self, owner, values):
        """Validate the complete update before touching any native inputs."""
        for key, value in values.items():
            if key not in self._writers or self._writers[key] is not owner:
                raise RuntimeError(f"{key}: input write requires its current drive claim")
            width = PORTS[key].width
            if type(value) not in (int, bool) or not 0 <= value < (1 << width):
                raise ValueError(f"{key}: {value!r} is outside unsigned {width}-bit range")
        for key, value in values.items():
            self._pins[key].ImmSet(value)

    def driver_signals(self):
        """Supply the same bound inputs to Toffee's execution ownership registry."""
        return tuple(self._pins[key] for key in DRIVEN_PINS)

    def read(self, key):
        """Read the bound pin at the caller's stable capture point."""
        if key.startswith("notice."):
            owner = int(key.split(".")[1])
            return int(self.read(f"resolve.{owner}.commit") and
                       any(pin.value for pin in self._matches[owner]))
        return int(self._pins[key].value)


def bound_ports(dut):
    """Return the binding validated during native fixture initialization."""
    return dut._specmiss_ports
