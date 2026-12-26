"""Port bundle and ownership binding for the VirtualLoadQueue DUT.

The generated top `VirtualLoadQueue` exports exactly the pins listed in
`ut_project/dut/VirtualLoadQueue/__init__.py` (83 XData leaves).  This module
is the single source of truth that maps every exported pin to a semantic
field, its direction, its width and its unique owner.  Missing fields,
duplicate drivers and claim conflicts raise explicit errors instead of
zero-padding or silently dropping pins.

References:
- ut_project/docs/spec/design/VirtualLoadQueue.md (section 2, exported ports)
- ut_project/dut/VirtualLoadQueue/__init__.py (real generated wrapper)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Tuple

from toffee import Bundle, Field
from toffee.data import signal_width

__all__ = [
    "PORT_CLAIMS",
    "PortClaim",
    "PortBundle",
    "OwnershipRegistry",
    "BundleSchemaError",
    "BundleOwnershipError",
    "bind_dut_ports",
    "validate_port_claims",
    "build_schema",
    "exported_port_names",
]


class BundleSchemaError(ValueError):
    """Raised when the port schema disagrees with the real exported DUT."""


class BundleOwnershipError(ValueError):
    """Raised on duplicate drivers or conflicting signal ownership claims."""


@dataclass(frozen=True)
class PortClaim:
    """One exported DUT pin mapped to a logical field with a single owner."""

    path: str
    source: str
    width: int
    direction: str  # "in" or "out"
    owner: str


def _make_port_claims() -> Tuple[PortClaim, ...]:
    claims = [
        PortClaim("clock", "clock", 1, "in", "execution:clock"),
        PortClaim("reset", "reset", 1, "in", "driver:reset"),
        PortClaim("redirect.valid", "io_redirect_valid", 1, "in", "driver:redirect"),
        PortClaim("redirect.level", "io_redirect_bits_level", 1, "in", "driver:redirect"),
        PortClaim(
            "redirect.rob_flag",
            "io_redirect_bits_robIdx_flag",
            1,
            "in",
            "driver:redirect",
        ),
        PortClaim(
            "redirect.rob_value",
            "io_redirect_bits_robIdx_value",
            8,
            "in",
            "driver:redirect",
        ),
        PortClaim(
            "redirect.is_former",
            "io_redirect_bits_robIdx_isFormer",
            1,
            "in",
            "driver:redirect",
        ),
    ]
    for lane in range(8):
        prefix = "enq[%d]" % lane
        source = "io_enq_req_%d" % lane
        claims.extend(
            [
                PortClaim(
                    prefix + ".valid", source + "_valid", 1, "in", "driver:dispatch"
                ),
                PortClaim(
                    prefix + ".rob_flag",
                    source + "_bits_robIdx_flag",
                    1,
                    "in",
                    "driver:dispatch",
                ),
                PortClaim(
                    prefix + ".rob_value",
                    source + "_bits_robIdx_value",
                    8,
                    "in",
                    "driver:dispatch",
                ),
                PortClaim(
                    prefix + ".is_former",
                    source + "_bits_robIdx_isFormer",
                    1,
                    "in",
                    "driver:dispatch",
                ),
                PortClaim(
                    prefix + ".lq_flag",
                    source + "_bits_lqIdx_flag",
                    1,
                    "in",
                    "driver:dispatch",
                ),
                PortClaim(
                    prefix + ".lq_value",
                    source + "_bits_lqIdx_value",
                    7,
                    "in",
                    "driver:dispatch",
                ),
                PortClaim(
                    prefix + ".num_ls_elem",
                    source + "_bits_numLsElem",
                    5,
                    "in",
                    "driver:dispatch",
                ),
            ]
        )
    for lane in range(3):
        prefix = "ldin[%d]" % lane
        source = "io_ldin_%d" % lane
        claims.extend(
            [
                PortClaim(
                    prefix + ".valid", source + "_valid", 1, "in", "driver:writeback"
                ),
                PortClaim(
                    prefix + ".lq_idx_value",
                    source + "_bits_uop_lqIdx_value",
                    7,
                    "in",
                    "driver:writeback",
                ),
                PortClaim(
                    prefix + ".update_addr_valid",
                    source + "_bits_updateAddrValid",
                    1,
                    "in",
                    "driver:writeback",
                ),
                PortClaim(
                    prefix + ".need_rep",
                    source + "_bits_rep_info_need_rep",
                    1,
                    "in",
                    "driver:writeback",
                ),
            ]
        )
    claims.extend(
        [
            PortClaim(
                "out.ld_wb_ptr_flag", "io_ldWbPtr_flag", 1, "out", "monitor"
            ),
            PortClaim(
                "out.ld_wb_ptr_value", "io_ldWbPtr_value", 7, "out", "monitor"
            ),
            PortClaim("out.lq_deq_valid", "io_lqDeq_valid", 1, "out", "monitor"),
            PortClaim("out.lq_deq_bits", "io_lqDeq_bits", 4, "out", "monitor"),
            PortClaim(
                "out.lq_redirect_valid", "io_lqRedirect_valid", 1, "out", "monitor"
            ),
            PortClaim(
                "out.lq_redirect_flag",
                "io_lqRedirect_bits_flag",
                1,
                "out",
                "monitor",
            ),
            PortClaim(
                "out.lq_redirect_value",
                "io_lqRedirect_bits_value",
                7,
                "out",
                "monitor",
            ),
            PortClaim(
                "out.lq_recover_stall", "io_lqRecoverStall", 1, "out", "monitor"
            ),
        ]
    )
    return tuple(claims)


PORT_CLAIMS = _make_port_claims()


class OwnershipRegistry:
    """Track the single owner of every exported pin."""

    def __init__(self) -> None:
        self._by_source: Dict[str, PortClaim] = {}
        self._by_path: Dict[str, PortClaim] = {}

    def register(self, claim: PortClaim) -> None:
        if claim.direction not in ("in", "out"):
            raise BundleSchemaError(
                "claim %s has invalid direction %r" % (claim.path, claim.direction)
            )
        if claim.width <= 0:
            raise BundleSchemaError(
                "claim %s has invalid width %r" % (claim.path, claim.width)
            )
        if claim.path in self._by_path:
            raise BundleOwnershipError(
                "duplicate logical field path %r" % claim.path
            )
        previous = self._by_source.get(claim.source)
        if previous is not None:
            raise BundleOwnershipError(
                "port claim conflict on %r: %s (%s) vs %s (%s)"
                % (
                    claim.source,
                    previous.path,
                    previous.owner,
                    claim.path,
                    claim.owner,
                )
            )
        if claim.direction == "out" and not claim.owner.startswith("monitor"):
            raise BundleOwnershipError(
                "output %r cannot be claimed by driver owner %r"
                % (claim.source, claim.owner)
            )
        if claim.direction == "in" and not (
            claim.owner.startswith("driver:") or claim.owner.startswith("execution:")
        ):
            raise BundleOwnershipError(
                "input %r must be owned by a driver/execution role, got %r"
                % (claim.source, claim.owner)
            )
        self._by_source[claim.source] = claim
        self._by_path[claim.path] = claim

    def owner(self, source: str) -> str:
        try:
            return self._by_source[source].owner
        except KeyError as error:
            raise BundleOwnershipError(
                "no ownership claim for source %r" % source
            ) from error

    def claims(self) -> Tuple[PortClaim, ...]:
        return tuple(self._by_source.values())

    def by_source(self) -> Mapping[str, PortClaim]:
        return dict(self._by_source)

    def by_path(self) -> Mapping[str, PortClaim]:
        return dict(self._by_path)


def validate_port_claims(claims: Iterable[PortClaim]) -> OwnershipRegistry:
    """Statically validate uniqueness, ownership and owner-role rules."""
    registry = OwnershipRegistry()
    for claim in claims:
        registry.register(claim)
    return registry


_PATH_TOKEN = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]|\.")


def _parse_path(path: str):
    tokens = []
    position = 0
    for match in _PATH_TOKEN.finditer(path):
        if match.start() != position:
            raise BundleSchemaError("invalid field path %r" % path)
        if match.group(0) == ".":
            position = match.end()
            continue
        if match.group(1) is not None:
            tokens.append(match.group(1))
        else:
            tokens.append(int(match.group(2)))
        position = match.end()
    if position != len(path) or not tokens:
        raise BundleSchemaError("invalid field path %r" % path)
    return tokens


def _insert_schema(container, tokens, field, full_path):
    token = tokens[0]
    if not isinstance(token, str):
        raise BundleSchemaError(
            "field path %r must start a segment with a name" % full_path
        )
    if len(tokens) == 1:
        if token in container:
            raise BundleOwnershipError("duplicate logical field path %r" % full_path)
        container[token] = field
        return
    next_token = tokens[1]
    if isinstance(next_token, int):
        array = container.get(token)
        if array is None:
            array = container[token] = []
        elif not isinstance(array, list):
            raise BundleSchemaError("path %r mixes mapping and array" % full_path)
        while len(array) <= next_token:
            array.append({})
        _insert_schema(array[next_token], tokens[2:], field, full_path)
    else:
        child = container.get(token)
        if child is None:
            child = container[token] = {}
        elif not isinstance(child, dict):
            raise BundleSchemaError("path %r mixes mapping and array" % full_path)
        _insert_schema(child, tokens[1:], field, full_path)


def build_schema(claims: Iterable[PortClaim]):
    """Build the nested Toffee Bundle schema from flat field claims."""
    root = {}
    for claim in claims:
        _insert_schema(
            root,
            _parse_path(claim.path),
            Field(claim.source, claim.width),
            claim.path,
        )

    def freeze(node):
        if isinstance(node, list):
            if not node or any(not isinstance(item, dict) or not item for item in node):
                raise BundleSchemaError("bundle array must be contiguous and non-empty")
            return tuple(freeze(item) for item in node)
        if isinstance(node, dict):
            return {name: freeze(value) for name, value in node.items()}
        return node

    return freeze(root)


def exported_port_names(dut) -> Tuple[str, ...]:
    """Return the actual exported pin names from the generated XPort."""
    xport = dut.GetXPort()
    getter = getattr(xport, "GetKeys", None)
    if not callable(getter):
        raise BundleSchemaError("DUT XPort does not expose GetKeys()")
    keys = getter()
    names = []
    for key in keys:
        if isinstance(key, str):
            names.append(key)
        else:
            names.append(str(getattr(key, "mName", key)))
    return tuple(names)


def _resolve_dut_signal(dut, source: str):
    try:
        signal = getattr(dut, source)
    except AttributeError as error:
        raise BundleSchemaError(
            "missing exported port %r on DUT %s" % (source, type(dut).__name__)
        ) from error
    if not all(
        hasattr(signal, name) for name in ("IsInIO", "IsOutIO", "W")
    ):
        raise BundleSchemaError(
            "port %r is not a native signal leaf" % source
        )
    return signal


def validate_dut_ports(dut, claims: Iterable[PortClaim]) -> OwnershipRegistry:
    """Check claims against the real exported ports (fields, direction, width)."""
    claims = tuple(claims)
    registry = validate_port_claims(claims)
    claimed_sources = {claim.source for claim in claims}
    exported = set(exported_port_names(dut))
    unclaimed = sorted(exported - claimed_sources)
    if unclaimed:
        raise BundleSchemaError(
            "unclaimed exported ports (missing fields are not zero-padded): "
            + ", ".join(unclaimed)
        )
    unknown = sorted(claimed_sources - exported)
    if unknown:
        raise BundleSchemaError(
            "schema claims ports that are not exported by the DUT: "
            + ", ".join(unknown)
        )
    for claim in claims:
        signal = _resolve_dut_signal(dut, claim.source)
        actual_width = signal_width(signal)
        if actual_width != claim.width:
            raise BundleSchemaError(
                "width mismatch on %s (%s): expected=%d actual=%d"
                % (claim.path, claim.source, claim.width, actual_width)
            )
        is_input = bool(signal.IsInIO())
        is_output = bool(signal.IsOutIO())
        if claim.direction == "in":
            if not is_input or is_output:
                raise BundleSchemaError(
                    "direction mismatch on %s (%s): expected input, got in=%s out=%s"
                    % (claim.path, claim.source, is_input, is_output)
                )
        elif claim.direction == "out":
            if not is_output or is_input:
                raise BundleSchemaError(
                    "direction mismatch on %s (%s): expected output, got in=%s out=%s"
                    % (claim.path, claim.source, is_input, is_output)
                )
    return registry


class PortBundle:
    """Real exported DUT ports bound through a Toffee Bundle with ownership."""

    def __init__(self, dut, claims: Iterable[PortClaim] = PORT_CLAIMS) -> None:
        self.dut = dut
        self.claims = tuple(claims)
        self.ownership = validate_dut_ports(dut, self.claims)
        self.schema = build_schema(self.claims)
        self.bundle = Bundle.bind(dut, self.schema, path="vlq")

    @property
    def ports(self):
        return self.bundle

    def sample(self):
        return self.bundle.sample()

    def owner_of(self, source: str) -> str:
        return self.ownership.owner(source)

    def claim_for(self, path: str) -> PortClaim:
        return self.ownership.by_path()[path]


def bind_dut_ports(dut, claims: Iterable[PortClaim] = PORT_CLAIMS) -> PortBundle:
    """Bind all exported DUT ports; raise on missing/conflicting fields."""
    return PortBundle(dut, claims=claims)
