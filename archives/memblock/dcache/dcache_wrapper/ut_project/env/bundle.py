"""Toffee Bundle port mapping and unique ownership for DCacheWrapper.

Every exported port of the real DUT is bound exactly once to a named channel
group.  The module validates the live exported port list (name, width,
direction) against the contract recorded in docs/spec/design/DCacheWrapper.md
and raises on a missing field, a width or direction mismatch, an unclaimed
exported port, or a conflicting ownership claim.  Missing fields are never
filled with zeros.

The expected port table below is derived from the design specification port
groups and checkpoints (857 ports = 437 inputs + 420 outputs).  If the RTL
boundary changes, the inventory check fails and requires a new specification
review instead of silently adapting.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator, Mapping

from toffee import Bundle, Field

IN = "in"
OUT = "out"

EXPECTED_TOTAL_PORTS = 857
EXPECTED_INPUT_PORTS = 437
EXPECTED_OUTPUT_PORTS = 420


class BundleMappingError(ValueError):
    """Base error for Bundle mapping and ownership violations."""


class MissingPortError(BundleMappingError):
    """A required field is absent from the real exported DUT ports."""


class PortWidthError(BundleMappingError):
    """The real port width differs from the independently recorded width."""


class PortDirectionError(BundleMappingError):
    """The real port direction differs from the required direction."""


class PortOwnershipError(BundleMappingError):
    """A port or bundle group is claimed more than once."""


class PortCoverageError(BundleMappingError):
    """An exported port is not owned by any bundle group."""


class PortInventoryError(BundleMappingError):
    """The exported port inventory does not match the specification baseline."""


@dataclass(frozen=True)
class PortSpec:
    port: str
    width: int
    direction: str


@dataclass(frozen=True)
class GroupSpec:
    name: str
    direction: str
    owner: str
    schema: Mapping[str, Any]


@dataclass(frozen=True)
class ActualPort:
    name: str
    width: int
    direction: str


def _set_field(schema: dict, path: tuple[str, ...], spec: PortSpec) -> None:
    node = schema
    for key in path[:-1]:
        child = node.setdefault(key, {})
        if not isinstance(child, dict):
            raise PortOwnershipError(
                f"field path conflict at {'.'.join(path)}: {key!r} is already a leaf"
            )
        node = child
    leaf = path[-1]
    if leaf in node:
        raise PortOwnershipError(f"duplicate field path {'.'.join(path)}")
    node[leaf] = spec


def _prefixed(
    name: str,
    direction: str,
    owner: str,
    prefix: str,
    entries: list[tuple[Any, int]],
) -> GroupSpec:
    schema: dict = {}
    for raw_path, width in entries:
        path = (raw_path,) if isinstance(raw_path, str) else tuple(raw_path)
        port = prefix + "_".join(path)
        _set_field(schema, path, PortSpec(port, width, direction))
    return GroupSpec(name, direction, owner, schema)


def _explicit(
    name: str,
    direction: str,
    owner: str,
    entries: list[tuple[Any, str, int]],
) -> GroupSpec:
    schema: dict = {}
    for raw_path, port, width in entries:
        path = (raw_path,) if isinstance(raw_path, str) else tuple(raw_path)
        _set_field(schema, path, PortSpec(port, width, direction))
    return GroupSpec(name, direction, owner, schema)


def build_expected_groups() -> dict[str, GroupSpec]:
    """Return the independent port-group schema for the whole DUT boundary."""
    groups: dict[str, GroupSpec] = {}

    groups["clock_reset_drive"] = _prefixed(
        "clock_reset_drive", IN, "testbench", "",
        [("clock", 1), ("reset", 1)],
    )

    # Two TileLink L2 channels, 39 ports each: 17 inputs and 22 outputs.
    for ch in (0, 1):
        prefix = f"auto_client_nodes_out_{ch}_"
        groups[f"l2_ch{ch}_drive"] = _prefixed(
            f"l2_ch{ch}_drive", IN, "l2_downstream", prefix,
            [
                (("a", "ready"), 1),
                (("b", "valid"), 1),
                (("b", "bits", "param"), 2),
                (("b", "bits", "address"), 48),
                (("b", "bits", "data"), 256),
                (("c", "ready"), 1),
                (("d", "valid"), 1),
                (("d", "bits", "opcode"), 4),
                (("d", "bits", "param"), 2),
                (("d", "bits", "size"), 3),
                (("d", "bits", "source"), 6),
                (("d", "bits", "sink"), 10),
                (("d", "bits", "denied"), 1),
                (("d", "bits", "echo_isKeyword"), 1),
                (("d", "bits", "data"), 256),
                (("d", "bits", "corrupt"), 1),
                (("e", "ready"), 1),
            ],
        )
        groups[f"l2_ch{ch}_monitor"] = _prefixed(
            f"l2_ch{ch}_monitor", OUT, "l2_monitor", prefix,
            [
                (("a", "valid"), 1),
                (("a", "bits", "opcode"), 4),
                (("a", "bits", "param"), 3),
                (("a", "bits", "size"), 3),
                (("a", "bits", "source"), 6),
                (("a", "bits", "address"), 48),
                (("a", "bits", "user_alias"), 2),
                (("a", "bits", "user_vaddr"), 44),
                (("a", "bits", "user_reqSource"), 5),
                (("a", "bits", "user_needHint"), 1),
                (("b", "ready"), 1),
                (("c", "valid"), 1),
                (("c", "bits", "opcode"), 3),
                (("c", "bits", "param"), 3),
                (("c", "bits", "size"), 3),
                (("c", "bits", "source"), 6),
                (("c", "bits", "address"), 48),
                (("c", "bits", "data"), 256),
                (("c", "bits", "corrupt"), 1),
                (("d", "ready"), 1),
                (("e", "valid"), 1),
                (("e", "bits", "sink"), 10),
            ],
        )

    # Speculative-miss fabric: 36 ports, 3 candidate ready inputs + 33 outputs.
    spec_prefix = "auto_dcache_spec_fabric_source_out_"
    spec_drive_entries = [((f"candidate_{i}", "ready"), 1) for i in range(3)]
    groups["spec_fabric_drive"] = _prefixed(
        "spec_fabric_drive", IN, "spec_fabric", spec_prefix, spec_drive_entries,
    )
    spec_monitor_entries: list[tuple[Any, int]] = []
    for i in range(3):
        cbase = (f"candidate_{i}",)
        spec_monitor_entries += [
            (cbase + ("valid",), 1),
            (cbase + ("bits", "vaddr"), 50),
            (cbase + ("bits", "paddr"), 48),
            (cbase + ("bits", "grow"), 2),
            (cbase + ("bits", "id"), 4),
            (cbase + ("bits", "alias"), 50),
            (cbase + ("bits", "prefetch"), 1),
            (cbase + ("bits", "channel"), 2),
        ]
        rbase = (f"resolve_{i}",)
        spec_monitor_entries += [
            (rbase + ("valid",), 1),
            (rbase + ("bits", "id"), 4),
            (rbase + ("bits", "commit"), 1),
        ]
    groups["spec_fabric_monitor"] = _prefixed(
        "spec_fabric_monitor", OUT, "spec_fabric_monitor", spec_prefix,
        spec_monitor_entries,
    )

    # Three LSU load lanes, 26 ports each: 13 inputs and 13 outputs.
    for lane in range(3):
        prefix = f"io_lsu_load_{lane}_"
        groups[f"load_{lane}_drive"] = _prefixed(
            f"load_{lane}_drive", IN, "lsu_load_driver", prefix,
            [
                (("req", "valid"), 1),
                (("req", "bits", "cmd"), 5),
                (("req", "bits", "vaddr"), 50),
                (("req", "bits", "vaddr_dup"), 50),
                (("req", "bits", "mask"), 16),
                (("req", "bits", "instrtype"), 4),
                (("req", "bits", "lqIdx_flag"), 1),
                (("req", "bits", "lqIdx_value"), 7),
                (("s1_kill",), 1),
                (("s2_kill",), 1),
                (("is128Req",), 1),
                (("s1_paddr_dup_lsu",), 48),
                (("s1_paddr_dup_dcache",), 48),
            ],
        )
        groups[f"load_{lane}_monitor"] = _prefixed(
            f"load_{lane}_monitor", OUT, "lsu_load_monitor", prefix,
            [
                (("req", "ready"), 1),
                (("resp", "bits", "data"), 128),
                (("resp", "bits", "miss"), 1),
                (("resp", "bits", "mshr_id"), 4),
                (("resp", "bits", "meta_prefetch"), 3),
                (("resp", "bits", "handled"), 1),
                (("resp", "bits", "error_delayed"), 1),
                (("resp", "bits", "ecc_replay_delayed"), 1),
                (("resp", "bits", "tl_error_delayed", "tl_denied"), 1),
                (("resp", "bits", "tl_error_delayed", "tl_corrupt"), 1),
                (("s2_bank_conflict",), 1),
                (("s2_rr_bank_conflict",), 1),
                (("s2_mq_nack",), 1),
            ],
        )

    # Store: 11 ports, 6 inputs and 5 outputs.
    store_prefix = "io_lsu_store_"
    groups["store_drive"] = _prefixed(
        "store_drive", IN, "lsu_store_driver", store_prefix,
        [
            (("req", "valid"), 1),
            (("req", "bits", "vaddr"), 50),
            (("req", "bits", "addr"), 48),
            (("req", "bits", "data"), 512),
            (("req", "bits", "mask"), 64),
            (("req", "bits", "id"), 6),
        ],
    )
    groups["store_monitor"] = _prefixed(
        "store_monitor", OUT, "lsu_store_monitor", store_prefix,
        [
            (("req", "ready"), 1),
            (("main_pipe_hit_resp", "valid"), 1),
            (("main_pipe_hit_resp", "bits", "id"), 6),
            (("replay_resp", "valid"), 1),
            (("replay_resp", "bits", "id"), 6),
        ],
    )

    # Atomics: 18 ports, 8 inputs and 10 outputs.
    atomics_prefix = "io_lsu_atomics_"
    groups["atomics_drive"] = _prefixed(
        "atomics_drive", IN, "lsu_atomics_driver", atomics_prefix,
        [
            (("req", "valid"), 1),
            (("req", "bits", "cmd"), 5),
            (("req", "bits", "vaddr"), 50),
            (("req", "bits", "addr"), 48),
            (("req", "bits", "word_idx"), 3),
            (("req", "bits", "amo_data"), 128),
            (("req", "bits", "amo_mask"), 16),
            (("req", "bits", "amo_cmp"), 128),
        ],
    )
    groups["atomics_monitor"] = _prefixed(
        "atomics_monitor", OUT, "lsu_atomics_monitor", atomics_prefix,
        [
            (("req", "ready"), 1),
            (("resp", "valid"), 1),
            (("resp", "bits", "data"), 128),
            (("resp", "bits", "miss"), 1),
            (("resp", "bits", "replay"), 1),
            (("resp", "bits", "error"), 1),
            (("resp", "bits", "tl_error_tl_denied"), 1),
            (("resp", "bits", "tl_error_tl_corrupt"), 1),
            (("resp", "bits", "id"), 6),
            (("block_lr",), 1),
        ],
    )

    # CMO request and response, 8 ports, 4 inputs and 4 outputs.
    groups["cmo_req_drive"] = _prefixed(
        "cmo_req_drive", IN, "cmo_requester", "io_cmoOpReq_",
        [("valid", 1), (("bits", "opcode"), 3), (("bits", "address"), 64)],
    )
    groups["cmo_req_monitor"] = _prefixed(
        "cmo_req_monitor", OUT, "cmo_req_monitor", "io_cmoOpReq_",
        [("ready", 1)],
    )
    groups["cmo_resp_drive"] = _prefixed(
        "cmo_resp_drive", IN, "cmo_requester", "io_cmoOpResp_",
        [("ready", 1)],
    )
    groups["cmo_resp_monitor"] = _prefixed(
        "cmo_resp_monitor", OUT, "cmo_resp_monitor", "io_cmoOpResp_",
        [("valid", 1), (("bits", "denied"), 1), (("bits", "corrupt"), 1)],
    )

    # Error report: 4 outputs.
    groups["error_monitor"] = _prefixed(
        "error_monitor", OUT, "error_monitor", "io_error_",
        [
            ("valid", 1),
            (("bits", "errorPaddr"), 48),
            (("bits", "severity"), 2),
            (("bits", "errorSource"), 1),
        ],
    )

    # Prefetch / hint / WFI / agent sideband.
    for i in (0, 1):
        groups[f"l2_hint_{i}_drive"] = _prefixed(
            f"l2_hint_{i}_drive", IN, "prefetch", f"io_l2_hint_{i}_",
            [("valid", 1), (("bits", "sourceId"), 4)],
        )
    groups["pf_store_only_drive"] = _prefixed(
        "pf_store_only_drive", IN, "prefetch", "io_l2_",
        [("pf_store_only", 1)],
    )
    groups["prefetch_drive"] = _prefixed(
        "prefetch_drive", IN, "prefetch", "io_prefetch_req_",
        [
            ("valid", 1),
            (("bits", "paddr"), 48),
            (("bits", "vaddr"), 50),
            (("bits", "pf_source_value"), 3),
        ],
    )
    groups["prefetch_monitor"] = _prefixed(
        "prefetch_monitor", OUT, "prefetch_monitor", "io_prefetch_req_",
        [("ready", 1)],
    )
    groups["wfi_drive"] = _prefixed(
        "wfi_drive", IN, "lsu", "io_wfi_", [("wfiReq", 1)],
    )
    groups["wfi_monitor"] = _prefixed(
        "wfi_monitor", OUT, "wfi_monitor", "io_wfi_", [("wfiSafe", 1)],
    )
    for i in (0, 1):
        groups[f"pf_ctrl_{i}_monitor"] = _prefixed(
            f"pf_ctrl_{i}_monitor", OUT, "prefetch_monitor", f"io_pf_ctrl_{i}_",
            [("enable", 1), ("confidence", 1)],
        )
    groups["sms_agt_evict_monitor"] = _prefixed(
        "sms_agt_evict_monitor", OUT, "prefetch_monitor",
        "io_sms_agt_evict_req_",
        [("valid", 1), (("bits", "vaddr"), 50)],
    )

    # LSU event sideband: 2 outputs.
    groups["lsu_events_monitor"] = _explicit(
        "lsu_events_monitor", OUT, "lsu_events_monitor",
        [
            (("l1Miss",), "io_l1Miss", 1),
            (("mshr_store_empty",), "io_mshr_store_empty", 1),
        ],
    )

    # LSU forward sideband: 252 ports = 33 inputs + 219 outputs.
    forward_prefix = "io_lsu_forward_"
    d_drive: list[tuple[Any, int]] = []
    d_monitor: list[tuple[Any, int]] = []
    for d in range(3):
        for s in range(2):
            base = (f"D_{d}_{s}",)
            d_drive += [
                (base + ("s0Req", "valid"), 1),
                (base + ("s0Req", "bits", "mshrId"), 4),
                (base + ("s1Req", "paddr"), 48),
            ]
            d_monitor += [
                (base + ("s2Resp", "valid"), 1),
                *[
                    (base + ("s2Resp", "bits", f"forwardData_{k}"), 8)
                    for k in range(16)
                ],
                (base + ("s2Resp", "bits", "denied"), 1),
                (base + ("s2Resp", "bits", "corrupt"), 1),
            ]
    groups["forward_d_drive"] = _prefixed(
        "forward_d_drive", IN, "lsu_forward_driver", forward_prefix, d_drive,
    )
    groups["forward_d_monitor"] = _prefixed(
        "forward_d_monitor", OUT, "lsu_forward_monitor", forward_prefix,
        d_monitor,
    )

    mshr_drive: list[tuple[Any, int]] = []
    mshr_monitor: list[tuple[Any, int]] = []
    for m in range(3):
        base = (f"mshr_{m}",)
        mshr_drive += [
            (base + ("s0Req", "valid"), 1),
            (base + ("s0Req", "bits", "mshrId"), 4),
            (base + ("s1Req", "paddr"), 48),
        ]
        mshr_monitor += [
            (base + ("s2Resp", "valid"), 1),
            *[
                (base + ("s2Resp", "bits", f"forwardData_{k}"), 8)
                for k in range(16)
            ],
            *[
                (base + ("s2Resp", "bits", f"forwardMask_{k}"), 1)
                for k in range(16)
            ],
            (base + ("s2Resp", "bits", "denied"), 1),
            (base + ("s2Resp", "bits", "corrupt"), 1),
        ]
    groups["forward_mshr_drive"] = _prefixed(
        "forward_mshr_drive", IN, "lsu_forward_driver", forward_prefix,
        mshr_drive,
    )
    groups["forward_mshr_monitor"] = _prefixed(
        "forward_mshr_monitor", OUT, "lsu_forward_monitor", forward_prefix,
        mshr_monitor,
    )

    stdata_drive: list[tuple[Any, int]] = []
    for m in range(3):
        base = (f"mshrStData_{m}",)
        stdata_drive += [
            (base + ("s0Req", "valid"), 1),
            (base + ("s1Req", "paddr"), 48),
        ]
    groups["forward_mshr_stdata_drive"] = _prefixed(
        "forward_mshr_stdata_drive", IN, "lsu_forward_driver",
        forward_prefix, stdata_drive,
    )

    # LSU wakeup and release events.
    for i in (0, 1):
        groups[f"wakeup_{i}_monitor"] = _prefixed(
            f"wakeup_{i}_monitor", OUT, "lsu_events_monitor",
            f"io_lsu_loadWakeup_{i}_",
            [("valid", 1), (("bits", "mshrId"), 4)],
        )
    groups["release_monitor"] = _prefixed(
        "release_monitor", OUT, "lsu_events_monitor", "io_lsu_release_",
        [("valid", 1), (("bits", "paddr"), 48)],
    )

    # 42 perf outputs, each 6 bits.
    groups["perf_monitor"] = _explicit(
        "perf_monitor", OUT, "perf_monitor",
        [((f"perf_{i}",), f"io_perf_{i}_value", 6) for i in range(42)],
    )

    # SRAM bore children: 22 ports, 18 inputs and 4 outputs.
    bore_drive: list[tuple[Any, str, int]] = []
    bore_monitor: list[tuple[Any, str, int]] = []
    bore_banks = [
        ("bore", "boreChildrenBd_bore_", 5, 88, 88, 88),
        ("bore_1", "boreChildrenBd_bore_1_", 6, 2, 86, 86),
    ]
    for bank_key, prefix, array_w, be_w, indata_w, outdata_w in bore_banks:
        base = (bank_key,)
        bore_drive += [
            (base + ("array",), prefix + "array", array_w),
            (base + ("all",), prefix + "all", 1),
            (base + ("req",), prefix + "req", 1),
            (base + ("writeen",), prefix + "writeen", 1),
            (base + ("readen",), prefix + "readen", 1),
            (base + ("be",), prefix + "be", be_w),
            (base + ("addr",), prefix + "addr", 9),
            (base + ("addr_rd",), prefix + "addr_rd", 9),
            (base + ("indata",), prefix + "indata", indata_w),
        ]
        bore_monitor += [
            (base + ("ack",), prefix + "ack", 1),
            (base + ("outdata",), prefix + "outdata", outdata_w),
        ]
    groups["bore_drive"] = _explicit(
        "bore_drive", IN, "sram_sideband", bore_drive,
    )
    groups["bore_monitor"] = _explicit(
        "bore_monitor", OUT, "sram_monitor", bore_monitor,
    )

    # 40 SRAM banks x 7 sideband inputs = 280 ports.
    sram_fields = [
        "cgen",
        "ram_hold",
        "ram_bypass",
        "ram_bp_clken",
        "ram_aux_clk",
        "ram_aux_ckbp",
        "ram_mcp_hold",
    ]
    sram_entries: list[tuple[Any, str, int]] = []
    for field_name in sram_fields:
        sram_entries.append(
            (("bank", field_name), f"sigFromSrams_bore_{field_name}", 1)
        )
    for bank in range(1, 40):
        for field_name in sram_fields:
            sram_entries.append(
                (
                    (f"bank_{bank}", field_name),
                    f"sigFromSrams_bore_{bank}_{field_name}",
                    1,
                )
            )
    groups["sram_drive"] = _explicit(
        "sram_drive", IN, "sram_sideband", sram_entries,
    )

    return groups


def _iter_leaves(
    schema: Mapping[str, Any], prefix: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], PortSpec]]:
    for key, value in schema.items():
        path = prefix + (key,)
        if isinstance(value, Mapping):
            yield from _iter_leaves(value, path)
        else:
            yield path, value


def expected_port_table(
    groups: Mapping[str, GroupSpec] | None = None,
) -> dict[str, tuple[int, str]]:
    """Flatten the expected schema to port -> (width, direction)."""
    table: dict[str, tuple[int, str]] = {}
    selected = build_expected_groups() if groups is None else groups
    for group_name, group in selected.items():
        for _, spec in _iter_leaves(group.schema):
            if spec.port in table:
                raise PortOwnershipError(
                    f"port {spec.port!r} appears in more than one group "
                    f"({group_name!r})"
                )
            table[spec.port] = (spec.width, spec.direction)
    return table


def inspect_dut_ports(dut: Any) -> dict[str, ActualPort]:
    """Read the real exported ports with name, width and direction."""
    xport = dut.GetXPort() if hasattr(dut, "GetXPort") else dut.xport
    keys = list(xport.GetKeys())
    if len(keys) != len(set(keys)):
        raise PortInventoryError("duplicate exported port names in XPort")
    ports: dict[str, ActualPort] = {}
    for name in keys:
        signal = xport.Get(name)
        if signal is None:
            raise MissingPortError(f"exported port {name!r} has no XData handle")
        width = int(signal.W()) or 1
        if signal.IsInIO():
            direction = IN
        elif signal.IsOutIO():
            direction = OUT
        else:
            raise PortDirectionError(
                f"exported port {name!r} has unsupported bidirectional or unknown direction"
            )
        ports[name] = ActualPort(name, width, direction)
    in_count = sum(1 for p in ports.values() if p.direction == IN)
    out_count = sum(1 for p in ports.values() if p.direction == OUT)
    actual = (len(ports), in_count, out_count)
    expected = (
        EXPECTED_TOTAL_PORTS,
        EXPECTED_INPUT_PORTS,
        EXPECTED_OUTPUT_PORTS,
    )
    if actual != expected:
        raise PortInventoryError(
            "exported port inventory mismatch: "
            f"expected total/input/output={expected}, actual={actual}; "
            "review docs/spec/design/DCacheWrapper.md before rebinding"
        )
    return ports


class DCacheWrapperBundles:
    """Bound Toffee Bundles for every DCacheWrapper channel group."""

    def __init__(
        self,
        dut: Any,
        groups: Mapping[str, GroupSpec] | None = None,
    ) -> None:
        self.dut = dut
        self.actual_ports = inspect_dut_ports(dut)
        self.group_specs: dict[str, GroupSpec] = dict(
            build_expected_groups() if groups is None else groups
        )
        self.bundles: dict[str, Bundle] = {}
        self._port_owner: dict[str, str] = {}
        self._driver_owner: dict[str, str] = {}
        self._validate()
        self._bind()

    def _validate(self) -> None:
        for group_name, group in self.group_specs.items():
            if group.direction not in (IN, OUT):
                raise PortDirectionError(
                    f"group {group_name!r} has invalid direction {group.direction!r}"
                )
            for path, spec in _iter_leaves(group.schema):
                where = f"{group_name}.{'.'.join(path)}"
                if spec.direction != group.direction:
                    raise PortDirectionError(
                        f"{where}: field direction {spec.direction!r} disagrees "
                        f"with group direction {group.direction!r}"
                    )
                if spec.port not in self.actual_ports:
                    raise MissingPortError(
                        f"{where}: expected exported port {spec.port!r} is missing"
                    )
                actual = self.actual_ports[spec.port]
                if actual.width != spec.width:
                    raise PortWidthError(
                        f"{where}: port {spec.port!r} width mismatch: "
                        f"expected={spec.width}, actual={actual.width}"
                    )
                if actual.direction != spec.direction:
                    raise PortDirectionError(
                        f"{where}: port {spec.port!r} direction mismatch: "
                        f"expected={spec.direction!r}, actual={actual.direction!r}"
                    )
                previous = self._port_owner.get(spec.port)
                if previous is not None:
                    raise PortOwnershipError(
                        f"port {spec.port!r} claimed by both {previous!r} "
                        f"and {group_name!r}"
                    )
                self._port_owner[spec.port] = group_name
        unclaimed = sorted(set(self.actual_ports) - set(self._port_owner))
        if unclaimed:
            raise PortCoverageError(
                f"{len(unclaimed)} exported ports are not owned by any bundle "
                f"group: {unclaimed[:10]}"
            )

    def _toffee_schema(self, schema: Mapping[str, Any]) -> dict[str, Any]:
        converted: dict[str, Any] = {}
        for key, value in schema.items():
            if isinstance(value, Mapping):
                converted[key] = self._toffee_schema(value)
            else:
                converted[key] = Field(source=value.port, width=value.width)
        return converted

    def _bind(self) -> None:
        for group_name, group in self.group_specs.items():
            self.bundles[group_name] = Bundle.bind(
                self.dut,
                self._toffee_schema(group.schema),
                path=group_name,
            )

    def __getitem__(self, group_name: str) -> Bundle:
        return self.bundles[group_name]

    def __iter__(self) -> Iterator[str]:
        return iter(self.bundles)

    def __len__(self) -> int:
        return len(self.bundles)

    def sample(self, group_name: str):
        return self.bundles[group_name].sample()

    def owner_of(self, port: str) -> str:
        return self._port_owner[port]

    def group_ports(self, group_name: str) -> tuple[str, ...]:
        group = self.group_specs[group_name]
        return tuple(spec.port for _, spec in _iter_leaves(group.schema))

    def claim_driver(self, driver: str, *group_names: str) -> None:
        """Claim input groups for one driver; conflicting claims raise."""
        if not driver:
            raise PortOwnershipError("driver name cannot be empty")
        for group_name in group_names:
            if group_name not in self.group_specs:
                raise BundleMappingError(f"unknown bundle group {group_name!r}")
            group = self.group_specs[group_name]
            if group.direction != IN:
                raise PortDirectionError(
                    f"driver {driver!r} cannot claim non-input group "
                    f"{group_name!r} (direction={group.direction!r})"
                )
            previous = self._driver_owner.get(group_name)
            if previous is not None and previous != driver:
                raise PortOwnershipError(
                    f"group {group_name!r} already claimed by driver "
                    f"{previous!r}; cannot claim for {driver!r}"
                )
            self._driver_owner[group_name] = driver

    def release_driver(self, driver: str) -> None:
        for group_name in [
            name for name, owner in self._driver_owner.items() if owner == driver
        ]:
            del self._driver_owner[group_name]

    def driver_of(self, group_name: str) -> str | None:
        return self._driver_owner.get(group_name)

    def verify_unique_ownership(self) -> dict[str, int]:
        owners: dict[str, str] = {}
        for group_name, group in self.group_specs.items():
            for _, spec in _iter_leaves(group.schema):
                if spec.port in owners:
                    raise PortOwnershipError(
                        f"port {spec.port!r} claimed by both {owners[spec.port]!r} "
                        f"and {group_name!r}"
                    )
                owners[spec.port] = group_name
        missing = sorted(set(self.actual_ports) - set(owners))
        if missing:
            raise PortCoverageError(
                f"{len(missing)} exported ports are unowned: {missing[:10]}"
            )
        inputs = sum(
            1 for p in owners if self.actual_ports[p].direction == IN
        )
        outputs = sum(
            1 for p in owners if self.actual_ports[p].direction == OUT
        )
        return {
            "groups": len(self.group_specs),
            "ports": len(owners),
            "inputs": inputs,
            "outputs": outputs,
        }


def bind_bundles(dut: Any) -> DCacheWrapperBundles:
    """Bind and validate all DCacheWrapper channel bundles."""
    return DCacheWrapperBundles(dut)


__all__ = [
    "ActualPort",
    "BundleMappingError",
    "DCacheWrapperBundles",
    "EXPECTED_INPUT_PORTS",
    "EXPECTED_OUTPUT_PORTS",
    "EXPECTED_TOTAL_PORTS",
    "GroupSpec",
    "IN",
    "MissingPortError",
    "OUT",
    "PortCoverageError",
    "PortDirectionError",
    "PortInventoryError",
    "PortOwnershipError",
    "PortSpec",
    "PortWidthError",
    "bind_bundles",
    "build_expected_groups",
    "expected_port_table",
    "inspect_dut_ports",
]
