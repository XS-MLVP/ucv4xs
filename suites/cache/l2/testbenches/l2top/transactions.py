"""Public, immutable IRQ producer levels for the two active sideband scenarios."""

from dataclasses import dataclass

from suites.cache.l2.testbenches.l2top.coverage import IRQ_LANE_NAMES


@dataclass(frozen=True)
class IrqLevels:
    """Full binary Tile IRQ command. An empty tuple explicitly drives all lanes low."""

    asserted: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.asserted, tuple):
            raise TypeError("asserted IRQ lanes must be an immutable tuple")
        if any(not isinstance(lane, str) for lane in self.asserted):
            raise TypeError("asserted IRQ lanes must be string names")
        if any(lane not in IRQ_LANE_NAMES for lane in self.asserted):
            raise ValueError(f"unknown asserted IRQ lane in {self.asserted!r}")
        if len(self.asserted) != len(set(self.asserted)):
            raise ValueError(f"duplicate asserted IRQ lane in {self.asserted!r}")



@dataclass(frozen=True)
class ICacheGet:
    """Admitted, aligned lane-2 cold Get vectors."""

    address: int = 0x80000000
    source: int = 0
    size: int = 6

    def __post_init__(self):
        if (self.address, self.source, self.size) not in (
            (0x80000000, 0, 6),
            (0x80000040, 2, 6),
            (0x80000100, 1, 6),
            # Fresh ICache allocation for the approved backing-store extension.
            (0x80000140, 0, 6),
            (0x80000180, 0, 6),
            (0x80000740, 0, 6),
            (0x80000580, 0, 6),
            (0x800001c0, 0, 6),
            (0x80000fc0, 0, 6),
            (0x80000e80, 0, 6),
            (0x80000d40, 0, 6),
            (0x80000b00, 0, 6),
        ):
            raise ValueError("outside the admitted cold Get vectors")

    @property
    def fields(self):
        return dict(opcode=4, param=0, size=self.size, source=self.source,
                    address=self.address, user_alias=0, user_reqSource=1, corrupt=0)


@dataclass(frozen=True)
class SameSetRequest:
    """One full-line Get or AcquireBlock NtoB at an external fabric lane."""

    lane: int
    source: int
    address: int

    @property
    def fields(self):
        fields = dict(
            opcode=4 if self.lane == 2 else 6, param=0, size=6,
            source=self.source, address=self.address, user_alias=0,
        )
        if self.lane == 2:
            return dict(fields, user_reqSource=1, corrupt=0)
        virtual_address = self.address + 0x7f80000000
        return dict(
            fields, user_alias=(virtual_address >> 12) & 3,
            user_vaddr=virtual_address >> 6, user_reqSource=2, user_needHint=1,
        )


def trunk_acquire_fields(address):
    """DCache lane 0 store miss on the first free MSHR with alias zero."""
    return dict(opcode=6, param=1, size=6, source=0, address=address,
                user_alias=0, user_vaddr=address >> 6, user_reqSource=3, user_needHint=1)


def trunk_get_fields(address):
    """ICache lane 2 demand Get on its first free miss source."""
    return dict(opcode=4, param=0, size=6, source=0, address=address,
                user_alias=0, user_reqSource=1, corrupt=0)


# The CHI requester supplies a TxnID. CompData to that requester echoes it.
# Both packed flits carry the 12-bit TxnID at bits 37:26.
CHI_TXN_ID_SHIFT = 26
CHI_TXN_ID_MASK = 0xFFF << CHI_TXN_ID_SHIFT

# OpenLLC RN DAT with TgtID bound to RN0. Only CHI_DAT from
# operator_inputs/tl-a-icache-admission-20261211/archived-d-return.json.
PEER_DAT = (
    0x127dffd40040c0810181c20246c7484a0a8c3fc004554cc0014282ac73bff8062eb70040bfffffffc000000000108008000010000,
    0x3ad861fbf7f9fe00c0c30f5b9fe2bf029ffc448d195fa79c1527dff6eb7a2d1090024023fffffffc000100000108008000010000,
)


BEU_BASE = 0x38010000
BEU_CAUSE = 0x00
BEU_VALUE = 0x08
BEU_ENABLE = 0x10
BEU_GLOBAL_MASK = 0x18
BEU_ACCRUED = 0x20
BEU_LOCAL_MASK = 0x28
BEU_GET = 4
BEU_PUT_PARTIAL = 1


@dataclass(frozen=True)
class BeuMmio:
    """One serialized word access in the default PMA BEU window."""

    register: int
    write_value: int | None = None
    mask: int = 0xFF
    opcode: int | None = None
    address: int | None = None

    def request_fields(self):
        return {
            "opcode": (
                self.opcode
                if self.opcode is not None
                else BEU_GET if self.write_value is None else BEU_PUT_PARTIAL
            ),
            "address": BEU_BASE + self.register if self.address is None else self.address,
            "size": 3,
            "source": 0,
            "mask": self.mask,
            "data": self.write_value if self.write_value is not None else 0,
            "param": 0,
            "corrupt": 0,
            "user_memBackType_MM": 0,
            "user_memPageType_NC": 0,
        }
