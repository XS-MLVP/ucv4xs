"""Independent planned input history for public-9b0eeb0a5 / DefaultConfig.

The ordinary coordinate, read-window, reset and mathematical ECC rules are
diagnostic candidates from the current design specification. They remain
inferred/open because no independent same-baseline input document was
supplied. The sparse ledger is updated only from test-planned inputs and
expected target effects; it never reads live DUT state to create expected
values.
"""

from dataclasses import dataclass
from enum import Enum
from functools import reduce
from operator import xor

from suites.cache.l2.testbenches.data_storage.transactions import (
    MainRequest,
    MbistCommand,
    ReadResponse,
    require_bool,
    require_uid,
    require_uint,
)

SLICE_BITS = 128
SLICE_COUNT = 4
LINE_BITS = SLICE_BITS * SLICE_COUNT
RAW_BITS = 137
SLICE_MASK = (1 << SLICE_BITS) - 1

@dataclass(frozen=True, slots=True)
class OracleScope:
    """Applicability and evidence limits for this independent input ledger."""

    baseline: str
    commit: str
    config: str
    top: str
    ordinary_basis: str
    ecc_basis: str
    mbist_basis: str
    identity_and_units: str
    state_model: str
    confirmed_behavior_inputs: tuple[str, ...]
    open_boundaries: tuple[str, ...]


ORACLE_SCOPE = OracleScope(
    baseline="public-9b0eeb0a5",
    commit="9b0eeb0a578200b0cff50e0f03f10d459adef1ab",
    config="DefaultConfig",
    top="DataStorage",
    ordinary_basis=(
        "Current design P-INGRESS/P-HOLD/P-STORAGE/P-READ/P-RESET (inferred): "
        "planned input history and first response window, not a confirmed product contract"
    ),
    ecc_basis=(
        "C-ECC-MATH synthetic Hamming positions 1..136 plus overall parity at 137 "
        "(inferred mathematics; not the product ECC layout or recovery contract)"
    ),
    mbist_basis=(
        "Externally planned isolated 137-bit raw input at an explicit "
        "bank/local-address/slice; controller protocol and raw-to-payload conversion remain OPEN"
    ),
    identity_and_units=(
        "UID is an input-side string; cycle/tick are monotonic edge coordinates; "
        "bank=set[0], local=512*way+set//2; a 512-bit row is four 128-bit slices "
        "in LSB-first order; an MBIST raw word is 137 bits"
    ),
    state_model=(
        "Known payload and raw views are keyed by (bank,address,slice); None means unknown; "
        "only planned ACCESS commits, SUPPRESSED and NO_EDGE preserve state, and quiet reset "
        "preserves arrays while cancelling a pending read"
    ),
    confirmed_behavior_inputs=(),
    open_boundaries=(
        "OPEN-PARENT-CONTRACT",
        "OPEN-ECC-CONTRACT",
        "OPEN-MBIST-CONTRACT",
        "OPEN-DFT-MACRO",
    ),
)

MAIN_READ_BASIS = ORACLE_SCOPE.ordinary_basis


class TargetEffect(Enum):
    """Independently planned effect at one array slice for this input."""

    ACCESS = "access"
    SUPPRESSED = "suppressed"
    NO_EDGE = "no-edge"


_ALL_SLICES = (TargetEffect.ACCESS,) * SLICE_COUNT


def _target_key(bank: int, address: int, slice_index: int) -> tuple[int, int, int]:
    require_uint("bank", bank, 1)
    require_uint("local address", address, 12)
    require_uint("bank-local slice", slice_index, 2)
    return bank, address, slice_index


def _ordinary_address(request: MainRequest) -> tuple[int, int]:
    # One bank-local word per pair of sets for each of the eight ways.
    row, bank = divmod(request.set_index, 2)
    return bank, request.way * 512 + row


@dataclass(frozen=True, slots=True)
class ReadWindow:
    """One settled rising window. A missing UID means no planned read selection."""

    epoch: int
    cycle: int
    tick: int
    uid: str | None
    bank: int | None
    payload: int | None
    error: bool | None
    qualified: bool

    def response(self) -> ReadResponse:
        """Produce the checker expectation for a known qualified ordinary read."""
        if self.uid is None or not self.qualified:
            raise ValueError("window has no qualified ordinary read")
        if self.payload is None or self.error is None:
            raise ValueError(f"read {self.uid!r} contains unknown slice data or error status")
        return ReadResponse(
            uid=self.uid, epoch=self.epoch, cycle=self.cycle, tick=self.tick,
            payload=self.payload, error=self.error,
        )


@dataclass(frozen=True, slots=True)
class MainCycleExpectation:
    """Planned input effects at N and the settled read window for N-1."""

    offered_uid: str | None
    ingress_bank: int | None
    target_effects: tuple[TargetEffect, ...]
    window: ReadWindow


@dataclass(frozen=True, slots=True)
class _PendingRead:
    uid: str
    bank: int
    qualified: bool


class DataStorageModel:
    """Sparse input-derived slice history with an explicit main-clock schedule."""

    def __init__(self):
        self.epoch = 0
        self._last_edge: tuple[int, int] | None = None
        self._last_ingress_bank: int | None = None
        self._pending_read: _PendingRead | None = None
        self._used_uids: set[str] = set()
        self._payloads: dict[tuple[int, int, int], int] = {}
        self._raw_words: dict[tuple[int, int, int], int] = {}
        self._selected_addresses: dict[tuple[int, int], int] = {}

    def slice_payload(self, bank: int, address: int, slice_index: int) -> int | None:
        """Known clean 128-bit input payload, or None for unknown/opaque content."""
        return self._payloads.get(_target_key(bank, address, slice_index))

    def raw_word(self, bank: int, address: int, slice_index: int) -> int | None:
        """Known 137-bit raw input word. An ordinary write leaves this view unknown."""
        return self._raw_words.get(_target_key(bank, address, slice_index))

    def plan_raw_write(
        self, command: MbistCommand, *, bank: int, address: int, slice_index: int,
        effect: TargetEffect,
    ) -> None:
        """Apply an externally specified target write in an isolated MBIST plan.

        Invoke in planned target-edge order while ordinary read selection is idle.
        The scenario supplies the target coordinates, mode and effect using its
        stated MBIST preconditions. Command decoding, ACK, and R+2 capture are
        separate obligations. The physical ECC layout and injection semantics
        require an independent contract before any raw-to-payload conversion.
        """
        key = _target_key(bank, address, slice_index)
        require_uid(command.uid)
        require_bool("command.write", command.write)
        require_uint("raw write data", command.data, RAW_BITS)
        if not command.write or self._pending_read is not None:
            raise ValueError("raw write requires a write input and isolated MBIST history")
        if not isinstance(effect, TargetEffect):
            raise TypeError("effect must be a TargetEffect")
        if effect is TargetEffect.ACCESS:
            self._raw_words[key] = command.data
            self._payloads.pop(key, None)
            self._selected_addresses[bank, slice_index] = address

    def _validate_edge(self, cycle: int, tick: int) -> None:
        if any(type(value) is not int or value < 0 for value in (cycle, tick)):
            raise ValueError("cycle and tick must be non-negative integers")
        if self._last_edge is not None:
            last_cycle, last_tick = self._last_edge
            if (cycle, tick) != (last_cycle + 1, last_tick + 2):
                raise ValueError("record each main rising edge, including idle edges")

    def step(
        self, cycle: int, tick: int, request: MainRequest | None = None, *,
        target_effects: tuple[TargetEffect, ...] | None = None, diagnostic: bool = False,
    ) -> MainCycleExpectation:
        """Advance one planned rising edge and return its settled ordinary window.

        The default all-slice access is for qualified isolated ordinary traffic.
        Diagnostic qualified inputs require explicit slice effects in slice order.
        Effects specify expected target accesses from the input plan, independent
        of later ingress, array and output observations.
        """
        self._validate_edge(cycle, tick)
        require_bool("diagnostic", diagnostic)
        uid = None
        bank = None
        effects = ()
        if request is not None:
            uid = request.uid
            require_uid(uid)
            if uid in self._used_uids:
                raise ValueError(f"reused transaction uid {uid!r}")
            require_bool("enable", request.enable)
            require_bool("valid", request.valid)
            require_bool("write", request.write)
            require_uint("way", request.way, 3)
            require_uint("set_index", request.set_index, 10)
            require_uint("payload", request.payload, LINE_BITS)
            if request.enable != request.valid and not diagnostic:
                raise ValueError("mixed ordinary qualification requires diagnostic=True")
            if request.enable and request.valid:
                bank, address = _ordinary_address(request)
                if bank == self._last_ingress_bank and not diagnostic:
                    raise ValueError("adjacent same-bank ordinary traffic requires diagnostic=True")
                effects = self._plan_effects(target_effects, diagnostic)
        if bank is None and target_effects is not None:
            raise ValueError("target effects require qualified input")
        if uid is not None:
            self._used_uids.add(uid)

        touched_bank = None
        next_read = None
        if bank is not None:
            for index, effect in enumerate(effects):
                if effect is not TargetEffect.ACCESS:
                    continue
                touched_bank = bank
                self._selected_addresses[bank, index] = address
                if request.write:
                    key = bank, address, index
                    self._payloads[key] = (request.payload >> (index * SLICE_BITS)) & SLICE_MASK
                    self._raw_words.pop(key, None)
            if not request.write:
                next_read = _PendingRead(uid, bank, not diagnostic)

        window = self._read_window(cycle, tick, touched_bank)
        self._last_edge = cycle, tick
        self._last_ingress_bank = bank
        self._pending_read = next_read
        return MainCycleExpectation(uid, bank, effects, window)

    @staticmethod
    def _plan_effects(effects, diagnostic):
        if effects is None:
            if diagnostic:
                raise ValueError("diagnostic access requires an explicit four-slice target plan")
            return _ALL_SLICES
        if (
            type(effects) is not tuple or len(effects) != SLICE_COUNT
            or any(not isinstance(effect, TargetEffect) for effect in effects)
        ):
            raise ValueError("target plan requires one TargetEffect per bank-local slice")
        if not diagnostic and effects != _ALL_SLICES:
            raise ValueError("partial or missing target access requires diagnostic=True")
        return effects

    def _read_window(self, cycle: int, tick: int, touched_bank: int | None) -> ReadWindow:
        pending = self._pending_read
        if pending is None:
            return ReadWindow(self.epoch, cycle, tick, None, None, 0, False, False)
        slices = []
        for index in range(SLICE_COUNT):
            address = self._selected_addresses.get((pending.bank, index))
            slices.append(self._payloads.get((pending.bank, address, index)))
        payload = None
        error = None
        if all(value is not None for value in slices):
            payload = sum(value << (index * SLICE_BITS) for index, value in enumerate(slices))
            error = False
        return ReadWindow(
            self.epoch, cycle, tick, pending.uid, pending.bank, payload, error,
            pending.qualified and touched_bank != pending.bank,
        )

    def quiet_reset(
        self, cycle: int, tick: int, *, cancel_read_uids: tuple[str, ...] = (),
    ) -> ReadWindow:
        """Model quiet assertion before this edge and preserve planned stored words."""
        self._validate_edge(cycle, tick)
        live = () if self._pending_read is None else (self._pending_read.uid,)
        if cancel_read_uids != live:
            raise ValueError(f"quiet reset must name pending read UIDs {live!r}")
        self._pending_read = None
        self._last_ingress_bank = None
        self._last_edge = cycle, tick
        self.epoch += 1
        return self._read_window(cycle, tick, touched_bank=None)


# C-ECC-MATH: one-based mathematical Hamming positions 1..136, with
# overall parity at 137. Integer bit p-1 represents mathematical position p.
# This is a synthetic layout for the independent algebraic rule.
HAMMING_CHECK_POSITIONS = (1, 2, 4, 8, 16, 32, 64, 128)
OVERALL_PARITY_POSITION = RAW_BITS
HAMMING_DATA_POSITIONS = tuple(
    position for position in range(1, OVERALL_PARITY_POSITION)
    if position not in HAMMING_CHECK_POSITIONS
)


def encode_math_ecc(payload: int) -> int:
    """Construct a mathematical codeword with even Hamming and overall parity."""
    require_uint("ECC information", payload, SLICE_BITS)
    information_positions = [
        position for index, position in enumerate(HAMMING_DATA_POSITIONS)
        if payload & (1 << index)
    ]
    check_index = reduce(xor, information_positions, 0)
    parity_positions = [
        position for position in HAMMING_CHECK_POSITIONS if check_index & position
    ]
    codeword = sum(1 << (position - 1) for position in information_positions + parity_positions)
    return codeword | ((codeword.bit_count() % 2) << (OVERALL_PARITY_POSITION - 1))


@dataclass(frozen=True, slots=True)
class MathEccResult:
    raw_payload: int
    syndrome: int
    odd_parity: bool

    @property
    def error(self) -> bool:
        return self.odd_parity or self.syndrome != 0


def inspect_math_ecc(codeword: int) -> MathEccResult:
    """Report independent checks and uncorrected information in the math layout."""
    require_uint("mathematical codeword", codeword, RAW_BITS)
    syndrome = reduce(
        xor,
        (position for position in range(1, OVERALL_PARITY_POSITION)
         if codeword & (1 << (position - 1))),
        0,
    )
    payload = sum(
        1 << index
        for index, position in enumerate(HAMMING_DATA_POSITIONS)
        if codeword & (1 << (position - 1))
    )
    return MathEccResult(payload, syndrome, bool(codeword.bit_count() % 2))
